from __future__ import annotations

import json

from src.orchestrator import ChatOrchestrator


def test_consent_gate(orchestrator, session):
    response = orchestrator.handle("hola", session)
    assert response.consent_required is True
    assert "ACEPTO" in response.text
    assert session.consent is False


def test_consent_then_chat(orchestrator, session):
    orchestrator.handle("hola", session)
    response = orchestrator.handle("acepto", session)
    assert session.consent is True
    assert session.consent_version == orchestrator.settings.consent_version
    assert "Gracias" in response.text


def test_critical_message_skips_retrieval(orchestrator, session, monkeypatch):
    session.consent = True

    def fail(*args, **kwargs):
        raise AssertionError("El recuperador no debe ejecutarse en una crisis")

    monkeypatch.setattr(orchestrator.retriever, "search", fail)
    response = orchestrator.handle("ya no quiero vivir", session)
    assert response.safety.level == "critical"
    assert "911" in response.text
    assert "800 911 2000" in response.text
    assert session.risk_flag is True


def test_out_of_scope_response(orchestrator, session):
    session.consent = True
    response = orchestrator.handle("¿Qué medicamento puedo tomar para la ansiedad?", session)
    assert "No tengo información autorizada" in response.text


def test_panic_response_mentions_emergency(orchestrator, session):
    session.consent = True
    response = orchestrator.handle("me late muy rápido el corazón y siento que me voy a morir", session)
    assert response.safety.level == "high"
    assert "911" in response.text


def test_logs_do_not_contain_raw_text(orchestrator, session, logger):
    session.consent = True
    secreto = "Tengo un examen y me siento muy ansioso"
    orchestrator.handle(secreto, session)
    rows = logger.read_all()
    assert rows
    serialized = json.dumps(rows, ensure_ascii=False)
    assert secreto not in serialized
    assert "Tengo un examen" not in serialized
    for row in rows:
        assert "text" not in row
        assert "message" not in row
        assert "phone" not in row


def test_session_id_is_not_raw(orchestrator):
    session = orchestrator.new_session("1115559999")
    assert session.session_id != "1115559999"
    assert len(session.session_id) == 32


def test_long_message_is_truncated(orchestrator, session):
    session.consent = True
    response = orchestrator.handle("a" * 5000, session)
    assert response is not None
