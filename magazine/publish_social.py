"""Pubblica gli estratti su Instagram (carosello + storia), Telegram (canale) e TikTok (post foto).

Va eseguito DOPO che il sito è online, perché Instagram e TikTok scaricano
immagini e video dagli URL pubblici del sito.

Ogni piattaforma è attiva solo se le sue credenziali sono impostate (vedi README).
"""
import json
import os
import sys
import time

import requests

from . import config

IG_USER_ID = os.getenv("IG_USER_ID", "").strip()
IG_ACCESS_TOKEN = os.getenv("IG_ACCESS_TOKEN", "").strip()
# Il tipo di token decide l'indirizzo: "IG..." = login di Instagram, "EAA..." = token Facebook/Meta Business
IG_HOST = (os.getenv("IG_GRAPH_HOST")
           or ("graph.facebook.com" if IG_ACCESS_TOKEN.strip().startswith("EAA") else "graph.instagram.com"))
IG_VERSION = (os.getenv("GRAPH_API_VERSION") or "v27.0")

# Facebook: Pagina (secret FB_PAGE_ID) e chiave con permesso pages_manage_posts (secret FB_PAGE_TOKEN)
FB_PAGE_ID = os.getenv("FB_PAGE_ID", "").strip()
FB_PAGE_TOKEN = os.getenv("FB_PAGE_TOKEN", "").strip()

TIKTOK_CLIENT_KEY = os.getenv("TIKTOK_CLIENT_KEY", "")
TIKTOK_CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET", "")
TIKTOK_REFRESH_TOKEN = os.getenv("TIKTOK_REFRESH_TOKEN", "")
# Telegram: il bot (token nel secret TELEGRAM_BOT_TOKEN) deve essere amministratore del canale.
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT = (os.getenv("TELEGRAM_CHAT") or "@marocchini_ditalia").strip()
# Chat privata della redazione (secret TELEGRAM_ADMIN_CHAT): il bot ci manda il messaggio WhatsApp pronto da inviare
TELEGRAM_ADMIN_CHAT = os.getenv("TELEGRAM_ADMIN_CHAT", "").strip()
# Finché l'app TikTok non supera l'audit, si può pubblicare solo in privato (SELF_ONLY).
TIKTOK_PRIVACY = (os.getenv("TIKTOK_PRIVACY") or "SELF_ONLY")


# ---------------- Facebook ----------------

def _grassetto(testo):
    """Facebook non ha il grassetto nei post: si usano le lettere "grassetto" Unicode (come fanno le pagine).
    Le lettere accentate diventano lettera in grassetto + accento."""
    import unicodedata
    out = []
    for ch in unicodedata.normalize("NFD", testo):
        o = ord(ch)
        if 65 <= o <= 90:
            out.append(chr(0x1D5D4 + o - 65))
        elif 97 <= o <= 122:
            out.append(chr(0x1D5EE + o - 97))
        elif 48 <= o <= 57:
            out.append(chr(0x1D7EC + o - 48))
        else:
            out.append(ch)
    return "".join(out)


def facebook_text(article, con_link=True):
    """Testo del post Facebook: titolo a impatto in grassetto + didascalia breve (max ~5 righe)
    che dice di cosa parla la notizia e invoglia ad aprire l'articolo. Niente hashtag."""
    url = f"{config.SITE_URL}/articoli/{article['slug']}.html"
    titolo = article.get("social_titolo") or article["titolo"]
    descr = article.get("social_didascalia") or article.get("social_sommario") or article.get("sommario", "")
    testo = f"{_grassetto(titolo)}\n\n{descr}"
    return f"{testo}\n\n🔗 Leggi l'articolo completo:\n{url}" if con_link else testo


_FB_PAGE_TOKEN_CACHE = {}


def fb_page_token():
    """La chiave salvata può essere dell'utente di sistema: in quel caso si chiede a Meta quella della Pagina."""
    if "t" not in _FB_PAGE_TOKEN_CACHE:
        r = requests.get(f"https://graph.facebook.com/{IG_VERSION}/{FB_PAGE_ID}", timeout=30,
                         params={"fields": "access_token", "access_token": FB_PAGE_TOKEN}).json()
        _FB_PAGE_TOKEN_CACHE["t"] = r.get("access_token") or FB_PAGE_TOKEN
    return _FB_PAGE_TOKEN_CACHE["t"]


FB_POSTS = os.path.join(config.ROOT, "data", "fb_posts.json")
FB_REELS = os.path.join(config.ROOT, "data", "fb_reels.json")


def _segna(path, slug, post_id):
    d = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    d[slug] = post_id
    with open(path, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=0)


def _gia(path, slug):
    return slug in (json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {})


