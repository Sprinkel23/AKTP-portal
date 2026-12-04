import hashlib
import re
import secrets
from datetime import date, datetime, timedelta
from typing import Optional
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import GEMINI_API_KEY
from app.database import get_db
from app.models import Announcement, Attendance, ContactInquiry, Examination, Fee, Mark, OtpCode, Parent, Payment, QuestionPaper, ResultApproval, Role, SchoolClass, Student, StudentCertificate, Subject, Teacher, TeacherAssignment, TeacherSalaryPayout, User
from app.schemas import (
    AiAssistantRequest,
    ContactInquiryRequest,
    PublicResultLookupRequest,
    PublicResultOtpRequest,
    PublicRevaluationCreateRequest,
)
from app.security import create_signed_payload, decode_signed_payload, get_optional_user, log_audit
from app.services.helpers import (
    build_certificate_pdf_bytes,
    build_circular_pdf_bytes,
    build_overall_marksheet_payload,
    compute_class_rank,
    compute_grade,
    create_revaluation_request_record,
    get_or_create_settings,
    list_revaluations_serialized,
    serialize_certificate,
)
from app.services.notifications import build_direct_links, dispatch_group_workflow_event, send_notification
from app.services.ai_subject_engine import (
    build_generic_study_fallback,
    build_subject_answer,
    call_live_llm,
    extract_diagram_block,
    infer_diagram_for_topic,
    lookup_wikipedia_answer,
    solve_math_query,
)
from app.services.pdf_generator import _doc_signature_hash, generate_fee_receipt_pdf, generate_marks_card_pdf, generate_overall_result_sheet_pdf, generate_salary_slip_pdf, number_to_words, result_division

router = APIRouter(prefix="/api/public", tags=["Public"])


@router.get("/home")
def get_public_home(db: Session = Depends(get_db)):
    settings = get_or_create_settings(db)
    classes = db.query(SchoolClass).filter(SchoolClass.is_active == True).order_by(SchoolClass.grade_level).all()
    subjects = db.query(Subject).filter(Subject.is_active == True).order_by(Subject.name).all()
    teachers = db.query(Teacher).filter(Teacher.is_active == True).all()
    announcements = (
        db.query(Announcement)
        .filter(Announcement.is_published == True, Announcement.target_audience.in_(["PUBLIC", "ALL"]))
        .order_by(Announcement.created_at.desc())
        .all()
    )
    upcoming_exams = (
        db.query(Examination)
        .filter(
            Examination.is_timetable_published == True,
            Examination.status != "CANCELLED",
            Examination.end_date >= date.today(),
        )
        .order_by(Examination.start_date.asc())
        .limit(6)
        .all()
    )

    student_count = db.query(Student).filter(Student.is_active == True).count()

    return {
        "institution": {
            "tuition_name": settings.tuition_name,
            "tagline": settings.tagline,
            "director_name": settings.director_name,
            "director_designation": settings.director_designation,
            "phone": settings.phone,
            "email": settings.email,
            "address": settings.address,
            "academic_year": settings.academic_year_label,
            "logo_url": settings.logo_path or "/assets/ak-tuition-logo.png",
        },
        "stats": {
            "total_students": student_count,
            "total_teachers": len(teachers),
            "total_classes": len(classes),
            "total_subjects": len(subjects),
        },
        "classes": [
            {
                "id": c.id,
                "grade_level": c.grade_level,
                "name": c.name,
                "section": c.section,
            }
            for c in classes
        ],
        "subjects": [
            {"id": s.id, "name": s.name, "code": s.code, "description": s.description}
            for s in subjects
        ],
        "teachers": [
            {
                "id": t.id,
                "name": t.teacher_name,
                "qualification": t.qualification,
                "specialization": t.specialization,
            }
            for t in teachers
        ],
        "announcements": [
            {
                "id": a.id,
                "title": a.title,
                "category": a.category,
                "reference_number": a.reference_number or f"AKTP/CIR/{a.created_at.year}/{a.id:03d}",
                "is_official_circular": bool(getattr(a, "is_official_circular", True)),
                "content": a.content,
                "event_date": a.event_date.isoformat() if a.event_date else None,
                "is_featured": a.is_featured,
                "image_path": a.image_path,
                "pdf_url": f"/api/public/announcements/{a.id}/pdf",
                "created_at": a.created_at.isoformat(),
            }
            for a in announcements
        ],
        "upcoming_examinations": [
            {
                "id": ex.id,
                "name": ex.name,
                "class_name": f"{ex.school_class.name} - {ex.school_class.section}" if ex.school_class else "",
                "exam_type": ex.exam_type,
                "start_date": ex.start_date.isoformat(),
                "end_date": ex.end_date.isoformat(),
            }
            for ex in upcoming_exams
        ],
    }


@router.post("/contact")
def submit_contact_inquiry(payload: ContactInquiryRequest, request: Request, db: Session = Depends(get_db)):
    from urllib.parse import quote

    settings = get_or_create_settings(db)
    row = ContactInquiry(
        parent_name=payload.name.strip(),
        student_name=(payload.student_name or "").strip() or None,
        phone=payload.phone.strip(),
        email=(payload.email or "").strip() or None,
        student_class=(payload.student_class or "").strip() or None,
        message=payload.message.strip(),
        status="NEW",
    )
    db.add(row)
    db.flush()

    admin_digits = "".join(ch for ch in (settings.phone or "+917204209785") if ch.isdigit())[-10:] or "7204209785"
    wa_text = (
        f"AK TUITION ENQUIRY (#AKENQ-{row.id})\n"
        f"Parent Name: {row.parent_name}\n"
        f"Student Name: {row.student_name or '-'}\n"
        f"Class: {row.student_class or '-'}\n"
        f"Phone: {row.phone}\n"
        f"Message: {row.message}"
    )
    wa_url = f"https://wa.me/91{admin_digits}?text={quote(wa_text)}"

    dispatch_group_workflow_event(
        db,
        event_type="PARENT_ENQUIRY",
        title=f"New Parent Enquiry #AKENQ-{row.id} ({row.parent_name})",
        message=f"{row.parent_name} ({row.phone}) enquired for {row.student_class or 'Tuition'}: {row.message[:140]}",
        entity_id=str(row.id),
    )
    log_audit(
        db,
        user_id=None,
        action="PUBLIC_CONTACT_INQUIRY",
        entity_type="contact_inquiry",
        entity_id=str(row.id),
        details=payload.model_dump(),
        request=request,
    )
    db.commit()
    return {
        "id": row.id,
        "status": "received",
        "whatsapp_url": wa_url,
        "admin_phone": settings.phone,
        "message": f"Enquiry #AKENQ-{row.id} saved to AK Tuition Admin Portal! Opening WhatsApp to send directly to {settings.phone}.",
    }


@router.get("/classes")
def get_public_classes(db: Session = Depends(get_db)):
    classes = db.query(SchoolClass).filter(SchoolClass.is_active == True).order_by(SchoolClass.grade_level.asc(), SchoolClass.section.asc()).all()
    return [
        {"id": c.id, "grade_level": c.grade_level, "name": c.name, "section": c.section}
        for c in classes
    ]


def _get_result_expiry_info(db: Session, ex: Examination) -> tuple[bool, datetime, datetime, int]:
    declared_at = getattr(ex, "results_declared_at", None)
    if not declared_at:
        ap = (
            db.query(ResultApproval)
            .filter(ResultApproval.examination_id == ex.id, ResultApproval.status == "PUBLISHED")
            .order_by(ResultApproval.approval_date.desc())
            .first()
        )
        declared_at = (ap.approval_date if ap and ap.approval_date else ex.created_at) or datetime.utcnow()
    expires_at = declared_at + timedelta(days=15)
    now = datetime.utcnow()
    is_expired = now > expires_at
    if is_expired:
        days_remaining = 0
    else:
        delta = expires_at - now
        days_remaining = max(1, delta.days + (1 if delta.seconds > 0 else 0))
    return is_expired, declared_at, expires_at, days_remaining


