"""Generate a SYNTHETIC BRSR extract with a real table (reportlab Table) for table_cell tests.

    .venv/bin/python fixtures/table_cell/make_table_pdf.py   → fixtures/table_cell/brsr_table_synthetic.pdf

Page 1: narrative text. Page 2: the BRSR 'turnover rate' and training tables. Page 3: a two-level header table\n(the same column name under two years).
Every number is invented. The file carries a SYNTHETIC banner on every page.
"""
import pathlib

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "brsr_table_synthetic.pdf"

TURNOVER = [
    ["Category", "FY 2025-26", "FY 2024-25", "FY 2023-24"],
    ["Permanent Employees", "59.28%", "52.64%", "66.85%"],
    ["Permanent Workers", "12.40%", "10.10%", "9.75%"],
    ["Other than Permanent Employees", "71.02%", "68.30%", "70.11%"],
]
RETURN_TO_WORK = [   # two-level header: 'Total' appears under both years (ambiguous column)
    ["", "FY 2025-26", "", "FY 2024-25", ""],
    ["Category", "Male", "Total", "Male", "Total"],
    ["Permanent Employees", "95.00%", "97.10%", "93.00%", "96.40%"],
]
TRAINING = [
    ["Category", "Employees trained", "Skill upgradation %"],
    ["Male", "19,561", "100.00%"],
    ["Female", "11,665", "100.00%"],
]


def banner(c, doc):
    c.saveState()
    c.setFont("Helvetica-Bold", 9)
    c.drawString(40, A4[1] - 30, "SYNTHETIC — illustration only. Not a real company's BRSR.")
    c.restoreState()


def build(out=OUT):
    ss = getSampleStyleSheet()
    style = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")])
    story = [Paragraph("Business Responsibility &amp; Sustainability Report FY2025-26 (SYNTHETIC)", ss["Title"]),
             Paragraph("Section A: General disclosures. The company employs permanent employees and workers across "
                       "stores and distribution centres. Details of turnover and training are given in the tables "
                       "on the next page.", ss["BodyText"]),
             PageBreak(),
             Paragraph("22. Turnover rate for permanent employees and workers (in percentage)", ss["Heading3"]),
             Spacer(1, 6), Table(TURNOVER, style=style), Spacer(1, 18),
             Paragraph("8. Details of training given to employees", ss["Heading3"]),
             Spacer(1, 6), Table(TRAINING, style=style),
             PageBreak(),
             Paragraph("Return to work rate after parental leave (in percentage)", ss["Heading3"]),
             Spacer(1, 6), Table(RETURN_TO_WORK, style=style)]
    SimpleDocTemplate(str(out), pagesize=A4).build(story, onFirstPage=banner, onLaterPages=banner)
    return out


if __name__ == "__main__":
    print(build())