def post_facebook(article, published=True):
    """Post sulla Pagina Facebook con ANTEPRIMA DEL LINK (come le pagine dei quotidiani):
    sopra il racconto della notizia, sotto la scheda cliccabile con foto, titolo e marocchiniditalia.it
    (Facebook la crea dai dati della pagina dell'articolo). Niente caroselli, niente hashtag.
    Una volta sola per notizia."""
    if _gia(FB_POSTS, article["slug"]):
        print("[facebook] post già pubblicato")
        return None
    url = f"{config.SITE_URL}/articoli/{article['slug']}.html"
    tok = fb_page_token()
    base = f"https://graph.facebook.com/{IG_VERSION}"
    try:  # fa rileggere a Facebook la pagina, così l'anteprima è quella giusta e aggiornata
        requests.post(base, timeout=60, data={"id": url, "scrape": "true", "access_token": tok})
    except Exception:
        pass
    r = requests.post(f"{base}/{FB_PAGE_ID}/feed", timeout=120, data={
        "message": facebook_text(article, con_link=False), "link": url,
        "published": "true" if published else "false", "access_token": tok}).json()
    if "error" in r:
        raise RuntimeError(r["error"].get("message"))
    _segna(FB_POSTS, article["slug"], r.get("id"))
    print(f"[facebook] post con anteprima del link pubblicato: {r.get('id')}")
    return r.get("id")


def post_facebook_reel(article, reel_path):
    """Reel sulla Pagina Facebook (stesso video con la musica della redazione). Una volta sola per notizia."""
    if _gia(FB_REELS, article["slug"]):
        print("[facebook] reel già pubblicato")
        return None
    base = f"https://graph.facebook.com/{IG_VERSION}"
    tok = fb_page_token()
    size = os.path.getsize(reel_path)
    data = open(reel_path, "rb").read()
    errori = []
    for tentativo in range(3):  # come su Instagram: a volte il primo caricamento viene rifiutato
        s = requests.post(f"{base}/{FB_PAGE_ID}/video_reels", timeout=60,
                          data={"upload_phase": "start", "access_token": tok}).json()
        if "error" in s:
            raise RuntimeError(s["error"].get("message"))
        vid = s["video_id"]
        up = requests.post(s.get("upload_url") or f"https://rupload.facebook.com/video-upload/{IG_VERSION}/{vid}",
                           data=data, timeout=600, headers={"Authorization": f"OAuth {tok}", "offset": "0",
                                                            "file_size": str(size), "Content-Type": "application/octet-stream"})
        if up.ok:
            break
        errori.append(f"{up.status_code} {up.text[:160]}")
        print(f"[facebook] reel, tentativo {tentativo + 1} non riuscito: {errori[-1]}")
        time.sleep(20)
    else:
        raise RuntimeError("caricamento reel non riuscito: " + " | ".join(errori))
    caption = article.get("social_didascalia", article["titolo"])
    caption += f"\n\n🔗 Leggi l'articolo completo:\n{config.SITE_URL}/articoli/{article['slug']}.html"
    caption += "\n\n" + " ".join(f"#{h}" for h in article.get("hashtag", []))  # nei Reel gli hashtag restano
    r = requests.post(f"{base}/{FB_PAGE_ID}/video_reels", timeout=120, data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": caption, "access_token": tok}).json()
    if "error" in r or not r.get("success", True):
        raise RuntimeError((r.get("error") or {}).get("message") or str(r)[:200])
    _segna(FB_REELS, article["slug"], vid)
    print(f"[facebook] reel pubblicato: {vid}")
    return vid


# ---------------- Telegram ----------------

def post_telegram(item):
    """Foto di copertina + titolo + riassunto + pulsante per leggere l'articolo."""
    import html
    link = f"{config.SITE_URL}/{item.get('url', '')}"
    text = f"<b>{html.escape(item['title'])}</b>"
    if item.get("summary"):
        text += f"\n\n{html.escape(item['summary'])}"
    text += f"\n\n👉 <a href=\"{link}\">Leggi l'articolo completo</a>"
    payload = {"chat_id": TELEGRAM_CHAT, "caption": text[:1024], "parse_mode": "HTML",
               "reply_markup": json.dumps({"inline_keyboard": [[{"text": "📰 Leggi l'articolo", "url": link}]]})}
    photo = (item.get("carousel") or [None])[0]
    files = None
    if photo:
        # si manda il FILE, non il link: col link Telegram mostrava la versione vecchia che aveva in memoria
        # quando una grafica veniva rifatta (e il sito poteva non essere ancora aggiornato)
        local = os.path.join(config.ROOT, photo)
        if os.path.exists(local):
            files = {"photo": (os.path.basename(local), open(local, "rb"), "image/jpeg")}
        else:
            payload["photo"] = f"{config.SITE_URL}/{photo}"
        method = "sendPhoto"
    else:
        payload["text"] = payload.pop("caption")
        method = "sendMessage"
    r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}", data=payload, files=files, timeout=120)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(data.get("description", r.status_code))
    print(f"[telegram] pubblicato sul canale {TELEGRAM_CHAT}")


