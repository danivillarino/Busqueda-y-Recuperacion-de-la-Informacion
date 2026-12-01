"""Persona 3: motor de búsqueda y recuperación de información.

Todas las consultas pasan por ``app.solr_client.execute_query`` (``/select``)
sobre la colección acordada (``buscador_es``). Este módulo solo construye los
parámetros de Solr y da formato a la respuesta: la relevancia la calcula Solr
(``score``), los snippets los genera el HighlightComponent y los sinónimos los
expande el analizador ``text_es`` de Persona 2.

Seguridad de las consultas
--------------------------
El texto del usuario nunca se concatena tal cual en la consulta:

* Búsqueda general y ponderada: ``edismax`` con ``uf=-*`` (no se permiten
  consultas por campo como ``id:*``) y todos los caracteres especiales de
  Lucene escapados. Las frases entre comillas se respetan si están balanceadas.
* Búsqueda booleana: la consulta se analiza con una gramática propia
  (términos, frases, paréntesis, AND/OR/NOT). Si no es válida se lanza
  ``InvalidQueryError``. Si es válida se vuelve a escribir desde el árbol
  sintáctico, con cada término entre comillas y con los campos y pesos
  fijados por el backend, de modo que el usuario no puede inyectar campos,
  parámetros locales (``{!...}``) ni funciones.
* Los filtros solo aceptan ``category``, ``domain`` y ``language`` y sus
  valores se envían entre comillas escapadas.
"""

from __future__ import annotations

import html
import math
import re
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from app.solr_client import execute_query


# --------------------------------------------------------------------------
# Configuración acordada
# --------------------------------------------------------------------------

SEARCH_FIELDS: Tuple[str, ...] = ("title", "description", "content")
DEFAULT_FIELD_WEIGHTS: Dict[str, float] = {
    "title": 5.0,
    "description": 3.0,
    "content": 1.0,
}
# Campos sin sinónimos (copyField de Persona 2) para expand_synonyms=False.
NOSYN_SUFFIX = "_nosyn"

FACET_FIELDS: Tuple[str, ...] = ("category", "domain", "language")
FILTER_FIELDS = frozenset(FACET_FIELDS)
SORT_OPTIONS: Tuple[str, ...] = ("relevance", "date")
BOOLEAN_OPERATORS: Tuple[str, ...] = ("AND", "OR", "NOT")

RESULT_FIELDS = "id,url,title,description,domain,category,language,crawled_at,score"
SNIPPET_FIELD = "content"
SNIPPET_SIZE = 150
HIGHLIGHT_PRE = "<mark>"
HIGHLIGHT_POST = "</mark>"

MATCH_ALL = "*:*"
# 1-2 términos: todos obligatorios; 3-5: todos menos uno; más de 5: 75 %.
MIN_SHOULD_MATCH = "2<-1 5<75%"
FACET_LIMIT = 50

MAX_QUERY_LENGTH = 500
MAX_PAGE_SIZE = 100
MAX_FILTER_VALUE_LENGTH = 200
MAX_BOOLEAN_TERMS = 32
MAX_BOOLEAN_DEPTH = 8
MAX_FIELD_WEIGHT = 100.0
MAX_SNIPPET_IDS = 100


class InvalidQueryError(ValueError):
    """Consulta o parámetro inválido (la API debería responder 422)."""


# --------------------------------------------------------------------------
# Utilidades de escape y validación
# --------------------------------------------------------------------------

_LUCENE_SPECIAL = re.compile(r'([+\-&|!(){}\[\]^"~*?:\\/])')
# Operadores escritos en mayúsculas (detección en la búsqueda general).
_OPERATOR_WORD = re.compile(r"(?<!\S)(?:AND|OR|NOT)(?!\S)")
# En la búsqueda booleana también se aceptan en minúsculas.
_OPERATOR_WORD_ANY_CASE = re.compile(r"(?<!\S)(?:AND|OR|NOT)(?!\S)", re.IGNORECASE)


def _escape_term(text: str) -> str:
    """Escapa todos los caracteres con significado especial en Lucene."""
    return _LUCENE_SPECIAL.sub(r"\\\1", text)


