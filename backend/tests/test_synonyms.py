
import os

import pytest

from app.semantic import synonyms as syn
from app.semantic.synonyms import (
    expand_query,
    find_synonym_errors,
    get_synonyms,
    load_synonyms,
    validate_synonyms,
)

EJEMPLO = """\
# Comentario que debe ignorarse
automovil, coche, auto, carro

computadora, ordenador, pc
telefono movil, celular
inteligencia artificial, ia
pc => computadora personal
"""


@pytest.fixture
def archivo(tmp_path):

    def _crear(contenido, nombre="synonyms.txt"):
        ruta = tmp_path / nombre
        ruta.write_text(contenido, encoding="utf-8")
        return ruta

    return _crear


@pytest.fixture(autouse=True)
def limpiar_cache():
    syn._cache.clear()
    yield
    syn._cache.clear()




def test_load_synonyms_equivalent_group_maps_each_term_to_the_others(archivo):
    datos = load_synonyms(archivo("automovil, coche, auto, carro\n"))
    assert datos == {
        "automovil": ["coche", "auto", "carro"],
        "coche": ["automovil", "auto", "carro"],
        "auto": ["automovil", "coche", "carro"],
        "carro": ["automovil", "coche", "auto"],
    }


def test_load_synonyms_ignores_comments_and_blank_lines(archivo):
    datos = load_synonyms(archivo("# comentario\n\n   \n  # otro\na, b\n"))
    assert datos == {"a": ["b"], "b": ["a"]}


def test_load_synonyms_supports_multiword_terms(archivo):
    datos = load_synonyms(archivo("telefono movil, celular\n"))
    assert datos["telefono movil"] == ["celular"]
    assert datos["celular"] == ["telefono movil"]


def test_load_synonyms_one_way_rule(archivo):
    datos = load_synonyms(archivo("pc => computadora personal\n"))
    assert datos == {"pc": ["computadora personal"]}
    assert "computadora personal" not in datos


def test_load_synonyms_one_way_rule_with_several_sources(archivo):
    datos = load_synonyms(archivo("tv, tele => television\n"))
    assert datos == {"tv": ["television"], "tele": ["television"]}


def test_load_synonyms_merges_term_present_in_several_lines(archivo):
    datos = load_synonyms(archivo(EJEMPLO))
    assert datos["pc"] == ["computadora", "ordenador", "computadora personal"]


def test_load_synonyms_normalizes_case_spaces_and_accents(archivo):
    datos = load_synonyms(archivo("  Teléfono   Móvil ,  CELULAR \n"))
    assert datos == {"telefono movil": ["celular"], "celular": ["telefono movil"]}


def test_load_synonyms_has_no_self_references_or_duplicates(archivo):
    datos = load_synonyms(archivo("a, b, a\na, b\n"))
    assert datos == {"a": ["b"], "b": ["a"]}


def test_load_synonyms_escaped_comma_is_part_of_the_term(archivo):
    datos = load_synonyms(archivo("1\\,000, mil\n"))
    assert datos == {"1,000": ["mil"], "mil": ["1,000"]}


def test_load_synonyms_escaped_comma_in_one_way_rule(archivo):
    datos = load_synonyms(archivo("1\\,000 => mil\n"))
    assert datos == {"1,000": ["mil"]}


def test_load_synonyms_skips_malformed_lines(archivo):
    datos = load_synonyms(archivo("a => b => c\n, \n=> x\ncoche, auto\n"))
    assert datos == {"coche": ["auto"], "auto": ["coche"]}


def test_load_synonyms_returns_copy_not_cache(archivo):
    ruta = archivo("a, b\n")
    primera = load_synonyms(ruta)
    primera["a"].append("modificado")
    assert load_synonyms(ruta) == {"a": ["b"], "b": ["a"]}


def test_load_synonyms_reloads_when_file_changes(archivo):
    ruta = archivo("a, b\n")
    assert load_synonyms(ruta) == {"a": ["b"], "b": ["a"]}
    ruta.write_text("a, c\n", encoding="utf-8")
    stat = ruta.stat()
    os.utime(ruta, (stat.st_atime, stat.st_mtime + 10))
    assert load_synonyms(ruta) == {"a": ["c"], "c": ["a"]}


def test_load_synonyms_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_synonyms(tmp_path / "no_existe.txt")


def test_load_synonyms_empty_file(archivo):
    assert load_synonyms(archivo("")) == {}



@pytest.mark.parametrize("termino", ["coche", "Coche", "COCHE", "  coche  "])
def test_get_synonyms_is_case_insensitive(archivo, termino):
    ruta = archivo(EJEMPLO)
    assert get_synonyms(termino, ruta) == ["automovil", "auto", "carro"]