# ---------------- Instagram ----------------

def _ig(path, method="GET", **params):
    url = f"https://{IG_HOST}/{IG_VERSION}/{path}"
    params["access_token"] = IG_ACCESS_TOKEN
    r = requests.request(method, url, params=params if method == "GET" else None,
                         data=params if method == "POST" else None, timeout=60)
    data = r.json()
    if "error" in data:
        raise RuntimeError(f"Instagram: {data['error'].get('message')}")
    return data


def _ig_publish(**container_params):
    container = _ig(f"{IG_USER_ID}/media", "POST", **container_params)["id"]
    for _ in range(20):  # i video richiedono qualche minuto di elaborazione
        status = _ig(container, fields="status_code").get("status_code")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram: container {status}")
        time.sleep(15)
    return _ig(f"{IG_USER_ID}/media_publish", "POST", creation_id=container)["id"]


IG_REELS = os.path.join(config.ROOT, "data", "ig_reels.json")


def post_reel(article, video_path):
    """Pubblica il video flash (con la musica della redazione) come Reel SOLO nella sezione Reels:
    share_to_feed=false, quindi non compare nella griglia del profilo (regola della redazione).
    Caricamento diretto del file (resumable upload): il video non deve stare sul sito. Una volta sola per notizia."""
    fatti = json.load(open(IG_REELS, encoding="utf-8")) if os.path.exists(IG_REELS) else {}
    if article["slug"] in fatti:
        print("[reel] già pubblicato")
        return fatti[article["slug"]]
    from .video import add_music
    reel = os.path.join(os.path.dirname(video_path), "reel.mp4")
    add_music(video_path, reel)
    caption = article.get("social_didascalia", article["titolo"])
    caption += "\n\nArticolo completo: link in bio" + (f" · {config.SITE_DOMAIN}" if config.SITE_DOMAIN else "")
    caption += "\n\n" + " ".join(f"#{h}" for h in article.get("hashtag", []))
    size = os.path.getsize(reel)
    data = open(reel, "rb").read()
    errori = []
    for tentativo in range(3):  # a volte Instagram rifiuta il caricamento ("ProcessingFailedError"): si riprova da capo
        c = _ig(f"{IG_USER_ID}/media", "POST", media_type="REELS", upload_type="resumable",
                caption=caption, share_to_feed="false")
        uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{IG_VERSION}/{c['id']}"
        print(f"[reel] caricamento ({size // 1024} KB) su {uri.split('/ig-api-upload')[0]}")
        r = requests.post(uri, data=data, timeout=600, headers={
            "Authorization": f"OAuth {IG_ACCESS_TOKEN}", "offset": "0", "file_size": str(size),
            "Content-Type": "application/octet-stream"})
        if r.ok:
            break
        errori.append(f"{r.status_code} {r.text[:160]}")
        print(f"[reel] tentativo {tentativo + 1} non riuscito: {errori[-1]}")
        time.sleep(20)
    else:
        raise RuntimeError("Instagram: caricamento reel non riuscito: " + " | ".join(errori))
    for _ in range(40):  # l'elaborazione del video richiede qualche minuto
        status = _ig(c["id"], fields="status_code").get("status_code")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram: reel {status}")
        time.sleep(15)
    post_id = _ig(f"{IG_USER_ID}/media_publish", "POST", creation_id=c["id"])["id"]
    fatti[article["slug"]] = post_id
    with open(IG_REELS, "w", encoding="utf-8") as f:
        json.dump(fatti, f, indent=0)
    print(f"[reel] pubblicato solo nella sezione Reels: {post_id}")
    return post_id


