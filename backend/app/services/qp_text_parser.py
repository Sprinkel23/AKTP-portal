import base64
import re
from datetime import timedelta, timezone
from typing import Optional

from app.services.ai_subject_engine import infer_diagram_for_topic
from app.services.pdf_generator import (
    generate_question_paper_pdf,
    generate_uploaded_image_question_paper_pdf,
    stamp_uploaded_pdf_with_watermark,
)

_IST = timezone(timedelta(hours=5, minutes=30))


def decode_uploaded_qp_asset(raw_data: Optional[str]) -> tuple[Optional[str], Optional[bytes]]:
    """Decode base64 or data-URI PDF or Image string into (asset_kind, bytes)."""
    txt = (raw_data or "").strip()
    if not txt:
        return None, None
    header = ""
    if "," in txt and txt.lower().startswith("data:"):
        header, txt = txt.split(",", 1)
        header = header.lower()
        txt = txt.strip()
    try:
        raw_bytes = base64.b64decode(txt, validate=False)
    except Exception:
        return None, None
    if len(raw_bytes) < 4:
        return None, None

    pdf_idx = raw_bytes.find(b"%PDF")
    if pdf_idx != -1 and pdf_idx <= 1024:
        return "pdf", raw_bytes[pdf_idx:]

    is_img_magic = (
        raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
        or raw_bytes.startswith(b"\xff\xd8\xff")
        or raw_bytes.startswith(b"GIF8")
        or (raw_bytes.startswith(b"RIFF") and b"WEBP" in raw_bytes[:16])
    )
    if is_img_magic or header.startswith("data:image/"):
        return "image", raw_bytes
    return None, None


def decode_uploaded_pdf_data(raw_data: Optional[str]) -> Optional[bytes]:
    """Backwards-compatible helper returning bytes for uploaded PDF (or image) assets."""
    kind, raw_bytes = decode_uploaded_qp_asset(raw_data)
    return raw_bytes if kind in {"pdf", "image"} else None


