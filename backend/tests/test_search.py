"""Pruebas del motor de búsqueda (Persona 3).

1. UNITARIAS (sin Solr): se reemplaza ``execute_query`` por un Solr simulado
   que guarda los parámetros recibidos y devuelve una respuesta fija. Se
   comprueba qué se le pide a Solr y cómo se da formato a la respuesta.
2. DE CONFIGURACIÓN (sin Solr): ``solr/config/solrconfig.xml`` es válido y
   declara los componentes que usan Persona 3 y Persona 4.
3. DE INTEGRACIÓN con Solr real (solo con ``SOLR_INTEGRATION=1``).

Ejecutar desde ``backend/``:  python -m pytest tests/test_search.py -v
"""

import os
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from app.search import search_engine as se


# ===========================================================================
# Solr simulado
# ===========================================================================


def solr_response(docs=None, num_found=None, highlighting=None, facets=None):
    docs = docs or []
    response = {
        "responseHeader": {"status": 0},
        "response": {
            "numFound": len(docs) if num_found is None else num_found,
            "start": 0,
            "docs": docs,
        },
    }
    if highlighting is not None:
        response["highlighting"] = highlighting
    if facets is not None:
        response["facet_counts"] = {"facet_fields": facets}
    return response


@pytest.fixture
def fake_solr(monkeypatch):
    """Sustituye a Solr. ``fake_solr.calls`` guarda los parámetros enviados."""

    class FakeSolr:
        def __init__(self):
            self.calls = []
            self.response = solr_response()

        def __call__(self, params):
            self.calls.append(dict(params))
            return self.response

        @property
        def params(self):
            assert self.calls, "No se llamó a Solr"
            return self.calls[-1]

    fake = FakeSolr()
    monkeypatch.setattr(se, "execute_query", fake)
    return fake


DOC_1 = {
    "id": "https://ejemplo.com/python",
    "url": "https://ejemplo.com/python",
    "title": "Introducción a Python",
    "description": "Curso básico de <Python>",
    "domain": "ejemplo.com",
    "category": "tecnologia",
    "language": "es",
    "crawled_at": "2026-11-30T10:00:00Z",
    "score": 4.52,
}
DOC_2 = {
    "id": "https://otro.com/java",
    "url": "https://otro.com/java",
    "title": "Java",
    "description": "",
    "domain": "otro.com",
    "category": "programacion",
    "language": "es",
    "crawled_at": "2026-12-01T08:00:00.5Z",
    "score": 2.0,
}


# ===========================================================================
# 1. UNITARIAS
# ===========================================================================

# ---------------------------- Búsqueda general ----------------------------


def test_search_documents_builds_weighted_edismax_query(fake_solr):
    fake_solr.response = solr_response([DOC_1], num_found=25)

    result = se.search_documents("programación web", page=3, page_size=5)

    params = fake_solr.params
    assert params["defType"] == "edismax"
    assert params["q"] == "programación web"
    assert params["qf"] == "title^5 description^3 content^1"
    assert params["uf"] == "-*"
    assert params["start"] == 10 and params["rows"] == 5
    assert params["sort"] == "score desc,id asc"
    assert "score" in params["fl"].split(",")
    assert result["total_results"] == 25
    assert result["page"] == 3 and result["page_size"] == 5
    assert result["results"][0]["score"] == 4.52


def test_response_has_agreed_structure(fake_solr):
    fake_solr.response = solr_response([DOC_1])

    result = se.get_search_results("python")

    assert set(result) == {
        "query", "total_results", "page", "page_size",
        "results", "facets", "suggestions", "correction",
    }
    assert result["suggestions"] == [] and result["correction"] is None
    document = result["results"][0]
    for key in ("id", "title", "url", "description", "snippet", "score", "category", "domain"):
        assert key in document


@pytest.mark.parametrize("query", ["", "   ", None])
def test_empty_query_does_not_call_solr(fake_solr, query):
    for function in (se.search_documents, se.boolean_search, se.weighted_search):
        result = function(query)
        assert result["total_results"] == 0 and result["results"] == []
    assert se.get_search_results(query)["results"] == []
    assert se.filter_search(query, {"category": ["x"]})["results"] == []
    assert fake_solr.calls == []


