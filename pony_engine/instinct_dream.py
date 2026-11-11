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
    Expects a list of {"probability": float, "actual_outcome": 0 | 0.25 | 0.5 | 0.75 | 1}.
    Returns Brier Score, Log-Loss, Brier Skill Score (BSS vs 0.25 climatology),
    Expected Calibration Error (ECE), and empirical hit rate.
    """
    if not predictions:
        return {
            "brier_score": 0.0,
            "log_loss": 0.0,
            "brier_skill_score": 0.0,
            "ece": 0.0,
            "hit_rate": 0.0,
            "n": 0,
        }
    brier_sum = 0.0
    logloss_sum = 0.0
    hits_sum = 0.0
    eps = 1e-6
    bins: List[List[Tuple[float, float]]] = [[], [], []]
    valid_n = 0

    for p in predictions:
        if p.get("actual_outcome") is None:
            continue
        y = float(p["actual_outcome"])
        if str(p.get("settlement_status", "")).upper() == "PUSH":
            continue
        prob = min(1.0 - eps, max(eps, float(p["probability"])))
        brier_sum += (prob - y) ** 2
        logloss_sum += -(y * math.log(prob) + (1.0 - y) * math.log(1.0 - prob))
        hits_sum += y
        valid_n += 1
        b_idx = 0 if prob < 0.65 else (1 if prob < 0.80 else 2)
        bins[b_idx].append((prob, y))

    if valid_n == 0:
        return {
            "brier_score": 0.0,
            "log_loss": 0.0,
            "brier_skill_score": 0.0,
            "ece": 0.0,
            "hit_rate": 0.0,
            "n": 0,
        }

    brier = brier_sum / valid_n
    logloss = logloss_sum / valid_n
    bss = 1.0 - (brier / 0.25)
    ece = sum(
        (len(b) / valid_n) * abs((sum(x[0] for x in b) / len(b)) - (sum(x[1] for x in b) / len(b)))
        for b in bins
        if b
    )
    return {
        "brier_score": round(brier, 5),
        "log_loss": round(logloss, 5),
        "brier_skill_score": round(bss, 5),
        "ece": round(ece, 5),
        "hit_rate": round(hits_sum / valid_n, 4),
        "n": valid_n,
    }


def _auto_settle_from_actual_metrics(
    conn: Any,
    run_id: str,
    actual_metrics: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Auto-resolves frozen SQLite predictions against verified FT_90 actual_metrics when evaluated_outcomes is empty."""
    if not actual_metrics:
        return []
    rows = conn.execute(
        "SELECT selection_key, category_id, line, direction, probability_mass FROM predictions WHERE run_id = ?",
        (run_id,),
    ).fetchall()
    if not rows:
        return []

    dec_row = conn.execute(
        "SELECT selected_ids_json FROM pick_decisions WHERE run_id = ?",
        (run_id,),
    ).fetchone()
    top3_keys: List[str] = json.loads(dec_row["selected_ids_json"]) if dec_row and dec_row["selected_ids_json"] else []

    cat_metric_map = {
        "05": ("goals_total", lambda m: m.get("goals_h", 0) + m.get("goals_a", 0)),
        "07": ("corners_total", lambda m: m.get("corners_h", 0) + m.get("corners_a", 0)),
        "09": ("cards_total", lambda m: m.get("cards_h", 0) + m.get("cards_a", 0)),
        "11": ("shots_h", None),
        "12": ("shots_a", None),
        "13": ("shots_total", lambda m: m.get("shots_h", 0) + m.get("shots_a", 0)),
        "14": ("shots_h", None),
        "15": ("shots_a", None),
        "16": ("shots_total", lambda m: m.get("shots_h", 0) + m.get("shots_a", 0)),
        "18": ("sot_h", None),
        "19": ("sot_a", None),
        "20": ("sot_total", lambda m: m.get("sot_h", 0) + m.get("sot_a", 0)),
        "21": ("sot_h", None),
        "22": ("sot_a", None),
        "23": ("sot_total", lambda m: m.get("sot_h", 0) + m.get("sot_a", 0)),
        "26": ("fouls_total", lambda m: m.get("fouls_h", 0) + m.get("fouls_a", 0)),
        "27": ("fouls_h", None),
        "28": ("fouls_a", None),
        "38": ("passes_h", None),
        "39": ("passes_a", None),
        "40": ("passes_total", lambda m: m.get("passes_h", 0) + m.get("passes_a", 0)),
    }

    settled: List[Dict[str, Any]] = []
    # Prioritize Top 3 if present, otherwise settle all evaluable predictions
    target_rows = [r for r in rows if r["selection_key"] in top3_keys] or list(rows)
    for r in target_rows:
        skey = r["selection_key"]
        cat_id = str(r["category_id"]).zfill(2)
        line = r["line"]
        direction = str(r["direction"] or "").lower()
        prob = float(r["probability_mass"])
        rank = (top3_keys.index(skey) + 1) if skey in top3_keys else None

        stat_val = None
        if skey in actual_metrics:
            stat_val = actual_metrics[skey]
        elif cat_id in cat_metric_map:
            m_key, fn = cat_metric_map[cat_id]
            if m_key in actual_metrics:
                stat_val = actual_metrics[m_key]
            elif fn is not None and ("goals_h" in actual_metrics or m_key.split("_")[0] + "_h" in actual_metrics):
                stat_val = fn(actual_metrics)

        if stat_val is None or line is None:
            continue
        sv = float(stat_val)
        lv = float(line)
        if abs(sv - lv) < 1e-9:
            continue
        outcome = 1.0 if ((direction == "over" and sv > lv) or (direction == "under" and sv < lv)) else 0.0
        settled.append(
            {
                "selection_key": skey,
                "category_id": cat_id,
                "pick_rank": rank,
                "probability": prob,
                "actual_outcome": outcome,
            }
        )
    return settled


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
    1. Scores frozen predictions against verified actuals (Brier, Log-loss, BSS, ECE).
    2. Reinforces or decays existing Instincts via inverse-count Bayesian updates based on empirical outcomes.
    3. Adds new validated lessons and prunes any instinct with confidence < 0.35.
    """
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with db._connect() as conn:
        outcomes_to_score = list(evaluated_outcomes) if evaluated_outcomes else _auto_settle_from_actual_metrics(conn, run_id, actual_metrics)
        scores = compute_brier_and_logloss(outcomes_to_score)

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
                json.dumps(outcomes_to_score, ensure_ascii=False),
            ),
        )

        # Empirical Bayesian reinforcement / decay of active instincts based on out-of-sample Brier calibration
        if scores["n"] > 0:
            brier_val = scores["brier_score"]
            empirical_drift = 0.015 if brier_val <= 0.18 else (-0.025 if brier_val >= 0.28 else 0.0)
            if abs(empirical_drift) > 1e-6:
                active_rows = conn.execute(
                    "SELECT pattern_key, confidence, evidence_count FROM instincts WHERE active = 1"
                ).fetchall()
                lesson_keys = {l.get("pattern_key") for l in new_lessons}
                for a_row in active_rows:
                    pkey = a_row["pattern_key"]
                    if pkey in lesson_keys:
                        continue
                    ev_cnt = max(1, int(a_row["evidence_count"]))
                    damped_step = empirical_drift / math.sqrt(ev_cnt + 1.0)
                    upd_conf = min(0.99, max(0.05, float(a_row["confidence"]) + damped_step))
                    conn.execute(
                        "UPDATE instincts SET confidence = ?, updated_at_utc = ? WHERE pattern_key = ?",
                        (round(upd_conf, 4), now_utc, pkey),
                    )

        # Update or insert learned instincts with Bayesian evidence-count damping
        for lesson in new_lessons:
            pkey = lesson["pattern_key"]
            rule = lesson["rule_text"]
            delta = float(lesson.get("confidence_delta", 0.05))
            existing = conn.execute(
                "SELECT confidence, evidence_count FROM instincts WHERE pattern_key = ?",
                (pkey,),
            ).fetchone()
            if existing:
                old_ev = max(1, int(existing["evidence_count"]))
                damped_delta = delta / math.sqrt(max(1.0, old_ev / 4.0))
                new_conf = min(0.99, max(0.05, float(existing["confidence"]) + damped_delta))
                new_ev = old_ev + 1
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
        "evaluated_outcomes": outcomes_to_score,
        "pruned_instincts": pruned,
        "active_instincts_count": len(db.get_active_instincts()),
    }
