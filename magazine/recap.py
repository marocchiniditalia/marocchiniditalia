"""Riepilogo della domenica: le notizie più seguite della settimana in un carosello + storia.

"Più seguite" = più "mi piace" + commenti su Instagram (il sito per ora non ha statistiche di lettura).
Se Instagram non dà numeri, vale l'ordine di importanza/recenza.
Uso: python -m magazine.recap        (prepara le grafiche e le mette in coda per publish_social)
"""
import json
import os
from datetime import datetime, timedelta, timezone

from PIL import Image

from . import config
from .social import make_story, slide_cover, slide_cta

IG_POSTS_FILE = os.path.join(config.ROOT, "data", "ig_posts.json")
TOP = 5


def _load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def _engagement(media_id):
    """Mi piace + commenti di un post Instagram (0 se non disponibile)."""
    if not media_id:
        return 0
    try:
        from .publish_social import IG_ACCESS_TOKEN, _ig
        if not IG_ACCESS_TOKEN:
            return 0
        d = _ig(media_id, fields="like_count,comments_count")
        return int(d.get("like_count", 0)) + 2 * int(d.get("comments_count", 0))
    except Exception as e:
        print(f"[riepilogo] statistiche non lette: {e}")
        return 0


def _cover(a):
    p = os.path.join(config.ROOT, a["cover"]) if a.get("cover") else ""
    return Image.open(p).convert("RGB") if p and os.path.exists(p) else None


def _collage(images):
    """Mosaico 2x2 delle foto principali della settimana (per la prima slide e la storia)."""
    from PIL import ImageOps
    imgs = [i for i in images if i is not None][:4]
    if len(imgs) < 2:
        return imgs[0] if imgs else None
    if len(imgs) == 3:
        imgs = imgs[:2]
    W, H, g = 1200, 1200 if len(imgs) == 4 else 600, 8
    out = Image.new("RGB", (W, H), (14, 14, 16))
    cells = [(0, 0), (1, 0), (0, 1), (1, 1)][:len(imgs)]
    cw, ch = (W - g) // 2, (H - g) // (2 if len(imgs) == 4 else 1)
    for im, (cx, cy) in zip(imgs, cells):
        out.paste(ImageOps.fit(im, (cw, ch), Image.LANCZOS), (cx * (cw + g), cy * (ch + g)))
    return out


def build_recap(now=None):
    now = now or datetime.now(timezone.utc)
    articles = _load(config.DATA_FILE, [])
    since = (now - timedelta(days=7)).isoformat()
    week = [a for a in articles if a.get("created", a["published"]) >= since] or articles[:TOP]
    ig = _load(IG_POSTS_FILE, {})
    order = {a["slug"]: i for i, a in enumerate(week)}  # già dalla più recente
    top = sorted(week, key=lambda a: (-_engagement(ig.get(a["slug"])), order[a["slug"]]))[:TOP]
    if not top:
        print("[riepilogo] nessun articolo questa settimana")
        return None

    slug = f"riepilogo-{now:%Y-%m-%d}"
    out_dir = os.path.join(config.SOCIAL_DIR, slug)
    os.makedirs(out_dir, exist_ok=True)
    covers = [_cover(a) for a in top]
    first = _collage(covers)
    intro = {"categoria": "Il meglio della settimana", "social_titolo": "Le notizie più seguite della settimana",
             "social_sommario": f"{len(top)} notizie da non perdere: le trovi tutte sul nostro profilo.",
             "pulsante": "SCORRI IL NOSTRO PROFILO"}
    make_story(intro, first).save(os.path.join(out_dir, "storia.jpg"), "JPEG", quality=86, optimize=True)

    slides = [slide_cover(intro, first)]
    for i, a in enumerate(top, 1):
        slides.append(slide_cover({**a, "categoria": f"N. {i}  ·  {a['categoria']}"}, covers[i - 1]))
    slides.append(slide_cta(intro, ("Leggi gli articoli", "completi")))
    carousel = []
    for i, s in enumerate(slides, 1):
        s.save(os.path.join(out_dir, f"carosello-{i}.jpg"), "JPEG", quality=86, optimize=True)
        carousel.append(f"social/{slug}/carosello-{i}.jpg")

    caption = "Il meglio della settimana su Marocchini d'Italia 🇲🇦🇮🇹\n\n"
    caption += "\n".join(f"{i}. {a['social_titolo']}" for i, a in enumerate(top, 1))
    caption += "\n\nGli articoli completi: link in bio" + (f" · {config.SITE_DOMAIN}" if config.SITE_DOMAIN else "")
    caption += "\n\n#MarocchiniDItalia #Riepilogo #NotizieDellaSettimana #Marocco #Italia"
    with open(os.path.join(out_dir, "didascalia.txt"), "w", encoding="utf-8") as f:
        f.write(caption)

    item = {"title": "Riepilogo della settimana", "url": "", "story": f"social/{slug}/storia.jpg",
            "carousel": carousel, "caption": caption}
    with open(config.NEW_STORIES_FILE, "w", encoding="utf-8") as f:
        json.dump([item], f, ensure_ascii=False, indent=1)
    print(f"[riepilogo] pronto con {len(top)} notizie: " + " | ".join(a["social_titolo"][:40] for a in top))
    return item


if __name__ == "__main__":
    build_recap()
    from .site import build_site
    build_site(_load(config.DATA_FILE, []))  # il sito include social/: le immagini diventano pubbliche