def test_get_synonyms_is_accent_insensitive(archivo):
    ruta = archivo(EJEMPLO)
    assert get_synonyms("automóvil", ruta) == ["coche", "auto", "carro"]


def test_get_synonyms_multiword(archivo):
    assert get_synonyms("Teléfono Móvil", archivo(EJEMPLO)) == ["celular"]


@pytest.mark.parametrize("termino", ["bicicleta", "", "   ", None])
def test_get_synonyms_unknown_or_empty_returns_empty_list(archivo, termino):
    assert get_synonyms(termino, archivo(EJEMPLO)) == []


def test_get_synonyms_does_not_include_the_term_itself(archivo):
    assert "coche" not in get_synonyms("coche", archivo(EJEMPLO))



def test_validate_synonyms_accepts_valid_file(archivo):
    ruta = archivo(EJEMPLO)
    assert find_synonym_errors(ruta) == []
    assert validate_synonyms(ruta) is True


def test_validate_synonyms_accepts_one_way_rule_keeping_original(archivo):
    assert validate_synonyms(archivo("pc => pc, computadora\n")) is True


@pytest.mark.parametrize(
    ("contenido", "fragmento_error"),
    [
        ("coche\n", "al menos dos términos"),
        ("coche,, auto\n", "término vacío"),
        ("coche, auto,\n", "término vacío"),
        (", coche, auto\n", "término vacío"),
        ("a => b => c\n", "más de un '=>'"),
        ("=> coche\n", "ambos lados"),
        ("coche =>\n", "ambos lados"),
        ("automóvil, coche\n", "acentos"),
        ("niño, infante\n", "acentos"),
        ("coche, auto, coche\n", "repetido"),
        ("coche, COCHE\n", "repetido"),
        ("coche, ???\n", "ni dígitos"),
    ],
)
def test_validate_synonyms_detects_errors(archivo, contenido, fragmento_error):
    ruta = archivo(contenido)
    errores = find_synonym_errors(ruta)
    assert validate_synonyms(ruta) is False
    assert any(fragmento_error in e for e in errores), errores


def test_find_synonym_errors_reports_line_number(archivo):
    errores = find_synonym_errors(archivo("# ok\na, b\nautomóvil, coche\n"))
    assert len(errores) == 1
    assert errores[0].startswith("Línea 3")
    assert "'automovil'" in errores[0]


def test_validate_synonyms_missing_file(tmp_path):
    assert validate_synonyms(tmp_path / "no_existe.txt") is False


def test_validate_synonyms_non_utf8_file(tmp_path):
    ruta = tmp_path / "latin1.txt"
    ruta.write_bytes("camión, bus\n".encode("latin-1"))
    assert validate_synonyms(ruta) is False
    assert "UTF-8" in find_synonym_errors(ruta)[0]


def test_validate_synonyms_empty_file_is_valid(archivo):
    assert validate_synonyms(archivo("# solo comentarios\n")) is True



def test_expand_query_keeps_original_terms_first(archivo):
    resultado = expand_query("Coche rojo", archivo(EJEMPLO))
    assert resultado == ["Coche", "rojo", "automovil", "auto", "carro"]


def test_expand_query_keeps_original_spelling_with_accents(archivo):
    resultado = expand_query("automóvil", archivo(EJEMPLO))
    assert resultado == ["automóvil", "coche", "auto", "carro"]


def test_expand_query_prefers_longest_multiword_match(archivo):
    ruta = archivo("telefono, fono\ntelefono movil, celular\n")
    resultado = expand_query("teléfono móvil barato", ruta)
    assert resultado == ["teléfono", "móvil", "barato", "telefono movil", "celular"]
    assert "fono" not in resultado


def test_expand_query_multiword_synonym_of_single_word(archivo):
    resultado = expand_query("curso de IA", archivo(EJEMPLO))
    assert resultado == ["curso", "de", "IA", "inteligencia artificial"]


def test_expand_query_is_single_level_not_transitive(archivo):
    ruta = archivo("a => b\nb => c\n")
    assert expand_query("a", ruta) == ["a", "b"]


def test_expand_query_no_duplicates_when_query_has_synonyms(archivo):
    resultado = expand_query("coche auto", archivo(EJEMPLO))
    assert resultado == ["coche", "auto", "automovil", "carro"]
    assert len(resultado) == len(set(resultado))


def test_expand_query_without_synonyms_returns_tokens(archivo):
    assert expand_query("bicicleta azul", archivo(EJEMPLO)) == ["bicicleta", "azul"]


@pytest.mark.parametrize("vacio", ["", "   ", "¿?", None])
def test_expand_query_empty(archivo, vacio):
    assert expand_query(vacio, archivo(EJEMPLO)) == []



def test_real_synonyms_file_is_valid():
    assert find_synonym_errors(syn.SYNONYMS_FILE) == []


