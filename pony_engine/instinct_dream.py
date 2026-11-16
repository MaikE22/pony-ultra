"""
Etapa 9 & Auto-Mejora Continua (Instincts v2 + Knowledge-Dream Consolidation).
Calcula Brier Score y Log-Loss estrictamente fuera de muestra (out-of-sample),
actualiza la confianza de los Instincts en SQLite y poda patrones degradados.
"""
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from .catalog_40 import asian_handicap_5_state
from .hypergraph_db import PonyHypergraphDB
from .team_aliases import expand_team_alias_tokens, fold_identifier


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


def _normalize_token(text: str) -> str:
    return fold_identifier(text)


def _match_unambiguous_player_record(
    norm_players: Dict[str, Any],
    comb_clean: str,
    comb_tokens: List[str],
) -> Optional[Any]:
    """Resolves a player record strictly without first-surname hijacking."""
    full_matches = [
        (norm_name, p_data)
        for norm_name, p_data in norm_players.items()
        if norm_name and re.search(rf"\b{re.escape(norm_name)}\b", comb_clean)
    ]
    if full_matches:
        full_matches.sort(key=lambda item: len(item[0]), reverse=True)
        return full_matches[0][1]

    surname_matches = [
        p_data
        for norm_name, p_data in norm_players.items()
        if norm_name.split() and len(norm_name.split()[-1]) >= 4 and norm_name.split()[-1] in comb_tokens
    ]
    if len(surname_matches) == 1:
        return surname_matches[0]

    token_matches = [
        p_data
        for norm_name, p_data in norm_players.items()
        if any(t in norm_name.split() for t in comb_tokens if len(t) >= 4)
    ]
    if len(token_matches) == 1:
        return token_matches[0]
    return None


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    try:
        fv = float(val)
        return fv if math.isfinite(fv) else None
    except (ValueError, TypeError):
        return None


def _resolve_player_stat(
    skey: str,
    market_key: str,
    cat_id: str,
    actual_metrics: Dict[str, Any],
) -> Optional[float]:
    stat_field = "shots" if cat_id == "17" else "sot"
    if skey in actual_metrics:
        direct = _safe_float(actual_metrics[skey])
        if direct is not None:
            return direct

    player_stats = actual_metrics.get("player_stats")
    if not isinstance(player_stats, dict) or not player_stats:
        return None

    norm_players: Dict[str, Any] = {_normalize_token(p_name): p_data for p_name, p_data in player_stats.items()}
    skey_clean = _normalize_token(skey)
    mk_clean = _normalize_token(market_key)
    comb_clean = f"{skey_clean} {mk_clean}".strip()
    comb_tokens = [
        t
        for t in comb_clean.split()
        if t not in ("mkt", "cat", "17", "24", "shots", "sot", "remates", "tiros", "al", "arco", "mas", "menos", "de", "over", "under")
        and not t.replace(".", "").isdigit()
    ]

    matched_data = _match_unambiguous_player_record(norm_players, comb_clean, comb_tokens)
    if matched_data is None:
        return None

    if isinstance(matched_data, (int, float)):
        return _safe_float(matched_data)
    if isinstance(matched_data, dict):
        if stat_field in matched_data:
            return _safe_float(matched_data[stat_field])
        if stat_field == "shots":
            for alt in ("remates", "shots_total", "total_shots"):
                if alt in matched_data:
                    return _safe_float(matched_data[alt])
        elif stat_field == "sot":
            for alt in ("shots_on_target", "tiros_a_puerta", "sot_total"):
                if alt in matched_data:
                    return _safe_float(matched_data[alt])
    return None


