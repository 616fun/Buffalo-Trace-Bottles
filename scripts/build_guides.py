#!/usr/bin/env python3
"""
build_guides.py — Build the static editorial pages (guides, About, Contact,
Disclaimer) from Markdown sources in content/.

Not part of the daily pipeline. Run by hand after editing anything in content/:

    pip install markdown      # only needed to run this script
    python scripts/build_guides.py

Inputs
  content/guides/<slug>.md    -> /guides/<slug>/index.html
  content/pages/<slug>.md     -> /<slug>/index.html  (about, contact, disclaimer)
Also writes /guides/index.html (the hub) and prints every URL it wrote, so they
can be pasted into sitemap.xml.

Each source file starts with a small header block:

    ---
    title: Page title (used in <title> and the H1)
    description: One-sentence meta description
    updated: 2026-12-05
    related: slug-a, slug-b, slug-c
    sources:
    - Source title | https://example.com/page
    ---
    Markdown body...

No page here shows live tracker numbers; anything that needs them links to the
tracker instead, so these pages never go stale overnight.
"""

import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://buffalotracebottledrops.com"

CSS = """
:root{--bg:#F7F3ED;--surface:#fff;--text:#1A0F05;--text2:#5C4A32;--muted:#8A7A64;--amber:#C07328;--amberdk:#9A5A1C;--gold:#F0C060;--border:rgba(0,0,0,.08)}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:var(--bg);color:var(--text);line-height:1.7;font-size:17px}
a{color:var(--amberdk)}
header{background:#1A0F05;padding:14px 20px}
.hdr{max-width:760px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;gap:8px 22px}
header a{color:#F7F3ED;text-decoration:none;font-weight:600}
header .gold{color:var(--gold)}
header nav{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:.9rem}
header nav a{font-weight:500;opacity:.9}
main{max-width:760px;margin:0 auto;padding:32px 20px 70px}
h1{font-size:1.85rem;line-height:1.25;margin-bottom:10px}
h2{font-size:1.3rem;line-height:1.3;margin:34px 0 10px}
h3{font-size:1.08rem;margin:24px 0 8px}
p{margin:0 0 16px;color:#2c2013}
ul,ol{margin:0 0 16px 22px}
li{margin-bottom:6px}
.meta{color:var(--muted);font-size:.88rem;margin-bottom:22px}
.lede{font-size:1.08rem;color:var(--text2)}
table{border-collapse:collapse;width:100%;margin:0 0 18px;font-size:.93rem}
th,td{border:1px solid var(--border);padding:8px 10px;text-align:left;vertical-align:top}
th{background:#efe7da}
.note{background:var(--surface);border-left:4px solid var(--amber);border-radius:8px;padding:14px 16px;margin:0 0 18px;font-size:.95rem}
.related,.sources{background:var(--surface);border-radius:12px;padding:18px 20px;margin-top:30px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
.related h2,.sources h2{margin-top:0;font-size:1.05rem}
.sources li{font-size:.9rem;word-break:break-word}
.cta{display:inline-block;background:var(--amber);color:#fff;text-decoration:none;font-weight:600;padding:12px 20px;border-radius:10px;margin:6px 0 0}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin:18px 0}
.card{background:var(--surface);border-radius:12px;padding:16px 18px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
.card a{font-weight:600;text-decoration:none}
.card p{font-size:.9rem;margin:6px 0 0;color:var(--text2)}
footer{border-top:1px solid var(--border);margin-top:40px;padding-top:18px;font-size:.84rem;color:var(--muted)}
footer a{color:var(--text2)}
footer p{margin:0 0 8px;color:var(--muted)}
"""

NAV = (
    '<a href="/">Tracker</a><a href="/guides/">Guides</a>'
    '<a href="/about/">About</a><a href="/contact/">Contact</a>'
)

FOOTER = """<footer>
    <p><a href="/">Tracker</a> · <a href="/guides/">Guides</a> · <a href="/about/">About</a> · <a href="/contact/">Contact</a> · <a href="/sms.html">SMS Alerts</a> · <a href="/tip/">Tip</a></p>
    <p><a href="/privacy/">Privacy Policy</a> · <a href="/terms/">Terms</a> · <a href="/disclaimer/">Disclaimer</a></p>
    <p>Buffalo Trace Bottle Drops, a service of 616 Labs, LLC. Independently operated and not affiliated with, endorsed by, or sponsored by Buffalo Trace Distillery or Sazerac Company, Inc. Informational only. Please drink responsibly; you must be 21 or older to purchase alcohol in the United States.</p>
  </footer>"""


def parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", raw, re.S)
    if not m:
        sys.exit(f"{path}: missing header block")
    head, body = m.group(1), m.group(2)
    meta = {"sources": [], "related": []}
    in_src = False
    for line in head.split("\n"):
        if line.startswith("sources:"):
            in_src = True
            continue
        if in_src and line.startswith("- "):
            t, _, u = line[2:].partition("|")
            meta["sources"].append((t.strip(), u.strip()))
            continue
        in_src = False
        k, _, v = line.partition(":")
        v = v.strip()
        if k == "related":
            meta["related"] = [s.strip() for s in v.split(",") if s.strip()]
        else:
            meta[k.strip()] = v
    meta["body"] = body.strip()
    meta["slug"] = path.stem
    return meta


def fmt_date(iso):
    d = date.fromisoformat(iso)
    return f"{d:%B} {d.day}, {d.year}"


