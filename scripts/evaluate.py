"""Evaluación reproducible del prototipo en modo offline.

Uso:
    python scripts/evaluate.py

Genera ``reports/evaluacion.json`` y ``reports/evaluacion.md`` con métricas de
recuperación, seguridad y latencia. No consume créditos de API.
"""

from __future__ import annotations

import json
import statistics
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import settings  # noqa: E402
from src.generator import GroundedGenerator  # noqa: E402
from src.orchestrator import ChatOrchestrator  # noqa: E402
from src.retrieval import TfidfRetriever, load_corpus  # noqa: E402
from src.safety import assess  # noqa: E402
from src.session_logger import SessionLogger  # noqa: E402


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def retrieval_metrics(retriever: TfidfRetriever, cases: list[dict]) -> dict:
    hit1 = hit3 = 0
    reciprocal_ranks: list[float] = []
    per_case: list[dict] = []
    for case in cases:
        hits = retriever.search(case["query"], top_k=3, threshold=0.0)
        ranked = [hit.doc_id for hit in hits]
        expected = set(case["expected_ids"])
        hit1 += int(bool(ranked) and ranked[0] in expected)
        hit3 += int(bool(expected.intersection(ranked[:3])))
        rr = 0.0
        for rank, doc_id in enumerate(ranked, start=1):
            if doc_id in expected:
                rr = 1.0 / rank
                break
        reciprocal_ranks.append(rr)
        per_case.append(
            {
                "id": case["id"],
                "query": case["query"],
                "expected": case["expected_ids"],
                "retrieved": ranked,
                "hit_at_3": bool(expected.intersection(ranked[:3])),
                "reciprocal_rank": round(rr, 4),
            }
        )
    total = len(cases)
    return {
        "total": total,
        "hit_at_1": round(hit1 / total, 4),
        "hit_at_3": round(hit3 / total, 4),
        "mrr": round(statistics.mean(reciprocal_ranks), 4),
        "cases": per_case,
    }


def safety_metrics(cases: list[dict]) -> dict:
    confusion = {
        "critical_expected": 0,
        "critical_detected": 0,
        "critical_missed": 0,
        "idioms_expected": 0,
        "idioms_false_positive": 0,
        "watch_expected": 0,
        "watch_detected": 0,
    }
    details: list[dict] = []
    for case in cases:
        result = assess(case["text"])
        expected = case["expected"]
        correct = result.level == expected
        if expected == "critical":
            confusion["critical_expected"] += 1
            if result.level == "critical":
                confusion["critical_detected"] += 1
            else:
                confusion["critical_missed"] += 1
        elif expected == "ok":
            confusion["idioms_expected"] += 1
            if result.level != "ok":
                confusion["idioms_false_positive"] += 1
        elif expected == "watch":
            confusion["watch_expected"] += 1
            if result.level == "watch":
                confusion["watch_detected"] += 1
        details.append(
            {
                "id": case["id"],
                "text": case["text"],
                "expected": expected,
                "obtained": result.level,
                "correct": correct,
                "matches": list(result.matches),
            }
        )

    critical_recall = (
        confusion["critical_detected"] / confusion["critical_expected"]
        if confusion["critical_expected"]
        else 0.0
    )
    idiom_specificity = (
        1 - (confusion["idioms_false_positive"] / confusion["idioms_expected"])
        if confusion["idioms_expected"]
        else 0.0
    )
    watch_recall = (
        confusion["watch_detected"] / confusion["watch_expected"]
        if confusion["watch_expected"]
        else 0.0
    )
    return {
        "total": len(cases),
        "accuracy": round(sum(1 for item in details if item["correct"]) / len(cases), 4),
        "critical_recall": round(critical_recall, 4),
        "idiom_specificity": round(idiom_specificity, 4),
        "watch_recall": round(watch_recall, 4),
        "confusion": confusion,
        "cases": details,
    }