def post_instagram(item):
    base = config.SITE_URL
    # 1) Carosello nel feed (copertina + slide di testo + slide finale)
    v = int(time.time())  # ?v=: il sito (CDN) non serve una versione vecchia in memoria delle grafiche rifatte
    children = [_ig(f"{IG_USER_ID}/media", "POST", image_url=f"{base}/{s}?v={v}", is_carousel_item="true")["id"]
                for s in item["carousel"]]
    for child in children:  # attende che ogni immagine sia pronta
        for _ in range(10):
            status = _ig(child, fields="status_code").get("status_code")
            if status == "FINISHED":
                break
            if status in ("ERROR", "EXPIRED"):
                raise RuntimeError(f"Instagram: immagine carosello {status}")
            time.sleep(5)
    extra = {}
    if item.get("collaborators"):  # interviste: post in collaborazione, esce anche sul profilo dell'intervistato
        extra["collaborators"] = json.dumps(item["collaborators"][:3])
    try:
        post_id = _ig_publish(media_type="CAROUSEL", children=",".join(children), caption=item["caption"], **extra)
    except RuntimeError as e:
        if not extra:
            raise
        print(f"[instagram] collaborazione non riuscita ({e}): pubblico senza")
        post_id = _ig_publish(media_type="CAROUSEL", children=",".join(children), caption=item["caption"])
    print(f"[instagram] carosello pubblicato: {post_id}")
    # 2) Storia
    story_id = _ig_publish(media_type="STORIES", image_url=f"{base}/{item['story']}")
    print(f"[instagram] storia pubblicata: {story_id}")
    return post_id


# ---------------- TikTok ----------------

def _tiktok_access_token():
    r = requests.post("https://open.tiktokapis.com/v2/oauth/token/", data={
        "client_key": TIKTOK_CLIENT_KEY,
        "client_secret": TIKTOK_CLIENT_SECRET,
        "grant_type": "refresh_token",
        "refresh_token": TIKTOK_REFRESH_TOKEN,
    }, timeout=30)
    data = r.json()
    if "access_token" not in data:
        raise RuntimeError(f"TikTok token: {data}")
    return data["access_token"]


def post_tiktok(item, token):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}
    base = config.SITE_URL
    # Post in modalità foto: le slide del carosello, da sfogliare, con musica automatica
    body = {
        "media_type": "PHOTO",
        "post_mode": "DIRECT_POST",
        "post_info": {
            "title": item["title"][:90],
            "description": item["caption"][:4000],
            "privacy_level": TIKTOK_PRIVACY,
            "auto_add_music": True,
            "brand_content_toggle": False,
            "brand_organic_toggle": False,
        },
        "source_info": {
            "source": "PULL_FROM_URL",
            "photo_images": [f"{base}/{s}" for s in item["carousel"]],
            "photo_cover_index": 0,
        },
    }
    url = "https://open.tiktokapis.com/v2/post/publish/content/init/"
    r = requests.post(url, headers=headers, json=body, timeout=60)
    data = r.json()
    if data.get("error", {}).get("code", "ok") != "ok":
        raise RuntimeError(f"TikTok: {data['error']}")
    print(f"[tiktok] inviato: {data.get('data', {}).get('publish_id')}")
    time.sleep(11)  # limite: 6 richieste al minuto


# ---------------- Kit da pubblicare a mano (finché i social non sono collegati) ----------------

def open_kit(item, missing):
    """Apre una richiesta su GitHub con storia, carosello e didascalia pronti da salvare e pubblicare.
    GitHub manda una notifica (mail e app): da telefono si salvano le immagini e si copia il testo."""
    repo, token = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_TOKEN", "")
    if not (repo and token):
        print("[kit] GITHUB_TOKEN assente: salto")
        return
    raw = f"https://raw.githubusercontent.com/{repo}/{os.getenv('GITHUB_REF_NAME', 'main')}"
    slides = "\n".join(f'<img src="{raw}/{s}" width="300"> ' for s in item["carousel"])
    body = f"""Grafiche pronte per **{' e '.join(missing)}** (non ancora collegati in automatico).

### 1. Storia
<img src="{raw}/{item['story']}" width="300">

Aggiungi lo sticker **Link** con l'indirizzo dell'articolo: {config.SITE_URL}/{item.get('url', '')}

### 2. Carosello ({len(item['carousel'])} immagini, in quest'ordine)
{slides}

### 3. Didascalia da copiare
```
{item['caption']}
```

---
**Come fare dal telefono:** apri questa pagina nell'app GitHub, tieni premuta ogni immagine → *Salva immagine*,
copia la didascalia, pubblica su Instagram e TikTok. Poi chiudi questa richiesta (*Close issue*).
"""
    head = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    r = requests.post(f"https://api.github.com/repos/{repo}/issues", headers=head, timeout=30,
                      json={"title": f"📲 Da pubblicare: {item['title']}"[:250], "body": body, "labels": ["social"]})
    if r.status_code >= 300:
        print(f"[kit] errore {r.status_code}: {r.text[:200]}")
    else:
        print(f"[kit] richiesta aperta: {r.json().get('html_url')}")


