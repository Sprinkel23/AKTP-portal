import base64
import json
import mimetypes
import re
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import GEMINI_API_KEY
from app.database import get_db
from app.models import (
    AcademicYear,
    Attendance,
    Examination,
    ExaminationSubject,
    Fee,
    FeeReceipt,
    Mark,
    Parent,
    Payment,
    PortalChatMessage,
    Question,
    QuestionOption,
    QuestionPaper,
    ResultApproval,
    Role,
    SchoolClass,
    Student,
    StudentAnswer,
    StudentCertificate,
    StudentEnrollment,
    StudentTestAttempt,
    Subject,
    Teacher,
    TeacherAssignment,
    TeacherSalaryPayout,
    User,
)
from app.schemas import (
    AttemptEvaluationInput,
    AttendanceBulkCreate,
    ChatMessageCreate,
    ManualSchemeUpdateRequest,
    MarksBulkEntry,
    QuestionPaperCreate,
    QuestionPaperParseTextRequest,
    RevaluationReviewRequest,
    StudentCertificateCreateRequest,
    TeacherAiQuestionPaperRequest,
    TeacherAllSubjectsMarksEntry,
    TeacherBankDetailsUpdate,
    TeacherDirectMarksEntry,
    TeacherFeeCollectRequest,
    TeacherSalaryRequestCreate,
    TeacherStudentCreate,
    ValuationFrontPageRequest,
)
from app.security import create_signed_payload, hash_password, log_audit, require_roles
from app.services.helpers import (
    CERTIFICATE_TYPE_TITLES,
    build_certificate_pdf_bytes,
    compute_class_rank,
    compute_grade,
    generate_next_student_code,
    generate_unique_password,
    get_or_create_settings,
    hard_delete_student_record,
    list_revaluations_serialized,
    next_certificate_code,
    process_revaluation_review,
    save_revaluation_scanned_script,
    serialize_certificate,
)
from app.services.notifications import (
    build_direct_links,
    dispatch_group_workflow_event,
    gateway_status_summary,
    send_notification,
)
from app.services.pdf_generator import generate_answer_scheme_pdf, generate_branded_table_pdf, generate_fee_receipt_pdf, generate_overall_result_sheet_pdf, generate_question_paper_pdf, generate_salary_slip_pdf, generate_valuation_front_page_pdf, result_division
from app.services.qp_text_parser import decode_uploaded_qp_asset, parse_question_paper_text, resolve_question_paper_pdf_bytes

router = APIRouter(
    prefix="/api/teacher",
    tags=["Teacher"],
    dependencies=[Depends(require_roles(["teacher"]))],
)

SUPPORTED_QUESTION_TYPES = {
    "MCQ",
    "FILL_IN_BLANK",
    "MATCH_FOLLOWING",
    "ONE_MARK",
    "TWO_MARK",
    "THREE_MARK",
    "FOUR_MARK",
    "FIVE_MARK",
    "SIX_PLUS_MARK",
}


def _to_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if not dt:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