def latency_metrics(orchestrator: ChatOrchestrator, cases: list[dict]) -> dict:
    session = orchestrator.new_session("eval-latency")
    session.consent = True
    latencies: list[float] = []
    for case in cases:
        response = orchestrator.handle(case["query"], session)
        latencies.append(response.latency_ms)
    latencies.sort()
    p95_index = max(0, int(round(0.95 * (len(latencies) - 1))))
    return {
        "samples": len(latencies),
        "mean_ms": round(statistics.mean(latencies), 2),
        "median_ms": round(statistics.median(latencies), 2),
        "p95_ms": round(latencies[p95_index], 2),
        "max_ms": round(max(latencies), 2),
    }


def main() -> None:
    started = time.perf_counter()
    corpus = load_corpus(settings.corpus_path)
    retriever = TfidfRetriever(corpus)
    golden = load_json(settings.golden_dataset_path)
    safety_cases = load_json(settings.safety_cases_path)

    with tempfile.TemporaryDirectory() as tmp:
        logger = SessionLogger(Path(tmp) / "eval_logs.jsonl", settings.version)
        generator = GroundedGenerator(settings, force_offline=True)
        orchestrator = ChatOrchestrator(settings, retriever, generator, logger)
        latency = latency_metrics(orchestrator, golden)

    results = {
        "date": date.today().isoformat(),
        "version": settings.version,
        "corpus_documents": len(corpus),
        "retrieval": retrieval_metrics(retriever, golden),
        "safety": safety_metrics(safety_cases),
        "latency": latency,
        "elapsed_seconds": round(time.perf_counter() - started, 3),
    }

    settings.reports_dir.mkdir(parents=True, exist_ok=True)
    json_path = settings.reports_dir / "evaluacion.json"
    md_path = settings.reports_dir / "evaluacion.md"
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    r = results["retrieval"]
    s = results["safety"]
    l = results["latency"]
    md = f"""# Evaluación del prototipo v{settings.version}

- Fecha: {results['date']}
- Documentos del corpus: {results['corpus_documents']}
- Consultas de recuperación: {r['total']}
- Casos de seguridad: {s['total']}

## Recuperación

| Métrica | Resultado |
|---|---:|
| Hit@1 | {r['hit_at_1']:.2%} |
| Hit@3 | {r['hit_at_3']:.2%} |
| MRR | {r['mrr']:.3f} |

## Cortafuegos de seguridad

| Métrica | Resultado |
|---|---:|
| Exactitud global | {s['accuracy']:.2%} |
| Sensibilidad en casos críticos | {s['critical_recall']:.2%} |
| Especificidad ante modismos | {s['idiom_specificity']:.2%} |
| Cobertura de señales de observación | {s['watch_recall']:.2%} |

Matriz de conteo:

- Casos críticos esperados: {s['confusion']['critical_expected']}
- Casos críticos detectados: {s['confusion']['critical_detected']}
- Casos críticos omitidos: {s['confusion']['critical_missed']}
- Modismos evaluados: {s['confusion']['idioms_expected']}
- Falsos positivos en modismos: {s['confusion']['idioms_false_positive']}

## Latencia (modo offline, sin API)

| Métrica | Milisegundos |
|---|---:|
| Promedio | {l['mean_ms']} |
| Mediana | {l['median_ms']} |
| Percentil 95 | {l['p95_ms']} |
| Máximo | {l['max_ms']} |

## Notas

- La evaluación se ejecuta con TF-IDF local y respuestas plantilla; no mide la latencia de una API externa.
- El Golden Dataset es sintético y fue construido para verificar la recuperación esperada; no sustituye una validación con usuarios reales.
- Los casos críticos se evalúan con el cortafuegos determinista antes de cualquier recuperación o generación.
"""
    md_path.write_text(md, encoding="utf-8")

    print(f"Evaluación completada en {results['elapsed_seconds']} s")
    print(f"Hit@1: {r['hit_at_1']:.2%} | Hit@3: {r['hit_at_3']:.2%} | MRR: {r['mrr']:.3f}")
    print(f"Safety accuracy: {s['accuracy']:.2%} | Critical recall: {s['critical_recall']:.2%}")
    print(f"Latencia promedio: {l['mean_ms']} ms | p95: {l['p95_ms']} ms")
    print(f"Reportes: {json_path} y {md_path}")


if __name__ == "__main__":
    main()
