"""Source discovery (fetch_source.py --discover), web-article reading (webtext.py) and the credibility check for
news / Tier 3 web sources (propose_downloads.py). No network: discovery is tested on saved HTML."""
import sys

import pytest

from conftest import ROOT
from fixture_utils import run_script as R

sys.path.insert(0, str(ROOT / "scripts"))
import common as C  # noqa: E402
import fetch_source  # noqa: E402
import propose_downloads as PD  # noqa: E402
import webtext  # noqa: E402

ARTICLE = """<html><head><title>Bank names new tech chief</title>
<meta property="article:published_time" content="2026-11-02T08:00:00+05:30"></head>
<body><nav><a href="/">Home</a> Markets Menu</nav><header>Site header</header>
<article><h1>Bank names new tech chief</h1><p>The bank appointed a chief technology officer on Monday.</p>
<p>She will report to the managing director and lead the digital unit.</p><script>var x = 1;</script></article>
<aside>Most read</aside><footer>Copyright footer</footer></body></html>"""

LISTING = """<html><body><nav><a href="/web/home">Home</a><a href="/forms/form-15g.pdf">Form 15G</a></nav>
<a href="/documents/AR_FY25-26.pdf">Annual Report 2025-26</a>
<a href="/documents/Q2FY27_transcript.pdf">Q2FY27 Earnings Call Transcript</a>
<a href="https://sbi.example/documents/Analyst_Presentation_Q2FY27.pdf">Analyst Presentation Q2FY27</a>
<a href="/documents/AR_FY25-26_hindi.pdf">Annual Report 2025-26 (Hindi)</a>
<a href="/web/about-us/top-management">Top Management</a>
<a href="/web/service-charges">Service Charges</a>
<a href="#top">Back to top</a><a href="mailto:x@y.z">Mail</a></body></html>"""


def new_run(tmp_path, domain="sbi.example"):
    p = R("new_run.py", "--company", "Bankco (synthetic)", "--sector", "banking", "--size", "large", "--ownership", "psu",
          "--domain", domain, "--runs-dir", tmp_path, "--run-id", "RUN-disc-test")
    assert p.returncode == 0, p.stdout + p.stderr
    return C.Run(tmp_path / "RUN-disc-test")


# ---------- webtext ----------

def test_article_text_keeps_body_drops_menus_and_reads_date():
    a = webtext.article_text(ARTICLE)
    assert a["title"] == "Bank names new tech chief"
    assert a["published"].startswith("2026-11-02")
    assert "appointed a chief technology officer" in a["text"]
    assert "report to the managing director" in a["text"]
    for junk in ("Markets Menu", "Site header", "Most read", "Copyright footer", "var x"):
        assert junk not in a["text"]


def test_links_are_absolute_and_skip_anchors_and_mail():
    ls = webtext.links(LISTING, "https://sbi.example/web/investor-relations")
    urls = [x["url"] for x in ls]
    assert "https://sbi.example/documents/AR_FY25-26.pdf" in urls
    assert not any(u.startswith(("mailto:", "#")) or u.endswith("#top") for u in urls)
    assert len(urls) == len(set(urls))


# ---------- discovery ----------

def test_doc_links_classify_and_guess_year():
    found = {x["url"].rsplit("/", 1)[-1]: x for x in fetch_source.doc_links(LISTING, "https://sbi.example/web/ir")}
    assert found["AR_FY25-26.pdf"]["doc_type"] == "annual_report"
    assert found["AR_FY25-26.pdf"]["fiscal_year"] == "FY2025-26"
    assert found["Q2FY27_transcript.pdf"]["doc_type"] == "earnings_call"
    assert found["Q2FY27_transcript.pdf"]["fiscal_year"] == "FY2026-27"
    assert found["Analyst_Presentation_Q2FY27.pdf"]["doc_type"] == "investor_deck"
    assert found["top-management"]["doc_type"] == "leadership_page"
    for dropped in ("AR_FY25-26_hindi.pdf", "form-15g.pdf", "service-charges", "home"):
        assert dropped not in found


@pytest.mark.parametrize("text,fy", [("Annual Report 2025-26", "FY2025-26"), ("Q1FY27 call", "FY2026-27"),
                                     ("FY 2024-25 BRSR", "FY2024-25"), ("FY26 deck", "FY2025-26"), ("no year", "")])
def test_guess_fy(text, fy):
    assert fetch_source.guess_fy(text) == fy


def test_discover_refuses_non_official_host(tmp_path):
    run = new_run(tmp_path)
    with pytest.raises(SystemExit, match="REFUSED"):
        fetch_source.discover(run, "https://news.example.com/sbi-page")


# ---------- credibility of proposals ----------

def test_news_needs_credible_host_or_reason(tmp_path):
    run = new_run(tmp_path)
    with pytest.raises(SystemExit, match="credible-publisher list"):
        PD.add(run, "https://randomblog.example/sbi", "news", "Blog post")
    r = PD.add(run, "https://www.reuters.com/business/sbi-story", "news", "Reuters story")
    assert r["credibility"] == "credible publisher"
    r = PD.add(run, "https://trade-journal.example/sbi", "news", "Trade journal", credible_reason="sector journal with named editors")
    assert r["credibility"].startswith("reason:")


def test_official_doc_types_must_come_from_company_or_exchange(tmp_path):
    run = new_run(tmp_path)
    with pytest.raises(SystemExit, match="official host"):
        PD.add(run, "https://www.reuters.com/ar.pdf", "annual_report", "Annual report copy")
    assert PD.add(run, "https://sbi.example/documents/ar.pdf", "annual_report", "AR")["credibility"] == "official"
    assert PD.add(run, "https://nsearchives.nseindia.com/x.pdf", "brsr", "BRSR")["credibility"] == "official"


def test_download_names_get_a_readable_name_and_extension():
    u = "https://sbi.example/documents/17836/58092042/Annual+Report+FY2026.pdf/0f165880-8752?t=1"
    assert fetch_source.safe_name(u, None) == "Annual_Report_FY2026.pdf"
    assert fetch_source.safe_name("https://news.example/story/sbi-hires-12000", None) == "sbi-hires-12000"
    assert fetch_source.with_ext("sbi-hires-12000", b"<!DOCTYPE html><html>") == "sbi-hires-12000.html"
    assert fetch_source.with_ext("0f16", b"%PDF-1.7 ...") == "0f16.pdf"
    assert fetch_source.with_ext("a.pdf", b"<html>") == "a.pdf"


def test_article_body_from_schema_data_wins_over_page_menus():
    body = "The bank will hire 12,000 people this year.  It will also open up to 250 branches. " * 4
    html = ('<html><head><title>Site | Story</title><script type="application/ld+json">'
            + __import__("json").dumps({"@graph": [{"@type": "NewsArticle", "headline": "Bank to hire 12,000",
                                                    "datePublished": "2026-09-06T11:31:55+05:30", "articleBody": body}]})
            + '</script></head><body><div>Markets Corporate Newsletters</div><div>Tiny teaser</div></body></html>')
    a = webtext.article_text(html)
    assert a["title"] == "Bank to hire 12,000" and a["published"].startswith("2026-09-06")
    assert "hire 12,000 people" in a["text"] and "Newsletters" not in a["text"]
