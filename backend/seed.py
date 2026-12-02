from __future__ import annotations

import json
import random
import uuid
from pathlib import Path
from typing import Any

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from backend.config import DB_PATH, RENDER_DIR, SAMPLE_INVOICES_DIR, UPLOAD_DIR
from backend.database import db_session, init_db


DEMO_SCENARIOS: list[dict[str, Any]] = [
    {
        "id": "happy_path",
        "badge": "Happy Path",
        "title": "Clean Digital Invoice (Exact Match)",
        "subtitle": "Apex Cloud Systems · INV-2026-4401 · $12,960.00 → PO-2026-101",
        "filename": "01_happy_path_apex_cloud.pdf",
        "expected_decision": "APPROVE",
        "category": "Happy Path",
    },
    {
        "id": "ec1a_partial_ok",
        "badge": "Edge Case 1A",
        "title": "Split Shipment #1 (Partial PO Draw)",
        "subtitle": "NorthStar Hardware · INV-NS-701 · $6,000 of $10,000 PO-2026-1042",
        "filename": "02a_partial_inv_shipment1.pdf",
        "expected_decision": "APPROVE",
        "category": "Stateful PO Balance",
    },
    {
        "id": "ec1b_partial_overdraw",
        "badge": "Edge Case 1B",
        "title": "Split Shipment #2 (PO Overdraw)",
        "subtitle": "NorthStar Hardware · INV-NS-718 · $5,000 vs $4,000 Remaining",
        "filename": "02b_partial_inv_overdraw.pdf",
        "expected_decision": "REJECT",
        "category": "Stateful PO Balance",
    },
    {
        "id": "ec2_duplicate_scan",
        "badge": "Edge Case 2",
        "title": "Skewed Scan Near-Duplicate (INV-BB9-REV)",
        "subtitle": "Vanguard Freight · Scanned PDF · Matches historical INV-889",
        "filename": "03b_vanguard_resubmitted_scan.pdf",
        "expected_decision": "REJECT",
        "category": "Fraud & Duplicate",
    },
    {
        "id": "ec2b_exact_duplicate",
        "badge": "Edge Case 2B",
        "title": "Exact Duplicate Resubmission (INV-889)",
        "subtitle": "Vanguard Freight · Same invoice number, amount, and line items as historical INV-889",
        "filename": "03a_vanguard_original_digital.pdf",
        "expected_decision": "REJECT",
        "category": "Fraud & Duplicate",
    },
    {
        "id": "ec3a_tolerance_ok",
        "badge": "Edge Case 3A",
        "title": "Minor Variance Within 2% Tolerance",
        "subtitle": "Meridian Design · INV-MDS-312 · $5,040 vs $5,000 PO (+0.8%)",
        "filename": "04a_meridian_within_tolerance.pdf",
        "expected_decision": "APPROVE",
        "category": "Tolerance & Math",
    },
    {
        "id": "ec3b_math_error",
        "badge": "Edge Case 3B",
        "title": "Internal Math / Tax Discrepancy",
        "subtitle": "Meridian Design · INV-MDS-319 · Stated $4,650 vs Calc $4,400",
        "filename": "04b_meridian_math_error.pdf",
        "expected_decision": "REJECT",
        "category": "Tolerance & Math",
    },
    {
        "id": "ec4_fuzzy_po_scan",
        "badge": "Edge Case 4",
        "title": "Scanned PDF with Typo PO & Semantic Match",
        "subtitle": "Nimbus Consulting · Typo PO-2026-89 → Suggests PO-2026-98",
        "filename": "05_nimbus_fuzzy_po_scan.pdf",
        "expected_decision": "FLAG_FOR_REVIEW",
        "category": "Implicit PO Matching",
    },
    {
        "id": "ec5_missing_fields",
        "badge": "Edge Case 5",
        "title": "Missing Invoice Number, Date & Total",
        "subtitle": "Apex Cloud Systems · Critical fields absent · No guessing",
        "filename": "06_missing_critical_fields.pdf",
        "expected_decision": "FLAG_FOR_REVIEW",
        "category": "Missing Information",
    },
    {
        "id": "ec6_unapproved_vendor",
        "badge": "Edge Case 6",
        "title": "Unknown / Pending Vendor",
        "subtitle": "BluePeak Analytics · Not active in vendor master · No PO commit",
        "filename": "08_unapproved_vendor.pdf",
        "expected_decision": "FLAG_FOR_REVIEW",
        "category": "Vendor Approval",
    },
    {
        "id": "format_bundled_tax_inclusive",
        "badge": "Format Demo 1",
        "title": "Bundled Line Item with Tax Included",
        "subtitle": "Nimbus Cloud Consulting · One bundled gross line · No separate tax row",
        "filename": "09_bundled_tax_inclusive.pdf",
        "expected_decision": "APPROVE",
        "category": "Invoice Formats",
    },
    {
        "id": "format_implicit_po",
        "badge": "Format Demo 2",
        "title": "Invoice without an Explicit PO",
        "subtitle": "Nimbus Cloud Consulting · Suggested PO from vendor, scope, and amount",
        "filename": "10_implicit_po.pdf",
        "expected_decision": "FLAG_FOR_REVIEW",
        "category": "Invoice Formats",
    },
    {
        "id": "format_scanned_image",
        "badge": "Format Demo 3",
        "title": "Scanned Invoice Image (PNG)",
        "subtitle": "Nimbus Cloud Consulting · Raster image · Windows OCR extraction",
        "filename": "11_scanned_image.png",
        "expected_decision": "APPROVE",
        "category": "Invoice Formats",
    },
]


