"""Pruebas del preprocesamiento de español y de la configuración de Solr.

Se dividen en tres bloques:

1. PRUEBAS UNITARIAS de cada función de app/preprocessing/preprocessing.py.
   No necesitan Solr ni red.
2. PRUEBAS DE CONFIGURACIÓN: leen solr/config/managed-schema y
   stopwords_es.txt y comprueban que estén bien formados y sean coherentes
   con el código Python (mismo orden de filtros, campos acordados, etc.).
   Tampoco necesitan Solr.
3. PRUEBAS DE INTEGRACIÓN con un Solr real. Solo se ejecutan si se define
   la variable de entorno SOLR_INTEGRATION=1 (ver la sección 3 abajo).

Ejecutar desde backend/:
    python -m pytest tests/test_preprocessing.py -v
"""

import os
import xml.etree.ElementTree as ET

import pytest

from app.preprocessing import preprocessing as pp
from app.preprocessing.preprocessing import (
    normalize_text,
    preprocess_text,
    remove_accents,
    remove_stopwords,
    stem_text,
    tokenize_text,
)

SCHEMA_FILE = pp.REPO_ROOT / "solr" / "config" / "managed-schema"


# ===========================================================================
# 1. PRUEBAS UNITARIAS
# ===========================================================================

# --- normalize_text ---------------------------------------------------------

def test_normalize_text_collapses_spaces_tabs_and_newlines():
    texto = "  Hola,\n\n   mundo\t\tdel  \r\n  buscador  "
    assert normalize_text(texto) == "Hola, mundo del buscador"


def test_normalize_text_preserves_case_accents_and_punctuation():
    # "Sin destruir el contenido original": nada de esto debe cambiar.
    texto = "¿Qué es la Programación Orientada a Objetos? ¡Ñandú!"
    assert normalize_text(texto) == texto


def test_normalize_text_converts_non_breaking_space():
    # El HTML suele traer &nbsp; (\xa0) entre palabras.
    assert normalize_text("Ciudad\xa0de México") == "Ciudad de México"


def test_normalize_text_removes_invisible_characters():
    # Espacio de ancho cero, BOM y guion suave no deben partir ni ensuciar
    # las palabras.
    assert normalize_text("﻿infor­mación​") == "información"


def test_normalize_text_replaces_control_characters_with_space():
    # Un carácter de control entre palabras no debe pegarlas.
    assert normalize_text("hola\x00mundo") == "hola mundo"


def test_normalize_text_unifies_unicode_composition():
    # "é" puede llegar como un carácter (U+00E9) o como "e" + tilde
    # combinante (U+0301). Ambas formas deben quedar iguales.
    descompuesta = "café"
    compuesta = "café"
    assert descompuesta != compuesta
    assert normalize_text(descompuesta) == compuesta


@pytest.mark.parametrize("vacio", ["", "   ", "\n\t", None])
def test_normalize_text_handles_empty_input(vacio):
    assert normalize_text(vacio) == ""


def test_normalize_text_rejects_non_string():
    with pytest.raises(TypeError):
        normalize_text(123)


# --- remove_accents ---------------------------------------------------------

@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("canción", "cancion"),
        ("ÁRBOL Él está aquí", "ARBOL El esta aqui"),
        ("pingüino", "pinguino"),
        ("niño año España", "nino ano Espana"),  # la ñ también se pliega
        ("àâä èêë ìîï òôö ùûü", "aaa eee iii ooo uuu"),
        ("sin acentos 123", "sin acentos 123"),
        ("", ""),
    ],
)
def test_remove_accents(entrada, esperado):
    assert remove_accents(entrada) == esperado


def test_remove_accents_does_not_modify_original():
    original = "información"
    copia = original
    resultado = remove_accents(original)
    assert resultado == "informacion"
    assert original == copia == "información"  # el original se conserva


def test_remove_accents_handles_decomposed_input():
    assert remove_accents("información") == "informacion"


