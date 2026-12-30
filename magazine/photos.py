"""Foto gratuite per articoli e grafiche.

1. Pixabay (se c'è PIXABAY_API_KEY): licenza Pixabay, uso libero anche commerciale, attribuzione non obbligatoria.
   Chiave gratuita e immediata: https://pixabay.com/api/docs/
2. Openverse (senza chiave): foto con licenza Creative Commons che permette l'uso commerciale.
   L'autore e la licenza vanno citati: il programma lo fa da solo.

Le immagini vanno scaricate (Pixabay non permette di linkarle in modo permanente): la copertina
dell'articolo viene salvata in static/covers/.
"""
import io
import os
import random
import re

import requests
from PIL import Image, ImageDraw, ImageFilter

PIXABAY_KEY = os.getenv("PIXABAY_API_KEY", "")
PEXELS_KEY = os.getenv("PEXELS_API_KEY", "")
UA = {"User-Agent": "MarocchiniDItaliaBot/1.0 (magazine)"}


def _wiki_ua():
    # Wikimedia chiede ai bot di indicare un riferimento: usiamo l'indirizzo pubblico del sito
    from . import config
    return {"User-Agent": f"MarocchiniDItaliaBot/1.0 (+{config.SITE_URL}) python-requests"}


def _wiki_get(url, params):
    """Richiesta alle API Wikimedia nel rispetto dei loro limiti (attesa e nuovo tentativo se 429)."""
    import time
    params = {**params, "format": "json", "maxlag": 5}
    for wait in (0, 5, 20):
        time.sleep(wait)
        try:
            r = requests.get(url, headers=_wiki_ua(), timeout=30, params=params)
        except requests.ConnectionError:
            continue
        if r.status_code == 429:
            continue
        r.raise_for_status()
        data = r.json()
        if data.get("error", {}).get("code") in ("maxlag", "cirrussearch-too-busy-error"):  # occupato
            continue
        return data
    raise RuntimeError("Wikimedia non disponibile in questo momento")


# Foto di repertorio da scartare: persone in posa, moda, corpi, intimo. In un giornale una foto generica
# con una persona sembrerebbe ritrarre chi è coinvolto nella notizia, e alcune non sono adatte.
UNSUITABLE = re.compile(r"\b(woman|women|girl|girls|man|men|boy|lady|model|models|fashion|beauty|sexy|erotic|"
                        r"body|bikini|swimsuit|swimwear|lingerie|underwear|nude|naked|bath|bathtub|shower|"
                        r"portrait|pose|posing|glamour|seductive|legs|selfie|couple|wedding|bride|"
                        r"donna|ragazza|modella|nudo|intimo|"
                        # animali e soggetti "da cartolina" che non c'entrano con una notizia
                        r"dog|dogs|puppy|cat|cats|kitten|pet|pets|animal|animals|bird|horse|cute|funny|"
                        r"child|children|kid|kids|baby|toy|cartoon|illustration|halloween|christmas|"
                        r"cane|gatto|animale|bambino|bambini)\b", re.I)


def _suitable(*texts):
    return not UNSUITABLE.search(" ".join(t or "" for t in texts))


def _pixabay(query, n):
    r = requests.get("https://pixabay.com/api/", params={
        "key": PIXABAY_KEY, "q": query[:100], "image_type": "photo", "safesearch": "true",
        "orientation": "vertical", "per_page": max(20, n * 5), "order": "popular"}, timeout=30)
    r.raise_for_status()
    hits = [h for h in r.json().get("hits", []) if _suitable(h.get("tags"))]
    return [{"url": h["largeImageURL"], "credit": f"{h.get('user', 'Pixabay')} / Pixabay"} for h in hits[:n]]


