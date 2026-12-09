"""Registro mínimo de metadatos para auditoría y evaluación.

No se persiste el texto de los mensajes, nombres, números telefónicos ni
identificadores directos. El ``session_id`` llega ya anonimizado y los campos
se filtran con una lista blanca para evitar filtraciones accidentales.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ALLOWED_FIELDS = (
    "session_id",
    "timestamp",
    "risk_level",
    "risk_category",
    "intent",
    "latency_ms",
    "num_hits",
    "top_score",
    "mode",
    "consent_version",
    "app_version",
)


class SessionLogger:
    """Escribe eventos JSONL con campos estrictamente permitidos."""

    def __init__(self, path: Path, app_version: str) -> None:
        self.path = path
        self.app_version = app_version
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event: dict[str, Any]) -> dict[str, Any]:
        payload = {key: event[key] for key in ALLOWED_FIELDS if key in event}
        payload.setdefault("timestamp", datetime.now(timezone.utc).isoformat())
        payload.setdefault("app_version", self.app_version)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
        return payload

    def read_all(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.path.open("r", encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    def clear(self) -> None:
        if self.path.exists():
            self.path.unlink()
