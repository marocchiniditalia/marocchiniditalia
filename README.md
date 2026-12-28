# Marocchini d'Italia – magazine automatico

**marocchiniditalia.it**: le notizie che contano per i marocchini in Italia, scritte e pubblicate in automatico.

## Come funziona

| Quando | Cosa succede | Costo |
|---|---|---|
| Ogni ora | Raccoglie le notizie nuove da Hespress (FR/EN) e Google News Italia ("Marocco", "marocchini") | Gratis |
| 12:00 e 19:00 (ora del Marocco) | Claude sceglie la notizia più importante per un marocchino in Italia, la verifica, scrive l'articolo | ~10 cent |
| Subito dopo | Crea storia + carosello nel nostro stile, con foto Pixabay (o Openverse), aggiorna il sito | Gratis |
| Subito dopo | Pubblica carosello + storia su Instagram e il post foto su TikTok | Gratis |

Regole della redazione (in `magazine/rewrite.py`): articoli originali (mai traduzioni copiate), fonte sempre citata,
presunzione di innocenza, nazionalità solo se rilevante, niente generalizzazioni sulla comunità, niente dettagli morbosi.

## Cronaca: conferma prima di uscire

Le notizie di **cronaca** (reati, incidenti, processi: le riconosce Claude) non escono da sole.
Il bot usa una foto vera del luogo (Wikipedia/Wikimedia Commons, licenza libera) e apre una **issue** su GitHub
(ti arriva per email e nell'app GitHub) con anteprima di storia, carosello e testo. Rispondi nella issue:

- **pubblica** → esce su sito, Instagram e TikTok
- **pubblica** + foto allegata → usa la tua foto (solo foto tue o che hai il diritto di usare)
- **scarta** → eliminata

Solo il proprietario del repository può confermare.

## Il sito: sezioni, guide e pagine

- **Sezioni** (in `magazine/config.py`, `CATEGORIES`): Marocco, Italia, Comunità, Diritti e documenti,
  Economia e lavoro, Sport, Cultura + **Guide pratiche**.
- **Guide pratiche**: un file per guida in `content/guide/` (es. `cittadinanza-italiana.md`). In alto ci sono
  titolo, sommario, data di aggiornamento, ordine e fonti ufficiali; sotto il testo. Per aggiornarla
  basta modificare il file su GitHub (matita ✏️) e salvare: il sito si aggiorna da solo in un minuto.
- **Pagine della redazione** (Chi siamo, Missione, Redazione, Contatti, Politica editoriale, Fonti e
  rettifiche, Privacy, Cookie): `content/pagine/`. Le parti da completare sono segnate con **[DA COMPLETARE]**.
- **Social e newsletter**: in `magazine/config.py` scrivi i link in `SOCIAL` e l'indirizzo del modulo in
  `NEWSLETTER_URL`. Quelli vuoti non vengono mostrati.
- **Versione araba** (`/ar/`): pronta, da destra a sinistra. Mostra solo gli articoli che hanno una traduzione:
  aggiungi all'articolo in `data/articles.json` il campo `"traduzioni": {"ar": {"titolo": ..., "sommario": ..., "paragrafi": [...]}}`.
- Ricerca interna (`cerca.html`), condivisione su WhatsApp/Facebook/X/Telegram, sitemap, Open Graph e dati
  strutturati per Google vengono generati in automatico.

## Struttura

| File | Cosa fa |
|---|---|
| `magazine/config.py` | Nome, fonti, categorie, articoli per pubblicazione |
| `magazine/feeds.py` | Lettura dei feed |
| `magazine/rewrite.py` | Claude: scelta delle notizie, verifica sul web, scrittura (qui ci sono le istruzioni della redazione) |
| `magazine/photos.py` | Foto da Pixabay, oppure Openverse se manca la chiave |
| `magazine/social.py` | Storia (sul template `brand/template-storia.png`) e carosello |
| `magazine/site.py` + `templates/` + `static/` | Il sito |
| `magazine/publish_social.py` | Pubblicazione su Instagram e TikTok |
| `.github/workflows/aggiorna.yml` | Gli orari dell'automazione |
| `brand/` | Template storia e logo |
| `data/` | Archivio articoli e notizie in attesa (aggiornati dal bot) |

## Messa online

1. **GitHub**: crea un account e un repository **pubblico** (es. `marocchiniditalia`), poi carica tutti questi file.
2. **Chiavi** (repo → *Settings → Secrets and variables → Actions → Secrets*):
   - `ANTHROPIC_API_KEY`: da platform.claude.com → *API Keys*
   - `PIXABAY_API_KEY`: gratis da pixabay.com/api/docs (facoltativa: senza, le foto arrivano da Openverse)
3. **Variabili** (stessa pagina, tab *Variables*): `SITE_URL` = `https://marocchiniditalia.it`
4. **Sito**: *Settings → Pages → Source: GitHub Actions*.
5. **Dominio**: compra `marocchiniditalia.it` (Aruba, Register.it...). Nel pannello DNS del registrar:
   - 4 record **A** per `@` → `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - 1 record **CNAME** per `www` → `TUONOME.github.io`
   Poi in *Settings → Pages → Custom domain* scrivi `marocchiniditalia.it` e attiva *Enforce HTTPS*.
6. **Primo avvio**: tab *Actions → Aggiorna magazine → Run workflow*.

## Instagram (facoltativo, consigliato)

Account **professionale**. App su developers.facebook.com con *Instagram Login*, permessi
`instagram_business_basic` e `instagram_business_content_publish`. Secret: `IG_USER_ID`, `IG_ACCESS_TOKEN`.
Il token dura ~60 giorni: va rinnovato.
Nota: le storie pubblicate da programma non possono avere l'adesivo link: il bottone nella grafica rimanda al link in bio.

## TikTok (facoltativo)

App su developers.tiktok.com con *Content Posting API*, **dominio del sito verificato**.
Secret: `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`.
Finché TikTok non approva l'app (audit), i post sono visibili solo a te. Dopo: variabile `TIKTOK_PRIVACY` = `PUBLIC_TO_EVERYONE`.

## Costi (2 articoli al giorno)

| Voce | Mese |
|---|---|
| Claude (scelta + verifica + articolo, 2 volte al giorno) | ~6-10 € |
| GitHub, sito, foto | 0 € |
| Dominio .it | ~1 € (10-15 €/anno) |

Più articoli: variabile `ARTICLES_PER_RUN` (articoli a ogni pubblicazione) o aggiungi orari nel workflow.

## Prova in locale

```
.\.venv\Scripts\python.exe -m magazine.run --demo     # esempio fittizio, senza AI
.\.venv\Scripts\python.exe -m http.server -d public 8000
powershell -ExecutionPolicy Bypass -File .\prova.ps1  # prova vera con Claude (chiede le chiavi)
```