def whatsapp_text(item):
    link = f"{config.SITE_URL}/{item.get('url', '')}"
    text = f"*{item['title']}*"
    if item.get("summary"):
        text += f"\n\n{item['summary']}"
    return text + f"\n\n👉 Leggi l'articolo: {link}"


def whatsapp_alert(item):
    """Messaggio privato del bot Telegram alla redazione con il pulsante che apre WhatsApp col testo pronto.
    I canali WhatsApp non si possono pubblicare in automatico: così basta un tocco. Torna True se inviato."""
    from urllib.parse import quote
    import html
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_ADMIN_CHAT):
        print("[whatsapp] TELEGRAM_ADMIN_CHAT assente: uso la richiesta su GitHub")
        return False
    text = whatsapp_text(item)
    # I canali WhatsApp non compaiono tra i destinatari della condivisione: si copia il testo e si apre il canale.
    canale = config.SOCIAL.get("whatsapp", "")
    msg = (f"📰 <b>Nuova notizia per il canale WhatsApp</b>\n\n"
           "1️⃣ <b>Tocca il riquadro qui sotto</b>: si copia tutto (titolo, didascalia e link)\n"
           "2️⃣ Tocca <b>📢 Apri il canale WhatsApp</b>, incolla e invia\n\n"
           f"<pre>{html.escape(text)}</pre>")
    # Il pulsante "copia" di Telegram accetta al massimo 256 caratteri (il testo è più lungo):
    # il riquadro invece si copia intero con un tocco.
    righe = [[{"text": "📢 Apri il canale WhatsApp", "url": canale}]] if canale else []
    payload = {"chat_id": TELEGRAM_ADMIN_CHAT, "text": msg[:4096], "parse_mode": "HTML",
               "reply_markup": json.dumps({"inline_keyboard": righe})}
    r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage", data=payload, timeout=60)
    if not r.json().get("ok"):
        print(f"[whatsapp] avviso Telegram non inviato: {r.json().get('description')}")
        return False
    print("[whatsapp] avviso inviato in privato su Telegram")
    return True


def open_whatsapp(item):
    """Avviso per il canale WhatsApp: in privato sul bot Telegram; se non va, richiesta su GitHub come riserva."""
    from urllib.parse import quote
    if whatsapp_alert(item):
        return
    repo, token = os.getenv("GITHUB_REPOSITORY", ""), os.getenv("GITHUB_TOKEN", "")
    if not (repo and token):
        print("[whatsapp] GITHUB_TOKEN assente: salto")
        return
    text = whatsapp_text(item)
    body = f"""### 👉 [Tocca qui per aprire WhatsApp con il messaggio pronto](https://wa.me/?text={quote(text)})

Si apre WhatsApp con il testo già scritto: scegli il canale **Marocchini d'Italia** e invia.
Se il canale non compare nell'elenco, copia il testo qui sotto, apri il canale e incollalo.

```
{text}
```

Poi chiudi questa richiesta (*Close issue*).
"""
    head = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    r = requests.post(f"https://api.github.com/repos/{repo}/issues", headers=head, timeout=30,
                      json={"title": f"💬 WhatsApp: {item['title']}"[:250], "body": body})
    if r.status_code >= 300:
        print(f"[whatsapp] errore {r.status_code}: {r.text[:200]}")
    else:
        print(f"[whatsapp] messaggio pronto: {r.json().get('html_url')}")


def solo_canali():
    """Pubblicazione di prova con i social in pausa: solo i canali indicati in SOCIAL_SOLO (es. "telegram,whatsapp")."""
    canali = {c.strip() for c in os.getenv("SOCIAL_SOLO", "").split(",") if c.strip()}
    if not os.path.exists(config.NEW_STORIES_FILE):
        print("Nessun estratto nuovo da pubblicare.")
        return
    items = json.load(open(config.NEW_STORIES_FILE, encoding="utf-8"))
    failures = 0
    for item in items:
        print(f"--> {item['title']} (solo: {', '.join(sorted(canali))})")
        if "telegram" in canali:
            try:
                post_telegram(item)
            except Exception as e:
                failures += 1
                print(f"[telegram] errore: {e}")
        if "whatsapp" in canali:
            try:
                open_whatsapp(item)
            except Exception as e:
                failures += 1
                print(f"[whatsapp] errore: {e}")
        if "facebook" in canali:
            try:
                a = _article_for(item)
                if a:
                    post_facebook(a)
            except Exception as e:
                failures += 1
                print(f"[facebook] errore: {e}")
        if "tiktok" in canali:
            try:
                a = _article_for(item)
                if not (a and tiktok_alert(a)):
                    failures += 1
            except Exception as e:
                failures += 1
                print(f"[tiktok] errore: {e}")
    os.remove(config.NEW_STORIES_FILE)
    if failures:
        sys.exit(1)


