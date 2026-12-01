import secrets
import string
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import InstitutionSetting, Student

DEFAULT_GRADING_RULES = [
    {"min_pct": 90, "grade": "A+", "remark": "Outstanding"},
    {"min_pct": 80, "grade": "A", "remark": "Excellent"},
    {"min_pct": 70, "grade": "B+", "remark": "Very Good"},
    {"min_pct": 60, "grade": "B", "remark": "Good"},
    {"min_pct": 50, "grade": "C", "remark": "Satisfactory"},
    {"min_pct": 35, "grade": "D", "remark": "Pass"},
    {"min_pct": 0, "grade": "F", "remark": "Needs Improvement"},
]

DEFAULT_NOTIFICATION_TEMPLATES = {
    "RESULT": (
        "Dear Parent, your child {student_name} has received {marks_obtained}/{max_marks} "
        "in {exam_name} – {subject_name}. Percentage: {percentage}%. The official result is now "
        "published. Please log in to the AK Tuition Parent Portal to download the marks card. – AK Tuition"
    ),
    "EXAM_TIMETABLE": (
        "Dear Parent, the examination timetable for {exam_name} (Class {class_name}) has been published. "
        "Exams begin on {start_date}. Please check the AK Tuition Parent Portal. – AK Tuition"
    ),
    "ATTENDANCE_ALERT": (
        "Dear Parent, your child {student_name} ({student_code}) was marked ABSENT on {date}. "
        "Current attendance: {percentage}%. – AK Tuition"
    ),
    "FEE_REMINDER": (
        "Dear Parent, a tuition fee balance of Rs. {pending_amount} is pending for {student_name} ({student_code}). "
        "Kindly clear the dues at your earliest convenience. – AK Tuition"
    ),
}


