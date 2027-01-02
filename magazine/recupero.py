"""Recupero delle pubblicazioni saltate.

GitHub a volte avvia gli orari automatici con molto ritardo o li salta del tutto.
La raccolta oraria chiama questo controllo: se una pubblicazione del giorno non è uscita,
stampa RECUPERA=1 e il workflow la fa partire. Ogni orario si recupera una volta sola.
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone

from . import config

MARKER = os.path.join(config.ROOT, "data", "recuperi.json")
WORKFLOW = os.path.join(config.ROOT, ".github", "workflows", "aggiorna.yml")
ATTESA = timedelta(minutes=100)  # oltre i ritardi normali di GitHub (finora al massimo ~50 min)
FINESTRA = timedelta(hours=4)    # dopo, si lascia stare: arriva la pubblicazione successiva


def orari_pubblicazione():
    """Orari attivi (UTC) letti da aggiorna.yml: tutti i cron tranne quello orario della raccolta."""
    testo = open(WORKFLOW, encoding="utf-8").read()
    orari = []
    for minuto, ora in re.findall(r'(?m)^\s*- cron: "(\d+) (\d+) \* \* \*"', testo):
        orari.append((int(ora), int(minuto)))
    return orari


def main():
    adesso = datetime.now(timezone.utc)
    articoli = json.load(open(config.DATA_FILE, encoding="utf-8")) if os.path.exists(config.DATA_FILE) else []
    creati = [datetime.fromisoformat(a["created"]) for a in articoli if a.get("created") and not a.get("urgente")]
    fatti = json.load(open(MARKER, encoding="utf-8")) if os.path.exists(MARKER) else []
    for ora, minuto in orari_pubblicazione():
        orario = adesso.replace(hour=ora, minute=minuto, second=0, microsecond=0)
        if not (orario + ATTESA <= adesso <= orario + FINESTRA):
            continue
        chiave = orario.strftime("%Y-%m-%d %H:%M")
        if orario < datetime.fromisoformat(config.LANCIO_UTC):
            continue  # gli orari prima del lancio non si recuperano
        uscito = any(c >= orario - timedelta(minutes=30) for c in creati)
        if uscito or chiave in fatti:
            continue
        print(f"[recupero] la pubblicazione delle {chiave} UTC non è uscita: la faccio partire")
        fatti.append(chiave)
        json.dump(fatti[-60:], open(MARKER, "w", encoding="utf-8"), indent=0)
        print("RECUPERA=1")
        return
    print("[recupero] nessuna pubblicazione da recuperare")


if __name__ == "__main__":
    main()
