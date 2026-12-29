"""Interviste ai volti della comunità: dal file interviste/<nome>.md a articolo + carosello + storia.

Il file (vedi interviste/_MODELLO.md):
    ---
    nome: Nome Cognome
    ruolo: Chef e ristoratore
    citta: Torino
    instagram: nomeprofilo          (senza @: diventa collaboratore del post, così esce anche sul suo profilo)
    foto: nome-cognome.jpg          (file nella cartella interviste/, foto data dall'intervistato)
    frase: La frase più forte dell'intervista, tra virgolette nel carosello
    sommario: Una o due frasi di presentazione (facoltativo)
    ---
    Testo di presentazione (facoltativo).

    ## Prima domanda?
    Risposta...

Uso: python -m magazine.interview interviste/nome.md [...]
"""
import json
import os
import re
import sys
from datetime import datetime, timezone

from PIL import Image, ImageDraw, ImageOps

from . import config
from .rewrite import slugify
from .social import (CARD, CARD_BOX, CW, GOLD, GOLD_TEXT, GREY, SANS, SANS_BOLD, SERIF_BOLD, TEMPLATE, WHITE, bars,
                     carousel_canvas, draw_lines, fit, font, paste_logo, rounded_photo, slide_cta, wrap)

DIR = os.path.join(config.ROOT, "interviste")
TEAL = (95, 184, 176)


def parse(path):
    raw = open(path, encoding="utf-8").read()
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw, re.S)
    meta, body = {}, raw
    if m:
        body = m.group(2)
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            if v.strip():
                meta[k.strip().lower()] = v.strip().strip('"')
    intro, qa, cur = [], [], None
    for block in re.split(r"\n\s*\n", body.strip()):
        block = block.strip()
        if block.startswith("## "):
            q, _, rest = block[3:].partition("\n")
            cur = {"d": q.strip(), "r": [rest.strip()] if rest.strip() else []}
            qa.append(cur)
        elif cur:
            cur["r"].append(block)
        elif block:
            intro.append(block)
    return meta, intro, qa


def _short(text, limit=230):
    """La risposta accorciata a frasi intere, per le slide."""
    if len(text) <= limit:
        return text
    out = ""
    for s in re.split(r"(?<=[.!?…])\s+", text):
        if len(out) + len(s) + 1 > limit:
            break
        out = (out + " " + s).strip()
    return out or text[:limit].rsplit(" ", 1)[0] + "…"


def _photo(meta):
    p = os.path.join(DIR, meta.get("foto", ""))
    return ImageOps.exif_transpose(Image.open(p)).convert("RGB") if meta.get("foto") and os.path.exists(p) else None


