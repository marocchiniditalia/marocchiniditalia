"""Foto della redazione inviate al bot Telegram.

La redazione manda una foto in privato a @marocchiniditalia_bot:
- come RISPOSTA al messaggio del bot di una notizia, oppure
- con DIDASCALIA il link dell'articolo (o "ultima" per l'ultimo articolo pubblicato).
La foto diventa la principale dell'articolo: copertina del sito, carosello, storia e video.
Si accettano solo messaggi dalla chat della redazione (secret TELEGRAM_ADMIN_CHAT).
Gira con la raccolta oraria: nessuna chiamata all'AI.
"""
import io
import json
import os
import re

import requests
from PIL import Image, ImageOps

from . import config

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN = os.getenv("TELEGRAM_ADMIN_CHAT", "").strip()
OFFSET_FILE = os.path.join(config.ROOT, "data", "telegram_offset.json")
FOTO_DIR = os.path.join(config.STATIC_DIR, "foto-redazione")
CREDIT = "Foto inviata alla redazione"


def _api(method, **params):
    r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{method}", data=params, timeout=60)
    return r.json()


def _reply(text):
    _api("sendMessage", chat_id=ADMIN, text=text)


def _slug_from(text, articles):
    text = (text or "").strip()
    if not text:
        return None
    if text.lower() in ("ultima", "ultimo"):
        return max(articles, key=lambda a: a.get("created") or a["published"])["slug"]
    m = re.search(r"articoli/([a-z0-9-]+)\.html", text)
    if m:
        return m.group(1)
    slugs = {a["slug"] for a in articles}
    t = text.lower().strip("/ ")
    if t in slugs:
        return t
    # risposta ai messaggi del bot (video TikTok, testo WhatsApp): si riconosce il titolo della notizia
    for a in sorted(articles, key=lambda a: a.get("created") or a["published"], reverse=True):
        for k in ("tiktok_titolo", "titolo", "social_titolo"):
            if a.get(k) and a[k].strip() in text:
                return a["slug"]
    return None


def main():
    if not (TOKEN and ADMIN):
        print("[foto-bot] TELEGRAM_BOT_TOKEN o TELEGRAM_ADMIN_CHAT assenti: salto")
        return []
    offset = json.load(open(OFFSET_FILE)) if os.path.exists(OFFSET_FILE) else 0
    data = _api("getUpdates", offset=offset, timeout=0, allowed_updates=json.dumps(["message"]))
    updates = data.get("result", []) if data.get("ok") else []
    if not data.get("ok"):
        print(f"[foto-bot] getUpdates: {data.get('description')}")
    if not updates:
        print("[foto-bot] nessuna foto nuova")
        return []

    articles = json.load(open(config.DATA_FILE, encoding="utf-8"))
    by_slug = {a["slug"]: a for a in articles}
    changed = []
    for u in updates:
        offset = max(offset, u["update_id"] + 1)
        msg = u.get("message") or {}
        if str(msg.get("chat", {}).get("id")) != ADMIN:
            # chi scrive al bot (es. un collaboratore): si segna il codice per poterlo aggiungere
            c = msg.get("chat", {})
            print(f"::notice::[foto-bot] messaggio da un'altra chat: codice {c.get('id')} ({c.get('first_name', '')} {c.get('username', '')})")
            continue  # solo la redazione
        doc = msg.get("document") or {}
        is_image_file = (doc.get("mime_type") or "").startswith("image/")  # foto mandata "come file" (qualità piena)
        if not (msg.get("photo") or is_image_file):
            if msg.get("text") and not msg["text"].startswith("/"):
                _reply("Per aggiungere una foto a una notizia: rispondi al messaggio della notizia con la foto, "
                       "oppure manda la foto con didascalia il link dell'articolo (o \"ultima\").")
            continue
        rep = msg.get("reply_to_message") or {}
        reply_text = rep.get("text") or rep.get("caption") or ""
        slug = _slug_from(msg.get("caption", ""), articles) or _slug_from(reply_text, articles)
        if not slug or slug not in by_slug:
            _reply("❌ Non ho capito a quale notizia va la foto. Rimandala come risposta al messaggio della notizia, "
                   "oppure con didascalia il link dell'articolo (o \"ultima\").")
            continue
        try:
            file_id = msg["photo"][-1]["file_id"] if msg.get("photo") else doc["file_id"]  # la più grande
            path = _api("getFile", file_id=file_id)["result"]["file_path"]
            raw = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{path}", timeout=60).content
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
        except Exception as e:
            _reply(f"❌ Non sono riuscito a scaricare la foto ({e.__class__.__name__}). Riprova.")
            continue
        os.makedirs(FOTO_DIR, exist_ok=True)
        a = by_slug[slug]
        n = sum(1 for f in a.get("foto", []) if f.get("file")) + 1
        rel = f"static/foto-redazione/{slug[:60]}-{n}.jpg"
        img.thumbnail((2000, 2000))
        img.save(os.path.join(config.ROOT, rel), "JPEG", quality=88)
        a["foto"] = [{"file": rel, "credit": CREDIT}] + a.get("foto", [])
        changed.append(slug)
        print(f"[foto-bot] foto aggiunta a {slug}")

    json.dump(offset, open(OFFSET_FILE, "w"))
    _api("getUpdates", offset=offset, timeout=0, limit=1)  # conferma a Telegram: i messaggi letti spariscono dalla coda
    if not changed:
        return []
    from .social import build_social
    for slug in dict.fromkeys(changed):
        a = by_slug[slug]
        media = build_social(a)
        if media.get("cover"):
            a["cover"], a["cover_credit"] = media["cover"], media["cover_credit"]
        _reply(f"✅ Foto aggiunta: «{a['titolo']}». Tra pochi minuti la vedi sul sito "
               f"{config.SITE_URL}/articoli/{slug}.html. Ti rimando il video TikTok con la nuova foto.")
        try:
            from .publish_social import tiktok_alert
            tiktok_alert(a)
        except Exception as e:
            print(f"[foto-bot] video non rifatto: {e}")
    with open(config.DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(articles, f, ensure_ascii=False, indent=1)
    print("FOTO_NUOVE=1")
    return changed


if __name__ == "__main__":
    main()
