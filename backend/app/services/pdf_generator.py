import hashlib
import io
import math
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Circle, Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.config import BASE_DIR, DEFAULT_LOGO_PATH

DEFAULT_SEAL_PATH = BASE_DIR / "assets" / "ak-official-seal.jpg"

NAVY = colors.HexColor("#0A2463")
ROYAL = colors.HexColor("#1E40AF")
MAROON = colors.HexColor("#7C1D24")
CREAM = colors.HexColor("#FFFDF7")
EMERALD = colors.HexColor("#15803D")
GOLD = colors.HexColor("#D4AF37")
GOLD_LIGHT = colors.HexColor("#FEF9E7")
LIGHT_BLUE = colors.HexColor("#EFF6FF")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")

_ONES = [
    "ZERO", "ONE", "TWO", "THREE", "FOUR", "FIVE", "SIX", "SEVEN", "EIGHT", "NINE",
    "TEN", "ELEVEN", "TWELVE", "THIRTEEN", "FOURTEEN", "FIFTEEN", "SIXTEEN",
    "SEVENTEEN", "EIGHTEEN", "NINETEEN",
]
_TENS = ["", "", "TWENTY", "THIRTY", "FORTY", "FIFTY", "SIXTY", "SEVENTY", "EIGHTY", "NINETY"]


def _int_to_words(n: int) -> str:
    if n < 20:
        return _ONES[max(0, n)]
    if n < 100:
        return _TENS[n // 10] + (f" {_ONES[n % 10]}" if n % 10 else "")
    if n < 1000:
        return f"{_ONES[n // 100]} HUNDRED" + (f" {_int_to_words(n % 100)}" if n % 100 else "")
    if n < 100000:
        return f"{_int_to_words(n // 1000)} THOUSAND" + (f" {_int_to_words(n % 1000)}" if n % 1000 else "")
    return str(n)


def number_to_words(val: float) -> str:
    whole = int(val)
    frac = round(val - whole, 2)
    text = _int_to_words(whole)
    if frac >= 0.05:
        text += f" POINT {_ONES[int(round(frac * 10))] if int(round(frac * 10)) < 10 else int(round(frac * 100))}"
    return text


def result_division(percentage: float, any_fail: bool = False) -> str:
    if any_fail or percentage < 35:
        return "FAIL"
    if percentage >= 85:
        return "DISTINCTION"
    if percentage >= 60:
        return "FIRST CLASS"
    if percentage >= 50:
        return "SECOND CLASS"
    return "PASS CLASS"


def _doc_signature_hash(seed_str: str) -> str:
    return "AKTP-DSIG-" + hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:10].upper()


def resolve_logo_path(settings_logo_path: Optional[str] = None) -> Optional[Path]:
    if settings_logo_path:
        candidate = Path(settings_logo_path)
        if not candidate.is_absolute():
            # handle /uploads/... or /assets/...
            rel = settings_logo_path.lstrip("/")
            candidate = BASE_DIR / rel
        if candidate.exists():
            return candidate
    if DEFAULT_LOGO_PATH.exists():
        return DEFAULT_LOGO_PATH
    return None


def resolve_signature_path(sig_path: Optional[str] = None) -> Optional[Path]:
    if not sig_path:
        return None
    candidate = Path(sig_path)
    if not candidate.is_absolute():
        candidate = BASE_DIR / sig_path.lstrip("/")
    return candidate if candidate.exists() else None


def _draw_official_seal(c: canvas.Canvas, cx: float, cy: float, radius: float = 28):
    c.saveState()
    if DEFAULT_SEAL_PATH.exists():
        w = radius * 2.9
        h = radius * 2.0
        c.drawImage(str(DEFAULT_SEAL_PATH), cx - w / 2.0, cy - h / 2.0, width=w, height=h, mask="auto", preserveAspectRatio=True)
        c.restoreState()
        return
    c.setStrokeColor(NAVY)
    c.setLineWidth(1.5)
    c.circle(cx, cy, radius, stroke=1, fill=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.0)
    c.circle(cx, cy, radius - 4, stroke=1, fill=0)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(cx, cy + 9, "AK TUITION")
    c.setFont("Helvetica-Bold", 5.5)
    c.drawCentredString(cx, cy, "OFFICIAL SEAL")
    c.setFillColor(ROYAL)
    c.setFont("Helvetica", 5)
    c.drawCentredString(cx, cy - 9, "VERIFIED PORTAL")
    c.restoreState()


def generate_marks_card_pdf(
    *,
    tuition_name: str,
    tagline: str,
    director_name: str,
    director_designation: str,
    logo_path: Optional[str],
    signature_path: Optional[str],
    academic_year: str,
    exam_name: str,
    exam_date: str,
    student_name: str,
    student_code: str,
    class_name: str,
    section: str,
    subjects: List[dict],
    total_max: float,
    total_obtained: float,
    percentage: float,
    overall_grade: str,
    result_status: str,
    teacher_remarks: str,
    class_rank: Optional[int] = None,
    class_total_students: Optional[int] = None,
    examination_id: Optional[int] = None,
) -> bytes:
    buf = io.BytesIO()
    width, height = A4
    c = canvas.Canvas(buf, pagesize=A4)

    # Parchment sheet background
    c.setFillColor(CREAM)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    # Double official Navy & Maroon/Gold border
    c.setStrokeColor(NAVY)
    c.setLineWidth(3.5)
    c.rect(12 * mm, 12 * mm, width - 24 * mm, height - 24 * mm, stroke=1, fill=0)

    c.setStrokeColor(MAROON)
    c.setLineWidth(1.4)
    c.rect(15.5 * mm, 15.5 * mm, width - 31 * mm, height - 31 * mm, stroke=1, fill=0)

    # Corner accents
    for x0 in (12 * mm, width - 17 * mm):
        for y0 in (12 * mm, height - 17 * mm):
            c.setFillColor(GOLD)
            c.rect(x0, y0, 5 * mm, 5 * mm, fill=1, stroke=0)

    # Light transparent dark charcoal diagonal institutional security watermark
    c.saveState()
    c.translate(width / 2, height / 2)
    c.rotate(34)
    c.setFillColor(colors.Color(0.08, 0.10, 0.14))
    try:
        c.setFillAlpha(0.08)
    except Exception:
        c.setFillColor(colors.HexColor("#E5E7EB"))
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(0, 12, "AK TUITION • VERIFIED")
    c.setFont("Helvetica-Bold", 18)
    c.drawCentredString(0, -16, "OFFICIAL STATEMENT OF MARKS")
    c.restoreState()

    # Header band
    top_y = height - 22 * mm
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        c.drawImage(str(resolved_logo), 22 * mm, top_y - 24 * mm, width=24 * mm, height=24 * mm, mask="auto", preserveAspectRatio=True)

    c.setFillColor(MAROON)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString(width / 2 + 8 * mm, top_y - 1 * mm, "DEPARTMENT OF ACADEMIC EXAMINATIONS • OFFICIAL RECORD")

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 21)
    c.drawCentredString(width / 2 + 8 * mm, top_y - 8.5 * mm, tuition_name.upper())

    c.setFillColor(ROYAL)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(width / 2 + 8 * mm, top_y - 14.5 * mm, f"{tagline}  |  Director: {director_name}")

    # Banner pill
    c.setFillColor(NAVY)
    c.roundRect(42 * mm, top_y - 25.5 * mm, width - 84 * mm, 8.5 * mm, 3, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawCentredString(width / 2, top_y - 22.3 * mm, "PROVISIONAL STATEMENT OF MARKS")

    sig_cert_id = _doc_signature_hash(f"{student_code}|{examination_id}|{total_obtained}|{percentage}")
    c.setFillColor(SLATE)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(width / 2, top_y - 31.5 * mm, f"Academic Year: {academic_year}   |   Examination: {exam_name}   |   Cert No: {sig_cert_id}")

    # Divider
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.line(20 * mm, top_y - 35 * mm, width - 20 * mm, top_y - 35 * mm)

    # Candidate Details Box
    box_top = top_y - 39 * mm
    c.setFillColor(colors.white)
    c.setStrokeColor(NAVY)
    c.setLineWidth(0.9)
    c.roundRect(20 * mm, box_top - 26 * mm, width - 40 * mm, 26 * mm, 3, fill=1, stroke=1)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(24 * mm, box_top - 7.5 * mm, "Candidate Name:")
    c.drawString(24 * mm, box_top - 15 * mm, "Register No. (AK ID):")
    c.drawString(24 * mm, box_top - 22.5 * mm, "Exam Date:")

    c.drawString(114 * mm, box_top - 7.5 * mm, "Class / Batch:")
    c.drawString(114 * mm, box_top - 15 * mm, "Section:")
    c.drawString(114 * mm, box_top - 22.5 * mm, "Verification:")

    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(62 * mm, box_top - 7.5 * mm, student_name.upper())
    c.drawString(62 * mm, box_top - 15 * mm, f"{student_code}{section or ''}")
    c.setFont("Helvetica", 9)
    c.drawString(62 * mm, box_top - 22.5 * mm, exam_date)

    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(144 * mm, box_top - 7.5 * mm, class_name)
    c.drawString(144 * mm, box_top - 15 * mm, section)
    c.setFillColor(EMERALD)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(144 * mm, box_top - 22.5 * mm, "DIGITALLY VERIFIED")

    # Subject Marks Table (with Min Marks, Marks in Words, Subject Result)
    table_data = [["Sl.", "Subject", "Max", "Min", "Obtained", "Marks in Words", "Result", "Grade"]]
    any_fail = False
    for idx, row in enumerate(subjects, start=1):
        max_m = float(row["max_marks"])
        obt_m = float(row["marks_obtained"])
        min_m = round(max_m * 0.35)
        sub_pass = obt_m >= min_m
        if not sub_pass:
            any_fail = True
        table_data.append([
            str(idx),
            row["subject"],
            f"{max_m:.0f}",
            f"{min_m}",
            f"{obt_m:.1f}" if obt_m % 1 else f"{obt_m:.0f}",
            number_to_words(obt_m),
            "PASS" if sub_pass else "FAIL",
            row["grade"],
        ])

    tbl = Table(
        table_data,
        colWidths=[10 * mm, 38 * mm, 13 * mm, 13 * mm, 18 * mm, 46 * mm, 16 * mm, 16 * mm],
    )
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8),
        ("ALIGN", (0, 0), (-1, 0), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 1), (-1, -1), 8),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (2, 1), (4, -1), "CENTER"),
        ("ALIGN", (6, 1), (7, -1), "CENTER"),
        ("FONTNAME", (4, 1), (4, -1), "Helvetica-Bold"),
        ("FONTNAME", (6, 1), (7, -1), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BLUE]),
        ("GRID", (0, 0), (-1, -1), 0.6, NAVY),
        ("TOPPADDING", (0, 1), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
    ]))

    table_y = box_top - 32 * mm
    tw, th = tbl.wrapOn(c, width - 40 * mm, 135 * mm)
    tbl.drawOn(c, 20 * mm, table_y - th)

    # Grand Total & Classification Summary Box
    res_class = result_division(percentage, any_fail)
    sum_top = table_y - th - 8 * mm
    c.setFillColor(GOLD_LIGHT)
    c.setStrokeColor(MAROON)
    c.setLineWidth(1.2)
    c.roundRect(20 * mm, sum_top - 35 * mm, width - 40 * mm, 35 * mm, 3, fill=1, stroke=1)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(24 * mm, sum_top - 8.5 * mm, f"Total Max Marks: {total_max:.0f}")
    c.drawString(24 * mm, sum_top - 16.5 * mm, f"Grand Total Obtained: {total_obtained:g} ({number_to_words(total_obtained)})")
    c.drawString(24 * mm, sum_top - 24.5 * mm, f"Remarks: {teacher_remarks[:60]}")
    c.setFont("Helvetica", 8)
    c.setFillColor(SLATE)
    c.drawString(24 * mm, sum_top - 31.5 * mm, f"Verified Record ID: {sig_cert_id}")

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(124 * mm, sum_top - 8.5 * mm, f"Percentage: {percentage:.2f}%")
    rank_text = f"#{class_rank} / {class_total_students}" if class_rank and class_total_students else "N/A"
    c.drawString(124 * mm, sum_top - 16.5 * mm, f"Grade: {overall_grade}  |  Rank: {rank_text}")
    res_color = EMERALD if res_class != "FAIL" else colors.HexColor("#B91C1C")
    c.setFillColor(res_color)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(124 * mm, sum_top - 25.5 * mm, f"RESULT: {res_class}")

    # Seal, Scannable QR Code & Digital Signature Footer
    footer_y = 29 * mm
    _draw_official_seal(c, 42 * mm, footer_y + 18 * mm, radius=13 * mm)

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7.5)
    c.drawString(22 * mm, footer_y - 4 * mm, f"Issued via AKTP PORTAL on {datetime.now().strftime('%d %b %Y')}")

    # Scannable Verification QR Code (center footer)
    qr_url = f"https://aktp-portal.netlify.app/results?code={student_code}&exam={examination_id or ''}"
    qr_widget = QrCodeWidget(qr_url)
    bounds = qr_widget.getBounds()
    qr_size = 22 * mm
    qr_w = bounds[2] - bounds[0]
    qr_h = bounds[3] - bounds[1]
    d = Drawing(qr_size, qr_size, transform=[qr_size / qr_w, 0, 0, qr_size / qr_h, 0, 0])
    d.add(qr_widget)
    qr_x = (width - qr_size) / 2
    qr_y = footer_y + 5 * mm
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.roundRect(qr_x - 2 * mm, qr_y - 2 * mm, qr_size + 4 * mm, qr_size + 4 * mm, 3, fill=0, stroke=1)
    renderPDF.draw(d, c, qr_x, qr_y)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(width / 2, footer_y - 0.5 * mm, "SCAN QR TO VERIFY RESULT")

    # Digitally Signed & Verified Block by G. Akash, B.E.
    sig_x = width - 80 * mm
    c.setFillColor(colors.HexColor("#F0FDF4"))
    c.setStrokeColor(EMERALD)
    c.setLineWidth(0.8)
    c.roundRect(sig_x - 2 * mm, footer_y + 1 * mm, 58 * mm, 31 * mm, 3, fill=1, stroke=1)

    resolved_sig = resolve_signature_path(signature_path)
    if resolved_sig:
        c.drawImage(str(resolved_sig), sig_x + 7 * mm, footer_y + 15.5 * mm, width=40 * mm, height=13 * mm, mask="auto", preserveAspectRatio=True)
    else:
        c.setFillColor(EMERALD)
        c.setFont("Helvetica-Bold", 7)
        c.drawCentredString(sig_x + 27 * mm, footer_y + 27.5 * mm, "DIGITALLY SIGNED & VERIFIED")
        c.setFillColor(NAVY)
        c.setFont("Times-BoldItalic", 12)
        c.drawCentredString(sig_x + 27 * mm, footer_y + 19.5 * mm, director_name)
        c.setFillColor(SLATE)
        c.setFont("Helvetica", 6.2)
        c.drawCentredString(sig_x + 27 * mm, footer_y + 15 * mm, f"Ref: {sig_cert_id}")

    c.setStrokeColor(NAVY)
    c.setLineWidth(0.7)
    c.line(sig_x + 2 * mm, footer_y + 12.5 * mm, sig_x + 52 * mm, footer_y + 12.5 * mm)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawCentredString(sig_x + 27 * mm, footer_y + 7.5 * mm, director_name)
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 7.8)
    c.drawCentredString(sig_x + 27 * mm, footer_y + 3 * mm, director_designation)

    c.showPage()
    c.save()
    return buf.getvalue()


