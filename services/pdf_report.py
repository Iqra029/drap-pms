"""Certificate of analysis as a PDF with a verification QR code."""
import io
from datetime import datetime
from xml.sax.saxutils import escape

import pyqrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table


def build_pdf(sample, verify_url):
    styles = getSampleStyleSheet()
    cell = styles["BodyText"]

    def p(value):
        return Paragraph(escape(str(value)), cell)

    def table(rows, widths, header=False):
        style = [("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                 ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dbe7f3")))
        return Table([[p(c) for c in r] for r in rows], colWidths=widths, style=style,
                     repeatRows=1 if header else 0)

    product = sample.product
    info = [
        ["Sample code", sample.code], ["Product name", product.product_name],
        ["General name", product.general_name], ["Company", product.manufacturer.name],
        ["Registration no.", product.registration_no], ["Batch no.", sample.batch_no],
        ["Dosage form", product.dosage_form],
        ["Mfg / Expiry", f"{sample.mfg_date} / {sample.expiry_date}"],
        ["Quantity", f"{sample.quantity} {sample.unit}"],
        ["Cold chain", sample.cold_chain], ["Sender / Region", f"{sample.sender}, {sample.region}"],
        ["Received", f"{sample.date_received} by {sample.receiver.full_name}"],
        ["Risk at intake", f"{sample.risk_level} ({sample.risk_score:.0%})"],
    ]
    results = [["Test", "Limit", "Observed", "Result", "Remarks"]] + [
        [t.test_name, t.limit_text, t.value, t.result, t.remarks or ""] for t in sample.tests
    ]

    qr = io.BytesIO()
    pyqrcode.create(verify_url, error="M").png(qr, scale=5)
    qr.seek(0)

    out = io.BytesIO()
    SimpleDocTemplate(out, pagesize=A4, title=f"Report {sample.code}").build([
        Paragraph("Post Marketing Surveillance: Analysis Report", styles["Title"]),
        table(info, [120, 330]),
        Spacer(1, 14),
        Paragraph("Test results", styles["Heading2"]),
        table(results, [85, 105, 80, 50, 130], header=True),
        Spacer(1, 14),
        Paragraph(f"Overall result: <b>{sample.overall_result}</b>", styles["Heading2"]),
        Paragraph(f"Analyst: {escape(sample.analyst.full_name)}. "
                  f"Completed: {sample.completed_at:%Y-%m-%d %H:%M}. "
                  f"Generated: {datetime.now():%Y-%m-%d %H:%M}.", cell),
        Spacer(1, 10),
        Image(qr, width=95, height=95, hAlign="LEFT"),
        Paragraph("Scan to verify this report.", cell),
    ])
    out.seek(0)
    return out