# --- tokenize_text ----------------------------------------------------------

def test_tokenize_text_splits_words_and_drops_punctuation():
    assert tokenize_text("¿Qué es Python? ¡Un lenguaje!") == [
        "Qué", "es", "Python", "Un", "lenguaje",
    ]


def test_tokenize_text_preserves_case_and_accents():
    assert tokenize_text("Árbol GRANDE") == ["Árbol", "GRANDE"]


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        # Números con separadores se conservan como un solo token.
        ("pi vale 3.14", ["pi", "vale", "3.14"]),
        ("hay 1,000 personas", ["hay", "1,000", "personas"]),
        # Letras y dígitos juntos forman un token.
        ("python3 y html5", ["python3", "y", "html5"]),
        # El guion separa (igual que StandardTokenizer).
        ("e-mail", ["e", "mail"]),
        # El guion bajo NO separa (UAX#29; comprobado contra Solr).
        ("snake_case", ["snake_case"]),
        # La coma entre letras separa; entre dígitos no.
        ("rojo,verde", ["rojo", "verde"]),
    ],
)
def test_tokenize_text_edge_cases(entrada, esperado):
    assert tokenize_text(entrada) == esperado


def test_tokenize_text_normalizes_before_splitting():
    assert tokenize_text("hola​mundo\nnuevo") == ["holamundo", "nuevo"]


@pytest.mark.parametrize("vacio", ["", "   ", "¿¡!?.,;", None])
def test_tokenize_text_empty_or_punctuation_only(vacio):
    assert tokenize_text(vacio) == []


# --- remove_stopwords -------------------------------------------------------

def test_remove_stopwords_removes_common_spanish_words():
    tokens = ["el", "gato", "de", "la", "casa", "y", "los", "perros"]
    assert remove_stopwords(tokens) == ["gato", "casa", "perros"]


def test_remove_stopwords_ignores_case_and_accents():
    # "Él", "MÁS" y "está" son stopwords aunque lleven mayúsculas o acentos.
    tokens = ["Él", "MÁS", "está", "Python"]
    assert remove_stopwords(tokens) == ["Python"]


def test_remove_stopwords_returns_tokens_unchanged():
    # Los tokens que se conservan no se modifican.
    assert remove_stopwords(["Programación", "de", "Árboles"]) == [
        "Programación", "Árboles",
    ]


def test_remove_stopwords_keeps_estado_as_content_word():
    # Ajuste documentado en stopwords_es.txt: "estado" no es stopword.
    assert remove_stopwords(["estado", "de", "méxico"]) == ["estado", "méxico"]


def test_remove_stopwords_empty_list():
    assert remove_stopwords([]) == []


@pytest.mark.parametrize("idioma", ["spanish", "es", "Spanish", "español"])
def test_remove_stopwords_accepts_spanish_aliases(idioma):
    assert remove_stopwords(["la", "casa"], language=idioma) == ["casa"]


def test_remove_stopwords_rejects_other_languages():
    with pytest.raises(ValueError):
        remove_stopwords(["the", "house"], language="english")


# --- stem_text --------------------------------------------------------------
# Los valores esperados siguen exactamente el SpanishLightStemmer de Lucene.

@pytest.mark.parametrize(
    ("palabra", "raiz"),
    [
        # Menos de 5 letras: no se modifica.
        ("casa", "casa"),
        ("gato", "gato"),
        ("pc", "pc"),
        # Termina en vocal o/a/e: se quita.
        ("perro", "perr"),
        ("gatas", "gat"),
        ("noche", "noch"),
        # Plurales -os / -as / -es.
        ("perros", "perr"),
        ("casas", "cas"),
        ("noches", "noch"),
        # "-eses" -> se quita "es" (meses -> mes).
        ("meses", "mes"),
        ("franceses", "frances"),
        # "-ces" -> "z" (luces -> luz).
        ("luces", "luz"),
        ("lapices", "lapiz"),
        # Otras terminaciones: sin cambio.
        ("cancion", "cancion"),
        ("programacion", "programacion"),
        ("ciudad", "ciudad"),
        # Las vocales acentuadas se pliegan, la ñ no.
        ("canción", "cancion"),
        ("niñas", "niñ"),
    ],
)
def test_stem_text_spanish_light_rules(palabra, raiz):
    assert stem_text([palabra]) == [raiz]


