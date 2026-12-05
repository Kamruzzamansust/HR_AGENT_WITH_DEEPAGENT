"""A report's rows as CSV, XLSX or PDF. Text that a spreadsheet would run as a formula is neutralised; PDF text is escaped."""
import csv
import io
from datetime import date, datetime
from decimal import Decimal
from xml.sax.saxutils import escape

FORMATS = {"csv": "text/csv; charset=utf-8", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "pdf": "application/pdf"}
_FORMULA = ("=", "+", "-", "@", "\t", "\r")


def _cell(v):
    """Plain value for a file: numbers stay numbers; text that starts like a formula gets a leading quote (CSV/XLSX injection)."""
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, str) and v.startswith(_FORMULA):
        return "'" + v
    return v


def render(fmt: str, title: str, columns: list[str], rows: list[list], made: datetime) -> bytes:
    if fmt == "csv":
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow([_cell(c) for c in columns])
        w.writerows([[_cell(v) for v in r] for r in rows])
        return ("﻿" + out.getvalue()).encode()  # BOM: Excel reads it as UTF-8 (Bangla names)
    if fmt == "xlsx":
        from openpyxl import Workbook
        wb = Workbook(write_only=True)
        ws = wb.create_sheet(title="Report")
        ws.append([title])
        ws.append([f"Made {made:%Y-%m-%d %H:%M}"])
        ws.append([_cell(c) for c in columns])
        for r in rows:
            ws.append([_cell(v) for v in r])
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    if fmt == "pdf":
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle
        st = getSampleStyleSheet()
        small = st["BodyText"].clone("small", fontSize=7, leading=8.5)
        out = io.BytesIO()
        doc = SimpleDocTemplate(out, pagesize=landscape(A4), leftMargin=1.2 * cm, rightMargin=1.2 * cm, topMargin=1.2 * cm, bottomMargin=1.2 * cm, title=title)
        data = [[Paragraph(escape(str(c)), small) for c in columns]] + [[Paragraph(escape("" if v is None else str(_cell(v))), small) for v in r] for r in rows]
        t = LongTable(data, repeatRows=1, colWidths=[(landscape(A4)[0] - 2.4 * cm) / max(len(columns), 1)] * len(columns))
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0ec")), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        doc.build([Paragraph(escape(title), st["Title"]), Paragraph(escape(f"Made {made:%Y-%m-%d %H:%M}. Confidential."), st["Italic"]), Spacer(1, 0.4 * cm), t])
        return out.getvalue()
    raise ValueError(fmt)
