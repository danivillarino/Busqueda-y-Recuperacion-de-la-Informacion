
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.preprocessing.preprocessing import remove_accents, tokenize_text

REPO_ROOT = Path(__file__).resolve().parents[3]
SYNONYMS_FILE = REPO_ROOT / "solr" / "config" / "synonyms_es.txt"

_cache: Dict[str, Tuple[float, Dict[str, List[str]]]] = {}


def _normalize_term(term: str) -> str:
    return " ".join(remove_accents(term).lower().split())


def _split_unescaped(text: str, separator: str, unescape: bool = True) -> List[str]:
    parts: List[str] = []
    current: List[str] = []
    i = 0
    while i < len(text):
        if text[i] == "\\" and i + 1 < len(text):
            if not unescape:
                current.append("\\")
            current.append(text[i + 1])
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
    return len(_split_unescaped(text, separator, unescape=False)) - 1


def _parse_line(line: str) -> Optional[Tuple[List[str], List[str]]]:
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

        for group in groups:
            seen = set()
            for term in (" ".join(t.split()).lower() for t in group):
                if term and term in seen:
                    errors.append(f"{where}: el término {term!r} está repetido")
                seen.add(term)

    return errors


def validate_synonyms(file_path) -> bool:
    return not find_synonym_errors(file_path)


def load_synonyms(file_path=SYNONYMS_FILE) -> Dict[str, List[str]]:
    path = Path(file_path)
    mtime = path.stat().st_mtime
    cached = _cache.get(str(path))
    if cached and cached[0] == mtime:
        return {key: list(values) for key, values in cached[1].items()}

    synonyms: Dict[str, List[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if _has_unescaped(line, "=>") > 1:
            continue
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

    synonyms = {key: values for key, values in synonyms.items() if values}
    _cache[str(path)] = (mtime, synonyms)
    return {key: list(values) for key, values in synonyms.items()}


def get_synonyms(term: str, file_path=SYNONYMS_FILE) -> List[str]:
    if not term or not term.strip():
        return []
    return load_synonyms(file_path).get(_normalize_term(term), [])


def expand_query(query: str, file_path=SYNONYMS_FILE) -> List[str]:
    original_tokens = tokenize_text(query)
    if not original_tokens:
        return []

    synonyms = load_synonyms(file_path)
    normalized_tokens = [_normalize_term(token) for token in original_tokens]
    max_words = max((len(key.split()) for key in synonyms), default=1)

    result: List[str] = []
    seen = set()

    def add(term: str) -> None:
        key = _normalize_term(term)
        if key not in seen:
            seen.add(key)
            result.append(term)

    for token in original_tokens:
        add(token)

    i = 0
    while i < len(normalized_tokens):
        matched = 1
        for size in range(min(max_words, len(normalized_tokens) - i), 0, -1):
            phrase = " ".join(normalized_tokens[i:i + size])
            if phrase in synonyms:
                if size > 1:
                    add(phrase)
                for synonym in synonyms[phrase]:
                    add(synonym)
                matched = size
                break
        i += matched

    return result