def test_no_results_returns_empty_list(fake_solr):
    fake_solr.response = solr_response([], num_found=0)
    result = se.search_documents("zzzzzz")
    assert result["total_results"] == 0 and result["results"] == []


def test_match_all_query(fake_solr):
    se.search_documents("*:*")
    assert fake_solr.params["q"] == "*:*"
    assert fake_solr.params["defType"] == "lucene"


@pytest.mark.parametrize(
    ("page", "page_size"),
    [(0, 10), (-1, 10), (1, 0), (1, 101), ("a", 10)],
)
def test_invalid_pagination_raises(fake_solr, page, page_size):
    with pytest.raises(se.InvalidQueryError):
        se.search_documents("python", page=page, page_size=page_size)
    assert fake_solr.calls == []


def test_too_long_query_raises(fake_solr):
    with pytest.raises(se.InvalidQueryError):
        se.search_documents("a" * 501)


def test_invalid_query_error_is_value_error():
    assert issubclass(se.InvalidQueryError, ValueError)


@pytest.mark.parametrize(
    "malicious",
    [
        "id:* OR *:*",
        "{!func}sum(1,1)",
        "title:python^1000",
        "python\\",
        "content:[* TO *]",
        "_query_:\"{!lucene}*:*\"",
    ],
)
def test_free_text_escapes_lucene_syntax(fake_solr, malicious):
    se.search_documents(malicious)
    q = fake_solr.params["q"]
    # Ningún ":" ni "{" queda sin escapar: no hay consultas por campo ni
    # parámetros locales.
    for index, char in enumerate(q):
        if char in ":{}[]^*":
            assert q[index - 1] == "\\", q
    assert fake_solr.params["uf"] == "-*"


def test_free_text_keeps_balanced_phrases_and_drops_unbalanced_quotes(fake_solr):
    se.search_documents('"base de datos" relacional')
    assert fake_solr.params["q"] == '"base de datos" relacional'
    se.search_documents('base "de datos')
    assert '"' not in fake_solr.params["q"]


def test_sort_by_date_is_done_by_solr(fake_solr):
    se.search_documents("python", sort_by="date")
    assert fake_solr.params["sort"].startswith("crawled_at desc")


def test_invalid_sort_raises(fake_solr):
    with pytest.raises(se.InvalidQueryError):
        se.search_documents("python", sort_by="titulo")


# ---------------------------- Búsqueda booleana ---------------------------


@pytest.mark.parametrize(
    "query",
    [
        "python AND programación",
        "python OR java",
        "python NOT videojuegos",
        "python",
        '"inteligencia artificial" AND (python OR java)',
        "NOT videojuegos",
        "python and java",
        "((python))",
        "python AND NOT java",
        "python java",
    ],
)
def test_validate_boolean_query_accepts_valid_queries(query):
    assert se.validate_boolean_query(query) is True


@pytest.mark.parametrize(
    "query",
    [
        "",
        "AND python",
        "python AND",
        "python OR OR java",
        "(python AND java",
        "python AND java)",
        "()",
        '"python',
        '""',
        "NOT",
        "python NOT",
        "x " * 40,
        "(" * 10 + "python" + ")" * 10,
    ],
)
def test_validate_boolean_query_rejects_invalid_queries(query):
    assert se.validate_boolean_query(query) is False


@pytest.mark.parametrize(
    ("terms", "operator", "expected"),
    [
        (["python", "programación"], "AND", "python AND programación"),
        (["python", "java"], "OR", "python OR java"),
        (["python", "videojuegos"], "NOT", "python NOT videojuegos"),
        (["python", "videojuegos", "juegos"], "not", "python NOT videojuegos NOT juegos"),
        (["videojuegos"], "NOT", "NOT videojuegos"),
        (["inteligencia artificial", "python"], "AND", '"inteligencia artificial" AND python'),
        (["and", "  ", "java"], "OR", '"and" OR java'),
    ],
)
def test_build_boolean_query(terms, operator, expected):
    built = se.build_boolean_query(terms, operator)
    assert built == expected
    assert se.validate_boolean_query(built)