def _draw_invoice_pdf(
    output_path: Path,
    *,
    vendor_name: str,
    vendor_address: list[str],
    vendor_tax_id: str,
    invoice_number: str | None,
    invoice_date: str | None,
    due_date: str,
    po_number: str | None,
    line_items: list[tuple[str, float, float, float]],
    subtotal: float,
    tax_label: str | None,
    tax_amount: float | None,
    stated_total: float | None,
    notes: str,
    accent_hex: str = "#1E3A8A",
) -> None:
    c = canvas.Canvas(str(output_path), pagesize=LETTER)
    width, height = LETTER
    accent = colors.HexColor(accent_hex)
    slate = colors.HexColor("#334155")
    muted = colors.HexColor("#64748B")
    border = colors.HexColor("#CBD5E1")
    bg_light = colors.HexColor("#F8FAFC")

    # Top accent bar
    c.setFillColor(accent)
    c.rect(0, height - 18, width, 18, fill=1, stroke=0)

    # Vendor Header
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 20)
    c.drawString(0.75 * inch, height - 0.85 * inch, vendor_name)

    c.setFillColor(muted)
    c.setFont("Helvetica", 10)
    y_addr = height - 1.08 * inch
    for line in vendor_address:
        c.drawString(0.75 * inch, y_addr, line)
        y_addr -= 14
    c.drawString(0.75 * inch, y_addr, f"Tax ID: {vendor_tax_id}")

    # INVOICE Title & Metadata Box
    c.setFillColor(accent)
    c.setFont("Helvetica-Bold", 24)
    c.drawRightString(width - 0.75 * inch, height - 0.85 * inch, "INVOICE")

    meta_y = height - 1.15 * inch
    meta_rows = [
        (label, value)
        for label, value in [
            ("Invoice No:", invoice_number),
            ("Invoice Date:", invoice_date),
            ("Due Date:", due_date),
            ("PO Reference:", po_number),
        ]
        if value
    ]
    for label, val in meta_rows:
        c.setFillColor(muted)
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(width - 2.1 * inch, meta_y, label)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica-Bold", 10.5)
        c.drawRightString(width - 0.75 * inch, meta_y, val)
        meta_y -= 16

    # Bill To block
    bill_y = height - 2.25 * inch
    c.setFillColor(bg_light)
    c.setStrokeColor(border)
    c.roundRect(0.75 * inch, bill_y - 54, width - 1.5 * inch, 66, 6, fill=1, stroke=1)
    c.setFillColor(accent)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(0.95 * inch, bill_y - 8, "BILL TO")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(0.95 * inch, bill_y - 24, "Zamp Enterprise Operations Inc.")
    c.setFillColor(slate)
    c.setFont("Helvetica", 10)
    c.drawString(0.95 * inch, bill_y - 39, "548 Market Street, Suite 41200, San Francisco, CA 94104  |  ap@zamp-corp.example")

    # Line items table header
    tbl_y = bill_y - 95
    c.setFillColor(accent)
    c.rect(0.75 * inch, tbl_y, width - 1.5 * inch, 24, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(0.90 * inch, tbl_y + 7, "Description")
    c.drawRightString(5.15 * inch, tbl_y + 7, "Qty")
    c.drawRightString(6.30 * inch, tbl_y + 7, "Unit Price")
    c.drawRightString(7.55 * inch, tbl_y + 7, "Amount")

    row_y = tbl_y - 24
    for idx, (desc, qty, unit_price, line_total) in enumerate(line_items):
        if idx % 2 == 1:
            c.setFillColor(bg_light)
            c.rect(0.75 * inch, row_y - 4, width - 1.5 * inch, 24, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.setFont("Helvetica", 10.5)
        c.drawString(0.90 * inch, row_y + 4, desc[:58])
        qty_str = f"{int(qty)}" if float(qty).is_integer() else f"{qty:.2f}"
        c.drawRightString(5.15 * inch, row_y + 4, qty_str)
        c.drawRightString(6.30 * inch, row_y + 4, f"${unit_price:,.2f}")
        c.drawRightString(7.55 * inch, row_y + 4, f"${line_total:,.2f}")
        c.setStrokeColor(border)
        c.line(0.75 * inch, row_y - 4, width - 0.75 * inch, row_y - 4)
        row_y -= 26

    # Totals block
    tot_y = row_y - 24
    c.setFillColor(slate)
    c.setFont("Helvetica", 10.5)
    c.drawRightString(6.30 * inch, tot_y, "Subtotal:")
    c.setFillColor(colors.HexColor("#0F172A"))
    c.drawRightString(7.55 * inch, tot_y, f"${subtotal:,.2f}")

    if tax_label is not None and tax_amount is not None:
        tot_y -= 20
        c.setFillColor(slate)
        c.drawRightString(6.30 * inch, tot_y, tax_label)
        c.setFillColor(colors.HexColor("#0F172A"))
        c.drawRightString(7.55 * inch, tot_y, f"${tax_amount:,.2f}")

    tot_y -= 10
    c.setStrokeColor(accent)
    c.setLineWidth(1.5)
    c.line(4.9 * inch, tot_y, width - 0.75 * inch, tot_y)

    if stated_total is not None:
        tot_y -= 24
        c.setFillColor(accent)
        c.setFont("Helvetica-Bold", 13)
        c.drawRightString(6.30 * inch, tot_y, "Total Due (USD):")
        c.drawRightString(7.55 * inch, tot_y, f"${stated_total:,.2f}")

    # Notes
    note_y = tot_y - 60
    c.setFillColor(muted)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(0.75 * inch, note_y + 14, "NOTES & REMITTANCE INSTRUCTIONS")
    c.setFillColor(slate)
    c.setFont("Helvetica", 9.5)
    c.drawString(0.75 * inch, note_y, notes)

    # Footer
    c.setFillColor(muted)
    c.setFont("Helvetica", 8.5)
    c.drawCentredString(width / 2, 0.55 * inch, "Thank you for your business. Please include the invoice reference with ACH/Wire remittances.")
    c.save()


def _convert_pdf_to_scanned_pdf(src_pdf: Path, dst_pdf: Path, skew_deg: float, noise_sigma: float = 5.5) -> None:
    """Renders a clean PDF into a skewed, noisy image-only PDF with zero text layer."""
    doc = fitz.open(str(src_pdf))
    out_doc = fitz.open()
    rng = np.random.default_rng(42)

    for page in doc:
        pix = page.get_pixmap(dpi=200, alpha=False)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n).copy()

        # Subtle rotation around center with white paper background
        h, w = img.shape[:2]
        mat = cv2.getRotationMatrix2D((w / 2, h / 2), skew_deg, 0.97)
        rotated = cv2.warpAffine(img, mat, (w, h), borderMode=cv2.BORDER_CONSTANT, borderValue=(249, 248, 245))

        # Subtle scanner grain
        noise = rng.normal(0, noise_sigma, rotated.shape)
        noisy = np.clip(rotated.astype(np.float32) + noise, 0, 255).astype(np.uint8)

        # Slight warm paper tint / contrast adjustment
        pil_img = Image.fromarray(noisy)
        tmp_png = dst_pdf.with_name(f"{dst_pdf.stem}_{uuid.uuid4().hex}.tmp.png")
        pil_img.save(str(tmp_png), format="PNG")

        new_page = out_doc.new_page(width=page.rect.width, height=page.rect.height)
        new_page.insert_image(page.rect, filename=str(tmp_png))
        tmp_png.unlink(missing_ok=True)

    out_doc.save(str(dst_pdf))
    out_doc.close()
    doc.close()


def _convert_pdf_to_scanned_image(src_pdf: Path, dst_image: Path, skew_deg: float = 0.25, noise_sigma: float = 1.5) -> None:
    doc = fitz.open(str(src_pdf))
    pix = doc[0].get_pixmap(dpi=180, alpha=False)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n).copy()
    height, width = img.shape[:2]
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), skew_deg, 1.0)
    rotated = cv2.warpAffine(img, matrix, (width, height), borderMode=cv2.BORDER_CONSTANT, borderValue=(250, 250, 248))
    noise = np.random.default_rng(42).normal(0, noise_sigma, rotated.shape)
    scanned = np.clip(rotated.astype(np.float32) + noise, 0, 255).astype(np.uint8)
    Image.fromarray(scanned).save(str(dst_image), format="PNG")
    doc.close()


