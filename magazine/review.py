"""Conferma delle bozze tramite GitHub Issues.

    python -m magazine.review open     # apre una richiesta di conferma per ogni nuova bozza
    python -m magazine.review decide   # legge la risposta: "pubblica" (con foto allegata opzionale) o "scarta"

Variabili fornite da GitHub Actions: GITHUB_TOKEN, GITHUB_REPOSITORY, GITHUB_REF_NAME,
ISSUE_NUMBER, ISSUE_BODY, COMMENT_BODY.
"""
import json
import os
import re
import shutil
import sys

import requests

from . import config

API = "https://api.github.com"
REPO = os.getenv("GITHUB_REPOSITORY", "")
BRANCH = os.getenv("GITHUB_REF_NAME", "main")
HEAD = {"Authorization": f"Bearer {os.getenv('GITHUB_TOKEN', '')}", "Accept": "application/vnd.github+json"}
MARKER = "<!-- bozza:{} -->"


def _load(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def _save(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def _issue_body(a):
    raw = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/bozze/{a['slug']}"
    foto = a.get("foto") or []
    crediti = foto[0]["credit"] if foto else "nessuna foto trovata"
    slides = " ".join(f'<img src="{raw}/carosello-{i}.jpg" width="160">' for i in range(1, 6))
    testo = "\n\n".join(a["paragrafi"])
    return f"""## {a['titolo']}

**{a['sommario']}**

Fonte: [{a['source_name']} – {a['source_title']}]({a['source_url']})
Foto attuale: {crediti}

### Anteprima
<img src="{raw}/storia.jpg" width="220"> {slides}

### Testo dell'articolo
{testo}

---
### Cosa fare
- Rispondi **pubblica** → esce su sito, Instagram e TikTok così com'è.
- Rispondi **pubblica** e **allega una foto** (trascinala nel commento) → la uso al posto di quella attuale.
  Usa solo foto tue o che hai il diritto di usare.
- Rispondi **scarta** → la bozza viene eliminata.

{MARKER.format(a['slug'])}
"""


def open_requests():
    slugs = _load(config.NEW_DRAFTS_FILE, [])
    drafts = {d["slug"]: d for d in _load(config.DRAFTS_FILE, [])}
    # bozze che hanno già una richiesta aperta: non la riapriamo
    r = requests.get(f"{API}/repos/{REPO}/issues", headers=HEAD, timeout=30,
                     params={"labels": "bozza", "state": "open", "per_page": 100})
    already = set(re.findall(r"<!-- bozza:([\w-]+) -->", " ".join(i.get("body") or "" for i in r.json()))) \
        if r.ok else set()
    for slug in dict.fromkeys(slugs):
        a = drafts.get(slug)
        if not a or slug in already:
            continue
        r = requests.post(f"{API}/repos/{REPO}/issues", headers=HEAD, timeout=30, json={
            "title": f"[Da confermare] {a['titolo']}", "body": _issue_body(a), "labels": ["bozza"]})
        r.raise_for_status()
        print(f"[conferma] richiesta aperta: #{r.json()['number']} {a['titolo']}")
    if os.path.exists(config.NEW_DRAFTS_FILE):
        os.remove(config.NEW_DRAFTS_FILE)


def _comment_and_close(number, text):
    requests.post(f"{API}/repos/{REPO}/issues/{number}/comments", headers=HEAD, json={"body": text}, timeout=30)
    requests.patch(f"{API}/repos/{REPO}/issues/{number}", headers=HEAD, json={"state": "closed"}, timeout=30)


def decide():
    number = os.environ["ISSUE_NUMBER"]
    m = re.search(r"<!-- bozza:([\w-]+) -->", os.getenv("ISSUE_BODY", ""))
    comment = os.getenv("COMMENT_BODY", "").strip()
    command = comment.split()[0].lower().strip("*.!,") if comment else ""
    if not m or command not in ("pubblica", "scarta"):
        print("Nessun comando riconosciuto.")
        return
    slug = m.group(1)
    drafts = _load(config.DRAFTS_FILE, [])
    article = next((d for d in drafts if d["slug"] == slug), None)
    if not article:
        _comment_and_close(number, "Bozza non trovata (forse già gestita).")
        return
    remaining = [d for d in drafts if d["slug"] != slug]

    if command == "scarta":
        _save(config.DRAFTS_FILE, remaining)
        shutil.rmtree(os.path.join(config.DRAFTS_DIR, slug), ignore_errors=True)
        _comment_and_close(number, "🗑️ Bozza scartata.")
        return

    # pubblica: se c'è una foto allegata, la mette al primo posto
    att = re.search(r"https://github\.com/user-attachments/assets/[\w-]+", comment)
    if att:
        article["foto"] = [{"url": att.group(0), "credit": config.SITE_NAME}] + (article.get("foto") or [])[:3]
        print("[conferma] uso la foto allegata")
    from .run import publish
    archive = _load(config.DATA_FILE, [])
    publish([article], archive)
    _save(config.DRAFTS_FILE, remaining)
    shutil.rmtree(os.path.join(config.DRAFTS_DIR, slug), ignore_errors=True)
    url = f"{config.SITE_URL}/articoli/{slug}.html"
    social = [n for n, on in (("Instagram", os.getenv("IG_ACCESS_TOKEN")),
                               ("TikTok", os.getenv("TIKTOK_REFRESH_TOKEN"))) if on]
    extra = f"\nIn uscita anche su {' e '.join(social)}." if social else "\n(Social non ancora collegati: solo sito.)"
    _comment_and_close(number, f"✅ Pubblicato: {url}{extra}")


if __name__ == "__main__":
    {"open": open_requests, "decide": decide}[sys.argv[1]]()
