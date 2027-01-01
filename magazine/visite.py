"""Riepilogo giornaliero delle visite al sito (Cloudflare Web Analytics) mandato in privato sul bot Telegram.

Non usa l'AI: nessun costo di API. Legge i dati dall'API gratuita di Cloudflare (GraphQL).
Serve un secret CF_API_TOKEN (permesso "Account Analytics: Read") e CF_ACCOUNT_ID.
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from html import escape
from zoneinfo import ZoneInfo

import requests

from . import config

CF_API_TOKEN = os.getenv("CF_API_TOKEN", "").strip()
CF_ACCOUNT_ID = os.getenv("CF_ACCOUNT_ID", "").strip()
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_ADMIN_CHAT = os.getenv("TELEGRAM_ADMIN_CHAT", "").strip()
HOST = "marocchiniditalia.it"
ROMA = ZoneInfo("Europe/Rome")
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]

QUERY = """
query($account: string!, $filter: AccountRumPageloadEventsAdaptiveGroupsFilter_InputObject!) {
  viewer { accounts(filter: {accountTag: $account}) {
    totale: rumPageloadEventsAdaptiveGroups(filter: $filter, limit: 1) { count sum { visits } }
    pagine: rumPageloadEventsAdaptiveGroups(filter: $filter, limit: 60, orderBy: [count_DESC]) { count dimensions { requestPath } }
    provenienza: rumPageloadEventsAdaptiveGroups(filter: $filter, limit: 15, orderBy: [sum_visits_DESC]) { sum { visits } dimensions { refererHost } }
    paesi: rumPageloadEventsAdaptiveGroups(filter: $filter, limit: 5, orderBy: [sum_visits_DESC]) { sum { visits } dimensions { countryName } }
    dispositivi: rumPageloadEventsAdaptiveGroups(filter: $filter, limit: 5, orderBy: [sum_visits_DESC]) { sum { visits } dimensions { deviceType } }
  } }
}"""


def _query(inizio, fine, con_host=True):
    parti = [{"datetime_geq": inizio.isoformat().replace("+00:00", "Z"),
              "datetime_lt": fine.isoformat().replace("+00:00", "Z")}, {"bot": 0}]
    if con_host:
        parti.append({"requestHost": HOST})
    r = requests.post("https://api.cloudflare.com/client/v4/graphql", timeout=60,
                      headers={"Authorization": f"Bearer {CF_API_TOKEN}"},
                      json={"query": QUERY, "variables": {"account": CF_ACCOUNT_ID, "filter": {"AND": parti}}})
    data = r.json()
    if data.get("errors"):
        if con_host:  # se il campo dell'host non è accettato, riprovo senza (c'è un solo sito nell'account)
            return _query(inizio, fine, con_host=False)
        raise RuntimeError("Cloudflare: " + "; ".join(e.get("message", "") for e in data["errors"]))
    acc = (data.get("data") or {}).get("viewer", {}).get("accounts") or []
    if not acc:
        raise RuntimeError("Cloudflare: account non trovato (controlla CF_ACCOUNT_ID)")
    return acc[0]


def _giorno(giorno):
    """Dati di un giorno intero, ora italiana."""
    inizio = datetime(giorno.year, giorno.month, giorno.day, tzinfo=ROMA).astimezone(timezone.utc)
    return _query(inizio, inizio + timedelta(days=1))


def _tot(d):
    t = (d.get("totale") or [{}])
    t = t[0] if t else {}
    return (t.get("sum") or {}).get("visits", 0) or 0, t.get("count", 0) or 0


def _titoli():
    art = json.load(open(config.DATA_FILE, encoding="utf-8")) if os.path.exists(config.DATA_FILE) else []
    return {a["slug"]: a.get("social_titolo") or a["titolo"] for a in art if a.get("slug")}


def _nome_pagina(path, titoli):
    p = (path or "/").split("?")[0]
    arabo = p.startswith("/ar/") or p == "/ar"
    p = p[3:] if arabo else p
    if p in ("", "/", "/index.html"):
        nome = "Home"
    elif p.startswith("/articoli/"):
        slug = p[len("/articoli/"):].removesuffix(".html").strip("/")
        nome = titoli.get(slug)
        if not nome:
            return None, arabo
    else:
        return None, arabo  # pagine di servizio (privacy, categorie...)
    return nome, arabo


def _fonte(host):
    h = (host or "").lower().removeprefix("www.")
    if not h or h == HOST:
        return "Diretto / app"
    for chiave, nome in (("instagram", "Instagram"), ("facebook", "Facebook"), ("fb.", "Facebook"), ("google", "Google"),
                         ("t.me", "Telegram"), ("telegram", "Telegram"), ("whatsapp", "WhatsApp"), ("wa.me", "WhatsApp"),
                         ("tiktok", "TikTok"), ("t.co", "X"), ("twitter", "X"), ("x.com", "X"), ("bing", "Bing")):
        if chiave in h:
            return nome
    return h


def _bandiera(codice):
    c = (codice or "").upper()
    if len(c) == 2 and c.isalpha():
        return "".join(chr(0x1F1E6 + ord(x) - 65) for x in c)
    return escape(codice or "?")


def riepilogo(giorno):
    oggi = _giorno(giorno)
    prima = _giorno(giorno - timedelta(days=1))
    visite, pagine = _tot(oggi)
    visite_prima, _ = _tot(prima)
    titoli = _titoli()

    oggi_it = datetime.now(ROMA).date()
    quando = "di oggi" if giorno == oggi_it else ("di ieri" if giorno == oggi_it - timedelta(days=1) else "del")
    righe = [f"📊 <b>Visite al sito {quando}</b>, {GIORNI[giorno.weekday()]} {giorno.day} {MESI[giorno.month - 1]}", ""]
    conf = ""
    if visite_prima:
        diff = round((visite - visite_prima) * 100 / visite_prima)
        conf = f" ({'▲' if diff >= 0 else '▼'} {abs(diff)}% rispetto al giorno prima)"
    righe.append(f"👥 Visite: <b>{visite}</b>{conf}")
    righe.append(f"📄 Pagine lette: <b>{pagine}</b>")

    # articoli più letti (italiano + arabo sommati)
    per_articolo, arabe = {}, 0
    for g in oggi.get("pagine") or []:
        nome, arabo = _nome_pagina(g["dimensions"]["requestPath"], titoli)
        if arabo:
            arabe += g["count"]
        if nome and nome != "Home":
            per_articolo[nome] = per_articolo.get(nome, 0) + g["count"]
    top = sorted(per_articolo.items(), key=lambda x: -x[1])[:5]
    if top:
        righe += ["", "🔥 <b>Articoli più letti</b>"]
        righe += [f"{i}. {escape(n)} — <b>{c}</b>" for i, (n, c) in enumerate(top, 1)]

    fonti = {}
    for g in oggi.get("provenienza") or []:
        f = _fonte(g["dimensions"]["refererHost"])
        fonti[f] = fonti.get(f, 0) + (g["sum"] or {}).get("visits", 0)
    fonti = [f"{escape(n)} {c}" for n, c in sorted(fonti.items(), key=lambda x: -x[1]) if c][:5]
    if fonti:
        righe += ["", "🔗 <b>Da dove arrivano</b> (visite)", " · ".join(fonti)]

    paesi = [f"{_bandiera(g['dimensions']['countryName'])} {(g['sum'] or {}).get('visits', 0)}"
             for g in oggi.get("paesi") or [] if (g["sum"] or {}).get("visits")][:3]
    if paesi:
        righe += ["", "🌍 " + " · ".join(paesi)]
    disp = {g["dimensions"]["deviceType"]: (g["sum"] or {}).get("visits", 0) for g in oggi.get("dispositivi") or []}
    tot_d = sum(disp.values())
    if tot_d:
        tel = round(disp.get("mobile", 0) * 100 / tot_d)
        righe.append(f"📱 Da telefono: {tel}%")
    if pagine:
        righe.append(f"🇲🇦 Pagine lette in arabo: {round(arabe * 100 / pagine)}%")
    if not visite:
        righe += ["", "Nessuna visita registrata."]
    return "\n".join(righe)


def main():
    if not (CF_API_TOKEN and CF_ACCOUNT_ID):
        print("[visite] CF_API_TOKEN o CF_ACCOUNT_ID assenti: niente riepilogo")
        return
    ieri = datetime.now(ROMA).date() - timedelta(days=1)
    if len(sys.argv) > 1:  # prova a mano: python -m magazine.visite 2027-01-01
        ieri = datetime.strptime(sys.argv[1], "%Y-%m-%d").date()
    testo = riepilogo(ieri)
    print(testo)
    print("::notice::Riepilogo visite pronto (" + str(len(testo)) + " caratteri)")
    import re as _re
    print("::notice::" + _re.sub(r"<[^>]+>", "", testo).replace("\n", " | "))
    if TELEGRAM_BOT_TOKEN and TELEGRAM_ADMIN_CHAT:
        r = requests.post(f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage", timeout=60,
                          data={"chat_id": TELEGRAM_ADMIN_CHAT, "text": testo[:4096], "parse_mode": "HTML",
                                "disable_web_page_preview": "true"})
        r.raise_for_status()
        print("[visite] inviato sul bot")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # messaggio leggibile anche dal riepilogo del lavoro su GitHub
        print(f"::error::{str(e)[:300]}")
        raise
