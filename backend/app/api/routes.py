from typing import Dict, List, Literal, Optional
from urllib.parse import urlsplit

import requests
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl

from app.config import (
    CRAWLER_ALLOWED_HOSTS,
    ENABLE_CRAWLER_API,
)
from app.crawler.crawler import run_crawler
from app.solr_client import check_solr_connection
from app.suggestions import suggestions as suggestion_module


router = APIRouter(prefix="/api")
SEARCH_FIELDS = {"title", "description", "content"}
FILTER_FIELDS = {"category", "domain", "language"}
SORT_OPTIONS = {"relevance", "date"}
SEARCH_TYPES = {"normal", "boolean", "weighted", "facets"}


class CrawlerRequest(BaseModel):
    start_urls: List[HttpUrl] = Field(min_length=1, max_length=10)
    max_pages: int = Field(default=10, ge=1, le=500)
    max_depth: int = Field(default=1, ge=0, le=5)


def validate_search_parameters(request_data: Dict) -> Dict:
    query = request_data.get("query")
    if not isinstance(query, str) or not query.strip():
        raise HTTPException(status_code=422, detail="query no puede estar vacía")
    query = query.strip()
    if len(query) > 500:
        raise HTTPException(status_code=422, detail="query supera 500 caracteres")

    try:
        page = int(request_data.get("page", 1))
        page_size = int(request_data.get("page_size", 10))
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=422,
            detail="page y page_size deben ser enteros",
        ) from exc
    if page < 1:
        raise HTTPException(status_code=422, detail="page debe ser mayor que 0")
    if page_size < 1 or page_size > 100:
        raise HTTPException(
            status_code=422,
            detail="page_size debe estar entre 1 y 100",
        )

    search_type = request_data.get("search_type", "normal")
    if search_type not in SEARCH_TYPES:
        raise HTTPException(status_code=422, detail="Tipo de búsqueda inválido")

    sort_by = request_data.get("sort_by", "relevance")
    if sort_by not in SORT_OPTIONS:
        raise HTTPException(status_code=422, detail="sort_by inválido")

    filters = request_data.get("filters") or {}
    if not isinstance(filters, dict) or set(filters) - FILTER_FIELDS:
        raise HTTPException(
            status_code=422,
            detail="Los filtros permitidos son category, domain y language",
        )
    normalized_filters = {
        field: [value.strip() for value in values if value.strip()]
        if isinstance(values, list)
        else [str(values).strip()]
        for field, values in filters.items()
    }
    if any(not values or any(len(value) > 200 for value in values) for values in normalized_filters.values()):
        raise HTTPException(status_code=422, detail="Valor de filtro inválido")

    operator = str(request_data.get("operator", "AND")).upper()
    if operator not in {"AND", "OR", "NOT"}:
        raise HTTPException(status_code=422, detail="operator debe ser AND, OR o NOT")

    weights = request_data.get("field_weights") or {
        "title": 5.0,
        "description": 3.0,
        "content": 1.0,
    }
    if not isinstance(weights, dict) or set(weights) - SEARCH_FIELDS:
        raise HTTPException(status_code=422, detail="field_weights contiene campos inválidos")
    try:
        normalized_weights = {field: float(value) for field, value in weights.items()}
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Pesos de campo inválidos") from exc
    if (
        not normalized_weights
        or any(value < 0 or value > 20 for value in normalized_weights.values())
        or not any(normalized_weights.values())
    ):
        raise HTTPException(
            status_code=422,
            detail="Los pesos deben estar entre 0 y 20 y alguno debe ser positivo",
        )

    return {
        "query": query,
        "page": page,
        "page_size": page_size,
        "sort_by": sort_by,
        "filters": normalized_filters,
        "operator": operator,
        "field_weights": normalized_weights,
        "search_type": search_type,
        "include_facets": bool(request_data.get("include_facets", True)),
        "include_snippets": bool(request_data.get("include_snippets", True)),
        "expand_synonyms": bool(request_data.get("expand_synonyms", True)),
    }


def format_search_response(
    results: Dict,
    query: Optional[str] = None,
    page: Optional[int] = None,
    page_size: Optional[int] = None,
) -> Dict:
    if not isinstance(results, dict):
        raise HTTPException(status_code=502, detail="El motor devolvió una respuesta inválida")

    documents = results.get("results", results.get("documents", []))
    if not isinstance(documents, list):
        raise HTTPException(status_code=502, detail="La lista de resultados es inválida")

    formatted_results = []
    for document in documents:
        if not isinstance(document, dict):
            continue
        item = dict(document)
        item.setdefault("id", item.get("url", ""))
        item.setdefault("url", "")
        item.setdefault("title", "Sin título")
        item.setdefault("snippet", item.get("description", ""))
        item.setdefault("score", 0.0)
        formatted_results.append(item)

    total_results = results.get(
        "total_results",
        results.get("total", results.get("numFound", len(formatted_results))),
    )
    try:
        total_results = int(total_results)
    except (TypeError, ValueError):
        total_results = len(formatted_results)

    return {
        "query": results.get("query", query or ""),
        "total_results": total_results,
        "page": int(results.get("page", page or 1)),
        "page_size": int(results.get("page_size", page_size or 10)),
        "results": formatted_results,
        "facets": results.get("facets") or {},
        "suggestions": results.get("suggestions") or [],
        "correction": results.get("correction"),
    }


def _engine_function(name: str):
    from app.search import search_engine

    function = getattr(search_engine, name, None)
    if not callable(function):
        raise HTTPException(
            status_code=503,
            detail=f"El motor de búsqueda aún no implementa {name}()",
        )
    return function


