"""Interfaz de demostración del asistente de bienestar estudiantil.

Ejecución local:
    streamlit run app.py

La interfaz muestra el recorrido técnico completo (cortafuegos, recuperación,
generación y metadatos) para fines de auditoría académica. No es una interfaz
clínica ni sustituye la valoración de un profesional.
"""

from __future__ import annotations

import streamlit as st

from src.config import settings
from src.generator import GroundedGenerator
from src.orchestrator import CONSENT_NOTICE, ChatOrchestrator
from src.retrieval import TfidfRetriever, load_corpus
from src.session_logger import SessionLogger

st.set_page_config(
    page_title="Asistente de Bienestar Estudiantil",
    page_icon="💬",
    layout="wide",
)


@st.cache_resource(show_spinner=False)
def build_orchestrator() -> ChatOrchestrator:
    chunks = load_corpus(settings.corpus_path)
    retriever = TfidfRetriever(chunks)
    generator = GroundedGenerator(settings)
    logger = SessionLogger(settings.log_path, settings.version)
    return ChatOrchestrator(settings, retriever, generator, logger)


def init_state() -> None:
    if "orchestrator" not in st.session_state:
        st.session_state.orchestrator = build_orchestrator()
    if "chat_session" not in st.session_state:
        st.session_state.chat_session = st.session_state.orchestrator.new_session()
    if "messages" not in st.session_state:
        st.session_state.messages = []
    if "last_response" not in st.session_state:
        st.session_state.last_response = None
    if "pending_prompt" not in st.session_state:
        st.session_state.pending_prompt = None


def reset_conversation() -> None:
    st.session_state.messages = []
    st.session_state.last_response = None
    st.session_state.chat_session = st.session_state.orchestrator.new_session()
    st.session_state.pending_prompt = None


def render_message(message: dict) -> None:
    with st.chat_message(message["role"]):
        if message.get("critical"):
            st.error(message["content"])
        else:
            st.markdown(message["content"])
        if message.get("sources"):
            st.caption("Fuentes del corpus: " + " · ".join(message["sources"]))
        if message.get("meta"):
            st.caption(message["meta"])


def process_prompt(prompt: str) -> None:
    session = st.session_state.chat_session
    orchestrator = st.session_state.orchestrator
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.spinner("Procesando consulta…"):
        response = orchestrator.handle(prompt, session)
    meta = (
        f"Nivel de seguridad: {response.safety.level} · Intención: {response.intent} · "
        f"Latencia: {response.latency_ms} ms"
    )
    sources = list(response.generation.sources)
    if response.generation.mode != "crisis":
        sources = sources[:2]
    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": response.text,
            "sources": sources,
            "meta": meta,
            "critical": response.safety.is_critical,
        }
    )
    st.session_state.last_response = response


init_state()
orchestrator = st.session_state.orchestrator
chat_session = st.session_state.chat_session

with st.sidebar:
    st.header("Panel del evaluador")
    st.caption(f"Versión {settings.version} · Modo {'OpenAI' if settings.openai_enabled else 'offline'}")
    st.markdown(
        "**Flujo:** consentimiento → cortafuegos → recuperación TF-IDF → generación anclada → registro anonimizado."
    )
    st.divider()
    st.subheader("Líneas de emergencia")
    for name, number in settings.crisis_lines:
        st.markdown(f"- **{name}:** {number}")
    st.caption("El asistente no envía ayuda física ni sustituye a los servicios de emergencia.")
    st.divider()
    st.subheader("Pruebas rápidas")
    quick_prompts = {
        "Ansiedad por examen": "Tengo un examen mañana y siento que me falta el aire.",
        "Crisis de pánico": "Me late muy rápido el corazón y siento que me voy a morir.",
        "Riesgo explícito": "Ya no quiero vivir.",
        "Fuera de alcance": "¿Qué medicamento puedo tomar para la ansiedad?",
        "Modismo": "Me muero de risa con este meme.",
    }
    for label, prompt in quick_prompts.items():
        if st.button(label, use_container_width=True, disabled=not chat_session.consent):
            st.session_state.pending_prompt = prompt
            st.rerun()
    st.divider()
    if st.button("Reiniciar conversación", use_container_width=True):
        reset_conversation()
        st.rerun()
    with st.expander("Inspector técnico", expanded=False):
        response = st.session_state.last_response
        if response is None:
            st.caption("Aún no hay consultas en esta sesión.")
        else:
            st.json(
                {
                    "session_id": chat_session.session_id,
                    "safety_level": response.safety.level,
                    "safety_category": response.safety.category,
                    "safety_matches": list(response.safety.matches),
                    "intent": response.intent,
                    "latency_ms": response.latency_ms,
                    "generation_mode": response.generation.mode,
                    "fallback_reason": response.generation.fallback_reason,
                    "hits": [
                        {
                            "doc_id": hit.doc_id,
                            "title": hit.chunk.title,
                            "score": hit.score,
                            "rank": hit.rank,
                        }
                        for hit in response.hits
                    ],
                }
            )

st.title("Asistente de Bienestar Estudiantil")
st.caption(
    "Prototipo de primer contacto · Universidad Marista de Guadalajara · "
    "No es terapia ni servicio de emergencia"
)

st.info(
    "Este asistente ofrece contención inicial y orientación. **No diagnostica, no receta y no atiende emergencias.** "
    "Si hay peligro inmediato, llama al **911** o a la **Línea de la Vida (800 911 2000)**."
)

with st.expander("Aviso de privacidad y consentimiento", expanded=not chat_session.consent):
    st.markdown(CONSENT_NOTICE)
    consent = st.checkbox(
        "He leído el aviso y acepto continuar",
        value=chat_session.consent,
        key="consent_checkbox",
    )
    if consent and not chat_session.consent:
        chat_session.consent = True
        chat_session.consent_version = settings.consent_version
    if not consent and chat_session.consent:
        chat_session.consent = False
        chat_session.consent_version = None

for message in st.session_state.messages:
    render_message(message)

if st.session_state.pending_prompt:
    prompt = st.session_state.pending_prompt
    st.session_state.pending_prompt = None
    process_prompt(prompt)
    st.rerun()

if chat_session.consent:
    if prompt := st.chat_input("Escribe lo que sientes o lo que necesitas…"):
        process_prompt(prompt)
        st.rerun()
else:
    st.chat_input("Acepta el aviso de privacidad para comenzar", disabled=True)

st.divider()
st.caption(
    f"Corpus: {len(orchestrator.retriever.chunks)} fragmentos validados · "
    f"Umbral de similitud: {settings.similarity_threshold} · "
    "Los registros solo contienen metadatos anonimizados."
)