def _build_digital_sig_flowable(
    styles,
    *,
    title: str,
    director_name: str,
    director_designation: str,
    signature_path: Optional[str],
    avail_w: float,
):
    cert = _doc_signature_hash(f"{title}|{director_name}|{datetime.now().strftime('%Y%m%d%H')}")
    left_p = Paragraph(
        f"<b>Digitally Signed &amp; Verified Document</b><br/>"
        f"Certificate Ref: <font color='#15803D'><b>{cert}</b></font><br/>"
        f"Issued via AKTP Official Academic System on {datetime.now().strftime('%d %b %Y %I:%M %p')}",
        ParagraphStyle("AKSigLeft", parent=styles["Normal"], fontSize=8, leading=11, textColor=SLATE),
    )
    resolved_sig = resolve_signature_path(signature_path)
    sig_parts = [
        Paragraph(
            "<font color='#15803D'><b>✓ DIGITALLY SIGNED &amp; VERIFIED</b></font>",
            ParagraphStyle("AKSigBadge", parent=styles["Normal"], fontSize=7.5, alignment=TA_CENTER),
        )
    ]
    if resolved_sig:
        sig_parts.append(RLImage(str(resolved_sig), width=32 * mm, height=11 * mm))
    else:
        sig_parts.append(
            Paragraph(
                f"<i><b>{director_name}</b></i>",
                ParagraphStyle("AKSigName", parent=styles["Normal"], fontSize=11, textColor=NAVY, alignment=TA_CENTER),
            )
        )
    sig_parts.append(
        Paragraph(
            f"<b>{director_name}</b><br/>{director_designation}",
            ParagraphStyle("AKSigDes", parent=styles["Normal"], fontSize=8, leading=10, textColor=NAVY, alignment=TA_CENTER),
        )
    )
    seal_cell = ""
    if DEFAULT_SEAL_PATH.exists():
        seal_cell = RLImage(str(DEFAULT_SEAL_PATH), width=28 * mm, height=19 * mm)
    seal_w = 34 * mm if seal_cell else 0
    sig_tbl = Table(
        [[left_p, seal_cell, sig_parts]] if seal_cell else [[left_p, sig_parts]],
        colWidths=[avail_w - 64 * mm - seal_w, seal_w, 64 * mm] if seal_cell else [avail_w - 64 * mm, 64 * mm],
    )
    sig_col = 2 if seal_cell else 1
    sig_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("BOX", (sig_col, 0), (sig_col, 0), 0.9, EMERALD),
        ("BACKGROUND", (sig_col, 0), (sig_col, 0), colors.HexColor("#F0FDF4")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    return sig_tbl


def generate_overall_result_sheet_pdf(
    *,
    title: str,
    subtitle: str,
    entries: List[dict],
    logo_path: Optional[str] = None,
    tuition_name: str = "AK TUITION",
    tagline: str = "Learn • Practise • Achieve",
    director_name: str = "G. Akash, B.E.",
    director_designation: str = "Director, AK Tuition",
    signature_path: Optional[str] = None,
    subject_columns: Optional[List[dict]] = None,
) -> bytes:
    """Generate a Banner/Poster-Format Consolidated Result Gazette PDF with Individual Subject Columns & Official Seal."""
    buf = io.BytesIO()
    pagesize = landscape(A4)
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=11 * mm,
        rightMargin=11 * mm,
        topMargin=10 * mm,
        bottomMargin=11 * mm,
    )
    styles = getSampleStyleSheet()
    kicker_style = ParagraphStyle("OResKick", parent=styles["Normal"], textColor=GOLD, fontSize=8.5, fontName="Helvetica-Bold", spaceAfter=1)
    title_style = ParagraphStyle("OResTit", parent=styles["Heading1"], textColor=colors.white, fontSize=16, spaceAfter=2, leading=19)
    sub_style = ParagraphStyle("OResSub", parent=styles["Normal"], textColor=colors.HexColor("#E2E8F0"), fontSize=8.5, spaceAfter=1)
    cell_style = ParagraphStyle("OResCell", parent=styles["Normal"], fontSize=7.5, leading=9.5, textColor=SLATE)
    cell_bold = ParagraphStyle("OResCellB", parent=styles["Normal"], fontSize=7.5, leading=9.5, textColor=NAVY, fontName="Helvetica-Bold")
    cell_center = ParagraphStyle("OResCellC", parent=styles["Normal"], fontSize=7.5, leading=9.5, textColor=SLATE, alignment=TA_CENTER)
    hdr_style = ParagraphStyle("OResHdr", parent=styles["Normal"], fontSize=7.3, leading=9, textColor=colors.white, fontName="Helvetica-Bold", alignment=TA_CENTER)

    story = []
    avail_w = pagesize[0] - 22 * mm
    resolved_logo = resolve_logo_path(logo_path)
    seal_img = RLImage(str(DEFAULT_SEAL_PATH), width=26 * mm, height=18 * mm) if DEFAULT_SEAL_PATH.exists() else ""
    logo_img = RLImage(str(resolved_logo), width=19 * mm, height=19 * mm) if resolved_logo else ""

    # Official Banner / Poster Top Card
    hdr_center = [
        Paragraph("OFFICIAL ACADEMIC EXAMINATION GAZETTE • POSTER RESULT SHEET", kicker_style),
        Paragraph(f"<b>{tuition_name}</b> — {title}", title_style),
        Paragraph(f"{tagline}  |  {subtitle}", sub_style),
    ]
    if logo_img and seal_img:
        hdr_tbl = Table([[logo_img, hdr_center, seal_img]], colWidths=[23 * mm, avail_w - 55 * mm, 32 * mm])
    elif logo_img:
        hdr_tbl = Table([[logo_img, hdr_center]], colWidths=[23 * mm, avail_w - 23 * mm])
    else:
        hdr_tbl = Table([[hdr_center]], colWidths=[avail_w])
    hdr_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("LINEBELOW", (0, 0), (-1, -1), 3.0, GOLD),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(hdr_tbl)
    story.append(Spacer(1, 3.5 * mm))

    total_candidates = len(entries)
    pass_cnt = sum(1 for e in entries if e.get("result_label", "PASS") != "FAIL")
    dist_cnt = sum(1 for e in entries if e.get("result_label") == "DISTINCTION")
    first_cnt = sum(1 for e in entries if e.get("result_label") == "FIRST CLASS")
    pass_pct = round((pass_cnt / total_candidates) * 100, 1) if total_candidates else 0.0
    top_entry = max(entries, key=lambda e: float(e.get("percentage", 0) or 0), default=None)
    top_pct = float(top_entry.get("percentage", 0) or 0) if top_entry else 0.0
    topper_lbl = f"{top_entry.get('student_name', '-')} ({top_pct:.1f}%)" if top_entry else "-"

    kpi_rows = [[
        Paragraph(f"<b>Appeared:</b> {total_candidates}", cell_center),
        Paragraph(f"<b>Passed:</b> <font color='#15803D'>{pass_cnt}</font>", cell_center),
        Paragraph(f"<b>Distinction:</b> {dist_cnt}", cell_center),
        Paragraph(f"<b>First Class:</b> {first_cnt}", cell_center),
        Paragraph(f"<b>Pass Rate:</b> {pass_pct}%", cell_center),
        Paragraph(f"<b>Topper:</b> <font color='#0A2463'>{topper_lbl}</font>", cell_center),
    ]]
    kpi_tbl = Table(kpi_rows, colWidths=[avail_w * 0.12, avail_w * 0.12, avail_w * 0.14, avail_w * 0.14, avail_w * 0.14, avail_w * 0.34])
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GOLD_LIGHT),
        ("BOX", (0, 0), (-1, -1), 1.0, GOLD),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 3.5 * mm))

    # Build individual subject columns dynamically
    resolved_subj_cols: List[dict] = list(subject_columns or [])
    if not resolved_subj_cols:
        seen_keys = set()
        for e in entries:
            s_map = e.get("subject_marks") or {}
            for k, v in s_map.items():
                if k not in seen_keys:
                    seen_keys.add(k)
                    lbl = v.get("header") or k if isinstance(v, dict) else str(k)
                    resolved_subj_cols.append({"key": k, "label": lbl})

    if resolved_subj_cols:
        # Cap individual columns cleanly so table always fits landscape A4 legibly
        n_sub = len(resolved_subj_cols)
        sl_w = 9 * mm
        code_w = 21 * mm
        name_w = 34 * mm
        cls_w = 20 * mm
        tot_w = 18 * mm
        pct_w = 14 * mm
        grd_w = 11 * mm
        rnk_w = 13 * mm
        res_w = 22 * mm
        fixed_w = sl_w + code_w + name_w + cls_w + tot_w + pct_w + grd_w + rnk_w + res_w
        rem_w = max(avail_w - fixed_w, 40 * mm)
        sub_col_w = rem_w / max(1, n_sub)

        headers = (
            ["Sl.", "Reg. No.", "Student Name", "Class"]
            + [c["label"] for c in resolved_subj_cols]
            + ["Total", "%", "Grd", "Rank", "Result"]
        )
        col_widths = [sl_w, code_w, name_w, cls_w] + [sub_col_w] * n_sub + [tot_w, pct_w, grd_w, rnk_w, res_w]

        tbl_rows = [[Paragraph(str(h), hdr_style) for h in headers]]
        for idx, e in enumerate(entries, start=1):
            res_lbl = str(e.get("result_label", "PASS"))
            res_color = "#B91C1C" if res_lbl == "FAIL" else "#15803D"
            rank_txt = f"#{e['rank']}" if e.get("rank") else "-"
            s_map = e.get("subject_marks") or {}
            subj_cells = []
            for sc in resolved_subj_cols:
                val = s_map.get(sc["key"])
                if isinstance(val, dict):
                    obt_v = val.get("obtained")
                    mx_v = val.get("max")
                    failed_sub = val.get("fail", False)
                    txt = f"{obt_v:g}/{mx_v:g}" if (obt_v is not None and mx_v) else (str(obt_v) if obt_v is not None else "-")
                    if failed_sub:
                        subj_cells.append(Paragraph(f"<font color='#B91C1C'><b>{txt}</b></font>", cell_center))
                    else:
                        subj_cells.append(Paragraph(f"<b>{txt}</b>", cell_center))
                elif val is not None:
                    subj_cells.append(Paragraph(f"<b>{val}</b>", cell_center))
                else:
                    subj_cells.append(Paragraph("-", cell_center))

            row_cells = (
                [
                    Paragraph(str(idx), cell_center),
                    Paragraph(f"<b>{e.get('student_code', '-')}</b>", cell_bold),
                    Paragraph(str(e.get("student_name", "-")), cell_bold),
                    Paragraph(str(e.get("class_name", "-")), cell_style),
                ]
                + subj_cells
                + [
                    Paragraph(f"<b>{e.get('total_obtained', 0):g}/{e.get('total_max', 0):g}</b>", cell_center),
                    Paragraph(f"<b>{float(e.get('percentage', 0)):.1f}%</b>", cell_center),
                    Paragraph(f"<b>{e.get('grade', '-')}</b>", cell_center),
                    Paragraph(rank_txt, cell_center),
                    Paragraph(f"<font color='{res_color}'><b>{res_lbl}</b></font>", cell_center),
                ]
            )
            tbl_rows.append(row_cells)
    else:
        headers = ["Sl.", "Reg. No.", "Student Name", "Class", "Examination", "Subject-Wise Marks", "Total", "%", "Grade", "Rank", "Result Status"]
        weights = [0.04, 0.08, 0.13, 0.09, 0.11, 0.25, 0.08, 0.06, 0.05, 0.05, 0.06]
        col_widths = [avail_w * w for w in weights]
        tbl_rows = [[Paragraph(h, hdr_style) for h in headers]]
        for idx, e in enumerate(entries, start=1):
            res_lbl = str(e.get("result_label", "PASS"))
            res_color = "#B91C1C" if res_lbl == "FAIL" else "#15803D"
            rank_txt = f"#{e['rank']}/{e['total_in_class']}" if e.get("rank") else "-"
            tbl_rows.append([
                Paragraph(str(idx), cell_center),
                Paragraph(f"<b>{e.get('student_code', '-')}</b>", cell_bold),
                Paragraph(str(e.get("student_name", "-")), cell_bold),
                Paragraph(str(e.get("class_name", "-")), cell_style),
                Paragraph(str(e.get("exam_name", "-")), cell_style),
                Paragraph(str(e.get("subjects_summary", "-")), cell_style),
                Paragraph(f"<b>{e.get('total_obtained', 0):g}/{e.get('total_max', 0):g}</b>", cell_center),
                Paragraph(f"{float(e.get('percentage', 0)):.2f}%", cell_center),
                Paragraph(f"<b>{e.get('grade', '-')}</b>", cell_center),
                Paragraph(rank_txt, cell_center),
                Paragraph(f"<font color='{res_color}'><b>{res_lbl}</b></font>", cell_center),
            ])

    if len(tbl_rows) == 1:
        tbl_rows.append([Paragraph("No student examination results available for selected filter.", cell_style)] + [Paragraph("", cell_style)] * (len(headers) - 1))

    res_tbl = Table(tbl_rows, colWidths=col_widths, repeatRows=1)
    res_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("LINEBELOW", (0, 0), (-1, 0), 1.8, GOLD),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BLUE]),
        ("GRID", (0, 0), (-1, -1), 0.55, colors.HexColor("#94A3B8")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(res_tbl)
    story.append(Spacer(1, 5 * mm))
    story.append(
        _build_digital_sig_flowable(
            styles,
            title=title,
            director_name=director_name,
            director_designation=director_designation,
            signature_path=signature_path,
            avail_w=avail_w,
        )
    )
    doc.build(story)
    return buf.getvalue()


def generate_branded_table_pdf(
    *,
    title: str,
    subtitle: str,
    headers: List[str],
    rows: List[List[Any]],
    logo_path: Optional[str] = None,
    tuition_name: str = "AK TUITION",
    tagline: str = "Learn • Practise • Achieve",
    landscape_mode: bool = False,
    footer_note: str = "",
    director_name: str = "G. Akash, B.E.",
    director_designation: str = "Director, AK Tuition",
    signature_path: Optional[str] = None,
) -> bytes:
    buf = io.BytesIO()
    pagesize = landscape(A4) if landscape_mode else A4
    doc = SimpleDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("AKTitle", parent=styles["Heading1"], textColor=NAVY, fontSize=16, spaceAfter=2, alignment=TA_LEFT)
    sub_style = ParagraphStyle("AKSub", parent=styles["Normal"], textColor=ROYAL, fontSize=9.5, spaceAfter=4, alignment=TA_LEFT)
    cell_style = ParagraphStyle("AKCell", parent=styles["Normal"], fontSize=8.5, leading=10.5, textColor=SLATE)
    hdr_style = ParagraphStyle("AKHdr", parent=styles["Normal"], fontSize=8.5, leading=10.5, textColor=colors.white, fontName="Helvetica-Bold")

    story = []
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        logo_img = RLImage(str(resolved_logo), width=18 * mm, height=18 * mm)
        header_tbl = Table(
            [[logo_img, [Paragraph(f"<b>{tuition_name}</b> — {tagline}", sub_style), Paragraph(title, title_style), Paragraph(subtitle, cell_style)]]],
            colWidths=[22 * mm, pagesize[0] - 54 * mm],
        )
        header_tbl.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LINEBELOW", (0, 0), (-1, -1), 1.5, GOLD),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
        ]))
        story.append(header_tbl)
    else:
        story.append(Paragraph(f"<b>{tuition_name}</b>", sub_style))
        story.append(Paragraph(title, title_style))
        story.append(Paragraph(subtitle, cell_style))

    story.append(Spacer(1, 8 * mm))

    formatted_rows = [[Paragraph(str(h), hdr_style) for h in headers]]
    for r in rows:
        formatted_rows.append([Paragraph(str(val if val is not None else "-"), cell_style) for val in r])
    if len(formatted_rows) == 1:
        formatted_rows.append([Paragraph("No records found for selected filters.", cell_style)] + [Paragraph("", cell_style)] * (len(headers) - 1))

    avail_w = pagesize[0] - 32 * mm
    col_w = [avail_w / len(headers)] * len(headers)
    data_tbl = Table(formatted_rows, colWidths=col_w, repeatRows=1)
    data_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_BLUE]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(data_tbl)

    if footer_note:
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph(footer_note, ParagraphStyle("AKFoot", parent=styles["Normal"], fontSize=8.5, textColor=MUTED)))

    story.append(Spacer(1, 8 * mm))
    story.append(
        _build_digital_sig_flowable(
            styles,
            title=title,
            director_name=director_name,
            director_designation=director_designation,
            signature_path=signature_path,
            avail_w=avail_w,
        )
    )

    doc.build(story)
    return buf.getvalue()


