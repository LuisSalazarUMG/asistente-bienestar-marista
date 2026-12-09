from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.retrieval import TfidfRetriever, load_corpus


def load_golden():
    with open("data/golden_dataset.json", encoding="utf-8") as handle:
        return json.load(handle)


@pytest.fixture(scope="module")
def retriever():
    return TfidfRetriever(load_corpus(Path("data/corpus.json")))


@pytest.mark.parametrize("case", load_golden(), ids=lambda case: case["id"])
def test_expected_document_is_retrieved(retriever, case):
    hits = retriever.search(case["query"], top_k=3, threshold=0.0)
    retrieved = [hit.doc_id for hit in hits]
    assert set(retrieved) & set(case["expected_ids"]), f"{case['query']!r}: {retrieved}"


def test_threshold_rejects_gibberish(retriever):
    hits = retriever.search("zzzz qqqq xxxx", top_k=3, threshold=0.2)
    assert hits == []


def test_get_document(retriever):
    assert retriever.get("panico") is not None
    assert retriever.get("no-existe") is None
