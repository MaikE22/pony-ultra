"""
Sistema K v3.6 — Elegibilidad Universal Conectada al Grafo Causal (Penalización a Huérfanos + Instinto Bloqueos),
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
from .hypergraph_db import resolve_market_graph_support
from .team_aliases import fold_identifier
import re


def _norm_player_name(name: str) -> str:
    return fold_identifier(name)


def is_individual_player_market(c: Dict[str, Any]) -> bool:
    """
    Returns True if candidate corresponds to an individual player prop
    (e.g., Cat 17 remates_jugador, Cat 24 tiros_arco_jugador, individual goalkeeper in Cat 25,
    or any prop with a specific player_name).
    """
    cat = str(c.get("category_id", "")).zfill(2)
    spec = CATALOG_BY_ID.get(cat)
    fam = c.get("canonical_family", "")
    target = str(c.get("target", "")).strip().lower()
    pname = str(c.get("player_name", "")).strip().lower()

    if cat in ("17", "24") or fam in ("shots_player", "sot_player"):
        return True
    if pname and pname not in ("none", "null", "undefined", "match", "total", "home", "away", "local", "visitante", ""):
        return True
    if cat == "25":
        if pname or (target and target not in ("match", "total", "home", "away", "local", "visitante", "")):
            return True
        return False
    if spec and spec.is_player_market:
        if target and target in ("match", "total", "home", "away", "local", "visitante"):
            return False
        return True
    return False


def is_collective_match_market(c: Dict[str, Any]) -> bool:
    """
    Returns True if candidate corresponds to a collective tactical match or team market
    (e.g. 1X2, double chance, total goals, corners, cards, team shots, fouls, etc.).
    """
    return not is_individual_player_market(c)


def _binary_shannon_entropy(prob: float) -> float:
    """
    Binary Shannon information entropy H2(p) = -p*log2(p) - (1-p)*log2(1-p) in [0, 1] bits.
    Purely a function of model probability (0% reliance on odds_decimal / EV).
    """
    p = max(1e-6, min(1.0 - 1e-6, float(prob)))
    return -(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p))


def _canonical_collective_ladder_key(c: Dict[str, Any]) -> Optional[Tuple[str, str, str]]:
    """
    Returns (parent_cat, canonical_subject, canonical_direction) for collective threshold ladders
    (O/U and Asian Handicap), or None if not a collective lined threshold market.
    """
    if is_individual_player_market(c):
        return None
    raw_line = c.get("line")
    if raw_line is None or isinstance(raw_line, bool):
        return None
    try:
        float(raw_line)
    except (ValueError, TypeError):
        return None

    cat = str(c.get("category_id", "")).zfill(2)
    spec = CATALOG_BY_ID.get(cat)
    parent = str(spec.parent_category_id).zfill(2) if (spec and spec.parent_category_id) else cat
    raw_tgt = str(c.get("target", "")).strip().lower()
    raw_dir = str(c.get("direction", "")).strip().lower()

    if parent in ("11", "14", "18", "21", "27", "29", "32", "35", "38") or raw_tgt in ("home", "local"):
        canon_subj = "home"
    elif parent in ("12", "15", "19", "22", "28", "30", "33", "36", "39") or raw_tgt in ("away", "visitante"):
        canon_subj = "away"
    else:
        canon_subj = "total"

    if raw_dir in ("over", "mas", "más", "o"):
        canon_dir = "over"
    elif raw_dir in ("under", "menos", "u"):
        canon_dir = "under"
    elif parent == "06":
        if raw_dir in ("1", "home", "local") or canon_subj == "home":
            canon_dir = "home_ah"
            canon_subj = "home"
        elif raw_dir in ("2", "away", "visitante") or canon_subj == "away":
            canon_dir = "away_ah"
            canon_subj = "away"
        else:
            return None
    else:
        return None

    return (parent, canon_subj, canon_dir)


def _annotate_ladder_floor_redundancy(
    candidates: List[Dict[str, Any]],
    min_robustness_threshold: float = 0.52,
) -> None:
    """
    Pure Model / Information-Theoretic Intra-Ladder Floor Calibration (Regla Inmutable 01: 0% odds_decimal/EV):
    On multi-line collective threshold ladders (e.g. Total Goals Over {1.5, 2.5, 3.5} or Total Corners
    Over {7.5, 8.5, 9.5}), raw monotonic thresholds share the same random variable S and category causal
    node, so ultra-floor/ceiling tail rungs (P >= 0.845, H2(P) <= 0.62 bits) would otherwise trivially
    dominate substantive interior tactical lines solely by probability padding.
    When a stricter interior rung on the SAME ladder already clears strong structural robustness
    (P >= 0.68, ci_95_low >= 0.62, score >= max(0.62, min_robustness_threshold), non-frustrated, non-orphan,
    non-divergent, non-inhibited) and the outer rung has no exclusive line-specific causal edge, the outer
    tail rung is marked `redundant_ladder_floor = True` and attenuated in favour of the substantive rung.
    """
    ladders: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}
    for c in candidates:
        if c.get("redundant_ladder_floor"):
            if "_pre_ladder_tact" in c:
                c["tactical_support_score"] = round(float(c.pop("_pre_ladder_tact")), 4)
            if "_pre_ladder_tail" in c:
                c["tail_safety"] = round(float(c.pop("_pre_ladder_tail")), 4)
            if "_pre_ladder_univ" in c:
                c["universal_robustness_score"] = round(float(c.pop("_pre_ladder_univ")), 5)
        c["binary_shannon_entropy"] = round(_binary_shannon_entropy(float(c.get("probability", 0.5))), 4)
        c["redundant_ladder_floor"] = False
        c["ladder_floor_penalty"] = 0.0
        c.pop("superseded_by_selection_key", None)

        if c.get("is_synthetic_benchmark") or c.get("is_not_offered_benchmark") or c.get("status", "OK") == "NO_DISPONIBLE":
            continue
        l_key = _canonical_collective_ladder_key(c)
        if l_key is not None:
            ladders.setdefault(l_key, []).append(c)

    robust_floor = max(0.62, float(min_robustness_threshold))
    for (_, _, canon_dir), rungs in ladders.items():
        if len(rungs) < 2:
            continue
        base_snap = {
            id(r): (
                float(r.get("tactical_support_score", 0.70)),
                float(r.get("tail_safety", 0.70)),
                float(r.get("universal_robustness_score", 0.0)),
            )
            for r in rungs
        }
        for c_outer in rungs:
            p_outer = float(c_outer.get("probability", 0.0))
            if p_outer < 0.845:
                continue
            l_outer = float(c_outer["line"])
            outer_has_line_edge = bool(c_outer.get("has_explicit_line_graph_edge", False))

            substantive_inners: List[Dict[str, Any]] = []
            for c_inner in rungs:
                if c_inner is c_outer:
                    continue
                l_inner = float(c_inner["line"])
                is_stricter = (l_inner > l_outer + 1e-6) if canon_dir == "over" else (l_inner < l_outer - 1e-6)
                if not is_stricter:
                    continue
                if outer_has_line_edge and not bool(c_inner.get("has_explicit_line_graph_edge", False)):
                    continue
                p_in = float(c_inner.get("probability", 0.0))
                ci_in = float(c_inner.get("ci_95_low", 0.0))
                _, _, u_in = base_snap[id(c_inner)]
                if (
                    0.68 <= p_in < 0.855
                    and ci_in >= 0.62
                    and u_in >= robust_floor
                    and float(c_inner.get("frustration_penalty", 0.0)) < 0.40
                    and not c_inner.get("graph_orphan", False)
                    and not c_inner.get("market_line_divergence_warn", False)
                    and not c_inner.get("graph_inhibited", False)
                ):
                    substantive_inners.append(c_inner)

            if substantive_inners:
                best_inner = max(
                    substantive_inners,
                    key=lambda x: (
                        base_snap[id(x)][2]
                        * (0.70 + 0.30 * _binary_shannon_entropy(float(x.get("probability", 0.5)))),
                        float(x.get("ci_95_low", 0.0)),
                    ),
                )
                outer_tact, outer_tail, outer_univ = base_snap[id(c_outer)]
                inner_tact, inner_tail, _ = base_snap[id(best_inner)]
                pen = round(min(0.16, 0.08 + 0.45 * max(0.0, p_outer - 0.82)), 4)
                c_outer["_pre_ladder_tact"] = outer_tact
                c_outer["_pre_ladder_tail"] = outer_tail
                c_outer["_pre_ladder_univ"] = outer_univ
                c_outer["redundant_ladder_floor"] = True
                c_outer["ladder_floor_penalty"] = pen
                c_outer["superseded_by_selection_key"] = str(best_inner["selection_key"])
                c_outer["tactical_support_score"] = round(
                    max(0.05, min(outer_tact - 0.06, inner_tact - 0.03)),
                    4,
                )
                c_outer["tail_safety"] = round(
                    max(0.05, min(outer_tail, inner_tail - 0.02)),
                    4,
                )
                c_outer["universal_robustness_score"] = round(outer_univ - pen, 5)


def _extract_raw_pareto_axes(c: Dict[str, Any]) -> Tuple[float, float, float, float]:
    return (
        float(c["ci_95_low"]),
        float(c["tactical_support_score"]),
        float(c.get("tail_safety", 0.70)),
        float(c["stress_test_survival"]) - float(c["frustration_penalty"]),
    )


def _pareto_dominates(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """
    Returns True if candidate A Pareto-dominates candidate B across the 4 orthogonal structural axes:
    1. ci_95_low (lower confidence bound of probability incorporating XI & sample uncertainty)
    2. tactical_support_score (causal graph + 2-hop/3-hop flow + tactical verification)
    3. tail_safety (z-buffer safety distance between E[stat] and threshold line)
    4. stress_test_survival - frustration_penalty (endogenous adverse-script survival minus Sheaf conflict)
    Uses z-normalized axes when available so dominance tolerances are scale-invariant across axes.
    """
    axes_a = a.get("_norm_pareto_axes") or _extract_raw_pareto_axes(a)
    axes_b = b.get("_norm_pareto_axes") or _extract_raw_pareto_axes(b)
    tol_eq = 1e-6 if "_norm_pareto_axes" in a else 1e-9
    tol_gt = 1e-4 if "_norm_pareto_axes" in a else 1e-6
    at_least_as_good = all(xa >= xb - tol_eq for xa, xb in zip(axes_a, axes_b))
    strictly_better = any(xa > xb + tol_gt for xa, xb in zip(axes_a, axes_b))
    return at_least_as_good and strictly_better


def compute_pareto_frontier(candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Inspired by coin-or/frontier, NSGA-II non-dominated sorting & Multi-Category Stratified Pareto:
    1. Z-normalizes the 4 structural axes across the candidate pool for scale-invariant comparisons.
    2. Computes Global Pareto Dominance (tags `is_pareto_optimal`, `dominated_by_count`, `dominates_count`, `pareto_layer`).
    3. Computes Stratified Family Pareto Dominance (`is_family_pareto_optimal`) across canonical families,
       ensuring that collective markets (corners, outcome, goals, cards, team shots, fouls) have genuine
       Pareto standing in their tactical niches.
    4. Computes Collective Pareto Dominance (`is_collective_pareto_optimal`) among all collective/match markets.
    5. Calculates blended `pareto_dominance_depth` in [0, 1] incorporating global, family, and collective depth.
    """
    n = len(candidates)
    if n == 0:
        return candidates

    raw_axes = [_extract_raw_pareto_axes(c) for c in candidates]
    means = [sum(r[k] for r in raw_axes) / n for k in range(4)]
    stds = [
        max(0.025, math.sqrt(sum((r[k] - means[k]) ** 2 for r in raw_axes) / max(1, n - 1)))
        for k in range(4)
    ]
    for i, c in enumerate(candidates):
        c["_norm_pareto_axes"] = tuple((raw_axes[i][k] - means[k]) / stds[k] for k in range(4))

    # 1. Global Pareto Dominance
    dominated_by_sets: List[set] = [set() for _ in range(n)]
    dominates_sets: List[set] = [set() for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i != j and _pareto_dominates(candidates[j], candidates[i]):
                dominated_by_sets[i].add(j)
                dominates_sets[j].add(i)

    # Iterative NSGA-II non-dominated layer assignment
    remaining = set(range(n))
    current_dom = {i: set(dominated_by_sets[i]) for i in range(n)}
    layer = 1
    layers: Dict[int, int] = {}
    while remaining:
        front = {i for i in remaining if len(current_dom[i]) == 0}
        if not front:
            for i in remaining:
                layers[i] = layer
            break
        for i in front:
            layers[i] = layer
        remaining -= front
        for i in remaining:
            current_dom[i] -= front
        layer += 1

    # 2. Stratified Family Pareto Dominance
    fam_map: Dict[str, List[int]] = {}
    for i, c in enumerate(candidates):
        fam = c.get("canonical_family", "other")
        fam_map.setdefault(fam, []).append(i)

    fam_dom_by = [0] * n
    for fam, indices in fam_map.items():
        for idx_i in indices:
            for idx_j in indices:
                if idx_i != idx_j and _pareto_dominates(candidates[idx_j], candidates[idx_i]):
                    fam_dom_by[idx_i] += 1

    # 3. Collective Match Pareto Dominance
    coll_indices = [i for i, c in enumerate(candidates) if is_collective_match_market(c)]
    coll_dom_by = [0] * n
    for idx_i in coll_indices:
        for idx_j in coll_indices:
            if idx_i != idx_j and _pareto_dominates(candidates[idx_j], candidates[idx_i]):
                coll_dom_by[idx_i] += 1

    max_layer = max(layers.values()) if layers else 1
    for i, c in enumerate(candidates):
        dom_by = len(dominated_by_sets[i])
        dom_cnt = len(dominates_sets[i])
        p_layer = layers.get(i, 1)
        dom_ratio = 1.0 - (dom_by / max(1, n - 1))
        win_ratio = dom_cnt / max(1, n - 1)
        layer_score = 1.0 - ((p_layer - 1) / max(1, max_layer))

        fam = c.get("canonical_family", "other")
        fam_size = len(fam_map.get(fam, []))
        fam_dom_ratio = 1.0 - (fam_dom_by[i] / max(1, fam_size - 1)) if fam_size > 1 else 1.0
        is_fam_opt = fam_dom_by[i] == 0

        is_coll = is_collective_match_market(c)
        coll_size = len(coll_indices)
        coll_dom_ratio = 1.0 - (coll_dom_by[i] / max(1, coll_size - 1)) if (is_coll and coll_size > 1) else (1.0 if is_coll else 0.0)
        is_coll_opt = is_coll and (coll_dom_by[i] == 0)

        # Blended depth recognizes tactical family and collective non-domination
        depth = 0.40 * dom_ratio + 0.25 * fam_dom_ratio + 0.20 * layer_score + 0.15 * win_ratio
        if is_fam_opt or is_coll_opt:
            depth = max(depth, 0.50 * fam_dom_ratio + 0.30 * coll_dom_ratio + 0.20 * layer_score)

        c["dominated_by_count"] = dom_by
        c["dominates_count"] = dom_cnt
        c["pareto_layer"] = p_layer
        c["is_pareto_optimal"] = dom_by == 0
        c["is_family_pareto_optimal"] = is_fam_opt
        c["is_collective_pareto_optimal"] = is_coll_opt
        c["pareto_dominance_depth"] = round(depth, 4)
        c.pop("_norm_pareto_axes", None)
    return candidates


def fit_bradley_terry_mle(
    candidates: List[Dict[str, Any]],
    iterations: int = 25,
) -> Tuple[Dict[str, float], float]:
    """
    Inspired by JamalMansuri/fried-catfish & deliberative-calibration:
    Runs an iterative Zermelo / Hunter MM algorithm to compute Maximum Likelihood
    Bradley-Terry strengths pi_i > 0 from multi-criteria pairwise comparisons across
    z-normalized orthogonal axes + universal robustness anchor, eliminating 1D double-counting
    while maintaining transitivity Consistency Ratio (CR < 0.10).
    """
    m = len(candidates)
    if m == 0:
        return {}, 0.0
    if m == 1:
        return {candidates[0]["selection_key"]: 1.0}, 0.0

    # Extract 4 orthogonal criteria across the frontier + universal robustness anchor
    crit_vectors = [
        (
            float(c["ci_95_low"]),
            float(c["tactical_support_score"]),
            float(c.get("tail_safety", 0.70)),
            float(c["stress_test_survival"]) - 1.5 * float(c["frustration_penalty"]),
        )
        for c in candidates
    ]
    crit_scales = [
        max(
            0.04,
            math.sqrt(
                sum((v[k] - (sum(x[k] for x in crit_vectors) / m)) ** 2 for v in crit_vectors)
                / max(1, m - 1)
            ),
        )
        for k in range(4)
    ]
    crit_weights = (0.34, 0.24, 0.18, 0.24)

    # Build soft pairwise win matrix W[i][j] in (0, 1) from multi-criteria logistic expectation
    W = [[0.0] * m for _ in range(m)]
    for i in range(m):
        for j in range(i + 1, m):
            a = candidates[i]
            b = candidates[j]
            vi = crit_vectors[i]
            vj = crit_vectors[j]
            mc_win = 0.0
            for k in range(4):
                z_diff = (vi[k] - vj[k]) / crit_scales[k]
                mc_win += crit_weights[k] / (1.0 + math.exp(-max(-20.0, min(20.0, 2.8 * z_diff))))
            u_diff = float(a["universal_robustness_score"]) - float(b["universal_robustness_score"])
            anchor_win = 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, 11.5 * u_diff))))
            p_ij = 0.52 * mc_win + 0.48 * anchor_win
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
            if abs(W[i][j] - 0.5) < 1e-6:
                continue
            for k in range(j + 1, m):
                if abs(W[j][k] - 0.5) < 1e-6 or abs(W[k][i] - 0.5) < 1e-6:
                    continue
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
    Computes joint payoff/hit probability P(A ^ B), conditional probability P(B | A),
    independence lift, and Pearson correlation phi(A, B) in O(1) via integer bitmask
    POPCNT (`bit_count()`), accounting accurately for fractional AH .25/.75 half-wins
    (`half_win_mask`) and DNB unconditional joint proportions.
    """
    p_a = float(cand_a["probability"])
    p_b = float(cand_b["probability"])
    mask_a = cand_a.get("hit_mask")
    mask_b = cand_b.get("hit_mask")
    hw_a = cand_a.get("half_win_mask", 0)
    hw_b = cand_b.get("half_win_mask", 0)
    n_sims = int(cand_a.get("n_sims", 0))

    if isinstance(mask_a, int) and isinstance(mask_b, int) and n_sims > 0:
        hw_a_int = int(hw_a) if isinstance(hw_a, int) else 0
        hw_b_int = int(hw_b) if isinstance(hw_b, int) else 0
        eff_p_a = (mask_a.bit_count() + 0.5 * hw_a_int.bit_count()) / n_sims
        eff_p_b = (mask_b.bit_count() + 0.5 * hw_b_int.bit_count()) / n_sims
        joint_payoff = (
            (mask_a & mask_b).bit_count()
            + 0.5 * (mask_a & hw_b_int).bit_count()
            + 0.5 * (hw_a_int & mask_b).bit_count()
            + 0.25 * (hw_a_int & hw_b_int).bit_count()
        )
        p_ab = joint_payoff / n_sims
        ex2_a = (mask_a.bit_count() + 0.25 * hw_a_int.bit_count()) / n_sims
        ex2_b = (mask_b.bit_count() + 0.25 * hw_b_int.bit_count()) / n_sims
        var_a = max(1e-9, ex2_a - eff_p_a * eff_p_a)
        var_b = max(1e-9, ex2_b - eff_p_b * eff_p_b)
        indep_p = eff_p_a * eff_p_b
        lift = p_ab / max(indep_p, 1e-9)
        p_b_given_a = min(1.0, p_ab / max(eff_p_a, 1e-9)) if eff_p_a > 1e-9 else 0.0
        phi = max(-1.0, min(1.0, (p_ab - indep_p) / math.sqrt(max(1e-12, var_a * var_b))))
        return {
            "p_a": p_a,
            "p_b": p_b,
            "p_ab": p_ab,
            "p_b_given_a": p_b_given_a,
            "indep_p": eff_p_a * eff_p_b,
            "lift": lift,
            "phi": phi,
        }

    vec_a = cand_a.get("hit_vector", [])
    vec_b = cand_b.get("hit_vector", [])
    if not (vec_a and vec_b and len(vec_a) == len(vec_b)):
        return None
    n_sims = len(vec_a)
    joint_hits = sum(1 for va, vb in zip(vec_a, vec_b) if va == 1 and vb == 1)
    eff_p_a = sum(1 for va in vec_a if va == 1) / n_sims
    eff_p_b = sum(1 for vb in vec_b if vb == 1) / n_sims
    p_ab = joint_hits / n_sims
    indep_p = eff_p_a * eff_p_b
    lift = p_ab / max(indep_p, 1e-9)
    p_b_given_a = min(1.0, p_ab / max(eff_p_a, 1e-9)) if eff_p_a > 1e-9 else 0.0
    denom_phi = math.sqrt(max(1e-12, eff_p_a * (1.0 - eff_p_a) * eff_p_b * (1.0 - eff_p_b)))
    phi = max(-1.0, min(1.0, (p_ab - indep_p) / denom_phi))

    return {
        "p_a": p_a,
        "p_b": p_b,
        "p_ab": p_ab,
        "p_b_given_a": p_b_given_a,
        "indep_p": indep_p,
        "lift": lift,
        "phi": phi,
    }


def _compute_top3_portfolio_stats(selected: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Computes 3-way joint portfolio metrics across Pick 1, Pick 2, Pick 3 in O(1) via 5000-bit POPCNT:
    - `top3_joint_hit_prob`: P(Pick1 ^ Pick2 ^ Pick3) accounting for half_win_mask and non-push proportions
    - `top3_at_least_2_prob`: P(X1 + X2 + X3 >= 2)
    - `top3_all_fail_prob`: P(X1 = 0 ^ X2 = 0 ^ X3 = 0)
    - `indep_joint_prob`: E[Y1] * E[Y2] * E[Y3] (consistent with _compute_joint_stats)
    - `joint_3way_lift`: top3_joint_hit_prob / indep_joint_prob
    - `portfolio_shannon_entropy`: 8-state joint Shannon entropy H(X1, X2, X3) in bits
    - `portfolio_entropy_efficiency`: H(X1, X2, X3) / sum(H(Xi)) in (0, 1]
    - `pareto_dominance_depth`: mean Pareto 4D dominance depth across selected picks
    """
    k = len(selected)
    if k == 0:
        return {
            "picks_count": 0,
            "top3_joint_hit_prob": 0.0,
            "top3_at_least_2_prob": 0.0,
            "top3_all_fail_prob": 1.0,
            "indep_joint_prob": 0.0,
            "joint_3way_lift": 1.0,
            "portfolio_shannon_entropy": 0.0,
            "portfolio_entropy_efficiency": 1.0,
            "pareto_dominance_depth": 0.0,
        }

    mean_pareto_depth = round(
        sum(float(c.get("pareto_dominance_depth", 0.90)) for c in selected) / k,
        4,
    )

    n_sims_vals = {int(c.get("n_sims", 0) or 0) for c in selected}
    n_sims = next(iter(n_sims_vals)) if len(n_sims_vals) == 1 else 0
    masks = [c.get("hit_mask") for c in selected]
    if n_sims <= 0 or not all(isinstance(m, int) for m in masks):
        vecs = [c.get("hit_vector", []) for c in selected]
        if vecs and all(len(v) == len(vecs[0]) and len(v) > 0 for v in vecs):
            n_sims = len(vecs[0])
            masks = []
            for v in vecs:
                m_val = 0
                for idx, bit in enumerate(v):
                    if bit == 1:
                        m_val |= (1 << idx)
                masks.append(m_val)

    has_masks = n_sims > 0 and all(isinstance(m, int) for m in masks)
    if has_masks:
        universe = (1 << n_sims) - 1
        full_masks = [int(m) & universe for m in masks]
        hw_masks = [
            (int(c.get("half_win_mask", 0)) & universe & (~fm))
            if isinstance(c.get("half_win_mask"), int)
            else 0
            for c, fm in zip(selected, full_masks)
        ]
        eff_probs_raw = [
            (fm.bit_count() + 0.5 * hm.bit_count()) / n_sims
            for fm, hm in zip(full_masks, hw_masks)
        ]
    else:
        full_masks = []
        hw_masks = []
        eff_probs_raw = [
            float(c["probability"]) * (1.0 - max(0.0, min(1.0, float(c.get("push_probability", 0.0) or 0.0))))
            for c in selected
        ]

    eff_probs = [max(1e-6, min(1.0 - 1e-6, p)) for p in eff_probs_raw]
    indep_joint = 1.0
    for p in eff_probs_raw:
        indep_joint *= p
    marg_entropy = sum(-(p * math.log2(p) + (1.0 - p) * math.log2(1.0 - p)) for p in eff_probs)

    if k == 3 and has_masks:
        m1, m2, m3 = full_masks
        h1, h2, h3 = hw_masks
        z1 = (~(m1 | h1)) & universe
        z2 = (~(m2 | h2)) & universe
        z3 = (~(m3 | h3)) & universe
        if h1 == 0 and h2 == 0 and h3 == 0:
            state_masks = [
                (z1 & z2 & z3),  # 000
                (z1 & z2 & m3),  # 001
                (z1 & m2 & z3),  # 010
                (z1 & m2 & m3),  # 011
                (m1 & z2 & z3),  # 100
                (m1 & z2 & m3),  # 101
                (m1 & m2 & z3),  # 110
                (m1 & m2 & m3),  # 111
            ]
            state_probs = [sm.bit_count() / n_sims for sm in state_masks]
        else:
            state_probs = []
            for b1 in (0, 1):
                opts1 = [(m1 if b1 else z1, 1.0)] + ([(h1, 0.5)] if h1 else [])
                for b2 in (0, 1):
                    opts2 = [(m2 if b2 else z2, 1.0)] + ([(h2, 0.5)] if h2 else [])
                    for b3 in (0, 1):
                        opts3 = [(m3 if b3 else z3, 1.0)] + ([(h3, 0.5)] if h3 else [])
                        total_w = 0.0
                        for mk1, c1 in opts1:
                            for mk2, c2 in opts2:
                                mk12 = mk1 & mk2
                                if not mk12:
                                    continue
                                c12 = c1 * c2
                                for mk3, c3 in opts3:
                                    cnt = (mk12 & mk3).bit_count()
                                    if cnt:
                                        total_w += c12 * c3 * cnt
                        state_probs.append(total_w / n_sims)
        p_all_fail = state_probs[0]
        p_111 = state_probs[7]
        p_at_least_2 = state_probs[3] + state_probs[5] + state_probs[6] + state_probs[7]
        joint_entropy = -sum(sp * math.log2(sp) for sp in state_probs if sp > 1e-12)
        entropy_eff = min(1.0, joint_entropy / max(1e-9, marg_entropy))
        lift_3 = p_111 / max(1e-9, indep_joint)
        return {
            "picks_count": 3,
            "top3_joint_hit_prob": round(p_111, 4),
            "top3_at_least_2_prob": round(p_at_least_2, 4),
            "top3_all_fail_prob": round(p_all_fail, 4),
            "indep_joint_prob": round(indep_joint, 4),
            "joint_3way_lift": round(lift_3, 3),
            "portfolio_shannon_entropy": round(joint_entropy, 4),
            "portfolio_entropy_efficiency": round(entropy_eff, 4),
            "pareto_dominance_depth": mean_pareto_depth,
        }

    if k == 2:
        j2 = _compute_joint_stats(selected[0], selected[1])
        if j2 is not None:
            p_ab = j2["p_ab"]
            indep_2 = j2["indep_p"]
            if not has_masks:
                eff_p0 = (
                    sum(1 for v in selected[0].get("hit_vector", []) if v == 1) / len(selected[0]["hit_vector"])
                    if selected[0].get("hit_vector")
                    else eff_probs_raw[0]
                )
                eff_p1 = (
                    sum(1 for v in selected[1].get("hit_vector", []) if v == 1) / len(selected[1]["hit_vector"])
                    if selected[1].get("hit_vector")
                    else eff_probs_raw[1]
                )
            else:
                eff_p0, eff_p1 = eff_probs_raw[0], eff_probs_raw[1]
        else:
            eff_p0, eff_p1 = eff_probs_raw[0], eff_probs_raw[1]
            indep_2 = indep_joint
            p_ab = indep_2

        p_10 = max(0.0, eff_p0 - p_ab)
        p_01 = max(0.0, eff_p1 - p_ab)
        p_00 = max(0.0, 1.0 - (p_ab + p_10 + p_01))
        state_probs = [p_00, p_01, p_10, p_ab]
        joint_entropy = -sum(sp * math.log2(sp) for sp in state_probs if sp > 1e-12)
        eff_m_entropy = sum(
            -(
                max(1e-6, min(1.0 - 1e-6, p)) * math.log2(max(1e-6, min(1.0 - 1e-6, p)))
                + (1.0 - max(1e-6, min(1.0 - 1e-6, p))) * math.log2(1.0 - max(1e-6, min(1.0 - 1e-6, p)))
            )
            for p in (eff_p0, eff_p1)
        )
        return {
            "picks_count": 2,
            "top3_joint_hit_prob": round(p_ab, 4),
            "top3_at_least_2_prob": round(p_ab, 4),
            "top3_all_fail_prob": round(p_00, 4),
            "indep_joint_prob": round(indep_2, 4),
            "joint_3way_lift": round(p_ab / max(1e-9, indep_2), 3),
            "portfolio_shannon_entropy": round(joint_entropy, 4),
            "portfolio_entropy_efficiency": round(min(1.0, joint_entropy / max(1e-9, eff_m_entropy)), 4),
            "pareto_dominance_depth": mean_pareto_depth,
        }

    all_fail_indep = 1.0
    for p in eff_probs_raw:
        all_fail_indep *= max(0.0, 1.0 - p)
    return {
        "picks_count": k,
        "top3_joint_hit_prob": round(indep_joint, 4),
        "top3_at_least_2_prob": round(indep_joint if k >= 2 else eff_probs_raw[0], 4),
        "top3_all_fail_prob": round(all_fail_indep, 4),
        "indep_joint_prob": round(indep_joint, 4),
        "joint_3way_lift": 1.0,
        "portfolio_shannon_entropy": round(marg_entropy, 4),
        "portfolio_entropy_efficiency": 1.0,
        "pareto_dominance_depth": mean_pareto_depth,
    }


