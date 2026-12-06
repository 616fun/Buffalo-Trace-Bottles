#!/usr/bin/env python3
"""
build_bottle_pages.py — Generate static per-bottle SEO landing pages.

Each tracked bottle gets its own URL (e.g. /blantons/) with today's
availability baked into the static HTML, title, and meta description —
fully crawlable with no JavaScript required. Regenerated on every pipeline
run by build_data_json.py, so the pages are as fresh as data.json.

Usage:
    python build_bottle_pages.py [--data data.json] [--out-dir .]

Called automatically from build_data_json.py (non-fatal there).
"""

import argparse
import datetime
import json
import sys
from pathlib import Path

SITE = "https://buffalotracebottledrops.com"

# slug → bottle key + static copy (facts only; no invented pricing claims)
PAGES = {
    "blantons": {
        "key": "blantons",
        "know": """<p>Blanton's Original Single Barrel is bottled at 93 proof and carries no age statement. Each bottle comes from a single barrel, so the barrel number on the label tells you which one you have and two bottles can taste different. At the distillery it is one of the rotating gift shop bottles. Buffalo Trace's own purchasing page limits most brands other than Buffalo Trace bourbon to one per visitor every three calendar months, so one trip will not supply a stockpile.</p>
  <p>If a seller quotes a price far above the gift shop price shown here, that is almost certainly a resale price rather than a retail one. Our guide covers the bottle, the stopper letters and what to check before you buy.</p>""",
        "guides": [("/guides/blantons-single-barrel-guide/","Blanton's Single Barrel: what it is and what to expect"),("/guides/msrp-vs-secondary-market-prices/","MSRP vs. secondary market prices"),("/guides/scams-and-fake-bottles/","Scams and fake bottles")],
        "h1": "Blanton's Single Barrel",
        "series": "Blanton's",
        "about": ("Blanton's Single Barrel — the original single barrel bourbon, "
                  "first bottled in 1984 and instantly recognizable by its round "
                  "grenade-shaped bottle and horse-and-jockey stopper. Allocated "
                  "nearly everywhere, but a regular at the Buffalo Trace "
                  "Distillery gift shop in Frankfort, Kentucky."),
        "notes": ["Citrus & honey", "Vanilla", "Baking spice", "Caramel corn"],
    },
    "weller-antique-107": {
        "key": "weller107",
        "know": """<p>Weller Antique 107 is a wheated bourbon bottled at 107 proof with no age statement. It belongs to a family that also includes Special Reserve, 12 Year, Full Proof, C.Y.P.B. and Single Barrel. This page follows Antique 107 only; other Weller bottles that appear at the gift shop are noted in our records but are not forecast.</p>
  <p>People often compare Weller with the Van Winkle bourbons because both are wheated and the Van Winkle line is produced in partnership with Buffalo Trace. They are different products, and our Weller guide explains how the bottles in the family differ.</p>""",
        "guides": [("/guides/weller-bourbon-lineup-guide/","The W.L. Weller lineup, from Special Reserve to Single Barrel"),("/guides/wheated-vs-rye-high-corn-bourbon/","Wheated vs. rye-forward bourbon"),("/guides/pappy-van-winkle-guide/","Pappy Van Winkle and the Van Winkle lineup")],
        "h1": "Weller Antique 107",
        "series": "W.L. Weller",
        "about": ("Weller Antique 107 is the higher-proof expression of Buffalo "
                  "Trace's wheated bourbon line — the same wheated mashbill "
                  "family as Pappy Van Winkle, bottled at 107 proof. One of the "
                  "most hunted shelf bottles in America and a frequent sight at "
                  "the distillery gift shop."),
        "notes": ["Cherry & red fruit", "Cinnamon", "Brown sugar", "Long spicy finish"],
    },
    "eh-taylor-small-batch": {
        "key": "ehtaylor_sb",
        "know": """<p>Colonel E.H. Taylor, Jr. Small Batch is bottled in bond, which means one distillation season, one distillery, at least four years in a federally bonded warehouse and exactly 100 proof. It is one of the rotating gift shop bottles, and on our records it has been the one listed most often. That says something about the distillery's gift shop; it says nothing about the bottle at your local store, where it is typically allocated.</p>
  <p>The wider E.H. Taylor line includes Single Barrel, Barrel Proof, Straight Rye and limited releases. Our guide explains what separates them and what the bottled-in-bond label does and does not guarantee.</p>""",
        "guides": [("/guides/eh-taylor-lineup-guide/","Colonel E.H. Taylor Jr.: the bottled-in-bond lineup explained"),("/guides/single-barrel-small-batch-bottled-in-bond/","What bourbon labels mean"),("/guides/msrp-vs-secondary-market-prices/","MSRP vs. secondary market prices")],
        "h1": "E.H. Taylor Small Batch",
        "series": "E.H. Taylor, Jr.",
        "about": ("Colonel E.H. Taylor, Jr. Small Batch is a bottled-in-bond "
                  "bourbon (100 proof) honoring the founding father of the "
                  "bonded whiskey movement. The most reliably available of the "
                  "four rotating gift shop bottles — but far from guaranteed."),
        "notes": ["Caramel & toffee", "Ripe apple", "Tobacco", "Toasted oak"],
    },
    "eagle-rare": {
        "key": "eagle_rare",
        "know": """<p>Eagle Rare 10 Year is a Kentucky straight bourbon with a ten-year age statement, bottled at 90 proof. It was long marketed as a single barrel bourbon, but reviewers and retailers report that the wording was dropped from the standard label when bottling moved to an automated line. Of the four bottles we track, it has been listed on the fewest days since March 2026.</p>
  <p>Because it is listed less often, a trip planned around Eagle Rare alone carries more risk than one planned around other bottles. Our Eagle Rare guide and our data summary set out what the record shows.</p>""",
        "guides": [("/guides/eagle-rare-10-year-guide/","Eagle Rare 10 Year: why it is the hardest gift shop bottle to catch"),("/guides/what-the-tracker-has-recorded/","What the tracker has recorded since March 2026"),("/guides/planning-a-buffalo-trace-visit/","Planning a visit to the Buffalo Trace gift shop")],
        "h1": "Eagle Rare 10 Year",
        "series": "Eagle Rare",
        "about": ("Eagle Rare 10 Year is a Kentucky straight bourbon with a ten-year "
                  "age statement, widely regarded as a good value at its "
                  "suggested price. It has been the hardest of the four "
                  "rotating bottles to catch at the Buffalo Trace gift shop."),
        "notes": ["Toffee & orange peel", "Herbs", "Leather", "Dry oak finish"],
    },
}

