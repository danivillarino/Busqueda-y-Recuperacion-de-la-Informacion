import os


SOLR_URL = os.getenv("SOLR_URL", "http://localhost:8983/solr").rstrip("/")
SOLR_COLLECTION = os.getenv("SOLR_COLLECTION", "buscador_es")
SOLR_BASE_URL = f"{SOLR_URL}/{SOLR_COLLECTION}"
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "15"))
USER_AGENT = os.getenv(
    "USER_AGENT",
    "BusquedaRecuperacionCrawler/1.0 (+http://localhost)",
)
CORS_ORIGINS = tuple(
    origin.strip()
    for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
)
ENABLE_CRAWLER_API = os.getenv("ENABLE_CRAWLER_API", "false").lower() == "true"
CRAWLER_ALLOWED_HOSTS = tuple(
    host.strip().lower()
    for host in os.getenv("CRAWLER_ALLOWED_HOSTS", "").split(",")
    if host.strip()
)
AUTO_CRAWLER_ENABLED = os.getenv("AUTO_CRAWLER_ENABLED", "false").lower() == "true"
SEED_URLS_FILE = os.getenv("SEED_URLS_FILE", "data/seed_urls.txt")
AUTO_CRAWLER_MAX_PAGES = int(os.getenv("AUTO_CRAWLER_MAX_PAGES", "10"))
AUTO_CRAWLER_MAX_DEPTH = int(os.getenv("AUTO_CRAWLER_MAX_DEPTH", "1"))
