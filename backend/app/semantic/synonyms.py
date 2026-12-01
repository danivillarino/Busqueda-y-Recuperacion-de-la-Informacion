"""Administración y consulta del diccionario de sinónimos (Persona 2).

QUIÉN EXPANDE LAS CONSULTAS
---------------------------
La expansión que afecta a los resultados la hace SOLR, con
``SynonymGraphFilterFactory`` en el analizador de consulta de ``text_es``
(ver ``solr/config/managed-schema``). Este módulo lee el MISMO archivo
(``solr/config/synonyms_es.txt``) para:

* validar el archivo antes de recargar Solr (``validate_synonyms``),
* consultar sinónimos de un término (``get_synonyms``),
* mostrar o registrar qué términos equivalentes se buscaron (``expand_query``).

EVITAR LA DOBLE EXPANSIÓN: el resultado de ``expand_query`` NO debe pegarse a
la consulta ``q`` que se envía a Solr sobre campos ``text_es``; Solr ya la
expande. Si se quiere buscar SIN sinónimos (``expand_synonyms=False``), se
consultan los campos ``*_nosyn`` del esquema, que no tienen el filtro.

FORMATO DEL ARCHIVO (el de Solr, formato "solr")
------------------------------------------------
* ``a, b, c``  -> grupo equivalente: cada término se expande a los demás.
* ``a, b => c``-> regla en un sentido: "a" y "b" se expanden a "c".
* ``#`` al inicio de línea es comentario; las líneas vacías se ignoran.
* ``\\,`` y ``\\=`` permiten escribir una coma o un igual literal.
* Si un término aparece en varias líneas, sus sinónimos se combinan
  (igual que hace Solr).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.preprocessing.preprocessing import remove_accents, tokenize_text

# synonyms.py -> semantic/ -> app/ -> backend/ -> raíz del repositorio
REPO_ROOT = Path(__file__).resolve().parents[3]
SYNONYMS_FILE = REPO_ROOT / "solr" / "config" / "synonyms_es.txt"

# Caché por ruta: {ruta: (fecha de modificación, diccionario)}. Si el archivo
# cambia en disco, se vuelve a leer automáticamente.
_cache: Dict[str, Tuple[float, Dict[str, List[str]]]] = {}


def _normalize_term(term: str) -> str:
    """Forma canónica de un término para compararlo: minúsculas, sin acentos
    y con un solo espacio entre palabras ("  Teléfono   Móvil " ->
    "telefono movil"). Coincide con lo que ve el SynonymGraphFilter de Solr,
    que recibe los tokens ya en minúsculas y sin acentos."""
    return " ".join(remove_accents(term).lower().split())


def _split_unescaped(text: str, separator: str, unescape: bool = True) -> List[str]:
    """Divide ``text`` por ``separator`` ignorando las apariciones escapadas
    con barra invertida. Con ``unescape=True`` elimina las barras de escape
    del resultado; con ``False`` las conserva (necesario al dividir primero
    por "=>" y después por comas, para que "\\," siga escapada)."""
    parts: List[str] = []
    current: List[str] = []
    i = 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            if not unescape:
                current.append("\\")
            current.append(text[i + 1])  # carácter escapado, literal
            i += 2
            continue
        if text.startswith(separator, i):
            parts.append("".join(current))
            current = []
            i += len(separator)
            continue
        current.append(text[i])
        i += 1
    parts.append("".join(current))
    return parts


def _has_unescaped(text: str, separator: str) -> int:
    """Cuenta cuántas veces aparece ``separator`` sin escapar."""
    return len(_split_unescaped(text, separator, unescape=False)) - 1


def _parse_line(line: str) -> Optional[Tuple[List[str], List[str]]]:
    """Convierte una línea en (términos de origen, términos de destino).

    Devuelve ``None`` para comentarios y líneas vacías. Para un grupo
    equivalente, origen y destino son la misma lista.
    """
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None

    if _has_unescaped(stripped, "=>"):
        left, right = _split_unescaped(stripped, "=>", unescape=False)[:2]
        sources = [_normalize_term(t) for t in _split_unescaped(left, ",")]
        targets = [_normalize_term(t) for t in _split_unescaped(right, ",")]
        return [t for t in sources if t], [t for t in targets if t]

    terms = [_normalize_term(t) for t in _split_unescaped(stripped, ",")]
    terms = [t for t in terms if t]
    return terms, terms


def find_synonym_errors(file_path) -> List[str]:
    """Revisa el archivo y devuelve la lista de errores encontrados.

    Una lista vacía significa que el archivo es válido. Cada error indica el
    número de línea para corregirlo fácilmente. Reglas comprobadas:

    * El archivo existe y está en UTF-8.
    * Como máximo un "=>" por línea, con términos a ambos lados.
    * Ningún término vacío (",,", coma inicial o final).
    * Un grupo equivalente tiene al menos dos términos.
    * Ningún término repetido dentro de la misma línea.
    * Ningún acento ni "ñ" (nunca coincidirían en Solr, ver synonyms_es.txt).
    * Cada término contiene al menos una letra o un dígito.
    """
    path = Path(file_path)
    if not path.is_file():
        return [f"No existe el archivo de sinónimos: {path}"]
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except UnicodeDecodeError:
        return [f"El archivo no está codificado en UTF-8: {path}"]

    errors: List[str] = []
    for number, raw_line in enumerate(lines, start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        where = f"Línea {number} ({line!r})"

        arrows = _has_unescaped(line, "=>")
        if arrows > 1:
            errors.append(f"{where}: tiene más de un '=>'")
            continue

        if arrows == 1:
            sides = _split_unescaped(line, "=>", unescape=False)
            groups = [_split_unescaped(side, ",") for side in sides]
            if any(not side.strip() for side in sides):
                errors.append(f"{where}: '=>' necesita términos a ambos lados")
                continue
        else:
            groups = [_split_unescaped(line, ",")]
            if len(groups[0]) < 2:
                errors.append(f"{where}: un grupo necesita al menos dos términos separados por coma")
                continue

        all_terms: List[str] = []
        for group in groups:
            for term in group:
                term = " ".join(term.split())
                if not term:
                    errors.append(f"{where}: contiene un término vacío (revisa las comas)")
                    continue
                if remove_accents(term) != term:
                    errors.append(
                        f"{where}: el término {term!r} tiene acentos o 'ñ'; "
                        f"escríbelo como {remove_accents(term)!r}"
                    )
                if not any(ch.isalnum() for ch in term):
                    errors.append(f"{where}: el término {term!r} no tiene letras ni dígitos")
                all_terms.append(term.lower())

        # En una regla "a => b" se permite repetir el término a la derecha
        # (p. ej. "pc => pc, computadora" conserva el original), así que la
        # comprobación de repetidos se hace por lado.
        for group in groups:
            seen = set()
            for term in (" ".join(t.split()).lower() for t in group):
                if term and term in seen:
                    errors.append(f"{where}: el término {term!r} está repetido")
                seen.add(term)

    return errors


def validate_synonyms(file_path) -> bool:
    """Devuelve ``True`` si el archivo tiene un formato válido.

    Para conocer el motivo de un ``False`` usa ``find_synonym_errors``.
    """
    return not find_synonym_errors(file_path)


def load_synonyms(file_path=SYNONYMS_FILE) -> Dict[str, List[str]]:
    """Carga el archivo y devuelve ``{término: [sinónimos]}``.

    * Las claves y los valores están normalizados (minúsculas, sin acentos).
    * Un término no aparece en su propia lista de sinónimos.
    * Se conserva el orden del archivo y no hay duplicados.
    * Las líneas mal formadas se ignoran; usa ``validate_synonyms`` para
      detectarlas.

    Lanza ``FileNotFoundError`` si el archivo no existe.
    """
    path = Path(file_path)
    mtime = path.stat().st_mtime  # lanza FileNotFoundError si no existe
    cached = _cache.get(str(path))
    if cached and cached[0] == mtime:
        # Se devuelve una copia para que quien llama no altere la caché.
        return {key: list(values) for key, values in cached[1].items()}

    synonyms: Dict[str, List[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if _has_unescaped(line, "=>") > 1:
            continue  # línea inválida
        parsed = _parse_line(line)
        if not parsed:
            continue
        sources, targets = parsed
        if not sources or not targets:
            continue
        for source in sources:
            bucket = synonyms.setdefault(source, [])
            for target in targets:
                if target != source and target not in bucket:
                    bucket.append(target)

    # Un término que solo aparece como destino de "=>" no tiene sinónimos
    # propios; se eliminan las claves con lista vacía (p. ej. "x, x").
    synonyms = {key: values for key, values in synonyms.items() if values}
    _cache[str(path)] = (mtime, synonyms)
    return {key: list(values) for key, values in synonyms.items()}


def get_synonyms(term: str, file_path=SYNONYMS_FILE) -> List[str]:
    """Devuelve los sinónimos de un término (sin incluir el propio término).

    No distingue mayúsculas ni acentos: "Automóvil", "automovil" y
    "AUTOMOVIL" devuelven lo mismo. Devuelve ``[]`` si no hay sinónimos.
    """
    if not term or not term.strip():
        return []
    return load_synonyms(file_path).get(_normalize_term(term), [])


def expand_query(query: str, file_path=SYNONYMS_FILE) -> List[str]:
    """Devuelve los términos de la consulta seguidos de sus equivalentes.

    Ejemplo: ``expand_query("Coche rojo")`` ->
    ``["Coche", "rojo", "automovil", "auto", "carro"]``

    * Se CONSERVAN los términos originales, tal como se escribieron y en
      primer lugar.
    * Reconoce sinónimos de varias palabras, prefiriendo la coincidencia más
      larga ("telefono movil" antes que "telefono").
    * La expansión es de UN solo nivel (no se expanden los sinónimos de los
      sinónimos), para no expandir dos veces.
    * Sin duplicados, comparando sin mayúsculas ni acentos.
    """
    original_tokens = tokenize_text(query)
    if not original_tokens:
        return []

    synonyms = load_synonyms(file_path)
    normalized_tokens = [_normalize_term(token) for token in original_tokens]
    # Longitud (en palabras) del sinónimo más largo, para limitar la búsqueda.
    max_words = max((len(key.split()) for key in synonyms), default=1)

    result: List[str] = []
    seen = set()

    def add(term: str) -> None:
        key = _normalize_term(term)
        if key not in seen:
            seen.add(key)
            result.append(term)

    # 1) Términos originales, en el orden y forma en que se escribieron.
    for token in original_tokens:
        add(token)

    # 2) Recorrido de izquierda a derecha buscando la frase más larga que
    #    exista en el diccionario.
    i = 0
    while i < len(normalized_tokens):
        matched = 1
        for size in range(min(max_words, len(normalized_tokens) - i), 0, -1):
            phrase = " ".join(normalized_tokens[i:i + size])
            if phrase in synonyms:
                if size > 1:
                    add(phrase)  # la frase original también se conserva
                for synonym in synonyms[phrase]:
                    add(synonym)
                matched = size
                break
        i += matched

    return result
