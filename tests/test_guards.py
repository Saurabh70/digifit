"""Script guard: network I/O only in three named scripts, each with a narrow job; nothing imports an AI vendor SDK.
- fetch_source.py: downloads ONE user-approved URL;
- llm_client.py: talks only to https://openrouter.ai, for the background company brief (OPEN_QUESTIONS Q-brief-1).
Also: claimed/enacted separation is enforced in code."""
import ast
import re

from conftest import ROOT, golden

NETWORK = {"requests", "httpx", "urllib.request", "urllib3", "http.client", "http.server", "socketserver", "socket",
           "aiohttp", "websocket"}
ALLOWED = {"fetch_source.py": {"urllib.request", "socket"}, "llm_client.py": {"urllib.request"}}
TEST_LOCAL_SERVER = {"http.server", "socketserver", "http.client"}   # tests may start and call a throwaway 127.0.0.1 server
AI = {"anthr" "opic", "openai"}   # AI vendor SDKs


def _imports(path):
    tree = ast.parse(path.read_text())
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            out.add(n.module)
            out |= {f"{n.module}.{a.name}" for a in n.names}
    return out


def _py_files():
    for d in ("scripts", "evals", "fixtures", "tests"):
        yield from (ROOT / d).rglob("*.py")


def test_no_ai_imports_anywhere():
    bad = {str(p.relative_to(ROOT)): sorted(i for i in _imports(p) if i.split(".")[0] in AI) for p in _py_files()}
    bad = {k: v for k, v in bad.items() if v}
    assert not bad, bad


def test_network_only_in_fetch_source():
    offenders = {}
    for p in _py_files():
        imps = _imports(p)
        hits = {i for i in imps if i in NETWORK or i.split(".")[0] in {"requests", "httpx", "socket", "aiohttp"}}
        ok = ALLOWED.get(p.name, set()) if p.parent == ROOT / "scripts" else (TEST_LOCAL_SERVER if p.parent == ROOT / "tests" else set())
        if hits - ok:
            offenders[str(p.relative_to(ROOT))] = sorted(hits - ok)
    golden("Script guard", "AST scan of all .py files",
           "network only in fetch_source.py (approved URL) and llm_client.py (openrouter.ai, brief only); none import an AI vendor SDK",
           "offenders: " + (str(offenders) if offenders else "none"))
    assert not offenders, offenders
    assert "urllib.request" in _imports(ROOT / "scripts" / "fetch_source.py")


def test_llm_client_talks_only_to_openrouter():
    src = (ROOT / "scripts" / "llm_client.py").read_text()
    assert src.count("urllib.request.urlopen(") == 1                       # one exit point: _http()
    assert re.findall(r"https?://[^\s\"'`)]+", src) == ["https://openrouter.ai/"] or \
        set(re.findall(r"https?://([^/\s\"'`)]+)", src)) == {"openrouter.ai"}
    import yaml
    cfg = yaml.safe_load((ROOT / "config" / "llm.yaml").read_text())
    assert cfg["base_url"].startswith("https://openrouter.ai/") and cfg["allowed_host"] == "openrouter.ai"
    assert '!= "openrouter.ai"' in src                                    # config() refuses any other host



def test_no_todo_or_placeholder_in_pipeline_scripts():
    for p in (ROOT / "scripts").glob("*.py"):
        t = p.read_text()
        assert "TODO" not in t and "FIXME" not in t and "placeholder" not in t.lower(), p.name


def test_claimed_enacted_separation_in_fixture(fixture_run):
    import json
    fr = json.loads((fixture_run / "framework_results.json").read_text())
    claimed = {"IN-01", "IN-02", "IN-03", "IN-04"}
    assert set(fr["miles_snow"]["indicators_used"]) <= claimed
    for k, f in fr.items():
        if k != "miles_snow":
            assert not set(f.get("indicators_used", [])) & claimed, k
