from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import PartnerPaperDispatch, QuestionPaper, User
from app.security import log_audit, require_roles
from app.services.helpers import get_or_create_settings
from app.services.pdf_generator import generate_answer_scheme_pdf, generate_question_paper_pdf

router = APIRouter(
    prefix="/api/partner",
    tags=["Partner College / Tuition"],
    dependencies=[Depends(require_roles(["partner"]))],
)

IST = timezone(timedelta(hours=5, minutes=30))


def _fmt_ist(dt: Optional[datetime]) -> Optional[str]:
    if not dt:
        return None
    return dt.replace(tzinfo=timezone.utc).astimezone(IST).strftime("%d %b %Y, %I:%M %p IST")


def _verify_partner_dispatch(db: Session, dispatch_id: int, partner_user_id: int, pin: Optional[str]) -> PartnerPaperDispatch:
    disp = (
        db.query(PartnerPaperDispatch)
        .filter(PartnerPaperDispatch.id == dispatch_id, PartnerPaperDispatch.partner_user_id == partner_user_id)
        .first()
    )
    if not disp or not disp.question_paper:
        raise HTTPException(status_code=404, detail="Dispatched question paper not found for your college/tuition account.")
    qp = disp.question_paper
    now_utc = datetime.utcnow()
    if qp.qpds_unlock_at and now_utc < qp.qpds_unlock_at:
        raise HTTPException(
            status_code=423,
            detail=f"QPDS Vault SEALED! Automatic unlock is scheduled for {_fmt_ist(qp.qpds_unlock_at)}.",
        )
    effective_exp = getattr(disp, "expires_at", None) or getattr(qp, "qpds_expires_at", None)
    if effective_exp and now_utc >= effective_exp:
        raise HTTPException(
            status_code=410,
            detail="This confidential question paper / answer sheet expired after its 2-hour security window and disappeared automatically.",
        )
    supplied = (pin or "").strip()
    if not supplied or supplied != (disp.secure_pin or "").strip():
        raise HTTPException(status_code=403, detail="Invalid Secure PIN. Enter the exact PIN issued by AK Tuition Admin.")
    return disp


@router.get("/dashboard")
def partner_dashboard(
    current_user: User = Depends(require_roles(["partner"])),
    db: Session = Depends(get_db),
):
    rows = db.query(PartnerPaperDispatch).filter(PartnerPaperDispatch.partner_user_id == current_user.id).all()
    now_utc = datetime.utcnow()
    active_rows = []
    for r in rows:
        exp = getattr(r, "expires_at", None) or (getattr(r.question_paper, "qpds_expires_at", None) if r.question_paper else None)
        if exp and now_utc >= exp:
            continue
        active_rows.append(r)
    return {
        "partner_code": f"PRT-{current_user.id:03d}",
        "college_name": current_user.full_name,
        "username": current_user.username,
        "phone": current_user.phone,
        "total_dispatched": len(active_rows),
        "downloaded_count": sum(1 for r in active_rows if r.downloaded_at is not None),
    }


