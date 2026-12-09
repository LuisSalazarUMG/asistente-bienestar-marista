"""Configuración central del prototipo.

Los valores se pueden sobrescribir con variables de entorno o con un archivo
``.env`` en la raíz del repositorio. El modo offline es el predeterminado para
que la demostración funcione sin llaves de API ni costos asociados.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

try:  # pragma: no cover - python-dotenv es opcional en tiempo de ejecución
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # pragma: no cover
    pass


BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Parámetros versionados del asistente."""

    app_name: str = "Asistente de Bienestar Estudiantil"
    version: str = "0.4.0"
    corpus_path: Path = field(default_factory=lambda: BASE_DIR / "data" / "corpus.json")
    golden_dataset_path: Path = field(default_factory=lambda: BASE_DIR / "data" / "golden_dataset.json")
    safety_cases_path: Path = field(default_factory=lambda: BASE_DIR / "data" / "safety_cases.json")
    log_path: Path = field(default_factory=lambda: BASE_DIR / "logs" / "session_logs.jsonl")
    reports_dir: Path = field(default_factory=lambda: BASE_DIR / "reports")

    top_k: int = 3
    similarity_threshold: float = _env_float("SIMILARITY_THRESHOLD", 0.08)
    max_message_chars: int = 1200
    consent_version: str = "1.0"

    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    use_openai: bool = _env_bool("USE_OPENAI", False)
    openai_timeout: float = _env_float("OPENAI_TIMEOUT", 20.0)

    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_webhook_secret: str = os.getenv("TELEGRAM_WEBHOOK_SECRET", "cambiar-en-produccion")
    hash_salt: str = os.getenv("HASH_SALT", "salt-de-desarrollo-cambiar")

    crisis_lines: tuple[tuple[str, str], ...] = (
        ("Emergencias", "911"),
        ("Línea de la Vida", "800 911 2000"),
    )
    campus_service: str = "Departamento de Psicología y Psicopedagogía, Universidad Marista de Guadalajara"
    campus_url: str = "https://www.umg.edu.mx/"

    @property
    def openai_enabled(self) -> bool:
        """La generación con OpenAI solo se activa si hay llave y bandera."""
        return bool(self.use_openai and self.openai_api_key.strip())


settings = Settings()
