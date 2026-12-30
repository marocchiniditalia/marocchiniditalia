"""Verifica le credenziali Instagram senza pubblicare nulla (non stampa mai il token)."""
import os
import sys

import requests

from .publish_social import IG_HOST, IG_VERSION, IG_USER_ID as uid, IG_ACCESS_TOKEN as token

_print = print
def print(*a):  # ogni riga diventa anche un'annotazione visibile nel riepilogo di GitHub Actions
    _print("::notice::" + " ".join(str(x) for x in a))

print(f"Token: tipo {token[:3]!r}, lunghezza {len(token)} | Host scelto: {IG_HOST} | versione {IG_VERSION}")
if not (uid and token):
    sys.exit("Credenziali mancanti")
ok = True
def get(path, **p):
    global ok
    d = requests.get(f"https://{IG_HOST}/{IG_VERSION}/{path}", params={**p, "access_token": token}, timeout=30).json()
    if "error" in d:
        ok = False
        return "ERRORE: " + str(d["error"].get("message"))
    return f"OK {d}"
print("[account]", get(uid, fields="username,name"))
print("[permesso pubblicazione]", get(f"{uid}/content_publishing_limit", fields="quota_usage,config"))
if token.startswith("EAA"):
    print("[permessi del token]", get("me/permissions"))
    # scadenza della chiave: 0 = non scade mai
    d = requests.get(f"https://{IG_HOST}/{IG_VERSION}/debug_token",
                     params={"input_token": token, "access_token": token}, timeout=30).json().get("data", {})
    import datetime as _dt
    exp = d.get("expires_at")
    if exp is None:
        print("[scadenza chiave] non leggibile:", {k: d.get(k) for k in ("type", "is_valid")})
    elif exp == 0:
        print("[scadenza chiave] OK: non scade mai", f"(tipo {d.get('type')})")
    else:
        giorni = (_dt.datetime.fromtimestamp(exp, _dt.timezone.utc) - _dt.datetime.now(_dt.timezone.utc)).days
        print(f"[scadenza chiave] scade il {_dt.datetime.fromtimestamp(exp).date()} (tra {giorni} giorni), tipo {d.get('type')}")
    dexp = d.get("data_access_expires_at")
    if dexp:
        print(f"[accesso ai dati] fino al {_dt.datetime.fromtimestamp(dexp).date()}")
sys.exit(0 if ok else 1)