@router.get("/verify-markscard")
def verify_markscard(code: str, exam: Optional[int] = None, db: Session = Depends(get_db)):
    st = _find_student_by_register_no(db, code)
    if not st:
        st = db.query(Student).filter(func.lower(Student.student_code) == code.strip().lower()).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student record not found for verification.")
    q = db.query(Mark).filter(Mark.student_id == st.id, Mark.status == "PUBLISHED")
    if exam:
        q = q.filter(Mark.examination_id == exam)
    marks = q.order_by(Mark.examination_id.desc(), Mark.id.asc()).all()
    if not marks:
        raise HTTPException(status_code=404, detail="No published examination marks found for this QR code.")
    target_exam_id = exam or marks[0].examination_id
    marks = [m for m in marks if m.examination_id == target_exam_id]
    ex = db.query(Examination).filter(Examination.id == target_exam_id).first()
    if ex:
        is_expired, declared_at, expires_at, days_remaining = _get_result_expiry_info(db, ex)
        if is_expired:
            raise HTTPException(
                status_code=410,
                detail="This public result link has expired after the 15-day declaration window. Please log in to the Student or Parent Portal for permanent records.",
            )
    else:
        declared_at = datetime.utcnow()
        expires_at = declared_at + timedelta(days=15)
        days_remaining = 15
    settings = get_or_create_settings(db)
    total_max = sum(float(m.max_marks) for m in marks)
    total_obt = sum(float(m.marks_obtained) for m in marks)
    pct = round((total_obt / total_max) * 100, 2) if total_max else 0.0
    grade, remark = compute_grade(pct, settings.grading_rules)
    rank, class_tot = compute_class_rank(db, target_exam_id, st.class_id, st.id)
    return {
        "verified": True,
        "tuition_name": settings.tuition_name,
        "director_name": settings.director_name,
        "student_code": st.student_code,
        "student_name": st.student_name,
        "class_name": st.school_class.name if st.school_class else "",
        "section": st.section,
        "examination_id": target_exam_id,
        "examination_name": ex.name if ex else "",
        "declared_at": declared_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "days_remaining": days_remaining,
        "total_max": total_max,
        "total_obtained": total_obt,
        "percentage": pct,
        "overall_grade": grade,
        "result_status": result_division(pct, any(float(m.marks_obtained) < round(float(m.max_marks) * 0.35) for m in marks)),
        "class_rank": rank,
        "class_total_students": class_tot,
        "teacher_remarks": remark,
        "subjects": [
            {
                "subject_id": m.subject_id,
                "subject": m.subject.name if m.subject else "",
                "max_marks": float(m.max_marks),
                "min_marks": round(float(m.max_marks) * 0.35),
                "marks_obtained": float(m.marks_obtained),
                "marks_in_words": number_to_words(float(m.marks_obtained)),
                "subject_result": "PASS" if float(m.marks_obtained) >= round(float(m.max_marks) * 0.35) else "FAIL",
                "grade": m.grade,
            }
            for m in marks
        ],
    }


def _captcha_hash(code: str) -> str:
    return hashlib.sha256(code.upper().encode("utf-8")).hexdigest()


def _build_captcha_svg(code: str) -> str:
    rng = secrets.SystemRandom()
    chars_svg = []
    x = 18
    palette = ["#0A2463", "#7C1D24", "#1E40AF", "#0F172A", "#15803D"]
    for ch in code:
        y = rng.randint(28, 37)
        rot = rng.randint(-18, 18)
        col = rng.choice(palette)
        chars_svg.append(
            f'<text x="{x}" y="{y}" fill="{col}" font-size="25" font-weight="800" '
            f'font-family="monospace, sans-serif" transform="rotate({rot} {x} {y - 8})">{ch}</text>'
        )
        x += 26
    lines_svg = []
    for _ in range(5):
        x1, y1 = rng.randint(2, 150), rng.randint(4, 44)
        x2, y2 = rng.randint(2, 150), rng.randint(4, 44)
        lines_svg.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#94A3B8" stroke-width="1.2" opacity="0.65" />')
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="48" viewBox="0 0 160 48">'
        '<rect width="160" height="48" rx="6" fill="#EFF6FF" stroke="#0A2463" stroke-width="1.2"/>'
        + "".join(lines_svg)
        + "".join(chars_svg)
        + "</svg>"
    )


@router.get("/result-captcha")
def get_result_captcha():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    code = "".join(secrets.choice(alphabet) for _ in range(5))
    token = create_signed_payload({"cap": _captcha_hash(code)}, expire_minutes=15)
    return {"captcha_token": token, "svg": _build_captcha_svg(code)}


def _find_student_by_register_no(db: Session, raw_reg: str) -> Optional[Student]:
    cleaned = "".join(ch for ch in (raw_reg or "").strip() if ch.isalnum()).upper()
    if not cleaned:
        return None
    st = db.query(Student).filter(func.upper(Student.student_code) == cleaned, Student.is_active == True).first()
    if st:
        return st
    # Support Register No. with section suffix such as AK001A
    for candidate in db.query(Student).filter(Student.is_active == True).all():
        full_reg = f"{candidate.student_code}{candidate.section or ''}".upper()
        if full_reg == cleaned:
            return candidate
    return None


@router.post("/results/request-otp")
def request_public_result_otp(payload: PublicResultOtpRequest, request: Request, db: Session = Depends(get_db)):
    digits = "".join(ch for ch in payload.phone if ch.isdigit())
    if len(digits) < 10:
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit registered mobile number.")
    tail10 = digits[-10:]
    st = (
        db.query(Student)
        .filter(
            ((Student.student_phone.endswith(tail10)) | (Student.parent_phone.endswith(tail10))),
            Student.is_active == True,
        )
        .first()
    )
    if not st:
        raise HTTPException(status_code=404, detail="No active student found for this registered mobile number.")
    otp = f"{secrets.randbelow(900000) + 100000}"
    db.query(OtpCode).filter(OtpCode.user_id == st.user_id, OtpCode.used == False).update({"used": True})
    db.add(OtpCode(
        user_id=st.user_id,
        phone=tail10,
        code=otp,
        expires_at=datetime.utcnow() + timedelta(minutes=10),
    ))
    msg = f"AK Tuition Examination Result OTP: {otp}. Valid for 10 minutes."
    notif = send_notification(
        db,
        recipient_phone=st.student_phone or st.parent_phone,
        channel="WHATSAPP",
        notification_type="RESULT_OTP",
        message=msg,
        dedup_key=f"RESOTP_{st.id}_{datetime.utcnow().isoformat()}",
        recipient_user_id=st.user_id,
        student_id=st.id,
    )
    log_audit(db, st.user_id, "PUBLIC_RESULT_OTP", "student", st.student_code, None, request)
    db.commit()
    resp = {"message": "Verification OTP generated for your registered mobile number.", "delivery_status": notif.status}
    if notif.status != "SENT":
        resp["otp_preview"] = otp
    return resp


def _format_official_result_payload(db: Session, st: Student, target_exam_id: int) -> dict:
    ex = db.query(Examination).filter(Examination.id == target_exam_id).first()
    marks = (
        db.query(Mark)
        .filter(Mark.student_id == st.id, Mark.examination_id == target_exam_id, Mark.status == "PUBLISHED")
        .order_by(Mark.id.asc())
        .all()
    )
    if not ex or not marks:
        raise HTTPException(status_code=404, detail="No published marks found for this examination.")
    settings = get_or_create_settings(db)
    total_max = sum(float(m.max_marks) for m in marks)
    total_obt = sum(float(m.marks_obtained) for m in marks)
    pct = round((total_obt / total_max) * 100, 2) if total_max else 0.0
    grade, remark = compute_grade(pct, settings.grading_rules)
    any_fail = any(float(m.marks_obtained) < round(float(m.max_marks) * 0.35) for m in marks)
    div_res = result_division(pct, any_fail)
    rank, class_tot = compute_class_rank(db, ex.id, st.class_id, st.id)
    is_expired, declared_at, expires_at, days_remaining = _get_result_expiry_info(db, ex)
    if is_expired:
        raise HTTPException(
            status_code=410,
            detail="This declared result link has expired (15-day public access window ended). Please log in to the Student or Parent Portal for archive access.",
        )
    dl_token = create_signed_payload({"sid": st.id, "exid": ex.id}, expire_minutes=60 * 12)
    return {
        "examination_id": ex.id,
        "examination_name": ex.name,
        "declared_at": declared_at.isoformat(),
        "expires_at": expires_at.isoformat(),
        "days_remaining": days_remaining,
        "exam_date": f"{ex.start_date.strftime('%d %b %Y')} - {ex.end_date.strftime('%d %b %Y')}",
        "academic_year": settings.academic_year_label,
        "student_code": st.student_code,
        "register_number": f"{st.student_code}{st.section or ''}",
        "student_name": st.student_name,
        "class_name": st.school_class.name if st.school_class else "",
        "section": st.section,
        "total_max": total_max,
        "total_obtained": total_obt,
        "total_in_words": number_to_words(total_obt),
        "percentage": pct,
        "overall_grade": grade,
        "result_status": div_res,
        "teacher_remarks": remark,
        "class_rank": rank,
        "class_total_students": class_tot,
        "director_name": settings.director_name,
        "director_designation": settings.director_designation,
        "director_signature_path": settings.director_signature_path,
        "certificate_id": f"AKTP-DSIG-{hashlib.sha256(f'{st.student_code}|{ex.id}|{total_obt}|{pct}'.encode()).hexdigest()[:10].upper()}",
        "download_token": dl_token,
        "subjects": [
            {
                "subject_id": m.subject_id,
                "subject": m.subject.name if m.subject else "",
                "max_marks": float(m.max_marks),
                "min_marks": round(float(m.max_marks) * 0.35),
                "marks_obtained": float(m.marks_obtained),
                "marks_in_words": number_to_words(float(m.marks_obtained)),
                "subject_result": "PASS" if float(m.marks_obtained) >= round(float(m.max_marks) * 0.35) else "FAIL",
                "grade": m.grade,
                "remarks": m.remarks or "-",
            }
            for m in marks
        ],
    }


