"""Impostazioni del magazine. Modifica qui nome, fonti e categorie."""
import os

# --- Identità del sito ---
SITE_NAME = (os.getenv("SITE_NAME") or "Marocchini d'Italia")
SITE_TAGLINE = "Le notizie che contano per i marocchini in Italia"
# URL pubblico del sito. Serve per i link e per pubblicare su Instagram/TikTok.
SITE_URL = (os.getenv("SITE_URL") or "http://localhost:8000").rstrip("/")
# Dominio da scrivere su storie e caroselli: solo quando il sito ha un dominio suo (non github.io / localhost)
_host = SITE_URL.split("//")[-1].split("/")[0]
SITE_DOMAIN = "" if ("github.io" in _host or "localhost" in _host) else _host.removeprefix("www.")

# --- Fonti RSS ---
# "full": il feed contiene il testo completo. "headline": solo titolo e anteprima;
# se viene scelta, Claude cerca i dettagli sul web prima di scrivere.
FEEDS = [
    {"name": "Hespress FR", "url": "https://fr.hespress.com/feed", "lang": "fr", "kind": "full"},
    {"name": "Hespress EN", "url": "https://en.hespress.com/feed", "lang": "en", "kind": "full"},
    {"name": "Google News Italia",
     "url": "https://news.google.com/rss/search?q=marocchini+OR+marocchino+OR+marocchina+OR+Marocco+when:1d&hl=it&gl=IT&ceid=IT:it",
     "lang": "it", "kind": "headline"},
    # Reazioni del Marocco all'attacco USA-Israele contro l'Iran (richiesta della redazione, 2/1/2027).
    {"name": "Google News Marocco-Iran",
     "url": "https://news.google.com/rss/search?q=(Maroc+OR+Morocco+OR+Bourita+OR+Rabat)+(Iran+OR+T%C3%A9h%C3%A9ran+OR+Tehran)+when:1d&hl=fr&gl=MA&ceid=MA:fr",
     "lang": "fr", "kind": "headline"},
    # Musica: uscite e notizie dei cantanti marocchini e di origine marocchina più seguiti.
    {"name": "Google News Musica",
     "url": "https://news.google.com/rss/search?q=(Ghali+OR+%22rapper+Baby+Gang%22+OR+ElGrandeToto+OR+%22Saad+Lamjarred%22+OR+Dystinct+OR+Inkonnu+OR+Manal+OR+Morad+OR+%22French+Montana%22+OR+%22rapper+marocchino%22+OR+%22cantante+marocchina%22)+(album+OR+singolo+OR+concerto+OR+tour+OR+feat+OR+classifica)+when:2d&hl=it&gl=IT&ceid=IT:it",
     "lang": "it", "kind": "headline"},
    # Personaggi di origine marocchina (sport, musica, spettacolo): notizie in italiano delle ultime 24 ore.
    {"name": "Google News Personaggi",
     "url": "https://news.google.com/rss/search?q=Hakimi+OR+%22rapper+Baby+Gang%22+OR+%22Zaccaria+Mouhib%22+OR+%22El+Grande+Toto%22+OR+Ghali+OR+Brahim+Diaz+OR+Mazraoui+OR+Ziyech+OR+%22origini+marocchine%22+when:1d&hl=it&gl=IT&ceid=IT:it",
     "lang": "it", "kind": "headline"},
]

# Quanti articoli scrivere a ogni pubblicazione. Con 2 pubblicazioni al giorno
# (orari in .github/workflows/aggiorna.yml) e 1 articolo ciascuna = 2 articoli al giorno.
ARTICLES_PER_RUN = int(os.getenv("ARTICLES_PER_RUN") or "1")
# Le notizie raccolte restano candidate per questo numero di ore, poi vengono scartate.
CANDIDATE_MAX_AGE_HOURS = 18
# Quanti articoli tenere in archivio sul sito.
MAX_ARCHIVE = 500

