import base64
import csv
import io
import mimetypes
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import LOGOS_DIR, SIGNATURES_DIR, STUDENT_PHOTOS_DIR
from app.database import get_db
from app.models import (
    AcademicYear,
    Announcement,
    Attendance,
    AuditLog,
    ClassSubject,
    ContactInquiry,
    Examination,
    ExaminationSubject,
    Fee,
    FeeReceipt,
    Mark,
    Notification,
    OtpCode,
    Parent,
    PartnerPaperDispatch,
    PasswordResetToken,
    Payment,
    PortalChatMessage,
    Question,
    QuestionOption,
    QuestionPaper,
    ResultApproval,
    RevaluationRequest,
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
    TeacherAttendance,
    TeacherSalaryPayout,
    User,
)
from app.schemas import (
    AdminFeeReviewRequest,
    AdminPartnerDispatchRequest,
    AdminSalaryPayRequest,
    AnnouncementCreate,
    BulkRecordDeleteRequest,
    ChatMessageCreate,
    ClassCreate,
    ClassSubjectAssign,
    CredentialsPdfRequest,
    ExaminationCreate,
    ExaminationUpdate,
    FeeUpdate,
    GatewayTestRequest,
    ManualSchemeUpdateRequest,
    NotificationDispatchRequest,
    OfficialCircularSendRequest,
    ParentConsentUpdate,
    PartnerAccountCreate,
    PaymentCreate,
    PortalWipeRequest,
    PublishAllResultsRequest,
    QpdsDispatchRequest,
    QuestionPaperAdminApproveRequest,
    QuestionPaperCreate,
    QuestionPaperParseTextRequest,
    ResultApprovalAction,
    RevaluationReviewRequest,
    SettingsUpdate,
    StaffCreateRequest,
    StudentCertificateReviewRequest,
    StudentCreate,
    StudentUpdate,
    SubjectCreate,
    TeacherAiQuestionPaperRequest,
    TeacherAssignmentCreate,
    TeacherAttendanceEntry,
    TeacherCreate,
    TeacherUpdate,
)
from app.security import create_signed_payload, hash_password, log_audit, require_roles
from app.services.excel_generator import generate_excel_report
from app.services.helpers import (
    build_certificate_pdf_bytes,
    build_circular_pdf_bytes,
    build_overall_marksheet_payload,
    compute_class_rank,
    compute_grade,
    dispatch_official_circular_notifications,
    generate_next_student_code,
    generate_unique_password,
    get_or_create_settings,
    hard_delete_student_record,
    list_revaluations_serialized,
    next_circular_reference,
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
from app.services.pdf_generator import (
    generate_answer_scheme_pdf,
    generate_branded_table_pdf,
    generate_fee_receipt_pdf,
    generate_marks_card_pdf,
    generate_overall_result_sheet_pdf,
    generate_question_paper_pdf,
    generate_salary_slip_pdf,
    result_division,
)
from app.services.qp_text_parser import resolve_question_paper_pdf_bytes

IST_TZ = timezone(timedelta(hours=5, minutes=30))


def _fmt_ist(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return aware.astimezone(IST_TZ).strftime("%d %b %Y %I:%M %p IST")

router = APIRouter(
    prefix="/api/admin",
    tags=["Administrator"],
    dependencies=[Depends(require_roles(["admin"]))],
)


def _get_current_year(db: Session) -> AcademicYear:
    yr = db.query(AcademicYear).filter(AcademicYear.is_current == True).first()
    if not yr:
        yr = db.query(AcademicYear).first()
    if not yr:
        yr = AcademicYear(name="2026-2027", start_date=date(2026, 4, 1), end_date=date(2027, 3, 31), is_current=True)
        db.add(yr)
        db.flush()
    return yr


@router.get("/dashboard")
def admin_dashboard(db: Session = Depends(get_db)):
    total_students = db.query(Student).filter(Student.is_active == True).count()
    total_teachers = db.query(Teacher).filter(Teacher.is_active == True).count()
    total_classes = db.query(SchoolClass).filter(SchoolClass.is_active == True).count()

    fee_totals = db.query(
        func.coalesce(func.sum(Fee.paid_amount), 0),
        func.coalesce(func.sum(Fee.pending_amount), 0),
    ).first()
    total_fees_collected = float(fee_totals[0] or 0)
    pending_fees = float(fee_totals[1] or 0)

    today = date.today()
    today_total = db.query(Attendance).filter(Attendance.attendance_date == today).count()
    today_present = db.query(Attendance).filter(Attendance.attendance_date == today, Attendance.status == "PRESENT").count()
    today_attendance_pct = round((today_present / today_total) * 100, 1) if today_total else 0.0

    all_att_total = db.query(Attendance).count()
    all_att_present = db.query(Attendance).filter(Attendance.status == "PRESENT").count()
    overall_attendance_pct = round((all_att_present / all_att_total) * 100, 1) if all_att_total else 0.0

    upcoming_exams = db.query(Examination).filter(Examination.status == "SCHEDULED", Examination.end_date >= today).count()
    published_results = db.query(ResultApproval).filter(ResultApproval.status == "PUBLISHED").count()
    pending_result_approvals = db.query(ResultApproval).filter(ResultApproval.status == "PENDING").count()
    active_practice_tests = db.query(QuestionPaper).filter(QuestionPaper.is_online_test == True, QuestionPaper.is_published == True).count()

    # Chart 1: Monthly fee collection
    payments = db.query(Payment).order_by(Payment.payment_date.asc()).all()
    monthly_fee_map = {}
    for p in payments:
        key = p.payment_date.strftime("%b %Y")
        monthly_fee_map[key] = monthly_fee_map.get(key, 0.0) + float(p.amount)
    monthly_fee_collection = [{"month": k, "amount": round(v, 2)} for k, v in monthly_fee_map.items()]

    # Chart 2: Student enrollment growth by admission month
    students = db.query(Student).order_by(Student.admission_date.asc()).all()
    enroll_map = {}
    running = 0
    for st in students:
        key = st.admission_date.strftime("%b %Y")
        running += 1
        enroll_map[key] = running
    enrollment_growth = [{"month": k, "students": v} for k, v in enroll_map.items()]

    # Chart 3: Attendance statistics (by recent dates)
    att_rows = (
        db.query(Attendance.attendance_date, Attendance.status, func.count(Attendance.id))
        .group_by(Attendance.attendance_date, Attendance.status)
        .order_by(Attendance.attendance_date.desc())
        .limit(20)
        .all()
    )
    att_date_map = {}
    for d, st_val, cnt in att_rows:
        ds = d.isoformat()
        if ds not in att_date_map:
            att_date_map[ds] = {"date": ds, "present": 0, "absent": 0}
        if st_val == "PRESENT":
            att_date_map[ds]["present"] += cnt
        else:
            att_date_map[ds]["absent"] += cnt
    attendance_stats = sorted(att_date_map.values(), key=lambda x: x["date"])

    # Chart 4: Examination performance (avg % per exam)
    published_marks = db.query(Mark).filter(Mark.status == "PUBLISHED").all()
    exam_perf_map = {}
    for m in published_marks:
        ename = m.examination.name if m.examination else f"Exam {m.examination_id}"
        if ename not in exam_perf_map:
            exam_perf_map[ename] = {"obtained": 0.0, "max": 0.0}
        exam_perf_map[ename]["obtained"] += float(m.marks_obtained)
        exam_perf_map[ename]["max"] += float(m.max_marks)
    exam_performance = [
        {"exam": k, "average_pct": round((v["obtained"] / v["max"]) * 100, 1) if v["max"] else 0}
        for k, v in exam_perf_map.items()
    ]

    # Chart 5: Class-wise results
    class_perf_map = {}
    for m in published_marks:
        cname = m.student.school_class.name if m.student and m.student.school_class else "Unknown"
        if cname not in class_perf_map:
            class_perf_map[cname] = {"obtained": 0.0, "max": 0.0}
        class_perf_map[cname]["obtained"] += float(m.marks_obtained)
        class_perf_map[cname]["max"] += float(m.max_marks)
    class_wise_results = [
        {"class_name": k, "average_pct": round((v["obtained"] / v["max"]) * 100, 1) if v["max"] else 0}
        for k, v in class_perf_map.items()
    ]

    # Chart 6: Subject-wise performance
    subj_perf_map = {}
    for m in published_marks:
        sname = m.subject.name if m.subject else f"Sub {m.subject_id}"
        if sname not in subj_perf_map:
            subj_perf_map[sname] = {"obtained": 0.0, "max": 0.0}
        subj_perf_map[sname]["obtained"] += float(m.marks_obtained)
        subj_perf_map[sname]["max"] += float(m.max_marks)
    subject_wise_performance = [
        {"subject": k, "average_pct": round((v["obtained"] / v["max"]) * 100, 1) if v["max"] else 0}
        for k, v in subj_perf_map.items()
    ]

    return {
        "cards": {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_classes": total_classes,
            "total_fees_collected": total_fees_collected,
            "pending_fees": pending_fees,
            "today_attendance_present": today_present,
            "today_attendance_total": today_total,
            "today_attendance_pct": today_attendance_pct,
            "overall_attendance_pct": overall_attendance_pct,
            "upcoming_examinations": upcoming_exams,
            "published_results": published_results,
            "pending_result_approvals": pending_result_approvals,
            "active_practice_tests": active_practice_tests,
        },
        "charts": {
            "monthly_fee_collection": monthly_fee_collection,
            "enrollment_growth": enrollment_growth,
            "attendance_stats": attendance_stats,
            "exam_performance": exam_performance,
            "class_wise_results": class_wise_results,
            "subject_wise_performance": subject_wise_performance,
        },
    }


# ---------------- STUDENT MANAGEMENT ----------------

def _serialize_student(st: Student, db: Session) -> dict:
    fee = db.query(Fee).filter(Fee.student_id == st.id).order_by(Fee.id.desc()).first()
    return {
        "id": st.id,
        "student_code": st.student_code,
        "student_name": st.student_name,
        "date_of_birth": st.date_of_birth.isoformat() if st.date_of_birth else None,
        "gender": st.gender,
        "class_id": st.class_id,
        "class_name": st.school_class.name if st.school_class else "",
        "section": st.section,
        "address": st.address,
        "student_phone": st.student_phone,
        "parent_id": st.parent_id,
        "parent_name": st.parent_name,
        "parent_phone": st.parent_phone,
        "parent_username": st.parent.user.username if st.parent and st.parent.user else None,
        "admission_date": st.admission_date.isoformat() if st.admission_date else None,
        "photo_path": st.photo_path,
        "assigned_teacher_id": st.assigned_teacher_id,
        "assigned_teacher_name": st.assigned_teacher.teacher_name if st.assigned_teacher else None,
        "total_fees": float(fee.total_fees) if fee else 0.0,
        "paid_fees": float(fee.paid_amount) if fee else 0.0,
        "pending_fees": float(fee.pending_amount) if fee else 0.0,
        "is_active": st.is_active,
        "username": st.user.username if st.user else st.student_code,
    }


@router.get("/students")
def list_students(
    search: Optional[str] = None,
    class_id: Optional[int] = None,
    active_only: Optional[bool] = None,
    db: Session = Depends(get_db),
):
    q = db.query(Student)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    if active_only is not None:
        q = q.filter(Student.is_active == active_only)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Student.student_name.ilike(like))
            | (Student.student_code.ilike(like))
            | (Student.parent_name.ilike(like))
            | (Student.parent_phone.ilike(like))
        )
    students = q.order_by(Student.student_code.asc()).all()
    return [_serialize_student(s, db) for s in students]