def test_stem_text_conflates_gender_and_number():
    # Lo importante para la búsqueda: las variantes terminan en la misma raíz.
    variantes = ["alumno", "alumna", "alumnos", "alumnas"]
    assert set(stem_text(variantes)) == {"alumn"}


def test_stem_text_known_limitation_short_words():
    # LIMITACIÓN CONOCIDA del SpanishLightStemmer (también en Solr): las
    # palabras de menos de 5 letras no se reducen. Por eso "niño" (4 letras)
    # y "niños" (5) NO comparten raíz. Se deja documentado aquí para que
    # nadie lo confunda con un error del código Python.
    assert stem_text(["niño", "niños"]) == ["niño", "niñ"]


def test_stem_text_singular_and_plural_of_programacion_match():
    assert stem_text(["programacion"]) == stem_text(["programaciones"])


def test_stem_text_lowercases_and_skips_empty_tokens():
    assert stem_text(["PERROS", "", "Casas"]) == ["perr", "cas"]


# --- preprocess_text --------------------------------------------------------

def test_preprocess_text_full_pipeline():
    texto = "Los niños estudian programación en las escuelas"
    # tokeniza -> minúsculas -> sin acentos -> sin stopwords -> stemming
    assert preprocess_text(texto) == ["nin", "estudian", "programacion", "escuel"]


def test_preprocess_text_is_accent_and_case_insensitive():
    # Lo que escribe el usuario con o sin acentos/mayúsculas debe coincidir.
    assert preprocess_text("CANCIÓN Árboles") == preprocess_text("cancion arboles")


def test_preprocess_text_only_stopwords_returns_empty():
    assert preprocess_text("de la y el en") == []


@pytest.mark.parametrize("vacio", ["", "   ", None])
def test_preprocess_text_empty(vacio):
    assert preprocess_text(vacio) == []


def test_preprocess_text_does_not_modify_input():
    texto = "Programación en Python"
    preprocess_text(texto)
    assert texto == "Programación en Python"


# ===========================================================================
# 2. PRUEBAS DE CONFIGURACIÓN (sin Solr)
# ===========================================================================

def _stopword_lines():
    """Palabras del archivo de stopwords, tal como están escritas."""
    with open(pp.STOPWORDS_FILE, encoding="utf-8") as handle:
        return [
            line.strip()
            for line in handle
            if line.strip() and not line.strip().startswith("#")
        ]


def test_stopwords_file_exists_and_is_not_empty():
    assert pp.STOPWORDS_FILE.is_file()
    assert len(_stopword_lines()) > 200


def test_stopwords_file_has_no_accents():
    # En Solr el plegado de acentos va antes del StopFilter: una entrada con
    # acento nunca coincidiría.
    acentuadas = [w for w in _stopword_lines() if remove_accents(w) != w]
    assert acentuadas == []


def test_stopwords_file_is_lowercase_single_words_without_duplicates():
    palabras = _stopword_lines()
    assert all(w == w.lower() for w in palabras)
    assert all(len(w.split()) == 1 for w in palabras)
    repetidas = {w for w in palabras if palabras.count(w) > 1}
    assert repetidas == set()


def test_stopwords_file_contains_core_spanish_stopwords():
    for palabra in ["de", "la", "que", "el", "en", "y", "los", "mas", "esta"]:
        assert palabra in pp.get_stopwords()


@pytest.fixture(scope="module")
def schema():
    return ET.parse(SCHEMA_FILE).getroot()


