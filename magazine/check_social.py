"""Verifica le credenziali Instagram senza pubblicare nulla (non stampa mai il token)."""
import os
import sys

import requests

from .publish_social import IG_HOST, IG_VERSION

_print = print
def print(*a):  # ogni riga diventa anche un'annotazione visibile nel riepilogo di GitHub Actions
    _print("::notice::" + " ".join(str(x) for x in a))

uid, token = os.getenv("IG_USER_ID", "").strip(), os.getenv("IG_ACCESS_TOKEN", "").strip()
print(f"IG_USER_ID presente: {bool(uid)} | IG_ACCESS_TOKEN presente: {bool(token)} (lunghezza {len(token)})")
import re as _re
raw = os.getenv("IG_ACCESS_TOKEN", "")
print(f"Formato token: inizia con {token[:3]!r} | spazi o a capo dentro: {bool(_re.search(r'\\s', token))} | "
      f"caratteri strani: {bool(_re.search(r'[^A-Za-z0-9_\\-]', token))} | virgolette: {chr(34) in raw or chr(39) in raw}")
for host in ("graph.facebook.com",):
    d = requests.get(f"https://{host}/me", params={"access_token": token}, timeout=30).json()
    print(f"[prova {host}]", "ERRORE: " + d["error"].get("message") if "error" in d else f"OK {d}")
print(f"Host: {IG_HOST} | versione API: {IG_VERSION}")
if not (uid and token):
    sys.exit("Credenziali mancanti")
ok = True
for label, url in (("me", f"https://{IG_HOST}/{IG_VERSION}/me"), ("me senza versione", f"https://{IG_HOST}/me")):
    r = requests.get(url, params={"fields": "user_id,username,account_type", "access_token": token}, timeout=30)
    d = r.json()
    if "error" in d:
        ok = False
        print(f"[{label}] ERRORE: {d['error'].get('message')} (codice {d['error'].get('code')})")
    else:
        print(f"[{label}] OK: utente @{d.get('username')} | tipo {d.get('account_type')} | user_id {d.get('user_id')}")
        if str(d.get("user_id")) != uid:
            print(f"   ATTENZIONE: IG_USER_ID nei secret non coincide con user_id del token")
r = requests.get(f"https://{IG_HOST}/{IG_VERSION}/{uid}/content_publishing_limit",
                 params={"fields": "quota_usage,config", "access_token": token}, timeout=30).json()
print("[permesso pubblicazione]", "ERRORE: " + r["error"].get("message") if "error" in r else f"OK {r.get('data')}")
sys.exit(0 if ok and "error" not in r else 1)
