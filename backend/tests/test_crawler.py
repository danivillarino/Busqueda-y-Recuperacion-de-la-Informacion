# Pruebas unitarias de crawling, extracción e indexación.
from types import SimpleNamespace

import pytest
import requests

from app.crawler import crawler
from app import solr_client


@pytest.fixture(autouse=True)
def clear_robots_cache():
    crawler._robots_cache.clear()


def test_normalize_url_resolves_relative_and_removes_fragment():
    assert crawler.normalize_url(
        "../noticias/index.html#principal",
        "https://ejemplo.com/cultura/articulos/",
    ) == "https://ejemplo.com/cultura/noticias/index.html"


def test_normalize_url_preserves_trailing_slash_on_non_root_paths():
    assert crawler.normalize_url("https://ejemplo.com/articulos/") == (
        "https://ejemplo.com/articulos/"
    )


@pytest.mark.parametrize(
    ("raw_url", "expected"),
    [
        ("", ""),
        ("javascript:void(0)", ""),
        ("ftp://ejemplo.com/archivo", ""),
    ],
)
def test_normalize_url_rejects_empty_and_unsupported_urls(raw_url, expected):
    assert crawler.normalize_url(raw_url) == expected


def test_clean_html_removes_scripts_styles_and_navigation():
    html = """
    <html>
      <head><style>.a { color: red }</style></head>
      <body>
        <nav>Inicio</nav>
        <main>Información <strong>importante</strong>.</main>
        <script>alert('hola')</script>
      </body>
    </html>
    """
    assert crawler.clean_html_content(html) == "Información importante."


def test_decode_html_bytes_prefers_meta_charset_over_wrong_header():
    content = (
        '<html><head><meta charset="UTF-8"></head>'
        "<body>Captación de información en línea</body></html>"
    ).encode("utf-8")

    assert crawler.decode_html_bytes(content, "ISO-8859-1") == content.decode("utf-8")


def test_extract_page_data_preserves_content_and_metadata():
    html = """
    <html lang="es-MX">
      <head>
        <title>Noticias de México</title>
        <meta name="description" content="Resumen de pruebas">
        <meta name="category" content="Noticias">
      </head>
      <body><article>El contenido principal.</article></body>
    </html>
    """
    document = crawler.extract_page_data(html, "https://ejemplo.com/noticia")

    assert document["id"] == "https://ejemplo.com/noticia"
    assert document["url"] == "https://ejemplo.com/noticia"
    assert document["title"] == "Noticias de México"
    assert document["content"] == "El contenido principal."
    assert document["description"] == "Resumen de pruebas"
    assert document["domain"] == "ejemplo.com"
    assert document["category"] == "Noticias"
    assert document["language"] == "es"
    assert document["crawled_at"].endswith("Z")


def test_extract_links_returns_unique_absolute_links_only():
    html = """
    <a href="/uno">Uno</a>
    <a href="dos">Dos</a>
    <a href="/uno#seccion">Uno otra vez</a>
    <a href="mailto:test@ejemplo.com">Correo</a>
    <a href="/foto.png">Imagen</a>
    """
    links = crawler.extract_links(html, "https://ejemplo.com/ruta/")
    assert links == [
        "https://ejemplo.com/uno",
        "https://ejemplo.com/ruta/dos",
    ]


def test_crawl_url_handles_success(monkeypatch):
    response = SimpleNamespace(
        text="<html><body>Prueba</body></html>",
        status_code=200,
        url="https://ejemplo.com/prueba",
    )
    monkeypatch.setattr(crawler, "_is_allowed_by_robots", lambda url: (True, None))
    monkeypatch.setattr(crawler.requests, "get", lambda *args, **kwargs: response)

    result = crawler.crawl_url("https://ejemplo.com/prueba")

    assert result["status_code"] == 200
    assert "Prueba" in result["html"]
    assert result["url"] == "https://ejemplo.com/prueba"


