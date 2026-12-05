"""Tiny Markdown → HTML converter (headings, paragraphs, lists, tables, code fences,
inline code, bold, italic, links). ```mermaid fences become <pre class="mermaid">.
Used by build_dashboard.py, build_one_pager.py and build_showcase.py so pages work offline."""
import html
import re


def _inline(s: str) -> str:
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', s)
    return s


def render(md: str) -> str:
    lines = md.replace("\r\n", "\n").split("\n")
    out, i = [], 0
    if lines and lines[0].strip() == "---":            # skip YAML front matter, show it as a table
        j = 1
        while j < len(lines) and lines[j].strip() != "---":
            j += 1
        fm = [l for l in lines[1:j] if ":" in l]
        if fm:
            out.append('<table class="fm">' + "".join(
                f"<tr><th>{html.escape(l.split(':', 1)[0])}</th><td>{_inline(l.split(':', 1)[1].strip())}</td></tr>" for l in fm) + "</table>")
        i = j + 1
    para = []

    def flush():
        if para:
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
            para.clear()
    while i < len(lines):
        l = lines[i]
        if l.startswith("```"):
            flush()
            lang = l[3:].strip()
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].startswith("```"):
                buf.append(lines[j])
                j += 1
            code = html.escape("\n".join(buf), quote=False)
            out.append(f'<pre class="mermaid">{code}</pre>' if lang == "mermaid" else f'<pre><code class="language-{lang or "text"}">{code}</code></pre>')
            i = j + 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", l)
        if m:
            flush()
            n = len(m.group(1))
            out.append(f"<h{n}>{_inline(m.group(2))}</h{n}>")
            i += 1
            continue
        if l.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            flush()
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            head = cells(l)
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(cells(lines[j]))
                j += 1
            out.append("<table><thead><tr>" + "".join(f"<th>{_inline(h)}</th>" for h in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>")
            i = j
            continue
        m = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", l)
        if m:
            flush()
            tag = "ol" if m.group(2)[0].isdigit() else "ul"
            items = []
            while i < len(lines):
                mm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", lines[i])
                if mm:
                    items.append([len(mm.group(1)), mm.group(3)])
                elif lines[i].startswith("  ") and lines[i].strip() and items:
                    items[-1][1] += " " + lines[i].strip()
                else:
                    break
                i += 1
            out.append(f"<{tag}>" + "".join(f'<li{" class=sub" if ind >= 2 else ""}>{_inline(t)}</li>' for ind, t in items) + f"</{tag}>")
            continue
        if not l.strip():
            flush()
        elif l.strip() in ("---", "***"):
            flush()
            out.append("<hr>")
        else:
            para.append(l.strip())
        i += 1
    flush()
    return "\n".join(out)