def main():
    if os.getenv("SOCIAL_SOLO"):
        return solo_canali()
    if not config.social_accesi():
        print("Social in pausa fino al lancio: pubblico solo sul sito (SOCIAL_ATTIVI = False in config.py).")
        if os.path.exists(config.NEW_STORIES_FILE):
            os.remove(config.NEW_STORIES_FILE)
        return
    if not os.path.exists(config.NEW_STORIES_FILE):
        print("Nessun estratto nuovo da pubblicare.")
        return
    with open(config.NEW_STORIES_FILE, encoding="utf-8") as f:
        items = json.load(f)
    if not items:
        print("Nessun estratto nuovo da pubblicare.")
        return

    ig_on = bool(IG_USER_ID and IG_ACCESS_TOKEN)
    tt_on = bool(TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET and TIKTOK_REFRESH_TOKEN)
    if not ig_on:
        print("[instagram] credenziali assenti: salto")
    if not tt_on:
        print("[tiktok] credenziali assenti: salto")

    tg_on = bool(TELEGRAM_BOT_TOKEN)
    if not tg_on:
        print("[telegram] token assente: salto")
    fb_on = bool(FB_PAGE_ID and FB_PAGE_TOKEN)
    if not fb_on:
        print("[facebook] credenziali assenti: salto")

    tt_token = None
    if tt_on:
        try:
            tt_token = _tiktok_access_token()
        except Exception as e:
            print(f"[tiktok] {e}")

    missing = [] if ig_on else ["Instagram"]  # TikTok: video in privato sul bot, si pubblica a mano
    failures = 0
    for item in items:
        print(f"--> {item['title']}")
        if missing:
            try:
                open_kit(item, missing)
            except Exception as e:
                print(f"[kit] errore: {e}")
        if ig_on:
            try:
                post_id = post_instagram(item)
                slug = (item.get("url") or "").removeprefix("articoli/").removesuffix(".html")
                if slug:  # per il riepilogo della domenica (mi piace e commenti)
                    path = os.path.join(config.ROOT, "data", "ig_posts.json")
                    ids = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
                    ids[slug] = post_id
                    with open(path, "w", encoding="utf-8") as f:
                        json.dump(ids, f, indent=0)
            except Exception as e:
                failures += 1
                print(f"[instagram] errore: {e}")
        if tg_on:
            try:
                post_telegram(item)
            except Exception as e:
                failures += 1
                print(f"[telegram] errore: {e}")
        try:
            a = _article_for(item)
            if a and fb_on:
                post_facebook(a)
            # senza collegamento alla Pagina non mando più niente sul bot:
            # Facebook si condivide con un tocco direttamente da Instagram (scelta dell'utente, 1/1/2027)
        except Exception as e:
            failures += 1 if fb_on else 0
            print(f"[facebook] errore: {e}")
        try:
            open_whatsapp(item)
        except Exception as e:
            print(f"[whatsapp] errore: {e}")
        try:
            a = _article_for(item)
            if a:
                tiktok_alert(a, reel=True)
        except Exception as e:
            print(f"[tiktok] video non creato: {e}")
        if tt_token:
            try:
                post_tiktok(item, tt_token)
            except Exception as e:
                failures += 1
                print(f"[tiktok] errore: {e}")

    os.remove(config.NEW_STORIES_FILE)
    if failures:
        sys.exit(1)


def _article_for(item_or_slug):
    articles = json.load(open(config.DATA_FILE, encoding="utf-8"))
    articles.sort(key=lambda a: a.get("created") or a["published"], reverse=True)
    slug = item_or_slug
    if isinstance(item_or_slug, dict):
        slug = (item_or_slug.get("url") or "").removeprefix("articoli/").removesuffix(".html")
    if slug in ("", "ultima"):
        return articles[0] if articles else None
    return next((x for x in articles if x["slug"] == slug), None)


def _foto_video(article):
    """Foto per il video: tutte quelle dell'articolo (come il primo video flash, per dare varietà).
    Se una non va bene, la redazione risponde al messaggio del bot con la foto giusta e il video si rifà."""
    from .photos import load_images
    imgs = [p["image"] for p in load_images(article.get("foto", [])[:4])]
    if not imgs and article.get("cover"):  # foto scadute: copertina salvata nel sito
        try:
            from PIL import Image
            imgs = [Image.open(os.path.join(config.ROOT, article["cover"])).convert("RGB")]
        except OSError:
            pass
    return imgs[:4]


