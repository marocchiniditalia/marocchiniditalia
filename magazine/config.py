"""Impostazioni del magazine. Modifica qui nome, fonti e categorie."""
import os

# --- Identità del sito ---
SITE_NAME = (os.getenv("SITE_NAME") or "Marocchini d'Italia")
SITE_TAGLINE = "Le notizie che contano per i marocchini in Italia"
# URL pubblico del sito. Serve per i link e per pubblicare su Instagram/TikTok.
SITE_URL = (os.getenv("SITE_URL") or "http://localhost:8000").rstrip("/")

# --- Fonti RSS ---
# "full": il feed contiene il testo completo. "headline": solo titolo e anteprima;
# se viene scelta, Claude cerca i dettagli sul web prima di scrivere.
FEEDS = [
    {"name": "Hespress FR", "url": "https://fr.hespress.com/feed", "lang": "fr", "kind": "full"},
    {"name": "Hespress EN", "url": "https://en.hespress.com/feed", "lang": "en", "kind": "full"},
    {"name": "Google News Italia",
     "url": "https://news.google.com/rss/search?q=marocchini+OR+marocchino+OR+marocchina+OR+Marocco+when:1d&hl=it&gl=IT&ceid=IT:it",
     "lang": "it", "kind": "headline"},
]

# Quanti articoli scrivere a ogni pubblicazione. Con 2 pubblicazioni al giorno
# (orari in .github/workflows/aggiorna.yml) e 1 articolo ciascuna = 2 articoli al giorno.
ARTICLES_PER_RUN = int(os.getenv("ARTICLES_PER_RUN") or "1")
# Le notizie raccolte restano candidate per questo numero di ore, poi vengono scartate.
CANDIDATE_MAX_AGE_HOURS = 18
# Quanti articoli tenere in archivio sul sito.
MAX_ARCHIVE = 500

# --- Categorie del magazine (con colore per copertine e storie) ---
CATEGORIES = {
    "Marocco": "#C8282E",
    "Italia": "#009246",
    "Comunità": "#E0BA73",
    "Documenti e diritti": "#7FA7D9",
    "Economia": "#D9A441",
    "Cronaca": "#B0B0B6",
    "Sport": "#4FB286",
    "Cultura": "#C98BD9",
}

# Categorie che NON escono da sole: diventano bozze e aspettano la conferma su GitHub ("pubblica" / "scarta").
REVIEW_CATEGORIES = ["Cronaca"]

# --- AI ---
MODEL = "claude-opus-5-5"

# Le credenziali di Instagram e TikTok si leggono in magazine/publish_social.py (vedi README).

# --- Percorsi ---
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_FILE = os.path.join(ROOT, "data", "articles.json")
NEW_STORIES_FILE = os.path.join(ROOT, "data", "new_stories.json")
DRAFTS_FILE = os.path.join(ROOT, "data", "drafts.json")
NEW_DRAFTS_FILE = os.path.join(ROOT, "data", "new_drafts.json")
DRAFTS_DIR = os.path.join(ROOT, "bozze")  # anteprime delle bozze (storia + carosello)
OUTPUT_DIR = os.path.join(ROOT, "public")
TEMPLATES_DIR = os.path.join(ROOT, "templates")
STATIC_DIR = os.path.join(ROOT, "static")