def test_build_boolean_query_rejects_bad_input():
    with pytest.raises(se.InvalidQueryError):
        se.build_boolean_query(["python"], "XOR")
    with pytest.raises(se.InvalidQueryError):
        se.build_boolean_query(["", "  "], "AND")


def _term(word, nosyn=False):
    suffix = "_nosyn" if nosyn else ""
    return (
        f'(title{suffix}:"{word}"^5 OR description{suffix}:"{word}"^3 '
        f'OR content{suffix}:"{word}"^1)'
    )


def test_boolean_and_renders_required_clauses(fake_solr):
    se.boolean_search("python AND programación")
    params = fake_solr.params
    assert params["defType"] == "lucene"
    assert params["q"] == f"(+{_term('python')} +{_term('programación')})"


def test_boolean_or(fake_solr):
    se.boolean_search("python OR java")
    assert fake_solr.params["q"] == f"({_term('python')} OR {_term('java')})"


def test_boolean_not_excludes(fake_solr):
    se.boolean_search("python NOT videojuegos")
    assert fake_solr.params["q"] == f"(+{_term('python')} -{_term('videojuegos')})"


def test_boolean_pure_negation_matches_everything_else(fake_solr):
    se.boolean_search("NOT videojuegos")
    assert fake_solr.params["q"] == f"(*:* -{_term('videojuegos')})"


def test_boolean_operator_parameter_joins_plain_terms(fake_solr):
    se.boolean_search("python videojuegos", operator="NOT")
    assert fake_solr.params["q"] == f"(+{_term('python')} -{_term('videojuegos')})"
    se.boolean_search("python java", operator="OR")
    assert fake_solr.params["q"] == f"({_term('python')} OR {_term('java')})"


def test_boolean_explicit_operators_win_over_parameter(fake_solr):
    se.boolean_search("python OR java", operator="AND")
    assert " OR " in fake_solr.params["q"]
    assert "+" not in fake_solr.params["q"]


def test_boolean_precedence_and_parentheses(fake_solr):
    se.boolean_search("a OR b AND c")
    assert fake_solr.params["q"] == f"({_term('a')} OR (+{_term('b')} +{_term('c')}))"
    se.boolean_search("(a OR b) AND c")
    assert fake_solr.params["q"] == f"(+({_term('a')} OR {_term('b')}) +{_term('c')})"


def test_boolean_terms_are_quoted_so_syntax_is_inert(fake_solr):
    se.boolean_search("title:x AND {!func}y")
    q = fake_solr.params["q"]
    assert 'title:"title:x"^5' in q
    assert '"{!func}y"' in q


def test_boolean_invalid_query_raises_without_calling_solr(fake_solr):
    with pytest.raises(se.InvalidQueryError):
        se.boolean_search("python AND (java")
    with pytest.raises(se.InvalidQueryError):
        se.boolean_search("python", operator="XOR")
    assert fake_solr.calls == []


def test_get_search_results_detects_uppercase_operators(fake_solr):
    se.get_search_results("python AND java")
    assert fake_solr.params["defType"] == "lucene"
    # En minúsculas es texto libre.
    se.get_search_results("python and java")
    assert fake_solr.params["defType"] == "edismax"


# ---------------------------- Relevancia ponderada ------------------------


def test_build_weighted_query_sets_qf():
    params = se.build_weighted_query("python", {"title": 10, "description": 2, "content": 0.5})
    assert params["defType"] == "edismax"
    assert params["qf"] == "title^10 description^2 content^0.5"


def test_build_weighted_query_defaults_and_zero_weights():
    assert se.build_weighted_query("python")["qf"] == "title^5 description^3 content^1"
    params = se.build_weighted_query("python", {"title": 0, "content": 2})
    assert params["qf"] == "content^2"


@pytest.mark.parametrize(
    "weights",
    [
        {"title": -1},
        {"title": 0, "content": 0},
        {"url": 3},
        {"title": "mucho"},
        {"title": float("nan")},
        {"title": 1000},
        {},
    ],
)
def test_build_weighted_query_rejects_invalid_weights(weights):
    with pytest.raises(se.InvalidQueryError):
        se.build_weighted_query("python", weights)