def _infer_team_side(
    skey: str,
    market_key: str,
    direction: str = "",
    home_tokens: Tuple[str, ...] = (),
    away_tokens: Tuple[str, ...] = (),
) -> Optional[str]:
    """Resolves whether a settlement key/market targets 'home', 'away', or None."""
    d = str(direction or "").strip().lower()
    s_l = str(skey or "").lower()
    comb = f"{s_l} {str(market_key or '').lower()}"
    comb_space = re.sub(r"[^a-z0-9]+", " ", comb).strip()
    comb_u = f" {_normalize_token(comb).upper()} "

    if d in ("1", "home", "local") or s_l.endswith("_home") or "_1x2_home" in s_l or "_dnb_home" in s_l:
        return "home"
    if d in ("2", "away", "visitante") or s_l.endswith("_away") or "_1x2_away" in s_l or "_dnb_away" in s_l:
        return "away"

    h_word = bool(re.search(r"\b(?:home|local)\b", comb_space))
    a_word = bool(re.search(r"\b(?:away|visitante)\b", comb_space))
    if h_word and not a_word:
        return "home"
    if a_word and not h_word:
        return "away"

    shared_toks = set(home_tokens) & set(away_tokens)
    h_unique = sorted([t for t in home_tokens if t not in shared_toks], key=len, reverse=True)
    a_unique = sorted([t for t in away_tokens if t not in shared_toks], key=len, reverse=True)
    h_tok = bool(h_unique) and any(re.search(rf"\b{re.escape(t)}\b", comb_u) for t in h_unique)
    a_tok = bool(a_unique) and any(re.search(rf"\b{re.escape(t)}\b", comb_u) for t in a_unique)
    if h_tok and not a_tok:
        return "home"
    if a_tok and not h_tok:
        return "away"
    return None


def _resolve_saves_stat(
    skey: str,
    market_key: str,
    actual_metrics: Dict[str, Any],
    home_tokens: Tuple[str, ...] = (),
    away_tokens: Tuple[str, ...] = (),
) -> Optional[float]:
    if skey in actual_metrics:
        direct = _safe_float(actual_metrics[skey])
        if direct is not None:
            return direct

    comb_lower = f"{str(skey or '').lower()} {str(market_key or '').lower()}"
    skey_clean = _normalize_token(skey)
    mk_clean = _normalize_token(market_key)
    comb_clean = f"{skey_clean} {mk_clean}".strip()
    noise_tokens = {
        "mkt", "cat", "25", "saves", "atajadas", "arquero",
        "portero", "goalkeeper", "gk", "over", "under", "mas", "menos", "de",
    }
    comb_tokens = [t for t in comb_clean.split() if t not in noise_tokens and not t.replace(".", "").isdigit()]

    player_stats = actual_metrics.get("player_stats")
    if isinstance(player_stats, dict) and player_stats:
        norm_players = {_normalize_token(p_name): p_data for p_name, p_data in player_stats.items()}
        matched_data = _match_unambiguous_player_record(norm_players, comb_clean, comb_tokens)
        if isinstance(matched_data, dict):
            if "saves" in matched_data:
                return _safe_float(matched_data["saves"])
            if "atajadas" in matched_data:
                return _safe_float(matched_data["atajadas"])

    side = _infer_team_side(skey, market_key, "", home_tokens, away_tokens)
    if side == "home" and "saves_h" in actual_metrics:
        return _safe_float(actual_metrics["saves_h"])
    if side == "away" and "saves_a" in actual_metrics:
        return _safe_float(actual_metrics["saves_a"])

    is_explicit_total = any(tok in comb_lower for tok in ("total", "match", "partido", "ambos", "both"))
    no_named_player_hint = side is None and not comb_tokens
    if is_explicit_total or no_named_player_hint:
        if "saves_total" in actual_metrics and actual_metrics["saves_total"] is not None:
            return _safe_float(actual_metrics["saves_total"])
        if actual_metrics.get("saves_h") is not None and actual_metrics.get("saves_a") is not None:
            sh = _safe_float(actual_metrics["saves_h"])
            sa = _safe_float(actual_metrics["saves_a"])
            if sh is not None and sa is not None:
                return sh + sa
        if isinstance(player_stats, dict):
            gk_vals = []
            for p_data in player_stats.values():
                if isinstance(p_data, dict) and p_data.get("position") in ("GK", "POR", "ARQ"):
                    v = _safe_float(p_data.get("saves") if "saves" in p_data else p_data.get("atajadas"))
                    if v is not None:
                        gk_vals.append(v)
            if gk_vals and is_explicit_total:
                return sum(gk_vals)
            if len(gk_vals) == 1:
                return gk_vals[0]
    return None


def _resolve_pair_total(m: Dict[str, Any], total_keys: Tuple[str, ...], h_keys: Tuple[str, ...], a_keys: Tuple[str, ...]) -> Optional[float]:
    """Resolves a total metric only if explicit total or both team metrics are present (NULL != 0)."""
    for tk in total_keys:
        if tk in m and m[tk] is not None:
            try:
                return float(m[tk])
            except (TypeError, ValueError):
                pass
    hv = None
    for hk in h_keys:
        if hk in m and m[hk] is not None:
            try:
                hv = float(m[hk])
                break
            except (TypeError, ValueError):
                pass
    av = None
    for ak in a_keys:
        if ak in m and m[ak] is not None:
            try:
                av = float(m[ak])
                break
            except (TypeError, ValueError):
                pass
    if hv is not None and av is not None:
        return hv + av
    return None


