import os


SOLR_URL = os.getenv("SOLR_URL", "http://localhost:8983/solr").rstrip("/")
SOLR_COLLECTION = os.getenv("SOLR_COLLECTION", "buscador_es")
SOLR_BASE_URL = f"{SOLR_URL}/{SOLR_COLLECTION}"
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "15"))
USER_AGENT = os.getenv(
    "USER_AGENT",
    "BusquedaRecuperacionCrawler/1.0 (+http://localhost)",
)
