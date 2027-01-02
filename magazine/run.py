"""Pipeline del magazine.

Uso:
    python -m magazine.run --collect   # raccoglie le notizie nuove (gratis, senza AI)
    python -m magazine.run             # sceglie le più importanti, scrive gli articoli, genera sito ed estratti
    python -m magazine.run --demo      # senza AI: articolo di esempio, per provare grafica e sito
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from . import config
from .site import build_site
from .social import build_social

DATA_DIR = os.path.dirname(config.DATA_FILE)
CANDIDATES_FILE = os.path.join(DATA_DIR, "candidates.json")
USED_FILE = os.path.join(DATA_DIR, "used.json")


def _load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def _save(path, data, indent=1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=indent)


def unique_slug(base, taken):
    slug, n = base, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def collect(archive):
    """Aggiunge ai candidati le notizie nuove dei feed. Tiene solo quelle delle ultime ore."""
    from .feeds import fetch_new
    candidates = _load(CANDIDATES_FILE, [])
    used = _load(USED_FILE, [])  # link già scelti o scartati
    known = {a["source_url"] for a in archive} | set(used) | {c["source_url"] for c in candidates}
    candidates += fetch_new(known)
    limit = (datetime.now(timezone.utc) - timedelta(hours=config.CANDIDATE_MAX_AGE_HOURS)).isoformat()
    candidates = [c for c in candidates if c["published"] >= limit]
    candidates.sort(key=lambda c: c["published"], reverse=True)
    _save(CANDIDATES_FILE, candidates)
    print(f"[raccolta] {len(candidates)} notizie candidate in attesa")
    return candidates


def _make_article(result, item, taken):
    from .photos import pick_photos
    from .rewrite import slugify
    return {**result,
            # foto da più fonti (Wikipedia del luogo, Pixabay, Pexels), ognuna controllata da Claude
            "foto": pick_photos(result, 4),
            "slug": unique_slug(slugify(result["titolo"]), taken),
            "source_name": item["source_name"],
            "source_url": item.get("original_url") or item["source_url"],
            "source_title": item["source_title"],
            "published": item["published"],
            "created": datetime.now(timezone.utc).isoformat()}


def from_link(url, archive, nota=""):
    """Articolo da un link indicato dalla redazione: Claude verifica i fatti sul web e scrive il pezzo."""
    import html
    import re
    import requests
    from urllib.parse import urlparse
    from .rewrite import rewrite
    try:
        resp = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                                                                     "(KHTML, like Gecko) Chrome/130 Safari/537.36"})
        print(f"[link] risposta del sito: {resp.status_code}")
        page = resp.text if resp.ok else ""
    except Exception as e:
        print(f"[link] sito non raggiungibile: {e}")
        page = ""
    def meta(prop):
        m = re.search(rf'<meta[^>]+(?:property|name)=["\']{prop}["\'][^>]+content=(["\'])(.*?)\1', page, re.S)
        return m.group(2) if m else ""
    title = html.unescape(meta("og:title") or (re.search(r"<title>(.*?)</title>", page, re.S) or [None, ""])[1]).strip()
    if not title:  # sito che blocca i robot: il titolo si ricava dall'indirizzo, i fatti li cerca Claude sul web
        last = [p for p in urlparse(url).path.split("/") if p][-1].rsplit(".", 1)[0]
        title = last.replace("-", " ").capitalize()
    site = html.unescape(meta("og:site_name")) or urlparse(url).netloc.removeprefix("www.")
    # Testo dell'articolo originale (paragrafi della pagina): è la fonte scelta dalla redazione.
    paras = [html.unescape(re.sub(r"<[^>]+>", "", p)).strip() for p in re.findall(r"<p[^>]*>(.*?)</p>", page, re.S)]
    junk = re.compile(r"cookie|whatsapp|iscriversi|newsletter|abbonati|pubblicit|immagine illustrativa|generata con ia", re.I)
    body = "\n".join(p for p in paras if len(p) > 60 and not junk.search(p))[:6000]
    # la pagina può contenere anche titoli di ALTRE notizie (box "leggi anche"): lo diciamo esplicitamente
    body = ("[Testo estratto dalla pagina: usa SOLO i paragrafi che riguardano la notizia del titolo; "
            "ignora le frasi su altre notizie]\n" + body)
    summary = html.unescape(meta("og:description") or meta("description"))
    print(f"[link] testo trovato: {len(body)} caratteri")
    item = {"kind": "article" if len(body) > 400 else "headline",  # senza testo: Claude cerca i fatti sul web
            "source_url": url, "source_title": title, "source_name": site,
            "source_lang": "it", "text": (summary + "\n\n" + body).strip(),
            "published": datetime.now(timezone.utc).isoformat()}
    if nota:  # fatto noto alla redazione e non scritto nella fonte (es. la vittima è marocchina): va nel pezzo e nel titolo
        print(f"[link] nota della redazione: {nota}")
        item["text"] = ("[INFORMAZIONE DELLA REDAZIONE, verificata direttamente dalla redazione e da considerare un fatto "
                        "accertato anche se la fonte non la riporta. Inseriscila nel titolo e nel testo come un fatto; "
                        f"non scrivere che la redazione l'ha verificata o controllata: {nota}]\n\n" + item["text"])
    print(f"[link] {site}: {title}")
    drafts = _load(config.DRAFTS_FILE, [])
    result = rewrite(item, [a["titolo"] for a in drafts + archive[:40]])
    if not result:
        sys.exit("[link] notizia non verificata o non pertinente: nessun articolo")
    article = _make_article(result, item, {a["slug"] for a in archive + drafts})
    print(f"[ai] ✓ {article['titolo']}")
    return article


def write_articles(archive, n=None, distinct=False, only_urls=None):
    """n articoli (default ARTICLES_PER_RUN); distinct=True: ognuno di una sezione diversa."""
    n = n or config.ARTICLES_PER_RUN
    from .photos import search_photos, search_place
    from .rewrite import rewrite, select_important, slugify
    candidates = collect(archive)
    if only_urls is not None:  # pubblicazione urgente: solo le notizie segnalate
        candidates = [c for c in candidates if c["source_url"] in only_urls]
    if not candidates:
        return []
    used = _load(USED_FILE, [])
    drafts = _load(config.DRAFTS_FILE, [])
    recent_titles = [a["titolo"] for a in drafts + archive[:40]]
    taken = {a["slug"] for a in archive + drafts}

    ranked = select_important(candidates, recent_titles, 15 if distinct else 5)
    print("[scelta] in ordine di importanza:")
    for c in ranked:
        print(f"   - {c['source_title']}")

    new_articles = []
    seen_cats, attempts = set(), 0
    if distinct:  # niente doppioni con le sezioni già uscite nelle ultime 6 ore
        recent = datetime.now(timezone.utc).timestamp() - 6 * 3600
        seen_cats = {a["categoria"] for a in archive
                     if datetime.fromisoformat(a["published"]).timestamp() > recent}
        print(f"[varie] sezioni già presenti oggi: {', '.join(sorted(seen_cats)) or 'nessuna'}")
    for item in ranked:
        if len(new_articles) >= n or attempts >= (n * 6 if distinct else n * 3):
            break
        attempts += 1
        used.append(item["source_url"])
        try:
            result = rewrite(item, recent_titles)
        except Exception as e:  # errore (es. crediti finiti): la notizia resta disponibile per il prossimo giro
            used.pop()
            print(f"[ai] errore su {item['source_url']}: {e}")
            if "credit balance" in str(e):
                print("[ai] crediti Anthropic finiti: mi fermo")
                break
            continue
        if not result:
            continue
        if distinct and result.get("categoria") in seen_cats:  # sezione già coperta: la notizia resta per dopo
            used.pop()
            print(f"[varie] salto (sezione {result.get('categoria')} già presente): {item['source_title'][:60]}")
            continue
        seen_cats.add(result.get("categoria"))
        article = _make_article(result, item, taken)
        taken.add(article["slug"])
        recent_titles.insert(0, article["titolo"])
        new_articles.append(article)
        print(f"[ai] ✓ {article['titolo']}")

    used_set = set(used)
    _save(CANDIDATES_FILE, [c for c in candidates if c["source_url"] not in used_set])
    _save(USED_FILE, used[-3000:], indent=0)
    return new_articles


DEMO_TITLES = [
    ("Marocco", "[ESEMPIO] Rabat presenta il piano per i treni veloci verso il sud"),
    ("Italia", "[ESEMPIO] Decreto flussi, cosa cambia per le domande del 2027"),
    ("Diritti e documenti", "[ESEMPIO] Cittadinanza: i tempi medi di attesa nelle prefetture"),
    ("Comunità", "[ESEMPIO] A Torino una festa di quartiere per Yennayer"),
    ("Economia e lavoro", "[ESEMPIO] Rimesse verso il Marocco, nuovo record annuale"),
    ("Sport", "[ESEMPIO] Leoni dell'Atlante, le convocazioni per le amichevoli"),
    ("Cultura", "[ESEMPIO] Un festival del cinema marocchino arriva a Milano"),
    ("Marocco", "[ESEMPIO] Marhaba 2027: le date dei traghetti dall'Italia"),
    ("Italia", "[ESEMPIO] Permessi di soggiorno, prenotazioni online in più questure"),
    ("Economia e lavoro", "[ESEMPIO] Dirham ed euro: il cambio a fine anno"),
]


def demo_articles(taken):
    """Articoli FITTIZI, solo per vedere la grafica. Città e fatti inventati."""
    now = datetime.now(timezone.utc)
    extra = []
    for i, (cat, title) in enumerate(DEMO_TITLES, 1):
        extra.append({
            "titolo": title, "sommario": "Articolo fittizio per la prova grafica del sito.",
            "paragrafi": ["Articolo FITTIZIO."], "categoria": cat, "tag": ["esempio"],
            "social_titolo": title, "social_sommario": "Esempio", "carosello_frasi": ["Esempio."] * 3,
            "foto_query": "", "social_didascalia": "Esempio", "hashtag": ["Esempio"],
            "source_name": "Esempio", "source_url": f"https://example.com/{i}", "source_title": "Demo",
            "published": (now - timedelta(hours=3 * i)).isoformat(),
            "slug": unique_slug(f"esempio-{i}", taken), "foto": [],
        })
    now = now.isoformat()
    return extra + [{
        "titolo": "[ESEMPIO] Due ragazze uccise a Città di Prova, fermato un 34enne",
        "sommario": "NOTIZIA FITTIZIA DI TEST. Il fermato è accusato di duplice omicidio; "
                    "la comunità marocchina locale esprime cordoglio alle famiglie.",
        "paragrafi": ["Questo è un articolo FITTIZIO, creato solo per mostrare la grafica del magazine. "
                      "Luoghi, persone e fatti sono inventati.",
                      "Nella versione reale il testo viene scritto da Claude partendo dalle fonti, "
                      "con le regole etiche della redazione: presunzione di innocenza, rispetto per le vittime, "
                      "nessuna generalizzazione sulla comunità."],
        "categoria": "Italia", "cronaca": True, "tag": ["cronaca", "esempio"],
        "social_titolo": "[ESEMPIO] Due ragazze uccise a Città di Prova: fermato un 34enne",
        "social_sommario": "Notizia fittizia di test. L'uomo è accusato di duplice omicidio.",
        "carosello_frasi": [
            "Notizia fittizia: due ragazze di 19 e 21 anni sono state trovate senza vita a Città di Prova.",
            "Un uomo di 34 anni, di origine marocchina, è stato fermato: è accusato di duplice omicidio.",
            "La comunità marocchina della città ha espresso cordoglio e vicinanza alle famiglie delle vittime.",
        ],
        "foto_query": "police tape night",
        "social_didascalia": "ESEMPIO FITTIZIO per la prova grafica. Nella versione reale qui c'è la didascalia "
                             "scritta da Claude sulla notizia.",
        "hashtag": ["MarocchiniDItalia", "Cronaca", "Esempio"],
        "source_name": "Esempio", "source_url": "https://example.com", "source_title": "Demo",
        "published": now, "slug": unique_slug("esempio-cronaca", taken),
        "foto": [{"path": "demo", "credit": "foto d'esempio"}],
    }]


def _prune_social(articles):
    """Tiene le grafiche social solo degli articoli più recenti, per non appesantire il repository."""
    import shutil
    keep = {a["slug"] for a in articles[: config.SOCIAL_KEEP]}
    if os.path.isdir(config.SOCIAL_DIR):
        for name in os.listdir(config.SOCIAL_DIR):
            if name not in keep:
                shutil.rmtree(os.path.join(config.SOCIAL_DIR, name), ignore_errors=True)


def add_arabic(articles):
    """Aggiunge la traduzione araba agli articoli che non ce l'hanno. Se fallisce, l'articolo esce lo stesso."""
    from .rewrite import translate_ar
    done = 0
    for a in articles:
        if a.get("traduzioni", {}).get("ar"):
            continue
        try:
            tr = translate_ar(a)
        except Exception as e:
            print(f"[arabo] errore per {a['slug']}: {e}")
            if "credit balance" in str(e):
                break
            continue
        if tr:
            a.setdefault("traduzioni", {})["ar"] = tr
            done += 1
            print(f"[arabo] tradotto: {a['titolo']}")
    return done


def publish(new_articles, archive, demo=False):
    """Mette online i nuovi articoli: grafiche social, copertina, archivio, sito, coda per i social."""
    if not demo and config.TRADUZIONE_AR:
        add_arabic(new_articles)
    to_post = []
    for a in new_articles:
        media = build_social(a)
        if media.get("cover"):
            a["cover"], a["cover_credit"] = media["cover"], media["cover_credit"]
        to_post.append({"title": a["titolo"], "url": f"articoli/{a['slug']}.html", **media})

    articles = sorted(archive + new_articles, key=lambda a: a.get("created") or a["published"], reverse=True)[: config.MAX_ARCHIVE]
    if not demo:
        _prune_social(articles)
    if not demo:
        _save(config.DATA_FILE, articles)
    build_site(articles)
    _save(config.NEW_STORIES_FILE, [] if demo else to_post)
    return articles, to_post


def hold_drafts(new_drafts, demo=False):
    """Le notizie da confermare (es. cronaca): anteprime in bozze/ e richiesta di conferma su GitHub."""
    drafts = _load(config.DRAFTS_FILE, [])
    for a in new_drafts:
        build_social(a, out_root=config.DRAFTS_DIR, save_cover=False)
        drafts.append(a)
        print(f"[bozza] in attesa di conferma: {a['titolo']}")
    if not demo:
        _save(config.DRAFTS_FILE, drafts)
        # si sommano a quelle ancora senza richiesta di conferma (la richiesta si apre su GitHub)
        pending = _load(config.NEW_DRAFTS_FILE, [])
        _save(config.NEW_DRAFTS_FILE, pending + [a["slug"] for a in new_drafts])


def main():
    archive = _load(config.DATA_FILE, [])

    if "--collect" in sys.argv:
        collect(archive)
        return

    if "--traduci-ar" in sys.argv:  # traduce in arabo gli articoli già pubblicati che non hanno la traduzione
        if add_arabic(archive):
            _save(config.DATA_FILE, archive)
        build_site(archive)
        return

    if "--site" in sys.argv:  # rigenera solo il sito con gli articoli esistenti (niente AI)
        build_site(archive)
        return

    if "--rifai-foto" in sys.argv:  # nuove foto (controllate) per gli articoli già pubblicati; non ripubblica sui social
        from .photos import pick_photos
        for a in archive:
            a["foto"] = pick_photos(a, 4)
            a.pop("cover", None); a.pop("cover_credit", None)
            old = os.path.join(config.STATIC_DIR, "covers", f"{a['slug']}.jpg")
            if os.path.exists(old):
                os.remove(old)
            media = build_social(a)
            if media.get("cover"):
                a["cover"], a["cover_credit"] = media["cover"], media["cover_credit"]
            print(f"[foto] {a['titolo'][:60]}: {len(a['foto'])} foto")
        _save(config.DATA_FILE, archive)
        build_site(archive)
        return

    if "--url" in sys.argv:  # pubblicazione immediata, già approvata dalla redazione (anche se è cronaca)
        url = sys.argv[sys.argv.index("--url") + 1].strip()
        nota = sys.argv[sys.argv.index("--nota") + 1].strip() if "--nota" in sys.argv else ""
        foto = sys.argv[sys.argv.index("--foto") + 1].strip() if "--foto" in sys.argv else ""
        article = from_link(url, archive, nota)
        if foto and os.path.exists(os.path.join(config.ROOT, foto)):  # foto mandata dalla redazione: diventa la copertina
            print(f"[link] foto della redazione: {foto}")
            article["foto"] = [{"file": foto, "credit": "Foto inviata alla redazione"}] + article.get("foto", [])[:3]
        publish([article], archive)
        print("Fatto: articolo dal link pubblicato.")
        return

    demo = "--demo" in sys.argv
    if "--urgente" in sys.argv:  # reazione marocchina all'attacco contro l'Iran: subito
        from .urgente import prendi_coda
        urls = prendi_coda()
        print(f"[urgente] notizie in coda: {len(urls)}")
        new_articles = write_articles(archive, n=1, only_urls=urls) if urls else []
        for a in new_articles:
            a["urgente"] = True   # non conta come pubblicazione a orario (vedi recupero.py)
    elif "--varie" in sys.argv:  # N articoli di sezioni diverse, per riempire il sito
        n = int(sys.argv[sys.argv.index("--varie") + 1])
        new_articles = write_articles(archive, n=n, distinct=True)
    else:
        new_articles = demo_articles({a["slug"] for a in archive}) if demo else write_articles(archive)

    needs_review = lambda a: config.REVIEW_CRONACA and a.get("cronaca")
    to_review = [a for a in new_articles if needs_review(a)]
    to_publish = [a for a in new_articles if not needs_review(a)]
    hold_drafts(to_review, demo)
    _, to_post = publish(to_publish, archive, demo)
    print(f"Fatto: {len(to_publish)} articoli pubblicati, {len(to_review)} bozze da confermare.")


if __name__ == "__main__":
    main()
