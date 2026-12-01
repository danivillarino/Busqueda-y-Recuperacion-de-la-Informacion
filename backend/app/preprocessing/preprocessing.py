"""Preprocesamiento de texto en español (Persona 2).

Este módulo reproduce en Python la MISMA cadena de análisis que aplica Solr al
tipo de campo ``text_es`` (ver ``solr/config/managed-schema``):

    Solr (text_es)                         Python (este módulo)
    -------------------------------------  ----------------------------------
    StandardTokenizerFactory            -> tokenize_text()
    LowerCaseFilterFactory              -> str.lower()
    ASCIIFoldingFilterFactory           -> remove_accents()
    StopFilterFactory(stopwords_es.txt) -> remove_stopwords()
    SpanishLightStemFilterFactory       -> stem_text()

Por qué importa que coincidan: si Python y Solr procesan distinto, una prueba
en Python podría decir "esta palabra se busca como X" mientras Solr la indexa
como Y. Para evitarlo:

* Las stopwords se leen del MISMO archivo que usa Solr
  (``solr/config/stopwords_es.txt``); no hay una segunda lista en Python.
* ``stem_text`` es una traducción literal del ``SpanishLightStemmer`` de
  Lucene (el que usa ``SpanishLightStemFilterFactory``).

IMPORTANTE (evitar doble procesamiento): los documentos se envían a Solr con
su texto ORIGINAL. Solr ya analiza los campos al indexar y al consultar, así
que NO hay que pasar el contenido por ``preprocess_text`` antes de indexarlo
ni antes de enviar una consulta. Estas funciones sirven para pruebas,
depuración y para los casos en que el backend necesite tokens explícitos.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Iterable, List

# Ruta al archivo de stopwords compartido con Solr.
# preprocessing.py -> preprocessing/ -> app/ -> backend/ -> raíz del repositorio
REPO_ROOT = Path(__file__).resolve().parents[3]
STOPWORDS_FILE = REPO_ROOT / "solr" / "config" / "stopwords_es.txt"

# Idiomas aceptados por remove_stopwords. El proyecto solo trabaja en español.
_SUPPORTED_LANGUAGES = {"spanish", "es", "español", "espanol"}

# Caracteres invisibles que suelen venir del HTML y no aportan contenido:
# espacio de ancho cero, unión/no-unión de ancho cero, BOM y guion suave.
_INVISIBLE_CHARS = dict.fromkeys(map(ord, "​‌‍﻿­"), None)

# Cualquier secuencia de espacios en blanco Unicode (incluye \n, \t, \xa0...).
_WHITESPACE_RE = re.compile(r"\s+")

# Aproximación en Python del StandardTokenizer de Lucene (reglas UAX#29),
# verificada contra Solr real (ver pruebas de integración):
# * Un token es una secuencia de letras, dígitos y guiones bajos
#   ("python3", "año", "texto_con_guiones": UAX#29 no corta en "_").
# * Un punto o apóstrofo ENTRE caracteres alfanuméricos no corta el token
#   ("e.g", "o'higgins"), igual que en UAX#29.
# * Una coma entre dígitos tampoco corta ("1,000"); un punto ya está cubierto
#   ("3.14").
# * El guion y la demás puntuación sí separan ("e-mail" -> "e", "mail").
_TOKEN_RE = re.compile(r"\w+(?:[.'’]\w+|(?<=\d),(?=\d)\w+)*")


def normalize_text(text: str) -> str:
    """Normaliza espacios y caracteres invisibles SIN alterar el contenido.

    Conserva mayúsculas, acentos y puntuación; solo:
      1. Unifica la representación Unicode (NFC): "é" escrita como "e" + tilde
         combinante pasa a ser un único carácter "é".
      2. Elimina caracteres invisibles (ancho cero, BOM, guion suave).
      3. Convierte cualquier secuencia de espacios, tabulaciones o saltos de
         línea (incluido el espacio no separable) en un solo espacio.
      4. Recorta espacios al inicio y al final.

    ``None`` se trata como texto vacío para tolerar metadatos ausentes.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        raise TypeError(f"normalize_text espera str, recibió {type(text).__name__}")

    text = unicodedata.normalize("NFC", text)
    text = text.translate(_INVISIBLE_CHARS)
    # Los caracteres de control (categoría Cc) distintos de espacios se
    # sustituyen por espacio para no pegar palabras accidentalmente.
    text = "".join(
        " " if unicodedata.category(ch) == "Cc" and not ch.isspace() else ch
        for ch in text
    )
    return _WHITESPACE_RE.sub(" ", text).strip()


