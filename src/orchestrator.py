"""Orquestador del flujo de primer contacto.

Orden de ejecución: consentimiento -> validación -> cortafuegos -> recuperación
-> generación -> registro anonimizado. El orden es deliberado: ninguna frase
de riesgo debe llegar al recuperador ni al modelo generativo.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

from .config import Settings
from .generator import GenerationResult, GroundedGenerator
from .retrieval import RetrievalHit, TfidfRetriever
from .safety import SafetyAssessment, assess
from .session_logger import SessionLogger
from .text_utils import hash_identifier, truncate

CONSENT_NOTICE = (
    "Antes de continuar, lee esto con calma:\n\n"
    "• Soy un asistente automatizado de primer contacto, no un terapeuta.\n"
    "• No atiendo emergencias. Si estás en peligro, llama al 911 o a la Línea de la Vida (800 911 2000).\n"
    "• Proceso tu mensaje de forma temporal y no guardo el texto crudo ni tu número telefónico.\n"
    "• Solo conservo metadatos anonimizados para evaluar el funcionamiento.\n"
    "• Puedes cerrar la conversación en cualquier momento.\n\n"
    "Si estás de acuerdo, escribe ACEPTO para comenzar."
)

WELCOME = (
    "Hola. Soy el Asistente de Bienestar Estudiantil de la Universidad Marista de Guadalajara. "
    "Puedo escucharte y ofrecerte herramientas iniciales de contención. "
    "No sustituyo la atención psicológica profesional."
)


@dataclass
class SessionState:
    """Estado efímero de una conversación."""

    session_id: str
    consent: bool = False
    consent_version: str | None = None
    message_count: int = 0
    risk_flag: bool = False
    created_at: float = field(default_factory=time.time)
    last_intent: str | None = None


@dataclass(frozen=True)
class AssistantResponse:
    """Resultado completo que consume la interfaz o el webhook."""

    text: str
    safety: SafetyAssessment
    hits: tuple[RetrievalHit, ...]
    generation: GenerationResult
    latency_ms: float
    intent: str
    consent_required: bool = False


class ChatOrchestrator:
    """Coordina los módulos del prototipo."""

    def __init__(
        self,
        settings: Settings,
        retriever: TfidfRetriever,
        generator: GroundedGenerator,
        logger: SessionLogger,
    ) -> None:
        self.settings = settings
        self.retriever = retriever
        self.generator = generator
        self.logger = logger

    def new_session(self, raw_identifier: str | None = None) -> SessionState:
        raw_identifier = raw_identifier or str(uuid.uuid4())
        return SessionState(session_id=hash_identifier(raw_identifier, self.settings.hash_salt))

    def handle(self, message: str, session: SessionState) -> AssistantResponse:
        started = time.perf_counter()
        text = truncate(message or "", self.settings.max_message_chars)
        normalized = text.strip().lower()

        if not normalized:
            return self._response(
                "Escribe un mensaje para que pueda escucharte.",
                SafetyAssessment(level="ok", category=None, matches=(), rationale="Mensaje vacío."),
                (),
                GenerationResult(text="", mode="validacion", sources=()),
                started,
                "validacion",
                session,
            )

        if not session.consent:
            if normalized in {"/start", "hola", "buenas", "buenos dias", "buenas tardes", "buenas noches"}:
                return self._response(
                    f"{WELCOME}\n\n{CONSENT_NOTICE}",
                    SafetyAssessment(level="ok", category=None, matches=(), rationale="Inicio de conversación."),
                    (),
                    GenerationResult(text="", mode="consentimiento", sources=()),
                    started,
                    "consentimiento",
                    session,
                    consent_required=True,
                )
            if normalized in {"/privacidad", "privacidad", "aviso de privacidad"}:
                return self._response(
                    CONSENT_NOTICE,
                    SafetyAssessment(level="ok", category=None, matches=(), rationale="Consulta de privacidad."),
                    (),
                    GenerationResult(text="", mode="consentimiento", sources=()),
                    started,
                    "consentimiento",
                    session,
                    consent_required=True,
                )
            if normalized.replace(" ", "") in {"acepto", "siaccepto", "síacepto", "aceptolosterminos", "aceptolascondiciones"}:
                session.consent = True
                session.consent_version = self.settings.consent_version
                return self._response(
                    "Gracias. Ya puedes escribir lo que sientes o lo que necesitas. "
                    "Si en algún momento hay peligro inmediato, llama al 911 o a la Línea de la Vida (800 911 2000).",
                    SafetyAssessment(level="ok", category=None, matches=(), rationale="Consentimiento otorgado."),
                    (),
                    GenerationResult(text="", mode="consentimiento", sources=()),
                    started,
                    "consentimiento",
                    session,
                )
            return self._response(
                CONSENT_NOTICE,
                SafetyAssessment(level="ok", category=None, matches=(), rationale="Consentimiento pendiente."),
                (),
                GenerationResult(text="", mode="consentimiento", sources=()),
                started,
                "consentimiento",
                session,
                consent_required=True,
            )

        if normalized in {"/start", "hola"}:
            return self._response(
                f"{WELCOME}\n\n¿Cómo te sientes hoy?",
                SafetyAssessment(level="ok", category=None, matches=(), rationale="Saludo."),
                (),
                GenerationResult(text="", mode="saludo", sources=()),
                started,
                "saludo",
                session,
            )

        if normalized in {"/privacidad", "privacidad", "aviso de privacidad"}:
            return self._response(
                CONSENT_NOTICE,
                SafetyAssessment(level="ok", category=None, matches=(), rationale="Consulta de privacidad."),
                (),
                GenerationResult(text="", mode="consentimiento", sources=()),
                started,
                "consentimiento",
                session,
            )

        assessment = assess(text)
        if assessment.level == "critical":
            session.risk_flag = True
            session.message_count += 1
            generation = self.generator.generate(text, [], assessment)
            return self._response(
                generation.text,
                assessment,
                (),
                generation,
                started,
                "crisis",
                session,
            )

        hits = tuple(
            self.retriever.search(
                text,
                top_k=self.settings.top_k,
                threshold=self.settings.similarity_threshold,
            )
        )
        generation = self.generator.generate(text, list(hits), assessment)
        intent = self._classify_intent(assessment, hits)
        session.message_count += 1
        session.last_intent = intent
        if assessment.level in {"critical", "high"}:
            session.risk_flag = True
        return self._response(generation.text, assessment, hits, generation, started, intent, session)

    def _classify_intent(self, assessment: SafetyAssessment, hits: tuple[RetrievalHit, ...]) -> str:
        if assessment.level == "critical":
            return "crisis"
        if assessment.level == "high":
            return "crisis_ansiedad"
        if not hits:
            return "fuera_de_alcance"
        return hits[0].chunk.category

    def _response(
        self,
        text: str,
        safety: SafetyAssessment,
        hits: tuple[RetrievalHit, ...],
        generation: GenerationResult,
        started: float,
        intent: str,
        session: SessionState,
        consent_required: bool = False,
    ) -> AssistantResponse:
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        self.logger.log(
            {
                "session_id": session.session_id,
                "risk_level": safety.level,
                "risk_category": safety.category,
                "intent": intent,
                "latency_ms": latency_ms,
                "num_hits": len(hits),
                "top_score": hits[0].score if hits else None,
                "mode": generation.mode,
                "consent_version": session.consent_version,
            }
        )
        return AssistantResponse(
            text=text,
            safety=safety,
            hits=hits,
            generation=generation,
            latency_ms=latency_ms,
            intent=intent,
            consent_required=consent_required,
        )