def generate_fee_receipt_pdf(
    *,
    tuition_name: str,
    tagline: str,
    address: str,
    phone: str,
    logo_path: Optional[str],
    receipt_number: str,
    payment_date: str,
    student_name: str,
    student_code: str,
    class_name: str,
    parent_name: str,
    payment_mode: str,
    reference_number: str,
    amount_paid: float,
    total_fees: float,
    total_paid_to_date: float,
    pending_amount: float,
    remarks: str,
) -> bytes:
    buf = io.BytesIO()
    width, height = A4
    c = canvas.Canvas(buf, pagesize=A4)

    c.setFillColor(colors.white)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    c.setStrokeColor(NAVY)
    c.setLineWidth(2.5)
    c.rect(18 * mm, height - 155 * mm, width - 36 * mm, 135 * mm, stroke=1, fill=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.rect(20 * mm, height - 153 * mm, width - 40 * mm, 131 * mm, stroke=1, fill=0)

    top_y = height - 26 * mm
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        c.drawImage(str(resolved_logo), 25 * mm, top_y - 20 * mm, width=20 * mm, height=20 * mm, mask="auto", preserveAspectRatio=True)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(50 * mm, top_y - 5 * mm, tuition_name)
    c.setFillColor(ROYAL)
    c.setFont("Helvetica", 9)
    c.drawString(50 * mm, top_y - 11 * mm, f"{tagline}  |  {phone}")
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 8)
    c.drawString(50 * mm, top_y - 16 * mm, address)

    c.setFillColor(NAVY)
    c.roundRect(width - 72 * mm, top_y - 16 * mm, 46 * mm, 12 * mm, 3, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(width - 49 * mm, top_y - 11.5 * mm, "OFFICIAL FEE RECEIPT")

    c.setStrokeColor(GOLD)
    c.line(24 * mm, top_y - 24 * mm, width - 24 * mm, top_y - 24 * mm)

    y = top_y - 34 * mm
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(26 * mm, y, f"Receipt No: {receipt_number}")
    c.drawRightString(width - 26 * mm, y, f"Payment Date: {payment_date}")

    y -= 10 * mm
    c.setFillColor(LIGHT_BLUE)
    c.roundRect(24 * mm, y - 24 * mm, width - 48 * mm, 26 * mm, 3, fill=1, stroke=0)
    c.setFillColor(SLATE)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(28 * mm, y - 7 * mm, f"Student Name: {student_name} ({student_code})")
    c.drawString(28 * mm, y - 15 * mm, f"Class: {class_name}")
    c.drawString(28 * mm, y - 22 * mm, f"Parent / Guardian: {parent_name}")

    c.drawString(120 * mm, y - 7 * mm, f"Payment Mode: {payment_mode}")
    c.drawString(120 * mm, y - 15 * mm, f"Reference: {reference_number or 'N/A'}")
    c.drawString(120 * mm, y - 22 * mm, f"Remarks: {(remarks or '-')[:28]}")

    y -= 38 * mm
    summary_tbl = Table(
        [
            ["Total Annual Fee", "Amount Paid Now", "Total Paid To Date", "Pending Balance"],
            [f"Rs. {total_fees:,.2f}", f"Rs. {amount_paid:,.2f}", f"Rs. {total_paid_to_date:,.2f}", f"Rs. {pending_amount:,.2f}"],
        ],
        colWidths=[40 * mm, 40 * mm, 41 * mm, 41 * mm],
    )
    summary_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.7, ROYAL),
        ("BACKGROUND", (1, 1), (1, 1), GOLD_LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    summary_tbl.wrapOn(c, width - 48 * mm, 30 * mm)
    summary_tbl.drawOn(c, 24 * mm, y - 14 * mm)

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawString(26 * mm, height - 148 * mm, "System-generated receipt from AKTP PORTAL. Valid without physical stamp.")
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawRightString(width - 26 * mm, height - 148 * mm, "Authorized Signatory — AK Tuition")

    c.showPage()
    c.save()
    return buf.getvalue()


def generate_salary_slip_pdf(
    *,
    tuition_name: str,
    tagline: str,
    address: str,
    phone: str,
    logo_path: Optional[str],
    slip_number: str,
    month_label: str,
    paid_date: str,
    teacher_name: str,
    teacher_code: str,
    bank_account_holder: str,
    bank_name: str,
    bank_account_number: str,
    bank_ifsc: str,
    upi_id: str,
    base_salary: float,
    bonus: float,
    deductions: float,
    net_amount: float,
    payment_mode: str,
    transaction_reference: str,
    remarks: str,
    director_name: str = "G. Akash, B.E.",
    director_designation: str = "Director, AK Tuition",
) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    c.setStrokeColor(NAVY)
    c.setLineWidth(2)
    c.rect(18 * mm, height - 165 * mm, width - 36 * mm, 145 * mm)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.9)
    c.rect(20 * mm, height - 163 * mm, width - 40 * mm, 141 * mm)

    top_y = height - 32 * mm
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        c.drawImage(str(resolved_logo), 24 * mm, top_y - 16 * mm, width=20 * mm, height=20 * mm, mask="auto", preserveAspectRatio=True)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(48 * mm, top_y - 5 * mm, tuition_name)
    c.setFillColor(ROYAL)
    c.setFont("Helvetica", 9)
    c.drawString(48 * mm, top_y - 11 * mm, f"{tagline}  |  {phone}")
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 8)
    c.drawString(48 * mm, top_y - 16 * mm, address)

    c.setFillColor(NAVY)
    c.roundRect(width - 76 * mm, top_y - 16 * mm, 50 * mm, 12 * mm, 2, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawCentredString(width - 51 * mm, top_y - 11.5 * mm, "FACULTY SALARY SLIP")

    c.setStrokeColor(GOLD)
    c.line(24 * mm, top_y - 24 * mm, width - 24 * mm, top_y - 24 * mm)

    y = top_y - 33 * mm
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(26 * mm, y, f"Slip No: {slip_number}   |   Month: {month_label}")
    c.drawRightString(width - 26 * mm, y, f"Paid Date: {paid_date}")

    y -= 9 * mm
    c.setFillColor(LIGHT_BLUE)
    c.roundRect(24 * mm, y - 26 * mm, width - 48 * mm, 28 * mm, 2, fill=1, stroke=0)
    c.setFillColor(SLATE)
    c.setFont("Helvetica-Bold", 8.8)
    c.drawString(28 * mm, y - 7 * mm, f"Faculty Name: {teacher_name} ({teacher_code})")
    c.drawString(28 * mm, y - 14 * mm, f"Bank / Holder: {bank_name or '-'} / {bank_account_holder or teacher_name}")
    c.drawString(28 * mm, y - 21 * mm, f"Account / IFSC: {bank_account_number or '-'} ({bank_ifsc or '-'})")

    c.drawString(120 * mm, y - 7 * mm, f"Payment Mode: {payment_mode}")
    c.drawString(120 * mm, y - 14 * mm, f"UPI ID: {upi_id or '-'}")
    c.drawString(120 * mm, y - 21 * mm, f"UTR / Ref: {(transaction_reference or 'PORTAL-VERIFIED')[:24]}")

    y -= 42 * mm
    summary_tbl = Table(
        [
            ["Base Salary", "Bonus / Allowance", "Deductions", "Net Salary Paid"],
            [f"Rs. {base_salary:,.2f}", f"Rs. {bonus:,.2f}", f"Rs. {deductions:,.2f}", f"Rs. {net_amount:,.2f}"],
        ],
        colWidths=[40 * mm, 41 * mm, 39 * mm, 42 * mm],
    )
    summary_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.7, ROYAL),
        ("BACKGROUND", (3, 1), (3, 1), GOLD_LIGHT),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    summary_tbl.wrapOn(c, width - 48 * mm, 30 * mm)
    summary_tbl.drawOn(c, 24 * mm, y - 14 * mm)

    if remarks:
        c.setFillColor(SLATE)
        c.setFont("Helvetica", 8)
        c.drawString(26 * mm, y - 24 * mm, f"Remarks: {remarks[:95]}")

    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8)
    c.drawString(26 * mm, height - 157 * mm, "Digitally issued & verified salary slip from AKTP PORTAL.")
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawRightString(width - 26 * mm, height - 157 * mm, f"{director_name} — {director_designation}")

    c.showPage()
    c.save()
    return buf.getvalue()