def _get_teacher(current_user: User, db: Session) -> Teacher:
    t = db.query(Teacher).filter(Teacher.user_id == current_user.id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher profile not found.")
    return t


def _assigned_class_ids(t: Teacher) -> set[int]:
    return {a.class_id for a in t.assignments}


def _assigned_pairs(t: Teacher) -> set[tuple[int, int]]:
    return {(a.class_id, a.subject_id) for a in t.assignments}


def _all_active_class_ids(db: Session) -> list[int]:
    return [c.id for c in db.query(SchoolClass).filter(SchoolClass.is_active == True).order_by(SchoolClass.grade_level.asc()).all()]


@router.get("/classes")
def list_all_classes_for_teacher(db: Session = Depends(get_db)):
    classes = db.query(SchoolClass).filter(SchoolClass.is_active == True).order_by(SchoolClass.grade_level.asc(), SchoolClass.section.asc()).all()
    subjects = db.query(Subject).filter(Subject.is_active == True).order_by(Subject.name.asc()).all()
    return {
        "classes": [
            {"id": c.id, "grade_level": c.grade_level, "name": c.name, "section": c.section}
            for c in classes
        ],
        "subjects": [
            {"id": s.id, "name": s.name, "code": s.code}
            for s in subjects
        ],
    }


@router.get("/dashboard")
def teacher_dashboard(current_user: User = Depends(require_roles(["teacher"])), db: Session = Depends(get_db)):
    t = _get_teacher(current_user, db)
    all_classes = db.query(SchoolClass).filter(SchoolClass.is_active == True).all()
    class_ids = {c.id for c in all_classes}
    students = db.query(Student).filter(Student.is_active == True).all()

    today = date.today()
    today_att = db.query(Attendance).filter(Attendance.attendance_date == today).all()
    today_present = sum(1 for a in today_att if a.status == "PRESENT")

    upcoming_exams = (
        db.query(Examination)
        .filter(Examination.status == "SCHEDULED", Examination.end_date >= today)
        .order_by(Examination.start_date.asc())
        .all()
    )
    pending_subs = db.query(ResultApproval).filter(ResultApproval.submitted_by_user_id == current_user.id, ResultApproval.status == "PENDING").count()
    practice_tests = db.query(QuestionPaper).filter(QuestionPaper.teacher_id == t.id).count()

    return {
        "teacher": {
            "id": t.id,
            "teacher_code": t.teacher_code,
            "teacher_name": t.teacher_name,
            "qualification": t.qualification,
            "specialization": t.specialization,
        },
        "cards": {
            "assigned_classes": len(class_ids),
            "assigned_students": len(students),
            "assigned_subjects": db.query(Subject).filter(Subject.is_active == True).count(),
            "today_attendance_present": today_present,
            "today_attendance_total": len(today_att),
            "upcoming_examinations": len(upcoming_exams),
            "pending_mark_submissions": pending_subs,
            "practice_tests": practice_tests,
        },
        "assignments": [
            {
                "id": a.id,
                "class_id": a.class_id,
                "class_name": f"{a.school_class.name} ({a.school_class.section})" if a.school_class else "",
                "subject_id": a.subject_id,
                "subject_name": a.subject.name if a.subject else "",
                "is_class_teacher": a.is_class_teacher,
            }
            for a in t.assignments
        ],
        "upcoming_examinations": [
            {
                "id": ex.id,
                "name": ex.name,
                "class_name": f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else "",
                "start_date": ex.start_date.isoformat(),
                "end_date": ex.end_date.isoformat(),
            }
            for ex in upcoming_exams
        ],
    }


@router.get("/students")
def list_assigned_students(
    class_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    q = db.query(Student).filter(Student.is_active == True)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    students = q.order_by(Student.class_id.asc(), Student.student_code.asc()).all()

    out = []
    for st in students:
        tot_att = db.query(Attendance).filter(Attendance.student_id == st.id).count()
        pres_att = db.query(Attendance).filter(Attendance.student_id == st.id, Attendance.status == "PRESENT").count()
        pct = round((pres_att / tot_att) * 100, 2) if tot_att else 0.0
        marks = db.query(Mark).filter(Mark.student_id == st.id).order_by(Mark.created_at.desc()).all()
        out.append({
            "id": st.id,
            "student_code": st.student_code,
            "student_name": st.student_name,
            "class_id": st.class_id,
            "class_name": st.school_class.name if st.school_class else "",
            "section": st.section,
            "gender": st.gender,
            "student_phone": st.student_phone,
            "parent_name": st.parent_name,
            "parent_phone": st.parent_phone,
            "photo_path": st.photo_path,
            "attendance_percentage": pct,
            "working_days": tot_att,
            "present_days": pres_att,
            "recent_marks": [
                {
                    "exam": m.examination.name if m.examination else "",
                    "subject": m.subject.name if m.subject else "",
                    "marks_obtained": float(m.marks_obtained),
                    "max_marks": float(m.max_marks),
                    "grade": m.grade,
                    "status": m.status,
                }
                for m in marks
            ],
        })
    return out


@router.post("/students")
def teacher_add_student(
    payload: TeacherStudentCreate,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    cls_obj = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls_obj:
        raise HTTPException(status_code=404, detail="Class not found.")

    raw_parent_phone = (payload.parent_phone or payload.student_phone or "").strip()
    if not raw_parent_phone:
        raise HTTPException(status_code=400, detail="Student or parent mobile number is required.")
    raw_student_phone = (payload.student_phone or raw_parent_phone).strip()
    raw_parent_name = (payload.parent_name or "").strip() or f"Parent of {payload.student_name.strip()}"

    year = db.query(AcademicYear).filter(AcademicYear.is_current == True).first() or db.query(AcademicYear).first()
    student_role = db.query(Role).filter(Role.name == "student").first()
    parent_role = db.query(Role).filter(Role.name == "parent").first()

    student_code = generate_next_student_code(db)
    s_pwd = (payload.student_password or "").strip() or generate_unique_password("AK")
    s_user = User(
        username=student_code,
        email=f"{student_code.lower()}@student.aktuition.edu.in",
        phone=raw_student_phone,
        full_name=payload.student_name.strip(),
        password_hash=hash_password(s_pwd),
        role_id=student_role.id,
        is_active=True,
    )
    db.add(s_user)
    db.flush()

    parent_obj = db.query(Parent).filter(Parent.phone == raw_parent_phone).first()
    parent_is_new = False
    p_pwd_out = None
    if not parent_obj:
        parent_is_new = True
        p_uname = f"parent_{student_code.lower()}"
        if db.query(User).filter(User.username == p_uname).first():
            p_uname = f"parent_{student_code.lower()}_{uuid.uuid4().hex[:4]}"
        p_pwd = (payload.parent_password or "").strip() or generate_unique_password("PR")
        p_pwd_out = p_pwd
        p_user = User(
            username=p_uname,
            email=payload.parent_email,
            phone=raw_parent_phone,
            full_name=raw_parent_name,
            password_hash=hash_password(p_pwd),
            role_id=parent_role.id,
            is_active=True,
        )
        db.add(p_user)
        db.flush()
        parent_obj = Parent(
            user_id=p_user.id,
            parent_name=raw_parent_name,
            phone=raw_parent_phone,
            email=payload.parent_email,
            address=payload.address,
        )
        db.add(parent_obj)
        db.flush()
    else:
        p_uname = parent_obj.user.username if parent_obj.user else None

    student = Student(
        user_id=s_user.id,
        student_code=student_code,
        student_name=payload.student_name.strip(),
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        class_id=payload.class_id,
        section=payload.section or cls_obj.section,
        address=payload.address,
        student_phone=raw_student_phone,
        parent_id=parent_obj.id,
        parent_name=parent_obj.parent_name,
        parent_phone=parent_obj.phone,
        admission_date=date.today(),
        assigned_teacher_id=t.id,
        is_active=True,
    )
    db.add(student)
    db.flush()

    if year:
        db.add(StudentEnrollment(
            student_id=student.id,
            class_id=cls_obj.id,
            academic_year_id=year.id,
            roll_number=student_code,
            enrolled_date=student.admission_date,
            status="ACTIVE",
        ))
        db.add(Fee(
            student_id=student.id,
            academic_year_id=year.id,
            total_fees=0,
            paid_amount=0,
            pending_amount=0,
        ))

    send_notification(
        db,
        recipient_phone=parent_obj.phone,
        channel="WHATSAPP",
        notification_type="WELCOME_CREDENTIAL",
        message=f"Welcome to AK Tuition! {student.student_name} ({student_code}) enrolled in {cls_obj.name} ({student.section}). Login ID: {student_code}, Password: {s_pwd}.",
        dedup_key=f"TEACHER_ADD_{student_code}",
        recipient_user_id=parent_obj.user_id,
        student_id=student.id,
        parent_id=parent_obj.id,
    )
    dispatch_group_workflow_event(
        db,
        event_type="STUDENT_REGISTERED",
        title="New Student Added by Teacher",
        message=f"{t.teacher_name} enrolled {student.student_name} ({student_code}) in {cls_obj.name} ({student.section}).",
        entity_id=student_code,
    )
    log_audit(db, current_user.id, "TEACHER_CREATE_STUDENT", "student", student_code, {"teacher": t.teacher_code}, request)
    db.commit()
    return {
        "id": student.id,
        "student_code": student_code,
        "student_name": student.student_name,
        "generated_credentials": {
            "student_name": student.student_name,
            "student_code": student_code,
            "student_username": student_code,
            "student_password": s_pwd,
            "parent_name": parent_obj.parent_name,
            "parent_username": p_uname,
            "parent_phone": parent_obj.phone,
            "parent_password": p_pwd_out if parent_is_new else None,
            "parent_is_new": parent_is_new,
        },
    }


@router.delete("/students/{student_id}")
def teacher_delete_student(
    student_id: int,
    hard_delete: bool = True,
    request: Request = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")
    if hard_delete:
        code = hard_delete_student_record(db, st)
        log_audit(db, current_user.id, "TEACHER_DELETE_STUDENT", "student", code, {"teacher": t.teacher_code}, request)
        db.commit()
        return {"message": f"Student {code} permanently deleted from database."}
    st.is_active = False
    if st.user:
        st.user.is_active = False
    log_audit(db, current_user.id, "TEACHER_DEACTIVATE_STUDENT", "student", st.student_code, {"teacher": t.teacher_code}, request)
    db.commit()
    return {"message": f"Student {st.student_code} deactivated."}


@router.get("/results-pdf")
def teacher_overall_results_pdf(
    examination_id: Optional[int] = None,
    class_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    settings = get_or_create_settings(db)
    q = db.query(Mark).join(Student).filter(Mark.status == "PUBLISHED")
    if class_id:
        q = q.filter(Student.class_id == class_id)
    if examination_id:
        q = q.filter(Mark.examination_id == examination_id)
    marks = q.order_by(Mark.examination_id.desc(), Student.class_id.asc(), Student.student_code.asc()).all()

    grouped = {}
    for m in marks:
        key = (m.examination_id, m.student_id)
        if key not in grouped:
            grouped[key] = {
                "exam_id": m.examination_id,
                "exam_name": m.examination.name if m.examination else "",
                "student": m.student,
                "obtained": 0.0,
                "max": 0.0,
                "any_fail": False,
                "subjects": [],
            }
        obt = float(m.marks_obtained)
        mx = float(m.max_marks)
        grouped[key]["obtained"] += obt
        grouped[key]["max"] += mx
        if obt < round(mx * 0.35, 2):
            grouped[key]["any_fail"] = True
        grouped[key]["subjects"].append(f"{m.subject.code if m.subject else ''}: {obt:g}/{mx:g}")

    entries = []
    for (_, _), g in grouped.items():
        st = g["student"]
        pct = round((g["obtained"] / g["max"]) * 100, 2) if g["max"] else 0.0
        grade, _ = compute_grade(pct, settings.grading_rules)
        rank, tot_in_cls = compute_class_rank(db, g["exam_id"], st.class_id, st.id)
        res_lbl = result_division(pct, g["any_fail"])
        entries.append({
            "student_code": st.student_code,
            "student_name": st.student_name,
            "class_name": f"{st.school_class.name if st.school_class else ''} ({st.section})",
            "exam_name": g["exam_name"],
            "subjects_summary": ", ".join(g["subjects"]),
            "total_obtained": g["obtained"],
            "total_max": g["max"],
            "percentage": pct,
            "grade": grade,
            "rank": rank,
            "total_in_class": tot_in_cls,
            "result_label": res_lbl,
        })

    pdf_bytes = generate_overall_result_sheet_pdf(
        title="OVERALL STUDENT EXAMINATION RESULT LEDGER",
        subtitle=f"Prepared by {t.teacher_name} ({t.teacher_code}) • Official Published Results",
        entries=entries,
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
        headers={"Content-Disposition": 'attachment; filename="AK_Teacher_Overall_Results.pdf"'},
    )


# ---------------- ATTENDANCE MANAGEMENT ----------------

@router.get("/attendance")
def get_class_attendance(
    attendance_date: date,
    class_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    q = db.query(Student).filter(Student.is_active == True)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    students = q.order_by(Student.class_id.asc(), Student.student_code.asc()).all()

    att_q = db.query(Attendance).filter(Attendance.attendance_date == attendance_date)
    if class_id:
        att_q = att_q.filter(Attendance.class_id == class_id)
    existing = {a.student_id: a for a in att_q.all()}
    return {
        "class_id": class_id,
        "attendance_date": attendance_date.isoformat(),
        "students": [
            {
                "student_id": s.id,
                "student_code": s.student_code,
                "student_name": s.student_name,
                "class_id": s.class_id,
                "class_name": s.school_class.name if s.school_class else "",
                "section": s.section,
                "student_phone": s.student_phone,
                "parent_phone": s.parent_phone,
                "status": existing[s.id].status if s.id in existing else "PRESENT",
                "remarks": existing[s.id].remarks if s.id in existing else "",
                "already_marked": s.id in existing,
            }
            for s in students
        ],
    }


@router.post("/attendance")
def save_class_attendance(
    payload: AttendanceBulkCreate,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    q = db.query(Student).filter(Student.is_active == True)
    if payload.class_id:
        q = q.filter(Student.class_id == payload.class_id)
    students_map = {s.id: s for s in q.all()}

    saved = 0
    absent_alerts = []
    absent_names = []
    settings = get_or_create_settings(db)
    gw_mode = gateway_status_summary(settings)
    with httpx.Client(timeout=10.0) as http_cli:
        for item in payload.entries:
            st = students_map.get(item.student_id)
            if not st:
                continue
            st_val = item.status.strip().upper()
            if st_val not in {"PRESENT", "ABSENT"}:
                raise HTTPException(status_code=400, detail="Attendance status must be PRESENT or ABSENT.")
            existing = (
                db.query(Attendance)
                .filter(Attendance.student_id == item.student_id, Attendance.attendance_date == payload.attendance_date)
                .first()
            )
            if existing:
                existing.status = st_val
                existing.remarks = item.remarks
                existing.class_id = st.class_id
                existing.teacher_id = t.id
                existing.marked_by_user_id = current_user.id
            else:
                db.add(Attendance(
                    student_id=item.student_id,
                    class_id=st.class_id,
                    attendance_date=payload.attendance_date,
                    status=st_val,
                    teacher_id=t.id,
                    marked_by_user_id=current_user.id,
                    remarks=item.remarks,
                ))
            saved += 1

            if st_val == "ABSENT":
                cls_label = f"{st.school_class.name} ({st.section})" if st.school_class else ""
                absent_names.append(f"{st.student_name} ({st.student_code})")
                note_txt = f" Note: {item.remarks}." if item.remarks else ""
                msg = (
                    f"AK Tuition Absence Alert: {st.student_name} ({st.student_code}, {cls_label}) "
                    f"was marked ABSENT on {payload.attendance_date.isoformat()}.{note_txt} – AK Tuition"
                )
                seen_phones = set()
                targets = [("parent", st.parent_phone, st.parent.user_id if st.parent else None, st.parent_id)]
                if st.student_phone:
                    targets.append(("student", st.student_phone, st.user_id, None))
                for tgt_role, raw_phone, uid, pid in targets:
                    clean_p = (raw_phone or "").strip()
                    tail = "".join(c for c in clean_p if c.isdigit())[-10:]
                    if not clean_p or tail in seen_phones:
                        continue
                    seen_phones.add(tail)
                    notif = send_notification(
                        db,
                        recipient_phone=clean_p,
                        channel="WHATSAPP",
                        notification_type="ABSENT",
                        message=msg,
                        dedup_key=f"ABSENT_{st.id}_{payload.attendance_date.isoformat()}_{tail}",
                        recipient_user_id=uid,
                        student_id=st.id,
                        parent_id=pid,
                        http_client=http_cli,
                    )
                    if gw_mode["sms_live"]:
                        send_notification(
                            db,
                            recipient_phone=clean_p,
                            channel="SMS",
                            notification_type="ABSENT",
                            message=msg,
                            dedup_key=f"ABSENT_SMS_{st.id}_{payload.attendance_date.isoformat()}_{tail}",
                            recipient_user_id=uid,
                            student_id=st.id,
                            parent_id=pid,
                            http_client=http_cli,
                        )
                    links = build_direct_links(clean_p, msg)
                    absent_alerts.append({
                        "student_id": st.id,
                        "student_code": st.student_code,
                        "student_name": st.student_name,
                        "class_name": cls_label,
                        "target": tgt_role,
                        "phone": clean_p,
                        "status": notif.status,
                        "provider": notif.provider,
                        "message": msg,
                        "whatsapp_url": links["whatsapp_url"],
                        "sms_url": links["sms_url"],
                    })

    present_cnt = max(0, saved - len(absent_names))
    abs_summary = f"Absentees: {', '.join(absent_names[:15])}" if absent_names else "All students PRESENT!"
    dispatch_group_workflow_event(
        db,
        event_type="ATTENDANCE_MARKED",
        title=f"Attendance Saved ({payload.attendance_date.isoformat()})",
        message=f"Marked by {t.teacher_name}: {present_cnt} Present, {len(absent_names)} Absent (Total {saved}). {abs_summary}",
        entity_id=f"{payload.class_id or 'ALL'}:{payload.attendance_date.isoformat()}",
    )
    log_audit(
        db,
        current_user.id,
        "SAVE_ATTENDANCE",
        "attendance",
        f"{payload.class_id or 'ALL'}:{payload.attendance_date}",
        {"count": saved, "absent_alerts": len(absent_alerts)},
        request,
    )
    db.commit()
    return {
        "message": (
            f"Attendance saved for {saved} student(s). {len(absent_alerts)} absence alert(s) triggered for registered numbers."
            if absent_alerts
            else f"Attendance saved for {saved} student(s)."
        ),
        "saved_count": saved,
        "absent_alerts": absent_alerts,
    }


@router.get("/attendance/history")
def attendance_history(
    class_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    q = db.query(Attendance)
    if class_id:
        q = q.filter(Attendance.class_id == class_id)
    rows = (
        q.order_by(Attendance.attendance_date.desc(), Attendance.student_id.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "attendance_date": r.attendance_date.isoformat(),
            "student_code": r.student.student_code if r.student else "",
            "student_name": r.student.student_name if r.student else "",
            "class_name": r.school_class.name if r.school_class else "",
            "status": r.status,
            "remarks": r.remarks,
        }
        for r in rows
    ]


# ---------------- EXAMINATION MARKS ENTRY (ALWAYS PENDING FOR ADMIN APPROVAL) ----------------

@router.get("/examinations")
def list_teacher_examinations(current_user: User = Depends(require_roles(["teacher"])), db: Session = Depends(get_db)):
    exams = db.query(Examination).filter(Examination.status != "CANCELLED").order_by(Examination.start_date.desc()).all()
    out = []
    for ex in exams:
        subjects = []
        for es in ex.exam_subjects:
            ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es.id).order_by(ResultApproval.id.desc()).first()
            subjects.append({
                "examination_subject_id": es.id,
                "subject_id": es.subject_id,
                "subject_name": es.subject.name if es.subject else "",
                "exam_date": es.exam_date.isoformat(),
                "max_marks": float(es.max_marks),
                "approval_status": ap.status if ap else "NOT_SUBMITTED",
                "rejection_reason": ap.rejection_reason if ap else None,
            })
        if subjects:
            out.append({
                "id": ex.id,
                "name": ex.name,
                "class_id": ex.class_id,
                "class_name": f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else "",
                "start_date": ex.start_date.isoformat(),
                "end_date": ex.end_date.isoformat(),
                "subjects": subjects,
            })
    return out


@router.get("/marks/matrix")
def get_all_subjects_marks_matrix(
    class_id: int,
    examination_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    students = (
        db.query(Student)
        .filter(Student.class_id == class_id, Student.is_active == True)
        .order_by(Student.student_code.asc())
        .all()
    )
    subjects = db.query(Subject).filter(Subject.is_active == True).order_by(Subject.name.asc()).all()
    existing_scores: dict[int, dict[int, float]] = {}
    existing_remarks: dict[int, str] = {}
    subject_max_marks: dict[int, float] = {s.id: 100.0 for s in subjects}
    published_subject_ids: list[int] = []

    if examination_id:
        es_rows = db.query(ExaminationSubject).filter(ExaminationSubject.examination_id == examination_id).all()
        for es in es_rows:
            subject_max_marks[es.subject_id] = float(es.max_marks)
            ap = (
                db.query(ResultApproval)
                .filter(ResultApproval.examination_subject_id == es.id)
                .order_by(ResultApproval.id.desc())
                .first()
            )
            if ap and ap.status == "PUBLISHED":
                published_subject_ids.append(es.subject_id)
        mark_rows = (
            db.query(Mark)
            .filter(Mark.examination_id == examination_id)
            .all()
        )
        for m in mark_rows:
            existing_scores.setdefault(m.student_id, {})[m.subject_id] = float(m.marks_obtained)
            if m.remarks and m.student_id not in existing_remarks:
                existing_remarks[m.student_id] = m.remarks

    return {
        "class_id": class_id,
        "examination_id": examination_id,
        "subjects": [
            {
                "subject_id": s.id,
                "name": s.name,
                "code": s.code,
                "max_marks": subject_max_marks.get(s.id, 100.0),
                "is_published": s.id in published_subject_ids,
            }
            for s in subjects
        ],
        "students": [
            {
                "student_id": st.id,
                "student_code": st.student_code,
                "student_name": st.student_name,
                "scores": existing_scores.get(st.id, {}),
                "remarks": existing_remarks.get(st.id, ""),
            }
            for st in students
        ],
    }


@router.get("/marks/{examination_subject_id}")
def get_marks_entry_sheet(
    examination_subject_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    es = db.query(ExaminationSubject).filter(ExaminationSubject.id == examination_subject_id).first()
    if not es:
        raise HTTPException(status_code=404, detail="Examination subject not found.")
    ex = es.examination

    students = db.query(Student).filter(Student.class_id == ex.class_id, Student.is_active == True).order_by(Student.student_code.asc()).all()
    existing = {m.student_id: m for m in db.query(Mark).filter(Mark.examination_subject_id == es.id).all()}
    ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es.id).order_by(ResultApproval.id.desc()).first()

    return {
        "examination_id": ex.id,
        "examination_name": ex.name,
        "examination_subject_id": es.id,
        "subject_name": es.subject.name if es.subject else "",
        "max_marks": float(es.max_marks),
        "approval_status": ap.status if ap else "NOT_SUBMITTED",
        "rejection_reason": ap.rejection_reason if ap else None,
        "students": [
            {
                "student_id": s.id,
                "student_code": s.student_code,
                "student_name": s.student_name,
                "marks_obtained": float(existing[s.id].marks_obtained) if s.id in existing else "",
                "grade": existing[s.id].grade if s.id in existing else "",
                "remarks": existing[s.id].remarks if s.id in existing else "",
                "status": existing[s.id].status if s.id in existing else "DRAFT",
            }
            for s in students
        ],
    }


@router.post("/marks")
def save_and_submit_marks(
    payload: MarksBulkEntry,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    es = db.query(ExaminationSubject).filter(ExaminationSubject.id == payload.examination_subject_id).first()
    if not es or es.examination_id != payload.examination_id:
        raise HTTPException(status_code=404, detail="Examination subject not found.")
    ex = es.examination

    ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es.id).order_by(ResultApproval.id.desc()).first()
    if ap and ap.status == "PUBLISHED":
        raise HTTPException(status_code=400, detail="Official results are already PUBLISHED by Administrator and cannot be altered by teacher.")

    settings = get_or_create_settings(db)
    max_m = float(es.max_marks)
    target_status = "PENDING" if payload.submit_for_approval else "DRAFT"

    valid_students = {s.id for s in db.query(Student).filter(Student.class_id == ex.class_id, Student.is_active == True).all()}

    for entry in payload.entries:
        if entry.student_id not in valid_students:
            raise HTTPException(status_code=400, detail=f"Student {entry.student_id} is not in this class.")
        if entry.marks_obtained > max_m:
            raise HTTPException(status_code=400, detail=f"Marks obtained ({entry.marks_obtained}) cannot exceed maximum marks ({max_m}).")

        pct = (entry.marks_obtained / max_m) * 100 if max_m else 0.0
        grade, auto_rem = compute_grade(pct, settings.grading_rules)
        existing = (
            db.query(Mark)
            .filter(Mark.examination_subject_id == es.id, Mark.student_id == entry.student_id)
            .first()
        )
        if existing:
            existing.marks_obtained = entry.marks_obtained
            existing.max_marks = max_m
            existing.grade = grade
            existing.remarks = entry.remarks or auto_rem
            existing.status = target_status
            existing.entered_by_user_id = current_user.id
            if payload.submit_for_approval:
                existing.submitted_at = datetime.utcnow()
        else:
            db.add(Mark(
                examination_id=ex.id,
                examination_subject_id=es.id,
                student_id=entry.student_id,
                subject_id=es.subject_id,
                max_marks=max_m,
                marks_obtained=entry.marks_obtained,
                grade=grade,
                remarks=entry.remarks or auto_rem,
                status=target_status,
                entered_by_user_id=current_user.id,
                submitted_at=datetime.utcnow() if payload.submit_for_approval else None,
            ))

    if payload.submit_for_approval:
        if ap:
            ap.status = "PENDING"
            ap.submitted_by_user_id = current_user.id
            ap.submitted_date = datetime.utcnow()
            ap.rejection_reason = None
            ap.notes = payload.notes
        else:
            db.add(ResultApproval(
                examination_id=ex.id,
                examination_subject_id=es.id,
                submitted_by_user_id=current_user.id,
                submitted_date=datetime.utcnow(),
                status="PENDING",
                notes=payload.notes,
            ))

    if payload.submit_for_approval:
        dispatch_group_workflow_event(
            db,
            event_type="MARKS_SUBMITTED",
            title="Marks Submitted for Approval",
            message=f"{t.teacher_name} submitted {len(payload.entries)} mark(s) for {ex.name} ({es.subject.name if es.subject else 'Subject'}). Ready for Admin Publish.",
            entity_id=str(es.id),
        )
    log_audit(db, current_user.id, "SUBMIT_MARKS" if payload.submit_for_approval else "SAVE_MARKS_DRAFT", "marks", str(es.id), {"count": len(payload.entries)}, request)
    db.commit()
    return {
        "status": target_status,
        "message": "Marks submitted for Administrator approval (status: PENDING)." if payload.submit_for_approval else "Marks saved as draft.",
    }


@router.post("/marks/direct")
def direct_save_and_submit_marks(
    payload: TeacherDirectMarksEntry,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    _get_teacher(current_user, db)
    clean_name = (payload.exam_name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="Examination or Re-Examination name is required.")

    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Selected class not found.")
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Selected subject not found.")
    if not payload.entries:
        raise HTTPException(status_code=400, detail="Enter marks for at least one student.")

    ay = db.query(AcademicYear).filter(AcademicYear.is_current == True).first() or db.query(AcademicYear).first()
    if not ay:
        raise HTTPException(status_code=400, detail="No active academic year configured.")

    ex = (
        db.query(Examination)
        .filter(
            Examination.class_id == payload.class_id,
            func.lower(Examination.name) == clean_name.lower(),
        )
        .first()
    )
    if not ex:
        ex_date = payload.exam_date or date.today()
        ex = Examination(
            name=clean_name,
            academic_year_id=ay.id,
            class_id=payload.class_id,
            exam_type=(payload.exam_type or "RE_EXAMINATION").strip().upper(),
            start_date=ex_date,
            end_date=ex_date,
            status="SCHEDULED",
            created_by_user_id=current_user.id,
        )
        db.add(ex)
        db.flush()

    es = (
        db.query(ExaminationSubject)
        .filter(
            ExaminationSubject.examination_id == ex.id,
            ExaminationSubject.subject_id == payload.subject_id,
        )
        .first()
    )
    if not es:
        es = ExaminationSubject(
            examination_id=ex.id,
            subject_id=payload.subject_id,
            exam_date=payload.exam_date or date.today(),
            max_marks=payload.max_marks,
        )
        db.add(es)
        db.flush()
    else:
        es.max_marks = payload.max_marks

    ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es.id).order_by(ResultApproval.id.desc()).first()
    if ap and ap.status == "PUBLISHED":
        raise HTTPException(status_code=400, detail="Official results are already PUBLISHED by Administrator and cannot be altered by teacher.")

    settings = get_or_create_settings(db)
    max_m = float(es.max_marks)
    target_status = "PENDING" if payload.submit_for_approval else "DRAFT"
    valid_students = {s.id for s in db.query(Student).filter(Student.class_id == ex.class_id, Student.is_active == True).all()}

    for entry in payload.entries:
        if entry.student_id not in valid_students:
            raise HTTPException(status_code=400, detail=f"Student {entry.student_id} is not in this class.")
        if entry.marks_obtained > max_m:
            raise HTTPException(status_code=400, detail=f"Marks obtained ({entry.marks_obtained}) cannot exceed maximum marks ({max_m}).")

        pct = (entry.marks_obtained / max_m) * 100 if max_m else 0.0
        grade, auto_rem = compute_grade(pct, settings.grading_rules)
        existing = (
            db.query(Mark)
            .filter(Mark.examination_subject_id == es.id, Mark.student_id == entry.student_id)
            .first()
        )
        if existing:
            existing.marks_obtained = entry.marks_obtained
            existing.max_marks = max_m
            existing.grade = grade
            existing.remarks = entry.remarks or auto_rem
            existing.status = target_status
            existing.entered_by_user_id = current_user.id
            if payload.submit_for_approval:
                existing.submitted_at = datetime.utcnow()
        else:
            db.add(Mark(
                examination_id=ex.id,
                examination_subject_id=es.id,
                student_id=entry.student_id,
                subject_id=es.subject_id,
                max_marks=max_m,
                marks_obtained=entry.marks_obtained,
                grade=grade,
                remarks=entry.remarks or auto_rem,
                status=target_status,
                entered_by_user_id=current_user.id,
                submitted_at=datetime.utcnow() if payload.submit_for_approval else None,
            ))

    if payload.submit_for_approval:
        if ap:
            ap.status = "PENDING"
            ap.submitted_by_user_id = current_user.id
            ap.submitted_date = datetime.utcnow()
            ap.rejection_reason = None
            ap.notes = payload.notes
        else:
            db.add(ResultApproval(
                examination_id=ex.id,
                examination_subject_id=es.id,
                submitted_by_user_id=current_user.id,
                submitted_date=datetime.utcnow(),
                status="PENDING",
                notes=payload.notes,
            ))

    if payload.submit_for_approval:
        dispatch_group_workflow_event(
            db,
            event_type="MARKS_SUBMITTED",
            title="Exam / Re-Exam Marks Submitted",
            message=f"{ex.name} ({subj.name}) marks for {len(payload.entries)} student(s) submitted by {current_user.full_name} for Admin approval.",
            entity_id=str(es.id),
        )
    log_audit(db, current_user.id, "DIRECT_SUBMIT_MARKS", "marks", str(es.id), {"exam_name": ex.name, "count": len(payload.entries)}, request)
    db.commit()
    return {
        "status": target_status,
        "examination_id": ex.id,
        "examination_subject_id": es.id,
        "message": f"Marks for '{ex.name}' submitted for Administrator approval (status: PENDING)." if payload.submit_for_approval else f"Marks for '{ex.name}' saved as draft.",
    }


@router.post("/marks/bulk-all-subjects")
def save_all_subjects_marks_at_once(
    payload: TeacherAllSubjectsMarksEntry,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Selected class not found.")
    if not payload.subjects:
        raise HTTPException(status_code=400, detail="Select at least one subject column.")
    if not payload.entries:
        raise HTTPException(status_code=400, detail="Enter marks for at least one student.")

    ay = db.query(AcademicYear).filter(AcademicYear.is_current == True).first() or db.query(AcademicYear).first()
    if not ay:
        raise HTTPException(status_code=400, detail="No active academic year configured.")

    if payload.examination_id:
        ex = db.query(Examination).filter(Examination.id == payload.examination_id).first()
        if not ex:
            raise HTTPException(status_code=404, detail="Selected examination not found.")
        if ex.class_id != payload.class_id:
            raise HTTPException(status_code=400, detail="Selected examination belongs to a different class.")
    else:
        clean_name = (payload.exam_name or "").strip()
        if not clean_name:
            raise HTTPException(status_code=400, detail="Enter an Examination / Re-Examination name or select an existing examination.")
        ex = (
            db.query(Examination)
            .filter(Examination.class_id == payload.class_id, func.lower(Examination.name) == clean_name.lower())
            .first()
        )
        if not ex:
            ex_date = payload.exam_date or date.today()
            ex = Examination(
                name=clean_name,
                academic_year_id=ay.id,
                class_id=payload.class_id,
                exam_type=(payload.exam_type or "UNIT_TEST").strip().upper(),
                start_date=ex_date,
                end_date=ex_date,
                status="SCHEDULED",
                created_by_user_id=current_user.id,
            )
            db.add(ex)
            db.flush()

    settings = get_or_create_settings(db)
    target_status = "PENDING" if payload.submit_for_approval else "DRAFT"
    valid_students = {s.id for s in db.query(Student).filter(Student.class_id == payload.class_id, Student.is_active == True).all()}
    subj_map = {s.id: s for s in db.query(Subject).filter(Subject.id.in_([c.subject_id for c in payload.subjects])).all()}

    es_by_subj: dict[int, ExaminationSubject] = {}
    max_by_subj: dict[int, float] = {}
    for col in payload.subjects:
        if col.subject_id not in subj_map:
            raise HTTPException(status_code=404, detail=f"Subject {col.subject_id} not found.")
        es = (
            db.query(ExaminationSubject)
            .filter(ExaminationSubject.examination_id == ex.id, ExaminationSubject.subject_id == col.subject_id)
            .first()
        )
        if not es:
            es = ExaminationSubject(
                examination_id=ex.id,
                subject_id=col.subject_id,
                exam_date=payload.exam_date or ex.start_date or date.today(),
                max_marks=col.max_marks,
            )
            db.add(es)
            db.flush()
        else:
            es.max_marks = col.max_marks
        ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es.id).order_by(ResultApproval.id.desc()).first()
        if ap and ap.status == "PUBLISHED":
            raise HTTPException(
                status_code=400,
                detail=f"{subj_map[col.subject_id].name} is already PUBLISHED by Admin and cannot be overwritten.",
            )
        es_by_subj[col.subject_id] = es
        max_by_subj[col.subject_id] = float(col.max_marks)

    marks_saved = 0
    touched_es_ids = set()
    for row in payload.entries:
        if row.student_id not in valid_students:
            raise HTTPException(status_code=400, detail=f"Student {row.student_id} is not in this class.")
        for sid_key, score_val in row.scores.items():
            sid = int(sid_key)
            if sid not in es_by_subj:
                continue
            es = es_by_subj[sid]
            max_m = max_by_subj[sid]
            if score_val < 0 or score_val > max_m:
                raise HTTPException(
                    status_code=400,
                    detail=f"Score ({score_val}) for {subj_map[sid].name} must be between 0 and {max_m}.",
                )
            pct = (score_val / max_m) * 100 if max_m else 0.0
            grade, auto_rem = compute_grade(pct, settings.grading_rules)
            existing = (
                db.query(Mark)
                .filter(Mark.examination_subject_id == es.id, Mark.student_id == row.student_id)
                .first()
            )
            if existing:
                existing.marks_obtained = score_val
                existing.max_marks = max_m
                existing.grade = grade
                existing.remarks = row.remarks or auto_rem
                existing.status = target_status
                existing.entered_by_user_id = current_user.id
                if payload.submit_for_approval:
                    existing.submitted_at = datetime.utcnow()
            else:
                db.add(Mark(
                    examination_id=ex.id,
                    examination_subject_id=es.id,
                    student_id=row.student_id,
                    subject_id=sid,
                    max_marks=max_m,
                    marks_obtained=score_val,
                    grade=grade,
                    remarks=row.remarks or auto_rem,
                    status=target_status,
                    entered_by_user_id=current_user.id,
                    submitted_at=datetime.utcnow() if payload.submit_for_approval else None,
                ))
            marks_saved += 1
            touched_es_ids.add(es.id)

    if marks_saved == 0:
        raise HTTPException(status_code=400, detail="Enter at least one student mark before saving.")

    if payload.submit_for_approval:
        for es_id in touched_es_ids:
            ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es_id).order_by(ResultApproval.id.desc()).first()
            if ap:
                ap.status = "PENDING"
                ap.submitted_by_user_id = current_user.id
                ap.submitted_date = datetime.utcnow()
                ap.rejection_reason = None
                ap.notes = payload.notes
            else:
                db.add(ResultApproval(
                    examination_id=ex.id,
                    examination_subject_id=es_id,
                    submitted_by_user_id=current_user.id,
                    submitted_date=datetime.utcnow(),
                    status="PENDING",
                    notes=payload.notes,
                ))
        dispatch_group_workflow_event(
            db,
            event_type="ALL_SUBJECT_MARKS_SUBMITTED",
            title=f"All Subject Marks Submitted ({ex.name})",
            message=f"{t.teacher_name} entered {marks_saved} mark entries across {len(touched_es_ids)} subject(s) for {cls.name} ({cls.section}). Ready for Admin Declare All!",
            entity_id=str(ex.id),
        )

    log_audit(
        db,
        current_user.id,
        "BULK_ALL_SUBJECTS_MARKS",
        "examination",
        str(ex.id),
        {"subjects_count": len(touched_es_ids), "marks_saved": marks_saved},
        request,
    )
    db.commit()
    return {
        "status": target_status,
        "examination_id": ex.id,
        "exam_name": ex.name,
        "subjects_count": len(touched_es_ids),
        "marks_saved": marks_saved,
        "message": f"Saved {marks_saved} marks across {len(touched_es_ids)} subject(s) for '{ex.name}' (status: {target_status}).",
    }


# ---------------- QUESTION PAPERS & ONLINE PRACTICE TESTS ----------------

IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _fmt_ist(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return aware.astimezone(IST_TZ).strftime("%d %b %Y %I:%M %p IST")


def _rebalance_question_marks(questions: list[dict], target_total: float) -> list[dict]:
    if not questions:
        return questions
    qtype_by_marks = {1.0: "ONE_MARK", 2.0: "TWO_MARK", 3.0: "THREE_MARK", 4.0: "FOUR_MARK", 5.0: "FIVE_MARK"}
    total = round(float(target_total), 2)
    cur = round(sum(max(1.0, float(q.get("marks", 1) or 1)) for q in questions), 2)
    if cur != total:
        # Scale proportionally to integer weights first, then adjust last descriptive question
        raw_weights = [max(1.0, float(q.get("marks", 1) or 1)) for q in questions]
        scale = total / cur if cur > 0 else 1.0
        scaled = [max(1.0, round(w * scale)) for w in raw_weights]
        diff = round(total - sum(scaled), 2)
        if scaled:
            scaled[-1] = max(1.0, round(scaled[-1] + diff, 2))
            if sum(scaled) != total:
                # Guarantee exact sum cleanly
                excess = round(sum(scaled) - total, 2)
                for idx in range(len(scaled) - 1, -1, -1):
                    if excess <= 0:
                        break
                    reducible = max(0.0, scaled[idx] - 1.0)
                    take = min(reducible, excess)
                    scaled[idx] = round(scaled[idx] - take, 2)
                    excess = round(excess - take, 2)
        for idx, q in enumerate(questions):
            q["marks"] = scaled[idx]
            if q.get("question_type") not in {"MCQ", "FILL_IN_BLANK", "MATCH_FOLLOWING"}:
                q["question_type"] = qtype_by_marks.get(float(q["marks"]), "SIX_PLUS_MARK" if float(q["marks"]) >= 6 else "TWO_MARK")
    return questions


def _build_blueprint_specs(payload: TeacherAiQuestionPaperRequest) -> Optional[list[tuple[str, float]]]:
    fields = [
        payload.mcq_count,
        payload.fill_blank_count,
        payload.match_count,
        payload.one_mark_count,
        payload.two_mark_count,
        payload.three_mark_count,
        payload.four_mark_count,
        payload.five_mark_count,
        payload.six_plus_mark_count,
    ]
    if not any(v is not None for v in fields):
        return None
    specs: list[tuple[str, float]] = []
    specs.extend([("MCQ", 1.0)] * int(payload.mcq_count or 0))
    specs.extend([("FILL_IN_BLANK", 1.0)] * int(payload.fill_blank_count or 0))
    specs.extend([("MATCH_FOLLOWING", float(payload.match_marks or 4.0))] * int(payload.match_count or 0))
    specs.extend([("ONE_MARK", 1.0)] * int(payload.one_mark_count or 0))
    specs.extend([("TWO_MARK", 2.0)] * int(payload.two_mark_count or 0))
    specs.extend([("THREE_MARK", 3.0)] * int(payload.three_mark_count or 0))
    specs.extend([("FOUR_MARK", 4.0)] * int(payload.four_mark_count or 0))
    specs.extend([("FIVE_MARK", 5.0)] * int(payload.five_mark_count or 0))
    specs.extend([("SIX_PLUS_MARK", 6.0)] * int(payload.six_plus_mark_count or 0))
    return specs


def _build_primary_diagram_question(idx: int, qt: str, mk: float, subject_name: str, concept: str) -> dict:
    """Visual picture/diagram question presets tailored for 1st & 2nd Standard primary students."""
    presets = [
        {
            "question_text": "Count the stars on both sides and find the total number shown in the diagram:",
            "diagram_spec": {"kind": "count_shapes", "shape": "star", "left_count": 4, "right_count": 3, "operator": "+"},
            "correct_answer": "7",
            "explanation": "Left group = 4 stars, Right group = 3 stars. 4 + 3 = 7 stars.",
            "options": [
                {"option_label": "A", "option_text": "7", "is_correct": True},
                {"option_label": "B", "option_text": "6", "is_correct": False},
                {"option_label": "C", "option_text": "8", "is_correct": False},
                {"option_label": "D", "option_text": "5", "is_correct": False},
            ],
        },
        {
            "question_text": "Look at the shapes (A), (B), (C), (D) below. Which letter shows a Triangle?",
            "diagram_spec": {"kind": "identify_shapes", "shapes": ["circle", "triangle", "square", "rectangle"]},
            "correct_answer": "B (Triangle)",
            "explanation": "(A) Circle, (B) Triangle, (C) Square, (D) Rectangle.",
            "options": [
                {"option_label": "A", "option_text": "(A)", "is_correct": False},
                {"option_label": "B", "option_text": "(B)", "is_correct": True},
                {"option_label": "C", "option_text": "(C)", "is_correct": False},
                {"option_label": "D", "option_text": "(D)", "is_correct": False},
            ],
        },
        {
            "question_text": "Look at the analog clock diagram below and write the correct time:",
            "diagram_spec": {"kind": "clock", "hour": 3, "minute": 0},
            "correct_answer": "3:00 (3 O'clock)",
            "explanation": "Short hour hand points at 3 and long minute hand points at 12.",
            "options": [
                {"option_label": "A", "option_text": "3:00", "is_correct": True},
                {"option_label": "B", "option_text": "12:15", "is_correct": False},
                {"option_label": "C", "option_text": "6:00", "is_correct": False},
                {"option_label": "D", "option_text": "9:00", "is_correct": False},
            ],
        },
        {
            "question_text": "Observe the jump shown on the number line diagram and complete the addition sentence:",
            "diagram_spec": {"kind": "number_line", "start": 0, "end": 10, "jump_from": 2, "jump_to": 7},
            "correct_answer": "2 + 5 = 7",
            "explanation": "Starting at 2 and jumping 5 steps forward lands at 7.",
            "options": [
                {"option_label": "A", "option_text": "2 + 5 = 7", "is_correct": True},
                {"option_label": "B", "option_text": "2 + 4 = 6", "is_correct": False},
                {"option_label": "C", "option_text": "3 + 5 = 8", "is_correct": False},
                {"option_label": "D", "option_text": "1 + 6 = 7", "is_correct": False},
            ],
        },
        {
            "question_text": "Look at the shaded boxes in the strip diagram and write the fraction of shaded parts:",
            "diagram_spec": {"kind": "fractions", "total_parts": 4, "shaded_parts": 3},
            "correct_answer": "3/4",
            "explanation": "3 equal parts are shaded out of 4 total parts = 3/4.",
            "options": [
                {"option_label": "A", "option_text": "3/4", "is_correct": True},
                {"option_label": "B", "option_text": "1/4", "is_correct": False},
                {"option_label": "C", "option_text": "2/4", "is_correct": False},
                {"option_label": "D", "option_text": "4/4", "is_correct": False},
            ],
        },
    ]
    p = presets[(idx - 1) % len(presets)]
    return {
        "question_type": qt,
        "question_text": p["question_text"] if qt != "FILL_IN_BLANK" else p["question_text"] + " (Answer: ________)",
        "marks": float(mk),
        "options": p["options"] if qt == "MCQ" else [],
        "match_pairs": [
            {"left": "A. Circle", "right": "Round shape with 0 corners"},
            {"left": "B. Triangle", "right": "3 sides and 3 corners"},
            {"left": "C. Square", "right": "4 equal sides"},
            {"left": "D. Clock 3:00", "right": "Hour hand on 3, Minute on 12"},
        ] if qt == "MATCH_FOLLOWING" else [],
        "diagram_spec": p["diagram_spec"],
        "correct_answer": p["correct_answer"],
        "explanation": p["explanation"],
    }


def _build_nursery_activity_question(idx: int, qt: str, mk: float, subject_name: str, concept: str) -> dict:
    """Picture & activity-based visual presets tailored for Nursery / LKG / UKG students."""
    presets = [
        {
            "question_text": "Trace the dotted standing & sleeping pattern lines neatly with your pencil/crayon:",
            "diagram_spec": {"kind": "trace_pattern", "pattern": "zigzag", "label": "Trace from left to right"},
            "correct_answer": "Completed neat pencil tracing along dotted strokes.",
            "explanation": "Fine-motor tracing readiness activity.",
            "options": [
                {"option_label": "A", "option_text": "Zigzag line", "is_correct": True},
                {"option_label": "B", "option_text": "Circle", "is_correct": False},
                {"option_label": "C", "option_text": "Square", "is_correct": False},
                {"option_label": "D", "option_text": "None", "is_correct": False},
            ],
        },
        {
            "question_text": "Count the apples in the picture and circle/choose the correct number:",
            "diagram_spec": {"kind": "count_and_circle", "shape": "apple", "count": 4, "choices": [2, 4, 5, 6]},
            "correct_answer": "4",
            "explanation": "There are 4 apples in the picture box.",
            "options": [
                {"option_label": "A", "option_text": "2", "is_correct": False},
                {"option_label": "B", "option_text": "4", "is_correct": True},
                {"option_label": "C", "option_text": "5", "is_correct": False},
                {"option_label": "D", "option_text": "6", "is_correct": False},
            ],
        },
        {
            "question_text": f"Picture Matching Activity ({concept}): Match each picture on the left with its matching shape/pair on the right:",
            "diagram_spec": {
                "kind": "match_pictures",
                "pairs": [
                    {"left_shape": "circle", "left_label": "Sun / Ball", "right_label": "A", "right_text": "Round Circle"},
                    {"left_shape": "triangle", "left_label": "Cap / Roof", "right_label": "B", "right_text": "3-Side Triangle"},
                    {"left_shape": "star", "left_label": "Night Star", "right_label": "C", "right_text": "5-Point Star"},
                ],
            },
            "correct_answer": "1 -> Circle, 2 -> Triangle, 3 -> Star",
            "explanation": "Visual shape & object recognition activity.",
            "options": [
                {"option_label": "A", "option_text": "1-Circle, 2-Triangle, 3-Star", "is_correct": True},
                {"option_label": "B", "option_text": "1-Star, 2-Circle, 3-Triangle", "is_correct": False},
                {"option_label": "C", "option_text": "1-Triangle, 2-Star, 3-Circle", "is_correct": False},
                {"option_label": "D", "option_text": "All same", "is_correct": False},
            ],
        },
        {
            "question_text": "Look carefully at all 4 pictures below. Spot and circle the ODD ONE OUT:",
            "diagram_spec": {"kind": "odd_one_out", "shapes": ["star", "star", "circle", "star"], "labels": ["1", "2", "3", "4"]},
            "correct_answer": "3 (Circle is different from the 3 stars)",
            "explanation": "Items 1, 2 and 4 are Stars; Item 3 is a Circle.",
            "options": [
                {"option_label": "A", "option_text": "1", "is_correct": False},
                {"option_label": "B", "option_text": "2", "is_correct": False},
                {"option_label": "C", "option_text": "3", "is_correct": True},
                {"option_label": "D", "option_text": "4", "is_correct": False},
            ],
        },
        {
            "question_text": f"Fill in the missing letter/number in the train bogie cards ({concept}):",
            "diagram_spec": {"kind": "fill_missing", "items": ["A", "B", "?", "D", "?"], "title": "Complete the Train Sequence"},
            "correct_answer": "C, E",
            "explanation": "Sequence order: A, B, C, D, E.",
            "options": [
                {"option_label": "A", "option_text": "C and E", "is_correct": True},
                {"option_label": "B", "option_text": "F and G", "is_correct": False},
                {"option_label": "C", "option_text": "B and D", "is_correct": False},
                {"option_label": "D", "option_text": "X and Y", "is_correct": False},
            ],
        },
    ]
    p = presets[(idx - 1) % len(presets)]
    return {
        "question_type": qt,
        "question_text": p["question_text"] if qt != "FILL_IN_BLANK" else p["question_text"] + " (Write: ________)",
        "marks": float(mk),
        "options": p["options"] if qt == "MCQ" else [],
        "match_pairs": [
            {"left": "1. Ball / Sun (Picture)", "right": "Round Circle"},
            {"left": "2. Party Hat (Picture)", "right": "Triangle"},
            {"left": "3. Gift Box (Picture)", "right": "Square"},
            {"left": "4. Twinkle Star (Picture)", "right": "Star"},
        ] if qt == "MATCH_FOLLOWING" else [],
        "diagram_spec": p["diagram_spec"],
        "correct_answer": p["correct_answer"],
        "explanation": p["explanation"],
    }


def _build_syllabus_fallback_questions(
    subject_name: str,
    class_name: str,
    topic: str,
    chapters: str,
    syllabus_text: str,
    total_marks: float,
    explicit_specs: Optional[list[tuple[str, float]]] = None,
    grade_level: Optional[int] = None,
    difficulty_level: str = "SCHOOL_STANDARD",
) -> list[dict]:
    raw_lines = [
        ln.strip("•-*0123456789. \t")
        for ln in re.split(r"[\n,;]+", f"{topic}, {chapters or ''}, {syllabus_text or ''}")
        if len(ln.strip("•-*0123456789. \t")) >= 3
    ]
    concepts = list(dict.fromkeys(raw_lines)) or [topic.strip(), subject_name]
    def _c(idx: int) -> str:
        return concepts[idx % len(concepts)]

    if explicit_specs is not None:
        specs = explicit_specs
    else:
        total_i = max(4, int(round(total_marks)))
        if total_i <= 10:
            specs = [("MCQ", 1), ("FILL_IN_BLANK", 1), ("TWO_MARK", 2), ("THREE_MARK", 3), ("THREE_MARK", total_i - 7 if total_i > 7 else 2)]
        elif total_i <= 25:
            specs = [
                ("MCQ", 1), ("MCQ", 1), ("FILL_IN_BLANK", 1), ("ONE_MARK", 1),
                ("TWO_MARK", 2), ("TWO_MARK", 2), ("TWO_MARK", 2),
                ("THREE_MARK", 3), ("THREE_MARK", 3), ("FOUR_MARK", max(1, total_i - 16)),
            ]
        else:
            specs = [
                ("MCQ", 1), ("MCQ", 1), ("MCQ", 1), ("FILL_IN_BLANK", 1), ("ONE_MARK", 1),
                ("TWO_MARK", 2), ("TWO_MARK", 2), ("TWO_MARK", 2), ("TWO_MARK", 2),
                ("THREE_MARK", 3), ("THREE_MARK", 3), ("THREE_MARK", 3),
                ("FIVE_MARK", 5), ("FIVE_MARK", 5),
            ]

    diff = (difficulty_level or "SCHOOL_STANDARD").strip().upper()
    is_nursery_activity = bool(
        (grade_level is not None and grade_level <= 0)
        or diff == "NURSERY_LKG_UKG"
        or any(tok in class_name.lower() for tok in ("lkg", "ukg", "nursery"))
    )
    is_primary_visual = bool(
        (not is_nursery_activity)
        and (
            (grade_level is not None and grade_level <= 2)
            or diff == "PRIMARY_VISUAL"
            or any(tok in class_name.lower() for tok in ("class 1", "class 2", "1st", "2nd"))
        )
    )
    is_high_level = diff == "HIGH_LEVEL" and not is_primary_visual and not is_nursery_activity

    qs = []
    for i, (qt, mk) in enumerate(specs, start=1):
        concept = _c(i - 1)
        if is_nursery_activity:
            qs.append(_build_nursery_activity_question(i, qt, mk, subject_name, concept))
            continue
        if is_primary_visual and (i <= 5 or qt in {"MCQ", "FILL_IN_BLANK", "ONE_MARK", "TWO_MARK"}):
            qs.append(_build_primary_diagram_question(i, qt, mk, subject_name, concept))
            continue
        if qt == "MCQ":
            qs.append({
                "question_type": "MCQ",
                "question_text": (
                    f"[HOTS] A system governed by '{concept}' undergoes a two-fold change in {subject_name}. Which analytical conclusion holds true?"
                    if is_high_level
                    else f"Choose the correct option regarding '{concept}' in {subject_name} ({topic}):"
                ),
                "marks": float(mk),
                "options": [
                    {"option_label": "A", "option_text": f"Standard textbook rule / key property of {concept}", "is_correct": True},
                    {"option_label": "B", "option_text": f"Unrelated approximation not valid for {concept}", "is_correct": False},
                    {"option_label": "C", "option_text": f"Opposite condition contradictory to {concept}", "is_correct": False},
                    {"option_label": "D", "option_text": "None of the above", "is_correct": False},
                ],
                "match_pairs": [],
                "diagram_spec": {"kind": "geometry", "shape": "right_triangle", "labels": ["Height = 3 cm", "Base = 4 cm", "Hypotenuse = ?"]} if (is_high_level and "math" in subject_name.lower() and i == 1) else None,
                "correct_answer": "A",
            })
        elif qt == "FILL_IN_BLANK":
            qs.append({
                "question_type": "FILL_IN_BLANK",
                "question_text": f"The key governing law or concept studied under {concept} ({class_name}) is known as __________.",
                "marks": float(mk),
                "options": [],
                "match_pairs": [],
                "correct_answer": concept,
            })
        elif qt == "MATCH_FOLLOWING":
            qs.append({
                "question_type": "MATCH_FOLLOWING",
                "question_text": f"Match the key concepts in Column A with their corresponding definitions/formulas in Column B ({concept}).",
                "marks": float(mk),
                "options": [],
                "match_pairs": [
                    {"left": f"1. Primary Concept ({_c(i - 1)})", "right": f"Core rule / theorem of {_c(i - 1)}"},
                    {"left": f"2. Formula / Relation ({_c(i)})", "right": f"Standard expression for {_c(i)}"},
                    {"left": f"3. Practical Application ({_c(i + 1)})", "right": f"Real-world use case of {_c(i + 1)}"},
                    {"left": f"4. Unit / Key Property ({_c(i + 2)})", "right": f"Verified property of {_c(i + 2)}"},
                ],
                "correct_answer": "1-A, 2-B, 3-C, 4-D",
            })
        elif qt == "ONE_MARK":
            qs.append({
                "question_type": "ONE_MARK",
                "question_text": f"Define '{concept}' concisely with one real-world example from {subject_name}.",
                "marks": float(mk),
                "options": [],
                "match_pairs": [],
                "correct_answer": f"Standard definition and example of {concept}.",
            })
        elif qt == "TWO_MARK":
            qs.append({
                "question_type": "TWO_MARK",
                "question_text": f"State two key properties or applications of {concept} covered in {chapters or topic}.",
                "marks": float(mk),
                "options": [],
                "match_pairs": [],
                "correct_answer": f"Two verified properties/applications of {concept}.",
            })
        elif qt == "THREE_MARK":
            qs.append({
                "question_type": "THREE_MARK",
                "question_text": f"Explain {concept} with a neat diagram/derivation or step-by-step worked example.",
                "marks": float(mk),
                "options": [],
                "match_pairs": [],
                "correct_answer": f"Step-by-step explanation of {concept}.",
            })
        elif qt == "SIX_PLUS_MARK":
            qs.append({
                "question_type": "SIX_PLUS_MARK",
                "question_text": f"Derive and critically analyze '{concept}' with complete proof and solved numerical application.",
                "marks": float(mk),
                "options": [],
                "match_pairs": [],
                "correct_answer": f"Comprehensive derivation & solved example for {concept}.",
            })
        else:
            qs.append({
                "question_type": "FIVE_MARK" if float(mk) >= 5 else "FOUR_MARK",
                "question_text": f"Analyze '{concept}' in detail, highlighting key formulas/principles and solving an illustrative problem from {topic}.",
                "marks": float(mk),
                "options": [],
                "match_pairs": [],
                "correct_answer": f"Detailed analytical answer for {concept}.",
            })
    return qs if explicit_specs is not None else _rebalance_question_marks(qs, total_marks)


def _align_ai_questions_to_specs(
    ai_questions: list[dict],
    specs: list[tuple[str, float]],
    fallback_questions: list[dict],
) -> list[dict]:
    buckets: dict[str, list[dict]] = {}
    for q in ai_questions:
        buckets.setdefault(q["question_type"], []).append(q)
    aligned = []
    for idx, (qt, mk) in enumerate(specs):
        pool = buckets.get(qt) or []
        chosen = dict(pool.pop(0)) if pool else dict(fallback_questions[idx])
        chosen["question_type"] = qt
        chosen["marks"] = float(mk)
        if qt != "MCQ":
            chosen["options"] = []
        if qt != "MATCH_FOLLOWING":
            chosen["match_pairs"] = []
        elif not chosen.get("match_pairs"):
            chosen["match_pairs"] = fallback_questions[idx].get("match_pairs") or []
        if not chosen.get("diagram_spec") and fallback_questions[idx].get("diagram_spec"):
            chosen["diagram_spec"] = fallback_questions[idx].get("diagram_spec")
        aligned.append(chosen)
    return aligned


@router.get("/question-papers")
def list_question_papers(current_user: User = Depends(require_roles(["teacher"])), db: Session = Depends(get_db)):
    t = _get_teacher(current_user, db)
    papers = db.query(QuestionPaper).filter(QuestionPaper.teacher_id == t.id).order_by(QuestionPaper.created_at.desc()).all()
    changed = False
    for qp in papers:
        if not qp.share_code:
            qp.share_code = f"AKQZ-{secrets.token_hex(3).upper()}"
            changed = True
    if changed:
        db.commit()
    return [
        {
            "id": qp.id,
            "title": qp.title,
            "class_id": qp.class_id,
            "class_name": f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
            "subject_id": qp.subject_id,
            "subject_name": qp.subject.name if qp.subject else "",
            "examination_id": qp.examination_id,
            "exam_name": qp.examination.name if qp.examination else qp.title,
            "duration_minutes": qp.duration_minutes,
            "total_marks": float(qp.total_marks),
            "watermark_text": qp.watermark_text,
            "instructions": qp.instructions or "",
            "evaluation_scheme": qp.evaluation_scheme or "",
            "source_mode": getattr(qp, "source_mode", "MANUAL") or "MANUAL",
            "uploaded_pdf_name": getattr(qp, "uploaded_pdf_name", None),
            "has_uploaded_pdf": bool(getattr(qp, "uploaded_pdf_data", None)),
            "question_count": len(qp.questions),
            "is_online_test": qp.is_online_test,
            "is_published": qp.is_published,
            "allow_result_view": qp.allow_result_view,
            "admin_approved": bool(getattr(qp, "admin_approved", False)),
            "approved_at_label": _fmt_ist(qp.approved_at) if getattr(qp, "approved_at", None) else None,
            "qpds_sent_at_label": _fmt_ist(qp.qpds_sent_at) if getattr(qp, "qpds_sent_at", None) else None,
            "qpds_unlock_at": qp.qpds_unlock_at.isoformat() if getattr(qp, "qpds_unlock_at", None) else None,
            "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at) if getattr(qp, "qpds_unlock_at", None) else None,
            "qpds_is_sealed": bool(getattr(qp, "qpds_unlock_at", None) and datetime.utcnow() < qp.qpds_unlock_at),
            "staff_download_count": int(getattr(qp, "staff_download_count", 0) or 0),
            "share_code": qp.share_code,
            "quiz_link_enabled": bool(getattr(qp, "quiz_link_enabled", True)),
            "quiz_url": f"https://aktp-backend-production.up.railway.app/quiz/{qp.share_code}" if qp.share_code else None,
            "questions": [
                {
                    "id": q.id,
                    "order_index": q.order_index,
                    "question_type": q.question_type,
                    "question_text": q.question_text,
                    "marks": float(q.marks),
                    "correct_answer": q.correct_answer or "",
                    "explanation": q.explanation or "",
                    "match_pairs": q.match_pairs or [],
                    "diagram_spec": q.diagram_spec,
                    "options": [{"option_label": o.option_label, "option_text": o.option_text, "is_correct": o.is_correct} for o in q.options],
                }
                for q in qp.questions
            ],
            "created_at": qp.created_at.isoformat(),
            "submitted_at": qp.created_at.isoformat(),
            "submitted_at_label": _fmt_ist(qp.created_at),
        }
        for qp in papers
    ]


@router.post("/question-papers/parse-text")
def parse_question_paper_text_draft(
    payload: QuestionPaperParseTextRequest,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    _ = _get_teacher(current_user, db)
    return _parse_qp_text_impl(payload, db)


def _parse_qp_text_impl(payload: QuestionPaperParseTextRequest, db: Session) -> dict:
    cls_name = ""
    subj_name = ""
    if payload.class_id:
        cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
        if cls:
            cls_name = cls.name
    if payload.subject_id:
        subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
        if subj:
            subj_name = subj.name
    return parse_question_paper_text(
        payload.raw_text,
        class_name=cls_name,
        subject_name=subj_name,
        title=payload.title,
        watermark_text=payload.watermark_text,
    )


@router.post("/question-papers/ai-generate")
def ai_generate_question_paper_draft(
    payload: TeacherAiQuestionPaperRequest,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    _ = _get_teacher(current_user, db)
    return _generate_ai_qp_draft_impl(payload, db)


def _generate_ai_qp_draft_impl(payload: TeacherAiQuestionPaperRequest, db: Session) -> dict:
    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if not cls or not subj:
        raise HTTPException(status_code=404, detail="Selected class or subject not found.")

    settings = get_or_create_settings(db)
    api_key = getattr(settings, "gemini_api_key", None) or GEMINI_API_KEY
    title = (payload.title or f"{subj.name} — {payload.topic}").strip()
    class_label = f"{cls.name} ({cls.section})"

    explicit_specs = _build_blueprint_specs(payload)
    if explicit_specs is not None and not explicit_specs:
        raise HTTPException(status_code=400, detail="Select at least 1 question across the blueprint types.")
    effective_total = float(sum(mk for _, mk in explicit_specs)) if explicit_specs is not None else float(payload.total_marks)

    fallback_qs = _build_syllabus_fallback_questions(
        subj.name,
        class_label,
        payload.topic,
        payload.chapters or "",
        payload.syllabus_text or "",
        effective_total,
        explicit_specs=explicit_specs,
        grade_level=cls.grade_level,
        difficulty_level=payload.difficulty_level or "SCHOOL_STANDARD",
    )

    settings = get_or_create_settings(db)
    api_key = getattr(settings, "gemini_api_key", None) or GEMINI_API_KEY
    title = (payload.title or f"{subj.name} — {payload.topic}").strip()

    diff = (payload.difficulty_level or "SCHOOL_STANDARD").strip().upper()
    is_nursery_cls = bool(
        cls.grade_level <= 0
        or diff == "NURSERY_LKG_UKG"
        or any(tok in cls.name.lower() for tok in ("lkg", "ukg", "nursery"))
    )
    is_primary_cls = bool(
        (not is_nursery_cls)
        and (cls.grade_level <= 2 or diff == "PRIMARY_VISUAL" or any(tok in cls.name.lower() for tok in ("class 1", "class 2", "1st", "2nd")))
    )
    if is_nursery_cls:
        diagram_prompt_note = (
            "- IMPORTANT FOR NURSERY / LKG / UKG ACTIVITY PAPER: Almost every question MUST include a visual 'diagram_spec' JSON (picture & activity-based — very short toddler-friendly prompts, NO long text paragraphs!). "
            'Allowed diagram_spec formats: '
            '{"kind":"count_and_circle","shape":"apple|star|circle","count":4,"choices":[2,4,5,6]}, '
            '{"kind":"trace_pattern","pattern":"zigzag|waves|loops","label":"Trace neatly"}, '
            '{"kind":"match_pictures","pairs":[{"left_shape":"circle","left_label":"Sun","right_label":"A","right_text":"Round Circle"}]}, '
            '{"kind":"odd_one_out","shapes":["star","star","circle","star"],"labels":["1","2","3","4"]}, '
            '{"kind":"fill_missing","items":["A","B","?","D","?"],"title":"Complete the Train Sequence"}.\n'
        )
    elif is_primary_cls:
        diagram_prompt_note = (
            "- IMPORTANT FOR 1ST/2ND STANDARD: Include visual 'diagram_spec' JSON on at least 50% of questions so young students see diagrams (not only text!). "
            'Allowed diagram_spec formats: {"kind":"count_shapes","shape":"star|circle|triangle|square","left_count":4,"right_count":3,"operator":"+"}, '
            '{"kind":"identify_shapes","shapes":["circle","triangle","square","rectangle"]}, '
            '{"kind":"clock","hour":3,"minute":0}, {"kind":"number_line","start":0,"end":10,"jump_from":2,"jump_to":7}, '
            '{"kind":"fractions","total_parts":4,"shaded_parts":3}.\n'
        )
    else:
        diagram_prompt_note = '- Optional visual diagram_spec where geometric figure helps: {"kind":"geometry","shape":"right_triangle","labels":["Height = 3 cm","Base = 4 cm","Hypotenuse = ?"]}.\n'

    if is_nursery_cls or diff == "NURSERY_LKG_UKG":
        level_note = "- Paper Version: NURSERY / LKG / UKG Picture & Activity-Based Worksheet (simple fun tasks: count & circle, trace patterns, match pictures, odd-one-out, fill missing letters/numbers).\n"
    elif diff == "PRIMARY_VISUAL" or is_primary_cls:
        level_note = "- Paper Version: Class 1 & 2 Visual Diagram-Based Primary Exam Paper.\n"
    elif diff == "BOARD_EXAM":
        level_note = "- Paper Version: EXACT BOARD EXAM PATTERN matching the pasted syllabus/topics word-for-word in board difficulty (clear standard questions; do NOT inject unsolicited Olympiad riddles).\n"
    elif diff == "HIGH_LEVEL":
        level_note = "- Paper Version: HIGH-LEVEL Board / Olympiad / HOTS analytical & multi-step application questions.\n"
    else:
        level_note = (
            "- Paper Version: EXACT SCHOOL STANDARD (TEXTBOOK-FAITHFUL) VERSION. Strictly follow the exact topics/questions/notes pasted by the teacher without inflating difficulty into Olympiad/HOTS tricks.\n"
        )
    chat_note = f"- Teacher Chat Instruction: {payload.chat_prompt.strip()}\n" if (payload.chat_prompt or "").strip() else ""

    blueprint_desc = ""
    if explicit_specs is not None:
        blueprint_desc = (
            f"- Exact question counts REQUIRED: "
            f"MCQ={payload.mcq_count or 0} (1M each), "
            f"FILL_IN_BLANK={payload.fill_blank_count or 0} (1M each), "
            f"MATCH_FOLLOWING={payload.match_count or 0} ({float(payload.match_marks):g}M each, include 4 'match_pairs' items with left/right), "
            f"ONE_MARK={payload.one_mark_count or 0}, TWO_MARK={payload.two_mark_count or 0}, "
            f"THREE_MARK={payload.three_mark_count or 0}, FOUR_MARK={payload.four_mark_count or 0}, "
            f"FIVE_MARK={payload.five_mark_count or 0}, SIX_PLUS_MARK={payload.six_plus_mark_count or 0}.\n"
        )
    else:
        blueprint_desc = "- Balanced sections across MCQ (1 mark, 4 options A/B/C/D with one is_correct=true), FILL_IN_BLANK (1 mark), ONE_MARK, TWO_MARK, THREE_MARK, FIVE_MARK.\n"

    if api_key:
        try:
            prompt = (
                f"Generate a high-quality board/institutional question paper JSON for {class_label}, Subject: {subj.name}.\n"
                f"Topic: {payload.topic}\n"
                f"Chapters: {payload.chapters or 'Included unit chapters'}\n"
                f"Syllabus / Reference Copy:\n{(payload.syllabus_text or 'Follow standard curriculum')[:3000]}\n\n"
                f"Requirements:\n"
                f"{level_note}"
                f"{chat_note}"
                f"{diagram_prompt_note}"
                f"- Duration: {payload.duration_minutes} minutes, Exact Total Marks: {effective_total:g}.\n"
                f"{blueprint_desc}"
                f"- Return STRICT JSON ONLY (no markdown fences) with keys:\n"
                f'  {{"title": "...", "instructions": "...", "evaluation_scheme": "...", "questions": [{{"question_type": "MCQ|FILL_IN_BLANK|MATCH_FOLLOWING|ONE_MARK|TWO_MARK|THREE_MARK|FOUR_MARK|FIVE_MARK|SIX_PLUS_MARK", "question_text": "...", "marks": 1, "correct_answer": "Full concise model answer", "explanation": "Stepwise marks split / valuation rubric", "diagram_spec": null, "match_pairs": [{{"left": "...", "right": "..."}}], "options": [{{"option_label": "A", "option_text": "...", "is_correct": true}}]}}]}}\n'
                f"- The sum of marks across all questions MUST equal {effective_total:g}."
            )
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}",
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.35, "responseMimeType": "application/json", "maxOutputTokens": 3200},
                },
                timeout=22.0,
            )
            if r.status_code == 200:
                cands = r.json().get("candidates") or []
                parts = cands[0].get("content", {}).get("parts", []) if cands else []
                raw_json = "".join(p.get("text", "") for p in parts).strip()
                raw_json = re.sub(r"^```json\s*|\s*```$", "", raw_json, flags=re.I).strip()
                parsed = json.loads(raw_json)
                qs = parsed.get("questions") or []
                if qs:
                    cleaned = []
                    for q in qs:
                        qt = str(q.get("question_type", "TWO_MARK")).strip().upper()
                        if qt not in SUPPORTED_QUESTION_TYPES:
                            qt = "TWO_MARK"
                        cleaned.append({
                            "question_type": qt,
                            "question_text": str(q.get("question_text", "")).strip(),
                            "marks": max(1.0, float(q.get("marks", 1) or 1)),
                            "correct_answer": q.get("correct_answer") or "",
                            "explanation": q.get("explanation") or "",
                            "diagram_spec": q.get("diagram_spec") if isinstance(q.get("diagram_spec"), dict) else None,
                            "match_pairs": q.get("match_pairs") if qt == "MATCH_FOLLOWING" else [],
                            "options": q.get("options") if qt == "MCQ" else [],
                        })
                    cleaned = [c for c in cleaned if c["question_text"]]
                    if cleaned:
                        if explicit_specs is not None:
                            cleaned = _align_ai_questions_to_specs(cleaned, explicit_specs, fallback_qs)
                        else:
                            cleaned = _rebalance_question_marks(cleaned, effective_total)
                        return {
                            "mode": "GEMINI_LIVE",
                            "title": parsed.get("title") or title,
                            "instructions": parsed.get("instructions") or f"All questions are compulsory. Attempt neatly within {payload.duration_minutes} minutes.",
                            "evaluation_scheme": parsed.get("evaluation_scheme") or "Stepwise marking strictly followed as per AK Tuition standard board scheme.",
                            "total_marks": effective_total,
                            "watermark_text": (payload.watermark_text or "").strip() or "AK • EXAM",
                            "questions": cleaned,
                        }
        except Exception:
            pass

    return {
        "mode": "STRUCTURED_FALLBACK",
        "title": title,
        "instructions": f"All questions from {payload.chapters or payload.topic} are compulsory. Read each section carefully.",
        "evaluation_scheme": "Standard board evaluation scheme: 1 mark per objective bit; stepwise marks awarded for derivations and diagrams.",
        "total_marks": effective_total,
        "watermark_text": (payload.watermark_text or "").strip() or "AK • EXAM",
        "questions": fallback_qs,
    }


def _save_questions_for_paper(db: Session, qp: QuestionPaper, questions_in: list) -> None:
    for idx, q_in in enumerate(questions_in, start=1):
        qt = q_in.question_type.strip().upper()
        if qt not in SUPPORTED_QUESTION_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported question type: {qt}")
        q_obj = Question(
            question_paper_id=qp.id,
            question_type=qt,
            question_text=q_in.question_text.strip(),
            marks=q_in.marks,
            order_index=q_in.order_index or idx,
            correct_answer=q_in.correct_answer,
            match_pairs=q_in.match_pairs,
            diagram_spec=q_in.diagram_spec,
            explanation=q_in.explanation,
        )
        db.add(q_obj)
        db.flush()
        for opt in q_in.options:
            db.add(QuestionOption(
                question_id=q_obj.id,
                option_label=opt.option_label.strip().upper(),
                option_text=opt.option_text.strip(),
                is_correct=opt.is_correct,
            ))


def _normalize_source_mode(raw_mode: Optional[str], asset_kind: Optional[str]) -> str:
    if asset_kind == "image":
        return "IMAGE_UPLOAD"
    if asset_kind == "pdf":
        return "PDF_UPLOAD"
    mode = (raw_mode or "").strip().upper()
    if mode in {"MANUAL", "AUTO", "PDF_UPLOAD", "IMAGE_UPLOAD", "TEXT_IMPORT"}:
        return mode
    return "MANUAL"


def _create_question_paper_impl(
    payload: QuestionPaperCreate,
    request: Request,
    current_user: User,
    db: Session,
    *,
    teacher_id: Optional[int],
    creator_label: str,
    auto_approve_admin: bool = False,
) -> dict:
    asset_kind, asset_bytes = decode_uploaded_qp_asset(payload.uploaded_pdf_data)
    has_valid_asset = bool(asset_bytes)
    if (payload.uploaded_pdf_data or "").strip() and not has_valid_asset:
        raise HTTPException(status_code=400, detail="Uploaded file must be a valid PDF or Image (PNG/JPG/WEBP).")

    if not payload.questions and not has_valid_asset:
        raise HTTPException(status_code=400, detail="Add at least one question or upload a Question Paper PDF / Image.")

    if payload.questions:
        sum_marks = sum(q.marks for q in payload.questions)
        if abs(sum_marks - payload.total_marks) > 0.01:
            raise HTTPException(
                status_code=400,
                detail=f"Sum of question marks ({sum_marks}) must match configured total marks ({payload.total_marks}).",
            )

    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Selected class not found.")
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Selected subject not found.")

    share_code = f"AKQZ-{secrets.token_hex(3).upper()}"
    staff_pin = "".join(secrets.choice("0123456789") for _ in range(6)) if auto_approve_admin else None
    now_utc = datetime.utcnow()
    qpds_sent = now_utc if (payload.qpds_auto_send or auto_approve_admin) else None
    unlock_naive = _to_naive_utc(payload.qpds_unlock_at)
    src_mode = _normalize_source_mode(payload.source_mode, asset_kind)
    clean_pdf_data = (payload.uploaded_pdf_data or "").strip() or None
    qp = QuestionPaper(
        title=payload.title.strip() or f"{subj.name} Question Paper",
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        examination_id=payload.examination_id,
        teacher_id=teacher_id,
        created_by_user_id=current_user.id,
        duration_minutes=payload.duration_minutes,
        total_marks=payload.total_marks,
        evaluation_scheme=payload.evaluation_scheme,
        instructions=payload.instructions,
        watermark_text=(payload.watermark_text or "").strip() or "AK • EXAM",
        is_online_test=False if (has_valid_asset and not payload.questions) else payload.is_online_test,
        is_published=payload.is_published,
        auto_evaluate_mcq=payload.auto_evaluate_mcq,
        allow_result_view=payload.allow_result_view,
        share_code=share_code,
        quiz_link_enabled=payload.quiz_link_enabled,
        admin_approved=auto_approve_admin,
        approved_by_user_id=current_user.id if auto_approve_admin else None,
        approved_at=now_utc if auto_approve_admin else None,
        staff_download_pin=staff_pin,
        qpds_sent_at=qpds_sent,
        qpds_unlock_at=unlock_naive,
        source_mode=src_mode,
        uploaded_pdf_name=(payload.uploaded_pdf_name or "").strip()[:255] or ("uploaded_paper.pdf" if clean_pdf_data else None),
        uploaded_pdf_data=clean_pdf_data,
    )
    db.add(qp)
    db.flush()

    _save_questions_for_paper(db, qp, payload.questions or [])

    if qp.qpds_sent_at or qp.is_published:
        dispatch_group_workflow_event(
            db,
            event_type="QP_SENT_TO_ADMIN_QPDS" if qp.qpds_sent_at else "QUESTION_PAPER_CREATED",
            title="New Question Paper Sent to Admin QPDS",
            message=f"{creator_label} sent '{qp.title}' ({qp.total_marks} Marks, {qp.duration_minutes} mins) to Admin QPDS Portal.",
            entity_id=str(qp.id),
        )
    log_audit(db, current_user.id, "CREATE_QUESTION_PAPER", "question_paper", str(qp.id), {"title": qp.title}, request)
    db.commit()
    db.refresh(qp)
    return {
        "id": qp.id,
        "title": qp.title,
        "share_code": qp.share_code,
        "quiz_link_enabled": bool(qp.quiz_link_enabled),
        "quiz_url": f"https://aktp-backend-production.up.railway.app/quiz/{qp.share_code}" if qp.share_code else None,
        "staff_download_pin": qp.staff_download_pin,
        "qpds_sent_at_label": _fmt_ist(qp.qpds_sent_at) if qp.qpds_sent_at else None,
        "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at) if qp.qpds_unlock_at else None,
    }


@router.post("/question-papers/{paper_id}/send-to-admin")
def teacher_send_qp_to_admin_qpds(
    paper_id: int,
    unlock_at: Optional[datetime] = None,
    request: Request = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    qp.qpds_sent_at = datetime.utcnow()
    if unlock_at is not None:
        qp.qpds_unlock_at = _to_naive_utc(unlock_at)
    dispatch_group_workflow_event(
        db,
        event_type="TEACHER_QP_SENT_TO_ADMIN",
        title=f"QP Submitted to Admin QPDS (AKQP-{qp.id})",
        message=f"{t.teacher_name} sent '{qp.title}' ({qp.school_class.name if qp.school_class else ''}) to Admin Portal QPDS.",
        entity_id=str(qp.id),
    )
    log_audit(db, current_user.id, "TEACHER_SEND_QP_TO_ADMIN", "question_paper", str(qp.id), {"sent_at": _fmt_ist(qp.qpds_sent_at)}, request)
    db.commit()
    return {
        "id": qp.id,
        "qpds_sent_at_label": _fmt_ist(qp.qpds_sent_at),
        "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at) if qp.qpds_unlock_at else None,
        "message": f"Question paper AKQP-{qp.id} sent cleanly to Admin Portal QPDS Vault!",
    }


@router.post("/question-papers")
def create_question_paper(
    payload: QuestionPaperCreate,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    return _create_question_paper_impl(
        payload,
        request,
        current_user,
        db,
        teacher_id=t.id,
        creator_label=t.teacher_name,
        auto_approve_admin=False,
    )


def _update_question_paper_impl(
    qp: QuestionPaper,
    payload: QuestionPaperCreate,
    request: Request,
    current_user: User,
    db: Session,
    *,
    is_admin_edit: bool = False,
) -> dict:
    existing_pdf = bool(getattr(qp, "uploaded_pdf_data", None))
    new_pdf_raw = (payload.uploaded_pdf_data or "").strip()
    new_kind, new_bytes = decode_uploaded_qp_asset(new_pdf_raw)
    has_new_asset = bool(new_bytes)
    if new_pdf_raw and not has_new_asset:
        raise HTTPException(status_code=400, detail="Uploaded file must be a valid PDF or Image (PNG/JPG/WEBP).")

    effective_pdf = has_new_asset or (existing_pdf and not payload.questions)
    if not payload.questions and not effective_pdf:
        raise HTTPException(status_code=400, detail="Add at least one question or upload a Question Paper PDF / Image.")

    if payload.questions:
        sum_marks = sum(q.marks for q in payload.questions)
        if abs(sum_marks - payload.total_marks) > 0.01:
            raise HTTPException(
                status_code=400,
                detail=f"Sum of question marks ({sum_marks}) must match configured total marks ({payload.total_marks}).",
            )

    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Selected class not found.")
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Selected subject not found.")

    qp.title = payload.title.strip() or f"{subj.name} Question Paper"
    qp.class_id = payload.class_id
    qp.subject_id = payload.subject_id
    qp.examination_id = payload.examination_id
    qp.duration_minutes = payload.duration_minutes
    qp.total_marks = payload.total_marks
    qp.evaluation_scheme = payload.evaluation_scheme
    qp.instructions = payload.instructions
    qp.watermark_text = (payload.watermark_text or "").strip() or "AK • EXAM"
    qp.is_online_test = payload.is_online_test
    qp.is_published = payload.is_published
    qp.auto_evaluate_mcq = payload.auto_evaluate_mcq
    qp.allow_result_view = payload.allow_result_view
    qp.quiz_link_enabled = payload.quiz_link_enabled
    qp.qpds_unlock_at = _to_naive_utc(payload.qpds_unlock_at)
    if has_new_asset:
        qp.uploaded_pdf_data = new_pdf_raw
        qp.uploaded_pdf_name = (payload.uploaded_pdf_name or "").strip()[:255] or ("uploaded_image.png" if new_kind == "image" else "uploaded_paper.pdf")
        qp.source_mode = "IMAGE_UPLOAD" if new_kind == "image" else "PDF_UPLOAD"
    elif payload.questions:
        qp.source_mode = _normalize_source_mode(payload.source_mode, None)
        if not payload.uploaded_pdf_data:
            qp.uploaded_pdf_data = None
            qp.uploaded_pdf_name = None

    now_utc = datetime.utcnow()
    if payload.qpds_auto_send and not qp.qpds_sent_at:
        qp.qpds_sent_at = now_utc
    if not is_admin_edit:
        # Teacher edited paper -> requires fresh Admin verification before Staff/College download
        qp.admin_approved = False
        qp.approved_at = None
        qp.approved_by_user_id = None

    # Replace questions cleanly if new structured questions were provided (or cleared cleanly)
    q_ids = [r[0] for r in db.query(Question.id).filter(Question.question_paper_id == qp.id).all()]
    if q_ids:
        db.query(StudentAnswer).filter(StudentAnswer.question_id.in_(q_ids)).update({"selected_option_id": None}, synchronize_session=False)
        db.query(QuestionOption).filter(QuestionOption.question_id.in_(q_ids)).delete(synchronize_session=False)
        db.query(Question).filter(Question.id.in_(q_ids)).delete(synchronize_session=False)
    if payload.questions:
        _save_questions_for_paper(db, qp, payload.questions)

    log_audit(db, current_user.id, "UPDATE_QUESTION_PAPER", "question_paper", str(qp.id), {"title": qp.title, "source_mode": qp.source_mode}, request)
    db.commit()
    db.refresh(qp)
    return {
        "id": qp.id,
        "title": qp.title,
        "source_mode": qp.source_mode,
        "has_uploaded_pdf": bool(qp.uploaded_pdf_data),
        "share_code": qp.share_code,
        "quiz_url": f"https://aktp-backend-production.up.railway.app/quiz/{qp.share_code}" if qp.share_code else None,
        "message": f"Question paper AKQP-{qp.id} updated successfully!" + (" Sent/queued for Admin verification." if not is_admin_edit else ""),
    }


@router.put("/question-papers/{paper_id}")
def update_question_paper(
    paper_id: int,
    payload: QuestionPaperCreate,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _update_question_paper_impl(qp, payload, request, current_user, db, is_admin_edit=False)


# ---------------- TEACHER FEE COLLECTION (PENDING ADMIN VERIFICATION) ----------------

@router.get("/fees/collections")
def list_teacher_fee_collections(
    class_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    st_q = db.query(Student).filter(Student.is_active == True)
    if class_id:
        st_q = st_q.filter(Student.class_id == class_id)
    students = st_q.order_by(Student.class_id.asc(), Student.student_code.asc()).all()

    student_rows = []
    for st in students:
        fee = db.query(Fee).filter(Fee.student_id == st.id).order_by(Fee.id.desc()).first()
        tot_f = float(fee.total_fees) if fee else 0.0
        paid_f = float(fee.paid_amount) if fee else 0.0
        pend_f = float(fee.pending_amount) if fee else max(0.0, tot_f - paid_f)
        student_rows.append({
            "student_id": st.id,
            "student_code": st.student_code,
            "student_name": st.student_name,
            "class_id": st.class_id,
            "class_name": f"{st.school_class.name} ({st.section})" if st.school_class else "",
            "parent_name": st.parent_name,
            "parent_phone": st.parent_phone,
            "total_fees": tot_f,
            "paid_amount": paid_f,
            "pending_amount": pend_f,
        })

    payments = (
        db.query(Payment)
        .order_by(Payment.created_at.desc(), Payment.id.desc())
        .limit(120)
        .all()
    )
    collections = []
    for p in payments:
        st = p.student
        rec_no = p.receipt.receipt_number if p.receipt else None
        pdf_tok = create_signed_payload({"pid": p.id}, expire_minutes=60 * 24 * 30) if p.status == "VERIFIED" else None
        pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}" if pdf_tok else None
        msg = (
            f"AK TUITION - FEE RECEIPT VERIFIED\n"
            f"Receipt: {rec_no or f'AKR-{p.id}'}\n"
            f"Student: {st.student_name if st else ''} ({st.student_code if st else ''})\n"
            f"Paid: Rs. {float(p.amount):,.2f} ({p.payment_mode})\n"
            f"Download PDF Receipt: {pdf_url}"
            if pdf_url
            else ""
        )
        links = build_direct_links(st.parent_phone if st else "", msg) if pdf_url and st else {"whatsapp_url": None, "sms_url": None}
        collections.append({
            "id": p.id,
            "student_id": p.student_id,
            "student_code": st.student_code if st else "",
            "student_name": st.student_name if st else "",
            "class_name": f"{st.school_class.name} ({st.section})" if st and st.school_class else "",
            "parent_phone": st.parent_phone if st else "",
            "amount": float(p.amount),
            "payment_date": p.payment_date.isoformat(),
            "payment_mode": p.payment_mode,
            "reference_number": p.reference_number,
            "remarks": p.remarks,
            "status": p.status,
            "receipt_number": rec_no,
            "receipt_pdf_url": pdf_url,
            "whatsapp_url": links["whatsapp_url"],
            "sms_url": links["sms_url"],
            "created_at": p.created_at.isoformat(),
        })

    return {"students": student_rows, "collections": collections}


@router.post("/fees/collect")
def teacher_collect_student_fee(
    payload: TeacherFeeCollectRequest,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    st = db.query(Student).filter(Student.id == payload.student_id, Student.is_active == True).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")

    valid_modes = {"CASH", "UPI", "BANK_TRANSFER", "OTHER"}
    mode = payload.payment_mode.strip().upper().replace(" ", "_")
    if mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Payment mode must be one of: {', '.join(sorted(valid_modes))}.")

    if payload.idempotency_key and db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first():
        raise HTTPException(status_code=409, detail="Duplicate fee collection blocked.")

    if payload.reference_number and db.query(Payment).filter(Payment.reference_number == payload.reference_number.strip()).first():
        raise HTTPException(status_code=409, detail="A fee collection with this reference number already exists.")

    fee = db.query(Fee).filter(Fee.student_id == st.id).order_by(Fee.id.desc()).first()
    if not fee:
        ay = db.query(AcademicYear).filter(AcademicYear.is_current == True).first() or db.query(AcademicYear).first()
        init_total = float(payload.total_fees if payload.total_fees is not None else 0.0)
        fee = Fee(
            student_id=st.id,
            academic_year_id=ay.id,
            total_fees=init_total,
            paid_amount=0,
            pending_amount=init_total,
        )
        db.add(fee)
        db.flush()
    elif payload.total_fees is not None:
        fee.total_fees = float(payload.total_fees)
        fee.pending_amount = max(0.0, float(fee.total_fees) - float(fee.paid_amount))

    pay = Payment(
        fee_id=fee.id,
        student_id=st.id,
        amount=payload.amount,
        payment_date=payload.payment_date or date.today(),
        payment_mode=mode,
        reference_number=payload.reference_number.strip() if payload.reference_number else None,
        idempotency_key=payload.idempotency_key,
        remarks=payload.remarks or f"Collected by {t.teacher_name}",
        status="PENDING",
        recorded_by_user_id=current_user.id,
    )
    db.add(pay)
    db.flush()

    dispatch_group_workflow_event(
        db,
        event_type="FEE_COLLECTED_PENDING",
        title="Fee Collected — Pending Admin Verification",
        message=f"{t.teacher_name} collected Rs. {payload.amount:,.2f} ({mode}) from {st.student_name} ({st.student_code}). Sent to Admin for verification.",
        entity_id=str(pay.id),
    )
    log_audit(db, current_user.id, "TEACHER_COLLECT_FEE", "payment", str(pay.id), {"student": st.student_code, "amount": payload.amount}, request)
    db.commit()
    return {
        "id": pay.id,
        "status": pay.status,
        "message": f"Collected Rs. {payload.amount:,.2f} from {st.student_name} ({st.student_code}). Sent to Admin for verification.",
    }


@router.get("/fees/{payment_id}/receipt-pdf")
def teacher_download_fee_receipt_pdf(
    payment_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    pay = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Fee payment record not found.")
    if pay.status != "VERIFIED":
        raise HTTPException(status_code=400, detail="Official PDF receipt is generated only after Admin verifies the payment.")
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


# ---------------- TEACHER BANK DETAILS & SALARY PAYOUTS ----------------

@router.get("/salary")
def get_teacher_salary_and_bank(
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    payouts = (
        db.query(TeacherSalaryPayout)
        .filter(TeacherSalaryPayout.teacher_id == t.id)
        .order_by(TeacherSalaryPayout.created_at.desc(), TeacherSalaryPayout.id.desc())
        .all()
    )
    out_payouts = []
    for p in payouts:
        tok = create_signed_payload({"salid": p.id}, expire_minutes=60 * 24 * 60) if p.status == "PAID" else None
        out_payouts.append({
            "id": p.id,
            "month_label": p.month_label,
            "base_salary": float(p.base_salary),
            "bonus": float(p.bonus),
            "deductions": float(p.deductions),
            "net_amount": float(p.net_amount),
            "payment_mode": p.payment_mode,
            "transaction_reference": p.transaction_reference,
            "slip_number": p.slip_number,
            "status": p.status,
            "remarks": p.remarks,
            "paid_at": p.paid_at.isoformat() if p.paid_at else None,
            "created_at": p.created_at.isoformat(),
            "slip_pdf_url": f"https://aktp-backend-production.up.railway.app/api/public/salary-slip/pdf?token={tok}" if tok else None,
        })

    return {
        "bank_details": {
            "bank_account_holder": t.bank_account_holder or t.teacher_name,
            "bank_name": t.bank_name or "",
            "bank_account_number": t.bank_account_number or "",
            "bank_ifsc": t.bank_ifsc or "",
            "upi_id": t.upi_id or "",
        },
        "payouts": out_payouts,
    }


@router.put("/bank-details")
def save_teacher_bank_details(
    payload: TeacherBankDetailsUpdate,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    t.bank_account_holder = payload.bank_account_holder.strip()
    t.bank_name = payload.bank_name.strip()
    t.bank_account_number = payload.bank_account_number.strip()
    t.bank_ifsc = payload.bank_ifsc.strip().upper()
    t.upi_id = (payload.upi_id or "").strip() or None

    dispatch_group_workflow_event(
        db,
        event_type="TEACHER_BANK_DETAILS",
        title="Teacher Bank Details Sent to Admin",
        message=f"{t.teacher_name} ({t.teacher_code}) updated Bank Details ({t.bank_name}, IFSC {t.bank_ifsc}) for salary payouts.",
        entity_id=t.teacher_code,
    )
    log_audit(db, current_user.id, "UPDATE_TEACHER_BANK", "teacher", str(t.id), {"bank_name": t.bank_name}, request)
    db.commit()
    return {"message": "Bank details saved and sent to Administrator for salary payouts!"}


@router.post("/salary/request")
def request_teacher_salary_payout(
    payload: TeacherSalaryRequestCreate,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    if not (t.bank_account_number or t.upi_id):
        raise HTTPException(status_code=400, detail="Please save your Bank Account Details or UPI ID first.")

    p = TeacherSalaryPayout(
        teacher_id=t.id,
        month_label=payload.month_label.strip(),
        base_salary=payload.requested_amount,
        bonus=0,
        deductions=0,
        net_amount=payload.requested_amount,
        payment_mode="BANK_TRANSFER" if t.bank_account_number else "UPI",
        status="PENDING",
        remarks=payload.remarks,
    )
    db.add(p)
    db.flush()
    dispatch_group_workflow_event(
        db,
        event_type="SALARY_REQUESTED",
        title="Teacher Salary Payout Request",
        message=f"{t.teacher_name} ({t.teacher_code}) submitted salary request for {p.month_label}: Rs. {payload.requested_amount:,.2f}.",
        entity_id=str(p.id),
    )
    log_audit(db, current_user.id, "REQUEST_SALARY_PAYOUT", "salary", str(p.id), {"month": p.month_label, "amount": payload.requested_amount}, request)
    db.commit()
    return {"id": p.id, "status": "PENDING", "message": f"Salary payout request for {p.month_label} sent to Admin!"}


@router.get("/salary/{payout_id}/slip-pdf")
def teacher_download_salary_slip_pdf(
    payout_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    payout = (
        db.query(TeacherSalaryPayout)
        .filter(TeacherSalaryPayout.id == payout_id, TeacherSalaryPayout.teacher_id == t.id)
        .first()
    )
    if not payout:
        raise HTTPException(status_code=404, detail="Salary record not found.")
    if payout.status != "PAID":
        raise HTTPException(status_code=400, detail="Salary slip PDF is available once Admin completes the payout.")
    settings = get_or_create_settings(db)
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


@router.get("/question-papers/{paper_id}/pdf")
def download_question_paper_pdf(
    paper_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    settings = get_or_create_settings(db)
    pdf_bytes = resolve_question_paper_pdf_bytes(
        qp,
        settings=settings,
        confidential_mode=False,
        submitted_at_str=_fmt_ist(qp.created_at),
        downloaded_at_str=_fmt_ist(datetime.utcnow()),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_QuestionPaper_{qp.id}.pdf"'},
    )


def _generate_answer_scheme_impl(qp: QuestionPaper, db: Session) -> dict:
    settings = get_or_create_settings(db)
    api_key = getattr(settings, "gemini_api_key", None) or GEMINI_API_KEY
    mode = "STRUCTURED_FALLBACK"
    q_list = list(qp.questions)

    if api_key and q_list:
        try:
            q_payload = [
                {
                    "order_index": q.order_index or idx,
                    "question_type": q.question_type,
                    "marks": float(q.marks),
                    "question_text": q.question_text,
                    "options": [f"({o.option_label}) {o.option_text}" for o in q.options],
                }
                for idx, q in enumerate(q_list, start=1)
            ]
            prompt = (
                f"Generate a complete Board-Style Scheme of Valuation & Model Answer Key JSON for these questions "
                f"({qp.school_class.name if qp.school_class else ''}, Subject: {qp.subject.name if qp.subject else ''}):\n"
                f"{json.dumps(q_payload)}\n\n"
                f'Return STRICT JSON ONLY: {{"evaluation_scheme": "...", "answers": [{{"order_index": 1, "correct_answer": "Model answer", "explanation": "Stepwise mark split e.g. Formula 1M + Steps 2M"}}]}}'
            )
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}",
                json={
                    "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json", "maxOutputTokens": 2800},
                },
                timeout=22.0,
            )
            if r.status_code == 200:
                cands = r.json().get("candidates") or []
                parts = cands[0].get("content", {}).get("parts", []) if cands else []
                raw = re.sub(r"^```json\s*|\s*```$", "", "".join(p.get("text", "") for p in parts).strip(), flags=re.I).strip()
                parsed = json.loads(raw)
                ans_map = {int(a.get("order_index", 0)): a for a in (parsed.get("answers") or []) if a.get("order_index")}
                if parsed.get("evaluation_scheme"):
                    qp.evaluation_scheme = str(parsed["evaluation_scheme"]).strip()
                for idx, q in enumerate(q_list, start=1):
                    item = ans_map.get(q.order_index or idx) or ans_map.get(idx)
                    if item:
                        if item.get("correct_answer"):
                            q.correct_answer = str(item["correct_answer"]).strip()
                        if item.get("explanation"):
                            q.explanation = str(item["explanation"]).strip()
                mode = "GEMINI_LIVE"
        except Exception:
            pass

    for q in q_list:
        m_val = float(q.marks or 1)
        if not (q.correct_answer or "").strip():
            if q.options:
                corr = [f"({o.option_label}) {o.option_text}" for o in q.options if o.is_correct]
                q.correct_answer = ", ".join(corr) or f"({q.options[0].option_label}) {q.options[0].option_text}"
            elif q.match_pairs:
                q.correct_answer = "; ".join(f"{p.get('left', '')} -> {p.get('right', '')}" for p in q.match_pairs)
            else:
                q.correct_answer = f"Model solution covering key principles of: {q.question_text[:80]}"
        if not (q.explanation or "").strip():
            q.explanation = (
                "1 mark for exact answer key."
                if m_val <= 1
                else f"Stepwise marks split: Key statement/formula ({round(m_val * 0.4, 1):g}M) + Method/Steps/Conclusion ({round(m_val * 0.6, 1):g}M)."
            )
    if not (qp.evaluation_scheme or "").strip():
        qp.evaluation_scheme = "Stepwise marking strictly followed as per AK Tuition Scheme of Valuation."
    db.commit()
    return {
        "id": qp.id,
        "mode": mode,
        "message": f"Separate Scheme of Valuation & Answer Key generated for AKQP-{qp.id} ({mode})!",
    }


def _update_manual_scheme_impl(qp: QuestionPaper, payload: ManualSchemeUpdateRequest, db: Session) -> dict:
    if payload.evaluation_scheme is not None:
        qp.evaluation_scheme = payload.evaluation_scheme.strip()
    by_id = {q.id: q for q in qp.questions}
    by_order = {q.order_index: q for q in qp.questions}
    for item in payload.items or []:
        q = by_id.get(item.question_id) if item.question_id else by_order.get(item.order_index)
        if not q:
            continue
        if item.correct_answer is not None:
            q.correct_answer = item.correct_answer.strip()
        if item.explanation is not None:
            q.explanation = item.explanation.strip()
    db.commit()
    return {
        "id": qp.id,
        "message": f"Manual Answer Scheme & Key Valuation Points saved for AKQP-{qp.id}.",
    }


def _toggle_quiz_link_impl(qp: QuestionPaper, enable: Optional[bool], actor_name: str, db: Session) -> dict:
    if not qp.share_code:
        qp.share_code = f"AKQZ-{secrets.token_hex(3).upper()}"
    next_state = (not bool(getattr(qp, "quiz_link_enabled", True))) if enable is None else bool(enable)
    qp.quiz_link_enabled = next_state
    if next_state:
        qp.is_online_test = True
        qp.is_published = True
    quiz_url = f"https://aktp-backend-production.up.railway.app/quiz/{qp.share_code}"
    if next_state:
        dispatch_group_workflow_event(
            db,
            event_type="QUIZ_LINK_ENABLED",
            title="Live Quiz Link Enabled",
            message=f"{actor_name} enabled live Quiz Link for '{qp.title}' ({qp.school_class.name if qp.school_class else ''}): {quiz_url}",
            entity_id=qp.share_code,
        )
    db.commit()
    return {
        "id": qp.id,
        "share_code": qp.share_code,
        "quiz_link_enabled": bool(qp.quiz_link_enabled),
        "quiz_url": quiz_url,
        "message": (
            f"Direct Student Quiz Link ENABLED ({quiz_url}). Share this link with students!"
            if next_state
            else f"Direct Student Quiz Link paused for {qp.share_code}."
        ),
    }


@router.post("/question-papers/{paper_id}/generate-scheme")
def teacher_generate_answer_scheme_for_paper(
    paper_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _generate_answer_scheme_impl(qp, db)


@router.put("/question-papers/{paper_id}/scheme")
def teacher_update_manual_scheme(
    paper_id: int,
    payload: ManualSchemeUpdateRequest,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _update_manual_scheme_impl(qp, payload, db)


@router.post("/question-papers/{paper_id}/toggle-quiz-link")
def teacher_toggle_quiz_link(
    paper_id: int,
    enable: Optional[bool] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _toggle_quiz_link_impl(qp, enable, t.teacher_name, db)


@router.get("/question-papers/{paper_id}/scheme-pdf")
def teacher_download_answer_scheme_pdf(
    paper_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id, QuestionPaper.teacher_id == t.id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    settings = get_or_create_settings(db)
    pdf_bytes = generate_answer_scheme_pdf(
        tuition_name=settings.tuition_name,
        logo_path=settings.logo_path,
        title=qp.title,
        class_name=f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
        subject_name=qp.subject.name if qp.subject else "",
        duration_minutes=qp.duration_minutes,
        total_marks=float(qp.total_marks),
        evaluation_scheme=qp.evaluation_scheme or "",
        director_name=settings.director_name,
        paper_id=qp.id,
        exam_name=qp.examination.name if qp.examination else qp.title,
        subject_code=qp.subject.code if qp.subject else None,
        generated_at_str=_fmt_ist(datetime.utcnow()),
        questions=[
            {
                "question_type": q.question_type,
                "question_text": q.question_text,
                "marks": float(q.marks),
                "correct_answer": q.correct_answer,
                "explanation": q.explanation,
                "match_pairs": q.match_pairs,
                "options": [{"option_label": o.option_label, "option_text": o.option_text, "is_correct": o.is_correct} for o in q.options],
            }
            for q in qp.questions
        ],
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AK_Answer_Scheme_AKQP_{qp.id}.pdf"'},
    )


@router.get("/test-attempts")
def list_student_test_attempts(
    paper_id: Optional[int] = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    q = db.query(StudentTestAttempt).join(QuestionPaper).filter(QuestionPaper.teacher_id == t.id)
    if paper_id:
        q = q.filter(StudentTestAttempt.question_paper_id == paper_id)
    attempts = q.order_by(StudentTestAttempt.started_at.desc()).all()
    return [
        {
            "id": a.id,
            "question_paper_id": a.question_paper_id,
            "paper_title": a.question_paper.title if a.question_paper else "",
            "student_code": a.student.student_code if a.student else "",
            "student_name": a.student.student_name if a.student else "",
            "status": a.status,
            "total_score": float(a.total_score),
            "max_score": float(a.max_score),
            "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
            "answers": [
                {
                    "answer_id": ans.id,
                    "question_id": ans.question_id,
                    "question_type": ans.question.question_type if ans.question else "",
                    "question_text": ans.question.question_text if ans.question else "",
                    "max_marks": float(ans.question.marks) if ans.question else 0,
                    "answer_text": ans.answer_text,
                    "selected_option_id": ans.selected_option_id,
                    "marks_awarded": float(ans.marks_awarded) if ans.marks_awarded is not None else None,
                    "teacher_comment": ans.teacher_comment,
                }
                for ans in a.answers
            ],
        }
        for a in attempts
    ]


@router.post("/test-attempts/{attempt_id}/evaluate")
def evaluate_test_attempt(
    attempt_id: int,
    payload: AttemptEvaluationInput,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    attempt = db.query(StudentTestAttempt).filter(StudentTestAttempt.id == attempt_id).first()
    if not attempt or not attempt.question_paper or attempt.question_paper.teacher_id != t.id:
        raise HTTPException(status_code=404, detail="Test attempt not found or unauthorized.")

    ans_map = {a.id: a for a in attempt.answers}
    for ev in payload.evaluations:
        ans = ans_map.get(ev.answer_id)
        if not ans:
            continue
        max_q = float(ans.question.marks) if ans.question else 0
        if ev.marks_awarded > max_q:
            raise HTTPException(status_code=400, detail=f"Awarded marks ({ev.marks_awarded}) cannot exceed question marks ({max_q}).")
        ans.marks_awarded = ev.marks_awarded
        ans.teacher_comment = ev.teacher_comment

    attempt.total_score = sum(float(a.marks_awarded or 0) for a in attempt.answers)
    attempt.status = "EVALUATED"
    attempt.evaluated_by_user_id = current_user.id
    attempt.teacher_feedback = payload.teacher_feedback
    qp = attempt.question_paper
    qp.allow_result_view = True

    st = attempt.student
    dispatches = []
    if st:
        settings = get_or_create_settings(db)
        msg = (
            f"AK TUITION Quiz Result Published! Student: {st.student_name} ({st.student_code}), "
            f"Quiz: {qp.title}, Verified Score: {float(attempt.total_score)}/{float(attempt.max_score)}. "
            f"Log in to Student Portal or open quiz link to review verified answers."
        )
        phone = st.student_phone or st.parent_phone
        if phone:
            res = send_notification(
                db,
                recipient_phone=phone,
                channel="WHATSAPP",
                notification_type="QUIZ_RESULT_PUBLISHED",
                message=msg,
                dedup_key=f"quiz-eval-{attempt.id}-{st.id}",
                recipient_user_id=st.user_id,
                student_id=st.id,
            )
            dispatches.append({"student_code": st.student_code, "phone": phone, "status": res.status, **build_direct_links(phone, msg)})
    dispatch_group_workflow_event(
        db,
        event_type="QUIZ_RESULT_VERIFIED",
        title="Quiz Verified & Result Published",
        message=f"{t.teacher_name} verified & published '{qp.title}' score ({float(attempt.total_score)}/{float(attempt.max_score)}) for {st.student_name if st else 'Student'}.",
        entity_id=str(attempt.id),
    )
    db.commit()
    return {
        "message": "Quiz verified & result published to Student Portal!",
        "total_score": float(attempt.total_score),
        "max_score": float(attempt.max_score),
        "dispatches": dispatches,
    }


@router.get("/revaluations")
def teacher_list_revaluations(db: Session = Depends(get_db)):
    return list_revaluations_serialized(db)


@router.post("/revaluations/{req_id}/upload-script")
async def teacher_upload_scanned_script(
    req_id: int,
    file: UploadFile = File(...),
    request: Request = None,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    raw = await file.read()
    return save_revaluation_scanned_script(
        db,
        req_id=req_id,
        raw_bytes=raw,
        filename=file.filename or "script.pdf",
        uploader_user=current_user,
        request=request,
    )


@router.post("/revaluations/{req_id}/review")
def teacher_review_revaluation(
    req_id: int,
    payload: RevaluationReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    return process_revaluation_review(
        db,
        req_id=req_id,
        action=payload.action,
        updated_marks=payload.updated_marks,
        reviewer_remarks=payload.reviewer_remarks,
        send_notifications=payload.send_notifications,
        reviewer_user=current_user,
        request=request,
    )


# ---------------- STUDENT CERTIFICATES (TEACHER CREATES -> ADMIN APPROVES & PUBLISHES) ----------------

@router.get("/certificates")
def teacher_list_certificates(current_user: User = Depends(require_roles(["teacher"])), db: Session = Depends(get_db)):
    rows = db.query(StudentCertificate).order_by(StudentCertificate.created_at.desc()).all()
    return [serialize_certificate(c) for c in rows]


@router.post("/certificates")
def teacher_create_certificate(
    payload: StudentCertificateCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    ctype = (payload.certificate_type or "COURSE_COMPLETION").strip().upper()
    if ctype not in CERTIFICATE_TYPE_TITLES:
        ctype = "CUSTOM"

    st = None
    if payload.student_id:
        st = db.query(Student).filter(Student.id == payload.student_id).first()
    elif payload.student_code:
        st = db.query(Student).filter(func.upper(Student.student_code) == payload.student_code.strip().upper()).first()

    st_name = (payload.student_name or (st.student_name if st else "") or "").strip()
    if not st_name:
        raise HTTPException(status_code=400, detail="Enter student name or select a student.")

    st_code = (payload.student_code or (st.student_code if st else "") or "").strip().upper() or None
    st_phone = (payload.student_phone or (st.student_phone if st else None) or (st.parent_phone if st else None) or "").strip() or None
    cls_name = (
        (payload.class_name or (f"{st.school_class.name} ({st.section})" if st and st.school_class else "") or "")
        .strip()
        or None
    )
    title = (payload.title or "").strip() or CERTIFICATE_TYPE_TITLES.get(ctype, "Certificate of Achievement")
    cert_code = next_certificate_code(db)

    cert = StudentCertificate(
        certificate_code=cert_code,
        certificate_type=ctype,
        title=title,
        student_id=st.id if st else None,
        student_name=st_name,
        student_code=st_code,
        student_phone=st_phone,
        class_name=cls_name,
        achievement_details=(payload.achievement_details or "").strip() or None,
        score_or_attendance=(payload.score_or_attendance or "").strip() or None,
        award_date=payload.award_date or date.today(),
        status="PENDING",
        created_by_user_id=current_user.id,
    )
    db.add(cert)
    db.flush()
    dispatch_group_workflow_event(
        db,
        event_type="CERTIFICATE_SUBMITTED",
        title="New Certificate Pending Admin Approval",
        message=f"{t.teacher_name} created {cert.title} ({cert.certificate_code}) for {cert.student_name}. Pending Admin approval & publish.",
        entity_id=cert.certificate_code,
    )
    log_audit(db, current_user.id, "CREATE_CERTIFICATE", "certificate", cert.certificate_code, {"type": ctype}, request)
    db.commit()
    db.refresh(cert)
    return {
        "certificate": serialize_certificate(cert),
        "message": f"Certificate {cert.certificate_code} created for {cert.student_name} and sent to Admin for Approval & Publishing.",
    }


@router.get("/certificates/{cert_id}/pdf")
def teacher_download_certificate_pdf(
    cert_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    cert = db.query(StudentCertificate).filter(StudentCertificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    pdf_bytes = build_certificate_pdf_bytes(db, cert)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_Certificate_{cert.certificate_code}.pdf"'},
    )


@router.delete("/certificates/{cert_id}")
def teacher_delete_certificate(
    cert_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    cert = db.query(StudentCertificate).filter(StudentCertificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    if cert.status == "PUBLISHED":
        raise HTTPException(status_code=400, detail="Published certificates can only be removed by Administrator.")
    db.delete(cert)
    db.commit()
    return {"message": f"Certificate {cert.certificate_code} deleted."}


# ---------------- TEACHER <-> ADMIN SUPPORT CHAT ----------------

def _serialize_chat_msg(m: PortalChatMessage, viewer_role: str = "teacher") -> dict:
    att_kind = getattr(m, "attachment_kind", None)
    att_name = getattr(m, "attachment_name", None)
    att_mime = getattr(m, "attachment_mime", None)
    att_data = getattr(m, "attachment_data", None)
    has_file = bool(att_data)
    q_code = getattr(m, "quiz_share_code", None)
    q_title = getattr(m, "quiz_title", None)
    q_id = getattr(m, "quiz_paper_id", None)
    qp = getattr(m, "quiz_paper", None)
    base_prefix = "/api/teacher/chat" if viewer_role == "teacher" else "/api/admin/chats"
    return {
        "id": m.id,
        "teacher_id": m.teacher_id,
        "sender_role": m.sender_role,
        "sender_name": m.sender_name,
        "message": m.message,
        "is_read": m.is_read_by_admin if m.sender_role == "teacher" else m.is_read_by_teacher,
        "created_at": m.created_at.isoformat(),
        "time_label": _fmt_ist(m.created_at),
        "attachment_kind": att_kind,
        "attachment_name": att_name,
        "attachment_mime": att_mime,
        "has_attachment": has_file,
        "attachment_url": f"{base_prefix}/attachments/{m.id}" if has_file else None,
        "attachment_preview_url": (
            att_data
            if (has_file and att_mime and att_mime.startswith("image/") and len(att_data or "") <= 350000)
            else None
        ),
        "quiz_paper_id": q_id,
        "quiz_share_code": q_code,
        "quiz_title": q_title or (qp.title if qp else None),
        "quiz_url": f"https://aktp-backend-production.up.railway.app/quiz/{q_code}" if q_code else None,
        "quiz_total_marks": float(qp.total_marks) if qp else None,
        "quiz_question_count": len(qp.questions) if qp else None,
        "quiz_duration_minutes": int(qp.duration_minutes) if qp else None,
    }


def _decode_chat_attachment(att_data: str, default_mime: str = "application/octet-stream") -> tuple[bytes, str]:
    mime = default_mime
    raw_b64 = att_data
    if att_data.startswith("data:") and "," in att_data:
        hdr, raw_b64 = att_data.split(",", 1)
        if ";" in hdr:
            mime = hdr[5:].split(";", 1)[0] or mime
    return base64.b64decode(raw_b64), mime


def _create_chat_message_impl(
    db: Session,
    *,
    teacher: Teacher,
    sender_user: User,
    sender_role: str,
    sender_name: str,
    message_text: str = "",
    quiz_paper_id: Optional[int] = None,
    attachment_name: Optional[str] = None,
    attachment_mime: Optional[str] = None,
    attachment_data: Optional[str] = None,
) -> PortalChatMessage:
    msg_text = (message_text or "").strip()
    att_kind = None
    q_code = None
    q_title = None
    clean_att_name = (attachment_name or "").strip()[:240] or None
    clean_att_mime = (attachment_mime or "").strip()[:115] or None
    clean_att_data = attachment_data

    if quiz_paper_id:
        qp = db.query(QuestionPaper).filter(QuestionPaper.id == int(quiz_paper_id)).first()
        if not qp:
            raise HTTPException(status_code=404, detail="Selected quiz / question paper not found.")
        if not qp.share_code:
            qp.share_code = f"AKQZ-{secrets.token_hex(3).upper()}"
        qp.quiz_link_enabled = True
        att_kind = "QUIZ"
        q_code = qp.share_code
        q_title = qp.title
        if not msg_text:
            msg_text = f"Live Quiz Shared: {qp.title} ({qp.share_code})"
    elif clean_att_data:
        if len(clean_att_data) > 12_000_000:
            raise HTTPException(status_code=400, detail="Attachment size exceeds 8 MB limit.")
        if not clean_att_mime and clean_att_name:
            clean_att_mime = mimetypes.guess_type(clean_att_name)[0] or "application/octet-stream"
        att_kind = "IMAGE" if (clean_att_mime or "").startswith("image/") else "FILE"
        if not msg_text:
            msg_text = f"Shared file: {clean_att_name or 'attachment'}"
    elif not msg_text:
        raise HTTPException(status_code=400, detail="Enter a message, attach a file, or select a quiz.")

    row = PortalChatMessage(
        teacher_id=teacher.id,
        sender_user_id=sender_user.id,
        sender_role=sender_role,
        sender_name=sender_name,
        message=msg_text,
        attachment_kind=att_kind,
        attachment_name=clean_att_name,
        attachment_mime=clean_att_mime,
        attachment_data=clean_att_data,
        quiz_paper_id=int(quiz_paper_id) if quiz_paper_id else None,
        quiz_share_code=q_code,
        quiz_title=q_title,
        is_read_by_admin=(sender_role == "admin"),
        is_read_by_teacher=(sender_role == "teacher"),
    )
    db.add(row)
    return row


@router.get("/chat")
def teacher_get_chat_messages(
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    rows = (
        db.query(PortalChatMessage)
        .filter(PortalChatMessage.teacher_id == t.id)
        .order_by(PortalChatMessage.created_at.asc(), PortalChatMessage.id.asc())
        .all()
    )
    unread_admin = [m for m in rows if m.sender_role == "admin" and not m.is_read_by_teacher]
    for m in unread_admin:
        m.is_read_by_teacher = True
    if unread_admin:
        db.commit()
    return {
        "teacher_id": t.id,
        "teacher_name": t.teacher_name,
        "messages": [_serialize_chat_msg(m, viewer_role="teacher") for m in rows],
    }


@router.post("/chat")
def teacher_send_chat_message(
    payload: ChatMessageCreate,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    row = _create_chat_message_impl(
        db,
        teacher=t,
        sender_user=current_user,
        sender_role="teacher",
        sender_name=t.teacher_name,
        message_text=payload.message,
        quiz_paper_id=payload.quiz_paper_id,
        attachment_name=payload.attachment_name,
        attachment_mime=payload.attachment_mime,
        attachment_data=payload.attachment_data,
    )
    dispatch_group_workflow_event(
        db,
        event_type="TEACHER_CHAT_QUERY",
        title="Teacher Live Chat Message",
        message=f"{t.teacher_name}: {row.message[:180]}",
        entity_id=str(t.id),
    )
    db.commit()
    db.refresh(row)
    return _serialize_chat_msg(row, viewer_role="teacher")


@router.post("/chat/upload")
async def teacher_upload_chat_file(
    file: UploadFile = File(...),
    message: str = Form(""),
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File must be 8 MB or smaller.")
    mime = file.content_type or mimetypes.guess_type(file.filename or "")[0] or "application/octet-stream"
    data_url = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    row = _create_chat_message_impl(
        db,
        teacher=t,
        sender_user=current_user,
        sender_role="teacher",
        sender_name=t.teacher_name,
        message_text=message,
        attachment_name=file.filename or "file",
        attachment_mime=mime,
        attachment_data=data_url,
    )
    dispatch_group_workflow_event(
        db,
        event_type="TEACHER_CHAT_FILE",
        title="Teacher Shared File in Live Chat",
        message=f"{t.teacher_name} sent '{row.attachment_name}' in live chat.",
        entity_id=str(t.id),
    )
    db.commit()
    db.refresh(row)
    return _serialize_chat_msg(row, viewer_role="teacher")


@router.get("/chat/attachments/{msg_id}")
def teacher_download_chat_attachment(
    msg_id: int,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    row = db.query(PortalChatMessage).filter(PortalChatMessage.id == msg_id, PortalChatMessage.teacher_id == t.id).first()
    if not row or not getattr(row, "attachment_data", None):
        raise HTTPException(status_code=404, detail="Chat attachment not found.")
    raw, mime = _decode_chat_attachment(row.attachment_data, row.attachment_mime or "application/octet-stream")
    fname = (row.attachment_name or f"chat_file_{row.id}").replace('"', "")
    disp = "inline" if mime == "application/pdf" or mime.startswith("image/") else "attachment"
    return Response(content=raw, media_type=mime, headers={"Content-Disposition": f'{disp}; filename="{fname}"'})


@router.post("/valuation-sheet/pdf")
def teacher_generate_valuation_front_page_pdf(
    payload: ValuationFrontPageRequest,
    current_user: User = Depends(require_roles(["teacher"])),
    db: Session = Depends(get_db),
):
    t = _get_teacher(current_user, db)
    settings = get_or_create_settings(db)
    class_name = (payload.class_name or "").strip()
    subject_name = (payload.subject_name or "").strip()
    exam_name = (payload.exam_name or "").strip()
    subject_code = (payload.subject_code or "").strip() or None
    max_marks = float(payload.max_marks or 80)
    dur_mins = int(payload.duration_minutes or 180)
    num_q = int(payload.question_rows or payload.num_questions or 10)

    if payload.paper_id:
        qp = db.query(QuestionPaper).filter(QuestionPaper.id == payload.paper_id, QuestionPaper.teacher_id == t.id).first()
        if not qp:
            raise HTTPException(status_code=404, detail="Question paper not found.")
        if not exam_name:
            exam_name = qp.examination.name if qp.examination else qp.title
        if not class_name and qp.school_class:
            class_name = f"{qp.school_class.name} ({qp.school_class.section})"
        if not subject_name and qp.subject:
            subject_name = qp.subject.name
        if not subject_code and qp.subject and qp.subject.code:
            subject_code = qp.subject.code
        max_marks = float(qp.total_marks or max_marks)
        if qp.duration_minutes:
            dur_mins = int(qp.duration_minutes)

    pdf_bytes = generate_valuation_front_page_pdf(
        tuition_name=settings.tuition_name or "AK TUITION",
        tagline=settings.tagline or "Learn • Practise • Achieve",
        logo_path=settings.logo_path,
        title=payload.title or "OFFICIAL EXAMINATION VALUATION SHEET",
        exam_name=exam_name or "Annual Examination",
        class_name=class_name or "Class / Batch",
        subject_name=subject_name or "Subject",
        subject_code=subject_code,
        exam_date_str=payload.exam_date or "",
        max_marks=max_marks,
        duration_minutes=dur_mins,
        num_questions=num_q,
        instructions=payload.instructions or "Check all answers carefully. Transfer every mark to the front sheet accurately.",
        director_name=settings.director_name or "Controller of Examinations",
        director_designation=settings.director_designation or "Controller of Examinations, AK Tuition",
        signature_path=settings.director_signature_path,
    )
    safe_name = re.sub(r"[^A-Za-z0-9_-]+", "_", (exam_name or subject_name or "Valuation_Front_Page")).strip("_") or "Valuation_Front_Page"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Valuation_Front_Page_{safe_name}.pdf"'},
    )
