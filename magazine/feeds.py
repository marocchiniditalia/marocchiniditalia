"""Legge i feed RSS e restituisce le notizie non ancora elaborate."""
import html
import re
from datetime import datetime, timezone

import feedparser

from . import config

USER_AGENT = "Mozilla/5.0 (compatible; MarocchiniDItaliaBot/1.0; RSS reader)"


def _clean_html(raw: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw or "", flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>|</p>|</h\d>|</li>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    # Togli la frase automatica di WordPress "The post ... appeared first on ..."
    text = re.sub(r"The post .*? appeared first on .*", "", text, flags=re.S)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _published(entry) -> str:
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime(*parsed[:6], tzinfo=timezone.utc).isoformat()
    return datetime.now(timezone.utc).isoformat()


def fetch_new(known_links: set) -> list:
    items = []
    for feed in config.FEEDS:
        parsed = feedparser.parse(feed["url"], agent=USER_AGENT)
        if parsed.bozo and not parsed.entries:
            print(f"[feed] errore su {feed['url']}: {parsed.bozo_exception}")
            continue
        for e in parsed.entries:
            link = e.get("link", "").strip()
            if not link or link in known_links:
                continue
            content = ""
            if e.get("content"):
                content = e.content[0].get("value", "")
            body = _clean_html(content or e.get("summary", ""))
            kind = feed.get("kind", "full")
            source_name = feed["name"]
            if kind == "headline":
                # Google News: il titolo finisce con " - Nome testata"
                src = e.get("source", {}).get("title") if e.get("source") else None
                if src:
                    source_name = src
            elif len(body) < 200:  # troppo poco testo per scrivere un articolo
                continue
            items.append({
                "kind": kind,
                "source_name": source_name,
                "source_lang": feed["lang"],
                "source_url": link,
                "source_title": html.unescape(e.get("title", "")).strip(),
                "source_categories": [t.get("term", "") for t in e.get("tags", [])],
                "published": _published(e),
                "text": body[:12000],
            })
    items.sort(key=lambda x: x["published"], reverse=True)
    print(f"[feed] {len(items)} notizie nuove trovate")
    return items
