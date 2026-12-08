"""Start page: <project>/dashboard.html asks "Which company today?" and lists previous runs."""
import json
import re
import shutil
import subprocess
import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import build_home  # noqa: E402

NODE = shutil.which("node")


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    out = tmp_path_factory.mktemp("home") / "dashboard.html"
    build_home.build(out)
    return out.read_text()


def test_start_page_asks_for_company(page, tmp_path):
    assert "<h1>Which company today?</h1>" in page
    # the company box takes focus when nothing is running; while a run is active it does not steal focus
    build_home.build(tmp_path / "idle.html", runs_dir=tmp_path / "none")
    assert re.search(r'<input id="company"[^>]*autofocus', (tmp_path / "idle.html").read_text())
    assert '<button type="submit">Start</button>' in page
    for opt in ("large", "mid", "small", "private", "psu", "mnc", "family"):
        assert f"<option>{opt}</option>" in page
    assert '<option value="retail">' in page


def test_start_page_lists_runs_with_dashboard_links(page):
    rows = build_home.run_rows()
    ids = {r["run_id"] for r in rows}
    assert {"RUN-trent-20261204-1", "RUN-companyx-synthetic"} <= ids
    trent = next(r for r in rows if r["run_id"] == "RUN-trent-20261204-1")
    # relative link (works from disk and via http://localhost:8765); absolute file:// kept for snapshot views
    assert trent["dashboard"] == "runs/RUN-trent-20261204-1/dashboard.html"
    assert trent["dashboard_abs"] == build_home.file_url(ROOT / "runs" / "RUN-trent-20261204-1" / "dashboard.html")
    assert trent["dashboard_abs"].startswith("file:///") and " " not in trent["dashboard_abs"]
    assert trent["summary"].startswith("Analyzer · readiness Low")
    assert f'href="runs/RUN-trent-20261204-1/dashboard.html" data-abs="{trent["dashboard_abs"]}"' in page
    cx = next(r for r in rows if r["run_id"] == "RUN-companyx-synthetic")
    assert cx["synthetic"] and 'data-name="company x' not in page      # the made-up test company is kept on disk but not listed
    grid = page.split('<section id="runs">')[1].split("</section>")[0]
    assert all(r["run_id"] in grid for r in rows if r["status"] == "REPORT_READY" and not r["synthetic"])
    assert not any(r["run_id"] in grid for r in rows if r["status"] != "REPORT_READY")   # only finished reports


def test_start_page_makes_no_network_requests(page):
    assert not re.search(r'(src|href)="https?://', page)
    assert "fetch(" not in page and "XMLHttpRequest" not in page


def _logic(page) -> str:
    return re.search(r'<script id="digifit-logic">(.*?)</script>', page, re.S).group(1)


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_request_builder(page, tmp_path):
    js = tmp_path / "logic.js"
    js.write_text(_logic(page) + """
const build = module.exports.buildRequest;
const cases = [
  {company: "  Trent   Limited "},
  {company: "Trent Limited", sector: "Retail", size: "large", ownership: "private", domain: "https://www.trentlimited.com/en/investors"},
  {company: ""},
  {company: "X Co", size: "huge"},
  {company: "X Co", domain: "not a domain"},
  {company: "Bad`Name\\nhere"},
];
console.log(JSON.stringify(cases.map(c => build(c))));
""")
    out = json.loads(subprocess.run([NODE, str(js)], capture_output=True, text=True, check=True).stdout)
    assert out[0] == {"ok": True, "text": "run DigiFit on Trent Limited"}
    assert out[1] == {"ok": True, "text": "run DigiFit on Trent Limited (sector: retail; size: large; ownership: private; website: trentlimited.com)"}
    assert out[2] == {"ok": False, "error": "Type the company name."}
    assert out[3]["ok"] is False and "Size must be one of large, mid, small" in out[3]["error"]
    assert out[4]["ok"] is False and out[4]["error"].startswith("Website")
    assert out[5] == {"ok": True, "text": "run DigiFit on Bad Name here"}


def test_run_dashboard_links_back_to_start_page():
    html = (ROOT / "runs" / "RUN-trent-20261204-1" / "dashboard.html").read_text()
    assert '<a class="meta" href="../../dashboard.html">← All runs</a>' in html
    assert 'href="../../how_it_works.html">How it works</a>' in html


