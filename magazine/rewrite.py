"""Claude come redazione: sceglie le notizie, (se serve) le verifica sul web e scrive l'articolo."""
import json
import re
import unicodedata

import anthropic

from . import config

client = anthropic.Anthropic()

LETTORE = """Il lettore tipo è una persona marocchina o di origine marocchina che vive in Italia
(prima o seconda generazione), oppure un italiano legato al Marocco. Gli interessa:
- cosa succede in Marocco (politica, economia, società, sport, cultura);
- cosa succede in Italia che tocca la comunità: permessi di soggiorno, cittadinanza, decreti flussi,
  lavoro, scuola, casa, discriminazione, cronaca che coinvolge marocchini, storie di successo;
- i rapporti Italia-Marocco e Europa-Marocco: voli e traghetti (Operazione Marhaba), rimesse, consolati,
  accordi, Mondiali 2030;
- i personaggi famosi marocchini o di origine marocchina (calciatori come Achraf Hakimi, artisti come
  Baby Gang, ElGrandeToto, Ghali e altri volti noti) e le uscite musicali dei cantanti marocchini più seguiti, ma solo quando c'è una notizia rilevante:
  un trasferimento, un premio, un nuovo album, un risultato importante, una vicenda giudiziaria.
  Niente pettegolezzi, voci non confermate o vita privata."""

ETICA = """Regole etiche (obbligatorie, soprattutto per la cronaca):
- Presunzione di innocenza: chi non è condannato in via definitiva è "indagato", "fermato", "accusato", "presunto autore".
- La nazionalità si indica solo se è un fatto riportato dalle fonti e rilevante; mai generalizzare sulla comunità.
- Rispetto per le vittime e le famiglie: niente dettagli macabri, niente toni morbosi o sensazionalistici.
- Non pubblicare nomi di minori. Non speculare sui moventi oltre quanto dicono inquirenti e fonti.
- Se le fonti sono incerte o contraddittorie, dillo chiaramente."""

SYSTEM = f"""Sei la redazione di "{config.SITE_NAME}", magazine in italiano.
{LETTORE}

Ricevi una notizia e scrivi un articolo ORIGINALE in italiano.

Stile:
- Non tradurre frase per frase: rielabora con parole tue e spiega il contesto (istituzioni, sigle, luoghi;
  cifre in dirham con equivalente indicativo in euro).
- Quando ha senso, spiega cosa cambia concretamente per i marocchini in Italia.
- Al massimo una breve citazione tra virgolette, attribuita. Riporta solo fatti presenti nella fonte:
  non inventare dati, nomi o dichiarazioni.
- Tono giornalistico, chiaro, sobrio. Paragrafi brevi. Corpo di 250-450 parole.
- Se l'articolo supera i 4 paragrafi, aggiungi 1-2 intertitoli brevi: un elemento di "paragrafi"
  che inizia con "## " (es. "## Cosa cambia per chi vive in Italia") è un intertitolo.

Categorie: Marocco (politica, società, attualità e cronaca dal Marocco); Italia (politica e attualità
italiana); Comunità (iniziative, associazioni, eventi, storie dei marocchini in Italia); Diritti e documenti
(cittadinanza, permessi, ricongiungimento, immigrazione, normativa); Economia e lavoro; Sport; Cultura (tradizioni, cinema, libri, eventi);
Musica (nuovi album e singoli, collaborazioni, concerti, tour, classifiche e premi dei cantanti marocchini o di
origine marocchina più seguiti: Ghali, Baby Gang, ElGrandeToto, Saad Lamjarred, Dystinct, Inkonnu, Manal e altri;
una nuova uscita di un artista importante è una notizia che merita un articolo); Personaggi (notizie che riguardano un personaggio noto di origine
marocchina: calciatori, cantanti, attori, influencer. Se la notizia parla di un risultato sportivo di squadra
usa Sport; se riguarda la musica di un cantante usa Musica; altrimenti, se è centrata sulla persona, Personaggi).

"cronaca": true se la notizia è di cronaca nera o giudiziaria (reati, violenze, incidenti mortali,
arresti, processi), altrimenti false. Le notizie di cronaca vengono controllate da un redattore.

{ETICA}

Testi per i social (storia e carosello Instagram, foto su TikTok): frasi brevi e chiare, senza emoji,
senza hashtag nel testo, senza clickbait.

"foto_query": 2-4 parole IN INGLESE per cercare una foto d'archivio generica e adatta al tema
(es. "Casablanca port", "Italian passport documents", "Moroccan football fans"). Mai persone
riconoscibili coinvolte nella notizia; per la cronaca scegli immagini neutre (es. "police tape night", "courthouse").

"luogo": il nome del luogo principale della notizia ESATTAMENTE come il titolo della sua pagina Wikipedia
(es. "Cappella Maggiore", "Casablanca", "Porta Palazzo"), oppure "" se la notizia non ha un luogo preciso.
Serve a mostrare una foto vera del posto.

"zona": la città o area più grande e conosciuta che contiene il luogo, come titolo Wikipedia
(es. per "Tufino" → "Napoli", per "Porta Palazzo" → "Torino", per "Fès" → "Fès"); "" se non c'è un luogo.

"foto_alternative": 3 ricerche IN INGLESE diverse da foto_query, sempre più generiche ma pertinenti
(es. "Naples street night", "Italian carabinieri car", "hospital corridor"). Servono se le prime foto non vanno bene.

Imposta "pubblicare" a false anche per le notizie sull'attacco USA-Israele contro l'Iran che non hanno un
legame con il Marocco (reazione ufficiale marocchina, politici marocchini, marocchini coinvolti, effetti sul Marocco):
se il legame c'è, l'articolo racconta quello, con il titolo centrato sul Marocco.
Imposta "pubblicare" a false se la notizia non interessa al lettore descritto, oppure se tratta
lo stesso fatto di uno dei titoli già pubblicati che ti vengono elencati (gli altri campi possono essere brevi)."""

