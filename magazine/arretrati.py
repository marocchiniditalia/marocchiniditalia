"""Riporta sui social le notizie uscite solo sul sito: UNA alla volta, dalla più vecchia alla più nuova.

Per ogni notizia: carosello su Instagram (senza storia: sono notizie dei giorni scorsi) e carosello TikTok
in privato sul bot, canale Telegram e testo per il canale WhatsApp sul bot. Non usa l'AI: nessun costo di API.
Quando non resta niente da pubblicare non fa nulla. Avviato dal workflow pubblica-arretrati.yml.
"""
import json
import os
import re

from . import config
from .publish_social import (IG_USER_ID, IG_ACCESS_TOKEN, FB_PAGE_ID, FB_PAGE_TOKEN, _ig, _ig_publish, tiktok_alert,
                             post_telegram, whatsapp_alert, post_facebook)
import time

IG_POSTS = os.path.join(config.ROOT, "data", "ig_posts.json")
SALTA = os.path.join(config.ROOT, "data", "arretrati_salta.json")  # slug da non ripubblicare (facoltativo)


def main():
    articoli = json.load(open(config.DATA_FILE, encoding="utf-8"))
    ig = json.load(open(IG_POSTS, encoding="utf-8")) if os.path.exists(IG_POSTS) else {}
    salta = set(json.load(open(SALTA, encoding="utf-8"))) if os.path.exists(SALTA) else set()
    da_fare = [a for a in articoli if a["slug"] not in ig and a["slug"] not in salta
               and os.path.exists(os.path.join(config.SOCIAL_DIR, a["slug"], "carosello-1.jpg"))]
    da_fare.sort(key=lambda a: a.get("created") or a["published"])
    print(f"[arretrati] da pubblicare: {len(da_fare)}")
    if not da_fare:
        return
    a = da_fare[0]
    cartella = os.path.join(config.SOCIAL_DIR, a["slug"])
    slide = sorted((f for f in os.listdir(cartella) if re.match(r"carosello-\d+\.jpg$", f)),
                   key=lambda f: int(f[10:-4]))[:10]
    didascalia = open(os.path.join(cartella, "didascalia.txt"), encoding="utf-8").read()
    print(f"[arretrati] {a['titolo']}")

    if IG_USER_ID and IG_ACCESS_TOKEN:
        base = config.SITE_URL
        v = int(time.time())  # ?v=: evita che il sito (CDN) serva una versione vecchia in memoria
        figli = [_ig(f"{IG_USER_ID}/media", "POST", image_url=f"{base}/social/{a['slug']}/{s}?v={v}",
                     is_carousel_item="true")["id"] for s in slide]
        for f in figli:
            for _ in range(10):
                stato = _ig(f, fields="status_code").get("status_code")
                if stato == "FINISHED":
                    break
                if stato in ("ERROR", "EXPIRED"):
                    raise RuntimeError(f"Instagram: immagine {stato}")
                time.sleep(5)
        post_id = _ig_publish(media_type="CAROUSEL", children=",".join(figli), caption=didascalia)
        print(f"[instagram] carosello pubblicato: {post_id}")
        ig[a["slug"]] = post_id
        with open(IG_POSTS, "w", encoding="utf-8") as f:
            json.dump(ig, f, indent=0)
    else:
        raise SystemExit("[arretrati] credenziali Instagram assenti")

    item = {"url": f"articoli/{a['slug']}.html", "title": a["titolo"], "summary": a.get("sommario", ""),
            "carousel": [f"social/{a['slug']}/carosello-1.jpg"]}
    try:
        post_telegram(item)   # canale Telegram
    except Exception as e:
        print(f"[telegram] non pubblicato: {e}")
    if FB_PAGE_ID and FB_PAGE_TOKEN:
        try:
            post_facebook(a)      # Pagina Facebook: post con tutte le slide
        except Exception as e:
            print(f"[facebook] non pubblicato: {e}")
    try:
        whatsapp_alert(item)  # testo pronto per il canale WhatsApp, in privato sul bot
    except Exception as e:
        print(f"[whatsapp] avviso non inviato: {e}")
    try:
        tiktok_alert(a, reel=True)
    except Exception as e:
        print(f"[tiktok] carosello non inviato: {e}")
    print(f"[arretrati] ne restano {len(da_fare) - 1}")


if __name__ == "__main__":
    main()