def test_real_synonyms_file_contains_document_examples():
    datos = load_synonyms()
    assert {"coche", "auto", "carro"} <= set(datos["automovil"])
    assert {"ordenador", "pc"} <= set(datos["computadora"])
    assert "celular" in datos["telefono movil"]
    assert "ia" in datos["inteligencia artificial"]


def test_real_synonyms_are_not_stopwords():
    from app.preprocessing.preprocessing import get_stopwords

    stopwords = get_stopwords()
    sueltos = [t for t in load_synonyms() if " " not in t and t in stopwords]
    assert sueltos == []


def test_default_functions_use_real_file():
    assert get_synonyms("Automóvil") == ["coche", "auto", "carro"]
    assert expand_query("coche") == ["coche", "automovil", "auto", "carro"]



integration = pytest.mark.skipif(
    os.getenv("SOLR_INTEGRATION") != "1",
    reason="Define SOLR_INTEGRATION=1 para probar contra Solr real",
)

DOCUMENTOS_PRUEBA = [
    {
        "id": "test-persona2-1",
        "url": "https://ejemplo.test/autos",
        "title": "Venta de automóviles usados",
        "content": "Encuentra el automóvil ideal para tu familia.",
        "description": "Catálogo de vehículos",
        "domain": "ejemplo.test",
        "category": "pruebas",
        "language": "es",
        "crawled_at": "2026-11-30T10:00:00.123456Z",
    },
    {
        "id": "test-persona2-2",
        "url": "https://ejemplo.test/celulares",
        "title": "Guía de teléfonos móviles",
        "content": "Compara el teléfono móvil que más te convenga.",
        "description": "",
        "domain": "ejemplo.test",
        "category": "pruebas",
        "language": "es",
        "crawled_at": "2026-11-30T10:00:00Z",
    },
    {
        "id": "test-persona2-3",
        "url": "https://ejemplo.test/ia",
        "title": "Introducción a la inteligencia artificial",
        "content": "Las canciones generadas por inteligencia artificial.",
        "description": "Curso básico",
        "domain": "ejemplo.test",
        "category": "pruebas",
        "language": "es",
        "crawled_at": "2026-11-30T10:00:00Z",
    },
]


@pytest.fixture(scope="module")
def solr_con_documentos():
    import requests

    from app.config import REQUEST_TIMEOUT, SOLR_BASE_URL
    from app.solr_client import add_documents

    def borrar():
        requests.post(
            f"{SOLR_BASE_URL}/update",
            params={"commit": "true"},
            json={"delete": {"query": "id:test-persona2-*"}},
            timeout=REQUEST_TIMEOUT,
        ).raise_for_status()

    borrar()
    assert add_documents(DOCUMENTOS_PRUEBA) is True
    yield
    borrar()


def _ids(consulta, campo="content"):
    from app.solr_client import execute_query

    respuesta = execute_query(
        {
            "q": f"{campo}:({consulta})",
            "fq": "id:test-persona2-*",
            "fl": "id",
            "rows": 50,
        }
    )
    return {doc["id"] for doc in respuesta["response"]["docs"]}


@integration
@pytest.mark.parametrize(
    ("consulta", "esperado"),
    [
        ("coche", {"test-persona2-1"}),
        ("carro", {"test-persona2-1"}),
        ("celular", {"test-persona2-2"}),
        ("ia", {"test-persona2-3"}),
        ('"telefono movil"', {"test-persona2-2"}),
    ],
)
def test_solr_retrieves_documents_through_synonyms(solr_con_documentos, consulta, esperado):
    assert _ids(consulta) == esperado


@integration
def test_solr_synonyms_match_unstemmed_forms_known_limitation(solr_con_documentos):
    assert _ids("coches") == set()


@integration
def test_solr_nosyn_field_does_not_expand(solr_con_documentos):
    assert _ids("coche", campo="content_nosyn") == set()
    assert _ids("automovil", campo="content_nosyn") == {"test-persona2-1"}


@integration
@pytest.mark.parametrize(
    ("consulta", "esperado"),
    [
        ("automovil", {"test-persona2-1"}),
        ("AUTOMÓVIL", {"test-persona2-1"}),
        ("canción", {"test-persona2-3"}),
        ("telefonos", {"test-persona2-2"}),
        ("la", set()),
    ],
)
def test_solr_spanish_analysis_end_to_end(solr_con_documentos, consulta, esperado):
    assert _ids(consulta) == esperado


@integration
def test_solr_keeps_original_stored_values(solr_con_documentos):
    from app.solr_client import execute_query

    respuesta = execute_query({"q": "id:test-persona2-1", "fl": "title,content"})
    doc = respuesta["response"]["docs"][0]
    assert doc["title"] == "Venta de automóviles usados"
    assert doc["content"] == "Encuentra el automóvil ideal para tu familia."