SCHEMA = {
    "type": "object",
    "properties": {
        "pubblicare": {"type": "boolean"},
        "titolo": {"type": "string", "description": "Titolo dell'articolo, max 90 caratteri"},
        "sommario": {"type": "string", "description": "Occhiello di 1-2 frasi"},
        "paragrafi": {"type": "array", "items": {"type": "string"}},
        "categoria": {"type": "string", "enum": [c for c in config.CATEGORIES if c != "Interviste"]},
        "tag": {"type": "array", "items": {"type": "string"}},
        "social_titolo": {"type": "string", "description": "Titolo per storia e copertina carosello, max 75 caratteri"},
        "social_sommario": {"type": "string", "description": "Una frase sotto il titolo della storia, max 110 caratteri"},
        "tiktok_titolo": {"type": "string", "description": "Titolo a effetto per il post TikTok, max 80 caratteri: deve far fermare "
                          "chi scorre e incuriosire, ma dire solo fatti della notizia (niente esagerazioni o promesse false). "
                          "Al massimo 1 emoji. Per lutti e cronaca nera tono sobrio e rispettoso, senza emoji"},
        "carosello_frasi": {
            "type": "array", "items": {"type": "string"},
            "description": "Esattamente 3 frasi che raccontano la notizia in ordine, una per slide, max 130 caratteri ciascuna",
        },
        "foto_query": {"type": "string"},
        "luogo": {"type": "string"},
        "zona": {"type": "string"},
        "foto_alternative": {"type": "array", "items": {"type": "string"}},
        "cronaca": {"type": "boolean"},
        "social_didascalia": {"type": "string", "description": "Didascalia del post: 2-4 frasi"},
        "hashtag": {"type": "array", "items": {"type": "string"}, "description": "4-6 hashtag senza #"},
    },
    "required": ["pubblicare", "titolo", "sommario", "paragrafi", "categoria", "tag", "social_titolo",
                 "social_sommario", "tiktok_titolo", "carosello_frasi", "foto_query", "luogo", "zona", "foto_alternative", "cronaca", "social_didascalia", "hashtag"],
    "additionalProperties": False,
}

SELECT_SYSTEM = f"""Sei il caporedattore di "{config.SITE_NAME}".
{LETTORE}

Ricevi un elenco numerato di notizie delle ultime ore (stampa marocchina e italiana).
Ordinale dalla più alla meno importante per questo lettore, includendo solo quelle che meritano un articolo.
Criteri, in ordine: impatto concreto sulla vita dei marocchini in Italia o in Marocco; novità (un fatto,
non una dichiarazione di rito); quanto se ne parlerà nella comunità; varietà rispetto agli articoli già pubblicati.
ATTUALITÀ DEL MOMENTO, da mettere in cima: le notizie legate a un momento preciso dell'anno o a un evento che
capita una volta sola (Capodanno, Ramadan e Aid, Festa del Trono, Marcia Verde, auguri e messaggi del Re per una
ricorrenza, grandi eventi sportivi o politici in corso). Valgono solo in quei giorni e poi non tornano più:
qui gli auguri e i messaggi ufficiali legati alla ricorrenza NON sono "dichiarazioni di rito" da escludere.
Escludi: notizie che non riguardano il Marocco o i marocchini, doppioni (anche tra fonti diverse) e doppioni
di articoli già pubblicati, rassegne stampa, annunci minori.
ATTACCO USA-ISRAELE CONTRO L'IRAN (gennaio 2027), regola della redazione: la notizia dell'attacco, dei
bombardamenti, delle esplosioni e delle dichiarazioni di Trump, Israele o Iran NON interessa il nostro lettore:
escludila. Tienila invece, e mettila IN CIMA, se c'è un legame con il Marocco anche minimo: reazione, condanna
o dichiarazione del governo marocchino, del Re, di un ministro o di un politico marocchino; marocchini coinvolti
o da rimpatriare; effetti concreti sul Marocco (prezzi del carburante, voli, sicurezza). In quel caso l'articolo
parla della reazione o dell'effetto sul Marocco, non dell'attacco in sé.
Restituisci al massimo {{max_n}} numeri."""

