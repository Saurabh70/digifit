"""Build how_it_works.html — a plain-English explainer linked from the start page's top bar.

    .venv/bin/python scripts/build_how_it_works.py

Reads config/plain_english.yaml (questions, methods, rules, terms) and config/rules.yaml (which smaller questions belong
to which framework). Display only: nothing here scores or decides anything.
"""
from __future__ import annotations

import jinja2
import yaml

import common as C

OUT = C.ROOT / "how_it_works.html"
FW_ORDER = ["miles_snow", "thompson", "structure", "ambidexterity", "kotter", "lewin"]
FW_SHORT = {"miles_snow": "Strategy type (Miles and Snow)", "thompson": "Teamwork (Thompson)",
            "structure": "Structure (mechanistic vs organic)", "ambidexterity": "Home for digital (ambidexterity)",
            "kotter": "Progress of the change (Kotter)", "lewin": "Forces for and against (Lewin)"}


def data() -> dict:
    plain = yaml.safe_load((C.ROOT / "config" / "plain_english.yaml").read_text())
    fws = C.rules()["frameworks"]
    frameworks = []
    for k in FW_ORDER:
        ids = list(fws[k]["indicators"])
        if k == "ambidexterity" and fws[k].get("contextual_indicator"):
            ids.append(fws[k]["contextual_indicator"])
        frameworks.append({"key": k, "name": FW_SHORT[k], **plain["frameworks"][k],
                           "indicators": [{"id": i, **plain["indicators"][i]} for i in ids]})
    rules = [{"id": r, **plain["rules"][r]} for r in sorted(plain["rules"])]
    return {"frameworks": frameworks, "rules": rules, "terms": plain["terms"], "built_at": C.now()}


def render(d: dict) -> str:
    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(C.ROOT / "templates")), autoescape=True)
    return env.get_template("how_it_works.html.j2").render(**d)


def main():
    OUT.write_text(render(data()))
    print(f"Wrote {OUT}")
    import build_explainer                 # its sister page ("Why it works") reads the same config, so keep both current
    print(f"Wrote {build_explainer.build()['path']}")


if __name__ == "__main__":
    main()
