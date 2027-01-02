"""Notizie URGENTI (richiesta della redazione, 2/1/2027): attacco USA-Israele contro l'Iran.
La notizia dell'attacco in sé NON si pubblica (non è di nostro interesse). Se invece compare una
reazione del Marocco (condanna, dichiarazione di un politico marocchino, marocchini coinvolti,
effetti sul Marocco...), va pubblicata SUBITO, senza aspettare la prossima pubblicazione.

Gira ogni ora con la raccolta (gratis, senza AI): cerca tra le notizie raccolte quelle che parlano
di Iran E di Marocco. Se ne trova una nuova, la mette in coda e stampa URGENTE=1: il workflow fa
partire subito una pubblicazione dedicata (python -m magazine.run --urgente), dove Claude controlla
che ci sia davvero un legame con il Marocco prima di scrivere."""
import json
import os
import re
from datetime import datetime, timezone

from . import config

IRAN = re.compile(r"\biran|t[ée]h[ée]ran|إيران|طهران", re.I)
MAROCCO = re.compile(r"\bmaroc|morocc|marocc|\brabat\b|bourita|akhannouch|mohammed vi|المغرب|المملكة المغربية", re.I)
CODA = os.path.join(config.ROOT, "data", "urgenti.json")
MAX_AL_GIORNO = 3   # tetto di sicurezza sui costi


def _load():
    return json.load(open(CODA, encoding="utf-8")) if os.path.exists(CODA) else {"visti": [], "coda": [], "giorni": {}}


def trova():
    c = json.load(open(os.path.join(config.ROOT, "data", "candidates.json"), encoding="utf-8"))
    st = _load()
    oggi = datetime.now(timezone.utc).date().isoformat()
    if st["giorni"].get(oggi, 0) >= MAX_AL_GIORNO:
        print(f"[urgente] già {MAX_AL_GIORNO} notizie urgenti oggi: mi fermo")
        return
    nuovi = []
    for x in c:
        # il titolo senza il nome del giornale in fondo ("... - Maroc Hebdo" non vuol dire reazione del Marocco)
        titolo = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", x["source_title"])
        inizio = x.get("text", "")[:600] if x.get("kind") == "full" else ""   # Hespress: anche l'inizio del testo
        testo = f"{titolo} {inizio}"
        if x["source_url"] in st["visti"] or not IRAN.search(testo) or not MAROCCO.search(testo):
            continue
        st["visti"].append(x["source_url"])
        nuovi.append(x["source_url"])
        print(f"::notice::[urgente] Iran + Marocco: {x['source_name']} | {x['source_title'][:120]}")
    if nuovi:
        st["coda"] = nuovi[:2]
        st["giorni"][oggi] = st["giorni"].get(oggi, 0) + 1
        print("URGENTE=1")
    else:
        print("[urgente] nessuna reazione marocchina sull'Iran tra le notizie raccolte")
    st["visti"] = st["visti"][-500:]
    with open(CODA, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=0)


def prendi_coda():
    st = _load()
    coda, st["coda"] = st["coda"], []
    with open(CODA, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=0)
    return set(coda)


if __name__ == "__main__":
    trova()
