"""Build showcase.html ("Under the hood") in the project root — a standalone file that needs no run.

    python scripts/build_showcase.py

Everything is read from the actual files at build time: prompts, SKILL.md files, scripts, config,
eval results, the pytest JSON report, run_checks invariants and each run's checks.json.
Which files each script reads and writes, and which run states it accepts and moves to, are
detected from the script source code, not typed by hand.
"""
import csv
import html
import io
import json
import re

import jinja2

import brand

import common as C
import mdlite
import run_checks

INCLUDE = ["CLAUDE.md", "README.md", "requirements.txt", "setup.sh", ".claude/skills/**/*.md", "config/*", "scripts/*.py",
           "templates/*", "evals/*.py", "evals/gold/*", "fixtures/company_x_synthetic/*.py", "fixtures/company_x_synthetic/*.json",
           "fixtures/company_x_synthetic/*.csv", "tests/*.py", "docs/*.md"]

STAGES = [  # stage → who + which skill folder / scripts run it (reads/writes are detected from the scripts)
    ("sourcing", "Sourcing", "AI", "skill-1-sourcing", ["fetch_source.py", "import_sources.py", "import_jobs.py", "log_source.py", "extract_pages.py"]),
    ("cp1", "CP1 review", "Human", "digifit-run", ["apply_review.py"]),
    ("extract", "Extraction", "AI", "skill-2-evidence-mapping", ["find_pages.py", "log_extra_pages.py", "add_card.py"]),
    ("quote", "Quote check", "Script", "skill-2-evidence-mapping", ["quote_match.py"]),
    ("cp2", "CP2 review", "Human", "digifit-run", ["apply_review.py"]),
    ("skills", "Skills 3–8", "Script", "skill-3-miles-snow … skill-8-lewin",
     ["score_miles_snow.py", "score_thompson.py", "score_structure.py", "score_ambidexterity.py", "score_kotter.py", "score_lewin.py"]),
    ("diag", "Diagnosis", "Script", "skill-9-diagnosis", ["diagnose.py", "trace_check.py"]),
    ("options", "Options", "Script", "skill-9-diagnosis", ["select_options.py"]),
    ("expl", "Explanations", "AI", "skill-9-diagnosis (prompts/OPTION-EXPLANATION.md)", ["select_options.py"]),
    ("dash", "Dashboard", "Script", "digifit-run", ["run_checks.py", "build_dashboard.py"]),
]

READ_PATTERNS = [(r'run\.load\("([^"]+)"', None), (r'read_jsonl\("([^"]+)"', None), (r"\.pages\(", "pages/SRC-xxx.json"),
                 (r"\.cards\(\)|cards_doc\(\)", "cards.json"), (r"\.sources\(\)|source_index\(", "sources.json"),
                 (r"\.meta\b", "run.json"), (r"C\.rules\(\)", "config/rules.yaml"), (r"C\.indicators\(\)", "config/indicator_library.csv"),
                 (r"options_library\(\)", "config/options_library.csv"), (r"context_modifiers\(\)", "config/context_modifiers.yaml"),
                 (r"score_and_store\(", "cards.json")]
WRITE_PATTERNS = [(r'run\.save\("([^"]+)"', None), (r'append_jsonl\("([^"]+)"', None), (r'write_jsonl\("([^"]+)"', None),
                  (r"save_meta\(|set_status\(", "run.json"), (r"C\.ai_log\(", "ai_log.jsonl"), (r"C\.audit\(", "audit.jsonl"),
                  (r"save_framework\(", "framework_results.json"), (r"score_and_store\(", "indicator_scores.json"),
                  (r'open\(run\.path\("([^"]+)"\), "w"', None), (r'run\.path\("(dashboard\.html)"\)', None),
                  (r'run\.save\(f"pages/', "pages/SRC-xxx.json"), (r'dest = run\.dir / "sources"', "sources/SRC-xxx")]


def repo_files():
    seen = []
    for pat in INCLUDE:
        for p in sorted(C.ROOT.glob(pat)):
            if p.is_file() and "__pycache__" not in p.parts and p.name not in (".DS_Store", "brand.py"):   # brand.py only rewords names for display
                rel = p.relative_to(C.ROOT).as_posix()
                if rel not in seen:
                    seen.append(rel)
    return seen


def kind(path):
    ext = path.rsplit(".", 1)[-1].lower() if "." in path else ""
    return {"md": "md", "py": "python", "csv": "csv", "yaml": "yaml", "yml": "yaml", "json": "json", "j2": "html",
            "sh": "bash", "txt": "text"}.get(ext, "text")


def io_of(src: str):
    def scan(pats):
        out = []
        for pat, fixed in pats:
            for m in re.finditer(pat, src):
                v = fixed or m.group(1)
                if v not in out:
                    out.append(v)
        return out
    return scan(READ_PATTERNS), scan(WRITE_PATTERNS)


