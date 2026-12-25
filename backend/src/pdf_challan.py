"""Pure-Python GST Delivery Challan PDF generator and S3 Presigned URL service."""

from __future__ import annotations

import base64
import os
from typing import Any, Dict, List, Optional

import boto3

from config import AWS_REGION, CHALLAN_BUCKET, PRESIGNED_EXPIRY_SECONDS, now_ist_iso


def _pdf_escape(text: str) -> str:
    """Escape special characters for PDF literal strings."""
    cleaned = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in str(text))
    return cleaned.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_gst_challan_pdf(order: Dict[str, Any]) -> bytes:
    """Generate a valid, printable %PDF-1.4 GST Delivery Challan document in pure Python."""
    order_id = str(order.get("order_id", ""))
    challan_no = str(order.get("challan_number") or f"KT-CH-{order_id[:8].upper()}")
    market_date = str(order.get("market_date", ""))
    created_at = str(order.get("created_at", now_ist_iso()))
    status = str(order.get("status", "CONFIRMED"))

    merchant_name = str(order.get("merchant_name") or "Chennai Kasimedu Harbour Exports")
    merchant_gstin = str(order.get("merchant_gstin") or "33AABCK1234F1Z5")
    harbor = str(order.get("landing_center") or "Kasimedu Fishing Harbour, Chennai")

    buyer_name = str(order.get("buyer_business_name") or "B2B Seafood Buyer")
    buyer_gstin = str(order.get("buyer_gstin") or "UNREGISTERED-B2B")
    buyer_email = str(order.get("buyer_email") or "")

    species = str(order.get("species", ""))
    grade = str(order.get("grade", ""))
    weight_kg = f"{float(order.get('weight_kg', 0)):.2f}"
    crates = str(order.get("crates", 1))
    rate_per_kg = f"INR {float(order.get('rate_per_kg', 0)):,.2f}"
    net_fish = f"INR {float(order.get('net_fish_cost', 0)):,.2f}"
    ice_charge = f"INR {float(order.get('ice_charge', 0)):,.2f}"
    crate_dep = f"INR {float(order.get('crate_deposit', 0)):,.2f}"
    subtotal = f"INR {float(order.get('subtotal', 0)):,.2f}"
    gst_amt = f"INR {float(order.get('gst_amount', 0)):,.2f}"
    grand_total = f"INR {float(order.get('grand_total', 0)):,.2f}"

    cmds: List[str] = []

    def text(x: int, y: int, msg: str, font: str = "F1", size: int = 10, rgb: str = "0.1 0.14 0.2") -> None:
        cmds.append(f"BT /{font} {size} Tf {rgb} rg 1 0 0 1 {x} {y} Tm ({_pdf_escape(msg)}) Tj ET")

    def rect(x: int, y: int, w: int, h: int, fill_rgb: Optional[str] = None, stroke_rgb: Optional[str] = None) -> None:
        parts = []
        if fill_rgb:
            parts.append(f"{fill_rgb} rg")
        if stroke_rgb:
            parts.append(f"{stroke_rgb} RG")
        parts.append(f"{x} {y} {w} {h} re")
        if fill_rgb and stroke_rgb:
            parts.append("B")
        elif fill_rgb:
            parts.append("f")
        else:
            parts.append("S")
        cmds.append(" ".join(parts))

    def line(x1: int, y1: int, x2: int, y2: int, rgb: str = "0.82 0.86 0.9") -> None:
        cmds.append(f"0.75 w {rgb} RG {x1} {y1} m {x2} {y2} l S")

    # Header banner
    rect(40, 710, 515, 62, fill_rgb="0.043 0.235 0.365")
    text(56, 748, "KADALTRADE WHOLESALE SEAFOOD PORTAL", font="F2", size=15, rgb="1 1 1")
    text(56, 728, "GST DELIVERY CHALLAN & TAX INVOICE (B2B MORNING CATCH)", font="F1", size=9.5, rgb="0.75 0.92 0.95")
    text(415, 748, f"CHALLAN: {challan_no}", font="F2", size=10, rgb="0.96 0.78 0.25")
    text(415, 730, f"STATUS : {status}", font="F2", size=10, rgb="1 1 1")

    # Meta row
    rect(40, 658, 515, 42, fill_rgb="0.96 0.98 0.99", stroke_rgb="0.82 0.88 0.92")
    text(52, 682, f"Order ID: {order_id}", font="F2", size=9.5)
    text(52, 667, f"Market Date: {market_date} (IST)", font="F1", size=9)
    text(305, 682, f"Issued At: {created_at}", font="F1", size=9)
    text(305, 667, f"Supply Point: {harbor[:36]}", font="F1", size=9)

    # Supplier & Buyer blocks
    rect(40, 560, 250, 86, stroke_rgb="0.82 0.88 0.92")
    text(52, 630, "CONSIGNOR (MERCHANT SUPPLIER)", font="F2", size=8.5, rgb="0.05 0.45 0.45")
    text(52, 613, merchant_name[:38], font="F2", size=10)
    text(52, 597, f"GSTIN: {merchant_gstin}", font="F1", size=9)
    text(52, 581, f"Harbor: {harbor[:34]}", font="F1", size=9)
    text(52, 568, "State Code: 33 (Tamil Nadu)", font="F1", size=8.5)

    rect(305, 560, 250, 86, stroke_rgb="0.82 0.88 0.92")
    text(317, 630, "CONSIGNEE (B2B BUYER)", font="F2", size=8.5, rgb="0.05 0.45 0.45")
    text(317, 613, buyer_name[:38], font="F2", size=10)
    text(317, 597, f"GSTIN: {buyer_gstin}", font="F1", size=9)
    text(317, 581, f"Email: {buyer_email[:34]}", font="F1", size=9)
    text(317, 568, "Delivery Mode: Insulated Crates (Chilled)", font="F1", size=8.5)

    # Table Header
    rect(40, 516, 515, 26, fill_rgb="0.051 0.58 0.533")
    text(50, 525, "ITEM / SPECIES DESCRIPTION", font="F2", size=9, rgb="1 1 1")
    text(255, 525, "QTY (KG)", font="F2", size=9, rgb="1 1 1")
    text(330, 525, "CRATES", font="F2", size=9, rgb="1 1 1")
    text(395, 525, "RATE / KG", font="F2", size=9, rgb="1 1 1")
    text(480, 525, "AMOUNT", font="F2", size=9, rgb="1 1 1")

    # Line items
    rows = [
        (f"{species} ({grade})", f"{weight_kg} kg", crates, rate_per_kg, net_fish),
        ("Food-Grade Flake Ice & Chilled Packaging", "-", crates, "-", ice_charge),
        ("Returnable Insulated Crate Deposit", "-", crates, "-", crate_dep),
    ]
    y = 492
    for desc, qty_col, crate_col, rate_col, amt_col in rows:
        text(50, y, desc[:38], font="F1", size=9.5)
        text(255, y, qty_col, font="F3", size=9)
        text(335, y, crate_col, font="F3", size=9)
        text(395, y, rate_col, font="F3", size=9)
        text(475, y, amt_col, font="F3", size=9)
        line(40, y - 10, 555, y - 10)
        y -= 28

    # Totals summary box
    rect(305, 300, 250, 102, fill_rgb="0.97 0.99 1", stroke_rgb="0.75 0.85 0.9")
    text(320, 382, "Taxable Subtotal:", font="F1", size=9.5)
    text(455, 382, subtotal, font="F3", size=9.5)
    text(320, 362, "GST (5.0% IGST/CGST+SGST):", font="F1", size=9.5)
    text(455, 362, gst_amt, font="F3", size=9.5)
    line(315, 348, 545, 348, rgb="0.051 0.58 0.533")
    text(320, 324, "GRAND TOTAL (INR):", font="F2", size=11, rgb="0.043 0.235 0.365")
    text(448, 324, grand_total, font="F2", size=11, rgb="0.043 0.235 0.365")

    # Compliance & Footer
    text(42, 382, "COLD-CHAIN & TRACEABILITY NOTES", font="F2", size=9, rgb="0.043 0.235 0.365")
    text(42, 364, f"- Catch Lot ID: {order.get('catch_id', '')}", font="F1", size=8.5)
    text(42, 349, "- Packed in food-grade HDPE insulated crates at < 2 C.", font="F1", size=8.5)
    text(42, 334, "- Crate deposits are refundable upon empty return.", font="F1", size=8.5)
    text(42, 319, "- Digitally verified via KadalTrade Serverless Ledger.", font="F1", size=8.5)

    line(40, 100, 555, 100)
    text(40, 82, "Authorized Signatory (KadalTrade Digital Challan) - Computer generated, no physical signature required.", font="F1", size=8, rgb="0.45 0.5 0.56")

    stream_bytes = "\n".join(cmds).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R /F2 5 0 R /F3 6 0 R >> >> "
            b"/Contents 7 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n",
        b"6 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n",
        (
            f"7 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        ),
    ]

    buf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: List[int] = [0]
    for obj in objects:
        offsets.append(len(buf))
        buf.extend(obj)

    xref_pos = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)