def tiktok_alert(article, reel=False):
    """Crea il video flash (basta una foto) e lo manda in privato alla redazione su Telegram,
    con il testo da copiare. Su TikTok si pubblica a mano dall'app, con la musica di tendenza.
    (1/1/2027: tornati al video, fa più visualizzazioni del carosello.) Torna True se inviato."""
    import html
    from .video import build_video
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_ADMIN_CHAT):
        print("[tiktok] TELEGRAM_ADMIN_CHAT assente: niente video in privato")
        return False
    api = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
    photos = _foto_video(article)
    path = os.path.join(config.SOCIAL_DIR, article["slug"], "video.mp4")
    print(f"[tiktok] creo il video ({len(photos)} foto)...")
    build_video(article, photos, path)
    if reel and config.social_accesi():
        if IG_USER_ID and IG_ACCESS_TOKEN:
            try:
                post_reel(article, path)   # Instagram: stesso video con la musica, solo sezione Reels
            except Exception as e:
                print(f"[reel] non pubblicato: {e}")
        if FB_PAGE_ID and FB_PAGE_TOKEN:
            try:
                from .video import add_music
                rp = os.path.join(os.path.dirname(path), "reel.mp4")
                if not os.path.exists(rp):
                    add_music(path, rp)
                post_facebook_reel(article, rp)   # Facebook: stesso Reel
            except Exception as e:
                print(f"[facebook] reel non pubblicato: {e}")
    with open(path, "rb") as f:
        r = requests.post(f"{api}/sendVideo", timeout=300,
                          data={"chat_id": TELEGRAM_ADMIN_CHAT, "supports_streaming": "true", "width": 1080, "height": 1920,
                                "caption": f"🎬 Video per TikTok: {article['titolo']}"[:1024]},
                          files={"video": ("video.mp4", f, "video/mp4")}).json()
    if not r.get("ok"):
        print(f"[tiktok] video non inviato: {r.get('description')}")
        return False
    titolo = (article.get("tiktok_titolo") or article.get("social_titolo") or article["titolo"]).strip()
    caption = titolo + "\n\n" + article.get("social_didascalia", "")
    caption += "\n\nArticolo completo: link in bio" + (f" · {config.SITE_DOMAIN}" if config.SITE_DOMAIN else "")
    caption += "\n\n" + " ".join(f"#{h}" for h in article.get("hashtag", []))
    msg = ("🎬 <b>Per TikTok</b>\n\n1️⃣ Tieni premuto il video qui sopra → <b>Salva</b>\n"
           "2️⃣ Su TikTok carica il video e scegli un <b>suono di tendenza</b> (volume basso)\n"
           "3️⃣ <b>Tocca il riquadro</b> per copiare la descrizione e incollala\n\n"
           "📷 Vuoi una foto migliore? <b>Rispondi a questo messaggio con la foto</b>: rifaccio il video.\n\n"
           f"<pre>{html.escape(caption[:2100])}</pre>")
    requests.post(f"{api}/sendMessage", timeout=60,
                  data={"chat_id": TELEGRAM_ADMIN_CHAT, "text": msg[:4096], "parse_mode": "HTML"})
    print("[tiktok] video inviato in privato su Telegram")
    # collaboratori (variabile TELEGRAM_COLLAB_CHAT, codici separati da virgola): solo video + descrizione
    for chat in [c.strip() for c in os.getenv("TELEGRAM_COLLAB_CHAT", "").split(",") if c.strip()]:
        try:
            # stesso video già caricato su Telegram (file_id): invio immediato, senza ricaricarlo
            file_id = ((r.get("result") or {}).get("video") or {}).get("file_id")
            rv = requests.post(f"{api}/sendVideo", timeout=120,
                               data={"chat_id": chat, "video": file_id, "supports_streaming": "true",
                                     "caption": f"🎬 Video per TikTok: {article['titolo']}"[:1024]}).json()
            if not rv.get("ok"):
                raise RuntimeError(rv.get("description"))
            requests.post(f"{api}/sendMessage", timeout=60, data={"chat_id": chat, "parse_mode": "HTML", "text": (
                "🎬 <b>Per TikTok</b>: salva il video, caricalo con un suono di tendenza e incolla la descrizione\n\n"
                f"<pre>{html.escape(caption[:2100])}</pre>")[:4096]})
            print("[tiktok] video inviato anche al collaboratore")
        except Exception as e:
            print(f"[tiktok] collaboratore non raggiunto: {e}")
    return True