def test_how_it_works_page_is_linked_and_plain():
    import build_how_it_works as H
    page = H.render(H.data())
    for k in ["miles_snow", "thompson", "structure", "ambidexterity", "kotter", "lewin"]:
        assert f'id="{k}"' in page
    assert "Digital growth targets" in page and "Evidence points both ways" in page
    home = (ROOT / "templates" / "home.html.j2").read_text()
    assert '<a href="how_it_works.html">How it works</a>' in home
    assert "#ff385c" not in home   # old pink-red brand colour is gone


# ---------------------------------------------------------------- live progress and approval panels

def _run(base, rid, status, **files):
    d = base / rid
    d.mkdir(parents=True)
    hist = [{"from": None, "to": "CREATED", "by": "new_run.py", "at": "2026-12-05T10:00:00+05:30", "reason": ""}]
    if status != "CREATED":
        hist.append({"from": "CREATED", "to": status, "by": "test", "at": "2026-12-05T10:05:00+05:30", "reason": ""})
    (d / "run.json").write_text(json.dumps({"run_id": rid, "company": f"{rid} Co (synthetic)", "sector": "retail",
        "size": "large", "ownership": "private", "domain": "example.com", "synthetic": True, "status": status,
        "created_at": "2026-12-05T10:00:00+05:30", "updated_at": "2026-12-05T10:05:00+05:30", "history": hist}))
    for name, data in files.items():
        (d / name.replace("__", ".")).write_text(json.dumps(data))
    return d


def _src(i, **kw):
    return {"id": f"SRC-00{i}", "title": f"Doc {i}", "doc_type": "annual_report", "tier": 1, "fiscal_year": "FY2025-26",
            "url": f"https://example.com/{i}.pdf", "page_count": 10, "status": "PRESENT", **kw}


@pytest.fixture()
def live(tmp_path):
    import common as C
    import propose_downloads as P
    base = tmp_path / "runs"
    d = _run(base, "RUN-dl", "SOURCING", sources__json=[_src(1)])
    run = C.Run(d)
    P.add(run, "https://example.com/1.pdf", "annual_report", "Doc 1", "FY2025-26")
    P.add(run, "https://example.com/2.pdf", "brsr", "BRSR <b>x</b>", "FY2025-26", note="from the IR page")
    P.add(run, "https://blocked.example.com/3.pdf", "earnings_call", "Call Q2")
    (d / "manual_download_needed.csv").write_text("url,doc_type,reason\nhttps://blocked.example.com/3.pdf,earnings_call,403\n")
    _run(base, "RUN-cp1", "CP1_PENDING", sources__json=[
        _src(1, cp1="pending"), _src(2, cp1="pending", origin="manual_inbox",
                                      text_quality={"low_text_quality": True}, low_text_quality=True),
        {"id": "SRC-003", "doc_type": "news", "status": "MISSING"}])
    card = {"indicator_id": "IN-02", "source_id": "SRC-001", "page_no": 4, "proposed_anchor": "high", "tag": "FACT",
            "why": "states a digital unit", "verified": True, "cp2": "pending"}
    _run(base, "RUN-cp2", "CP2_PENDING", cards__json={"cards": [
        {**card, "id": "EV-001", "quote": " ".join(f"w{i}" for i in range(40))},
        {**card, "id": "EV-002", "quote": "rejected by quote check", "verified": False},
        {**card, "id": "EV-003", "quote": "already reviewed", "cp2": "accepted"}], "not_found": []})
    _run(base, "RUN-done", "REPORT_READY")
    out = tmp_path / "dashboard.html"
    build_home.build(out, runs_dir=base)
    return base, out.read_text()


