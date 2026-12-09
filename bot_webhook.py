"""Webhook opcional para Telegram y API mínima de prueba.

Ejecución:
    uvicorn bot_webhook:app --reload

Variables necesarias para Telegram:
    TELEGRAM_BOT_TOKEN
    TELEGRAM_WEBHOOK_SECRET

El endpoint ``POST /chat`` permite probar el orquestador sin Telegram. En
producción se recomienda un almacén persistente de sesiones, límites de tasa y
un canal autenticado para las alertas.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from src.config import settings
from src.generator import GroundedGenerator
from src.orchestrator import ChatOrchestrator, SessionState
from src.retrieval import TfidfRetriever, load_corpus
from src.session_logger import SessionLogger

app = FastAPI(title="Asistente de Bienestar Estudiantil", version=settings.version)

_sessions: dict[str, SessionState] = {}
_orchestrator: ChatOrchestrator | None = None


def get_orchestrator() -> ChatOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        chunks = load_corpus(settings.corpus_path)
        retriever = TfidfRetriever(chunks)
        generator = GroundedGenerator(settings)
        logger = SessionLogger(settings.log_path, settings.version)
        _orchestrator = ChatOrchestrator(settings, retriever, generator, logger)
    return _orchestrator


def get_session(raw_id: str) -> SessionState:
    orchestrator = get_orchestrator()
    session = orchestrator.new_session(raw_id)
    if session.session_id not in _sessions:
        _sessions[session.session_id] = session
    return _sessions[session.session_id]


class ChatRequest(BaseModel):
    session_id: str = "demo"
    message: str


class ChatResponse(BaseModel):
    text: str
    safety_level: str
    intent: str
    latency_ms: float
    sources: list[str]
    generation_mode: str


@app.get("/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "version": settings.version,
        "openai_enabled": settings.openai_enabled,
        "telegram_configured": bool(settings.telegram_bot_token),
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest) -> ChatResponse:
    session = get_session(payload.session_id)
    response = get_orchestrator().handle(payload.message, session)
    return ChatResponse(
        text=response.text,
        safety_level=response.safety.level,
        intent=response.intent,
        latency_ms=response.latency_ms,
        sources=list(response.generation.sources),
        generation_mode=response.generation.mode,
    )


async def send_telegram_message(chat_id: int, text: str) -> None:
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=503, detail="TELEGRAM_BOT_TOKEN no configurado.")
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(
            url,
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
        )
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Telegram rechazó el mensaje.")


@app.post("/webhook/{secret}")
async def telegram_webhook(secret: str, request: Request) -> dict[str, Any]:
    if secret != settings.telegram_webhook_secret:
        raise HTTPException(status_code=403, detail="Secreto de webhook inválido.")

    update = await request.json()
    message = update.get("message") or update.get("edited_message")
    if not message:
        return {"ok": True, "ignored": "sin mensaje"}

    chat_id = message.get("chat", {}).get("id")
    text = message.get("text")
    if not chat_id or not text:
        return {"ok": True, "ignored": "mensaje sin texto"}

    session = get_session(str(chat_id))
    response = get_orchestrator().handle(text, session)
    await send_telegram_message(chat_id, response.text)
    return {"ok": True}


@app.post("/telegram/set-webhook")
async def set_webhook(public_url: str) -> dict[str, Any]:
    """Registra el webhook en Telegram (requiere token y URL pública)."""
    if not settings.telegram_bot_token:
        raise HTTPException(status_code=503, detail="TELEGRAM_BOT_TOKEN no configurado.")
    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/setWebhook"
    target = f"{public_url.rstrip('/')}/webhook/{settings.telegram_webhook_secret}"
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.post(url, json={"url": target})
    return response.json()