def generate_sample_invoices() -> None:
    """Generates the deterministic digital and scanned invoice scenarios."""
    # 1. Happy Path
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "01_happy_path_apex_cloud.pdf",
        vendor_name="Apex Cloud Systems Inc.",
        vendor_address=["350 Mission St, Floor 12", "San Francisco, CA 94105"],
        vendor_tax_id="US-94-3829104",
        invoice_number="INV-2026-4401",
        invoice_date="2026-11-20",
        due_date="2026-12-20",
        po_number="PO-2026-101",
        line_items=[
            ("Enterprise Cloud Platform Seat License (Q4)", 50, 200.00, 10000.00),
            ("Dedicated Implementation & SSO Onboarding", 1, 2000.00, 2000.00),
        ],
        subtotal=12000.00,
        tax_label="Sales Tax (8.0%):",
        tax_amount=960.00,
        stated_total=12960.00,
        notes="Terms: Net 30. All deliverables verified against Statement of Work #AC-2026-Q4.",
        accent_hex="#0F4C81",
    )

    # 2A. Partial Shipment #1 ($6,000 of $10,000)
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "02a_partial_inv_shipment1.pdf",
        vendor_name="NorthStar Precision Hardware",
        vendor_address=["820 Industrial Pkwy", "Austin, TX 78758"],
        vendor_tax_id="US-82-1194022",
        invoice_number="INV-NS-701",
        invoice_date="2026-11-10",
        due_date="2026-12-25",
        po_number="PO-2026-1042",
        line_items=[
            ("Rackmount Edge Server Node - Batch 1 (60 units)", 60, 100.00, 6000.00),
        ],
        subtotal=6000.00,
        tax_label="Tax (Resale Exempt):",
        tax_amount=0.00,
        stated_total=6000.00,
        notes="Partial Delivery 1 of 2 under PO-2026-1042. Remaining 40 units scheduled for Batch 2.",
        accent_hex="#1D4ED8",
    )

    # 2B. Partial Shipment #2 ($5,000 vs $4,000 remaining!)
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "02b_partial_inv_overdraw.pdf",
        vendor_name="NorthStar Precision Hardware",
        vendor_address=["820 Industrial Pkwy", "Austin, TX 78758"],
        vendor_tax_id="US-82-1194022",
        invoice_number="INV-NS-718",
        invoice_date="2026-11-24",
        due_date="2027-01-08",
        po_number="PO-2026-1042",
        line_items=[
            ("Rackmount Edge Server Node - Batch 2 (50 units)", 50, 100.00, 5000.00),
        ],
        subtotal=5000.00,
        tax_label="Tax (Resale Exempt):",
        tax_amount=0.00,
        stated_total=5000.00,
        notes="Batch 2 shipment. Includes 10 supplemental spare units requested by field ops.",
        accent_hex="#1D4ED8",
    )

    # 3A. Vanguard Original Digital Invoice (pre-seeded in history)
    vanguard_orig = SAMPLE_INVOICES_DIR / "03a_vanguard_original_digital.pdf"
    _draw_invoice_pdf(
        vanguard_orig,
        vendor_name="Vanguard Logistics & Freight",
        vendor_address=["1440 Harbor Blvd", "Newark, NJ 07114"],
        vendor_tax_id="US-71-5520193",
        invoice_number="INV-889",
        invoice_date="2026-11-05",
        due_date="2026-12-05",
        po_number="PO-2026-889",
        line_items=[
            ("Cross-Country Cold-Chain Freight Lane (East-West)", 4, 1100.00, 4400.00),
        ],
        subtotal=4400.00,
        tax_label="Fuel & Transit Tax (5.0%):",
        tax_amount=220.00,
        stated_total=4620.00,
        notes="Bill of Lading #BOL-99210 attached. Standard Net 30 settlement.",
        accent_hex="#0F766E",
    )

    # 3B. Vanguard Re-submitted Skewed Scan with OCR-mutated ID INV-BB9-REV
    vanguard_tmp = SAMPLE_INVOICES_DIR / f"_tmp_vanguard_scan_src_{uuid.uuid4().hex}.pdf"
    _draw_invoice_pdf(
        vanguard_tmp,
        vendor_name="Vanguard Logistics & Freight",
        vendor_address=["1440 Harbor Blvd", "Newark, NJ 07114"],
        vendor_tax_id="US-71-5520193",
        invoice_number="INV-BB9-REV",
        invoice_date="2026-11-18",
        due_date="2026-12-18",
        po_number="PO-2026-889",
        line_items=[
            ("Cross-Country Cold-Chain Freight Lane (East-West)", 4, 1100.00, 4400.00),
        ],
        subtotal=4400.00,
        tax_label="Fuel & Transit Tax (5.0%):",
        tax_amount=220.00,
        stated_total=4620.00,
        notes="Re-issued scan copy for accounts receivable reconciliation.",
        accent_hex="#0F766E",
    )
    _convert_pdf_to_scanned_pdf(
        vanguard_tmp,
        SAMPLE_INVOICES_DIR / "03b_vanguard_resubmitted_scan.pdf",
        skew_deg=2.1,
        noise_sigma=4.5,
    )
    vanguard_tmp.unlink(missing_ok=True)

    # 4A. Meridian Within 2% Tolerance ($5,040 vs $5,000 PO = +0.8%)
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "04a_meridian_within_tolerance.pdf",
        vendor_name="Meridian Design Studio",
        vendor_address=["77 Mercer St, Studio 4B", "New York, NY 10012"],
        vendor_tax_id="US-45-9918204",
        invoice_number="INV-MDS-312",
        invoice_date="2026-11-22",
        due_date="2026-12-07",
        po_number="PO-2026-505",
        line_items=[
            ("Brand System & Enterprise UI Kit Retainer", 1, 5000.00, 5000.00),
            ("Express Courier Print Proof Delivery", 1, 40.00, 40.00),
        ],
        subtotal=5040.00,
        tax_label="Tax (0.0% Services):",
        tax_amount=0.00,
        stated_total=5040.00,
        notes="Includes $40.00 pass-through overnight proof courier fee per SOW allowance.",
        accent_hex="#4338CA",
    )

    # 4B. Meridian Internal Math Error ($4,000 + $400 = $4,400, but Stated Total = $4,650)
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "04b_meridian_math_error.pdf",
        vendor_name="Meridian Design Studio",
        vendor_address=["77 Mercer St, Studio 4B", "New York, NY 10012"],
        vendor_tax_id="US-45-9918204",
        invoice_number="INV-MDS-319",
        invoice_date="2026-11-23",
        due_date="2026-12-08",
        po_number="PO-2026-506",
        line_items=[
            ("Senior UX Architecture & Design Sprint Hours", 40, 100.00, 4000.00),
        ],
        subtotal=4000.00,
        tax_label="Design Services Tax (10.0%):",
        tax_amount=400.00,
        stated_total=4650.00,  # Intentional $250 math discrepancy!
        notes="Billing for November UX sprint. Remit via ACH within 15 days.",
        accent_hex="#4338CA",
    )

    # 5. Nimbus Scanned PDF with Typo PO-2026-89 & Semantic Line-Item Description
    nimbus_tmp = SAMPLE_INVOICES_DIR / f"_tmp_nimbus_scan_src_{uuid.uuid4().hex}.pdf"
    _draw_invoice_pdf(
        nimbus_tmp,
        vendor_name="Nimbus Cloud Consulting",
        vendor_address=["400 Westlake Ave N", "Seattle, WA 98109"],
        vendor_tax_id="US-63-4401982",
        invoice_number="INV-NCC-904",
        invoice_date="2026-11-25",
        due_date="2026-12-25",
        po_number="PO-2026-89",  # Typo for PO-2026-98!
        line_items=[
            ("Q4 Cloud Server Migration & Container Cluster Provisioning", 1, 7500.00, 7500.00),
        ],
        subtotal=7500.00,
        tax_label="Tax (0.0% Consulting):",
        tax_amount=0.00,
        stated_total=7500.00,
        notes="Completed cloud infrastructure migration milestone. Please confirm PO allocation.",
        accent_hex="#0369A1",
    )
    _convert_pdf_to_scanned_pdf(
        nimbus_tmp,
        SAMPLE_INVOICES_DIR / "05_nimbus_fuzzy_po_scan.pdf",
        skew_deg=-1.5,
        noise_sigma=4.0,
    )
    nimbus_tmp.unlink(missing_ok=True)

    # 6. Invoice with no invoice number, invoice date, or stated total.
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "06_missing_critical_fields.pdf",
        vendor_name="Apex Cloud Systems Inc.",
        vendor_address=["350 Mission St, Floor 12", "San Francisco, CA 94105"],
        vendor_tax_id="US-94-3829104",
        invoice_number=None,
        invoice_date=None,
        due_date="",
        po_number="PO-2026-101",
        line_items=[
            ("Enterprise Cloud Platform Seat License (Q4)", 50, 200.00, 10000.00),
            ("Dedicated Implementation & SSO Onboarding", 1, 2000.00, 2000.00),
        ],
        subtotal=12000.00,
        tax_label="Sales Tax (8.0%):",
        tax_amount=960.00,
        stated_total=None,
        notes="Please contact accounts receivable for a corrected invoice.",
        accent_hex="#0F4C81",
    )

    # 8. Registered vendor whose onboarding is still pending.
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "08_unapproved_vendor.pdf",
        vendor_name="BluePeak Analytics",
        vendor_address=["515 Market Street, Suite 900", "San Francisco, CA 94105"],
        vendor_tax_id="US-90-1234567",
        invoice_number="BPA-2026-1201",
        invoice_date="2026-12-01",
        due_date="2026-12-31",
        po_number=None,
        line_items=[("Cloud reporting and analytics implementation package", 1, 4200.00, 4200.00)],
        subtotal=4200.00,
        tax_label="Sales Tax (8.0%):",
        tax_amount=336.00,
        stated_total=4536.00,
        notes="New supplier onboarding invoice.",
        accent_hex="#7C3AED",
    )

    # 9. A bundled invoice uses one gross line; tax is embedded and not shown separately.
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "09_bundled_tax_inclusive.pdf",
        vendor_name="Nimbus Cloud Consulting",
        vendor_address=["400 Westlake Ave N", "Seattle, WA 98109"],
        vendor_tax_id="US-63-4401982",
        invoice_number="INV-NCC-BND-26",
        invoice_date="2026-12-01",
        due_date="2026-12-31",
        po_number="PO-2026-74",
        line_items=[("Annual SOC2 Security Penetration Audit bundle (tax included)", 1, 14000.00, 14000.00)],
        subtotal=14000.00,
        tax_label=None,
        tax_amount=None,
        stated_total=14000.00,
        notes="Applicable tax is embedded in the gross bundle price and is not itemized separately.",
        accent_hex="#0F766E",
    )

    # 10. A missing PO reference can only produce a suggestion, never an automatic match.
    _draw_invoice_pdf(
        SAMPLE_INVOICES_DIR / "10_implicit_po.pdf",
        vendor_name="Nimbus Cloud Consulting",
        vendor_address=["400 Westlake Ave N", "Seattle, WA 98109"],
        vendor_tax_id="US-63-4401982",
        invoice_number="INV-NCC-IMP-126",
        invoice_date="2026-12-02",
        due_date="2027-01-01",
        po_number=None,
        line_items=[("Annual SOC2 Security Penetration Audit", 1, 6500.00, 6500.00)],
        subtotal=6500.00,
        tax_label=None,
        tax_amount=None,
        stated_total=6500.00,
        notes="PO reference omitted. Scope is the annual SOC2 security audit.",
        accent_hex="#0F766E",
    )

    # 11. Raster-only upload to exercise the image OCR path.
    image_source = SAMPLE_INVOICES_DIR / f"_tmp_image_source_{uuid.uuid4().hex}.pdf"
    try:
        c = canvas.Canvas(str(image_source), pagesize=LETTER)
        width, height = LETTER
        c.setFillColor(colors.HexColor("#0F766E"))
        c.rect(42, height - 58, width - 84, 5, fill=1, stroke=0)
        lines = [
            "Nimbus Cloud Consulting",
            "INVOICE",
            "Invoice No: INV-NCC-78123",
            "Invoice Date: 2026-12-03",
            "Due Date: 2027-01-02",
            "PO Reference: PO-2026-74",
            "Tax ID: US-63-4401982",
            "Bill To: Zamp Enterprise Operations Inc.",
            "Description / Qty / Unit Price / Amount",
            "SOC2 Security Audit Controls Evidence Pack 1 $6,000.00 $6,000.00",
            "Subtotal: $6,000.00",
            "Tax is included in the gross line amount and is not stated separately.",
            "Grand Total: $6,000.00",
            "Terms: Net 30",
        ]
        y = height - 92
        for index, line in enumerate(lines):
            c.setFillColor(colors.HexColor("#0F172A"))
            c.setFont("Helvetica-Bold" if index in (0, 1) else "Helvetica", 14 if index == 0 else 11)
            c.drawString(48, y, line)
            y -= 27 if index in (0, 1) else 25
        c.save()
        _convert_pdf_to_scanned_image(image_source, SAMPLE_INVOICES_DIR / "11_scanned_image.png")
    finally:
        image_source.unlink(missing_ok=True)


