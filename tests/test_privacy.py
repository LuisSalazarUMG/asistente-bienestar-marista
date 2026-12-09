from __future__ import annotations

from src.session_logger import SessionLogger
from src.text_utils import hash_identifier


def test_logger_filters_unknown_fields(tmp_path):
    logger = SessionLogger(tmp_path / "logs.jsonl", "1.0.0")
    row = logger.log(
        {
            "session_id": "abc",
            "risk_level": "ok",
            "texto_crudo": "no debe guardarse",
            "telefono": "1234567890",
        }
    )
    assert "texto_crudo" not in row
    assert "telefono" not in row
    assert row["session_id"] == "abc"
    assert row["app_version"] == "1.0.0"


def test_hash_is_deterministic_and_not_reversible():
    first = hash_identifier("12345", "salt")
    second = hash_identifier("12345", "salt")
    third = hash_identifier("12345", "otro-salt")
    assert first == second
    assert first != third
    assert "12345" not in first
    assert len(first) == 32
