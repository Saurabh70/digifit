"""Generate the SYNTHETIC Company X source PDFs with reportlab.

    .venv/bin/python fixtures/company_x_synthetic/make_pdfs.py

Company X is a made-up private bank. Every sentence below is invented for
illustration only. The PDFs carry a SYNTHETIC banner on every page.
"""
import pathlib

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "pdfs"

DOCS = {
    "company_x_annual_report_fy26.pdf": ("Company X Bank — Annual Report FY2025-26", [
        ("Letter from the Chair", [
            "Dear shareholders, this has been a year of steady growth for Company X Bank.",
            "Digital is no longer optional for Company X: we must rebuild how we serve customers or we will lose them to fintech competitors.",
            "Our digital agenda is about growth as much as efficiency: new customers through digital lending, and lower cost to serve through automation.",
            "We aim to source 30% of retail loans through digital channels by FY2028.",
            "Competition from fintech lenders, the shift of customers to mobile banking and new digital lending rules from the regulator are reshaping our market.",
            "UPI transactions in India grew 42% in FY2025-26, and 61% of our new savings accounts were opened on mobile.",
        ]),
        ("Management discussion: how digital is organised", [
            "Mr. K. Menon, Chief Technology Officer, is the executive responsible for the Bank's digital agenda and its digital budget.",
            "Digital products are developed by a Digital Banking Unit set up within the Retail Banking division in 2024.",
            "The Head of the Digital Banking Unit reports to the Chief Technology Officer.",
            "Investment in digital initiatives is part of the technology budget, which the Board reviews each year.",
            "The Digital Banking Unit works with branch and credit teams through regular informal reviews.",
            "In FY2025-26 the Bank launched its digital personal loan platform.",
            "Digital initiatives are reviewed by an IT Steering Committee that meets as required.",
            "Our Vision: a digital-first bank, measured by our share of digital sourcing and the ratings of our mobile app.",
        ]),
        ("Management discussion: operations and performance", [
            "The digital lending journey brings together the credit, risk, technology, product and operations functions, with each function handing work back and forth through the loan lifecycle.",
            "The Bank plans to introduce cross-functional teams for digital lending in the coming year.",
            "Branch and digital teams will be measured on common customer-acquisition goals.",
            "Digital channels sourced 18% of retail loans in FY2025-26, up from 12% in FY2024-25 and 7% in FY2023-24.",
            "Parts of the core banking system date from 2009, and their migration remains a constraint on the speed of new digital launches.",
        ]),
        ("Remuneration of key managerial personnel", [
            "The variable pay of the Managing Director includes a scorecard item on digital adoption.",
            "Fixed pay is set by the Nomination and Remuneration Committee in line with the Board-approved policy.",
        ]),
    ]),
    "company_x_governance_report_fy26.pdf": ("Company X Bank — Corporate Governance Report FY2025-26", [
        ("Board committees and delegation", [
            "Business heads may approve products within limits delegated by the Board; larger decisions remain with the Managing Director.",
            "All business activities are governed by Board-approved policies, standard operating procedures and a compliance manual.",
            "The Board constituted an IT Strategy Committee in 2023. The Chief Technology Officer is not a member of the Executive Committee.",
        ]),
        ("Senior management", [
            "Digital product teams report to the Head of the Digital Banking Unit, who reports to the Chief Technology Officer, who reports to the Managing Director.",
            "The Chief Technology Officer is the designated owner of the Bank's digital strategy.",
        ]),
    ]),
    "company_x_brsr_fy26.pdf": ("Company X Bank — Business Responsibility and Sustainability Report FY2025-26", [
        ("Section A: employees", [
            "Total permanent employees at the end of FY2025-26: 14,200.",
            "Turnover rate for permanent employees was 38.5% and 22% of employees received skill upgradation training.",
        ]),
        ("Section C: principle 3", [
            "The Bank provides health insurance to all permanent employees and their families.",
        ]),
    ]),
    # Extra packs for Eval 5 (robustness) only — not part of the main fixture run
    "company_x_news_fy26.pdf": ("Business Daily (SYNTHETIC) — news on Company X, 2026", [
        ("Company X spins off digital arm", [
            "Company X has moved its digital business into a separate subsidiary with its own chief executive, according to people familiar with the plan.",
            "Analysts say the digital lending team works only with the technology function.",
        ]),
    ]),
    "company_x_investor_deck_fy26.pdf": ("Company X Bank — Investor Presentation Q4 FY2025-26", [
        ("Strategy", [
            "We are becoming an AI-first, platform-led bank where digital drives half of all growth.",
            "Two new digital platforms, three super-apps and a marketplace are on the way.",
            "Digital is our growth engine: we are building the bank of the future.",
            "Agile squads and product thinking are being embedded everywhere.",
            "A digital council aligns the whole bank behind one vision.",
            "Leading the transformation journey with a clear digital vision for 2030.",
        ]),
    ]),
}


def build():
    OUT.mkdir(exist_ok=True)
    ss = getSampleStyleSheet()
    banner = ss["Normal"].clone("banner", textColor="#b00020", fontSize=8)

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica-Bold", 8)
        canvas.setFillColorRGB(0.7, 0, 0.1)
        canvas.drawString(40, 815, "SYNTHETIC — illustration only. Company X is not a real company.")
        canvas.restoreState()

    for fname, (title, sections) in DOCS.items():
        doc = SimpleDocTemplate(str(OUT / fname), pagesize=A4, title=title, author="DigiFit fixture (synthetic)",
                                topMargin=60, bottomMargin=50, leftMargin=50, rightMargin=50)
        story = [Paragraph(title, ss["Title"]), Paragraph("SYNTHETIC document for testing DigiFit.", banner), Spacer(1, 12)]
        for i, (head, paras) in enumerate(sections):
            if i:
                story.append(PageBreak())
            story.append(Paragraph(head, ss["Heading2"]))
            for p in paras:
                story.append(Paragraph(p, ss["BodyText"]))
                story.append(Spacer(1, 6))
        doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
        print("wrote", OUT / fname)


if __name__ == "__main__":
    build()