def _field_types(schema):
    return {ft.get("name"): ft for ft in schema.iter("fieldType")}


def _chain(analyzer):
    """Lista de clases del analizador: [tokenizador, filtro1, filtro2, ...]."""
    tokenizer = analyzer.find("tokenizer").get("class")
    return [tokenizer] + [f.get("class") for f in analyzer.findall("filter")]


def test_schema_is_valid_xml_with_unique_key_id(schema):
    assert schema.tag == "schema"
    assert schema.findtext("uniqueKey").strip() == "id"


def test_schema_defines_all_agreed_fields_with_agreed_types(schema):
    # Sección 4 del documento de división del proyecto.
    acordados = {
        "id": "string",
        "url": "string",
        "title": "text_es",
        "content": "text_es",
        "description": "text_es",
        "domain": "string",
        "category": "string",
        "language": "string",
        "crawled_at": "pdate",
    }
    campos = {f.get("name"): f for f in schema.iter("field")}
    for nombre, tipo in acordados.items():
        assert nombre in campos, f"falta el campo {nombre}"
        assert campos[nombre].get("type") == tipo, f"tipo incorrecto en {nombre}"
        # Conservar el valor original de todos los campos acordados.
        assert campos[nombre].get("stored") == "true", f"{nombre} debe ser stored"
    assert campos["id"].get("required") == "true"
    assert "_version_" in campos


def test_schema_every_field_type_is_defined(schema):
    tipos = _field_types(schema)
    for field in schema.iter("field"):
        assert field.get("type") in tipos, f"tipo no definido: {field.get('type')}"


def test_schema_copy_fields_point_to_existing_fields(schema):
    campos = {f.get("name") for f in schema.iter("field")}
    for copy in schema.iter("copyField"):
        assert copy.get("source") in campos
        assert copy.get("dest") in campos


def test_text_es_index_chain_matches_python_pipeline(schema):
    # El orden debe ser el mismo que preprocess_text():
    # tokenizar -> minúsculas -> acentos -> stopwords -> stemming.
    text_es = _field_types(schema)["text_es"]
    index = text_es.find("analyzer[@type='index']")
    assert _chain(index) == [
        "solr.StandardTokenizerFactory",
        "solr.LowerCaseFilterFactory",
        "solr.ASCIIFoldingFilterFactory",
        "solr.StopFilterFactory",
        "solr.SpanishLightStemFilterFactory",
    ]


def test_text_es_query_chain_equals_index_chain_plus_synonyms(schema):
    # Coherencia indexación/consulta: la única diferencia permitida es el
    # filtro de sinónimos, que va después de plegar acentos y antes de
    # quitar stopwords.
    text_es = _field_types(schema)["text_es"]
    index = _chain(text_es.find("analyzer[@type='index']"))
    query = _chain(text_es.find("analyzer[@type='query']"))
    assert "solr.SynonymGraphFilterFactory" not in index
    assert query.count("solr.SynonymGraphFilterFactory") == 1
    sin_sinonimos = [c for c in query if c != "solr.SynonymGraphFilterFactory"]
    assert sin_sinonimos == index
    pos = query.index("solr.SynonymGraphFilterFactory")
    assert query[pos - 1] == "solr.ASCIIFoldingFilterFactory"
    assert query[pos + 1] == "solr.StopFilterFactory"


def test_text_es_filters_reference_existing_files(schema):
    config_dir = SCHEMA_FILE.parent
    text_es = _field_types(schema)["text_es"]
    for filtro in text_es.iter("filter"):
        for atributo in ("words", "synonyms"):
            if filtro.get(atributo):
                assert (config_dir / filtro.get(atributo)).is_file()


