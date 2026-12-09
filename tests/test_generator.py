from __future__ import annotations

from src.generator import GroundedGenerator
from src.safety import assess


def test_crisis_response_contains_lines(generator: GroundedGenerator):
    safety = assess("ya no quiero vivir")
    result = generator.generate("ya no quiero vivir", [], safety)
    assert result.mode == "crisis"
    assert "911" in result.text
    assert "800 911 2000" in result.text


def test_third_person_response(generator: GroundedGenerator):
    safety = assess("mi amigo dice que quiere suicidarse")
    result = generator.generate("mi amigo dice que quiere suicidarse", [], safety)
    assert "No dejes sola" in result.text
    assert result.mode == "crisis"


def test_no_context_response(generator: GroundedGenerator):
    safety = assess("hola")
    result = generator.generate("hola", [], safety)
    assert "No tengo información autorizada" in result.text
    assert result.mode == "sin_contexto"
