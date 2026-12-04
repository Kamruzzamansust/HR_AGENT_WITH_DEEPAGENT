"""Salary slip as a small PDF, rendered in memory (never written to disk: it is personal data)."""
import io
from html import escape

import pymupdf

_CSS = "body{font-family:sans-serif;font-size:10pt;color:#222} h1{font-size:16pt;margin:0} h2{font-size:11pt;margin:14px 0 4px} td{padding:3px 6px} .r{text-align:right} .total td{font-weight:bold;border-top:1px solid #444} .muted{color:#666;font-size:8.5pt}"


def _money(v: int) -> str:
    return f"{v:,}"


def _rows(items: list[tuple[str, int]]) -> str:
    return "".join(f"<tr><td>{escape(k)}</td><td class='r'>{_money(v)}</td></tr>" for k, v in items)


def render(slip: dict, company: str = "Meghna Digital Ltd.") -> bytes:
    e, d = slip["earnings"], slip["deductions"]
    html = (
        f"<h1>{escape(company)}</h1><p class='muted'>Salary slip, {escape(slip['month_name'])} ({escape(slip['status'])})</p>"
        f"<p>{escape(slip.get('employee_name', ''))}<br>{escape(slip['employee_code'])}, {escape(slip['designation'])}, {escape(slip['department'] or '-')}</p>"
        "<h2>Earnings (BDT)</h2><table width='100%'>"
        + _rows([("Basic", e["basic"]), ("House rent", e["house_rent"]), ("Medical", e["medical"]), ("Conveyance", e["conveyance"])])
        + f"<tr class='total'><td>Gross</td><td class='r'>{_money(e['gross'])}</td></tr>"
        + _rows([(f"Overtime ({slip['overtime_hours']} h)", e["overtime_pay"])] + ([("Bonuses, arrears, claims and loans", e["additions"])] if e.get("additions") else []))
        + "</table><h2>Deductions (BDT)</h2><table width='100%'>"
        + _rows([(f"Unpaid days ({slip['days_unpaid']:g})", d["absence"]), ("Income tax", d["tax"])]
                + ([("Provident fund", d["provident_fund"])] if d.get("provident_fund") else []) + [("Other", d["other"])])
        + f"</table><h2>Net pay</h2><table width='100%'><tr class='total'><td>Net pay (BDT)</td><td class='r'>{_money(slip['net_pay'])}</td></tr></table>"
        + (f"<p class='muted'>The company also paid {_money(slip['employer_provident_fund'])} BDT into your provident fund.</p>" if slip.get("employer_provident_fund") else "")
        + f"<p class='muted'>Computed under pay rules {escape(slip['rules_version'] or '-')}. Confidential: personal data. Questions: raise a payslip query with HR.</p>"
    )
    return pdf(html)


def pdf(html: str) -> bytes:
    """A4 PDF from simple HTML, in memory."""
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    story = pymupdf.Story(html=html, user_css=_CSS)
    page = pymupdf.paper_rect("a4")
    more = 1
    while more:
        dev = writer.begin_page(page)
        more, _ = story.place(page + (50, 50, -50, -50))
        story.draw(dev)
        writer.end_page()
    writer.close()
    doc = pymupdf.open("pdf", buf.getvalue())
    try:
        doc.subset_fonts()
    except Exception:  # fontTools missing: still compress
        pass
    out = doc.tobytes(garbage=4, deflate=True, deflate_fonts=True)
    doc.close()
    return out