def _openverse(query, n):
    r = requests.get("https://api.openverse.org/v1/images/", headers=UA, params={
        "q": query, "license_type": "commercial", "page_size": n * 3, "mature": "false",
        "size": "large"}, timeout=30)
    r.raise_for_status()
    out = []
    for h in r.json().get("results", []):
        if not h.get("url") or not _suitable(h.get("title"), " ".join(t.get("name", "") for t in h.get("tags") or [])):
            continue
        lic = f"CC {h.get('license', '').upper()} {h.get('license_version', '')}".strip()
        if h.get("license") in ("cc0", "pdm"):
            lic = "pubblico dominio"
        out.append({"url": h["url"], "credit": f"{h.get('creator') or 'autore sconosciuto'} ({lic}) via Openverse"})
        if len(out) >= n:
            break
    return out


FREE_LICENSES = ("cc0", "cc by", "cc-by", "public domain", "pd", "attribution")


COMMONS = "https://commons.wikimedia.org/w/api.php"
# nel nome del file: niente bandiere, stemmi, mappe, loghi, schemi
NOT_PHOTOS = re.compile(r"flag|bandiera|drapeau|coat.of.arms|stemma|blason|armoiries|emblem|seal|logo|"
                        r"map|mappa|carte|karte|locator|location|plan|diagram|schema|\.svg|\.png", re.I)


def _wiki_page_images(place):
    """Nomi dei file principali della pagina Wikipedia del luogo (it, fr, en)."""
    names = []
    for lang in ("it", "fr", "en"):
        try:
            # immagine principale + tutte le immagini usate nella pagina del luogo
            r = _wiki_get(f"https://{lang}.wikipedia.org/w/api.php", {
                "action": "query", "titles": place, "prop": "pageimages|images|pageprops", "piprop": "name",
                "imlimit": 60, "redirects": 1})
            page = next(iter(r.get("query", {}).get("pages", {}).values()), {})
            if page.get("pageimage"):
                names.append("File:" + page["pageimage"])
            if "missing" in page or "pageprops" in page and "disambiguation" in page["pageprops"]:
                continue
            for im in page.get("images", []):
                names.append("File:" + im["title"].split(":", 1)[1])  # "Fichier:x.jpg" -> "File:x.jpg"
            if names:  # trovata la pagina del luogo: basta questa lingua (evita omonimi all'estero)
                break
        except Exception as e:
            print(f"[foto] wikipedia '{place}' ({lang}): {e}")
    return names


def _commons_search(text, limit=25):
    try:
        r = _wiki_get(COMMONS, {
            "action": "query", "list": "search", "srsearch": f"{text} filetype:bitmap",
            "srnamespace": 6, "srlimit": limit})
        if "query" not in r:
            print(f"[foto] commons '{text}': risposta inattesa {str(r)[:200]}")
            return []
        return [s["title"] for s in r["query"]["search"]]
    except Exception as e:
        print(f"[foto] commons '{text}': {e}")
        return []


def search_place(place: str, n: int = 4, topic: str = "") -> list:
    """Foto VERE di un luogo da Wikimedia Commons: solo fotografie JPEG grandi, con licenza libera
    che permette l'uso commerciale (niente bandiere, stemmi o mappe). [] se non trova nulla di adatto."""
    if not place:
        return []
    titles = _wiki_page_images(place)
    # Ricerca libera su Commons: SOLO file che hanno nel nome il luogo scritto esattamente
    # (niente omonimi o nomi simili: "Tufino" non deve dare "Tufiño" in Spagna o in Perù)
    exact = re.compile(r"(?<![\w])" + re.escape(place.split(",")[0].strip()) + r"(?![\w])", re.I)
    found = (_commons_search(f"{place} {topic}", 10) if topic else []) + _commons_search(place)
    titles += [t for t in found if exact.search(t.replace("_", " "))]
    titles = [t for t in dict.fromkeys(titles) if not NOT_PHOTOS.search(t)][:45]
    if not titles:
        return []
    try:
        m = _wiki_get(COMMONS, {
            "action": "query", "titles": "|".join(titles), "prop": "imageinfo",
            "iiprop": "url|extmetadata|mime|size", "iiurlwidth": 1600})
    except Exception as e:
        print(f"[foto] commons info: {e}")
        return []
    by_title = {p.get("title"): p for p in m.get("query", {}).get("pages", {}).values()}
    out = []
    for t in titles:  # nell'ordine: prima l'immagine della pagina Wikipedia, poi i risultati
        info = (by_title.get(t) or {}).get("imageinfo")
        if not info:
            continue
        ii, meta = info[0], info[0].get("extmetadata", {})
        if ii.get("mime") != "image/jpeg" or ii.get("width", 0) < 1200 or ii.get("height", 0) < 700:
            continue
        lic = meta.get("LicenseShortName", {}).get("value", "")
        low = lic.lower()
        if not low.startswith(FREE_LICENSES) or "nc" in low or "nd" in low:
            continue
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()
        if not artist or "[[" in artist or len(artist) > 60:  # nome mancante o scritto in modo illeggibile
            artist = "Autore su Wikimedia Commons"
        out.append({"url": (ii.get("thumburl") or ii["url"]).split("?")[0],
                    "credit": f"{artist[:60]} ({lic}) via Wikimedia Commons"})
        if len(out) >= n:
            break
    return out


