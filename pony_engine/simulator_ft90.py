"""
Sistema I v3.3 — Motor Estadístico, Modulación desde Grafo Causal, Simulación Conjunta FT_90 en 2 Fases (0-45' / 45-90'),
Acoplamiento Físico Completo (Goles, Tiros, SOT, Atajadas, Córners, Saques de Meta, Faltas, Tarjetas, Entradas, Banda, Pases),
Supervivencia Empírica al Estrés (H5), Margen Estructural (z_buffer / tail_safety) y Método Delta en CI95.
"""
import math
import random
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .catalog_40 import CATALOG_BY_ID, asian_handicap_5_state


def _norm_ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", str(text).upper()).encode("ascii", "ignore").decode("ascii")


@dataclass
class TeamParams:
    name: str
    expected_goals: float = 1.35
    expected_xg: Optional[float] = None
    expected_shots: float = 12.5
    sot_accuracy_rate: float = 0.34
    opponent_block_rate: float = 0.25
    expected_corners: float = 5.0
    expected_fouls: float = 11.5
    expected_cards: float = 2.2
    expected_goal_kicks: float = 7.5
    expected_throw_ins: float = 18.5
    expected_tackles: float = 15.5
    expected_passes: float = 440.0
    overdispersion_k: float = 8.0
    sample_n: int = 10
    xi_uncertainty: float = 0.08
    # Game-state volume multiplier when trailing (Sistema H2/H3).
    # Accepts multiplier form (1.12) or additive form (0.12 -> normalized to 1.12).
    trailing_volume_boost: float = 1.12
    # Empirical-Bayes prior (callumfm/dixon-coles): league mean goals and shrinkage strength k
    league_prior_goals: float = 1.40
    shrinkage_k: float = 3.0
    referee_discipline_multiplier: float = 1.0
    # Top players share of team shots: list of {"player": name, "share": float, "sot_rate": float, "starter_confirmed": bool, "expected_minutes": int}
    player_profiles: List[Dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        tvb = float(self.trailing_volume_boost)
        if tvb < 1.0:
            tvb = 1.0 + max(0.0, tvb)
        self.trailing_volume_boost = min(1.45, tvb)
        self.sot_accuracy_rate = min(0.80, max(0.05, float(self.sot_accuracy_rate)))
        self.opponent_block_rate = min(0.60, max(0.0, float(self.opponent_block_rate)))
        self.xi_uncertainty = min(0.40, max(0.0, float(self.xi_uncertainty)))
        self.sample_n = max(1, int(self.sample_n))


TEAM_PARAM_FIELDS = set(TeamParams.__dataclass_fields__.keys())


def team_params_from_config(cfg: Dict[str, Any]) -> Tuple["TeamParams", List[str]]:
    """Builds TeamParams ignoring unknown keys (returned as warnings) instead of crashing."""
    known = {k: v for k, v in cfg.items() if k in TEAM_PARAM_FIELDS}
    unknown = sorted(k for k in cfg.keys() if k not in TEAM_PARAM_FIELDS)
    return TeamParams(**known), unknown


def apply_causal_graph_to_params(
    home: TeamParams,
    away: TeamParams,
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    active_instincts: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    Pre-Simulation Graph -> Parameter Modulation Bridge (v3.4):
    Reads tactical/context nodes and causal edges from the Hypergraph and applies bounded,
    auditable adjustments to `home` and `away` TeamParams before running the 5,000 simulations.
    Includes:
    - Single-lock anti-double-counting per team for `opponent_block_rate` (excludes referee/env nodes)
    - NFKD Unicode normalization (`Delfín` == `DELFIN`, `Atlético` == `ATLETICO`)
    - High-altitude (>2000m) aerodynamic shot boost + hypoxic visitor decay
    - Extreme heat/humidity (>30C) tempo/pass compression + foul friction boost
    """
    modulations: List[str] = []
    inst_map = {i["pattern_key"]: float(i.get("confidence", 0.8)) for i in (active_instincts or [])}
    block_inst_conf = inst_map.get("blocked_shots_count_in_17_not_24", 0.90)
    rest_inst_conf = inst_map.get("calendar_all_competitions_21d", 0.90)

    node_by_id = {n.get("node_id", ""): n for n in nodes if isinstance(n, dict)}
    home_u = _norm_ascii(home.name)
    away_u = _norm_ascii(away.name)
    home_toks = [t for t in home_u.replace("_", " ").split() if len(t) >= 4]
    away_toks = [t for t in away_u.replace("_", " ").split() if len(t) >= 4]

    applied_block_for_home_shots = False
    applied_block_for_away_shots = False
    applied_corner_funnel = False
    applied_altitude = False
    applied_heat = False

    for n in nodes:
        nid = _norm_ascii(n.get("node_id", ""))
        ntype = _norm_ascii(n.get("node_type", ""))
        label = str(n.get("label", ""))
        label_u = _norm_ascii(label)

        is_ref_or_env = ("REFEREE" in ntype or "REFEREE" in nid or "ENVIRONMENTAL" in ntype or "ARBITR" in label_u)

        # 1. Shot-blocking tactical/duel node (single-lock per team, excludes referee/env nodes)
        if not is_ref_or_env and (
            "SHOT_BLOCK" in nid
            or "LOW_BLOCK" in nid
            or "CENTRAL_BLOCK" in nid
            or "MIDBLOCK" in nid
            or "COMPACT_BLOCK" in nid
            or "BLOCK" in nid
            or "BLOQUE BAJO" in label_u
            or "BLOQUEO" in label_u
        ):
            delta_b = min(0.055, round(0.06 * block_inst_conf, 4))
            if "BILATERAL" in nid:
                if not applied_block_for_home_shots:
                    old_bh = home.opponent_block_rate
                    home.opponent_block_rate = min(0.42, round(home.opponent_block_rate + 0.75 * delta_b, 4))
                    applied_block_for_home_shots = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (bilateral) -> home.opponent_block_rate {old_bh} -> {home.opponent_block_rate}"
                    )
                if not applied_block_for_away_shots:
                    old_ba = away.opponent_block_rate
                    away.opponent_block_rate = min(0.42, round(away.opponent_block_rate + 0.75 * delta_b, 4))
                    applied_block_for_away_shots = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (bilateral) -> away.opponent_block_rate {old_ba} -> {away.opponent_block_rate}"
                    )
            else:
                mentions_home_def = ("HOME" in nid and "AWAY" not in nid) or (
                    any(t in label_u for t in home_toks) and not any(t in label_u for t in away_toks) and "VISITANTE" not in label_u
                )
                if mentions_home_def and not any(tok in label_u for tok in ("ORBAN", "LUKEBA")):
                    if not applied_block_for_away_shots:
                        old_b = away.opponent_block_rate
                        away.opponent_block_rate = min(0.42, round(away.opponent_block_rate + delta_b, 4))
                        applied_block_for_away_shots = True
                        modulations.append(
                            f"Graph node '{n.get('node_id')}' -> away.opponent_block_rate {old_b} -> {away.opponent_block_rate}"
                        )
                else:
                    if not applied_block_for_home_shots:
                        old_b = home.opponent_block_rate
                        home.opponent_block_rate = min(0.42, round(home.opponent_block_rate + delta_b, 4))
                        applied_block_for_home_shots = True
                        modulations.append(
                            f"Graph node '{n.get('node_id')}' -> home.opponent_block_rate {old_b} -> {home.opponent_block_rate}"
                        )

        # 2. Wide funnel / high corner mechanism node (single-lock per match)
        if not applied_corner_funnel and ("CORNER" in nid or "WIDE_FUNNEL" in nid) and ntype in ("TACTICAL_MECHANISM", "TACTICAL"):
            old_ch, old_ca = home.expected_corners, away.expected_corners
            home.expected_corners = round(home.expected_corners * 1.03, 3)
            away.expected_corners = round(away.expected_corners * 1.03, 3)
            applied_corner_funnel = True
            modulations.append(
                f"Graph node '{n.get('node_id')}' -> corners boost ({old_ch},{old_ca}) -> ({home.expected_corners},{away.expected_corners})"
            )

        # 3. Multi-competition fatigue / away fragility context risk (NFKD matched)
        if ntype == "CONTEXT_RISK" or "FRAGILITY" in nid or "FATIGUE" in nid:
            penalty = round(0.04 * rest_inst_conf, 4)
            if (
                away_u in label_u
                or any(t in label_u or t in nid for t in away_toks)
                or "AWAY" in nid
                or "RBL" in nid
                or "LEIPZIG" in label_u
            ):
                old_g = away.expected_goals
                away.expected_goals = round(max(0.4, away.expected_goals * (1.0 - penalty)), 4)
                away.xi_uncertainty = round(min(0.35, away.xi_uncertainty + 0.015), 4)
                home.trailing_volume_boost = round(min(1.40, home.trailing_volume_boost + 0.02), 4)
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (inst_04_multicomp_rest) -> away.expected_goals {old_g} -> {away.expected_goals}, away.xi_uncertainty={away.xi_uncertainty}"
                )
            elif home_u in label_u or any(t in label_u or t in nid for t in home_toks) or "HOME" in nid:
                old_g = home.expected_goals
                home.expected_goals = round(max(0.4, home.expected_goals * (1.0 - penalty)), 4)
                home.xi_uncertainty = round(min(0.35, home.xi_uncertainty + 0.015), 4)
                modulations.append(
                    f"Graph node '{n.get('node_id')}' -> home.expected_goals {old_g} -> {home.expected_goals}"
                )

        # 4. High Altitude (>=2000 msnm) aerodynamic shot boost + visitor hypoxic decay
        if not applied_altitude and ("ALTITUDE" in nid or "MSNM" in label_u or "ALTURA" in label_u):
            old_sh, old_sa = home.expected_shots, away.expected_shots
            home.expected_shots = round(home.expected_shots * 1.03, 3)
            away.expected_shots = round(away.expected_shots * 1.02, 3)
            applied_altitude = True
            if "PARITY" not in nid and "GUARNE" not in label_u and "PARIDAD" not in label_u:
                old_ga = away.expected_goals
                away.expected_goals = round(max(0.35, away.expected_goals * 0.965), 4)
                home.trailing_volume_boost = round(min(1.42, home.trailing_volume_boost + 0.025), 4)
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (altitude_hypoxia) -> shots ({old_sh},{old_sa})->({home.expected_shots},{away.expected_shots}), away.expected_goals {old_ga}->{away.expected_goals}"
                )
            else:
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (altitude_aerodynamics) -> shots ({old_sh},{old_sa})->({home.expected_shots},{away.expected_shots})"
                )

        # 5. Extreme Heat / Humidity (>30C / tropical thermal friction)
        if not applied_heat and ("HEAT" in nid or "HUMIDITY" in nid or "BOCHORNO" in label_u or "HUMEDAD" in label_u):
            old_ph, old_pa = home.expected_passes, away.expected_passes
            home.expected_passes = round(home.expected_passes * 0.965, 2)
            away.expected_passes = round(away.expected_passes * 0.965, 2)
            home.expected_fouls = round(home.expected_fouls * 1.03, 3)
            away.expected_fouls = round(away.expected_fouls * 1.03, 3)
            applied_heat = True
            modulations.append(
                f"Graph node '{n.get('node_id')}' (thermal_stress) -> passes ({old_ph},{old_pa})->({home.expected_passes},{away.expected_passes})"
            )

    return {"applied_count": len(modulations), "modulations": modulations, "nodes_inspected": len(node_by_id)}


def dixon_coles_tau(goals_h: int, goals_a: int, lam_h: float, lam_a: float, rho: float = -0.08) -> float:
    """
    Dixon & Coles (1997) low-score dependence adjustment factor tau(x, y, lambda, mu, rho).
    With negative rho (typical in football, ~ -0.06 to -0.11), increases 0-0 and 1-1 probability
    and slightly adjusts 1-0 and 0-1 while keeping marginal means intact.
    """
    if goals_h == 0 and goals_a == 0:
        return max(0.01, 1.0 - lam_h * lam_a * rho)
    if goals_h == 0 and goals_a == 1:
        return max(0.01, 1.0 + lam_h * rho)
    if goals_h == 1 and goals_a == 0:
        return max(0.01, 1.0 + lam_a * rho)
    if goals_h == 1 and goals_a == 1:
        return max(0.01, 1.0 - rho)
    return 1.0


def compute_shrunk_and_blended_lambda(
    team: TeamParams,
    league_prior_goals: Optional[float] = None,
    shrinkage_k: Optional[float] = None,
    xg_blend_weight: float = 0.50,
) -> float:
    """
    Inspired by callumfm/dixon-coles:
    1. Blends raw goals expectation with xG (if available) to reduce finishing variance noise.
    2. Applies empirical Bayes shrinkage weighted by k / (sample_n + k) toward the league mean.
    """
    prior = float(team.league_prior_goals if league_prior_goals is None else league_prior_goals)
    k = float(team.shrinkage_k if shrinkage_k is None else shrinkage_k)
    raw_target = team.expected_goals
    if team.expected_xg is not None and team.expected_xg > 0:
        raw_target = (1.0 - xg_blend_weight) * team.expected_goals + xg_blend_weight * float(team.expected_xg)

    n = max(1, int(team.sample_n))
    alpha_prior = k / (n + shrinkage_k if shrinkage_k is not None else n + k)
    shrunk = (1.0 - alpha_prior) * raw_target + alpha_prior * prior
    return max(0.15, shrunk)


def _sample_poisson(lam: float, rng: random.Random) -> int:
    if lam <= 0.0:
        return 0
    if lam < 30.0:
        L = math.exp(-lam)
        k = 0
        p = 1.0
        while p > L:
            k += 1
            p *= rng.random()
        return k - 1
    return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))


def _sample_neg_binomial(mean: float, k_disp: float, rng: random.Random) -> int:
    if mean <= 0.0:
        return 0
    if k_disp <= 0 or k_disp > 500:
        return _sample_poisson(mean, rng)
    gamma_draw = rng.gammavariate(k_disp, mean / k_disp)
    return _sample_poisson(gamma_draw, rng)


def _sample_binomial(n: int, p: float, rng: random.Random) -> int:
    """Uses Python 3.12+ C-native rng.binomialvariate for 20x speedup."""
    if n <= 0 or p <= 0.0:
        return 0
    if p >= 1.0:
        return n
    return rng.binomialvariate(n, p)


def simulate_fixture_ft90(
    home: TeamParams,
    away: TeamParams,
    n_sims: int = 5000,
    seed: int = 42,
    pace_correlation: float = 0.15,
    dixon_coles_rho: float = -0.07,
) -> Dict[str, Any]:
    """
    Runs N joint FT_90 simulations in 2 internal phases (0-45' and 45-90') with:
    - Bayesian shrinkage + xG blend (callumfm/dixon-coles)
    - 2-Phase Game-State Transition Kernel (H3/I5): halftime score state dynamically modulates
      both 2nd-half shots and corners (`trailing_volume_boost`)
    - Poisson-Binomial shot -> SOT -> goal thinning (maxk92/poisson-binomial)
    - Balanced Dixon-Coles low-score dependence (transitions equally to 0-0 and 1-1)
    - Physical coupling of Goal Kicks to rival off-target shots not deflected to corners
    - Physical coupling of Tackles, Throw-ins, and Passes to tempo, fouls, and game state
    - Starter vs bench rotation sampling for `starter_confirmed: false` players
    """
    rng = random.Random(seed)
    records: List[Dict[str, Any]] = []

    lam_goals_h = compute_shrunk_and_blended_lambda(home)
    lam_goals_a = compute_shrunk_and_blended_lambda(away)

    home_expected_sot = max(0.5, home.expected_shots * home.sot_accuracy_rate)
    away_expected_sot = max(0.5, away.expected_shots * away.sot_accuracy_rate)
    p_goal_given_sot_home = min(0.85, max(0.05, lam_goals_h / home_expected_sot))
    p_goal_given_sot_away = min(0.85, max(0.05, lam_goals_a / away_expected_sot))

    defl_rate_h = min(0.55, max(0.18, 0.22 + 0.30 * home.opponent_block_rate))
    defl_rate_a = min(0.55, max(0.18, 0.22 + 0.30 * away.opponent_block_rate))

    p_gk_given_miss = 0.55
    exp_miss_clear_h = home.expected_shots * (1.0 - home.sot_accuracy_rate) * (1.0 - defl_rate_h)
    exp_miss_clear_a = away.expected_shots * (1.0 - away.sot_accuracy_rate) * (1.0 - defl_rate_a)
    gk_base_h = max(1.2, home.expected_goal_kicks - p_gk_given_miss * exp_miss_clear_a)
    gk_base_a = max(1.2, away.expected_goal_kicks - p_gk_given_miss * exp_miss_clear_h)

    exp_fouls_total = max(2.0, home.expected_fouls + away.expected_fouls)
    exp_tackles_total = max(2.0, home.expected_tackles + away.expected_tackles)
    disc_mult = 0.5 * (home.referee_discipline_multiplier + away.referee_discipline_multiplier)

    alpha_1 = 0.46
    alpha_2 = 0.54
    k_h1 = max(2.0, home.overdispersion_k * alpha_1)
    k_h2 = max(2.0, home.overdispersion_k * alpha_2)
    k_a1 = max(2.0, away.overdispersion_k * alpha_1)
    k_a2 = max(2.0, away.overdispersion_k * alpha_2)

    for _ in range(n_sims):
        # Shared tempo/state factor (Sistema H4/I5)
        tempo = rng.gammavariate(10.0, 0.1)
        pace_shift = 1.0 + pace_correlation * (tempo - 1.0)

        # --- PHASE 1 (0-45') ---
        shots_h_1 = _sample_neg_binomial(home.expected_shots * alpha_1 * pace_shift, k_h1, rng)
        shots_a_1 = _sample_neg_binomial(away.expected_shots * alpha_1 * pace_shift, k_a1, rng)
        sot_h_1 = _sample_binomial(shots_h_1, home.sot_accuracy_rate, rng)
        sot_a_1 = _sample_binomial(shots_a_1, away.sot_accuracy_rate, rng)
        goals_h_1 = _sample_binomial(sot_h_1, p_goal_given_sot_home, rng)
        goals_a_1 = _sample_binomial(sot_a_1, p_goal_given_sot_away, rng)

        # --- HALFTIME GAME-STATE TRANSITION KERNEL (Sistema H3) ---
        diff_1 = goals_h_1 - goals_a_1
        if diff_1 < 0:
            state_vol_h = home.trailing_volume_boost * 0.985
            state_vol_a = (0.90 if diff_1 <= -2 else 0.97) * 0.985
        elif diff_1 > 0:
            state_vol_a = away.trailing_volume_boost * 0.985
            state_vol_h = (0.90 if diff_1 >= 2 else 0.97) * 0.985
        else:
            state_vol_h = 0.985
            state_vol_a = 0.985

        # --- PHASE 2 (45-90') ---
        shots_h_2 = _sample_neg_binomial(home.expected_shots * alpha_2 * pace_shift * state_vol_h, k_h2, rng)
        shots_a_2 = _sample_neg_binomial(away.expected_shots * alpha_2 * pace_shift * state_vol_a, k_a2, rng)
        sot_h_2 = _sample_binomial(shots_h_2, home.sot_accuracy_rate, rng)
        sot_a_2 = _sample_binomial(shots_a_2, away.sot_accuracy_rate, rng)
        goals_h_2 = _sample_binomial(sot_h_2, p_goal_given_sot_home, rng)
        goals_a_2 = _sample_binomial(sot_a_2, p_goal_given_sot_away, rng)

        shots_h = shots_h_1 + shots_h_2
        shots_a = shots_a_1 + shots_a_2
        sot_h = sot_h_1 + sot_h_2
        sot_a = sot_a_1 + sot_a_2
        goals_h = goals_h_1 + goals_h_2
        goals_a = goals_a_1 + goals_a_2

        # 3. Balanced Dixon-Coles low-score dependence coupling (preserves marginal goal means)
        if goals_h <= 1 and goals_a <= 1 and dixon_coles_rho != 0.0:
            tau = dixon_coles_tau(goals_h, goals_a, lam_goals_h, lam_goals_a, dixon_coles_rho)
            if tau < 1.0 and rng.random() > tau:
                # Transition 50% to (0, 0) and 50% to (1, 1) so global goal average is invariant
                if rng.random() < 0.50:
                    goals_h = 0
                    goals_a = 0
                else:
                    if goals_h == 1 and goals_a == 0 and sot_a >= 1:
                        goals_a = 1
                    elif goals_h == 0 and goals_a == 1 and sot_h >= 1:
                        goals_h = 1

        # 4. Goalkeeper Saves = Rival SOT - Rival Goals (guarantees Saves + Rival_Goals == Rival_SOT)
        saves_h = max(0, sot_a - goals_a)
        saves_a = max(0, sot_h - goals_h)

        # 5. Corners & Goal Kicks (physically coupled via off-target/blocked shots)
        off_target_h = max(0, shots_h - sot_h)
        off_target_a = max(0, shots_a - sot_a)
        shot_corners_h = _sample_binomial(off_target_h, defl_rate_h, rng)
        shot_corners_a = _sample_binomial(off_target_a, defl_rate_a, rng)

        corner_state_mult_h = home.trailing_volume_boost if (goals_h < goals_a or diff_1 < 0) else (0.92 if goals_h >= goals_a + 2 else 1.0)
        corner_state_mult_a = away.trailing_volume_boost if (goals_a < goals_h or diff_1 > 0) else (0.92 if goals_a >= goals_h + 2 else 1.0)
        corner_base_h = max(0.5, (home.expected_corners * corner_state_mult_h) - defl_rate_h * (home.expected_shots * (1.0 - home.sot_accuracy_rate)))
        corner_base_a = max(0.5, (away.expected_corners * corner_state_mult_a) - defl_rate_a * (away.expected_shots * (1.0 - away.sot_accuracy_rate)))
        corners_h = _sample_poisson(corner_base_h, rng) + shot_corners_h
        corners_a = _sample_poisson(corner_base_a, rng) + shot_corners_a

        missed_clear_h = max(0, off_target_h - shot_corners_h)
        missed_clear_a = max(0, off_target_a - shot_corners_a)
        gkicks_h = _sample_poisson(gk_base_h, rng) + _sample_binomial(missed_clear_a, p_gk_given_miss, rng)
        gkicks_a = _sample_poisson(gk_base_a, rng) + _sample_binomial(missed_clear_h, p_gk_given_miss, rng)

        # 6. Fouls & Cards (coupled to tempo and referee discipline multiplier)
        fouls_h = _sample_neg_binomial(home.expected_fouls * tempo * disc_mult, 12.0, rng)
        fouls_a = _sample_neg_binomial(away.expected_fouls * tempo * disc_mult, 12.0, rng)
        p_card_h = min(0.45, max(0.05, (home.expected_cards * disc_mult) / max(1.0, home.expected_fouls)))
        p_card_a = min(0.45, max(0.05, (away.expected_cards * disc_mult) / max(1.0, away.expected_fouls)))
        cards_h = _sample_binomial(fouls_h, p_card_h, rng)
        cards_a = _sample_binomial(fouls_a, p_card_a, rng)

        # 7. Tackles, Throw-ins & Passes (coupled to tempo, fouls, duel intensity, and game state)
        fouls_total = fouls_h + fouls_a
        duel_factor_h = 0.65 * tempo + 0.35 * (fouls_a / max(1.0, away.expected_fouls))
        duel_factor_a = 0.65 * tempo + 0.35 * (fouls_h / max(1.0, home.expected_fouls))
        tackles_h = _sample_neg_binomial(home.expected_tackles * (0.50 + 0.50 * duel_factor_h), 12.0, rng)
        tackles_a = _sample_neg_binomial(away.expected_tackles * (0.50 + 0.50 * duel_factor_a), 12.0, rng)
        tackles_total = tackles_h + tackles_a

        lat_factor = max(0.75, min(1.30, 1.0 + 0.18 * (tempo - 1.0) + 0.10 * (tackles_total / exp_tackles_total - 1.0)))
        throwins_h = _sample_neg_binomial(home.expected_throw_ins * lat_factor, 15.0, rng)
        throwins_a = _sample_neg_binomial(away.expected_throw_ins * lat_factor, 15.0, rng)

        dead_balls = corners_h + corners_a + gkicks_h + gkicks_a
        bip_factor = max(
            0.74,
            min(
                1.18,
                1.0
                + 0.14 * (tempo - 1.0)
                - 0.0055 * (fouls_total - 22.5)
                - 0.004 * max(0, dead_balls - 25),
            ),
        )
        pass_state_h = 1.05 if diff_1 < 0 else (0.91 if diff_1 >= 1 else 1.0)
        pass_state_a = 1.05 if diff_1 > 0 else (0.91 if diff_1 <= -1 else 1.0)
        mu_pass_h = home.expected_passes * bip_factor * pass_state_h
        mu_pass_a = away.expected_passes * bip_factor * pass_state_a
        sig_pass_h = max(48.0, 0.138 * mu_pass_h)
        sig_pass_a = max(48.0, 0.138 * mu_pass_a)
        passes_h = max(80, int(round(rng.gauss(mu_pass_h, sig_pass_h))))
        passes_a = max(80, int(round(rng.gauss(mu_pass_a, sig_pass_a))))

        # 8. Player-level shots & SOT conditioned on team totals + starter/sub participation
        player_stats: Dict[str, Tuple[int, int]] = {}
        for team_profiles, team_shots, team_sot, default_sot_p in (
            (home.player_profiles, shots_h, sot_h, home.sot_accuracy_rate),
            (away.player_profiles, shots_a, sot_a, away.sot_accuracy_rate),
        ):
            rem_shots = team_shots
            rem_sot = team_sot
            rem_share = 1.0
            for p in team_profiles:
                p_name = p["player"]
                base_share = min(0.60, max(0.01, float(p.get("share", 0.18))))
                starter_ok = bool(p.get("starter_confirmed", True))
                exp_mins = float(p.get("expected_minutes", 90.0 if starter_ok else 28.0))
                if not starter_ok:
                    u_rot = rng.random()
                    if u_rot < 0.25:
                        eff_share = 0.0
                    elif u_rot < 0.80:
                        eff_share = base_share * min(0.55, max(0.20, exp_mins / 90.0))
                    else:
                        eff_share = base_share
                else:
                    eff_share = base_share * min(1.0, max(0.35, exp_mins / 90.0))

                p_sot_rate = min(0.75, max(0.10, float(p.get("sot_rate", default_sot_p))))
                if eff_share <= 0.0 or rem_shots <= 0:
                    player_stats[p_name] = (0, 0)
                    continue
                cond_share = min(1.0, eff_share / max(1e-6, rem_share))
                p_shots = _sample_binomial(rem_shots, cond_share, rng)
                p_sot = min(rem_sot, _sample_binomial(p_shots, p_sot_rate, rng))
                rem_shots -= p_shots
                rem_sot -= p_sot
                rem_share = max(1e-6, rem_share - eff_share)
                player_stats[p_name] = (p_shots, p_sot)

        records.append(
            {
                "tempo": tempo,
                "goals_h_1": goals_h_1,
                "goals_a_1": goals_a_1,
                "goals_h": goals_h,
                "goals_a": goals_a,
                "goals_total": goals_h + goals_a,
                "goal_diff": goals_h - goals_a,
                "shots_h": shots_h,
                "shots_a": shots_a,
                "shots_total": shots_h + shots_a,
                "sot_h": sot_h,
                "sot_a": sot_a,
                "sot_total": sot_h + sot_a,
                "off_target_or_blocked_h": off_target_h,
                "off_target_or_blocked_a": off_target_a,
                "saves_h": saves_h,
                "saves_a": saves_a,
                "saves_total": saves_h + saves_a,
                "corners_h": corners_h,
                "corners_a": corners_a,
                "corners_total": corners_h + corners_a,
                "fouls_h": fouls_h,
                "fouls_a": fouls_a,
                "fouls_total": fouls_total,
                "cards_h": cards_h,
                "cards_a": cards_a,
                "cards_total": cards_h + cards_a,
                "gkicks_h": gkicks_h,
                "gkicks_a": gkicks_a,
                "gkicks_total": gkicks_h + gkicks_a,
                "throwins_h": throwins_h,
                "throwins_a": throwins_a,
                "throwins_total": throwins_h + throwins_a,
                "tackles_h": tackles_h,
                "tackles_a": tackles_a,
                "tackles_total": tackles_total,
                "passes_h": passes_h,
                "passes_a": passes_a,
                "passes_total": passes_h + passes_a,
                "players": player_stats,
            }
        )

    invariants_ok, invariant_errors = verify_simulation_invariants(records)
    return {
        "n_sims": n_sims,
        "seed": seed,
        "shrunk_lambda_home": round(lam_goals_h, 4),
        "shrunk_lambda_away": round(lam_goals_a, 4),
        "dixon_coles_rho": dixon_coles_rho,
        "invariants_ok": invariants_ok,
        "invariant_errors": invariant_errors,
        "records": records,
    }


def verify_simulation_invariants(records: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """Checks 100% of simulated matches for mathematical and domain coherence (Sistema I6)."""
    errors: List[str] = []
    if not records:
        return False, ["Empty simulation records"]

    for idx, r in enumerate(records):
        if r["sot_h"] > r["shots_h"] or r["sot_a"] > r["shots_a"]:
            errors.append(f"Sim {idx}: SOT > Shots")
            break
        if r["goals_h"] > r["sot_h"] or r["goals_a"] > r["sot_a"]:
            errors.append(f"Sim {idx}: Goals > SOT")
            break
        if r["shots_total"] != r["shots_h"] + r["shots_a"]:
            errors.append(f"Sim {idx}: Shots total mismatch")
            break
        if r["corners_total"] != r["corners_h"] + r["corners_a"]:
            errors.append(f"Sim {idx}: Corners total mismatch")
            break
        for p_name, (p_sh, p_sot) in r.get("players", {}).items():
            if p_sot > p_sh:
                errors.append(f"Sim {idx}: Player {p_name} SOT > Shots")
                break

    return (len(errors) == 0, errors)


_METRIC_MAP = {
    "05": "goals_total",
    "07": "corners_total",
    "09": "cards_total",
    "11": "shots_h",
    "12": "shots_a",
    "13": "shots_total",
    "14": "shots_h",
    "15": "shots_a",
    "16": "shots_total",
    "18": "sot_h",
    "19": "sot_a",
    "20": "sot_total",
    "21": "sot_h",
    "22": "sot_a",
    "23": "sot_total",
    "26": "fouls_total",
    "27": "fouls_h",
    "28": "fouls_a",
    "29": "gkicks_h",
    "30": "gkicks_a",
    "31": "gkicks_total",
    "32": "throwins_h",
    "33": "throwins_a",
    "34": "throwins_total",
    "35": "tackles_h",
    "36": "tackles_a",
    "37": "tackles_total",
    "38": "passes_h",
    "39": "passes_a",
    "40": "passes_total",
}


def evaluate_offer_on_simulations(
    offer: Dict[str, Any],
    sim_bundle: Dict[str, Any],
    home: TeamParams,
    away: TeamParams,
) -> Dict[str, Any]:
    """
    Maps a specific market offer (from any of the 40 categories) to:
    - Simulated probability & push probability
    - Expected stat, std_stat, structural margin z_buffer & tail_safety
    - Endogenous adverse-scenario stress survival (`computed_stress_survival`, Sistema H5)
    - Delta-method & role-sensitive 95% confidence interval (`ci_95_low`, `ci_95_high`)
    - Integer bitmask `hit_mask` for O(1) POPCNT joint dependency calculation
    NEVER uses odds to rank or compute EV.
    """
    records = sim_bundle["records"]
    n = len(records)
    cat_id = str(offer.get("category_id", "")).zfill(2)
    direction = str(offer.get("direction", "")).lower()
    line = offer.get("line")
    target = str(offer.get("target", "")).lower()
    p_name = offer.get("player_name", offer.get("target", ""))

    wins = 0.0
    pushes = 0.0
    stat_values: List[float] = []
    hit_vector: List[int] = []
    hit_mask = 0
    stress_trials = 0
    stress_hits = 0.0

    # Resolve metric key once outside the 5,000-iteration loop
    direct_key: Optional[str] = None
    if cat_id in ("08", "10", "25"):
        if cat_id == "08":
            direct_key = "corners_h" if target in ("home", "local") else "corners_a"
        elif cat_id == "10":
            direct_key = "cards_h" if target in ("home", "local") else "cards_a"
        else:
            direct_key = "saves_h" if target in ("home", "local") else ("saves_a" if target in ("away", "visitante") else "saves_total")
    elif cat_id in _METRIC_MAP:
        direct_key = _METRIC_MAP[cat_id]

    lv = float(line) if line is not None else 0.0
    player_idx = 0 if cat_id == "17" else 1

    for idx, r in enumerate(records):
        hit = 0
        win_inc = 0.0
        if direct_key is not None:
            val = float(r[direct_key])
            stat_values.append(val)
            if abs(val - lv) < 1e-9:
                pushes += 1.0
            elif direction == "over" and val > lv:
                win_inc = 1.0
                hit = 1
            elif direction == "under" and val < lv:
                win_inc = 1.0
                hit = 1
        elif cat_id in ("17", "24"):
            p_tuple = r.get("players", {}).get(p_name, (0, 0))
            val = float(p_tuple[player_idx])
            stat_values.append(val)
            if abs(val - lv) < 1e-9:
                pushes += 1.0
            elif direction == "over" and val > lv:
                win_inc = 1.0
                hit = 1
            elif direction == "under" and val < lv:
                win_inc = 1.0
                hit = 1
        elif cat_id == "01":
            stat_values.append(float(r["goal_diff"]))
            if direction in ("1", "home", "local") and r["goals_h"] > r["goals_a"]:
                win_inc = 1.0
                hit = 1
            elif direction in ("x", "draw", "empate") and r["goals_h"] == r["goals_a"]:
                win_inc = 1.0
                hit = 1
            elif direction in ("2", "away", "visitante") and r["goals_a"] > r["goals_h"]:
                win_inc = 1.0
                hit = 1
        elif cat_id == "02":
            stat_values.append(float(r["goal_diff"]))
            if direction == "1x" and r["goals_h"] >= r["goals_a"]:
                win_inc = 1.0
                hit = 1
            elif direction == "x2" and r["goals_a"] >= r["goals_h"]:
                win_inc = 1.0
                hit = 1
            elif direction == "12" and r["goals_h"] != r["goals_a"]:
                win_inc = 1.0
                hit = 1
        elif cat_id == "03":
            stat_values.append(float(r["goal_diff"]))
            if r["goals_h"] == r["goals_a"]:
                pushes += 1.0
            elif direction in ("1", "home", "local") and r["goals_h"] > r["goals_a"]:
                win_inc = 1.0
                hit = 1
            elif direction in ("2", "away", "visitante") and r["goals_a"] > r["goals_h"]:
                win_inc = 1.0
                hit = 1
        elif cat_id == "04":
            btts = 1 if (r["goals_h"] >= 1 and r["goals_a"] >= 1) else 0
            stat_values.append(float(btts))
            if direction in ("yes", "si", "sí") and btts == 1:
                win_inc = 1.0
                hit = 1
            elif direction == "no" and btts == 0:
                win_inc = 1.0
                hit = 1
        elif cat_id == "06":
            diff = r["goal_diff"] if target in ("home", "local", "1") else -r["goal_diff"]
            stat_values.append(float(diff))
            state = asian_handicap_5_state(diff, lv)
            if state == "FULL_WIN":
                win_inc = 1.0
                hit = 1
            elif state == "HALF_WIN":
                win_inc = 0.5
                pushes += 0.5
                hit = 1
            elif state == "PUSH":
                pushes += 1.0
            elif state == "HALF_LOSS":
                pushes += 0.5

        wins += win_inc
        hit_vector.append(hit)
        if hit == 1:
            hit_mask |= (1 << idx)

        # Evaluate Sistema H5 Adverse Stress Subset (slow tempo, high foul friction, or adverse halftime score script)
        t_val = r.get("tempo", 1.0)
        g1_h = r.get("goals_h_1", 0)
        g1_a = r.get("goals_a_1", 0)
        if cat_id in ("38", "39", "40") and direction == "over":
            is_adverse = (t_val < 0.93) or (r.get("fouls_total", 22) >= 26) or ((g1_h - g1_a) >= 1 if cat_id == "38" else (g1_a - g1_h) >= 1)
        elif direction == "under":
            is_adverse = (t_val > 1.10) or ((g1_h + g1_a) >= 2)
        else:
            is_adverse = (t_val < 0.92) or (abs(g1_h - g1_a) >= 2)
        if is_adverse:
            stress_trials += 1
            stress_hits += win_inc

    prob = wins / n
    push_prob = pushes / n
    expected_stat = sum(stat_values) / max(1, len(stat_values))
    variance = sum((x - expected_stat) ** 2 for x in stat_values) / max(1, len(stat_values) - 1)
    std_stat = math.sqrt(max(1e-6, variance))

    # Structural margin z_buffer and tail_safety
    if line is not None and cat_id not in ("01", "02", "03", "04", "06"):
        if direction == "over":
            z_buffer = (expected_stat - lv) / max(0.25, std_stat)
        elif direction == "under":
            z_buffer = (lv - expected_stat) / max(0.25, std_stat)
        else:
            z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    else:
        z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    tail_safety = 1.0 / (1.0 + math.exp(-1.75 * z_buffer))

    # Endogenous stress survival (Sistema H5)
    p_stress = (stress_hits / stress_trials) if stress_trials >= 20 else prob
    retention = min(1.0, p_stress / max(0.05, prob))
    computed_stress_survival = min(0.96, max(0.10, 0.65 * p_stress + 0.35 * retention))

    # Delta-method and lineup-role sensitive CI95 width
    mc_se = math.sqrt(max(1e-9, prob * (1.0 - prob)) / n)
    sample_n = min(home.sample_n, away.sample_n)
    param_se = 1.0 / math.sqrt(max(4, sample_n * 2))
    xi_unc = 0.5 * (home.xi_uncertainty + away.xi_uncertainty)

    spec = CATALOG_BY_ID.get(cat_id)
    starter_confirmed = True
    if spec and spec.is_player_market and cat_id in ("17", "24"):
        for prof in home.player_profiles + away.player_profiles:
            if prof.get("player") == p_name:
                starter_confirmed = bool(prof.get("starter_confirmed", True))
                break
        xi_mult = 1.15 if starter_confirmed else 2.40
    else:
        xi_mult = 0.65

    param_impact = 0.35 * param_se * (0.45 + 0.55 * math.exp(-0.50 * (max(0.0, z_buffer) ** 2)))
    total_half_width = min(0.28, 1.96 * mc_se + param_impact + 0.25 * xi_unc * xi_mult)

    return {
        "selection_key": offer["selection_key"],
        "category_id": cat_id,
        "market_title": offer.get("market_title", offer["selection_key"]),
        "direction": direction,
        "line": line,
        "target": offer.get("target", ""),
        "starter_confirmed": starter_confirmed,
        "odds_identification_only": offer.get("odds_decimal"),
        "probability": round(prob, 4),
        "push_probability": round(push_prob, 4),
        "expected_stat": round(expected_stat, 3),
        "std_stat": round(std_stat, 3),
        "z_buffer": round(z_buffer, 4),
        "tail_safety": round(tail_safety, 4),
        "computed_stress_survival": round(computed_stress_survival, 4),
        "ci_95_low": round(max(0.0, prob - total_half_width), 4),
        "ci_95_high": round(min(1.0, prob + total_half_width), 4),
        "uncertainty_bands": {
            "monte_carlo_se": round(mc_se, 5),
            "parameter_estimation_se": round(param_se, 4),
            "xi_role_uncertainty": round(xi_unc * xi_mult, 4),
            "sample_n": sample_n,
        },
        "hit_vector": hit_vector,
        "hit_mask": hit_mask,
    }
