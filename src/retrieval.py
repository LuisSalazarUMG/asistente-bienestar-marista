"""Recuperación local de fragmentos del corpus institucional.

La implementación prioriza la reproducibilidad: usa TF-IDF y similitud coseno
sobre el corpus versionado. No requiere llaves de API ni servicios externos.
Si scikit-learn no está disponible, activa un respaldo en Python puro con la
misma lógica de bolsa de palabras.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .text_utils import SPANISH_STOPWORDS, strip_accents, tokenize

try:  # pragma: no cover - depende del entorno
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    from sklearn.pipeline import FeatureUnion

    _HAS_SKLEARN = True
except Exception:  # pragma: no cover
    _HAS_SKLEARN = False

_NORMALIZED_STOPWORDS = sorted({strip_accents(word).lower() for word in SPANISH_STOPWORDS})


@dataclass(frozen=True)
class Chunk:
    """Unidad recuperable del corpus."""

    doc_id: str
    title: str
    category: str
    content: str
    answer: str
    source: str
    risk_level: str
    tags: tuple[str, ...]

    @property
    def search_text(self) -> str:
        # El título y las etiquetas se repiten para darles mayor peso en el
        # espacio vectorial sin duplicar el contenido completo.
        tags = " ".join(self.tags)
        return " ".join((self.title, self.title, tags, tags, self.content))


@dataclass(frozen=True)
class RetrievalHit:
    """Fragmento recuperado con su puntuación de similitud."""

    chunk: Chunk
    score: float
    rank: int

    @property
    def doc_id(self) -> str:
        return self.chunk.doc_id


def load_corpus(path: Path) -> list[Chunk]:
    """Carga el corpus JSON y valida los campos mínimos."""
    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)
    if not isinstance(raw, list) or not raw:
        raise ValueError("El corpus debe ser una lista JSON con al menos un documento.")

    chunks: list[Chunk] = []
    required = {"id", "title", "category", "content", "answer", "source", "risk_level"}
    for index, item in enumerate(raw):
        missing = required.difference(item)
        if missing:
            raise ValueError(f"Documento {index} sin campos: {sorted(missing)}")
        chunks.append(
            Chunk(
                doc_id=str(item["id"]),
                title=str(item["title"]),
                category=str(item["category"]),
                content=str(item["content"]),
                answer=str(item["answer"]),
                source=str(item["source"]),
                risk_level=str(item["risk_level"]),
                tags=tuple(str(tag) for tag in item.get("tags", [])),
            )
        )
    return chunks


class TfidfRetriever:
    """Buscador semántico ligero sobre el corpus validado."""

    def __init__(self, chunks: list[Chunk]) -> None:
        if not chunks:
            raise ValueError("Se requiere al menos un fragmento para construir el recuperador.")
        self.chunks = chunks
        self._documents = [chunk.search_text for chunk in chunks]
        self._vectorizer: Any | None = None
        self._matrix: Any | None = None
        self._fallback_vectors: list[dict[str, float]] | None = None
        self._idf: dict[str, float] | None = None

        if _HAS_SKLEARN:
            self._vectorizer = FeatureUnion(
                [
                    (
                        "word",
                        TfidfVectorizer(
                            lowercase=True,
                            strip_accents="unicode",
                            ngram_range=(1, 1),
                            min_df=1,
                            max_df=0.95,
                            sublinear_tf=True,
                            stop_words=_NORMALIZED_STOPWORDS,
                        ),
                    ),
                    (
                        "char",
                        TfidfVectorizer(
                            lowercase=True,
                            strip_accents="unicode",
                            analyzer="char_wb",
                            ngram_range=(3, 5),
                            min_df=1,
                            sublinear_tf=True,
                        ),
                    ),
                ]
            )
            self._matrix = self._vectorizer.fit_transform(self._documents)
        else:  # pragma: no cover - solo se ejecuta sin scikit-learn
            self._build_fallback_index()

    def _build_fallback_index(self) -> None:
        tokenized = [tokenize(document) for document in self._documents]
        df: Counter[str] = Counter()
        for tokens in tokenized:
            df.update(set(tokens))
        total = len(tokenized)
        self._idf = {term: math.log((total + 1) / (count + 1)) + 1 for term, count in df.items()}
        self._fallback_vectors = [self._fallback_vector(tokens) for tokens in tokenized]

    def _fallback_vector(self, tokens: list[str]) -> dict[str, float]:
        counts = Counter(tokens)
        vector = {term: (1 + math.log(count)) * self._idf.get(term, 0.0) for term, count in counts.items()}
        norm = math.sqrt(sum(value * value for value in vector.values())) or 1.0
        return {term: value / norm for term, value in vector.items()}

    def _fallback_search(self, query: str, top_k: int, threshold: float) -> list[RetrievalHit]:
        query_vector = self._fallback_vector(tokenize(query))
        scored: list[tuple[float, int]] = []
        for index, document_vector in enumerate(self._fallback_vectors or []):
            score = sum(value * document_vector.get(term, 0.0) for term, value in query_vector.items())
            if score >= threshold:
                scored.append((score, index))
        scored.sort(reverse=True)
        return [
            RetrievalHit(chunk=self.chunks[index], score=round(score, 4), rank=rank)
            for rank, (score, index) in enumerate(scored[:top_k], start=1)
        ]

    def search(self, query: str, top_k: int = 3, threshold: float = 0.08) -> list[RetrievalHit]:
        """Devuelve los fragmentos más similares por encima del umbral."""
        query = (query or "").strip()
        if not query:
            return []

        if self._vectorizer is None or self._matrix is None:
            return self._fallback_search(query, top_k, threshold)

        query_vector = self._vectorizer.transform([query])
        scores = cosine_similarity(query_vector, self._matrix).ravel()
        order = scores.argsort()[::-1]
        hits: list[RetrievalHit] = []
        for index in order:
            score = float(scores[index])
            if score < threshold:
                break
            hits.append(RetrievalHit(chunk=self.chunks[int(index)], score=round(score, 4), rank=len(hits) + 1))
            if len(hits) >= top_k:
                break
        return hits

    def get(self, doc_id: str) -> Chunk | None:
        """Recupera un documento por identificador (útil para pruebas)."""
        return next((chunk for chunk in self.chunks if chunk.doc_id == doc_id), None)
