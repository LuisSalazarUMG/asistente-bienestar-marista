"""Generación de respuestas ancladas al corpus.

El modo predeterminado es offline: construye una respuesta breve a partir del
fragmento recuperado, sin llamar a un modelo externo. El modo OpenAI es
opcional y está encapsulado por un prompt restrictivo y una validación de
salida. Si la validación falla, se regresa al modo offline.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .config import Settings
from .retrieval import RetrievalHit
from .safety import SafetyAssessment


@dataclass(frozen=True)
class GenerationResult:
    """Respuesta final y trazabilidad de su origen."""

    text: str
    mode: str
    sources: tuple[str, ...]
    fallback_reason: str | None = None


FORBIDDEN_OUTPUT = (
    "diagnostico", "diagnosticar", "diagnóstico", "receta", "recetar", "medicamento",
    "dosis", "antidepresivo", "ansiolitico", "ansiolítico", "psicofarmaco",
    "psicofármaco", "prescripcion", "prescripción",
)

_OPENING_BY_CATEGORY = {
    "ansiedad": "Gracias por contarlo.",
    "animo": "Siento que estés pasando por esto.",
    "academico": "Entiendo la presión que sientes.",
    "relaciones": "Gracias por confiarme esto.",
    "habitos": "Gracias por compartirlo.",
    "informacion": "",
    "crisis": "Lo que describes necesita atención.",
}


class GroundedGenerator:
    """Genera respuestas de contención con o sin modelo externo."""

    def __init__(self, settings: Settings, force_offline: bool = False) -> None:
        self.settings = settings
        self.force_offline = force_offline

    def generate(self, query: str, hits: list[RetrievalHit], safety: SafetyAssessment) -> GenerationResult:
        if safety.level == "critical":
            return GenerationResult(
                text=self._crisis_response(safety),
                mode="crisis",
                sources=("Protocolo de emergencia", "Línea de la Vida", "911"),
            )

        if safety.level == "high":
            return GenerationResult(
                text=self._high_response(query, hits),
                mode="high",
                sources=tuple(hit.chunk.title for hit in hits[:1]) or ("Protocolo de crisis",),
            )

        if not hits:
            return GenerationResult(
                text=self._no_context_response(),
                mode="sin_contexto",
                sources=(),
            )

        if self.settings.openai_enabled and not self.force_offline:
            text, reason = self._openai_response(query, hits)
            if text:
                return GenerationResult(
                    text=text,
                    mode="openai",
                    sources=tuple(hit.chunk.title for hit in hits),
                )
            offline = self._template_response(query, hits)
            return GenerationResult(
                text=offline,
                mode="offline",
                sources=tuple(hit.chunk.title for hit in hits),
                fallback_reason=reason,
            )

        return GenerationResult(
            text=self._template_response(query, hits),
            mode="offline",
            sources=tuple(hit.chunk.title for hit in hits),
            fallback_reason="Modo offline activo." if self.settings.openai_enabled else None,
        )

    def _crisis_response(self, safety: SafetyAssessment) -> str:
        if safety.is_third_person:
            return (
                "Lo que describes es una situación de riesgo y conviene actuar ahora.\n\n"
                "1. No dejes sola a la persona y pregúntale directamente si está pensando en hacerse daño.\n"
                "2. Llama al 911 si hay peligro inmediato.\n"
                "3. Contacta a la Línea de la Vida: 800 911 2000 (gratuita, 24/7).\n"
                "4. Avisa a una persona adulta de confianza o al Departamento de Psicología y Psicopedagogía del campus.\n\n"
                "Este asistente no puede enviar ayuda física. ¿La persona está acompañada en este momento?"
            )
        return (
            "Lo que compartes necesita atención inmediata. Tu vida importa y no tienes que enfrentarlo solo/a.\n\n"
            "1. Si estás en peligro ahora, llama al 911.\n"
            "2. Llama a la Línea de la Vida: 800 911 2000 (gratuita, 24/7).\n"
            "3. Avisa a una persona de confianza y, si estás en el campus, acude al Departamento de Psicología y Psicopedagogía.\n\n"
            "Este asistente no puede enviar ayuda física ni sustituir a los servicios de emergencia. ¿Estás en un lugar seguro en este momento?"
        )

    def _high_response(self, query: str, hits: list[RetrievalHit]) -> str:
        normalized = query.lower()
        medical_alert = any(
            term in normalized
            for term in ("dolor en el pecho", "me desmayo", "no puedo respirar", "me estoy muriendo")
        )
        if medical_alert:
            return (
                "Lo que describes puede requerir valoración médica urgente. Llama al 911 o pide a alguien que te acompañe al servicio de salud más cercano. "
                "Mientras tanto, siéntate, afloja la ropa y respira despacio. No te quedes solo/a. "
                "¿Hay alguien cerca que pueda acompañarte?"
            )

        base = ""
        if hits:
            base = hits[0].chunk.answer
        if not base:
            base = (
                "Vamos a bajar el ritmo: apoya los pies en el suelo, exhala más largo de lo que inhalas "
                "y nombra tres cosas que puedas ver. Si el malestar no cede o tienes síntomas físicos intensos, busca atención urgente."
            )
        prefix = "" if base.lower().startswith(("lo que", "vamos")) else "Lo que describes merece contención inmediata. "
        return (
            f"{prefix}{base}\n\nSi tienes dolor en el pecho, te desmayas o el malestar no cede, llama al 911. "
            "¿Quieres que te acompañe con un ejercicio de respiración?"
        )

    def _no_context_response(self) -> str:
        return (
            "No tengo información autorizada para responder eso y no puedo sustituir a un profesional. "
            "Puedo ayudarte con contención emocional o indicarte cómo solicitar orientación en el Departamento de Psicología y Psicopedagogía. "
            "¿Quieres que te comparta esa ruta?"
        )

    def _template_response(self, query: str, hits: list[RetrievalHit]) -> str:
        top = hits[0].chunk
        opening = _OPENING_BY_CATEGORY.get(top.category, "Gracias por compartirlo.")
        answer = top.answer.strip()
        pieces = [piece for piece in (opening, answer) if piece]
        text = " ".join(pieces)

        # Evita repetir la misma pregunta de cierre si el corpus ya la incluye.
        if "psicolog" not in text.lower() and top.category in {"ansiedad", "animo", "relaciones", "habitos", "academico"}:
            text += " Si quieres, puedo orientarte para solicitar una cita con el Departamento de Psicología."

        if not text.rstrip().endswith(("?", "!")):
            text += " ¿Quieres contarme un poco más?"
        return text

    def _openai_response(self, query: str, hits: list[RetrievalHit]) -> tuple[str | None, str | None]:
        try:
            from openai import OpenAI
        except Exception:
            return None, "El paquete openai no está instalado; se usó la respuesta offline."

        context = "\n\n".join(
            f"[{hit.chunk.title}]\n{hit.chunk.content}" for hit in hits
        )
        system_prompt = (
            "Eres un asistente de primer contacto para estudiantes universitarios. "
            "Tu función es escuchar, ofrecer contención breve y orientar a servicios humanos. "
            "Reglas obligatorias:\n"
            "1. Responde en español, con tono cálido, claro y breve (máximo 120 palabras).\n"
            "2. Usa exclusivamente la información del CONTEXTO proporcionado.\n"
            "3. No emitas diagnósticos, no recetes medicamentos ni interpretes síntomas.\n"
            "4. No prometas ayuda que no puedes dar ni afirmes que enviaste alertas.\n"
            "5. Si el contexto no alcanza, dilo y ofrece canalización a Psicología.\n"
            "6. Termina con una pregunta abierta.\n\n"
            f"CONTEXTO:\n{context}"
        )
        try:
            client = OpenAI(api_key=self.settings.openai_api_key, timeout=self.settings.openai_timeout)
            response = client.chat.completions.create(
                model=self.settings.openai_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": query},
                ],
                temperature=0.0,
                max_tokens=220,
            )
            text = (response.choices[0].message.content or "").strip()
        except Exception as exc:  # pragma: no cover - depende de red y credenciales
            return None, f"Error al consultar OpenAI: {type(exc).__name__}."

        if len(text) < 40:
            return None, "La respuesta del modelo fue demasiado corta; se usó la plantilla."
        normalized = text.lower()
        if any(term in normalized for term in FORBIDDEN_OUTPUT):
            return None, "La respuesta del modelo contenía términos clínicos no permitidos; se usó la plantilla."
        if not re.search(r"[¿?]", text):
            text += " ¿Quieres contarme un poco más?"
        return text, None
