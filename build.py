# /// script
# requires-python = ">=3.12"
# dependencies = ["feedparser", "httpx"]
# ///
import asyncio
import html
import json
import re
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import feedparser
import httpx

OUT_DIR = Path("dist")

FEEDS = [
    # Frontier Risk & World-Modeling
    {"name": "AI Futures Project", "category": "Frontier Risk", "url": "https://blog.aifutures.org/feed"},
    {"name": "Clear-Eyed AI", "category": "Frontier Risk", "url": "https://www.clear-eyed.ai/feed"},
    {"name": "Planned Obsolescence", "category": "Frontier Risk", "url": "https://www.planned-obsolescence.org/feed"},
    {"name": "ForeWord (Forethought)", "category": "Frontier Risk", "url": "https://newsletter.forethought.org/feed"},
    # Technical Alignment, Control & Evals
    {"name": "Redwood Research", "category": "Technical Alignment", "url": "https://blog.redwoodresearch.org/feed"},
    {"name": "METR", "category": "Technical Alignment", "url": "https://metr.org/feed.xml"},
    # Compute, Verification & Geopolitics
    {"name": "SemiAnalysis", "category": "Compute & Geopolitics", "url": "https://newsletter.semianalysis.com/feed"},
    # Forecasting & Political Economy
    {"name": "Obsolete", "category": "Forecasting & Economy", "url": "https://www.obsolete.pub/feed"},
    # News & Roundups
    {"name": "Zvi (Don't Worry About the Vase)", "category": "News & Roundups", "url": "https://thezvi.wordpress.com/feed/"},
    {"name": "Transformer", "category": "News & Roundups", "url": "https://www.transformernews.ai/feed"},
    {"name": "AI Safety Newsletter", "category": "News & Roundups", "url": "https://newsletter.safe.ai/feed"},
]


def strip_html(text: str) -> str:
    clean = re.sub(r"<[^>]+>", "", text or "")
    return html.unescape(" ".join(clean.split()))


def shorten(text: str, limit: int = 280) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def parse_date(entry) -> datetime:
    for field in ("published", "updated"):
        raw = entry.get(field)
        if raw:
            try:
                dt = parsedate_to_datetime(raw)
                return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
            except Exception:
                pass
    if entry.get("published_parsed"):
        return datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
    return datetime(1970, 1, 1, tzinfo=timezone.utc)


async def fetch_feed(client: httpx.AsyncClient, cfg: dict) -> list[dict]:
    try:
        resp = await client.get(cfg["url"], timeout=15.0, follow_redirects=True)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.text)
        posts = []
        for entry in parsed.entries[:8]:
            dt = parse_date(entry)
            posts.append({
                "title": entry.get("title", "Untitled"),
                "url": entry.get("link", "#"),
                "source": cfg["name"],
                "category": cfg["category"],
                "published_iso": dt.isoformat(),
                "published_display": dt.strftime("%Y-%m-%d"),
                "summary": shorten(strip_html(entry.get("summary", ""))),
            })
        print(f"[OK] {cfg['name']}: {len(posts)} posts")
        return posts
    except Exception as e:
        print(f"[WARN] {cfg['name']} failed: {e}")
        return []


async def build():
    async with httpx.AsyncClient(headers={"User-Agent": "AISafetyStaticAggregator/1.0"}) as client:
        batches = await asyncio.gather(*(fetch_feed(client, f) for f in FEEDS))

    posts = sorted(
        (p for batch in batches for p in batch),
        key=lambda x: x["published_iso"],
        reverse=True,
    )

    if not posts:
        # Fail the run so the last good page stays online instead of an empty one.
        sys.exit("No feed could be fetched, nothing built.")

    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "feed.json").write_text(json.dumps(posts, indent=2), encoding="utf-8")

    categories = sorted({p["category"] for p in posts})
    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    buttons_html = '<button class="active" onclick="filterPosts(\'All\', this)">All</button>' + "".join(
        f'<button onclick="filterPosts({html.escape(json.dumps(c))}, this)">{html.escape(c)}</button>'
        for c in categories
    )

    cards_html = "".join(
        f"""
        <article class="card" data-category="{html.escape(p['category'])}">
          <div class="meta"><strong>{html.escape(p['source'])}</strong> · {html.escape(p['category'])} · {p['published_display']}</div>
          <h2><a href="{html.escape(p['url'])}" target="_blank" rel="noopener">{html.escape(p['title'])}</a></h2>
          <p>{html.escape(p['summary'])}</p>
        </article>
        """
        for p in posts
    )

    page_html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AI Safety & Frontier Feed</title>
  <style>
    body {{ max-width: 780px; margin: 2rem auto; padding: 0 1rem; font-family: system-ui, sans-serif; line-height: 1.55; color: #18181b; }}
    header {{ margin-bottom: 1.5rem; border-bottom: 1px solid #e4e4e7; padding-bottom: 1rem; }}
    h1 {{ margin: 0 0 0.25rem 0; font-size: 1.6rem; }}
    .updated {{ color: #71717a; font-size: 0.85rem; }}
    .filters {{ display: flex; flex-wrap: wrap; gap: 0.5rem; margin: 1rem 0 1.5rem 0; }}
    button {{ border: 1px solid #d4d4d8; background: #fff; padding: 0.35rem 0.75rem; border-radius: 6px; cursor: pointer; font-size: 0.85rem; }}
    button.active {{ background: #18181b; color: #fff; border-color: #18181b; }}
    .card {{ padding: 1rem 0; border-bottom: 1px solid #f4f4f5; }}
    .meta {{ font-size: 0.82rem; color: #71717a; margin-bottom: 0.25rem; }}
    h2 {{ margin: 0 0 0.35rem 0; font-size: 1.15rem; }}
    h2 a {{ color: #18181b; text-decoration: none; }}
    h2 a:hover {{ text-decoration: underline; }}
    p {{ margin: 0; color: #3f3f46; font-size: 0.95rem; }}
  </style>
</head>
<body>
  <header>
    <h1>AI Safety & Frontier Feed</h1>
    <div class="updated">Last updated: {updated_at} · <a href="feed.json">JSON</a></div>
    <div class="filters">{buttons_html}</div>
  </header>
  <main id="feed">{cards_html}</main>
  <script>
    function filterPosts(cat, btn) {{
      document.querySelectorAll('.filters button').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      document.querySelectorAll('.card').forEach(el => {{
        el.style.display = (cat === 'All' || el.dataset.category === cat) ? 'block' : 'none';
      }});
    }}
  </script>
</body>
</html>"""

    (OUT_DIR / "index.html").write_text(page_html, encoding="utf-8")
    print(f"\nBuilt {OUT_DIR / 'index.html'} with {len(posts)} total posts.")


if __name__ == "__main__":
    asyncio.run(build())
