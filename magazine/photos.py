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
UA = {"User-Agent": "MarocchiniDItaliaBot/1.0 (magazine)"}


def _pixabay(query, n):
    r = requests.get("https://pixabay.com/api/", params={
        "key": PIXABAY_KEY, "q": query[:100], "image_type": "photo", "safesearch": "true",
        "orientation": "vertical", "per_page": max(3, n), "order": "popular"}, timeout=30)
    r.raise_for_status()
    return [{"url": h["largeImageURL"], "credit": f"{h.get('user', 'Pixabay')} / Pixabay"}
            for h in r.json().get("hits", [])[:n]]


def _openverse(query, n):
    r = requests.get("https://api.openverse.org/v1/images/", headers=UA, params={
        "q": query, "license_type": "commercial", "page_size": n * 3, "mature": "false",
        "size": "large"}, timeout=30)
    r.raise_for_status()
    out = []
    for h in r.json().get("results", []):
        if not h.get("url"):
            continue
        lic = f"CC {h.get('license', '').upper()} {h.get('license_version', '')}".strip()
        if h.get("license") in ("cc0", "pdm"):
            lic = "pubblico dominio"
        out.append({"url": h["url"], "credit": f"{h.get('creator') or 'autore sconosciuto'} ({lic}) via Openverse"})
        if len(out) >= n:
            break
    return out


FREE_LICENSES = ("cc0", "cc by", "cc-by", "public domain", "pd", "attribution")


def search_place(place: str) -> list:
    """Foto VERA di un luogo: l'immagine principale della sua pagina Wikipedia (da Wikimedia Commons).
    Usa solo licenze libere che permettono l'uso commerciale; restituisce [] se non trova nulla di adatto."""
    if not place:
        return []
    for lang in ("it", "fr", "en"):
        try:
            r = requests.get(f"https://{lang}.wikipedia.org/w/api.php", headers=UA, timeout=20, params={
                "action": "query", "titles": place, "prop": "pageimages", "piprop": "name",
                "redirects": 1, "format": "json"}).json()
            page = next(iter(r["query"]["pages"].values()))
            name = page.get("pageimage")
            if not name:
                continue
            m = requests.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=20, params={
                "action": "query", "titles": "File:" + name, "prop": "imageinfo",
                "iiprop": "url|extmetadata", "iiurlwidth": 1600, "format": "json"}).json()
            info = next(iter(m["query"]["pages"].values())).get("imageinfo")
            if not info:
                continue  # immagine non su Commons (potrebbe non essere libera)
            meta = info[0]["extmetadata"]
            lic = meta.get("LicenseShortName", {}).get("value", "")
            if not lic.lower().startswith(FREE_LICENSES) or "nc" in lic.lower() or "nd" in lic.lower():
                continue
            artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip() or "Wikimedia Commons"
            url = (info[0].get("thumburl") or info[0]["url"]).split("?")[0]
            return [{"url": url, "credit": f"{artist[:60]} ({lic}) via Wikimedia Commons"}]
        except Exception as e:
            print(f"[foto] luogo '{place}' ({lang}): {e}")
    return []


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
        try:
            headers = dict(UA)
            if "github.com/user-attachments" in p["url"] and os.getenv("GITHUB_TOKEN"):
                headers["Authorization"] = f"Bearer {os.getenv('GITHUB_TOKEN')}"  # foto allegata alla conferma
            r = requests.get(p["url"], headers=headers, timeout=60)
            r.raise_for_status()
            img = Image.open(io.BytesIO(r.content))
            img.load()
            out.append({"image": img.convert("RGB"), "credit": p["credit"]})
        except Exception as e:
            print(f"[foto] download fallito: {e}")
    return out
