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
    if rtype not in {"REVALUATION", "RE_ENTRY"}:
        raise HTTPException(status_code=400, detail="Request type must be REVALUATION or RE_ENTRY.")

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