def test_weighted_search_uses_weights_and_score_order(fake_solr):
    fake_solr.response = solr_response([DOC_2, DOC_1])  # desordenados a propósito
    result = se.weighted_search("python", {"title": 1, "description": 1, "content": 8})
    assert fake_solr.params["qf"] == "title^1 description^1 content^8"
    assert fake_solr.params["sort"].startswith("score desc")
    assert [doc["score"] for doc in result["results"]] == [4.52, 2.0]


# ---------------------------- Facetas y filtros ---------------------------


def test_get_facets_parses_counts(fake_solr):
    fake_solr.response = solr_response(
        num_found=7,
        facets={
            "category": ["tecnologia", 5, "ciencia", 2],
            "domain": ["ejemplo.com", 7],
            "language": ["es", 7],
        },
    )
    facets = se.get_facets()
    params = fake_solr.params
    assert params["q"] == "*:*" and params["rows"] == 0
    assert params["facet"] == "true"
    assert params["facet.mincount"] == 1
    assert facets == {
        "category": {"tecnologia": 5, "ciencia": 2},
        "domain": {"ejemplo.com": 7},
        "language": {"es": 7},
    }
    assert list(facets["category"]) == ["tecnologia", "ciencia"]


def test_get_facets_with_query_and_selected_fields(fake_solr):
    fake_solr.response = solr_response(facets={"domain": {"a.com": 1}})
    assert se.get_facets("python", ["domain"]) == {"domain": {"a.com": 1}}
    assert fake_solr.params["facet.field"] == ["{!ex=flt_domain}domain"]
    assert fake_solr.params["defType"] == "edismax"
    with pytest.raises(se.InvalidQueryError):
        se.get_facets("python", ["content"])


def test_filter_search_uses_tagged_filters_and_excluded_facets(fake_solr):
    fake_solr.response = solr_response([DOC_1], facets={"category": ["tecnologia", 1]})
    result = se.filter_search(
        "python",
        {"category": ["tecnologia", 'ci"encia'], "domain": "ejemplo.com"},
    )
    params = fake_solr.params
    assert params["fq"] == [
        '{!tag=flt_category}category:("tecnologia" OR "ci\\"encia")',
        '{!tag=flt_domain}domain:("ejemplo.com")',
    ]
    assert params["facet.field"] == [
        "{!ex=flt_category}category",
        "{!ex=flt_domain}domain",
        "{!ex=flt_language}language",
    ]
    assert result["facets"] == {"category": {"tecnologia": 1}}


@pytest.mark.parametrize(
    "filters",
    [{"content": ["x"]}, {"category": ["x" * 201]}, ["category"]],
)
def test_filter_search_rejects_invalid_filters(fake_solr, filters):
    with pytest.raises(se.InvalidQueryError):
        se.filter_search("python", filters)


def test_empty_filter_values_are_ignored(fake_solr):
    se.get_search_results("python", filters={"category": ["", "  "], "domain": None})
    assert "fq" not in fake_solr.params


def test_get_search_results_without_facets(fake_solr):
    se.get_search_results("python", include_facets=False)
    assert "facet" not in fake_solr.params


# ---------------------------- Snippets ------------------------------------


def test_snippets_come_from_solr_highlighting(fake_solr):
    fake_solr.response = solr_response(
        [DOC_1, DOC_2],
        highlighting={
            DOC_1["id"]: {"content": ["La <mark>programación</mark> en Python"]},
            DOC_2["id"]: {},
        },
    )
    result = se.get_search_results("programación")
    params = fake_solr.params
    assert params["hl"] == "true"
    assert params["hl.fl"] == "content"
    assert params["hl.fragsize"] == 150
    assert params["hl.encoder"] == "html"
    snippets = {doc["id"]: doc["snippet"] for doc in result["results"]}
    assert snippets[DOC_1["id"]] == "La <mark>programación</mark> en Python"
    assert snippets[DOC_2["id"]] == ""  # sin resaltado ni descripción


