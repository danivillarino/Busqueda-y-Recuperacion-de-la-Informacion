from contextlib import asynccontextmanager
from pathlib import Path
import threading
from urllib.parse import urlsplit

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import (
    AUTO_CRAWLER_ENABLED,
    AUTO_CRAWLER_MAX_DEPTH,
    AUTO_CRAWLER_MAX_PAGES,
    CORS_ORIGINS,
    CRAWLER_ALLOWED_HOSTS,
    SEED_URLS_FILE,
)


def _run_automatic_crawler() -> None:
    from app.crawler.crawler import run_crawler

    seed_path = Path(SEED_URLS_FILE)
    if not seed_path.is_absolute():
        seed_path = Path(__file__).resolve().parent.parent.parent / seed_path

    if not seed_path.exists():
        print(f"[crawler] Archivo de URLs no encontrado: {seed_path}", flush=True)
        return

    urls = [
        line.strip()
        for line in seed_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    allowed_urls = []
    rejected_urls = []
    for url in urls:
        host = (urlsplit(url).hostname or "").lower()
        if any(host == allowed or host.endswith(f".{allowed}") for allowed in CRAWLER_ALLOWED_HOSTS):
            allowed_urls.append(url)
        else:
            rejected_urls.append(url)

    if rejected_urls:
        print(
            f"[crawler] URLs rechazadas por CRAWLER_ALLOWED_HOSTS: {rejected_urls}",
            flush=True,
        )
    if not allowed_urls:
        print("[crawler] No hay URLs permitidas para iniciar.", flush=True)
        return

    print(
        f"[crawler] Inicio automatico: {len(allowed_urls)} URLs semilla",
        flush=True,
    )
    result = run_crawler(
        allowed_urls,
        AUTO_CRAWLER_MAX_PAGES,
        AUTO_CRAWLER_MAX_DEPTH,
    )
    print(
        "[crawler] Resultado automatico:"
        f" visitadas={result['visited']},"
        f" indexadas={result['indexed']}",
        flush=True,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    if AUTO_CRAWLER_ENABLED:
        threading.Thread(
            target=_run_automatic_crawler,
            name="automatic-crawler",
            daemon=True,
        ).start()
    yield


app = FastAPI(
    title="Luma Search API",
    description="API REST para el buscador de recuperación de información en español.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(CORS_ORIGINS),
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(router)
