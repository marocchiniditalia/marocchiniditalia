"""Pubblica a mano il Reel di una notizia (es. quando quello automatico non è riuscito).
richieste/reel.txt: una riga con lo slug della notizia. Solo sezione Reels, con la musica della redazione."""
import json
import os

from . import config
from .publish_social import _foto_video, post_reel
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
        post_reel(a, path)


if __name__ == "__main__":
    main()