def test_snippet_fallback_is_escaped_description(fake_solr):
    fake_solr.response = solr_response([DOC_1], highlighting={})
    result = se.search_documents("python")
    assert result["results"][0]["snippet"] == "Curso básico de &lt;Python&gt;"


def test_without_snippets_no_highlighting_is_requested(fake_solr):
    fake_solr.response = solr_response([DOC_1])
    result = se.get_search_results("python", include_snippets=False)
    assert "hl" not in fake_solr.params
    assert result["results"][0]["snippet"] == "Curso básico de &lt;Python&gt;"


def test_long_description_fallback_is_truncated(fake_solr):
    doc = dict(DOC_1, description="palabra " * 100)
    fake_solr.response = solr_response([doc])
    snippet = se.search_documents("python")["results"][0]["snippet"]
    assert len(snippet) <= se.SNIPPET_SIZE + 1 and snippet.endswith("…")


def test_generate_snippets(fake_solr):
    ids = [DOC_1["id"], 'https://x.com/a"b', DOC_1["id"]]
    fake_solr.response = solr_response(
        [{"id": DOC_1["id"]}],
        highlighting={DOC_1["id"]: {"content": ["<mark>python</mark> 3"]}},
    )
    snippets = se.generate_snippets("python", ids)
    params = fake_solr.params
    assert params["fq"] == 'id:("https://ejemplo.com/python" OR "https://x.com/a\\"b")'
    assert params["rows"] == 2 and params["hl"] == "true"
    assert snippets == {DOC_1["id"]: "<mark>python</mark> 3", 'https://x.com/a"b': ""}


def test_generate_snippets_empty_input(fake_solr):
    assert se.generate_snippets("", ["a"]) == {}
    assert se.generate_snippets("python", []) == {}
    assert fake_solr.calls == []
    with pytest.raises(se.InvalidQueryError):
        se.generate_snippets("python", [str(i) for i in range(101)])


# ---------------------------- Coordinación --------------------------------


def test_sort_results_by_relevance_and_date():
    old = dict(DOC_1, score=9.0, crawled_at="2026-11-30T10:00:00Z")
    new = dict(DOC_2, score=1.0, crawled_at="2026-11-30T10:00:00.5Z")
    undated = {"id": "x", "score": 5.0}
    assert [d["id"] for d in se.sort_results([new, undated, old], "relevance")] == [
        old["id"], "x", new["id"],
    ]
    # La fecha con milisegundos es posterior aunque como texto sea "menor".
    assert [d["id"] for d in se.sort_results([old, undated, new], "date")] == [
        new["id"], old["id"], "x",
    ]
    assert se.sort_results({"results": [new, old]})[0]["id"] == old["id"]
    with pytest.raises(se.InvalidQueryError):
        se.sort_results([old], "titulo")


def test_get_search_results_passes_everything_to_solr(fake_solr):
    se.get_search_results(
        "python",
        filters={"language": ["es"]},
        page=2,
        page_size=20,
        operator="OR",
        sort_by="date",
    )
    params = fake_solr.params
    assert params["defType"] == "lucene"
    assert params["start"] == 20 and params["rows"] == 20
    assert params["fq"] == ['{!tag=flt_language}language:("es")']
    assert params["sort"].startswith("crawled_at desc")
    assert params["facet"] == "true" and params["hl"] == "true"


def test_expand_synonyms_false_uses_nosyn_fields(fake_solr):
    se.get_search_results("coche", expand_synonyms=False)
    assert fake_solr.params["qf"] == "title_nosyn^5 description_nosyn^3 content_nosyn^1"
    se.get_search_results("coche AND rojo", expand_synonyms=False)
    assert fake_solr.params["q"] == f"(+{_term('coche', True)} +{_term('rojo', True)})"
    # El resaltado sigue usando el campo original.
    assert fake_solr.params["hl.fl"] == "content"


def test_query_is_never_expanded_in_python(fake_solr):
    """Los sinónimos los expande Solr (Persona 2); aquí no se duplican."""
    se.get_search_results("coche")
    assert fake_solr.params["q"] == "coche"