def _pexels(query, n):
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": PEXELS_KEY}, timeout=30,
                     params={"query": query[:100], "per_page": max(15, n * 4), "orientation": "portrait"})
    r.raise_for_status()
    hits = [h for h in r.json().get("photos", []) if _suitable(h.get("alt"))]
    return [{"url": h["src"]["large2x"], "credit": f"{h.get('photographer', 'Pexels')} / Pexels"} for h in hits[:n]]


def _thumb_b64(url):
    """Miniatura JPEG in base64 per farla guardare a Claude."""
    import base64
    headers = _wiki_ua() if "wikimedia.org" in url else UA
    r = requests.get(url, headers=headers, timeout=40)
    r.raise_for_status()
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    img.thumbnail((640, 640))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode()


# Foto di riserva per sezione: sempre vere, generiche e sicure (usate solo se tutto il resto è scartato)
CATEGORY_FALLBACK = {
    "Marocco": ["Morocco city", "Rabat Morocco", "Moroccan medina"],
    "Italia": ["Italy city street", "Italian town square", "Rome city"],
    "Comunità": ["Moroccan tea", "Italian street people walking", "mosque Italy"],
    "Diritti e documenti": ["documents desk", "passport stamp", "office paperwork"],
    "Economia e lavoro": ["Moroccan market", "office work", "coins money"],
    "Sport": ["football stadium", "soccer ball field", "Morocco football"],
    "Cultura": ["Moroccan architecture", "museum interior", "Moroccan pattern"],
    "Musica": ["concert stage lights", "microphone stage", "music studio"],
    "Personaggi": ["stage lights", "football stadium night", "red carpet lights"],
}


def _candidates(queries, places):
    out = []
    for pl in places:
        out += search_place(pl, 6)
    for q in queries:
        try:
            if PIXABAY_KEY:
                out += _pixabay(q, 6)
            if PEXELS_KEY:
                out += _pexels(q, 5)
            out += _openverse(q, 4)
        except Exception as e:
            print(f"[foto] ricerca '{q}': {e}")
    return out


def _vet(article, cands, seen, n):
    from .rewrite import vet_photos
    thumbs = []
    for c in cands:
        if c["url"] in seen or len(thumbs) >= 14:
            continue
        seen.add(c["url"])
        try:
            thumbs.append((c, _thumb_b64(c["url"])))
        except Exception as e:
            print(f"[foto] anteprima non scaricata: {e}")
    if not thumbs:
        return []
    try:
        order = vet_photos(article, [b for _, b in thumbs])
    except Exception as e:
        print(f"[foto] controllo non riuscito: {e}")
        return []
    chosen = [thumbs[i][0] for i in dict.fromkeys(order) if 0 <= i < len(thumbs)][:n]
    print(f"[foto] {len(chosen)} approvate su {len(thumbs)} candidate")
    return chosen


