"""
Sistema I v3.3 — Motor Estadístico, Modulación desde Grafo Causal, Simulación Conjunta FT_90 en 2 Fases (0-45' / 45-90'),
Acoplamiento Físico Completo (Goles, Tiros, SOT, Atajadas, Córners, Saques de Meta, Faltas, Tarjetas, Entradas, Banda, Pases),
Supervivencia Empírica al Estrés (H5), Margen Estructural (z_buffer / tail_safety) y Método Delta en CI95.
"""
import math
import random
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .catalog_40 import CATALOG_BY_ID, asian_handicap_5_state


def _norm_ascii(text: str) -> str:
    return unicodedata.normalize("NFKD", str(text).upper()).encode("ascii", "ignore").decode("ascii")


def _normalize_player_slug(name: str) -> str:
    if not name:
        return ""
    d = unicodedata.normalize("NFKD", str(name))
    s = "".join(c for c in d if not unicodedata.combining(c))
    c = re.sub(r"[^\w\s]", " ", s).lower()
    return " ".join(c.split())


def _resolve_simulated_player_key(raw_name: str, available_players: List[str]) -> Optional[str]:
    """
    Robust player name resolution for simulation lookup.
    Matches exact, entity_resolver (if available), NFKD slug folding (accents, lowercase),
    and surname/token subsets. Returns canonical key from available_players or None.
    """
    if not raw_name or not available_players:
        return None
    raw_clean = str(raw_name).strip()
    if raw_clean in available_players:
        return raw_clean

    try:
        from pony_engine.entity_resolver import resolve_player
        canon, _ = resolve_player(raw_clean, available_players)
        if canon and canon in available_players:
            return canon
    except (ImportError, Exception):
        pass

    norm_target = _normalize_player_slug(raw_clean)
    if not norm_target:
        return None

    norm_map = {_normalize_player_slug(p): p for p in available_players}
    if norm_target in norm_map:
        return norm_map[norm_target]

    target_tokens = set(norm_target.split())
    if target_tokens:
        matches = []
        for p in available_players:
            p_tokens = set(_normalize_player_slug(p).split())
            if target_tokens.issubset(p_tokens) or p_tokens.issubset(target_tokens):
                matches.append(p)
        if len(matches) == 1:
            return matches[0]
        target_surname = norm_target.split()[-1]
        surname_matches = [p for p in available_players if _normalize_player_slug(p).split()[-1] == target_surname]
        if len(surname_matches) == 1:
            return surname_matches[0]

    return None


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
    # Optional tactical & calendar context metrics (v3.5)
    rest_days: Optional[float] = None
    matches_21d: Optional[int] = None
    ppda: Optional[float] = None
    field_tilt: Optional[float] = None
    set_piece_xg_share: Optional[float] = None
    gk_save_rate: Optional[float] = None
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
        if isinstance(self.player_profiles, dict):
            normalized_profiles: List[Dict[str, Any]] = []
            for p_name, p_data in self.player_profiles.items():
                if isinstance(p_data, dict):
                    entry = dict(p_data)
                    entry.setdefault("player", str(p_name))
                    if "shots_per90" in entry and "share" not in entry:
                        entry["share"] = max(0.02, float(entry["shots_per90"]) / max(8.0, float(self.expected_shots)))
                    if "sot_per90" in entry and "sot_rate" not in entry and float(entry.get("shots_per90") or 0.0) > 0:
                        entry["sot_rate"] = min(0.75, max(0.10, float(entry["sot_per90"]) / float(entry["shots_per90"])))
                    if "starter_projected" in entry and "starter_confirmed" not in entry:
                        entry["starter_confirmed"] = bool(entry["starter_projected"])
                    normalized_profiles.append(entry)
                elif isinstance(p_data, (int, float)):
                    normalized_profiles.append({"player": str(p_name), "share": float(p_data)})
            self.player_profiles = normalized_profiles
        elif not isinstance(self.player_profiles, list):
            self.player_profiles = []
        if self.rest_days is not None:
            self.rest_days = max(0.0, float(self.rest_days))
        if self.matches_21d is not None:
            self.matches_21d = max(0, int(self.matches_21d))
        if self.ppda is not None:
            self.ppda = min(30.0, max(3.0, float(self.ppda)))
        if self.field_tilt is not None:
            self.field_tilt = min(0.90, max(0.10, float(self.field_tilt)))
        if self.set_piece_xg_share is not None:
            self.set_piece_xg_share = min(0.75, max(0.0, float(self.set_piece_xg_share)))
        if self.gk_save_rate is not None:
            self.gk_save_rate = min(0.92, max(0.40, float(self.gk_save_rate)))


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
    Pre-Simulation Graph -> Parameter Modulation Bridge (v3.5):
    Reads tactical/context nodes and causal edges from the Hypergraph and applies bounded,
    auditable adjustments to `home` and `away` TeamParams before running the 5,000 simulations.
    Includes:
    - Single-lock anti-double-counting per team for `opponent_block_rate` (excludes referee/env/corner nodes)
    - NFKD Unicode normalization (`Delfín` == `DELFIN`, `Atlético` == `ATLETICO`)
    - Wide funnel / corner mechanism -> corners + throw-ins boost
    - High-altitude (>2000m) aerodynamic shot/goal-kick boost + hypoxic visitor decay
    - Extreme heat/humidity (>30C) tempo/pass compression + foul friction boost
    - Referee rigor/lenience -> discipline multiplier & expected cards
    - High-press / PPDA / Derby friction -> expected tackles & fouls
    - Structured calendar rest/congestion (`rest_days <= 3` or `matches_21d >= 5`) fallback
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
    # Strip tokens shared by both team names (e.g. "WOMEN", "FEMENINO") and generic club words:
    # a shared token makes every node look like it belongs to both sides (Inter Women vs Man City Women bug).
    _generic_toks = {"WOMEN", "FEMENINO", "FEMININE", "FEMININO", "LADIES", "FEMMINILE", "FRAUEN", "FEMENIL", "CLUB", "UNITED"}
    _shared_toks = set(home_toks) & set(away_toks)
    home_toks = [t for t in home_toks if t not in _shared_toks and t not in _generic_toks] or home_toks
    away_toks = [t for t in away_toks if t not in _shared_toks and t not in _generic_toks] or away_toks

    def _first_team_mention(text_u: str) -> str:
        """Return 'home'/'away'/'' by earliest team-token mention in text (owner of the node)."""
        pos_h = min([text_u.find(t) for t in home_toks if t in text_u] or [10 ** 9])
        pos_a = min([text_u.find(t) for t in away_toks if t in text_u] or [10 ** 9])
        if pos_h == pos_a == 10 ** 9:
            return ""
        return "home" if pos_h < pos_a else "away"

    applied_block_for_home_shots = False
    applied_block_for_away_shots = False
    applied_corner_funnel = False
    applied_altitude = False
    applied_heat = False
    applied_referee = False
    applied_press_duel = False
    applied_fatigue_home = False
    applied_fatigue_away = False

    inhibited_nodes: set = set()
    if edges:
        net_flow: Dict[str, float] = {}
        for e in edges:
            if not isinstance(e, dict):
                continue
            tgt = _norm_ascii(e.get("target") or e.get("target_id") or "")
            rel = str(e.get("relation") or e.get("relation_type") or "enabled").strip().lower()
            w = float(e.get("weight", 1.0) or 1.0)
            sign = -1.0 if rel in ("prevented", "inhibited", "contradicts", "suppressed", "neutralized") else 1.0
            if tgt:
                net_flow[tgt] = net_flow.get(tgt, 0.0) + sign * w
        inhibited_nodes = {k for k, v in net_flow.items() if v < -1e-6}

    for n in nodes:
        nid = _norm_ascii(n.get("node_id", ""))
        if nid in inhibited_nodes:
            continue
        ntype = _norm_ascii(n.get("node_type", ""))
        label = str(n.get("label", ""))
        label_u = _norm_ascii(label)

        is_ref = ("REFEREE" in ntype or "REFEREE" in nid or "REF_" in nid or "ARBITR" in label_u)
        is_env = ("ENVIRONMENTAL" in ntype or "ENV" in ntype or "ALTITUD" in label_u or "ALTITUDE" in nid or "CLIMA" in label_u or "WEATHER" in nid or "CALOR" in label_u or "HEAT" in nid)
        is_ref_or_env = is_ref or is_env
        is_corner_or_wide = ("CORNER" in nid or "WIDE" in nid)

        # 1. Shot-blocking tactical/duel node (single-lock per team, excludes referee/env/corner nodes)
        matched_block_branch = False
        if not is_ref_or_env and not is_corner_or_wide and (
            "SHOT_BLOCK" in nid
            or "LOW_BLOCK" in nid
            or "CENTRAL_BLOCK" in nid
            or "MIDBLOCK" in nid
            or "COMPACT_BLOCK" in nid
            or "BLOCK" in nid
            or "BLOQUE BAJO" in label_u
            or "BLOQUEO" in label_u
        ):
            matched_block_branch = True
            delta_b = min(0.055, round(0.06 * block_inst_conf, 4))
            if "BILATERAL" in nid or "BILATERAL" in label_u or "AMBOS BLOQUES" in label_u:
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
                _owner = _first_team_mention(nid.replace("_", " ")) or _first_team_mention(label_u)
                mentions_home_def = ("HOME" in nid and "AWAY" not in nid) or (
                    _owner == "home" and "VISITANTE" not in label_u
                )
                if any(neg in label_u or neg in nid for neg in ("SIN BLOQUE", "NO BLOCK", "NO SHOT BLOCK")):
                    continue
                if mentions_home_def:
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

        # 2. Wide funnel / high corner & touchline throw-in mechanism node (single-lock per match)
        if not applied_corner_funnel and ("CORNER" in nid or "WIDE_FUNNEL" in nid or "EMBUDO" in label_u) and (
            ntype in ("TACTICAL_MECHANISM", "TACTICAL", "TACTIC", "TACTICAL_SYSTEM") or "TACTIC" in ntype
        ):
            old_ch, old_ca = home.expected_corners, away.expected_corners
            home.expected_corners = round(home.expected_corners * 1.03, 3)
            away.expected_corners = round(away.expected_corners * 1.03, 3)
            home.expected_throw_ins = round(home.expected_throw_ins * 1.025, 3)
            away.expected_throw_ins = round(away.expected_throw_ins * 1.025, 3)
            applied_corner_funnel = True
            modulations.append(
                f"Graph node '{n.get('node_id')}' -> corners boost ({old_ch},{old_ca}) -> ({home.expected_corners},{away.expected_corners})"
            )

        # 3. Multi-competition fatigue / away fragility context risk (NFKD matched)
        if ntype in ("CONTEXT_RISK", "RISK") or "FRAGILITY" in nid or "FATIGUE" in nid or "FATIGA" in label_u or ("BAJAS" in label_u and "DEF" in nid):
            penalty = round(0.04 * rest_inst_conf, 4)
            if (
                away_u in label_u
                or any(t in label_u or t in nid for t in away_toks)
                or "AWAY" in nid
                or _first_team_mention(label_u) == "away"
            ):
                old_g = away.expected_goals
                away.expected_goals = round(max(0.4, away.expected_goals * (1.0 - penalty)), 4)
                away.xi_uncertainty = round(min(0.35, away.xi_uncertainty + 0.015), 4)
                home.trailing_volume_boost = round(min(1.40, home.trailing_volume_boost + 0.02), 4)
                applied_fatigue_away = True
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (inst_04_multicomp_rest) -> away.expected_goals {old_g} -> {away.expected_goals}, away.xi_uncertainty={away.xi_uncertainty}"
                )
            elif home_u in label_u or any(t in label_u or t in nid for t in home_toks) or "HOME" in nid:
                old_g = home.expected_goals
                home.expected_goals = round(max(0.4, home.expected_goals * (1.0 - penalty)), 4)
                home.xi_uncertainty = round(min(0.35, home.xi_uncertainty + 0.015), 4)
                applied_fatigue_home = True
                modulations.append(
                    f"Graph node '{n.get('node_id')}' -> home.expected_goals {old_g} -> {home.expected_goals}"
                )

        # 4. High Altitude (>=2000 msnm) aerodynamic shot/goal-kick boost + visitor hypoxic decay
        if not applied_altitude and ("ALTITUDE" in nid or "MSNM" in label_u or "ALTURA" in label_u):
            old_sh, old_sa = home.expected_shots, away.expected_shots
            home.expected_shots = round(home.expected_shots * 1.03, 3)
            away.expected_shots = round(away.expected_shots * 1.02, 3)
            home.expected_goal_kicks = round(home.expected_goal_kicks * 1.02, 3)
            away.expected_goal_kicks = round(away.expected_goal_kicks * 1.025, 3)
            applied_altitude = True
            if "PARITY" not in nid and "PARIDAD" not in label_u:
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
        _temp_m = re.search(r"(-?\d{1,2}(?:[.,]\d)?)\s*(?:DEG|GRADOS)?\s*C\b", label_u)
        _temp_c = float(_temp_m.group(1).replace(",", ".")) if _temp_m else None
        _heat_kw = ("HEAT" in nid or "BOCHORNO" in label_u)
        _humid_kw = ("HUMIDITY" in nid or "HUMEDAD" in label_u)
        # Thermal stress only for real heat: explicit >=28C, or heat keyword without a contradicting cool reading.
        _is_hot = (_temp_c is not None and _temp_c >= 28.0) or (_temp_c is None and _heat_kw)
        if not applied_heat and (_heat_kw or _humid_kw) and _is_hot:
            old_ph, old_pa = home.expected_passes, away.expected_passes
            home.expected_passes = round(home.expected_passes * 0.965, 2)
            away.expected_passes = round(away.expected_passes * 0.965, 2)
            home.expected_fouls = round(home.expected_fouls * 1.03, 3)
            away.expected_fouls = round(away.expected_fouls * 1.03, 3)
            applied_heat = True
            modulations.append(
                f"Graph node '{n.get('node_id')}' (thermal_stress) -> passes ({old_ph},{old_pa})->({home.expected_passes},{away.expected_passes})"
            )

        # 6. Referee discipline rigor / lenience node (single-lock per match)
        _card_match = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:amarillas|tarjetas|cards|yc)\b", label_u, re.IGNORECASE)
        _ref_card_avg = float(_card_match.group(1).replace(",", ".")) if _card_match else None
        _ref_lenient = any(k in nid or k in label_u for k in ("LENIENT", "PERMISIV", "BAJO RIGOR", "FLUIDO")) or (
            _ref_card_avg is not None and _ref_card_avg < 4.2
        )
        _ref_strict_kw = any(k in nid or k in label_u for k in ("RIGOR", "FRICTION", "ESTRICTO", "STRICT", "ALTO RIGOR", "HIGH CARDS"))
        _ref_strict_num = _ref_card_avg is not None and _ref_card_avg >= 4.2
        if not applied_referee and is_ref:
            if not _ref_lenient and (_ref_strict_kw or _ref_strict_num or any(k in nid for k in ("CARDS", "TARJETAS"))):
                old_dm = home.referee_discipline_multiplier
                home.referee_discipline_multiplier = round(min(1.25, home.referee_discipline_multiplier * 1.05), 4)
                away.referee_discipline_multiplier = round(min(1.25, away.referee_discipline_multiplier * 1.05), 4)
                home.expected_cards = round(home.expected_cards * 1.04, 3)
                away.expected_cards = round(away.expected_cards * 1.04, 3)
                applied_referee = True
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (referee_rigor) -> disc_mult {old_dm}->{home.referee_discipline_multiplier}"
                )
            elif _ref_lenient:
                old_dm = home.referee_discipline_multiplier
                home.referee_discipline_multiplier = round(max(0.80, home.referee_discipline_multiplier * 0.95), 4)
                away.referee_discipline_multiplier = round(max(0.80, away.referee_discipline_multiplier * 0.95), 4)
                home.expected_cards = round(home.expected_cards * 0.96, 3)
                away.expected_cards = round(away.expected_cards * 0.96, 3)
                applied_referee = True
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (referee_lenient) -> disc_mult {old_dm}->{home.referee_discipline_multiplier}"
                )

        # 7. High-press / PPDA / Derby duel friction -> tackles & fouls boost (excludes shot-block nodes)
        if not applied_press_duel and not is_ref_or_env and not matched_block_branch and (
            "PRESS" in nid or "PPDA" in nid or "DERBY" in nid or "TRANSITION_SCREEN" in nid or "PPDA" in label_u
        ):
            old_th, old_ta = home.expected_tackles, away.expected_tackles
            home.expected_tackles = round(home.expected_tackles * 1.035, 3)
            away.expected_tackles = round(away.expected_tackles * 1.035, 3)
            home.expected_fouls = round(home.expected_fouls * 1.03, 3)
            away.expected_fouls = round(away.expected_fouls * 1.03, 3)
            applied_press_duel = True
            modulations.append(
                f"Graph node '{n.get('node_id')}' (press_duel_friction) -> tackles ({old_th},{old_ta})->({home.expected_tackles},{away.expected_tackles})"
            )

    # 8. Structured rest_days <= 3 / matches_21d >= 5 congestion fallback (when not already triggered by fatigue node)
    penalty_rest = round(0.035 * rest_inst_conf, 4)
    if not applied_fatigue_home and (
        (home.rest_days is not None and home.rest_days <= 3.0)
        or (home.matches_21d is not None and home.matches_21d >= 5)
    ):
        old_gh = home.expected_goals
        home.expected_goals = round(max(0.4, home.expected_goals * (1.0 - penalty_rest)), 4)
        home.xi_uncertainty = round(min(0.35, home.xi_uncertainty + 0.015), 4)
        modulations.append(
            f"TeamParams 'home.calendar_21d' -> home.expected_goals {old_gh} -> {home.expected_goals}"
        )
    if not applied_fatigue_away and (
        (away.rest_days is not None and away.rest_days <= 3.0)
        or (away.matches_21d is not None and away.matches_21d >= 5)
    ):
        old_ga = away.expected_goals
        away.expected_goals = round(max(0.4, away.expected_goals * (1.0 - penalty_rest)), 4)
        away.xi_uncertainty = round(min(0.35, away.xi_uncertainty + 0.015), 4)
        modulations.append(
            f"TeamParams 'away.calendar_21d' -> away.expected_goals {old_ga} -> {away.expected_goals}"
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
    - Poisson-Binomial shot -> SOT -> goal thinning (maxk92/poisson-binomial) with excess shot-block SOT attenuation
    - Balanced Dixon-Coles low-score dependence (transitions equally to 0-0 and 1-1 while preserving marginal goal means)
    - Gamma-Poisson overdispersion on Corners & halftime-modulated Goal Kicks, plus excess shot-block corner deflections
    - Damped tempo & close-score 2H friction on Fouls, Cards (no disc_mult^2), Tackles, Throw-ins, and Passes
    - Starter minute/share Gamma dispersion & shot-block SOT attenuation + bench rotation sampling
    """
    rng = random.Random(seed)
    records: List[Dict[str, Any]] = []

    lam_goals_h = compute_shrunk_and_blended_lambda(home)
    lam_goals_a = compute_shrunk_and_blended_lambda(away)

    # Excess opponent shot-blocking (>0.25) compresses effective SOT rate while keeping Total Shots intact (Instinct 01)
    eff_sot_h = min(0.80, max(0.05, home.sot_accuracy_rate * (1.0 - 0.32 * max(0.0, home.opponent_block_rate - 0.25))))
    eff_sot_a = min(0.80, max(0.05, away.sot_accuracy_rate * (1.0 - 0.32 * max(0.0, away.opponent_block_rate - 0.25))))

    home_expected_sot = max(0.5, home.expected_shots * eff_sot_h)
    away_expected_sot = max(0.5, away.expected_shots * eff_sot_a)
    p_goal_given_sot_home = min(0.85, max(0.05, lam_goals_h / home_expected_sot))
    p_goal_given_sot_away = min(0.85, max(0.05, lam_goals_a / away_expected_sot))

    defl_rate_h = min(0.55, max(0.18, 0.22 + 0.30 * home.opponent_block_rate))
    defl_rate_a = min(0.55, max(0.18, 0.22 + 0.30 * away.opponent_block_rate))
    base_defl_h = min(0.55, max(0.18, 0.22 + 0.30 * min(0.25, home.opponent_block_rate)))
    base_defl_a = min(0.55, max(0.18, 0.22 + 0.30 * min(0.25, away.opponent_block_rate)))

    p_gk_given_miss = 0.55
    exp_miss_clear_h = home.expected_shots * (1.0 - eff_sot_h) * (1.0 - defl_rate_h)
    exp_miss_clear_a = away.expected_shots * (1.0 - eff_sot_a) * (1.0 - defl_rate_a)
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
        sot_h_1 = _sample_binomial(shots_h_1, eff_sot_h, rng)
        sot_a_1 = _sample_binomial(shots_a_1, eff_sot_a, rng)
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
        sot_h_2 = _sample_binomial(shots_h_2, eff_sot_h, rng)
        sot_a_2 = _sample_binomial(shots_a_2, eff_sot_a, rng)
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
            if tau < 1.0 and sot_h >= 1 and sot_a >= 1 and rng.random() > tau:
                # Transition 50% to (0, 0) and 50% to (1, 1) so global goal average is invariant
                if rng.random() < 0.50:
                    goals_h = 0
                    goals_a = 0
                else:
                    goals_h = 1
                    goals_a = 1

        # 4. Goalkeeper Saves = Rival SOT - Rival Goals (guarantees Saves + Rival_Goals == Rival_SOT)
        saves_h = max(0, sot_a - goals_a)
        saves_a = max(0, sot_h - goals_h)

        # 5. Corners & Goal Kicks (physically coupled via off-target/blocked shots + Gamma-Poisson overdispersion)
        off_target_h = max(0, shots_h - sot_h)
        off_target_a = max(0, shots_a - sot_a)
        shot_corners_h = _sample_binomial(off_target_h, defl_rate_h, rng)
        shot_corners_a = _sample_binomial(off_target_a, defl_rate_a, rng)

        corner_state_mult_h = home.trailing_volume_boost if (goals_h < goals_a or diff_1 < 0) else (0.92 if goals_h >= goals_a + 2 else 1.0)
        corner_state_mult_a = away.trailing_volume_boost if (goals_a < goals_h or diff_1 > 0) else (0.92 if goals_a >= goals_h + 2 else 1.0)
        corner_base_h = max(0.5, (home.expected_corners * corner_state_mult_h) - base_defl_h * (home.expected_shots * (1.0 - home.sot_accuracy_rate)))
        corner_base_a = max(0.5, (away.expected_corners * corner_state_mult_a) - base_defl_a * (away.expected_shots * (1.0 - away.sot_accuracy_rate)))
        corners_h = _sample_neg_binomial(corner_base_h, 12.0, rng) + shot_corners_h
        corners_a = _sample_neg_binomial(corner_base_a, 12.0, rng) + shot_corners_a

        missed_clear_h = max(0, off_target_h - shot_corners_h)
        missed_clear_a = max(0, off_target_a - shot_corners_a)
        gk_state_h = 1.05 if diff_1 >= 1 else (0.95 if diff_1 < 0 else 1.0)
        gk_state_a = 1.05 if diff_1 <= -1 else (0.95 if diff_1 > 0 else 1.0)
        gkicks_h = _sample_neg_binomial(gk_base_h * gk_state_h, 12.0, rng) + _sample_binomial(missed_clear_a, p_gk_given_miss, rng)
        gkicks_a = _sample_neg_binomial(gk_base_a * gk_state_a, 12.0, rng) + _sample_binomial(missed_clear_h, p_gk_given_miss, rng)

        # 6. Fouls & Cards (damped tempo + halftime competitive friction, no duplicate disc_mult^2)
        foul_pace = (1.0 + 0.28 * (tempo - 1.0)) * (1.03 if abs(diff_1) <= 1 else 0.96)
        fouls_h = _sample_neg_binomial(home.expected_fouls * foul_pace * disc_mult, 20.0, rng)
        fouls_a = _sample_neg_binomial(away.expected_fouls * foul_pace * disc_mult, 20.0, rng)
        card_state = 1.03 if abs(goals_h - goals_a) <= 1 else 0.96
        p_card_h = min(0.45, max(0.05, (home.expected_cards * card_state) / max(1.0, home.expected_fouls)))
        p_card_a = min(0.45, max(0.05, (away.expected_cards * card_state) / max(1.0, away.expected_fouls)))
        cards_h = _sample_binomial(fouls_h, p_card_h, rng)
        cards_a = _sample_binomial(fouls_a, p_card_a, rng)

        # 7. Tackles, Throw-ins & Passes (coupled to damped tempo, fouls, rival shot pressure, and game state)
        fouls_total = fouls_h + fouls_a
        tackle_tempo = 1.0 + 0.35 * (tempo - 1.0)
        duel_factor_h = 0.50 * tackle_tempo + 0.25 * (fouls_a / max(1.0, away.expected_fouls)) + 0.25 * (shots_a / max(1.0, away.expected_shots))
        duel_factor_a = 0.50 * tackle_tempo + 0.25 * (fouls_h / max(1.0, home.expected_fouls)) + 0.25 * (shots_h / max(1.0, home.expected_shots))
        tackles_h = _sample_neg_binomial(home.expected_tackles * (0.45 + 0.55 * duel_factor_h), 18.0, rng)
        tackles_a = _sample_neg_binomial(away.expected_tackles * (0.45 + 0.55 * duel_factor_a), 18.0, rng)
        tackles_total = tackles_h + tackles_a

        lat_factor = max(0.75, min(1.30, 1.0 + 0.18 * (tempo - 1.0) + 0.10 * (tackles_total / exp_tackles_total - 1.0)))
        throwins_h = _sample_neg_binomial(home.expected_throw_ins * lat_factor, 18.0, rng)
        throwins_a = _sample_neg_binomial(away.expected_throw_ins * lat_factor, 18.0, rng)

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

        # 8. Player-level shots & SOT conditioned on team totals + starter share dispersion & block attenuation
        player_stats: Dict[str, Tuple[int, int]] = {}
        for team_profiles, team_shots, team_sot, default_sot_p, team_block_r in (
            (home.player_profiles, shots_h, sot_h, eff_sot_h, home.opponent_block_rate),
            (away.player_profiles, shots_a, sot_a, eff_sot_a, away.opponent_block_rate),
        ):
            rem_shots = team_shots
            rem_sot = team_sot
            rem_share = 1.0
            block_atten = 1.0 - 0.32 * max(0.0, team_block_r - 0.25)
            if isinstance(team_profiles, dict):
                _t_shots = float(home.expected_shots if team_profiles is home.player_profiles else away.expected_shots)
                team_profiles = [
                    {
                        "player": k,
                        "share": v.get("share", max(0.02, float(v.get("shots_per90", 1.0)) / max(8.0, _t_shots)))
                        if isinstance(v, dict)
                        else 0.10,
                        **(v if isinstance(v, dict) else {}),
                    }
                    for k, v in team_profiles.items()
                ]
            for p in team_profiles:
                if not isinstance(p, dict):
                    continue
                p_name = str(p.get("player") or p.get("player_name") or p.get("name") or "")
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
                    share_disp = rng.gammavariate(18.0, 1.0 / 18.0)
                    eff_share = min(0.70, base_share * min(1.0, max(0.35, exp_mins / 90.0)) * share_disp)

                raw_p_sot = float(p.get("sot_rate", default_sot_p))
                p_sot_rate = min(0.75, max(0.10, raw_p_sot * block_atten))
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
    - Expected stat, std_stat, Cornish-Fisher skewness-adjusted z_buffer & tail_safety
    - Category- and target-aware endogenous stress survival (`computed_stress_survival`, Sistema H5)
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
    raw_p_name = offer.get("player_name") or offer.get("target") or ""
    if str(raw_p_name).strip().lower() in ("home", "away", "local", "visitante", "match"):
        raw_p_name = offer.get("player_name") or ""

    resolved_player_key: Optional[str] = None
    if cat_id in ("17", "24") and records:
        sample_players = list(records[0].get("players", {}).keys())
        resolved_player_key = _resolve_simulated_player_key(str(raw_p_name), sample_players) or str(raw_p_name)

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
    is_home_target = cat_id in ("11", "14", "18", "21", "27", "29", "32", "35", "38") or target in ("home", "local", "1")
    is_away_target = cat_id in ("12", "15", "19", "22", "28", "30", "33", "36", "39") or target in ("away", "visitante", "2")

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
            p_tuple = r.get("players", {}).get(resolved_player_key, (0, 0))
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

        # Evaluate Sistema H5 Category- & Target-Aware Adverse Stress Subset
        t_val = r.get("tempo", 1.0)
        g1_h = r.get("goals_h_1", 0)
        g1_a = r.get("goals_a_1", 0)
        d1 = g1_h - g1_a
        if cat_id in ("38", "39", "40"):
            if direction == "over":
                is_adverse = (t_val < 0.93) or (r.get("fouls_total", 22) >= 26) or (d1 >= 1 if is_home_target else (-d1 >= 1 if is_away_target else abs(d1) >= 2))
            else:
                is_adverse = (t_val > 1.06 and r.get("fouls_total", 22) <= 20) or (d1 < 0 if is_home_target else (-d1 < 0 if is_away_target else d1 == 0))
        elif cat_id in ("07", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24"):
            if direction == "over":
                is_adverse = (t_val < 0.92) or (d1 >= 2 if is_home_target else (-d1 >= 2 if is_away_target else abs(d1) >= 2))
            else:
                is_adverse = (t_val > 1.08) or (d1 < 0 if is_home_target else (-d1 < 0 if is_away_target else abs(d1) == 1))
        elif cat_id in ("09", "10", "26", "27", "28", "35", "36", "37"):
            if direction == "over":
                is_adverse = (t_val < 0.92) or (abs(d1) >= 2)
            else:
                is_adverse = (t_val > 1.08) or (abs(d1) <= 1 and (g1_h + g1_a) >= 1)
        elif cat_id in ("25", "29", "30", "31"):
            if direction == "over":
                is_adverse = (t_val < 0.92) or (-d1 >= 1 if is_home_target else (d1 >= 1 if is_away_target else abs(d1) >= 2))
            else:
                is_adverse = (t_val > 1.08) or (-d1 < 0 if is_home_target else (d1 < 0 if is_away_target else abs(d1) == 1))
        elif direction in ("under", "no"):
            is_adverse = (t_val > 1.10) or ((g1_h + g1_a) >= 2)
        else:
            is_adverse = (t_val < 0.92) or (abs(d1) >= 2)
        if is_adverse:
            stress_trials += 1
            stress_hits += win_inc

    prob = wins / n
    push_prob = pushes / n
    expected_stat = sum(stat_values) / max(1, len(stat_values))
    variance = sum((x - expected_stat) ** 2 for x in stat_values) / max(1, len(stat_values) - 1)
    std_stat = math.sqrt(max(1e-6, variance))

    if len(stat_values) > 2 and std_stat > 1e-4:
        m3 = sum((x - expected_stat) ** 3 for x in stat_values) / len(stat_values)
        skew = max(-2.0, min(2.5, m3 / (std_stat ** 3)))
    else:
        skew = 0.0

    # Structural margin z_buffer (with Cornish-Fisher skewness adjustment on discrete count markets) and tail_safety
    if line is not None and cat_id not in ("01", "02", "03", "04", "06"):
        is_count_cat = cat_id not in ("38", "39", "40")
        if direction == "over":
            z_raw = (expected_stat - lv) / max(0.25, std_stat)
            z_buffer = z_raw + (0.05 * skew if is_count_cat else 0.0)
        elif direction == "under":
            z_raw = (lv - expected_stat) / max(0.25, std_stat)
            z_buffer = z_raw - (0.12 * skew if is_count_cat else 0.0)
        else:
            z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    else:
        z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    tail_safety = 1.0 / (1.0 + math.exp(-1.75 * z_buffer))

    # Endogenous stress survival (Sistema H5 — never exceeds baseline prob on low-prob picks)
    p_stress = (stress_hits / stress_trials) if stress_trials >= 20 else prob
    retention = min(1.0, p_stress / max(0.05, prob))
    computed_stress_survival = min(0.96, max(0.10, min(prob, p_stress) * (0.72 + 0.28 * retention)))

    # Delta-method and lineup-role sensitive CI95 width
    mc_se = math.sqrt(max(1e-9, prob * (1.0 - prob)) / n)
    sample_n = min(home.sample_n, away.sample_n)
    param_se = 1.0 / math.sqrt(max(4, sample_n * 2))
    xi_unc = 0.5 * (home.xi_uncertainty + away.xi_uncertainty)

    spec = CATALOG_BY_ID.get(cat_id)
    starter_confirmed = True
    if spec and spec.is_player_market and cat_id in ("17", "24"):
        target_key = resolved_player_key or raw_p_name
        target_norm = _normalize_player_slug(target_key)
        for prof in (home.player_profiles or []) + (away.player_profiles or []):
            prof_name = prof.get("player", "")
            if prof_name == target_key or _normalize_player_slug(prof_name) == target_norm:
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
