"""Official IRS Form 7004 PDF filler (flattened) and IRS acceptance confirmation generator."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.store import FilingRecord

PAGE_W, PAGE_H = letter  # 612 x 792 pt
MARGIN = 40
CONTENT_W = PAGE_W - 2 * MARGIN

OFFICIAL_F7004_PATH = Path(__file__).resolve().parent / "templates" / "f7004.pdf"

# Exact AcroForm field rectangles [x1, y1, x2, y2] extracted from official IRS f7004.pdf
_F7004_RECTS: dict[str, tuple[float, float, float, float]] = {
    "entity_name": (87.4, 684.0, 445.65, 698.0),
    "ein": (446.4, 684.0, 576.0, 698.0),
    "street": (87.4, 660.0, 488.85, 674.0),
    "street2": (489.6, 660.0, 576.0, 674.0),
    "city": (87.4, 636.0, 272.85, 650.0),
    "state": (274.6, 636.0, 380.85, 650.0),
    "zip": (489.6, 636.0, 576.0, 650.0),
    "code_d1": (547.2, 601.0, 561.6, 610.0),
    "code_d2": (561.6, 601.0, 576.0, 610.0),
    "cal_yy": (223.2, 264.0, 237.6, 276.0),
    "fy_start_md": (331.2, 264.0, 381.6, 276.0),
    "fy_start_yy": (403.2, 264.0, 417.6, 276.0),
    "fy_end_md": (475.2, 264.0, 532.8, 276.0),
    "fy_end_yy": (554.4, 264.0, 568.8, 276.0),
    "line_6": (504.0, 216.0, 576.0, 228.0),
    "line_7": (504.0, 192.0, 576.0, 204.0),
    "line_8": (504.0, 168.0, 576.0, 180.0),
}


def _draw_watermark(c: canvas.Canvas, text: str) -> None:
    c.saveState()
    c.translate(PAGE_W / 2, PAGE_H / 2)
    c.rotate(38)
    c.setFillColor(colors.Color(0.78, 0.25, 0.25, alpha=0.16))
    c.setFont("Helvetica-Bold", 34)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def _fmt_usd(amount: float) -> str:
    return f"${amount:,.2f}"


def _fmt_form_amount(amount: float) -> str:
    return f"{amount:,.2f}"


def _draw_in_rect(
    c: canvas.Canvas,
    key: str,
    text: str,
    *,
    font: str = "Courier-Bold",
    size: float = 9.5,
    align: str = "left",
    pad: float = 3.0,
) -> None:
    if not text:
        return
    x1, y1, x2, y2 = _F7004_RECTS[key]
    c.setFont(font, size)
    baseline = y1 + max(1.5, (y2 - y1 - size) / 2 + 1.5)
    if align == "center":
        c.drawCentredString((x1 + x2) / 2, baseline, text)
    elif align == "right":
        c.drawRightString(x2 - pad, baseline, text)
    else:
        c.drawString(x1 + pad, baseline, text)


def _render_official_f7004_page(
    record: FilingRecord,
    *,
    banner_text: str | None = None,
    banner_bg: str = "#FEF3C7",
    banner_border: str = "#F59E0B",
    banner_fg: str = "#92400E",
    watermark: str | None = None,
) -> bytes:
    """
    Fill the official IRS f7004.pdf by overlaying crisp flattened text at the exact
    IRS AcroForm field coordinates and stripping interactive annotations so every
    mobile and desktop PDF viewer renders identically.
    """
    req = record.request_payload
    val = record.validation

    overlay_buf = BytesIO()
    c = canvas.Canvas(overlay_buf, pagesize=letter)

    # Optional top status strip (placed cleanly in the top margin above the IRS form border)
    if banner_text:
        c.setFillColor(colors.HexColor(banner_bg))
        c.setStrokeColor(colors.HexColor(banner_border))
        c.setLineWidth(0.75)
        c.roundRect(36, 764, 540, 20, 3, fill=1, stroke=1)
        c.setFillColor(colors.HexColor(banner_fg))
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString(PAGE_W / 2, 771, banner_text)

    # Fill official IRS Form 7004 fields in dark navy ink so user entries stand out crisply
    c.setFillColor(colors.HexColor("#0F172A"))
    _draw_in_rect(c, "entity_name", req.entity_name[:58], size=9.5)
    _draw_in_rect(c, "ein", val.normalized_ein or req.ein, size=10.0)
    _draw_in_rect(c, "street", req.address.street[:52], size=9.5)
    if req.address.street2:
        _draw_in_rect(c, "street2", req.address.street2[:14], size=9.0)
    _draw_in_rect(c, "city", req.address.city[:26], size=9.5)
    _draw_in_rect(c, "state", req.address.state.upper(), size=9.5)
    _draw_in_rect(c, "zip", req.address.zip, size=9.5)

    code = req.form_code.strip().zfill(2)
    _draw_in_rect(c, "code_d1", code[0], size=9.5, align="center")
    _draw_in_rect(c, "code_d2", code[1], size=9.5, align="center")

    if req.is_fiscal_year and req.tax_year_start and req.tax_year_end:
        _draw_in_rect(c, "fy_start_md", req.tax_year_start.strftime("%m/%d"), size=9.0, align="center")
        _draw_in_rect(c, "fy_start_yy", f"{req.tax_year_start.year % 100:02d}", size=9.0, align="center")
        _draw_in_rect(c, "fy_end_md", req.tax_year_end.strftime("%m/%d"), size=9.0, align="center")
        _draw_in_rect(c, "fy_end_yy", f"{req.tax_year_end.year % 100:02d}", size=9.0, align="center")
    else:
        _draw_in_rect(c, "cal_yy", f"{req.tax_year % 100:02d}", size=9.5, align="center")

    _draw_in_rect(c, "line_6", _fmt_form_amount(req.tentative_tax_usd), size=9.5, align="right")
    _draw_in_rect(c, "line_7", _fmt_form_amount(req.payments_and_credits_usd), size=9.5, align="right")
    _draw_in_rect(c, "line_8", _fmt_form_amount(val.balance_due_usd), size=9.5, align="right")

    # Subtle TaxHoss verification footer in the bottom margin (below IRS footer)
    ext_str = val.extended_due_date.isoformat() if val.extended_due_date else "N/A"
    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica", 7.2)
    c.drawString(
        36,
        16,
        f"TaxHoss.com Filing ID: {record.filing_id}  |  IRS Name Control: {val.effective_name_control}  |  "
        f"Extended Due Date: {ext_str}  |  Receipt Email: {req.receipt_email}",
    )

    if watermark:
        _draw_watermark(c, watermark)

    c.showPage()
    c.save()

    # Merge onto the official IRS f7004.pdf and flatten by removing interactive widgets
    base_reader = PdfReader(str(OFFICIAL_F7004_PATH))
    overlay_reader = PdfReader(BytesIO(overlay_buf.getvalue()))

    writer = PdfWriter()
    page = writer.add_page(base_reader.pages[0])
    if "/Annots" in page:
        del page["/Annots"]
    page.merge_page(overlay_reader.pages[0])
    writer.add_metadata(
        {
            "/Title": f"IRS Form 7004 - {req.entity_name}",
            "/Author": "TaxHoss.com",
        }
    )

    out_buf = BytesIO()
    writer.write(out_buf)
    return out_buf.getvalue()


def render_form_7004_preview_pdf(record: FilingRecord) -> bytes:
    """Render the official IRS Form 7004 filled as a flattened pre-filing draft preview."""
    return _render_official_f7004_page(
        record,
        banner_text="DRAFT PREVIEW — NOT YET TRANSMITTED TO IRS  |  Review before Apple Pay checkout on TaxHoss.com",
        watermark="DRAFT PREVIEW — DO NOT MAIL",
    )


def _render_acceptance_cover_page(record: FilingRecord) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    req = record.request_payload
    val = record.validation

    y = PAGE_H - MARGIN
    if record.sandbox_mode:
        banner_h = 28
        y -= banner_h
        c.setFillColor(colors.HexColor("#FEF3C7"))
        c.setStrokeColor(colors.HexColor("#F59E0B"))
        c.roundRect(MARGIN, y, CONTENT_W, banner_h, 4, fill=1, stroke=1)
        c.setFillColor(colors.HexColor("#92400E"))
        c.setFont("Helvetica-Bold", 9.5)
        c.drawCentredString(
            PAGE_W / 2,
            y + 10,
            "SANDBOX SIMULATION — NOT A REAL IRS ACCEPTANCE RECEIPT (Pending IRS MeF Certification)",
        )
        y -= 18

    # Header card
    card_h = 74
    y -= card_h
    c.setFillColor(colors.HexColor("#064E3B"))
    c.roundRect(MARGIN, y, CONTENT_W, card_h, 8, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#6EE7B7"))
    c.setFont("Helvetica-Bold", 9)
    c.drawString(MARGIN + 18, y + card_h - 22, "TAXHOSS.COM  ·  ELECTRONIC FILING CONFIRMATION")
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(MARGIN + 18, y + 20, "IRS Form 7004 — ACCEPTED")

    # Submission Details Table
    y -= 24
    rows = [
        ("IRS MeF Submission ID", record.irs_submission_id or "PENDING"),
        (
            "IRS Acceptance Timestamp (UTC)",
            record.accepted_at.strftime("%Y-%m-%d %H:%M:%S UTC") if record.accepted_at else "N/A",
        ),
        ("TaxHoss Filing Reference", record.filing_id),
        ("Legal Entity Name", req.entity_name),
        ("Employer Identification Number (EIN)", val.normalized_ein or req.ein),
        ("IRS Business Name Control", val.effective_name_control),
        ("Tax Return Extended", f"Code {req.form_code} — {val.form_label or ''}"),
        ("Tax Year", str(req.tax_year)),
        ("Original Due Date", val.original_due_date.isoformat() if val.original_due_date else "N/A"),
        ("New Extended Due Date", val.extended_due_date.isoformat() if val.extended_due_date else "N/A"),
        ("Balance Due Reported (Line 8)", _fmt_usd(val.balance_due_usd)),
        ("Receipt Email", str(req.receipt_email)),
    ]

    row_h = 28
    table_h = row_h * len(rows)
    table_bottom = y - table_h
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.setLineWidth(0.75)
    c.rect(MARGIN, table_bottom, CONTENT_W, table_h, stroke=1, fill=0)

    cur_y = y
    for idx, (label, value) in enumerate(rows):
        next_y = cur_y - row_h
        if idx % 2 == 0:
            c.setFillColor(colors.HexColor("#F8FAFC"))
            c.rect(MARGIN + 0.5, next_y + 0.5, CONTENT_W - 1, row_h - 1, fill=1, stroke=0)
        if idx > 0:
            c.setStrokeColor(colors.HexColor("#E2E8F0"))
            c.line(MARGIN, cur_y, MARGIN + CONTENT_W, cur_y)
        c.setFillColor(colors.HexColor("#475569"))
        c.setFont("Helvetica-Bold", 9)
        c.drawString(MARGIN + 12, next_y + 10, label)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Courier-Bold" if idx in (0, 2, 4, 5) else "Helvetica", 9.5)
        c.drawString(MARGIN + 225, next_y + 10, value)
        cur_y = next_y

    note_y = table_bottom - 38
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica", 8.5)
    c.drawString(
        MARGIN,
        note_y + 12,
        "Page 2 contains your official filled IRS Form 7004 copy for recordkeeping.",
    )
    c.setFillColor(colors.HexColor("#64748B"))
    c.setFont("Helvetica", 7.5)
    c.drawString(
        MARGIN,
        note_y - 4,
        "Reminder: Form 7004 grants an automatic extension of time to FILE your federal return, not an extension of time to PAY tax owed.",
    )

    if record.sandbox_mode:
        _draw_watermark(c, "SANDBOX — NOT REAL IRS")

    c.showPage()
    c.save()
    return buf.getvalue()


def render_irs_acceptance_receipt_pdf(record: FilingRecord) -> bytes:
    """
    Render a 2-page IRS Form 7004 Electronic Filing Acceptance Confirmation PDF:
      - Page 1: TaxHoss.com IRS Acceptance Confirmation Summary (20-digit Submission ID)
      - Page 2: Official filled IRS Form 7004 copy for taxpayer records
    """
    cover_bytes = _render_acceptance_cover_page(record)
    form_banner = (
        f"SANDBOX COPY — NOT REAL IRS  |  Synthetic Submission ID: {record.irs_submission_id}"
        if record.sandbox_mode
        else f"E-FILED & ACCEPTED BY IRS  |  IRS MeF Submission ID: {record.irs_submission_id}"
    )
    form_bytes = _render_official_f7004_page(
        record,
        banner_text=form_banner,
        banner_bg="#FEF3C7" if record.sandbox_mode else "#ECFDF5",
        banner_border="#F59E0B" if record.sandbox_mode else "#059669",
        banner_fg="#92400E" if record.sandbox_mode else "#065F46",
        watermark="SANDBOX — NOT REAL IRS" if record.sandbox_mode else None,
    )

    writer = PdfWriter()
    writer.add_page(PdfReader(BytesIO(cover_bytes)).pages[0])
    writer.add_page(PdfReader(BytesIO(form_bytes)).pages[0])
    writer.add_metadata(
        {
            "/Title": f"IRS Form 7004 Acceptance Confirmation - {record.request_payload.entity_name}",
            "/Author": "TaxHoss.com",
        }
    )

    out = BytesIO()
    writer.write(out)
    return out.getvalue()