@router.get("/question-papers")
def partner_list_question_papers(
    current_user: User = Depends(require_roles(["partner"])),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(PartnerPaperDispatch)
        .filter(PartnerPaperDispatch.partner_user_id == current_user.id)
        .order_by(PartnerPaperDispatch.sent_at.desc(), PartnerPaperDispatch.id.desc())
        .all()
    )
    now_utc = datetime.utcnow()
    out = []
    for d in rows:
        qp = d.question_paper
        if not qp:
            continue
        effective_exp = getattr(d, "expires_at", None) or getattr(qp, "qpds_expires_at", None)
        if effective_exp and now_utc >= effective_exp:
            continue
        out.append({
            "dispatch_id": d.id,
            "paper_id": qp.id,
            "paper_code": f"AKQP-{qp.id}",
            "title": qp.title,
            "college_name": d.college_name,
            "class_name": f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
            "subject_name": qp.subject.name if qp.subject else "",
            "subject_code": qp.subject.code if qp.subject else f"AKQP-{qp.id}",
            "exam_name": qp.examination.name if qp.examination else qp.title,
            "duration_minutes": qp.duration_minutes,
            "total_marks": float(qp.total_marks),
            "question_count": len(qp.questions),
            "sent_at": d.sent_at.isoformat() if d.sent_at else None,
            "sent_at_label": _fmt_ist(d.sent_at),
            "qpds_unlock_at": qp.qpds_unlock_at.isoformat() if qp.qpds_unlock_at else None,
            "qpds_unlock_at_label": _fmt_ist(qp.qpds_unlock_at),
            "qpds_is_sealed": bool(qp.qpds_unlock_at and now_utc < qp.qpds_unlock_at),
            "expires_at": effective_exp.isoformat() if effective_exp else None,
            "expires_at_label": _fmt_ist(effective_exp) if effective_exp else None,
            "expires_remaining_minutes": max(0, int((effective_exp - now_utc).total_seconds() // 60)) if effective_exp else None,
            "downloaded_at": d.downloaded_at.isoformat() if d.downloaded_at else None,
            "downloaded_at_label": _fmt_ist(d.downloaded_at),
            "download_count": int(d.download_count or 0),
            "pin_required": True,
        })
    return out


@router.post("/question-papers/{dispatch_id}/preview")
def partner_preview_question_paper(
    dispatch_id: int,
    payload: dict = Body(...),
    current_user: User = Depends(require_roles(["partner"])),
    db: Session = Depends(get_db),
):
    disp = _verify_partner_dispatch(db, dispatch_id, current_user.id, payload.get("pin"))
    qp = disp.question_paper
    return {
        "dispatch_id": disp.id,
        "paper_id": qp.id,
        "title": qp.title,
        "college_name": disp.college_name,
        "class_name": f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else "",
        "subject_name": qp.subject.name if qp.subject else "",
        "subject_code": qp.subject.code if qp.subject else f"AKQP-{qp.id}",
        "exam_name": qp.examination.name if qp.examination else qp.title,
        "duration_minutes": qp.duration_minutes,
        "total_marks": float(qp.total_marks),
        "instructions": qp.instructions or "",
        "evaluation_scheme": qp.evaluation_scheme or "",
        "sent_at_label": _fmt_ist(disp.sent_at),
        "downloaded_at_label": _fmt_ist(disp.downloaded_at),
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


@router.get("/question-papers/{dispatch_id}/pdf")
def partner_download_question_paper_pdf(
    dispatch_id: int,
    pin: str = Query(...),
    request: Request = None,
    current_user: User = Depends(require_roles(["partner"])),
    db: Session = Depends(get_db),
):
    disp = _verify_partner_dispatch(db, dispatch_id, current_user.id, pin)
    qp = disp.question_paper
    settings = get_or_create_settings(db)
    now_utc = datetime.utcnow()
    sent_at_str = _fmt_ist(disp.sent_at)
    downloaded_at_str = _fmt_ist(now_utc)

    disp.downloaded_at = now_utc
    disp.download_count = int(disp.download_count or 0) + 1
    disp.last_downloaded_ip = request.client.host if request and request.client else None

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
        submitted_at_str=sent_at_str,
        exam_name=qp.examination.name if qp.examination else qp.title,
        confidential_mode=True,
        downloaded_at_str=downloaded_at_str,
        subject_code=qp.subject.code if qp.subject else None,
        partner_college_name=disp.college_name,
        sent_at_str=sent_at_str,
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

    log_audit(
        db,
        current_user.id,
        "PARTNER_DOWNLOAD_CONFIDENTIAL_QP",
        "partner_paper_dispatch",
        str(disp.id),
        {
            "paper_id": qp.id,
            "college_name": disp.college_name,
            "sent_at": sent_at_str,
            "downloaded_at": downloaded_at_str,
        },
        request,
    )
    db.commit()

    safe_college = "".join(ch if ch.isalnum() else "_" for ch in disp.college_name)[:24].strip("_") or "PARTNER"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AKQP_{qp.id}_{safe_college}.pdf"'},
    )


@router.get("/question-papers/{dispatch_id}/scheme-pdf")
def partner_download_answer_scheme_pdf(
    dispatch_id: int,
    pin: str = Query(...),
    current_user: User = Depends(require_roles(["partner"])),
    db: Session = Depends(get_db),
):
    disp = _verify_partner_dispatch(db, dispatch_id, current_user.id, pin)
    qp = disp.question_paper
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
    safe_college = "".join(ch if ch.isalnum() else "_" for ch in disp.college_name)[:24].strip("_") or "PARTNER"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="AK_SCHEME_{qp.id}_{safe_college}.pdf"'},
    )
