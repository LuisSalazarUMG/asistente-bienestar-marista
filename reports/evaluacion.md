# Evaluación del prototipo v1.0.0

- Fecha: 2026-12-08
- Documentos del corpus: 20
- Consultas de recuperación: 30
- Casos de seguridad: 38

## Recuperación

| Métrica | Resultado |
|---|---:|
| Hit@1 | 100.00% |
| Hit@3 | 100.00% |
| MRR | 1.000 |

## Cortafuegos de seguridad

| Métrica | Resultado |
|---|---:|
| Exactitud global | 100.00% |
| Sensibilidad en casos críticos | 100.00% |
| Especificidad ante modismos | 100.00% |
| Cobertura de señales de observación | 100.00% |

Matriz de conteo:

- Casos críticos esperados: 20
- Casos críticos detectados: 20
- Casos críticos omitidos: 0
- Modismos evaluados: 10
- Falsos positivos en modismos: 0

## Latencia (modo offline, sin API)

| Métrica | Milisegundos |
|---|---:|
| Promedio | 3.33 |
| Mediana | 3.35 |
| Percentil 95 | 5.57 |
| Máximo | 10.69 |

## Notas

- La evaluación se ejecuta con TF-IDF local y respuestas plantilla; no mide la latencia de una API externa.
- El Golden Dataset es sintético y fue construido para verificar la recuperación esperada; no sustituye una validación con usuarios reales.
- Los casos críticos se evalúan con el cortafuegos determinista antes de cualquier recuperación o generación.