def _resolve_first(m: Dict[str, Any], *keys: str) -> Optional[float]:
    for k in keys:
        if k in m and m[k] is not None:
            try:
                return float(m[k])
            except (TypeError, ValueError):
                pass
    return None


CAT_METRIC_MAP: Dict[str, Tuple[str, Optional[Callable[..., Any]]]] = {
    # 01 1X2
    "01": ("goals_result", lambda m: ("1" if m["goals_h"] > m["goals_a"] else ("2" if m["goals_a"] > m["goals_h"] else "x")) if (m.get("goals_h") is not None and m.get("goals_a") is not None) else None),
    # 02 Doble Oportunidad
    "02": ("double_chance", lambda m: (m["goals_h"], m["goals_a"]) if (m.get("goals_h") is not None and m.get("goals_a") is not None) else None),
    # 03 DNB (Draw No Bet)
    "03": ("dnb", lambda m: (m["goals_h"], m["goals_a"]) if (m.get("goals_h") is not None and m.get("goals_a") is not None) else None),
    # 04 Ambos Marcan (BTTS)
    "04": ("btts", lambda m: (m["goals_h"] >= 1 and m["goals_a"] >= 1) if (m.get("goals_h") is not None and m.get("goals_a") is not None) else None),
    # 05 Goles Más/Menos
    "05": ("goals_total", lambda m: _resolve_pair_total(m, ("goals_total",), ("goals_h",), ("goals_a",))),
    # 06 Hándicap Asiático
    "06": ("handicap", lambda m: (float(m["goals_h"]) - float(m["goals_a"])) if (m.get("goals_h") is not None and m.get("goals_a") is not None) else None),
    # 07 Córners Totales
    "07": ("corners_total", lambda m: _resolve_pair_total(m, ("corners_total",), ("corners_h",), ("corners_a",))),
    # 08 Córners Equipo
    "08": ("corners_team", lambda m: (m["corners_h"], m["corners_a"]) if (m.get("corners_h") is not None and m.get("corners_a") is not None) else None),
    # 09 Tarjetas Totales
    "09": ("cards_total", lambda m: _resolve_pair_total(m, ("cards_total",), ("cards_h",), ("cards_a",))),
    # 10 Tarjetas Equipo
    "10": ("cards_team", lambda m: (m["cards_h"], m["cards_a"]) if (m.get("cards_h") is not None and m.get("cards_a") is not None) else None),
    # 11-16 Remates
    "11": ("shots_h", lambda m: _resolve_first(m, "shots_h", "shots_h_alt_feed")),
    "12": ("shots_a", lambda m: _resolve_first(m, "shots_a", "shots_a_alt_feed")),
    "13": ("shots_total", lambda m: _resolve_pair_total(m, ("shots_total", "shots_total_alt_feed"), ("shots_h", "shots_h_alt_feed"), ("shots_a", "shots_a_alt_feed"))),
    "14": ("shots_h", lambda m: _resolve_first(m, "shots_h", "shots_h_alt_feed")),
    "15": ("shots_a", lambda m: _resolve_first(m, "shots_a", "shots_a_alt_feed")),
    "16": ("shots_total", lambda m: _resolve_pair_total(m, ("shots_total", "shots_total_alt_feed"), ("shots_h", "shots_h_alt_feed"), ("shots_a", "shots_a_alt_feed"))),
    # 17 Remates Jugador
    "17": ("shots_player", None),
    # 18-23 SOT
    "18": ("sot_h", None),
    "19": ("sot_a", None),
    "20": ("sot_total", lambda m: _resolve_pair_total(m, ("sot_total",), ("sot_h",), ("sot_a",))),
    "21": ("sot_h", None),
    "22": ("sot_a", None),
    "23": ("sot_total", lambda m: _resolve_pair_total(m, ("sot_total",), ("sot_h",), ("sot_a",))),
    # 24 SOT Jugador
    "24": ("sot_player", None),
    # 25 Atajadas Arquero
    "25": ("saves", lambda m: _resolve_pair_total(m, ("saves_total",), ("saves_h",), ("saves_a",))),
    # 26-28 Faltas
    "26": ("fouls_total", lambda m: _resolve_pair_total(m, ("fouls_total",), ("fouls_h",), ("fouls_a",))),
    "27": ("fouls_h", None),
    "28": ("fouls_a", None),
    # 29-31 Saques de Meta
    "29": ("goal_kicks_h", lambda m: _resolve_first(m, "goal_kicks_h", "gkicks_h")),
    "30": ("goal_kicks_a", lambda m: _resolve_first(m, "goal_kicks_a", "gkicks_a")),
    "31": ("goal_kicks_total", lambda m: _resolve_pair_total(m, ("goal_kicks_total", "gkicks_total"), ("goal_kicks_h", "gkicks_h"), ("goal_kicks_a", "gkicks_a"))),
    # 32-34 Saques de Banda
    "32": ("throw_ins_h", lambda m: _resolve_first(m, "throw_ins_h", "throwins_h")),
    "33": ("throw_ins_a", lambda m: _resolve_first(m, "throw_ins_a", "throwins_a")),
    "34": ("throw_ins_total", lambda m: _resolve_pair_total(m, ("throw_ins_total", "throwins_total"), ("throw_ins_h", "throwins_h"), ("throw_ins_a", "throwins_a"))),
    # 35-37 Entradas
    "35": ("tackles_h", None),
    "36": ("tackles_a", None),
    "37": ("tackles_total", lambda m: _resolve_pair_total(m, ("tackles_total",), ("tackles_h",), ("tackles_a",))),
    # 38-40 Pases
    "38": ("passes_h", lambda m: _resolve_first(m, "passes_h", "passes_completed_h", "passes_attempted_h")),
    "39": ("passes_a", lambda m: _resolve_first(m, "passes_a", "passes_completed_a", "passes_attempted_a")),
    "40": ("passes_total", lambda m: _resolve_pair_total(m, ("passes_total",), ("passes_h", "passes_completed_h", "passes_attempted_h"), ("passes_a", "passes_completed_a", "passes_attempted_a"))),
}