def _draw_shape_token(d: Drawing, shape: str, cx: float, cy: float, r: float, fill_hex: str = "#2563EB") -> None:
    fill = colors.HexColor(fill_hex)
    st = shape.lower()
    if st in {"circle", "ball", "dot", "apple"}:
        d.add(Circle(cx, cy, r, fillColor=fill, strokeColor=NAVY, strokeWidth=0.8))
    elif st in {"square", "box", "block"}:
        d.add(Rect(cx - r, cy - r, r * 2, r * 2, fillColor=fill, strokeColor=NAVY, strokeWidth=0.8))
    elif st in {"rectangle", "rect"}:
        d.add(Rect(cx - r * 1.4, cy - r * 0.85, r * 2.8, r * 1.7, fillColor=fill, strokeColor=NAVY, strokeWidth=0.8))
    elif st in {"triangle", "cone"}:
        d.add(Polygon([cx - r, cy - r * 0.85, cx + r, cy - r * 0.85, cx, cy + r], fillColor=fill, strokeColor=NAVY, strokeWidth=0.8))
    else:  # star
        pts = []
        for k in range(10):
            ang = math.radians(90 + k * 36)
            rad = r if k % 2 == 0 else r * 0.44
            pts.extend([cx + rad * math.cos(ang), cy + rad * math.sin(ang)])
        d.add(Polygon(pts, fillColor=GOLD, strokeColor=NAVY, strokeWidth=0.7))


def _build_question_diagram_drawing(spec: Optional[dict]) -> Optional[Drawing]:
    if not isinstance(spec, dict) or not spec.get("kind"):
        return None
    kind = str(spec.get("kind", "")).lower()
    w, h = 240, 68
    d = Drawing(w, h)
    d.add(Rect(1, 1, w - 2, h - 2, fillColor=colors.HexColor("#F8FAFC"), strokeColor=colors.HexColor("#CBD5E1"), strokeWidth=0.6))

    if kind == "count_shapes":
        shape = str(spec.get("shape", "star"))
        left_n = max(1, min(8, int(spec.get("left_count", 3) or 3)))
        right_n = max(0, min(8, int(spec.get("right_count", 0) or 0)))
        op = str(spec.get("operator", "+" if right_n else "none")).strip()
        color_hex = str(spec.get("color", "#2563EB"))
        x = 16
        for i in range(left_n):
            row_y = 46 if (i < 4 and left_n > 4) else (22 if left_n > 4 else 34)
            col_i = i % 4 if left_n > 4 else i
            _draw_shape_token(d, shape, 16 + col_i * 22, row_y, 7.5, color_hex)
            x = max(x, 16 + col_i * 22 + 18)
        if right_n > 0 and op != "none":
            d.add(String(x + 4, 30, op, fontName="Helvetica-Bold", fontSize=14, fillColor=NAVY))
            x += 22
            for j in range(right_n):
                row_y = 46 if (j < 4 and right_n > 4) else (22 if right_n > 4 else 34)
                col_j = j % 4 if right_n > 4 else j
                _draw_shape_token(d, shape, x + col_j * 22, row_y, 7.5, "#16A34A")
        return d

    if kind == "identify_shapes":
        shapes = spec.get("shapes") or ["circle", "triangle", "square", "rectangle"]
        palette = ["#2563EB", "#EA580C", "#16A34A", "#9333EA"]
        for i, sh in enumerate(shapes[:4]):
            cx = 32 + i * 56
            _draw_shape_token(d, str(sh), cx, 39, 11, palette[i % len(palette)])
            d.add(String(cx - 4, 10, f"({chr(65 + i)})", fontName="Helvetica-Bold", fontSize=8.5, fillColor=NAVY))
        return d

    if kind == "clock":
        hour = int(spec.get("hour", 3) or 3) % 12
        minute = int(spec.get("minute", 0) or 0) % 60
        cx, cy, rad = 46, 34, 26
        d.add(Circle(cx, cy, rad, fillColor=colors.white, strokeColor=NAVY, strokeWidth=1.4))
        for num in range(1, 13):
            ang = math.radians(90 - num * 30)
            tx = cx + (rad - 6) * math.cos(ang)
            ty = cy + (rad - 6) * math.sin(ang) - 2.5
            d.add(String(tx - (3 if num >= 10 else 1.5), ty, str(num), fontName="Helvetica-Bold", fontSize=6.5, fillColor=SLATE))
        min_ang = math.radians(90 - minute * 6)
        hr_ang = math.radians(90 - (hour + minute / 60.0) * 30)
        d.add(Line(cx, cy, cx + 17 * math.cos(min_ang), cy + 17 * math.sin(min_ang), strokeColor=ROYAL, strokeWidth=1.4))
        d.add(Line(cx, cy, cx + 11 * math.cos(hr_ang), cy + 11 * math.sin(hr_ang), strokeColor=MAROON, strokeWidth=2.0))
        d.add(Circle(cx, cy, 2, fillColor=NAVY))
        d.add(String(92, 32, "Read the Clock Hands -> Time: _____ : _____", fontName="Helvetica-Bold", fontSize=9, fillColor=NAVY))
        return d

    if kind == "number_line":
        start = int(spec.get("start", 0) or 0)
        end = int(spec.get("end", 10) or 10)
        span = max(2, end - start)
        x0, x1, ly = 18, 222, 24
        d.add(Line(x0, ly, x1, ly, strokeColor=NAVY, strokeWidth=1.2))
        step = (x1 - x0) / span
        for i in range(span + 1):
            tx = x0 + i * step
            d.add(Line(tx, ly - 4, tx, ly + 4, strokeColor=NAVY, strokeWidth=1.0))
            d.add(String(tx - 2.5, ly - 13, str(start + i), fontName="Helvetica-Bold", fontSize=7, fillColor=SLATE))
        jf = int(spec.get("jump_from", start) or start) - start
        jt = int(spec.get("jump_to", min(end, start + 3)) or start + 3) - start
        jx1 = x0 + jf * step
        jx2 = x0 + jt * step
        mid_x = (jx1 + jx2) / 2.0
        d.add(Line(jx1, ly + 4, mid_x, ly + 26, strokeColor=MAROON, strokeWidth=1.3))
        d.add(Line(mid_x, ly + 26, jx2, ly + 4, strokeColor=MAROON, strokeWidth=1.3))
        return d

    if kind == "fractions":
        total_p = max(2, min(8, int(spec.get("total_parts", 4) or 4)))
        shaded_p = max(1, min(total_p, int(spec.get("shaded_parts", 2) or 2)))
        bx, by, bw, bh = 24, 22, 160, 26
        pw = bw / total_p
        for i in range(total_p):
            fill = colors.HexColor("#93C5FD") if i < shaded_p else colors.white
            d.add(Rect(bx + i * pw, by, pw, bh, fillColor=fill, strokeColor=NAVY, strokeWidth=1.0))
        d.add(String(196, 31, f"= ____ / {total_p}", fontName="Helvetica-Bold", fontSize=9, fillColor=NAVY))
        return d

    if kind == "geometry":
        labels = spec.get("labels") or ["Height = 3 cm", "Base = 4 cm", "Hypotenuse = ?"]
        d.add(Polygon([28, 14, 108, 14, 28, 54], fillColor=colors.HexColor("#EFF6FF"), strokeColor=NAVY, strokeWidth=1.3))
        d.add(Rect(28, 14, 7, 7, fillColor=None, strokeColor=NAVY, strokeWidth=0.8))
        d.add(String(118, 44, str(labels[0] if len(labels) > 0 else ""), fontName="Helvetica-Bold", fontSize=8, fillColor=NAVY))
        d.add(String(118, 30, str(labels[1] if len(labels) > 1 else ""), fontName="Helvetica-Bold", fontSize=8, fillColor=SLATE))
        d.add(String(118, 16, str(labels[2] if len(labels) > 2 else ""), fontName="Helvetica-Bold", fontSize=8, fillColor=MAROON))
        return d

    if kind == "match_pictures":
        left_sh = spec.get("left_shapes") or ["circle", "star", "triangle"]
        right_lbls = spec.get("right_labels") or ["Star", "Triangle", "Circle"]
        cols = ["#2563EB", "#F59E0B", "#EA580C"]
        for i, sh in enumerate(left_sh[:3]):
            ry = 50 - i * 19
            _draw_shape_token(d, str(sh), 36, ry, 7, cols[i % len(cols)])
            d.add(Circle(54, ry, 2, fillColor=NAVY))
            lbl = right_lbls[i] if i < len(right_lbls) else ""
            d.add(Circle(164, ry, 2, fillColor=NAVY))
            d.add(String(172, ry - 3, str(lbl), fontName="Helvetica-Bold", fontSize=8.5, fillColor=NAVY))
        return d

    if kind == "count_and_circle":
        cnt = max(1, min(9, int(spec.get("count", 5) or 5)))
        sh = str(spec.get("shape", "apple"))
        col = str(spec.get("color", "#DC2626"))
        for i in range(cnt):
            r_y = 46 if (i < 5 and cnt > 5) else (22 if cnt > 5 else 34)
            c_i = i % 5 if cnt > 5 else i
            _draw_shape_token(d, sh, 22 + c_i * 25, r_y, 7.5, col)
        d.add(Rect(172, 16, 48, 36, fillColor=colors.white, strokeColor=NAVY, strokeWidth=1.2))
        d.add(String(178, 55, "Write Count:", fontName="Helvetica-Bold", fontSize=7, fillColor=NAVY))
        return d

    if kind == "trace_pattern":
        tokens = spec.get("tokens") or ["A", "B", "C", "1", "2"]
        d.add(String(14, 52, "Trace & Write Below (UKG / LKG Activity):", fontName="Helvetica-Bold", fontSize=7.5, fillColor=NAVY))
        for i, tok in enumerate(tokens[:5]):
            bx = 16 + i * 42
            d.add(Rect(bx, 12, 34, 34, fillColor=colors.white, strokeColor=colors.HexColor("#94A3B8"), strokeWidth=0.8))
            d.add(String(bx + 11, 22, str(tok), fontName="Helvetica-Bold", fontSize=16, fillColor=colors.HexColor("#CBD5E1")))
        return d

    if kind == "odd_one_out":
        items = spec.get("items") or ["circle", "circle", "star", "circle"]
        for i, sh in enumerate(items[:4]):
            cx = 34 + i * 54
            _draw_shape_token(d, str(sh), cx, 36, 10, "#2563EB" if sh == "circle" else "#F59E0B")
            d.add(String(cx - 5, 10, f"({chr(65 + i)})", fontName="Helvetica-Bold", fontSize=8, fillColor=NAVY))
        return d

    if kind == "fill_missing":
        seq = spec.get("sequence") or ["1", "___", "3", "___", "5"]
        for i, val in enumerate(seq[:5]):
            cx = 28 + i * 45
            d.add(Circle(cx, 35, 14, fillColor=GOLD_LIGHT if "_" in str(val) else LIGHT_BLUE, strokeColor=NAVY, strokeWidth=1.1))
            d.add(String(cx - (5 if len(str(val)) > 1 else 3), 31, str(val), fontName="Helvetica-Bold", fontSize=9.5, fillColor=NAVY))
            if i < len(seq[:5]) - 1:
                d.add(Line(cx + 14, 35, cx + 31, 35, strokeColor=NAVY, strokeWidth=1.0))
        return d

    return None


def _compute_qp_security_meta(
    *,
    paper_id: Optional[int],
    subject_name: str,
    subject_code: Optional[str],
    title: str,
    total_marks: float,
    watermark_text: Optional[str],
    submitted_at_str: Optional[str],
    downloaded_at_str: Optional[str],
    sent_at_str: Optional[str],
    confidential_mode: bool,
    partner_college_name: Optional[str],
    verify_base_url: str,
) -> dict:
    qp_code = (subject_code or (f"AKQP-{paper_id}" if paper_id else "AKQP-DRAFT")).strip().upper()
    subj_raw = (subject_name or watermark_text or "AKTUITION").strip().upper()
    if "MATH" in subj_raw:
        subj_tok = "MATH"
    else:
        clean_words = [w for w in subj_raw.replace("-", " ").split() if len(w) >= 2]
        subj_tok = clean_words[0][:10] if clean_words else "AK"
    custom_wm = (watermark_text or "").strip().upper()[:26]
    if custom_wm and custom_wm not in {"AK • EXAM", "AKTUITION"} and custom_wm != subj_tok:
        wm_label = f"{subj_tok} • {custom_wm}"
    else:
        wm_label = custom_wm or subj_tok

    sub_stamp = (submitted_at_str or datetime.now().strftime("%d %b %Y %I:%M %p")).strip()
    sent_label = (sent_at_str or sub_stamp).strip()
    dl_stamp = (downloaded_at_str or datetime.now().strftime("%d %b %Y %I:%M %p")).strip()
    qp_sig = _doc_signature_hash(f"{qp_code}|{title}|{total_marks}")
    qr_url = f"{verify_base_url}?qp={paper_id or 0}&code={qp_sig}"
    return {
        "qp_code": qp_code,
        "subj_tok": subj_tok,
        "custom_wm": custom_wm,
        "wm_label": wm_label,
        "sub_stamp": sub_stamp,
        "sent_label": sent_label,
        "dl_stamp": dl_stamp,
        "qp_sig": qp_sig,
        "qr_url": qr_url,
        "confidential_mode": confidential_mode,
        "partner_college_name": partner_college_name,
    }


