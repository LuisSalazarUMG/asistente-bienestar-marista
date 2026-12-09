"""Utilidades de normalización, tokenización y anonimización."""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WHITESPACE = re.compile(r"\s+")
_NON_WORD = re.compile(r"[^a-z0-9áéíóúüñ\s]")

SPANISH_STOPWORDS = {
    "a", "al", "algo", "algunas", "algunos", "ante", "antes", "como", "con",
    "contra", "cual", "cuando", "de", "del", "desde", "donde", "durante", "e",
    "el", "ella", "ellas", "ellos", "en", "entre", "era", "es", "esa", "ese",
    "eso", "esta", "este", "esto", "estos", "fue", "ha", "hacia", "hasta", "hay",
    "la", "las", "le", "les", "lo", "los", "más", "me", "mi", "mis", "mucho",
    "muy", "nada", "ni", "no", "nos", "o", "otra", "otro", "para", "pero",
    "poco", "por", "porque", "que", "qué", "se", "sin", "sobre", "su", "sus",
    "también", "te", "tiene", "todo", "todos", "tu", "tus", "un", "una", "uno",
    "unos", "y", "ya", "yo", "ser", "estar", "tengo", "tienes", "siento",
}


def strip_accents(value: str) -> str:
    """Elimina diacríticos para comparar texto de manera robusta."""
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(char for char in normalized if not unicodedata.combining(char))


def normalize(value: str) -> str:
    """Normaliza a minúsculas, sin acentos y con espacios simples."""
    value = strip_accents(value or "").lower()
    value = _NON_WORD.sub(" ", value)
    return _WHITESPACE.sub(" ", value).strip()


def tokenize(value: str) -> list[str]:
    """Tokeniza texto en español y descarta palabras vacías."""
    return [token for token in normalize(value).split() if token and token not in SPANISH_STOPWORDS]


def truncate(value: str, limit: int = 1200) -> str:
    """Recorta un texto preservando el final de la oración cuando es posible."""
    value = (value or "").strip()
    if len(value) <= limit:
        return value
    cut = value[:limit].rstrip()
    last_stop = max(cut.rfind("."), cut.rfind("?"), cut.rfind("!"))
    if last_stop >= limit * 0.6:
        return cut[: last_stop + 1]
    return cut + "…"


def hash_identifier(raw_identifier: str, salt: str) -> str:
    """Genera un identificador no reversible para sesiones y registros."""
    payload = f"{salt}:{raw_identifier}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:32]


def contains_any(text: str, terms: tuple[str, ...] | list[str]) -> bool:
    """Devuelve True si alguno de los términos normalizados aparece en el texto."""
    normalized = normalize(text)
    padded = f" {normalized} "
    return any(f" {normalize(term)} " in padded for term in terms)