def slide_cover(meta, photo):
    """Ritratto grande, etichetta INTERVISTA, nome, ruolo e città."""
    img = carousel_canvas()
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = CARD_BOX
    if photo is not None:
        ph, mask = rounded_photo(photo, x1 - x0 - 60, 700, 24)
        img.paste(ph, (x0 + 30, y0 + 30), mask)
        shade = Image.new("RGBA", (x1 - x0 - 60, 260), (0, 0, 0, 0))
        sd = ImageDraw.Draw(shade)
        for i in range(260):
            sd.line([(0, i), (x1 - x0 - 60, i)], fill=(14, 14, 16, int(230 * i / 260)))
        img.paste(shade, (x0 + 30, y0 + 30 + 700 - 260), shade)
    d = ImageDraw.Draw(img)
    label = "INTERVISTA"
    f = font(SANS_BOLD, 30)
    w = int(d.textlength(label, font=f)) + 50
    ty = y0 + 30 + 700 - 70
    d.rounded_rectangle([x0 + 60, ty, x0 + 60 + w, ty + 56], radius=28, fill=TEAL)
    d.text((x0 + 60 + w // 2, ty + 28), label, font=f, fill=CARD, anchor="mm")
    y = y0 + 30 + 700 + 40
    fn, lines, size = fit(d, meta["nome"], SERIF_BOLD, x1 - x0 - 120, 2, 80, 54)
    y = draw_lines(d, lines, fn, x0 + 60, y, WHITE, 1.1, size) + 14
    sub = " · ".join(x for x in (meta.get("ruolo"), meta.get("citta")) if x)
    d.text((x0 + 60, y), sub, font=font(SANS, 38), fill=GOLD_TEXT)
    paste_logo(img, CW // 2, y0, 130)
    return img


def slide_quote(meta, photo):
    img = carousel_canvas()
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = CARD_BOX
    d.text((x0 + 70, y0 + 90), "“", font=font(SERIF_BOLD, 260), fill=TEAL)
    f, lines, size = fit(d, meta.get("frase", ""), SERIF_BOLD, x1 - x0 - 160, 7, 68, 44)
    y = draw_lines(d, lines, f, x0 + 80, y0 + 330, WHITE, 1.25, size) + 50
    d.rectangle([x0 + 80, y, x0 + 200, y + 5], fill=GOLD)
    d.text((x0 + 80, y + 30), meta["nome"], font=font(SANS_BOLD, 38), fill=GOLD_TEXT)
    if photo is not None:  # piccolo ritratto rotondo in basso a destra
        r = 190
        ph = ImageOps.fit(photo, (r, r), Image.LANCZOS)
        m = Image.new("L", (r, r), 0)
        ImageDraw.Draw(m).ellipse([0, 0, r - 1, r - 1], fill=255)
        ring = Image.new("RGBA", (r + 10, r + 10), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([0, 0, r + 9, r + 9], fill=TEAL + (255,))
        img.paste(ring, (x1 - 60 - r - 5, y1 - 60 - r - 5), ring)
        img.paste(ph, (x1 - 60 - r, y1 - 60 - r), m)
    paste_logo(img, CW // 2, y0, 110)
    return img


def slide_qa(meta, q, a, n, total):
    img = carousel_canvas()
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = CARD_BOX
    pad = 70
    d.text((x0 + pad, y0 + 110), "INTERVISTA · " + meta["nome"].upper(), font=font(SANS_BOLD, 28), fill=TEAL)
    d.text((x1 - pad, y0 + 110), f"{n}/{total}", font=font(SANS_BOLD, 28), fill=GOLD_TEXT, anchor="ra")
    fq, lq, sq = fit(d, q, SERIF_BOLD, x1 - x0 - 2 * pad, 4, 54, 40)
    y = draw_lines(d, lq, fq, x0 + pad, y0 + 190, GOLD_TEXT, 1.2, sq) + 50
    size = 46
    while True:
        fa = font(SERIF_BOLD, size)
        la = wrap(d, a, fa, x1 - x0 - 2 * pad - 40)
        if y + len(la) * int(size * 1.3) <= y1 - 110 or size <= 32:
            break
        size -= 2
    h = len(la) * int(size * 1.3)
    d.rectangle([x0 + pad, y + 6, x0 + pad + 8, y + h - 10], fill=TEAL)
    draw_lines(d, la, fa, x0 + pad + 40, y, WHITE, 1.3, size)
    bars(d, y1 - 70)
    paste_logo(img, CW // 2, y0, 110)
    return img


def make_story(meta, photo):
    img = Image.open(TEMPLATE).convert("RGB")
    d = ImageDraw.Draw(img)
    x, width = 130, 820
    y = 430
    f = font(SANS_BOLD, 30)
    w = int(d.textlength("INTERVISTA", font=f)) + 50
    d.rounded_rectangle([x, y - 8, x + w, y + 48], radius=28, fill=TEAL)
    d.text((x + w // 2, y + 20), "INTERVISTA", font=f, fill=CARD, anchor="mm")
    y += 80
    fn, lines, size = fit(d, meta["nome"], SERIF_BOLD, width, 2, 80, 54)
    y = draw_lines(d, lines, fn, x, y, WHITE, 1.1, size) + 10
    sub = " · ".join(v for v in (meta.get("ruolo"), meta.get("citta")) if v)
    d.text((x, y), sub, font=font(SANS, 36), fill=GOLD_TEXT)
    y += 70
    if meta.get("frase"):
        fq = font(SERIF_BOLD, 40)
        y = draw_lines(d, wrap(d, f"“{meta['frase']}”", fq, width)[:4], fq, x, y, GREY, 1.25) + 40
    bottom = 1455
    if photo is not None and bottom - y > 260:
        ph, mask = rounded_photo(photo, width, bottom - y, 24)
        img.paste(ph, (x, y), mask)
    label = "LEGGI L'INTERVISTA"
    fb = font(SANS_BOLD, 30)
    pw = int(d.textlength(label, font=fb)) + 70
    py = (y - 38) if photo is not None else y
    d.rounded_rectangle([x, py, x + pw, py + 76], radius=38, fill=WHITE)
    d.text((x + 35, py + 38), label, font=fb, fill=CARD, anchor="lm")
    return img


def build(path):
    meta, intro, qa = parse(path)
    if not meta.get("nome") or not qa:
        sys.exit(f"[intervista] {path}: servono almeno 'nome' e una domanda (## ...)")
    slug = "intervista-" + slugify(meta["nome"])
    photo = _photo(meta)
    titolo = meta.get("titolo") or (f"{meta['nome']}: «{meta['frase']}»" if meta.get("frase")
                                     else f"Intervista a {meta['nome']}")
    sub = " · ".join(v for v in (meta.get("ruolo"), meta.get("citta")) if v)
    paragrafi = intro[:]
    for x in qa:
        paragrafi.append("## " + x["d"])
        paragrafi += x["r"]
    now = datetime.now(timezone.utc).isoformat()
    article = {
        "titolo": titolo[:120], "sommario": meta.get("sommario") or f"Intervista a {meta['nome']}, {sub}.",
        "paragrafi": paragrafi, "categoria": "Interviste", "tag": ["intervista", meta.get("citta", "")],
        "social_titolo": meta["nome"], "social_sommario": sub, "carosello_frasi": [],
        "foto_query": "", "luogo": "", "cronaca": False, "hashtag": [], "slug": slug,
        "foto": [], "source_name": config.SITE_NAME, "source_url": "", "source_title": titolo,
        "published": now, "created": now, "intervistato": meta.get("instagram", "").lstrip("@"),
    }

    out_dir = os.path.join(config.SOCIAL_DIR, slug)
    os.makedirs(out_dir, exist_ok=True)
    pick = qa[:3]
    total = 2 + len(pick) + 1 if meta.get("frase") else 1 + len(pick) + 1
    slides = [slide_cover(meta, photo)]
    if meta.get("frase"):
        slides.append(slide_quote(meta, photo))
    for i, x in enumerate(pick):
        slides.append(slide_qa(meta, x["d"], _short(" ".join(x["r"])), len(slides) + 1, total))
    slides.append(slide_cta({"categoria": "Interviste"}, ("Leggi l'intervista", "completa")))
    carousel = []
    for i, s in enumerate(slides, 1):
        s.save(os.path.join(out_dir, f"carosello-{i}.jpg"), "JPEG", quality=88, optimize=True)
        carousel.append(f"social/{slug}/carosello-{i}.jpg")
    make_story(meta, photo).save(os.path.join(out_dir, "storia.jpg"), "JPEG", quality=88, optimize=True)

    if photo is not None:  # copertina dell'articolo
        os.makedirs(os.path.join(config.STATIC_DIR, "covers"), exist_ok=True)
        ImageOps.fit(photo, (1200, 675), Image.LANCZOS, centering=(0.5, 0.3)).save(
            os.path.join(config.STATIC_DIR, "covers", f"{slug}.jpg"), "JPEG", quality=84)
        article["cover"] = f"static/covers/{slug}.jpg"

    handle = article["intervistato"]
    caption = f"INTERVISTA · {meta['nome']}" + (f" (@{handle})" if handle else "") + "\n"
    if sub:
        caption += sub + "\n"
    if meta.get("frase"):
        caption += f"\n«{meta['frase']}»\n"
    caption += ("\nI volti della comunità marocchina in Italia, raccontati da loro."
                "\nL'intervista completa: link in bio" + (f" · {config.SITE_DOMAIN}" if config.SITE_DOMAIN else ""))
    caption += "\n\n#MarocchiniDItalia #Intervista #ComunitàMarocchina" + (
        f" #{re.sub(r'[^A-Za-zÀ-ÿ]', '', meta['citta'])}" if meta.get("citta") else "")
    with open(os.path.join(out_dir, "didascalia.txt"), "w", encoding="utf-8") as f:
        f.write(caption)
    item = {"title": titolo, "url": f"articoli/{slug}.html", "story": f"social/{slug}/storia.jpg",
            "carousel": carousel, "caption": caption, "summary": article["sommario"], "collaborators": [handle] if handle else []}
    return article, item


def main(paths):
    from .site import build_site
    archive = json.load(open(config.DATA_FILE, encoding="utf-8")) if os.path.exists(config.DATA_FILE) else []
    queue = []
    for p in paths:
        if os.path.basename(p).startswith("_") or not p.endswith(".md") or not os.path.exists(p):
            continue
        article, item = build(p)
        old = next((a for a in archive if a["slug"] == article["slug"]), None)
        if old:  # stessa persona: aggiorna l'intervista, mantiene la data e non ripubblica sui social
            article["published"], article["created"] = old["published"], old["created"]
            archive = [a for a in archive if a["slug"] != article["slug"]]
            print(f"[intervista] aggiornata: {article['titolo']}")
        else:
            queue.append(item)
            print(f"[intervista] nuova: {article['titolo']}")
        archive.insert(0, article)
    archive.sort(key=lambda a: a["published"], reverse=True)
    with open(config.DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(archive, f, ensure_ascii=False, indent=1)
    with open(config.NEW_STORIES_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, ensure_ascii=False, indent=1)
    build_site(archive)


if __name__ == "__main__":
    main(sys.argv[1:])