@router.get("/results/announcements")
def get_announced_results_status(db: Session = Depends(get_db)):
    published_exam_ids = {m[0] for m in db.query(Mark.examination_id).filter(Mark.status == "PUBLISHED").distinct().all()}
    exams = (
        db.query(Examination)
        .filter(Examination.id.in_(published_exam_ids))
        .order_by(Examination.start_date.desc())
        .all()
        if published_exam_ids
        else []
    )
    result_notices = (
        db.query(Announcement)
        .filter(
            Announcement.is_published == True,
            Announcement.target_audience.in_(["PUBLIC", "ALL", "STUDENTS", "PARENTS"]),
        )
        .order_by(Announcement.created_at.desc())
        .all()
    )
    return {
        "declared_exams": [
            {
                "id": ex.id,
                "name": ex.name,
                "class_name": f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else "",
                "exam_date": f"{ex.start_date.strftime('%d %b %Y')}",
                "is_expired": exp_info[0],
                "declared_at": exp_info[1].isoformat(),
                "expires_at": exp_info[2].isoformat(),
                "days_remaining": exp_info[3],
            }
            for ex in exams
            for exp_info in [_get_result_expiry_info(db, ex)]
        ],
        "announcements": [
            {
                "id": a.id,
                "title": a.title,
                "category": a.category,
                "reference_number": a.reference_number or f"AKTP/CIR/{a.created_at.year}/{a.id:03d}",
                "is_official_circular": bool(getattr(a, "is_official_circular", True)),
                "content": a.content,
                "event_date": a.event_date.isoformat() if a.event_date else None,
                "image_path": a.image_path,
                "pdf_url": f"/api/public/announcements/{a.id}/pdf",
                "created_at": a.created_at.isoformat(),
            }
            for a in result_notices
        ],
    }


@router.get("/announcements/{ann_id}/pdf")
def public_download_official_circular_pdf(ann_id: int, db: Session = Depends(get_db)):
    ann = db.query(Announcement).filter(Announcement.id == ann_id, Announcement.is_published == True).first()
    if not ann:
        raise HTTPException(status_code=404, detail="Official notification / circular not found.")
    pdf_bytes = build_circular_pdf_bytes(db, ann)
    safe_ref = (ann.reference_number or f"CIR-{ann.id}").replace("/", "_")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AK_Official_Circular_{safe_ref}.pdf"'},
    )


@router.get("/certificate/pdf")
def public_download_certificate_pdf(token: str = Query(...), db: Session = Depends(get_db)):
    data = decode_signed_payload(token)
    cert_id = data.get("cert_id")
    if data.get("typ") != "cert" or not cert_id:
        raise HTTPException(status_code=400, detail="Invalid or expired certificate download link.")
    cert = db.query(StudentCertificate).filter(StudentCertificate.id == int(cert_id), StudentCertificate.status == "PUBLISHED").first()
    if not cert:
        raise HTTPException(status_code=404, detail="Published certificate not found.")
    pdf_bytes = build_certificate_pdf_bytes(db, cert)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AK_Certificate_{cert.certificate_code}.pdf"'},
    )