def test_progress_stages_and_activity(live):
    base, page = live
    rows = {r["run_id"]: r for r in build_home.run_rows(base)}
    assert not rows["RUN-done"]["active"] and all(s["state"] == "done" for s in rows["RUN-done"]["progress"])
    st = {s["key"]: s["state"] for s in rows["RUN-cp1"]["progress"]}
    assert st == {"CREATED": "done", "SOURCING": "done", "CP1_PENDING": "you", "EXTRACTING": "todo",
                  "CP2_PENDING": "todo", "SCORING": "todo", "DIAGNOSING": "todo", "REPORT_READY": "todo"}
    dl = {s["key"]: s for s in rows["RUN-dl"]["progress"]}
    assert dl["SOURCING"]["state"] == "you"                     # downloads wait for the user's approval
    assert "1 document(s) in" in dl["SOURCING"]["detail"] and "1 need your manual download" in dl["SOURCING"]["detail"]
    assert {s["state"] for s in rows["RUN-cp2"]["progress"]} == {"done", "you", "todo"}
    assert rows["RUN-cp1"]["activity"][0]["text"].startswith("status → CP1_PENDING")
    # three active runs get a progress card; the finished run does not
    assert page.count('<ol class="steps">') == 3 and 'id="run-RUN-done"' not in page
    assert "waiting for you" in page and "reloads every 10 seconds" in page


def test_approval_panels_show_only_what_waits(live):
    base, page = live
    rows = {r["run_id"]: r for r in build_home.run_rows(base)}
    dl = rows["RUN-dl"]["approvals"]["downloads"]
    assert [(d["n"], d["state"]) for d in dl] == [(1, "fetched"), (2, "pending"), (3, "manual")]
    assert rows["RUN-dl"]["waiting_downloads"] == 1
    assert page.count('type="checkbox" checked data-id=') == 1 and 'data-id="2"' in page
    cp1 = rows["RUN-cp1"]["approvals"]["cp1"]
    assert [s["id"] for s in cp1] == ["SRC-001", "SRC-002"] and cp1[1]["warn"] and cp1[1]["origin"] == "manual_inbox"
    assert "scanned/image PDF – evidence may be missed" in page
    cp2 = rows["RUN-cp2"]["approvals"]["cp2"]
    assert [c["id"] for c in cp2] == ["EV-001"]               # unverified and already-reviewed cards are not offered
    assert cp2[0]["quote"].endswith(" …") and len(cp2[0]["quote"].split()) == 25
    # page text from files is escaped, never injected
    assert "BRSR &lt;b&gt;x&lt;/b&gt;" in page and "<b>x</b>" not in page
    # no panel for a run that waits for nothing
    assert page.count('data-kind="downloads"') == 1 and page.count('data-kind="cp1"') == 1 and page.count('data-kind="cp2"') == 1


def test_page_never_approves_by_itself(live):
    _, page = live
    assert not re.search(r'(src|href|action)="https?://', page)
    assert "<form" in page and page.count("<form") == 1          # only the company form, which submits nothing
    assert "fetch(" not in page and "XMLHttpRequest" not in page and "sendBeacon" not in page
    assert "Approvals count only when you send them in the chat" in page


@pytest.mark.skipif(not NODE, reason="node not installed")
def test_reply_builders(live, tmp_path):
    _, page = live
    js = tmp_path / "reply.js"
    js.write_text(_logic(page) + """
const M = module.exports;
console.log(JSON.stringify([
  M.buildDownloadsReply("RUN-x", [{id: "2", approve: true}, {id: "4", approve: false}]),
  M.buildDownloadsReply("RUN-x", []),
  M.buildCp1Reply("RUN-x", [{id: "SRC-001", decision: "approve"}, {id: "SRC-002", decision: "reject", note: " old \\"year\\" "}]),
  M.buildCp1Reply("RUN-x", [{id: "SRC-002", decision: "reject", note: ""}]),
  M.buildCp2Reply("RUN-x", [{id: "EV-001", decision: "accept"}, {id: "EV-002", decision: "reject", note: "off topic"},
                            {id: "EV-003", decision: "retag", tag: "FACT", anchor: "mid", note: "audited number"}]),
  M.buildCp2Reply("RUN-x", [{id: "EV-003", decision: "retag", note: "x"}]),
  M.buildCp2Reply("RUN-x", [{id: "EV-003", decision: "retag", anchor: "low", note: ""}]),
]));
""")
    out = json.loads(subprocess.run([NODE, str(js)], capture_output=True, text=True, check=True).stdout)
    assert out[0] == {"ok": True, "text": "Downloads for RUN-x: approve #2; do not download #4"}
    assert out[1]["ok"] is False
    assert out[2] == {"ok": True, "text": 'CP1 for RUN-x: approve SRC-001; reject SRC-002: "old year"'}
    assert out[3] == {"ok": False, "error": "Add a note to say why SRC-002 is rejected."}
    assert out[4] == {"ok": True, "text": 'CP2 for RUN-x: accept EV-001; reject EV-002: "off topic"; '
                                         'retag EV-003 tag=FACT anchor=mid: "audited number"'}
    assert out[5] == {"ok": False, "error": "Pick a new tag or anchor for EV-003."}
    assert out[6] == {"ok": False, "error": "Add a note to say why EV-003 is retagged."}


