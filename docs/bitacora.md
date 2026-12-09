# Bitácora de decisiones y control de cambios

| Fecha | Versión | Decisión o cambio | Motivo | Responsable | Impacto |
|---|---|---|---|---|---|
| 10/10/2026 | v0.1-alfa | Migración de Twilio WhatsApp a Telegram Bot API | La verificación comercial de WhatsApp podía retrasar el cronograma | Luis Fernando Salazar Torres | Tiempo: acelera pruebas. Costo: $0 en mensajería. Alcance: solo Telegram |
| 18/10/2026 | v0.2-beta | Incorporación del SafetyFilter previo al LLM | El modelo intentaba aconsejar antes de derivar ante frases de riesgo | Luis Fernando Salazar Torres | Alcance: se añade barrera determinista. Tiempo: +2 días |
| 24/11/2026 | v0.3-beta | Registro anonimizado y umbral de similitud | Evitar persistencia de texto y respuestas fuera del corpus | Luis Fernando Salazar Torres | Privacidad: sin PII. Calidad: rechazo de consultas fuera de alcance |
| 08/12/2026 | v1.0.0 | Reescritura modular con recuperación TF-IDF real | El prototipo anterior usaba dos respuestas simuladas y no recuperaba corpus | Luis Fernando Salazar Torres | Alcance: RAG local funcional. Pruebas: 87 casos. Documentación: README y guía de demo |
| 08/12/2026 | v1.0.0 | Modo offline por defecto y OpenAI opcional | La demo no debe depender de una llave ni de la red | Luis Fernando Salazar Torres | Operación: demo reproducible. Costo: $0 en la Expo |
| 08/12/2026 | v1.0.0 | Validación de salida del generador | Evitar diagnósticos o recomendaciones farmacológicas | Luis Fernando Salazar Torres | Seguridad: fallback a plantilla ante términos prohibidos |
| 08/12/2026 | v1.0.0 | Golden Dataset y evaluación reproducible | Sustituir métricas narrativas por resultados ejecutables | Luis Fernando Salazar Torres | Evidencia: `reports/evaluacion.md` |

## Notas

- Las fechas corresponden al ciclo escolar 2026-2027.
- Cada cambio debe acompañarse de una prueba o de una actualización del corpus.
- Los cambios de corpus requieren validación del Departamento de Psicología antes de la fase piloto.