def states_of(src: str):
    allowed = sorted({s for m in re.finditer(r"require_status\(run, \[([^\]]*)\]", src) for s in re.findall(r'"([A-Z0-9_]+)"', m.group(1))},
                     key=lambda s: C.STATES.index(s) if s in C.STATES else 99)
    moves = []
    for m in re.finditer(r'set_status\(run, "([A-Z0-9_]+)"', src):
        if m.group(1) not in moves:
            moves.append(m.group(1))
    return allowed, moves


def prompt_meta(text):
    fm = {}
    m = re.match(r"---\n(.*?)\n---", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                fm[k.strip()] = v.strip().strip('"')
    anchors = re.findall(r"^\| (high|mid|low) \| (\d) \| (.+?) \|$", text, re.M)
    out_fmt = text.split("## Output format (exact)", 1)[1].strip() if "## Output format (exact)" in text else ""
    return fm, [{"anchor": a, "score": s, "meaning": t} for a, s, t in anchors], out_fmt


def latest_raw_outputs():
    """prompt file name → latest ai_log entry across runs/ (for 'example raw output')."""
    best = {}
    for d in sorted(C.RUNS.glob("RUN-*")):
        p = d / "ai_log.jsonl"
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            if not line.strip():
                continue
            e = json.loads(line)
            name = (e.get("prompt_file") or "").rsplit("/", 1)[-1]
            if name and (name not in best or e["timestamp"] >= best[name]["timestamp"]):
                best[name] = {"run": d.name, "id": e["id"], "step": e["step"], "timestamp": e["timestamp"],
                              "model": e.get("model"), "raw_output": e.get("raw_output"), "synthetic": "companyx" in d.name}
    return best


def check_snippets():
    src = (C.ROOT / "scripts/run_checks.py").read_text()
    body = src.split("def check(run: C.Run) -> dict:", 1)[1]
    parts = re.split(r"\n    # (\d) ", body)
    out = {}
    for i, (k, _) in enumerate(run_checks.INVARIANTS):
        idx = parts.index(str(i + 1)) if str(i + 1) in parts else None
        out[k] = ("    # " + parts[idx] + " " + parts[idx + 1].split("\n    out = ")[0]).rstrip() if idx is not None else ""
    return out


def collect():
    files = {}
    for rel in repo_files():
        p = C.ROOT / rel
        text = p.read_text(errors="replace")
        k = kind(rel)
        entry = {"path": rel, "kind": k, "text": text, "bytes": p.stat().st_size}
        if k == "md":
            entry["html"] = mdlite.render(text)
        if k == "csv":
            entry["rows"] = list(csv.reader(io.StringIO(text)))
        files[rel] = entry
    scripts = {}
    for rel in files:
        if rel.startswith("scripts/") and rel.endswith(".py"):
            src = files[rel]["text"]
            r, w = io_of(src)
            allowed, moves = states_of(src)
            doc = re.match(r'"""(.*?)"""', src, re.S)
            scripts[rel.split("/")[-1]] = {"path": rel, "reads": r, "writes": w, "allowed_states": allowed, "moves_to": moves,
                                           "doc": doc.group(1).strip().split("\n")[0] if doc else "",
                                           "network": "urllib.request" in src, "lines": src.count("\n") + 1}
    skills = []
    for rel in files:
        if rel.endswith("SKILL.md"):
            calls = sorted(set(re.findall(r"scripts/(\w+\.py)", files[rel]["text"])) | set(re.findall(r"`(\w+\.py)`", files[rel]["text"])))
            folder = rel.rsplit("/", 1)[0]
            refs = [f for f in files if f.startswith(folder + "/") and not f.endswith("SKILL.md") and "/prompts/" not in f]
            skills.append({"path": rel, "name": folder.split("/")[-1], "calls": [c for c in calls if f"scripts/{c}" in files], "refs": refs})
    raw = latest_raw_outputs()
    prompts = []
    for rel in files:
        if "/prompts/" in rel:
            fm, anchors, out_fmt = prompt_meta(files[rel]["text"])
            name = rel.rsplit("/", 1)[-1]
            prompts.append({"path": rel, "id": fm.get("id", name[:-3]), "version": fm.get("version"), "indicator": fm.get("indicator"),
                            "framework": fm.get("framework"), "anchors": anchors, "output_format": out_fmt,
                            "example": raw.get(name)})
    prompts.sort(key=lambda p: p["id"])
    prompts.append({"path": ".claude/skills/skill-1-sourcing/source_checklist.md", "id": "SOURCING", "version": "1.0",
                    "indicator": "Sourcing search instructions", "framework": "Skill 1 — Sourcing", "anchors": [],
                    "output_format": "Sources logged with scripts/log_source.py; missing ones with --missing", "example": None})
    stages = []
    for sid, name, who, skill, scr in STAGES:
        rd = sorted({x for s in scr for x in scripts.get(s, {}).get("reads", [])})
        wr = sorted({x for s in scr for x in scripts.get(s, {}).get("writes", [])})
        stages.append({"id": sid, "name": name, "who": who, "skill": skill, "scripts": scr, "reads": rd, "writes": wr})
    flow = ["flowchart LR"] + [f'  {s["id"]}["{s["name"]}<br/><small>{s["who"]}</small>"]:::{s["who"].lower()}' for s in stages]
    flow += [f"  {a['id']} --> {b['id']}" for a, b in zip(stages, stages[1:])]
    flow += [f'  click {s["id"]} call showStage("{s["id"]}")' for s in stages]
    flow += ["  classDef ai fill:#fdeee6,stroke:#e8622c,color:#111", "  classDef script fill:#e3f3e5,stroke:#2e7d32,color:#111",
             "  classDef human fill:#e6eefc,stroke:#3b5bdb,color:#111"]
    sm = ["stateDiagram-v2", "  [*] --> CREATED"]
    movers = {}
    for name, s in scripts.items():
        for to in s["moves_to"]:
            movers.setdefault(to, []).append(name)
    for a, b in zip(C.STATES, C.STATES[1:]):
        sm.append(f"  {a} --> {b}: {', '.join(movers.get(b, ['?']))}")
    sm += ["  REPORT_READY --> [*]", "  note right of CP1_PENDING: only apply_review.py --cp1", "  note right of CP2_PENDING: only apply_review.py --cp2"]
    chain = ["flowchart LR", '  P["Source page<br/>pages/SRC-xxx.json"] --> K["Evidence card<br/>EV-xxx (verified, CP2 accepted)"]',
             '  K --> I["Indicator score<br/>indicator_scores.json"] --> F["Framework result<br/>framework_results.json"]',
             '  F --> R["Rule R1–R8<br/>diagnosis.json"] --> V["Verdict"] --> O["Option OP-xx<br/>options.json"]']
    evals_p = C.ROOT / "evals/results_latest.json"
    pyrep = C.ROOT / "reports/pytest_report.json"
    runs_checks = {}
    for d in sorted(C.RUNS.glob("RUN-*")):
        ch = d / "checks.json"
        if ch.exists():
            runs_checks[d.name] = {i["id"]: i for i in json.loads(ch.read_text())["invariants"]}
    snippets = check_snippets()
    return {
        "built_at": C.now(), "files": files, "scripts": scripts, "skills": skills, "prompts": prompts, "stages": stages,
        "mermaid": {"flow": "\n".join(flow), "states": "\n".join(sm), "chain": "\n".join(chain)},
        "evals": json.loads(evals_p.read_text()) if evals_p.exists() else None,
        "pytest": json.loads(pyrep.read_text()) if pyrep.exists() else None,
        "invariants": [{"id": k, "description": d, "code": snippets.get(k, ""), "runs": {r: v.get(k) for r, v in runs_checks.items()}}
                       for k, d in run_checks.INVARIANTS],
        "guard_tests": ["tests/test_guards.py", "tests/test_state_machine.py", "tests/test_config.py::test_claimed_vs_enacted"],
        "states": C.STATES,
    }


def tree_html(paths):
    root = {}
    for p in paths:
        node = root
        parts = p.split("/")
        for part in parts[:-1]:
            node = node.setdefault(part + "/", {})
        node[parts[-1]] = p

    def walk(n, depth=0):
        out = []
        for k in sorted(n, key=lambda x: (not x.endswith("/"), x.lower())):
            v = n[k]
            if isinstance(v, dict):
                out.append(f'<details {"open" if depth < 1 or k in (".claude/", "skills/") else ""}><summary>{html.escape(k)}</summary>{walk(v, depth + 1)}</details>')
            else:
                out.append(f'<div class="f" data-path="{html.escape(v)}" onclick="openFile(this.dataset.path)">{html.escape(k)}</div>')
        return "".join(out)
    return walk(root)


def main():
    data = collect()
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(C.ROOT / "templates")), autoescape=False)
    tpl = env.get_template("showcase.html.j2")
    data = brand.neutral_data(data)            # no assistant or vendor names on the page (files on disk unchanged)
    blob = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/")
    out = C.ROOT / "showcase.html"
    out.write_text(tpl.render(data_json=blob, tree=tree_html(list(data["files"])), mermaid=data["mermaid"],
                              prompt_ids=[p["id"] for p in data["prompts"]], esc=html.escape))
    print(f"Wrote {out} ({out.stat().st_size / 1024:.0f} KB): {len(data['files'])} files, {len(data['prompts'])} prompts, "
          f"{len(data['skills'])} SKILL.md, {len(data['scripts'])} scripts, {len((data['evals'] or {}).get('results', []))} evals, "
          f"{len(data['invariants'])} invariants")


if __name__ == "__main__":
    main()