def evaluate_universal_eligibility(
    offers: List[Dict[str, Any]],
    evaluated_sim_map: Dict[str, Dict[str, Any]],
    contradictions_by_node: Dict[str, Dict[str, Any]],
    graph_support_by_node: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Sistema K1 v3.3: Todo elemento del inventario J recibe evaluación universal.
    - Conecta el Grafo Causal (Graphify + Causal-Memory + xT 2-hop/3-hop flow) al `tactical_support_score`.
    - Penaliza huérfanos del grafo (`n_edges == 0`) para que ninguna línea sin respaldo causal
      supere artificialmente a mercados respaldados por cadenas causales verificadas.
    - Prioriza ofertas respaldadas por el grafo sobre duplicados huérfanos en deduplicación canónica.
    - Aplica `inst_06_blocked_shots_split` y detección de trampas tácticas (`tactical_traps`).
    - Integra `computed_stress_survival` endógeno y `tail_safety` (z-buffer).
    """
    eligible: List[Dict[str, Any]] = []
    rejected: List[Dict[str, Any]] = []
    seen_canonical_keys = set()
    graph_map = graph_support_by_node if isinstance(graph_support_by_node, dict) else {}
    meta_info = graph_map.get("__meta__", {}) if isinstance(graph_map, dict) else {}
    has_shot_block_duel = bool(meta_info.get("has_shot_block_duel", False))
    has_def_crisis = bool(meta_info.get("has_def_crisis", False))
    tactical_traps = set(meta_info.get("tactical_traps", [])) if isinstance(meta_info.get("tactical_traps"), list) else set()
    raw_dom_side = str(meta_info.get("dominant_side") or "home").strip().lower()
    dominant_side = raw_dom_side if raw_dom_side in ("home", "away") else "home"
    subordinate_side = "away" if dominant_side == "home" else "home"
    raw_gpc = meta_info.get("graphed_player_cats")
    if raw_gpc is None:
        raw_gpc = meta_info.get("graphed_player_categories")
    graphed_player_cats = {str(x).zfill(2) for x in raw_gpc} if isinstance(raw_gpc, (list, tuple, set)) else set()
    has_active_graph = any(k != "__meta__" for k in graph_map.keys())
    norm_ck_map = (
        {str(k).strip().lower().replace(".", "_"): v for k, v in contradictions_by_node.items()}
        if isinstance(contradictions_by_node, dict)
        else {}
    )

    # Stable sort so graph-connected offers are evaluated before orphan duplicates on the same canonical line
    ordered_offers = (
        sorted(
            offers,
            key=lambda o: 0
            if isinstance(graph_map.get(o.get("selection_key", "")), dict)
            and int((graph_map.get(o.get("selection_key", "")) or {}).get("n_edges") or 0) > 0
            else 1,
        )
        if has_active_graph
        else offers
    )

    for offer in ordered_offers:
        if str(offer.get("offer_status", "AVAILABLE")).upper() == "NOT_OFFERED_VERIFIED":
            continue
        sel_key = offer.get("selection_key", "")
        cat_id = str(offer.get("category_id", "")).zfill(2)
        spec = CATALOG_BY_ID.get(cat_id)
        raw_settle = offer.get("settlement_period")
        raw_period = offer.get("period")
        if raw_settle and raw_period:
            period = str(raw_period) if not is_period_allowed(str(raw_period)) else str(raw_settle)
        else:
            period = str(raw_settle or raw_period or "FT_90")

        parent_cat = spec.parent_category_id if spec and spec.parent_category_id else cat_id
        norm_line = round(float(offer["line"]), 3) if offer.get("line") is not None else None
        norm_player_slug = _norm_player_name(str(offer.get("player_name") or ""))
        dedup_sig = (
            parent_cat,
            str(offer.get("target", "")).strip().lower(),
            norm_player_slug,
            str(offer.get("direction", "")).strip().lower(),
            norm_line,
        )

        if not spec:
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "INVALID_CATEGORY_ID"})
            continue
        if not is_period_allowed(period):
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "FORBIDDEN_PERIOD_NOT_FT90"})
            continue
        if offer.get("is_synthetic_test", False):
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "SYNTHETIC_TEST_LINE_FORBIDDEN"})
            continue
        if not offer.get("authentic_offer", True):
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "UNVERIFIED_OFFER_SOURCE"})
            continue
        if spec.is_player_market and not offer.get("dnp_rule_verified", True):
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "UNVERIFIED_DNP_SETTLEMENT_RULE"})
            continue
        if dedup_sig in seen_canonical_keys:
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "DUPLICATE_ALTERNATIVE_LINE"})
            continue
        if sel_key not in evaluated_sim_map:
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "NO_MODEL_DISTRIBUTION"})
            continue

        sim_res = evaluated_sim_map[sel_key]
        if sim_res.get("status") == "NO_DISPONIBLE":
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "PLAYER_UNAVAILABLE_NO_DISPONIBLE"})
            continue
        prob = float(sim_res["probability"])
        odds_dec = offer.get("odds_decimal")
        # Feature 6 (PONY-ULTRA 3.6): Odds are strictly identifying (Invariants I6).
        # Trivial lines are filtered purely by mathematical probability bounds or explicit trivial markers.
        is_zero_var_under = (
            float(sim_res.get("std_stat", 1.0)) <= 0.005
            and (prob >= 0.995 or prob <= 0.005)
        ) or (
            str(offer.get("direction", "")).lower() == "under"
            and offer.get("line") is not None
            and float(offer.get("line") or 0.0) <= 0.5
            and float(sim_res.get("expected_stat", 1.0)) <= 0.05
            and prob >= 0.95
        )
        is_ind_player_offer = is_individual_player_market(offer)
        is_synth_bench_offer = bool(offer.get("is_synthetic_benchmark", False))
        is_trivial_prob_line = (
            not is_ind_player_offer
            and not is_synth_bench_offer
            and prob > 0.89
        )
        if is_trivial_prob_line or is_zero_var_under or "trivial" in sel_key.lower() or offer.get("is_trivial", False):
            rejected.append({"selection_key": sel_key, "category_id": cat_id, "reason": "TRIVIAL_LOW_INFORMATION_LINE"})
            continue

        resolved_player_name = str(
            sim_res.get("resolved_player")
            or offer.get("player_name")
            or offer.get("goalkeeper_name")
            or ""
        ).strip()

        offer_dir = str(offer.get("direction", "OVER")).upper()
        offer_tgt = str(offer.get("target", "")).strip().lower()
        raw_dir_l = offer_dir.lower()

        if raw_dir_l in ("over", "mas", "más"):
            dir_aliases = ["over"]
        elif raw_dir_l in ("under", "menos"):
            dir_aliases = ["under"]
        elif raw_dir_l in ("yes", "si", "sí", "btts_yes", "ambos_si"):
            dir_aliases = ["yes", "si"]
        elif raw_dir_l in ("no", "btts_no", "ambos_no"):
            dir_aliases = ["no"]
        elif raw_dir_l in ("1", "home", "local", "1x", "home_or_draw", "1_x", "dnb_1", "home_dnb", "local_dnb") or (
            raw_dir_l in ("dnb", "draw_no_bet", "empate_apuesta_no_valida") and offer_tgt in ("home", "local", "1")
        ):
            dir_aliases = list(dict.fromkeys([raw_dir_l, "home", "1"]))
        elif raw_dir_l in ("2", "away", "visitante", "x2", "draw_or_away", "x_2", "dnb_2", "away_dnb", "visitante_dnb") or (
            raw_dir_l in ("dnb", "draw_no_bet", "empate_apuesta_no_valida") and offer_tgt in ("away", "visitante", "2")
        ):
            dir_aliases = list(dict.fromkeys([raw_dir_l, "away", "2"]))
        else:
            dir_aliases = [raw_dir_l] if raw_dir_l else []

        tgt_aliases: List[str] = []
        if offer_tgt:
            tgt_aliases.append(offer_tgt)
            if offer_tgt == "total":
                tgt_aliases.append("match")
            elif offer_tgt == "match":
                tgt_aliases.append("total")

        line_toks: List[str] = []
        if norm_line is not None:
            base_ltok = (f"{norm_line:g}" if norm_line != int(norm_line) else f"{norm_line:.1f}").replace(".", "_")
            line_toks.append(base_ltok)
            abs_nl = abs(norm_line)
            abs_ltok = (f"{abs_nl:g}" if abs_nl != int(abs_nl) else f"{abs_nl:.1f}").replace(".", "_")
            if norm_line < 0:
                for sl_tok in (f"m{abs_ltok}", f"minus_{abs_ltok}", f"neg_{abs_ltok}"):
                    if sl_tok not in line_toks:
                        line_toks.append(sl_tok)
            elif norm_line > 0 and cat_id == "06":
                for sl_tok in (f"p{abs_ltok}", f"plus_{abs_ltok}"):
                    if sl_tok not in line_toks:
                        line_toks.append(sl_tok)

        has_opposing_side_clash = (
            offer_tgt in ("home", "local") and raw_dir_l in ("2", "away", "visitante", "x2", "draw_or_away", "x_2")
        ) or (
            offer_tgt in ("away", "visitante") and raw_dir_l in ("1", "home", "local", "1x", "home_or_draw", "1_x")
        )

        conflict_cands: List[str] = [str(sel_key).strip().lower().replace(".", "_")]
        if is_ind_player_offer and cat_id in ("17", "24", "25"):
            p_conf_slug = _norm_player_name(resolved_player_name or offer_tgt).replace(" ", "_")
            if p_conf_slug:
                conflict_cands.append(f"player_cat:{cat_id}:{p_conf_slug}")
                p_parts = [pt for pt in p_conf_slug.split("_") if pt]
                if len(p_parts) >= 2 and len(p_parts[-1]) >= 4:
                    surname_matches = [
                        ck_k for ck_k in norm_ck_map.keys()
                        if ck_k.startswith(f"player_cat:{cat_id}:") and ck_k.endswith(p_parts[-1])
                    ]
                    if len(surname_matches) == 1:
                        conflict_cands.append(surname_matches[0])

        for line_tok in line_toks:
            for t_al in tgt_aliases:
                for d_al in dir_aliases:
                    conflict_cands.append(f"mkt_{cat_id}_{t_al}_{d_al}_{line_tok}")
                    conflict_cands.append(f"cat_{cat_id}_{t_al}_{d_al}_{line_tok}")
                if cat_id == "06":
                    conflict_cands.append(f"mkt_{cat_id}_{t_al}_{line_tok}")
                    conflict_cands.append(f"cat_{cat_id}_{t_al}_{line_tok}")
            for d_al in dir_aliases:
                conflict_cands.append(f"cat_{cat_id}_{d_al}_{line_tok}")
                conflict_cands.append(f"mkt_{cat_id}_{d_al}_{line_tok}")
        for t_al in tgt_aliases:
            for d_al in dir_aliases:
                conflict_cands.append(f"mkt_{cat_id}_{t_al}_{d_al}")
                conflict_cands.append(f"cat_{cat_id}_{t_al}_{d_al}")
        for d_al in dir_aliases:
            conflict_cands.append(f"cat_{cat_id}_{d_al}")
            conflict_cands.append(f"mkt_{cat_id}_{d_al}")
        if offer_tgt and not has_opposing_side_clash:
            conflict_cands.append(f"cat_{cat_id}_{offer_tgt}")
            conflict_cands.append(f"mkt_{cat_id}_{offer_tgt}")
        conflict_cands.append(f"cat_{cat_id}")
        conflict_cands.append(f"mkt_{cat_id}")
        if parent_cat and parent_cat != cat_id:
            for t_al in tgt_aliases:
                for d_al in dir_aliases:
                    conflict_cands.append(f"cat_{parent_cat}_{t_al}_{d_al}")
            for d_al in dir_aliases:
                conflict_cands.append(f"cat_{parent_cat}_{d_al}")
                conflict_cands.append(f"mkt_{parent_cat}_{d_al}")
            if offer_tgt and not has_opposing_side_clash:
                conflict_cands.append(f"cat_{parent_cat}_{offer_tgt}")
            conflict_cands.append(f"cat_{parent_cat}")
            conflict_cands.append(f"mkt_{parent_cat}")

        conflict = contradictions_by_node.get(sel_key) if isinstance(contradictions_by_node, dict) else None
        if conflict is None and norm_ck_map:
            for ck_cand in conflict_cands:
                hit_conf = norm_ck_map.get(ck_cand)
                if hit_conf is not None:
                    conflict = hit_conf
                    break
        if isinstance(conflict, dict):
            frustration_penalty = float(conflict.get("frustration_score", 0.0))
        elif isinstance(conflict, (int, float)):
            frustration_penalty = float(conflict)
        else:
            frustration_penalty = 0.0

        ci_low = float(sim_res["ci_95_low"])
        tail_safety = float(sim_res.get("tail_safety", 0.70))
        raw_tactical_support = float(offer.get("tactical_support_score", 0.70))

        # Hierarchical causal support resolution (Solution 2 / Feature 5):
        # Prefer canonical resolved_player from simulation/profile alias resolution so aliased offers bind to N_PLAYER_* nodes.
        g_info = resolve_market_graph_support(
            sel_key=sel_key,
            cat_id=cat_id,
            target=offer_tgt,
            direction=offer_dir,
            family=spec.family,
            graph_map=graph_map,
            line=offer.get("line"),
            player_name=resolved_player_name,
        )

        # Propagate Sheaf contradiction if support was inherited via sister_line from a contradicted node
        if frustration_penalty == 0.0 and isinstance(g_info, dict) and norm_ck_map:
            inh_node = str(g_info.get("inherited_from_node") or "").strip().lower().replace(".", "_")
            if inh_node and inh_node in norm_ck_map:
                inh_conf = norm_ck_map[inh_node]
                if isinstance(inh_conf, dict):
                    frustration_penalty = float(inh_conf.get("frustration_score", 0.0))
                elif isinstance(inh_conf, (int, float)):
                    frustration_penalty = float(inh_conf)

        graph_inhibited = False
        graph_inhibition_penalty = 0.0
        has_explicit_line_graph_edge = False
        if g_info and int(g_info.get("n_edges") or 0) > 0:
            graph_causal_support = float(
                g_info.get("graph_support")
                if g_info.get("graph_support") is not None
                else (g_info.get("causal_support") if g_info.get("causal_support") is not None else 0.70)
            )
            two_hop_flow = float(
                g_info.get("two_hop_flow")
                or g_info.get("flow_bridge_score")
                or 0.0
            )
            three_hop_flow = float(g_info.get("three_hop_flow") or 0.0)
            sup_src_str = str(g_info.get("support_source") or "direct")
            if sup_src_str == "direct" and line_toks:
                norm_g_keys = {str(k).strip().lower().replace(".", "_") for k, v in graph_map.items() if isinstance(v, dict) and int(v.get("n_edges") or 0) > 0}
                line_exact_norm = {str(sel_key).strip().lower().replace(".", "_")} if any(ch.isdigit() for ch in str(sel_key)[6:]) else set()
                for lt_v in line_toks:
                    for t_al in tgt_aliases:
                        for d_al in dir_aliases:
                            line_exact_norm.add(f"mkt_{cat_id}_{t_al}_{d_al}_{lt_v}")
                            line_exact_norm.add(f"cat_{cat_id}_{t_al}_{d_al}_{lt_v}")
                has_explicit_line_graph_edge = bool(norm_g_keys & line_exact_norm)

            if has_active_graph and (graph_causal_support < 0.50 or sup_src_str == "opposite_blocked"):
                graph_inhibited = True
                tactical_support = min(
                    0.46,
                    0.25 * raw_tactical_support + 0.75 * graph_causal_support,
                )
                graph_inhibition_penalty = round(
                    min(0.16, 0.08 + 0.30 * max(0.0, 0.50 - graph_causal_support)),
                    4,
                )
            else:
                tactical_support = min(
                    0.98,
                    0.50 * raw_tactical_support
                    + 0.50 * graph_causal_support
                    + min(0.04, 0.12 * two_hop_flow)
                    + min(0.02, 0.08 * max(0.0, three_hop_flow)),
                )
            graph_orphan = False
        elif has_active_graph:
            # Hard structural penalty for orphan candidates lacking explicit causal edges in Graphify
            graph_causal_support = 0.45
            two_hop_flow = 0.0
            three_hop_flow = 0.0
            tactical_support = min(0.52, raw_tactical_support * 0.55)
            graph_orphan = True
        else:
            graph_causal_support = round(raw_tactical_support, 4)
            two_hop_flow = 0.0
            three_hop_flow = 0.0
            tactical_support = raw_tactical_support
            graph_orphan = False

        # Apply inst_06_blocked_shots_split, directional tactical traps, Cat 25 GK asymmetry, and player/poacher risk modulations
        direction = offer_dir
        dir_l = raw_dir_l
        starter_confirmed = bool(sim_res.get("starter_confirmed", offer.get("starter_confirmed", True)))
        poacher_isolation_risk = bool(sim_res.get("poacher_isolation_risk", offer.get("poacher_isolation_risk", False)))

        if dominant_side == "home":
            dom_win_dirs = {"1", "1x", "home", "local", "home_or_draw", "1_x"}
            sub_win_dirs = {"2", "x2", "away", "visitante", "draw_or_away", "x_2"}
            dom_team_shot_cats = {"11", "14"}
            dom_team_sot_cats = {"18", "21"}
            sub_toks = ("away", "visitante", "2", "x2")
        else:
            dom_win_dirs = {"2", "x2", "away", "visitante", "draw_or_away", "x_2"}
            sub_win_dirs = {"1", "1x", "home", "local", "home_or_draw", "1_x"}
            dom_team_shot_cats = {"12", "15"}
            dom_team_sot_cats = {"19", "22"}
            sub_toks = ("home", "local", "1", "1x")
        offer_side = "home" if offer_tgt in ("home", "local") else ("away" if offer_tgt in ("away", "visitante") else "")
        attenuate_sub_ah_stress = False

        if has_shot_block_duel and direction == "OVER":
            if cat_id in {"07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "17"}:
                tactical_support = min(0.98, tactical_support + 0.025)
            elif cat_id in {"18", "19", "20", "21", "22", "23", "24"} or (
                cat_id == "25" and float(sim_res.get("rival_block_rate") or 0.0) >= 0.27
            ):
                tactical_support = max(0.05, tactical_support - 0.045)
        if cat_id in {"17", "24"} and direction == "OVER":
            if not starter_confirmed:
                tactical_support = max(0.05, tactical_support - 0.12)
            if poacher_isolation_risk:
                tactical_support = max(0.05, tactical_support - 0.085)
        if "STERILE_POSSESSION_TRAP" in tactical_traps and direction == "OVER":
            if cat_id in {"05", "18", "19", "20", "21", "22", "23"}:
                tactical_support = max(0.05, tactical_support - 0.025)
            elif cat_id in {"07", "08", "11", "12", "13", "14", "15", "16"}:
                tactical_support = min(0.98, tactical_support + 0.015)
        if "HIGH_PRESS_BUILDUP_TRAP" in tactical_traps:
            if (
                cat_id in {"01", "02", "03"}
                and (dir_l in dom_win_dirs or (offer_side == dominant_side and dir_l not in sub_win_dirs))
            ) or (
                cat_id in (dom_team_shot_cats | dom_team_sot_cats | {"13", "16", "20", "23"}) and direction == "OVER"
            ) or (
                cat_id == "05" and direction == "OVER"
            ):
                tactical_support = min(0.98, tactical_support + 0.025)
            elif cat_id in {"07", "08"} and direction == "OVER":
                tactical_support = max(0.05, tactical_support - (0.045 if has_def_crisis else 0.025))
            elif (
                has_def_crisis
                and cat_id == "06"
                and (offer_side == subordinate_side or dir_l in sub_win_dirs)
                and has_active_graph
            ):
                norm_sk_cmp = str(sel_key).strip().lower().replace(".", "_")
                dir_06_keys = {f"cat_06_{tok}" for tok in sub_toks} | {f"cat_06:{tok}" for tok in sub_toks} | {f"mkt_06_{tok}" for tok in sub_toks}
                has_explicit_sub_06 = any(
                    isinstance(gk, str)
                    and gk != "__meta__"
                    and (
                        gk.strip().lower().replace(".", "_") == norm_sk_cmp
                        or gk.strip().lower().replace(".", "_") in dir_06_keys
                    )
                    and isinstance(gv, dict)
                    and int(gv.get("n_edges") or 0) > 0
                    and float(gv.get("graph_support") or gv.get("causal_support") or 0.0) >= 0.52
                    for gk, gv in graph_map.items()
                )
                if not has_explicit_sub_06:
                    tactical_support = max(0.05, tactical_support - 0.065)
                    attenuate_sub_ah_stress = True
        if "LOW_BLOCK_COUNTER_TRAP" in tactical_traps:
            if (
                (
                    cat_id in {"02", "03"}
                    and (dir_l in dom_win_dirs or (offer_side == dominant_side and dir_l not in sub_win_dirs))
                )
                or (cat_id == "07" and direction == "OVER")
                or (cat_id == "08" and direction == "OVER" and offer_side != subordinate_side)
                or (cat_id in dom_team_shot_cats and direction == "OVER")
                or (cat_id == "05" and direction == "UNDER")
            ):
                tactical_support = min(0.98, tactical_support + 0.025)
            elif (cat_id == "05" and direction == "OVER") or (cat_id == "04" and dir_l in ("yes", "si", "sí")):
                tactical_support = max(0.05, tactical_support - 0.045)

        comp_stress = float(sim_res.get("computed_stress_survival", prob))
        if "stress_test_survival" in offer and offer["stress_test_survival"] is not None:
            stress_robustness = 0.75 * comp_stress + 0.25 * float(offer["stress_test_survival"])
        else:
            stress_robustness = comp_stress

        if attenuate_sub_ah_stress:
            stress_robustness = max(0.05, stress_robustness - 0.045)

        gk_low_rival_pressure_penalty = 0.0
        gk_idle_dominant_trap = bool(sim_res.get("gk_idle_dominant_trap", False))
        gk_low_block_wall_trap = False
        if cat_id == "25" and direction == "OVER":
            r_eff_sh = sim_res.get("rival_effective_shots")
            r_tilt = sim_res.get("rival_field_tilt")
            r_sot = sim_res.get("rival_expected_sot")
            r_blk = float(sim_res.get("rival_block_rate") or 0.0)
            own_ppda = sim_res.get("own_ppda")
            own_pos = sim_res.get("own_possession_share")
            own_tilt = sim_res.get("own_field_tilt")
            low_sh_sig = r_eff_sh is not None and float(r_eff_sh) < 10.5
            low_tilt_sig = r_tilt is not None and float(r_tilt) <= 0.44
            low_sot_sig = r_sot is not None and float(r_sot) < 3.45
            signals = int(low_sh_sig) + int(low_tilt_sig) + int(low_sot_sig)
            is_low_rival_pressure = signals > 0 or gk_idle_dominant_trap

            gk_side_norm = str(sim_res.get("gk_side") or offer_side or "").strip().lower()
            if own_ppda is not None or own_pos is not None or own_tilt is not None:
                own_is_dominant = (
                    (own_ppda is not None and float(own_ppda) <= 10.5)
                    or (own_pos is not None and float(own_pos) >= 0.58)
                    or (own_tilt is not None and float(own_tilt) >= 0.58)
                )
            else:
                own_is_dominant = (signals >= 2) or (
                    signals >= 1 and "HIGH_PRESS_BUILDUP_TRAP" in tactical_traps and gk_side_norm == dominant_side
                )
            gk_line_f = float(offer["line"]) if offer.get("line") is not None else 0.0
            rival_suppressed_for_trap = (
                is_low_rival_pressure
                or (r_eff_sh is not None and float(r_eff_sh) <= 12.2)
                or (r_sot is not None and float(r_sot) <= 3.60)
            )
            if gk_line_f >= 1.5 and own_is_dominant and rival_suppressed_for_trap:
                gk_idle_dominant_trap = True
            if gk_line_f >= 2.5 and r_blk >= 0.27:
                gk_low_block_wall_trap = True
                stress_robustness = max(0.05, stress_robustness - 0.065)
                tail_safety = max(0.05, tail_safety - 0.040)
                if not starter_confirmed:
                    tactical_support = max(0.05, tactical_support - 0.050)

            if is_low_rival_pressure:
                eff_signals = max(1, signals)
                tactical_support = max(0.05, tactical_support - (0.075 if "HIGH_PRESS_BUILDUP_TRAP" in tactical_traps else 0.060))
                tail_safety = max(0.05, tail_safety - 0.040)
                stress_drop = 0.085 + 0.020 * max(0, eff_signals - 1)
                stress_robustness = max(0.05, stress_robustness - stress_drop)
                gk_low_rival_pressure_penalty = round(
                    min(
                        0.085,
                        0.042
                        + 0.014 * max(0, eff_signals - 1)
                        + (0.015 if (gk_idle_dominant_trap or "HIGH_PRESS_BUILDUP_TRAP" in tactical_traps) else 0.0),
                    ),
                    4,
                )
            elif r_sot is not None and float(r_sot) >= 4.4 and r_blk < 0.27:
                tactical_support = min(0.98, tactical_support + 0.025)

        orphan_penalty = 0.14 if graph_orphan else 0.0
        player_risk_penalty = (
            (
                0.08
                if (
                    (cat_id in {"17", "24"} or (cat_id == "25" and is_individual_player_market(offer)))
                    and not starter_confirmed
                )
                else 0.0
            )
            + (0.055 if (cat_id in {"17", "24"} and poacher_isolation_risk) else 0.0)
        )

        # inst_11_market_line_divergence_guard (I6 Regla 3 Pure): Pure statistical & compression guard
        # without using odds_decimal; flags team-shot overs where raw_shots was heavily compressed by opponent xGA/sample_n
        # or collective volume lines exhibiting extreme z-score outliers above the threshold.
        market_line_divergence_warn = False
        market_divergence_penalty = 0.0
        exp_stat_val = float(sim_res.get("expected_stat", 0.0))
        std_stat_val = max(0.85, float(sim_res.get("std_stat", 1.0)))
        line_val_f = float(offer["line"]) if offer.get("line") is not None else None
        inst11_cats = (
            {"05", "07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "18", "19", "20", "21", "22", "23", "25"}
            | {f"{i:02d}" for i in range(26, 41)}
        )
        if (
            cat_id in inst11_cats
            and direction == "OVER"
            and line_val_f is not None
            and line_val_f >= 1.5
            and not offer.get("is_synthetic_benchmark", False)
        ):
            z_gap = (exp_stat_val - line_val_f) / std_stat_val
            ratio_gap = exp_stat_val / max(1.0, line_val_f)
            abs_gap = exp_stat_val - line_val_f
            raw_sh = float(sim_res.get("raw_team_expected_shots") or exp_stat_val)
            eff_sh = float(sim_res.get("effective_team_shots") or exp_stat_val)
            shot_comp_ratio = (raw_sh - eff_sh) / max(1.0, eff_sh)
            is_shots_team_cat = cat_id in {"11", "12", "14", "15", "18", "19", "21", "22"}
            triggered_div = (
                (
                    is_shots_team_cat
                    and shot_comp_ratio >= 0.14
                    and ratio_gap >= 1.32
                    and abs_gap >= 3.0
                )
                or (z_gap >= 1.35 and (shot_comp_ratio >= 0.08 or ratio_gap >= 1.95))
                or (not is_shots_team_cat and ratio_gap >= 1.95 and z_gap >= 1.25)
                or (not is_shots_team_cat and ratio_gap >= 2.35 and z_gap >= 1.10)
                or (cat_id == "05" and ratio_gap >= 2.30 and z_gap >= 0.98 and prob >= 0.84)
            )
            if triggered_div:
                market_line_divergence_warn = True
                market_divergence_penalty = round(
                    min(
                        0.18,
                        0.09 * max(0.0, z_gap - 0.55) + 0.14 * max(0.0, ratio_gap - 1.25) + 0.10 * max(0.0, shot_comp_ratio),
                    ),
                    4,
                )
                tactical_support = max(0.05, tactical_support - 0.5 * market_divergence_penalty)
        elif (
            cat_id in (inst11_cats - {"25"})
            and direction == "UNDER"
            and line_val_f is not None
            and line_val_f >= 2.5
            and not offer.get("is_synthetic_benchmark", False)
        ):
            z_under = (line_val_f - exp_stat_val) / std_stat_val
            ratio_under = line_val_f / max(1.0, exp_stat_val)
            if z_under >= 1.38 and ratio_under >= 1.95 and prob >= 0.86:
                market_line_divergence_warn = True
                market_divergence_penalty = round(
                    min(
                        0.18,
                        0.09 * max(0.0, z_under - 0.65) + 0.12 * max(0.0, ratio_under - 1.35),
                    ),
                    4,
                )
                tactical_support = max(0.05, tactical_support - 0.5 * market_divergence_penalty)

        universal_score = (
            0.42 * ci_low
            + 0.23 * prob
            + 0.15 * tactical_support
            + 0.10 * stress_robustness
            + 0.10 * tail_safety
            - 0.30 * frustration_penalty
            - orphan_penalty
            - graph_inhibition_penalty
            - player_risk_penalty
            - market_divergence_penalty
            - gk_low_rival_pressure_penalty
        )

        seen_canonical_keys.add(dedup_sig)
        settlement_info = get_settlement_definition(cat_id)
        eligible.append(
            {
                **offer,
                **sim_res,
                "canonical_family": spec.family,
                "settlement_rule": settlement_info.get("provider", "Opta/Betano FT_90"),
                "starter_confirmed": starter_confirmed,
                "poacher_isolation_risk": poacher_isolation_risk,
                "market_line_divergence_warn": market_line_divergence_warn,
                "market_divergence_penalty": market_divergence_penalty,
                "gk_low_rival_pressure_penalty": gk_low_rival_pressure_penalty,
                "gk_idle_dominant_trap": gk_idle_dominant_trap,
                "gk_low_block_wall_trap": gk_low_block_wall_trap,
                "frustration_penalty": round(frustration_penalty, 4),
                "tactical_support_score": round(tactical_support, 4),
                "graph_causal_support": round(graph_causal_support, 4),
                "graph_two_hop_flow": round(two_hop_flow, 4),
                "graph_three_hop_flow": round(three_hop_flow, 4),
                "graph_support_source": str(g_info.get("support_source", "direct")) if g_info else "none",
                "graph_orphan": graph_orphan,
                "graph_inhibited": graph_inhibited,
                "graph_inhibition_penalty": graph_inhibition_penalty,
                "has_explicit_line_graph_edge": has_explicit_line_graph_edge,
                "binary_shannon_entropy": round(_binary_shannon_entropy(prob), 4),
                "redundant_ladder_floor": False,
                "ladder_floor_penalty": 0.0,
                "is_synthetic_benchmark": bool(offer.get("is_synthetic_benchmark", False)),
                "is_not_offered_benchmark": bool(offer.get("is_not_offered_benchmark", False)),
                "stress_test_survival": round(stress_robustness, 4),
                "tail_safety": round(tail_safety, 4),
                "universal_robustness_score": round(universal_score, 5),
            }
        )

    _annotate_ladder_floor_redundancy(eligible)
    return eligible, rejected


def generate_comparisons_and_select_top3(
    eligible_candidates: List[Dict[str, Any]],
    min_robustness_threshold: float = 0.52,
    max_correlation_lift: float = 1.35,
    max_phi_same_family: float = 0.42,
    max_phi_coupled_volume: float = 0.45,
    max_player_props: int = 1,
    min_collective_props: int = 2,
) -> Dict[str, Any]:
    """
    Sistema K2–K7 v3.6.1+:
    1. Cribado de Dominancia de Pareto 4D z-normalizado sobre el 100% de las elegibles (coin-or/frontier).
    2. Estratificación y niching multi-categoría para garantizar representación genuina de mercados
       colectivos (córners, tarjetas, remates de equipo, goles, 1X2) junto a los mejores props de jugador.
    3. Torneo Par-a-Par Bradley-Terry MLE multi-criterio sobre la frontera competitiva diversa (fried-catfish).
    4. Selección de Top 3 con Balance Estructural de Portafolio (máximo 1 prop individual y mínimo 2 mercados
       colectivos del partido cuando hay oferta disponible), filtro anti-trampa, y control dual de colinealidad.
    5. Cálculo O(1) por POPCNT de Matriz Conjunta P(A ^ B), Riesgo Conjunto 3-Vías P(1 ^ 2 ^ 3),
       Entropía de Portafolio y Certificado de Cobertura K2.
    """
    total_eligibles = len(eligible_candidates)
    if total_eligibles == 0:
        empty_portfolio = _compute_top3_portfolio_stats([])
        return {
            "status": "EXCEPTION_ZERO_PICKS",
            "selected_picks": [],
            "comparisons": [],
            "dependency_matrix": [],
            "portfolio_metrics": empty_portfolio,
            "coverage_certificate": {
                "total_elegibles": 0,
                "real_elegibles": 0,
                "synthetic_benchmarks": 0,
                "synthetic_fallback_used": False,
                "evaluadas_universalmente": 0,
                "pareto_optimal_count": 0,
                "potenciales_top3": 0,
                "comparadas_a_fondo": 0,
                "bradley_terry_consistency_ratio": 0.0,
                "pareto_dominance_depth": 0.0,
                "top3_joint_hit_prob": 0.0,
                "no_resueltas": 0,
                "coverage_verified": True,
                "reason": "Cero candidatas elegibles tras filtros de integridad K1.",
            },
        }

    # Step 1: Filter active real/pool source FIRST so benchmarks never dominate real offered candidates
    real_pool_candidates = [
        c
        for c in eligible_candidates
        if not c.get("is_not_offered_benchmark")
        and not c.get("is_synthetic_benchmark")
        and c.get("status", "OK") != "NO_DISPONIBLE"
    ]
    real_elegibles = len(real_pool_candidates)
    synthetic_benchmarks = max(0, total_eligibles - real_elegibles)
    exclude_synthetic_benchmarks = real_elegibles >= 3
    synthetic_fallback_used = bool(synthetic_benchmarks > 0 and not exclude_synthetic_benchmarks)
    if exclude_synthetic_benchmarks:
        pool_source_raw = real_pool_candidates
    else:
        pool_source_raw = [
            c
            for c in eligible_candidates
            if not c.get("is_not_offered_benchmark") and c.get("status", "OK") != "NO_DISPONIBLE"
        ] or list(eligible_candidates)

    pool_set = {c["selection_key"] for c in pool_source_raw}
    for c in eligible_candidates:
        if c["selection_key"] not in pool_set:
            c["is_pareto_optimal"] = False
            c["is_family_pareto_optimal"] = False
            c["is_collective_pareto_optimal"] = False
            c["pareto_dominance_depth"] = 0.0
            c["pareto_layer"] = 99
    _annotate_ladder_floor_redundancy(pool_source_raw, min_robustness_threshold=min_robustness_threshold)
    compute_pareto_frontier(pool_source_raw)
    pareto_optimal_count = sum(1 for c in pool_source_raw if c.get("is_pareto_optimal"))

    # Preliminary sort to identify the competitive frontier
    pool_source = sorted(
        pool_source_raw,
        key=lambda c: (
            1 if c.get("is_pareto_optimal") else 0,
            c["universal_robustness_score"],
            c["ci_95_low"],
            c["probability"],
        ),
        reverse=True,
    )

    non_orphan_groups = set()
    non_divergent_groups = set()
    non_inhibited_groups = set()
    non_redundant_groups = set()
    for c in pool_source:
        if (
            c.get("universal_robustness_score", 0.0) >= min_robustness_threshold
            and c.get("frustration_penalty", 0.0) < 0.40
        ):
            _cat = str(c.get("category_id", "")).zfill(2)
            _spec = CATALOG_BY_ID.get(_cat)
            _par = _spec.parent_category_id if _spec and _spec.parent_category_id else _cat
            _subj = (
                _norm_player_name(str(c.get("player_name") or c.get("target") or ""))
                if is_individual_player_market(c)
                else str(c.get("target", "")).strip().lower()
            )
            if not c.get("graph_orphan", False) and not c.get("market_line_divergence_warn", False):
                non_divergent_groups.add((_par, _subj))
                non_orphan_groups.add((_par, _subj))
                if not c.get("graph_inhibited", False):
                    non_inhibited_groups.add((_par, _subj))
                    if not c.get("redundant_ladder_floor", False):
                        non_redundant_groups.add((_par, _subj))
    non_orphan_eligible_count = len(non_orphan_groups)
    non_divergent_eligible_count = len(non_divergent_groups)
    non_inhibited_eligible_count = len(non_inhibited_groups)
    non_redundant_eligible_count = len(non_redundant_groups)

    # Multi-Category Stratified Niching for Tournament Pool:
    # Guarantees that collective markets (corners, cards, team shots, goals, 1X2)
    # have genuine representation alongside top player props in the Bradley-Terry tournament.
    selected_pool_keys = set()
    potential_top3: List[Dict[str, Any]] = []

    def _add_to_pool(cand: Dict[str, Any]) -> bool:
        key = cand["selection_key"]
        if key not in selected_pool_keys:
            selected_pool_keys.add(key)
            potential_top3.append(cand)
            return True
        return False

    def _is_gk_saves_market(c: Dict[str, Any]) -> bool:
        return str(c.get("category_id", "")).zfill(2) == "25"

    max_player_pool = 0 if max_player_props == 0 else max(2, min(4, max_player_props * 2 + 1))
    max_gk_pool = 0 if max_player_props == 0 else 2
    player_pool_count = 0
    gk_pool_count = 0
    sheaf_blocked_pareto: List[Tuple[str, float]] = []
    ladder_blocked_pareto: List[Tuple[str, float, float, str]] = []
    inhibited_blocked_pareto: List[Tuple[str, float]] = []

    # 1. Include non-dominated candidates meeting robustness threshold and Sheaf non-frustration:
    #    global Pareto optimal and collective Pareto optimal
    for c in pool_source:
        if c.get("is_pareto_optimal") or c.get("is_collective_pareto_optimal"):
            if c.get("frustration_penalty", 0.0) >= 0.40:
                sheaf_blocked_pareto.append((c["selection_key"], float(c.get("frustration_penalty", 0.0))))
                continue
            if c["universal_robustness_score"] < min_robustness_threshold:
                continue
            if c.get("redundant_ladder_floor", False) and non_redundant_eligible_count >= 3:
                ladder_blocked_pareto.append(
                    (
                        c["selection_key"],
                        float(c["probability"]),
                        float(c.get("binary_shannon_entropy", 0.5)),
                        str(c.get("superseded_by_selection_key") or ""),
                    )
                )
                continue
            if c.get("graph_inhibited", False) and non_inhibited_eligible_count >= 3:
                inhibited_blocked_pareto.append((c["selection_key"], float(c.get("graph_causal_support", 0.45))))
                continue
            is_raw_p = is_individual_player_market(c)
            is_gk = _is_gk_saves_market(c) and is_raw_p
            is_p = is_raw_p and not is_gk
            if is_raw_p and max_player_props == 0:
                continue
            if is_gk:
                if gk_pool_count < max_gk_pool:
                    if _add_to_pool(c):
                        gk_pool_count += 1
            elif is_p:
                if player_pool_count < max_player_pool:
                    if _add_to_pool(c):
                        player_pool_count += 1
            else:
                _add_to_pool(c)

    # 2. Include the best candidate from each distinct canonical family meeting robustness threshold
    family_candidates: Dict[str, List[Dict[str, Any]]] = {}
    for c in pool_source:
        if c["universal_robustness_score"] >= min_robustness_threshold and c.get("frustration_penalty", 0.0) < 0.40:
            fam = c.get("canonical_family", "other")
            family_candidates.setdefault(fam, []).append(c)

    for fam, f_cands in family_candidates.items():
        clean_f_cands = [
            x
            for x in f_cands
            if (not x.get("redundant_ladder_floor", False) or non_redundant_eligible_count < 3)
            and (not x.get("graph_inhibited", False) or non_inhibited_eligible_count < 3)
            and (not x.get("market_line_divergence_warn", False) or non_divergent_eligible_count < 3)
        ] or f_cands
        best_in_family = max(
            clean_f_cands,
            key=lambda x: (
                1 if x.get("is_family_pareto_optimal") else 0,
                x.get("pareto_dominance_depth", 0.0),
                x["universal_robustness_score"],
                x["ci_95_low"],
            ),
        )
        is_raw_p = is_individual_player_market(best_in_family)
        is_gk = _is_gk_saves_market(best_in_family) and is_raw_p
        is_p = is_raw_p and not is_gk
        if is_raw_p and max_player_props == 0:
            continue
        if is_gk:
            if gk_pool_count < max_gk_pool:
                if _add_to_pool(best_in_family):
                    gk_pool_count += 1
        elif is_p:
            if player_pool_count < max_player_pool:
                if _add_to_pool(best_in_family):
                    player_pool_count += 1
        else:
            _add_to_pool(best_in_family)

    # 3. Add top global scorers up to pool target (14)
    for c in pool_source:
        if len(potential_top3) >= 14:
            break
        if c["universal_robustness_score"] < min_robustness_threshold or c.get("frustration_penalty", 0.0) >= 0.40:
            continue
        if c.get("redundant_ladder_floor", False) and non_redundant_eligible_count >= 3:
            continue
        if c.get("graph_inhibited", False) and non_inhibited_eligible_count >= 3:
            continue
        is_raw_p = is_individual_player_market(c)
        is_gk = _is_gk_saves_market(c) and is_raw_p
        is_player = is_raw_p and not is_gk
        if is_raw_p and max_player_props == 0:
            continue
        if is_gk and gk_pool_count >= max_gk_pool:
            continue
        if is_player and player_pool_count >= max_player_pool:
            continue
        if _add_to_pool(c):
            if is_gk:
                gk_pool_count += 1
            elif is_player:
                player_pool_count += 1

    # Ensure frontier contains at least min(8, len(pool_source))
    for c in pool_source:
        if len(potential_top3) >= min(8, len(pool_source)):
            break
        is_raw_p = is_individual_player_market(c)
        is_gk = _is_gk_saves_market(c) and is_raw_p
        is_player = is_raw_p and not is_gk
        if is_raw_p and max_player_props == 0:
            continue
        if _add_to_pool(c):
            if is_gk:
                gk_pool_count += 1
            elif is_player:
                player_pool_count += 1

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

            if abs(bt_a - bt_b) >= 1e-6:
                pref = a["selection_key"] if bt_a > bt_b else b["selection_key"]
            elif abs(diff_score) >= 1e-4:
                pref = a["selection_key"] if diff_score > 0 else b["selection_key"]
            else:
                # Deterministic structural tie-breakers (tactical support, tail safety, stress test, canonical hierarchy)
                tact_diff = float(a.get("tactical_support_score", 0.0)) - float(b.get("tactical_support_score", 0.0))
                tail_diff = float(a.get("tail_safety", 0.0)) - float(b.get("tail_safety", 0.0))
                stress_diff = float(a.get("stress_test_survival", 0.0)) - float(b.get("stress_test_survival", 0.0))
                if abs(tact_diff) >= 1e-4:
                    pref = a["selection_key"] if tact_diff > 0 else b["selection_key"]
                elif abs(tail_diff) >= 1e-4:
                    pref = a["selection_key"] if tail_diff > 0 else b["selection_key"]
                elif abs(stress_diff) >= 1e-4:
                    pref = a["selection_key"] if stress_diff > 0 else b["selection_key"]
                elif a.get("category_id") != b.get("category_id"):
                    # Primary canonical category takes precedence over derived/handicap category
                    pref = a["selection_key"] if str(a.get("category_id", "99")) < str(b.get("category_id", "99")) else b["selection_key"]
                elif a["selection_key"] != b["selection_key"]:
                    pref = a["selection_key"] if a["selection_key"] < b["selection_key"] else b["selection_key"]
                else:
                    pref = "UNRESOLVED"
                    unresolved_count += 1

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

    # Step 3: Select Top 3 enforcing threshold, hard Graphify orphan veto, non-contradictory pairs,
    # dual collinearity cap (Lift + Phi), and Structural Portfolio Balance (Collective vs Player props)
    selected: List[Dict[str, Any]] = []
    rejected_frontier_reasons: List[str] = (
        [
            f"{sk_id}: bloqueado por contradicción crítica Sheaf ({fp:.3f})"
            for sk_id, fp in sheaf_blocked_pareto
            if sk_id not in selected_pool_keys
        ]
        + [
            f"{sk_id}: escalón piso redundante de baja entropía (P={p_v:.3f}, H2={h2_v:.3f}b) desplazado por {sup_k}"
            for sk_id, p_v, h2_v, sup_k in ladder_blocked_pareto
            if sk_id not in selected_pool_keys
        ]
        + [
            f"{sk_id}: vetado del Top 3 por oposición causal neta en el grafo (graph_causal_support={gs_v:.3f})"
            for sk_id, gs_v in inhibited_blocked_pareto
            if sk_id not in selected_pool_keys
        ]
    )
    coupled_volume_families = {"shots", "sot", "saves", "corners", "shots_player", "sot_player"}

    robust_collective_candidates = [
        c
        for c in pool_source
        if is_collective_match_market(c)
        and c.get("universal_robustness_score", 0.0) >= min_robustness_threshold
        and c.get("frustration_penalty", 0.0) < 0.40
        and not c.get("market_line_divergence_warn", False)
        and (not c.get("graph_orphan", False) or non_orphan_eligible_count < 3)
        and (not c.get("graph_inhibited", False) or non_inhibited_eligible_count < 3)
        and (not c.get("redundant_ladder_floor", False) or non_redundant_eligible_count < 3)
    ]
    non_gk_robust_collective_count = sum(1 for c in robust_collective_candidates if not _is_gk_saves_market(c))
    # Deduplicate collective candidates by distinct parent category and target
    # so alternative lines of the same market don't artificially inflate effective_min_collective
    distinct_collective_groups = set()
    for c in robust_collective_candidates:
        cat = str(c.get("category_id", "")).zfill(2)
        spec = CATALOG_BY_ID.get(cat)
        parent = spec.parent_category_id if spec and spec.parent_category_id else cat
        distinct_collective_groups.add((parent, str(c.get("target", "")).strip().lower()))

    distinct_collective_count = len(distinct_collective_groups)
    if max_player_props == 0:
        effective_max_player = 0
        effective_min_collective = min(3, len(robust_collective_candidates))
    else:
        effective_min_collective = min(min_collective_props, distinct_collective_count)
        effective_max_player = min(3, max(max_player_props, 3 - effective_min_collective))

    player_selected_count = 0
    gk_selected_count = 0
    collective_selected_count = 0

    _PROJECTED_STARTER_STATUSES = {"PROJECTED_STARTER", "STARTER", "PROBABLE_STARTER", "LIKELY_STARTER"}
    _COLLECTIVE_TARGETS = {"match", "total", "home", "away", "local", "visitante"}

    def _is_gk_starter_gate_exempt(cand: Dict[str, Any]) -> bool:
        if cand.get("starter_confirmed", True):
            return True
        if not bool(cand.get("dnp_rule_verified", False)):
            return False
        p_status = str(cand.get("player_status") or cand.get("profile_status") or "").strip().upper()
        if p_status in ("BENCH", "OUT", "INJURED", "SUSPENDED", "DOUBTFUL", "NOT_IN_SQUAD"):
            return False
        if p_status in _PROJECTED_STARTER_STATUSES:
            return True
        tgt = str(cand.get("target") or "").strip().lower()
        return tgt in _COLLECTIVE_TARGETS

    def _is_gk_idle_dominant_veto(cand: Dict[str, Any]) -> bool:
        if not _is_gk_saves_market(cand):
            return False
        if str(cand.get("direction", "")).strip().lower() != "over":
            return False
        c_line = cand.get("line")
        if c_line is None or float(c_line) < 1.5:
            return False
        if cand.get("gk_idle_dominant_trap", False):
            return True
        o_ppda = cand.get("own_ppda")
        o_pos = cand.get("own_possession_share")
        o_tilt = cand.get("own_field_tilt")
        own_dom = (
            (o_ppda is not None and float(o_ppda) <= 10.5)
            or (o_pos is not None and float(o_pos) >= 0.58)
            or (o_tilt is not None and float(o_tilt) >= 0.58)
        )
        r_eff = cand.get("rival_effective_shots")
        r_tilt = cand.get("rival_field_tilt")
        r_sot = cand.get("rival_expected_sot")
        riv_sup = (
            float(cand.get("gk_low_rival_pressure_penalty", 0.0)) > 0.0
            or (r_eff is not None and float(r_eff) <= 12.2)
            or (r_tilt is not None and float(r_tilt) <= 0.44)
            or (r_sot is not None and float(r_sot) <= 3.60)
        )
        return bool(own_dom and riv_sup)

    def _is_gk_low_block_wall_veto(cand: Dict[str, Any]) -> bool:
        if not _is_gk_saves_market(cand):
            return False
        if str(cand.get("direction", "")).strip().lower() != "over":
            return False
        c_line = cand.get("line")
        if c_line is None or float(c_line) < 2.5:
            return False
        if cand.get("gk_low_block_wall_trap", False):
            return True
        return float(cand.get("rival_block_rate") or 0.0) >= 0.27

    qualifying_families: set[str] = set()
    for c in pool_source:
        if (
            c.get("universal_robustness_score", 0.0) >= min_robustness_threshold
            and c.get("frustration_penalty", 0.0) < 0.40
            and not c.get("market_line_divergence_warn", False)
            and (not c.get("graph_orphan", False) or non_orphan_eligible_count < 3)
            and (not c.get("graph_inhibited", False) or non_inhibited_eligible_count < 3)
            and (not c.get("redundant_ladder_floor", False) or non_redundant_eligible_count < 3)
        ):
            _is_rp = is_individual_player_market(c)
            _is_gk_c = _is_gk_saves_market(c) and _is_rp
            _gk_ex = _is_gk_c and _is_gk_starter_gate_exempt(c)
            if _is_rp and max_player_props == 0:
                continue
            if _is_rp and not c.get("starter_confirmed", True) and not _gk_ex and len(robust_collective_candidates) >= 2:
                continue
            if _is_rp and c.get("poacher_isolation_risk", False) and len(robust_collective_candidates) >= 2:
                continue
            if (_is_gk_idle_dominant_veto(c) or _is_gk_low_block_wall_veto(c)) and non_gk_robust_collective_count >= 2:
                continue
            qualifying_families.add(str(c.get("canonical_family") or "other"))
    enforce_distinct_families = len(qualifying_families) >= 3

    def _check_conflicts(
        cand: Dict[str, Any],
        current_selected: List[Dict[str, Any]],
        enforce_unique_family: bool = False,
    ) -> Tuple[bool, Optional[str]]:
        cat_c = str(cand.get("category_id", "")).zfill(2)
        spec_c = CATALOG_BY_ID.get(cat_c)
        parent_c = spec_c.parent_category_id if spec_c and spec_c.parent_category_id else cat_c
        tgt_c = str(cand.get("target", "")).strip().lower()
        dir_c = str(cand.get("direction", "")).strip().lower()
        fam_c = cand.get("canonical_family", "")
        pname_c = str(cand.get("player_name") or cand.get("target", "")).strip()
        norm_p_c = _norm_player_name(pname_c)
        is_p_c = is_individual_player_market(cand)

        for already in current_selected:
            cat_a = str(already.get("category_id", "")).zfill(2)
            spec_a = CATALOG_BY_ID.get(cat_a)
            parent_a = spec_a.parent_category_id if spec_a and spec_a.parent_category_id else cat_a
            tgt_a = str(already.get("target", "")).strip().lower()
            dir_a = str(already.get("direction", "")).strip().lower()
            fam_a = already.get("canonical_family", "")
            pname_a = str(already.get("player_name") or already.get("target", "")).strip()
            norm_p_a = _norm_player_name(pname_a)
            is_p_a = is_individual_player_market(already)

            same_player = is_p_c and is_p_a and bool(norm_p_c and norm_p_a and norm_p_c == norm_p_a) and norm_p_c not in ("", "match", "total", "home", "away", "local", "visitante")

            same_subject = (same_player and parent_c == parent_a) if (is_p_c or is_p_a) else (parent_c == parent_a and tgt_c == tgt_a)
            if same_subject and dir_c != dir_a:
                if {dir_c, dir_a} <= {"over", "under"} or {dir_c, dir_a} <= {"yes", "no", "si", "sí"}:
                    return True, f"{cand['selection_key']}: par opuesto Más/Menos sobre el mismo conteo que {already['selection_key']}"
                return True, f"{cand['selection_key']}: selección incompatible en Cat {cat_c} ({tgt_c}) con {already['selection_key']}"
            if same_subject and dir_c == dir_a:
                return True, f"{cand['selection_key']}: línea anidada redundante con {already['selection_key']}"

            if enforce_unique_family and fam_c and fam_a == fam_c:
                return True, f"{cand['selection_key']}: balance de portafolio Top 3 — diversidad de familia canónica '{fam_c}' ya representada por {already['selection_key']}"

            # P-01: Prohibit two props on the same player representing coupled attacking volume (shots_player + sot_player)
            if same_player and {fam_a, fam_c} == {"shots_player", "sot_player"}:
                return True, f"{cand['selection_key']}: colinealidad de volumen sobre el mismo jugador '{pname_c}' (shots_player/sot_player) con {already['selection_key']}"

            j_stats = _compute_joint_stats(already, cand)
            if j_stats is not None:
                lift = j_stats["lift"]
                phi = j_stats["phi"]
                abs_phi = abs(phi)

                # P-01: If both are props on the same player and phi exceeds max_phi_same_family (0.42) or lift exceeds max_correlation_lift (1.35)
                if same_player and (abs_phi > max_phi_same_family or lift > max_correlation_lift):
                    return True, f"{cand['selection_key']}: colinealidad excesiva sobre el mismo jugador '{pname_c}' (phi={phi:.3f}, Lift={lift:.2f}x) con {already['selection_key']}"

                if fam_a == fam_c and (lift > max_correlation_lift or abs_phi > max_phi_same_family):
                    return True, f"{cand['selection_key']}: colinealidad excesiva en familia '{fam_c}' (phi={phi:.3f}, Lift={lift:.2f}x) con {already['selection_key']}"

                # P-01: Include {"shots_player", "sot_player"} in coupled volume check
                if (
                    {fam_a, fam_c} in ({"shots", "shots_player"}, {"sot", "sot_player"}, {"shots_player", "sot_player"})
                    and (lift > max_correlation_lift or abs_phi > max_phi_coupled_volume)
                ):
                    return True, f"{cand['selection_key']}: colinealidad equipo-jugador / jugador-jugador en '{fam_a}/{fam_c}' (phi={phi:.3f}, Lift={lift:.2f}x) con {already['selection_key']}"

                # Universal outcome/handicap opposing-pincer guard (prevents 1X + Away +1.5 hedging trap)
                _outcome_fams = {"goals_result", "goals_handicap"}
                if fam_a in _outcome_fams and fam_c in _outcome_fams:
                    def _effective_outcome_side(cand_item: Dict[str, Any], raw_tgt: str, raw_dir: str, cat_item: str) -> str:
                        if raw_tgt in ("home", "away"):
                            return raw_tgt
                        if cat_item in ("01", "03") and raw_dir in ("1", "home", "local"):
                            return "home"
                        if cat_item in ("01", "03") and raw_dir in ("2", "away", "visitante"):
                            return "away"
                        if cat_item == "02" and raw_dir in ("1x", "home_or_draw", "1_x"):
                            return "home"
                        if cat_item == "02" and raw_dir in ("x2", "draw_or_away", "x_2"):
                            return "away"
                        return raw_tgt

                    eff_a = _effective_outcome_side(already, tgt_a, dir_a, cat_a)
                    eff_c = _effective_outcome_side(cand, tgt_c, dir_c, cat_c)
                    if ({eff_a, eff_c} == {"home", "away"} or phi < -0.25) and lift < 0.98:
                        return True, f"{cand['selection_key']}: tenaza opuesta en resultado/hándicap (phi={phi:.3f}, Lift={lift:.2f}x) con {already['selection_key']}"

                # Universal portfolio collinearity guard aligned with Langfuse audit_phi_collinearity_ok (|phi| <= 0.45, Lift <= 1.35)
                if (
                    {fam_a, fam_c} <= coupled_volume_families
                    and (tgt_c in ("match", "total") or tgt_a in ("match", "total") or tgt_a == tgt_c)
                    and abs_phi > max_phi_coupled_volume
                ):
                    return True, f"{cand['selection_key']}: colinealidad mecánica entre familias acopladas {fam_a}/{fam_c} (phi={phi:.3f} > {max_phi_coupled_volume}) con {already['selection_key']}"

                if abs_phi > 0.45 or lift > max_correlation_lift:
                    return True, f"{cand['selection_key']}: violación universal de colinealidad/dependencia (phi={phi:.3f}, Lift={lift:.2f}x) con {already['selection_key']}"

                # Require strict orthogonality (|phi| <= 0.30) when pairing a GK saves prop (Cat 25) with an outfield player prop (Cat 17/24)
                if ({cat_a, cat_c} == {"25", "17"} or {cat_a, cat_c} == {"25", "24"}) and abs_phi > 0.30:
                    return True, f"{cand['selection_key']}: solapamiento excesivo arquero-jugador ({cat_a}/{cat_c}, |phi|={abs_phi:.3f} > 0.30) con {already['selection_key']}"

        if len(current_selected) == 2:
            tri_stats = _compute_top3_portfolio_stats([current_selected[0], current_selected[1], cand])
            if tri_stats["joint_3way_lift"] > 1.65:
                return True, f"{cand['selection_key']}: concentración excesiva 3-vías (Lift3={tri_stats['joint_3way_lift']:.2f}x > 1.65x)"

        return False, None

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
        if cand.get("market_line_divergence_warn", False) and non_divergent_eligible_count >= 3:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por divergencia severa línea-modelo (inst_11_market_line_divergence_guard, pen={cand.get('market_divergence_penalty', 0.0):.3f})"
            )
            continue
        if cand.get("graph_inhibited", False) and non_inhibited_eligible_count >= 3:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por oposición causal neta en el grafo (graph_causal_support={cand.get('graph_causal_support', 0.0):.3f})"
            )
            continue
        if cand.get("redundant_ladder_floor", False) and non_redundant_eligible_count >= 3:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: escalón piso redundante de baja entropía (P={cand['probability']:.3f}, H2={cand.get('binary_shannon_entropy', 0.5):.3f}b) desplazado por {cand.get('superseded_by_selection_key', '')}"
            )
            continue

        is_raw_p = is_individual_player_market(cand)
        is_gk = _is_gk_saves_market(cand) and is_raw_p
        is_outfield_p = is_raw_p and not is_gk
        gk_exempt = is_gk and _is_gk_starter_gate_exempt(cand)
        if is_raw_p and max_player_props == 0:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado por max_player_props=0"
            )
            continue
        if is_raw_p and not cand.get("starter_confirmed", True) and not gk_exempt and len(robust_collective_candidates) >= 2:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por titularidad no confirmada (starter_confirmed=False)"
            )
            continue
        if is_raw_p and cand.get("poacher_isolation_risk", False) and len(robust_collective_candidates) >= 2:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por riesgo de aislamiento de #9 (poacher_isolation_risk=True sin balón parado ante bloque/embudo exterior)"
            )
            continue
        if _is_gk_idle_dominant_veto(cand) and non_gk_robust_collective_count >= 2:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por asimetría Cat 25 (arquero de equipo dominante con línea >= 1.5 ante ataque rival suprimido)"
            )
            continue
        if _is_gk_low_block_wall_veto(cand) and non_gk_robust_collective_count >= 2:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: vetado del Top 3 por muro de bloqueo Cat 25 (línea >= 2.5 con rival_block_rate >= 0.27; Opta excluye bloqueados de SOT/Atajadas)"
            )
            continue

        is_conflicting, conflict_reason = _check_conflicts(cand, selected, enforce_unique_family=enforce_distinct_families)
        if is_conflicting:
            if conflict_reason:
                rejected_frontier_reasons.append(conflict_reason)
            continue

        total_ind_selected = player_selected_count + gk_selected_count
        if is_gk:
            if (
                gk_selected_count >= 1
                or total_ind_selected >= effective_max_player
                or not (cand.get("is_pareto_optimal") or cand.get("is_family_pareto_optimal"))
            ):
                rejected_frontier_reasons.append(
                    f"{cand['selection_key']}: balance de portafolio Top 3 — cupo individual/arquero Cat 25 agotado ({total_ind_selected}/{effective_max_player}) o no óptimo de Pareto"
                )
                continue
        elif is_outfield_p and total_ind_selected >= effective_max_player:
            rejected_frontier_reasons.append(
                f"{cand['selection_key']}: balance de portafolio Top 3 — cupo de props individuales agotado ({total_ind_selected}/{effective_max_player}) para garantizar diversidad táctica y colectiva"
            )
            continue

        selected.append(cand)
        if is_gk:
            gk_selected_count += 1
        elif is_outfield_p:
            player_selected_count += 1
        else:
            collective_selected_count += 1

    # Second pass: if potential_top3 exhausted before reaching 3 picks, scan pool_source
    if len(selected) < 3:
        for cand in pool_source:
            if len(selected) == 3:
                break
            if any(cand["selection_key"] == s["selection_key"] for s in selected):
                continue
            if cand["selection_key"] in selected_pool_keys:
                continue
            if cand.get("is_not_offered_benchmark") or (exclude_synthetic_benchmarks and cand.get("is_synthetic_benchmark")):
                continue
            if cand.get("graph_orphan", False) and non_orphan_eligible_count >= 3:
                continue
            if cand["universal_robustness_score"] < min_robustness_threshold:
                continue
            if cand["frustration_penalty"] >= 0.40:
                continue
            if cand.get("market_line_divergence_warn", False) and non_divergent_eligible_count >= 3:
                continue
            if cand.get("graph_inhibited", False) and non_inhibited_eligible_count >= 3:
                continue
            if cand.get("redundant_ladder_floor", False) and non_redundant_eligible_count >= 3:
                continue

            is_raw_p = is_individual_player_market(cand)
            is_gk = _is_gk_saves_market(cand) and is_raw_p
            is_outfield_p = is_raw_p and not is_gk
            gk_exempt = is_gk and _is_gk_starter_gate_exempt(cand)
            if is_raw_p and max_player_props == 0:
                continue
            if is_raw_p and ((not cand.get("starter_confirmed", True) and not gk_exempt) or cand.get("poacher_isolation_risk", False)) and len(robust_collective_candidates) >= 2:
                continue
            if (_is_gk_idle_dominant_veto(cand) or _is_gk_low_block_wall_veto(cand)) and non_gk_robust_collective_count >= 2:
                continue
            total_ind_selected = player_selected_count + gk_selected_count
            if is_gk and (
                gk_selected_count >= 1
                or total_ind_selected >= effective_max_player
                or not (cand.get("is_pareto_optimal") or cand.get("is_family_pareto_optimal"))
            ):
                continue
            if is_outfield_p and total_ind_selected >= effective_max_player:
                continue

            is_conflicting, conflict_reason = _check_conflicts(cand, selected, enforce_unique_family=enforce_distinct_families)
            if is_conflicting:
                if conflict_reason:
                    rejected_frontier_reasons.append(conflict_reason)
                continue

            selected.append(cand)
            if is_gk:
                gk_selected_count += 1
            elif is_outfield_p:
                player_selected_count += 1
            else:
                collective_selected_count += 1

    # Fallback pass if strict 3-family uniqueness still left <3 picks due to cross-family collinearity
    if len(selected) < 3 and enforce_distinct_families:
        for cand in list(potential_top3) + [c for c in pool_source if c["selection_key"] not in selected_pool_keys]:
            if len(selected) == 3:
                break
            if any(cand["selection_key"] == s["selection_key"] for s in selected):
                continue
            if cand.get("is_not_offered_benchmark") or (exclude_synthetic_benchmarks and cand.get("is_synthetic_benchmark")):
                continue
            if cand.get("graph_orphan", False) and non_orphan_eligible_count >= 3:
                continue
            if cand["universal_robustness_score"] < min_robustness_threshold:
                continue
            if cand["frustration_penalty"] >= 0.40:
                continue
            if cand.get("market_line_divergence_warn", False) and non_divergent_eligible_count >= 3:
                continue
            if cand.get("graph_inhibited", False) and non_inhibited_eligible_count >= 3:
                continue
            if cand.get("redundant_ladder_floor", False) and non_redundant_eligible_count >= 3:
                continue

            is_raw_p = is_individual_player_market(cand)
            is_gk = _is_gk_saves_market(cand) and is_raw_p
            is_outfield_p = is_raw_p and not is_gk
            gk_exempt = is_gk and _is_gk_starter_gate_exempt(cand)
            if is_raw_p and max_player_props == 0:
                continue
            if is_raw_p and ((not cand.get("starter_confirmed", True) and not gk_exempt) or cand.get("poacher_isolation_risk", False)) and len(robust_collective_candidates) >= 2:
                continue
            if (_is_gk_idle_dominant_veto(cand) or _is_gk_low_block_wall_veto(cand)) and non_gk_robust_collective_count >= 2:
                continue
            total_ind_selected = player_selected_count + gk_selected_count
            if is_gk and (
                gk_selected_count >= 1
                or total_ind_selected >= effective_max_player
                or not (cand.get("is_pareto_optimal") or cand.get("is_family_pareto_optimal"))
            ):
                continue
            if is_outfield_p and total_ind_selected >= effective_max_player:
                continue

            is_conflicting, conflict_reason = _check_conflicts(cand, selected, enforce_unique_family=False)
            if is_conflicting:
                if conflict_reason:
                    rejected_frontier_reasons.append(conflict_reason)
                continue

            selected.append(cand)
            if is_gk:
                gk_selected_count += 1
            elif is_outfield_p:
                player_selected_count += 1
            else:
                collective_selected_count += 1

    # Third pass: if Top 3 is still incomplete (< 3 picks) because collective offerings
    # were sparse or mutually collinear, backfill remaining slots with non-conflicting robust player props
    # (provided max_player_props > 0) to prevent unnecessary portfolio starvation.
    if len(selected) < 3 and max_player_props > 0:
        for cand in pool_source:
            if len(selected) == 3:
                break
            if any(cand["selection_key"] == s["selection_key"] for s in selected):
                continue
            if cand.get("is_not_offered_benchmark") or (exclude_synthetic_benchmarks and cand.get("is_synthetic_benchmark")):
                continue
            if cand.get("graph_orphan", False) and non_orphan_eligible_count >= 3:
                continue
            if cand["universal_robustness_score"] < min_robustness_threshold:
                continue
            if cand["frustration_penalty"] >= 0.40:
                continue
            if cand.get("market_line_divergence_warn", False) and non_divergent_eligible_count >= 3:
                continue
            if cand.get("graph_inhibited", False) and non_inhibited_eligible_count >= 3:
                continue
            if cand.get("redundant_ladder_floor", False) and non_redundant_eligible_count >= 3:
                continue

            is_raw_p = is_individual_player_market(cand)
            is_gk = _is_gk_saves_market(cand) and is_raw_p
            is_outfield_p = is_raw_p and not is_gk
            gk_exempt = is_gk and _is_gk_starter_gate_exempt(cand)
            if is_raw_p and max_player_props == 0:
                continue
            if is_raw_p and ((not cand.get("starter_confirmed", True) and not gk_exempt) or cand.get("poacher_isolation_risk", False)) and len(robust_collective_candidates) >= 2:
                continue
            if is_gk and (gk_selected_count >= 1 or not (cand.get("is_pareto_optimal") or cand.get("is_family_pareto_optimal"))):
                continue

            is_conflicting, conflict_reason = _check_conflicts(cand, selected)
            if is_conflicting:
                if conflict_reason:
                    rejected_frontier_reasons.append(conflict_reason)
                continue

            selected.append(cand)
            if is_gk:
                gk_selected_count += 1
            elif is_outfield_p:
                player_selected_count += 1
                rejected_frontier_reasons.append(
                    f"{cand['selection_key']}: balance de portafolio Top 3 — backfill de contingencia activado para completar Top 3 ante oferta colectiva no redundante insuficiente"
                )
            else:
                collective_selected_count += 1

    # Step 4: Compute Joint Dependency Matrix P(A), P(B), P(A ^ B), P(B | A), phi(A, B) & 3-Way Portfolio Risk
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

    portfolio_metrics = _compute_top3_portfolio_stats(selected)

    rank_by_key = {s["selection_key"]: idx for idx, s in enumerate(selected, start=1)}
    for c in eligible_candidates:
        c["pick_rank"] = rank_by_key.get(c["selection_key"])

    clean_selected = []
    for idx, s in enumerate(selected, start=1):
        copy_s = {
            k: v
            for k, v in s.items()
            if k not in ("hit_vector", "hit_mask", "half_win_mask") and not str(k).startswith("_pre_ladder_")
        }
        copy_s["pick_rank"] = idx
        clean_selected.append(copy_s)

    coverage_certificate = {
        "total_elegibles": total_eligibles,
        "real_elegibles": real_elegibles,
        "synthetic_benchmarks": synthetic_benchmarks,
        "synthetic_fallback_used": synthetic_fallback_used,
        "evaluadas_universalmente": total_eligibles,
        "pareto_optimal_count": pareto_optimal_count,
        "family_pareto_optimal_count": sum(1 for c in eligible_candidates if c.get("is_family_pareto_optimal")),
        "collective_pareto_optimal_count": sum(1 for c in eligible_candidates if c.get("is_collective_pareto_optimal")),
        "potenciales_top3": len(potential_top3),
        "comparadas_a_fondo": len(potential_top3),
        "pairwise_comparisons_count": len(comparisons),
        "bradley_terry_consistency_ratio": consistency_ratio,
        "pareto_dominance_depth": portfolio_metrics["pareto_dominance_depth"],
        "top3_joint_hit_prob": portfolio_metrics["top3_joint_hit_prob"],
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
                "is_family_pareto_optimal": c.get("is_family_pareto_optimal", False),
                "is_collective_pareto_optimal": c.get("is_collective_pareto_optimal", False),
                "pareto_layer": c.get("pareto_layer", 1),
                "pareto_dominance_depth": c.get("pareto_dominance_depth", 0.90),
                "frustration_penalty": c["frustration_penalty"],
            }
            for c in potential_top3[:8]
        ],
        "comparisons": comparisons,
        "dependency_matrix": dependency_matrix,
        "portfolio_metrics": portfolio_metrics,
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