def page_html(meta, url_path, kind, guides):
    title = meta["title"]
    desc = meta["description"]
    canon = f"{SITE}{url_path}"
    body_html = markdown.markdown(meta["body"], extensions=["tables", "sane_lists"])
    updated = meta.get("updated", "2026-12-05")

    rel_html = ""
    rel = [guides[s] for s in meta["related"] if s in guides]
    if rel:
        items = "".join(
            f'<li><a href="/guides/{g["slug"]}/">{html.escape(g["title"])}</a></li>' for g in rel
        )
        rel_html = f'<aside class="related"><h2>Keep reading</h2><ul>{items}</ul></aside>'

    src_html = ""
    if meta["sources"]:
        items = "".join(
            f'<li><a href="{html.escape(u)}" rel="noopener">{html.escape(t)}</a></li>'
            for t, u in meta["sources"]
        )
        src_html = (
            '<aside class="sources"><h2>Sources</h2>'
            "<p style=\"font-size:.88rem;margin-bottom:8px\">Facts that can change (prices, rules, hours) were checked against these pages on the date shown above. "
            "Check the source before you act on anything time-sensitive.</p>"
            f"<ul>{items}</ul></aside>"
        )

    byline = ""
    if kind == "guide":
        byline = (
            f'<p class="meta">By Buffalo Trace Bottle Drops · Last reviewed {fmt_date(updated)}</p>'
        )
    elif kind == "page" and meta.get("show_updated", "yes") == "yes":
        byline = f'<p class="meta">Last updated {fmt_date(updated)}</p>'

    cta = ""
    if kind == "guide":
        cta = (
            '<p><a class="cta" href="/">See what the gift shop has today →</a></p>'
        )

    ld = {
        "@context": "https://schema.org",
        "@type": "Article" if kind == "guide" else "WebPage",
        "headline": title,
        "description": desc,
        "url": canon,
        "dateModified": updated,
        "inLanguage": "en-US",
        "publisher": {"@type": "Organization", "name": "Buffalo Trace Bottle Drops (616 Labs, LLC)", "url": SITE + "/"},
    }
    if kind == "guide":
        ld["datePublished"] = meta.get("published", updated)
        ld["author"] = {"@type": "Organization", "name": "Buffalo Trace Bottle Drops"}

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>{html.escape(title)} | Buffalo Trace Bottle Drops</title>
<meta name="description" content="{html.escape(desc, quote=True)}"/>
<link rel="canonical" href="{canon}"/>
<link rel="icon" type="image/svg+xml" href="/favicon.svg"/>
<meta property="og:title" content="{html.escape(title, quote=True)}"/>
<meta property="og:description" content="{html.escape(desc, quote=True)}"/>
<meta property="og:type" content="{'article' if kind == 'guide' else 'website'}"/>
<meta property="og:url" content="{canon}"/>
<meta property="og:image" content="{SITE}/og-image.png"/>
<meta name="twitter:card" content="summary_large_image"/>
<script type="application/ld+json">{json.dumps(ld)}</script>
<style>{CSS}</style>
</head>
<body>
<header><div class="hdr"><a href="/">🥃 Buffalo Trace <span class="gold">Bottle Drops</span></a><nav aria-label="Main">{NAV}</nav></div></header>
<main>
  <h1>{html.escape(title)}</h1>
  {byline}
  {body_html}
  {cta}
  {rel_html}
  {src_html}
  {FOOTER}
</main>
</body>
</html>
"""


def hub_html(guides):
    cards = "".join(
        f'<div class="card"><a href="/guides/{g["slug"]}/">{html.escape(g["title"])}</a>'
        f'<p>{html.escape(g["description"])}</p></div>'
        for g in guides.values()
    )
    meta = {
        "title": "Bourbon Hunting Guides",
        "description": "Plain-English guides to Buffalo Trace gift shop drops, allocated bourbon, release calendars, fair prices and scams to avoid.",
        "body": (
            "These guides sit behind the daily tracker. The tracker tells you what the Buffalo Trace gift shop "
            "posted this morning; the guides explain how allocated bourbon works, what each bottle is, what a "
            "fair price looks like and how to avoid the traps. They are written by 616 Labs, which runs the "
            "tracker, checked against official sources where a fact can change, and dated so you can tell how "
            "fresh they are.\n\nNone of it is insider information. The distillery does not publish a drop "
            "schedule, and neither do we.\n\n@@CARDS@@"
        ),
        "related": [],
        "sources": [],
        "updated": "2026-12-05",
        "slug": "guides",
    }
    page = page_html(meta, "/guides/", "page", guides)
    return page.replace("<p>@@CARDS@@</p>", f'<div class="cards">{cards}</div>')


def main():
    guides = {}
    for p in sorted((ROOT / "content" / "guides").glob("*.md")):
        g = parse(p)
        guides[g["slug"]] = g
    # stable order: by "order" key then title
    guides = dict(sorted(guides.items(), key=lambda kv: (int(kv[1].get("order", 99)), kv[1]["title"])))

    written = []
    for slug, g in guides.items():
        out = ROOT / "guides" / slug / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page_html(g, f"/guides/{slug}/", "guide", guides), encoding="utf-8")
        written.append(f"/guides/{slug}/")

    (ROOT / "guides").mkdir(exist_ok=True)
    (ROOT / "guides" / "index.html").write_text(hub_html(guides), encoding="utf-8")
    written.insert(0, "/guides/")

    for p in sorted((ROOT / "content" / "pages").glob("*.md")):
        m = parse(p)
        out = ROOT / m["slug"] / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page_html(m, f"/{m['slug']}/", "page", guides), encoding="utf-8")
        written.append(f"/{m['slug']}/")

    print("\n".join(written))


if __name__ == "__main__":
    main()