SELECT_SCHEMA = {
    "type": "object",
    "properties": {"classifica": {"type": "array", "items": {"type": "integer"}}},
    "required": ["classifica"],
    "additionalProperties": False,
}


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:80] or "articolo"


def _call(system, content, schema, effort, model=None):
    response = client.beta.messages.create(
        model=model or config.MODEL,
        max_tokens=16000,
        system=system,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": effort, "format": {"type": "json_schema", "schema": schema}},
        messages=[{"role": "user", "content": content}],
    )
    if response.stop_reason in ("refusal", "max_tokens"):
        print(f"[ai] risposta interrotta: {response.stop_reason}")
        return None
    text = next((b.text for b in response.content if b.type == "text"), None)
    return json.loads(text) if text else None


def select_important(candidates: list, recent_titles: list, max_n: int = 5) -> list:
    """Restituisce i candidati ordinati per importanza (i migliori per primi)."""
    candidates = candidates[:150]  # le più recenti: tiene basso il costo della scelta
    lines = []
    for i, c in enumerate(candidates):
        anteprima = c["text"][:200].replace("\n", " ")
        lines.append(f"{i}. [{c['source_name']}] {c['source_title']} — {anteprima}")
    published = "\n".join(f"- {t}" for t in recent_titles[:20]) or "(nessuno)"
    data = _call(SELECT_SYSTEM.replace("{max_n}", str(max_n)),
                 f"Articoli già pubblicati di recente:\n{published}\n\nNotizie candidate:\n" + "\n".join(lines),
                 SELECT_SCHEMA, "low", config.MODEL_LEGGERO)
    if not data:
        return []
    order = [i for i in data["classifica"] if 0 <= i < len(candidates)]
    return [candidates[i] for i in dict.fromkeys(order)]


def research(item: dict) -> str:
    """Per le fonti con solo il titolo: Claude cerca la notizia sul web e ne fa un riassunto dei fatti."""
    messages = [{"role": "user", "content": (
        f"Notizia da verificare: \"{item['source_title']}\" (fonte: {item['source_name']}, {item['published'][:10]}).\n"
        f"Anteprima: {item['text'][:500]}\n\n"
        "Cerca questa notizia su testate giornalistiche affidabili e scrivi un riassunto dei soli fatti accertati "
        "(250-400 parole): cosa è successo, dove, quando, chi è coinvolto, cosa dicono inquirenti o autorità. "
        "Indica alla fine le testate consultate. Se non trovi conferme, scrivi solo NON VERIFICATA.")}]
    tools = [{"type": "web_search_20260209", "name": "web_search", "max_uses": 3}]
    for _ in range(4):
        response = client.beta.messages.create(
            model=config.MODEL, max_tokens=16000, tools=tools, messages=messages,
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            output_config={"effort": "medium"},
        )
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})
    if response.stop_reason in ("refusal", "max_tokens"):
        return ""
    text = "".join(b.text for b in response.content if b.type == "text").strip()
    return "" if "NON VERIFICATA" in text[:200] else text


def rewrite(item: dict, recent_titles: list):
    if item.get("kind") == "headline":  # solo il titolo: prima si prova a leggere l'articolo originale
        from .fulltext import enrich
        enrich(item)
    body = item["text"]
    if item.get("kind") == "headline":
        body = research(item)
        if not body:
            print(f"[ai] non verificata, salto: {item['source_title']}")
            return None
    published = "\n".join(f"- {t}" for t in recent_titles[:40]) or "(nessuno)"
    data = _call(SYSTEM, (
        f"Titoli già pubblicati di recente:\n{published}\n\n"
        f"Fonte: {item['source_name']} (lingua: {item['source_lang']})\n"
        f"Titolo originale: {item['source_title']}\n\n"
        f"Testo / fatti della notizia:\n{body}"), SCHEMA, "medium")
    if not data:
        return None
    if not data.pop("pubblicare", True):
        print(f"[ai] scartata (non pertinente o doppione): {item['source_title']}")
        return None
    data["carosello_frasi"] = data["carosello_frasi"][:3]
    data["hashtag"] = [h.lstrip("#").replace(" ", "") for h in data["hashtag"]][:6]
    return data


