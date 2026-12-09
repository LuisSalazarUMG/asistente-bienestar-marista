# Arquitectura del prototipo v1.0.0

## Vista general

```mermaid
flowchart TD
    A[Estudiante] -->|Mensaje de texto| B[Gateway]
    B --> C{Consentimiento}
    C -->|Pendiente| D[Aviso de privacidad]
    C -->|Otorgado| E[SafetyFilter]
    E -->|Crítico| F[Protocolo de emergencia]
    E -->|Alto| G[Contención urgente]
    E -->|Sin riesgo| H[Retriever TF-IDF]
    H -->|Top-k con umbral| I[Generator]
    I --> J[Respuesta]
    F --> J
    G --> J
    J --> K[SessionLogger]
    K --> L[(JSONL de metadatos)]
```

## Contratos de los módulos

| Módulo | Entrada | Salida | Responsabilidad |
|---|---|---|---|
| `gateway` (app.py / bot_webhook.py) | Texto del usuario | Texto de respuesta | Adaptar Streamlit o Telegram al orquestador |
| `SafetyFilter` | Texto normalizado | `SafetyAssessment` | Interrumpir el flujo ante riesgo |
| `ContextRetriever` | Consulta | Lista de `RetrievalHit` | Recuperar fragmentos del corpus |
| `LLMClient` / generador | Consulta + fragmentos | `GenerationResult` | Redactar respuesta anclada |
| `SessionLogger` | Metadatos | Línea JSONL | Auditar sin persistir texto |

## Decisiones de diseño

1. **Cortafuegos antes del modelo.** El filtro determinista se ejecuta primero para evitar que una frase de riesgo llegue al generador. Es una decisión de seguridad, no de calidad conversacional.
2. **Modo offline por defecto.** La demostración no depende de una API externa ni de una llave. Esto reduce riesgos de expiración de credenciales durante la Expo y facilita la reproducibilidad.
3. **TF-IDF en lugar de embeddings comerciales.** Para el tamaño del corpus (20 documentos) y el objetivo de un prototipo académico, TF-IDF con uniones de palabra y carácter ofrece resultados verificables sin costo recurrente. La interfaz `TfidfRetriever` permite sustituir el índice por embeddings en una versión posterior.
4. **Sin memoria entre sesiones.** Cada conversación inicia sin historial persistente. Es una medida de minimización de datos y evita construir un vínculo afectivo prolongado con el sistema.
5. **Registro por lista blanca.** `SessionLogger` solo escribe campos permitidos; no acepta texto libre. Esto reduce el riesgo de filtraciones accidentales.
6. **Generación opcional con validación.** Si se activa OpenAI, la salida se revisa contra términos clínicos prohibidos y se reemplaza por la plantilla si no cumple.

## Flujo de datos

1. El usuario acepta el aviso de privacidad.
2. El mensaje se normaliza (minúsculas, sin acentos, sin puntuación).
3. El cortafuegos busca patrones críticos, de terceros y de crisis aguda.
4. Si no hay riesgo, el recuperador calcula la similitud coseno y devuelve hasta tres fragmentos por encima del umbral.
5. El generador usa la respuesta del fragmento principal o, si está habilitado, un prompt restrictivo con OpenAI.
6. El registrador guarda `session_id`, marca temporal, nivel de riesgo, categoría, intención, latencia, número de fragmentos y puntuación superior.
7. La interfaz muestra la respuesta y, en el panel técnico, la trazabilidad.

## Dependencias externas

| Dependencia | Uso | Licencia |
|---|---|---|
| Streamlit | Interfaz de demostración | Apache 2.0 |
| scikit-learn | TF-IDF y similitud coseno | BSD-3-Clause |
| FastAPI / Uvicorn | Webhook opcional | MIT |
| httpx | Cliente de Telegram | BSD-3-Clause |
| OpenAI SDK | Generación opcional | Apache 2.0 |
| pytest | Pruebas | MIT |
| python-dotenv | Variables de entorno | BSD-3-Clause |

## Riesgos técnicos

- **Falsos positivos del cortafuegos:** se prioriza la sensibilidad; el lenguaje juvenil metafórico puede activar el protocolo.
- **Deriva del corpus:** si el Departamento de Psicología actualiza la guía, hay que reindexar y volver a ejecutar la evaluación.
- **Dependencia de OpenAI:** solo aplica al modo opcional; el modo offline no consume la API.
- **Webhook de Telegram:** requiere URL pública, token y secreto; no se incluye un mecanismo de alertas institucionales.
