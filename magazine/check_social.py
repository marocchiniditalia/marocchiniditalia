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
sys.exit(0 if ok else 1)