def _quote(text: str) -> str:
    """Devuelve ``text`` como frase de Lucene (entre comillas, escapada)."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _clean_query(query: Optional[str]) -> str:
    if query is None:
        return ""
    if not isinstance(query, str):
        raise InvalidQueryError("La consulta debe ser texto")
    query = " ".join(query.split())
    if len(query) > MAX_QUERY_LENGTH:
        raise InvalidQueryError(f"La consulta supera {MAX_QUERY_LENGTH} caracteres")
    return query


def _is_match_all(query: str) -> bool:
    return query in (MATCH_ALL, "*")


def _validate_paging(page: Any, page_size: Any) -> Tuple[int, int]:
    try:
        page = int(page)
        page_size = int(page_size)
    except (TypeError, ValueError) as exc:
        raise InvalidQueryError("page y page_size deben ser enteros") from exc
    if page < 1:
        raise InvalidQueryError("page debe ser mayor o igual a 1")
    if not 1 <= page_size <= MAX_PAGE_SIZE:
        raise InvalidQueryError(f"page_size debe estar entre 1 y {MAX_PAGE_SIZE}")
    return page, page_size


def _validate_sort(sort_by: Optional[str]) -> str:
    sort_by = sort_by or "relevance"
    if sort_by not in SORT_OPTIONS:
        raise InvalidQueryError("sort_by debe ser 'relevance' o 'date'")
    return sort_by


def _validate_weights(field_weights: Optional[Mapping[str, Any]]) -> Dict[str, float]:
    if field_weights is None:
        return dict(DEFAULT_FIELD_WEIGHTS)
    if not isinstance(field_weights, Mapping) or not field_weights:
        raise InvalidQueryError("field_weights debe ser un diccionario no vacío")
    unknown = set(field_weights) - set(SEARCH_FIELDS)
    if unknown:
        raise InvalidQueryError(
            f"Campos no permitidos en field_weights: {', '.join(sorted(unknown))}"
        )
    weights: Dict[str, float] = {}
    for field in SEARCH_FIELDS:
        if field not in field_weights:
            continue
        try:
            value = float(field_weights[field])
        except (TypeError, ValueError) as exc:
            raise InvalidQueryError(f"Peso inválido para {field}") from exc
        if not math.isfinite(value) or value < 0 or value > MAX_FIELD_WEIGHT:
            raise InvalidQueryError(
                f"El peso de {field} debe estar entre 0 y {MAX_FIELD_WEIGHT:g}"
            )
        if value > 0:  # Un peso 0 significa "no buscar en este campo".
            weights[field] = value
    if not weights:
        raise InvalidQueryError("Al menos un peso debe ser mayor que 0")
    return weights


def _field_name(field: str, expand_synonyms: bool) -> str:
    return field if expand_synonyms else f"{field}{NOSYN_SUFFIX}"


def _qf(weights: Mapping[str, float], expand_synonyms: bool) -> str:
    return " ".join(
        f"{_field_name(field, expand_synonyms)}^{weight:g}"
        for field, weight in weights.items()
    )


def _normalize_filters(
    filters: Optional[Mapping[str, Any]],
) -> Dict[str, List[str]]:
    if not filters:
        return {}
    if not isinstance(filters, Mapping):
        raise InvalidQueryError("filters debe ser un diccionario")
    normalized: Dict[str, List[str]] = {}
    for field, raw_values in filters.items():
        if field not in FILTER_FIELDS:
            raise InvalidQueryError(
                "Los filtros permitidos son: " + ", ".join(FACET_FIELDS)
            )
        if raw_values is None:
            continue
        if isinstance(raw_values, (str, int, float)):
            raw_values = [raw_values]
        values: List[str] = []
        for value in raw_values:
            text = str(value).strip()
            if not text:
                continue
            if len(text) > MAX_FILTER_VALUE_LENGTH:
                raise InvalidQueryError(f"Valor de filtro demasiado largo en {field}")
            if text not in values:
                values.append(text)
        if values:
            normalized[field] = values
    return normalized


def _filter_queries(filters: Mapping[str, Sequence[str]]) -> List[str]:
    """Un ``fq`` por campo (AND entre campos, OR entre valores del mismo campo).

    Cada ``fq`` lleva una etiqueta para que su propia faceta lo excluya
    (``{!ex=...}``) y así los conteos no se alteren al seleccionar un valor.
    """
    queries = []
    for field, values in filters.items():
        joined = " OR ".join(_quote(value) for value in values)
        queries.append(f"{{!tag=flt_{field}}}{field}:({joined})")
    return queries


# --------------------------------------------------------------------------
# Texto libre (búsqueda general y ponderada)
# --------------------------------------------------------------------------


def _split_terms(query: str) -> List[str]:
    """Divide el texto en términos y frases (las comillas deben estar balanceadas)."""
    if query.count('"') % 2:
        query = query.replace('"', " ")
    terms: List[str] = []
    for index, part in enumerate(query.split('"')):
        if index % 2:  # Dentro de comillas: frase completa.
            phrase = " ".join(part.split())
            if phrase:
                terms.append(phrase)
        else:
            terms.extend(part.split())
    return terms


def _free_text_query(query: str) -> str:
    """Convierte texto libre en una consulta edismax segura."""
    parts = []
    for term in _split_terms(query):
        if term in BOOLEAN_OPERATORS:  # Solo en mayúsculas; "and" es un término.
            continue  # Los operadores solo tienen efecto en la búsqueda booleana.
        parts.append(_quote(term) if " " in term else _escape_term(term))
    return " ".join(parts)


def _edismax_params(
    query: str,
    field_weights: Mapping[str, float],
    expand_synonyms: bool = True,
) -> Dict[str, Any]:
    if _is_match_all(query):
        return {"q": MATCH_ALL, "defType": "lucene"}
    return {
        "q": _free_text_query(query),
        "defType": "edismax",
        "qf": _qf(field_weights, expand_synonyms),
        "mm": MIN_SHOULD_MATCH,
        "uf": "-*",
    }


# --------------------------------------------------------------------------
# Búsqueda booleana: analizador sintáctico
# --------------------------------------------------------------------------

_BOOLEAN_TOKEN = re.compile(r'\s*(?:(\()|(\))|"([^"]*)"|([^\s()"]+)|("))')

# Nodos del árbol: ("term", texto) | ("and", [hijos]) | ("or", [hijos]) | ("not", hijo)
Node = Tuple[Any, ...]


def _tokenize_boolean(query: str) -> List[Tuple[str, str]]:
    tokens: List[Tuple[str, str]] = []
    position = 0
    query = query.rstrip()
    while position < len(query):
        match = _BOOLEAN_TOKEN.match(query, position)
        if not match or match.end() == position:
            raise InvalidQueryError("No se pudo interpretar la consulta booleana")
        position = match.end()
        lparen, rparen, phrase, word, stray_quote = match.groups()
        if stray_quote:
            raise InvalidQueryError("Hay comillas sin cerrar")
        if lparen:
            tokens.append(("LPAREN", "("))
        elif rparen:
            tokens.append(("RPAREN", ")"))
        elif phrase is not None:
            phrase = " ".join(phrase.split())
            if not phrase:
                raise InvalidQueryError("Hay una frase vacía entre comillas")
            tokens.append(("TERM", phrase))
        elif word.upper() in BOOLEAN_OPERATORS:
            tokens.append(("OP", word.upper()))
        else:
            tokens.append(("TERM", word))
    return tokens


class _BooleanParser:
    """Precedencia: NOT > AND > OR. ``a NOT b`` equivale a ``a AND NOT b``.

    Dos términos sin operador entre ellos se unen con el operador
    predeterminado (AND u OR).
    """

    def __init__(self, tokens: List[Tuple[str, str]], default_operator: str):
        self.tokens = tokens
        self.position = 0
        self.default_operator = default_operator
        self.depth = 0
        self.terms = 0

    def peek(self) -> Optional[Tuple[str, str]]:
        return self.tokens[self.position] if self.position < len(self.tokens) else None

    def take(self) -> Tuple[str, str]:
        token = self.peek()
        if token is None:
            raise InvalidQueryError("La consulta termina con un operador")
        self.position += 1
        return token

    def starts_operand(self, token: Optional[Tuple[str, str]]) -> bool:
        return token is not None and token[0] in ("TERM", "LPAREN")

    def parse(self) -> Node:
        if not self.tokens:
            raise InvalidQueryError("La consulta está vacía")
        node = self.parse_or()
        if self.peek() is not None:
            token = self.peek()
            if token[0] == "RPAREN":
                raise InvalidQueryError("Hay un paréntesis de cierre sin abrir")
            raise InvalidQueryError(f"Elemento inesperado: {token[1]}")
        return node

    def parse_or(self) -> Node:
        children = [self.parse_and()]
        while True:
            token = self.peek()
            if token == ("OP", "OR"):
                self.take()
                children.append(self.parse_and())
            elif self.default_operator == "OR" and self.starts_operand(token):
                children.append(self.parse_and())
            else:
                break
        return children[0] if len(children) == 1 else ("or", children)

    def parse_and(self) -> Node:
        children = [self.parse_unary()]
        while True:
            token = self.peek()
            if token == ("OP", "AND"):
                self.take()
                children.append(self.parse_unary())
            elif token == ("OP", "NOT"):
                self.take()  # Binario: a NOT b == a AND NOT b
                children.append(("not", self.parse_unary()))
            elif self.default_operator == "AND" and self.starts_operand(token):
                children.append(self.parse_unary())
            else:
                break
        return children[0] if len(children) == 1 else ("and", children)

    def parse_unary(self) -> Node:
        token = self.take()
        if token == ("OP", "NOT"):
            return ("not", self.parse_unary())
        if token[0] == "OP":
            raise InvalidQueryError(f"Falta un término antes de {token[1]}")
        if token[0] == "RPAREN":
            raise InvalidQueryError("Hay un paréntesis vacío o sin abrir")
        if token[0] == "LPAREN":
            self.depth += 1
            if self.depth > MAX_BOOLEAN_DEPTH:
                raise InvalidQueryError("Demasiados paréntesis anidados")
            node = self.parse_or()
            if self.take()[0] != "RPAREN":
                raise InvalidQueryError("Falta cerrar un paréntesis")
            self.depth -= 1
            return node
        self.terms += 1
        if self.terms > MAX_BOOLEAN_TERMS:
            raise InvalidQueryError(f"La consulta admite hasta {MAX_BOOLEAN_TERMS} términos")
        return ("term", token[1])


def _parse_boolean(query: str, default_operator: str = "AND") -> Node:
    query = _clean_query(query)
    if not query:
        raise InvalidQueryError("La consulta está vacía")
    if default_operator not in ("AND", "OR"):
        default_operator = "AND"
    return _BooleanParser(_tokenize_boolean(query), default_operator).parse()


def _render_term(text: str, weights: Mapping[str, float], expand_synonyms: bool) -> str:
    quoted = _quote(text)
    clauses = [
        f"{_field_name(field, expand_synonyms)}:{quoted}^{weight:g}"
        for field, weight in weights.items()
    ]
    return "(" + " OR ".join(clauses) + ")"


def _render_boolean(node: Node, weights: Mapping[str, float], expand_synonyms: bool) -> str:
    """Escribe el árbol en sintaxis de Lucene con todos los operadores explícitos."""
    kind = node[0]
    if kind == "term":
        return _render_term(node[1], weights, expand_synonyms)
    if kind == "not":
        return f"({MATCH_ALL} -{_render_boolean(node[1], weights, expand_synonyms)})"
    if kind == "or":
        return "(" + " OR ".join(
            _render_boolean(child, weights, expand_synonyms) for child in node[1]
        ) + ")"
    # and: los hijos negados se convierten en cláusulas MUST_NOT.
    positives = [child for child in node[1] if child[0] != "not"]
    negatives = [child[1] for child in node[1] if child[0] == "not"]
    parts = [f"+{_render_boolean(child, weights, expand_synonyms)}" for child in positives]
    parts += [f"-{_render_boolean(child, weights, expand_synonyms)}" for child in negatives]
    if not positives:
        parts.insert(0, MATCH_ALL)
    return "(" + " ".join(parts) + ")"


def _boolean_params(
    query: str,
    operator: str = "AND",
    expand_synonyms: bool = True,
    field_weights: Optional[Mapping[str, float]] = None,
) -> Dict[str, Any]:
    operator = (operator or "AND").upper()
    if operator not in BOOLEAN_OPERATORS:
        raise InvalidQueryError("operator debe ser AND, OR o NOT")
    query = _clean_query(query)
    if _has_explicit_operators(query):
        boolean_query = query
    else:
        boolean_query = build_boolean_query(_split_terms(query), operator)
    tree = _parse_boolean(boolean_query, operator if operator != "NOT" else "AND")
    weights = _validate_weights(field_weights)
    return {
        "q": _render_boolean(tree, weights, expand_synonyms),
        "defType": "lucene",
    }


def _has_explicit_operators(query: str) -> bool:
    return bool(_OPERATOR_WORD_ANY_CASE.search(query)) or "(" in query


# --------------------------------------------------------------------------
# Ejecución y formato de la respuesta
# --------------------------------------------------------------------------


def _highlight_params() -> Dict[str, Any]:
    return {
        "hl": "true",
        "hl.method": "unified",
        "hl.fl": SNIPPET_FIELD,
        "hl.fragsize": SNIPPET_SIZE,
        "hl.bs.type": "WORD",
        "hl.snippets": 1,
        "hl.tag.pre": HIGHLIGHT_PRE,
        "hl.tag.post": HIGHLIGHT_POST,
        "hl.encoder": "html",
        "hl.defaultSummary": "true",
        "hl.requireFieldMatch": "false",
    }


def _facet_params(facet_fields: Sequence[str]) -> Dict[str, Any]:
    return {
        "facet": "true",
        "facet.field": [f"{{!ex=flt_{field}}}{field}" for field in facet_fields],
        "facet.mincount": 1,
        "facet.limit": FACET_LIMIT,
        "facet.sort": "count",
    }


def _sort_param(sort_by: str) -> str:
    if sort_by == "date":
        return "crawled_at desc,score desc,id asc"
    return "score desc,id asc"


def _first(value: Any) -> Any:
    if isinstance(value, list):
        return value[0] if value else None
    return value


def _truncate(text: str, size: int = SNIPPET_SIZE) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= size:
        return text
    cut = text[:size].rsplit(" ", 1)[0] or text[:size]
    return cut + "…"


def _fallback_snippet(document: Mapping[str, Any]) -> str:
    """Resumen sin resaltado, escapado para que siempre sea HTML seguro."""
    return html.escape(_truncate(_first(document.get("description")) or ""))


def _extract_snippets(solr_response: Mapping[str, Any]) -> Dict[str, str]:
    snippets: Dict[str, str] = {}
    highlighting = solr_response.get("highlighting") or {}
    if not isinstance(highlighting, Mapping):
        return snippets
    for doc_id, fields in highlighting.items():
        if not isinstance(fields, Mapping):
            continue
        fragments = fields.get(SNIPPET_FIELD) or []
        if isinstance(fragments, str):
            fragments = [fragments]
        text = " … ".join(fragment.strip() for fragment in fragments if fragment)
        if text:
            snippets[str(doc_id)] = text
    return snippets


def _parse_facets(solr_response: Mapping[str, Any]) -> Dict[str, Dict[str, int]]:
    facet_fields = (solr_response.get("facet_counts") or {}).get("facet_fields") or {}
    facets: Dict[str, Dict[str, int]] = {}
    for field, raw in facet_fields.items():
        counts: Dict[str, int] = {}
        if isinstance(raw, list):  # json.nl=flat: [valor, conteo, valor, conteo...]
            pairs = zip(raw[0::2], raw[1::2])
        elif isinstance(raw, Mapping):  # json.nl=map
            pairs = raw.items()
        else:
            pairs = []
        for value, count in pairs:
            if value is None:
                continue
            counts[str(value)] = int(count)
        facets[field] = counts
    return facets


def _format_document(
    document: Mapping[str, Any],
    snippets: Mapping[str, str],
    include_snippets: bool,
) -> Dict[str, Any]:
    doc_id = str(_first(document.get("id")) or "")
    snippet = snippets.get(doc_id) if include_snippets else None
    try:
        score = float(document.get("score", 0.0))
    except (TypeError, ValueError):
        score = 0.0
    return {
        "id": doc_id,
        "title": _first(document.get("title")) or "",
        "url": _first(document.get("url")) or doc_id,
        "description": _first(document.get("description")) or "",
        "snippet": snippet or _fallback_snippet(document),
        "score": score,
        "category": _first(document.get("category")),
        "domain": _first(document.get("domain")),
        "language": _first(document.get("language")),
        "crawled_at": _first(document.get("crawled_at")),
    }


def _empty_response(query: str, page: int, page_size: int) -> Dict[str, Any]:
    return {
        "query": query,
        "total_results": 0,
        "page": page,
        "page_size": page_size,
        "results": [],
        "facets": {},
        "suggestions": [],
        "correction": None,
    }


def _run_search(
    query: str,
    query_params: Mapping[str, Any],
    *,
    page: int,
    page_size: int,
    sort_by: str = "relevance",
    filters: Optional[Mapping[str, Sequence[str]]] = None,
    include_facets: bool = False,
    include_snippets: bool = True,
    facet_fields: Sequence[str] = FACET_FIELDS,
) -> Dict[str, Any]:
    params: Dict[str, Any] = dict(query_params)
    params.update(
        {
            "fl": RESULT_FIELDS,
            "start": (page - 1) * page_size,
            "rows": page_size,
            "sort": _sort_param(sort_by),
            "wt": "json",
        }
    )
    if filters:
        params["fq"] = _filter_queries(filters)
    if include_snippets:
        params.update(_highlight_params())
    if include_facets:
        params.update(_facet_params(facet_fields))

    solr_response = execute_query(params)
    body = solr_response.get("response") or {}
    snippets = _extract_snippets(solr_response) if include_snippets else {}
    documents = [
        _format_document(document, snippets, include_snippets)
        for document in body.get("docs") or []
        if isinstance(document, Mapping)
    ]

    response = _empty_response(query, page, page_size)
    response["total_results"] = int(body.get("numFound") or 0)
    response["results"] = sort_results(documents, sort_by)
    if include_facets:
        response["facets"] = _parse_facets(solr_response)
    return response


# --------------------------------------------------------------------------
# A. Búsqueda general
# --------------------------------------------------------------------------


def search_documents(
    query: str,
    page: int = 1,
    page_size: int = 10,
    sort_by: str = "relevance",
) -> Dict[str, Any]:
    """Búsqueda general en título, descripción y contenido.

    Usa edismax con los pesos iniciales acordados. Devuelve el total de
    resultados, los documentos de la página solicitada y su ``score``.
    """
    page, page_size = _validate_paging(page, page_size)
    sort_by = _validate_sort(sort_by)
    query = _clean_query(query)
    if not query:
        return _empty_response(query, page, page_size)
    return _run_search(
        query,
        _edismax_params(query, DEFAULT_FIELD_WEIGHTS),
        page=page,
        page_size=page_size,
        sort_by=sort_by,
    )


# --------------------------------------------------------------------------
# B. Búsqueda booleana
# --------------------------------------------------------------------------


def validate_boolean_query(query: str) -> bool:
    """``True`` si la consulta booleana tiene una sintaxis válida.

    Admite términos, frases entre comillas, paréntesis y los operadores
    AND, OR y NOT (también en minúsculas). No admite consultas por campo,
    comodines ni operadores incompletos o paréntesis sin balancear.
    """
    try:
        _parse_boolean(query)
    except InvalidQueryError:
        return False
    return True


def build_boolean_query(terms: Iterable[str], operator: str) -> str:
    """Construye la expresión booleana uniendo ``terms`` con ``operator``.

    * ``AND`` / ``OR``: ``python AND java``.
    * ``NOT``: el primer término es obligatorio y los demás se excluyen
      (``python NOT videojuegos``). Con un solo término se excluye ese término
      (``NOT python``).

    Los términos de varias palabras se escriben como frase entre comillas.
    """
    operator = (operator or "").upper()
    if operator not in BOOLEAN_OPERATORS:
        raise InvalidQueryError("operator debe ser AND, OR o NOT")
    if isinstance(terms, str):
        terms = [terms]
    cleaned = []
    for term in terms:
        text = " ".join(str(term).replace('"', " ").split())
        if not text:
            continue
        needs_quotes = (
            " " in text
            or text.upper() in BOOLEAN_OPERATORS
            or "(" in text
            or ")" in text
        )
        cleaned.append(f'"{text}"' if needs_quotes else text)
    if not cleaned:
        raise InvalidQueryError("No hay términos para construir la consulta")
    if operator == "NOT":
        if len(cleaned) == 1:
            return f"NOT {cleaned[0]}"
        return " NOT ".join(cleaned)
    return f" {operator} ".join(cleaned)


def boolean_search(
    query: str,
    operator: str = "AND",
    page: int = 1,
    page_size: int = 10,
) -> Dict[str, Any]:
    """Búsqueda con AND, OR o NOT.

    Si ``query`` ya contiene operadores (``python AND programación``) se
    respetan y ``operator`` solo se usa entre términos sin operador. Si no los
    contiene, los términos se unen con ``operator`` (``build_boolean_query``).
    Lanza ``InvalidQueryError`` si la sintaxis no es válida.
    """
    page, page_size = _validate_paging(page, page_size)
    query = _clean_query(query)
    if not query:
        return _empty_response(query, page, page_size)
    return _run_search(
        query,
        _boolean_params(query, operator),
        page=page,
        page_size=page_size,
    )


# --------------------------------------------------------------------------
# C. Relevancia ponderada
# --------------------------------------------------------------------------


def build_weighted_query(
    query: str,
    field_weights: Optional[Mapping[str, Any]] = None,
    expand_synonyms: bool = True,
) -> Dict[str, Any]:
    """Parámetros de edismax con pesos por campo en ``qf``.

    Ejemplo: ``{"title": 5, "description": 3, "content": 1}`` produce
    ``qf="title^5 description^3 content^1"``. Un peso 0 excluye el campo.
    """
    weights = _validate_weights(field_weights)
    return _edismax_params(_clean_query(query), weights, expand_synonyms)


def weighted_search(
    query: str,
    field_weights: Optional[Mapping[str, Any]] = None,
    page: int = 1,
    page_size: int = 10,
) -> Dict[str, Any]:
    """Búsqueda ponderada; los documentos se ordenan por el ``score`` de Solr."""
    page, page_size = _validate_paging(page, page_size)
    query = _clean_query(query)
    params = build_weighted_query(query, field_weights)
    if not query:
        return _empty_response(query, page, page_size)
    return _run_search(query, params, page=page, page_size=page_size)


# --------------------------------------------------------------------------
# D. Búsqueda facetada
# --------------------------------------------------------------------------


def get_facets(
    query: str = MATCH_ALL,
    facet_fields: Optional[Sequence[str]] = None,
) -> Dict[str, Dict[str, int]]:
    """Facetas disponibles y sus conteos: ``{"category": {"tecnologia": 4}}``.

    Los valores se ordenan de mayor a menor conteo. ``query`` vacía o ``*:*``
    devuelve las facetas de todo el índice.
    """
    fields = list(facet_fields) if facet_fields else list(FACET_FIELDS)
    unknown = set(fields) - set(FACET_FIELDS)
    if unknown:
        raise InvalidQueryError(
            "Campos de faceta permitidos: " + ", ".join(FACET_FIELDS)
        )
    query = _clean_query(query) or MATCH_ALL
    params = _edismax_params(query, DEFAULT_FIELD_WEIGHTS)
    params.update({"rows": 0, "wt": "json"})
    params.update(_facet_params(fields))
    return _parse_facets(execute_query(params))


def filter_search(
    query: str,
    filters: Optional[Mapping[str, Any]],
    page: int = 1,
    page_size: int = 10,
) -> Dict[str, Any]:
    """Búsqueda con filtros (``{"category": ["tecnologia"], "domain": [...]}``).

    Valores del mismo campo se combinan con OR y campos distintos con AND.
    La respuesta incluye las facetas; cada faceta ignora su propio filtro para
    que sus conteos muestren las demás opciones disponibles.
    """
    page, page_size = _validate_paging(page, page_size)
    normalized = _normalize_filters(filters)
    query = _clean_query(query)
    if not query:
        return _empty_response(query, page, page_size)
    return _run_search(
        query,
        _edismax_params(query, DEFAULT_FIELD_WEIGHTS),
        page=page,
        page_size=page_size,
        filters=normalized,
        include_facets=True,
    )


# --------------------------------------------------------------------------
# E. Snippets
# --------------------------------------------------------------------------


def generate_snippets(query: str, document_ids: Iterable[str]) -> Dict[str, str]:
    """Fragmentos resaltados de ``content`` para los documentos indicados.

    Devuelve ``{id: snippet}``. El fragmento lo genera el HighlightComponent
    de Solr (``hl.fl=content``, ``hl.fragsize=150``), con los términos entre
    ``<mark>`` y el resto del texto escapado como HTML. Si un documento no
    tiene coincidencias en ``content`` se devuelve el inicio del texto.
    """
    ids = []
    for doc_id in document_ids or []:
        text = str(doc_id).strip()
        if text and text not in ids:
            ids.append(text)
    if len(ids) > MAX_SNIPPET_IDS:
        raise InvalidQueryError(f"Se admiten hasta {MAX_SNIPPET_IDS} documentos")
    query = _clean_query(query)
    if not query or not ids:
        return {}

    params = _edismax_params(query, DEFAULT_FIELD_WEIGHTS)
    params.update(_highlight_params())
    params.update(
        {
            "fq": "id:(" + " OR ".join(_quote(doc_id) for doc_id in ids) + ")",
            "fl": "id",
            "rows": len(ids),
            "wt": "json",
        }
    )
    # Un documento que no coincide con la consulta no aparece en la respuesta
    # de Solr; en ese caso se devuelve una cadena vacía para su id.
    snippets = _extract_snippets(execute_query(params))
    return {doc_id: snippets.get(doc_id, "") for doc_id in ids}


# --------------------------------------------------------------------------
# F. Coordinación de resultados
# --------------------------------------------------------------------------


def _parse_date(value: Any) -> Optional[datetime]:
    value = _first(value)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def sort_results(
    results: Union[List[Dict[str, Any]], Mapping[str, Any]],
    sort_by: str = "relevance",
) -> List[Dict[str, Any]]:
    """Ordena documentos por ``relevance`` (score desc) o ``date`` (más recientes).

    Solr ya entrega cada página ordenada (``sort``), que es lo correcto para
    paginar; esta función reordena una lista ya obtenida sin recalcular la
    relevancia. El orden es estable y los documentos sin fecha van al final.
    """
    sort_by = _validate_sort(sort_by)
    if isinstance(results, Mapping):
        results = results.get("results") or []
    documents = list(results or [])
    if sort_by == "date":
        oldest = datetime.min.replace(tzinfo=timezone.utc)
        return sorted(
            documents,
            key=lambda doc: (
                _parse_date(doc.get("crawled_at")) is not None,
                _parse_date(doc.get("crawled_at")) or oldest,
            ),
            reverse=True,
        )

    def score(doc: Mapping[str, Any]) -> float:
        try:
            return float(doc.get("score") or 0.0)
        except (TypeError, ValueError):
            return 0.0

    return sorted(documents, key=score, reverse=True)


def get_search_results(
    query: str,
    filters: Optional[Mapping[str, Any]] = None,
    page: int = 1,
    page_size: int = 10,
    operator: Optional[str] = None,
    sort_by: str = "relevance",
    include_facets: bool = True,
    include_snippets: bool = True,
    expand_synonyms: bool = True,
) -> Dict[str, Any]:
    """Coordina la búsqueda y devuelve la respuesta completa acordada.

    * ``operator`` (AND/OR/NOT) activa la búsqueda booleana. Si es ``None``
      pero la consulta trae operadores en mayúsculas válidos
      (``python AND java``), también se trata como booleana.
    * ``filters``: ``{"category": [...], "domain": [...], "language": [...]}``.
    * ``expand_synonyms=False`` busca en los campos ``*_nosyn`` de Persona 2.
    * ``suggestions`` y ``correction`` se devuelven vacíos: los llena
      Persona 4 con SuggestComponent y SpellCheckComponent.
    """
    page, page_size = _validate_paging(page, page_size)
    sort_by = _validate_sort(sort_by)
    normalized = _normalize_filters(filters)
    query = _clean_query(query)
    if not query:
        return _empty_response(query, page, page_size)

    if operator is None and _OPERATOR_WORD.search(query) and validate_boolean_query(query):
        operator = "AND"
    if operator is not None:
        params = _boolean_params(query, operator, expand_synonyms)
    else:
        params = _edismax_params(query, DEFAULT_FIELD_WEIGHTS, expand_synonyms)

    return _run_search(
        query,
        params,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        filters=normalized,
        include_facets=include_facets,
        include_snippets=include_snippets,
    )
