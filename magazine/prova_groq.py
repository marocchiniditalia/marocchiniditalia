"""PROVA (non pubblica niente): riscrive con Groq alcune notizie già uscite e le confronta con quelle di Claude.

Per ogni notizia rilegge la fonte originale, usa le STESSE istruzioni della redazione (rewrite.SYSTEM, SCHEMA)
e la stessa traduzione araba, poi scrive il confronto in prove/groq.md e lo manda in privato sul bot.
Serve il secret GROQ_API_KEY. Avviato dal workflow prova-groq.yml.
"""
import html
import json
import os
import time

import requests

from . import config
from .fulltext import page_text
from .rewrite import SCHEMA, SYSTEM, TRANSLATE_AR_SCHEMA, TRANSLATE_AR_SYSTEM

KEY = os.getenv("GROQ_API_KEY", "").strip()
MODEL = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-120b"
URL = "https://api.groq.com/openai/v1/chat/completions"
N = int(os.getenv("GROQ_N", "3"))


def groq(system, content, schema):
    fmt = {"type": "json_schema", "json_schema": {"name": "risposta", "strict": True, "schema": schema}}
    for tentativo in range(2):
        body = {"model": MODEL, "temperature": 0.3, "response_format": fmt,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
        if tentativo == 1:  # modello senza json_schema: solo JSON, con lo schema nelle istruzioni
            body["response_format"] = {"type": "json_object"}
            body["messages"][0]["content"] = system + "\n\nRispondi SOLO con un oggetto JSON che rispetta questo schema:\n" + json.dumps(schema, ensure_ascii=False)
        r = requests.post(URL, headers={"Authorization": f"Bearer {KEY}"}, json=body, timeout=180)
        if r.status_code == 429:
            time.sleep(30)
            r = requests.post(URL, headers={"Authorization": f"Bearer {KEY}"}, json=body, timeout=180)
        if r.ok:
            return json.loads(r.json()["choices"][0]["message"]["content"]), r.json().get("usage", {})
        print(f"[groq] errore {r.status_code}: {r.text[:300]}")
    return None, {}


def modelli():
    r = requests.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {KEY}"}, timeout=30)
    return sorted(m["id"] for m in r.json().get("data", [])) if r.ok else []


def main():
    if not KEY:
        raise SystemExit("[groq] manca il secret GROQ_API_KEY")
    print(f"[groq] modello: {MODEL}")
    print("[groq] modelli disponibili: " + ", ".join(modelli()))
    articoli = json.load(open(config.DATA_FILE, encoding="utf-8"))
    articoli.sort(key=lambda a: a.get("created") or a["published"], reverse=True)
    out = [f"# Prova Groq ({MODEL}) contro Claude\n"]
    fatti = 0
    for a in articoli:
        if fatti >= N:
            break
        try:
            testo = page_text(a["source_url"])
        except Exception as e:
            print(f"[groq] fonte non letta: {a['source_url']} ({e})")
            continue
        if len(testo) < 400:
            continue
        g, uso = groq(SYSTEM, (
            "Titoli già pubblicati di recente:\n(nessuno)\n\n"
            f"Fonte: {a['source_name']}\nTitolo originale: {a['source_title']}\n\n"
            f"Testo / fatti della notizia:\n{testo[:20000]}"), SCHEMA)
        if not g:
            continue
        ar, _ = groq(TRANSLATE_AR_SYSTEM, json.dumps({"titolo": g.get("titolo", ""), "sommario": g.get("sommario", ""),
                                                      "paragrafi": g.get("paragrafi", [])[:2]}, ensure_ascii=False),
                     TRANSLATE_AR_SCHEMA)
        fatti += 1
        claude_ar = (a.get("traduzioni") or {}).get("ar", {})
        out.append(f"\n---\n## Notizia {fatti}: {a['source_title']}\nFonte: {a['source_url']}\n")
        for nome, x, xar in (("CLAUDE (pubblicata)", a, claude_ar), (f"GROQ ({MODEL})", g, ar or {})):
            out.append(f"\n### {nome}\n**Titolo:** {x.get('titolo','')}\n\n**Sommario:** {x.get('sommario','')}\n")
            out += [f"\n{p}\n" for p in x.get("paragrafi", [])]
            out.append(f"\n**Titolo TikTok:** {x.get('tiktok_titolo','')}\n\n**Didascalia:** {x.get('social_didascalia','')}\n")
            if xar:
                out.append(f"\n**Arabo, titolo:** {xar.get('titolo','')}\n\n**Arabo, sommario:** {xar.get('sommario','')}\n")
        out.append(f"\n_Token Groq: {uso}_\n")
        print(f"[groq] fatta: {a['titolo'][:60]}")
    os.makedirs(os.path.join(config.ROOT, "prove"), exist_ok=True)
    with open(os.path.join(config.ROOT, "prove", "groq.md"), "w", encoding="utf-8") as f:
        f.write("".join(out))
    print(f"[groq] confronto scritto: {fatti} notizie")

    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN", ""), os.getenv("TELEGRAM_ADMIN_CHAT", "")
    if tok and chat and fatti:
        testo = "".join(out).replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "")
        requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=60, data={
            "chat_id": chat, "text": "🧪 Prova Groq (NON pubblicata): confronto con i testi di Claude qui sotto."})
        for i in range(0, len(testo), 3800):
            requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=60,
                          data={"chat_id": chat, "text": testo[i:i + 3800], "disable_web_page_preview": "true"})


if __name__ == "__main__":
    main()