def _auto_settle_from_actual_metrics(
    conn: Any,
    run_id: str,
    actual_metrics: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Auto-resolves frozen SQLite predictions against verified FT_90 actual_metrics when evaluated_outcomes is empty."""
    if not actual_metrics:
        return []
    try:
        rows = conn.execute(
            "SELECT selection_key, category_id, line, direction, probability_mass, market_key FROM predictions WHERE run_id = ?",
            (run_id,),
        ).fetchall()
    except Exception:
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

    home_tokens: Tuple[str, ...] = ()
    away_tokens: Tuple[str, ...] = ()
    try:
        team_row = conn.execute(
            "SELECT f.home_team, f.away_team FROM runs r JOIN fixtures f ON r.fixture_id = f.fixture_id WHERE r.run_id = ?",
            (run_id,),
        ).fetchone()
        if team_row:
            home_tokens = tuple(expand_team_alias_tokens(team_row["home_team"]))
            away_tokens = tuple(expand_team_alias_tokens(team_row["away_team"]))
    except Exception:
        pass

    cat_metric_map = CAT_METRIC_MAP

    settled: List[Dict[str, Any]] = []
    # Prioritize Top 3 if present, otherwise settle all evaluable predictions
    target_rows = [r for r in rows if r["selection_key"] in top3_keys] or list(rows)

    has_goals = actual_metrics.get("goals_h") is not None and actual_metrics.get("goals_a") is not None
    gh = float(actual_metrics["goals_h"]) if has_goals else 0.0
    ga = float(actual_metrics["goals_a"]) if has_goals else 0.0
    diff = gh - ga

    for r in target_rows:
        skey = r["selection_key"]
        cat_id = str(r["category_id"]).zfill(2)
        line = r["line"]
        direction = str(r["direction"] or "").lower()
        prob = float(r["probability_mass"])
        rank = (top3_keys.index(skey) + 1) if skey in top3_keys else None
        market_key = str(r["market_key"] if "market_key" in r.keys() else "")

        outcome: Optional[float] = None
        status: str = "WIN"

        # Direct override from actual_metrics if selection_key is explicitly provided
        direct_val = _safe_float(actual_metrics.get(skey)) if skey in actual_metrics else None
        if direct_val is not None and line is not None:
            sv = direct_val
            lv = float(line)
            if abs(sv - lv) < 1e-9:
                outcome = 0.5
                status = "PUSH"
            elif (direction == "over" and sv > lv) or (direction == "under" and sv < lv):
                outcome = 1.0
                status = "WIN"
            else:
                outcome = 0.0
                status = "LOSS"

        elif cat_id in ("01", "02", "03", "04", "06") and not has_goals:
            continue

        elif cat_id == "01":  # 1X2
            is_draw = direction in ("x", "draw", "empate") or skey.endswith("_draw") or "_1x2_draw" in skey or skey.endswith("_x")
            side = None if is_draw else _infer_team_side(skey, market_key, direction, home_tokens, away_tokens)
            if is_draw:
                outcome = 1.0 if diff == 0 else 0.0
            elif side == "home":
                outcome = 1.0 if diff > 0 else 0.0
            elif side == "away":
                outcome = 1.0 if diff < 0 else 0.0
            if outcome is not None:
                status = "WIN" if outcome == 1.0 else "LOSS"

        elif cat_id == "02":  # Doble Oportunidad
            is_1x = direction in ("1x", "home_draw", "home_or_draw", "1_x") or "1x" in skey or "home_draw" in skey or "home_or_draw" in skey
            is_x2 = direction in ("x2", "away_draw", "draw_or_away", "x_2") or "x2" in skey or "away_draw" in skey or "draw_or_away" in skey
            is_12 = direction in ("12", "home_away", "home_or_away", "1_2") or "12" in skey or "home_away" in skey or "home_or_away" in skey
            if is_1x:
                outcome = 1.0 if diff >= 0 else 0.0
            elif is_x2:
                outcome = 1.0 if diff <= 0 else 0.0
            elif is_12:
                outcome = 1.0 if diff != 0 else 0.0
            if outcome is not None:
                status = "WIN" if outcome == 1.0 else "LOSS"

        elif cat_id == "03":  # DNB
            if diff == 0:
                outcome = 0.5
                status = "PUSH"
            else:
                side = _infer_team_side(skey, market_key, direction, home_tokens, away_tokens)
                if side == "home":
                    outcome = 1.0 if diff > 0 else 0.0
                elif side == "away":
                    outcome = 1.0 if diff < 0 else 0.0
                if outcome is not None:
                    status = "WIN" if outcome == 1.0 else "LOSS"

        elif cat_id == "04":  # BTTS
            btts_yes = (gh >= 1 and ga >= 1)
            is_yes: Optional[bool] = None
            if direction in ("yes", "si", "sí"):
                is_yes = True
            elif direction == "no":
                is_yes = False
            else:
                s_toks = set(re.split(r"[^a-z0-9áéíóúñ]+", skey.lower()))
                if (s_toks & {"yes", "si", "sí"}) and "no" not in s_toks:
                    is_yes = True
                elif "no" in s_toks and not (s_toks & {"yes", "si", "sí"}):
                    is_yes = False
            if is_yes is not None:
                outcome = 1.0 if (is_yes and btts_yes) or ((not is_yes) and (not btts_yes)) else 0.0
                status = "WIN" if outcome == 1.0 else "LOSS"

        elif cat_id == "06":  # Hándicap Asiático
            ah_dir = direction if direction in ("home", "away", "local", "visitante", "1", "2") else ""
            side = _infer_team_side(skey, market_key, ah_dir, home_tokens, away_tokens)
            if side in ("home", "away"):
                target_diff = int(diff if side == "home" else -diff)
                lv = float(line or 0.0)
                state = asian_handicap_5_state(target_diff, lv)
                status = state
                if state == "FULL_WIN":
                    outcome = 1.0
                elif state == "HALF_WIN":
                    outcome = 0.75
                elif state == "PUSH":
                    outcome = 0.5
                elif state == "HALF_LOSS":
                    outcome = 0.25
                else:
                    outcome = 0.0

        elif cat_id in ("17", "24"):  # Remates y SOT de Jugador
            stat_val = _resolve_player_stat(skey, market_key, cat_id, actual_metrics)
            if stat_val is not None and line is not None:
                sv = _safe_float(stat_val)
                lv = _safe_float(line)
                if sv is not None and lv is not None:
                    if abs(sv - lv) < 1e-9:
                        outcome = 0.5
                        status = "PUSH"
                    elif (direction == "over" and sv > lv) or (direction == "under" and sv < lv):
                        outcome = 1.0
                        status = "WIN"
                    else:
                        outcome = 0.0
                        status = "LOSS"

        elif cat_id == "25":  # Atajadas Arquero
            stat_val = _resolve_saves_stat(skey, market_key, actual_metrics, home_tokens=home_tokens, away_tokens=away_tokens)
            if stat_val is not None and line is not None:
                sv = _safe_float(stat_val)
                lv = _safe_float(line)
                if sv is not None and lv is not None:
                    if abs(sv - lv) < 1e-9:
                        outcome = 0.5
                        status = "PUSH"
                    elif (direction == "over" and sv > lv) or (direction == "under" and sv < lv):
                        outcome = 1.0
                        status = "WIN"
                    else:
                        outcome = 0.0
                        status = "LOSS"

        elif cat_id in ("08", "10"):  # Córners y Tarjetas Equipo
            side = _infer_team_side(skey, market_key, "", home_tokens, away_tokens)
            if side in ("home", "away"):
                if cat_id == "08":
                    stat_val = actual_metrics.get("corners_h" if side == "home" else "corners_a")
                else:
                    stat_val = actual_metrics.get("cards_h" if side == "home" else "cards_a")
                if stat_val is not None and line is not None:
                    sv = _safe_float(stat_val)
                    if sv is not None:
                        lv = float(line)
                        if abs(sv - lv) < 1e-9:
                            outcome = 0.5
                            status = "PUSH"
                        elif (direction == "over" and sv > lv) or (direction == "under" and sv < lv):
                            outcome = 1.0
                            status = "WIN"
                        else:
                            outcome = 0.0
                            status = "LOSS"

        else:
            # 05, 07, 09, 11-16, 18-23, 26-28, 29-40
            stat_val = None
            if cat_id in cat_metric_map:
                m_key, fn = cat_metric_map[cat_id]
                if m_key in actual_metrics and actual_metrics[m_key] is not None:
                    stat_val = actual_metrics[m_key]
                elif fn is not None:
                    try:
                        stat_val = fn(actual_metrics)
                    except Exception:
                        stat_val = None

            if stat_val is None and cat_id in ("11", "14"):
                stat_val = actual_metrics.get("shots_h_alt_feed")
            elif stat_val is None and cat_id in ("12", "15"):
                stat_val = actual_metrics.get("shots_a_alt_feed")
            elif stat_val is None and cat_id in ("13", "16"):
                stat_val = actual_metrics.get("shots_total_alt_feed")
            elif stat_val is None and cat_id == "38":
                stat_val = actual_metrics.get("passes_completed_h", actual_metrics.get("passes_attempted_h"))
            elif stat_val is None and cat_id == "39":
                stat_val = actual_metrics.get("passes_completed_a", actual_metrics.get("passes_attempted_a"))

            if stat_val is not None and line is not None:
                sv = _safe_float(stat_val)
                lv = _safe_float(line)
                if sv is not None and lv is not None:
                    if abs(sv - lv) < 1e-9:
                        outcome = 0.5
                        status = "PUSH"
                    elif (direction == "over" and sv > lv) or (direction == "under" and sv < lv):
                        outcome = 1.0
                        status = "WIN"
                    else:
                        outcome = 0.0
                        status = "LOSS"

        if outcome is None:
            continue

        settled.append(
            {
                "selection_key": skey,
                "category_id": cat_id,
                "pick_rank": rank,
                "probability": prob,
                "actual_outcome": outcome,
                "settlement_status": status,
            }
        )
    return settled


_INSTINCT_DOMAIN_CATS: Dict[str, Tuple[str, ...]] = {
    "sot_bounded_by_shots": ("17", "18", "19", "20", "21", "22", "23", "24"),
    "corners_depend_on_game_state": ("07", "08"),
    "goal_kicks_from_off_target_shots": ("29", "30", "31"),
    "cards_require_referee_and_tempo_friction": ("09", "10", "26", "27", "28"),
    "shots_overdispersion_negative_binomial": ("11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24"),
    "blocked_shots_count_in_17_not_24": ("07", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24"),
    "xg_vs_goals_small_sample_divergence": ("01", "02", "03", "04", "05", "06"),
    "defensive_collapse_vs_shot_block": ("04", "05", "18", "19", "20", "24", "25"),
    "set_piece_primary_role_hierarchy": ("17", "24"),
    "blowout_halftime_throttle_asymmetry": ("11", "12", "13", "18", "19", "20"),
    "inst_11_market_line_divergence_guard": ("07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "18", "19", "20", "21", "22", "23"),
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
    1. Scores frozen predictions against verified actuals (Brier, Log-loss, BSS, ECE).
    2. Reinforces or decays ONLY run-relevant Instincts idempotently per (fixture_id, run_id)
       (preventing duplicate-audit drift or global inflation to 0.99).
    3. Adds new validated lessons with collision-free IDs and prunes instincts < 0.35.
    """
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with db._connect() as conn:
        already_audited = (
            conn.execute(
                "SELECT 1 FROM actuals_evaluations WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchone()
            is not None
        )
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

        # Idempotent, domain-scoped Bayesian reinforcement / decay (never drifts unrelated or re-audited runs)
        if scores["n"] > 0 and not already_audited:
            settled_cats = {
                str(o.get("category_id") or "").zfill(2)
                for o in outcomes_to_score
                if o.get("category_id")
            }
            if not settled_cats:
                pred_cats = conn.execute(
                    "SELECT DISTINCT category_id FROM predictions WHERE run_id = ?",
                    (run_id,),
                ).fetchall()
                settled_cats = {str(r["category_id"]).zfill(2) for r in pred_cats if r["category_id"]}
            brier_val = scores["brier_score"]
            empirical_drift = 0.012 if brier_val <= 0.18 else (-0.025 if brier_val >= 0.28 else 0.0)
            if abs(empirical_drift) > 1e-6:
                active_rows = conn.execute(
                    "SELECT pattern_key, confidence, evidence_count FROM instincts WHERE active = 1"
                ).fetchall()
                lesson_keys = {l.get("pattern_key") for l in new_lessons}
                for a_row in active_rows:
                    pkey = a_row["pattern_key"]
                    if pkey in lesson_keys:
                        continue
                    rel_cats = _INSTINCT_DOMAIN_CATS.get(pkey)
                    if rel_cats and settled_cats and not (settled_cats & set(rel_cats)):
                        continue
                    ev_cnt = max(1, int(a_row["evidence_count"]))
                    damped_step = empirical_drift / math.sqrt(ev_cnt + 2.0)
                    max_cap = 0.96 if empirical_drift > 0 else 0.99
                    cur_conf = float(a_row["confidence"])
                    if empirical_drift > 0 and cur_conf >= max_cap:
                        continue
                    upd_conf = min(max_cap, max(0.05, cur_conf + damped_step))
                    conn.execute(
                        "UPDATE instincts SET confidence = ?, evidence_count = ?, updated_at_utc = ? WHERE pattern_key = ?",
                        (round(upd_conf, 4), ev_cnt + 1, now_utc, pkey),
                    )

        # Update or insert learned instincts with collision-free hash IDs & Bayesian damping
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
                inst_id = f"inst_{hashlib.sha256(pkey.encode('utf-8')).hexdigest()[:16]}"
                conn.execute(
                    """
                    INSERT INTO instincts (instinct_id, pattern_key, rule_text, confidence, evidence_count, active, updated_at_utc)
                    VALUES (?, ?, ?, ?, 1, 1, ?)
                    """,
                    (inst_id, pkey, rule, round(min(0.99, max(0.50, 0.65 + delta)), 4), now_utc),
                )

        # Prune degraded instincts
        pruned = conn.execute("UPDATE instincts SET active = 0 WHERE confidence < 0.35").rowcount

    try:
        from .sentry_telemetry import log_sentry, record_sentry_metric

        if scores.get("n", 0) > 0:
            record_sentry_metric("distribution", "pony.postmortem.brier", float(scores["brier_score"]), unit="none", attributes={"fixture_id": fixture_id})
            record_sentry_metric("gauge", "pony.postmortem.hit_rate", float(scores["hit_rate"]), unit="ratio", attributes={"fixture_id": fixture_id})
            log_sentry("info", "pony.postmortem.complete", fixture_id=fixture_id, run_id=run_id, brier=scores["brier_score"], hit_rate=scores["hit_rate"], n=scores["n"])
    except Exception:
        pass

    return {
        "fixture_id": fixture_id,
        "run_id": run_id,
        "already_audited": already_audited,
        "calibration": scores,
        "evaluated_outcomes": outcomes_to_score,
        "pruned_instincts": pruned,
        "active_instincts_count": len(db.get_active_instincts()),
    }