def _draw_qp_security_overlay(canvas_obj, *, page_num: int, page_w: float, page_h: float, meta: dict) -> None:
    """Draw diagonal custom + subject watermarks, Sent/Download timestamps, QR & fairness confidentiality footer."""
    wm_label = meta["wm_label"]
    sent_upper = meta["sent_label"].upper()
    dl_upper = meta["dl_stamp"].upper()
    partner_college_name = meta.get("partner_college_name")
    confidential_mode = meta.get("confidential_mode", False)
    qp_code = meta["qp_code"]
    qp_sig = meta["qp_sig"]
    qr_url = meta["qr_url"]

    canvas_obj.saveState()
    canvas_obj.translate(page_w / 2.0, page_h / 2.0)
    canvas_obj.rotate(38)
    wm_color = colors.Color(0.28, 0.33, 0.42)
    canvas_obj.setFillColor(wm_color)
    try:
        canvas_obj.setFillAlpha(0.15)
    except Exception:
        canvas_obj.setFillColor(colors.HexColor("#CBD5E1"))

    ak_subj_band = f"- AK - {wm_label} - AK - {wm_label} -"
    ak_custom_band = f"- CONFIDENTIAL - {meta['custom_wm'] or wm_label} - FAIR EXAM -"
    if partner_college_name:
        partner_tag = partner_college_name.strip().upper()[:24]
        sent_band = f"AK TUITION -> {partner_tag}  |  SENT: {sent_upper}"
        dl_band = f"REGISTERED DOWNLOAD: {dl_upper}"
    else:
        sent_band = f"AK TUITION • CONFIDENTIAL   SENT: {sent_upper}"
        dl_band = f"{'CONFIDENTIAL' if confidential_mode else 'AK PORTAL'}  •  DOWNLOADED: {dl_upper}"

    canvas_obj.setFont("Helvetica-Bold", 17)
    canvas_obj.drawCentredString(0, 96 * mm, ak_subj_band)

    canvas_obj.setFont("Helvetica-Bold", 13)
    canvas_obj.drawCentredString(0, 56 * mm, sent_band)

    canvas_obj.setFont("Helvetica-Bold", 17)
    canvas_obj.drawCentredString(0, 18 * mm, ak_custom_band)

    canvas_obj.setFont("Helvetica-Bold", 17)
    canvas_obj.drawCentredString(0, -20 * mm, ak_subj_band)

    canvas_obj.setFont("Helvetica-Bold", 13)
    canvas_obj.drawCentredString(0, -58 * mm, dl_band)

    canvas_obj.setFont("Helvetica-Bold", 17)
    canvas_obj.drawCentredString(0, -96 * mm, ak_custom_band)
    canvas_obj.restoreState()

    # Crisp QR Code & Fairness / Sent-Download Footer
    canvas_obj.saveState()
    qr_widget = QrCodeWidget(qr_url)
    qbounds = qr_widget.getBounds()
    qw = qbounds[2] - qbounds[0]
    qh = qbounds[3] - qbounds[1]
    qr_size = 14.5 * mm
    d = Drawing(qr_size, qr_size, transform=[qr_size / qw, 0, 0, qr_size / qh, 0, 0])
    d.add(qr_widget)
    renderPDF.draw(d, canvas_obj, page_w - 30.5 * mm, 6.5 * mm)

    canvas_obj.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas_obj.setLineWidth(0.6)
    canvas_obj.line(16 * mm, 22 * mm, page_w - 33 * mm, 22 * mm)
    canvas_obj.setFillColor(SLATE)
    canvas_obj.setFont("Times-Roman", 8.5)
    canvas_obj.drawCentredString(page_w / 2.0, 16.5 * mm, f"— Page {page_num} —")
    canvas_obj.setFillColor(MUTED)
    canvas_obj.setFont("Helvetica", 6.8)
    if partner_college_name:
        canvas_obj.drawString(16 * mm, 11.8 * mm, f"AK Tuition -> {partner_college_name[:34]}  |  Ref: {qp_code}-{qp_sig}  |  Watermark: {wm_label[:24]}")
        canvas_obj.drawString(16 * mm, 7.6 * mm, f"FAIR EXAM CONFIDENTIAL  |  Sent: {meta['sent_label']}  |  Downloaded: {meta['dl_stamp']}")
    else:
        canvas_obj.drawString(16 * mm, 11.8 * mm, f"AK Tuition Verified Paper  |  Ref: {qp_code}-{qp_sig}  |  Watermark: {wm_label[:26]}")
        canvas_obj.drawString(16 * mm, 7.6 * mm, f"CONFIDENTIAL • Sent: {meta['sent_label']}  |  Downloaded: {meta['dl_stamp']}  |  Scan QR to verify")
    canvas_obj.restoreState()


def stamp_uploaded_pdf_with_watermark(
    raw_pdf_bytes: bytes,
    *,
    watermark_text: Optional[str] = None,
    subject_name: str = "",
    subject_code: Optional[str] = None,
    title: str = "Question Paper",
    total_marks: float = 50,
    paper_id: Optional[int] = None,
    submitted_at_str: Optional[str] = None,
    downloaded_at_str: Optional[str] = None,
    sent_at_str: Optional[str] = None,
    confidential_mode: bool = False,
    partner_college_name: Optional[str] = None,
    verify_base_url: str = "https://aktp-portal.netlify.app/verify",
) -> bytes:
    """Stamp custom watermark, Sent time, Download time, QR & confidentiality footer on every page of an uploaded PDF."""
    try:
        from pypdf import PdfReader, PdfWriter

        reader = PdfReader(io.BytesIO(raw_pdf_bytes))
        if len(reader.pages) == 0:
            return raw_pdf_bytes
        meta = _compute_qp_security_meta(
            paper_id=paper_id,
            subject_name=subject_name,
            subject_code=subject_code,
            title=title,
            total_marks=total_marks,
            watermark_text=watermark_text,
            submitted_at_str=submitted_at_str,
            downloaded_at_str=downloaded_at_str,
            sent_at_str=sent_at_str,
            confidential_mode=confidential_mode,
            partner_college_name=partner_college_name,
            verify_base_url=verify_base_url,
        )
        writer = PdfWriter()
        for page_num, src_page in enumerate(reader.pages, start=1):
            page = writer.add_page(src_page)
            pw = float(page.mediabox.width) or A4[0]
            ph = float(page.mediabox.height) or A4[1]
            ov_buf = io.BytesIO()
            c = canvas.Canvas(ov_buf, pagesize=(pw, ph))
            _draw_qp_security_overlay(c, page_num=page_num, page_w=pw, page_h=ph, meta=meta)
            c.save()
            ov_reader = PdfReader(io.BytesIO(ov_buf.getvalue()))
            page.merge_page(ov_reader.pages[0])
        out_buf = io.BytesIO()
        writer.write(out_buf)
        return out_buf.getvalue()
    except Exception:
        return raw_pdf_bytes


def generate_uploaded_image_question_paper_pdf(
    img_bytes: bytes,
    *,
    tuition_name: str,
    logo_path: Optional[str],
    title: str,
    class_name: str,
    subject_name: str,
    duration_minutes: int,
    total_marks: float,
    director_name: str = "G. Akash, B.E.",
    watermark_text: Optional[str] = None,
    paper_id: Optional[int] = None,
    submitted_at_str: Optional[str] = None,
    exam_name: Optional[str] = None,
    confidential_mode: bool = False,
    downloaded_at_str: Optional[str] = None,
    verify_base_url: str = "https://aktp-portal.netlify.app/verify",
    subject_code: Optional[str] = None,
    partner_college_name: Optional[str] = None,
    sent_at_str: Optional[str] = None,
) -> bytes:
    """Wrap an uploaded Question Paper image into an A4 AK Tuition PDF stamped with watermarks & Sent/DL timestamps."""
    from PIL import Image as PILImage
    from reportlab.lib.utils import ImageReader

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    pw, ph = A4

    meta = _compute_qp_security_meta(
        paper_id=paper_id,
        subject_name=subject_name,
        subject_code=subject_code,
        title=title,
        total_marks=total_marks,
        watermark_text=watermark_text,
        submitted_at_str=submitted_at_str,
        downloaded_at_str=downloaded_at_str,
        sent_at_str=sent_at_str,
        confidential_mode=confidential_mode,
        partner_college_name=partner_college_name,
        verify_base_url=verify_base_url,
    )

    # Top AK Tuition Header Bar
    c.setFillColor(NAVY)
    c.rect(14 * mm, ph - 34 * mm, pw - 28 * mm, 20 * mm, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(pw / 2.0, ph - 20.5 * mm, f"{tuition_name.upper()} — OFFICIAL QUESTION PAPER")
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.8)
    c.drawCentredString(
        pw / 2.0,
        ph - 26.2 * mm,
        f"{class_name} | {subject_name} ({meta['qp_code']}) | {exam_name or title}",
    )
    c.setFont("Helvetica", 7.8)
    c.drawCentredString(
        pw / 2.0,
        ph - 31.2 * mm,
        f"Duration: {duration_minutes} Mins | Max Marks: {int(total_marks) if float(total_marks).is_integer() else total_marks} | Sent: {meta['sent_label']} | DL: {meta['dl_stamp']}",
    )

    # Render uploaded image centered cleanly in page body
    pil_img = PILImage.open(io.BytesIO(img_bytes))
    if pil_img.mode not in ("RGB", "RGBA"):
        pil_img = pil_img.convert("RGB")
    elif pil_img.mode == "RGBA":
        bg = PILImage.new("RGB", pil_img.size, (255, 255, 255))
        bg.paste(pil_img, mask=pil_img.split()[3])
        pil_img = bg
    norm_buf = io.BytesIO()
    pil_img.save(norm_buf, format="PNG")
    norm_buf.seek(0)
    iw, ih = pil_img.size

    box_w = pw - 28 * mm
    box_h = ph - 64 * mm
    scale = min(box_w / max(iw, 1), box_h / max(ih, 1))
    draw_w = iw * scale
    draw_h = ih * scale
    draw_x = (pw - draw_w) / 2.0
    draw_y = 26 * mm + (box_h - draw_h) / 2.0
    c.drawImage(ImageReader(norm_buf), draw_x, draw_y, width=draw_w, height=draw_h, preserveAspectRatio=True)

    _draw_qp_security_overlay(c, page_num=1, page_w=pw, page_h=ph, meta=meta)
    c.showPage()
    c.save()
    return buf.getvalue()