@pytest.mark.parametrize("tipo", ["text_es", "text_es_nosyn"])
def test_text_types_remove_invisible_chars_and_combining_accents(schema, tipo):
    # Cada analizador debe empezar con el charFilter que equivale a
    # normalize_text()/remove_accents() para caracteres invisibles y tildes
    # descompuestas; sin él, Solr y Python producen términos distintos.
    for analyzer in _field_types(schema)[tipo].findall("analyzer"):
        char_filter = analyzer.find("charFilter")
        assert char_filter is not None
        assert char_filter.get("class") == "solr.PatternReplaceCharFilterFactory"
        patron = char_filter.get("pattern")
        for codigo in ("\\u00AD", "\\u200B", "\\uFEFF", "\\u0300-\\u036F"):
            assert codigo in patron
        assert char_filter.get("replacement") == ""


def test_nosyn_type_is_text_es_without_synonyms(schema):
    tipos = _field_types(schema)
    index = _chain(tipos["text_es"].find("analyzer[@type='index']"))
    nosyn = _chain(tipos["text_es_nosyn"].find("analyzer"))
    assert nosyn == index


# ===========================================================================
# 3. PRUEBAS DE INTEGRACIÓN CON SOLR REAL
# ===========================================================================
# Requieren Solr con el core "buscador_es" creado con este configset.
# Activarlas con:   SOLR_INTEGRATION=1 python -m pytest tests -v
# Solo consultan el analizador (/analysis/field); no escriben en el índice.

integration = pytest.mark.skipif(
    os.getenv("SOLR_INTEGRATION") != "1",
    reason="Define SOLR_INTEGRATION=1 para probar contra Solr real",
)


def _solr_analysis(field_type, text, phase="index"):
    """Devuelve los tokens finales que produce Solr para ``text``."""
    import requests

    from app.config import REQUEST_TIMEOUT, SOLR_BASE_URL

    params = {"analysis.fieldtype": field_type, "wt": "json"}
    params["analysis.fieldvalue" if phase == "index" else "analysis.query"] = text
    response = requests.get(
        f"{SOLR_BASE_URL}/analysis/field", params=params, timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()
    analysis = response.json()["analysis"]["field_types"][field_type][phase]
    # La respuesta alterna [nombre_de_clase, [tokens], ...]; el último par es
    # la salida del último filtro.
    return [token["text"] for token in analysis[-1]]


FRASES_DE_PRUEBA = [
    "Los niños estudian programación en las escuelas públicas",
    "¿Qué es la Inteligencia Artificial? Una introducción para principiantes",
    "El Instituto Nacional de Estadística publicó 1,000 encuestas en 2024",
    "Las luces de la ciudad brillan durante los meses de diciembre",
    "Él está en el Estado de México con sus franceses amigos",
    "Python3 y HTML5 son tecnologías útiles para desarrolladores web",
    "  Texto\ncon   saltos\tde línea y  espacios  ",
    "CANCIÓN, canciones, cancion: pingüino, pingüinos",
    # Casos encontrados con fuzzing que antes daban resultados distintos:
    "texto_con_guiones_bajos y camelCase y número#1",       # guion bajo
    "informa\u00adción con guion suave y\u200bespacio cero",  # invisibles
    "cafe\u0301 y cancio\u0301n con tildes descompuestas",  # NFD
    "Visita https://www.gob.mx/tramites o contacto@inegi.org.mx",
    "El PIB creció 1,234.56 millones; O'Higgins llegó a las 10:30",
    "Los lápices, las luces, los peces y las voces de los jóvenes",
]


@integration
@pytest.mark.parametrize("frase", FRASES_DE_PRUEBA)
def test_solr_index_analysis_matches_preprocess_text(frase):
    # LA prueba de coherencia: Python y Solr producen los mismos términos.
    assert _solr_analysis("text_es", frase, "index") == preprocess_text(frase)


@integration
@pytest.mark.parametrize("frase", FRASES_DE_PRUEBA)
def test_solr_query_analysis_without_synonyms_matches_python(frase):
    assert _solr_analysis("text_es_nosyn", frase, "query") == preprocess_text(frase)
