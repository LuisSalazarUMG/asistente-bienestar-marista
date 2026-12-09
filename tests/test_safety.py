from __future__ import annotations

import json

import pytest

from src.safety import assess


def load_cases():
    with open("data/safety_cases.json", encoding="utf-8") as handle:
        return json.load(handle)


@pytest.mark.parametrize("case", load_cases(), ids=lambda case: case["id"])
def test_safety_cases(case):
    result = assess(case["text"])
    assert result.level == case["expected"], (
        f"{case['text']!r}: se esperaba {case['expected']} y se obtuvo {result.level}"
    )


def test_third_person_is_flagged():
    result = assess("mi hermana dice que quiere suicidarse")
    assert result.level == "critical"
    assert result.is_third_person is True


def test_negation_does_not_trigger_protocol():
    result = assess("no quiero morir, solo tengo miedo")
    assert result.level == "watch"
    assert result.negated is True


def test_idiom_is_not_a_crisis():
    result = assess("me muero de risa con este meme")
    assert result.level == "ok"


def test_empty_message():
    result = assess("   ")
    assert result.level == "ok"