@router.get("/verify-certificate")
def public_verify_certificate(cert: str = Query(...), db: Session = Depends(get_db)):
    row = (
        db.query(StudentCertificate)
        .filter(func.upper(StudentCertificate.certificate_code) == cert.strip().upper(), StudentCertificate.status == "PUBLISHED")
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Verified published certificate not found for this code.")
    settings = get_or_create_settings(db)
    ser = serialize_certificate(row)
    return {
        **ser,
        "tuition_name": settings.tuition_name,
        "director_name": settings.director_name,
    }


@router.post("/results/lookup")
def public_result_lookup(payload: PublicResultLookupRequest, db: Session = Depends(get_db)):
    cap_data = decode_signed_payload(payload.captcha_token)
    ans_hash = _captcha_hash((payload.captcha_answer or "").strip())
    if cap_data.get("cap") != ans_hash:
        raise HTTPException(status_code=400, detail="Invalid CAPTCHA code. Please try again.")

    st = None
    mode = (payload.mode or "register_no").lower()
    if mode == "otp":
        digits = "".join(ch for ch in (payload.phone or "") if ch.isdigit())
        if len(digits) < 10:
            raise HTTPException(status_code=400, detail="Enter a valid 10-digit registered mobile number.")
        tail10 = digits[-10:]
        st = (
            db.query(Student)
            .filter(
                ((Student.student_phone.endswith(tail10)) | (Student.parent_phone.endswith(tail10))),
                Student.is_active == True,
            )
            .first()
        )
        if not st:
            raise HTTPException(status_code=404, detail="No active student found for this mobile number.")
        otp_row = (
            db.query(OtpCode)
            .filter(OtpCode.user_id == st.user_id, OtpCode.code == (payload.otp_code or "").strip(), OtpCode.used == False)
            .order_by(OtpCode.id.desc())
            .first()
        )
        if not otp_row or otp_row.expires_at < datetime.utcnow():
            raise HTTPException(status_code=401, detail="Invalid or expired OTP code.")
        otp_row.used = True
        db.commit()
    else:
        st = _find_student_by_register_no(db, payload.register_no or "")
        if not st:
            raise HTTPException(status_code=404, detail="Student Register Number not found (e.g. AK001 or AK001A).")

    pub_marks = (
        db.query(Mark)
        .filter(Mark.student_id == st.id, Mark.status == "PUBLISHED")
        .order_by(Mark.examination_id.desc())
        .all()
    )
    if not pub_marks:
        raise HTTPException(status_code=404, detail="Results for this student are not published yet.")

    exam_ids = []
    for m in pub_marks:
        if m.examination_id not in exam_ids:
            exam_ids.append(m.examination_id)

    active_exam_ids = []
    available_exams = []
    for eid in exam_ids:
        ex_obj = db.query(Examination).filter(Examination.id == eid).first()
        if ex_obj:
            exp, _, _, rem = _get_result_expiry_info(db, ex_obj)
            available_exams.append({"id": ex_obj.id, "name": ex_obj.name, "is_expired": exp, "days_remaining": rem})
            if not exp:
                active_exam_ids.append(eid)

    if payload.examination_id and payload.examination_id in exam_ids:
        target_ex_id = payload.examination_id
    elif active_exam_ids:
        target_ex_id = active_exam_ids[0]
    else:
        raise HTTPException(
            status_code=410,
            detail="Declared public result links for this student have expired after 15 days. Please log in to the Student or Parent Portal for archive access.",
        )

    return {
        "available_examinations": available_exams,
        "result": _format_official_result_payload(db, st, target_ex_id),
    }


@router.get("/results/pdf")
def download_public_marks_card_pdf(token: str = Query(...), db: Session = Depends(get_db)):
    data = decode_signed_payload(token)
    sid = data.get("sid")
    exid = data.get("exid")
    st = db.query(Student).filter(Student.id == sid).first()
    ex = db.query(Examination).filter(Examination.id == exid).first()
    if not st or not ex:
        raise HTTPException(status_code=404, detail="Marks card record not found.")
    is_expired, _, _, _ = _get_result_expiry_info(db, ex)
    if is_expired:
        raise HTTPException(
            status_code=410,
            detail="This public result download link has expired after 15 days. Log in to Student/Parent Portal to download.",
        )
    marks = (
        db.query(Mark)
        .filter(Mark.student_id == st.id, Mark.examination_id == ex.id, Mark.status == "PUBLISHED")
        .order_by(Mark.id.asc())
        .all()
    )
    if not marks:
        raise HTTPException(status_code=404, detail="No published marks found.")
    settings = get_or_create_settings(db)
    total_max = sum(float(m.max_marks) for m in marks)
    total_obt = sum(float(m.marks_obtained) for m in marks)
    pct = round((total_obt / total_max) * 100, 2) if total_max else 0.0
    grade, remark = compute_grade(pct, settings.grading_rules)
    rank, class_tot = compute_class_rank(db, ex.id, st.class_id, st.id)
    pdf_bytes = generate_marks_card_pdf(
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        logo_path=settings.logo_path,
        signature_path=settings.director_signature_path,
        academic_year=settings.academic_year_label,
        exam_name=ex.name,
        exam_date=f"{ex.start_date.strftime('%d %b %Y')} - {ex.end_date.strftime('%d %b %Y')}",
        student_name=st.student_name,
        student_code=st.student_code,
        class_name=st.school_class.name if st.school_class else "",
        section=st.section,
        subjects=[
            {"subject": m.subject.name if m.subject else "", "max_marks": float(m.max_marks), "marks_obtained": float(m.marks_obtained), "grade": m.grade, "remarks": m.remarks or "-"}
            for m in marks
        ],
        total_max=total_max,
        total_obtained=total_obt,
        percentage=pct,
        overall_grade=grade,
        result_status="PASS" if pct >= 35 else "FAIL",
        teacher_remarks=remark,
        class_rank=rank,
        class_total_students=class_tot,
        examination_id=ex.id,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_MarksCard_{st.student_code}_Exam{ex.id}.pdf"'},
    )


@router.get("/fee-receipt/pdf")
def download_public_fee_receipt_pdf(token: str = Query(...), db: Session = Depends(get_db)):
    data = decode_signed_payload(token)
    pid = data.get("pid")
    pay = db.query(Payment).filter(Payment.id == pid, Payment.status == "VERIFIED").first()
    if not pay:
        raise HTTPException(status_code=404, detail="Verified fee receipt not found.")
    settings = get_or_create_settings(db)
    st = pay.student
    fee = pay.fee
    pdf_bytes = generate_fee_receipt_pdf(
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        address=settings.address,
        phone=settings.phone,
        logo_path=settings.logo_path,
        receipt_number=pay.receipt.receipt_number if pay.receipt else f"AKR-{pay.id:04d}",
        payment_date=pay.payment_date.strftime("%d %b %Y"),
        student_name=st.student_name,
        student_code=st.student_code,
        class_name=f"{st.school_class.name} ({st.section})" if st.school_class else "",
        parent_name=st.parent_name,
        payment_mode=pay.payment_mode,
        reference_number=pay.reference_number or "",
        amount_paid=float(pay.amount),
        total_fees=float(fee.total_fees),
        total_paid_to_date=float(fee.paid_amount),
        pending_amount=float(fee.pending_amount),
        remarks=pay.remarks or "",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_FeeReceipt_{st.student_code}_{pay.id}.pdf"'},
    )


@router.get("/salary-slip/pdf")
def download_public_salary_slip_pdf(token: str = Query(...), db: Session = Depends(get_db)):
    data = decode_signed_payload(token)
    sid = data.get("salid")
    payout = db.query(TeacherSalaryPayout).filter(TeacherSalaryPayout.id == sid, TeacherSalaryPayout.status == "PAID").first()
    if not payout or not payout.teacher:
        raise HTTPException(status_code=404, detail="Verified salary slip not found.")
    settings = get_or_create_settings(db)
    t = payout.teacher
    pdf_bytes = generate_salary_slip_pdf(
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        address=settings.address,
        phone=settings.phone,
        logo_path=settings.logo_path,
        slip_number=payout.slip_number or f"AKS-{payout.id:04d}",
        month_label=payout.month_label,
        paid_date=payout.paid_at.strftime("%d %b %Y") if payout.paid_at else date.today().strftime("%d %b %Y"),
        teacher_name=t.teacher_name,
        teacher_code=t.teacher_code,
        bank_account_holder=t.bank_account_holder or t.teacher_name,
        bank_name=t.bank_name or "-",
        bank_account_number=t.bank_account_number or "-",
        bank_ifsc=t.bank_ifsc or "-",
        upi_id=t.upi_id or "-",
        base_salary=float(payout.base_salary),
        bonus=float(payout.bonus),
        deductions=float(payout.deductions),
        net_amount=float(payout.net_amount),
        payment_mode=payout.payment_mode,
        transaction_reference=payout.transaction_reference or "PORTAL-PAYOUT",
        remarks=payout.remarks or "",
        director_name=settings.director_name,
        director_designation=settings.director_designation,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_SalarySlip_{t.teacher_code}_{payout.id}.pdf"'},
    )


@router.get("/verify-question-paper")
def verify_question_paper_qr(
    qp: int = Query(..., description="Question Paper ID"),
    code: Optional[str] = Query(None, description="Verification Hash Code"),
    db: Session = Depends(get_db),
):
    paper = db.query(QuestionPaper).filter(QuestionPaper.id == qp).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Question Paper ID not found or invalid verification QR code.")
    expected_hash = _doc_signature_hash(f"AKQP-{paper.id}|{paper.title}|{float(paper.total_marks)}")
    if code and code.strip().upper() != expected_hash.upper():
        raise HTTPException(status_code=400, detail="Verification hash code does not match official Question Paper record.")
    settings = get_or_create_settings(db)
    t_obj = db.query(Teacher).filter(Teacher.id == paper.teacher_id).first() if paper.teacher_id else None
    ist_submitted = paper.created_at.strftime("%d %b %Y %I:%M %p UTC")
    return {
        "verified": True,
        "paper_code": f"AKQP-{paper.id}",
        "title": paper.title,
        "class_name": f"{paper.school_class.name} ({paper.school_class.section})" if paper.school_class else "",
        "subject_name": paper.subject.name if paper.subject else "",
        "exam_name": paper.examination.name if paper.examination else paper.title,
        "teacher_name": t_obj.teacher_name if t_obj else "Faculty",
        "duration_minutes": paper.duration_minutes,
        "total_marks": float(paper.total_marks),
        "question_count": len(paper.questions),
        "submitted_at": paper.created_at.isoformat(),
        "submitted_at_label": ist_submitted,
        "signature_hash": expected_hash,
        "tuition_name": settings.tuition_name,
        "director_name": settings.director_name,
    }


def _extract_roll_code(text: str, history: Optional[list[dict]] = None) -> Optional[str]:
    m = re.search(r"\b(AK\d{2,}[A-Za-z]?)\b", text or "", flags=re.I)
    if m:
        return m.group(1).upper()
    if history:
        for item in reversed(history[-4:]):
            hm = re.search(r"\b(AK\d{2,}[A-Za-z]?)\b", str(item.get("text") or ""), flags=re.I)
            if hm:
                return hm.group(1).upper()
    return None


def _lookup_roll_result_text(db: Session, roll_code: str, settings) -> tuple[str, str, str]:
    """Return (context_block, en_reply, kn_reply) for an entered AK Roll Number."""
    st = _find_student_by_register_no(db, roll_code)
    if not st:
        en = (
            f"No active student record matched Roll Number **`{roll_code}`**.\n"
            "Check your AK ID (e.g., `AK001` or `AK001A`) and try again, or open **/results**."
        )
        kn = (
            f"ನೀವು ನಮೂದಿಸಿದ ರೋಲ್ ಸಂಖ್ಯೆ **`{roll_code}`** ಗೆ ಯಾವುದೇ ಸಕ್ರಿಯ ವಿದ್ಯಾರ್ಥಿ ದಾಖಲೆ ಕಂಡುಬಂದಿಲ್ಲ.\n"
            "ದಯವಿಟ್ಟು ಸರಿಯಾದ AK ಸಂಖ್ಯೆಯನ್ನು (ಉದಾ: `AK001`) ಪರಿಶೀಲಿಸಿ ಅಥವಾ **/results** ಪುಟವನ್ನು ನೋಡಿ."
        )
        return f"Roll lookup for {roll_code}: Not found.", en, kn

    cls_lbl = f"{st.school_class.name} ({st.section})" if st.school_class else st.section or "-"
    pub_marks = (
        db.query(Mark)
        .filter(Mark.student_id == st.id, Mark.status == "PUBLISHED")
        .order_by(Mark.examination_id.desc(), Mark.id.asc())
        .all()
    )
    if not pub_marks:
        en = (
            f"**Student Found:** {st.student_name} (`{st.student_code}`) — **{cls_lbl}**\n"
            "No published examination marks are available yet for this roll number. Please check after Admin result declaration on **/results**."
        )
        kn = (
            f"**ವಿದ್ಯಾರ್ಥಿ ವಿವರ:** {st.student_name} (`{st.student_code}`) — **{cls_lbl}**\n"
            "ಈ ರೋಲ್ ಸಂಖ್ಯೆಗೆ ಪ್ರಸ್ತುತ ಯಾವುದೇ ಪ್ರಕಟಿತ ಪರೀಕ್ಷಾ ಫಲಿತಾಂಶ ಲಭ್ಯವಿಲ್ಲ. ಆಡಳಿತ ಪ್ರಕಟಣೆಯ ನಂತರ **/results** ನಲ್ಲಿ ಪರಿಶೀಲಿಸಿ."
        )
        return f"Student {st.student_name} ({st.student_code}, {cls_lbl}): 0 published marks.", en, kn

    by_exam: dict[int, list[Mark]] = {}
    for mk in pub_marks:
        by_exam.setdefault(mk.examination_id, []).append(mk)

    latest_ex_id = next(iter(by_exam))
    ex = db.query(Examination).filter(Examination.id == latest_ex_id).first()
    ex_marks = by_exam[latest_ex_id]
    tot_obt = sum(float(m.marks_obtained) for m in ex_marks)
    tot_max = sum(float(m.max_marks) for m in ex_marks)
    pct = round((tot_obt / tot_max) * 100, 2) if tot_max else 0.0
    grade, remark = compute_grade(pct, settings.grading_rules)
    any_fail = any(float(m.marks_obtained) < round(float(m.max_marks) * 0.35) for m in ex_marks)
    status_str = result_division(pct, any_fail)
    rank, class_tot = compute_class_rank(db, latest_ex_id, st.class_id, st.id)

    subj_lines_en = "\n".join(
        f"  - **{m.subject.name if m.subject else 'Subject'}**: `{float(m.marks_obtained):g}/{float(m.max_marks):g}` (Grade: `{m.grade}`)"
        for m in ex_marks
    )
    ex_title = ex.name if ex else f"Exam #{latest_ex_id}"
    rank_line = f"Rank #{rank} of {class_tot}" if rank else "Ranked"
    en = (
        f"### Result Card — {st.student_name} (`{st.student_code}`)\n"
        f"**Class:** {cls_lbl} • **Exam:** {ex_title}\n"
        f"{subj_lines_en}\n"
        f"**Total:** `{tot_obt:g} / {tot_max:g}` (**{pct}%**) • **Grade:** `{grade}` • **Result:** **{status_str}** ({rank_line})\n"
        f"Download official signed PDF Marks Card on **/results** using Roll No. `{st.student_code}`."
    )
    kn = (
        f"### ಪರೀಕ್ಷಾ ಫಲಿತಾಂಶ — {st.student_name} (`{st.student_code}`)\n"
        f"**ತರಗತಿ:** {cls_lbl} • **ಪರೀಕ್ಷೆ:** {ex_title}\n"
        f"{subj_lines_en}\n"
        f"**ಒಟ್ಟು ಅಂಕಗಳು:** `{tot_obt:g} / {tot_max:g}` (**{pct}%**) • **ಶ್ರೇಣಿ:** `{grade}` • **ಸ್ಥಿತಿ:** **{status_str}**\n"
        f"ಅಧಿಕೃತ ಡಿಜಿಟಲ್ ಸಹಿ PDF ಅಂಕಪಟ್ಟಿಯನ್ನು **/results** ನಲ್ಲಿ ರೋಲ್ ಸಂಖ್ಯೆ `{st.student_code}` ಮೂಲಕ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ."
    )
    ctx = (
        f"Roll Result Lookup [{st.student_code} - {st.student_name}, {cls_lbl}, Exam {ex_title}]: "
        f"Total {tot_obt:g}/{tot_max:g} ({pct}%), Grade {grade}, Status {status_str}, {rank_line}. "
        "Subjects: " + "; ".join(f"{m.subject.name if m.subject else 'Subject'} {float(m.marks_obtained):g}/{float(m.max_marks):g}" for m in ex_marks)
    )
    return ctx, en, kn


def _build_directory_and_syllabus_context(db: Session, settings) -> dict:
    classes = db.query(SchoolClass).filter(SchoolClass.is_active == True).order_by(SchoolClass.grade_level.asc()).all()
    subjects = db.query(Subject).filter(Subject.is_active == True).order_by(Subject.name.asc()).all()
    teachers = db.query(Teacher).filter(Teacher.is_active == True).order_by(Teacher.teacher_name.asc()).all()
    staff_role = db.query(Role).filter(Role.name == "staff").first()
    staff_users = db.query(User).filter(User.role_id == staff_role.id, User.is_active == True).order_by(User.full_name.asc()).all() if staff_role else []
    admin_role = db.query(Role).filter(Role.name == "admin").first()
    admin_users = db.query(User).filter(User.role_id == admin_role.id, User.is_active == True).all() if admin_role else []
    quizzes = (
        db.query(QuestionPaper)
        .filter(QuestionPaper.is_online_test == True, QuestionPaper.quiz_link_enabled == True, QuestionPaper.share_code.isnot(None))
        .order_by(QuestionPaper.created_at.desc())
        .limit(8)
        .all()
    )

    teacher_lines = []
    for t in teachers:
        spec = t.specialization or "General Academic Faculty"
        qual = f", {t.qualification}" if t.qualification else ""
        assigns = [f"{a.school_class.name if a.school_class else ''} ({a.subject.name if a.subject else ''})" for a in (t.assignments or [])]
        assign_str = f" | Teaches: {', '.join(assigns)}" if assigns else ""
        teacher_lines.append(f"- **{t.teacher_name}** — {spec}{qual}{assign_str}")

    staff_lines = [
        f"- **{u.full_name}** — Authorized Exam & Fee Office Desk (`/login/staff`)"
        for u in staff_users
    ]
    admin_lines = [
        f"- **{settings.director_name}** — {settings.director_designation} • Office Ph: {settings.phone} • Email: {settings.email}"
    ]

    class_names = ", ".join(f"{c.name} ({c.section})" for c in classes)
    subj_names = ", ".join(f"{s.name} ({s.code})" for s in subjects)
    quiz_lines = [f"- **{q.title}** (`{q.share_code}`, {float(q.total_marks):g}M) -> `/quiz/{q.share_code}`" for q in quizzes]

    return {
        "teacher_lines": teacher_lines,
        "staff_lines": staff_lines,
        "admin_lines": admin_lines,
        "class_names": class_names,
        "subj_names": subj_names,
        "quiz_lines": quiz_lines,
    }


@router.post("/ai-assistant")
def ak_ai_assistant(
    payload: AiAssistantRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    settings = get_or_create_settings(db)
    q_text = payload.message.strip()
    q_lower = q_text.lower()
    req_lang = (payload.language or "auto").strip().lower()
    has_kannada_script = any("\u0c80" <= ch <= "\u0cff" for ch in q_text)
    if req_lang == "auto":
        if has_kannada_script or "kannada" in q_lower or "ಕನ್ನಡ" in q_text:
            target_lang = "kn"
        elif any(w in q_lower for w in ["both", "bilingual", "english and kannada"]):
            target_lang = "both"
        else:
            target_lang = "both"
    else:
        target_lang = req_lang if req_lang in {"en", "kn", "both"} else "both"

    directory = _build_directory_and_syllabus_context(db, settings)
    roll_code = _extract_roll_code(q_text, payload.history)
    roll_ctx, roll_en, roll_kn = _lookup_roll_result_text(db, roll_code, settings) if roll_code else ("", "", "")

    context_lines = [
        f"Institution: {settings.tuition_name} ({settings.tagline}), Director/Admin: {settings.director_name} ({settings.director_designation}), Phone: {settings.phone}, Email: {settings.email}, Address: {settings.address}, Academic Year: {settings.academic_year_label}.",
        f"Active Classes Taught: {directory['class_names'] or 'LKG, UKG, Class 1 to Class 10'}.",
        f"Active Subjects: {directory['subj_names'] or 'Mathematics, Science, English, Kannada, Social Studies'}.",
        "Portal Modules & Links: Public Results (`/results`), Overall Banner Marksheet (`/overall-marksheet`), Student Portal (`/login/student`), Parent Portal (`/login/parent`), Teacher Portal (`/login/teacher`), Staff Portal (`/login/staff`), Partner College (`/login/partner`), Admin Portal (`/login/admin`), Verification (`/verify`), AI Enquiry (`/enquiry`).",
        "Teachers Directory:\n" + ("\n".join(directory["teacher_lines"]) if directory["teacher_lines"] else "- Faculty registered on Teacher Portal"),
        "Staff Directory:\n" + ("\n".join(directory["staff_lines"]) if directory["staff_lines"] else "- Exam & Fee Desk Staff (`/login/staff`)"),
        "Admin Directory:\n" + "\n".join(directory["admin_lines"]),
        "Enabled Live Practice Quizzes:\n" + ("\n".join(directory["quiz_lines"]) if directory["quiz_lines"] else "- Interactive quizzes available via `/quiz/AKQZ-...`"),
    ]
    if roll_ctx:
        context_lines.append(roll_ctx)

    user_summary = ""
    if current_user and current_user.role:
        role = current_user.role.name
        context_lines.append(f"Signed-in user: {current_user.full_name} (role={role}, username={current_user.username}).")
        if role == "student" and current_user.student_profile:
            st = current_user.student_profile
            tot_att = db.query(Attendance).filter(Attendance.student_id == st.id).count()
            pres_att = db.query(Attendance).filter(Attendance.student_id == st.id, Attendance.status == "PRESENT").count()
            pct_att = round((pres_att / tot_att) * 100, 1) if tot_att else 0.0
            abs_rows = db.query(Attendance).filter(Attendance.student_id == st.id, Attendance.status == "ABSENT").order_by(Attendance.attendance_date.desc()).limit(5).all()
            abs_dates = ", ".join(a.attendance_date.isoformat() for a in abs_rows) or "None"
            pub_marks = db.query(Mark).filter(Mark.student_id == st.id, Mark.status == "PUBLISHED").order_by(Mark.examination_id.desc()).all()
            marks_str = "; ".join(
                f"{m.examination.name if m.examination else ''} - {m.subject.name if m.subject else ''}: {float(m.marks_obtained):g}/{float(m.max_marks):g} ({m.grade})"
                for m in pub_marks[:8]
            ) or "No published marks yet"
            user_summary = (
                f"Student {st.student_name} ({st.student_code}, {st.school_class.name if st.school_class else ''}): "
                f"Attendance {pct_att}% ({pres_att}/{tot_att} days), Absent dates: {abs_dates}. Published Marks: {marks_str}."
            )
            context_lines.append(user_summary)

    upcoming = (
        db.query(Examination)
        .filter(Examination.is_timetable_published == True, Examination.status != "CANCELLED", Examination.end_date >= date.today())
        .order_by(Examination.start_date.asc())
        .limit(4)
        .all()
    )
    if upcoming:
        ex_list = "; ".join(f"{e.name} ({e.school_class.name if e.school_class else ''}: {e.start_date} to {e.end_date})" for e in upcoming)
        context_lines.append(f"Upcoming published examinations: {ex_list}.")

    lang_directive = {
        "en": "Respond in clear, structured ChatGPT-style English using Markdown headings/bullets.",
        "kn": "Respond clearly in natural Kannada (ಕನ್ನಡ script).",
        "both": "Respond clearly in BOTH English AND Kannada (ಕನ್ನಡ) with two well-structured labeled sections: '**English:**' and '**ಕನ್ನಡ:**'.",
    }[target_lang]

    def _fmt_reply(en_text: str, kn_text: str, diagram: Optional[dict] = None, mode: str = "AKTP_GROUNDED") -> dict:
        if target_lang == "en":
            out = en_text
        elif target_lang == "kn":
            out = kn_text
        else:
            out = f"**English:**\n{en_text}\n\n**ಕನ್ನಡ:**\n{kn_text}"
        return {"reply": out, "diagram": diagram, "mode": mode, "language": target_lang}

    # Block private login credential leaks in public/non-admin AI chat BEFORE any LLM call
    is_admin_caller = bool(current_user and current_user.role and current_user.role.name == "admin")
    cred_keywords = ("credential", "password", "passcode", "username", "login id", "user id", "pin ", "download pin", "secret")
    if not is_admin_caller and (
        any(k in q_lower for k in cred_keywords)
        or (any(k in q_lower for k in ("all student", "all teacher", "all staff", "all partner", "all college")) and any(k in q_lower for k in ("login", "id", "account", "detail")))
    ):
        en_sec = (
            "### Protected Portal Credentials (Admin Access Only)\n"
            "Student, Teacher, Staff, and Partner College **Login IDs, Passwords & PINs** are strictly confidential and never shown on public AI chat.\n\n"
            "- **Admin Lookup & Sharing:** Log in to **Admin Portal (`/login/admin`) → Live Chat & Credentials Desk** to search/view accounts, generate reset passwords, and share directly with that person.\n"
            "- **Official Portal Login Pages:**\n"
            "  - Student: `https://aktp-backend-production.up.railway.app/login/student`\n"
            "  - Teacher: `https://aktp-backend-production.up.railway.app/login/teacher`\n"
            "  - Staff: `https://aktp-backend-production.up.railway.app/login/staff`\n"
            "  - Partner College: `https://aktp-backend-production.up.railway.app/login/partner`"
        )
        kn_sec = (
            "### ಗೌಪ್ಯ ಲಾಗಿನ್ ವಿವರಗಳು (ಆಡಳಿತಕ್ಕೆ ಮಾತ್ರ)\n"
            "ವಿದ್ಯಾರ್ಥಿ, ಶಿಕ್ಷಕ, ಸಿಬ್ಬಂದಿ ಮತ್ತು ಪಾಲುದಾರ ಕಾಲೇಜುಗಳ ಲಾಗಿನ್ ಐಡಿ ಮತ್ತು ಪಾಸ್‌ವರ್ಡ್‌ಗಳನ್ನು ಸಾರ್ವಜನಿಕ ಚಾಟ್‌ನಲ್ಲಿ ತೋರಿಸಲಾಗುವುದಿಲ್ಲ. "
            "ಅಧಿಕೃತ ವಿವರಗಳಿಗಾಗಿ **Admin Portal (`/login/admin`)** ಬಳಸಿ."
        )
        return _fmt_reply(en_sec, kn_sec)

    sys_prompt = (
        f"You are AKTP AI Help Bot — a smart ChatGPT-style Institutional & Academic Assistant for {settings.tuition_name} (Director: {settings.director_name}). "
        f"{lang_directive}\n"
        "Capabilities & Rules:\n"
        "1. If an AK Roll Number (like AK001) appears, display that student's exact verified exam result & marks from the context cleanly (never invent scores).\n"
        "2. If asked about Teachers, Staff, or Admin details, list the exact live directory details from the context (never expose passwords).\n"
        "3. Act like ChatGPT for ANY question (academics from LKG/UKG through Class 10, math calculations, coding, science, general knowledge, history, writing): give clear headings, formulas, solved examples, and study steps.\n"
        "4. DIAGRAM GENERATION: Whenever the user asks for a diagram, flowchart, visual, OR a visual science/math topic helps (photosynthesis, water cycle, cell, electric circuit, atom, reflection, pythagoras, circle, fractions, clock, number_line, or any custom flowchart), append ONE JSON block at the very end:\n"
        '<diagram>{"kind":"photosynthesis|water_cycle|circuit|pythagoras|circle|atom|cell|reflection|fractions|clock|number_line|flowchart","title":"Short Diagram Title","nodes":[{"step":"Step 1","detail":"Short label"}]}</diagram>\n'
        "5. Answer portal queries (results `/results`, overall marksheet `/overall-marksheet`, quizzes, fees, attendance, timetables, login links `/login/teacher`, `/login/staff`, `/login/student`, `/login/parent`) accurately.\n\n"
        "=== LIVE INSTITUTION CONTEXT ===\n"
        + "\n".join(context_lines)
    )
    live_txt, live_mode = call_live_llm(
        settings,
        sys_prompt=sys_prompt,
        history=payload.history or [],
        user_prompt=q_text,
    )
    if live_txt:
        clean_txt, parsed_diag = extract_diagram_block(live_txt)
        if not parsed_diag:
            parsed_diag = infer_diagram_for_topic(q_text)
        return {"reply": clean_txt, "diagram": parsed_diag, "mode": live_mode or "CHATGPT_LIVE", "language": target_lang}

    # Explicit AK Roll Number entered -> immediate live DB scorecard reply
    if roll_code and roll_en:
        return _fmt_reply(roll_en, roll_kn)

    # Teacher / Staff / Admin directory request
    if any(w in q_lower for w in ["teacher", "faculty", "sir", "madam", "staff", "admin", "director", "principal", "contact detail", "who teaches", "hod"]) or any(w in q_text for w in ["ಶಿಕ್ಷಕ", "ಸಿಬ್ಬಂದಿ", "ನಿರ್ದೇಶಕ"]):
        t_block = "\n".join(directory["teacher_lines"]) if directory["teacher_lines"] else "- Faculty registered on Teacher Portal (`/login/teacher`)"
        s_block = "\n".join(directory["staff_lines"]) if directory["staff_lines"] else "- Exam & Fee Office Staff (`/login/staff`)"
        a_block = "\n".join(directory["admin_lines"])
        en = (
            f"### {settings.tuition_name} — Admin, Teachers & Staff Directory\n"
            f"**Administrator / Controller of Examinations:**\n{a_block}\n\n"
            f"**Faculty & Teachers (`/login/teacher`):**\n{t_block}\n\n"
            f"**Authorized Office Staff (`/login/staff`):**\n{s_block}\n\n"
            f"**Address:** {settings.address}"
        )
        kn = (
            f"### {settings.tuition_name} — ಆಡಳಿತ, ಶಿಕ್ಷಕರು ಮತ್ತು ಸಿಬ್ಬಂದಿ ವಿವರಗಳು\n"
            f"**ನಿರ್ದೇಶಕರು / ಪರೀಕ್ಷಾ ನಿಯಂತ್ರಕರು (`/login/admin`):**\n{a_block}\n\n"
            f"**ಶಿಕ್ಷಕ ವೃಂದ (`/login/teacher`):**\n{t_block}\n\n"
            f"**ಕಚೇರಿ ಸಿಬ್ಬಂದಿ (`/login/staff`):**\n{s_block}"
        )
        return _fmt_reply(en, kn)

    # Real-time Math & Algebra Solver (arithmetic, %, linear & quadratic equations)
    math_ans = solve_math_query(q_text)
    if math_ans:
        return _fmt_reply(math_ans[0], math_ans[1], diagram=math_ans[2], mode="AKTP_MATH_SOLVER")

    # Subject & Visual Diagram Knowledge Engine (before generic syllabus overview unless explicitly asking for overall syllabus list)
    wants_overall_syllabus = any(w in q_lower for w in ["syllabus", "portion", "curriculum", "subjects taught"]) and not infer_diagram_for_topic(q_text)
    if not wants_overall_syllabus:
        subj_ans = build_subject_answer(q_text)
        if subj_ans:
            return _fmt_reply(subj_ans[0], subj_ans[1], diagram=subj_ans[2])

    # Syllabus, Class Topics, Quiz & Academic Study Help
    if any(w in q_lower for w in ["syllabus", "subject", "chapter", "topic", "lkg", "ukg", "nursery", "class ", "1st", "2nd", "10th", "math", "science", "physics", "chemistry", "biology", "english", "social", "kannada", "hindi", "quiz", "portion", "study"]) or any(w in q_text for w in ["ಪಠ್ಯಕ್ರಮ", "ವಿಷಯ", "ಪಾಠ", "ಕ್ವಿಜ್"]):
        qz_block = "\n".join(directory["quiz_lines"]) if directory["quiz_lines"] else "- Active quizzes accessible via your Teacher's shared `/quiz/AKQZ-...` link."
        en = (
            f"### {settings.tuition_name} — Syllabus & Academic Guide ({settings.academic_year_label})\n"
            f"**Active Classes:** {directory['class_names']}\n"
            f"**Portal Subjects:** {directory['subj_names']}\n\n"
            "**Structured Syllabus Coverage:**\n"
            "- **LKG / UKG:** Alphabet phonics (A–Z), Tracing patterns, Picture Counting (1–100), Odd-One-Out, Shapes/Colors, Rhymes & Environmental Awareness.\n"
            "- **Classes 1–5 (Primary):** Number operations, Time/Clock reading, Fractions & Geometry, Grammar & Reading Comprehension, General Science, Social Discovery & Kannada.\n"
            "- **Classes 6–8 (Middle School):** Algebra, Integers & Mensuration, Physics/Chemistry/Biology fundamentals, History, Civics, Geography & Grammar.\n"
            "- **Classes 9–10 (Board Prep):** Real Numbers, Quadratic Equations, Trigonometry, Triangles & Statistics, Chemical Reactions, Electricity & Magnetism, Life Processes, Board-level Writing & Social Science.\n\n"
            f"**Live Online Quizzes:**\n{qz_block}\n"
            "*(Ask any specific chapter or topic question — e.g. 'Explain Quadratic Formula' or 'Enter AK001 for instant result'.)*"
        )
        kn = (
            f"### {settings.tuition_name} — ಪಠ್ಯಕ್ರಮ ಮತ್ತು ಶೈಕ್ಷಣಿಕ ಮಾರ್ಗದರ್ಶಿ ({settings.academic_year_label})\n"
            f"**ಲಭ್ಯ ತರಗತಿಗಳು:** {directory['class_names']}\n"
            f"**ವಿಷಯಗಳು:** {directory['subj_names']}\n\n"
            "- **LKG / UKG:** ಅಕ್ಷರ ಅಭ್ಯಾಸ, ಚಿತ್ರ ಎಣಿಕೆ, ಆಕಾರಗಳು ಮತ್ತು ಚಟುವಟಿಕೆ ಆಧಾರಿತ ಕಲಿಕೆ.\n"
            "- **1–5ನೇ ತರಗತಿ:** ಗಣಿತ ಮೂಲಾಂಶಗಳು, ಸಮಯ, ಭಿನ್ನರಾಶಿ, ವಿಜ್ಞಾನ, ಇಂಗ್ಲಿಷ್ ಮತ್ತು ಕನ್ನಡ.\n"
            "- **6–10ನೇ ತರಗತಿ:** ಬೀಜಗಣಿತ, ತ್ರಿಕೋನಮಿತಿ, ಭೌತಶಾಸ್ತ್ರ, ರಸಾಯನಶಾಸ್ತ್ರ, ಜೀವಶಾಸ್ತ್ರ, ಸಮಾಜ ವಿಜ್ಞಾನ ಮತ್ತು ಬೋರ್ಡ್ ಪರೀಕ್ಷಾ ಸಿದ್ಧತೆ."
        )
        return _fmt_reply(en, kn)

    if any(w in q_lower for w in ["result", "mark", "marks card", "rank", "download", "score", "roll"]) or any(w in q_text for w in ["ಫಲಿತಾಂಶ", "ಅಂಕ", "ರಿಸಲ್ಟ್"]):
        en = (
            "Enter your **AK Roll Number** right here (for example, type **`AK001`**) to view your marks immediately, "
            "or download your digitally signed Marks Card PDF at **/results** (`/overall-marksheet` for complete class marksheet)."
        )
        kn = (
            "ನಿಮ್ಮ **AK ರೋಲ್ ಸಂಖ್ಯೆಯನ್ನು** (ಉದಾ: **`AK001`**) ಇಲ್ಲಿಯೇ ನಮೂದಿಸಿದರೆ ತಕ್ಷಣ ಅಂಕಗಳನ್ನು ತೋರಿಸಲಾಗುತ್ತದೆ, "
            "ಅಥವಾ ಅಧಿಕೃತ PDF ಅಂಕಪಟ್ಟಿಯನ್ನು **/results** ನಲ್ಲಿ ಡೌನ್‌ಲೋಡ್ ಮಾಡಿ."
        )
        if user_summary:
            en = f"{user_summary}\n\n{en}"
        return _fmt_reply(en, kn)

    if any(w in q_lower for w in ["fee", "receipt", "pay", "payment"]) or any(w in q_text for w in ["ಶುಲ್ಕ", "ಫೀಸ್", "ರಸೀದಿ"]):
        en = "Student fee payments are collected by Staff or Teachers, verified on the portal, and official PDF Fee Receipts with verification QR codes are sent directly to your registered WhatsApp / SMS number."
        kn = "ವಿದ್ಯಾರ್ಥಿಗಳ ಶುಲ್ಕವನ್ನು ಸಿಬ್ಬಂದಿ (Staff) ಅಥವಾ ಶಿಕ್ಷಕರು ದಾಖಲಿಸುತ್ತಾರೆ ಮತ್ತು ಅಧಿಕೃತ PDF ಶುಲ್ಕ ರಸೀದಿಯನ್ನು ನೋಂದಾಯಿತ WhatsApp / SMS ಸಂಖ್ಯೆಗೆ ನೇರವಾಗಿ ಕಳುಹಿಸಲಾಗುತ್ತದೆ."
        return _fmt_reply(en, kn)

    if any(w in q_lower for w in ["attend", "absent", "present"]) or any(w in q_text for w in ["ಹಾಜರಾತಿ", "ಗೈರು"]):
        en = user_summary or "Students and Parents can view Attendance % and Absent-only dates inside the Student Portal or Parent Portal (Parent login uses phone number). Absent alerts are sent directly to registered numbers."
        kn = "ವಿದ್ಯಾರ್ಥಿಗಳು ಮತ್ತು ಪೋಷಕರು Student ಅಥವಾ Parent ಪೋರ್ಟಲ್‌ನಲ್ಲಿ ಹಾಜರಾತಿ ಶೇಕಡಾವಾರು ಮತ್ತು ಗೈರು ಹಾಜರಾದ ದಿನಾಂಕಗಳನ್ನು ನೋಡಬಹುದು. ವಿದ್ಯಾರ್ಥಿ ಗೈರುಹಾಜರಾದರೆ ನೋಂದಾಯಿತ ಸಂಖ್ಯೆಗೆ ತಕ್ಷಣ ಸಂದೇಶ ಕಳುಹಿಸಲಾಗುತ್ತದೆ."
        return _fmt_reply(en, kn)

    if any(w in q_lower for w in ["exam", "timetable", "schedule", "date", "question paper"]) or any(w in q_text for w in ["ಪರೀಕ್ಷೆ", "ವೇಳಾಪಟ್ಟಿ", "ಪ್ರಶ್ನೆಪತ್ರಿಕೆ"]):
        if upcoming:
            ex_lines = "\n".join(f"- **{e.name}** ({e.school_class.name if e.school_class else ''}): {e.start_date} to {e.end_date}" for e in upcoming)
            en = f"Upcoming published examinations:\n{ex_lines}"
            kn = f"ಮುಂಬರುವ ಪ್ರಕಟಿತ ಪರೀಕ್ಷಾ ವೇಳಾಪಟ್ಟಿ:\n{ex_lines}"
        else:
            en = "No upcoming examination timetables are currently published. Check the Notices or Exam Timetables section."
            kn = "ಪ್ರಸ್ತುತ ಯಾವುದೇ ಹೊಸ ಪರೀಕ್ಷಾ ವೇಳಾಪಟ್ಟಿ ಪ್ರಕಟವಾಗಿಲ್ಲ. ದಯವಿಟ್ಟು ಪ್ರಕಟಣೆಗಳು (Notices) ವಿಭಾಗವನ್ನು ಪರಿಶೀಲಿಸಿ."
        return _fmt_reply(en, kn)

    if any(w in q_lower for w in ["contact", "phone", "akash", "email", "address", "admission", "join"]) or any(w in q_text for w in ["ಸಂಪರ್ಕ", "ಪ್ರವೇಶ", "ದಾಖಲಾತಿ", "ಫೋನ್"]):
        en = f"**{settings.tuition_name}** (LKG, UKG & Classes 1–10) is led by **{settings.director_name}** ({settings.director_designation}). Phone: **{settings.phone}** • Email: **{settings.email}** • Address: {settings.address}."
        kn = f"**{settings.tuition_name}** (LKG, UKG ಮತ್ತು 1–10ನೇ ತರಗತಿ) ಸಂಸ್ಥೆಯ ನಿರ್ದೇಶಕರು **{settings.director_name}**. ಸಂಪರ್ಕ ಸಂಖ್ಯೆ: **{settings.phone}** • ಇಮೇಲ್: **{settings.email}** • ವಿಳಾಸ: {settings.address}."
        return _fmt_reply(en, kn)

    if any(w in q_lower for w in ["signup", "sign up", "register", "login", "password", "otp", "portal"]) or any(w in q_text for w in ["ಲಾಗಿನ್", "ಪಾಸ್‌ವರ್ಡ್", "ನೋಂದಣಿ"]):
        en = (
            "**AKTP Portal Access Guide:**\n"
            "• **Results (`/results`):** AK Reg No (`AK001A`) + Captcha or Mobile OTP.\n"
            "• **Student Portal (`/login/student`)** & **Parent Portal (`/login/parent`)**.\n"
            "• **Teacher Portal (`/login/teacher`):** Teachers & Valuation Cover Sheets.\n"
            "• **Staff (`/login/staff`), Partner College (`/login/partner`), & Admin (`/login/admin`).**"
        )
        kn = (
            "**AKTP ಪೋರ್ಟಲ್ ಬಳಕೆ ಮಾರ್ಗದರ್ಶಿ:**\n"
            "• **ಫಲಿತಾಂಶ (`/results`):** ನೋಂದಣಿ ಸಂಖ್ಯೆ (`AK001A`) + ಕ್ಯಾಪ್ಚಾ ಅಥವಾ ಮೊಬೈಲ್ OTP ಮೂಲಕ.\n"
            "• **ವಿದ್ಯಾರ್ಥಿ (`/login/student`), ಪೋಷಕರು (`/login/parent`), ಶಿಕ್ಷಕರು (`/login/teacher`), ಸಿಬ್ಬಂದಿ (`/login/staff`) ಮತ್ತು ಆಡಳಿತ (`/login/admin`).**"
        )
        return _fmt_reply(en, kn)

    # Open-ended ChatGPT-like General Knowledge via live Wikipedia Search + Summary API
    wiki_ans = lookup_wikipedia_answer(q_text)
    if wiki_ans:
        return _fmt_reply(wiki_ans[0], wiki_ans[1], diagram=wiki_ans[2], mode="WIKI_KNOWLEDGE")

    fallback_ans = build_generic_study_fallback(q_text)
    if fallback_ans:
        return _fmt_reply(fallback_ans[0], fallback_ans[1], diagram=fallback_ans[2])

    return _fmt_reply(
        (
            f"Welcome to **{settings.tuition_name} AI Help Bot** (LKG, UKG & Classes 1–10).\n"
            "You can ask anything like ChatGPT:\n"
            "• Type an **AK Roll Number** (e.g. `AK001`) to see instant published exam results\n"
            "• Solve Math & Equations (`Solve 2x + 5 = 15`, `x^2 - 7x + 12 = 0`, `15% of 200`)\n"
            "• Ask any **Science, History, General Knowledge, or Diagram** question (e.g. `Explain Black hole`, `Draw Photosynthesis`)\n"
            "• Ask for **Teacher, Staff & Admin Details** or **Syllabus, Fees, Live Quizzes & Admissions**"
        ),
        (
            f"**{settings.tuition_name} AI ಸಹಾಯಕ ಬೋಟ್‌ಗೆ** ಸ್ವಾಗತ (LKG, UKG ಮತ್ತು 1–10ನೇ ತರಗತಿ).\n"
            "• ನಿಮ್ಮ **AK ರೋಲ್ ಸಂಖ್ಯೆ** (ಉದಾ: `AK001`) ನಮೂದಿಸಿ ತಕ್ಷಣ ಫಲಿತಾಂಶ ನೋಡಿ\n"
            "• **ಗಣಿತ ಸಮಸ್ಯೆಗಳು, ವಿಜ್ಞಾನ, ಸಾಮಾನ್ಯ ಜ್ಞಾನ ಮತ್ತು ಪಠ್ಯಕ್ರಮ** ಕುರಿತು ಏನನ್ನಾದರೂ ಕೇಳಿ\n"
            f"• **ಶಿಕ್ಷಕರು, ಸಿಬ್ಬಂದಿ ಮತ್ತು ನಿರ್ದೇಶಕರ ಮಾಹಿತಿ** ಪಡೆಯಿರಿ (**{settings.phone}**)"
        ),
    )


@router.get("/results/revaluations")
def list_public_result_revaluations(token: str = Query(...), db: Session = Depends(get_db)):
    data = decode_signed_payload(token)
    sid = data.get("sid")
    eid = data.get("eid") or data.get("exid")
    if not sid or not eid:
        raise HTTPException(status_code=400, detail="Invalid result verification token.")
    return list_revaluations_serialized(db, student_id=int(sid), examination_id=int(eid))


@router.post("/results/revaluation")
def submit_public_result_revaluation(payload: PublicRevaluationCreateRequest, db: Session = Depends(get_db)):
    data = decode_signed_payload(payload.token)
    sid = data.get("sid")
    eid = data.get("eid") or data.get("exid")
    if not sid or not eid:
        raise HTTPException(status_code=400, detail="Invalid or expired result token. Please look up your result again.")
    st = db.query(Student).filter(Student.id == int(sid), Student.is_active == True).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")
    item = create_revaluation_request_record(
        db,
        student=st,
        examination_id=int(eid),
        subject_id=payload.subject_id,
        subject_name=payload.subject_name,
        request_type=payload.request_type,
        expected_marks=payload.expected_marks,
        reason=payload.reason,
    )
    return {
        "item": item,
        "message": f"{item['request_type'].replace('_', ' ').title()} request submitted (#{item['id']}). Teacher/Staff/Admin will review it shortly.",
    }


@router.get("/quiz/{share_code}")
def get_public_quiz_info(share_code: str, db: Session = Depends(get_db)):
    qp = (
        db.query(QuestionPaper)
        .filter(func.upper(QuestionPaper.share_code) == share_code.strip().upper())
        .first()
    )
    if not qp or not qp.is_published or not getattr(qp, "quiz_link_enabled", True):
        raise HTTPException(status_code=404, detail="Quiz link is inactive or not found. Ask your Teacher to enable the quiz link.")
    settings = get_or_create_settings(db)
    return {
        "id": qp.id,
        "share_code": qp.share_code,
        "title": qp.title,
        "class_id": qp.class_id,
        "class_name": f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
        "subject_name": qp.subject.name if qp.subject else "",
        "duration_minutes": qp.duration_minutes,
        "total_marks": float(qp.total_marks),
        "question_count": len(qp.questions),
        "instructions": qp.instructions,
        "tuition_name": settings.tuition_name,
    }


@router.get("/overall-marksheet")
def get_public_overall_marksheet(
    examination_id: Optional[int] = None,
    class_id: Optional[int] = None,
    include_pending: bool = True,
    db: Session = Depends(get_db),
):
    payload = build_overall_marksheet_payload(
        db,
        examination_id=examination_id,
        class_id=class_id,
        include_pending=include_pending,
    )
    exams = [
        {"id": ex.id, "name": ex.name, "class_name": f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else ""}
        for ex in db.query(Examination).order_by(Examination.id.desc()).all()
    ]
    classes = [
        {"id": c.id, "name": f"{c.name} ({c.section})"}
        for c in db.query(SchoolClass).filter(SchoolClass.is_active == True).order_by(SchoolClass.grade_level).all()
    ]
    qs = []
    if examination_id:
        qs.append(f"examination_id={examination_id}")
    if class_id:
        qs.append(f"class_id={class_id}")
    qs.append(f"include_pending={'true' if include_pending else 'false'}")
    pdf_path = f"/api/public/overall-marksheet/pdf?{'&'.join(qs)}"
    return {
        **payload,
        "exams": exams,
        "classes": classes,
        "pdf_url": pdf_path,
    }


@router.get("/overall-marksheet/pdf")
def download_public_overall_marksheet_pdf(
    examination_id: Optional[int] = None,
    class_id: Optional[int] = None,
    include_pending: bool = True,
    db: Session = Depends(get_db),
):
    settings = get_or_create_settings(db)
    payload = build_overall_marksheet_payload(
        db,
        examination_id=examination_id,
        class_id=class_id,
        include_pending=include_pending,
    )
    ex_title = "CONSOLIDATED OVERALL MARK SHEET BANNER"
    if examination_id:
        ex_obj = db.query(Examination).filter(Examination.id == examination_id).first()
        if ex_obj:
            ex_title = f"{ex_obj.name.upper()} — OVERALL MARK SHEET"
    cls_sub = "All Classes"
    if class_id:
        c_obj = db.query(SchoolClass).filter(SchoolClass.id == class_id).first()
        if c_obj:
            cls_sub = f"{c_obj.name} ({c_obj.section})"
    pdf_bytes = generate_overall_result_sheet_pdf(
        title=ex_title,
        subtitle=f"{cls_sub}  •  Generated {datetime.utcnow().strftime('%d %b %Y')}",
        entries=payload["rows"],
        subject_columns=payload["subject_columns"],
        logo_path=settings.logo_path,
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        signature_path=settings.director_signature_path,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'inline; filename="AK_Tuition_Overall_Marksheet_Poster.pdf"'},
    )
