"""Video flash verticale (1080x1920) per TikTok / Reels, nello stile Marocchini d'Italia.

Scene: apertura con il titolo sulla foto principale (zoom lento), una scena per ogni frase chiave
(testo che entra, sulla principale sfocata o su una foto in più pertinente), chiusura con logo e sito.
Senza musica: il suono di tendenza si aggiunge dall'app quando si pubblica.
Usa solo testi e foto già pronti per il carosello: nessuna chiamata all'AI.
"""
import math
import os
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from . import config
from .social import (GOLD, GOLD_TEXT, GREEN, GREY, RED, SANS, SANS_BOLD, SERIF_BOLD, WHITE, TEMPLATE,
                     font, occhiello, paste_logo, wrap)

W, H, FPS = 1080, 1920, 30
FADE = 0.35          # dissolvenza tra le scene (secondi)
T_END = 3.0
PAROLE_AL_SECONDO = 2.3   # lettura comoda sul telefono, anche per chi non è madrelingua


def reading_time(text, minimum):
    """Secondi per leggere il testo con calma (+1,5 s per entrare nella scena)."""
    return max(minimum, round(len(text.split()) / PAROLE_AL_SECONDO + 1.5, 1))
SAFE_R = 170         # a destra TikTok mette i pulsanti (mi piace, commenti...): il testo resta fuori
SAFE_B = 330         # in basso nome e didascalia di TikTok


def _ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


def _photo_base(photo):
    """Foto adattata al formato verticale con un margine per lo zoom; senza foto: sfondo del template."""
    src = photo if photo is not None else Image.open(TEMPLATE)
    base = ImageOps.fit(src.convert("RGB"), (int(W * 1.18), int(H * 1.18)), Image.LANCZOS, centering=(0.5, 0.42))
    if photo is None:
        base = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(20))).enhance(0.7)
    return base


def _kenburns(base, t, z0, z1, dx, dy):
    """Inquadratura al tempo t (0..1): zoom da z0 a z1 e spostamento (dx, dy) in frazioni del margine."""
    z = z0 + (z1 - z0) * t
    bw, bh = base.size
    cw, ch = W / z, H / z                      # finestra inquadrata (z=1: grandezza naturale)
    mx, my = (bw - cw) / 2, (bh - ch) / 2      # margine disponibile per spostarsi
    cx = mx + mx * dx * (t - 0.5)
    cy = my + my * dy * (t - 0.5)
    box = (cx, cy, cx + cw, cy + ch)
    return base.resize((W, H), Image.BILINEAR, box=box)


def _gradient(top_alpha, bottom_alpha, start=0.0):
    """Velo nero verticale (RGBA) per far leggere il testo sulla foto."""
    a = np.zeros((H, 1), dtype=np.float32)
    y = np.linspace(0, 1, H).reshape(H, 1)
    a = np.where(y < start, top_alpha, top_alpha + (bottom_alpha - top_alpha) * ((y - start) / max(1e-6, 1 - start)))
    alpha = (np.clip(a, 0, 1) * 255).astype(np.uint8).repeat(W, axis=1)
    layer = np.zeros((H, W, 4), dtype=np.uint8)
    layer[..., 3] = alpha
    return Image.fromarray(layer, "RGBA")


