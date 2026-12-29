"""Testo completo di una notizia: per i link di Google News risale all'articolo originale e lo legge."""
import html
import json
import re
from urllib.parse import quote, urlparse

import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}
CONSENT = {"SOCS": "CAISHAgBEhJnd3NfMjAyMzA4MTAtMF9SQzIaAmVuIAEaBgiAo_CmBg", "CONSENT": "YES+"}
JUNK = re.compile(r"cookie|whatsapp|iscriversi|newsletter|abbonati|pubblicit|immagine illustrativa|generata con ia", re.I)


def original_url(url: str) -> str:
    """Link news.google.com/rss/articles/... → indirizzo dell'articolo sulla testata (o "" se non riesce)."""
    if "news.google.com" not in url:
        return url
    aid = urlparse(url).path.rstrip("/").split("/")[-1]
    page = requests.get(f"https://news.google.com/rss/articles/{aid}", headers=UA, cookies=CONSENT, timeout=20).text
    sg = re.search(r'data-n-a-sg="([^"]+)"', page)
    ts = re.search(r'data-n-a-ts="([^"]+)"', page)
    if not (sg and ts):
        return ""
    inner = (f'["garturlreq",[["X","X",["X","X"],null,null,1,1,"US:en",null,1,null,null,null,null,null,0,1],'
             f'"X","X",1,[1,1,1],1,1,null,0,0,null,0],"{aid}",{ts.group(1)},"{sg.group(1)}"]')
    resp = requests.post("https://news.google.com/_/DotsSplashUi/data/batchexecute", timeout=20,
                         headers={**UA, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"},
                         data="f.req=" + quote(json.dumps([[["Fbv4je", inner, None, "generic"]]])))
    data = json.loads(resp.text.split("\n\n")[1])[:-2]
    return json.loads(data[0][2])[1]


def page_text(url: str) -> str:
    """Paragrafi dell'articolo (senza cookie, newsletter, pubblicità)."""
    resp = requests.get(url, headers=UA, timeout=25)
    if not resp.ok:
        return ""
    paras = [html.unescape(re.sub(r"<[^>]+>", "", p)).strip()
             for p in re.findall(r"<p[^>]*>(.*?)</p>", resp.text, re.S)]
    return "\n".join(p for p in paras if len(p) > 60 and not JUNK.search(p))[:6000]


def enrich(item: dict) -> bool:
    """Se la notizia ha solo il titolo, prova a leggere l'articolo originale. True se ora ha il testo."""
    try:
        url = original_url(item["source_url"])
        if not url:
            return False
        body = page_text(url)
    except Exception as e:
        print(f"[testo] non letto ({e.__class__.__name__}): {item['source_title'][:60]}")
        return False
    if len(body) < 400:
        return False
    item["original_url"] = url
    item["text"] = ("[Testo estratto dalla pagina: usa SOLO i paragrafi che riguardano la notizia del titolo; "
                    "ignora le frasi su altre notizie]\n" + body)
    item["kind"] = "article"
    print(f"[testo] letto dall'originale ({len(body)} caratteri): {urlparse(url).netloc}")
    return True
