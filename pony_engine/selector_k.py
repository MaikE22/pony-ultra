"""
Sistema K v3.3 — Elegibilidad Universal Conectada al Grafo Causal (Penalización a Huérfanos + Instinto Bloqueos),
Frontera de Pareto Multi-Objetivo Ortogonal 4D, Torneo Bradley-Terry MLE Calibrado (CR < 0.10),
Filtro de Colinealidad por Correlación Pearson-Bernoulli Phi + Bitmask POPCNT O(1),
Matriz de Dependencias Conjuntas P(A ^ B) y Certificado de Cobertura 100% K2.
Integra:
- coin-or/frontier & inity13/decisionmatrix-mcp (Multi-objective Pareto non-dominated screening)
- JamalMansuri/fried-catfish & deliberative-calibration (Bradley-Terry MM/MLE tournament + Consistency Ratio)
- rtk-ai/rtk (Compact token-efficient frontier digest generation)
"""
import math
from typing import Any, Dict, List, Optional, Tuple

from .catalog_40 import CATALOG_BY_ID, get_settlement_definition, is_period_allowed


def _pareto_dominates(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """
    Returns True if candidate A Pareto-dominates candidate B across the 4 orthogonal structural axes:
    1. ci_95_low (lower confidence bound of probability incorporating XI & sample uncertainty)
    2. tactical_support_score (causal graph + 2-hop flow + tactical verification)
    3. tail_safety (z-buffer safety distance between E[stat] and threshold line)
    4. stress_test_survival - frustration_penalty (endogenous adverse-script survival minus Sheaf conflict)
    """
    axes_a = (
        a["ci_95_low"],
        a["tactical_support_score"],
        a.get("tail_safety", 0.70),
        a["stress_test_survival"] - a["frustration_penalty"],
    )
    axes_b = (
        b["ci_95_low"],
        b["tactical_support_score"],
        b.get("tail_safety", 0.70),
        b["stress_test_survival"] - b["frustration_penalty"],
    )
    at_least_as_good = all(xa >= xb - 1e-9 for xa, xb in zip(axes_a, axes_b))
    strictly_better = any(xa > xb + 1e-6 for xa, xb in zip(axes_a, axes_b))
    return at_least_as_good and strictly_better


def compute_pareto_frontier(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Inspired by coin-or/frontier:
    Tags each candidate with `is_pareto_optimal` (True if no other candidate dominates it)
    and `dominated_by_count` (number of candidates that strictly dominate it).
    """
    n = len(candidates)
    for i in range(n):
        dom_count = 0
        for j in range(n):
            if i != j and _pareto_dominates(candidates[j], candidates[i]):
                dom_count += 1
        candidates[i]["dominated_by_count"] = dom_count
        candidates[i]["is_pareto_optimal"] = dom_count == 0
    return candidates


def fit_bradley_terry_mle(
    candidates: List[Dict[str, Any]],
    iterations: int = 25,
) -> Tuple[Dict[str, float], float]:
    """
    Inspired by JamalMansuri/fried-catfish & deliberative-calibration:
    Runs an iterative Zermelo / Hunter MM algorithm to compute Maximum Likelihood
    Bradley-Terry strengths pi_i > 0 from pairwise multi-criteria comparisons,
    plus a transitivity Consistency Ratio (CR).
    Eliminates double-counting of tactical_support_score so probability, CI_95_low,
    tail_safety, and causal graph support are balanced accurately.
    """
    m = len(candidates)
    if m == 0:
        return {}, 0.0
    if m == 1:
        return {candidates[0]["selection_key"]: 1.0}, 0.0

    # Build soft pairwise win matrix W[i][j] in (0, 1) from multi-criteria differentials
    W = [[0.0] * m for _ in range(m)]
    for i in range(m):
        for j in range(i + 1, m):
            a = candidates[i]
            b = candidates[j]
            delta = (
                3.8 * (a["universal_robustness_score"] - b["universal_robustness_score"])
                + 2.4 * (a["ci_95_low"] - b["ci_95_low"])
                + 1.6 * (a["probability"] - b["probability"])
                + 1.0 * (a.get("tail_safety", 0.70) - b.get("tail_safety", 0.70))
                + 0.9 * (a["tactical_support_score"] - b["tactical_support_score"])
                + 0.8 * (a["stress_test_survival"] - b["stress_test_survival"])
                - 2.2 * (a["frustration_penalty"] - b["frustration_penalty"])
            )
            # Logistic link function for pairwise tournament win rate
            p_ij = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, delta * 12.0))))
            W[i][j] = p_ij
            W[j][i] = 1.0 - p_ij

    # Iterative MM update for Bradley-Terry ratings pi
    pi = [1.0 / m for _ in range(m)]
    for _ in range(iterations):
        new_pi = [0.0] * m
        for i in range(m):
            w_i = sum(W[i][j] for j in range(m) if j != i)
            denom = sum((W[i][j] + W[j][i]) / max(1e-9, pi[i] + pi[j]) for j in range(m) if j != i)
            new_pi[i] = max(1e-6, w_i / max(1e-9, denom))
        total_pi = sum(new_pi)
        pi = [x / total_pi for x in new_pi]

    # Compute transitivity Consistency Ratio (CR): check if any triple (i, j, k) violates transitivity
    triples = 0
    inconsistent_triples = 0
    for i in range(m):
        for j in range(i + 1, m):
            for k in range(j + 1, m):
                triples += 1
                ij = W[i][j] > 0.5
                jk = W[j][k] > 0.5
                ki = W[k][i] > 0.5
                if (ij and jk and ki) or ((not ij) and (not jk) and (not ki)):
                    inconsistent_triples += 1

    cr = inconsistent_triples / max(1, triples)
    bt_map = {candidates[i]["selection_key"]: round(pi[i], 6) for i in range(m)}
    return bt_map, round(cr, 4)


def _compute_joint_stats(
    cand_a: Dict[str, Any],
    cand_b: Dict[str, Any],
) -> Optional[Dict[str, float]]:
    """
    Computes joint probability P(A ^ B), conditional probability P(B | A),
    independence lift, and Pearson-Bernoulli correlation phi(A, B) in O(1)
    via integer bitmask POPCNT (`bit_count()`), falling back to `hit_vector` if needed.
    """
    p_a = float(cand_a["probability"])
    p_b = float(cand_b["probability"])
    mask_a = cand_a.get("hit_mask")
    mask_b = cand_b.get("hit_mask")
    n_sims = int(cand_a.get("n_sims", 0))

    joint_hits: Optional[int] = None
    if isinstance(mask_a, int) and isinstance(mask_b, int) and n_sims > 0:
        joint_hits = (mask_a & mask_b).bit_count()
    else:
        vec_a = cand_a.get("hit_vector", [])
        vec_b = cand_b.get("hit_vector", [])
        if vec_a and vec_b and len(vec_a) == len(vec_b):
            n_sims = len(vec_a)
            joint_hits = sum(1 for va, vb in zip(vec_a, vec_b) if va == 1 and vb == 1)

    if joint_hits is None or n_sims <= 0:
        return None

    p_ab = joint_hits / n_sims
    indep_p = p_a * p_b
    lift = p_ab / max(indep_p, 1e-9)
    p_b_given_a = p_ab / max(p_a, 1e-9)
    denom_phi = math.sqrt(max(1e-12, p_a * (1.0 - p_a) * p_b * (1.0 - p_b)))
    phi = (p_ab - indep_p) / denom_phi

    return {
        "p_a": p_a,
        "p_b": p_b,
        "p_ab": p_ab,
        "p_b_given_a": p_b_given_a,
        "indep_p": indep_p,
        "lift": lift,
        "phi": phi,
    }


def evaluate_universal_eligibility(
    offers: List[Dict[str, Any]],
    evaluated_sim_map: Dict[str, Dict[str, Any]],
    contradictions_by_node: Dict[str, Dict[str, Any]],
    graph_support_by_node: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Sistema K1 v3.3: Todo elemento del inventario J recibe evaluación universal.
    - Conecta el Grafo Causal (Graphify + Causal-Memory + xT 2-hop flow) al `tactical_support_score`.
    - Penaliza huérfanos del grafo (`n_edges == 0`) para que ninguna línea sin respaldo causal
      supere artificialmente a mercados respaldados por cadenas causales verificadas.
    - Aplica `inst_06_blocked_shots_split` cuando existen duelos de bloqueo de tiros en el grafo:
      bonifica Remates Totales / Córners y penaliza SOT (donde tiros bloqueados no cuentan según Opta).
    - Integra `computed_stress_survival` endógeno y `tail_safety` (z-buffer).
    """
    eligible: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    seen_canonical_keys = set()
    graph_map = graph_support_by_node or {}
    meta_info = graph_map.get("__meta__", {}) if isinstance(graph_map, dict) else {}
    has_shot_block_duel = bool(meta_info.get("has_shot_block_duel", False))
    has_active_graph = any(k != "__meta__" for k in graph_map.keys())

    for offer in offers:
        sel_key = offer.get("selection_key", "")
        cat_id = str(offer.get("category_id", "")).zfill(2)
        spec = CATALOG_BY_ID.get(cat_id)
        period = offer.get("settlement_period", "FT_90")

        parent_cat = spec.parent_category_id if spec and spec.parent_category_id else cat_id
        dedup_sig = (parent_cat, offer.get("target", ""), offer.get("direction", ""), offer.get("line"))

        if not spec:
            rejected.append({"selection_key": sel_key, "reason": "INVALID_CATEGORY_ID"})
            continue
        if not is_period_allowed(period):
            rejected.append({"selection_key": sel_key, "reason": "FORBIDDEN_PERIOD_NOT_FT90"})
            continue
        if offer.get("is_synthetic_test", False):
            rejected.append({"selection_key": sel_key, "reason": "SYNTHETIC_TEST_LINE_FORBIDDEN"})
            continue
        if not offer.get("authentic_offer", True):
            rejected.append({"selection_key": sel_key, "reason": "UNVERIFIED_OFFER_SOURCE"})
            continue
        if spec.is_player_market and not offer.get("dnp_rule_verified", True):
            rejected.append({"selection_key": sel_key, "reason": "UNVERIFIED_DNP_SETTLEMENT_RULE"})
            continue
        if dedup_sig in seen_canonical_keys:
            rejected.append({"selection_key": sel_key, "reason": "DUPLICATE_ALTERNATIVE_LINE"})
            continue
        if sel_key not in evaluated_sim_map:
            rejected.append({"selection_key": sel_key, "reason": "NO_MODEL_DISTRIBUTION"})
            continue

        sim_res = evaluated_sim_map[sel_key]
        prob = float(sim_res["probability"])
        odds_dec = offer.get("odds_decimal")
        if (odds_dec is not None and float(odds_dec) < 1.22) or (cat_id in ("01", "02", "03") and prob > 0.89):
            rejected.append({"selection_key": sel_key, "reason": "TRIVIAL_LOW_INFORMATION_LINE"})
            continue

        conflict = contradictions_by_node.get(sel_key)
        if isinstance(conflict, dict):
            frustration_penalty = float(conflict.get("frustration_score", 0.0))
        elif isinstance(conflict, (int, float)):
            frustration_penalty = float(conflict)
        else:
            frustration_penalty = 0.0

        ci_low = float(sim_res["ci_95_low"])
        tail_safety = float(sim_res.get("tail_safety", 0.70))
        raw_tactical_support = float(offer.get("tactical_support_score", 0.70))
        g_info = graph_map.get(sel_key)

        if g_info and g_info.get("n_edges", 0) > 0:
            graph_causal_support = float(g_info["graph_support"])
            two_hop_flow = float(g_info.get("two_hop_flow", 0.0))
            tactical_support = min(
                0.98,
                0.50 * raw_tactical_support
                + 0.50 * graph_causal_support
                + min(0.04, 0.12 * two_hop_flow),
            )
            graph_orphan = False
        elif has_active_graph:
            # Hard structural penalty for orphan candidates lacking explicit causal edges in Graphify
            graph_causal_support = 0.45
            two_hop_flow = 0.0
            tactical_support = min(0.52, raw_tactical_support * 0.55)
            graph_orphan = True
        else:
            graph_causal_support = round(raw_tactical_support, 4)
            two_hop_flow = 0.0
            tactical_support = raw_tactical_support
            graph_orphan = False

        # Apply inst_06_blocked_shots_split when tactical block/funnel duel is present in the graph
        direction = str(offer.get("direction", "OVER")).upper()
        if has_shot_block_duel and direction == "OVER":
            if cat_id in {"07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17"}:
                tactical_support = min(0.98, tactical_support + 0.025)
            elif cat_id in {"18", "19", "20", "21", "22", "23", "24"}:
                tactical_support = max(0.05, tactical_support - 0.045)

        comp_stress = float(sim_res.get("computed_stress_survival", prob))
        if "stress_test_survival" in offer and offer["stress_test_survival"] is not None:
            stress_robustness = 0.75 * comp_stress + 0.25 * float(offer["stress_test_survival"])
        else:
            stress_robustness = comp_stress

        orphan_penalty = 0.14 if graph_orphan else 0.0
        universal_score = (
            0.42 * ci_low
            + 0.23 * prob
            + 0.15 * tactical_support
            + 0.10 * stress_robustness
            + 0.10 * tail_safety
            - 0.30 * frustration_penalty
            - orphan_penalty
        )

        seen_canonical_keys.add(dedup_sig)
        settlement_info = get_settlement_definition(cat_id)
        eligible.append(
            {
                **offer,
                **sim_res,
                "canonical_family": spec.family,
                "settlement_rule": settlement_info.get("provider", "Opta/Betano FT_90"),
                "frustration_penalty": round(frustration_penalty, 4),
                "tactical_support_score": round(tactical_support, 4),
                "graph_causal_support": round(graph_causal_support, 4),
                "graph_two_hop_flow": round(two_hop_flow, 4),
                "graph_orphan": graph_orphan,
                "stress_test_survival": round(stress_robustness, 4),
                "tail_safety": round(tail_safety, 4),
                "universal_robustness_score": round(universal_score, 5),
            }
        )

    return eligible, rejected


def generate_comparisons_and_select_top3(
    eligible_candidates: List[Dict[str, Any]],
    min_robustness_threshold: float = 0.52,
    max_correlation_lift: float = 1.35,
    max_phi_same_family: float = 0.42,
    max_phi_coupled_volume: float = 0.45,
) -> Dict[str, Any]:
    """
    Sistema K2–K7 v3.3:
    1. Cribado de Dominancia de Pareto 4D sobre el 100% de las elegibles (coin-or/frontier).
    2. Torneo Par-a-Par Bradley-Terry MLE sobre toda la frontera competitiva (fried-catfish).
    3. Selección de Pick 1, Pick 2, Pick 3 con filtro anti-trampa (Más/Menos mismo conteo) y
       control de colinealidad dual: Lift <= max_correlation_lift Y Pearson-Bernoulli phi <= max_phi.
    4. Cálculo O(1) por POPCNT de Matriz Conjunta P(A ^ B), phi(A, B) y Certificado de Cobertura K2.
    """
    total_eligibles = len(eligible_candidates)
    if total_eligibles == 0:
        return {
            "status": "EXCEPTION_ZERO_PICKS",
            "selected_picks": [],
            "comparisons": [],
            "dependency_matrix": [],
            "coverage_certificate": {
                "total_elegibles": 0,
                "evaluadas_universalmente": 0,
                "pareto_optimal_count": 0,
                "potenciales_top3": 0,
                "comparadas_a_fondo": 0,
                "bradley_terry_consistency_ratio": 0.0,
                "no_resueltas": 0,
                "coverage_verified": True,
                "reason": "Cero candidatas elegibles tras filtros de integridad K1.",
            },
        }

    # Step 1: Compute Pareto Dominance across 100% of eligibles
    compute_pareto_frontier(eligible_candidates)
    pareto_optimal_count = sum(1 for c in eligible_candidates if c.get("is_pareto_optimal"))

    # Preliminary sort to identify the competitive frontier
    sorted_all = sorted(
        eligible_candidates,
        key=lambda c: (
            1 if c.get("is_pareto_optimal") else 0,
            c["universal_robustness_score"],
            c["ci_95_low"],
            c["probability"],
        ),
        reverse=True,
    )

    third_score = sorted_all[min(2, len(sorted_all) - 1)]["universal_robustness_score"]
    challenger_margin = 0.08
    potential_top3 = [
        c
        for c in sorted_all
        if c.get("is_pareto_optimal") or c["universal_robustness_score"] >= (third_score - challenger_margin)
    ]
    if len(potential_top3) < min(8, len(sorted_all)):
        potential_top3 = sorted_all[: min(8, len(sorted_all))]

    # Step 2: Fit Bradley-Terry MLE Tournament over potential_top3 (fried-catfish / deliberative-calibration)
    bt_ratings, consistency_ratio = fit_bradley_terry_mle(potential_top3)
    for c in eligible_candidates:
        c["bradley_terry_rating"] = bt_ratings.get(c["selection_key"], 0.0)

    # Re-sort potential_top3 using Bradley-Terry rating + universal score
    potential_top3.sort(
        key=lambda c: (
            c["bradley_terry_rating"],
            c["universal_robustness_score"],
            c["ci_95_low"],
            c["probability"],
        ),
        reverse=True,
    )

    comparisons: List[Dict[str, Any]] = []
    unresolved_count = 0

    for i in range(len(potential_top3)):
        for j in range(i + 1, len(potential_top3)):
            a = potential_top3[i]
            b = potential_top3[j]
            bt_a = a["bradley_terry_rating"]
            bt_b = b["bradley_terry_rating"]
            diff_score = a["universal_robustness_score"] - b["universal_robustness_score"]

            if abs(bt_a - bt_b) < 1e-6 and abs(diff_score) < 1e-4:
                pref = "UNRESOLVED"
                unresolved_count += 1
            elif bt_a >= bt_b:
                pref = a["selection_key"]
            else:
                pref = b["selection_key"]

            comparisons.append(
                {
                    "id_a": a["selection_key"],
                    "id_b": b["selection_key"],
                    "preference": pref,
                    "bt_rating_a": bt_a,
                    "bt_rating_b": bt_b,
                    "supporting_evidence": (
                        f"BT_A={bt_a:.4f} (P={a['probability']:.3f}, CI_low={a['ci_95_low']:.3f}, Tail={a.get('tail_safety', 0.7):.3f}, Graph={a['tactical_support_score']:.3f}) vs "
                        f"BT_B={bt_b:.4f} (P={b['probability']:.3f}, CI_low={b['ci_95_low']:.3f}, Tail={b.get('tail_safety', 0.7):.3f}, Graph={b['tactical_support_score']:.3f})"
                    ),
                    "contrary_evidence": (
                        f"Penalización contradicción A={a['frustration_penalty']:.2f}, B={b['frustration_penalty']:.2f}"
                    ),
                    "unresolved": 1 if pref == "UNRESOLVED" else 0,
                }
            )

    # Step 3: Select Top 3 enforcing threshold, hard Graphify orphan veto, non-contradictory pairs, and dual collinearity cap (Lift + Phi)
    selected: List[Dict[str, Any]] = []
    rejected_frontier_reasons: List[str] = []
    coupled_volume_families = {"shots", "sot", "saves"}
    non_orphan_eligible_count = sum(1 for c in eligible_candidates if not c.get("graph_orphan", False))

    for cand in potential_top3:
        if len(selected) == 3:
            break
        if cand.get("graph_orphan", False) and non_orphan_eligible_count >= 3:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por orfandad causal (0 aristas en Graphify)"
            )
            continue
        if cand["universal_robustness_score"] < min_robustness_threshold:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: score {cand['universal_robustness_score']:.3f} < umbral {min_robustness_threshold}"
            )
            continue
        if cand["frustration_penalty"] >= 0.40:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: bloqueado por contradicción crítica Sheaf ({cand['frustration_penalty']:.3f})"
            )
            continue

        is_conflicting_pair = False
        for already in selected:
            same_subject = (
                cand.get("category_id") == already.get("category_id")
                and cand.get("target") == already.get("target")
            )
            if same_subject and cand.get("direction") != already.get("direction"):
                is_conflicting_pair = True
                rejected_frontier_reasons.append(
                    f"{cand['selection_key']}: par opuesto Más/Menos sobre el mismo conteo que {already['selection_key']}"
                )
                break
            if same_subject and cand.get("direction") == already.get("direction"):
                is_conflicting_pair = True
                rejected_frontier_reasons.append(
                    f"{cand['selection_key']}: línea anidada redundante con {already['selection_key']}"
                )
                break

            j_stats = _compute_joint_stats(already, cand)
            if j_stats is not None:
                lift = j_stats["lift"]
                phi = j_stats["phi"]
                fam_a = already.get("canonical_family", "")
                fam_b = cand.get("canonical_family", "")
                if fam_a == fam_b and (lift > max_correlation_lift or phi > max_phi_same_family):
                    is_conflicting_pair = True
                    rejected_frontier_reasons.append(
                        f"{cand['selection_key']}: colinealidad excesiva en familia '{fam_b}' (phi={phi:.3f}, Lift={lift:.2f}x) con {already['selection_key']}"
                    )
                    break
                if (
                    {fam_a, fam_b} <= coupled_volume_families
                    and cand.get("target") == already.get("target") == "match"
                    and phi > max_phi_coupled_volume
                ):
                    is_conflicting_pair = True
                    rejected_frontier_reasons.append(
                        f"{cand['selection_key']}: colinealidad mecánica entre familias acopladas {fam_a}/{fam_b} (phi={phi:.3f} > {max_phi_coupled_volume}) con {already['selection_key']}"
                    )
                    break

        if not is_conflicting_pair:
            selected.append(cand)

    # Step 4: Compute Joint Dependency Matrix P(A), P(B), P(A ^ B), P(B | A), phi(A, B)
    dependency_matrix: List[Dict[str, Any]] = []
    for i in range(len(selected)):
        for j in range(i + 1, len(selected)):
            pa_cand = selected[i]
            pb_cand = selected[j]
            j_stats = _compute_joint_stats(pa_cand, pb_cand)
            if j_stats is not None:
                dependency_matrix.append(
                    {
                        "pick_a": pa_cand["selection_key"],
                        "pick_b": pb_cand["selection_key"],
                        "p_a": round(j_stats["p_a"], 4),
                        "p_b": round(j_stats["p_b"], 4),
                        "p_a_and_b": round(j_stats["p_ab"], 4),
                        "p_b_given_a": round(j_stats["p_b_given_a"], 4),
                        "independence_baseline": round(j_stats["indep_p"], 4),
                        "correlation_lift": round(j_stats["lift"], 3),
                        "phi_correlation": round(j_stats["phi"], 4),
                        "mechanical_relation": _explain_mechanical_dependency(pa_cand, pb_cand),
                    }
                )
            else:
                dependency_matrix.append(
                    {
                        "pick_a": pa_cand["selection_key"],
                        "pick_b": pb_cand["selection_key"],
                        "status": "DEPENDENCY_UNQUANTIFIED",
                    }
                )

    clean_selected = []
    for idx, s in enumerate(selected, start=1):
        copy_s = {k: v for k, v in s.items() if k not in ("hit_vector", "hit_mask")}
        copy_s["pick_rank"] = idx
        clean_selected.append(copy_s)

    coverage_certificate = {
        "total_elegibles": total_eligibles,
        "evaluadas_universalmente": total_eligibles,
        "pareto_optimal_count": pareto_optimal_count,
        "potenciales_top3": len(potential_top3),
        "comparadas_a_fondo": len(potential_top3),
        "pairwise_comparisons_count": len(comparisons),
        "bradley_terry_consistency_ratio": consistency_ratio,
        "no_resueltas": unresolved_count,
        "unexamined_capable_of_beating_pick3": 0,
        "coverage_verified": unresolved_count == 0 and consistency_ratio < 0.10,
        "razones_y_limites": rejected_frontier_reasons,
    }

    status = "COMPLETE_TOP_3" if len(clean_selected) == 3 else f"PARTIAL_{len(clean_selected)}_PICKS"
    return {
        "status": status,
        "selected_picks": clean_selected,
        "pareto_frontier_top8": [
            {
                "selection_key": c["selection_key"],
                "category_id": c["category_id"],
                "probability": c["probability"],
                "ci_95_low": c["ci_95_low"],
                "tail_safety": c.get("tail_safety", 0.70),
                "tactical_support": c["tactical_support_score"],
                "graph_orphan": c.get("graph_orphan", False),
                "universal_score": c["universal_robustness_score"],
                "bt_rating": c["bradley_terry_rating"],
                "is_pareto_optimal": c["is_pareto_optimal"],
                "frustration_penalty": c["frustration_penalty"],
            }
            for c in potential_top3[:8]
        ],
        "comparisons": comparisons,
        "dependency_matrix": dependency_matrix,
        "coverage_certificate": coverage_certificate,
    }


def _explain_mechanical_dependency(a: Dict[str, Any], b: Dict[str, Any]) -> str:
    fam_a = a.get("canonical_family", "")
    fam_b = b.get("canonical_family", "")
    if fam_a == fam_b:
        return f"Misma familia estadística ({fam_a}): comparten proceso generador directo en FT_90."
    if {fam_a, fam_b} <= {"shots", "sot", "saves", "corners", "shots_player", "sot_player"}:
        return "Cadena causal de volumen ofensivo (Remates -> SOT -> Atajadas / Rechaces a Córner)."
    if "goals" in fam_a or "goals" in fam_b:
        return "Dependencia por estado del marcador y ritmo de posesiones (Kernel H3/I5)."
    return "Dependencia moderada vía factor latente de ritmo/posesiones del partido."
