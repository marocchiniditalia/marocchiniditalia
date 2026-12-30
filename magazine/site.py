"""Genera il sito statico (HTML) dall'archivio degli articoli, dalle guide e dalle pagine editoriali.

Struttura del sito pubblicato (cartella public/):
    index.html                    home
    categoria/<sezione>.html      pagine di sezione
    articoli/<slug>.html          articoli
    guide/index.html, guide/<slug>.html     Guide pratiche (da content/guide/*.md)
    pagine/<slug>.html            Chi siamo, Redazione, Privacy... (da content/pagine/*.md)
    cerca.html + search.json      ricerca interna
    ar/...                        versione araba (solo per i contenuti che hanno una traduzione)
    feed.xml, sitemap.xml, robots.txt
"""
import html
import json
import os
import re
import shutil
import unicodedata
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from . import config

CONTENT_DIR = os.path.join(config.ROOT, "content")
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]
MESI_AR = ["يناير", "فبراير", "مارس", "أبريل", "ماي", "يونيو", "يوليوز", "غشت", "شتنبر", "أكتوبر", "نونبر", "دجنبر"]

try:
    from zoneinfo import ZoneInfo
    ROME = ZoneInfo("Europe/Rome")
except Exception:  # Windows senza il pacchetto tzdata
    ROME = timezone(timedelta(hours=1))

# Testi dell'interfaccia nelle due lingue
STRINGS = {
    "it": {
        "home": "Home", "latest": "Ultime notizie", "ticker": "Ultime", "prev": "Notizia precedente", "next": "Notizia successiva", "all_news": "Tutte le notizie", "search": "Cerca",
        "search_ph": "Cerca tra gli articoli…", "menu": "Menu", "sections": "Sezioni",
        "read_time": "min di lettura", "by": "Marocchini d'Italia", "photo": "Foto",
        "source": "Fonte", "sources": "Fonti e riferimenti", "share": "Condividi", "copy": "Copia link",
        "copied": "Link copiato", "related": "Leggi anche", "updated": "Ultimo aggiornamento",
        "guides_cta": "Le guide della redazione", "all_guides": "Tutte le guide",
        "newsletter": "Newsletter", "newsletter_txt": "Le notizie più importanti della settimana, ogni venerdì nella tua email.",
        "newsletter_soon": "In arrivo", "email_ph": "La tua email", "subscribe": "Iscriviti",
        "editorial": "La redazione", "legal": "Informazioni", "follow": "Seguici",
        "no_articles": "Ancora nessun articolo in questa sezione.", "first_soon": "Le prime notizie arrivano a breve.",
        "rights": "Tutti i diritti riservati", "lang_switch": "العربية", "lang_switch_code": "ar",
        "recommended": "Approfondimenti", "guide_warning": "Le norme cambiano spesso: prima di presentare una domanda verifica sempre sulle fonti ufficiali indicate in fondo alla guida.",
        "results": "risultati", "no_results": "Nessun articolo trovato.", "published": "Pubblicato il",
        "skip": "Vai al contenuto",
    },
    "ar": {
        "home": "الرئيسية", "latest": "آخر الأخبار", "ticker": "آخر الأخبار", "prev": "السابق", "next": "التالي", "all_news": "كل الأخبار", "search": "بحث",
        "search_ph": "ابحث في المقالات…", "menu": "القائمة", "sections": "الأقسام",
        "read_time": "دقائق للقراءة", "by": "مغاربة إيطاليا", "photo": "صورة",
        "source": "المصدر", "sources": "المصادر والمراجع", "share": "شارك", "copy": "نسخ الرابط",
        "copied": "تم نسخ الرابط", "related": "اقرأ أيضا", "updated": "آخر تحديث",
        "guides_cta": "أدلة التحرير", "all_guides": "كل الأدلة",
        "newsletter": "النشرة البريدية", "newsletter_txt": "أهم أخبار الأسبوع كل يوم جمعة في بريدك.",
        "newsletter_soon": "قريبا", "email_ph": "بريدك الإلكتروني", "subscribe": "اشترك",
        "editorial": "هيئة التحرير", "legal": "معلومات", "follow": "تابعونا",
        "no_articles": "لا توجد مقالات بعد.", "first_soon": "النسخة العربية قيد الإعداد. ستُنشر هنا المقالات المترجمة.",
        "rights": "جميع الحقوق محفوظة", "lang_switch": "Italiano", "lang_switch_code": "it",
        "recommended": "ملفات", "guide_warning": "", "results": "نتائج",
        "no_results": "لا توجد نتائج.", "published": "نُشر في", "skip": "انتقل إلى المحتوى",
    },
}

