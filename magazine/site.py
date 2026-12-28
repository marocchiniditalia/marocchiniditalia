"""Genera il sito statico (HTML) dall'archivio degli articoli."""
import os
import re
import shutil
import unicodedata
from datetime import datetime
from email.utils import format_datetime
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import config

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]


def data_it(iso: str) -> str:
    d = datetime.fromisoformat(iso)
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def _write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def catslug(cat: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", cat.lower()).encode("ascii", "ignore").decode()).strip("-")


def cover_url(article: dict):
    """Percorso della copertina salvata in static/covers, o None."""
    return article.get("cover")


def build_site(articles: list):
    env = Environment(loader=FileSystemLoader(config.TEMPLATES_DIR), autoescape=select_autoescape())
    env.filters["data_it"] = data_it
    env.filters["catslug"] = catslug
    env.filters["cover"] = cover_url
    common = {
        "site_name": config.SITE_NAME,
        "tagline": config.SITE_TAGLINE,
        "site_url": config.SITE_URL,
        "categories": config.CATEGORIES,
        "year": datetime.now().year,
    }
    out = config.OUTPUT_DIR
    os.makedirs(out, exist_ok=True)
    if os.path.isdir(config.STATIC_DIR):
        shutil.copytree(config.STATIC_DIR, os.path.join(out, "static"), dirs_exist_ok=True)

    # Home
    # Home: notizia principale + ultime notizie + una sezione per categoria (le categorie vuote non appaiono)
    lead_slug = articles[0]["slug"] if articles else None
    sections = []
    for cat in config.CATEGORIES:
        items = [a for a in articles if a["categoria"] == cat and a["slug"] != lead_slug][:4]
        if items:
            sections.append((cat, items))
    _write(os.path.join(out, "index.html"), env.get_template("index.html").render(
        **common, articles=articles, sections=sections, title=None, root="."))

    # Pagine categoria
    for cat in config.CATEGORIES:
        items = [a for a in articles if a["categoria"] == cat]
        _write(os.path.join(out, "categoria", f"{catslug(cat)}.html"), env.get_template("category.html").render(
            **common, articles=items[:60], title=cat, root=".."))

    # Articoli
    tpl = env.get_template("article.html")
    for a in articles:
        related = [r for r in articles if r["categoria"] == a["categoria"] and r["slug"] != a["slug"]][:3]
        _write(os.path.join(out, "articoli", f"{a['slug']}.html"),
               tpl.render(**common, a=a, related=related, title=a["titolo"], root=".."))

    # Feed RSS del magazine
    rss_items = "".join(
        f"<item><title>{escape(a['titolo'])}</title>"
        f"<link>{config.SITE_URL}/articoli/{a['slug']}.html</link>"
        f"<guid>{config.SITE_URL}/articoli/{a['slug']}.html</guid>"
        f"<pubDate>{format_datetime(datetime.fromisoformat(a['published']))}</pubDate>"
        f"<description>{escape(a['sommario'])}</description></item>"
        for a in articles[:30]
    )
    _write(os.path.join(out, "feed.xml"),
           f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
           f"<title>{escape(config.SITE_NAME)}</title><link>{config.SITE_URL}</link>"
           f"<description>{escape(config.SITE_TAGLINE)}</description><language>it</language>"
           f"{rss_items}</channel></rss>")
    _write(os.path.join(out, ".nojekyll"), "")
    host = config.SITE_URL.split("://")[-1].split("/")[0]
    if host and "github.io" not in host and "localhost" not in host:
        _write(os.path.join(out, "CNAME"), host)  # dominio personalizzato su GitHub Pages
    print(f"[sito] generato con {len(articles)} articoli in {out}")
