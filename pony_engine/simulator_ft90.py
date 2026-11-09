"""
Sistema I v3.1 — Motor Estadístico, Simulación Conjunta FT_90 y Coherencia Matemática.
Integra:
- martineastwood/penaltyblog & callumfm/dixon-coles:
  * Contracción Empírica de Bayes (Shrinkage 1/(n+k) hacia el prior de la liga para muestras pequeñas)
  * Blend opcional Goles Reales + xG (50/50 por defecto cuando xG está disponible)
  * Ajuste de dependencia de marcadores bajos Dixon-Coles tau(x, y, rho) para 0-0, 1-0, 0-1, 1-1
- maxk92/poisson-binomial-forecasting-supplementary (ECML/PKDD 2026):
  * Thinning Poisson-Binomial de SOT y Goles diferenciado por perfil de tiro y tasa de bloqueo defensivo rival
- ChinmayA301/skm-football & karsten-s-nielsen/silly-kicks:
  * Game-State Transition Kernel (H3/I5): modulación dinámica de tiros y córners según estado del marcador
"""
import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .catalog_40 import asian_handicap_5_state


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
    # Top players share of team shots: list of {"player": name, "share": float, "sot_rate": float, "starter_confirmed": bool}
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
    Prior and k default to the team's own `league_prior_goals` / `shrinkage_k` fields.
    """
    prior = float(team.league_prior_goals if league_prior_goals is None else league_prior_goals)
    k = float(team.shrinkage_k if shrinkage_k is None else shrinkage_k)
    raw_target = team.expected_goals
    if team.expected_xg is not None and team.expected_xg > 0:
        raw_target = (1.0 - xg_blend_weight) * team.expected_goals + xg_blend_weight * float(team.expected_xg)

    n = max(1, int(team.sample_n))
    alpha_prior = k / (n + k)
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
    if n <= 0 or p <= 0.0:
        return 0
    if p >= 1.0:
        return n
    count = 0
    for _ in range(n):
        if rng.random() < p:
            count += 1
    return count


def simulate_fixture_ft90(
    home: TeamParams,
    away: TeamParams,
    n_sims: int = 5000,
    seed: int = 42,
    pace_correlation: float = 0.15,
    dixon_coles_rho: float = -0.07,
) -> Dict[str, Any]:
    """
    Runs N joint FT_90 simulations with:
    - Bayesian shrinkage + xG blend (callumfm/dixon-coles)
    - Poisson-Binomial shot -> SOT -> goal thinning (maxk92/poisson-binomial)
    - Dixon-Coles low-score dependence acceptance-adjustment (martineastwood/penaltyblog)
    - Game-state transition kernel for shots & corners (ChinmayA301/skm-football)
    """
    rng = random.Random(seed)
    records: List[Dict[str, Any]] = []

    lam_goals_h = compute_shrunk_and_blended_lambda(home)
    lam_goals_a = compute_shrunk_and_blended_lambda(away)

    home_expected_sot = max(0.5, home.expected_shots * home.sot_accuracy_rate)
    away_expected_sot = max(0.5, away.expected_shots * away.sot_accuracy_rate)
    p_goal_given_sot_home = min(0.85, max(0.05, lam_goals_h / home_expected_sot))
    p_goal_given_sot_away = min(0.85, max(0.05, lam_goals_a / away_expected_sot))

    for _ in range(n_sims):
        # Shared tempo/state factor (Sistema H4/I5)
        tempo = rng.gammavariate(10.0, 0.1)
        state_shift_home = 1.0 + pace_correlation * (tempo - 1.0)
        state_shift_away = 1.0 + pace_correlation * (tempo - 1.0)

        # 1. Shots (Negative Binomial)
        shots_h = _sample_neg_binomial(home.expected_shots * state_shift_home, home.overdispersion_k, rng)
        shots_a = _sample_neg_binomial(away.expected_shots * state_shift_away, away.overdispersion_k, rng)

        # 2. SOT | Shots via Binomial Thinning (guarantees SOT <= Shots)
        sot_h = _sample_binomial(shots_h, home.sot_accuracy_rate, rng)
        sot_a = _sample_binomial(shots_a, away.sot_accuracy_rate, rng)

        # 3. Goals | SOT via Binomial Thinning + Dixon-Coles low-score dependence coupling
        goals_h = _sample_binomial(sot_h, p_goal_given_sot_home, rng)
        goals_a = _sample_binomial(sot_a, p_goal_given_sot_away, rng)
        if goals_h <= 1 and goals_a <= 1 and dixon_coles_rho != 0.0:
            tau = dixon_coles_tau(goals_h, goals_a, lam_goals_h, lam_goals_a, dixon_coles_rho)
            # If tau > 1 (e.g. 0-0 or 1-1 with negative rho) and we are at 1-0 or 0-1, small coupled pull toward draw
            if tau < 1.0 and rng.random() > tau:
                if goals_h == 1 and goals_a == 0 and sot_a >= 1 and rng.random() < 0.35:
                    goals_a = 1
                elif goals_h == 0 and goals_a == 1 and sot_h >= 1 and rng.random() < 0.35:
                    goals_h = 1

        # 4. Game-State Transition Kernel (H3): if one side trails, its non-SOT pressure/corner volume rises
        corner_state_mult_h = home.trailing_volume_boost if goals_h < goals_a else (0.93 if goals_h >= goals_a + 2 else 1.0)
        corner_state_mult_a = away.trailing_volume_boost if goals_a < goals_h else (0.93 if goals_a >= goals_h + 2 else 1.0)

        # 5. Goalkeeper Saves = Rival SOT - Rival Goals (guarantees Saves + Rival_Goals == Rival_SOT)
        saves_h = max(0, sot_a - goals_a)
        saves_a = max(0, sot_h - goals_h)

        # 6. Corners (correlated with shots blocked/off-target + game-state kernel)
        off_target_h = max(0, shots_h - sot_h)
        off_target_a = max(0, shots_a - sot_a)
        defl_rate_h = min(0.55, max(0.18, 0.22 + 0.30 * home.opponent_block_rate))
        defl_rate_a = min(0.55, max(0.18, 0.22 + 0.30 * away.opponent_block_rate))
        corner_base_h = max(0.5, (home.expected_corners * corner_state_mult_h) - defl_rate_h * (home.expected_shots * (1.0 - home.sot_accuracy_rate)))
        corner_base_a = max(0.5, (away.expected_corners * corner_state_mult_a) - defl_rate_a * (away.expected_shots * (1.0 - away.sot_accuracy_rate)))
        corners_h = _sample_poisson(corner_base_h, rng) + _sample_binomial(off_target_h, defl_rate_h, rng)
        corners_a = _sample_poisson(corner_base_a, rng) + _sample_binomial(off_target_a, defl_rate_a, rng)

        # 7. Fouls & Cards (Cards conditioned on Fouls + base discipline)
        fouls_h = _sample_neg_binomial(home.expected_fouls * tempo, 12.0, rng)
        fouls_a = _sample_neg_binomial(away.expected_fouls * tempo, 12.0, rng)
        p_card_h = min(0.45, max(0.05, home.expected_cards / max(1.0, home.expected_fouls)))
        p_card_a = min(0.45, max(0.05, away.expected_cards / max(1.0, away.expected_fouls)))
        cards_h = _sample_binomial(fouls_h, p_card_h, rng)
        cards_a = _sample_binomial(fouls_a, p_card_a, rng)

        # 8. Goal Kicks, Throw-ins, Tackles, Passes
        gkicks_h = _sample_poisson(home.expected_goal_kicks, rng)
        gkicks_a = _sample_poisson(away.expected_goal_kicks, rng)
        throwins_h = _sample_neg_binomial(home.expected_throw_ins, 15.0, rng)
        throwins_a = _sample_neg_binomial(away.expected_throw_ins, 15.0, rng)
        tackles_h = _sample_neg_binomial(home.expected_tackles, 12.0, rng)
        tackles_a = _sample_neg_binomial(away.expected_tackles, 12.0, rng)
        passes_h = max(50, int(round(rng.gauss(home.expected_passes, math.sqrt(home.expected_passes * 2.5)))))
        passes_a = max(50, int(round(rng.gauss(away.expected_passes, math.sqrt(away.expected_passes * 2.5)))))

        # 9. Player-level shots & SOT conditioned on team totals (sequential multinomial allocation):
        #    sum(player shots) <= team shots and sum(player SOT) <= team SOT are guaranteed.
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
                share = min(0.60, max(0.01, float(p.get("share", 0.18))))
                p_sot_rate = min(0.75, max(0.10, float(p.get("sot_rate", default_sot_p))))
                cond_share = min(1.0, share / max(1e-6, rem_share))
                p_shots = _sample_binomial(rem_shots, cond_share, rng)
                p_sot = min(rem_sot, _sample_binomial(p_shots, p_sot_rate, rng))
                rem_shots -= p_shots
                rem_sot -= p_sot
                rem_share = max(1e-6, rem_share - share)
                player_stats[p_name] = (p_shots, p_sot)

        records.append(
            {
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
                "fouls_total": fouls_h + fouls_a,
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
                "tackles_total": tackles_h + tackles_a,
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


def evaluate_offer_on_simulations(
    offer: Dict[str, Any],
    sim_bundle: Dict[str, Any],
    home: TeamParams,
    away: TeamParams,
) -> Dict[str, Any]:
    """
    Maps a specific market offer (from any of the 40 categories) to its exact simulated probability,
    expected statistical value, push probability, and 6-band uncertainty decomposition (Sistema I9).
    NEVER uses odds to rank or compute EV.
    """
    records = sim_bundle["records"]
    n = len(records)
    cat_id = str(offer.get("category_id", "")).zfill(2)
    direction = str(offer.get("direction", "")).lower()
    line = offer.get("line")
    target = str(offer.get("target", "")).lower()

    wins = 0.0
    pushes = 0.0
    stat_values: List[float] = []
    hit_vector: List[int] = []

    metric_map = {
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

    for r in records:
        hit = 0
        if cat_id == "01":
            stat_values.append(float(r["goal_diff"]))
            if direction in ("1", "home", "local") and r["goals_h"] > r["goals_a"]:
                wins += 1.0
                hit = 1
            elif direction in ("x", "draw", "empate") and r["goals_h"] == r["goals_a"]:
                wins += 1.0
                hit = 1
            elif direction in ("2", "away", "visitante") and r["goals_a"] > r["goals_h"]:
                wins += 1.0
                hit = 1
        elif cat_id == "02":
            stat_values.append(float(r["goal_diff"]))
            if direction == "1x" and r["goals_h"] >= r["goals_a"]:
                wins += 1.0
                hit = 1
            elif direction == "x2" and r["goals_a"] >= r["goals_h"]:
                wins += 1.0
                hit = 1
            elif direction == "12" and r["goals_h"] != r["goals_a"]:
                wins += 1.0
                hit = 1
        elif cat_id == "03":
            stat_values.append(float(r["goal_diff"]))
            if r["goals_h"] == r["goals_a"]:
                pushes += 1.0
            elif direction in ("1", "home", "local") and r["goals_h"] > r["goals_a"]:
                wins += 1.0
                hit = 1
            elif direction in ("2", "away", "visitante") and r["goals_a"] > r["goals_h"]:
                wins += 1.0
                hit = 1
        elif cat_id == "04":
            btts = 1 if (r["goals_h"] >= 1 and r["goals_a"] >= 1) else 0
            stat_values.append(float(btts))
            if direction in ("yes", "si", "sí") and btts == 1:
                wins += 1.0
                hit = 1
            elif direction == "no" and btts == 0:
                wins += 1.0
                hit = 1
        elif cat_id == "06":
            diff = r["goal_diff"] if target in ("home", "local", "1") else -r["goal_diff"]
            stat_values.append(float(diff))
            state = asian_handicap_5_state(diff, float(line or 0.0))
            if state == "FULL_WIN":
                wins += 1.0
                hit = 1
            elif state == "HALF_WIN":
                wins += 0.5
                pushes += 0.5
                hit = 1
            elif state == "PUSH":
                pushes += 1.0
            elif state == "HALF_LOSS":
                pushes += 0.5
        elif cat_id in ("08", "10", "25"):
            if cat_id == "08":
                key = "corners_h" if target in ("home", "local") else "corners_a"
            elif cat_id == "10":
                key = "cards_h" if target in ("home", "local") else "cards_a"
            else:
                key = "saves_h" if target in ("home", "local") else ("saves_a" if target in ("away", "visitante") else "saves_total")
            val = float(r[key])
            stat_values.append(val)
            lv = float(line)
            if abs(val - lv) < 1e-9:
                pushes += 1.0
            elif direction == "over" and val > lv:
                wins += 1.0
                hit = 1
            elif direction == "under" and val < lv:
                wins += 1.0
                hit = 1
        elif cat_id in ("17", "24"):
            p_name = offer.get("player_name", offer.get("target", ""))
            p_tuple = r.get("players", {}).get(p_name, (0, 0))
            val = float(p_tuple[0] if cat_id == "17" else p_tuple[1])
            stat_values.append(val)
            lv = float(line)
            if abs(val - lv) < 1e-9:
                pushes += 1.0
            elif direction == "over" and val > lv:
                wins += 1.0
                hit = 1
            elif direction == "under" and val < lv:
                wins += 1.0
                hit = 1
        elif cat_id in metric_map:
            val = float(r[metric_map[cat_id]])
            stat_values.append(val)
            lv = float(line)
            if abs(val - lv) < 1e-9:
                pushes += 1.0
            elif direction == "over" and val > lv:
                wins += 1.0
                hit = 1
            elif direction == "under" and val < lv:
                wins += 1.0
                hit = 1

        hit_vector.append(hit)

    prob = wins / n
    push_prob = pushes / n
    expected_stat = sum(stat_values) / max(1, len(stat_values))
    mc_se = math.sqrt(max(1e-9, prob * (1.0 - prob)) / n)
    sample_n = min(home.sample_n, away.sample_n)
    param_se = 1.0 / math.sqrt(max(4, sample_n * 2))
    xi_unc = 0.5 * (home.xi_uncertainty + away.xi_uncertainty)
    total_half_width = min(0.25, 1.96 * mc_se + 0.35 * param_se + 0.25 * xi_unc)

    return {
        "selection_key": offer["selection_key"],
        "category_id": cat_id,
        "market_title": offer.get("market_title", offer["selection_key"]),
        "direction": direction,
        "line": line,
        "target": offer.get("target", ""),
        "odds_identification_only": offer.get("odds_decimal"),
        "probability": round(prob, 4),
        "push_probability": round(push_prob, 4),
        "expected_stat": round(expected_stat, 3),
        "ci_95_low": round(max(0.0, prob - total_half_width), 4),
        "ci_95_high": round(min(1.0, prob + total_half_width), 4),
        "uncertainty_bands": {
            "monte_carlo_se": round(mc_se, 5),
            "parameter_estimation_se": round(param_se, 4),
            "xi_role_uncertainty": round(xi_unc, 4),
            "sample_n": sample_n,
        },
        "hit_vector": hit_vector,
    }