SOCIAL_LABELS = {"instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook",
                 "telegram": "Telegram", "whatsapp": "WhatsApp", "youtube": "YouTube", "x": "X"}


# ------------------------------------------------------------------ utilità

def _write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def catslug(cat: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", unicodedata.normalize("NFKD", cat.lower()).encode("ascii", "ignore").decode()).strip("-")


def _dt(iso: str) -> datetime:
    d = datetime.fromisoformat(iso)
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(ROME)


def data_it(iso: str) -> str:
    d = _dt(iso)
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def data_ora_it(iso: str) -> str:
    d = _dt(iso)
    return f"{d.day} {MESI[d.month - 1]} {d.year}, ore {d:%H:%M}"


def data_ar(iso: str) -> str:
    d = _dt(iso)
    return f"{d.day} {MESI_AR[d.month - 1]} {d.year}"


def pub_time(a: dict) -> str:
    """Momento in cui l'articolo è uscito sul nostro sito (o, per gli articoli vecchi, quello della fonte)."""
    return a.get("created") or a["published"]


def _versione(rel):
    """Impronta del file: cambia quando cambia la foto, così i browser non mostrano quella vecchia."""
    import hashlib
    try:
        with open(os.path.join(config.ROOT, rel), "rb") as f:
            return "?v=" + hashlib.md5(f.read()).hexdigest()[:8]
    except OSError:
        return ""


def cover_url(article: dict):
    """Percorso della copertina salvata in static/covers (con la versione), o None."""
    c = article.get("cover")
    return c + _versione(c) if c else None


def thumb_url(article: dict):
    c = article.get("cover")
    return f"static/covers/640/{os.path.basename(c)}{_versione(c)}" if c else None


def reading_time(a: dict) -> int:
    words = sum(len(p.split()) for p in a.get("paragrafi", []))
    return max(1, round(words / 200))


def inline_md(text: str) -> str:
    """Testo -> HTML sicuro, con **grassetto** e [link](url)."""
    t = html.escape(text, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+|mailto:[^\s)]+|/[^\s)]*|[\w./#-]+)\)",
               lambda m: f'<a href="{html.escape(m.group(2))}"'
                         + (' rel="noopener" target="_blank"' if m.group(2).startswith("http") else "")
                         + f">{m.group(1)}</a>", t)
    return t


def markdown(text: str) -> str:
    """Markdown essenziale: ## e ### titoli, elenchi con "- " o "1. ", > riquadro, paragrafi."""
    out, para, lst, lst_tag = [], [], [], None

    def flush():
        nonlocal para, lst, lst_tag
        if para:
            out.append(f"<p>{inline_md(' '.join(para))}</p>")
            para = []
        if lst:
            out.append(f"<{lst_tag}>" + "".join(f"<li>{inline_md(i)}</li>" for i in lst) + f"</{lst_tag}>")
            lst, lst_tag = [], None

    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
        elif line.startswith("### "):
            flush(); out.append(f"<h3>{inline_md(line[4:])}</h3>")
        elif line.startswith("## "):
            flush(); out.append(f"<h2>{inline_md(line[3:])}</h2>")
        elif line.startswith("> "):
            flush(); out.append(f'<div class="note">{inline_md(line[2:])}</div>')
        elif re.match(r"^(-|\d+\.) ", line):
            tag = "ol" if line[0].isdigit() else "ul"
            if para or (lst and lst_tag != tag):
                flush()
            lst_tag = tag
            lst.append(re.sub(r"^(-|\d+\.) ", "", line))
        else:
            if lst:
                flush()
            para.append(line)
    flush()
    return "\n".join(out)


