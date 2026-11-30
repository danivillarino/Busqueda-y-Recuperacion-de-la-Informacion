from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.search import search_engine


client = TestClient(app)


def test_search_endpoint_adapts_engine_response(monkeypatch):
    observed = {}

    def fake_search(query, **kwargs):
        observed["query"] = query
        observed.update(kwargs)
        return {
            "total_results": 1,
            "results": [
                {
                    "id": "doc-1",
                    "title": "Resultado",
                    "url": "https://ejemplo.com",
                    "description": "Resumen",
                    "score": 2.5,
                }
            ],
            "facets": {"category": []},
        }

    monkeypatch.setattr(
        search_engine,
        "get_search_results",
        fake_search,
        raising=False,
    )

    response = client.get(
        "/api/search",
        params=[
            ("query", "prueba"),
            ("page", "2"),
            ("page_size", "5"),
            ("category", "tecnologia"),
            ("domain", "ejemplo.com"),
        ],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "prueba"
    assert body["total_results"] == 1
    assert body["page"] == 2
    assert body["page_size"] == 5
    assert body["results"][0]["snippet"] == "Resumen"
    assert observed["filters"] == {
        "category": ["tecnologia"],
        "domain": ["ejemplo.com"],
    }


def test_boolean_endpoint_passes_operator_to_search_engine(monkeypatch):
    observed = {}

    def fake_search(query, operator, page, page_size):
        observed.update(
            query=query,
            operator=operator,
            page=page,
            page_size=page_size,
        )
        return {"total_results": 0, "results": []}

    monkeypatch.setattr(
        search_engine,
        "boolean_search",
        fake_search,
        raising=False,
    )

    response = client.get(
        "/api/search/boolean",
        params={"query": "python datos", "operator": "OR"},
    )

    assert response.status_code == 200
    assert observed == {
        "query": "python datos",
        "operator": "OR",
        "page": 1,
        "page_size": 10,
    }


def test_search_validates_pagination():
    response = client.get(
        "/api/search",
        params={"query": "prueba", "page_size": 0},
    )
    assert response.status_code == 422


def test_health_endpoint_reports_solr_status(monkeypatch):
    monkeypatch.setattr(
        routes,
        "check_solr_connection",
        lambda: {"ok": True, "url": "http://localhost:8983/solr/buscador_es"},
    )

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["solr"]["ok"] is True


def test_crawler_endpoint_is_disabled_by_default(monkeypatch):
    monkeypatch.setattr(routes, "ENABLE_CRAWLER_API", False)

    response = client.post(
        "/api/crawler/run",
        json={"start_urls": ["https://www.gob.mx/"], "max_pages": 1},
    )

    assert response.status_code == 404
    assert "deshabilitado" in response.json()["detail"]