def get_or_create_settings(db: Session) -> InstitutionSetting:
    settings = db.query(InstitutionSetting).first()
    if not settings:
        settings = InstitutionSetting(
            tuition_name="AK TUITION",
            tagline="Learn • Practise • Achieve",
            director_name="G. Akash, B.E.",
            director_designation="Director, AK Tuition",
            logo_path="/assets/ak-tuition-logo.png",
            phone="+91 72042 09785",
            email="akashgakash140@gmail.com",
            address="AK Tuition Campus, Bengaluru, Karnataka, India",
            academic_year_label="2026-2027",
            grading_rules=DEFAULT_GRADING_RULES,
            attendance_min_percentage=75.00,
            exam_settings={"passing_percentage": 35, "allow_practice_auto_eval": True},
            sms_provider="MSG91",
            sms_enabled=False,
            whatsapp_enabled=False,
            notification_templates=DEFAULT_NOTIFICATION_TEMPLATES,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def compute_grade(percentage: float, grading_rules: Optional[list] = None) -> tuple[str, str]:
    rules = grading_rules or DEFAULT_GRADING_RULES
    sorted_rules = sorted(rules, key=lambda r: float(r.get("min_pct", 0)), reverse=True)
    for rule in sorted_rules:
        if percentage >= float(rule.get("min_pct", 0)):
            return rule.get("grade", "D"), rule.get("remark", "Pass")
    return "F", "Needs Improvement"


def generate_next_student_code(db: Session) -> str:
    codes = db.query(Student.student_code).all()
    max_num = 0
    for (code,) in codes:
        if code and code.upper().startswith("AK"):
            suffix = code[2:]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"AK{max_num + 1:03d}"


def generate_unique_password(prefix: str = "AK") -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"
    digits = "".join(secrets.choice(string.digits) for _ in range(4))
    suffix = "".join(secrets.choice(alphabet) for _ in range(4))
    return f"{prefix}@{digits}{suffix}"


def compute_class_rank(db: Session, examination_id: int, class_id: int, student_id: int) -> tuple[Optional[int], int]:
    from app.models import Mark, Student

    rows = (
        db.query(Mark.student_id, func.sum(Mark.marks_obtained).label("total_marks"))
        .join(Student, Student.id == Mark.student_id)
        .filter(
            Mark.examination_id == examination_id,
            Mark.status == "PUBLISHED",
            Student.class_id == class_id,
        )
        .group_by(Mark.student_id)
        .order_by(func.sum(Mark.marks_obtained).desc())
        .all()
    )
    if not rows:
        return None, 0
    total_students = len(rows)
    rank = 0
    prev_score = None
    for idx, (sid, score) in enumerate(rows, start=1):
        val = float(score or 0)
        if prev_score is None or val < prev_score:
            rank = idx
            prev_score = val
        if sid == student_id:
            return rank, total_students
    return None, total_students


def serialize_revaluation_request(r) -> dict:
    st = r.student
    ex = r.examination
    sb = r.subject
    mk = r.mark
    return {
        "id": r.id,
        "student_id": r.student_id,
        "student_code": st.student_code if st else "",
        "student_name": st.student_name if st else "",
        "class_name": f"{st.school_class.name} ({st.section})" if st and st.school_class else "",
        "examination_id": r.examination_id,
        "exam_name": ex.name if ex else "",
        "subject_id": r.subject_id,
        "subject_name": sb.name if sb else "All Subjects / Overall",
        "mark_id": r.mark_id,
        "request_type": r.request_type,
        "current_marks": float(r.current_marks) if r.current_marks is not None else None,
        "max_marks": float(mk.max_marks) if mk else None,
        "expected_marks": float(r.expected_marks) if r.expected_marks is not None else None,
        "updated_marks": float(r.updated_marks) if r.updated_marks is not None else None,
        "reason": r.reason,
        "status": r.status,
        "reviewer_remarks": r.reviewer_remarks,
        "reviewed_by_name": r.reviewed_by.full_name if r.reviewed_by else None,
        "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
        "scanned_copy_path": getattr(r, "scanned_copy_path", None),
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


def create_revaluation_request_record(
    db: Session,
    *,
    student: Student,
    examination_id: int,
    subject_id: Optional[int],
    subject_name: Optional[str],
    request_type: str,
    expected_marks: Optional[float],
    reason: str,
) -> dict:
    from fastapi import HTTPException
    from app.models import Examination, Mark, RevaluationRequest, Subject
    from app.services.notifications import dispatch_group_workflow_event

    ex = db.query(Examination).filter(Examination.id == examination_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Examination not found.")

    rtype = (request_type or "REVALUATION").strip().upper().replace("-", "_").replace(" ", "_")
    if rtype not in {"REVALUATION", "RE_TOTALLING", "RE_ENTRY", "SCANNED_COPY"}:
        raise HTTPException(status_code=400, detail="Request type must be REVALUATION, RE_TOTALLING, RE_ENTRY, or SCANNED_COPY.")

    resolved_subj_id = subject_id
    if not resolved_subj_id and subject_name:
        sb = db.query(Subject).filter(func.lower(Subject.name) == subject_name.strip().lower()).first()
        if sb:
            resolved_subj_id = sb.id

    mark_q = db.query(Mark).filter(Mark.student_id == student.id, Mark.examination_id == ex.id)
    if resolved_subj_id:
        mark_q = mark_q.filter(Mark.subject_id == resolved_subj_id)
    mark_obj = mark_q.first()

    dup_q = db.query(RevaluationRequest).filter(
        RevaluationRequest.student_id == student.id,
        RevaluationRequest.examination_id == ex.id,
        RevaluationRequest.request_type == rtype,
        RevaluationRequest.status == "PENDING",
    )
    if resolved_subj_id:
        dup_q = dup_q.filter(RevaluationRequest.subject_id == resolved_subj_id)
    else:
        dup_q = dup_q.filter(RevaluationRequest.subject_id.is_(None))
    if dup_q.first():
        raise HTTPException(status_code=409, detail="A pending request already exists for this subject and examination.")

    cur_m = float(mark_obj.marks_obtained) if mark_obj else None
    req_row = RevaluationRequest(
        student_id=student.id,
        examination_id=ex.id,
        subject_id=resolved_subj_id,
        mark_id=mark_obj.id if mark_obj else None,
        request_type=rtype,
        current_marks=cur_m,
        expected_marks=expected_marks,
        reason=reason.strip(),
        status="PENDING",
    )
    db.add(req_row)
    db.flush()

    subj_lbl = mark_obj.subject.name if (mark_obj and mark_obj.subject) else (subject_name or "Subject")
    dispatch_group_workflow_event(
        db,
        event_type="REVALUATION_REQUESTED",
        title=f"Marks {rtype.replace('_', ' ').title()} Request",
        message=f"{student.student_name} ({student.student_code}) raised {rtype} for {ex.name} — {subj_lbl}. Reason: {reason.strip()[:120]}",
        entity_id=str(req_row.id),
    )
    db.commit()
    db.refresh(req_row)
    return serialize_revaluation_request(req_row)


def list_revaluations_serialized(db: Session, *, student_id: Optional[int] = None, examination_id: Optional[int] = None) -> list[dict]:
    from app.models import RevaluationRequest

    q = db.query(RevaluationRequest)
    if student_id:
        q = q.filter(RevaluationRequest.student_id == student_id)
    if examination_id:
        q = q.filter(RevaluationRequest.examination_id == examination_id)
    rows = q.order_by(RevaluationRequest.created_at.desc(), RevaluationRequest.id.desc()).limit(200).all()
    return [serialize_revaluation_request(r) for r in rows]


def process_revaluation_review(
    db: Session,
    *,
    req_id: int,
    action: str,
    updated_marks: Optional[float],
    reviewer_remarks: Optional[str],
    send_notifications: bool,
    reviewer_user,
    request=None,
) -> dict:
    from datetime import datetime
    from fastapi import HTTPException
    from app.models import RevaluationRequest
    from app.security import log_audit
    from app.services.notifications import build_direct_links, dispatch_group_workflow_event, send_notification

    req_row = db.query(RevaluationRequest).filter(RevaluationRequest.id == req_id).first()
    if not req_row:
        raise HTTPException(status_code=404, detail="Revaluation / Re-Entry request not found.")
    act = (action or "").strip().upper()
    if act not in {"APPROVE", "REJECT"}:
        raise HTTPException(status_code=400, detail="Action must be APPROVE or REJECT.")

    settings = get_or_create_settings(db)
    req_row.reviewed_by_user_id = reviewer_user.id
    req_row.reviewed_at = datetime.utcnow()
    req_row.reviewer_remarks = (reviewer_remarks or "").strip() or None

    st = req_row.student
    ex = req_row.examination
    if act == "REJECT":
        req_row.status = "REJECTED"
        log_audit(db, reviewer_user.id, "REJECT_REVALUATION", "revaluation", str(req_row.id), {"student": st.student_code if st else ""}, request)
        db.commit()
        db.refresh(req_row)
        return {"item": serialize_revaluation_request(req_row), "message": "Request reviewed and marked REJECTED."}

    # APPROVE
    if updated_marks is not None and req_row.mark:
        mk = req_row.mark
        max_m = float(mk.max_marks)
        if updated_marks < 0 or updated_marks > max_m:
            raise HTTPException(status_code=400, detail=f"Updated marks ({updated_marks}) must be between 0 and {max_m}.")
        mk.marks_obtained = updated_marks
        pct = (updated_marks / max_m) * 100 if max_m else 0.0
        grade, auto_rem = compute_grade(pct, settings.grading_rules)
        mk.grade = grade
        mk.remarks = (reviewer_remarks or "").strip() or auto_rem
        mk.status = "PUBLISHED"
        req_row.updated_marks = updated_marks
    else:
        req_row.updated_marks = float(req_row.current_marks) if req_row.current_marks is not None else None

    req_row.status = "APPROVED"
    sb_name = req_row.subject.name if req_row.subject else "Subject"
    dispatches = []
    if send_notifications and st:
        msg = (
            f"AK TUITION - MARKS {req_row.request_type.replace('_', ' ')} APPROVED\n"
            f"Student: {st.student_name} ({st.student_code})\n"
            f"Exam: {ex.name if ex else ''} | {sb_name}\n"
            f"Updated Marks: {req_row.updated_marks if req_row.updated_marks is not None else 'Verified'}\n"
            f"Remarks: {req_row.reviewer_remarks or 'Updated by Controller of Examinations'}"
        )
        seen = set()
        for raw_phone in (st.student_phone, st.parent_phone):
            clean_p = (raw_phone or "").strip()
            tail = "".join(c for c in clean_p if c.isdigit())[-10:]
            if not clean_p or not tail or tail in seen:
                continue
            seen.add(tail)
            send_notification(
                db,
                recipient_phone=clean_p,
                channel="WHATSAPP",
                notification_type="REVALUATION_UPDATED",
                message=msg,
                dedup_key=f"REVAL_{req_row.id}_{tail}_{int(datetime.utcnow().timestamp())}",
                recipient_user_id=st.user_id,
                student_id=st.id,
            )
            dispatches.append({"phone": clean_p, **build_direct_links(clean_p, msg)})

    dispatch_group_workflow_event(
        db,
        event_type="REVALUATION_APPROVED",
        title="Marks Revaluation / Re-Entry Approved",
        message=f"{st.student_name if st else ''} ({ex.name if ex else ''} - {sb_name}) updated to {req_row.updated_marks}.",
        entity_id=str(req_row.id),
    )
    log_audit(db, reviewer_user.id, "APPROVE_REVALUATION", "revaluation", str(req_row.id), {"updated_marks": req_row.updated_marks}, request)
    db.commit()
    db.refresh(req_row)
    return {
        "item": serialize_revaluation_request(req_row),
        "dispatches": dispatches,
        "message": f"Approved {req_row.request_type.replace('_', ' ')} and updated marks.",
    }


PUBLIC_BACKEND_BASE_URL = "https://aktp-backend-production.up.railway.app"
PUBLIC_PORTAL_BASE_URL = "https://aktp-portal.netlify.app"

CERTIFICATE_TYPE_TITLES = {
    "COURSE_COMPLETION": "Certificate of Course Completion",
    "HIGHEST_SCORING": "Certificate of Academic Excellence (Highest Scorer)",
    "GOOD_ATTENDANCE": "Certificate of Outstanding Attendance",
    "ACADEMIC_MERIT": "Certificate of Academic Merit",
    "CUSTOM": "Certificate of Achievement",
}


def hard_delete_student_record(db: Session, st: Student) -> str:
    """Permanently delete a student and all dependent database records cleanly."""
    from app.models import (
        Attendance,
        AuditLog,
        Fee,
        Mark,
        Notification,
        Payment,
        RevaluationRequest,
        StudentAnswer,
        StudentCertificate,
        StudentEnrollment,
        StudentTestAttempt,
    )

    code = st.student_code
    user = st.user
    attempt_ids = [r[0] for r in db.query(StudentTestAttempt.id).filter(StudentTestAttempt.student_id == st.id).all()]
    if attempt_ids:
        db.query(StudentAnswer).filter(StudentAnswer.attempt_id.in_(attempt_ids)).delete(synchronize_session=False)
    db.query(StudentTestAttempt).filter(StudentTestAttempt.student_id == st.id).delete()
    db.query(RevaluationRequest).filter(RevaluationRequest.student_id == st.id).delete()
    db.query(StudentCertificate).filter(StudentCertificate.student_id == st.id).update({"student_id": None})
    db.query(Notification).filter(Notification.student_id == st.id).delete()
    db.query(Attendance).filter(Attendance.student_id == st.id).delete()
    db.query(Mark).filter(Mark.student_id == st.id).delete()
    db.query(Payment).filter(Payment.student_id == st.id).delete()
    db.query(Fee).filter(Fee.student_id == st.id).delete()
    db.query(StudentEnrollment).filter(StudentEnrollment.student_id == st.id).delete()
    db.delete(st)
    if user:
        db.query(AuditLog).filter(AuditLog.user_id == user.id).update({"user_id": None})
        db.delete(user)
    return code


def next_certificate_code(db: Session) -> str:
    from datetime import datetime
    from app.models import StudentCertificate

    year = datetime.utcnow().year
    prefix = f"AKCERT-{year}-"
    existing = db.query(StudentCertificate.certificate_code).filter(StudentCertificate.certificate_code.like(f"{prefix}%")).all()
    nums = []
    for (c,) in existing:
        try:
            nums.append(int(c.split("-")[-1]))
        except Exception:
            pass
    return f"{prefix}{max(nums, default=0) + 1:04d}"


def next_circular_reference(db: Session) -> str:
    from datetime import datetime
    from app.models import Announcement

    year = datetime.utcnow().year
    prefix = f"AKTP/CIR/{year}/"
    existing = db.query(Announcement.reference_number).filter(Announcement.reference_number.like(f"{prefix}%")).all()
    nums = []
    for (r,) in existing:
        if not r:
            continue
        try:
            nums.append(int(r.split("/")[-1]))
        except Exception:
            pass
    return f"{prefix}{max(nums, default=0) + 1:03d}"


def serialize_certificate(c) -> dict:
    from app.security import create_signed_payload

    token = None
    if c.status == "PUBLISHED":
        token = create_signed_payload({"typ": "cert", "cert_id": c.id, "code": c.certificate_code}, expire_minutes=60 * 24 * 365)
    return {
        "id": c.id,
        "certificate_code": c.certificate_code,
        "certificate_type": c.certificate_type,
        "title": c.title,
        "student_id": c.student_id,
        "student_name": c.student_name,
        "student_code": c.student_code,
        "student_phone": c.student_phone,
        "class_name": c.class_name,
        "achievement_details": c.achievement_details,
        "score_or_attendance": c.score_or_attendance,
        "award_date": c.award_date.isoformat() if c.award_date else None,
        "status": c.status,
        "reviewer_remarks": c.reviewer_remarks,
        "created_by_name": c.created_by.full_name if c.created_by else "Teacher",
        "reviewed_by_name": c.reviewed_by.full_name if c.reviewed_by else None,
        "published_at": c.published_at.isoformat() if c.published_at else None,
        "created_at": c.created_at.isoformat(),
        "verify_url": f"{PUBLIC_PORTAL_BASE_URL}/verify?cert={c.certificate_code}",
        "download_token": token,
        "public_pdf_url": f"{PUBLIC_BACKEND_BASE_URL}/api/public/certificate/pdf?token={token}" if token else None,
    }


def build_certificate_pdf_bytes(db: Session, cert) -> bytes:
    from datetime import date
    from app.services.pdf_generator import generate_student_certificate_pdf

    settings = get_or_create_settings(db)
    award_str = (cert.award_date or date.today()).strftime("%d %b %Y")
    return generate_student_certificate_pdf(
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        logo_path=settings.logo_path,
        signature_path=settings.director_signature_path,
        address=settings.address,
        phone=settings.phone,
        certificate_code=cert.certificate_code,
        certificate_type=cert.certificate_type,
        title=cert.title,
        student_name=cert.student_name,
        student_code=cert.student_code or cert.certificate_code,
        class_name=cert.class_name or "",
        achievement_details=cert.achievement_details or "",
        score_or_attendance=cert.score_or_attendance or "",
        award_date_str=award_str,
        verify_base_url=f"{PUBLIC_PORTAL_BASE_URL}/verify",
    )


def build_circular_pdf_bytes(db: Session, ann) -> bytes:
    from datetime import date
    from app.services.pdf_generator import generate_official_circular_pdf

    settings = get_or_create_settings(db)
    ref_no = ann.reference_number or f"AKTP/CIR/{ann.created_at.year}/{ann.id:03d}"
    return generate_official_circular_pdf(
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        logo_path=settings.logo_path,
        signature_path=settings.director_signature_path,
        address=settings.address,
        phone=settings.phone,
        email=settings.email,
        reference_number=ref_no,
        issue_date_str=(ann.created_at.date() if ann.created_at else date.today()).strftime("%d %b %Y"),
        category=ann.category,
        title=ann.title,
        content=ann.content,
        target_audience=ann.target_audience,
        event_date_str=ann.event_date.strftime("%d %b %Y") if ann.event_date else None,
        portal_url=f"{PUBLIC_PORTAL_BASE_URL}/results",
    )


def dispatch_official_circular_notifications(
    db: Session,
    ann,
    *,
    channel: str = "WHATSAPP",
    class_id: Optional[int] = None,
    custom_note: Optional[str] = None,
) -> list[dict]:
    from datetime import datetime
    from app.services.notifications import build_direct_links, dispatch_group_workflow_event, send_notification

    q = db.query(Student).filter(Student.is_active == True)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    students = q.all()

    ref_no = ann.reference_number or f"AKTP/CIR/{ann.created_at.year}/{ann.id:03d}"
    pdf_url = f"{PUBLIC_BACKEND_BASE_URL}/api/public/announcements/{ann.id}/pdf"
    channels = ["SMS", "WHATSAPP"] if channel.upper() == "BOTH" else [channel.upper()]
    dispatches = []
    seen_phones = set()
    ts = int(datetime.utcnow().timestamp())

    for st in students:
        msg = (
            f"AK TUITION OFFICIAL CIRCULAR ({ref_no})\n"
            f"Subject: {ann.title}\n"
            f"Student: {st.student_name} ({st.student_code})\n"
            + (f"Note: {custom_note.strip()}\n" if custom_note and custom_note.strip() else "")
            + f"{ann.content[:180]}\n"
            + f"Official Circular PDF: {pdf_url}"
        )
        for raw_phone in (st.parent_phone, st.student_phone):
            clean_p = (raw_phone or "").strip()
            tail = "".join(ch for ch in clean_p if ch.isdigit())[-10:]
            if not clean_p or not tail or tail in seen_phones:
                continue
            seen_phones.add(tail)
            for ch in channels:
                send_notification(
                    db,
                    recipient_phone=clean_p,
                    channel=ch,
                    notification_type="OFFICIAL_CIRCULAR",
                    message=msg,
                    dedup_key=f"CIR_{ann.id}_{ch}_{tail}_{ts}",
                    recipient_user_id=st.user_id,
                    student_id=st.id,
                )
            dispatches.append({
                "student_code": st.student_code,
                "student_name": st.student_name,
                "phone": clean_p,
                "pdf_url": pdf_url,
                **build_direct_links(clean_p, msg),
            })

    dispatch_group_workflow_event(
        db,
        event_type="OFFICIAL_CIRCULAR_PDF",
        title=f"Official Notification ({ref_no}): {ann.title}",
        message=f"{ann.content[:220]}\nOfficial Circular PDF: {pdf_url}",
        entity_id=str(ann.id),
    )
    return dispatches


def save_revaluation_scanned_script(
    db: Session,
    *,
    req_id: int,
    raw_bytes: bytes,
    filename: str,
    uploader_user,
    request=None,
) -> dict:
    """Attach a scanned answer script copy (PDF or image) to a revaluation / re-totalling / scanned-copy request."""
    import base64
    from datetime import datetime
    from pathlib import Path
    from fastapi import HTTPException
    from app.models import RevaluationRequest
    from app.security import log_audit
    from app.services.notifications import build_direct_links, send_notification

    req_row = db.query(RevaluationRequest).filter(RevaluationRequest.id == req_id).first()
    if not req_row:
        raise HTTPException(status_code=404, detail="Revaluation / Scanned Copy request not found.")
    ext = Path(filename or "script.pdf").suffix.lower() or ".pdf"
    if ext not in {".pdf", ".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail="Unsupported file format. Upload PDF, PNG, JPG, or WEBP.")
    if not raw_bytes or len(raw_bytes) > 4 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Scanned answer script size must be under 4 MB.")
    if ext == ".pdf":
        mime = "application/pdf"
    elif ext in {".jpg", ".jpeg"}:
        mime = "image/jpeg"
    else:
        mime = f"image/{ext.lstrip('.')}"

    data_url = f"data:{mime};base64,{base64.b64encode(raw_bytes).decode('ascii')}"
    req_row.scanned_copy_path = data_url
    if req_row.request_type == "SCANNED_COPY" and req_row.status == "PENDING":
        req_row.status = "APPROVED"
        req_row.reviewed_by_user_id = uploader_user.id
        req_row.reviewed_at = datetime.utcnow()
        req_row.reviewer_remarks = req_row.reviewer_remarks or "Scanned copy of answer script uploaded to Student Portal."

    st = req_row.student
    dispatches = []
    if st:
        msg = (
            f"AK TUITION - SCANNED ANSWER SCRIPT READY\n"
            f"Student: {st.student_name} ({st.student_code})\n"
            f"Exam: {req_row.examination.name if req_row.examination else ''} | {req_row.subject.name if req_row.subject else 'Subject'}\n"
            f"Your scanned answer script copy has been uploaded. View/Download it in Student Portal -> Re-Entry / Revaluation."
        )
        seen = set()
        ts = int(datetime.utcnow().timestamp())
        for raw_p in (st.student_phone, st.parent_phone):
            clean_p = (raw_p or "").strip()
            tail = "".join(c for c in clean_p if c.isdigit())[-10:]
            if not clean_p or not tail or tail in seen:
                continue
            seen.add(tail)
            send_notification(
                db,
                recipient_phone=clean_p,
                channel="WHATSAPP",
                notification_type="SCANNED_SCRIPT_UPLOADED",
                message=msg,
                dedup_key=f"SCAN_{req_row.id}_{tail}_{ts}",
                recipient_user_id=st.user_id,
                student_id=st.id,
            )
            dispatches.append({"phone": clean_p, **build_direct_links(clean_p, msg)})

    log_audit(db, uploader_user.id, "UPLOAD_SCANNED_SCRIPT", "revaluation", str(req_row.id), {"ext": ext}, request)
    db.commit()
    db.refresh(req_row)
    return {
        "item": serialize_revaluation_request(req_row),
        "dispatches": dispatches,
        "message": f"Scanned Answer Script Copy attached for request #{req_row.id}!",
    }


def build_overall_marksheet_payload(
    db: Session,
    *,
    examination_id: Optional[int] = None,
    class_id: Optional[int] = None,
    student_id: Optional[int] = None,
    include_pending: bool = True,
) -> dict:
    """Build consolidated student marks matrix with individual subject columns for Banner/Poster Result Sheet PDFs."""
    from app.models import Mark, Student
    from app.security import create_signed_payload
    from app.services.pdf_generator import result_division

    settings = get_or_create_settings(db)
    q = db.query(Mark).join(Student)
    if not include_pending:
        q = q.filter(Mark.status == "PUBLISHED")
    if class_id:
        q = q.filter(Student.class_id == class_id)
    if student_id:
        q = q.filter(Mark.student_id == student_id)
    if examination_id:
        q = q.filter(Mark.examination_id == examination_id)
    marks = q.order_by(Mark.examination_id.desc(), Student.class_id.asc(), Student.student_code.asc(), Mark.subject_id.asc()).all()

    subject_cols_map: dict[str, dict] = {}
    grouped: dict[tuple[int, int], dict] = {}
    for m in marks:
        subj = m.subject
        s_key = (subj.code or f"SUB{subj.id}" if subj else f"SUB{m.subject_id}").strip().upper()
        s_name = subj.name if subj else s_key
        mx = float(m.max_marks)
        if s_key not in subject_cols_map:
            short_nm = s_name if len(s_name) <= 11 else s_key
            subject_cols_map[s_key] = {
                "key": s_key,
                "name": s_name,
                "label": f"{short_nm} ({mx:g})",
            }

        key = (m.examination_id, m.student_id)
        if key not in grouped:
            grouped[key] = {
                "examination_id": m.examination_id,
                "exam_name": m.examination.name if m.examination else "",
                "exam_status": m.examination.status if m.examination else "",
                "student": m.student,
                "obtained": 0.0,
                "max": 0.0,
                "any_fail": False,
                "subjects": [],
                "subject_marks": {},
                "statuses": set(),
            }
        obt = float(m.marks_obtained)
        grouped[key]["obtained"] += obt
        grouped[key]["max"] += mx
        is_sub_fail = obt < round(mx * 0.35, 2)
        if is_sub_fail:
            grouped[key]["any_fail"] = True
        grouped[key]["statuses"].add(m.status)
        grouped[key]["subjects"].append(f"{s_key}: {obt:g}/{mx:g}")
        grouped[key]["subject_marks"][s_key] = {
            "obtained": round(obt, 2),
            "max": round(mx, 2),
            "fail": is_sub_fail,
            "header": subject_cols_map[s_key]["label"],
        }

    subject_columns = list(subject_cols_map.values())
    rows = []
    for (_, _), g in grouped.items():
        st = g["student"]
        pct = round((g["obtained"] / g["max"]) * 100, 2) if g["max"] else 0.0
        grade, _ = compute_grade(pct, settings.grading_rules)
        rank, tot_in_cls = compute_class_rank(db, g["examination_id"], st.class_id, st.id)
        res_lbl = result_division(pct, g["any_fail"])
        pdf_tok = create_signed_payload({"sid": st.id, "eid": g["examination_id"]}, expire_minutes=60 * 24 * 30)
        marksheet_url = f"https://aktp-backend-production.up.railway.app/api/public/marksheet/pdf?token={pdf_tok}"
        rows.append({
            "examination_id": g["examination_id"],
            "exam_name": g["exam_name"],
            "student_id": st.id,
            "student_code": st.student_code,
            "student_name": st.student_name,
            "class_name": f"{st.school_class.name if st.school_class else ''} ({st.section})",
            "student_phone": st.student_phone,
            "parent_phone": st.parent_phone,
            "subjects_summary": ", ".join(g["subjects"]),
            "subject_marks": g["subject_marks"],
            "total_obtained": round(g["obtained"], 2),
            "total_max": round(g["max"], 2),
            "percentage": pct,
            "grade": grade,
            "rank": rank,
            "total_in_class": tot_in_cls,
            "result_label": res_lbl,
            "mark_statuses": sorted(list(g["statuses"])),
            "is_published": "PUBLISHED" in g["statuses"],
            "marksheet_pdf_url": marksheet_url,
        })
    return {"subject_columns": subject_columns, "rows": rows}
