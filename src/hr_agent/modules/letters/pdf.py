"""A letter as a PDF: company heading, date, the approved text, a reference line. Text is escaped: no markup from templates or fields."""
import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


def render(company: str, issued: date, body: str, reference: str) -> bytes:
    out = io.BytesIO()
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=2.5 * cm, rightMargin=2.5 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                            title=reference, author=company)
    st = getSampleStyleSheet()
    parts = [Paragraph(escape(company), st["Title"]), Paragraph(escape(issued.strftime("%d %B %Y")), st["Normal"]), Spacer(1, 0.6 * cm)]
    for para in [p.strip() for p in body.replace("\r\n", "\n").split("\n\n") if p.strip()]:
        parts += [Paragraph(escape(para).replace("\n", "<br/>"), st["BodyText"]), Spacer(1, 0.3 * cm)]
    parts += [Spacer(1, 1 * cm), Paragraph(escape(f"Reference {reference}. Issued through the HR system."), st["Italic"])]
    doc.build(parts)
    return out.getvalue()