SLUGS = list(PAGES.keys())


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def fmt_date(iso):
    d = datetime.date.fromisoformat(iso)
    return d.strftime("%B %-d, %Y") if sys.platform != "win32" else d.strftime("%B %d, %Y")


def fmt_short(iso):
    return datetime.date.fromisoformat(iso).strftime("%b %-d")


def build_page(slug, cfg, data):
    b = next(x for x in data["bottles"] if x["key"] == cfg["key"])
    meta, today, cal = data["meta"], data["today"], data["calendar"]
    updated = fmt_date(meta["last_updated"])
    avail = b["available_today"] == 1
    status_word = "Available Today" if avail else "Not Available Today"
    status_sym = "✓" if avail else "✗"
    open_days = [d for d in cal if not d.get("is_closure")]
    days_avail = sum(1 for d in open_days if d.get(cfg["key"]) == 1)  # exact count (was a rounded estimate from overall_pct)
    pred = round(b.get("prediction_tomorrow_pct") or 0)
    streak_txt = (f"available {b['streak']} day{'s' if b['streak']!=1 else ''} in a row"
                  if b["streak_direction"] == "available"
                  else f"out of stock for {b['streak']} day{'s' if b['streak']!=1 else ''}")
    price = b.get("gift_shop_price")
    price_html = (f'<div class="stat"><div class="v">${price:.2f}</div>'
                  f'<div class="l">Gift shop price</div></div>') if price else ""
    last14 = [d for d in cal][-14:]
    dots = "".join(
        f'<span class="dot {"on" if d.get(cfg["key"])==1 else ("cl" if d.get("is_closure") else "off")}" '
        f'title="{d["date"]}"></span>' for d in last14)
    notes = "".join(f'<span class="chip">{n}</span>' for n in cfg["notes"])
    others = " · ".join(
        f'<a href="/{s}/">{PAGES[s]["h1"]}</a>' for s in SLUGS if s != slug)

    title = f"Is {cfg['h1']} Available at Buffalo Trace Today? {status_sym} {status_word} ({updated})"
    desc = (f"{cfg['h1']} is {'AVAILABLE' if avail else 'not available'} at the Buffalo Trace "
            f"Distillery gift shop today ({updated}) — {streak_txt}. Seen {days_avail} of "
            f"{len(open_days)} tracked days; {pred}% predicted for tomorrow. Updated every morning.")

    faq_json = json.dumps({
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question",
             "name": f"Is {cfg['h1']} available at the Buffalo Trace gift shop today?",
             "acceptedAnswer": {"@type": "Answer",
                 "text": f"As of {updated}: {cfg['h1']} is {'available' if avail else 'not available'} at the Buffalo Trace Distillery gift shop ({streak_txt}). This page updates each morning as soon as the gift shop list is posted, with checks starting at 7am EST."}},
            {"@type": "Question",
             "name": f"How often does {cfg['h1']} show up at the Buffalo Trace gift shop?",
             "acceptedAnswer": {"@type": "Answer",
                 "text": f"{cfg['h1']} has been available {days_avail} of {len(open_days)} tracked open days ({b['overall_pct']:.0f}%) since March 2026, averaging one appearance every {b.get('avg_days_between_releases') or '—'} days."}},
        ],
    }, separators=(",", ":"))


    r10 = b.get("rolling_10d_pct"); r30 = b.get("rolling_30d_pct")
    gap = b.get("avg_days_between_releases")
    last_seen = fmt_date(b["last_seen"]) if b.get("last_seen") else None
    prices_as_of = meta.get("prices_as_of")
    price_note = (f"The gift shop price shown above was last verified on {fmt_date(prices_as_of)}. "
                  f"The distillery's availability page no longer lists prices, so we have no newer official figure; confirm at the counter.") if (price and prices_as_of) else ""
    record_html = (
        f"<p>Since tracking began on March 13, 2026, {cfg['h1']} was listed on {days_avail} of "
        f"{len(open_days)} open days ({b['overall_pct']:.0f}%). "
        + (f"Over the most recent 30 logged days it was listed {r30:.0f}% of the time, and over the most recent 10 days {r10:.0f}%. " if r10 is not None and r30 is not None else "")
        + (f"It was last listed on {last_seen}. " if last_seen else "")
        + (f"The average gap between listings is {gap:.1f} days. " if gap else "")
        + f"The forecast's confidence level is {b.get('confidence','n/a')}, which describes how much history it rests on, not how likely it is to be right.</p>")
    know_html = cfg["know"]
    guides_html = "".join(f'<li><a href="{h}">{l}</a></li>' for h, l in cfg["guides"])
    data_note = f"""<h2>About the data on this page</h2>
  <p style="color:var(--text2)"><strong>Source.</strong> Everything here comes from the Gift Shop Product Availability page on the Buffalo Trace Distillery website. We read it once each morning, starting at 7am Eastern (8am on Sundays), and rebuild this page after each read. <strong>Last updated {updated}.</strong></p>
  <p style="color:var(--text2)"><strong>What "available" means.</strong> The bottle was listed on that morning's page. The distillery says availability can change during the day and is not guaranteed, so a listing is not a reservation. Closure days are left out of the percentages so a holiday does not look like a shortage.</p>
  <p style="color:var(--text2)"><strong>The forecast.</strong> Tomorrow's figure is a statistical estimate built from the day-to-day changes we have recorded. It is not inside information, and the distillery does not publish future availability. {price_note} The full method is explained in <a href="/guides/how-to-read-the-tracker/">how to read the tracker</a>.</p>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1.0"/>
<title>{title}</title>
<meta name="description" content="{desc}"/>
<link rel="canonical" href="{SITE}/{slug}/"/>
<link rel="icon" type="image/svg+xml" href="/favicon.svg"/>
<meta property="og:title" content="{title}"/>
<meta property="og:description" content="{desc}"/>
<meta property="og:type" content="website"/>
<meta property="og:url" content="{SITE}/{slug}/"/>
<meta property="og:image" content="{SITE}/og-image.png"/>
<meta name="twitter:card" content="summary_large_image"/>
<script type="application/ld+json">{faq_json}</script>
<style>
:root{{--bg:#F7F3ED;--surface:#fff;--text:#1A0F05;--text2:#5C4A32;--muted:#9C8B75;--amber:#C07328;--gold:#F0C060;--green:#166534;--red:#991B1B;--border:rgba(0,0,0,.08)}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif;background:var(--bg);color:var(--text);line-height:1.6}}
a{{color:var(--amber)}}
header{{background:#1A0F05;padding:16px 24px}}
header a{{color:#F7F3ED;text-decoration:none;font-weight:600}}
.hdr{{max-width:760px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;gap:8px 22px}}
header nav{{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:.9rem}}
header nav a{{font-weight:500;opacity:.9}}
.more{{background:var(--surface);border-radius:12px;padding:16px 20px;margin-top:24px;box-shadow:0 1px 3px rgba(0,0,0,.05)}}
.more ul{{margin:8px 0 0 20px}}
header .gold{{color:var(--gold)}}
main{{max-width:760px;margin:0 auto;padding:36px 24px 80px}}
.status{{background:var(--surface);border-radius:14px;padding:28px;box-shadow:0 1px 4px rgba(0,0,0,.06);margin-bottom:24px;border-left:6px solid {('#4CAF50' if avail else '#EF5350')}}}
.status h1{{font-size:1.5rem;margin-bottom:6px}}
.badge{{display:inline-block;font-weight:700;padding:4px 14px;border-radius:20px;font-size:.95rem;
 background:{('#F0FDF4' if avail else '#FEF2F2')};color:{('#166534' if avail else '#991B1B')};border:1px solid {('#BBF7D0' if avail else '#FECACA')}}}
.upd{{color:var(--muted);font-size:.82rem;margin-top:8px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:24px 0}}
.stat{{background:var(--surface);border-radius:10px;padding:16px;text-align:center;box-shadow:0 1px 3px rgba(0,0,0,.05)}}
.stat .v{{font-size:1.3rem;font-weight:700;color:var(--text2)}}
.stat .l{{font-size:.68rem;color:var(--muted);text-transform:uppercase;letter-spacing:.05em;margin-top:4px}}
h2{{font-size:1.05rem;margin:28px 0 10px}}
.dots{{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}}
.dot{{width:16px;height:16px;border-radius:50%;background:#E8DDD0}}
.dot.on{{background:var(--amber)}}
.dot.cl{{background:#1e2535}}
.chip{{display:inline-block;background:var(--surface);border:1px solid var(--border);border-radius:20px;padding:4px 12px;font-size:.8rem;margin:0 6px 6px 0;color:var(--text2)}}
.cta{{display:inline-block;background:var(--amber);color:#fff;text-decoration:none;font-weight:600;padding:12px 22px;border-radius:10px;margin-top:16px}}
footer{{border-top:1px solid var(--border);margin-top:36px;padding-top:18px;font-size:.78rem;color:var(--muted)}}
footer a{{color:var(--text2)}}
</style>
</head>
<body>
<header><div class="hdr"><a href="/">🥃 Buffalo Trace <span class="gold">Bottle Drops</span></a><nav aria-label="Main"><a href="/">Tracker</a><a href="/guides/">Guides</a><a href="/about/">About</a><a href="/contact/">Contact</a></nav></div></header>
<main>
  <div class="status">
    <h1>Is {cfg['h1']} Available at Buffalo Trace Today?</h1>
    <p><span class="badge">{status_sym} {status_word}</span></p>
    <p style="margin-top:10px;color:var(--text2)">As of this morning's check, {cfg['h1']} is
    <strong>{'available' if avail else 'not available'}</strong> at the Buffalo Trace Distillery
    gift shop in Frankfort, KY — {streak_txt}.</p>
    <p class="upd">Updated {updated} · checked every morning from 7am EST (8am Sun)</p>
  </div>

  <div class="stats">
    <div class="stat"><div class="v">{b['overall_pct']:.0f}%</div><div class="l">Availability rate</div></div>
    <div class="stat"><div class="v">{days_avail}/{len(open_days)}</div><div class="l">Open days seen</div></div>
    <div class="stat"><div class="v">{pred}%</div><div class="l">Tomorrow's forecast</div></div>
    <div class="stat"><div class="v">{(b.get('avg_days_between_releases') or 0):.1f}d</div><div class="l">Avg days between</div></div>
    {price_html}
  </div>

  <h2>Last 14 days at the gift shop</h2>
  <div class="dots">{dots}</div>
  <p style="font-size:.75rem;color:var(--muted)">Amber = available that day · dark = gift shop closed</p>

  <h2>About {cfg['h1']}</h2>
  <p style="color:var(--text2)">{cfg['about']}</p>
  <p style="margin-top:10px">{notes}</p>

  <h2>What to know about {cfg['h1']}</h2>
  <div style="color:var(--text2)">{know_html}</div>

  <h2>What our records show</h2>
  <div style="color:var(--text2)">{record_html}</div>

  {data_note}

  <div class="more"><strong>Related guides</strong><ul>{guides_html}</ul></div>

  <p><a class="cta" href="/">See today's full tracker &amp; predictions →</a></p>

  <footer>
    <p>Also tracked: {others}</p>
    <p style="margin-top:8px">Buffalo Trace Bottle Drops, a service of 616 Labs, LLC · availability data collected daily from
    <a href="https://www.buffalotracedistillery.com/visit-us/product-availability/" rel="noopener">buffalotracedistillery.com</a>
    · Not affiliated with Buffalo Trace Distillery</p>
    <p style="margin-top:8px"><a href="/">Tracker</a> · <a href="/guides/">Guides</a> · <a href="/about/">About</a> · <a href="/contact/">Contact</a> · <a href="/sms.html">SMS Alerts</a> · <a href="/tip/">Tip</a></p>
    <p style="margin-top:8px"><a href="/privacy/">Privacy Policy</a> · <a href="/terms/">Terms</a> · <a href="/disclaimer/">Disclaimer</a></p>
  </footer>
</main>
</body>
</html>
"""


def build_all(data, out_dir: Path):
    written = []
    for slug, cfg in PAGES.items():
        page_dir = out_dir / slug
        page_dir.mkdir(exist_ok=True)
        (page_dir / "index.html").write_text(build_page(slug, cfg, data))
        written.append(f"{slug}/index.html")
    return written


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data.json")
    ap.add_argument("--out-dir", default=None)
    args = ap.parse_args()
    data_path = Path(args.data)
    out_dir = Path(args.out_dir) if args.out_dir else data_path.parent
    data = json.loads(data_path.read_text())
    written = build_all(data, out_dir)
    log(f"[bottle-pages] wrote: {', '.join(written)}")
    print(json.dumps({"success": True, "pages": written}))


if __name__ == "__main__":
    main()