def test_api_contract_signatures():
    """Las firmas acordadas en el documento de división no cambian."""
    import inspect

    expected = {
        "search_documents": ["query", "page", "page_size", "sort_by"],
        "validate_boolean_query": ["query"],
        "build_boolean_query": ["terms", "operator"],
        "boolean_search": ["query", "operator", "page", "page_size"],
        "weighted_search": ["query", "field_weights", "page", "page_size"],
        "get_facets": ["query", "facet_fields"],
        "filter_search": ["query", "filters", "page", "page_size"],
        "generate_snippets": ["query", "document_ids"],
        "sort_results": ["results", "sort_by"],
        "get_search_results": [
            "query", "filters", "page", "page_size", "operator", "sort_by",
            "include_facets", "include_snippets", "expand_synonyms",
        ],
    }
    for name, parameters in expected.items():
        signature = inspect.signature(getattr(se, name))
        assert list(signature.parameters)[: len(parameters)] == parameters, name
    build = inspect.signature(se.build_weighted_query)
    assert list(build.parameters)[:2] == ["query", "field_weights"]


def test_api_routes_use_engine(fake_solr):
    """El endpoint de Persona 4 funciona con este motor."""
    from fastapi.testclient import TestClient

    from app.main import app

    fake_solr.response = solr_response(
        [DOC_1],
        highlighting={DOC_1["id"]: {"content": ["<mark>python</mark>"]}},
        facets={"category": ["tecnologia", 1]},
    )
    client = TestClient(app)
    body = client.get("/api/search", params={"query": "python"}).json()
    assert body["total_results"] == 1
    assert body["results"][0]["snippet"] == "<mark>python</mark>"
    assert body["facets"] == {"category": {"tecnologia": 1}}

    response = client.get(
        "/api/search/boolean", params={"query": "python java", "operator": "NOT"}
    )
    assert response.status_code == 200
    assert fake_solr.params["q"] == f"(+{_term('python')} -{_term('java')})"

    response = client.get(
        "/api/search/weighted", params={"query": "python", "title_weight": 0}
    )
    assert response.status_code == 200
    assert fake_solr.params["qf"] == "description^3 content^1"


# ===========================================================================
# 2. CONFIGURACIÓN DE SOLR
# ===========================================================================

CONFIG_DIR = Path(__file__).resolve().parents[2] / "solr" / "config"


@pytest.fixture(scope="module")
def solrconfig():
    return ET.parse(CONFIG_DIR / "solrconfig.xml").getroot()


def _handler(root, name):
    for handler in root.iter("requestHandler"):
        if handler.get("name") == name:
            return handler
    raise AssertionError(f"No existe el handler {name}")


def _defaults(handler):
    defaults = handler.find("lst[@name='defaults']")
    return {child.get("name"): (child.text or "") for child in defaults}


def test_solrconfig_select_handler(solrconfig):
    select = _handler(solrconfig, "/select")
    defaults = _defaults(select)
    assert defaults["df"] == "content"
    assert defaults["hl.fl"] == "content"
    assert defaults["hl.fragsize"] == "150"
    assert defaults["hl.method"] == "unified"
    # No se fija defType para no cambiar las consultas content:(...) de
    # Persona 1 y Persona 2.
    assert "defType" not in defaults
    last = [s.text for s in select.findall("arr[@name='last-components']/str")]
    assert "spellcheck" in last


def test_solrconfig_spellcheck_and_suggest(solrconfig):
    components = {c.get("name"): c for c in solrconfig.iter("searchComponent")}
    spell = components["spellcheck"]
    assert spell.get("class") == "solr.SpellCheckComponent"
    assert spell.findtext("str[@name='queryAnalyzerFieldType']") == "text_spell"
    assert spell.findtext("lst/str[@name='field']") == "spell"

    suggest = components["suggest"]
    assert suggest.get("class") == "solr.SuggestComponent"
    assert suggest.findtext("lst/str[@name='field']") == "title"
    handler = _handler(solrconfig, "/suggest")
    assert _defaults(handler)["suggest.dictionary"] == suggest.findtext(
        "lst/str[@name='name']"
    )