def article_body(paragrafi: list) -> str:
    """Paragrafi dell'articolo; quelli che iniziano con "## " sono intertitoli."""
    parts = []
    for p in paragrafi:
        p = p.strip()
        if p.startswith("## "):
            parts.append(f"<h2>{html.escape(p[3:])}</h2>")
        elif p:
            parts.append(f"<p>{html.escape(p)}</p>")
    return "\n".join(parts)


def load_docs(folder: str) -> list:
    """Legge i file .md con intestazione:
    ---
    titolo: ...
    sommario: ...
    aggiornato: 2026-12-28
    ordine: 1
    fonti:
    - Nome della fonte | https://...
    ---
    testo in markdown
    """
    path = os.path.join(CONTENT_DIR, folder)
    docs = []
    if not os.path.isdir(path):
        return docs
    for name in sorted(os.listdir(path)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(path, name), encoding="utf-8") as f:
            raw = f.read()
        meta, body = {"fonti": []}, raw
        m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
        if m:
            body = m.group(2)
            key = None
            for line in m.group(1).splitlines():
                if line.startswith("- ") and key == "fonti":
                    nome, _, url = line[2:].partition("|")
                    meta["fonti"].append({"nome": nome.strip(), "url": url.strip()})
                elif ":" in line:
                    key, _, val = line.partition(":")
                    key = key.strip()
                    if val.strip():
                        meta[key] = val.strip()
        meta["slug"] = name[:-3]
        meta["html"] = Markup(markdown(body))
        meta["ordine"] = int(meta.get("ordine", 99))
        docs.append(meta)
    return sorted(docs, key=lambda d: (d["ordine"], d.get("titolo", "")))


def _thumbs(articles, out):
    """Miniature 640px delle copertine per le schede (pagine più leggere)."""
    from PIL import Image
    tdir = os.path.join(out, "static", "covers", "640")
    os.makedirs(tdir, exist_ok=True)
    for a in articles:
        c = a.get("cover")
        if not c:
            continue
        src, dst = os.path.join(config.ROOT, c), os.path.join(tdir, os.path.basename(c))
        if os.path.exists(dst) or not os.path.exists(src):
            continue
        try:
            img = Image.open(src).convert("RGB")
            img.thumbnail((640, 360))
            img.save(dst, "JPEG", quality=78, optimize=True, progressive=True)
        except Exception as e:
            print(f"[sito] miniatura non creata per {c}: {e}")


# ------------------------------------------------------------------ costruzione