def handle_search_request(request_data: Dict) -> Dict:
    params = validate_search_parameters(request_data)
    try:
        if params["search_type"] == "boolean":
            results = _engine_function("boolean_search")(
                params["query"],
                operator=params["operator"],
                page=params["page"],
                page_size=params["page_size"],
            )
        elif params["search_type"] == "weighted":
            results = _engine_function("weighted_search")(
                params["query"],
                field_weights=params["field_weights"],
                page=params["page"],
                page_size=params["page_size"],
            )
        else:
            results = _engine_function("get_search_results")(
                params["query"],
                filters=params["filters"] or None,
                page=params["page"],
                page_size=params["page_size"],
                operator=None,
                sort_by=params["sort_by"],
                include_facets=params["include_facets"] or params["search_type"] == "facets",
                include_snippets=params["include_snippets"],
                expand_synonyms=params["expand_synonyms"],
            )
    except HTTPException:
        raise
    except requests.Timeout as exc:
        raise HTTPException(status_code=504, detail="Solr agotó el tiempo de espera") from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="Error al consultar Solr") from exc

    return format_search_response(
        results,
        query=params["query"],
        page=params["page"],
        page_size=params["page_size"],
    )


def check_api_health() -> Dict:
    solr_status = check_solr_connection()
    solr_ok = bool(solr_status.get("ok"))
    return {
        "status": "ok" if solr_ok else "degraded",
        "backend": "ok",
        "solr": solr_status,
    }


def _filters(category: Optional[List[str]], domain: Optional[List[str]], language: Optional[str]):
    filters = {}
    if category:
        filters["category"] = category
    if domain:
        filters["domain"] = domain
    if language:
        filters["language"] = [language]
    return filters


def _search_request_data(
    query: str,
    page: int,
    page_size: int,
    sort_by: str,
    category: Optional[List[str]],
    domain: Optional[List[str]],
    language: Optional[str],
    search_type: str = "normal",
    operator: str = "AND",
    field_weights: Optional[Dict[str, float]] = None,
) -> Dict:
    return {
        "query": query,
        "page": page,
        "page_size": page_size,
        "sort_by": sort_by,
        "filters": _filters(category, domain, language),
        "search_type": search_type,
        "operator": operator,
        "field_weights": field_weights,
    }


@router.get("/health")
def health():
    return check_api_health()


@router.get("/search")
def search(
    query: str = Query(..., min_length=1, max_length=500),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    sort_by: Literal["relevance", "date"] = "relevance",
    category: Optional[List[str]] = Query(None),
    domain: Optional[List[str]] = Query(None),
    language: Optional[str] = None,
):
    return handle_search_request(
        _search_request_data(query, page, page_size, sort_by, category, domain, language)
    )


@router.get("/search/boolean")
def boolean_search(
    query: str = Query(..., min_length=1, max_length=500),
    operator: Literal["AND", "OR", "NOT"] = "AND",
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    request_data = _search_request_data(
        query, page, page_size, "relevance", None, None, None, "boolean", operator
    )
    return handle_search_request(request_data)


@router.get("/search/weighted")
def weighted_search(
    query: str = Query(..., min_length=1, max_length=500),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    title_weight: float = Query(5.0, ge=0, le=20),
    description_weight: float = Query(3.0, ge=0, le=20),
    content_weight: float = Query(1.0, ge=0, le=20),
):
    weights = {
        "title": title_weight,
        "description": description_weight,
        "content": content_weight,
    }
    request_data = _search_request_data(
        query, page, page_size, "relevance", None, None, None, "weighted",
        field_weights=weights,
    )
    return handle_search_request(request_data)


@router.get("/search/facets")
def facet_search(
    query: str = Query(..., min_length=1, max_length=500),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    category: Optional[List[str]] = Query(None),
    domain: Optional[List[str]] = Query(None),
    language: Optional[str] = None,
):
    request_data = _search_request_data(
        query, page, page_size, "relevance", category, domain, language, "facets"
    )
    return handle_search_request(request_data)


@router.get("/search/suggestions")
def search_suggestions(
    prefix: str = Query(..., min_length=1, max_length=200),
    limit: int = Query(10, ge=1, le=20),
):
    try:
        suggestions = suggestion_module.get_search_suggestions(prefix, limit)
    except requests.Timeout as exc:
        raise HTTPException(status_code=504, detail="Solr agotó el tiempo de espera") from exc
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail="SuggestComponent no está disponible en Solr",
        ) from exc
    return suggestion_module.format_suggestions(suggestions)


@router.get("/search/spellcheck")
def search_spellcheck(query: str = Query(..., min_length=1, max_length=500)):
    try:
        return suggestion_module.check_query_spelling(query)
    except requests.Timeout as exc:
        raise HTTPException(status_code=504, detail="Solr agotó el tiempo de espera") from exc
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail="SpellCheckComponent no está disponible") from exc


@router.post("/crawler/run")
def crawler_run(request: CrawlerRequest):
    if not ENABLE_CRAWLER_API:
        raise HTTPException(
            status_code=404,
            detail="El endpoint de crawling está deshabilitado",
        )
    if not CRAWLER_ALLOWED_HOSTS:
        raise HTTPException(
            status_code=503,
            detail="Configura CRAWLER_ALLOWED_HOSTS antes de habilitar el crawler",
        )

    urls = [str(url) for url in request.start_urls]
    for url in urls:
        host = urlsplit(url).hostname or ""
        if not any(
            host == allowed or host.endswith(f".{allowed}")
            for allowed in CRAWLER_ALLOWED_HOSTS
        ):
            raise HTTPException(
                status_code=403,
                detail=f"El dominio {host} no está permitido para crawling",
            )
    return run_crawler(urls, request.max_pages, request.max_depth)