def test_propose_downloads_validates_and_needs_presourcing(tmp_path):
    import common as C
    import propose_downloads as P
    d = _run(tmp_path, "RUN-p", "CREATED")
    run = C.Run(d)
    a = P.add(run, "https://example.com/a.pdf", "annual_report", "AR")
    assert P.add(run, "https://example.com/a.pdf", "annual_report", "AR again") == a        # no duplicates
    with pytest.raises(SystemExit, match="not an http"):
        P.add(run, "file:///etc/passwd", "annual_report", "x")
    with pytest.raises(SystemExit, match="doc_type"):
        P.add(run, "https://example.com/b.pdf", "secret_memo", "x")
    from fixture_utils import run_script
    m = json.loads((d / "run.json").read_text()); m["status"] = "CP1_PENDING"; (d / "run.json").write_text(json.dumps(m))
    p = run_script("propose_downloads.py", d, "--url", "https://example.com/c.pdf", "--doc-type", "brsr", "--title", "c")
    assert p.returncode != 0 and "propose_downloads.py" in (p.stdout + p.stderr)


def test_pipeline_writes_refresh_start_page(tmp_path, monkeypatch):
    import common as C
    calls = []
    monkeypatch.setattr(build_home, "build", lambda *a, **k: calls.append(1))
    monkeypatch.delenv("DIGIFIT_NO_HOME", raising=False)
    monkeypatch.setitem(C._HOME, "last", 0.0)
    d = _run(tmp_path, "RUN-h", "CREATED")
    C.Run(d).save("x.json", {})                       # a run outside runs/ never touches the real start page
    assert calls == []
    monkeypatch.setattr(C, "RUNS", tmp_path)
    C.Run(d).save("x.json", {})
    assert calls == [1]
    C.Run(d).append_jsonl("log.jsonl", {"a": 1})      # within 1 s: deferred to exit, not rebuilt every write
    assert calls == [1] and C._HOME["dirty"]


def test_miss_nancy_welcome_tour(page):
    # the guide greets new visitors, walks through three steps, can be skipped and replayed, and sends nothing anywhere
    assert 'id="tour"' in page and 'aria-label="Miss Nancy, digital transformation consultant"' in page
    assert page.count('class="tour-step"') == 3
    assert "Skip tour" in page and 'id="prof-dock"' in page and "Ask Miss Nancy" in page
    tour_js = page.split('<script id="prof-tour">')[1].split("</script>")[0]
    for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket"):
        assert banned not in tour_js
    assert "tour-open" in page.split("setInterval(")[1][:200]      # live refresh waits while the tour is open
    assert "IN-" not in page.split('id="tour"')[1].split('id="prof-dock"')[0]   # plain English, no codes


def test_in_progress_lives_in_miss_nancy_chat(live):
    _, page = live
    main = page.split("<main")[1].split("</main>")[0]
    assert 'id="progress"' not in main and "In progress<span" not in page          # the start page stays clean
    chat = page.split('<aside class="chat"')[1].split("</aside>")[0]
    assert 'id="progress"' in chat and chat.count('<ol class="steps">') == 3      # run cards and approvals moved into the chat
    data = json.loads(page.split('<script type="application/json" id="nancy-data">')[1].split("</script>")[0])
    assert {r["id"] for r in data} == {"RUN-dl", "RUN-cp1", "RUN-cp2"}
    assert {r["id"]: r["waits"] for r in data}["RUN-dl"] == {"downloads": 1, "cp1": 0, "cp2": 0}
    js = page.split('<script id="nancy-chat">')[1].split("</script>")[0]
    assert "innerHTML" not in js and "fetch(" not in js                          # text only, nothing sent anywhere
    assert "data-chat-run" not in page.split("<section id=\"runs\">")[1].split("</section>")[0]           # unfinished runs are not listed; Miss Nancy follows them