def _brand_header(layer):
    """Logo e nome in alto, sempre visibili."""
    d = ImageDraw.Draw(layer)
    paste_logo(layer, W // 2, 170, 120)
    d.text((W // 2, 275), "MAROCCHINI D'ITALIA", font=font(SANS_BOLD, 34), fill=GOLD_TEXT + (255,), anchor="mm")


def _pill(d, x, y, text, fill, color, size=34):
    f = font(SANS_BOLD, size)
    w = d.textlength(text, font=f)
    d.rounded_rectangle([x, y, x + w + 44, y + size + 30], radius=(size + 30) // 2, fill=fill)
    d.text((x + 22, y + 13), text, font=f, fill=color)
    return y + size + 30


def _text_block(sentence, max_w, start, minimum, max_h, cands=SERIF_BOLD, leading=1.22):
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    size = start
    while True:
        f = font(cands, size)
        lines = wrap(probe, sentence, f, max_w)
        if len(lines) * int(size * leading) <= max_h or size <= minimum:
            return f, lines, size
        size -= 2


# ---------------------------------------------------------------- scene

def scene_cover(article, photo):
    base = _photo_base(photo)
    veil = _gradient(0.35, 0.92, 0.30)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _brand_header(over)
    text = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(text)
    pad = 80
    f, lines, size = _text_block(article["social_titolo"], W - pad - SAFE_R, 92, 56, 620)
    block_h = len(lines) * int(size * 1.15)
    y = H - SAFE_B - 40 - block_h
    _pill(d, pad, y - 110, occhiello(article), GOLD + (255,), (15, 15, 15))
    for line in lines:
        d.text((pad, y), line, font=f, fill=WHITE + (255,))
        y += int(size * 1.15)
    d.rectangle([pad, y + 30, pad + 120, y + 38], fill=RED + (255,))
    d.rectangle([pad + 132, y + 30, pad + 252, y + 38], fill=GREEN + (255,))

    dur = reading_time(article["social_titolo"], 4.5)

    def frame(t):
        img = _kenburns(base, t / dur, 1.0, 1.12, 0.0, 0.3).convert("RGBA")
        img.alpha_composite(veil)
        img.alpha_composite(over)
        k = _ease((t - 0.15) / 0.6)  # il titolo sale e compare
        if k > 0:
            moved = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            moved.alpha_composite(text, (0, int(70 * (1 - k))))
            if k < 1:
                moved.putalpha(moved.getchannel("A").point(lambda a: int(a * k)))
            img.alpha_composite(moved)
        return img.convert("RGB")
    return dur, frame


def scene_fact(article, sentence, photo, n, total, direction, sfocata=False):
    base = _photo_base(photo)
    if sfocata and photo is not None:  # stessa foto principale, sfocata e scura: resta in tema senza ripetersi
        base = ImageEnhance.Brightness(base.filter(ImageFilter.GaussianBlur(14))).enhance(0.55)
    veil = _gradient(0.25, 0.55, 0.0)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _brand_header(over)
    od = ImageDraw.Draw(over)
    # niente numerazione (1/4...) nei video: decisione della redazione
    _pill(od, 80, 360, occhiello(article), (0, 0, 0, 170), GOLD_TEXT + (255,), 30)

    pad, inner = 70, 60
    right = W - SAFE_R + 30
    f, lines, size = _text_block(sentence, right - pad - 2 * inner - 30, 66, 42, 720)
    block_h = len(lines) * int(size * 1.22)
    card_h = block_h + 2 * inner
    card = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    y0 = H - SAFE_B - card_h
    cd.rounded_rectangle([pad, y0, right, y0 + card_h], radius=30, fill=(14, 14, 16, 235), outline=GOLD + (255,), width=3)
    cd.rectangle([pad + inner, y0 + inner + 6, pad + inner + 8, y0 + inner + block_h - 10], fill=GOLD + (255,))
    y = y0 + inner
    for line in lines:
        cd.text((pad + inner + 34, y), line, font=f, fill=WHITE + (255,))
        y += int(size * 1.22)

    dur = reading_time(sentence, 5.0)

    def frame(t):
        img = _kenburns(base, t / dur, 1.12, 1.02, 0.9 * direction, 0.0).convert("RGBA")
        img.alpha_composite(veil)
        img.alpha_composite(over)
        k = _ease((t - 0.1) / 0.5)  # il riquadro entra dal basso
        if k > 0:
            moved = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            moved.alpha_composite(card, (0, int(120 * (1 - k))))
            if k < 1:
                moved.putalpha(moved.getchannel("A").point(lambda a: int(a * k)))
            img.alpha_composite(moved)
        return img.convert("RGB")
    return dur, frame


def scene_end(article, photo):
    base = ImageEnhance.Brightness(_photo_base(photo).filter(ImageFilter.GaussianBlur(28))).enhance(0.45)
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    cy = H // 2 - 80
    big = font(SERIF_BOLD, 84)
    d.text((W // 2, cy + 170), "Leggi tutto", font=big, fill=WHITE + (255,), anchor="mm")
    d.text((W // 2, cy + 270), config.SITE_DOMAIN or "link in bio", font=font(SANS_BOLD, 48), fill=GOLD_TEXT + (255,), anchor="mm")
    d.text((W // 2, cy + 340), "link in bio", font=font(SANS, 38), fill=GREY + (255,), anchor="mm")
    d.rectangle([W // 2 - 130, cy + 420, W // 2 - 8, cy + 428], fill=RED + (255,))
    d.rectangle([W // 2 + 8, cy + 420, W // 2 + 130, cy + 428], fill=GREEN + (255,))
    d.text((W // 2, H - 220), "MAROCCHINI D'ITALIA", font=font(SANS_BOLD, 40), fill=GOLD_TEXT + (255,), anchor="mm")

    def frame(t):
        img = _kenburns(base, t / T_END, 1.05, 1.0, 0, 0).convert("RGBA")
        img.alpha_composite(over)
        k = _ease(t / 0.6)  # il logo si ingrandisce un poco
        size = int(230 + 40 * k)
        paste_logo(img, W // 2, cy - 60, size)
        return img.convert("RGB")
    return T_END, frame


# ---------------------------------------------------------------- montaggio

def _silence(path, seconds):
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"\x00\x00\x00\x00" * int(44100 * seconds))


def build_video(article: dict, photos: list, out_path: str) -> str:
    """photos: immagini PIL (le stesse del carosello). Scrive un MP4 H.264 e ne restituisce il percorso."""
    import imageio_ffmpeg
    # Formato originale: una foto diversa per ogni scena (varietà). Con una sola foto,
    # le scene delle frasi usano la principale sfocata con movimento.
    get = lambda i: photos[i % len(photos)] if photos else None
    sola = len(photos) <= 1
    frasi = article["carosello_frasi"][:3]
    scenes = [scene_cover(article, get(0))]
    scenes += [scene_fact(article, s, get(i + 1), i + 2, len(frasi) + 1, 1 if i % 2 == 0 else -1, sfocata=sola)
               for i, s in enumerate(frasi)]
    scenes.append(scene_end(article, get(0)))

    starts, t = [], 0.0
    for dur, _ in scenes:
        starts.append(t)
        t += dur - FADE
    total = t + FADE
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    audio = out_path + ".wav"
    _silence(audio, total)
    writer = imageio_ffmpeg.write_frames(out_path, (W, H), fps=FPS, codec="libx264", pix_fmt_out="yuv420p",
                                         quality=None, bitrate="4M", macro_block_size=8,
                                         output_params=["-preset", "medium", "-movflags", "+faststart"],
                                         audio_path=audio, audio_codec="aac")
    writer.send(None)
    try:
        for i in range(int(math.ceil(total * FPS))):
            now = i / FPS
            active = [(k, now - starts[k]) for k, (dur, _) in enumerate(scenes) if 0 <= now - starts[k] < dur]
            k, local = active[-1]
            img = scenes[k][1](local)
            if len(active) > 1 and local < FADE:  # dissolvenza con la scena precedente
                pk, plocal = active[-2]
                img = Image.blend(scenes[pk][1](plocal), img, local / FADE)
            writer.send(np.asarray(img, dtype=np.uint8).tobytes())
    finally:
        writer.close()
        if os.path.exists(audio):
            os.remove(audio)
    return out_path


MUSICA_REELS = os.path.join(config.ROOT, "brand", "musica-reels.mp3")  # sottofondo TG della redazione (dal 15° secondo)


def add_music(video_path: str, out_path: str, music: str = MUSICA_REELS) -> str:
    """Copia il video aggiungendo la musica di sottofondo: parte con il video, dissolvenza in entrata
    e sfumatura finale sulla chiusura col logo; ripetuta se più corta del video."""
    import subprocess
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    info = subprocess.run([ff, "-i", video_path], capture_output=True, text=True).stderr
    h, m, sec = info.split("Duration: ")[1].split(",")[0].split(":")
    dur = int(h) * 3600 + int(m) * 60 + float(sec)
    fade_out = max(0.0, dur - 2.0)
    subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", "-i", video_path,
                    "-stream_loop", "-1", "-i", music,
                    "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
                    "-af", f"volume=0.85,afade=t=in:st=0:d=0.6,afade=t=out:st={fade_out:.2f}:d=2",
                    "-c:a", "aac", "-b:a", "160k", "-t", f"{dur:.2f}", "-movflags", "+faststart", out_path],
                   check=True)
    return out_path