def test_crawl_url_handles_connection_error(monkeypatch):
    def fail(*args, **kwargs):
        raise requests.ConnectionError("sin conexion")

    monkeypatch.setattr(crawler, "_is_allowed_by_robots", lambda url: (True, None))
    monkeypatch.setattr(crawler.requests, "get", fail)

    result = crawler.crawl_url("https://ejemplo.com")

    assert result["status_code"] == 0
    assert "sin conexion" in result["error"]


def test_crawl_url_blocks_path_disallowed_by_robots(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        return SimpleNamespace(
            text="User-agent: *\nDisallow: /privado",
            status_code=200,
            url=url,
        )

    monkeypatch.setattr(crawler.requests, "get", fake_get)

    result = crawler.crawl_url("https://ejemplo.com/privado/secreto")

    assert result["status_code"] == 403
    assert "robots.txt" in result["error"]
    assert calls == ["https://ejemplo.com/robots.txt"]


def test_crawl_url_fetches_allowed_path_after_reading_robots(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url.endswith("/robots.txt"):
            return SimpleNamespace(
                text="User-agent: *\nDisallow: /privado",
                status_code=200,
                url=url,
            )
        return SimpleNamespace(
            text="<html><body>Contenido publico</body></html>",
            status_code=200,
            url=url,
        )

    monkeypatch.setattr(crawler.requests, "get", fake_get)

    result = crawler.crawl_url("https://ejemplo.com/publico")

    assert result["status_code"] == 200
    assert "Contenido publico" in result["html"]
    assert calls == [
        "https://ejemplo.com/robots.txt",
        "https://ejemplo.com/publico",
    ]


def test_crawl_url_allows_site_without_robots_file(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url.endswith("/robots.txt"):
            return SimpleNamespace(text="", status_code=404, url=url)
        return SimpleNamespace(
            text="<html><body>Pagina publica</body></html>",
            status_code=200,
            url=url,
        )

    monkeypatch.setattr(crawler.requests, "get", fake_get)

    result = crawler.crawl_url("https://ejemplo.com/publico")

    assert result["status_code"] == 200
    assert calls == [
        "https://ejemplo.com/robots.txt",
        "https://ejemplo.com/publico",
    ]


def test_crawl_url_fails_closed_when_robots_cannot_be_fetched(monkeypatch):
    calls = []

    def fail(url, **kwargs):
        calls.append(url)
        raise requests.ConnectionError("robots no disponible")

    monkeypatch.setattr(crawler.requests, "get", fail)

    result = crawler.crawl_url("https://ejemplo.com/publico")

    assert result["status_code"] == 403
    assert "rastreo bloqueado" in result["error"]
    assert calls == ["https://ejemplo.com/robots.txt"]


def test_crawl_url_checks_robots_before_following_redirect(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url == "https://ejemplo.com/robots.txt":
            return SimpleNamespace(
                text="User-agent: *\nDisallow: /privado",
                status_code=200,
                headers={},
            )
        if url == "https://ejemplo.com/inicio":
            return SimpleNamespace(
                text="",
                status_code=302,
                headers={"Location": "https://otro.com/privado"},
            )
        if url == "https://otro.com/robots.txt":
            return SimpleNamespace(
                text="User-agent: *\nDisallow: /privado",
                status_code=200,
                headers={},
            )
        raise AssertionError(f"Unexpected request: {url}")

    monkeypatch.setattr(crawler.requests, "get", fake_get)

    result = crawler.crawl_url("https://ejemplo.com/inicio")

    assert result["status_code"] == 403
    assert "robots.txt" in result["error"]
    assert calls == [
        "https://ejemplo.com/robots.txt",
        "https://ejemplo.com/inicio",
        "https://otro.com/robots.txt",
    ]


def test_crawl_url_preserves_and_checks_redirect_destination(monkeypatch):
    calls = []

    def fake_get(url, **kwargs):
        calls.append(url)
        if url.endswith("/robots.txt"):
            return SimpleNamespace(
                text="User-agent: *\nDisallow:",
                status_code=200,
                headers={},
            )
        if url == "https://ejemplo.com/articulo":
            return SimpleNamespace(
                text="",
                status_code=301,
                headers={"Location": "/articulo/"},
            )
        return SimpleNamespace(
            text="<html><body>Articulo</body></html>",
            status_code=200,
            headers={"Content-Type": "text/html"},
        )

    monkeypatch.setattr(crawler.requests, "get", fake_get)

    result = crawler.crawl_url("https://ejemplo.com/articulo")

    assert result["status_code"] == 200
    assert result["url"] == "https://ejemplo.com/articulo/"
    assert calls == [
        "https://ejemplo.com/robots.txt",
        "https://ejemplo.com/articulo",
        "https://ejemplo.com/articulo/",
    ]


def test_crawl_url_does_not_index_non_html_content(monkeypatch):
    response = SimpleNamespace(
        text="%PDF-1.7",
        status_code=200,
        url="https://ejemplo.com/documento",
        headers={"Content-Type": "application/pdf"},
    )
    monkeypatch.setattr(crawler, "_is_allowed_by_robots", lambda url: (True, None))
    monkeypatch.setattr(crawler.requests, "get", lambda *args, **kwargs: response)

    result = crawler.crawl_url("https://ejemplo.com/documento")

    assert result["status_code"] == 200
    assert result["html"] == ""
    assert "no HTML" in result["error"]


def test_crawl_website_respects_depth_pages_and_same_domain(monkeypatch):
    pages = {
        "https://ejemplo.com": """
            <html><head><title>Inicio</title></head><body>
            Inicio<a href="/dos">Dos</a><a href="https://otro.com">Otro</a>
            </body></html>
        """,
        "https://ejemplo.com/dos": """
            <html><head><title>Dos</title></head><body>
            Segunda página<a href="/tres">Tres</a>
            </body></html>
        """,
        "https://ejemplo.com/tres": """
            <html><head><title>Tres</title></head><body>Tercera página</body></html>
        """,
    }

    def fake_crawl(url):
        html = pages.get(url, "")
        return {"html": html, "url": url, "status_code": 200 if html else 404}

    monkeypatch.setattr(crawler, "crawl_url", fake_crawl)

    documents = crawler.crawl_website("https://ejemplo.com", max_pages=2, max_depth=1)

    assert len(documents) == 2
    assert [document["url"] for document in documents] == [
        "https://ejemplo.com",
        "https://ejemplo.com/dos",
    ]


def test_crawl_website_max_pages_caps_attempted_visits(monkeypatch):
    visited_urls = []

    def fake_crawl(url):
        visited_urls.append(url)
        return {
            "html": f'<a href="/{len(visited_urls) + 1}"></a>',
            "url": url,
            "status_code": 200,
        }

    monkeypatch.setattr(crawler, "crawl_url", fake_crawl)

    documents = crawler.crawl_website(
        "https://ejemplo.com",
        max_pages=2,
        max_depth=10,
    )

    assert len(visited_urls) == 2
    assert documents == []


def test_run_crawler_indexes_documents_and_reports_summary(monkeypatch):
    documents = [
        {"id": "https://ejemplo.com/uno", "url": "https://ejemplo.com/uno"},
    ]
    monkeypatch.setattr(
        crawler,
        "_crawl_website_with_stats",
        lambda *args: {
            "documents": documents,
            "visited": 1,
            "errors": [],
        },
    )

    indexed_payload = []

    def fake_add(payload):
        indexed_payload.extend(payload)
        return True

    monkeypatch.setattr(crawler, "add_documents", fake_add)

    summary = crawler.run_crawler(
        ["https://ejemplo.com"],
        max_pages=10,
        max_depth=1,
    )

    assert summary["visited"] == 1
    assert summary["indexed"] == 1
    assert summary["indexadas"] == 1
    assert summary["errors"] == []
    assert indexed_payload == documents


def test_run_crawler_deduplicates_seed_urls_and_documents(monkeypatch):
    calls = []
    added_documents = []
    document = {
        "id": "https://ejemplo.com/articulo",
        "url": "https://ejemplo.com/articulo",
    }

    def fake_crawl(start_url, max_pages, max_depth):
        calls.append(start_url)
        return {"documents": [document], "visited": 1, "errors": []}

    monkeypatch.setattr(crawler, "_crawl_website_with_stats", fake_crawl)
    monkeypatch.setattr(
        crawler,
        "add_documents",
        lambda documents: added_documents.extend(documents) or True,
    )

    summary = crawler.run_crawler(
        ["https://ejemplo.com", "https://ejemplo.com/", "https://otro.com"],
        max_pages=3,
        max_depth=0,
    )

    assert calls == ["https://ejemplo.com", "https://otro.com"]
    assert summary["visited"] == 2
    assert summary["indexed"] == 1
    assert added_documents == [document]


def test_run_crawler_enforces_global_visit_limit(monkeypatch):
    calls = []

    def fake_crawl(start_url, max_pages, max_depth):
        calls.append((start_url, max_pages))
        return {"documents": [], "visited": max_pages, "errors": []}

    monkeypatch.setattr(crawler, "_crawl_website_with_stats", fake_crawl)

    summary = crawler.run_crawler(
        ["https://uno.ejemplo", "https://dos.ejemplo"],
        max_pages=2,
        max_depth=0,
    )

    assert calls == [("https://uno.ejemplo", 2)]
    assert summary["visited"] == 2


def test_run_crawler_reports_indexing_error(monkeypatch):
    documents = [
        {"id": "https://ejemplo.com/uno", "url": "https://ejemplo.com/uno"},
    ]
    monkeypatch.setattr(
        crawler,
        "_crawl_website_with_stats",
        lambda *args: {
            "documents": documents,
            "visited": 1,
            "errors": [],
        },
    )
    monkeypatch.setattr(
        crawler,
        "add_documents",
        lambda payload: (_ for _ in ()).throw(requests.ConnectionError("Solr caido")),
    )

    summary = crawler.run_crawler(
        ["https://ejemplo.com"],
        max_pages=10,
        max_depth=1,
    )

    assert summary["visited"] == 1
    assert summary["indexed"] == 0
    assert any("Solr" in error for error in summary["errors"])


def test_run_crawler_counts_visited_pages_and_http_errors(monkeypatch):
    def fake_crawl(url):
        if url == "https://ejemplo.com":
            return {
                "html": "<html><head><title>Inicio</title></head><body>Inicio"
                        "<a href='/sin-acceso'>Página</a></body></html>",
                "url": url,
                "status_code": 200,
            }
        return {"html": "", "url": url, "status_code": 404}

    monkeypatch.setattr(crawler, "crawl_url", fake_crawl)
    monkeypatch.setattr(crawler, "add_documents", lambda documents: True)

    summary = crawler.run_crawler(
        ["https://ejemplo.com"],
        max_pages=10,
        max_depth=1,
    )

    assert summary["visited"] == 2
    assert summary["indexed"] == 1
    assert any("HTTP 404" in error for error in summary["errors"])


def test_run_crawler_reports_false_indexing_result(monkeypatch):
    document = {"id": "https://ejemplo.com", "url": "https://ejemplo.com"}
    monkeypatch.setattr(
        crawler,
        "_crawl_website_with_stats",
        lambda *args: {"documents": [document], "visited": 1, "errors": []},
    )
    monkeypatch.setattr(crawler, "add_documents", lambda documents: False)

    summary = crawler.run_crawler(["https://ejemplo.com"], 1, 0)

    assert summary["indexed"] == 0
    assert any("no confirmó" in error for error in summary["errors"])


def test_solr_client_add_documents_posts_json(monkeypatch):
    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return FakeResponse()

    monkeypatch.setattr(solr_client.requests, "post", fake_post)

    client = solr_client.SolrClient("http://localhost:8983/solr/buscador_es")
    documents = [{"id": "https://ejemplo.com", "title": "Ejemplo"}]

    assert client.add_documents(documents) is True
    assert captured["url"].endswith("/buscador_es/update")
    assert captured["kwargs"]["json"] == documents
    assert captured["kwargs"]["params"] == {"commit": "true"}