def generate_question_paper_pdf(
    *,
    tuition_name: str,
    logo_path: Optional[str],
    title: str,
    class_name: str,
    subject_name: str,
    duration_minutes: int,
    total_marks: float,
    instructions: str,
    evaluation_scheme: str,
    questions: List[dict],
    director_name: str = "G. Akash, B.E.",
    director_designation: str = "Director, AK Tuition",
    signature_path: Optional[str] = None,
    watermark_text: Optional[str] = None,
    paper_id: Optional[int] = None,
    submitted_at_str: Optional[str] = None,
    exam_name: Optional[str] = None,
    confidential_mode: bool = False,
    downloaded_at_str: Optional[str] = None,
    verify_base_url: str = "https://aktp-portal.netlify.app/verify",
    subject_code: Optional[str] = None,
    partner_college_name: Optional[str] = None,
    sent_at_str: Optional[str] = None,
) -> bytes:
    """Generate a VTU/Board-style structured Question Paper PDF with 100% selectable vector text and light translucent diagonal watermarks."""
    import xml.sax.saxutils as xmlutils

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=25 * mm,
    )
    styles = getSampleStyleSheet()
    avail_w = A4[0] - 32 * mm
    qp_code = f"AKQP-{paper_id or 0}"
    code_badge = (subject_code or qp_code).strip().upper()

    scheme_style = ParagraphStyle(
        "QPScheme",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=12,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=2,
    )
    inst_style = ParagraphStyle(
        "QPInstTitle",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=12.5,
        leading=15,
        textColor=colors.black,
        alignment=TA_CENTER,
    )
    sub_style = ParagraphStyle(
        "QPSubjectTitle",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=11.5,
        leading=14,
        textColor=NAVY,
        alignment=TA_CENTER,
    )
    note_style = ParagraphStyle(
        "QPNote",
        parent=styles["Normal"],
        fontName="Times-Italic",
        fontSize=8.6,
        leading=11.5,
        textColor=colors.HexColor("#1E293B"),
        alignment=TA_LEFT,
    )
    q_cell_style = ParagraphStyle(
        "QPQuestionCell",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=9.8,
        leading=13.2,
        textColor=colors.black,
    )
    opt_cell_style = ParagraphStyle(
        "QPOptCell",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=9.2,
        leading=12.2,
        leftIndent=10,
        textColor=colors.HexColor("#1E293B"),
    )
    sec_row_style = ParagraphStyle(
        "QPSecRow",
        parent=styles["Normal"],
        fontName="Times-Bold",
        fontSize=9.8,
        leading=12.5,
        textColor=NAVY,
        alignment=TA_CENTER,
    )

    story = []

    # 1. Top Official Scheme Banner (clean selectable vector text)
    story.append(Paragraph(f"{xmlutils.escape(tuition_name.upper())} — OFFICIAL EXAMINATION SCHEME", scheme_style))
    story.append(Spacer(1, 1.5 * mm))

    # 2. Register No. 8-Digit Boxes (Left) + Paper/Subject Code & Logo (Right)
    reg_cells = [[Paragraph("<b>Reg. No.</b>", ParagraphStyle("RegLbl", parent=styles["Normal"], fontName="Times-Bold", fontSize=9))]]
    for _ in range(8):
        reg_cells[0].append("")
    reg_tbl = Table(reg_cells, colWidths=[16 * mm] + [7.5 * mm] * 8, rowHeights=[7 * mm])
    reg_tbl.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (1, 0), (-1, 0), 0.8, colors.black),
        ("INNERGRID", (1, 0), (-1, 0), 0.7, colors.black),
        ("LEFTPADDING", (0, 0), (0, 0), 0),
    ]))

    right_code_p = Paragraph(
        f"<b>{xmlutils.escape(code_badge)}</b><br/><font size='7.5' color='#475569'>Ref: {qp_code}</font>",
        ParagraphStyle("CodeRt", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=10, alignment=TA_RIGHT, leading=11),
    )
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        logo_img = RLImage(str(resolved_logo), width=13 * mm, height=13 * mm)
        hdr_row = Table([[reg_tbl, logo_img, right_code_p]], colWidths=[avail_w - 50 * mm, 16 * mm, 34 * mm])
    else:
        hdr_row = Table([[reg_tbl, right_code_p]], colWidths=[avail_w - 40 * mm, 40 * mm])
    hdr_row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(hdr_row)
    story.append(Spacer(1, 2.5 * mm))

    # 3. Centered Exam & Subject Heading (standard crisp Times text)
    exam_line = f"{class_name} — {(exam_name or title)}"
    story.append(Paragraph(xmlutils.escape(exam_line), inst_style))
    story.append(Paragraph(xmlutils.escape(f"{subject_name} ({title})"), sub_style))
    story.append(Spacer(1, 2 * mm))

    # 4. Time (left) / Submitted (center) / Max Marks (right) bar
    sub_stamp = (submitted_at_str or datetime.now().strftime("%d %b %Y %I:%M %p")).strip()
    meta_bar = Table(
        [[
            f"Time: {duration_minutes} Mins",
            f"Submitted: {sub_stamp}",
            f"Max. Marks: {total_marks:.0f}",
        ]],
        colWidths=[48 * mm, avail_w - 86 * mm, 38 * mm],
    )
    meta_bar.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), "Times-Roman"),
        ("FONTNAME", (2, 0), (2, 0), "Times-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("ALIGN", (0, 0), (0, 0), "LEFT"),
        ("ALIGN", (1, 0), (1, 0), "CENTER"),
        ("ALIGN", (2, 0), (2, 0), "RIGHT"),
        ("LINEABOVE", (0, 0), (-1, -1), 0.7, SLATE),
        ("LINEBELOW", (0, 0), (-1, -1), 0.7, SLATE),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
    ]))
    story.append(meta_bar)
    story.append(Spacer(1, 2.5 * mm))

    # 5. Standardized Strong Board-Style Instructions Block (always present + teacher notes)
    std_notes = [
        "1. Answer ALL questions cleanly in strict serial order. Write your AK Register No. in the top boxes.",
        "2. All figures / numbers in the right-hand margin (<b>M</b> column) indicate full marks.",
        "3. Draw neat, proportionate labelled diagrams and show complete steps where applicable.",
        "4. Strict Examination Conduct: Do not write unnecessary marks or indulge in any malpractice.",
    ]
    custom_instr = (instructions or "").strip()
    if custom_instr:
        std_notes.append(f"5. <b>Instructions:</b> {xmlutils.escape(custom_instr)}")
    if (evaluation_scheme or "").strip():
        std_notes.append(f"6. <b>Evaluation Scheme:</b> {xmlutils.escape(evaluation_scheme.strip())}")

    note_box = Table([[Paragraph("<b>Note / Important Instructions:</b><br/>" + "<br/>".join(std_notes), note_style)]], colWidths=[avail_w])
    note_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#94A3B8")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(note_box)
    story.append(Spacer(1, 3 * mm))

    # 6. Structured VTU-Style Bordered Question Table (100% Selectable Vector Paragraphs)
    type_labels = {
        "MCQ": "Section A — Multiple Choice Questions",
        "FILL_IN_BLANK": "Section B — Fill in the Blanks",
        "MATCH_FOLLOWING": "Section C — Match the Following",
        "ONE_MARK": "One-Mark Questions",
        "TWO_MARK": "Two-Mark Questions",
        "THREE_MARK": "Three-Mark Questions",
        "FOUR_MARK": "Four-Mark Questions",
        "FIVE_MARK": "Five-Mark Questions",
        "SIX_PLUS_MARK": "Six-Mark & Long Answer Questions",
    }
    short_codes = {
        "MCQ": "MCQ",
        "FILL_IN_BLANK": "FIB",
        "MATCH_FOLLOWING": "MATCH",
        "ONE_MARK": "1M",
        "TWO_MARK": "2M",
        "THREE_MARK": "3M",
        "FOUR_MARK": "4M",
        "FIVE_MARK": "5M",
        "SIX_PLUS_MARK": "6M+",
    }

    q_rows = [[
        Paragraph("<b>Q.No</b>", sec_row_style),
        Paragraph("<b>Type</b>", sec_row_style),
        Paragraph("<b>Questions</b>", sec_row_style),
        Paragraph("<b>M</b>", sec_row_style),
    ]]
    table_styles = [
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.9, colors.black),
        ("INNERGRID", (0, 0), (-1, -1), 0.55, colors.HexColor("#475569")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("ALIGN", (0, 0), (1, -1), "CENTER"),
        ("ALIGN", (3, 0), (3, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]

    current_type = None
    for idx, q in enumerate(questions, start=1):
        qt = q["question_type"]
        if qt != current_type:
            current_type = qt
            r_idx = len(q_rows)
            q_rows.append([Paragraph(f"<b>{xmlutils.escape(type_labels.get(qt, qt))}</b>", sec_row_style), "", "", ""])
            table_styles.extend([
                ("SPAN", (0, r_idx), (3, r_idx)),
                ("BACKGROUND", (0, r_idx), (3, r_idx), colors.HexColor("#F1F5F9")),
                ("ALIGN", (0, r_idx), (3, r_idx), "CENTER"),
            ])

        cell_flowables = [Paragraph(xmlutils.escape(q["question_text"]), q_cell_style)]
        diag_drawing = _build_question_diagram_drawing(q.get("diagram_spec"))
        if diag_drawing is not None:
            cell_flowables.append(Spacer(1, 1.5 * mm))
            cell_flowables.append(diag_drawing)
        if q.get("options"):
            for opt in q["options"]:
                cell_flowables.append(
                    Paragraph(f"<b>({xmlutils.escape(str(opt['option_label']))})</b> {xmlutils.escape(opt['option_text'])}", opt_cell_style)
                )
        if q.get("match_pairs"):
            pair_rows = [["Column A", "Column B"]] + [[p.get("left", ""), p.get("right", "")] for p in q["match_pairs"]]
            ptbl = Table(pair_rows, colWidths=[56 * mm, 56 * mm])
            ptbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BLUE),
                ("FONTNAME", (0, 0), (-1, -1), "Times-Roman"),
                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, SLATE),
                ("FONTSIZE", (0, 0), (-1, -1), 8.8),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ]))
            cell_flowables.append(Spacer(1, 1.5 * mm))
            cell_flowables.append(ptbl)

        q_rows.append([
            Paragraph(f"<b>Q.{idx}</b>", ParagraphStyle("QN", parent=styles["Normal"], fontName="Times-Bold", fontSize=9.5, alignment=TA_CENTER)),
            Paragraph(short_codes.get(qt, qt[:5]), ParagraphStyle("QT", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, alignment=TA_CENTER, textColor=SLATE)),
            cell_flowables,
            Paragraph(f"<b>{q['marks']:.0f}</b>", ParagraphStyle("QM", parent=styles["Normal"], fontName="Times-Bold", fontSize=9.5, alignment=TA_CENTER)),
        ])

    q_tbl = Table(q_rows, colWidths=[13 * mm, 16 * mm, avail_w - 43 * mm, 14 * mm], repeatRows=1)
    q_tbl.setStyle(TableStyle(table_styles))
    story.append(q_tbl)

    # 7. Subject + Teacher Custom Watermark + Sent/Download Timestamps & Fairness/Confidentiality Stamp
    sec_meta = _compute_qp_security_meta(
        paper_id=paper_id,
        subject_name=subject_name,
        subject_code=subject_code,
        title=title,
        total_marks=total_marks,
        watermark_text=watermark_text,
        submitted_at_str=sub_stamp,
        downloaded_at_str=downloaded_at_str,
        sent_at_str=sent_at_str,
        confidential_mode=confidential_mode,
        partner_college_name=partner_college_name,
        verify_base_url=verify_base_url,
    )

    def _draw_qp_watermark(canvas_obj, _doc):
        _draw_qp_security_overlay(
            canvas_obj,
            page_num=_doc.page,
            page_w=A4[0],
            page_h=A4[1],
            meta=sec_meta,
        )

    doc.build(story, onFirstPage=_draw_qp_watermark, onLaterPages=_draw_qp_watermark)
    return buf.getvalue()


def generate_answer_scheme_pdf(
    *,
    tuition_name: str,
    logo_path: Optional[str],
    title: str,
    class_name: str,
    subject_name: str,
    duration_minutes: int,
    total_marks: float,
    evaluation_scheme: str,
    director_name: str,
    paper_id: Optional[int] = None,
    exam_name: Optional[str] = None,
    subject_code: Optional[str] = None,
    generated_at_str: Optional[str] = None,
    questions: List[dict],
    verify_base_url: str = "https://aktp-portal.netlify.app/verify",
) -> bytes:
    """Generate a separate printable Scheme of Valuation & Model Answer Key PDF for teachers & examiners."""
    import xml.sax.saxutils as xmlutils

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=24 * mm,
    )
    styles = getSampleStyleSheet()
    avail_w = A4[0] - 32 * mm
    qp_code = f"AKQP-{paper_id or 0}"
    code_badge = (subject_code or qp_code).strip().upper()

    hdr_style = ParagraphStyle(
        "SchHdr", parent=styles["Normal"], fontName="Times-Bold", fontSize=13, leading=16, textColor=NAVY, alignment=TA_CENTER
    )
    sub_style = ParagraphStyle(
        "SchSub", parent=styles["Normal"], fontName="Times-Bold", fontSize=10.5, leading=13.5, textColor=MAROON, alignment=TA_CENTER
    )
    cell_q = ParagraphStyle("SchQ", parent=styles["Normal"], fontName="Times-Italic", fontSize=9.2, leading=12.5, textColor=SLATE)
    cell_ans = ParagraphStyle("SchAns", parent=styles["Normal"], fontName="Times-Roman", fontSize=9.5, leading=13, textColor=colors.black)
    sec_style = ParagraphStyle("SchSec", parent=styles["Normal"], fontName="Times-Bold", fontSize=9.2, textColor=NAVY, alignment=TA_CENTER)

    story = []
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        logo_img = RLImage(str(resolved_logo), width=14 * mm, height=14 * mm)
        top_tbl = Table(
            [[logo_img, [Paragraph(f"{xmlutils.escape(tuition_name.upper())} — SCHEME OF VALUATION &amp; ANSWER KEY", hdr_style), Paragraph(xmlutils.escape(f"{class_name} | {subject_name} ({code_badge}) — {exam_name or title}"), sub_style)]]],
            colWidths=[18 * mm, avail_w - 18 * mm],
        )
        top_tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 1.4, NAVY)]))
        story.append(top_tbl)
    else:
        story.append(Paragraph(f"{xmlutils.escape(tuition_name.upper())} — SCHEME OF VALUATION &amp; ANSWER KEY", hdr_style))
        story.append(Paragraph(xmlutils.escape(f"{class_name} | {subject_name} ({code_badge}) — {exam_name or title}"), sub_style))

    story.append(Spacer(1, 3 * mm))
    stamp = generated_at_str or datetime.now().strftime("%d %b %Y %I:%M %p")
    meta = Table(
        [[f"Paper Ref: {qp_code}", f"Time: {duration_minutes} Mins", f"Max Marks: {total_marks:.0f}", f"Scheme Date: {stamp}"]],
        colWidths=[34 * mm, 34 * mm, 34 * mm, avail_w - 102 * mm],
    )
    meta.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GOLD_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.7, MAROON),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, GOLD),
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("TEXTCOLOR", (0, 0), (-1, -1), NAVY),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(meta)
    story.append(Spacer(1, 2.5 * mm))

    scheme_note = (evaluation_scheme or "").strip() or "Stepwise evaluation scheme: full marks awarded for accurate formulas, neat labelled diagrams, and final units/answers."
    note_tbl = Table(
        [[Paragraph(f"<b>General Valuation Guideline:</b> {xmlutils.escape(scheme_note)}", cell_ans)]],
        colWidths=[avail_w],
    )
    note_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.6, ROYAL),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(note_tbl)
    story.append(Spacer(1, 3 * mm))

    rows = [[
        Paragraph("<b>Q.No</b>", sec_style),
        Paragraph("<b>Type</b>", sec_style),
        Paragraph("<b>Model Answer &amp; Stepwise Marks Split</b>", sec_style),
        Paragraph("<b>Marks</b>", sec_style),
    ]]
    for idx, q in enumerate(questions, start=1):
        qt = q.get("question_type", "")
        ans_text = (q.get("correct_answer") or "").strip()
        exp_text = (q.get("explanation") or "").strip()
        if q.get("match_pairs") and not ans_text:
            ans_text = "; ".join(f"{p.get('left', '')} -> {p.get('right', '')}" for p in q["match_pairs"])
        if not ans_text and q.get("options"):
            correct_opts = [f"({o.get('option_label')}) {o.get('option_text')}" for o in q["options"] if o.get("is_correct")]
            ans_text = ", ".join(correct_opts) or "Option A"
        if not exp_text:
            m_val = float(q.get("marks", 1) or 1)
            exp_text = (
                "1 mark for correct objective key."
                if m_val <= 1
                else f"Stepwise split: Key concept/formula ({round(m_val * 0.4, 1):g}M) + Explanation/Derivation & final answer ({round(m_val * 0.6, 1):g}M)."
            )

        parts = [
            Paragraph(f"<b>Q:</b> {xmlutils.escape(str(q.get('question_text', ''))[:160])}", cell_q),
            Paragraph(f"<b>Model Answer / Key:</b> {xmlutils.escape(ans_text or 'As per standard textbook steps')}", cell_ans),
            Paragraph(f"<b>Valuation Split:</b> {xmlutils.escape(exp_text)}", cell_ans),
        ]
        rows.append([
            Paragraph(f"<b>Q.{idx}</b>", sec_style),
            Paragraph(xmlutils.escape(qt.replace("_", " ")[:10]), ParagraphStyle("SchQT", parent=styles["Normal"], fontSize=7.5, alignment=TA_CENTER, textColor=SLATE)),
            parts,
            Paragraph(f"<b>{float(q.get('marks', 1)):g}</b>", sec_style),
        ])

    tbl = Table(rows, colWidths=[13 * mm, 22 * mm, avail_w - 49 * mm, 14 * mm], repeatRows=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.9, colors.black),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, SLATE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(tbl)

    qp_sig = _doc_signature_hash(f"SCHEME|{qp_code}|{title}|{total_marks}")
    qr_url = f"{verify_base_url}?qp={paper_id or 0}&code={qp_sig}"

    def _draw_scheme_wm(canvas_obj, _doc):
        canvas_obj.saveState()
        canvas_obj.translate(A4[0] / 2.0, A4[1] / 2.0)
        canvas_obj.rotate(36)
        canvas_obj.setFillColor(colors.Color(0.28, 0.33, 0.42))
        try:
            canvas_obj.setFillAlpha(0.11)
        except Exception:
            pass
        canvas_obj.setFont("Helvetica-Bold", 18)
        canvas_obj.drawCentredString(0, 50 * mm, "AK TUITION  •  SCHEME OF VALUATION")
        canvas_obj.drawCentredString(0, -10 * mm, "CONFIDENTIAL ANSWER KEY  •  FACULTY USE ONLY")
        canvas_obj.restoreState()

        canvas_obj.saveState()
        qr_widget = QrCodeWidget(qr_url)
        qb = qr_widget.getBounds()
        qs = 13 * mm
        d = Drawing(qs, qs, transform=[qs / (qb[2] - qb[0]), 0, 0, qs / (qb[3] - qb[1]), 0, 0])
        d.add(qr_widget)
        renderPDF.draw(d, canvas_obj, A4[0] - 29 * mm, 6.5 * mm)
        canvas_obj.setFillColor(MUTED)
        canvas_obj.setFont("Helvetica", 7.2)
        canvas_obj.drawString(16 * mm, 12 * mm, f"AK Tuition Scheme of Valuation | Ref: {qp_code} | Authorized by {director_name} | Page {_doc.page}")
        canvas_obj.restoreState()

    doc.build(story, onFirstPage=_draw_scheme_wm, onLaterPages=_draw_scheme_wm)
    return buf.getvalue()