def resolve_question_paper_pdf_bytes(
    qp,
    *,
    settings,
    confidential_mode: bool,
    submitted_at_str: str,
    downloaded_at_str: str,
    partner_college_name: Optional[str] = None,
    sent_at_str: Optional[str] = None,
) -> bytes:
    """
    Return the Question Paper PDF across ALL 4 creation modes (Manual, Auto AI,
    PDF/Image Upload, and Text->AK Template) with custom watermark, Sent Time,
    Download Time, QR code & Fairness/Confidentiality stamps applied.
    """
    effective_sent = sent_at_str
    if not effective_sent and getattr(qp, "qpds_sent_at", None):
        effective_sent = qp.qpds_sent_at.replace(tzinfo=timezone.utc).astimezone(_IST).strftime("%d %b %Y, %I:%M %p IST")
    if not effective_sent:
        effective_sent = submitted_at_str

    cls_lbl = f"{qp.school_class.name} ({qp.school_class.section})" if qp.school_class else ""
    subj_lbl = qp.subject.name if qp.subject else ""
    subj_code = qp.subject.code if qp.subject else None
    exam_lbl = qp.examination.name if qp.examination else qp.title

    asset_kind, asset_bytes = decode_uploaded_qp_asset(getattr(qp, "uploaded_pdf_data", None))
    if asset_kind == "pdf" and asset_bytes:
        return stamp_uploaded_pdf_with_watermark(
            asset_bytes,
            watermark_text=qp.watermark_text,
            subject_name=subj_lbl,
            subject_code=subj_code,
            title=qp.title,
            total_marks=float(qp.total_marks),
            paper_id=qp.id,
            submitted_at_str=submitted_at_str,
            downloaded_at_str=downloaded_at_str,
            sent_at_str=effective_sent,
            confidential_mode=confidential_mode,
            partner_college_name=partner_college_name,
        )
    if asset_kind == "image" and asset_bytes:
        return generate_uploaded_image_question_paper_pdf(
            asset_bytes,
            tuition_name=settings.tuition_name,
            logo_path=settings.logo_path,
            title=qp.title,
            class_name=cls_lbl,
            subject_name=subj_lbl,
            duration_minutes=qp.duration_minutes,
            total_marks=float(qp.total_marks),
            director_name=settings.director_name,
            watermark_text=qp.watermark_text,
            paper_id=qp.id,
            submitted_at_str=submitted_at_str,
            exam_name=exam_lbl,
            confidential_mode=confidential_mode,
            downloaded_at_str=downloaded_at_str,
            subject_code=subj_code,
            partner_college_name=partner_college_name,
            sent_at_str=effective_sent,
        )

    return generate_question_paper_pdf(
        tuition_name=settings.tuition_name,
        logo_path=settings.logo_path,
        title=qp.title,
        class_name=cls_lbl,
        subject_name=subj_lbl,
        duration_minutes=qp.duration_minutes,
        total_marks=float(qp.total_marks),
        instructions=qp.instructions or "",
        evaluation_scheme=qp.evaluation_scheme or "",
        director_name=settings.director_name,
        director_designation=settings.director_designation,
        signature_path=settings.director_signature_path,
        watermark_text=qp.watermark_text,
        paper_id=qp.id,
        submitted_at_str=submitted_at_str,
        exam_name=exam_lbl,
        confidential_mode=confidential_mode,
        downloaded_at_str=downloaded_at_str,
        subject_code=subj_code,
        partner_college_name=partner_college_name,
        sent_at_str=effective_sent,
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


def _marks_to_question_type(marks: float, section_hint: str, text: str) -> str:
    low = text.lower()
    if section_hint == "FILL_IN_BLANK" or "____" in text or "....." in text or "fill in the blank" in low:
        return "FILL_IN_BLANK"
    if section_hint == "MATCH_FOLLOWING" or "match the following" in low:
        return "MATCH_FOLLOWING"
    m = max(1, int(round(marks)))
    if m <= 1:
        return "ONE_MARK"
    if m == 2:
        return "TWO_MARK"
    if m == 3:
        return "THREE_MARK"
    if m == 4:
        return "FOUR_MARK"
    if m == 5:
        return "FIVE_MARK"
    return "SIX_PLUS_MARK"


def parse_question_paper_text(
    raw_text: str,
    *,
    class_name: str = "",
    subject_name: str = "",
    title: Optional[str] = None,
    watermark_text: Optional[str] = None,
) -> dict:
    """
    Convert pasted raw question paper text (sections, Q1/1), MCQs A-D, Answers,
    Fill-in-the-blanks, Match pairs, and marks like (2M) / [3 Marks]) into structured
    AK Tuition Question Paper template items.
    """
    lines = [ln.rstrip() for ln in (raw_text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    extracted_title = (title or "").strip()
    extracted_instructions = []
    section_hint = ""
    section_default_marks = None

    items = []
    current = None

    def _flush_current():
        nonlocal current
        if not current or not current["question_text"].strip():
            current = None
            return
        q_txt = current["question_text"].strip()
        opts = current["options"]
        pairs = current["match_pairs"]
        marks = current["marks"]
        if marks is None:
            marks = section_default_marks if section_default_marks is not None else (1.0 if opts else 2.0)

        if opts:
            q_type = "MCQ"
            ans = (current.get("correct_answer") or "A").strip().upper()[:1]
            if ans not in {"A", "B", "C", "D"}:
                ans = "A"
            # Normalize options list to 4 labels A-D when needed
            opt_map = {o["option_label"]: o["option_text"] for o in opts}
            final_opts = [
                {
                    "option_label": lbl,
                    "option_text": opt_map.get(lbl, "-"),
                    "is_correct": (lbl == ans),
                }
                for lbl in ("A", "B", "C", "D")
                if lbl in opt_map or len(opt_map) < 2
            ]
            if len(final_opts) < 2:
                final_opts = [
                    {"option_label": "A", "option_text": opt_map.get("A", "Option A"), "is_correct": ans == "A"},
                    {"option_label": "B", "option_text": opt_map.get("B", "Option B"), "is_correct": ans == "B"},
                    {"option_label": "C", "option_text": opt_map.get("C", "Option C"), "is_correct": ans == "C"},
                    {"option_label": "D", "option_text": opt_map.get("D", "Option D"), "is_correct": ans == "D"},
                ]
            current_ans = ans
        elif pairs:
            q_type = "MATCH_FOLLOWING"
            final_opts = []
            if current["marks"] is None:
                marks = float(len(pairs))
            current_ans = current.get("correct_answer") or "; ".join(f"{p['left']} -> {p['right']}" for p in pairs)
        else:
            q_type = _marks_to_question_type(marks, section_hint, q_txt)
            final_opts = []
            current_ans = current.get("correct_answer") or ""

        items.append({
            "question_type": q_type,
            "question_text": q_txt,
            "marks": max(0.5, float(marks)),
            "correct_answer": current_ans,
            "explanation": current.get("explanation") or "",
            "match_pairs": pairs if pairs else [{"left": "", "right": ""}],
            "diagram_spec": infer_diagram_for_topic(q_txt),
            "options": final_opts
            if final_opts
            else [
                {"option_label": "A", "option_text": "", "is_correct": True},
                {"option_label": "B", "option_text": "", "is_correct": False},
                {"option_label": "C", "option_text": "", "is_correct": False},
                {"option_label": "D", "option_text": "", "is_correct": False},
            ],
        })
        current = None

    sec_re = re.compile(
        r"^(?:section|part|roman|group)\s*[-:.]?\s*[a-zivx0-9]+.*$"
        r"|^(?:choose\s+the\s+correct|multiple\s+choice|fill\s+in\s+the\s+blanks?|match\s+the\s+following|"
        r"(?:one|1|two|2|three|3|four|4|five|5|six|6|short|long|very\s+short)\s*[-\s]*(?:mark|marks|answer).*)$",
        flags=re.I,
    )
    roman_sec_re = re.compile(r"^(?:[IVX]+)\s*[\.\):]\s+(.*)$")
    q_start_re = re.compile(r"^(?:Q(?:uestion)?\s*\.?\s*)?(\d{1,3})\s*[\.\):\-]\s+(.+)$", flags=re.I)
    opt_line_re = re.compile(r"^\(?([A-Da-d])[\)\.\:]\s+(.+)$")
    inline_opts_re = re.compile(r"(?:^|\s)\(?([A-Da-d])[\)\.\:]\s+(.+?)(?=(?:\s+\(?[A-Da-d][\)\.\:]\s)|$)")
    ans_line_re = re.compile(r"^(?:ans(?:wer)?|key|correct\s*answer)\s*[:\-]\s*(.+)$", flags=re.I)
    marks_tag_re = re.compile(
        r"[\(\[]\s*(\d+(?:\.\d+)?)\s*(?:m|mark|marks)?\s*[\)\]]\s*$|[-–—]?\s*\b(\d+(?:\.\d+)?)\s*(?:marks?|M)\s*$",
        flags=re.I,
    )
    pair_re = re.compile(r"^(?:\d+[\.\)]\s*|[a-zA-Z][\.\)]\s*)?(.+?)\s*(?:->|—|--| - | : |=)\s*(.+)$")

    for raw_ln in lines:
        ln = raw_ln.strip()
        if not ln:
            continue

        # Metadata lines
        title_m = re.match(r"^(?:title|paper|subject|exam)\s*[:\-]\s*(.+)$", ln, flags=re.I)
        if title_m and not items and not current:
            if ln.lower().startswith("title") or not extracted_title:
                extracted_title = title_m.group(1).strip()
            continue
        inst_m = re.match(r"^(?:instructions?|note)\s*[:\-]\s*(.+)$", ln, flags=re.I)
        if inst_m and not items and not current:
            extracted_instructions.append(inst_m.group(1).strip())
            continue

        # Section headers
        if sec_re.match(ln) or (roman_sec_re.match(ln) and "?" not in ln and len(ln) < 90):
            _flush_current()
            low_sec = ln.lower()
            if any(w in low_sec for w in ("mcq", "multiple choice", "objective", "choose the correct")):
                section_hint = "MCQ"
                section_default_marks = 1.0
            elif "fill" in low_sec and "blank" in low_sec:
                section_hint = "FILL_IN_BLANK"
                section_default_marks = 1.0
            elif "match" in low_sec:
                section_hint = "MATCH_FOLLOWING"
                section_default_marks = 4.0
            else:
                section_hint = ""
                mul_m = re.search(r"(\d+)\s*[x×\*]\s*(\d+(?:\.\d+)?)\s*=\s*(\d+(?:\.\d+)?)", low_sec)
                if mul_m:
                    cnt_n = int(mul_m.group(1))
                    per_m = float(mul_m.group(2))
                    section_default_marks = per_m if cnt_n > 1 else max(float(mul_m.group(3)), per_m)
                else:
                    m_sec = re.search(r"(\d+)\s*(?:m|mark|marks)", low_sec)
                    if m_sec:
                        section_default_marks = float(m_sec.group(1))
                    elif "one mark" in low_sec:
                        section_default_marks = 1.0
                    elif "two mark" in low_sec:
                        section_default_marks = 2.0
                    elif "three mark" in low_sec:
                        section_default_marks = 3.0
                    elif "four mark" in low_sec:
                        section_default_marks = 4.0
                    elif "five mark" in low_sec:
                        section_default_marks = 5.0
                    else:
                        section_default_marks = None
            continue

        # Answer key line
        am = ans_line_re.match(ln)
        if am and current is not None:
            ans_val = am.group(1).strip()
            if current["options"]:
                letter_m = re.search(r"\b([A-Da-d])\b", ans_val)
                current["correct_answer"] = (letter_m.group(1) if letter_m else ans_val[:1]).upper()
            else:
                current["correct_answer"] = ans_val
            continue

        # Option line (A) ..., (b) ...
        om = opt_line_re.match(ln)
        if om and current is not None:
            # Check if multiple inline options exist on one line: A) foo B) bar
            inline_hits = list(inline_opts_re.finditer(ln))
            if len(inline_hits) >= 2:
                for ih in inline_hits:
                    current["options"].append({
                        "option_label": ih.group(1).upper(),
                        "option_text": ih.group(2).strip(),
                    })
            else:
                current["options"].append({
                    "option_label": om.group(1).upper(),
                    "option_text": om.group(2).strip(),
                })
            continue

        # New numbered question
        qm = q_start_re.match(ln)
        if qm:
            # If inside MATCH_FOLLOWING block with existing question and looks like a pair: check pair first
            if current is not None and current["is_match_block"] and pair_re.match(ln):
                pm = pair_re.match(ln)
                current["match_pairs"].append({"left": pm.group(1).strip(), "right": pm.group(2).strip()})
                continue

            _flush_current()
            q_body = qm.group(2).strip()
            parsed_marks = None
            mm = marks_tag_re.search(q_body)
            if mm:
                parsed_marks = float(mm.group(1) or mm.group(2))
                q_body = (q_body[: mm.start()] + q_body[mm.end() :]).strip(" -.:")

            # Detect inline options appended at end of question line
            found_opts = []
            split_opt = re.search(r"\s+\(?([Aa])[\)\.\:]\s+", q_body)
            if split_opt:
                opt_tail = q_body[split_opt.start() :].strip()
                inline_hits = list(inline_opts_re.finditer(opt_tail))
                if len(inline_hits) >= 2:
                    q_body = q_body[: split_opt.start()].strip()
                    for ih in inline_hits:
                        found_opts.append({"option_label": ih.group(1).upper(), "option_text": ih.group(2).strip()})

            is_match = section_hint == "MATCH_FOLLOWING" or "match the following" in q_body.lower()
            current = {
                "question_text": q_body,
                "marks": parsed_marks,
                "options": found_opts,
                "match_pairs": [],
                "correct_answer": "",
                "explanation": "",
                "is_match_block": is_match,
            }
            continue

        # Continuation line: check inline options, match pairs, or append to active question
        if current is not None:
            if current["is_match_block"] and pair_re.match(ln):
                pm = pair_re.match(ln)
                current["match_pairs"].append({"left": pm.group(1).strip(), "right": pm.group(2).strip()})
                continue
            inline_hits = list(inline_opts_re.finditer(ln))
            if len(inline_hits) >= 2:
                for ih in inline_hits:
                    current["options"].append({
                        "option_label": ih.group(1).upper(),
                        "option_text": ih.group(2).strip(),
                    })
                continue
            current["question_text"] = f"{current['question_text']} {ln}".strip()
        else:
            # First unnumbered question paragraph or title line
            if len(ln) <= 75 and not extracted_title and not ln.endswith("?") and "____" not in ln:
                extracted_title = ln
            else:
                mm = marks_tag_re.search(ln)
                parsed_marks = float(mm.group(1) or mm.group(2)) if mm else None
                q_body = (ln[: mm.start()] + ln[mm.end() :]).strip(" -.:") if mm else ln
                current = {
                    "question_text": q_body,
                    "marks": parsed_marks,
                    "options": [],
                    "match_pairs": [],
                    "correct_answer": "",
                    "explanation": "",
                    "is_match_block": "match the following" in q_body.lower(),
                }

    _flush_current()

    # Fallback: if text had questions without standard numbering, split non-empty lines/sentences
    if not items and lines:
        for ln in lines[:25]:
            if len(ln.strip()) >= 5:
                q_txt = ln.strip()
                items.append({
                    "question_type": _marks_to_question_type(2.0, "", q_txt),
                    "question_text": q_txt,
                    "marks": 2.0,
                    "correct_answer": "",
                    "explanation": "",
                    "match_pairs": [{"left": "", "right": ""}],
                    "diagram_spec": infer_diagram_for_topic(q_txt),
                    "options": [
                        {"option_label": "A", "option_text": "", "is_correct": True},
                        {"option_label": "B", "option_text": "", "is_correct": False},
                        {"option_label": "C", "option_text": "", "is_correct": False},
                        {"option_label": "D", "option_text": "", "is_correct": False},
                    ],
                })

    # Align all parsed questions into canonical AK Tuition PDF Template Section order
    ak_section_order = {
        "MCQ": 1,
        "FILL_IN_BLANK": 2,
        "MATCH_FOLLOWING": 3,
        "ONE_MARK": 4,
        "TWO_MARK": 5,
        "THREE_MARK": 6,
        "FOUR_MARK": 7,
        "FIVE_MARK": 8,
        "SIX_PLUS_MARK": 9,
    }
    items.sort(key=lambda q: ak_section_order.get(q["question_type"], 99))

    total_marks = round(sum(float(it["marks"]) for it in items), 2) if items else 0.0
    final_title = extracted_title or (f"{subject_name or class_name or 'AK Tuition'} Question Paper").strip()
    return {
        "mode": "TEXT_AUTO_TEMPLATE",
        "title": final_title,
        "instructions": " ".join(extracted_instructions) if extracted_instructions else "All questions are compulsory. Read each section carefully.",
        "evaluation_scheme": "AK Tuition standard template marking: step marks awarded where applicable.",
        "total_marks": total_marks or 10.0,
        "watermark_text": (watermark_text or "").strip() or "AK • EXAM",
        "question_count": len(items),
        "questions": items,
    }