def test_solrconfig_does_not_reference_generic_schema(solrconfig):
    # ElementTree descarta los comentarios: solo se revisa la configuración.
    text = ET.tostring(solrconfig, encoding="unicode")
    assert "text_general" not in text and "_text_" not in text
    assert "add-unknown-fields-to-the-schema" not in text
    factory = solrconfig.find("schemaFactory")
    assert factory.findtext("str[@name='managedSchemaResourceName']") == "managed-schema"


def test_solrconfig_fields_exist_in_schema():
    """Los campos y tipos que usa solrconfig.xml existen en managed-schema.

    Se omite mientras managed-schema sea la plantilla vacía (antes de
    integrar el trabajo de Persona 2).
    """
    schema_text = (CONFIG_DIR / "managed-schema").read_text(encoding="utf-8")
    if "<schema" not in schema_text:
        pytest.skip("managed-schema aún no tiene el esquema de Persona 2")
    schema = ET.fromstring(schema_text)
    fields = {f.get("name") for f in schema.iter("field")}
    types = {t.get("name") for t in schema.iter("fieldType")}
    used_fields = {"content", "title", "spell"} | set(se.FACET_FIELDS) | {"crawled_at", "id"}
    used_fields |= {f"{f}{se.NOSYN_SUFFIX}" for f in se.SEARCH_FIELDS}
    assert used_fields <= fields
    assert "text_spell" in types


# ===========================================================================
# 3. INTEGRACIÓN CON SOLR REAL
# ===========================================================================
# Activar con:  SOLR_INTEGRATION=1 python -m pytest tests -v
# Requiere Solr con el core "buscador_es" creado con solr/config (incluido el
# managed-schema de Persona 2). Escribe documentos con id "test-persona3-*" y
# los borra al terminar, también si una prueba falla. Usa palabras inventadas
# (quetzalbit, xolotron, tlacuachin) para no depender del corpus real.

integration = pytest.mark.skipif(
    os.getenv("SOLR_INTEGRATION") != "1",
    reason="Define SOLR_INTEGRATION=1 para probar contra Solr real",
)

TEST_DOCS = [
    {
        "id": "test-persona3-1",
        "url": "https://a.persona3.test/guia",
        "title": "Guía de quetzalbit para principiantes",
        "description": "Aprende xolotron paso a paso",
        "content": "El quetzalbit y el xolotron se usan juntos en proyectos "
                   "de programación. " + "Texto de relleno. " * 30,
        "domain": "a.persona3.test",
        "category": "pruebas-p3-a",
        "language": "es",
        "crawled_at": "2026-01-01T00:00:00Z",
    },
    {
        "id": "test-persona3-2",
        "url": "https://b.persona3.test/manual",
        "title": "Manual de xolotron",
        "description": "Referencia de quetzalbit",
        "content": "Solo se explica el xolotron.",
        "domain": "b.persona3.test",
        "category": "pruebas-p3-a",
        "language": "es",
        "crawled_at": "2026-06-01T00:00:00Z",
    },
    {
        "id": "test-persona3-3",
        "url": "https://b.persona3.test/tlacuachin",
        "title": "Tlacuachin avanzado",
        "description": "",
        "content": "El tlacuachin se combina con quetzalbit.",
        "domain": "b.persona3.test",
        "category": "pruebas-p3-b",
        "language": "es",
        "crawled_at": "2026-12-01T00:00:00Z",
    },
    {
        "id": "test-persona3-4",
        "url": "https://c.persona3.test/autos",
        "title": "Automóvil zorvantico",
        "description": "",
        "content": "Un automóvil zorvantico muy rápido.",
        "domain": "c.persona3.test",
        "category": "pruebas-p3-b",
        "language": "es",
        "crawled_at": "2026-12-01T00:00:00Z",
    },
]


@pytest.fixture(scope="module")
def indexed_docs():
    import requests

    from app.config import REQUEST_TIMEOUT, SOLR_BASE_URL
    from app.solr_client import add_documents

    def delete():
        requests.post(
            f"{SOLR_BASE_URL}/update",
            params={"commit": "true"},
            json={"delete": {"query": "id:test-persona3-*"}},
            timeout=REQUEST_TIMEOUT,
        ).raise_for_status()

    delete()
    assert add_documents(TEST_DOCS) is True
    yield
    delete()