def reset_and_seed_database(db_path: Path = DB_PATH) -> dict[str, Any]:
    """Wipes operational tables, re-seeds Vendors, POs, and historical INV-889, and regenerates sample PDFs."""
    init_db(db_path)
    generate_sample_invoices()

    with db_session(db_path) as conn:
        conn.execute("DELETE FROM invoice_runs;")
        conn.execute("DELETE FROM po_line_items;")
        conn.execute("DELETE FROM purchase_orders;")
        conn.execute("DELETE FROM vendors;")

        vendors = [
            ("VND-101", "Apex Cloud Systems Inc.", json.dumps(["Apex Cloud", "Apex Cloud Systems"]), "US-94-3829104", "Net 30", "ACTIVE", "billing@apexcloud.example"),
            ("VND-102", "NorthStar Precision Hardware", json.dumps(["NorthStar Hardware", "NorthStar Precision"]), "US-82-1194022", "Net 45", "ACTIVE", "ar@northstarhw.example"),
            ("VND-103", "Vanguard Logistics & Freight", json.dumps(["Vanguard Logistics", "Vanguard Freight"]), "US-71-5520193", "Net 30", "ACTIVE", "invoices@vanguardfreight.example"),
            ("VND-104", "Meridian Design Studio", json.dumps(["Meridian Design", "Meridian Studio"]), "US-45-9918204", "Net 15", "ACTIVE", "finance@meridiandesign.example"),
            ("VND-105", "Nimbus Cloud Consulting", json.dumps(["Nimbus Consulting", "Nimbus Cloud"]), "US-63-4401982", "Net 30", "ACTIVE", "billing@nimbuscloud.example"),
            ("VND-106", "BluePeak Analytics", json.dumps(["BluePeak Data"]), "US-90-1234567", "Net 30", "PENDING_APPROVAL", "ap@bluepeakanalytics.example"),
        ]
        conn.executemany(
            "INSERT INTO vendors (vendor_id, name, aliases_json, tax_id, payment_terms, status, email) VALUES (?, ?, ?, ?, ?, ?, ?)",
            vendors,
        )

        pos = [
            ("PO-2026-101", "VND-101", "Q4 Enterprise Cloud Seats (50x) + Dedicated Onboarding", "USD", 12000.00, 8.0, 960.00, 12960.00, 0.00, "OPEN", "2026-10-15T09:00:00Z"),
            ("PO-2026-1042", "VND-102", "Rackmount Edge Server Nodes (100x @ $100)", "USD", 10000.00, 0.0, 0.00, 10000.00, 0.00, "OPEN", "2026-10-20T11:30:00Z"),
            ("PO-2026-889", "VND-103", "Cross-Country Cold-Chain Freight Lane (East-West)", "USD", 4400.00, 5.0, 220.00, 4620.00, 4620.00, "FULFILLED", "2026-10-28T14:15:00Z"),
            ("PO-2026-505", "VND-104", "Brand System & Enterprise UI Kit Retainer", "USD", 5000.00, 0.0, 0.00, 5000.00, 0.00, "OPEN", "2026-11-01T10:00:00Z"),
            ("PO-2026-506", "VND-104", "Senior UX Architecture & Design Sprint (40 hrs)", "USD", 4000.00, 10.0, 400.00, 4400.00, 0.00, "OPEN", "2026-11-03T16:20:00Z"),
            ("PO-2026-98", "VND-105", "AWS Infrastructure Setup & VPC Cloud Migration - Q4", "USD", 7500.00, 0.0, 0.00, 7500.00, 0.00, "OPEN", "2026-11-04T08:45:00Z"),
            ("PO-2026-74", "VND-105", "Annual SOC2 Security Penetration Audit", "USD", 14000.00, 0.0, 0.00, 14000.00, 0.00, "OPEN", "2026-10-10T13:00:00Z"),
        ]
        conn.executemany(
            """
            INSERT INTO purchase_orders
            (po_number, vendor_id, description, currency, subtotal_amount, tax_rate_pct, tax_amount, total_amount, committed_amount, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            pos,
        )

        po_items = [
            ("PO-2026-101", "Enterprise Cloud Platform Seat License (Q4)", 50, 200.00, 10000.00),
            ("PO-2026-101", "Dedicated Implementation & SSO Onboarding", 1, 2000.00, 2000.00),
            ("PO-2026-1042", "Rackmount Edge Server Node", 100, 100.00, 10000.00),
            ("PO-2026-889", "Cross-Country Cold-Chain Freight Lane (East-West)", 4, 1100.00, 4400.00),
            ("PO-2026-505", "Brand System & Enterprise UI Kit Retainer", 1, 5000.00, 5000.00),
            ("PO-2026-506", "Senior UX Architecture & Design Sprint Hours", 40, 100.00, 4000.00),
            ("PO-2026-98", "AWS Infrastructure Setup & VPC Cloud Server Migration", 1, 7500.00, 7500.00),
            ("PO-2026-74", "Annual SOC2 Security Penetration Audit", 1, 14000.00, 14000.00),
        ]
        conn.executemany(
            "INSERT INTO po_line_items (po_number, description, quantity, unit_price, line_total) VALUES (?, ?, ?, ?, ?)",
            po_items,
        )

        # Pre-seed historical baseline run INV-889 so Edge Case 2 duplicate scan detects it immediately
        vanguard_pdf = SAMPLE_INVOICES_DIR / "03a_vanguard_original_digital.pdf"
        baseline_result = {
            "run_id": "run-seed-889",
            "filename": "03a_vanguard_original_digital.pdf",
            "created_at": "2026-11-05T15:42:10Z",
            "decision": "APPROVE",
            "decision_reason": "All 6 deterministic checks passed. Exact match to PO-2026-889 ($4,620.00).",
            "executive_summary": "Approved INV-889 from Vanguard Logistics & Freight for $4,620.00 against PO-2026-889. Line items, 5.0% tax, and PO remaining balance reconciled with $0.00 variance.",
            "vendor_email_draft": None,
            "total_duration_ms": 412,
            "page_count": 1,
            "page_image_urls": [],
            "extracted": {
                "invoice_number": "INV-889",
                "invoice_date": "2026-11-05",
                "due_date": "2026-12-05",
                "vendor_name": "Vanguard Logistics & Freight",
                "vendor_tax_id": "US-71-5520193",
                "po_number": "PO-2026-889",
                "currency": "USD",
                "subtotal": 4400.00,
                "tax_amount": 220.00,
                "tax_rate_pct": 5.0,
                "total_amount": 4620.00,
                "notes": "Bill of Lading #BOL-99210 attached.",
                "line_items": [
                    {
                        "description": "Cross-Country Cold-Chain Freight Lane (East-West)",
                        "quantity": 4.0,
                        "unit_price": 1100.00,
                        "line_total": 4400.00,
                        "confidence": 0.99,
                    }
                ],
                "document_type": "DIGITAL_PDF",
                "extraction_method": "PyMuPDF Structural Parser",
                "ocr_applied": False,
                "skew_angle_deg": 0.0,
                "overall_confidence": 0.99,
                "citations": [],
                "raw_text": "Vanguard Logistics & Freight INV-889 PO-2026-889 Total $4,620.00",
            },
            "po_match": {
                "status": "EXACT_MATCH",
                "matched_po": {
                    "po_number": "PO-2026-889",
                    "vendor_id": "VND-103",
                    "vendor_name": "Vanguard Logistics & Freight",
                    "description": "Cross-Country Cold-Chain Freight Lane (East-West)",
                    "total_amount": 4620.00,
                    "committed_amount": 4620.00,
                    "remaining_balance": 0.00,
                    "status": "FULFILLED",
                    "match_type": "EXACT",
                    "confidence": 1.0,
                    "breakdown": {"po_number_similarity": 1.0, "vendor_match": 1.0, "amount_similarity": 1.0},
                    "line_items": [],
                },
                "candidates": [],
                "reasoning": "Exact PO reference PO-2026-889 matched for vendor Vanguard Logistics & Freight.",
            },
            "validation_rules": [
                {
                    "rule_id": "R1_SCHEMA",
                    "rule_name": "Required Fields & Schema Completeness",
                    "category": "SCHEMA",
                    "status": "PASS",
                    "expected_value": "All required fields present",
                    "actual_value": "INV-889, 2026-11-05, $4,620.00",
                    "formula": "all([invoice_number, invoice_date, vendor_name, total_amount > 0])",
                    "message": "All mandatory AP invoice fields extracted cleanly.",
                    "details": {},
                }
            ],
            "stages": [],
            "hitl_resolved": False,
            "hitl_action": None,
            "hitl_note": None,
        }

        conn.execute(
            """
            INSERT INTO invoice_runs
            (run_id, filename, file_path, created_at, invoice_number, invoice_date, vendor_id, vendor_name,
             po_number, total_amount, currency, decision, decision_reason, executive_summary, vendor_email_draft,
             total_duration_ms, line_items_json, result_json, hitl_resolved, committed_to_po)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 1)
            """,
            (
                "run-seed-889",
                "03a_vanguard_original_digital.pdf",
                str(vanguard_pdf),
                "2026-11-05T15:42:10Z",
                "INV-889",
                "2026-11-05",
                "VND-103",
                "Vanguard Logistics & Freight",
                "PO-2026-889",
                4620.00,
                "USD",
                "APPROVE",
                baseline_result["decision_reason"],
                baseline_result["executive_summary"],
                None,
                412,
                json.dumps(baseline_result["extracted"]["line_items"]),
                json.dumps(baseline_result),
            ),
        )

    return {"vendors": 6, "purchase_orders": 7, "seeded_runs": 1, "sample_pdfs": len(DEMO_SCENARIOS)}
