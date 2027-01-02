"""Pubblica a mano il Reel (Instagram e Facebook) di una notizia (es. quando quello automatico non è riuscito).
richieste/reel.txt: una riga con lo slug della notizia. Solo sezione Reels, con la musica della redazione."""
import json
import os

from . import config
from .publish_social import FB_PAGE_ID, FB_PAGE_TOKEN, _foto_video, post_facebook_reel, post_reel
from .video import build_video


def main():
    righe = [r.strip() for r in open(os.path.join(config.ROOT, "richieste", "reel.txt"), encoding="utf-8")
             if r.strip() and not r.startswith("#")]
    articoli = {a["slug"]: a for a in json.load(open(config.DATA_FILE, encoding="utf-8"))}
    for slug in righe:
        a = articoli.get(slug)
        if not a:
            print(f"[reel] notizia non trovata: {slug}")
            continue
        path = os.path.join(config.SOCIAL_DIR, slug, "video.mp4")
        build_video(a, _foto_video(a), path)
        try:
            post_reel(a, path)              # Instagram (salta se c'è già)
        except Exception as e:
            print(f"[reel] Instagram non riuscito: {e}")
        if FB_PAGE_ID and FB_PAGE_TOKEN:
            post_facebook_reel(a, os.path.join(os.path.dirname(path), "reel.mp4"))  # Facebook (salta se c'è già)


if __name__ == "__main__":
    main()