def remove_accents(text: str) -> str:
    """Devuelve una COPIA del texto sin diacríticos ("canción" -> "cancion").

    Equivale al ASCIIFoldingFilter de Solr para el español: también
    convierte "ñ" en "n" y "ü" en "u". El texto recibido no se modifica (las
    cadenas en Python son inmutables), por lo que el original se conserva.
    """
    if text is None:
        return ""
    if not isinstance(text, str):
        raise TypeError(f"remove_accents espera str, recibió {type(text).__name__}")

    # NFD separa cada letra de su marca ("ñ" -> "n" + "◌̃"); después se
    # descartan las marcas combinantes (categoría Unicode "Mn").
    decomposed = unicodedata.normalize("NFD", text)
    without_marks = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", without_marks)


def tokenize_text(text: str) -> List[str]:
    """Divide el texto en tokens, conservando mayúsculas y acentos.

    La puntuación se descarta: "¿Qué es Python?" -> ["Qué", "es", "Python"].
    """
    return _TOKEN_RE.findall(normalize_text(text))


@lru_cache(maxsize=None)
def _load_stopwords(path: str) -> frozenset:
    """Lee el archivo de stopwords con el mismo formato que Solr ("wordset").

    Formato: una palabra por línea; las líneas vacías y las que empiezan por
    ``#`` se ignoran. Las palabras se guardan en minúsculas y sin acentos para
    compararlas igual que Solr (que pliega acentos ANTES del StopFilter).
    El resultado se cachea: el archivo se lee una sola vez por proceso.
    """
    words = set()
    with open(path, encoding="utf-8") as handle:
        for line in handle:
            word = line.strip()
            if word and not word.startswith("#"):
                words.add(remove_accents(word.lower()))
    return frozenset(words)


def get_stopwords() -> frozenset:
    """Devuelve el conjunto de stopwords compartido con Solr (normalizado)."""
    return _load_stopwords(str(STOPWORDS_FILE))


def remove_stopwords(tokens: Iterable[str], language: str = "spanish") -> List[str]:
    """Elimina las palabras vacías de una lista de tokens.

    La comparación ignora mayúsculas y acentos ("Él", "el" y "EL" se eliminan),
    pero los tokens que se conservan se devuelven tal como llegaron.
    """
    if language.lower() not in _SUPPORTED_LANGUAGES:
        raise ValueError(f"Idioma no soportado: {language!r}. Solo se admite 'spanish'.")

    stopwords = get_stopwords()
    return [token for token in tokens if remove_accents(token.lower()) not in stopwords]


def _spanish_light_stem(word: str) -> str:
    """Traducción literal de ``org.apache.lucene.analysis.es.SpanishLightStemmer``.

    Es un stemmer "ligero": solo quita terminaciones de género y número, lo
    que reduce errores frente a stemmers agresivos. Reglas:
      * Palabras de menos de 5 caracteres no se modifican.
      * Se quitan acentos de vocales (à á â ä -> a, etc.). La "ñ" se conserva.
      * Termina en o / a / e         -> se quita la vocal  (gato  -> gat)
      * Termina en "eses"            -> se quita "es"      (meses -> mes)
      * Termina en "ces"             -> "ces" pasa a "z"   (luces -> luz)
      * Termina en os / as / es      -> se quitan 2 letras (gatos -> gat)
      * Cualquier otro caso          -> sin cambios        (canción)
    """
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
    """Aplica el stemming ligero del español a cada token.

    Los tokens se pasan a minúsculas antes de reducirlos, porque el stemmer
    de Lucene solo reconoce terminaciones en minúscula (en Solr el
    LowerCaseFilter va antes). Los tokens vacíos se descartan.
    """
    return [_spanish_light_stem(token.lower()) for token in tokens if token]


def preprocess_text(text: str) -> List[str]:
    """Ejecuta la cadena completa, en el mismo orden que el analizador de Solr.

    "Los niños estudian programación" -> ["nin", "estudian", "programacion"]
    """
    tokens = tokenize_text(text)
    tokens = [remove_accents(token.lower()) for token in tokens]
    tokens = remove_stopwords(tokens)
    return stem_text(tokens)
