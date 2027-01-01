"""Grafiche social nello stile Marocchini d'Italia.

- Storia Instagram (1080x1920): disegnata sopra il template ufficiale (brand/template-storia.png).
- Carosello (1080x1350, formato 4:5): copertina + 3 slide di testo + slide finale.
Le foto arrivano da photos.py (luogo reale da Wikimedia, poi Pixabay/Openverse); senza foto il layout resta solo testo.
"""
import os

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from . import config
from .photos import load_images

BRAND = os.path.join(config.ROOT, "brand")
TEMPLATE = os.path.join(BRAND, "template-storia.png")
LOGO = os.path.join(BRAND, "logo.png")

# Colori presi dal template
CARD = (14, 14, 16)
GOLD = (224, 186, 115)
GOLD_TEXT = (238, 206, 140)
RED = (200, 40, 46)
GREEN = (0, 146, 70)
WHITE = (255, 255, 255)
GREY = (196, 196, 200)

SERIF_BOLD = ["/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
              "C:/Windows/Fonts/georgiab.ttf"]
SANS_BOLD = ["/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
             "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
             "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
SANS = ["/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]


def font(cands, size):
    for p in cands:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def wrap(d, text, f, width):
    lines, line = [], ""
    for w in text.split():
        t = f"{line} {w}".strip()
        if d.textlength(t, font=f) <= width or not line:
            line = t
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def fit(d, text, cands, width, max_lines, start, minimum):
    """Sceglie la dimensione più grande che fa stare il testo in max_lines righe."""
    size = start
    while True:
        f = font(cands, size)
        lines = wrap(d, text, f, width)
        if len(lines) <= max_lines or size <= minimum:
            return f, lines[:max_lines], size
        size -= 4


def draw_lines(d, lines, f, x, y, fill, leading=1.18, size=None):
    size = size or f.size
    for line in lines:
        d.text((x, y), line, font=f, fill=fill)
        y += int(size * leading)
    return y


def rounded_photo(photo, w, h, radius):
    img = ImageOps.fit(photo.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.4))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return img, mask


def occhiello(article):
    return f"{article['categoria']}".upper()


# ---------------------------------------------------------------- STORIA

def make_story(article, photo):
    img = Image.open(TEMPLATE).convert("RGB")
    d = ImageDraw.Draw(img)
    x, width = 130, 820            # area utile dentro il riquadro (x 70-1009, y 300-1559)
    y = 430

    d.text((x, y), occhiello(article), font=font(SANS_BOLD, 30), fill=GOLD_TEXT)
    y += 62
    f, lines, size = fit(d, article["social_titolo"], SERIF_BOLD, width, 5, 72, 50)
    y = draw_lines(d, lines, f, x, y, WHITE, 1.16, size) + 18
    fs = font(SANS, 36)
    y = draw_lines(d, wrap(d, article["social_sommario"], fs, width)[:3], fs, x, y, GREY, 1.3) + 80

    # foto (o riquadro vuoto) fino alle barrette rosso/verdi
    bottom = 1455
    if photo is not None and bottom - y > 260:
        ph, mask = rounded_photo(photo, width, bottom - y, 24)
        img.paste(ph, (x, y), mask)
        pill_y = y - 38
    else:
        pill_y = min(y + 40, bottom - 120)

    # bottone stile "vai alla notizia" (visivo: il link va in bio)
    label = article.get("pulsante") or (f"LEGGI SU {config.SITE_DOMAIN.upper()}" if config.SITE_DOMAIN
                                        else "LEGGI L'ARTICOLO COMPLETO")
    fb = font(SANS_BOLD, 30)
    pw = int(d.textlength(label, font=fb)) + 70
    d.rounded_rectangle([x, pill_y, x + pw, pill_y + 76], radius=38, fill=WHITE)
    d.text((x + 35, pill_y + 38), label, font=fb, fill=CARD, anchor="lm")
    return img


# ---------------------------------------------------------------- FACEBOOK

def make_facebook(article, photo):
    """Immagine unica per Facebook (1080x1350): foto a tutto schermo, titolo ad effetto, logo e sito."""
    import numpy as np
    W, H = 1080, 1350
    src = photo if photo is not None else Image.open(TEMPLATE)
    img = ImageOps.fit(src.convert("RGB"), (W, H), Image.LANCZOS, centering=(0.5, 0.4))
    if photo is None:
        img = ImageEnhance.Brightness(img.filter(ImageFilter.GaussianBlur(18))).enhance(0.6)
    y = np.linspace(0, 1, H)[:, None]
    alpha = np.maximum(np.clip(0.6 - y * 2.2, 0, 1), np.clip((y - 0.42) / 0.58, 0, 1) ** 1.3 * 0.94)
    veil = Image.fromarray((np.repeat(alpha, W, axis=1) * 255).astype("uint8"), "L")
    img = Image.composite(Image.new("RGB", (W, H), (10, 10, 12)), img, veil)
    d = ImageDraw.Draw(img)
    # in alto: logo e nome
    paste_logo(img, 115, 115, 120)
    d.text((200, 115), "MAROCCHINI D'ITALIA", font=font(SANS_BOLD, 38), fill=GOLD_TEXT, anchor="lm")
    # in basso: sezione, titolo, sito
    pad, width = 70, W - 140
    f, lines, size = fit(d, article["social_titolo"], SERIF_BOLD, width, 4, 88, 56)
    title_h = int(len(lines) * size * 1.15)
    ty = 1215 - title_h
    occ = occhiello(article)
    fo = font(SANS_BOLD, 30)
    ow = int(d.textlength(occ, font=fo)) + 44
    d.rounded_rectangle([pad, ty - 80, pad + ow, ty - 28], radius=26, fill=GOLD)
    d.text((pad + 22, ty - 54), occ, font=fo, fill=(16, 16, 18), anchor="lm")
    draw_lines(d, lines, f, pad, ty, WHITE, 1.15, size)
    site = (config.SITE_DOMAIN or "marocchiniditalia.it").upper()
    d.text((pad, 1268), f"LEGGI SU {site}  ›", font=font(SANS_BOLD, 28), fill=GOLD_TEXT, anchor="lm")
    d.rectangle([0, H - 12, W // 2, H], fill=RED)
    d.rectangle([W // 2, H - 12, W, H], fill=GREEN)
    return img


# ---------------------------------------------------------------- CAROSELLO

CW, CH = 1080, 1350
CARD_BOX = (50, 120, 1030, 1240)   # riquadro del carosello


def carousel_canvas():
    """Sfondo sfocato del template + riquadro nero bordo oro + logo, come nella storia."""
    tpl = Image.open(TEMPLATE).convert("RGB")
    bg = ImageOps.fit(tpl, (CW, CH), Image.LANCZOS).filter(ImageFilter.GaussianBlur(30))
    bg = ImageEnhance.Brightness(bg).enhance(0.8)
    d = ImageDraw.Draw(bg)
    x0, y0, x1, y1 = CARD_BOX
    d.rounded_rectangle(CARD_BOX, radius=32, fill=CARD, outline=GOLD, width=3)
    d.text((CW // 2, y1 + 55), "MAROCCHINI D'ITALIA", font=font(SANS_BOLD, 34), fill=GOLD_TEXT, anchor="mm")
    return bg


def paste_logo(img, cx, cy, size):
    logo = Image.open(LOGO).convert("RGBA").resize((size, size), Image.LANCZOS)
    ring = Image.new("RGBA", (size + 10, size + 10), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([0, 0, size + 9, size + 9], fill=GOLD + (255,))
    img.paste(ring, (cx - (size + 10) // 2, cy - (size + 10) // 2), ring)
    img.paste(logo, (cx - size // 2, cy - size // 2), logo)


def bars(d, cy):
    d.rectangle([CW // 2 - 110, cy, CW // 2 - 6, cy + 5], fill=RED)
    d.rectangle([CW // 2 + 6, cy, CW // 2 + 110, cy + 5], fill=GREEN)


def slide_cover(article, photo):
    img = carousel_canvas()
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = CARD_BOX
    pad = 60
    text_top = y0 + 110
    if photo is not None:
        ph, mask = rounded_photo(photo, x1 - x0 - 2 * 30, 560, 22)
        img.paste(ph, (x0 + 30, y1 - 30 - 560), mask)
        title_area_bottom = y1 - 30 - 560 - 30
    else:
        title_area_bottom = y1 - 120
    d.text((x0 + pad, text_top), occhiello(article), font=font(SANS_BOLD, 30), fill=GOLD_TEXT)
    max_lines = 4 if photo is not None else 6
    f, lines, size = fit(d, article["social_titolo"], SERIF_BOLD, x1 - x0 - 2 * pad, max_lines, 76 if photo is not None else 100, 48)
    ty = text_top + 60
    if photo is None:  # senza foto: titolo grande, al centro del riquadro
        ty = text_top + 60 + max(0, (title_area_bottom - (text_top + 60) - len(lines) * int(size * 1.15)) // 2)
    draw_lines(d, lines, f, x0 + pad, ty, WHITE, 1.15, size)
    paste_logo(img, CW // 2, y0, 150)
    if photo is None:
        bars(ImageDraw.Draw(img), y1 - 70)
    return img


def slide_text(article, sentence, photo, n, total):
    """Stesso stile della storia: riquadro nero, testo bianco con barra oro, foto nitida sotto."""
    img = carousel_canvas()
    x0, y0, x1, y1 = CARD_BOX
    d = ImageDraw.Draw(img)
    pad = 60
    top = y0 + 110
    d.text((x0 + pad, top), occhiello(article), font=font(SANS_BOLD, 30), fill=GOLD_TEXT)
    # niente numerazione delle slide (regola della redazione)

    photo_h = 470 if photo is not None else 0
    text_bottom = (y1 - 30 - photo_h - 40) if photo is not None else (y1 - 110)
    text_w = x1 - x0 - 2 * pad - 40
    max_h = text_bottom - (top + 70)
    size = 58 if photo is not None else 80
    while True:  # la dimensione più grande che entra nello spazio
        f = font(SERIF_BOLD, size)
        lines = wrap(d, sentence, f, text_w)
        if len(lines) * int(size * 1.25) <= max_h or size <= 36:
            break
        size -= 2
    block_h = len(lines) * int(size * 1.25)
    ty = top + 70 + max(0, (max_h - block_h) // 2)
    d.rectangle([x0 + pad, ty + 6, x0 + pad + 8, ty + block_h - 10], fill=GOLD)
    draw_lines(d, lines, f, x0 + pad + 40, ty, WHITE, 1.25, size)

    if photo is not None:
        ph, mask = rounded_photo(photo, x1 - x0 - 60, photo_h, 22)
        img.paste(ph, (x0 + 30, y1 - 30 - photo_h), mask)
    else:
        bars(d, y1 - 70)
    paste_logo(img, CW // 2, y0, 110)
    return img


def slide_cta(article, righe=("Leggi l'articolo", "completo")):
    img = carousel_canvas()
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = CARD_BOX
    paste_logo(img, CW // 2, (y0 + y1) // 2 - 230, 260)
    cy = (y0 + y1) // 2 + 0
    fbig = font(SERIF_BOLD, 66)
    d.text((CW // 2, cy), righe[0], font=fbig, fill=WHITE, anchor="mm")
    d.text((CW // 2, cy + 82), righe[1], font=fbig, fill=WHITE, anchor="mm")
    d.text((CW // 2, cy + 190), config.SITE_DOMAIN or "Link in bio", font=font(SANS_BOLD, 40), fill=GOLD_TEXT, anchor="mm")
    if config.SITE_DOMAIN:
        d.text((CW // 2, cy + 245), "link in bio", font=font(SANS, 32), fill=GREY, anchor="mm")
    bars(d, y1 - 80)
    return img


# ---------------------------------------------------------------- PRINCIPALE

def build_social(article: dict, out_root: str = None, save_cover: bool = True) -> dict:
    """Crea storia e carosello. out_root: cartella base (default: il sito). Le bozze usano bozze/."""
    rel_dir = f"social/{article['slug']}" if out_root is None else article["slug"]
    out_dir = os.path.join(config.SOCIAL_DIR, article["slug"]) if out_root is None else os.path.join(out_root, rel_dir)
    os.makedirs(out_dir, exist_ok=True)

    photos = load_images(article.get("foto", []))
    images = [p["image"] for p in photos]
    if not images and article.get("cover"):  # foto scadute (es. link Pixabay): si usa la copertina salvata nel sito
        try:
            images = [Image.open(os.path.join(config.ROOT, article["cover"])).convert("RGB")]
        except OSError:
            pass
    get = lambda i: images[i % len(images)] if images else None   # meno foto che slide: si ripetono

    files = {}
    make_story(article, get(0)).save(os.path.join(out_dir, "storia.jpg"), "JPEG", quality=86, optimize=True)
    files["story"] = f"{rel_dir}/storia.jpg"
    make_facebook(article, get(0)).save(os.path.join(out_dir, "facebook.jpg"), "JPEG", quality=86, optimize=True)
    files["facebook"] = f"{rel_dir}/facebook.jpg"

    frasi = article["carosello_frasi"][:3]
    slides = [slide_cover(article, get(0))]
    # slide interne: solo foto sicuramente pertinenti (mandate dalla redazione); le foto di repertorio in più
    # finivano spesso fuori contesto (1/1/2027). Senza foto pertinenti la slide è solo testo, grande.
    extra = [p["image"] for p in photos[1:] if p.get("credit") == "Foto inviata alla redazione"]
    slides += [slide_text(article, s, extra[i] if i < len(extra) else None, i + 2, len(frasi) + 2)
               for i, s in enumerate(frasi)]
    slides.append(slide_cta(article))
    files["carousel"] = []
    for i, s in enumerate(slides, 1):
        name = f"carosello-{i}.jpg"
        s.save(os.path.join(out_dir, name), "JPEG", quality=86, optimize=True)
        files["carousel"].append(f"{rel_dir}/{name}")

    caption = article["social_didascalia"]
    caption += "\n\nArticolo completo: link in bio" + (f" · {config.SITE_DOMAIN}" if config.SITE_DOMAIN else "")
    caption += "\n\n" + " ".join(f"#{h}" for h in article["hashtag"])
    with open(os.path.join(out_dir, "didascalia.txt"), "w", encoding="utf-8") as f:
        f.write(caption)
    files["caption"] = caption
    files["summary"] = article.get("sommario", "")
    # copertina dell'articolo per il sito: salvata in static/covers (resta nel repository)
    if images and save_cover:
        covers_dir = os.path.join(config.STATIC_DIR, "covers")
        os.makedirs(covers_dir, exist_ok=True)
        cover = ImageOps.fit(images[0].convert("RGB"), (1200, 675), Image.LANCZOS)
        cover.save(os.path.join(covers_dir, f"{article['slug']}.jpg"), "JPEG", quality=82)
        files["cover"] = f"static/covers/{article['slug']}.jpg"
        files["cover_credit"] = photos[0]["credit"]
    return files