def store_challan_and_get_url(order: Dict[str, Any], s3_client: Any = None) -> Dict[str, Any]:
    """Generate GST Delivery Challan PDF, upload to private S3 bucket, and return 15-min Presigned URL."""
    pdf_bytes = build_gst_challan_pdf(order)
    order_id = str(order["order_id"])
    challan_number = str(order.get("challan_number") or f"KT-CH-{order_id[:8].upper()}")
    object_key = f"challans/{order.get('market_date', 'unknown')}/{order_id}.pdf"
    bucket = os.environ.get("CHALLAN_BUCKET", CHALLAN_BUCKET)

    if bucket:
        client = s3_client or boto3.client("s3", region_name=os.environ.get("AWS_REGION", AWS_REGION))
        client.put_object(
            Bucket=bucket,
            Key=object_key,
            Body=pdf_bytes,
            ContentType="application/pdf",
            ContentDisposition=f'attachment; filename="{challan_number}.pdf"',
        )
        presigned_url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": object_key},
            ExpiresIn=PRESIGNED_EXPIRY_SECONDS,
        )
        return {
            "challan_number": challan_number,
            "s3_bucket": bucket,
            "s3_key": object_key,
            "presigned_url": presigned_url,
            "expires_in_seconds": PRESIGNED_EXPIRY_SECONDS,
            "content_type": "application/pdf",
            "storage_mode": "s3_presigned",
        }

    # Local offline fallback returns base64 PDF data URL + local download path
    b64 = base64.b64encode(pdf_bytes).decode("ascii")
    return {
        "challan_number": challan_number,
        "s3_bucket": "local-memory",
        "s3_key": object_key,
        "presigned_url": f"data:application/pdf;base64,{b64}",
        "expires_in_seconds": PRESIGNED_EXPIRY_SECONDS,
        "content_type": "application/pdf",
        "storage_mode": "local_data_url",
    }