def _ids(result):
    return [doc["id"] for doc in result["results"]]


@integration
@pytest.mark.parametrize(
    ("query", "operator", "expected"),
    [
        ("quetzalbit AND xolotron", "AND", {"test-persona3-1", "test-persona3-2"}),
        ("quetzalbit OR tlacuachin", "AND", {"test-persona3-1", "test-persona3-2", "test-persona3-3"}),
        ("quetzalbit NOT xolotron", "AND", {"test-persona3-3"}),
        ("quetzalbit xolotron", "NOT", {"test-persona3-3"}),
        ("(xolotron OR tlacuachin) AND NOT guía", "AND", {"test-persona3-2", "test-persona3-3"}),
    ],
)
def test_integration_boolean(indexed_docs, query, operator, expected):
    result = se.boolean_search(query, operator=operator, page_size=50)
    assert set(_ids(result)) == expected


@integration
def test_integration_weighted_changes_order(indexed_docs):
    title_first = se.weighted_search("quetzalbit", {"title": 10, "description": 1, "content": 1})
    assert _ids(title_first)[0] == "test-persona3-1"
    description_only = se.weighted_search("quetzalbit", {"title": 0, "description": 10, "content": 0})
    assert _ids(description_only) == ["test-persona3-2"]
    scores = [doc["score"] for doc in title_first["results"]]
    assert scores == sorted(scores, reverse=True)


@integration
def test_integration_facets_and_filters(indexed_docs):
    result = se.get_search_results(
        "quetzalbit", filters={"category": ["pruebas-p3-a"]}, page_size=50
    )
    assert set(_ids(result)) == {"test-persona3-1", "test-persona3-2"}
    assert result["total_results"] == 2
    # La faceta de categoría ignora su propio filtro...
    assert result["facets"]["category"] == {"pruebas-p3-a": 2, "pruebas-p3-b": 1}
    # ...pero las demás facetas respetan el filtro de categoría.
    assert result["facets"]["domain"] == {"a.persona3.test": 1, "b.persona3.test": 1}

    facets = se.get_facets("quetzalbit")
    assert facets["category"] == {"pruebas-p3-a": 2, "pruebas-p3-b": 1}


@integration
def test_integration_snippets_highlight_terms(indexed_docs):
    result = se.search_documents("quetzalbit", page_size=50)
    snippet = {doc["id"]: doc["snippet"] for doc in result["results"]}["test-persona3-1"]
    assert "<mark>quetzalbit</mark>" in snippet.lower()
    assert len(snippet.replace("<mark>", "").replace("</mark>", "")) <= 250

    snippets = se.generate_snippets("tlacuachin", ["test-persona3-3", "test-persona3-2"])
    assert "<mark>" in snippets["test-persona3-3"].lower()
    assert snippets["test-persona3-2"] == ""


@integration
def test_integration_pagination_and_date_sort(indexed_docs):
    pages = [se.search_documents("quetzalbit", page=p, page_size=1) for p in (1, 2, 3)]
    ids = [_ids(page)[0] for page in pages]
    assert len(set(ids)) == 3
    assert all(page["total_results"] == 3 for page in pages)

    by_date = se.get_search_results("quetzalbit", sort_by="date", page_size=50)
    assert _ids(by_date) == ["test-persona3-3", "test-persona3-2", "test-persona3-1"]


@integration
def test_integration_accents_and_synonyms(indexed_docs):
    # Sin acento y en plural también encuentra "Guía".
    assert "test-persona3-1" in _ids(se.search_documents("guias quetzalbit"))
    # "coche" es sinónimo de "automóvil" en synonyms_es.txt (Persona 2).
    assert "test-persona3-4" in _ids(se.get_search_results("coche zorvantico"))
    assert _ids(se.get_search_results("coche zorvantico", expand_synonyms=False)) == []


@integration
def test_integration_no_results_and_invalid(indexed_docs):
    assert se.search_documents("palabrainexistentexyz")["total_results"] == 0
    with pytest.raises(se.InvalidQueryError):
        se.boolean_search("quetzalbit AND (")