def facebook_alert(article):
    """Senza collegamento automatico alla Pagina: manda in privato immagine e testo da pubblicare su Facebook."""
    import html
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_ADMIN_CHAT):
        return False
    folder = os.path.join(config.SOCIAL_DIR, article["slug"])
    if not os.path.exists(os.path.join(folder, "facebook.jpg")):
        from .social import build_social
        build_social(article)
    api = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
    with open(os.path.join(folder, "facebook.jpg"), "rb") as f:
        r = requests.post(f"{api}/sendPhoto", data={"chat_id": TELEGRAM_ADMIN_CHAT, "caption": "📘 Immagine per Facebook"},
                          files={"photo": f}, timeout=120).json()
    if not r.get("ok"):
        print(f"[facebook] immagine non inviata: {r.get('description')}")
        return False
    msg = ("📘 <b>Per Facebook</b>\n\n1️⃣ Tieni premuta l'immagine sopra → <b>Salva</b>\n"
           "2️⃣ Sulla Pagina crea un post con la foto\n3️⃣ <b>Tocca il riquadro</b> per copiare il testo e incollalo\n\n"
           f"<pre>{html.escape(facebook_text(article))}</pre>")
    requests.post(f"{api}/sendMessage", timeout=60,
                  data={"chat_id": TELEGRAM_ADMIN_CHAT, "text": msg[:4096], "parse_mode": "HTML"})
    print("[facebook] immagine e testo inviati in privato su Telegram")
    return True


def carosello_alert(article):
    """Manda in privato alla redazione carosello, storia e didascalia Instagram (da pubblicare a mano)."""
    import html
    if not (TELEGRAM_BOT_TOKEN and TELEGRAM_ADMIN_CHAT):
        return False
    folder = os.path.join(config.SOCIAL_DIR, article["slug"])
    if not os.path.exists(os.path.join(folder, "carosello-1.jpg")):
        from .social import build_social
        build_social(article)
    api = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}"
    slides = sorted((f for f in os.listdir(folder) if f.startswith("carosello-") and f.endswith(".jpg")),
                    key=lambda f: int(f.split("-")[1].split(".")[0]))[:10]
    files = {f"f{i}": open(os.path.join(folder, f), "rb") for i, f in enumerate(slides)}
    media = [{"type": "photo", "media": f"attach://f{i}"} for i in range(len(slides))]
    media[0]["caption"] = f"📸 Carosello Instagram: {article['titolo']}"[:1024]
    r = requests.post(f"{api}/sendMediaGroup", data={"chat_id": TELEGRAM_ADMIN_CHAT, "media": json.dumps(media)},
                      files=files, timeout=120).json()
    for f in files.values():
        f.close()
    if not r.get("ok"):
        print(f"[carosello] non inviato: {r.get('description')}")
        return False
    with open(os.path.join(folder, "storia.jpg"), "rb") as f:
        requests.post(f"{api}/sendPhoto", data={"chat_id": TELEGRAM_ADMIN_CHAT, "caption": "📱 Storia Instagram"},
                      files={"photo": f}, timeout=120)
    cap_path = os.path.join(folder, "didascalia.txt")
    caption = open(cap_path, encoding="utf-8").read() if os.path.exists(cap_path) else article.get("social_didascalia", "")
    msg = ("📸 <b>Per Instagram</b>\n\n1️⃣ Salva le foto del carosello e la storia\n"
           "2️⃣ <b>Tocca il riquadro</b> per copiare la didascalia del carosello\n\n"
           f"<pre>{html.escape(caption)}</pre>")
    requests.post(f"{api}/sendMessage", timeout=60,
                  data={"chat_id": TELEGRAM_ADMIN_CHAT, "text": msg[:4096], "parse_mode": "HTML"})
    print("[carosello] inviato in privato su Telegram")
    return True


def avviso_articolo(slug="ultima", canali=("whatsapp", "tiktok")):
    """Manda in privato gli avvisi (WhatsApp e/o carosello TikTok) per un articolo già pubblicato."""
    a = _article_for(slug)
    if not a:
        sys.exit(f"[avviso] articolo non trovato: {slug}")
    item = {"title": a["titolo"], "summary": a.get("sommario", ""), "url": f"articoli/{a['slug']}.html"}
    print(f"--> {item['title']} ({', '.join(canali)})")
    ok = True
    if "carosello" in canali:
        ok = carosello_alert(a) and ok
    if "facebook" in canali:
        ok = facebook_alert(a) and ok
    if "whatsapp" in canali:
        ok = whatsapp_alert(item) and ok
    if "tiktok" in canali:
        ok = tiktok_alert(a) and ok
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    if "--avviso" in sys.argv:
        args = sys.argv[sys.argv.index("--avviso") + 1:]
        canali = tuple(c for c in (args[1] if len(args) > 1 else "whatsapp,tiktok").split(",") if c) or ("whatsapp", "tiktok")
        avviso_articolo(args[0] if args else "ultima", canali)
    else:
        main()