def store_csv_report_and_get_url(
    csv_text: str, filename: str, s3_client: Any = None
) -> Dict[str, Any]:
    """Upload daily CSV ledger to private S3 bucket and return 15-min Presigned URL."""
    bucket = os.environ.get("CHALLAN_BUCKET", CHALLAN_BUCKET)
    object_key = f"reports/{filename}"
    csv_bytes = csv_text.encode("utf-8")

    if bucket:
        client = s3_client or boto3.client("s3", region_name=os.environ.get("AWS_REGION", AWS_REGION))
        client.put_object(
            Bucket=bucket,
            Key=object_key,
            Body=csv_bytes,
            ContentType="text/csv; charset=utf-8",
            ContentDisposition=f'attachment; filename="{filename}"',
        )
        presigned_url = client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": object_key},
            ExpiresIn=PRESIGNED_EXPIRY_SECONDS,
        )
        return {
            "filename": filename,
            "s3_bucket": bucket,
            "s3_key": object_key,
            "presigned_url": presigned_url,
            "expires_in_seconds": PRESIGNED_EXPIRY_SECONDS,
            "storage_mode": "s3_presigned",
        }

    b64 = base64.b64encode(csv_bytes).decode("ascii")
    return {
        "filename": filename,
        "s3_bucket": "local-memory",
        "s3_key": object_key,
        "presigned_url": f"data:text/csv;base64,{b64}",
        "expires_in_seconds": PRESIGNED_EXPIRY_SECONDS,
        "storage_mode": "local_data_url",
    }