@router.post("/students")
def create_student(payload: StudentCreate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    cls_obj = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls_obj:
        raise HTTPException(status_code=404, detail="Selected class does not exist.")

    student_role = db.query(Role).filter(Role.name == "student").first()
    parent_role = db.query(Role).filter(Role.name == "parent").first()
    year = _get_current_year(db)

    student_code = generate_next_student_code(db)
    s_pwd = (payload.student_password or "").strip() or generate_unique_password("AK")
    s_user = User(
        username=student_code,
        email=f"{student_code.lower()}@student.aktuition.edu.in",
        phone=payload.student_phone or payload.parent_phone,
        full_name=payload.student_name.strip(),
        password_hash=hash_password(s_pwd),
        role_id=student_role.id,
        is_active=True,
    )
    db.add(s_user)
    db.flush()

    # Reuse parent if phone matches or create new parent account
    parent_obj = db.query(Parent).filter(Parent.phone == payload.parent_phone.strip()).first()
    created_parent_username = None
    parent_pwd_out = None
    parent_is_new = False
    if not parent_obj:
        parent_is_new = True
        p_uname = (payload.parent_username or f"parent_{student_code.lower()}").strip()
        if db.query(User).filter(User.username == p_uname).first():
            p_uname = f"parent_{student_code.lower()}_{uuid.uuid4().hex[:4]}"
        p_pwd = (payload.parent_password or "").strip() or generate_unique_password("PR")
        parent_pwd_out = p_pwd
        p_user = User(
            username=p_uname,
            email=payload.parent_email,
            phone=payload.parent_phone.strip(),
            full_name=payload.parent_name.strip(),
            password_hash=hash_password(p_pwd),
            role_id=parent_role.id,
            is_active=True,
        )
        db.add(p_user)
        db.flush()
        parent_obj = Parent(
            user_id=p_user.id,
            parent_name=payload.parent_name.strip(),
            phone=payload.parent_phone.strip(),
            email=payload.parent_email,
            address=payload.address,
        )
        db.add(parent_obj)
        db.flush()
        created_parent_username = p_uname
    else:
        created_parent_username = parent_obj.user.username if parent_obj.user else None

    student = Student(
        user_id=s_user.id,
        student_code=student_code,
        student_name=payload.student_name.strip(),
        date_of_birth=payload.date_of_birth,
        gender=payload.gender,
        class_id=payload.class_id,
        section=payload.section or cls_obj.section,
        address=payload.address,
        student_phone=payload.student_phone,
        parent_id=parent_obj.id,
        parent_name=payload.parent_name.strip(),
        parent_phone=payload.parent_phone.strip(),
        admission_date=payload.admission_date or date.today(),
        assigned_teacher_id=payload.assigned_teacher_id,
        is_active=True,
    )
    db.add(student)
    db.flush()

    db.add(StudentEnrollment(
        student_id=student.id,
        class_id=cls_obj.id,
        academic_year_id=year.id,
        roll_number=student_code,
        enrolled_date=student.admission_date,
        status="ACTIVE",
    ))

    total_fee = float(payload.total_fees if payload.total_fees is not None else 0.0)
    db.add(Fee(
        student_id=student.id,
        academic_year_id=year.id,
        total_fees=total_fee,
        paid_amount=0,
        pending_amount=total_fee,
    ))

    welcome_msg = (
        f"Welcome to AK Tuition! Student {student.student_name} ({student_code}) registered in {cls_obj.name} ({student.section}). "
        f"Student ID: {student_code}, Password: {s_pwd}."
    )
    send_notification(
        db,
        recipient_phone=parent_obj.phone,
        channel="WHATSAPP",
        notification_type="WELCOME_CREDENTIAL",
        message=welcome_msg,
        dedup_key=f"ADMIN_ADD_{student_code}",
        recipient_user_id=parent_obj.user_id,
        student_id=student.id,
        parent_id=parent_obj.id,
    )
    dispatch_group_workflow_event(
        db,
        event_type="STUDENT_REGISTERED",
        title="Student Registered by Admin",
        message=f"{student.student_name} ({student_code}) added to {cls_obj.name} ({student.section}).",
        entity_id=student_code,
    )
    log_audit(db, current_user.id, "CREATE_STUDENT", "student", student_code, {"name": student.student_name}, request)
    db.commit()
    db.refresh(student)

    res = _serialize_student(student, db)
    res["generated_credentials"] = {
        "student_name": student.student_name,
        "student_code": student_code,
        "student_username": student_code,
        "student_password": s_pwd,
        "parent_name": parent_obj.parent_name,
        "parent_username": created_parent_username,
        "parent_phone": parent_obj.phone,
        "parent_password": parent_pwd_out if parent_is_new else None,
        "parent_is_new": parent_is_new,
    }
    return res


@router.post("/students/{student_id}/reset-credentials")
def reset_student_and_parent_credentials(
    student_id: int,
    reset_parent: bool = True,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st or not st.user:
        raise HTTPException(status_code=404, detail="Student not found.")

    new_student_pwd = generate_unique_password("AK")
    st.user.password_hash = hash_password(new_student_pwd)

    new_parent_pwd = None
    if reset_parent and st.parent and st.parent.user:
        new_parent_pwd = generate_unique_password("PR")
        st.parent.user.password_hash = hash_password(new_parent_pwd)

    log_audit(db, current_user.id, "RESET_STUDENT_CREDENTIALS", "student", st.student_code, {"reset_parent": reset_parent}, request)
    db.commit()
    return {
        "student_name": st.student_name,
        "student_code": st.student_code,
        "student_username": st.user.username,
        "student_password": new_student_pwd,
        "parent_name": st.parent_name,
        "parent_username": st.parent.user.username if st.parent and st.parent.user else None,
        "parent_phone": st.parent_phone,
        "parent_password": new_parent_pwd,
        "parent_is_new": bool(new_parent_pwd),
    }


@router.put("/students/{student_id}")
def update_student(student_id: int, payload: StudentUpdate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")

    data = payload.model_dump(exclude_unset=True)
    total_fees = data.pop("total_fees", None)
    for k, v in data.items():
        setattr(st, k, v)

    if "student_name" in data and st.user:
        st.user.full_name = data["student_name"]
    if "is_active" in data and st.user:
        st.user.is_active = data["is_active"]

    if total_fees is not None:
        fee = db.query(Fee).filter(Fee.student_id == st.id).order_by(Fee.id.desc()).first()
        if fee:
            fee.total_fees = total_fees
            fee.pending_amount = max(0.0, float(total_fees) - float(fee.paid_amount))

    log_audit(db, current_user.id, "UPDATE_STUDENT", "student", st.student_code, data, request)
    db.commit()
    db.refresh(st)
    return _serialize_student(st, db)


@router.delete("/students/{student_id}")
def deactivate_or_delete_student(student_id: int, hard_delete: bool = False, request: Request = None, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")
    if hard_delete:
        code = hard_delete_student_record(db, st)
        log_audit(db, current_user.id, "DELETE_STUDENT", "student", code, None, request)
        db.commit()
        return {"message": f"Student {code} permanently deleted."}
    st.is_active = False
    if st.user:
        st.user.is_active = False
    log_audit(db, current_user.id, "DEACTIVATE_STUDENT", "student", st.student_code, None, request)
    db.commit()
    return {"message": f"Student {st.student_code} deactivated."}


@router.post("/students/{student_id}/photo")
async def upload_student_photo(student_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")
    ext = Path(file.filename or "photo.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise HTTPException(status_code=400, detail="Only PNG, JPG, JPEG, or WEBP images are allowed.")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File size exceeds 5 MB limit.")
    fname = f"{st.student_code}_{uuid.uuid4().hex[:8]}{ext}"
    dest = STUDENT_PHOTOS_DIR / fname
    dest.write_bytes(content)
    st.photo_path = f"/uploads/student_photos/{fname}"
    db.commit()
    return {"photo_path": st.photo_path}


@router.get("/students/{student_id}/history")
def get_student_academic_history(student_id: int, db: Session = Depends(get_db)):
    st = db.query(Student).filter(Student.id == student_id).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")

    marks = db.query(Mark).filter(Mark.student_id == st.id).order_by(Mark.created_at.desc()).all()
    total_att = db.query(Attendance).filter(Attendance.student_id == st.id).count()
    present_att = db.query(Attendance).filter(Attendance.student_id == st.id, Attendance.status == "PRESENT").count()
    payments = db.query(Payment).filter(Payment.student_id == st.id).order_by(Payment.payment_date.desc()).all()

    return {
        "student": _serialize_student(st, db),
        "attendance": {
            "total_working_days": total_att,
            "present_days": present_att,
            "absent_days": total_att - present_att,
            "percentage": round((present_att / total_att) * 100, 2) if total_att else 0.0,
        },
        "marks": [
            {
                "id": m.id,
                "examination": m.examination.name if m.examination else "",
                "subject": m.subject.name if m.subject else "",
                "max_marks": float(m.max_marks),
                "marks_obtained": float(m.marks_obtained),
                "grade": m.grade,
                "status": m.status,
            }
            for m in marks
        ],
        "payments": [
            {
                "id": p.id,
                "amount": float(p.amount),
                "payment_date": p.payment_date.isoformat(),
                "payment_mode": p.payment_mode,
                "receipt_number": p.receipt.receipt_number if p.receipt else None,
            }
            for p in payments
        ],
    }


# ---------------- TEACHER MANAGEMENT ----------------

@router.get("/teachers")
def list_teachers(db: Session = Depends(get_db)):
    teachers = db.query(Teacher).order_by(Teacher.teacher_code.asc()).all()
    result = []
    for t in teachers:
        assigns = [
            {
                "id": a.id,
                "class_id": a.class_id,
                "class_name": f"{a.school_class.name} ({a.school_class.section})" if a.school_class else "",
                "subject_id": a.subject_id,
                "subject_name": a.subject.name if a.subject else "",
                "is_class_teacher": a.is_class_teacher,
            }
            for a in t.assignments
        ]
        result.append({
            "id": t.id,
            "teacher_code": t.teacher_code,
            "teacher_name": t.teacher_name,
            "username": t.user.username if t.user else "",
            "qualification": t.qualification,
            "specialization": t.specialization,
            "phone": t.phone,
            "email": t.email,
            "address": t.address,
            "joining_date": t.joining_date.isoformat() if t.joining_date else None,
            "is_active": t.is_active,
            "assignments": assigns,
        })
    return result


@router.post("/teachers")
def create_teacher(payload: TeacherCreate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    if db.query(User).filter(func.lower(User.username) == payload.username.strip().lower()).first():
        raise HTTPException(status_code=400, detail="Username already exists.")
    t_role = db.query(Role).filter(Role.name == "teacher").first()
    pwd = (payload.password or "").strip() or generate_unique_password("TC")
    t_user = User(
        username=payload.username.strip(),
        email=payload.email,
        phone=payload.phone,
        full_name=payload.teacher_name.strip(),
        password_hash=hash_password(pwd),
        role_id=t_role.id,
        is_active=True,
    )
    db.add(t_user)
    db.flush()

    cnt = db.query(Teacher).count() + 1
    code = f"TCH{cnt:03d}"
    while db.query(Teacher).filter(Teacher.teacher_code == code).first():
        cnt += 1
        code = f"TCH{cnt:03d}"

    t = Teacher(
        user_id=t_user.id,
        teacher_code=code,
        teacher_name=payload.teacher_name.strip(),
        qualification=payload.qualification,
        specialization=payload.specialization,
        phone=payload.phone,
        email=payload.email,
        address=payload.address,
        joining_date=payload.joining_date or date.today(),
    )
    db.add(t)
    log_audit(db, current_user.id, "CREATE_TEACHER", "teacher", code, {"name": t.teacher_name}, request)
    db.commit()
    db.refresh(t)
    return {
        "id": t.id,
        "teacher_code": t.teacher_code,
        "teacher_name": t.teacher_name,
        "username": t_user.username,
        "teacher_password": pwd,
    }


@router.post("/teachers/{teacher_id}/reset-credentials")
def reset_teacher_credentials(
    teacher_id: int,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    t = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not t or not t.user:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    new_pwd = generate_unique_password("TC")
    t.user.password_hash = hash_password(new_pwd)
    log_audit(db, current_user.id, "RESET_TEACHER_CREDENTIALS", "teacher", t.teacher_code, None, request)
    db.commit()
    return {
        "teacher_code": t.teacher_code,
        "teacher_name": t.teacher_name,
        "username": t.user.username,
        "teacher_password": new_pwd,
    }


@router.put("/teachers/{teacher_id}")
def update_teacher(teacher_id: int, payload: TeacherUpdate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    t = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(t, k, v)
    if "teacher_name" in data and t.user:
        t.user.full_name = data["teacher_name"]
    if "is_active" in data and t.user:
        t.user.is_active = data["is_active"]
    log_audit(db, current_user.id, "UPDATE_TEACHER", "teacher", t.teacher_code, data, request)
    db.commit()
    return {"message": "Teacher updated successfully."}


@router.post("/teacher-assignments")
def assign_teacher(payload: TeacherAssignmentCreate, db: Session = Depends(get_db)):
    year = _get_current_year(db)
    existing = (
        db.query(TeacherAssignment)
        .filter(
            TeacherAssignment.teacher_id == payload.teacher_id,
            TeacherAssignment.class_id == payload.class_id,
            TeacherAssignment.subject_id == payload.subject_id,
            TeacherAssignment.academic_year_id == year.id,
        )
        .first()
    )
    if existing:
        existing.is_class_teacher = payload.is_class_teacher
        db.commit()
        return {"id": existing.id, "message": "Assignment updated."}
    ta = TeacherAssignment(
        teacher_id=payload.teacher_id,
        class_id=payload.class_id,
        subject_id=payload.subject_id,
        academic_year_id=year.id,
        is_class_teacher=payload.is_class_teacher,
    )
    db.add(ta)
    db.commit()
    db.refresh(ta)
    return {"id": ta.id, "message": "Teacher assigned successfully."}


@router.delete("/teacher-assignments/{assignment_id}")
def delete_teacher_assignment(assignment_id: int, db: Session = Depends(get_db)):
    ta = db.query(TeacherAssignment).filter(TeacherAssignment.id == assignment_id).first()
    if not ta:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    db.delete(ta)
    db.commit()
    return {"message": "Assignment removed."}


@router.get("/teacher-attendance")
def list_teacher_attendance(attendance_date: Optional[date] = None, db: Session = Depends(get_db)):
    q = db.query(TeacherAttendance)
    if attendance_date:
        q = q.filter(TeacherAttendance.attendance_date == attendance_date)
    rows = q.order_by(TeacherAttendance.attendance_date.desc()).all()
    return [
        {
            "id": r.id,
            "teacher_id": r.teacher_id,
            "teacher_code": r.teacher.teacher_code if r.teacher else "",
            "teacher_name": r.teacher.teacher_name if r.teacher else "",
            "attendance_date": r.attendance_date.isoformat(),
            "status": r.status,
            "remarks": r.remarks,
        }
        for r in rows
    ]


@router.post("/teacher-attendance")
def mark_teacher_attendance(payload: TeacherAttendanceEntry, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    existing = (
        db.query(TeacherAttendance)
        .filter(TeacherAttendance.teacher_id == payload.teacher_id, TeacherAttendance.attendance_date == payload.attendance_date)
        .first()
    )
    if existing:
        existing.status = payload.status.upper()
        existing.remarks = payload.remarks
    else:
        db.add(TeacherAttendance(
            teacher_id=payload.teacher_id,
            attendance_date=payload.attendance_date,
            status=payload.status.upper(),
            remarks=payload.remarks,
            marked_by_user_id=current_user.id,
        ))
    db.commit()
    return {"message": "Teacher attendance recorded."}


# ---------------- CLASS & SUBJECT MANAGEMENT ----------------

@router.get("/classes")
def list_classes(db: Session = Depends(get_db)):
    classes = db.query(SchoolClass).order_by(SchoolClass.grade_level.asc(), SchoolClass.section.asc()).all()
    out = []
    for c in classes:
        strength = db.query(Student).filter(Student.class_id == c.id, Student.is_active == True).count()
        class_subjs = db.query(ClassSubject).filter(ClassSubject.class_id == c.id).all()
        out.append({
            "id": c.id,
            "grade_level": c.grade_level,
            "name": c.name,
            "section": c.section,
            "capacity": c.capacity,
            "tuition_fee": float(c.tuition_fee),
            "student_strength": strength,
            "is_active": c.is_active,
            "subjects": [{"id": cs.subject.id, "name": cs.subject.name, "code": cs.subject.code} for cs in class_subjs if cs.subject],
        })
    return out


@router.post("/classes")
def create_class(payload: ClassCreate, db: Session = Depends(get_db)):
    year = _get_current_year(db)
    exists = (
        db.query(SchoolClass)
        .filter(SchoolClass.name == payload.name.strip(), SchoolClass.section == payload.section.strip(), SchoolClass.academic_year_id == year.id)
        .first()
    )
    if exists:
        raise HTTPException(status_code=400, detail="Class with this section already exists for the current academic year.")
    c = SchoolClass(
        grade_level=payload.grade_level,
        name=payload.name.strip(),
        section=payload.section.strip().upper(),
        academic_year_id=year.id,
        capacity=payload.capacity,
        tuition_fee=payload.tuition_fee,
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "name": c.name, "section": c.section}


@router.get("/subjects")
def list_subjects(db: Session = Depends(get_db)):
    return [
        {"id": s.id, "name": s.name, "code": s.code, "description": s.description, "is_active": s.is_active}
        for s in db.query(Subject).order_by(Subject.name.asc()).all()
    ]


@router.post("/subjects")
def create_subject(payload: SubjectCreate, db: Session = Depends(get_db)):
    if db.query(Subject).filter(func.upper(Subject.code) == payload.code.strip().upper()).first():
        raise HTTPException(status_code=400, detail="Subject code already exists.")
    s = Subject(name=payload.name.strip(), code=payload.code.strip().upper(), description=payload.description)
    db.add(s)
    db.commit()
    db.refresh(s)
    return {"id": s.id, "name": s.name, "code": s.code}


@router.post("/class-subjects")
def assign_subjects_to_class(payload: ClassSubjectAssign, db: Session = Depends(get_db)):
    db.query(ClassSubject).filter(ClassSubject.class_id == payload.class_id).delete()
    for sid in set(payload.subject_ids):
        db.add(ClassSubject(class_id=payload.class_id, subject_id=sid))
    db.commit()
    return {"message": "Subjects updated for class."}


# ---------------- FEE & PAYMENT MANAGEMENT ----------------

@router.get("/fees")
def list_fees(class_id: Optional[int] = None, search: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Fee).join(Student)
    if class_id:
        q = q.filter(Student.class_id == class_id)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((Student.student_name.ilike(like)) | (Student.student_code.ilike(like)))
    fees = q.order_by(Student.student_code.asc()).all()

    verified_payments = (
        db.query(Payment)
        .filter(Payment.status == "VERIFIED")
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(120)
        .all()
    )
    pending_payments = (
        db.query(Payment)
        .filter(Payment.status == "PENDING")
        .order_by(Payment.created_at.desc(), Payment.id.desc())
        .all()
    )

    def _serialize_pay(p: Payment):
        st = p.student
        rec_no = p.receipt.receipt_number if p.receipt else None
        pdf_tok = create_signed_payload({"pid": p.id}, expire_minutes=60 * 24 * 30) if p.status == "VERIFIED" else None
        pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}" if pdf_tok else None
        msg = (
            f"AK TUITION - FEE RECEIPT VERIFIED\n"
            f"Receipt: {rec_no or f'AKR-{p.id}'}\n"
            f"Student: {st.student_name if st else ''} ({st.student_code if st else ''})\n"
            f"Amount Paid: Rs. {float(p.amount):,.2f} ({p.payment_mode})\n"
            f"Download PDF Receipt: {pdf_url}"
            if pdf_url and st
            else ""
        )
        links = build_direct_links(st.parent_phone, msg) if pdf_url and st else {"whatsapp_url": None, "sms_url": None}
        rec_user = db.query(User).filter(User.id == p.recorded_by_user_id).first()
        return {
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
            "recorded_by": rec_user.full_name if rec_user else "Admin",
            "receipt_number": rec_no,
            "receipt_pdf_url": pdf_url,
            "whatsapp_url": links["whatsapp_url"],
            "sms_url": links["sms_url"],
            "created_at": p.created_at.isoformat(),
        }

    return {
        "student_fees": [
            {
                "fee_id": f.id,
                "student_id": f.student_id,
                "student_code": f.student.student_code,
                "student_name": f.student.student_name,
                "class_name": f"{f.student.school_class.name} ({f.student.section})" if f.student.school_class else "",
                "parent_name": f.student.parent_name,
                "parent_phone": f.student.parent_phone,
                "total_fees": float(f.total_fees),
                "paid_amount": float(f.paid_amount),
                "pending_amount": float(f.pending_amount),
                "due_date": f.due_date.isoformat() if f.due_date else None,
            }
            for f in fees
        ],
        "pending_collections": [_serialize_pay(p) for p in pending_payments],
        "payments": [_serialize_pay(p) for p in verified_payments],
    }


@router.put("/fees/{student_id}")
def update_student_fee(student_id: int, payload: FeeUpdate, db: Session = Depends(get_db)):
    fee = db.query(Fee).filter(Fee.student_id == student_id).order_by(Fee.id.desc()).first()
    if not fee:
        raise HTTPException(status_code=404, detail="Fee record not found for student.")
    fee.total_fees = payload.total_fees
    fee.pending_amount = max(0.0, float(payload.total_fees) - float(fee.paid_amount))
    fee.due_date = payload.due_date
    fee.notes = payload.notes
    db.commit()
    return {"message": "Fee structure updated."}


@router.post("/payments")
def record_payment(payload: PaymentCreate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    valid_modes = {"CASH", "UPI", "BANK_TRANSFER", "OTHER"}
    mode = payload.payment_mode.strip().upper().replace(" ", "_")
    if mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Payment mode must be one of: {', '.join(sorted(valid_modes))}.")

    if payload.idempotency_key:
        dup_key = db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first()
        if dup_key:
            raise HTTPException(status_code=409, detail="Duplicate payment submission blocked.")

    if payload.reference_number:
        dup_ref = db.query(Payment).filter(Payment.reference_number == payload.reference_number.strip()).first()
        if dup_ref:
            raise HTTPException(status_code=409, detail="A payment with this reference number already exists.")

    fee = db.query(Fee).filter(Fee.student_id == payload.student_id).order_by(Fee.id.desc()).first()
    if not fee:
        raise HTTPException(status_code=404, detail="Fee record not found for this student.")

    if payload.amount > float(fee.pending_amount) and float(fee.pending_amount) > 0:
        raise HTTPException(status_code=400, detail=f"Payment amount exceeds pending balance (Rs. {float(fee.pending_amount):,.2f}).")

    pay = Payment(
        fee_id=fee.id,
        student_id=payload.student_id,
        amount=payload.amount,
        payment_date=payload.payment_date or date.today(),
        payment_mode=mode,
        reference_number=payload.reference_number.strip() if payload.reference_number else None,
        idempotency_key=payload.idempotency_key,
        remarks=payload.remarks,
        status="VERIFIED",
        verified_by_user_id=current_user.id,
        verified_at=datetime.utcnow(),
        recorded_by_user_id=current_user.id,
    )
    db.add(pay)
    db.flush()

    fee.paid_amount = float(fee.paid_amount) + payload.amount
    fee.pending_amount = max(0.0, float(fee.total_fees) - float(fee.paid_amount))

    receipt_no = f"AKR-{datetime.now().year}-{pay.id:04d}"
    receipt = FeeReceipt(payment_id=pay.id, receipt_number=receipt_no)
    db.add(receipt)
    db.flush()

    settings = get_or_create_settings(db)
    st = fee.student
    pdf_tok = create_signed_payload({"pid": pay.id}, expire_minutes=60 * 24 * 30)
    pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}"
    receipt_msg = (
        f"AK TUITION - FEE RECEIPT VERIFIED\n"
        f"Receipt: {receipt_no}\n"
        f"Student: {st.student_name} ({st.student_code})\n"
        f"Paid: Rs. {float(pay.amount):,.2f} ({mode})\n"
        f"Total Paid: Rs. {float(fee.paid_amount):,.2f} | Balance: Rs. {float(fee.pending_amount):,.2f}\n"
        f"Download PDF Receipt: {pdf_url}\n"
        f"- Verified by {settings.director_name}"
    )
    send_notification(
        db,
        recipient_phone=st.parent_phone,
        channel="WHATSAPP",
        notification_type="FEE_RECEIPT",
        message=receipt_msg,
        dedup_key=f"FEE_VERIFIED_WA_{pay.id}",
        recipient_user_id=st.parent.user_id if st.parent else None,
        student_id=st.id,
        parent_id=st.parent_id,
    )
    if gateway_status_summary(settings)["sms_live"]:
        send_notification(
            db,
            recipient_phone=st.parent_phone,
            channel="SMS",
            notification_type="FEE_RECEIPT",
            message=receipt_msg,
            dedup_key=f"FEE_VERIFIED_SMS_{pay.id}",
            recipient_user_id=st.parent.user_id if st.parent else None,
            student_id=st.id,
            parent_id=st.parent_id,
        )
    dispatch_group_workflow_event(
        db,
        event_type="FEE_VERIFIED",
        title=f"Fee Receipt Issued ({receipt_no})",
        message=f"Rs. {float(pay.amount):,.2f} verified for {st.student_name} ({st.student_code}).",
        entity_id=str(pay.id),
    )
    log_audit(db, current_user.id, "RECORD_PAYMENT", "payment", str(pay.id), {"amount": payload.amount, "mode": mode}, request)
    db.commit()

    links = build_direct_links(st.parent_phone, receipt_msg)
    return {
        "id": pay.id,
        "receipt_number": receipt_no,
        "pending_amount": float(fee.pending_amount),
        "receipt_pdf_url": pdf_url,
        "whatsapp_url": links["whatsapp_url"],
        "sms_url": links["sms_url"],
    }


@router.post("/fee-collections/{payment_id}/review")
def review_teacher_fee_collection(
    payment_id: int,
    payload: AdminFeeReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    pay = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Fee collection record not found.")
    if pay.status != "PENDING":
        raise HTTPException(status_code=400, detail=f"This fee collection is already {pay.status}.")

    action = payload.action.strip().upper()
    st = pay.student
    fee = pay.fee
    settings = get_or_create_settings(db)

    if action == "REJECT":
        pay.status = "REJECTED"
        pay.verified_by_user_id = current_user.id
        pay.verified_at = datetime.utcnow()
        if payload.rejection_reason:
            pay.remarks = f"{pay.remarks or ''} [Rejected: {payload.rejection_reason.strip()}]".strip()
        dispatch_group_workflow_event(
            db,
            event_type="FEE_REJECTED",
            title="Fee Collection Rejected",
            message=f"Collection #{pay.id} (Rs. {float(pay.amount):,.2f} for {st.student_name}) was rejected by Admin.",
            entity_id=str(pay.id),
        )
        log_audit(db, current_user.id, "REJECT_FEE_COLLECTION", "payment", str(pay.id), {"reason": payload.rejection_reason}, request)
        db.commit()
        return {"id": pay.id, "status": "REJECTED", "message": "Fee collection rejected."}

    if action != "APPROVE":
        raise HTTPException(status_code=400, detail="Action must be APPROVE or REJECT.")

    pay.status = "VERIFIED"
    pay.verified_by_user_id = current_user.id
    pay.verified_at = datetime.utcnow()
    fee.paid_amount = float(fee.paid_amount) + float(pay.amount)
    fee.pending_amount = max(0.0, float(fee.total_fees) - float(fee.paid_amount))

    receipt_no = f"AKR-{datetime.now().year}-{pay.id:04d}"
    if not pay.receipt:
        db.add(FeeReceipt(payment_id=pay.id, receipt_number=receipt_no))
    else:
        receipt_no = pay.receipt.receipt_number
    db.flush()

    pdf_tok = create_signed_payload({"pid": pay.id}, expire_minutes=60 * 24 * 30)
    pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}"
    receipt_msg = (
        f"AK TUITION - FEE RECEIPT VERIFIED\n"
        f"Receipt: {receipt_no}\n"
        f"Student: {st.student_name} ({st.student_code})\n"
        f"Amount Paid: Rs. {float(pay.amount):,.2f} ({pay.payment_mode})\n"
        f"Total Paid: Rs. {float(fee.paid_amount):,.2f} | Balance: Rs. {float(fee.pending_amount):,.2f}\n"
        f"Download PDF Receipt: {pdf_url}\n"
        f"- Verified by {settings.director_name}"
    )

    dispatches = []
    if payload.send_notifications:
        gw_mode = gateway_status_summary(settings)
        seen = set()
        targets = [("parent", st.parent_phone, st.parent.user_id if st.parent else None, st.parent_id)]
        if st.student_phone:
            targets.append(("student", st.student_phone, st.user_id, None))
        for tgt, raw_phone, uid, pid in targets:
            clean_p = (raw_phone or "").strip()
            tail = "".join(c for c in clean_p if c.isdigit())[-10:]
            if not clean_p or tail in seen:
                continue
            seen.add(tail)
            n_wa = send_notification(
                db,
                recipient_phone=clean_p,
                channel="WHATSAPP",
                notification_type="FEE_RECEIPT",
                message=receipt_msg,
                dedup_key=f"FEE_APPROVE_WA_{pay.id}_{tail}",
                recipient_user_id=uid,
                student_id=st.id,
                parent_id=pid,
            )
            if gw_mode["sms_live"]:
                send_notification(
                    db,
                    recipient_phone=clean_p,
                    channel="SMS",
                    notification_type="FEE_RECEIPT",
                    message=receipt_msg,
                    dedup_key=f"FEE_APPROVE_SMS_{pay.id}_{tail}",
                    recipient_user_id=uid,
                    student_id=st.id,
                    parent_id=pid,
                )
            links = build_direct_links(clean_p, receipt_msg)
            dispatches.append({
                "target": tgt,
                "phone": clean_p,
                "status": n_wa.status,
                "provider": n_wa.provider,
                "message": receipt_msg,
                "whatsapp_url": links["whatsapp_url"],
                "sms_url": links["sms_url"],
            })

    dispatch_group_workflow_event(
        db,
        event_type="FEE_VERIFIED",
        title=f"Fee Collection Verified ({receipt_no})",
        message=f"Admin verified Rs. {float(pay.amount):,.2f} ({pay.payment_mode}) for {st.student_name} ({st.student_code}). Balance: Rs. {float(fee.pending_amount):,.2f}.",
        entity_id=str(pay.id),
    )
    log_audit(db, current_user.id, "APPROVE_FEE_COLLECTION", "payment", str(pay.id), {"receipt": receipt_no, "amount": float(pay.amount)}, request)
    db.commit()

    return {
        "id": pay.id,
        "status": "VERIFIED",
        "receipt_number": receipt_no,
        "pending_amount": float(fee.pending_amount),
        "receipt_pdf_url": pdf_url,
        "dispatches": dispatches,
        "message": f"Verified payment & issued Receipt {receipt_no}! SMS/WhatsApp & PDF link ready.",
    }


@router.get("/payments/{payment_id}/receipt-pdf")
def download_fee_receipt_pdf(payment_id: int, db: Session = Depends(get_db)):
    pay = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Payment record not found.")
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
        headers={"Content-Disposition": f'attachment; filename="AK_Receipt_{st.student_code}_{pay.id}.pdf"'},
    )


# ---------------- TEACHER SALARY PAYOUTS ----------------

@router.get("/salaries")
def list_admin_teacher_salaries(db: Session = Depends(get_db)):
    teachers = db.query(Teacher).filter(Teacher.is_active == True).order_by(Teacher.teacher_code.asc()).all()
    payouts = (
        db.query(TeacherSalaryPayout)
        .order_by(TeacherSalaryPayout.created_at.desc(), TeacherSalaryPayout.id.desc())
        .limit(120)
        .all()
    )
    out_teachers = []
    for t in teachers:
        pending_req = (
            db.query(TeacherSalaryPayout)
            .filter(TeacherSalaryPayout.teacher_id == t.id, TeacherSalaryPayout.status == "PENDING")
            .order_by(TeacherSalaryPayout.id.desc())
            .first()
        )
        out_teachers.append({
            "teacher_id": t.id,
            "teacher_code": t.teacher_code,
            "teacher_name": t.teacher_name,
            "phone": t.phone,
            "specialization": t.specialization,
            "bank_account_holder": t.bank_account_holder or "",
            "bank_name": t.bank_name or "",
            "bank_account_number": t.bank_account_number or "",
            "bank_ifsc": t.bank_ifsc or "",
            "upi_id": t.upi_id or "",
            "has_bank_details": bool(t.bank_account_number or t.upi_id),
            "pending_request_id": pending_req.id if pending_req else None,
            "pending_month": pending_req.month_label if pending_req else None,
            "pending_amount": float(pending_req.net_amount) if pending_req else None,
        })

    out_payouts = []
    for p in payouts:
        t = p.teacher
        tok = create_signed_payload({"salid": p.id}, expire_minutes=60 * 24 * 60) if p.status == "PAID" else None
        slip_url = f"https://aktp-backend-production.up.railway.app/api/public/salary-slip/pdf?token={tok}" if tok else None
        msg = (
            f"AK TUITION - SALARY CREDITED\n"
            f"Slip: {p.slip_number or f'AKS-{p.id:04d}'}\n"
            f"Faculty: {t.teacher_name if t else ''} ({t.teacher_code if t else ''})\n"
            f"Month: {p.month_label}\n"
            f"Net Salary Paid: Rs. {float(p.net_amount):,.2f} ({p.payment_mode})\n"
            f"Ref: {p.transaction_reference or 'PORTAL-PAYOUT'}\n"
            f"Salary Slip PDF: {slip_url}"
            if slip_url and t
            else ""
        )
        links = build_direct_links(t.phone, msg) if slip_url and t else {"whatsapp_url": None, "sms_url": None}
        out_payouts.append({
            "id": p.id,
            "teacher_id": p.teacher_id,
            "teacher_code": t.teacher_code if t else "",
            "teacher_name": t.teacher_name if t else "",
            "phone": t.phone if t else "",
            "bank_name": t.bank_name if t else "",
            "bank_account_number": t.bank_account_number if t else "",
            "bank_ifsc": t.bank_ifsc if t else "",
            "upi_id": t.upi_id if t else "",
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
            "slip_pdf_url": slip_url,
            "whatsapp_url": links["whatsapp_url"],
            "sms_url": links["sms_url"],
        })

    return {"teachers": out_teachers, "payouts": out_payouts}


@router.post("/salaries/pay")
def admin_send_teacher_salary(
    payload: AdminSalaryPayRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    t = db.query(Teacher).filter(Teacher.id == payload.teacher_id, Teacher.is_active == True).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found.")

    valid_modes = {"BANK_TRANSFER", "UPI", "NEFT", "IMPS", "CASH"}
    mode = payload.payment_mode.strip().upper().replace(" ", "_")
    if mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Payment mode must be one of: {', '.join(sorted(valid_modes))}.")

    net_amt = max(0.0, float(payload.base_salary) + float(payload.bonus) - float(payload.deductions))
    if net_amt <= 0:
        raise HTTPException(status_code=400, detail="Net salary payout amount must be greater than 0.")

    payout = None
    if payload.payout_id:
        payout = db.query(TeacherSalaryPayout).filter(
            TeacherSalaryPayout.id == payload.payout_id,
            TeacherSalaryPayout.teacher_id == t.id,
        ).first()
        if not payout:
            raise HTTPException(status_code=404, detail="Salary request not found.")
    if not payout:
        payout = TeacherSalaryPayout(teacher_id=t.id, month_label=payload.month_label.strip())
        db.add(payout)

    payout.month_label = payload.month_label.strip()
    payout.base_salary = payload.base_salary
    payout.bonus = payload.bonus
    payout.deductions = payload.deductions
    payout.net_amount = net_amt
    payout.payment_mode = mode
    payout.transaction_reference = (payload.transaction_reference or "").strip() or f"AKSAL-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    payout.status = "PAID"
    payout.remarks = payload.remarks
    payout.paid_at = datetime.utcnow()
    payout.paid_by_user_id = current_user.id
    db.flush()

    slip_no = f"AKS-{datetime.now().year}-{payout.id:04d}"
    payout.slip_number = slip_no
    db.flush()

    settings = get_or_create_settings(db)
    tok = create_signed_payload({"salid": payout.id}, expire_minutes=60 * 24 * 60)
    slip_url = f"https://aktp-backend-production.up.railway.app/api/public/salary-slip/pdf?token={tok}"
    msg = (
        f"AK TUITION - SALARY CREDITED\n"
        f"Slip: {slip_no} | Month: {payout.month_label}\n"
        f"Teacher: {t.teacher_name} ({t.teacher_code})\n"
        f"Net Salary Paid: Rs. {net_amt:,.2f} ({mode})\n"
        f"Ref: {payout.transaction_reference}\n"
        f"Download Signed Salary Slip PDF: {slip_url}\n"
        f"- Verified by {settings.director_name}"
    )

    dispatches = []
    if payload.send_notifications and t.phone:
        n_wa = send_notification(
            db,
            recipient_phone=t.phone,
            channel="WHATSAPP",
            notification_type="SALARY_PAYOUT",
            message=msg,
            dedup_key=f"SAL_WA_{payout.id}",
            recipient_user_id=t.user_id,
        )
        if gateway_status_summary(settings)["sms_live"]:
            send_notification(
                db,
                recipient_phone=t.phone,
                channel="SMS",
                notification_type="SALARY_PAYOUT",
                message=msg,
                dedup_key=f"SAL_SMS_{payout.id}",
                recipient_user_id=t.user_id,
            )
        links = build_direct_links(t.phone, msg)
        dispatches.append({
            "phone": t.phone,
            "status": n_wa.status,
            "provider": n_wa.provider,
            "whatsapp_url": links["whatsapp_url"],
            "sms_url": links["sms_url"],
        })

    dispatch_group_workflow_event(
        db,
        event_type="SALARY_PAID",
        title=f"Faculty Salary Disbursed ({slip_no})",
        message=f"Admin paid Rs. {net_amt:,.2f} ({mode}) to {t.teacher_name} ({t.teacher_code}) for {payout.month_label}.",
        entity_id=str(payout.id),
    )
    log_audit(db, current_user.id, "PAY_TEACHER_SALARY", "salary", str(payout.id), {"teacher": t.teacher_code, "net_amount": net_amt}, request)
    db.commit()

    from urllib.parse import quote as _q
    upi_deep_link = (
        f"upi://pay?pa={_q(t.upi_id)}&pn={_q(t.bank_account_holder or t.teacher_name)}&am={net_amt:.2f}&tn={_q(f'AK Tuition Salary {payout.month_label}')}&cu=INR"
        if t.upi_id
        else None
    )
    return {
        "id": payout.id,
        "slip_number": slip_no,
        "net_amount": net_amt,
        "status": "PAID",
        "slip_pdf_url": slip_url,
        "upi_pay_url": upi_deep_link,
        "dispatches": dispatches,
        "message": f"Salary payout Rs. {net_amt:,.2f} recorded for {t.teacher_name} (Slip {slip_no})!",
    }


@router.get("/salaries/{payout_id}/slip-pdf")
def admin_download_salary_slip_pdf(payout_id: int, db: Session = Depends(get_db)):
    payout = db.query(TeacherSalaryPayout).filter(TeacherSalaryPayout.id == payout_id).first()
    if not payout or not payout.teacher:
        raise HTTPException(status_code=404, detail="Salary slip record not found.")
    t = payout.teacher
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


# ---------------- EXAMINATION MANAGEMENT ----------------

@router.get("/examinations")
def list_examinations(class_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Examination)
    if class_id:
        q = q.filter(Examination.class_id == class_id)
    exams = q.order_by(Examination.start_date.desc()).all()
    return [
        {
            "id": ex.id,
            "name": ex.name,
            "class_id": ex.class_id,
            "class_name": f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else "",
            "exam_type": ex.exam_type,
            "start_date": ex.start_date.isoformat(),
            "end_date": ex.end_date.isoformat(),
            "status": ex.status,
            "is_timetable_published": ex.is_timetable_published,
            "instructions": ex.instructions,
            "subjects": [
                {
                    "id": es.id,
                    "subject_id": es.subject_id,
                    "subject_name": es.subject.name if es.subject else "",
                    "exam_date": es.exam_date.isoformat(),
                    "start_time": es.start_time,
                    "duration_minutes": es.duration_minutes,
                    "max_marks": float(es.max_marks),
                    "passing_marks": float(es.passing_marks),
                }
                for es in sorted(ex.exam_subjects, key=lambda x: x.exam_date)
            ],
        }
        for ex in exams
    ]


@router.post("/examinations")
def create_examination(payload: ExaminationCreate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    year = _get_current_year(db)
    ex = Examination(
        name=payload.name.strip(),
        academic_year_id=year.id,
        class_id=payload.class_id,
        exam_type=payload.exam_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        status="SCHEDULED",
        is_timetable_published=payload.is_timetable_published,
        instructions=payload.instructions,
        created_by_user_id=current_user.id,
    )
    db.add(ex)
    db.flush()

    for sub in payload.subjects:
        db.add(ExaminationSubject(
            examination_id=ex.id,
            subject_id=sub.subject_id,
            exam_date=sub.exam_date,
            start_time=sub.start_time,
            duration_minutes=sub.duration_minutes,
            max_marks=sub.max_marks,
            passing_marks=sub.passing_marks,
        ))
    cls_obj = db.query(SchoolClass).filter(SchoolClass.id == ex.class_id).first()
    cls_label = f"{cls_obj.name} ({cls_obj.section})" if cls_obj else f"Class #{ex.class_id}"
    dispatch_group_workflow_event(
        db,
        event_type="EXAM_SCHEDULED",
        title="Examination Scheduled",
        message=f"{ex.name} ({ex.exam_type}) for {cls_label} scheduled from {ex.start_date.isoformat()} to {ex.end_date.isoformat()} ({len(payload.subjects)} subject(s)).",
        entity_id=str(ex.id),
    )
    log_audit(db, current_user.id, "CREATE_EXAMINATION", "examination", str(ex.id), {"name": ex.name}, request)
    db.commit()
    db.refresh(ex)
    return {"id": ex.id, "name": ex.name}


@router.put("/examinations/{exam_id}")
def update_examination(exam_id: int, payload: ExaminationUpdate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    ex = db.query(Examination).filter(Examination.id == exam_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Examination not found.")
    data = payload.model_dump(exclude_unset=True)
    subjects_data = data.pop("subjects", None)
    for k, v in data.items():
        setattr(ex, k, v)
    if subjects_data is not None:
        db.query(ExaminationSubject).filter(ExaminationSubject.examination_id == ex.id).delete()
        for sub in subjects_data:
            db.add(ExaminationSubject(examination_id=ex.id, **sub))
    log_audit(db, current_user.id, "UPDATE_EXAMINATION", "examination", str(ex.id), data, request)
    db.commit()
    return {"message": "Examination updated."}


@router.get("/examinations/{exam_id}/timetable-pdf")
def download_exam_timetable_pdf(exam_id: int, db: Session = Depends(get_db)):
    ex = db.query(Examination).filter(Examination.id == exam_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Examination not found.")
    settings = get_or_create_settings(db)
    rows = [
        [
            idx,
            es.subject.name if es.subject else "",
            es.exam_date.strftime("%d %b %Y (%a)"),
            es.start_time,
            f"{es.duration_minutes} mins",
            f"{float(es.max_marks):.0f}",
        ]
        for idx, es in enumerate(sorted(ex.exam_subjects, key=lambda x: x.exam_date), start=1)
    ]
    cls_label = f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else ""
    pdf_bytes = generate_branded_table_pdf(
        title=f"OFFICIAL EXAMINATION TIMETABLE — {ex.name}",
        subtitle=f"Class: {cls_label} | Academic Year: {settings.academic_year_label} | Schedule: {ex.start_date.strftime('%d %b %Y')} to {ex.end_date.strftime('%d %b %Y')}",
        headers=["Sl.", "Subject", "Exam Date", "Start Time", "Duration", "Max Marks"],
        rows=rows,
        logo_path=settings.logo_path,
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        footer_note=f"Instructions: {ex.instructions or 'Arrive 15 minutes before the scheduled start time.'}",
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_Timetable_{ex.id}.pdf"'},
    )


# ---------------- RESULT APPROVAL MANAGEMENT (CRITICAL WORKFLOW) ----------------

@router.get("/result-approvals")
def list_result_approvals(status_filter: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(ResultApproval)
    if status_filter:
        q = q.filter(ResultApproval.status == status_filter.upper())
    approvals = q.order_by(ResultApproval.submitted_date.desc()).all()

    out = []
    for ap in approvals:
        marks_rows = (
            db.query(Mark)
            .filter(Mark.examination_subject_id == ap.examination_subject_id)
            .order_by(Mark.student_id.asc())
            .all()
        )
        out.append({
            "id": ap.id,
            "examination_id": ap.examination_id,
            "examination_name": ap.examination.name if ap.examination else "",
            "class_name": f"{ap.examination.school_class.name} ({ap.examination.school_class.section})" if ap.examination and ap.examination.school_class else "",
            "examination_subject_id": ap.examination_subject_id,
            "subject_name": ap.examination_subject.subject.name if ap.examination_subject and ap.examination_subject.subject else "",
            "submitted_by": ap.submitted_by.full_name if ap.submitted_by else "",
            "submitted_date": ap.submitted_date.isoformat(),
            "approved_by": ap.approved_by.full_name if ap.approved_by else None,
            "approval_date": ap.approval_date.isoformat() if ap.approval_date else None,
            "status": ap.status,
            "rejection_reason": ap.rejection_reason,
            "notes": ap.notes,
            "marks": [
                {
                    "id": m.id,
                    "student_id": m.student_id,
                    "student_code": m.student.student_code if m.student else "",
                    "student_name": m.student.student_name if m.student else "",
                    "marks_obtained": float(m.marks_obtained),
                    "max_marks": float(m.max_marks),
                    "grade": m.grade,
                    "remarks": m.remarks,
                    "status": m.status,
                }
                for m in marks_rows
            ],
        })
    return out


@router.post("/result-approvals/{approval_id}/review")
def review_result_approval(
    approval_id: int,
    payload: ResultApprovalAction,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    ap = db.query(ResultApproval).filter(ResultApproval.id == approval_id).first()
    if not ap:
        raise HTTPException(status_code=404, detail="Result approval submission not found.")

    action = payload.action.strip().upper()
    marks_rows = db.query(Mark).filter(Mark.examination_subject_id == ap.examination_subject_id).all()
    settings = get_or_create_settings(db)

    if action == "APPROVE":
        ap.status = "PUBLISHED"
        ap.approved_by_user_id = current_user.id
        ap.approval_date = datetime.utcnow()
        ap.rejection_reason = None
        if ap.examination:
            ap.examination.status = "RESULTS_DECLARED"
            ap.examination.results_declared_at = datetime.utcnow()
        for m in marks_rows:
            m.status = "PUBLISHED"

        notified = []
        dispatches = []
        if payload.send_notifications:
            template = (settings.notification_templates or {}).get(
                "RESULT",
                "Dear Parent, your child {student_name} has received {marks_obtained}/{max_marks} in {exam_name} – {subject_name}. Percentage: {percentage}%. The official result is now published. Please log in to the AK Tuition Portal to download the verified QR Marks Card. – AK Tuition",
            )
            exam_name = ap.examination.name if ap.examination else "Examination"
            subj_name = ap.examination_subject.subject.name if ap.examination_subject and ap.examination_subject.subject else "Subject"
            for m in marks_rows:
                st = m.student
                if not st:
                    continue
                pct = round((float(m.marks_obtained) / float(m.max_marks)) * 100, 1) if float(m.max_marks) else 0.0
                msg = template.format(
                    student_name=st.student_name,
                    marks_obtained=f"{float(m.marks_obtained):g}",
                    max_marks=f"{float(m.max_marks):g}",
                    exam_name=exam_name,
                    subject_name=subj_name,
                    percentage=pct,
                )
                n_wa = send_notification(
                    db,
                    recipient_phone=st.parent_phone,
                    channel="WHATSAPP",
                    notification_type="RESULT",
                    message=msg,
                    dedup_key=f"RESULT_{ap.id}_{m.id}_WHATSAPP",
                    recipient_user_id=st.parent.user_id if st.parent else None,
                    student_id=st.id,
                    parent_id=st.parent_id,
                )
                notified.append({"student": st.student_code, "target": "parent", "channel": "WHATSAPP", "status": n_wa.status})
                p_links = build_direct_links(st.parent_phone, msg)
                dispatches.append({
                    "student_code": st.student_code,
                    "student_name": st.student_name,
                    "target": "parent",
                    "phone": st.parent_phone,
                    "status": n_wa.status,
                    "message": msg,
                    "whatsapp_url": p_links["whatsapp_url"],
                    "sms_url": p_links["sms_url"],
                })
                if st.student_phone and st.student_phone.strip() != st.parent_phone.strip():
                    ns = send_notification(
                        db,
                        recipient_phone=st.student_phone.strip(),
                        channel="WHATSAPP",
                        notification_type="RESULT",
                        message=msg,
                        dedup_key=f"RESULT_{ap.id}_{m.id}_STUDENT_WHATSAPP",
                        recipient_user_id=st.user_id,
                        student_id=st.id,
                    )
                    notified.append({"student": st.student_code, "target": "student", "channel": "WHATSAPP", "status": ns.status})
                    s_links = build_direct_links(st.student_phone.strip(), msg)
                    dispatches.append({
                        "student_code": st.student_code,
                        "student_name": st.student_name,
                        "target": "student",
                        "phone": st.student_phone.strip(),
                        "status": ns.status,
                        "message": msg,
                        "whatsapp_url": s_links["whatsapp_url"],
                        "sms_url": s_links["sms_url"],
                    })

        exam_title = ap.examination.name if ap.examination else "Examination"
        subj_title = ap.examination_subject.subject.name if ap.examination_subject and ap.examination_subject.subject else "Subject"
        dispatch_group_workflow_event(
            db,
            event_type="RESULT_DECLARED",
            title=f"Result Published: {exam_title}",
            message=f"{subj_title} results for {exam_title} approved & published for {len(marks_rows)} student(s). Check marks: https://aktp-portal.netlify.app/results",
            entity_id=str(ap.id),
        )
        log_audit(db, current_user.id, "APPROVE_PUBLISH_RESULT", "result_approval", str(ap.id), {"exam_subject_id": ap.examination_subject_id}, request)
        db.commit()
        return {
            "status": "PUBLISHED",
            "message": "Results approved and published! WhatsApp & SMS alerts prepared/dispatched for registered numbers.",
            "notifications": notified,
            "dispatches": dispatches,
        }

    elif action == "REJECT":
        if not payload.rejection_reason or not payload.rejection_reason.strip():
            raise HTTPException(status_code=400, detail="A rejection reason is required when rejecting marks.")
        ap.status = "REJECTED"
        ap.approved_by_user_id = current_user.id
        ap.approval_date = datetime.utcnow()
        ap.rejection_reason = payload.rejection_reason.strip()
        for m in marks_rows:
            m.status = "REJECTED"

        log_audit(db, current_user.id, "REJECT_RESULT", "result_approval", str(ap.id), {"reason": ap.rejection_reason}, request)
        db.commit()
        return {"status": "REJECTED", "message": "Marks submission rejected and returned to teacher."}

    raise HTTPException(status_code=400, detail="Action must be APPROVE or REJECT.")


@router.post("/result-approvals/publish-all")
def publish_all_pending_results(
    payload: PublishAllResultsRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    q = db.query(ResultApproval).filter(ResultApproval.status == "PENDING")
    if payload.examination_id:
        q = q.filter(ResultApproval.examination_id == payload.examination_id)
    pending_aps = q.all()
    if not pending_aps:
        raise HTTPException(status_code=400, detail="No pending result submissions to publish.")

    settings = get_or_create_settings(db)
    touched_exam_students = set()
    for ap in pending_aps:
        ap.status = "PUBLISHED"
        ap.approved_by_user_id = current_user.id
        ap.approval_date = datetime.utcnow()
        ap.rejection_reason = None
        marks_rows = db.query(Mark).filter(Mark.examination_subject_id == ap.examination_subject_id).all()
        for m in marks_rows:
            m.status = "PUBLISHED"
            touched_exam_students.add((ap.examination_id, m.student_id))

    db.flush()
    dispatches = []
    group_lines = []
    declared_exams = {}
    if payload.send_notifications:
        from app.services.pdf_generator import result_division

        gw_mode = gateway_status_summary(settings)
        with httpx.Client(timeout=10.0) as http_cli:
            for ex_id, st_id in sorted(touched_exam_students):
                st = db.query(Student).filter(Student.id == st_id).first()
                ex = db.query(Examination).filter(Examination.id == ex_id).first()
                if not st or not ex:
                    continue
                declared_exams[ex.id] = ex
                ex.status = "RESULTS_DECLARED"
                ex.results_declared_at = datetime.utcnow()
                pub_marks = (
                    db.query(Mark)
                    .filter(Mark.examination_id == ex_id, Mark.student_id == st_id, Mark.status == "PUBLISHED")
                    .order_by(Mark.id.asc())
                    .all()
                )
                if not pub_marks:
                    continue
                tot_obt = sum(float(m.marks_obtained) for m in pub_marks)
                tot_max = sum(float(m.max_marks) for m in pub_marks)
                pct = round((tot_obt / tot_max) * 100, 2) if tot_max else 0.0
                overall_grade, _ = compute_grade(pct, settings.grading_rules)
                any_fail = any(float(m.marks_obtained) < round(float(m.max_marks) * 0.35) for m in pub_marks)
                division = result_division(pct, any_fail)
                rank, class_tot = compute_class_rank(db, ex_id, st.class_id, st.id)
                subj_text = ", ".join(
                    f"{m.subject.code if m.subject else 'SUB'}: {float(m.marks_obtained):g}/{float(m.max_marks):g}"
                    for m in pub_marks
                )
                card_link = f"https://aktp-portal.netlify.app/results?code={st.student_code}&exam={ex_id}"
                msg = (
                    f"AK TUITION - RESULT ALERT\n"
                    f"Exam: {ex.name}\n"
                    f"Student: {st.student_name} ({st.student_code}{st.section or ''})\n"
                    f"Marks: {subj_text}\n"
                    f"Total: {tot_obt:g}/{tot_max:g} ({pct}%) | Rank: #{rank}/{class_tot if class_tot else '-'} | {division} ({overall_grade})\n"
                    f"Marks Card: {card_link}\n"
                    f"- Digitally Signed by {settings.director_name}"
                )
                group_lines.append(
                    f"{st.student_code}{st.section or ''} - {st.student_name}: {tot_obt:g}/{tot_max:g} ({pct}%, {division}, Rank #{rank})"
                )
                seen = set()
                targets = [("parent", st.parent_phone, st.parent.user_id if st.parent else None, st.parent_id)]
                if st.student_phone:
                    targets.append(("student", st.student_phone, st.user_id, None))
                for tgt, raw_phone, uid, pid in targets:
                    clean_p = (raw_phone or "").strip()
                    tail = "".join(c for c in clean_p if c.isdigit())[-10:]
                    if not clean_p or tail in seen:
                        continue
                    seen.add(tail)
                    notif = send_notification(
                        db,
                        recipient_phone=clean_p,
                        channel="WHATSAPP",
                        notification_type="RESULT",
                        message=msg,
                        dedup_key=f"PUBALL_{ex_id}_{st.id}_{tail}_{datetime.utcnow().strftime('%Y%m%d%H')}",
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
                            notification_type="RESULT",
                            message=msg,
                            dedup_key=f"PUBALL_SMS_{ex_id}_{st.id}_{tail}_{datetime.utcnow().strftime('%Y%m%d%H')}",
                            recipient_user_id=uid,
                            student_id=st.id,
                            parent_id=pid,
                            http_client=http_cli,
                        )
                    links = build_direct_links(clean_p, msg)
                    dispatches.append({
                        "student_code": st.student_code,
                        "student_name": st.student_name,
                        "exam_name": ex.name,
                        "target": tgt,
                        "phone": clean_p,
                        "status": notif.status,
                        "provider": notif.provider,
                        "message": msg,
                        "whatsapp_url": links["whatsapp_url"],
                        "sms_url": links["sms_url"],
                    })

        if group_lines:
            dispatch_group_workflow_event(
                db,
                event_type="RESULTS_DECLARED_GROUP",
                title="Official Results Declared",
                message="\n".join(group_lines[:25]) + "\nCheck & Download Marks Card: https://aktp-portal.netlify.app/results",
                entity_id=str(payload.examination_id or "ALL"),
            )

    # Automatically publish official Result Announcement on Portal Notice Board
    for ex_id, ex_obj in declared_exams.items():
        ann_title = f"Official Results Declared — {ex_obj.name}"
        existing_ann = db.query(Announcement).filter(Announcement.title == ann_title).first()
        if not existing_ann:
            db.add(Announcement(
                title=ann_title,
                category="RESULT",
                content=f"Official marks for {ex_obj.name} ({ex_obj.school_class.name if ex_obj.school_class else ''}) have been declared and digitally verified by {settings.director_name}. Check & download your Statement of Marks at https://aktp-portal.netlify.app/results",
                event_date=date.today(),
                target_audience="PUBLIC",
                is_published=True,
                is_featured=True,
                created_by_user_id=current_user.id,
            ))

    log_audit(
        db,
        current_user.id,
        "PUBLISH_ALL_RESULTS",
        "result_approval",
        str(payload.examination_id or "ALL"),
        {"approved_count": len(pending_aps), "students_notified": len(touched_exam_students)},
        request,
    )
    db.commit()
    auto_sent = sum(1 for d in dispatches if d["status"] == "SENT")
    return {
        "status": "PUBLISHED",
        "approved_count": len(pending_aps),
        "students_count": len(touched_exam_students),
        "auto_sent_count": auto_sent,
        "share_url": "https://aktp-portal.netlify.app/results",
        "message": (
            f"Declared & published all {len(pending_aps)} pending subject results for {len(touched_exam_students)} student(s)! "
            + (
                f"{auto_sent} sent automatically to WhatsApp."
                if auto_sent
                else "Results announced on portal (/results) and SMS-formatted WhatsApp alerts ready."
            )
        ),
        "dispatches": dispatches,
        "group_summary": "\n".join(group_lines),
    }


@router.post("/examinations/{exam_id}/redeclare")
def extend_declared_result_window(
    exam_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    ex = db.query(Examination).filter(Examination.id == exam_id).first()
    if not ex:
        raise HTTPException(status_code=404, detail="Examination not found.")
    ex.status = "RESULTS_DECLARED"
    ex.results_declared_at = datetime.utcnow()
    log_audit(db, current_user.id, "REDECLARE_RESULT_LINK", "examination", str(ex.id), {"name": ex.name}, request)
    db.commit()
    return {
        "status": "EXTENDED",
        "message": f"Public result link for '{ex.name}' re-activated for another 15 days.",
        "results_declared_at": ex.results_declared_at.isoformat(),
    }


# ---------------- ANNOUNCEMENTS ----------------

@router.get("/announcements")
def list_announcements(db: Session = Depends(get_db)):
    items = db.query(Announcement).order_by(Announcement.created_at.desc()).all()
    return [
        {
            "id": a.id,
            "title": a.title,
            "category": a.category,
            "reference_number": a.reference_number or f"AKTP/CIR/{a.created_at.year}/{a.id:03d}",
            "is_official_circular": bool(getattr(a, "is_official_circular", True)),
            "content": a.content,
            "event_date": a.event_date.isoformat() if a.event_date else None,
            "target_audience": a.target_audience,
            "is_published": a.is_published,
            "is_featured": a.is_featured,
            "image_path": a.image_path,
            "pdf_url": f"/api/public/announcements/{a.id}/pdf",
            "created_at": a.created_at.isoformat(),
        }
        for a in items
    ]


@router.post("/announcements/upload-photo")
async def upload_announcement_photo(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles(["admin"])),
):
    import base64

    ext = Path(file.filename or "photo.png").suffix.lower() or ".png"
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        raise HTTPException(status_code=400, detail="Unsupported image format. Use PNG, JPG, WEBP, or GIF.")
    raw = await file.read()
    if not raw or len(raw) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image size must be under 2 MB.")
    mime = "image/jpeg" if ext in {".jpg", ".jpeg"} else f"image/{ext.lstrip('.')}"
    data_url = f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}"
    return {"image_path": data_url}


@router.post("/announcements")
def create_announcement(payload: AnnouncementCreate, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    ref_no = (payload.reference_number or "").strip() or next_circular_reference(db)
    a = Announcement(
        title=payload.title.strip(),
        category=payload.category.strip().upper(),
        reference_number=ref_no,
        is_official_circular=bool(payload.is_official_circular),
        content=payload.content.strip(),
        event_date=payload.event_date,
        target_audience=payload.target_audience.strip().upper(),
        is_published=payload.is_published,
        is_featured=payload.is_featured,
        image_path=(payload.image_path or "").strip() or None,
        created_by_user_id=current_user.id,
    )
    db.add(a)
    db.flush()
    dispatches = []
    if a.is_published:
        if payload.send_pdf_notifications:
            dispatches = dispatch_official_circular_notifications(db, a, channel="WHATSAPP", class_id=payload.class_id)
        else:
            dispatch_group_workflow_event(
                db,
                event_type="ANNOUNCEMENT_POSTED",
                title=f"Official Circular ({ref_no}) • {a.category}: {a.title}",
                message=a.content[:260],
                entity_id=str(a.id),
            )
    db.commit()
    db.refresh(a)
    return {
        "id": a.id,
        "title": a.title,
        "reference_number": a.reference_number,
        "is_official_circular": a.is_official_circular,
        "image_path": a.image_path,
        "pdf_url": f"/api/public/announcements/{a.id}/pdf",
        "dispatches": dispatches,
    }


@router.post("/announcements/{ann_id}/send-pdf")
def send_official_circular_pdf(
    ann_id: int,
    payload: OfficialCircularSendRequest,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    a = db.query(Announcement).filter(Announcement.id == ann_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Official notification / circular not found.")
    dispatches = dispatch_official_circular_notifications(
        db,
        a,
        channel=payload.channel,
        class_id=payload.class_id,
        custom_note=payload.custom_note,
    )
    log_audit(db, current_user.id, "SEND_CIRCULAR_PDF", "announcement", str(a.id), {"count": len(dispatches)})
    db.commit()
    return {
        "message": f"Official Circular PDF sent to {len(dispatches)} registered contact(s).",
        "dispatches": dispatches,
        "pdf_url": f"/api/public/announcements/{a.id}/pdf",
    }


@router.delete("/announcements/{ann_id}")
def delete_announcement(ann_id: int, db: Session = Depends(get_db)):
    a = db.query(Announcement).filter(Announcement.id == ann_id).first()
    if not a:
        raise HTTPException(status_code=404, detail="Announcement not found.")
    db.delete(a)
    db.commit()
    return {"message": "Announcement deleted."}


# ---------------- NOTIFICATIONS (SMS & WHATSAPP) ----------------

@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db)):
    items = db.query(Notification).order_by(Notification.created_at.desc()).all()
    settings = get_or_create_settings(db)
    return {
        "mode": gateway_status_summary(settings),
        "notifications": [
            {
                "id": n.id,
                "recipient_phone": n.recipient_phone,
                "channel": n.channel,
                "notification_type": n.notification_type,
                "message": n.message,
                "status": n.status,
                "provider": n.provider,
                "provider_message_id": n.provider_message_id,
                "error_detail": n.error_detail,
                "created_at": n.created_at.isoformat(),
                **build_direct_links(n.recipient_phone, n.message),
            }
            for n in items
        ],
    }


@router.post("/notifications/dispatch")
def dispatch_notifications(payload: NotificationDispatchRequest, db: Session = Depends(get_db)):
    q = db.query(Student).filter(Student.is_active == True)
    if payload.student_ids:
        q = q.filter(Student.id.in_(payload.student_ids))
    elif payload.class_id:
        q = q.filter(Student.class_id == payload.class_id)
    students = q.all()
    if not students:
        raise HTTPException(status_code=400, detail="No matching active students found.")

    channels = ["SMS", "WHATSAPP"] if payload.channel.upper() == "BOTH" else [payload.channel.upper()]
    dispatched = []
    batch_tag = datetime.utcnow().strftime("%Y%m%d%H%M")
    for st in students:
        msg = payload.message.replace("{student_name}", st.student_name).replace("{student_code}", st.student_code)
        for ch in channels:
            n = send_notification(
                db,
                recipient_phone=st.parent_phone,
                channel=ch,
                notification_type=payload.notification_type.upper(),
                message=msg,
                dedup_key=f"MANUAL_{batch_tag}_{st.id}_{ch}",
                recipient_user_id=st.parent.user_id if st.parent else None,
                student_id=st.id,
                parent_id=st.parent_id,
            )
            dispatched.append({"student": st.student_code, "channel": ch, "status": n.status, "provider": n.provider})
    db.commit()
    return {"dispatched_count": len(dispatched), "results": dispatched}


@router.post("/notifications/test-gateway")
def test_auto_gateway(
    payload: GatewayTestRequest,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    settings = get_or_create_settings(db)
    mode = gateway_status_summary(settings)
    msg = (payload.test_message or "").strip() or "AK Tuition Automated Gateway Test — Auto-Workflow Connected!"
    grp = dispatch_group_workflow_event(
        db,
        event_type="GATEWAY_TEST",
        title="Automated Gateway Test",
        message=msg,
        entity_id=datetime.utcnow().strftime("%H%M%S"),
    )
    direct_result = None
    if (payload.test_phone or "").strip():
        n = send_notification(
            db,
            recipient_phone=payload.test_phone.strip(),
            channel="WHATSAPP",
            notification_type="GATEWAY_TEST",
            message=msg,
            dedup_key=f"GWTEST_{datetime.utcnow().isoformat()}",
        )
        direct_result = {"status": n.status, "provider": n.provider, "error": n.error_detail}
    db.commit()
    return {
        "mode": mode,
        "group_dispatch": {"status": grp.status, "provider": grp.provider, "error": grp.error_detail},
        "direct_dispatch": direct_result,
    }


@router.put("/parents/{parent_id}/consent")
def update_parent_consent(parent_id: int, payload: ParentConsentUpdate, db: Session = Depends(get_db)):
    p = db.query(Parent).filter(Parent.id == parent_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Parent not found.")
    p.sms_consent = payload.sms_consent
    p.whatsapp_consent = payload.whatsapp_consent
    db.commit()
    return {"message": "Notification consent updated."}


# ---------------- 13 ADMIN REPORTS (PDF + EXCEL) ----------------

@router.get("/reports/{report_type}")
def generate_report(
    report_type: str,
    format: str = Query("pdf", pattern="^(pdf|xlsx)$"),
    class_id: Optional[int] = None,
    student_id: Optional[int] = None,
    examination_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    settings = get_or_create_settings(db)
    rt = report_type.lower()

    if rt == "individual_marks_card":
        if not student_id or not examination_id:
            raise HTTPException(status_code=400, detail="student_id and examination_id are required for individual_marks_card.")
        st = db.query(Student).filter(Student.id == student_id).first()
        ex = db.query(Examination).filter(Examination.id == examination_id).first()
        if not st or not ex:
            raise HTTPException(status_code=404, detail="Student or examination not found.")
        marks = (
            db.query(Mark)
            .filter(Mark.student_id == st.id, Mark.examination_id == ex.id, Mark.status == "PUBLISHED")
            .all()
        )
        if not marks:
            raise HTTPException(status_code=400, detail="No published marks found for this student in the selected examination.")
        total_max = sum(float(m.max_marks) for m in marks)
        total_obt = sum(float(m.marks_obtained) for m in marks)
        pct = round((total_obt / total_max) * 100, 2) if total_max else 0.0
        overall_grade, remark = compute_grade(pct, settings.grading_rules)
        res_status = "PASS" if pct >= 35 else "FAIL"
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
                {
                    "subject": m.subject.name if m.subject else "",
                    "max_marks": float(m.max_marks),
                    "marks_obtained": float(m.marks_obtained),
                    "grade": m.grade,
                    "remarks": m.remarks or "-",
                }
                for m in marks
            ],
            total_max=total_max,
            total_obtained=total_obt,
            percentage=pct,
            overall_grade=overall_grade,
            result_status=res_status,
            teacher_remarks=remark,
            class_rank=rank,
            class_total_students=class_tot,
            examination_id=ex.id,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="MarksCard_{st.student_code}_Exam{ex.id}.pdf"'},
        )

    title = rt.replace("_", " ").title()
    subtitle = f"Academic Year {settings.academic_year_label}"
    headers = []
    rows = []

    if rt in ("overall_students", "class_wise_students"):
        q = db.query(Student)
        if class_id:
            q = q.filter(Student.class_id == class_id)
        students = q.order_by(Student.class_id.asc(), Student.student_code.asc()).all()
        title = "Class-Wise Student Report" if rt == "class_wise_students" else "Overall Student Directory Report"
        headers = ["Student ID", "Student Name", "Class", "Section", "Parent Name", "Parent Phone", "Admission Date", "Status"]
        rows = [
            [
                s.student_code,
                s.student_name,
                s.school_class.name if s.school_class else "",
                s.section,
                s.parent_name,
                s.parent_phone,
                s.admission_date.isoformat(),
                "Active" if s.is_active else "Inactive",
            ]
            for s in students
        ]

    elif rt in ("student_attendance", "absent_students"):
        q = db.query(Attendance).join(Student)
        if class_id:
            q = q.filter(Attendance.class_id == class_id)
        if student_id:
            q = q.filter(Attendance.student_id == student_id)
        if start_date:
            q = q.filter(Attendance.attendance_date >= start_date)
        if end_date:
            q = q.filter(Attendance.attendance_date <= end_date)
        if rt == "absent_students":
            q = q.filter(Attendance.status == "ABSENT")
            title = "Absent Student Report"
        else:
            title = "Student Attendance Register Report"
        recs = q.order_by(Attendance.attendance_date.desc()).limit(500).all()
        headers = ["Date", "Student ID", "Student Name", "Class", "Status", "Remarks"]
        rows = [
            [
                r.attendance_date.isoformat(),
                r.student.student_code if r.student else "",
                r.student.student_name if r.student else "",
                r.school_class.name if r.school_class else "",
                r.status,
                r.remarks or "-",
            ]
            for r in recs
        ]

    elif rt == "overall_attendance_percentage":
        title = "Overall Attendance Percentage Report"
        q = db.query(Student)
        if class_id:
            q = q.filter(Student.class_id == class_id)
        if student_id:
            q = q.filter(Student.id == student_id)
        students = q.order_by(Student.student_code.asc()).all()
        headers = ["Student ID", "Student Name", "Class", "Working Days", "Present Days", "Absent Days", "Attendance %"]
        for s in students:
            aq = db.query(Attendance).filter(Attendance.student_id == s.id)
            if start_date:
                aq = aq.filter(Attendance.attendance_date >= start_date)
            if end_date:
                aq = aq.filter(Attendance.attendance_date <= end_date)
            tot = aq.count()
            pres = aq.filter(Attendance.status == "PRESENT").count()
            pct = round((pres / tot) * 100, 2) if tot else 0.0
            rows.append([s.student_code, s.student_name, s.school_class.name if s.school_class else "", tot, pres, tot - pres, f"{pct}%"])

    elif rt == "examination_timetable":
        title = "Examination Timetable Report"
        q = db.query(ExaminationSubject).join(Examination)
        if class_id:
            q = q.filter(Examination.class_id == class_id)
        if examination_id:
            q = q.filter(ExaminationSubject.examination_id == examination_id)
        items = q.order_by(ExaminationSubject.exam_date.asc()).all()
        headers = ["Examination", "Class", "Subject", "Exam Date", "Start Time", "Duration (min)", "Max Marks"]
        rows = [
            [
                es.examination.name if es.examination else "",
                es.examination.school_class.name if es.examination and es.examination.school_class else "",
                es.subject.name if es.subject else "",
                es.exam_date.isoformat(),
                es.start_time,
                es.duration_minutes,
                float(es.max_marks),
            ]
            for es in items
        ]

    elif rt == "examination_results":
        title = "Examination Results Report (Published)"
        q = db.query(Mark).join(Student).filter(Mark.status == "PUBLISHED")
        if class_id:
            q = q.filter(Student.class_id == class_id)
        if student_id:
            q = q.filter(Mark.student_id == student_id)
        if examination_id:
            q = q.filter(Mark.examination_id == examination_id)
        if subject_id:
            q = q.filter(Mark.subject_id == subject_id)
        marks = q.order_by(Mark.examination_id.desc(), Student.student_code.asc()).all()
        headers = ["Student ID", "Student Name", "Class", "Examination", "Subject", "Max Marks", "Obtained", "Grade"]
        rows = [
            [
                m.student.student_code,
                m.student.student_name,
                m.student.school_class.name if m.student.school_class else "",
                m.examination.name if m.examination else "",
                m.subject.name if m.subject else "",
                float(m.max_marks),
                float(m.marks_obtained),
                m.grade,
            ]
            for m in marks
        ]

    elif rt == "class_wise_performance":
        title = "Class-Wise Academic Performance Report"
        classes = db.query(SchoolClass).order_by(SchoolClass.grade_level.asc()).all()
        headers = ["Class", "Students", "Evaluated Entries", "Total Max", "Total Obtained", "Average %"]
        for c in classes:
            if class_id and c.id != class_id:
                continue
            q = db.query(Mark).join(Student).filter(Student.class_id == c.id, Mark.status == "PUBLISHED")
            if examination_id:
                q = q.filter(Mark.examination_id == examination_id)
            m_list = q.all()
            tot_max = sum(float(m.max_marks) for m in m_list)
            tot_obt = sum(float(m.marks_obtained) for m in m_list)
            avg = round((tot_obt / tot_max) * 100, 2) if tot_max else 0.0
            st_cnt = db.query(Student).filter(Student.class_id == c.id, Student.is_active == True).count()
            rows.append([f"{c.name} ({c.section})", st_cnt, len(m_list), tot_max, tot_obt, f"{avg}%"])

    elif rt in ("fee_collection", "student_payment_history"):
        title = "Student Payment History Report" if rt == "student_payment_history" else "Fee Collection Report"
        q = db.query(Payment).join(Student).filter(Payment.status == "VERIFIED")
        if class_id:
            q = q.filter(Student.class_id == class_id)
        if student_id:
            q = q.filter(Payment.student_id == student_id)
        if start_date:
            q = q.filter(Payment.payment_date >= start_date)
        if end_date:
            q = q.filter(Payment.payment_date <= end_date)
        pays = q.order_by(Payment.payment_date.desc()).all()
        headers = ["Receipt No", "Date", "Student ID", "Student Name", "Class", "Mode", "Reference", "Amount (Rs.)"]
        rows = [
            [
                p.receipt.receipt_number if p.receipt else f"AKR-{p.id}",
                p.payment_date.isoformat(),
                p.student.student_code,
                p.student.student_name,
                p.student.school_class.name if p.student.school_class else "",
                p.payment_mode,
                p.reference_number or "-",
                f"{float(p.amount):,.2f}",
            ]
            for p in pays
        ]

    elif rt == "pending_fees":
        title = "Pending Tuition Fee Report"
        q = db.query(Fee).join(Student).filter(Fee.pending_amount > 0)
        if class_id:
            q = q.filter(Student.class_id == class_id)
        if student_id:
            q = q.filter(Fee.student_id == student_id)
        fees = q.order_by(Fee.pending_amount.desc()).all()
        headers = ["Student ID", "Student Name", "Class", "Parent Phone", "Total Fee", "Paid", "Pending"]
        rows = [
            [
                f.student.student_code,
                f.student.student_name,
                f.student.school_class.name if f.student.school_class else "",
                f.student.parent_phone,
                f"{float(f.total_fees):,.2f}",
                f"{float(f.paid_amount):,.2f}",
                f"{float(f.pending_amount):,.2f}",
            ]
            for f in fees
        ]

    elif rt == "overall_student_results":
        title = "Standard Overall Student Result Banner"
        payload_data = build_overall_marksheet_payload(
            db,
            examination_id=examination_id,
            class_id=class_id,
            student_id=student_id,
            include_pending=False,
        )
        entries = payload_data["rows"]
        subject_cols = payload_data["subject_columns"]
        headers = ["Student ID", "Student Name", "Class", "Examination"] + [sc["label"] for sc in subject_cols] + ["Obtained", "Max", "%", "Grade", "Rank", "Result"]
        for e in entries:
            s_map = e.get("subject_marks") or {}
            sub_vals = [
                f"{s_map[sc['key']]['obtained']:g}/{s_map[sc['key']]['max']:g}" if sc["key"] in s_map else "-"
                for sc in subject_cols
            ]
            rows.append([
                e["student_code"],
                e["student_name"],
                e["class_name"],
                e["exam_name"],
                *sub_vals,
                e["total_obtained"],
                e["total_max"],
                f"{e['percentage']}%",
                e["grade"],
                f"#{e['rank']}/{e['total_in_class']}" if e.get("rank") else "-",
                e["result_label"],
            ])

        if format != "xlsx":
            pdf_bytes = generate_overall_result_sheet_pdf(
                title="OVERALL STUDENT EXAMINATION RESULT BANNER",
                subtitle=subtitle,
                entries=entries,
                subject_columns=subject_cols,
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
                headers={"Content-Disposition": 'attachment; filename="AKTP_overall_student_results.pdf"'},
            )

    elif rt == "teacher_report":
        title = "Faculty & Teaching Assignments Report"
        teachers = db.query(Teacher).order_by(Teacher.teacher_code.asc()).all()
        headers = ["Teacher ID", "Name", "Qualification", "Specialization", "Phone", "Assigned Subjects", "Status"]
        for t in teachers:
            assigns = ", ".join(
                f"{a.school_class.name} {a.subject.code}" for a in t.assignments if a.school_class and a.subject
            ) or "None"
            rows.append([t.teacher_code, t.teacher_name, t.qualification or "-", t.specialization or "-", t.phone, assigns, "Active" if t.is_active else "Inactive"])

    else:
        raise HTTPException(status_code=404, detail=f"Unknown report type '{report_type}'.")

    if format == "xlsx":
        xls_bytes = generate_excel_report(title=title, headers=headers, rows=rows)
        return Response(
            content=xls_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="AKTP_{rt}.xlsx"'},
        )

    pdf_bytes = generate_branded_table_pdf(
        title=title,
        subtitle=subtitle,
        headers=headers,
        rows=rows,
        logo_path=settings.logo_path,
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        landscape_mode=len(headers) > 6,
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        signature_path=settings.director_signature_path,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AKTP_{rt}.pdf"'},
    )


# ---------------- ADMIN SETTINGS & AUDIT LOGS ----------------

@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    s = get_or_create_settings(db)
    return {
        "tuition_name": s.tuition_name,
        "tagline": s.tagline,
        "director_name": s.director_name,
        "director_designation": s.director_designation,
        "director_signature_path": s.director_signature_path,
        "logo_path": s.logo_path or "/assets/ak-tuition-logo.png",
        "phone": s.phone,
        "email": s.email,
        "address": s.address,
        "academic_year_label": s.academic_year_label,
        "grading_rules": s.grading_rules,
        "attendance_min_percentage": float(s.attendance_min_percentage),
        "exam_settings": s.exam_settings,
        "sms_provider": s.sms_provider,
        "sms_enabled": s.sms_enabled,
        "msg91_sender_id": s.msg91_sender_id,
        "msg91_template_id": s.msg91_template_id,
        "has_msg91_auth_key": bool(s.msg91_auth_key),
        "whatsapp_enabled": s.whatsapp_enabled,
        "whatsapp_phone_number_id": s.whatsapp_phone_number_id,
        "has_whatsapp_access_token": bool(s.whatsapp_access_token),
        "whatsapp_webhook_url": getattr(s, "whatsapp_webhook_url", None) or "",
        "whatsapp_group_id": getattr(s, "whatsapp_group_id", None) or "",
        "sms_webhook_url": getattr(s, "sms_webhook_url", None) or "",
        "telegram_chat_id": getattr(s, "telegram_chat_id", None) or "",
        "has_telegram_bot_token": bool(getattr(s, "telegram_bot_token", None)),
        "auto_notify_group_on_events": bool(getattr(s, "auto_notify_group_on_events", True)),
        "has_gemini_api_key": bool(getattr(s, "gemini_api_key", None)),
        "has_openai_api_key": bool(getattr(s, "openai_api_key", None)),
        "openai_model": getattr(s, "openai_model", None) or "gpt-4o-mini",
        "notification_templates": s.notification_templates,
    }


@router.put("/settings")
def update_settings(payload: SettingsUpdate, request: Request, current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    s = get_or_create_settings(db)
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        if k in ("msg91_auth_key", "whatsapp_access_token", "telegram_bot_token", "gemini_api_key", "openai_api_key") and (v is None or v == ""):
            continue
        setattr(s, k, v)
    log_audit(db, current_user.id, "UPDATE_SETTINGS", "institution_settings", str(s.id), {"keys": list(data.keys())}, request)
    db.commit()
    return {"message": "Settings updated successfully."}


@router.post("/settings/test-ai")
def test_ai_provider_connection(
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.services.ai_subject_engine import call_live_llm

    s = get_or_create_settings(db)
    txt, mode = call_live_llm(
        s,
        sys_prompt="Reply concisely in one sentence.",
        history=[],
        user_prompt="Say: AKTP ChatGPT / AI Help Bot is LIVE and ready!",
    )
    if txt:
        return {"ok": True, "mode": mode, "reply": txt}
    return {
        "ok": False,
        "mode": "ZERO_KEY_BUILT_IN",
        "reply": "No OpenAI / ChatGPT or Gemini key active yet — Built-in Math Solver + Wikipedia Knowledge + Diagrams mode is active.",
    }


@router.post("/settings/signature")
async def upload_director_signature(file: UploadFile = File(...), current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    ext = Path(file.filename or "sig.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=400, detail="Only PNG or JPG signature images are allowed.")
    content = await file.read()
    fname = f"director_sig_{uuid.uuid4().hex[:8]}{ext}"
    (SIGNATURES_DIR / fname).write_bytes(content)
    s = get_or_create_settings(db)
    s.director_signature_path = f"/uploads/signatures/{fname}"
    log_audit(db, current_user.id, "UPLOAD_DIRECTOR_SIGNATURE", "institution_settings", str(s.id))
    db.commit()
    return {"director_signature_path": s.director_signature_path}


@router.post("/settings/logo")
async def upload_official_logo(file: UploadFile = File(...), current_user: User = Depends(require_roles(["admin"])), db: Session = Depends(get_db)):
    ext = Path(file.filename or "logo.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=400, detail="Only PNG or JPG logo images are allowed.")
    content = await file.read()
    fname = f"ak_logo_{uuid.uuid4().hex[:8]}{ext}"
    (LOGOS_DIR / fname).write_bytes(content)
    s = get_or_create_settings(db)
    s.logo_path = f"/uploads/logos/{fname}"
    log_audit(db, current_user.id, "UPLOAD_LOGO", "institution_settings", str(s.id))
    db.commit()
    return {"logo_path": s.logo_path}


# ---------------- STAFF ACCOUNTS MANAGEMENT ----------------

@router.get("/staff")
def list_staff_accounts(db: Session = Depends(get_db)):
    role = db.query(Role).filter(Role.name == "staff").first()
    if not role:
        return []
    users = db.query(User).filter(User.role_id == role.id).order_by(User.id.asc()).all()
    return [
        {
            "id": u.id,
            "staff_code": f"STF-{u.id:03d}",
            "full_name": u.full_name,
            "username": u.username,
            "phone": u.phone,
            "email": u.email,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]


@router.post("/staff")
def create_staff_account(
    payload: StaffCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    uname = payload.username.strip().lower()
    if db.query(User).filter(func.lower(User.username) == uname).first():
        raise HTTPException(status_code=400, detail="Username is already taken.")
    role = db.query(Role).filter(Role.name == "staff").first()
    if not role:
        role = Role(name="staff", description="AK Tuition office & academic staff account")
        db.add(role)
        db.flush()
    pwd = (payload.password or "").strip() or generate_unique_password("ST")
    u = User(
        role_id=role.id,
        username=uname,
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=(payload.email or "").strip() or None,
        password_hash=hash_password(pwd),
        is_active=True,
    )
    db.add(u)
    db.flush()
    log_audit(db, current_user.id, "CREATE_STAFF", "user", str(u.id), {"username": uname}, request)
    db.commit()
    return {
        "id": u.id,
        "staff_code": f"STF-{u.id:03d}",
        "full_name": u.full_name,
        "username": u.username,
        "staff_password": pwd,
    }


@router.post("/staff/{user_id}/reset-credentials")
def reset_staff_credentials(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    role = db.query(Role).filter(Role.name == "staff").first()
    u = db.query(User).filter(User.id == user_id, User.role_id == (role.id if role else -1)).first()
    if not u:
        raise HTTPException(status_code=404, detail="Staff account not found.")
    new_pwd = generate_unique_password("ST")
    u.password_hash = hash_password(new_pwd)
    log_audit(db, current_user.id, "RESET_STAFF_CREDENTIALS", "user", str(u.id), {"username": u.username}, request)
    db.commit()
    return {
        "id": u.id,
        "staff_code": f"STF-{u.id:03d}",
        "full_name": u.full_name,
        "username": u.username,
        "staff_password": new_pwd,
    }


@router.delete("/staff/{user_id}")
def toggle_or_delete_staff(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    role = db.query(Role).filter(Role.name == "staff").first()
    u = db.query(User).filter(User.id == user_id, User.role_id == (role.id if role else -1)).first()
    if not u:
        raise HTTPException(status_code=404, detail="Staff account not found.")
    u.is_active = not u.is_active
    log_audit(db, current_user.id, "TOGGLE_STAFF_ACTIVE", "user", str(u.id), {"is_active": u.is_active}, request)
    db.commit()
    return {"id": u.id, "is_active": u.is_active, "message": "Staff account status updated."}


# ---------------- PARTNER COLLEGE / EXTERNAL TUITION ACCOUNTS ----------------

@router.get("/partners")
def list_partner_colleges(db: Session = Depends(get_db)):
    role = db.query(Role).filter(Role.name == "partner").first()
    if not role:
        return []
    users = db.query(User).filter(User.role_id == role.id).order_by(User.id.asc()).all()
    return [
        {
            "id": u.id,
            "partner_code": f"PRT-{u.id:03d}",
            "college_name": u.full_name,
            "username": u.username,
            "phone": u.phone,
            "email": u.email,
            "is_active": u.is_active,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in users
    ]


@router.post("/partners")
def create_partner_college(
    payload: PartnerAccountCreate,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    uname = payload.username.strip().lower()
    if not uname:
        raise HTTPException(status_code=400, detail="Enter a username for the partner college/tuition.")
    if db.query(User).filter(func.lower(User.username) == uname).first():
        raise HTTPException(status_code=400, detail="Username is already taken.")
    role = db.query(Role).filter(Role.name == "partner").first()
    if not role:
        role = Role(name="partner", description="External partner college or tuition centre account")
        db.add(role)
        db.flush()
    pwd = (payload.password or "").strip() or generate_unique_password("PR")
    u = User(
        role_id=role.id,
        username=uname,
        full_name=payload.college_name.strip(),
        phone=payload.phone.strip(),
        email=(payload.email or "").strip() or None,
        password_hash=hash_password(pwd),
        is_active=True,
    )
    db.add(u)
    db.flush()
    log_audit(db, current_user.id, "CREATE_PARTNER_COLLEGE", "user", str(u.id), {"username": uname, "college": u.full_name}, request)
    db.commit()
    return {
        "id": u.id,
        "partner_code": f"PRT-{u.id:03d}",
        "college_name": u.full_name,
        "username": u.username,
        "phone": u.phone,
        "partner_password": pwd,
        "message": f"Partner College/Tuition '{u.full_name}' added! Login ID: {u.username} | Password: {pwd}",
    }


@router.post("/partners/{user_id}/reset-credentials")
def reset_partner_credentials(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    role = db.query(Role).filter(Role.name == "partner").first()
    u = db.query(User).filter(User.id == user_id, User.role_id == (role.id if role else -1)).first()
    if not u:
        raise HTTPException(status_code=404, detail="Partner college/tuition account not found.")
    new_pwd = generate_unique_password("PR")
    u.password_hash = hash_password(new_pwd)
    log_audit(db, current_user.id, "RESET_PARTNER_CREDENTIALS", "user", str(u.id), {"username": u.username}, request)
    db.commit()
    return {
        "id": u.id,
        "partner_code": f"PRT-{u.id:03d}",
        "college_name": u.full_name,
        "username": u.username,
        "partner_password": new_pwd,
    }


@router.delete("/partners/{user_id}")
def toggle_or_delete_partner(
    user_id: int,
    hard_delete: bool = False,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    role = db.query(Role).filter(Role.name == "partner").first()
    u = db.query(User).filter(User.id == user_id, User.role_id == (role.id if role else -1)).first()
    if not u:
        raise HTTPException(status_code=404, detail="Partner college/tuition account not found.")
    if hard_delete:
        db.query(PartnerPaperDispatch).filter(PartnerPaperDispatch.partner_user_id == u.id).delete()
        db.query(AuditLog).filter(AuditLog.user_id == u.id).update({"user_id": None})
        db.query(Notification).filter(Notification.recipient_user_id == u.id).update({"recipient_user_id": None})
        db.delete(u)
        db.commit()
        return {"message": f"Partner account '{u.full_name}' permanently deleted."}
    u.is_active = not u.is_active
    log_audit(db, current_user.id, "TOGGLE_PARTNER_ACTIVE", "user", str(u.id), {"is_active": u.is_active}, request)
    db.commit()
    return {"id": u.id, "is_active": u.is_active, "message": "Partner account status updated."}


# ---------------- QUESTION PAPERS (CONFIDENTIAL ADMIN DOWNLOAD) ----------------

@router.get("/question-papers")
def admin_list_question_papers(db: Session = Depends(get_db)):
    papers = db.query(QuestionPaper).order_by(QuestionPaper.created_at.desc()).all()
    teacher_map = {t.id: t.teacher_name for t in db.query(Teacher).all()}
    partner_dispatches = db.query(PartnerPaperDispatch).order_by(PartnerPaperDispatch.sent_at.desc()).all()
    now_utc = datetime.utcnow()
    disp_by_paper = {}
    for pd in partner_dispatches:
        p_exp = getattr(pd, "expires_at", None)
        disp_by_paper.setdefault(pd.question_paper_id, []).append({
            "id": pd.id,
            "partner_user_id": pd.partner_user_id,
            "college_name": pd.college_name,
            "secure_pin": pd.secure_pin,
            "sent_at_label": _fmt_ist(pd.sent_at),
            "expires_at_label": _fmt_ist(p_exp) if p_exp else None,
            "is_expired": bool(p_exp and now_utc >= p_exp),
            "downloaded_at_label": _fmt_ist(pd.downloaded_at) if pd.downloaded_at else None,
            "download_count": int(pd.download_count or 0),
        })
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
            "subject_code": qp.subject.code if qp.subject else f"AKQP-{qp.id}",
            "examination_id": qp.examination_id,
            "exam_name": qp.examination.name if qp.examination else qp.title,
            "teacher_name": teacher_map.get(qp.teacher_id) or "Administrator (Controller)",
            "duration_minutes": qp.duration_minutes,
            "total_marks": float(qp.total_marks),
            "source_mode": getattr(qp, "source_mode", "MANUAL") or "MANUAL",
            "uploaded_pdf_name": getattr(qp, "uploaded_pdf_name", None),
            "has_uploaded_pdf": bool(getattr(qp, "uploaded_pdf_data", None)),
            "question_count": len(qp.questions),
            "instructions": qp.instructions or "",
            "evaluation_scheme": qp.evaluation_scheme or "",
            "watermark_text": qp.watermark_text,
            "share_code": qp.share_code,
            "quiz_link_enabled": bool(getattr(qp, "quiz_link_enabled", True)),
            "quiz_url": f"https://aktp-backend-production.up.railway.app/quiz/{qp.share_code}" if qp.share_code else None,
            "submitted_at": qp.created_at.isoformat(),
            "submitted_at_label": _fmt_ist(qp.created_at),
            "admin_approved": bool(getattr(qp, "admin_approved", False)),
            "approved_at_label": _fmt_ist(qp.approved_at) if getattr(qp, "approved_at", None) else None,
            "qpds_sent_at_label": _fmt_ist(qp.qpds_sent_at) if getattr(qp, "qpds_sent_at", None) else _fmt_ist(qp.created_at),
            "qpds_unlock_at": qp.qpds_unlock_at.isoformat() if getattr(qp, "qpds_unlock_at", None) else None,
            "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at) if getattr(qp, "qpds_unlock_at", None) else None,
            "qpds_is_sealed": bool(getattr(qp, "qpds_unlock_at", None) and now_utc < qp.qpds_unlock_at),
            "qpds_expires_at": qp.qpds_expires_at.isoformat() if getattr(qp, "qpds_expires_at", None) else None,
            "qpds_expires_at_label": _fmt_ist(qp.qpds_expires_at) if getattr(qp, "qpds_expires_at", None) else None,
            "qpds_is_expired": bool(getattr(qp, "qpds_expires_at", None) and now_utc >= qp.qpds_expires_at),
            "qpds_remaining_minutes": max(0, int((qp.qpds_expires_at - now_utc).total_seconds() // 60)) if getattr(qp, "qpds_expires_at", None) else None,
            "staff_download_pin": getattr(qp, "staff_download_pin", None),
            "staff_downloaded_at_label": _fmt_ist(qp.staff_downloaded_at) if getattr(qp, "staff_downloaded_at", None) else None,
            "staff_downloaded_by": getattr(qp, "staff_downloaded_by", None),
            "staff_download_count": int(getattr(qp, "staff_download_count", 0) or 0),
            "partner_dispatches": disp_by_paper.get(qp.id, []),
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
                    "options": [{"option_label": o.option_label, "option_text": o.option_text} for o in q.options],
                }
                for q in qp.questions
            ],
        }
        for qp in papers
    ]


@router.post("/question-papers/ai-generate")
def admin_ai_generate_question_paper_draft(
    payload: TeacherAiQuestionPaperRequest,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _generate_ai_qp_draft_impl

    return _generate_ai_qp_draft_impl(payload, db)


@router.post("/question-papers/parse-text")
def admin_parse_question_paper_text(
    payload: QuestionPaperParseTextRequest,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _parse_qp_text_impl

    return _parse_qp_text_impl(payload, db)


@router.post("/question-papers")
def admin_create_question_paper(
    payload: QuestionPaperCreate,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _create_question_paper_impl

    return _create_question_paper_impl(
        payload,
        request,
        current_user,
        db,
        teacher_id=None,
        creator_label=current_user.full_name or "AK Tuition Administrator",
        auto_approve_admin=True,
    )


@router.put("/question-papers/{paper_id}")
def admin_update_question_paper(
    paper_id: int,
    payload: QuestionPaperCreate,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _update_question_paper_impl

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _update_question_paper_impl(qp, payload, request, current_user, db, is_admin_edit=True)


@router.post("/question-papers/{paper_id}/generate-scheme")
def admin_generate_answer_scheme_for_paper(
    paper_id: int,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _generate_answer_scheme_impl

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _generate_answer_scheme_impl(qp, db)


@router.put("/question-papers/{paper_id}/scheme")
def admin_update_manual_scheme(
    paper_id: int,
    payload: ManualSchemeUpdateRequest,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _update_manual_scheme_impl

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _update_manual_scheme_impl(qp, payload, db)


@router.post("/question-papers/{paper_id}/toggle-quiz-link")
def admin_toggle_quiz_link(
    paper_id: int,
    enable: Optional[bool] = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _toggle_quiz_link_impl

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    return _toggle_quiz_link_impl(qp, enable, current_user.full_name or "Admin", db)


def _arm_two_hour_expiry(qp: QuestionPaper, now_utc: datetime) -> datetime:
    base_utc = qp.qpds_unlock_at if (qp.qpds_unlock_at and qp.qpds_unlock_at > now_utc) else now_utc
    exp = base_utc + timedelta(hours=2)
    qp.qpds_expires_at = exp
    return exp


@router.post("/question-papers/{paper_id}/qpds-dispatch")
def admin_qpds_auto_dispatch(
    paper_id: int,
    payload: QpdsDispatchRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Automatic QPDS (Question Paper Delivery System) Vault & Batch Delivery to Staff + All Partner Colleges + Group."""
    from urllib.parse import quote
    from app.routers.teacher import _to_naive_utc

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    now_utc = datetime.utcnow()
    if payload.clear_schedule:
        qp.qpds_unlock_at = None
    elif payload.unlock_at is not None:
        qp.qpds_unlock_at = _to_naive_utc(payload.unlock_at)

    if not qp.qpds_sent_at:
        qp.qpds_sent_at = now_utc
    if not qp.staff_download_pin or payload.regenerate_pins:
        qp.staff_download_pin = "".join(secrets.choice("0123456789") for _ in range(6))
    qp.admin_approved = True
    qp.approved_by_user_id = current_user.id
    qp.approved_at = now_utc
    expires_utc = _arm_two_hour_expiry(qp, now_utc)
    expires_label = _fmt_ist(expires_utc)
    db.flush()

    unlock_label = _fmt_ist(qp.qpds_unlock_at) if qp.qpds_unlock_at else "UNLOCKED IMMEDIATELY"
    cls_lbl = f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else ""
    sb_lbl = qp.subject.name if qp.subject else ""

    staff_dispatches = []
    if payload.send_to_staff:
        staff_role = db.query(Role).filter(Role.name == "staff").first()
        staff_users = db.query(User).filter(User.role_id == staff_role.id, User.is_active == True).all() if staff_role else []
        staff_msg = (
            f"AK TUITION QPDS — QUESTION PAPER DISPATCH\n"
            f"Paper: {qp.title} (AKQP-{qp.id})\n"
            f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
            f"QPDS Unlock Window: {unlock_label}\n"
            f"Secure Staff PIN: {qp.staff_download_pin}\n"
            f"Staff Portal: https://aktp-backend-production.up.railway.app/login/staff"
        )
        seen_s = set()
        ts = int(now_utc.timestamp())
        for su in staff_users:
            if not su.phone:
                continue
            tail = "".join(ch for ch in su.phone if ch.isdigit())[-10:]
            if not tail or tail in seen_s:
                continue
            seen_s.add(tail)
            send_notification(
                db,
                recipient_phone=su.phone.strip(),
                channel="WHATSAPP",
                notification_type="QPDS_STAFF_DISPATCH",
                message=staff_msg,
                dedup_key=f"QPDS_STF_{qp.id}_{tail}_{ts}",
                recipient_user_id=su.id,
            )
            staff_dispatches.append({"target": su.full_name, "phone": su.phone.strip(), **build_direct_links(su.phone.strip(), staff_msg)})

    partner_dispatches_out = []
    if payload.send_to_all_partners:
        prt_role = db.query(Role).filter(Role.name == "partner").first()
        prt_users = db.query(User).filter(User.role_id == prt_role.id, User.is_active == True).all() if prt_role else []
        for pu in prt_users:
            disp = (
                db.query(PartnerPaperDispatch)
                .filter(PartnerPaperDispatch.question_paper_id == qp.id, PartnerPaperDispatch.partner_user_id == pu.id)
                .first()
            )
            if not disp:
                pin = "".join(secrets.choice("0123456789") for _ in range(6))
                disp = PartnerPaperDispatch(
                    question_paper_id=qp.id,
                    partner_user_id=pu.id,
                    college_name=pu.full_name,
                    secure_pin=pin,
                    sent_at=now_utc,
                    expires_at=expires_utc,
                    sent_by_user_id=current_user.id,
                )
                db.add(disp)
                db.flush()
            else:
                if payload.regenerate_pins or not disp.secure_pin:
                    disp.secure_pin = "".join(secrets.choice("0123456789") for _ in range(6))
                disp.sent_at = now_utc
                disp.expires_at = expires_utc
                disp.college_name = pu.full_name
                disp.sent_by_user_id = current_user.id

            p_msg = (
                f"AK TUITION QPDS — PARTNER COLLEGE DISPATCH\n"
                f"To: {pu.full_name} ({pu.username})\n"
                f"Paper: {qp.title} (AKQP-{qp.id})\n"
                f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
                f"QPDS Unlock Window: {unlock_label}\n"
                f"Secure Partner PIN: {disp.secure_pin}\n"
                f"Partner Portal: https://aktp-backend-production.up.railway.app/login/partner"
            )
            links = build_direct_links(pu.phone.strip(), p_msg) if pu.phone else {}
            if pu.phone:
                send_notification(
                    db,
                    recipient_phone=pu.phone.strip(),
                    channel="WHATSAPP",
                    notification_type="QPDS_PARTNER_DISPATCH",
                    message=p_msg,
                    dedup_key=f"QPDS_PRT_{qp.id}_{pu.id}_{int(now_utc.timestamp())}",
                    recipient_user_id=pu.id,
                )
            partner_dispatches_out.append({
                "id": disp.id,
                "college_name": disp.college_name,
                "secure_pin": disp.secure_pin,
                "sent_at_label": _fmt_ist(disp.sent_at),
                "expires_at_label": expires_label,
                **links,
            })

    grp_text = (
        f"AK TUITION QPDS AUTOMATED DELIVERY\n"
        f"Paper: {qp.title} (AKQP-{qp.id})\n"
        f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
        f"Status: {unlock_label}\n"
        f"Auto-Disappears After 2 Hrs: {expires_label}\n"
        f"Staff PIN: {qp.staff_download_pin}\n"
        f"Staff Portal: https://aktp-backend-production.up.railway.app/login/staff\n"
        f"Partner Portal: https://aktp-backend-production.up.railway.app/login/partner"
    )
    if payload.send_to_group:
        dispatch_group_workflow_event(
            db,
            event_type="QPDS_BATCH_DISPATCH",
            title=f"QPDS Dispatched: AKQP-{qp.id}",
            message=grp_text,
            entity_id=str(qp.id),
        )

    log_audit(
        db,
        current_user.id,
        "ADMIN_QPDS_AUTO_DISPATCH",
        "question_paper",
        str(qp.id),
        {"unlock_at": unlock_label, "expires_at": expires_label, "partner_count": len(partner_dispatches_out), "staff_count": len(staff_dispatches)},
        request,
    )
    db.commit()
    return {
        "id": qp.id,
        "staff_download_pin": qp.staff_download_pin,
        "qpds_unlock_at": qp.qpds_unlock_at.isoformat() if qp.qpds_unlock_at else None,
        "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at) if qp.qpds_unlock_at else None,
        "qpds_is_sealed": bool(qp.qpds_unlock_at and now_utc < qp.qpds_unlock_at),
        "qpds_expires_at": expires_utc.isoformat(),
        "qpds_expires_at_label": expires_label,
        "partner_dispatches": partner_dispatches_out,
        "staff_dispatches": staff_dispatches,
        "whatsapp_group_share_url": f"https://wa.me/?text={quote(grp_text)}",
        "message": (
            f"QPDS Dispatched for AKQP-{qp.id}! "
            f"Staff PIN: {qp.staff_download_pin} | Colleges Sent: {len(partner_dispatches_out)} | Auto-Disappears: {expires_label}"
        ),
    }


@router.post("/question-papers/{paper_id}/approve")
def admin_approve_dispatch_question_paper(
    paper_id: int,
    payload: QuestionPaperAdminApproveRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")

    now_utc = datetime.utcnow()
    if not qp.staff_download_pin or payload.regenerate_pin:
        qp.staff_download_pin = "".join(secrets.choice("0123456789") for _ in range(6))
    qp.admin_approved = True
    qp.approved_by_user_id = current_user.id
    qp.approved_at = now_utc
    _arm_two_hour_expiry(qp, now_utc)
    db.flush()

    dispatches = []
    if payload.send_notifications:
        staff_role = db.query(Role).filter(Role.name == "staff").first()
        staff_users = (
            db.query(User).filter(User.role_id == staff_role.id, User.is_active == True).all()
            if staff_role
            else []
        )
        target_phones = []
        if payload.staff_phone and payload.staff_phone.strip():
            target_phones.append(("Authorized Staff", payload.staff_phone.strip(), None))
        for su in staff_users:
            if su.phone:
                target_phones.append((su.full_name, su.phone, su.id))

        cls_lbl = f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else ""
        sb_lbl = qp.subject.name if qp.subject else ""
        msg = (
            f"AK TUITION - SECURE QUESTION PAPER AUTHORIZED\n"
            f"Paper: {qp.title} (AKQP-{qp.id})\n"
            f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
            f"Secure Staff Download PIN: {qp.staff_download_pin}\n"
            f"Log in to Staff Portal -> Confidential Papers & enter this PIN to preview/download."
        )
        seen = set()
        ts = int(datetime.utcnow().timestamp())
        for staff_name, raw_phone, uid in target_phones:
            clean_p = raw_phone.strip()
            tail = "".join(ch for ch in clean_p if ch.isdigit())[-10:]
            if not clean_p or not tail or tail in seen:
                continue
            seen.add(tail)
            send_notification(
                db,
                recipient_phone=clean_p,
                channel="WHATSAPP",
                notification_type="QP_SECURE_PIN",
                message=msg,
                dedup_key=f"QP_PIN_{qp.id}_{tail}_{ts}",
                recipient_user_id=uid,
            )
            dispatches.append({"staff_name": staff_name, "phone": clean_p, **build_direct_links(clean_p, msg)})

    dispatch_group_workflow_event(
        db,
        event_type="QP_ADMIN_APPROVED",
        title=f"Question Paper Approved & Dispatched (AKQP-{qp.id})",
        message=f"Admin approved {qp.title} ({qp.subject.name if qp.subject else ''}) for Authorized Staff download with secure PIN.",
        entity_id=str(qp.id),
    )
    cls_lbl = f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else ""
    sb_lbl = qp.subject.name if qp.subject else ""
    grp_text = (
        f"AK TUITION - QUESTION PAPER AUTHORIZED\n"
        f"Paper: {qp.title} (AKQP-{qp.id})\n"
        f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
        f"Secure Staff Download PIN: {qp.staff_download_pin}\n"
        f"Staff Portal: https://aktp-portal.netlify.app/staff"
    )
    from urllib.parse import quote
    group_share_url = f"https://wa.me/?text={quote(grp_text)}"
    log_audit(db, current_user.id, "ADMIN_APPROVE_DISPATCH_QP", "question_paper", str(qp.id), {"remarks": payload.remarks}, request)
    db.commit()
    db.refresh(qp)
    return {
        "id": qp.id,
        "admin_approved": True,
        "approved_at_label": _fmt_ist(qp.approved_at),
        "staff_download_pin": qp.staff_download_pin,
        "dispatches": dispatches,
        "group_message_text": grp_text,
        "whatsapp_group_share_url": group_share_url,
        "message": f"Question paper AKQP-{qp.id} approved! Secure Staff Download PIN: {qp.staff_download_pin}",
    }


@router.post("/question-papers/{paper_id}/send-group")
def admin_send_question_paper_to_group(
    paper_id: int,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from urllib.parse import quote

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    now_utc = datetime.utcnow()
    if not qp.staff_download_pin:
        qp.staff_download_pin = "".join(secrets.choice("0123456789") for _ in range(6))
    qp.admin_approved = True
    if not qp.approved_at:
        qp.approved_at = now_utc
        qp.approved_by_user_id = current_user.id
    _arm_two_hour_expiry(qp, now_utc)
    cls_lbl = f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else ""
    sb_lbl = qp.subject.name if qp.subject else ""
    grp_text = (
        f"AK TUITION - QUESTION PAPER AUTHORIZED\n"
        f"Paper: {qp.title} (AKQP-{qp.id})\n"
        f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
        f"Secure Staff Download PIN: {qp.staff_download_pin}\n"
        f"Staff Portal: https://aktp-portal.netlify.app/staff"
    )
    gd = dispatch_group_workflow_event(
        db,
        event_type="QP_GROUP_DISPATCH",
        title=f"Question Paper Sent to Group (AKQP-{qp.id})",
        message=grp_text,
        entity_id=str(qp.id),
    )
    log_audit(db, current_user.id, "ADMIN_SEND_QP_GROUP", "question_paper", str(qp.id), None, request)
    db.commit()
    return {
        "id": qp.id,
        "staff_download_pin": qp.staff_download_pin,
        "group_message_text": grp_text,
        "whatsapp_group_share_url": f"https://wa.me/?text={quote(grp_text)}",
        "group_dispatch": gd,
        "message": f"Question paper AKQP-{qp.id} (PIN {qp.staff_download_pin}) sent to Group & ready for WhatsApp Group tap-share!",
    }


@router.post("/question-papers/{paper_id}/dispatch-partner")
def admin_dispatch_qp_to_partner_college(
    paper_id: int,
    payload: AdminPartnerDispatchRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from urllib.parse import quote

    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    partner_role = db.query(Role).filter(Role.name == "partner").first()
    partner_user = (
        db.query(User)
        .filter(User.id == payload.partner_user_id, User.role_id == (partner_role.id if partner_role else -1))
        .first()
    )
    if not partner_user:
        raise HTTPException(status_code=404, detail="Partner college/tuition account not found.")

    disp = (
        db.query(PartnerPaperDispatch)
        .filter(
            PartnerPaperDispatch.question_paper_id == qp.id,
            PartnerPaperDispatch.partner_user_id == partner_user.id,
        )
        .first()
    )
    now_utc = datetime.utcnow()
    base_utc = qp.qpds_unlock_at if (qp.qpds_unlock_at and qp.qpds_unlock_at > now_utc) else now_utc
    expires_utc = base_utc + timedelta(hours=2)
    if not qp.qpds_expires_at or qp.qpds_expires_at <= now_utc:
        qp.qpds_expires_at = expires_utc
    if not disp:
        pin = "".join(secrets.choice("0123456789") for _ in range(6))
        disp = PartnerPaperDispatch(
            question_paper_id=qp.id,
            partner_user_id=partner_user.id,
            college_name=partner_user.full_name,
            secure_pin=pin,
            sent_at=now_utc,
            expires_at=expires_utc,
            sent_by_user_id=current_user.id,
            remarks=payload.remarks,
        )
        db.add(disp)
        db.flush()
    else:
        if payload.regenerate_pin or not disp.secure_pin:
            disp.secure_pin = "".join(secrets.choice("0123456789") for _ in range(6))
        disp.college_name = partner_user.full_name
        disp.sent_at = now_utc
        disp.expires_at = expires_utc
        disp.sent_by_user_id = current_user.id
        if payload.remarks:
            disp.remarks = payload.remarks

    sent_at_label = _fmt_ist(disp.sent_at)
    cls_lbl = f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else ""
    sb_lbl = qp.subject.name if qp.subject else ""
    msg = (
        f"AK TUITION - PARTNER COLLEGE QUESTION PAPER DISPATCH\n"
        f"To: {partner_user.full_name} ({partner_user.username})\n"
        f"Paper: {qp.title} (AKQP-{qp.id})\n"
        f"Class/Subject: {cls_lbl} • {sb_lbl}\n"
        f"Sent Time: {sent_at_label}\n"
        f"Secure Partner Download PIN: {disp.secure_pin}\n"
        f"Partner Portal Login: https://aktp-backend-production.up.railway.app/login/partner"
    )

    dispatches = []
    if payload.send_notifications and partner_user.phone:
        clean_p = partner_user.phone.strip()
        ts = int(now_utc.timestamp())
        send_notification(
            db,
            recipient_phone=clean_p,
            channel="WHATSAPP",
            notification_type="PARTNER_QP_PIN",
            message=msg,
            dedup_key=f"PARTNER_QP_{qp.id}_{partner_user.id}_{ts}",
            recipient_user_id=partner_user.id,
        )
        dispatches.append({"college_name": partner_user.full_name, "phone": clean_p, **build_direct_links(clean_p, msg)})

    dispatch_group_workflow_event(
        db,
        event_type="PARTNER_QP_DISPATCHED",
        title=f"QP Sent to Partner College (AKQP-{qp.id})",
        message=f"Admin sent '{qp.title}' to {partner_user.full_name} at {sent_at_label}.",
        entity_id=str(disp.id),
    )
    log_audit(
        db,
        current_user.id,
        "ADMIN_DISPATCH_QP_PARTNER",
        "partner_paper_dispatch",
        str(disp.id),
        {"paper_id": qp.id, "partner_user_id": partner_user.id, "college": partner_user.full_name},
        request,
    )
    db.commit()
    return {
        "dispatch": {
            "id": disp.id,
            "partner_user_id": partner_user.id,
            "college_name": disp.college_name,
            "secure_pin": disp.secure_pin,
            "sent_at_label": sent_at_label,
            "expires_at_label": _fmt_ist(disp.expires_at) if disp.expires_at else None,
            "downloaded_at_label": _fmt_ist(disp.downloaded_at) if disp.downloaded_at else None,
            "download_count": int(disp.download_count or 0),
        },
        "dispatches": dispatches,
        "whatsapp_share_url": f"https://wa.me/?text={quote(msg)}",
        "message": f"Question paper AKQP-{qp.id} sent to {partner_user.full_name}! Auto-disappears after 2 hrs ({_fmt_ist(disp.expires_at)}). Partner PIN: {disp.secure_pin}",
    }


@router.post("/question-papers/{paper_id}/send-all-colleges")
def admin_send_qp_to_all_affiliated_colleges(
    paper_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """One-click Admin button: send this confidential QP & Answer Scheme to ALL active Affiliated Colleges + Staff with 2-hour auto-disappear window."""
    payload = QpdsDispatchRequest(
        clear_schedule=False,
        regenerate_pins=False,
        send_to_staff=True,
        send_to_all_partners=True,
        send_to_group=True,
    )
    return admin_qpds_auto_dispatch(paper_id, payload, request, current_user, db)


@router.post("/question-papers/send-all-colleges-batch")
def admin_send_all_papers_to_all_affiliated_colleges(
    request: Request,
    only_approved: bool = False,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Broadcast ALL ready/approved question papers & answer schemes to ALL active Affiliated Colleges at once with a fresh 2-hour expiry window."""
    q = db.query(QuestionPaper)
    if only_approved:
        q = q.filter(QuestionPaper.admin_approved == True)
    papers = q.order_by(QuestionPaper.id.desc()).all()
    if not papers:
        raise HTTPException(status_code=404, detail="No question papers found to dispatch.")
    results = []
    for qp in papers:
        res = admin_qpds_auto_dispatch(
            qp.id,
            QpdsDispatchRequest(
                clear_schedule=False,
                regenerate_pins=False,
                send_to_staff=True,
                send_to_all_partners=True,
                send_to_group=True,
            ),
            request,
            current_user,
            db,
        )
        results.append({
            "paper_id": qp.id,
            "title": qp.title,
            "partner_count": len(res.get("partner_dispatches") or []),
            "expires_at_label": res.get("qpds_expires_at_label"),
        })
    return {
        "dispatched_papers": len(results),
        "results": results,
        "message": f"Sent {len(results)} question paper(s) & answer sheet(s) to ALL affiliated colleges at once! Each confidential copy auto-disappears after 2 hours.",
    }


@router.delete("/question-papers/{paper_id}")
def admin_delete_question_paper(
    paper_id: int,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    attempt_ids = [r[0] for r in db.query(StudentTestAttempt.id).filter(StudentTestAttempt.question_paper_id == qp.id).all()]
    if attempt_ids:
        db.query(StudentAnswer).filter(StudentAnswer.attempt_id.in_(attempt_ids)).delete(synchronize_session=False)
    db.query(StudentTestAttempt).filter(StudentTestAttempt.question_paper_id == qp.id).delete()
    q_ids = [r[0] for r in db.query(Question.id).filter(Question.question_paper_id == qp.id).all()]
    if q_ids:
        db.query(QuestionOption).filter(QuestionOption.question_id.in_(q_ids)).delete(synchronize_session=False)
    db.query(Question).filter(Question.question_paper_id == qp.id).delete()
    db.delete(qp)
    log_audit(db, current_user.id, "ADMIN_DELETE_QP", "question_paper", str(paper_id), None, request)
    db.commit()
    return {"message": f"Question paper AKQP-{paper_id} permanently deleted."}


@router.get("/question-papers/{paper_id}/pdf")
def admin_download_confidential_question_paper_pdf(
    paper_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    settings = get_or_create_settings(db)
    downloaded_at_str = _fmt_ist(datetime.utcnow())
    pdf_bytes = resolve_question_paper_pdf_bytes(
        qp,
        settings=settings,
        confidential_mode=True,
        submitted_at_str=_fmt_ist(qp.created_at),
        downloaded_at_str=downloaded_at_str,
    )
    log_audit(db, current_user.id, "ADMIN_DOWNLOAD_CONFIDENTIAL_QP", "question_paper", str(qp.id), {"downloaded_at": downloaded_at_str}, request)
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AK_ADMIN_CONFIDENTIAL_QP_{qp.id}.pdf"'},
    )


@router.get("/question-papers/{paper_id}/scheme-pdf")
def admin_download_answer_scheme_pdf(
    paper_id: int,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    qp = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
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


@router.get("/revaluations")
def admin_list_revaluations(db: Session = Depends(get_db)):
    return list_revaluations_serialized(db)


@router.post("/revaluations/{req_id}/upload-script")
async def admin_upload_scanned_script(
    req_id: int,
    file: UploadFile = File(...),
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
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
def admin_review_revaluation(
    req_id: int,
    payload: RevaluationReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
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


@router.get("/audit-logs")
def list_audit_logs(limit: int = 500, db: Session = Depends(get_db)):
    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": l.id,
            "user": l.user.username if l.user else "Public/System",
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": l.entity_id,
            "details": l.details,
            "ip_address": l.ip_address,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


# ---------------- STUDENT CERTIFICATES (ADMIN REVIEW, APPROVE & PUBLISH) ----------------

@router.get("/certificates")
def admin_list_certificates(db: Session = Depends(get_db)):
    rows = db.query(StudentCertificate).order_by(StudentCertificate.created_at.desc()).all()
    return [serialize_certificate(c) for c in rows]


@router.get("/certificates/{cert_id}/pdf")
def admin_download_certificate_pdf(cert_id: int, db: Session = Depends(get_db)):
    cert = db.query(StudentCertificate).filter(StudentCertificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    pdf_bytes = build_certificate_pdf_bytes(db, cert)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AK_Certificate_{cert.certificate_code}.pdf"'},
    )


@router.post("/certificates/{cert_id}/review")
def admin_review_certificate(
    cert_id: int,
    payload: StudentCertificateReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    cert = db.query(StudentCertificate).filter(StudentCertificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    act = (payload.action or "").strip().upper()
    if act not in {"APPROVE", "REJECT"}:
        raise HTTPException(status_code=400, detail="Action must be APPROVE or REJECT.")

    cert.reviewed_by_user_id = current_user.id
    cert.reviewer_remarks = (payload.reviewer_remarks or "").strip() or None

    if act == "REJECT":
        cert.status = "REJECTED"
        log_audit(db, current_user.id, "REJECT_CERTIFICATE", "certificate", cert.certificate_code, None, request)
        db.commit()
        db.refresh(cert)
        return {"certificate": serialize_certificate(cert), "message": f"Certificate {cert.certificate_code} marked REJECTED."}

    cert.status = "PUBLISHED"
    cert.published_at = datetime.utcnow()
    db.flush()
    ser = serialize_certificate(cert)
    dispatches = []
    if payload.send_notifications:
        phones = []
        if cert.student_phone:
            phones.append(cert.student_phone)
        if cert.student:
            for p in (cert.student.student_phone, cert.student.parent_phone):
                if p:
                    phones.append(p)
        msg = (
            f"CONGRATULATIONS FROM AK TUITION!\n"
            f"{cert.title} ({cert.certificate_code}) has been APPROVED & PUBLISHED for {cert.student_name}.\n"
            + (f"Achievement: {cert.score_or_attendance}\n" if cert.score_or_attendance else "")
            + f"Download PDF: {ser['public_pdf_url']}\n"
            + f"Verify QR: {ser['verify_url']}"
        )
        seen = set()
        ts = int(datetime.utcnow().timestamp())
        for raw_p in phones:
            clean_p = raw_p.strip()
            tail = "".join(ch for ch in clean_p if ch.isdigit())[-10:]
            if not clean_p or not tail or tail in seen:
                continue
            seen.add(tail)
            send_notification(
                db,
                recipient_phone=clean_p,
                channel="WHATSAPP",
                notification_type="CERTIFICATE_PUBLISHED",
                message=msg,
                dedup_key=f"CERT_{cert.certificate_code}_{tail}_{ts}",
                recipient_user_id=cert.student.user_id if cert.student else None,
                student_id=cert.student_id,
            )
            dispatches.append({"phone": clean_p, **build_direct_links(clean_p, msg)})

    dispatch_group_workflow_event(
        db,
        event_type="CERTIFICATE_PUBLISHED",
        title=f"Official Certificate Published: {cert.title}",
        message=f"Awarded to {cert.student_name} ({cert.certificate_code}). Verify: {ser['verify_url']}",
        entity_id=cert.certificate_code,
    )
    log_audit(db, current_user.id, "PUBLISH_CERTIFICATE", "certificate", cert.certificate_code, None, request)
    db.commit()
    db.refresh(cert)
    return {
        "certificate": serialize_certificate(cert),
        "dispatches": dispatches,
        "message": f"Certificate {cert.certificate_code} approved & published!",
    }


@router.delete("/certificates/{cert_id}")
def admin_delete_certificate(cert_id: int, db: Session = Depends(get_db)):
    cert = db.query(StudentCertificate).filter(StudentCertificate.id == cert_id).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate not found.")
    db.delete(cert)
    db.commit()
    return {"message": f"Certificate {cert.certificate_code} deleted."}


# ---------------- UNIVERSAL RECORD DELETE BY DROPDOWN ----------------

@router.get("/records")
def admin_list_records_for_delete(record_type: str = Query(...), db: Session = Depends(get_db)):
    rtype = record_type.strip().lower()
    if rtype == "student":
        rows = db.query(Student).order_by(Student.id.desc()).all()
        return [{"id": r.id, "label": f"{r.student_code} — {r.student_name} ({r.school_class.name if r.school_class else ''})"} for r in rows]
    if rtype == "teacher":
        rows = db.query(Teacher).order_by(Teacher.id.desc()).all()
        return [{"id": r.id, "label": f"{r.teacher_code} — {r.teacher_name} ({r.phone})"} for r in rows]
    if rtype == "staff":
        role = db.query(Role).filter(Role.name == "staff").first()
        rows = db.query(User).filter(User.role_id == (role.id if role else -1)).order_by(User.id.desc()).all()
        return [{"id": r.id, "label": f"{r.username} — {r.full_name} ({r.phone or '-'})"} for r in rows]
    if rtype == "partner":
        role = db.query(Role).filter(Role.name == "partner").first()
        rows = db.query(User).filter(User.role_id == (role.id if role else -1)).order_by(User.id.desc()).all()
        return [{"id": r.id, "label": f"PRT-{r.id:03d} — {r.full_name} (@{r.username})"} for r in rows]
    if rtype == "examination":
        rows = db.query(Examination).order_by(Examination.id.desc()).all()
        return [{"id": r.id, "label": f"Exam #{r.id} — {r.name} ({r.school_class.name if r.school_class else ''}, {r.start_date})"} for r in rows]
    if rtype == "question_paper":
        rows = db.query(QuestionPaper).order_by(QuestionPaper.id.desc()).all()
        return [{"id": r.id, "label": f"AKQP-{r.id} — {r.title} ({r.subject.name if r.subject else ''})"} for r in rows]
    if rtype == "mark":
        rows = db.query(Mark).order_by(Mark.id.desc()).limit(500).all()
        return [{"id": r.id, "label": f"Mark #{r.id} — {r.student.student_name if r.student else ''} • {r.subject.name if r.subject else ''}: {float(r.marks_obtained):g}/{float(r.max_marks):g}"} for r in rows]
    if rtype == "quiz_attempt":
        rows = db.query(StudentTestAttempt).order_by(StudentTestAttempt.id.desc()).limit(500).all()
        return [{"id": r.id, "label": f"Quiz Attempt #{r.id} — {r.student.student_name if r.student else ''} ({r.question_paper.title if r.question_paper else ''}, {r.status})"} for r in rows]
    if rtype == "certificate":
        rows = db.query(StudentCertificate).order_by(StudentCertificate.id.desc()).all()
        return [{"id": r.id, "label": f"{r.certificate_code} — {r.student_name} ({r.title}, {r.status})"} for r in rows]
    if rtype == "announcement":
        rows = db.query(Announcement).order_by(Announcement.id.desc()).all()
        return [{"id": r.id, "label": f"{r.reference_number or f'CIR-{r.id}'} — {r.title} ({r.category})"} for r in rows]
    if rtype == "revaluation":
        rows = db.query(RevaluationRequest).order_by(RevaluationRequest.id.desc()).all()
        return [{"id": r.id, "label": f"#{r.id} — {r.student.student_name if r.student else ''} ({r.request_type}, {r.status})"} for r in rows]
    if rtype == "payment":
        rows = db.query(Payment).order_by(Payment.id.desc()).all()
        return [{"id": r.id, "label": f"Payment #{r.id} — {r.student.student_name if r.student else ''} Rs.{float(r.amount):g} ({r.payment_mode}, {r.payment_date})"} for r in rows]
    if rtype == "salary":
        rows = db.query(TeacherSalaryPayout).order_by(TeacherSalaryPayout.id.desc()).all()
        return [{"id": r.id, "label": f"Salary #{r.id} — {r.teacher.teacher_name if r.teacher else ''} {r.month_label} Rs.{float(r.net_amount):g} ({r.status})"} for r in rows]
    if rtype == "notification":
        rows = db.query(Notification).order_by(Notification.id.desc()).limit(500).all()
        return [{"id": r.id, "label": f"Notif #{r.id} — {r.channel} {r.recipient_phone} ({r.notification_type})"} for r in rows]
    if rtype == "chat":
        rows = db.query(PortalChatMessage).order_by(PortalChatMessage.id.desc()).limit(500).all()
        return [{"id": r.id, "label": f"Chat #{r.id} — {r.sender_name}: {(r.message or '')[:60]}"} for r in rows]
    if rtype == "attendance":
        rows = db.query(Attendance).order_by(Attendance.id.desc()).limit(500).all()
        return [{"id": r.id, "label": f"Att #{r.id} — {r.attendance_date} {r.student.student_name if r.student else ''} ({r.status})"} for r in rows]
    if rtype == "teacher_attendance":
        rows = db.query(TeacherAttendance).order_by(TeacherAttendance.id.desc()).all()
        return [{"id": r.id, "label": f"T-Att #{r.id} — {r.attendance_date} {r.teacher.teacher_name if r.teacher else ''} ({r.status})"} for r in rows]
    if rtype == "subject":
        rows = db.query(Subject).order_by(Subject.id.asc()).all()
        return [{"id": r.id, "label": f"{r.code} — {r.name}"} for r in rows]
    if rtype == "class":
        rows = db.query(SchoolClass).order_by(SchoolClass.grade_level.asc()).all()
        return [{"id": r.id, "label": f"{r.name} ({r.section})"} for r in rows]
    raise HTTPException(status_code=400, detail=f"Unsupported record_type: {record_type}")


def _delete_record_by_type_tx(db: Session, rtype: str, record_id: int) -> str:
    if rtype == "student":
        st = db.query(Student).filter(Student.id == record_id).first()
        if not st:
            raise HTTPException(status_code=404, detail="Student not found.")
        code = hard_delete_student_record(db, st)
        return f"Student {code} permanently deleted."
    if rtype == "teacher":
        t = db.query(Teacher).filter(Teacher.id == record_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Teacher not found.")
        db.query(SchoolClass).filter(SchoolClass.class_teacher_id == t.id).update({"class_teacher_id": None})
        db.query(Student).filter(Student.assigned_teacher_id == t.id).update({"assigned_teacher_id": None})
        db.query(QuestionPaper).filter(QuestionPaper.teacher_id == t.id).update({"teacher_id": None})
        db.query(TeacherAssignment).filter(TeacherAssignment.teacher_id == t.id).delete()
        db.query(TeacherAttendance).filter(TeacherAttendance.teacher_id == t.id).delete()
        db.query(TeacherSalaryPayout).filter(TeacherSalaryPayout.teacher_id == t.id).delete()
        db.query(PortalChatMessage).filter(PortalChatMessage.teacher_id == t.id).delete()
        u = t.user
        code = t.teacher_code
        db.delete(t)
        if u:
            db.query(AuditLog).filter(AuditLog.user_id == u.id).update({"user_id": None})
            db.delete(u)
        return f"Teacher {code} permanently deleted."
    if rtype == "staff":
        role = db.query(Role).filter(Role.name == "staff").first()
        u = db.query(User).filter(User.id == record_id, User.role_id == (role.id if role else -1)).first()
        if not u:
            raise HTTPException(status_code=404, detail="Staff account not found.")
        uname = u.username
        db.query(AuditLog).filter(AuditLog.user_id == u.id).update({"user_id": None})
        db.delete(u)
        return f"Staff account {uname} permanently deleted."
    if rtype == "partner":
        role = db.query(Role).filter(Role.name == "partner").first()
        u = db.query(User).filter(User.id == record_id, User.role_id == (role.id if role else -1)).first()
        if not u:
            raise HTTPException(status_code=404, detail="Partner college account not found.")
        db.query(PartnerPaperDispatch).filter(PartnerPaperDispatch.partner_user_id == u.id).delete()
        db.query(AuditLog).filter(AuditLog.user_id == u.id).update({"user_id": None})
        db.query(Notification).filter(Notification.recipient_user_id == u.id).update({"recipient_user_id": None})
        cname = u.full_name
        db.delete(u)
        return f"Partner account {cname} permanently deleted."
    if rtype == "examination":
        ex = db.query(Examination).filter(Examination.id == record_id).first()
        if not ex:
            raise HTTPException(status_code=404, detail="Examination not found.")
        db.query(RevaluationRequest).filter(RevaluationRequest.examination_id == ex.id).delete()
        db.query(ResultApproval).filter(ResultApproval.examination_id == ex.id).delete()
        db.query(Mark).filter(Mark.examination_id == ex.id).delete()
        db.query(ExaminationSubject).filter(ExaminationSubject.examination_id == ex.id).delete()
        db.query(QuestionPaper).filter(QuestionPaper.examination_id == ex.id).update({"examination_id": None})
        db.delete(ex)
        return f"Examination #{record_id} and its marks permanently deleted."
    if rtype == "question_paper":
        qp = db.query(QuestionPaper).filter(QuestionPaper.id == record_id).first()
        if not qp:
            raise HTTPException(status_code=404, detail="Question paper not found.")
        attempt_ids = [r[0] for r in db.query(StudentTestAttempt.id).filter(StudentTestAttempt.question_paper_id == qp.id).all()]
        if attempt_ids:
            db.query(StudentAnswer).filter(StudentAnswer.attempt_id.in_(attempt_ids)).delete(synchronize_session=False)
        db.query(StudentTestAttempt).filter(StudentTestAttempt.question_paper_id == qp.id).delete()
        q_ids = [r[0] for r in db.query(Question.id).filter(Question.question_paper_id == qp.id).all()]
        if q_ids:
            db.query(QuestionOption).filter(QuestionOption.question_id.in_(q_ids)).delete(synchronize_session=False)
        db.query(Question).filter(Question.question_paper_id == qp.id).delete()
        db.query(PartnerPaperDispatch).filter(PartnerPaperDispatch.question_paper_id == qp.id).delete()
        db.query(PortalChatMessage).filter(PortalChatMessage.quiz_paper_id == qp.id).update({"quiz_paper_id": None})
        db.delete(qp)
        return f"Question paper AKQP-{record_id} deleted."
    if rtype == "mark":
        mk = db.query(Mark).filter(Mark.id == record_id).first()
        if not mk:
            raise HTTPException(status_code=404, detail="Mark entry not found.")
        db.delete(mk)
        return f"Mark entry #{record_id} deleted."
    if rtype == "quiz_attempt":
        at = db.query(StudentTestAttempt).filter(StudentTestAttempt.id == record_id).first()
        if not at:
            raise HTTPException(status_code=404, detail="Quiz attempt not found.")
        db.query(StudentAnswer).filter(StudentAnswer.attempt_id == at.id).delete()
        db.delete(at)
        return f"Quiz attempt #{record_id} deleted."
    if rtype == "certificate":
        cert = db.query(StudentCertificate).filter(StudentCertificate.id == record_id).first()
        if not cert:
            raise HTTPException(status_code=404, detail="Certificate not found.")
        code = cert.certificate_code
        db.delete(cert)
        return f"Certificate {code} permanently deleted."
    if rtype == "announcement":
        ann = db.query(Announcement).filter(Announcement.id == record_id).first()
        if not ann:
            raise HTTPException(status_code=404, detail="Circular / Notice not found.")
        db.delete(ann)
        return f"Circular / Notice #{record_id} permanently deleted."
    if rtype == "revaluation":
        rv = db.query(RevaluationRequest).filter(RevaluationRequest.id == record_id).first()
        if not rv:
            raise HTTPException(status_code=404, detail="Revaluation request not found.")
        db.delete(rv)
        return f"Revaluation / Scanned Copy request #{record_id} deleted."
    if rtype == "payment":
        pay = db.query(Payment).filter(Payment.id == record_id).first()
        if not pay:
            raise HTTPException(status_code=404, detail="Payment not found.")
        fee = pay.fee
        if fee and pay.status == "VERIFIED":
            fee.paid_amount = max(0.0, float(fee.paid_amount) - float(pay.amount))
            fee.pending_amount = max(0.0, float(fee.total_fees) - float(fee.paid_amount))
        db.query(FeeReceipt).filter(FeeReceipt.payment_id == pay.id).delete()
        db.delete(pay)
        return f"Payment #{record_id} deleted and fee balance updated."
    if rtype == "salary":
        sal = db.query(TeacherSalaryPayout).filter(TeacherSalaryPayout.id == record_id).first()
        if not sal:
            raise HTTPException(status_code=404, detail="Salary payout not found.")
        db.delete(sal)
        return f"Salary payout #{record_id} deleted."
    if rtype == "notification":
        n = db.query(Notification).filter(Notification.id == record_id).first()
        if not n:
            raise HTTPException(status_code=404, detail="Notification not found.")
        db.delete(n)
        return f"Notification log #{record_id} deleted."
    if rtype == "chat":
        cm = db.query(PortalChatMessage).filter(PortalChatMessage.id == record_id).first()
        if not cm:
            raise HTTPException(status_code=404, detail="Chat message not found.")
        db.delete(cm)
        return f"Chat message #{record_id} deleted."
    if rtype == "attendance":
        a = db.query(Attendance).filter(Attendance.id == record_id).first()
        if not a:
            raise HTTPException(status_code=404, detail="Attendance record not found.")
        db.delete(a)
        return f"Attendance record #{record_id} deleted."
    if rtype == "teacher_attendance":
        ta = db.query(TeacherAttendance).filter(TeacherAttendance.id == record_id).first()
        if not ta:
            raise HTTPException(status_code=404, detail="Teacher attendance record not found.")
        db.delete(ta)
        return f"Teacher attendance record #{record_id} deleted."
    if rtype == "subject":
        sb = db.query(Subject).filter(Subject.id == record_id).first()
        if not sb:
            raise HTTPException(status_code=404, detail="Subject not found.")
        db.query(ClassSubject).filter(ClassSubject.subject_id == sb.id).delete()
        db.query(TeacherAssignment).filter(TeacherAssignment.subject_id == sb.id).delete()
        db.query(Mark).filter(Mark.subject_id == sb.id).delete()
        db.query(ExaminationSubject).filter(ExaminationSubject.subject_id == sb.id).delete()
        db.delete(sb)
        return f"Subject #{record_id} permanently deleted."
    if rtype == "class":
        cls_obj = db.query(SchoolClass).filter(SchoolClass.id == record_id).first()
        if not cls_obj:
            raise HTTPException(status_code=404, detail="Class not found.")
        if db.query(Student).filter(Student.class_id == cls_obj.id).count() > 0:
            raise HTTPException(status_code=400, detail="Move or delete students in this class before deleting the class.")
        db.query(ClassSubject).filter(ClassSubject.class_id == cls_obj.id).delete()
        db.query(TeacherAssignment).filter(TeacherAssignment.class_id == cls_obj.id).delete()
        db.delete(cls_obj)
        return f"Class #{record_id} permanently deleted."
    raise HTTPException(status_code=400, detail=f"Unsupported record_type: {rtype}")


@router.post("/records/bulk-delete")
def admin_bulk_delete_records(
    payload: BulkRecordDeleteRequest,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Delete multiple selected records OR all records in any category (including Students)."""
    rtype = payload.record_type.strip().lower()
    if payload.delete_all:
        target_ids = [item["id"] for item in admin_list_records_for_delete(record_type=rtype, db=db)]
    else:
        target_ids = list(dict.fromkeys(int(x) for x in (payload.ids or [])))
    if not target_ids:
        raise HTTPException(status_code=400, detail="No records selected to delete.")

    deleted_count = 0
    errors = []
    for rid in target_ids:
        try:
            _delete_record_by_type_tx(db, rtype, rid)
            deleted_count += 1
        except HTTPException as exc:
            if not payload.delete_all and len(target_ids) == 1:
                raise exc
            errors.append(f"#{rid}: {exc.detail}")
    log_audit(
        db,
        current_user.id,
        "ADMIN_BULK_DELETE_RECORDS",
        rtype,
        f"count={deleted_count}",
        {"delete_all": payload.delete_all, "requested": len(target_ids), "errors": errors[:5]},
        request,
    )
    db.commit()
    return {
        "deleted_count": deleted_count,
        "requested_count": len(target_ids),
        "errors": errors,
        "message": f"Deleted {deleted_count} {rtype.replace('_', ' ')} record(s) permanently." + (f" ({len(errors)} skipped)" if errors else ""),
    }


@router.delete("/records/{record_type}/{record_id}")
def admin_delete_record_by_type(
    record_type: str,
    record_id: int,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    rtype = record_type.strip().lower()
    msg = _delete_record_by_type_tx(db, rtype, record_id)
    log_audit(db, current_user.id, "ADMIN_DELETE_RECORD", rtype, str(record_id), {"message": msg}, request)
    db.commit()
    return {"message": msg}


@router.post("/records/wipe-all")
def admin_wipe_all_portal_data(
    payload: PortalWipeRequest,
    request: Request = None,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """
    1-Click Master Reset: permanently delete all stored tuition dataset records
    (students, parents, marks, attendance, latest news/circulars, exams, fees, quizzes,
    question papers, teachers, staff, partner colleges, chat, notifications) while
    preserving Admin login accounts, roles, and Institution Settings.
    """
    if (payload.confirm_phrase or "").strip().upper() != "DELETE EVERYTHING":
        raise HTTPException(
            status_code=400,
            detail="Confirmation phrase mismatch. Confirm with 'DELETE EVERYTHING' to wipe all portal data.",
        )

    admin_role = db.query(Role).filter(Role.name == "admin").first()
    admin_user_ids = (
        [r[0] for r in db.query(User.id).filter(User.role_id == admin_role.id).all()]
        if admin_role
        else []
    )
    if current_user.id not in admin_user_ids:
        admin_user_ids.append(current_user.id)

    # Strict leaf-to-root topological deletion order for SQLite & PostgreSQL FK safety
    delete_sequence = [
        ("partner_dispatches", PartnerPaperDispatch),
        ("chat_messages", PortalChatMessage),
        ("certificates", StudentCertificate),
        ("revaluations", RevaluationRequest),
        ("result_approvals", ResultApproval),
        ("marks", Mark),
        ("student_answers", StudentAnswer),
        ("quiz_attempts", StudentTestAttempt),
        ("question_options", QuestionOption),
        ("questions", Question),
        ("question_papers", QuestionPaper),
        ("examination_subjects", ExaminationSubject),
        ("examinations", Examination),
        ("fee_receipts", FeeReceipt),
        ("payments", Payment),
        ("fees", Fee),
        ("student_attendance", Attendance),
        ("student_enrollments", StudentEnrollment),
        ("notifications", Notification),
        ("students", Student),
        ("parents", Parent),
        ("teacher_salaries", TeacherSalaryPayout),
        ("teacher_attendance", TeacherAttendance),
        ("teacher_assignments", TeacherAssignment),
        ("teachers", Teacher),
        ("announcements", Announcement),
        ("contact_inquiries", ContactInquiry),
        ("otp_codes", OtpCode),
        ("password_reset_tokens", PasswordResetToken),
        ("audit_logs", AuditLog),
    ]
    if not payload.keep_classes_subjects:
        delete_sequence.extend(
            [
                ("class_subjects", ClassSubject),
                ("subjects", Subject),
                ("classes", SchoolClass),
            ]
        )

    details = {}
    total_deleted = 0
    for key, model_cls in delete_sequence:
        cnt = db.query(model_cls).delete(synchronize_session=False)
        details[key] = int(cnt or 0)
        total_deleted += int(cnt or 0)

    non_admin_cnt = (
        db.query(User)
        .filter(User.id.notin_(admin_user_ids))
        .delete(synchronize_session=False)
    )
    details["non_admin_users"] = int(non_admin_cnt or 0)
    total_deleted += int(non_admin_cnt or 0)

    # Ensure active AcademicYear exists so Admin can enroll fresh batches immediately
    _get_current_year(db)
    get_or_create_settings(db)

    log_audit(
        db,
        current_user.id,
        "ADMIN_WIPE_ALL_PORTAL_DATA",
        "portal",
        "all",
        {"total_deleted": total_deleted, "keep_classes_subjects": payload.keep_classes_subjects},
        request,
    )
    db.commit()
    return {
        "total_deleted": total_deleted,
        "details": details,
        "message": (
            f"All portal tuition data deleted permanently ({total_deleted} total records wiped: "
            f"{details.get('students', 0)} students, {details.get('marks', 0)} marks, "
            f"{details.get('student_attendance', 0)} attendance logs, {details.get('announcements', 0)} news/circulars, "
            f"{details.get('teachers', 0)} teachers). Admin login & settings preserved."
        ),
    }


# ---------------- ADMIN <-> TEACHER SUPPORT CHAT ----------------

def _fmt_chat_ist(dt: Optional[datetime]) -> str:
    if not dt:
        return ""
    ist = dt.replace(tzinfo=timezone.utc).astimezone(timezone(timedelta(hours=5, minutes=30)))
    return ist.strftime("%d %b, %I:%M %p")


@router.get("/chats")
def admin_list_teacher_chats(
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    teachers = db.query(Teacher).filter(Teacher.is_active == True).order_by(Teacher.teacher_name.asc()).all()
    threads = []
    for t in teachers:
        msgs = (
            db.query(PortalChatMessage)
            .filter(PortalChatMessage.teacher_id == t.id)
            .order_by(PortalChatMessage.created_at.desc(), PortalChatMessage.id.desc())
            .all()
        )
        unread = sum(1 for m in msgs if m.sender_role == "teacher" and not m.is_read_by_admin)
        last = msgs[0] if msgs else None
        threads.append({
            "teacher_id": t.id,
            "teacher_code": t.teacher_code,
            "teacher_name": t.teacher_name,
            "specialization": t.specialization or "Faculty",
            "phone": t.phone or "",
            "unread_count": unread,
            "total_messages": len(msgs),
            "last_message": last.message if last else None,
            "last_sender_role": last.sender_role if last else None,
            "last_time": last.created_at.isoformat() if last else None,
            "last_time_label": _fmt_chat_ist(last.created_at) if last else "",
        })
    threads.sort(key=lambda x: (x["unread_count"] > 0, x["last_time"] or ""), reverse=True)
    return threads


@router.get("/chats/{teacher_id}")
def admin_get_teacher_chat(
    teacher_id: int,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _serialize_chat_msg

    t = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    rows = (
        db.query(PortalChatMessage)
        .filter(PortalChatMessage.teacher_id == t.id)
        .order_by(PortalChatMessage.created_at.asc(), PortalChatMessage.id.asc())
        .all()
    )
    unread = [m for m in rows if m.sender_role == "teacher" and not m.is_read_by_admin]
    for m in unread:
        m.is_read_by_admin = True
    if unread:
        db.commit()
    return {
        "teacher_id": t.id,
        "teacher_code": t.teacher_code,
        "teacher_name": t.teacher_name,
        "messages": [_serialize_chat_msg(m, viewer_role="admin") for m in rows],
    }


@router.post("/chats/{teacher_id}/reply")
def admin_reply_teacher_chat(
    teacher_id: int,
    payload: ChatMessageCreate,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _create_chat_message_impl, _serialize_chat_msg

    t = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    row = _create_chat_message_impl(
        db,
        teacher=t,
        sender_user=current_user,
        sender_role="admin",
        sender_name=current_user.full_name or "AK Tuition Admin",
        message_text=payload.message,
        quiz_paper_id=payload.quiz_paper_id,
        attachment_name=payload.attachment_name,
        attachment_mime=payload.attachment_mime,
        attachment_data=payload.attachment_data,
    )
    db.flush()
    if t.phone:
        send_notification(
            db,
            recipient_phone=t.phone,
            channel="WHATSAPP",
            notification_type="TEACHER_CHAT_REPLY",
            message=f"AK TUITION Admin Live Chat: {row.message}",
            dedup_key=f"chat-reply-{row.id}",
            recipient_user_id=t.user_id,
        )
    db.commit()
    db.refresh(row)
    return _serialize_chat_msg(row, viewer_role="admin")


@router.post("/chats/{teacher_id}/upload")
async def admin_upload_chat_file(
    teacher_id: int,
    file: UploadFile = File(...),
    message: str = Form(""),
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _create_chat_message_impl, _serialize_chat_msg

    t = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found.")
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
        sender_role="admin",
        sender_name=current_user.full_name or "AK Tuition Admin",
        message_text=message,
        attachment_name=file.filename or "file",
        attachment_mime=mime,
        attachment_data=data_url,
    )
    db.commit()
    db.refresh(row)
    return _serialize_chat_msg(row, viewer_role="admin")


@router.get("/chats/attachments/{msg_id}")
def admin_download_chat_attachment(
    msg_id: int,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _decode_chat_attachment

    row = db.query(PortalChatMessage).filter(PortalChatMessage.id == msg_id).first()
    if not row or not getattr(row, "attachment_data", None):
        raise HTTPException(status_code=404, detail="Chat attachment not found.")
    raw, mime = _decode_chat_attachment(row.attachment_data, row.attachment_mime or "application/octet-stream")
    fname = (row.attachment_name or f"chat_file_{row.id}").replace('"', "")
    disp = "inline" if mime == "application/pdf" or mime.startswith("image/") else "attachment"
    return Response(content=raw, media_type=mime, headers={"Content-Disposition": f'{disp}; filename="{fname}"'})


# ---------------- ADMIN-ONLY AI CREDENTIALS LOOKUP & SHARE ----------------

@router.post("/ai-credentials")
def admin_ai_credentials_lookup(
    payload: dict,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Admin-only AI helper: look up Student, Teacher, Staff, Parent, and Partner College login accounts to share directly with that person."""
    from urllib.parse import quote

    q_raw = str(payload.get("query") or "").strip()
    ql = q_raw.lower()
    want_all = (not ql) or any(w in ql for w in ("all", "every", "list", "show", "credential", "login"))
    role_filter = None
    if "student" in ql:
        role_filter = "student"
    elif "teacher" in ql or "faculty" in ql:
        role_filter = "teacher"
    elif "staff" in ql:
        role_filter = "staff"
    elif "partner" in ql or "college" in ql or "tuition" in ql:
        role_filter = "partner"
    elif "parent" in ql:
        role_filter = "parent"

    base_url = "https://aktp-backend-production.up.railway.app"
    accounts = []

    def _matches(text_blob: str, role_name: str) -> bool:
        if role_filter and role_filter != role_name:
            return False
        if want_all and not any(tok for tok in ql.split() if len(tok) >= 3 and tok not in {"all", "show", "give", "list", "credential", "credentials", "login", "student", "students", "teacher", "teachers", "staff", "partner", "college", "colleges", "details", "portal", "user", "users", "id", "ids", "for"}):
            return True
        tokens = [tok for tok in ql.split() if len(tok) >= 2 and tok not in {"all", "show", "give", "list", "credential", "credentials", "login", "student", "students", "teacher", "teachers", "staff", "partner", "college", "colleges", "details", "portal", "user", "users", "id", "ids", "for"}]
        if not tokens:
            return True
        tl = text_blob.lower()
        return any(tok in tl for tok in tokens)

    # Students
    for st in db.query(Student).filter(Student.is_active == True).order_by(Student.student_code.asc()).all():
        u = st.user
        if not u:
            continue
        blob = f"{st.student_code} {st.student_name} {u.username} {st.student_phone or ''} {st.parent_phone or ''} {st.school_class.name if st.school_class else ''}"
        if _matches(blob, "student"):
            phone = st.student_phone or st.parent_phone or ""
            l_url = f"{base_url}/login/student"
            s_txt = f"AKTP PORTAL (AK Tuition, Tarikere - 577144)\nRole: Student\nName: {st.student_name} ({st.student_code})\nLogin ID: {u.username}\nPortal Link: {l_url}"
            accounts.append({
                "user_id": u.id,
                "role": "student",
                "code": st.student_code,
                "name": st.student_name,
                "subtitle": f"{st.school_class.name if st.school_class else ''} ({st.section})",
                "username": u.username,
                "phone": phone,
                "login_url": l_url,
                "share_text": s_txt,
                "whatsapp_url": f"https://wa.me/{''.join(ch for ch in phone if ch.isdigit())[-10:]}?text={quote(s_txt)}" if len(''.join(ch for ch in phone if ch.isdigit())) >= 10 else None,
            })

    # Teachers
    for t in db.query(Teacher).filter(Teacher.is_active == True).order_by(Teacher.teacher_code.asc()).all():
        u = t.user
        if not u:
            continue
        blob = f"{t.teacher_code} {t.teacher_name} {u.username} {t.phone or ''} {t.specialization or ''}"
        if _matches(blob, "teacher"):
            phone = t.phone or u.phone or ""
            l_url = f"{base_url}/login/teacher"
            s_txt = f"AKTP PORTAL (AK Tuition, Tarikere - 577144)\nRole: Teacher\nName: {t.teacher_name} ({t.teacher_code})\nLogin ID: {u.username}\nMobile OTP Login Supported\nPortal Link: {l_url}"
            accounts.append({
                "user_id": u.id,
                "teacher_id": t.id,
                "role": "teacher",
                "code": t.teacher_code,
                "name": t.teacher_name,
                "subtitle": t.specialization or "Faculty",
                "username": u.username,
                "phone": phone,
                "login_url": l_url,
                "share_text": s_txt,
                "whatsapp_url": f"https://wa.me/{''.join(ch for ch in phone if ch.isdigit())[-10:]}?text={quote(s_txt)}" if len(''.join(ch for ch in phone if ch.isdigit())) >= 10 else None,
            })

    # Staff & Partner Colleges
    for role_name, url_path, code_fn in (
        ("staff", "/login/staff", lambda u: f"STF-{u.id:03d}"),
        ("partner", "/login/partner", lambda u: f"PRT-{u.id:03d}"),
    ):
        r_obj = db.query(Role).filter(Role.name == role_name).first()
        if not r_obj:
            continue
        for u in db.query(User).filter(User.role_id == r_obj.id, User.is_active == True).order_by(User.full_name.asc()).all():
            code = code_fn(u)
            blob = f"{code} {u.full_name} {u.username} {u.phone or ''}"
            if _matches(blob, role_name):
                phone = u.phone or ""
                l_url = f"{base_url}{url_path}"
                s_txt = f"AKTP PORTAL (AK Tuition, Tarikere - 577144)\nRole: {role_name.title()}\nName: {u.full_name} ({code})\nLogin ID: {u.username}\nPortal Link: {l_url}"
                accounts.append({
                    "user_id": u.id,
                    "role": role_name,
                    "code": code,
                    "name": u.full_name,
                    "subtitle": "Partner College / Tuition" if role_name == "partner" else "Authorized Office Staff",
                    "username": u.username,
                    "phone": phone,
                    "login_url": l_url,
                    "share_text": s_txt,
                    "whatsapp_url": f"https://wa.me/{''.join(ch for ch in phone if ch.isdigit())[-10:]}?text={quote(s_txt)}" if len(''.join(ch for ch in phone if ch.isdigit())) >= 10 else None,
                })

    summary = (
        f"Found {len(accounts)} matching portal account(s) (Admin-Only Confidential Desk). "
        "Click 'Reset & Issue Fresh Password' on any row to generate a new shareable password, then copy or send directly via WhatsApp / Live Chat."
        if accounts
        else f"No matching Student, Teacher, Staff, or Partner account found for '{q_raw}'."
    )
    return {"query": q_raw, "summary": summary, "accounts": accounts[:100]}


@router.post("/accounts/{user_id}/reset-share-credentials")
def admin_reset_and_share_credentials(
    user_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    """Admin-only: generate a fresh temporary password for any Student, Teacher, Staff, Parent, or Partner user so Admin can share it immediately."""
    from urllib.parse import quote

    u = db.query(User).filter(User.id == user_id).first()
    if not u or not u.role:
        raise HTTPException(status_code=404, detail="User account not found.")
    rname = u.role.name
    if rname == "admin":
        raise HTTPException(status_code=400, detail="Use Settings to change Administrator password.")

    prefix_map = {"student": "AK", "teacher": "TR", "staff": "ST", "partner": "PR", "parent": "PT"}
    new_pwd = generate_unique_password(prefix_map.get(rname, "AK"))
    u.password_hash = hash_password(new_pwd)
    url_map = {
        "student": "/login/student",
        "teacher": "/login/teacher",
        "staff": "/login/staff",
        "partner": "/login/partner",
        "parent": "/login/parent",
    }
    login_url = f"https://aktp-backend-production.up.railway.app{url_map.get(rname, '/login')}"
    share_text = (
        f"AKTP PORTAL LOGIN CREDENTIALS\n"
        f"Institution: AK TUITION (Tarikere - 577144)\n"
        f"Portal Role: {rname.upper()}\n"
        f"Name: {u.full_name}\n"
        f"Login ID / Username: {u.username}\n"
        f"New Password: {new_pwd}\n"
        f"Login URL: {login_url}"
    )
    log_audit(db, current_user.id, "ADMIN_RESET_SHARE_CREDENTIALS", "user", str(u.id), {"role": rname, "username": u.username}, request)
    db.commit()
    digits = "".join(ch for ch in (u.phone or "") if ch.isdigit())[-10:]
    return {
        "user_id": u.id,
        "role": rname,
        "name": u.full_name,
        "username": u.username,
        "password": new_pwd,
        "login_url": login_url,
        "share_text": share_text,
        "whatsapp_url": f"https://wa.me/{digits}?text={quote(share_text)}" if len(digits) >= 10 else None,
        "message": f"Fresh credentials generated for {u.full_name} ({u.username})!",
    }


def _build_credentials_pdf_bytes(db: Session, payload: CredentialsPdfRequest) -> tuple[bytes, str, str, int]:
    """
    Generate a single printable AK Tuition branded PDF of portal login credentials
    filtered by scope, class, or Teacher assignment.
    """
    settings = get_or_create_settings(db)
    scope = (payload.scope or "students_parents").strip().lower()
    allowed_class_ids = None
    teacher_obj = None
    if payload.teacher_id:
        teacher_obj = db.query(Teacher).filter(Teacher.id == payload.teacher_id).first()
    if payload.class_id:
        allowed_class_ids = {int(payload.class_id)}
    elif teacher_obj:
        assigned = [r[0] for r in db.query(TeacherAssignment.class_id).filter(TeacherAssignment.teacher_id == teacher_obj.id).all()]
        if assigned:
            allowed_class_ids = set(assigned)

    include_students = scope in {"all", "students_parents", "students_only"}
    include_parents = scope in {"all", "students_parents", "parents_only"}
    include_teachers = scope in {"all", "teachers"}
    include_staff_partners = scope in {"all", "staff_partners"}

    prefix_map = {"student": "AK", "teacher": "TR", "staff": "ST", "partner": "PR", "parent": "PT"}
    issued_pwd_by_uid = {}
    rows = []

    def _resolve_pwd(u: User, role_key: str) -> str:
        if not payload.reset_passwords:
            return "(Existing password)"
        if u.id not in issued_pwd_by_uid:
            new_p = generate_unique_password(prefix_map.get(role_key, "AK"))
            u.password_hash = hash_password(new_p)
            issued_pwd_by_uid[u.id] = new_p
        return issued_pwd_by_uid[u.id]

    seen_parent_ids = set()
    st_q = db.query(Student).filter(Student.is_active == True)
    if allowed_class_ids is not None:
        st_q = st_q.filter(Student.class_id.in_(allowed_class_ids))
    matched_students = st_q.order_by(Student.class_id.asc(), Student.student_code.asc()).all()

    if include_students:
        for st in matched_students:
            u = st.user
            if not u:
                continue
            cls_lbl = f"{st.school_class.name} ({st.section})" if st.school_class else "-"
            rows.append([
                len(rows) + 1,
                "STUDENT",
                st.student_code,
                st.student_name,
                cls_lbl,
                u.username,
                _resolve_pwd(u, "student"),
                st.student_phone or st.parent_phone or "-",
            ])

    if include_parents:
        for st in matched_students:
            p = st.parent
            if not p or not p.user or p.id in seen_parent_ids:
                continue
            seen_parent_ids.add(p.id)
            pu = p.user
            cls_lbl = f"{st.school_class.name} ({st.section})" if st.school_class else "-"
            rows.append([
                len(rows) + 1,
                "PARENT",
                f"P-{st.student_code}",
                p.parent_name,
                cls_lbl,
                pu.username,
                _resolve_pwd(pu, "parent"),
                p.phone or st.parent_phone or "-",
            ])

    if include_teachers:
        for t in db.query(Teacher).filter(Teacher.is_active == True).order_by(Teacher.teacher_code.asc()).all():
            if not t.user:
                continue
            rows.append([
                len(rows) + 1,
                "TEACHER",
                t.teacher_code,
                t.teacher_name,
                t.specialization or "Faculty",
                t.user.username,
                _resolve_pwd(t.user, "teacher"),
                t.phone or t.user.phone or "-",
            ])

    if include_staff_partners:
        for role_name, prefix in (("staff", "STF"), ("partner", "PRT")):
            r_obj = db.query(Role).filter(Role.name == role_name).first()
            if not r_obj:
                continue
            for u in db.query(User).filter(User.role_id == r_obj.id, User.is_active == True).order_by(User.full_name.asc()).all():
                rows.append([
                    len(rows) + 1,
                    role_name.upper(),
                    f"{prefix}-{u.id:03d}",
                    u.full_name,
                    "Office Staff" if role_name == "staff" else "Partner College",
                    u.username,
                    _resolve_pwd(u, role_name),
                    u.phone or "-",
                ])

    if not rows:
        raise HTTPException(status_code=404, detail="No matching accounts found for the selected credential PDF filter.")

    scope_parts = [f"Scope: {scope.replace('_', ' ').title()}"]
    if payload.class_id:
        cls_obj = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
        if cls_obj:
            scope_parts.append(f"Class: {cls_obj.name} ({cls_obj.section})")
    elif teacher_obj:
        scope_parts.append(f"For Teacher: {teacher_obj.teacher_name} ({teacher_obj.teacher_code})")
    scope_parts.append(f"Accounts: {len(rows)}")
    if payload.note:
        scope_parts.append(payload.note.strip())
    subtitle = " • ".join(scope_parts)

    pdf_bytes = generate_branded_table_pdf(
        title="OFFICIAL PORTAL LOGIN CREDENTIALS SHEET",
        subtitle=subtitle,
        headers=["#", "Role", "Code", "Full Name", "Class / Dept", "Login ID / Username", "Password", "Phone"],
        rows=rows,
        logo_path=settings.logo_path,
        tuition_name=settings.tuition_name,
        tagline=settings.tagline,
        landscape_mode=True,
        footer_note=f"Confidential Admin Document • Portal: https://aktp-portal.netlify.app | Authorized by {settings.director_name}",
    )
    fname_tag = (teacher_obj.teacher_code if teacher_obj else scope).replace(" ", "_")
    filename = f"AK_Credentials_{fname_tag}_{len(rows)}.pdf"
    return pdf_bytes, filename, subtitle, len(rows)


@router.post("/credentials/pdf")
def admin_download_batch_credentials_pdf(
    payload: CredentialsPdfRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    pdf_bytes, filename, subtitle, count = _build_credentials_pdf_bytes(db, payload)
    log_audit(db, current_user.id, "ADMIN_EXPORT_CREDENTIALS_PDF", "credentials", filename, {"count": count, "scope": payload.scope, "reset_passwords": payload.reset_passwords}, request)
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/chats/{teacher_id}/share-credentials-pdf")
def admin_share_credentials_pdf_in_teacher_chat(
    teacher_id: int,
    payload: CredentialsPdfRequest,
    request: Request,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    from app.routers.teacher import _create_chat_message_impl, _serialize_chat_msg

    t = db.query(Teacher).filter(Teacher.id == teacher_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Teacher not found.")
    eff_payload = CredentialsPdfRequest(
        scope=payload.scope or "students_parents",
        class_id=payload.class_id,
        teacher_id=payload.teacher_id or teacher_id,
        reset_passwords=payload.reset_passwords,
        note=payload.note,
    )
    pdf_bytes, filename, subtitle, count = _build_credentials_pdf_bytes(db, eff_payload)
    data_url = f"data:application/pdf;base64,{base64.b64encode(pdf_bytes).decode('ascii')}"
    msg_txt = (
        f"Portal Login Credentials PDF attached for your students/class ({count} accounts). "
        f"{subtitle}. Click Download on the PDF below."
    )
    row = _create_chat_message_impl(
        db,
        teacher=t,
        sender_user=current_user,
        sender_role="admin",
        sender_name=current_user.full_name or "AK Tuition Admin",
        message_text=msg_txt,
        attachment_name=filename,
        attachment_mime="application/pdf",
        attachment_data=data_url,
    )
    if t.phone:
        send_notification(
            db,
            recipient_phone=t.phone,
            channel="WHATSAPP",
            notification_type="TEACHER_CREDENTIALS_PDF",
            message=f"AK TUITION Admin shared Login Credentials PDF ({count} accounts) in your Teacher Live Chat: {filename}",
            dedup_key=f"chat-cred-pdf-{row.id}",
            recipient_user_id=t.user_id,
        )
    log_audit(db, current_user.id, "ADMIN_SHARE_CREDENTIALS_PDF_CHAT", "teacher", str(t.id), {"filename": filename, "count": count}, request)
    db.commit()
    db.refresh(row)
    return {
        **_serialize_chat_msg(row, viewer_role="admin"),
        "filename": filename,
        "account_count": count,
        "summary": subtitle,
    }


# ---------------- PARENT & PUBLIC ADMISSION ENQUIRIES INBOX ----------------

@router.get("/inquiries")
def admin_list_contact_inquiries(db: Session = Depends(get_db)):
    from urllib.parse import quote

    rows = db.query(ContactInquiry).order_by(ContactInquiry.created_at.desc(), ContactInquiry.id.desc()).all()
    out = []
    for r in rows:
        digits = "".join(ch for ch in (r.phone or "") if ch.isdigit())[-10:]
        reply_txt = f"Hello {r.parent_name}, thank you for contacting AK Tuition (Ref #AKENQ-{r.id}) regarding {r.student_class or 'admission'}."
        out.append({
            "id": r.id,
            "parent_name": r.parent_name,
            "student_name": r.student_name or "",
            "phone": r.phone,
            "email": r.email or "",
            "student_class": r.student_class or "",
            "message": r.message,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
            "created_at_label": _fmt_ist(r.created_at),
            "whatsapp_reply_url": f"https://wa.me/91{digits}?text={quote(reply_txt)}" if len(digits) == 10 else None,
        })
    return out


@router.patch("/inquiries/{inquiry_id}")
def admin_update_contact_inquiry_status(
    inquiry_id: int,
    payload: dict,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    row = db.query(ContactInquiry).filter(ContactInquiry.id == inquiry_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    st = str(payload.get("status") or "CONTACTED").strip().upper()
    if st not in {"NEW", "CONTACTED", "ADMITTED"}:
        raise HTTPException(status_code=400, detail="Status must be NEW, CONTACTED, or ADMITTED.")
    row.status = st
    db.commit()
    return {"id": row.id, "status": row.status, "message": f"Enquiry #AKENQ-{row.id} marked {row.status}."}


@router.delete("/inquiries/{inquiry_id}")
def admin_delete_contact_inquiry(
    inquiry_id: int,
    current_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    row = db.query(ContactInquiry).filter(ContactInquiry.id == inquiry_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    db.delete(row)
    db.commit()
    return {"message": f"Enquiry #AKENQ-{inquiry_id} deleted."}
