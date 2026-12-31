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
    raw = requests.get(f"https://{IG_HOST}/{IG_VERSION}/debug_token",
                       params={"input_token": token, "access_token": token}, timeout=30).json()
    if "error" in raw:
        print("[scadenza chiave] debug_token:", raw["error"].get("message"))
    info = requests.get(f"https://{IG_HOST}/oauth/access_token_info", params={"access_token": token}, timeout=30).json()
    if "error" in info:
        print("[scadenza chiave] access_token_info:", info["error"].get("message"))
    else:
        print("[scadenza chiave] access_token_info:", {k: v for k, v in info.items() if k != "access_token"})
    tipo = requests.get(f"https://{IG_HOST}/{IG_VERSION}/me", params={"access_token": token, "fields": "id,name"}, timeout=30).json()
    print("[tipo chiave] intestata a:", tipo.get("name") or tipo.get("error", {}).get("message"))
    dexp = d.get("data_access_expires_at")
    if dexp:
        print(f"[accesso ai dati] fino al {_dt.datetime.fromtimestamp(dexp).date()}")
import os as _os
fb_page, fb_token = _os.getenv("FB_PAGE_ID", "").strip(), _os.getenv("FB_PAGE_TOKEN", "").strip()
if fb_page and fb_token:
    fb = f"https://graph.facebook.com/{IG_VERSION}"
    d = requests.get(f"{fb}/{fb_page}", params={"fields": "name", "access_token": fb_token}, timeout=30).json()
    if "error" in d:
        ok = False
        print("[facebook] pagina: ERRORE", d["error"].get("message"))
    else:
        print("[facebook] pagina: OK", d.get("name"))
        pt = requests.get(f"{fb}/{fb_page}", params={"fields": "access_token", "access_token": fb_token}, timeout=30).json()
        fb_token = pt.get("access_token") or fb_token
        # prova di pubblicazione NASCOSTA (published=false), cancellata subito: sulla Pagina non compare nulla
        r = requests.post(f"{fb}/{fb_page}/photos", timeout=60, data={
            "url": "https://marocchiniditalia.it/static/logo.png", "published": "false",
            "message": "prova automatica", "access_token": fb_token}).json()
        if "error" in r:
            ok = False
            print("[facebook] permesso di pubblicare: ERRORE", r["error"].get("message"))
        else:
            requests.delete(f"{fb}/{r['id']}", params={"access_token": fb_token}, timeout=30)
            print("[facebook] permesso di pubblicare: OK (prova nascosta creata e cancellata)")
else:
    print("[facebook] FB_PAGE_ID / FB_PAGE_TOKEN non impostati: provo con la chiave di Instagram")
    fb = f"https://graph.facebook.com/{IG_VERSION}"
    acc = requests.get(f"{fb}/me/accounts", params={"fields": "id,name,access_token,tasks", "access_token": token}, timeout=30).json()
    if "error" in acc:
        print("[facebook] pagine: ERRORE", acc["error"].get("message"))
    else:
        pages = acc.get("data", [])
        print("[facebook] pagine viste dalla chiave:", [(p.get("name"), p.get("tasks")) for p in pages])
        for pg in pages:
            r = requests.post(f"{fb}/{pg['id']}/photos", timeout=60, data={
                "url": "https://marocchiniditalia.it/static/logo.png", "published": "false",
                "message": "prova automatica", "access_token": pg.get("access_token") or token}).json()
            if "error" in r:
                print(f"[facebook] prova su {pg.get('name')}: ERRORE", r["error"].get("message"))
            else:
                requests.delete(f"{fb}/{r['id']}", params={"access_token": pg.get("access_token") or token}, timeout=30)
                print(f"[facebook] prova su {pg.get('name')}: OK, si può pubblicare (prova nascosta creata e cancellata)")
sys.exit(0 if ok else 1)
