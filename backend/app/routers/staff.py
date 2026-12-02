from datetime import date, datetime, timezone, timedelta
from typing import Optional

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AcademicYear,
    Examination,
    ExaminationSubject,
    Fee,
    FeeReceipt,
    Mark,
    Payment,
    QuestionPaper,
    ResultApproval,
    SchoolClass,
    Student,
    Subject,
    Teacher,
    User,
)
from app.schemas import (
    RevaluationReviewRequest,
    StaffSendMarksNotificationRequest,
    TeacherAllSubjectsMarksEntry,
    TeacherFeeCollectRequest,
)
from app.security import create_signed_payload, log_audit, require_roles
from app.services.helpers import (
    build_overall_marksheet_payload,
    compute_class_rank,
    compute_grade,
    get_or_create_settings,
    list_revaluations_serialized,
    process_revaluation_review,
    save_revaluation_scanned_script,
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
    generate_overall_result_sheet_pdf,
    generate_question_paper_pdf,
    result_division,
)

IST = timezone(timedelta(hours=5, minutes=30))

router = APIRouter(
    prefix="/api/staff",
    tags=["Staff"],
    dependencies=[Depends(require_roles(["staff"]))],
)


def _fmt_ist(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    aware = dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt
    return aware.astimezone(IST).strftime("%d %b %Y %I:%M %p IST")


def _dispatch_to_student_and_parent(
    db: Session,
    *,
    settings,
    student: Student,
    notification_type: str,
    message: str,
    dedup_prefix: str,
) -> list[dict]:
    gw_mode = gateway_status_summary(settings)
    seen = set()
    targets = []
    if student.student_phone:
        targets.append(("student", student.student_phone, student.user_id, None))
    if student.parent_phone:
        targets.append(("parent", student.parent_phone, student.parent.user_id if student.parent else None, student.parent_id))

    dispatches = []
    for target_role, raw_phone, uid, pid in targets:
        clean_p = (raw_phone or "").strip()
        tail = "".join(c for c in clean_p if c.isdigit())[-10:]
        if not clean_p or not tail or tail in seen:
            continue
        seen.add(tail)
        n_wa = send_notification(
            db,
            recipient_phone=clean_p,
            channel="WHATSAPP",
            notification_type=notification_type,
            message=message,
            dedup_key=f"{dedup_prefix}_WA_{tail}",
            recipient_user_id=uid,
            student_id=student.id,
            parent_id=pid,
        )
        n_sms = send_notification(
            db,
            recipient_phone=clean_p,
            channel="SMS",
            notification_type=notification_type,
            message=message,
            dedup_key=f"{dedup_prefix}_SMS_{tail}",
            recipient_user_id=uid,
            student_id=student.id,
            parent_id=pid,
        )
        dispatches.append({
            "target": target_role,
            "phone": clean_p,
            "whatsapp_status": n_wa.status,
            "sms_status": n_sms.status,
            "sms_live": gw_mode["sms_live"],
            **build_direct_links(clean_p, message),
        })
    return dispatches


@router.get("/dashboard")
def staff_dashboard(
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    return {
        "staff_name": current_user.full_name,
        "username": current_user.username,
        "students_count": db.query(Student).filter(Student.is_active == True).count(),
        "classes_count": db.query(SchoolClass).count(),
        "examinations_count": db.query(Examination).count(),
        "published_exams_count": db.query(Examination).filter(Examination.status == "RESULTS_PUBLISHED").count(),
        "question_papers_count": db.query(QuestionPaper).count(),
        "verified_receipts_count": db.query(Payment).filter(Payment.status == "VERIFIED").count(),
    }


@router.get("/classes")
def staff_classes_and_subjects(db: Session = Depends(get_db)):
    classes = db.query(SchoolClass).order_by(SchoolClass.grade_level.asc(), SchoolClass.section.asc()).all()
    subjects = db.query(Subject).filter(Subject.is_active == True).order_by(Subject.name.asc()).all()
    counts = dict(
        db.query(Student.class_id, func.count(Student.id))
        .filter(Student.is_active == True)
        .group_by(Student.class_id)
        .all()
    )
    return {
        "classes": [
            {"id": c.id, "name": c.name, "section": c.section, "student_count": int(counts.get(c.id, 0))}
            for c in classes
        ],
        "subjects": [{"id": s.id, "name": s.name, "code": s.code} for s in subjects],
    }


@router.get("/students")
def staff_list_students(
    class_id: Optional[int] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Student).filter(Student.is_active == True)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if q and q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            (Student.student_name.ilike(pat))
            | (Student.student_code.ilike(pat))
            | (Student.student_phone.ilike(pat))
            | (Student.parent_phone.ilike(pat))
        )
    rows = query.order_by(Student.student_code.asc()).all()
    return [
        {
            "id": s.id,
            "student_code": s.student_code,
            "student_name": s.student_name,
            "class_id": s.class_id,
            "class_name": f"{s.school_class.name} ({s.section})" if s.school_class else "",
            "section": s.section,
            "student_phone": s.student_phone,
            "parent_name": s.parent_name,
            "parent_phone": s.parent_phone,
        }
        for s in rows
    ]


@router.get("/examinations")
def staff_list_examinations(class_id: Optional[int] = None, db: Session = Depends(get_db)):
    q = db.query(Examination)
    if class_id:
        q = q.filter(Examination.class_id == class_id)
    exams = q.order_by(Examination.id.desc()).all()
    return [
        {
            "id": ex.id,
            "name": ex.name,
            "class_id": ex.class_id,
            "class_name": f"{ex.school_class.name} ({ex.school_class.section})" if ex.school_class else "",
            "exam_type": ex.exam_type,
            "status": ex.status,
            "start_date": ex.start_date.isoformat() if ex.start_date else None,
        }
        for ex in exams
    ]


@router.get("/marks/matrix")
def staff_marks_matrix(
    class_id: int,
    examination_id: Optional[int] = None,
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
        for m in db.query(Mark).filter(Mark.examination_id == examination_id).all():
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


@router.post("/marks/bulk-all-subjects")
def staff_bulk_save_marks(
    payload: TeacherAllSubjectsMarksEntry,
    request: Request,
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    if not payload.subjects:
        raise HTTPException(status_code=400, detail="Select at least one subject column.")
    if not payload.entries:
        raise HTTPException(status_code=400, detail="No student marks rows submitted.")

    cls = db.query(SchoolClass).filter(SchoolClass.id == payload.class_id).first()
    if not cls:
        raise HTTPException(status_code=404, detail="Class not found.")

    ay = db.query(AcademicYear).filter(AcademicYear.is_current == True).first() or db.query(AcademicYear).first()
    if payload.examination_id:
        ex = db.query(Examination).filter(Examination.id == payload.examination_id).first()
        if not ex:
            raise HTTPException(status_code=404, detail="Examination not found.")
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
            raise HTTPException(status_code=400, detail=f"{subj_map[col.subject_id].name} is already PUBLISHED by Admin.")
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
                raise HTTPException(status_code=400, detail=f"Score ({score_val}) for {subj_map[sid].name} must be between 0 and {max_m}.")
            pct = (score_val / max_m) * 100 if max_m else 0.0
            grade, auto_rem = compute_grade(pct, settings.grading_rules)
            existing = db.query(Mark).filter(Mark.examination_subject_id == es.id, Mark.student_id == row.student_id).first()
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

    if payload.submit_for_approval:
        for es_id in touched_es_ids:
            ap = db.query(ResultApproval).filter(ResultApproval.examination_subject_id == es_id).order_by(ResultApproval.id.desc()).first()
            if ap:
                ap.status = "PENDING"
                ap.submitted_by_user_id = current_user.id
                ap.submitted_date = datetime.utcnow()
                ap.rejection_reason = None
                ap.notes = payload.notes or f"Submitted by Staff ({current_user.full_name})"
            else:
                db.add(ResultApproval(
                    examination_subject_id=es_id,
                    submitted_by_user_id=current_user.id,
                    status="PENDING",
                    notes=payload.notes or f"Submitted by Staff ({current_user.full_name})",
                ))

    dispatch_group_workflow_event(
        db,
        event_type="STAFF_MARKS_SUBMITTED",
        title="Staff Marks Sheet Updated",
        message=f"Staff {current_user.full_name} saved {marks_saved} subject marks for {ex.name} ({cls.name}).",
        entity_id=str(ex.id),
    )
    log_audit(db, current_user.id, "STAFF_SAVE_ALL_SUBJECTS_MARKS", "examination", str(ex.id), {"marks_saved": marks_saved}, request)
    db.commit()
    return {
        "examination_id": ex.id,
        "examination_name": ex.name,
        "marks_saved": marks_saved,
        "status": target_status,
        "message": f"Saved {marks_saved} subject marks across {ex.name} and queued for Admin approval." if payload.submit_for_approval else f"Saved {marks_saved} marks as draft.",
    }


@router.get("/results-summary")
def staff_results_summary(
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
    qs = []
    if examination_id:
        qs.append(f"examination_id={examination_id}")
    if class_id:
        qs.append(f"class_id={class_id}")
    qs.append(f"include_pending={'true' if include_pending else 'false'}")
    payload["overall_pdf_link"] = f"/api/public/overall-marksheet/pdf?{'&'.join(qs)}"
    return payload


@router.get("/results-pdf")
def staff_download_results_sheet_pdf(
    examination_id: Optional[int] = None,
    class_id: Optional[int] = None,
    include_pending: bool = True,
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    settings = get_or_create_settings(db)
    summary = staff_results_summary(examination_id=examination_id, class_id=class_id, include_pending=include_pending, db=db)
    pdf_bytes = generate_overall_result_sheet_pdf(
        title="OVERALL STUDENT EXAMINATION RESULT BANNER",
        subtitle=f"Prepared by {current_user.full_name} ({current_user.username}) • Generated {_fmt_ist(datetime.utcnow())}",
        entries=summary["rows"],
        subject_columns=summary["subject_columns"],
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
        headers={"Content-Disposition": 'attachment; filename="AK_Staff_Result_Sheet.pdf"'},
    )


@router.post("/notifications/send-marks")
def staff_send_student_marks_notification(
    payload: StaffSendMarksNotificationRequest,
    request: Request,
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    st = db.query(Student).filter(Student.id == payload.student_id, Student.is_active == True).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")

    ex_q = db.query(Mark).filter(Mark.student_id == st.id)
    if payload.examination_id:
        ex_q = ex_q.filter(Mark.examination_id == payload.examination_id)
    marks = ex_q.order_by(Mark.examination_id.desc(), Mark.id.asc()).all()
    if not marks:
        raise HTTPException(status_code=400, detail="No marks entered for this student yet.")

    target_exam_id = payload.examination_id or marks[0].examination_id
    exam_marks = [m for m in marks if m.examination_id == target_exam_id]
    ex = exam_marks[0].examination
    settings = get_or_create_settings(db)

    tot_obt = sum(float(m.marks_obtained) for m in exam_marks)
    tot_max = sum(float(m.max_marks) for m in exam_marks)
    pct = round((tot_obt / tot_max) * 100, 2) if tot_max else 0.0
    grade, _ = compute_grade(pct, settings.grading_rules)
    subj_line = ", ".join(
        f"{m.subject.code if m.subject else 'SUB'}:{float(m.marks_obtained):g}/{float(m.max_marks):g}"
        for m in exam_marks
    )

    pdf_tok = create_signed_payload({"sid": st.id, "eid": target_exam_id}, expire_minutes=60 * 24 * 30)
    pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/marksheet/pdf?token={pdf_tok}"
    msg = (
        f"AK TUITION - MARKS STATEMENT ({ex.name if ex else 'Exam'})\n"
        f"Student: {st.student_name} ({st.student_code})\n"
        f"Scores: {subj_line}\n"
        f"Total: {tot_obt:g}/{tot_max:g} ({pct}%, Grade {grade})\n"
        f"Marks Card PDF: {pdf_url}\n"
        f"- AK Tuition Office ({current_user.full_name})"
    )

    dispatches = _dispatch_to_student_and_parent(
        db,
        settings=settings,
        student=st,
        notification_type="MARKS_SHEET",
        message=msg,
        dedup_prefix=f"STAFF_MARKS_{target_exam_id}_{st.id}_{int(datetime.utcnow().timestamp())}",
    )
    if not dispatches:
        raise HTTPException(status_code=400, detail="Neither student phone nor parent phone is registered.")

    log_audit(db, current_user.id, "STAFF_SEND_MARKS_NOTIFICATION", "student", st.student_code, {"exam_id": target_exam_id}, request)
    db.commit()
    return {
        "message": f"Marks details and PDF link dispatched to {len(dispatches)} registered number(s).",
        "marksheet_pdf_url": pdf_url,
        "dispatches": dispatches,
    }


@router.get("/question-papers")
def staff_list_question_papers(db: Session = Depends(get_db)):
    # Strictly only Admin-approved papers sent through the secure dispatch channel & still inside 2-hour window
    papers = (
        db.query(QuestionPaper)
        .filter(QuestionPaper.admin_approved == True)
        .order_by(QuestionPaper.approved_at.desc(), QuestionPaper.created_at.desc())
        .all()
    )
    teacher_map = {t.id: t.teacher_name for t in db.query(Teacher).all()}
    now_utc = datetime.utcnow()
    active_papers = [
        qp
        for qp in papers
        if not (getattr(qp, "qpds_expires_at", None) and now_utc >= qp.qpds_expires_at)
    ]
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
            "watermark_text": qp.watermark_text,
            "question_count": len(qp.questions),
            "submitted_at": qp.created_at.isoformat(),
            "submitted_at_label": _fmt_ist(qp.created_at),
            "admin_approved": True,
            "approved_at_label": _fmt_ist(qp.approved_at) if qp.approved_at else None,
            "qpds_unlock_at": qp.qpds_unlock_at.isoformat() if qp.qpds_unlock_at else None,
            "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at) if qp.qpds_unlock_at else None,
            "qpds_is_sealed": bool(qp.qpds_unlock_at and now_utc < qp.qpds_unlock_at),
            "qpds_expires_at": qp.qpds_expires_at.isoformat() if getattr(qp, "qpds_expires_at", None) else None,
            "qpds_expires_at_label": _fmt_ist(qp.qpds_expires_at) if getattr(qp, "qpds_expires_at", None) else None,
            "expires_remaining_minutes": max(0, int((qp.qpds_expires_at - now_utc).total_seconds() // 60)) if getattr(qp, "qpds_expires_at", None) else None,
            "pin_required": True,
            "staff_downloaded_at_label": _fmt_ist(qp.staff_downloaded_at) if qp.staff_downloaded_at else None,
            "staff_downloaded_by": qp.staff_downloaded_by,
            "staff_download_count": int(qp.staff_download_count or 0),
        }
        for qp in active_papers
    ]


@router.get("/question-papers/pin-inbox")
def staff_question_paper_pin_inbox(
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    """Secure authorized-staff inbox showing active Admin-approved question paper PINs."""
    papers = (
        db.query(QuestionPaper)
        .filter(QuestionPaper.admin_approved == True, QuestionPaper.staff_download_pin.isnot(None))
        .order_by(QuestionPaper.approved_at.desc(), QuestionPaper.id.desc())
        .all()
    )
    now_utc = datetime.utcnow()
    active_papers = [
        qp
        for qp in papers
        if not (getattr(qp, "qpds_expires_at", None) and now_utc >= qp.qpds_expires_at)
    ]
    return [
        {
            "paper_id": qp.id,
            "paper_code": f"AKQP-{qp.id}",
            "title": qp.title,
            "class_name": f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
            "subject_name": qp.subject.name if qp.subject else "",
            "staff_download_pin": qp.staff_download_pin,
            "approved_at_label": _fmt_ist(qp.approved_at) if qp.approved_at else None,
            "expires_at_label": _fmt_ist(qp.qpds_expires_at) if getattr(qp, "qpds_expires_at", None) else None,
            "staff_name": current_user.full_name,
        }
        for qp in active_papers
    ]


def _verify_staff_qp_access(qp: Optional[QuestionPaper], pin: Optional[str]) -> QuestionPaper:
    if not qp:
        raise HTTPException(status_code=404, detail="Question paper not found.")
    if not getattr(qp, "admin_approved", False):
        raise HTTPException(status_code=403, detail="This question paper has not yet been approved and dispatched by the Administrator.")
    now_utc = datetime.utcnow()
    if qp.qpds_unlock_at and now_utc < qp.qpds_unlock_at:
        raise HTTPException(
            status_code=423,
            detail=f"QPDS Vault SEALED! Automatic unlock is scheduled for {_fmt_ist(qp.qpds_unlock_at)}.",
        )
    if getattr(qp, "qpds_expires_at", None) and now_utc >= qp.qpds_expires_at:
        raise HTTPException(
            status_code=410,
            detail="This confidential question paper / answer sheet expired after its 2-hour security window and disappeared automatically.",
        )
    expected_pin = (qp.staff_download_pin or "").strip()
    supplied_pin = (pin or "").strip()
    if not expected_pin or supplied_pin != expected_pin:
        raise HTTPException(status_code=403, detail="Invalid or missing Secure PIN. Enter the PIN issued by Administrator.")
    return qp


@router.post("/question-papers/{paper_id}/preview")
def staff_preview_question_paper(
    paper_id: int,
    payload: dict = Body(...),
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    qp = _verify_staff_qp_access(
        db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first(),
        payload.get("pin"),
    )
    return {
        "id": qp.id,
        "title": qp.title,
        "class_name": f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
        "subject_name": qp.subject.name if qp.subject else "",
        "subject_code": qp.subject.code if qp.subject else f"AKQP-{qp.id}",
        "exam_name": qp.examination.name if qp.examination else qp.title,
        "duration_minutes": qp.duration_minutes,
        "total_marks": float(qp.total_marks),
        "instructions": qp.instructions or "",
        "evaluation_scheme": qp.evaluation_scheme or "",
        "submitted_at_label": _fmt_ist(qp.created_at),
        "approved_at_label": _fmt_ist(qp.approved_at) if qp.approved_at else None,
        "questions": [
            {
                "id": q.id,
                "question_type": q.question_type,
                "question_text": q.question_text,
                "marks": float(q.marks),
                "match_pairs": q.match_pairs or [],
                "diagram_spec": q.diagram_spec,
                "options": [{"option_label": o.option_label, "option_text": o.option_text} for o in q.options],
            }
            for q in qp.questions
        ],
    }


@router.get("/question-papers/{paper_id}/pdf")
def staff_download_confidential_question_paper_pdf(
    paper_id: int,
    pin: str = Query(...),
    request: Request = None,
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    qp = _verify_staff_qp_access(
        db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first(),
        pin,
    )
    settings = get_or_create_settings(db)
    now_utc = datetime.utcnow()
    downloaded_at_str = _fmt_ist(now_utc)
    exam_name = qp.examination.name if qp.examination else qp.title
    pdf_bytes = generate_question_paper_pdf(
        tuition_name=settings.tuition_name,
        logo_path=settings.logo_path,
        title=qp.title,
        class_name=f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
        subject_name=qp.subject.name if qp.subject else "",
        duration_minutes=qp.duration_minutes,
        total_marks=float(qp.total_marks),
        instructions=qp.instructions or "",
        evaluation_scheme=qp.evaluation_scheme or "",
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        signature_path=settings.director_signature_path,
        watermark_text=qp.watermark_text,
        paper_id=qp.id,
        submitted_at_str=_fmt_ist(qp.created_at),
        exam_name=exam_name,
        confidential_mode=True,
        downloaded_at_str=downloaded_at_str,
        subject_code=qp.subject.code if qp.subject else None,
        questions=[
            {
                "question_type": q.question_type,
                "question_text": q.question_text,
                "marks": float(q.marks),
                "match_pairs": q.match_pairs,
                "diagram_spec": q.diagram_spec,
                "options": [{"option_label": o.option_label, "option_text": o.option_text} for o in q.options],
            }
            for q in qp.questions
        ],
    )
    qp.staff_downloaded_at = now_utc
    qp.staff_downloaded_by = current_user.full_name
    qp.staff_download_count = int(qp.staff_download_count or 0) + 1
    log_audit(db, current_user.id, "STAFF_DOWNLOAD_CONFIDENTIAL_QP", "question_paper", str(qp.id), {"downloaded_at": downloaded_at_str, "pin_verified": True}, request)
    db.commit()
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="AK_CONFIDENTIAL_QP_{qp.id}.pdf"'},
    )


@router.get("/question-papers/{paper_id}/scheme-pdf")
def staff_download_confidential_answer_scheme_pdf(
    paper_id: int,
    pin: str = Query(...),
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    qp = _verify_staff_qp_access(
        db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first(),
        pin,
    )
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
        headers={"Content-Disposition": f'attachment; filename="AK_CONFIDENTIAL_SCHEME_{qp.id}.pdf"'},
    )


@router.get("/fees/collections")
def staff_fee_collections(db: Session = Depends(get_db)):
    students = db.query(Student).filter(Student.is_active == True).order_by(Student.student_code.asc()).all()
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
            "student_phone": st.student_phone,
            "parent_name": st.parent_name,
            "parent_phone": st.parent_phone,
            "total_fees": tot_f,
            "paid_amount": paid_f,
            "pending_amount": pend_f,
        })

    payments = db.query(Payment).order_by(Payment.created_at.desc(), Payment.id.desc()).limit(150).all()
    collections = []
    for p in payments:
        st = p.student
        rec_no = p.receipt.receipt_number if p.receipt else None
        pdf_tok = create_signed_payload({"pid": p.id}, expire_minutes=60 * 24 * 30) if p.status == "VERIFIED" else None
        pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}" if pdf_tok else None
        msg = (
            f"AK TUITION - FEE RECEIPT\n"
            f"Receipt: {rec_no or f'AKR-{p.id}'}\n"
            f"Student: {st.student_name if st else ''} ({st.student_code if st else ''})\n"
            f"Paid: Rs. {float(p.amount):,.2f} ({p.payment_mode})\n"
            f"Download PDF Receipt: {pdf_url}"
            if pdf_url
            else ""
        )
        phone_target = (st.student_phone or st.parent_phone) if st else ""
        links = build_direct_links(phone_target, msg) if pdf_url and phone_target else {"whatsapp_url": None, "sms_url": None}
        collections.append({
            "id": p.id,
            "student_id": p.student_id,
            "student_code": st.student_code if st else "",
            "student_name": st.student_name if st else "",
            "class_name": f"{st.school_class.name} ({st.section})" if st and st.school_class else "",
            "student_phone": st.student_phone if st else "",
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
def staff_collect_and_issue_fee(
    payload: TeacherFeeCollectRequest,
    request: Request,
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    st = db.query(Student).filter(Student.id == payload.student_id, Student.is_active == True).first()
    if not st:
        raise HTTPException(status_code=404, detail="Student not found.")

    valid_modes = {"CASH", "UPI", "BANK_TRANSFER", "OTHER"}
    mode = payload.payment_mode.strip().upper().replace(" ", "_")
    if mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Payment mode must be one of: {', '.join(sorted(valid_modes))}.")

    if payload.idempotency_key and db.query(Payment).filter(Payment.idempotency_key == payload.idempotency_key).first():
        raise HTTPException(status_code=409, detail="Duplicate fee entry blocked.")
    if payload.reference_number and db.query(Payment).filter(Payment.reference_number == payload.reference_number.strip()).first():
        raise HTTPException(status_code=409, detail="A fee entry with this reference number already exists.")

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

    pay = Payment(
        fee_id=fee.id,
        student_id=st.id,
        amount=payload.amount,
        payment_date=payload.payment_date or date.today(),
        payment_mode=mode,
        reference_number=payload.reference_number.strip() if payload.reference_number else None,
        idempotency_key=payload.idempotency_key,
        remarks=payload.remarks or f"Entered & issued by Staff ({current_user.full_name})",
        status="VERIFIED",
        recorded_by_user_id=current_user.id,
        verified_by_user_id=current_user.id,
        verified_at=datetime.utcnow(),
    )
    db.add(pay)
    db.flush()

    fee.paid_amount = float(fee.paid_amount) + float(pay.amount)
    fee.pending_amount = max(0.0, float(fee.total_fees) - float(fee.paid_amount))

    receipt_no = f"AKR-{datetime.now().year}-{pay.id:04d}"
    db.add(FeeReceipt(payment_id=pay.id, receipt_number=receipt_no))
    db.flush()

    settings = get_or_create_settings(db)
    pdf_tok = create_signed_payload({"pid": pay.id}, expire_minutes=60 * 24 * 30)
    pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}"
    receipt_msg = (
        f"AK TUITION - OFFICIAL FEE RECEIPT\n"
        f"Receipt: {receipt_no}\n"
        f"Student: {st.student_name} ({st.student_code})\n"
        f"Paid: Rs. {float(pay.amount):,.2f} ({pay.payment_mode})\n"
        f"Total Paid: Rs. {float(fee.paid_amount):,.2f} | Pending: Rs. {float(fee.pending_amount):,.2f}\n"
        f"Download Receipt PDF: {pdf_url}\n"
        f"- AK Tuition Office ({current_user.full_name})"
    )
    dispatches = _dispatch_to_student_and_parent(
        db,
        settings=settings,
        student=st,
        notification_type="FEE_RECEIPT",
        message=receipt_msg,
        dedup_prefix=f"STAFF_FEE_{pay.id}",
    )

    dispatch_group_workflow_event(
        db,
        event_type="STAFF_FEE_RECEIPT_ISSUED",
        title="Staff Issued Fee Receipt",
        message=f"Staff {current_user.full_name} recorded Rs. {float(pay.amount):,.2f} for {st.student_name} ({st.student_code}) • Receipt {receipt_no}.",
        entity_id=str(pay.id),
    )
    log_audit(db, current_user.id, "STAFF_COLLECT_FEE", "payment", str(pay.id), {"receipt": receipt_no, "amount": float(pay.amount)}, request)
    db.commit()
    return {
        "id": pay.id,
        "status": pay.status,
        "receipt_number": receipt_no,
        "receipt_pdf_url": pdf_url,
        "dispatches": dispatches,
        "message": f"Receipt {receipt_no} issued for Rs. {float(pay.amount):,.2f} and dispatched to student/parent number(s).",
    }


@router.post("/fees/{payment_id}/send-receipt")
def staff_send_existing_fee_receipt(
    payment_id: int,
    request: Request,
    current_user: User = Depends(require_roles(["staff"])),
    db: Session = Depends(get_db),
):
    pay = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Fee payment record not found.")
    if pay.status != "VERIFIED":
        raise HTTPException(status_code=400, detail="Receipt PDF can only be sent for VERIFIED payments.")
    st = pay.student
    fee = pay.fee
    settings = get_or_create_settings(db)
    rec_no = pay.receipt.receipt_number if pay.receipt else f"AKR-{pay.id:04d}"
    pdf_tok = create_signed_payload({"pid": pay.id}, expire_minutes=60 * 24 * 30)
    pdf_url = f"https://aktp-backend-production.up.railway.app/api/public/fee-receipt/pdf?token={pdf_tok}"
    msg = (
        f"AK TUITION - FEE RECEIPT\n"
        f"Receipt: {rec_no}\n"
        f"Student: {st.student_name} ({st.student_code})\n"
        f"Paid: Rs. {float(pay.amount):,.2f} ({pay.payment_mode})\n"
        f"Total Paid: Rs. {float(fee.paid_amount):,.2f} | Balance: Rs. {float(fee.pending_amount):,.2f}\n"
        f"Download Receipt PDF: {pdf_url}\n"
        f"- AK Tuition Office ({current_user.full_name})"
    )
    dispatches = _dispatch_to_student_and_parent(
        db,
        settings=settings,
        student=st,
        notification_type="FEE_RECEIPT",
        message=msg,
        dedup_prefix=f"STAFF_RESEND_FEE_{pay.id}_{int(datetime.utcnow().timestamp())}",
    )
    if not dispatches:
        raise HTTPException(status_code=400, detail="No registered student/parent phone number found.")
    log_audit(db, current_user.id, "STAFF_SEND_FEE_RECEIPT", "payment", str(pay.id), {"receipt": rec_no}, request)
    db.commit()
    return {
        "receipt_number": rec_no,
        "receipt_pdf_url": pdf_url,
        "dispatches": dispatches,
        "message": f"Official receipt {rec_no} sent to {len(dispatches)} registered number(s).",
    }


@router.get("/fees/{payment_id}/receipt-pdf")
def staff_download_fee_receipt_pdf(
    payment_id: int,
    db: Session = Depends(get_db),
):
    pay = db.query(Payment).filter(Payment.id == payment_id).first()
    if not pay:
        raise HTTPException(status_code=404, detail="Fee payment record not found.")
    if pay.status != "VERIFIED":
        raise HTTPException(status_code=400, detail="Official PDF receipt is generated only for verified payments.")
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


@router.get("/revaluations")
def staff_list_revaluations(db: Session = Depends(get_db)):
    return list_revaluations_serialized(db)


@router.post("/revaluations/{req_id}/upload-script")
async def staff_upload_scanned_script(
    req_id: int,
    file: UploadFile = File(...),
    request: Request = None,
    current_user: User = Depends(require_roles(["staff"])),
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
def staff_review_revaluation(
    req_id: int,
    payload: RevaluationReviewRequest,
    request: Request,
    current_user: User = Depends(require_roles(["staff"])),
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
