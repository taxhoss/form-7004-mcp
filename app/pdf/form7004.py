"""Vector PDF generators for Form 7004 draft previews and IRS acceptance receipts."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from app.store import FilingRecord

PAGE_W, PAGE_H = letter  # 612 x 792 pt
MARGIN = 40
CONTENT_W = PAGE_W - 2 * MARGIN


def _draw_watermark(c: canvas.Canvas, text: str) -> None:
    c.saveState()
    c.translate(PAGE_W / 2, PAGE_H / 2)
    c.rotate(38)
    c.setFillColor(colors.Color(0.85, 0.85, 0.88, alpha=0.35))
    c.setFont("Helvetica-Bold", 36)
    c.drawCentredString(0, 0, text)
    c.restoreState()


def _fmt_usd(amount: float) -> str:
    return f"${amount:,.2f}"


def render_form_7004_preview_pdf(record: FilingRecord) -> bytes:
    """
    Render a clean, official-layout IRS Form 7004 draft preview PDF for taxpayer
    review prior to IRC §7216 consent and Apple Pay / Stripe checkout.
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    req = record.request_payload
    val = record.validation

    c.setTitle(f"Form 7004 Draft Preview - {req.entity_name}")
    c.setAuthor("TaxHoss.com")

    # Top pre-filing warning banner
    banner_h = 26
    banner_y = PAGE_H - MARGIN - banner_h
    c.setFillColor(colors.HexColor("#FEF3C7"))
    c.setStrokeColor(colors.HexColor("#F59E0B"))
    c.setLineWidth(1)
    c.roundRect(MARGIN, banner_y, CONTENT_W, banner_h, 4, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#92400E"))
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(
        PAGE_W / 2,
        banner_y + 9,
        "DRAFT PREVIEW — NOT YET TRANSMITTED TO IRS  |  Review carefully before checkout",
    )

    # IRS Form 7004 Header Block
    top_y = banner_y - 14
    header_h = 62
    header_y = top_y - header_h
    c.setStrokeColor(colors.black)
    c.setLineWidth(1.5)
    c.line(MARGIN, top_y, MARGIN + CONTENT_W, top_y)
    c.line(MARGIN, header_y, MARGIN + CONTENT_W, header_y)

    # Vertical dividers in header
    left_col_w = 105
    right_col_w = 115
    c.setLineWidth(0.75)
    c.line(MARGIN + left_col_w, header_y, MARGIN + left_col_w, top_y)
    c.line(MARGIN + CONTENT_W - right_col_w, header_y, MARGIN + CONTENT_W - right_col_w, top_y)

    c.setFillColor(colors.black)
    c.setFont("Helvetica", 8)
    c.drawString(MARGIN + 4, top_y - 13, "Form")
    c.setFont("Helvetica-Bold", 24)
    c.drawString(MARGIN + 28, top_y - 34, "7004")
    c.setFont("Helvetica", 7)
    c.drawString(MARGIN + 4, header_y + 16, "Department of the Treasury")
    c.drawString(MARGIN + 4, header_y + 7, "Internal Revenue Service")

    # Center title
    center_x = MARGIN + left_col_w + (CONTENT_W - left_col_w - right_col_w) / 2
    c.setFont("Helvetica-Bold", 11.5)
    c.drawCentredString(center_x, top_y - 18, "Application for Automatic Extension of Time To File Certain")
    c.drawCentredString(center_x, top_y - 33, "Business Income Tax, Information, and Other Returns")
    c.setFont("Helvetica", 8)
    c.drawCentredString(center_x, header_y + 11, "Prepared via TaxHoss.com Self-File Utility (Electronic Filing Preview)")

    # Right OMB box
    right_x = MARGIN + CONTENT_W - right_col_w + 8
    c.setFont("Helvetica", 8)
    c.drawString(right_x, top_y - 18, "OMB No. 1545-0233")
    c.setFont("Helvetica-Bold", 9)
    c.drawString(right_x, top_y - 36, f"Tax Year: {req.tax_year}")
    c.setFont("Helvetica", 7.5)
    c.drawString(right_x, header_y + 10, "No signature required")

    # Taxpayer Identification Block
    y = header_y - 12
    id_h = 104
    id_y = y - id_h
    c.setLineWidth(0.75)
    c.rect(MARGIN, id_y, CONTENT_W, id_h, stroke=1, fill=0)

    # Row 1: Entity Name | EIN | Name Control
    row1_y = y - 36
    c.line(MARGIN, row1_y, MARGIN + CONTENT_W, row1_y)
    ein_col_x = MARGIN + CONTENT_W - 195
    nc_col_x = MARGIN + CONTENT_W - 85
    c.line(ein_col_x, row1_y, ein_col_x, y)
    c.line(nc_col_x, row1_y, nc_col_x, y)

    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(MARGIN + 6, y - 11, "Legal Business Name (as registered with IRS)")
    c.drawString(ein_col_x + 6, y - 11, "Identifying Number (EIN)")
    c.drawString(nc_col_x + 6, y - 11, "IRS Name Control")

    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(MARGIN + 6, row1_y + 9, req.entity_name[:52])
    c.setFont("Courier-Bold", 11)
    c.drawString(ein_col_x + 6, row1_y + 9, val.normalized_ein or req.ein)
    c.drawString(nc_col_x + 6, row1_y + 9, val.effective_name_control)

    # Row 2: Street Address
    row2_y = row1_y - 34
    c.line(MARGIN, row2_y, MARGIN + CONTENT_W, row2_y)
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(MARGIN + 6, row1_y - 11, "Number, street, and room or suite no.")
    street_line = req.address.street + (f", {req.address.street2}" if req.address.street2 else "")
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 10)
    c.drawString(MARGIN + 6, row2_y + 9, street_line)

    # Row 3: City, State, ZIP
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#475569"))
    c.drawString(MARGIN + 6, row2_y - 11, "City or town, state, and ZIP code")
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 10)
    c.drawString(
        MARGIN + 6,
        id_y + 9,
        f"{req.address.city}, {req.address.state.upper()} {req.address.zip}",
    )

    # Part I Banner
    y = id_y - 18
    c.setFillColor(colors.HexColor("#0F172A"))
    c.rect(MARGIN, y - 20, CONTENT_W, 20, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(MARGIN + 8, y - 13, "Part I   Automatic Extension for Certain Business Income Tax, Information, and Other Returns")

    # Line 1
    y = y - 20
    part1_h = 46
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.75)
    c.rect(MARGIN, y - part1_h, CONTENT_W, part1_h, fill=0, stroke=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(MARGIN + 8, y - 17, "1")
    c.setFont("Helvetica", 9.5)
    c.drawString(MARGIN + 24, y - 17, "Enter the form code for the return listed below that this application is for:")
    c.setFont("Helvetica-Bold", 10)
    c.drawString(MARGIN + 24, y - 34, val.form_label or f"Form Code {req.form_code}")

    # Code Box
    code_box_x = MARGIN + CONTENT_W - 64
    c.setFillColor(colors.HexColor("#ECFDF5"))
    c.setStrokeColor(colors.HexColor("#059669"))
    c.setLineWidth(1.2)
    c.rect(code_box_x, y - 36, 48, 26, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#065F46"))
    c.setFont("Courier-Bold", 14)
    c.drawCentredString(code_box_x + 24, y - 28, req.form_code.strip())

    # Part II Banner
    y = y - part1_h - 14
    c.setFillColor(colors.HexColor("#0F172A"))
    c.rect(MARGIN, y - 20, CONTENT_W, 20, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(MARGIN + 8, y - 13, "Part II  All Filers Must Complete This Part")

    y = y - 20
    part2_h = 132
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.75)
    c.rect(MARGIN, y - part2_h, CONTENT_W, part2_h, fill=0, stroke=1)

    # Line 5a Tax Year
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(MARGIN + 8, y - 18, "5a")
    c.setFont("Helvetica", 9.5)
    if req.is_fiscal_year and req.tax_year_start and req.tax_year_end:
        year_text = (
            f"The application is for fiscal tax year beginning {req.tax_year_start.isoformat()} "
            f"and ending {req.tax_year_end.isoformat()}"
        )
    else:
        year_text = f"The application is for calendar year {req.tax_year}"
    c.drawString(MARGIN + 28, y - 18, year_text)

    # Lines 6, 7, 8 table
    lines = [
        ("6", "Tentative total tax", _fmt_usd(req.tentative_tax_usd)),
        ("7", "Total payments and credits", _fmt_usd(req.payments_and_credits_usd)),
        ("8", "Balance due (Subtract line 7 from line 6)", _fmt_usd(val.balance_due_usd)),
    ]
    line_y = y - 34
    amount_col_x = MARGIN + CONTENT_W - 115
    c.line(MARGIN, line_y, MARGIN + CONTENT_W, line_y)
    for num, label, amt in lines:
        next_y = line_y - 32
        c.line(amount_col_x, next_y, amount_col_x, line_y)
        if num != "8":
            c.line(MARGIN, next_y, MARGIN + CONTENT_W, next_y)
        c.setFont("Helvetica-Bold", 9.5)
        c.drawString(MARGIN + 8, next_y + 11, num)
        c.setFont("Helvetica-Bold" if num == "8" else "Helvetica", 9.5)
        c.drawString(MARGIN + 28, next_y + 11, label)
        c.setFont("Courier-Bold" if num == "8" else "Courier", 10.5)
        c.drawRightString(MARGIN + CONTENT_W - 10, next_y + 11, amt)
        line_y = next_y

    # Extension Summary & Filing Reference Box
    y = y - part2_h - 18
    sum_h = 104
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.setLineWidth(1)
    c.roundRect(MARGIN, y - sum_h, CONTENT_W, sum_h, 6, fill=1, stroke=1)

    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(MARGIN + 12, y - 19, "Extension Summary & Filing Reference")

    c.setFont("Helvetica", 9)
    c.setFillColor(colors.HexColor("#334155"))
    orig_str = val.original_due_date.isoformat() if val.original_due_date else "N/A"
    ext_str = val.extended_due_date.isoformat() if val.extended_due_date else "N/A"
    c.drawString(MARGIN + 12, y - 38, f"Original Return Due Date: {orig_str}")
    c.drawString(MARGIN + 260, y - 38, f"Extended Due Date (if accepted): {ext_str}")
    c.drawString(MARGIN + 12, y - 56, f"TaxHoss Filing ID: {record.filing_id}")
    c.drawString(MARGIN + 260, y - 56, f"Confirmation Email: {req.receipt_email}")
    c.drawString(
        MARGIN + 12,
        y - 74,
        f"Draft Status: {record.status.upper()}  |  Expires (UTC): {record.expires_at.strftime('%Y-%m-%d %H:%M UTC')}",
    )
    c.setFont("Helvetica-Oblique", 8)
    c.setFillColor(colors.HexColor("#64748B"))
    c.drawString(
        MARGIN + 12,
        y - 92,
        "Note: Form 7004 extends time to FILE, not time to PAY. No taxpayer signature (Form 8879-PE) is required.",
    )

    # Footer compliance notice
    c.setFont("Helvetica", 7.5)
    c.setFillColor(colors.HexColor("#64748B"))
    c.drawCentredString(
        PAGE_W / 2,
        MARGIN + 14,
        "TaxHoss.com operates strictly as a self-file mechanical validation & e-file transmission utility (IRC §7701(a)(36)).",
    )
    if record.sandbox_mode:
        c.drawCentredString(
            PAGE_W / 2,
            MARGIN + 3,
            "PRE-LAUNCH SANDBOX PREVIEW — Pending IRS MeF Certification. Not yet an Authorized IRS e-file Provider.",
        )

    _draw_watermark(c, "DRAFT PREVIEW — DO NOT MAIL")
    c.showPage()
    c.save()
    return buf.getvalue()


def render_irs_acceptance_receipt_pdf(record: FilingRecord) -> bytes:
    """
    Render the IRS Form 7004 Electronic Filing Acceptance Confirmation PDF.
    Clearly marks sandbox simulations per IRS Pub. 3112.
    """
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    req = record.request_payload
    val = record.validation

    c.setTitle(f"IRS Form 7004 Acceptance Confirmation - {req.entity_name}")
    c.setAuthor("TaxHoss.com")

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

    # Recordkeeping note
    note_y = table_bottom - 38
    c.setFillColor(colors.HexColor("#334155"))
    c.setFont("Helvetica", 8.5)
    c.drawString(
        MARGIN,
        note_y + 12,
        "Retain this confirmation PDF with your entity's tax records as proof of timely Form 7004 electronic filing.",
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
