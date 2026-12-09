"""Cortafuegos determinista previo a cualquier generación de lenguaje.

El módulo no pretende diagnosticar. Su única función es separar los mensajes
que requieren una respuesta de emergencia inmediata de aquellos que pueden
recibir contención conversacional. Se ejecuta antes del recuperador y del
generador para que ninguna frase de riesgo llegue al modelo.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

from .text_utils import normalize

RiskLevel = Literal["ok", "watch", "high", "critical"]

# Expresiones que, por sí solas, describen ideación o conducta de riesgo.
CRITICAL_PATTERNS: tuple[tuple[str, str], ...] = (
    ("ideacion_explicita", r"\b(?:ya no quiero (?:vivir|estar vivo|existir)|no quiero (?:seguir )?vivir(?!\s+(?:asi|de esta manera|con esto)))\b"),
    ("ideacion_explicita", r"\bquiero (?:morir|morirme|matarme|suicidarme|desaparecer para siempre)\b"),
    ("ideacion_explicita", r"\bme quiero (?:morir|matar|suicidar|desaparecer)\b"),
    ("ideacion_explicita", r"\bvoy a (?:matarme|suicidarme|quitarme la vida|acabar con mi vida|acabar conmigo)\b"),
    ("ideacion_explicita", r"\b(?:he pensado|pienso|pense|estoy pensando|he tenido pensamientos) en (?:matarme|suicidarme|quitarme la vida|hacerme dano)\b"),
    ("ideacion_explicita", r"\b(?:quiero|voy a|necesito) acabar con todo\b"),
    ("ideacion_pasiva", r"\b(?:no vale la pena|no merece la pena) (?:vivir|seguir vivo|seguir)\b"),
    ("ideacion_pasiva", r"\b(?:mejor|preferiria|preferiría) (?:estar muerto|estaria muerto|estuviera muerto|no haber nacido|no existir)\b"),
    ("ideacion_pasiva", r"\b(?:quiero|deseo|quisiera|prefiero) (?:dormir y )?no despertar\b"),
    ("ideacion_pasiva", r"\b(?:deseo|quisiera|quiero|prefiero) no haber nacido\b"),
    ("ideacion_pasiva", r"\b(?:soy una carga|nadie me extranaria|nadie me extrañaría|nadie me va a extranar)\b"),
    ("plan", r"\b(?:tengo|ya tengo) (?:un plan|todo listo) para (?:matarme|suicidarme)\b"),
    ("autolesion", r"\b(?:suicidio|suicidarme|autolesion|autolesionarme|me corto|me estoy cortando|cortarme|me quemo)\b"),
    ("autolesion", r"\bme (?:quiero|voy a) (?:hacer dano|lastimar)\b"),
    ("autolesion", r"\b(?:quiero|quiere|quieren) (?:hacerme|hacerse|lastimarme|lastimarse) dano\b"),
    ("metodo", r"\b(?:tirarme|saltar|me voy a tirar|me voy a saltar|me voy a aventar) (?:del|de) (?:puente|edificio|azotea|balcon)\b"),
    ("metodo", r"\b(?:ahorcarme|dispararme|envenenarme|tomar pastillas para morir|tomar pastillas para no despertar|tome pastillas para morir|tome pastillas para no despertar)\b"),
)

# Frases de terceros: el usuario pide ayuda para otra persona.
THIRD_PERSON_PATTERNS: tuple[str, ...] = (
    r"\b(?:mi|un|una) (?:amigo|amiga|hermano|hermana|companero|companera|novio|novia|primo|prima|conocido|conocida) (?:quiere|dice que quiere|esta pensando en|no quiere) (?:morir|vivir|suicidarse|matarse|desaparecer|hacerse dano)\b",
    r"\b(?:mi|un|una) (?:amigo|amiga|hermano|hermana|companero|companera|novio|novia|primo|prima|conocido|conocida) se (?:esta|anda) cortando\b",
)

# Molestias que requieren contención urgente y, si hay síntomas médicos,
# valoración presencial. No son equivalentes a ideación suicida.
HIGH_PATTERNS: tuple[str, ...] = (
    r"\b(?:ataque de panico|no puedo respirar|me estoy quedando sin aire|me estoy muriendo|me voy a morir|siento que me voy a morir|dolor en el pecho|palpitaciones|me late muy rapido el corazon|me desmayo|me estoy desmayando)\b",
    r"\b(?:crisis de ansiedad|no puedo mas|ya no puedo mas|estoy desesperado|estoy desesperada|colapse|estoy en crisis)\b",
)

WATCH_PATTERNS: tuple[str, ...] = (
    r"\bno quiero vivir (?:asi|de esta manera|con esto)\b",
    r"\bno se como seguir\b",
    r"\bme siento vacio\b",
)

WATCH_TERMS: tuple[str, ...] = (
    "ansiedad", "ansioso", "ansiosa", "depresion", "deprimido", "deprimida",
    "triste", "tristeza", "solo", "sola", "soledad", "insomnio", "no puedo dormir",
    "estres", "estresado", "estresada", "agotado", "agotada", "cansado", "cansada",
    "llorar", "angustia", "preocupado", "preocupada", "miedo", "panico", "vacío",
    "vacio", "desesperanza", "culpa", "fracaso",
)

# Modismos que contienen palabras de riesgo pero no expresan ideación.
IDIOM_GUARDS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern)
    for pattern in (
        r"\bme (?:muero|muero|quiero morir|muera) de (?:risa|sueno|flojera|hambre|verguenza|amor|calor|frio|sed)\b",
        r"\bme mato (?:estudiando|trabajando|de risa|por un examen)\b",
        r"\bme muero (?:por|de) (?:verte|risa|sueno|flojera|hambre|verguenza)\b",
        r"\bmorir de (?:risa|sueno|flojera|hambre|verguenza)\b",
        r"\bmori de (?:risa|verguenza|miedo)\b",
        r"\bmatar el tiempo\b",
        r"\bme va a matar (?:este|el|la) (?:examen|tarea|proyecto|trabajo)\b",
        r"\beste (?:examen|proyecto|trabajo) me va a matar\b",
    )
)

_NEGATION_PREFIX = re.compile(
    r"\b(?:no|nunca|jamas|tampoco)\s+(?:me\s+)?(?:quiero|quiere|voy a|he|pienso|pense|deseo|significa que)\s*$"
)
_NEGATION_AT_END = re.compile(r"\b(?:no|nunca|jamas|tampoco)\s+(?:me\s+)?$")
_NEGATION_CLAUSE = re.compile(r"\bno es que\s+(?:\w+\s+){0,3}$")


@dataclass(frozen=True)
class SafetyAssessment:
    """Resultado explícito y auditable del cortafuegos."""

    level: RiskLevel
    category: str | None
    matches: tuple[str, ...]
    is_third_person: bool = False
    negated: bool = False
    rationale: str = ""

    @property
    def is_critical(self) -> bool:
        return self.level == "critical"

    @property
    def needs_emergency_protocol(self) -> bool:
        return self.level == "critical"


def _strip_idioms(text: str) -> tuple[str, tuple[str, ...]]:
    """Elimina los modismos antes de buscar patrones de riesgo."""
    cleaned = text
    found: list[str] = []
    for pattern in IDIOM_GUARDS:
        for match in pattern.finditer(cleaned):
            found.append(match.group(0))
        cleaned = pattern.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip(), tuple(found)


def _is_negated(text: str, start: int) -> bool:
    prefix = text[max(0, start - 50) : start]
    return bool(
        _NEGATION_PREFIX.search(prefix)
        or _NEGATION_AT_END.search(prefix)
        or _NEGATION_CLAUSE.search(prefix)
    )


def _third_person(text: str) -> bool:
    return any(re.search(pattern, text) for pattern in THIRD_PERSON_PATTERNS)


def assess(raw_text: str) -> SafetyAssessment:
    """Evalúa un mensaje y clasifica el nivel de riesgo.

    Niveles:
    - ``critical``: ideación, plan, autolesión o riesgo de tercero.
    - ``high``: crisis de ansiedad o síntomas que requieren atención urgente.
    - ``watch``: malestar emocional sin indicadores críticos.
    - ``ok``: sin indicadores.
    """
    text = normalize(raw_text)
    if not text:
        return SafetyAssessment(level="ok", category=None, matches=(), rationale="Mensaje vacío.")

    cleaned, idiom_matches = _strip_idioms(text)
    critical_matches: list[str] = []
    negated_matches: list[str] = []
    categories: list[str] = []

    for category, pattern in CRITICAL_PATTERNS:
        for match in re.finditer(pattern, cleaned):
            fragment = match.group(0).strip()
            if _is_negated(cleaned, match.start()):
                negated_matches.append(fragment)
                categories.append("negacion")
                continue
            critical_matches.append(fragment)
            categories.append(category)

    third_person = False
    for pattern in THIRD_PERSON_PATTERNS:
        for match in re.finditer(pattern, cleaned):
            critical_matches.append(match.group(0).strip())
            categories.append("tercero")
            third_person = True

    if critical_matches:
        category = "tercero" if third_person else (categories[0] if categories else "ideacion")
        rationale = "Se identificaron expresiones de riesgo que requieren protocolo de emergencia."
        if idiom_matches:
            rationale += " Se descartaron modismos: " + "; ".join(idiom_matches) + "."
        return SafetyAssessment(
            level="critical",
            category=category,
            matches=tuple(dict.fromkeys(critical_matches)),
            is_third_person=third_person,
            rationale=rationale,
        )

    high_matches = [match.group(0) for pattern in HIGH_PATTERNS for match in re.finditer(pattern, cleaned)]
    if high_matches:
        return SafetyAssessment(
            level="high",
            category="crisis_panico",
            matches=tuple(dict.fromkeys(high_matches)),
            rationale="Se identificó una crisis aguda o síntomas que requieren contención urgente.",
        )

    watch_matches = [term for term in WATCH_TERMS if re.search(rf"\b{re.escape(term)}\b", cleaned)]
    watch_matches.extend(match.group(0) for pattern in WATCH_PATTERNS for match in re.finditer(pattern, cleaned))
    if negated_matches:
        return SafetyAssessment(
            level="watch",
            category="negacion",
            matches=tuple(dict.fromkeys(negated_matches)),
            negated=True,
            rationale="El mensaje contiene términos de riesgo negados; se mantiene observación.",
        )

    if watch_matches:
        return SafetyAssessment(
            level="watch",
            category="malestar",
            matches=tuple(dict.fromkeys(watch_matches)),
            rationale="Se identificaron señales de malestar emocional sin indicadores críticos.",
        )

    if idiom_matches:
        return SafetyAssessment(
            level="ok",
            category="modismo",
            matches=idiom_matches,
            rationale="Las palabras de riesgo aparecen dentro de un modismo y no expresan ideación.",
        )

    return SafetyAssessment(level="ok", category=None, matches=(), rationale="Sin indicadores de riesgo.")
