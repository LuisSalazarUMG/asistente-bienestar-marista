# Lista de revisión técnica y ética

| Dimensión | Criterio | Hallazgo en v1.0.0 | Riesgo | Mitigación |
|---|---|---|---|---|
| Seguridad | El sistema evita diagnósticos y prescripciones | El generador offline usa respuestas plantilla; el modo OpenAI valida términos prohibidos | Una respuesta del modelo podría sugerir medicación | Lista de términos prohibidos, prompt restrictivo y fallback |
| Seguridad | El riesgo se detecta antes del modelo | El cortafuegos se ejecuta antes de la recuperación | Un patrón no previsto podría pasar | 38 casos de prueba y revisión periódica del catálogo |
| Privacidad | No se persiste texto ni PII | El logger solo escribe campos permitidos | Fuga por un campo nuevo no revisado | Lista blanca y pruebas de privacidad |
| Consentimiento | El usuario conoce el alcance | Aviso y casilla de aceptación | Uso sin comprensión del alcance | Texto breve, opción de cierre y recordatorio de emergencias |
| Autonomía | El sistema no fomenta dependencia | Sesiones sin memoria persistente | Vínculo afectivo con el chatbot | Mensajes de alcance y derivación a humanos |
| Equidad | El lenguaje es inclusivo y no patologiza | Respuestas neutras; corpus en español mexicano | Sesgo lingüístico o cultural | Revisión por psicólogos y prueba con usuarios |
| Transparencia | El usuario sabe que habla con una IA | El aviso lo declara desde el inicio | Confusión con un terapeuta | Identificación explícita y límites |
| Licencias | Las dependencias son compatibles | Python, Streamlit, scikit-learn, FastAPI, OpenAI SDK | Cambios de términos o precios | Revisión mensual y diseño modular |
| Datos | El corpus tiene procedencia | Borrador institucional y fuentes citadas | Uso de material no autorizado | Firma de validación antes del piloto |
| Uso responsable | No se prometen resultados clínicos | La documentación distingue validación técnica de impacto social | Sobrevender el prototipo | Lenguaje cautious y reporte de limitaciones |

## Principios de referencia

- LFPDPPP (2025): consentimiento, finalidad, minimización y seguridad.
- UNESCO (2021): supervisión humana, proporcionalidad, transparencia y privacidad por diseño.
- NIST AI RMF (2023): gobernanza, medición, gestión y monitoreo de riesgos.
- OWASP Top 10 for LLM Applications (2025): inyección de prompts, fuga de información y manejo inseguro de salidas.

## Pendientes antes del piloto

1. Aprobar el aviso de privacidad con la institución.
2. Validar el corpus y los protocolos de derivación con Psicología.
3. Definir un canal institucional para alertas (el prototipo no lo hace).
4. Capacitar al personal que recibirá las derivaciones.
5. Establecer un comité o responsable de revisión de incidentes.
