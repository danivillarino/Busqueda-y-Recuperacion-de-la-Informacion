
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List

REPO_ROOT = Path(__file__).resolve().parents[3]
STOPWORDS_FILE = REPO_ROOT / "solr" / "config" / "stopwords_es.txt"

_SUPPORTED_LANGUAGES = {"spanish", "es", "español", "espanol"}

_INVISIBLE_CHARS = dict.fromkeys(map(ord, "​‌‍﻿­"), None)

_WHITESPACE_RE = re.compile(r"\s+")

_TOKEN_RE = re.compile(r"\w+(?:[.'’]\w+|(?<=\d),(?=\d)\w+)*")


def normalize_text(text: str) -> str:
    if text is None:
        return ""
    if not isinstance(text, str):
        raise TypeError(f"normalize_text espera str, recibió {type(text).__name__}")

    text = unicodedata.normalize("NFC", text)
    text = text.translate(_INVISIBLE_CHARS)
    text = "".join(
        " " if unicodedata.category(ch) == "Cc" and not ch.isspace() else ch
        for ch in text
    )
    return _WHITESPACE_RE.sub(" ", text).strip()


def remove_accents(text: str) -> str:
    if text is None:
        return ""
    if not isinstance(text, str):
        raise TypeError(f"remove_accents espera str, recibió {type(text).__name__}")

    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", without_marks)


def tokenize_text(text: str) -> List[str]:
    return _TOKEN_RE.findall(normalize_text(text))


@lru_cache(maxsize=None)
def _load_stopwords(path: str) -> frozenset:
    words = set()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            word = line.strip()
            if word and not word.startswith("#"):
                words.add(remove_accents(word.lower()))
    return frozenset(words)


def get_stopwords() -> frozenset:
    return _load_stopwords(str(STOPWORDS_FILE))


def remove_stopwords(tokens: Iterable[str], language: str = "spanish") -> List[str]:
    if language.lower() not in _SUPPORTED_LANGUAGES:
        raise ValueError(f"Idioma no soportado: {language!r}. Solo se admite 'spanish'.")

    stopwords = get_stopwords()
    return [token for token in tokens if remove_accents(token.lower()) not in stopwords]


def _spanish_light_stem(word: str) -> str:
    if len(word) < 5:
        return word

    chars = list(word)
    for i, ch in enumerate(chars):
        if ch in "àáâä":
            chars[i] = "a"
        elif ch in "òóôö":
            chars[i] = "o"
        elif ch in "èéêë":
            chars[i] = "e"
        elif ch in "ùúûü":
            chars[i] = "u"
        elif ch in "ìíîï":
            chars[i] = "i"

    last = chars[-1]
    if last in "oae":
        return "".join(chars[:-1])
    if last == "s":
        if chars[-2] == "e" and chars[-3] == "s" and chars[-4] == "e":
            return "".join(chars[:-2])
        if chars[-2] == "e" and chars[-3] == "c":
            chars[-3] = "z"
            return "".join(chars[:-2])
        if chars[-2] in "oae":
            return "".join(chars[:-2])
    return "".join(chars)


def stem_text(tokens: Iterable[str]) -> List[str]:
    return [_spanish_light_stem(token.lower()) for token in tokens if token]


def preprocess_text(text: str) -> List[str]:
    tokens = tokenize_text(text)
    tokens = [remove_accents(token.lower()) for token in tokens]
    tokens = remove_stopwords(tokens)
    return stem_text(tokens)