# --- Sezioni del giornale ---
# Le notizie vanno in una di queste categorie (le sceglie Claude). Colore usato in copertine e storie.
CATEGORIES = {
    "Marocco": "#C8282E",
    "Italia": "#009246",
    "Comunità": "#E0BA73",
    "Diritti e documenti": "#7FA7D9",
    "Economia e lavoro": "#D9A441",
    "Sport": "#4FB286",
    "Cultura": "#C98BD9",
    "Musica": "#D97BA6",
    "Personaggi": "#E8735A",
    "Interviste": "#5FB8B0",   # solo interviste della redazione (cartella interviste/), mai notizie
}
# Frase brevissima mostrata sotto ogni sezione nel menu da telefono (deve stare in una o due righe corte).
MENU_DESC = {
    "Marocco": "Politica e attualità",
    "Italia": "Notizie che ci toccano",
    "Comunità": "Storie ed eventi",
    "Diritti e documenti": "Permessi e cittadinanza",
    "Economia e lavoro": "Lavoro e imprese",
    "Sport": "Leoni dell'Atlante",
    "Cultura": "Cinema, libri, eventi",
    "Musica": "Uscite e concerti",
    "Personaggi": "Volti di origine marocchina",
    "Interviste": "Voci della comunità",
}
# Descrizione di ogni sezione e nome in arabo (per la versione araba del sito).
CATEGORY_INFO = {
    "Marocco": ("Politica, società, attualità e cronaca dal Regno.", "المغرب"),
    "Italia": ("Politica, attualità e notizie nazionali che toccano la comunità.", "إيطاليا"),
    "Comunità": ("Iniziative, associazioni, eventi e storie dei marocchini in Italia.", "الجالية"),
    "Diritti e documenti": ("Cittadinanza, permessi di soggiorno, ricongiungimento, immigrazione e normativa.",
                            "الحقوق والوثائق"),
    "Economia e lavoro": ("Opportunità di lavoro, imprese, rimesse e sviluppo economico.", "الاقتصاد والشغل"),
    "Sport": ("Nazionale marocchina, calcio marocchino e sport italiano.", "الرياضة"),
    "Cultura": ("Tradizioni, cinema, libri ed eventi culturali.", "الثقافة"),
    "Musica": ("Nuove uscite, concerti e classifiche dei cantanti marocchini e di origine marocchina.", "الموسيقى"),
    "Personaggi": ("Calciatori, artisti e volti noti di origine marocchina: le notizie che li riguardano.",
                   "شخصيات"),
    "Interviste": ("Le storie dei marocchini d'Italia raccontate da loro: imprenditori, artisti, sportivi, "
                   "volontari e volti della comunità.", "حوارات"),
}
# La sezione "Guide pratiche" non è scritta dall'AI: le guide sono file in content/guide/ (vedi README).
GUIDES_NAME = "Guide pratiche"
GUIDES_INFO = ("Informazioni utili e procedure per la vita quotidiana in Italia, con fonti ufficiali.", "أدلة عملية")

# Se True, le notizie di cronaca (reati, incidenti mortali, processi) diventano bozze
# e aspettano la conferma su GitHub ("pubblica" / "scarta").
REVIEW_CRONACA = False  # tutto automatico: anche la cronaca esce senza conferma
# Social accesi dal lancio del 1/1/2027 (Instagram, Telegram; WhatsApp, TikTok e Facebook in privato sul bot).
SOCIAL_ATTIVI = True
# Momento del lancio (mezzanotte del 1° gennaio 2027, ora italiana = 23:00 UTC del 31/12): prima i social restano spenti
LANCIO_UTC = "2026-12-31T23:00:00+00:00"


def social_accesi():
    from datetime import datetime, timezone
    return SOCIAL_ATTIVI and datetime.now(timezone.utc) >= datetime.fromisoformat(LANCIO_UTC)

# --- Profili social e newsletter ---
# Scrivi il link completo del profilo; quelli vuoti non vengono mostrati sul sito.
SOCIAL = {
    "instagram": "https://www.instagram.com/marocchini_ditalia/",
    "tiktok": "https://www.tiktok.com/@marocchini.ditali",
    "facebook": "",
    "telegram": "https://t.me/marocchini_ditalia",
    "whatsapp": "https://whatsapp.com/channel/0029VbA8lzwAzNbu5eWhG92q",  # canale WhatsApp
    "youtube": "",
    "x": "",
}
# Indirizzo del modulo newsletter (es. Brevo, Mailchimp, Substack). Vuoto = "in arrivo".
NEWSLETTER_URL = ""
# Email della redazione: mostrata nei Contatti e destinataria del modulo di contatto (servizio FormSubmit).
CONTACT_EMAIL = "redazione@marocchiniditalia.it"      # indirizzo mostrato sul sito
FORM_EMAIL = "marocchiniditalia04@gmail.com"         # dove arrivano i messaggi del modulo (già attivato su FormSubmit)

# --- AI ---
MODEL = "claude-opus-5-5"
MODEL_LEGGERO = MODEL  # per scelta notizie e foto: per ora lo stesso modello (decisione della redazione)

# Le credenziali di Instagram e TikTok si leggono in magazine/publish_social.py (vedi README).

# --- Percorsi ---
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(ROOT, "data", "articles.json")
NEW_STORIES_FILE = os.path.join(ROOT, "data", "new_stories.json")
DRAFTS_FILE = os.path.join(ROOT, "data", "drafts.json")
NEW_DRAFTS_FILE = os.path.join(ROOT, "data", "new_drafts.json")
DRAFTS_DIR = os.path.join(ROOT, "bozze")  # anteprime delle bozze (storia + carosello)
OUTPUT_DIR = os.path.join(ROOT, "public")
# Storie e caroselli pubblicati: salvati nel repository (social/<slug>/) e copiati nel sito a ogni build,
# così restano scaricabili e Instagram/TikTok possono prenderli dall'indirizzo pubblico.
SOCIAL_DIR = os.path.join(ROOT, "social")
SOCIAL_KEEP = 60  # quanti articoli recenti tengono le loro grafiche (le più vecchie vengono eliminate)
TEMPLATES_DIR = os.path.join(ROOT, "templates")
STATIC_DIR = os.path.join(ROOT, "static")

# Traduzione automatica in arabo di ogni articolo (decisione della redazione del 30/12/2026, circa 5-6 € al mese)
TRADUZIONE_AR = True
