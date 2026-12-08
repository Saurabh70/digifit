"""Turn a saved web page into readable text, and list the links on a page. Standard library only; no network.

- article_text(html) → {"title", "published", "text"}: the article body. News sites usually publish it in their
  schema.org data (<script type="application/ld+json"> … "articleBody"), which is used when present; otherwise the
  text inside <article>, else <main>, else <body>, without scripts, styles, menus, headers, footers, sidebars and
  forms. Paragraphs and headings become lines.
- links(html, base_url) → [{"text", "url"}]: every <a href>, made absolute, in page order, duplicates removed.

Used by log_source.py (HTML sources) and fetch_source.py --discover (official listing pages).
"""
from __future__ import annotations

import html as _html
import json
import re
import urllib.parse
from html.parser import HTMLParser

SKIP = {"script", "style", "noscript", "nav", "header", "footer", "aside", "form", "svg", "button", "select", "iframe"}
BLOCK = {"p", "div", "section", "li", "ul", "ol", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "table",
         "blockquote", "figcaption", "article", "main", "dd", "dt"}
VOID = {"br", "img", "hr", "meta", "link", "input", "source", "wbr", "area", "base", "col", "embed", "param", "track"}
DATE_META = ("article:published_time", "datepublished", "publishdate", "pubdate", "date", "dc.date", "og:published_time")


class _Article(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = {"article": [], "main": [], "body": []}
        self.inside = {"article": 0, "main": 0, "body": 0}
        self.skip = 0
        self.title, self.in_title, self.published = "", False, ""

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "meta" and not self.published:
            key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key in DATE_META and a.get("content"):
                self.published = a["content"][:25]
        if tag == "title":
            self.in_title = True
        if tag in VOID:
            if tag == "br":
                self._add("\n")
            return
        if tag in SKIP or a.get("aria-hidden") == "true" or a.get("role") in ("navigation", "banner", "contentinfo"):
            self.skip += 1
            return
        if tag in self.inside:
            self.inside[tag] += 1
        if tag in BLOCK:
            self._add("\n")

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        if tag in VOID:
            return
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag in BLOCK:
            self._add("\n")
        if tag in self.inside:
            self.inside[tag] = max(0, self.inside[tag] - 1)

    def handle_data(self, data):
        if self.in_title:
            self.title += data
            return
        if not self.skip:
            self._add(data)

    def _add(self, s):
        for k, n in self.inside.items():
            if n:
                self.parts[k].append(s)


def _tidy(t: str) -> str:
    lines = [re.sub(r"[ \t ]+", " ", ln).strip() for ln in t.split("\n")]
    out, blank = [], False
    for ln in lines:
        if ln:
            out.append(ln)
            blank = False
        elif not blank and out:
            out.append("")
            blank = True
    return "\n".join(out).strip()


def _ld_articles(html: str):
    for m in re.finditer(r'(?is)<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html):
        try:
            data = json.loads(m.group(1).strip())
        except ValueError:
            continue
        stack = [data]
        while stack:
            x = stack.pop()
            if isinstance(x, list):
                stack.extend(x)
            elif isinstance(x, dict):
                if isinstance(x.get("articleBody"), str):
                    yield x
                stack.extend(v for v in x.values() if isinstance(v, (list, dict)))


def _ld_body(s: str) -> str:
    s = _html.unescape(re.sub(r"(?i)<br\s*/?>|</p>", "\n", s))
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"(?<=[.!?”\"])\s{2,}(?=[A-Z“\"])", "\n", s)        # double spaces after a sentence often mark paragraphs
    return _tidy(s)


def article_text(html: str) -> dict:
    p = _Article()
    p.feed(html)
    p.close()
    text = ""
    for k in ("article", "main", "body"):
        t = _tidy("".join(p.parts[k]))
        if len(t) >= 200 or (t and k == "body"):
            text = t
            break
    if not text:                                   # fragment without <body>: strip tags
        t = re.sub(r"(?is)<(script|style).*?</\1>", " ", html)
        text = _tidy(_html.unescape(re.sub(r"(?s)<[^>]+>", " ", t)))
    ld = max(_ld_articles(html), key=lambda x: len(x["articleBody"]), default=None)
    if ld and len(ld["articleBody"].strip()) >= 200:
        text = _ld_body(ld["articleBody"])
        title = _tidy(str(ld.get("headline") or "")) or _tidy(p.title)
        return {"title": title, "published": p.published or str(ld.get("datePublished") or "")[:25], "text": text}
    return {"title": _tidy(p.title), "published": p.published, "text": text}


class _Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.cur = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.cur = {"href": href, "text": [], "title": dict(attrs).get("title") or ""}

    def handle_data(self, data):
        if self.cur is not None:
            self.cur["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.cur is not None:
            self.out.append(self.cur)
            self.cur = None


def links(html: str, base_url: str) -> list[dict]:
    p = _Links()
    p.feed(html)
    p.close()
    seen, out = set(), []
    for a in p.out:
        href = a["href"].strip()
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue
        url = urllib.parse.urljoin(base_url, href)
        if not url.startswith(("http://", "https://")) or url in seen:
            continue
        seen.add(url)
        text = re.sub(r"\s+", " ", "".join(a["text"])).strip() or a["title"].strip()
        out.append({"text": text, "url": url})
    return out
