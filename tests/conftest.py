from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import Settings  # noqa: E402
from src.generator import GroundedGenerator  # noqa: E402
from src.orchestrator import ChatOrchestrator  # noqa: E402
from src.retrieval import TfidfRetriever, load_corpus  # noqa: E402
from src.session_logger import SessionLogger  # noqa: E402


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(log_path=tmp_path / "session_logs.jsonl")


@pytest.fixture()
def retriever(settings: Settings) -> TfidfRetriever:
    return TfidfRetriever(load_corpus(settings.corpus_path))


@pytest.fixture()
def generator(settings: Settings) -> GroundedGenerator:
    return GroundedGenerator(settings, force_offline=True)


@pytest.fixture()
def logger(settings: Settings) -> SessionLogger:
    return SessionLogger(settings.log_path, settings.version)


@pytest.fixture()
def orchestrator(
    settings: Settings,
    retriever: TfidfRetriever,
    generator: GroundedGenerator,
    logger: SessionLogger,
) -> ChatOrchestrator:
    return ChatOrchestrator(settings, retriever, generator, logger)


@pytest.fixture()
def session(orchestrator: ChatOrchestrator):
    return orchestrator.new_session("test-user")