def generate_student_certificate_pdf(
    *,
    tuition_name: str,
    tagline: str,
    director_name: str,
    director_designation: str,
    logo_path: Optional[str],
    signature_path: Optional[str],
    address: str,
    phone: str,
    certificate_code: str,
    certificate_type: str,
    title: str,
    student_name: str,
    student_code: str,
    class_name: str,
    achievement_details: str,
    score_or_attendance: str,
    award_date_str: str,
    verify_base_url: str = "https://aktp-portal.netlify.app/verify",
) -> bytes:
    buf = io.BytesIO()
    page_size = landscape(A4)
    width, height = page_size
    c = canvas.Canvas(buf, pagesize=page_size)

    # Cream parchment canvas + multi-layer institutional border
    c.setFillColor(CREAM)
    c.rect(0, 0, width, height, fill=1, stroke=0)

    c.setStrokeColor(NAVY)
    c.setLineWidth(4.5)
    c.rect(10 * mm, 10 * mm, width - 20 * mm, height - 20 * mm, stroke=1, fill=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.6)
    c.rect(13.5 * mm, 13.5 * mm, width - 27 * mm, height - 27 * mm, stroke=1, fill=0)
    c.setStrokeColor(MAROON)
    c.setLineWidth(0.9)
    c.rect(15.5 * mm, 15.5 * mm, width - 31 * mm, height - 31 * mm, stroke=1, fill=0)

    for x0 in (10 * mm, width - 16 * mm):
        for y0 in (10 * mm, height - 16 * mm):
            c.setFillColor(GOLD)
            c.rect(x0, y0, 6 * mm, 6 * mm, fill=1, stroke=0)

    # Subtle institutional background watermark
    c.saveState()
    c.translate(width / 2.0, height / 2.0)
    c.rotate(24)
    c.setFillColor(colors.Color(0.08, 0.12, 0.24))
    try:
        c.setFillAlpha(0.05)
    except Exception:
        pass
    c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(0, 20 * mm, f"{tuition_name.upper()}  •  OFFICIAL CERTIFICATE")
    c.drawCentredString(0, -24 * mm, "VERIFIED ACADEMIC HONOUR  •  PIN 577144")
    c.restoreState()

    # Logo + Top Reference Strip
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        c.drawImage(str(resolved_logo), 22 * mm, height - 42 * mm, width=22 * mm, height=22 * mm, mask="auto", preserveAspectRatio=True)

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawRightString(width - 21 * mm, height - 23 * mm, f"Certificate No.: {certificate_code}")
    c.setFont("Helvetica", 8)
    c.setFillColor(SLATE)
    c.drawRightString(width - 21 * mm, height - 28 * mm, f"Date of Issue: {award_date_str}")

    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(width / 2.0, height - 27 * mm, tuition_name.upper())
    c.setFillColor(MAROON)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawCentredString(width / 2.0, height - 33 * mm, f"{tagline}   |   {address[:70]}")
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 8.2)
    c.drawCentredString(width / 2.0, height - 38 * mm, f"Academic Excellence & Verified Records Division  •  Helpline: {phone}")

    # Award Ribbon Banner
    banner_w = 185 * mm
    banner_x = (width - banner_w) / 2.0
    banner_y = height - 56 * mm
    c.setFillColor(NAVY)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.5)
    c.roundRect(banner_x, banner_y, banner_w, 12.5 * mm, 4, fill=1, stroke=1)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 14)
    c.drawCentredString(width / 2.0, banner_y + 4 * mm, title.upper()[:58])

    # Citation Block
    c.setFillColor(SLATE)
    c.setFont("Times-Italic", 13)
    c.drawCentredString(width / 2.0, height - 70 * mm, "This official academic credential is proudly awarded to")

    c.setFillColor(NAVY)
    c.setFont("Times-Bold", 26)
    c.drawCentredString(width / 2.0, height - 83 * mm, student_name.upper())
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.2)
    c.line(width / 2.0 - 75 * mm, height - 86.5 * mm, width / 2.0 + 75 * mm, height - 86.5 * mm)

    reg_parts = [p for p in [f"Register / Ref No.: {student_code}" if student_code else "", f"Class / Batch: {class_name}" if class_name else "", f"Category: {certificate_type.replace('_', ' ').title()}"] if p]
    c.setFillColor(ROYAL)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawCentredString(width / 2.0, height - 93.5 * mm, "   •   ".join(reg_parts))

    if score_or_attendance:
        c.setFillColor(GOLD_LIGHT)
        c.setStrokeColor(GOLD)
        c.setLineWidth(1.0)
        badge_w = 135 * mm
        c.roundRect((width - badge_w) / 2.0, height - 107 * mm, badge_w, 9.5 * mm, 3, fill=1, stroke=1)
        c.setFillColor(MAROON)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawCentredString(width / 2.0, height - 103.5 * mm, f"MERIT / METRIC: {score_or_attendance[:75]}")

    # Wrapped achievement details using ReportLab Paragraph
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "CertBody",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=12.5,
        leading=17.5,
        textColor=SLATE,
        alignment=TA_CENTER,
    )
    default_desc = (
        f"in recognition of dedicated academic commitment, exemplary conduct, and meritorious achievement "
        f"under <b>{tuition_name}</b> during the academic term. We wish continued excellence in all future endeavours."
    )
    para = Paragraph(achievement_details.strip() or default_desc, body_style)
    avail_w = width - 70 * mm
    _pw, ph = para.wrapOn(c, avail_w, 42 * mm)
    para.drawOn(c, 35 * mm, height - 115 * mm - ph)

    # Bottom Official Seal, Verification QR Code & Director Digital Signature
    footer_y = 22 * mm
    _draw_official_seal(c, 46 * mm, footer_y + 18 * mm, radius=13 * mm)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7.5)
    c.drawCentredString(46 * mm, footer_y - 2 * mm, "OFFICIAL INSTITUTIONAL SEAL")

    qr_url = f"{verify_base_url}?cert={certificate_code}"
    qr_widget = QrCodeWidget(qr_url)
    bounds = qr_widget.getBounds()
    qr_size = 21 * mm
    qw = bounds[2] - bounds[0]
    qh = bounds[3] - bounds[1]
    d = Drawing(qr_size, qr_size, transform=[qr_size / qw, 0, 0, qr_size / qh, 0, 0])
    d.add(qr_widget)
    qr_x = (width - qr_size) / 2.0
    qr_y = footer_y + 5 * mm
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.9)
    c.roundRect(qr_x - 2 * mm, qr_y - 2 * mm, qr_size + 4 * mm, qr_size + 4 * mm, 3, fill=0, stroke=1)
    renderPDF.draw(d, c, qr_x, qr_y)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 6.8)
    c.drawCentredString(width / 2.0, footer_y - 2 * mm, f"SCAN QR TO VERIFY ({certificate_code})")

    sig_x = width - 82 * mm
    sig_cert_id = _doc_signature_hash(f"{certificate_code}|{student_name}|{title}")
    c.setFillColor(colors.HexColor("#F0FDF4"))
    c.setStrokeColor(EMERALD)
    c.setLineWidth(0.8)
    c.roundRect(sig_x, footer_y + 1 * mm, 60 * mm, 30 * mm, 3, fill=1, stroke=1)
    resolved_sig = resolve_signature_path(signature_path)
    if resolved_sig:
        c.drawImage(str(resolved_sig), sig_x + 10 * mm, footer_y + 15 * mm, width=40 * mm, height=13 * mm, mask="auto", preserveAspectRatio=True)
    else:
        c.setFillColor(EMERALD)
        c.setFont("Helvetica-Bold", 6.8)
        c.drawCentredString(sig_x + 30 * mm, footer_y + 26.5 * mm, "DIGITALLY SIGNED & VERIFIED")
        c.setFillColor(NAVY)
        c.setFont("Times-BoldItalic", 12)
        c.drawCentredString(sig_x + 30 * mm, footer_y + 18.5 * mm, director_name)
        c.setFillColor(SLATE)
        c.setFont("Helvetica", 6)
        c.drawCentredString(sig_x + 30 * mm, footer_y + 14.5 * mm, f"Sig ID: {sig_cert_id}")
    c.setStrokeColor(NAVY)
    c.setLineWidth(0.7)
    c.line(sig_x + 4 * mm, footer_y + 12 * mm, sig_x + 56 * mm, footer_y + 12 * mm)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(sig_x + 30 * mm, footer_y + 7.5 * mm, director_name)
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 7.5)
    c.drawCentredString(sig_x + 30 * mm, footer_y + 3 * mm, director_designation)

    c.showPage()
    c.save()
    return buf.getvalue()