def pick_photos(article: dict, n: int = 4) -> list:
    """Foto VERE e pertinenti, sempre. Si cerca a cerchi sempre più larghi e ogni foto viene
    CONTROLLATA DA CLAUDE (luogo giusto, tema giusto, niente persone a caso, animali, scritte, filigrane):
      1. il luogo esatto (Wikipedia) + la ricerca sul tema
      2. la città/zona più grande + ricerche alternative
      3. foto di riserva della sezione (generiche ma sicure)
    Ci si ferma appena ci sono almeno 2 foto approvate (o 1 all'ultimo giro)."""
    luogo, zona = article.get("luogo", ""), article.get("zona", "")
    q = article.get("foto_query", "")
    alt = article.get("foto_alternative") or []
    rounds = [
        ([x for x in (q, luogo) if x], [luogo] if luogo else []),
        ([x for x in [zona] + alt if x], [zona] if zona and zona != luogo else []),
        (CATEGORY_FALLBACK.get(article.get("categoria"), ["Morocco city", "Italy city street"]), []),
    ]
    seen, chosen = set(), []
    for k, (queries, places) in enumerate(rounds):
        chosen += _vet(article, _candidates(list(dict.fromkeys(queries)), places), seen, n - len(chosen))
        if len(chosen) >= 2 or (chosen and k == len(rounds) - 1):
            break
    return chosen[:n]


def search_photos(query: str, n: int = 4) -> list:
    """Restituisce fino a n foto: [{"url": ..., "credit": ...}]."""
    if not query:
        return []
    try:
        if PIXABAY_KEY:
            res = _pixabay(query, n)
            if not res and " " in query:  # riprova con una ricerca più generica
                res = _pixabay(query.split()[-1], n)
            if res:
                return res
        return _openverse(query, n)
    except Exception as e:
        print(f"[foto] ricerca fallita per '{query}': {e}")
        return []


def _demo_photo():
    """Foto finta per la demo: luci notturne sfocate (blu/rosso), come una scena di cronaca generica."""
    rnd = random.Random(7)
    img = Image.new("RGB", (1080, 1600), (8, 10, 22))
    d = ImageDraw.Draw(img)
    for _ in range(70):
        x, y, r = rnd.randint(0, 1080), rnd.randint(200, 1500), rnd.randint(25, 110)
        c = rnd.choice([(40, 80, 220), (210, 40, 50), (240, 200, 120), (60, 120, 255)])
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    img = img.filter(ImageFilter.GaussianBlur(38))
    d = ImageDraw.Draw(img)
    for i in range(6):  # nastro bianco/rosso stilizzato
        y = 900 + i * 14
        d.line([(0, y + 120), (1080, y - 60)], fill=(230, 230, 230) if i % 2 else (200, 30, 40), width=14)
    return img.filter(ImageFilter.GaussianBlur(2))


def load_images(photos: list) -> list:
    out = []
    for p in photos:
        if p.get("path") == "demo":
            out.append({"image": _demo_photo(), "credit": p["credit"]})
            continue
        if p.get("file"):  # foto della redazione salvata nel sito (static/foto-redazione)
            try:
                out.append({"image": Image.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), p["file"])).convert("RGB"), "credit": p["credit"]})
            except Exception as e:
                print(f"[foto] file non leggibile {p['file']}: {e}")
            continue
        try:
            headers = dict(UA)
            if "github.com/user-attachments" in p["url"] and os.getenv("GITHUB_TOKEN"):
                headers["Authorization"] = f"Bearer {os.getenv('GITHUB_TOKEN')}"  # foto allegata alla conferma
            if "wikimedia.org" in p["url"]:
                headers = _wiki_ua()
            r = requests.get(p["url"], headers=headers, timeout=60)
            r.raise_for_status()
            img = Image.open(io.BytesIO(r.content))
            img.load()
            out.append({"image": img.convert("RGB"), "credit": p["credit"]})
        except Exception as e:
            print(f"[foto] download fallito: {e}")
    return out
