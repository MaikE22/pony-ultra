"""
Etapa 9 & Auto-Mejora Continua (Instincts v2 + Knowledge-Dream Consolidation).
Calcula Brier Score y Log-Loss estrictamente fuera de muestra (out-of-sample),
actualiza la confianza de los Instincts en SQLite y poda patrones degradados.
"""
import json
import math
from datetime import datetime, timezone
from typing import Any, Dict, List

from .hypergraph_db import PonyHypergraphDB


def compute_brier_and_logloss(predictions: List[Dict[str, Any]]) -> Dict[str, float]:
    """
    Expects a list of {"probability": float, "actual_outcome": 0 | 1}.
    Returns Brier Score and Log-Loss.
    """
    if not predictions:
        return {"brier_score": 0.0, "log_loss": 0.0, "n": 0}
    brier_sum = 0.0
    logloss_sum = 0.0
    eps = 1e-6
    for p in predictions:
        prob = min(1.0 - eps, max(eps, float(p["probability"])))
        y = float(p["actual_outcome"])
        brier_sum += (prob - y) ** 2
        logloss_sum += -(y * math.log(prob) + (1.0 - y) * math.log(1.0 - prob))
    n = len(predictions)
    return {
        "brier_score": round(brier_sum / n, 5),
        "log_loss": round(logloss_sum / n, 5),
        "n": n,
    }


def record_post_mortem_and_dream(
    db: PonyHypergraphDB,
    fixture_id: str,
    run_id: str,
    actual_metrics: Dict[str, Any],
    evaluated_outcomes: List[Dict[str, Any]],
    new_lessons: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    4-Phase Knowledge-Dream loop (Orient -> Gather -> Consolidate -> Prune):
    1. Scores frozen predictions against verified actuals (Brier & Log-loss).
    2. Reinforces or decays existing Instincts based on empirical outcomes.
    3. Adds new validated lessons and prunes any instinct with confidence < 0.35.
    """
    scores = compute_brier_and_logloss(evaluated_outcomes)
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with db._connect() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO actuals_evaluations
            (fixture_id, run_id, verified_at_utc, actual_metrics_json, brier_score, log_loss, settlement_audit_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fixture_id,
                run_id,
                now_utc,
                json.dumps(actual_metrics, ensure_ascii=False),
                scores["brier_score"],
                scores["log_loss"],
                json.dumps(evaluated_outcomes, ensure_ascii=False),
            ),
        )

        # Update or insert learned instincts
        for lesson in new_lessons:
            pkey = lesson["pattern_key"]
            rule = lesson["rule_text"]
            delta = float(lesson.get("confidence_delta", 0.05))
            existing = conn.execute(
                "SELECT confidence, evidence_count FROM instincts WHERE pattern_key = ?",
                (pkey,),
            ).fetchone()
            if existing:
                new_conf = min(0.99, max(0.05, float(existing["confidence"]) + delta))
                new_ev = int(existing["evidence_count"]) + 1
                active = 1 if new_conf >= 0.35 else 0
                conn.execute(
                    """
                    UPDATE instincts
                    SET confidence = ?, evidence_count = ?, rule_text = ?, active = ?, updated_at_utc = ?
                    WHERE pattern_key = ?
                    """,
                    (round(new_conf, 4), new_ev, rule, active, now_utc, pkey),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO instincts (instinct_id, pattern_key, rule_text, confidence, evidence_count, active, updated_at_utc)
                    VALUES (?, ?, ?, ?, 1, 1, ?)
                    """,
                    (f"inst_{pkey[:24]}", pkey, rule, round(max(0.50, 0.65 + delta), 4), now_utc),
                )

        # Prune degraded instincts
        pruned = conn.execute("UPDATE instincts SET active = 0 WHERE confidence < 0.35").rowcount

    return {
        "fixture_id": fixture_id,
        "run_id": run_id,
        "calibration": scores,
        "pruned_instincts": pruned,
        "active_instincts_count": len(db.get_active_instincts()),
    }