def generate_official_circular_pdf(
    *,
    tuition_name: str,
    tagline: str,
    director_name: str,
    director_designation: str,
    logo_path: Optional[str],
    signature_path: Optional[str],
    address: str,
    phone: str,
    email: str,
    reference_number: str,
    issue_date_str: str,
    category: str,
    title: str,
    content: str,
    target_audience: str,
    event_date_str: Optional[str] = None,
    portal_url: str = "https://aktp-portal.netlify.app/results",
) -> bytes:
    buf = io.BytesIO()
    width, height = A4
    c = canvas.Canvas(buf, pagesize=A4)

    # White formal stationery with double navy/maroon frame
    c.setFillColor(colors.white)
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setStrokeColor(NAVY)
    c.setLineWidth(2.4)
    c.rect(12 * mm, 12 * mm, width - 24 * mm, height - 24 * mm, stroke=1, fill=0)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.9)
    c.rect(14.5 * mm, 14.5 * mm, width - 29 * mm, height - 29 * mm, stroke=1, fill=0)

    # Institutional Header Banner
    c.setFillColor(NAVY)
    c.rect(14.5 * mm, height - 47 * mm, width - 29 * mm, 32.5 * mm, fill=1, stroke=0)
    resolved_logo = resolve_logo_path(logo_path)
    if resolved_logo:
        c.drawImage(str(resolved_logo), 19 * mm, height - 43 * mm, width=23 * mm, height=23 * mm, mask="auto", preserveAspectRatio=True)

    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 17)
    c.drawCentredString(width / 2.0 + 7 * mm, height - 26 * mm, tuition_name.upper())
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString(width / 2.0 + 7 * mm, height - 32 * mm, tagline.upper())
    c.setFont("Helvetica", 7.8)
    c.drawCentredString(width / 2.0 + 7 * mm, height - 37.5 * mm, address[:82])
    c.drawCentredString(width / 2.0 + 7 * mm, height - 42.5 * mm, f"Phone: {phone}   |   Email: {email}")

    # Reference & Date Row
    y = height - 55 * mm
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(20 * mm, y, f"Ref. No.: {reference_number}")
    c.drawRightString(width - 20 * mm, y, f"Date: {issue_date_str}")

    c.setStrokeColor(MAROON)
    c.setLineWidth(1.2)
    c.line(20 * mm, y - 3.5 * mm, width - 20 * mm, y - 3.5 * mm)

    # Official Notification Banner
    y -= 13 * mm
    c.setFillColor(GOLD_LIGHT)
    c.setStrokeColor(MAROON)
    c.setLineWidth(1.0)
    c.roundRect(20 * mm, y - 4 * mm, width - 40 * mm, 12 * mm, 3, fill=1, stroke=1)
    c.setFillColor(MAROON)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(width / 2.0, y, f"OFFICIAL NOTIFICATION / CIRCULAR  ({category.replace('_', ' ').upper()})")

    # Meta Strip (Audience & Important Date)
    y -= 13 * mm
    c.setFillColor(LIGHT_BLUE)
    c.rect(20 * mm, y - 4 * mm, width - 40 * mm, 10 * mm, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(23 * mm, y - 0.5 * mm, f"Issued To: {target_audience.upper()} / STUDENTS & PARENTS")
    if event_date_str:
        c.drawRightString(width - 23 * mm, y - 0.5 * mm, f"Effective / Event Date: {event_date_str}")

    # Subject Heading
    styles = getSampleStyleSheet()
    sub_style = ParagraphStyle(
        "CircularSubject",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=NAVY,
    )
    sub_p = Paragraph(f"<b>Subject:</b> {title}", sub_style)
    avail_w = width - 40 * mm
    _sw, sh = sub_p.wrapOn(c, avail_w, 30 * mm)
    y -= (8 * mm + sh)
    sub_p.drawOn(c, 20 * mm, y)

    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.setLineWidth(0.7)
    c.line(20 * mm, y - 3 * mm, width - 20 * mm, y - 3 * mm)

    # Multi-paragraph Wrapped Circular Body
    body_style = ParagraphStyle(
        "CircularBody",
        parent=styles["Normal"],
        fontName="Times-Roman",
        fontSize=11.5,
        leading=17,
        textColor=SLATE,
        spaceAfter=7,
    )
    body_y = y - 8 * mm
    for raw_para in (content or "").split("\n"):
        line = raw_para.strip()
        if not line:
            body_y -= 4 * mm
            continue
        p = Paragraph(line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"), body_style)
        _pw, ph = p.wrapOn(c, avail_w, 130 * mm)
        if body_y - ph < 66 * mm:
            break
        p.drawOn(c, 20 * mm, body_y - ph)
        body_y -= (ph + 4 * mm)

    # Footer: Seal, QR Code & Official Signatory
    footer_y = 22 * mm
    _draw_official_seal(c, 42 * mm, footer_y + 18 * mm, radius=13 * mm)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 7.2)
    c.drawString(20 * mm, footer_y - 2 * mm, f"Issued via AKTP PORTAL • Ref: {reference_number}")

    qr_widget = QrCodeWidget(portal_url)
    bounds = qr_widget.getBounds()
    qr_size = 20 * mm
    qw = bounds[2] - bounds[0]
    qh = bounds[3] - bounds[1]
    d = Drawing(qr_size, qr_size, transform=[qr_size / qw, 0, 0, qr_size / qh, 0, 0])
    d.add(qr_widget)
    qr_x = (width - qr_size) / 2.0
    qr_y = footer_y + 5 * mm
    renderPDF.draw(d, c, qr_x, qr_y)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 6.5)
    c.drawCentredString(width / 2.0, footer_y - 2 * mm, "SCAN FOR OFFICIAL PORTAL")

    sig_x = width - 78 * mm
    sig_cert_id = _doc_signature_hash(f"{reference_number}|{title}|{issue_date_str}")
    c.setFillColor(colors.HexColor("#F0FDF4"))
    c.setStrokeColor(EMERALD)
    c.setLineWidth(0.8)
    c.roundRect(sig_x, footer_y + 1 * mm, 56 * mm, 30 * mm, 3, fill=1, stroke=1)
    resolved_sig = resolve_signature_path(signature_path)
    if resolved_sig:
        c.drawImage(str(resolved_sig), sig_x + 8 * mm, footer_y + 15 * mm, width=40 * mm, height=13 * mm, mask="auto", preserveAspectRatio=True)
    else:
        c.setFillColor(EMERALD)
        c.setFont("Helvetica-Bold", 6.8)
        c.drawCentredString(sig_x + 28 * mm, footer_y + 26.5 * mm, "BY ORDER OF THE DIRECTOR")
        c.setFillColor(NAVY)
        c.setFont("Times-BoldItalic", 11.5)
        c.drawCentredString(sig_x + 28 * mm, footer_y + 18.5 * mm, director_name)
        c.setFillColor(SLATE)
        c.setFont("Helvetica", 6)
        c.drawCentredString(sig_x + 28 * mm, footer_y + 14.5 * mm, f"Ref: {sig_cert_id}")
    c.setStrokeColor(NAVY)
    c.setLineWidth(0.7)
    c.line(sig_x + 3 * mm, footer_y + 12 * mm, sig_x + 53 * mm, footer_y + 12 * mm)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(sig_x + 28 * mm, footer_y + 7.5 * mm, director_name)
    c.setFillColor(SLATE)
    c.setFont("Helvetica", 7.3)
    c.drawCentredString(sig_x + 28 * mm, footer_y + 3 * mm, director_designation)

    c.showPage()
    c.save()
    return buf.getvalue()


def generate_valuation_front_page_pdf(
    *,
    tuition_name: str = "AK TUITION",
    tagline: str = "Learn • Practise • Achieve",
    logo_path: Optional[str] = None,
    title: str = "OFFICIAL EXAMINATION VALUATION SHEET",
    exam_name: str = "",
    class_name: str = "",
    subject_name: str = "",
    subject_code: Optional[str] = None,
    exam_date_str: str = "",
    max_marks: float = 100,
    duration_minutes: int = 180,
    num_questions: int = 10,
    instructions: Optional[str] = None,
    director_name: str = "G. Akash, B.E.",
    director_designation: str = "Controller of Examinations, AK Tuition",
    signature_path: Optional[str] = None,
) -> bytes:
    """Generate a universal First Page of Answer Script Valuation Booklet PDF (Page 1 Valuation Cover Sheet)."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    avail_w = A4[0] - 28 * mm

    kicker_s = ParagraphStyle("ValKick", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=GOLD, alignment=TA_CENTER)
    head_s = ParagraphStyle("ValHead", parent=styles["Normal"], fontName="Times-Bold", fontSize=15, leading=18, textColor=colors.white, alignment=TA_CENTER)
    sub_s = ParagraphStyle("ValSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#E2E8F0"), alignment=TA_CENTER)
    lbl_s = ParagraphStyle("ValLbl", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=NAVY)
    val_s = ParagraphStyle("ValVal", parent=styles["Normal"], fontName="Times-Bold", fontSize=9.5, textColor=colors.black)
    hdr_c = ParagraphStyle("ValHdrC", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=colors.white, alignment=TA_CENTER)
    cell_c = ParagraphStyle("ValCellC", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=8.5, textColor=SLATE, alignment=TA_CENTER)

    resolved_logo = resolve_logo_path(logo_path)
    seal_img = RLImage(str(DEFAULT_SEAL_PATH), width=22 * mm, height=15 * mm) if DEFAULT_SEAL_PATH.exists() else ""
    logo_img = RLImage(str(resolved_logo), width=17 * mm, height=17 * mm) if resolved_logo else ""

    story = []
    banner_mid = [
        Paragraph(f"{tuition_name.upper()} — {tagline.upper()}", kicker_s),
        Paragraph(f"<b>{title}</b>", head_s),
        Paragraph("ANSWER BOOKLET FACING PAGE • PART A (STUDENT) &amp; PART B (VALUATOR MARKS GRID)", sub_s),
    ]
    if logo_img and seal_img:
        top_tbl = Table([[logo_img, banner_mid, seal_img]], colWidths=[21 * mm, avail_w - 47 * mm, 26 * mm])
    elif logo_img:
        top_tbl = Table([[logo_img, banner_mid]], colWidths=[21 * mm, avail_w - 21 * mm])
    else:
        top_tbl = Table([[banner_mid]], colWidths=[avail_w])
    top_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("LINEBELOW", (0, 0), (-1, -1), 2.5, GOLD),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(top_tbl)
    story.append(Spacer(1, 4 * mm))

    # Candidate Register No. Boxes + Code Row
    reg_boxes = Table([["" for _ in range(10)]], colWidths=[7.5 * mm] * 10, rowHeights=[8 * mm])
    reg_boxes.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 1.1, NAVY),
        ("INNERGRID", (0, 0), (-1, -1), 0.7, NAVY),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
    ]))
    part_a_row = Table(
        [[Paragraph("<b>Register / Roll No.:</b>", lbl_s), reg_boxes, Paragraph(f"<b>Subject Code:</b> {subject_code or '________'}", lbl_s)]],
        colWidths=[36 * mm, 82 * mm, avail_w - 118 * mm],
    )
    part_a_row.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(part_a_row)
    story.append(Spacer(1, 3 * mm))

    # Exam Metadata Box
    meta_rows = [
        [
            Paragraph("<b>Examination:</b>", lbl_s),
            Paragraph(exam_name or "_____________________________", val_s),
            Paragraph("<b>Exam Date:</b>", lbl_s),
            Paragraph(exam_date_str or "____ / ____ / 202__", val_s),
        ],
        [
            Paragraph("<b>Class / Standard:</b>", lbl_s),
            Paragraph(class_name or "_____________________________", val_s),
            Paragraph("<b>Duration:</b>", lbl_s),
            Paragraph(f"{duration_minutes} Minutes", val_s),
        ],
        [
            Paragraph("<b>Subject Name:</b>", lbl_s),
            Paragraph(subject_name or "_____________________________", val_s),
            Paragraph("<b>Max. Marks:</b>", lbl_s),
            Paragraph(f"<b>{max_marks:g} Marks</b>", val_s),
        ],
        [
            Paragraph("<b>Candidate Name:</b>", lbl_s),
            Paragraph("__________________________________________", val_s),
            Paragraph("<b>Room / Invig. Sign:</b>", lbl_s),
            Paragraph("___________________", val_s),
        ],
    ]
    meta_tbl = Table(meta_rows, colWidths=[31 * mm, avail_w - 99 * mm, 29 * mm, 39 * mm])
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BLUE),
        ("BOX", (0, 0), (-1, -1), 0.9, NAVY),
        ("INNERGRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#CBD5E1")),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 4 * mm))

    # Valuation Question-Wise Marks Grid (For Examiner Use Only)
    story.append(Paragraph("<b>PART B — FOR EXAMINER / VALUATION USE ONLY (QUESTION-WISE MARKS AWARDED)</b>", lbl_s))
    story.append(Spacer(1, 2 * mm))
    q_cols = ["Q. No.", "(a)", "(b)", "(c)", "(d)", "Max Marks", "Question Total", "Examiner Initial"]
    q_rows = [[Paragraph(h, hdr_c) for h in q_cols]]
    for q_num in range(1, max(4, min(16, int(num_questions))) + 1):
        q_rows.append([
            Paragraph(f"Q.{q_num}", cell_c),
            "", "", "", "", "", "", "",
        ])
    q_rows.append([
        Paragraph("<b>TOTAL</b>", cell_c),
        Paragraph("<font color='#64748B'>Out of:</font>", cell_c),
        "", "", "",
        Paragraph(f"<b>{max_marks:g}</b>", cell_c),
        Paragraph("_______", cell_c),
        "",
    ])
    q_widths = [18 * mm, 19 * mm, 19 * mm, 19 * mm, 19 * mm, 24 * mm, 32 * mm, avail_w - 150 * mm]
    val_tbl = Table(q_rows, colWidths=q_widths, rowHeights=[7.5 * mm] + [8.2 * mm] * (len(q_rows) - 2) + [9 * mm])
    val_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("BACKGROUND", (0, -1), (-1, -1), GOLD_LIGHT),
        ("LINEABOVE", (0, -1), (-1, -1), 1.3, NAVY),
        ("BOX", (0, 0), (-1, -1), 1.0, NAVY),
        ("INNERGRID", (0, 0), (-1, -1), 0.55, colors.HexColor("#64748B")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(val_tbl)
    story.append(Spacer(1, 3.5 * mm))

    tot_words_tbl = Table(
        [
            [
                Paragraph(f"<b>Grand Total Marks Awarded (in Figures):</b> _________ / {max_marks:g}", lbl_s),
                Paragraph("<b>Result (Pass / Fail):</b> ______________", lbl_s),
            ],
            [
                Paragraph("<b>Total Marks (in Words):</b> _________________________________________________________", lbl_s),
                "",
            ],
        ],
        colWidths=[avail_w * 0.65, avail_w * 0.35],
    )
    tot_words_tbl.setStyle(TableStyle([
        ("SPAN", (0, 1), (1, 1)),
        ("BOX", (0, 0), (-1, -1), 0.8, ROYAL),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(tot_words_tbl)
    story.append(Spacer(1, 3.5 * mm))

    # Instructions & Valuator / Scrutinizer / Controller Signatures
    instr_text = (instructions or "").strip() or (
        "1. Candidate must write neatly inside ruled margins only. 2. Valuator must enter sub-question marks clearly in Part B and carry total to words box. "
        "3. Any correction must bear valuator's full initials."
    )
    story.append(Paragraph(f"<b>Valuation Notes:</b> {instr_text}", ParagraphStyle("ValNotes", parent=styles["Normal"], fontSize=8, leading=11, textColor=SLATE)))
    story.append(Spacer(1, 5 * mm))

    sig_box = Table(
        [[
            Paragraph("<br/><br/>_________________________<br/><b>Name &amp; Sign of Valuator</b>", ParagraphStyle("VS1", parent=styles["Normal"], fontSize=8.5, alignment=TA_CENTER)),
            Paragraph("<br/><br/>_________________________<br/><b>Scrutinizer / Re-Totalling Sign</b>", ParagraphStyle("VS2", parent=styles["Normal"], fontSize=8.5, alignment=TA_CENTER)),
            Paragraph(f"<br/><br/>_________________________<br/><b>{director_name}</b><br/>{director_designation}", ParagraphStyle("VS3", parent=styles["Normal"], fontSize=8, alignment=TA_CENTER, textColor=NAVY)),
        ]],
        colWidths=[avail_w / 3.0] * 3,
    )
    sig_box.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("TOPPADDING", (0, 0), (-1, -1), 4)]))
    story.append(sig_box)

    doc.build(story)
    return buf.getvalue()