def build_site(articles: list):
    # ordine cronologico = quando la notizia è uscita sul nostro sito (non l'orario della fonte)
    articles = sorted(articles, key=pub_time, reverse=True)
    env = Environment(loader=FileSystemLoader(config.TEMPLATES_DIR), autoescape=select_autoescape())
    env.filters.update(data_it=data_it, data_ora_it=data_ora_it, data_ar=data_ar, catslug=catslug,
                       cover=cover_url, thumb=thumb_url, reading_time=reading_time, pub_time=pub_time)
    env.globals["cat_colors"] = config.CATEGORIES
    env.globals["social_urls"] = config.SOCIAL
    env.globals["menu_desc"] = config.MENU_DESC
    env.globals["article_body"] = lambda p: Markup(article_body(p))

    out = config.OUTPUT_DIR
    os.makedirs(out, exist_ok=True)
    if os.path.isdir(config.STATIC_DIR):
        shutil.copytree(config.STATIC_DIR, os.path.join(out, "static"), dirs_exist_ok=True)
    if os.path.isdir(config.SOCIAL_DIR):
        shutil.copytree(config.SOCIAL_DIR, os.path.join(out, "social"), dirs_exist_ok=True)
    _thumbs(articles, out)

    pages = load_docs("pagine")
    # Crediti delle foto: non sotto le foto, ma tutti in una pagina (le licenze Creative Commons lo richiedono)
    rows = [(a, c) for a in articles for c in sorted({f["credit"] for f in a.get("foto", []) if f.get("credit")})
            if c and "Pixabay" not in c and "Pexels" not in c and c != config.SITE_NAME]
    if rows:
        body = "Alcune foto usate negli articoli hanno una licenza Creative Commons che chiede di citarne l'autore.\n\n"
        body += "\n".join(f"- [{a['titolo']}](../articoli/{a['slug']}.html): {c}" for a, c in rows)
        pages.append({"slug": "crediti-foto", "titolo": "Crediti fotografici", "sommario": "", "fonti": [],
                      "ordine": 99, "html": Markup(markdown(body))})
    guides = load_docs("guide")
    social = {k: (SOCIAL_LABELS[k], v) for k, v in config.SOCIAL.items() if v}
    now = datetime.now(ROME)
    cats = list(config.CATEGORIES)
    common = {
        "site_name": config.SITE_NAME, "tagline": config.SITE_TAGLINE, "site_url": config.SITE_URL,
        "categories": cats, "category_info": config.CATEGORY_INFO,
        "guides_name": config.GUIDES_NAME, "guides_info": config.GUIDES_INFO,
        "pages": {p["slug"]: p for p in pages}, "guides": guides, "social": social,
        "newsletter_url": config.NEWSLETTER_URL, "contact_email": config.CONTACT_EMAIL, "form_email": config.FORM_EMAIL, "year": now.year,
        "ticker": articles[:10],
        "build_date": f"{now.day} {MESI[now.month - 1]} {now.year}",
    }
    ar_articles = [a for a in articles if a.get("traduzioni", {}).get("ar")]

    def render(tpl, path, lang="it", **ctx):
        depth = path.count("/")
        root = "/".join([".."] * depth) or "."
        t = STRINGS[lang]
        _write(os.path.join(out, *path.split("/")), env.get_template(tpl).render(
            **common, **ctx, root=root, lang=lang, dir="rtl" if lang == "ar" else "ltr", t=t,
            page_path=path, canonical=f"{config.SITE_URL}/{'' if path == 'index.html' else path}"))

    # --- Home, dall'alto in basso:
    #  1. apertura a rotazione con le 4 notizie più recenti (+ 3 secondarie quando ce ne sono di più)
    #  2. "Ultime notizie": elenco rapido delle più recenti, per chi scorre veloce
    #  3. un blocco per ogni sezione con notizie (le più recenti di quella sezione, fino a 4),
    #     alternando due impaginazioni; si preferiscono articoli non già mostrati sopra
    slides = articles[:4]
    lead = slides[0] if slides else None
    secondary = articles[4:7]
    latest = articles[:8]  # le 8 più recenti in assoluto, in ordine di uscita
    above = {a["slug"] for a in slides + secondary}
    sections = []
    for cat in cats:
        pool = [a for a in articles if a["categoria"] == cat]
        items = ([a for a in pool if a["slug"] not in above] + [a for a in pool if a["slug"] in above])[:4]
        if items:
            sections.append((cat, items))
    render("index.html", "index.html", lead=lead, slides=slides, secondary=secondary, latest=latest, sections=sections,
           title=None, description=config.SITE_TAGLINE)

    # --- Sezioni
    for cat in cats:
        items = [a for a in articles if a["categoria"] == cat]
        render("category.html", f"categoria/{catslug(cat)}.html", articles=items[:60], category=cat,
               title=cat, description=config.CATEGORY_INFO[cat][0])

    # --- Articoli
    for a in articles:
        same = [r for r in articles if r["categoria"] == a["categoria"] and r["slug"] != a["slug"]]
        other = [r for r in articles if r["categoria"] != a["categoria"] and r["slug"] != a["slug"]]
        render("article.html", f"articoli/{a['slug']}.html", a=a, related=(same + other)[:3],
               title=a["titolo"], description=a["sommario"], has_ar=a in ar_articles)

    # --- Guide pratiche
    render("guides.html", "guide/index.html", title=config.GUIDES_NAME, description=config.GUIDES_INFO[0])
    for g in guides:
        render("doc.html", f"guide/{g['slug']}.html", doc=g, is_guide=True,
               title=g.get("titolo", g["slug"]), description=g.get("sommario", ""))

    # --- Pagine editoriali
    for p in pages:
        render("doc.html", f"pagine/{p['slug']}.html", doc=p, is_guide=False, noindex=p["slug"] == "grazie",
               title=p.get("titolo", p["slug"]), description=p.get("sommario", ""))

    # --- Ricerca interna
    index = [{"t": a["titolo"], "s": a["sommario"], "c": a["categoria"], "d": data_it(pub_time(a)),
              "u": f"articoli/{a['slug']}.html", "i": thumb_url(a) or "",
              "k": " ".join(a.get("tag", []))} for a in articles]
    index += [{"t": g.get("titolo", ""), "s": g.get("sommario", ""), "c": config.GUIDES_NAME,
               "d": g.get("aggiornato", ""), "u": f"guide/{g['slug']}.html", "i": "", "k": ""} for g in guides]
    _write(os.path.join(out, "search.json"), json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    render("search.html", "cerca.html", title="Cerca", description="Cerca tra gli articoli di " + config.SITE_NAME)

    # --- Versione araba: struttura pronta, mostra solo i contenuti tradotti
    render("index_ar.html", "ar/index.html", lang="ar", items=ar_articles, title="مغاربة إيطاليا",
           description="مغاربة إيطاليا: الأخبار التي تهم المغاربة في إيطاليا")
    for a in ar_articles:
        tr = a["traduzioni"]["ar"]
        render("article_ar.html", f"ar/articoli/{a['slug']}.html", lang="ar", a=a, tr=tr,
               title=tr["titolo"], description=tr.get("sommario", ""))

    # --- Feed RSS, sitemap, robots
    rss_items = "".join(
        f"<item><title>{escape(a['titolo'])}</title>"
        f"<link>{config.SITE_URL}/articoli/{a['slug']}.html</link>"
        f"<guid>{config.SITE_URL}/articoli/{a['slug']}.html</guid>"
        f"<category>{escape(a['categoria'])}</category>"
        f"<pubDate>{format_datetime(_dt(pub_time(a)))}</pubDate>"
        f"<description>{escape(a['sommario'])}</description></item>"
        for a in articles[:30])
    _write(os.path.join(out, "feed.xml"),
           f'<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel>'
           f"<title>{escape(config.SITE_NAME)}</title><link>{config.SITE_URL}/</link>"
           f"<description>{escape(config.SITE_TAGLINE)}</description><language>it</language>"
           f"{rss_items}</channel></rss>")
    urls = ["", "guide/index.html", "cerca.html"] + [f"categoria/{catslug(c)}.html" for c in cats]
    urls += [f"guide/{g['slug']}.html" for g in guides] + [f"pagine/{p['slug']}.html" for p in pages if p["slug"] != "grazie"]
    urls += [f"articoli/{a['slug']}.html" for a in articles]
    urls += ["ar/index.html"] + [f"ar/articoli/{a['slug']}.html" for a in ar_articles]
    _write(os.path.join(out, "sitemap.xml"),
           '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
           + "".join(f"<url><loc>{config.SITE_URL}/{u}</loc></url>" for u in urls) + "</urlset>")
    _write(os.path.join(out, "robots.txt"), f"User-agent: *\nAllow: /\nSitemap: {config.SITE_URL}/sitemap.xml\n")
    _write(os.path.join(out, ".nojekyll"), "")
    host = config.SITE_URL.split("://")[-1].split("/")[0]
    if host and "github.io" not in host and "localhost" not in host:
        _write(os.path.join(out, "CNAME"), host)  # dominio personalizzato su GitHub Pages
    print(f"[sito] generato con {len(articles)} articoli, {len(guides)} guide, {len(pages)} pagine in {out}")