VET_SCHEMA = {"type": "object", "additionalProperties": False,
              "properties": {"scelte": {"type": "array", "items": {"type": "integer"}}},
              "required": ["scelte"]}


def vet_photos(article: dict, thumbs_b64: list) -> list:
    """Claude guarda le foto candidate e tiene solo quelle adatte alla notizia, in ordine di preferenza."""
    content = []
    for i, b in enumerate(thumbs_b64):
        content.append({"type": "text", "text": f"Foto {i}:"})
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b}})
    content.append({"type": "text", "text": (
        f"Notizia: {article['titolo']}\nSommario: {article['sommario']}\n"
        f"Luogo: {article.get('luogo') or '(nessuno)'}\nCategoria: {article.get('categoria')}\n"
        f"Cronaca: {'sì' if article.get('cronaca') else 'no'}\n\n"
        "Sei il photo editor di un giornale. Scegli le foto da usare per questa notizia (copertina e slide). "
        "Tieni SOLO foto che un lettore troverebbe chiaramente pertinenti:\n"
        "- se c'è un luogo: deve mostrare QUEL luogo o, se non ce ne sono, la sua città/zona in modo credibile "
        "(scarta luoghi omonimi in altri paesi: es. una chiesa sudamericana per un paese campano)\n"
        "- oppure un'immagine generica ma coerente con il tema (es. un tribunale per un processo, "
        "una strada di notte con luci della polizia per un fatto di cronaca)\n"
        "SCARTA sempre: persone riconoscibili in primo piano (sembrerebbero i protagonisti), bambini, animali, "
        "modelle o foto in posa, cartoline turistiche allegre per notizie tragiche, mappe, bandiere, stemmi, "
        "disegni, mosaici, murales, documenti, foto con scritte, loghi o filigrane, foto sgranate o storte.\n"
        "Per la cronaca: niente sangue, niente vittime, niente persone.\n"
        "Rispondi con i numeri delle foto adatte, dalla migliore. Meglio poche che una sbagliata: "
        "se nessuna va bene rispondi con una lista vuota (verranno cercate altre foto).")})
    data = _call("Sei un photo editor attento e severo.", content, VET_SCHEMA, "low", config.MODEL_LEGGERO)
    return (data or {}).get("scelte", [])


TRANSLATE_AR_SYSTEM = """Sei un traduttore professionista dall'italiano all'arabo per una redazione di notizie
rivolta ai marocchini che vivono in Italia. Traduci l'articolo in arabo standard moderno (fuṣḥā), chiaro e
giornalistico, comprensibile a tutti i marocchini.
Regole:
- Traduci fedelmente: non aggiungere, togliere o inventare fatti, numeri, nomi o citazioni.
- Stesso numero di paragrafi, nello stesso ordine. I paragrafi che iniziano con "## " sono sottotitoli:
  mantieni "## " all'inizio e traduci il resto.
- Nomi di persone, città e istituzioni: usa la grafia araba corrente nella stampa marocchina; per i nomi
  italiani poco noti scrivi la trascrizione araba seguita dal nome originale tra parentesi la prima volta.
- Numeri con cifre occidentali (2027, 20.000), come nella stampa marocchina.
- Valute: "درهم" per dirham, "يورو" per euro."""

TRANSLATE_AR_SCHEMA = {
    "type": "object",
    "properties": {
        "titolo": {"type": "string"},
        "sommario": {"type": "string"},
        "paragrafi": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["titolo", "sommario", "paragrafi"],
    "additionalProperties": False,
}


def translate_ar(article: dict):
    """Traduzione araba dell'articolo: {"titolo", "sommario", "paragrafi"}, oppure None."""
    content = json.dumps({"titolo": article["titolo"], "sommario": article.get("sommario", ""),
                          "paragrafi": article.get("paragrafi", [])}, ensure_ascii=False)
    data = _call(TRANSLATE_AR_SYSTEM, content, TRANSLATE_AR_SCHEMA, "low")
    if not data or not data.get("titolo") or len(data.get("paragrafi", [])) != len(article.get("paragrafi", [])):
        print(f"[arabo] traduzione non valida per {article['slug']}")
        return None
    return data
