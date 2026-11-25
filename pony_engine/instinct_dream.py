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
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .catalog_40 import asian_handicap_5_state
from .hypergraph_db import PonyHypergraphDB
from .team_aliases import canonical_team_name, expand_team_alias_tokens, fold_identifier

BASE_DIR = Path(__file__).resolve().parent.parent

_TEAM_3LETTER_CODES: Dict[str, Tuple[str, ...]] = {
    "germany": ("GER", "DEU"),
    "netherlands": ("NED", "NLD"),
    "greece": ("GRE", "GRC"),
    "serbia": ("SRB",),
    "spain": ("ESP", "SPA"),
    "england": ("ENG",),
    "france": ("FRA",),
    "italy": ("ITA",),
    "portugal": ("POR", "PRT"),
    "denmark": ("DEN", "DNK"),
    "belgium": ("BEL",),
    "croatia": ("CRO", "HRV"),
    "scotland": ("SCO",),
    "north macedonia": ("MKD",),
    "norway": ("NOR",),
    "wales": ("WAL",),
    "austria": ("AUT",),
    "ireland": ("IRL", "ROI"),
    "northern ireland": ("NIR",),
    "switzerland": ("SUI", "CHE"),
    "sweden": ("SWE",),
    "poland": ("POL",),
    "hungary": ("HUN",),
    "turkey": ("TUR",),
    "czech republic": ("CZE",),
    "romania": ("ROU", "ROM"),
    "ukraine": ("UKR",),
    "slovenia": ("SVN", "SLO"),
    "slovakia": ("SVK",),
    "finland": ("FIN",),
    "iceland": ("ISL",),
    "bosnia and herzegovina": ("BIH",),
    "luxembourg": ("LUX",),
    "albania": ("ALB",),
    "georgia": ("GEO",),
    "israel": ("ISR",),
    "kosovo": ("KOS", "KVX"),
    "montenegro": ("MNE",),
    "estonia": ("EST",),
    "latvia": ("LVA",),
    "lithuania": ("LTU",),
    "cyprus": ("CYP",),
    "malta": ("MLT",),
    "andorra": ("AND",),
    "faroe islands": ("FRO",),
    "gibraltar": ("GIB",),
    "kazakhstan": ("KAZ",),
    "armenia": ("ARM",),
    "azerbaijan": ("AZE",),
    "belarus": ("BLR",),
    "moldova": ("MDA",),
    "san marino": ("SMR",),
    "liechtenstein": ("LIE",),
    "russia": ("RUS",),
    "brazil": ("BRA",),
    "argentina": ("ARG",),
    "colombia": ("COL",),
    "peru": ("PER",),
    "bolivia": ("BOL",),
    "chile": ("CHI",),
    "ecuador": ("ECU",),
    "uruguay": ("URU",),
    "paraguay": ("PAR",),
    "venezuela": ("VEN",),
    "mexico": ("MEX",),
    "usa": ("USA",),
    "canada": ("CAN",),
    "japan": ("JPN",),
    "south korea": ("KOR",),
    "morocco": ("MAR",),
    "senegal": ("SEN",),
    "egypt": ("EGY",),
    "ivory coast": ("CIV",),
    "south africa": ("RSA",),
    "algeria": ("ALG",),
    "tunisia": ("TUN",),
    "cameroon": ("CMR",),
    "nigeria": ("NGA",),
    "ghana": ("GHA",),
    "new zealand": ("NZL",),
    "australia": ("AUS",),
    "saudi arabia": ("KSA",),
    "qatar": ("QAT",),
    "india": ("IND",),
    "maldives": ("MDV",),
    "paris saint germain": ("PSG",),
    "borussia dortmund": ("BVB",),
    "bayern munich": ("FCB",),
    "real madrid": ("RMA",),
    "barcelona": ("BAR",),
    "atletico madrid": ("ATM",),
    "manchester city": ("MCI",),
    "manchester united": ("MUN",),
    "inter milan": ("INT",),
    "ac milan": ("MIL",),
    "eintracht frankfurt": ("SGE",),
    "rb leipzig": ("RBL",),
    "bayer leverkusen": ("B04",),
    "napoli": ("NAP",),
    "ssc napoli": ("NAP",),
    "as roma": ("ROM",),
    "roma": ("ROM",),
    "juventus": ("JUV",),
    "arsenal": ("ARS",),
    "chelsea": ("CHE",),
    "liverpool": ("LIV",),
}
_AMBIGUOUS_PROSE_CODES = frozenset({"POR", "AND", "CON", "SIN", "DEL", "LAS", "LOS", "FOR", "THE", "ALL", "WIN", "OUT", "OFF"})
_SKEY_RESERVED_CODES = frozenset({"MKT", "CAT", "WIN", "YES", "DNB", "SOT", "ALL", "ALT", "TOT", " match"})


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
        if str(p.get("settlement_status", "")).strip().upper() in ("PUSH", "VOID", "DNP_VOID"):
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
    noise_tokens: Optional[Set[str]] = None,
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

    # Initial + surname match (e.g., "a isak" -> "alexander isak", "k de bruyne" / "k bruyne" -> "kevin de bruyne")
    init_matches = []
    for norm_name, p_data in norm_players.items():
        parts = norm_name.split()
        if len(parts) >= 2 and len(parts[-1]) >= 3:
            init_sur = f"{parts[0][0]} {parts[-1]}"
            init_tail = f"{parts[0][0]} {' '.join(parts[1:])}"
            if re.search(rf"\b{re.escape(init_sur)}\b", comb_clean) or (
                init_tail != init_sur and re.search(rf"\b{re.escape(init_tail)}\b", comb_clean)
            ):
                init_matches.append(p_data)
    if len(init_matches) == 1:
        return init_matches[0]

    excl = noise_tokens or set()
    surname_matches = [
        p_data
        for norm_name, p_data in norm_players.items()
        if norm_name.split()
        and len(norm_name.split()[-1]) >= 3
        and norm_name.split()[-1] not in excl
        and norm_name.split()[-1] in comb_tokens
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


def _is_player_dnp(p_data: Any) -> bool:
    """Returns True when a player record explicitly indicates DNP / 0 minutes played (Opta/Betano VOID -> PUSH)."""
    if not isinstance(p_data, dict):
        return False
    if p_data.get("dnp") is True or p_data.get("did_not_play") is True:
        return True
    if p_data.get("played") is False or p_data.get("participated") is False:
        return True
    st = str(p_data.get("status") or p_data.get("participation") or "").strip().upper()
    if st in ("DNP", "DID_NOT_PLAY", "VOID", "DNP_VOID", "UNUSED_SUB", "ABSENT", "OUT"):
        return True
    for mk in ("minutes", "mins", "minutes_played", "mins_played"):
        if mk in p_data and p_data[mk] is not None and not isinstance(p_data[mk], bool):
            try:
                if float(p_data[mk]) <= 0.0:
                    return True
            except (TypeError, ValueError):
                pass
    return False


def _extract_player_stats_dict(actual_metrics: Dict[str, Any]) -> Dict[str, Any]:
    """Merges `player_stats` and `players` across dict or list-of-dicts layouts cleanly."""
    merged: Dict[str, Any] = {}
    for key in ("players", "player_stats"):
        raw = actual_metrics.get(key)
        if isinstance(raw, dict):
            for p_nm, p_val in raw.items():
                if str(p_nm).strip():
                    merged[str(p_nm).strip()] = p_val
        elif isinstance(raw, list):
            for item in raw:
                if isinstance(item, dict):
                    p_nm = str(item.get("player") or item.get("player_name") or item.get("name") or "").strip()
                    if p_nm:
                        merged[p_nm] = item
    return merged


def _expand_team_codes(team_name: str) -> Tuple[str, ...]:
    canon = canonical_team_name(team_name)
    folded = _normalize_token(team_name)
    codes: Set[str] = set()
    for key in (canon, folded):
        if key in _TEAM_3LETTER_CODES:
            codes.update(_TEAM_3LETTER_CODES[key])
    return tuple(sorted(codes))


def _settle_over_under(sv: float, lv: float, direction: str) -> Tuple[Optional[float], str]:
    """Settles an Over/Under line only when direction is explicitly 'over' or 'under'."""
    if direction not in ("over", "under"):
        return None, ""
    if abs(sv - lv) < 1e-9:
        return 0.5, "PUSH"
    if (direction == "over" and sv > lv) or (direction == "under" and sv < lv):
        return 1.0, "WIN"
    return 0.0, "LOSS"


_PLAYER_NOISE_TOKENS = frozenset({
    "mkt", "cat", "17", "24", "shots", "sot", "remates", "tiros", "al", "arco",
    "mas", "menos", "de", "over", "under", "player", "jugador", "jugadora",
    "ft", "90", "ft90", "dnp", "void", "home", "away", "local", "visitante",
    "puerta", "total", "partido", "match",
})
_FLAT_TEAM_STAT_SUFFIXES = frozenset({
    "h", "a", "home", "away", "local", "visitante", "total", "match", "partido",
    "h alt feed", "a alt feed", "total alt feed",
})


def _resolve_player_stat_with_dnp(
    skey: str,
    market_key: str,
    cat_id: str,
    actual_metrics: Dict[str, Any],
    hint_player_name: str = "",
) -> Tuple[Optional[float], bool]:
    stat_field = "shots" if cat_id == "17" else "sot"
    if skey in actual_metrics:
        raw_direct = actual_metrics[skey]
        if _is_player_dnp(raw_direct):
            return None, True
        direct = _safe_float(raw_direct)
        if direct is not None:
            return direct, False

    skey_clean = _normalize_token(skey)
    mk_clean = _normalize_token(market_key)
    hint_clean = _normalize_token(hint_player_name)
    comb_clean = " ".join(x for x in (skey_clean, mk_clean, hint_clean) if x).strip()
    comb_tokens = [
        t
        for t in comb_clean.split()
        if t not in _PLAYER_NOISE_TOKENS and not t.replace(".", "").isdigit()
    ]

    player_stats = _extract_player_stats_dict(actual_metrics)
    if player_stats:
        norm_players: Dict[str, Any] = {_normalize_token(p_name): p_data for p_name, p_data in player_stats.items()}
        matched_data = _match_unambiguous_player_record(
            norm_players,
            comb_clean,
            comb_tokens,
            noise_tokens=set(_PLAYER_NOISE_TOKENS),
        )
        if matched_data is not None:
            if _is_player_dnp(matched_data):
                return None, True
            if isinstance(matched_data, (int, float)):
                return _safe_float(matched_data), False
            if isinstance(matched_data, (list, tuple)):
                p_idx = 0 if cat_id == "17" else 1
                if len(matched_data) > p_idx:
                    return _safe_float(matched_data[p_idx]), False
            if isinstance(matched_data, dict):
                if stat_field in matched_data:
                    return _safe_float(matched_data[stat_field]), False
                if stat_field == "shots":
                    for alt in ("remates", "shots_total", "total_shots"):
                        if alt in matched_data:
                            return _safe_float(matched_data[alt]), False
                elif stat_field == "sot":
                    for alt in ("shots_on_target", "tiros_a_puerta", "sot_total"):
                        if alt in matched_data:
                            return _safe_float(matched_data[alt]), False

    # Flat-key fallback (e.g. "shots_ruben": 2, "sot_snoeijs": 1)
    prefixes = ("shots_", "remates_") if cat_id == "17" else ("sot_", "tiros_arco_")
    flat_players: Dict[str, Any] = {}
    for k, v in actual_metrics.items():
        k_low = str(k).strip().lower()
        for pref in prefixes:
            if k_low.startswith(pref):
                rem = _normalize_token(k_low[len(pref):])
                if rem and rem not in _FLAT_TEAM_STAT_SUFFIXES:
                    flat_players[rem] = v
                break
    if flat_players:
        matched_flat = _match_unambiguous_player_record(
            flat_players,
            comb_clean,
            comb_tokens,
            noise_tokens=set(_PLAYER_NOISE_TOKENS),
        )
        if matched_flat is not None:
            if _is_player_dnp(matched_flat):
                return None, True
            if isinstance(matched_flat, dict):
                return _safe_float(matched_flat.get(stat_field)), False
            return _safe_float(matched_flat), False

    return None, False


def _resolve_player_stat(
    skey: str,
    market_key: str,
    cat_id: str,
    actual_metrics: Dict[str, Any],
) -> Optional[float]:
    val, _ = _resolve_player_stat_with_dnp(skey, market_key, cat_id, actual_metrics)
    return val


def _infer_team_side(
    skey: str,
    market_key: str,
    direction: str = "",
    home_tokens: Tuple[str, ...] = (),
    away_tokens: Tuple[str, ...] = (),
    home_codes: Tuple[str, ...] = (),
    away_codes: Tuple[str, ...] = (),
    hint_target: str = "",
) -> Optional[str]:
    """Resolves whether a settlement key/market targets 'home', 'away', or None."""
    ht = str(hint_target or "").strip().lower()
    if ht in ("home", "local", "1"):
        return "home"
    if ht in ("away", "visitante", "2"):
        return "away"

    d = str(direction or "").strip().lower()
    s_l = str(skey or "").lower()
    comb = f"{s_l} {str(market_key or '').lower()} {ht}".strip()
    comb_space = re.sub(r"[^a-z0-9]+", " ", comb).strip()
    comb_u = f" {_normalize_token(comb).upper()} "
    skey_u = f" {_normalize_token(skey).upper()} "

    if (
        d in ("1", "home", "local", "dnb_1", "home_dnb", "local_dnb")
        or s_l.endswith(("_home", "_dnb_1", "_1x2_1", "_match_1"))
        or "_1x2_home" in s_l
        or "_dnb_home" in s_l
    ):
        return "home"
    if (
        d in ("2", "away", "visitante", "dnb_2", "away_dnb", "visitante_dnb")
        or s_l.endswith(("_away", "_dnb_2", "_1x2_2", "_match_2"))
        or "_1x2_away" in s_l
        or "_dnb_away" in s_l
    ):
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

    # 3-letter FIFA/UEFA/club code fallback (checked on selection_key first, then unambiguous prose)
    shared_codes = set(home_codes) & set(away_codes)
    h_codes_u = [c for c in home_codes if c not in shared_codes and c not in _SKEY_RESERVED_CODES]
    a_codes_u = [c for c in away_codes if c not in shared_codes and c not in _SKEY_RESERVED_CODES]
    if h_codes_u or a_codes_u:
        h_sc = any(re.search(rf"\b{re.escape(c)}\b", skey_u) for c in h_codes_u)
        a_sc = any(re.search(rf"\b{re.escape(c)}\b", skey_u) for c in a_codes_u)
        if h_sc and not a_sc:
            return "home"
        if a_sc and not h_sc:
            return "away"
        ht_u = f" {_normalize_token(hint_target).upper()} " if hint_target else ""
        if ht_u:
            h_hc = any(re.search(rf"\b{re.escape(c)}\b", ht_u) for c in h_codes_u)
            a_hc = any(re.search(rf"\b{re.escape(c)}\b", ht_u) for c in a_codes_u)
            if h_hc and not a_hc:
                return "home"
            if a_hc and not h_hc:
                return "away"
        h_pc = any(c not in _AMBIGUOUS_PROSE_CODES and re.search(rf"\b{re.escape(c)}\b", comb_u) for c in h_codes_u)
        a_pc = any(c not in _AMBIGUOUS_PROSE_CODES and re.search(rf"\b{re.escape(c)}\b", comb_u) for c in a_codes_u)
        if h_pc and not a_pc:
            return "home"
        if a_pc and not h_pc:
            return "away"

    return None


def _load_run_settlement_hints(
    conn: Any,
    run_id: str,
    home_tokens: Tuple[str, ...] = (),
    away_tokens: Tuple[str, ...] = (),
    home_codes: Tuple[str, ...] = (),
    away_codes: Tuple[str, ...] = (),
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, str]]:
    """
    Loads read-only per-selection hints (`target`, `player_name`) and player->side mappings
    from `runs/<run_id>/input_bundle.json` (when present) and SQLite `nodes` (`N_PLAYER_*`).
    """
    offer_hints: Dict[str, Dict[str, Any]] = {}
    player_full_sides: Dict[str, str] = {}
    surname_sides: Dict[str, Set[str]] = {}

    def _register_player(raw_name: str, side: str) -> None:
        norm = _normalize_token(raw_name)
        if not norm or side not in ("home", "away"):
            return
        player_full_sides[norm] = side
        parts = norm.split()
        if parts and len(parts[-1]) >= 3 and parts[-1] not in _PLAYER_NOISE_TOKENS:
            surname_sides.setdefault(parts[-1], set()).add(side)

    bundle_path = BASE_DIR / "runs" / run_id / "input_bundle.json"
    if bundle_path.is_file():
        try:
            bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
            b_aliases = bundle.get("player_aliases") if isinstance(bundle.get("player_aliases"), dict) else {}
            for side_tag, p_key in (("home", "home_params"), ("away", "away_params")):
                profs = (bundle.get(p_key) or {}).get("player_profiles")
                if isinstance(profs, list):
                    for p in profs:
                        if isinstance(p, dict):
                            p_nm = str(p.get("player") or p.get("player_name") or p.get("name") or "").strip()
                            if p_nm:
                                _register_player(p_nm, side_tag)
                elif isinstance(profs, dict):
                    for p_nm, p_val in profs.items():
                        nm = str((p_val.get("player") if isinstance(p_val, dict) else None) or p_nm).strip()
                        if nm:
                            _register_player(nm, side_tag)
            for off in bundle.get("offers") or []:
                if isinstance(off, dict) and off.get("selection_key"):
                    sk = str(off["selection_key"])
                    off_cp = dict(off)
                    raw_op = str(off_cp.get("player_name") or off_cp.get("goalkeeper_name") or "").strip()
                    if raw_op and raw_op in b_aliases:
                        raw_op = str(b_aliases[raw_op]).strip()
                        off_cp["player_name"] = raw_op
                    offer_hints[sk] = off_cp
                    off_p = raw_op
                    off_side = _infer_team_side(
                        sk,
                        str(off_cp.get("market_title") or off_cp.get("market_key") or ""),
                        "",
                        home_tokens,
                        away_tokens,
                        home_codes,
                        away_codes,
                        hint_target=str(off_cp.get("target") or ""),
                    )
                    if off_p and off_side in ("home", "away"):
                        _register_player(off_p, off_side)
        except Exception:
            pass

    try:
        n_rows = conn.execute(
            "SELECT node_id, node_type, label, payload_json FROM nodes WHERE run_id = ?",
            (run_id,),
        ).fetchall()
        if not n_rows:
            n_rows = conn.execute(
                "SELECT n.node_id, n.node_type, n.label, n.payload_json FROM nodes n JOIN runs r ON n.fixture_id = r.fixture_id WHERE r.run_id = ?",
                (run_id,),
            ).fetchall()
        for nr in n_rows:
            nid = str(nr["node_id"] or "")
            ntype = str(nr["node_type"] or "")
            lbl = str(nr["label"] or "")
            if not (nid.upper().startswith("N_PLAYER") or "PLAYER" in ntype.upper() or "GK" in nid.upper()):
                continue
            payload_side = ""
            try:
                p_obj = json.loads(nr["payload_json"] or "{}")
                if isinstance(p_obj, dict):
                    payload_side = str(p_obj.get("team") or p_obj.get("side") or "").strip()
            except Exception:
                payload_side = ""
            lbl_head = re.split(r"\b(?:vs\.?|contra)\b", lbl, maxsplit=1, flags=re.IGNORECASE)[0]
            inferred_side = _infer_team_side(
                nid,
                lbl_head,
                "",
                home_tokens,
                away_tokens,
                home_codes,
                away_codes,
                hint_target=payload_side,
            )
            if inferred_side in ("home", "away"):
                slug_part = re.sub(r"^n_player_(?:home_|away_)?", "", nid.lower())
                slug_part = re.sub(r"_(?:gk|st|fw|am|cm|dm|cb|fb|[a-z]{3})$", "", slug_part)
                if slug_part:
                    _register_player(slug_part.replace("_", " "), inferred_side)
                m_nm = re.match(r"^\s*([A-ZÁÉÍÓÚÑÜØŁČĆŠŽĐ][A-Za-zÀ-ÿØøŁłČčĆćŠšŽžĐđ'\-]+(?:\s+[A-ZÁÉÍÓÚÑÜØŁČĆŠŽĐa-z][A-Za-zÀ-ÿØøŁłČčĆćŠšŽžĐđ'\-]+){0,3})", lbl_head)
                if m_nm:
                    _register_player(m_nm.group(1), inferred_side)
    except Exception:
        pass

    player_side_map = dict(player_full_sides)
    for sur, sides in surname_sides.items():
        if len(sides) == 1 and sur not in player_side_map:
            player_side_map[sur] = next(iter(sides))
    return offer_hints, player_side_map


def _resolve_saves_stat_with_dnp(
    skey: str,
    market_key: str,
    actual_metrics: Dict[str, Any],
    home_tokens: Tuple[str, ...] = (),
    away_tokens: Tuple[str, ...] = (),
    home_codes: Tuple[str, ...] = (),
    away_codes: Tuple[str, ...] = (),
    player_side_map: Optional[Dict[str, str]] = None,
    hint_target: str = "",
    hint_player_name: str = "",
) -> Tuple[Optional[float], bool]:
    if skey in actual_metrics:
        raw_direct = actual_metrics[skey]
        if _is_player_dnp(raw_direct):
            return None, True
        direct = _safe_float(raw_direct)
        if direct is not None:
            return direct, False

    comb_lower = f"{str(skey or '').lower()} {str(market_key or '').lower()} {str(hint_player_name or '').lower()}"
    skey_clean = _normalize_token(skey)
    mk_clean = _normalize_token(market_key)
    hp_clean = _normalize_token(hint_player_name)
    comb_clean = " ".join(x for x in (skey_clean, mk_clean, hp_clean) if x).strip()
    noise_tokens = {
        "mkt", "cat", "25", "saves", "atajadas", "arquero",
        "portero", "goalkeeper", "gk", "over", "under", "mas", "menos", "de",
        "home", "away", "local", "visitante", "ft", "90", "ft90", "dnp", "void",
    }
    comb_tokens = [t for t in comb_clean.split() if t not in noise_tokens and not t.replace(".", "").isdigit()]

    player_stats = _extract_player_stats_dict(actual_metrics)
    matched_data: Any = None
    if player_stats:
        norm_players = {_normalize_token(p_name): p_data for p_name, p_data in player_stats.items()}
        matched_data = _match_unambiguous_player_record(
            norm_players,
            comb_clean,
            comb_tokens,
            noise_tokens=noise_tokens,
        )
        if matched_data is not None:
            if _is_player_dnp(matched_data):
                return None, True
            if isinstance(matched_data, (int, float)):
                v_num = _safe_float(matched_data)
                if v_num is not None:
                    return v_num, False
            elif isinstance(matched_data, dict):
                for sk_f in ("saves", "atajadas", "gk_saves"):
                    if sk_f in matched_data and matched_data[sk_f] is not None:
                        v_s = _safe_float(matched_data[sk_f])
                        if v_s is not None:
                            return v_s, False

    flat_saves: Dict[str, Any] = {}
    for k, v in actual_metrics.items():
        k_low = str(k).strip().lower()
        for pref in ("saves_", "atajadas_"):
            if k_low.startswith(pref):
                rem = _normalize_token(k_low[len(pref):])
                if rem and rem not in _FLAT_TEAM_STAT_SUFFIXES:
                    flat_saves[rem] = v
                break
    if flat_saves:
        matched_flat_gk = _match_unambiguous_player_record(
            flat_saves,
            comb_clean,
            comb_tokens,
            noise_tokens=noise_tokens,
        )
        if matched_flat_gk is not None:
            if _is_player_dnp(matched_flat_gk):
                return None, True
            if isinstance(matched_flat_gk, dict):
                v_fgk = _safe_float(matched_flat_gk.get("saves") if "saves" in matched_flat_gk else matched_flat_gk.get("atajadas"))
                if v_fgk is not None:
                    return v_fgk, False
            else:
                v_fgk = _safe_float(matched_flat_gk)
                if v_fgk is not None:
                    return v_fgk, False

    side = _infer_team_side(
        skey,
        market_key,
        "",
        home_tokens,
        away_tokens,
        home_codes=home_codes,
        away_codes=away_codes,
        hint_target=hint_target,
    )
    if side is None and isinstance(matched_data, dict):
        m_side = str(matched_data.get("team") or matched_data.get("side") or "").strip().lower()
        if m_side in ("home", "local"):
            side = "home"
        elif m_side in ("away", "visitante"):
            side = "away"

    if side is None and player_side_map:
        full_hits = [
            (p_norm, p_side)
            for p_norm, p_side in player_side_map.items()
            if " " in p_norm and re.search(rf"\b{re.escape(p_norm)}\b", comb_clean)
        ]
        if full_hits:
            full_hits.sort(key=lambda x: len(x[0]), reverse=True)
            side = full_hits[0][1]
        else:
            tok_sides = {player_side_map[t] for t in comb_tokens if t in player_side_map}
            if len(tok_sides) == 1:
                side = next(iter(tok_sides))

    if side == "home":
        v_h = _resolve_first(actual_metrics, "saves_h", "saves_home", "saves_local", "home_saves", "gk_saves_h")
        if v_h is not None:
            return v_h, False
        if isinstance(player_stats, dict):
            for p_nm, p_d in player_stats.items():
                if not isinstance(p_d, dict):
                    continue
                p_team = str(p_d.get("team") or p_d.get("side") or "").strip().lower()
                p_mapped = (player_side_map or {}).get(_normalize_token(p_nm))
                if (p_team in ("home", "local") or p_mapped == "home") and str(p_d.get("position") or p_d.get("role") or "GK").upper() in ("GK", "POR", "ARQ"):
                    if _is_player_dnp(p_d):
                        return None, True
                    v_gk = _safe_float(p_d.get("saves") if "saves" in p_d else p_d.get("atajadas"))
                    if v_gk is not None:
                        return v_gk, False

    if side == "away":
        v_a = _resolve_first(actual_metrics, "saves_a", "saves_away", "saves_visitante", "away_saves", "gk_saves_a")
        if v_a is not None:
            return v_a, False
        if isinstance(player_stats, dict):
            for p_nm, p_d in player_stats.items():
                if not isinstance(p_d, dict):
                    continue
                p_team = str(p_d.get("team") or p_d.get("side") or "").strip().lower()
                p_mapped = (player_side_map or {}).get(_normalize_token(p_nm))
                if (p_team in ("away", "visitante") or p_mapped == "away") and str(p_d.get("position") or p_d.get("role") or "GK").upper() in ("GK", "POR", "ARQ"):
                    if _is_player_dnp(p_d):
                        return None, True
                    v_gk = _safe_float(p_d.get("saves") if "saves" in p_d else p_d.get("atajadas"))
                    if v_gk is not None:
                        return v_gk, False

    is_explicit_total = any(tok in comb_lower for tok in ("total", "match", "partido", "ambos", "both"))
    no_named_player_hint = side is None and not comb_tokens
    if is_explicit_total or no_named_player_hint:
        v_tot = _resolve_pair_total(
            actual_metrics,
            ("saves_total", "total_saves"),
            ("saves_h", "saves_home", "saves_local", "home_saves", "gk_saves_h"),
            ("saves_a", "saves_away", "saves_visitante", "away_saves", "gk_saves_a"),
        )
        if v_tot is not None:
            return v_tot, False
        if isinstance(player_stats, dict):
            gk_vals = []
            for p_data in player_stats.values():
                if isinstance(p_data, dict) and p_data.get("position") in ("GK", "POR", "ARQ"):
                    v = _safe_float(p_data.get("saves") if "saves" in p_data else p_data.get("atajadas"))
                    if v is not None:
                        gk_vals.append(v)
            if gk_vals and is_explicit_total:
                return sum(gk_vals), False
            if len(gk_vals) == 1:
                return gk_vals[0], False
    return None, False


def _resolve_saves_stat(
    skey: str,
    market_key: str,
    actual_metrics: Dict[str, Any],
    home_tokens: Tuple[str, ...] = (),
    away_tokens: Tuple[str, ...] = (),
    home_codes: Tuple[str, ...] = (),
    away_codes: Tuple[str, ...] = (),
    player_side_map: Optional[Dict[str, str]] = None,
    hint_target: str = "",
    hint_player_name: str = "",
) -> Optional[float]:
    val, _ = _resolve_saves_stat_with_dnp(
        skey,
        market_key,
        actual_metrics,
        home_tokens=home_tokens,
        away_tokens=away_tokens,
        home_codes=home_codes,
        away_codes=away_codes,
        player_side_map=player_side_map,
        hint_target=hint_target,
        hint_player_name=hint_player_name,
    )
    return val


_GOALS_H_KEYS: Tuple[str, ...] = ("goals_h", "goals_home", "goals_local", "home_goals")
_GOALS_A_KEYS: Tuple[str, ...] = ("goals_a", "goals_away", "goals_visitante", "away_goals")
_CORNERS_H_KEYS: Tuple[str, ...] = ("corners_h", "corners_home", "corners_local", "home_corners")
_CORNERS_A_KEYS: Tuple[str, ...] = ("corners_a", "corners_away", "corners_visitante", "away_corners")
_CARDS_H_KEYS: Tuple[str, ...] = ("cards_h", "cards_home", "cards_local", "home_cards", "booking_points_cards_h")
_CARDS_A_KEYS: Tuple[str, ...] = ("cards_a", "cards_away", "cards_visitante", "away_cards", "booking_points_cards_a")
_SHOTS_H_KEYS: Tuple[str, ...] = ("shots_h", "shots_home", "shots_local", "home_shots", "shots_h_alt_feed")
_SHOTS_A_KEYS: Tuple[str, ...] = ("shots_a", "shots_away", "shots_visitante", "away_shots", "shots_a_alt_feed")
_SOT_H_KEYS: Tuple[str, ...] = ("sot_h", "sot_home", "sot_local", "home_sot", "shots_on_target_h", "shots_on_target_home")
_SOT_A_KEYS: Tuple[str, ...] = ("sot_a", "sot_away", "sot_visitante", "away_sot", "shots_on_target_a", "shots_on_target_away")
_SAVES_H_KEYS: Tuple[str, ...] = ("saves_h", "saves_home", "saves_local", "home_saves", "gk_saves_h", "atajadas_h")
_SAVES_A_KEYS: Tuple[str, ...] = ("saves_a", "saves_away", "saves_visitante", "away_saves", "gk_saves_a", "atajadas_a")
_FOULS_H_KEYS: Tuple[str, ...] = ("fouls_h", "fouls_home", "fouls_local", "home_fouls")
_FOULS_A_KEYS: Tuple[str, ...] = ("fouls_a", "fouls_away", "fouls_visitante", "away_fouls")
_GKICKS_H_KEYS: Tuple[str, ...] = ("goal_kicks_h", "gkicks_h", "goal_kicks_home", "gkicks_home", "goal_kicks_local", "saques_meta_h")
_GKICKS_A_KEYS: Tuple[str, ...] = ("goal_kicks_a", "gkicks_a", "goal_kicks_away", "gkicks_away", "goal_kicks_visitante", "saques_meta_a")
_THROWINS_H_KEYS: Tuple[str, ...] = ("throw_ins_h", "throwins_h", "throw_ins_home", "throwins_home", "throw_ins_local", "saques_banda_h")
_THROWINS_A_KEYS: Tuple[str, ...] = ("throw_ins_a", "throwins_a", "throw_ins_away", "throwins_away", "throw_ins_visitante", "saques_banda_a")
_TACKLES_H_KEYS: Tuple[str, ...] = ("tackles_h", "tackles_home", "tackles_local", "home_tackles", "entradas_h")
_TACKLES_A_KEYS: Tuple[str, ...] = ("tackles_a", "tackles_away", "tackles_visitante", "away_tackles", "entradas_a")
_PASSES_H_KEYS: Tuple[str, ...] = ("passes_h", "passes_home", "passes_local", "home_passes", "passes_completed_h", "passes_attempted_h", "pases_h")
_PASSES_A_KEYS: Tuple[str, ...] = ("passes_a", "passes_away", "passes_visitante", "away_passes", "passes_completed_a", "passes_attempted_a", "pases_a")


def _resolve_pair_total(m: Dict[str, Any], total_keys: Tuple[str, ...], h_keys: Tuple[str, ...], a_keys: Tuple[str, ...]) -> Optional[float]:
    """Resolves a total metric only if explicit total or both team metrics are present (NULL != 0)."""
    for tk in total_keys:
        if tk in m:
            tv = _safe_float(m[tk])
            if tv is not None:
                return tv
    hv = _resolve_first(m, *h_keys)
    av = _resolve_first(m, *a_keys)
    if hv is not None and av is not None:
        return hv + av
    return None


def _resolve_first(m: Dict[str, Any], *keys: str) -> Optional[float]:
    for k in keys:
        if k in m:
            val = _safe_float(m[k])
            if val is not None:
                return val
    return None


CAT_METRIC_MAP: Dict[str, Tuple[str, Optional[Callable[..., Any]]]] = {
    # 01 1X2
    "01": (
        "goals_result",
        lambda m: (
            "1"
            if _resolve_first(m, *_GOALS_H_KEYS) > _resolve_first(m, *_GOALS_A_KEYS)  # type: ignore[operator]
            else (
                "2"
                if _resolve_first(m, *_GOALS_A_KEYS) > _resolve_first(m, *_GOALS_H_KEYS)  # type: ignore[operator]
                else "x"
            )
        )
        if (_resolve_first(m, *_GOALS_H_KEYS) is not None and _resolve_first(m, *_GOALS_A_KEYS) is not None)
        else None,
    ),
    # 02 Doble Oportunidad
    "02": (
        "double_chance",
        lambda m: (_resolve_first(m, *_GOALS_H_KEYS), _resolve_first(m, *_GOALS_A_KEYS))
        if (_resolve_first(m, *_GOALS_H_KEYS) is not None and _resolve_first(m, *_GOALS_A_KEYS) is not None)
        else None,
    ),
    # 03 DNB (Draw No Bet)
    "03": (
        "dnb",
        lambda m: (_resolve_first(m, *_GOALS_H_KEYS), _resolve_first(m, *_GOALS_A_KEYS))
        if (_resolve_first(m, *_GOALS_H_KEYS) is not None and _resolve_first(m, *_GOALS_A_KEYS) is not None)
        else None,
    ),
    # 04 Ambos Marcan (BTTS)
    "04": (
        "btts",
        lambda m: (
            (_resolve_first(m, *_GOALS_H_KEYS) or 0.0) >= 1.0
            and (_resolve_first(m, *_GOALS_A_KEYS) or 0.0) >= 1.0
        )
        if (_resolve_first(m, *_GOALS_H_KEYS) is not None and _resolve_first(m, *_GOALS_A_KEYS) is not None)
        else None,
    ),
    # 05 Goles Más/Menos
    "05": ("goals_total", lambda m: _resolve_pair_total(m, ("goals_total", "total_goals"), _GOALS_H_KEYS, _GOALS_A_KEYS)),
    # 06 Hándicap Asiático
    "06": (
        "handicap",
        lambda m: (float(_resolve_first(m, *_GOALS_H_KEYS)) - float(_resolve_first(m, *_GOALS_A_KEYS)))  # type: ignore[arg-type]
        if (_resolve_first(m, *_GOALS_H_KEYS) is not None and _resolve_first(m, *_GOALS_A_KEYS) is not None)
        else None,
    ),
    # 07 Córners Totales
    "07": ("corners_total", lambda m: _resolve_pair_total(m, ("corners_total", "total_corners"), _CORNERS_H_KEYS, _CORNERS_A_KEYS)),
    # 08 Córners Equipo
    "08": (
        "corners_team",
        lambda m: (_resolve_first(m, *_CORNERS_H_KEYS), _resolve_first(m, *_CORNERS_A_KEYS))
        if (_resolve_first(m, *_CORNERS_H_KEYS) is not None and _resolve_first(m, *_CORNERS_A_KEYS) is not None)
        else None,
    ),
    # 09 Tarjetas Totales
    "09": ("cards_total", lambda m: _resolve_pair_total(m, ("cards_total", "total_cards"), _CARDS_H_KEYS, _CARDS_A_KEYS)),
    # 10 Tarjetas Equipo
    "10": (
        "cards_team",
        lambda m: (_resolve_first(m, *_CARDS_H_KEYS), _resolve_first(m, *_CARDS_A_KEYS))
        if (_resolve_first(m, *_CARDS_H_KEYS) is not None and _resolve_first(m, *_CARDS_A_KEYS) is not None)
        else None,
    ),
    # 11-16 Remates
    "11": ("shots_h", lambda m: _resolve_first(m, *_SHOTS_H_KEYS)),
    "12": ("shots_a", lambda m: _resolve_first(m, *_SHOTS_A_KEYS)),
    "13": ("shots_total", lambda m: _resolve_pair_total(m, ("shots_total", "total_shots", "shots_total_alt_feed"), _SHOTS_H_KEYS, _SHOTS_A_KEYS)),
    "14": ("shots_h", lambda m: _resolve_first(m, *_SHOTS_H_KEYS)),
    "15": ("shots_a", lambda m: _resolve_first(m, *_SHOTS_A_KEYS)),
    "16": ("shots_total", lambda m: _resolve_pair_total(m, ("shots_total", "total_shots", "shots_total_alt_feed"), _SHOTS_H_KEYS, _SHOTS_A_KEYS)),
    # 17 Remates Jugador
    "17": ("shots_player", None),
    # 18-23 SOT
    "18": ("sot_h", lambda m: _resolve_first(m, *_SOT_H_KEYS)),
    "19": ("sot_a", lambda m: _resolve_first(m, *_SOT_A_KEYS)),
    "20": ("sot_total", lambda m: _resolve_pair_total(m, ("sot_total", "total_sot", "shots_on_target_total"), _SOT_H_KEYS, _SOT_A_KEYS)),
    "21": ("sot_h", lambda m: _resolve_first(m, *_SOT_H_KEYS)),
    "22": ("sot_a", lambda m: _resolve_first(m, *_SOT_A_KEYS)),
    "23": ("sot_total", lambda m: _resolve_pair_total(m, ("sot_total", "total_sot", "shots_on_target_total"), _SOT_H_KEYS, _SOT_A_KEYS)),
    # 24 SOT Jugador
    "24": ("sot_player", None),
    # 25 Atajadas Arquero
    "25": ("saves", lambda m: _resolve_pair_total(m, ("saves_total", "total_saves"), _SAVES_H_KEYS, _SAVES_A_KEYS)),
    # 26-28 Faltas
    "26": ("fouls_total", lambda m: _resolve_pair_total(m, ("fouls_total", "total_fouls"), _FOULS_H_KEYS, _FOULS_A_KEYS)),
    "27": ("fouls_h", lambda m: _resolve_first(m, *_FOULS_H_KEYS)),
    "28": ("fouls_a", lambda m: _resolve_first(m, *_FOULS_A_KEYS)),
    # 29-31 Saques de Meta
    "29": ("goal_kicks_h", lambda m: _resolve_first(m, *_GKICKS_H_KEYS)),
    "30": ("goal_kicks_a", lambda m: _resolve_first(m, *_GKICKS_A_KEYS)),
    "31": ("goal_kicks_total", lambda m: _resolve_pair_total(m, ("goal_kicks_total", "gkicks_total", "total_goal_kicks", "saques_meta_total"), _GKICKS_H_KEYS, _GKICKS_A_KEYS)),
    # 32-34 Saques de Banda
    "32": ("throw_ins_h", lambda m: _resolve_first(m, *_THROWINS_H_KEYS)),
    "33": ("throw_ins_a", lambda m: _resolve_first(m, *_THROWINS_A_KEYS)),
    "34": ("throw_ins_total", lambda m: _resolve_pair_total(m, ("throw_ins_total", "throwins_total", "total_throw_ins", "saques_banda_total"), _THROWINS_H_KEYS, _THROWINS_A_KEYS)),
    # 35-37 Entradas
    "35": ("tackles_h", lambda m: _resolve_first(m, *_TACKLES_H_KEYS)),
    "36": ("tackles_a", lambda m: _resolve_first(m, *_TACKLES_A_KEYS)),
    "37": ("tackles_total", lambda m: _resolve_pair_total(m, ("tackles_total", "total_tackles", "entradas_total"), _TACKLES_H_KEYS, _TACKLES_A_KEYS)),
    # 38-40 Pases
    "38": ("passes_h", lambda m: _resolve_first(m, *_PASSES_H_KEYS)),
    "39": ("passes_a", lambda m: _resolve_first(m, *_PASSES_A_KEYS)),
    "40": ("passes_total", lambda m: _resolve_pair_total(m, ("passes_total", "total_passes", "pases_total"), _PASSES_H_KEYS, _PASSES_A_KEYS)),
}


def _auto_settle_from_actual_metrics(
    conn: Any,
    run_id: str,
    actual_metrics: Dict[str, Any],
    settle_all: bool = False,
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
    home_codes: Tuple[str, ...] = ()
    away_codes: Tuple[str, ...] = ()
    try:
        team_row = conn.execute(
            "SELECT f.home_team, f.away_team FROM runs r JOIN fixtures f ON r.fixture_id = f.fixture_id WHERE r.run_id = ?",
            (run_id,),
        ).fetchone()
        if team_row:
            home_tokens = tuple(expand_team_alias_tokens(team_row["home_team"]))
            away_tokens = tuple(expand_team_alias_tokens(team_row["away_team"]))
            home_codes = _expand_team_codes(team_row["home_team"])
            away_codes = _expand_team_codes(team_row["away_team"])
    except Exception:
        pass

    offer_hints, player_side_map = _load_run_settlement_hints(
        conn,
        run_id,
        home_tokens=home_tokens,
        away_tokens=away_tokens,
        home_codes=home_codes,
        away_codes=away_codes,
    )

    cat_metric_map = CAT_METRIC_MAP

    settled: List[Dict[str, Any]] = []
    # Prioritize Top 3 if present (unless settle_all=True), otherwise settle all evaluable predictions
    target_rows = list(rows) if settle_all else ([r for r in rows if r["selection_key"] in top3_keys] or list(rows))

    gh_resolved = _resolve_first(actual_metrics, *_GOALS_H_KEYS)
    ga_resolved = _resolve_first(actual_metrics, *_GOALS_A_KEYS)
    has_goals = gh_resolved is not None and ga_resolved is not None
    gh = float(gh_resolved) if gh_resolved is not None else 0.0
    ga = float(ga_resolved) if ga_resolved is not None else 0.0
    diff = gh - ga

    for r in target_rows:
        skey = r["selection_key"]
        cat_id = str(r["category_id"]).zfill(2)
        line = r["line"]
        direction = str(r["direction"] or "").lower()
        prob = float(r["probability_mass"])
        rank = (top3_keys.index(skey) + 1) if skey in top3_keys else None
        market_key = str(r["market_key"] if "market_key" in r.keys() else "")
        off_hint = offer_hints.get(skey) or {}
        hint_target = str(off_hint.get("target") or "")
        hint_player = str(off_hint.get("player_name") or off_hint.get("goalkeeper_name") or "")

        outcome: Optional[float] = None
        status: str = "WIN"

        # Direct override from actual_metrics if selection_key is explicitly provided
        raw_skey_metric = actual_metrics.get(skey) if skey in actual_metrics else None
        if cat_id in ("17", "24", "25") and _is_player_dnp(raw_skey_metric):
            outcome, status = 0.5, "PUSH"
        else:
            direct_val = _safe_float(raw_skey_metric) if skey in actual_metrics else None
            if direct_val is not None and line is not None:
                outcome, status = _settle_over_under(direct_val, float(line), direction)

            elif cat_id in ("01", "02", "03", "04", "06") and not has_goals:
                continue

            elif cat_id == "01":  # 1X2
                is_draw = direction in ("x", "draw", "empate") or skey.endswith("_draw") or "_1x2_draw" in skey or skey.endswith("_x")
                side = (
                    None
                    if is_draw
                    else _infer_team_side(
                        skey,
                        market_key,
                        direction,
                        home_tokens,
                        away_tokens,
                        home_codes=home_codes,
                        away_codes=away_codes,
                        hint_target=hint_target,
                    )
                )
                if is_draw:
                    outcome = 1.0 if diff == 0 else 0.0
                elif side == "home":
                    outcome = 1.0 if diff > 0 else 0.0
                elif side == "away":
                    outcome = 1.0 if diff < 0 else 0.0
                if outcome is not None:
                    status = "WIN" if outcome == 1.0 else "LOSS"

            elif cat_id == "02":  # Doble Oportunidad
                _1x_dirs = ("1x", "home_draw", "home_or_draw", "1_x")
                _x2_dirs = ("x2", "away_draw", "draw_or_away", "x_2")
                _12_dirs = ("12", "home_away", "home_or_away", "1_2")
                is_1x = direction in _1x_dirs
                is_x2 = direction in _x2_dirs
                is_12 = direction in _12_dirs
                if not (is_1x or is_x2 or is_12):
                    skey_l = skey.lower()
                    is_1x = bool(re.search(r"(?:^|[^a-z0-9])(?:1x|home_draw|home_or_draw|1_x)(?:$|[^a-z0-9])", skey_l))
                    is_x2 = bool(re.search(r"(?:^|[^a-z0-9])(?:x2|away_draw|draw_or_away|x_2)(?:$|[^a-z0-9])", skey_l))
                    is_12 = bool(re.search(r"(?:^|[^a-z0-9])(?:12|home_away|home_or_away|1_2)(?:$|[^a-z0-9])", skey_l))
                if is_1x and not (is_x2 or is_12):
                    outcome = 1.0 if diff >= 0 else 0.0
                elif is_x2 and not (is_1x or is_12):
                    outcome = 1.0 if diff <= 0 else 0.0
                elif is_12 and not (is_1x or is_x2):
                    outcome = 1.0 if diff != 0 else 0.0
                if outcome is not None:
                    status = "WIN" if outcome == 1.0 else "LOSS"

            elif cat_id == "03":  # DNB
                side = _infer_team_side(
                    skey,
                    market_key,
                    direction,
                    home_tokens,
                    away_tokens,
                    home_codes=home_codes,
                    away_codes=away_codes,
                    hint_target=hint_target,
                )
                if side in ("home", "away"):
                    if diff == 0:
                        outcome = 0.5
                        status = "PUSH"
                    elif side == "home":
                        outcome = 1.0 if diff > 0 else 0.0
                        status = "WIN" if outcome == 1.0 else "LOSS"
                    else:
                        outcome = 1.0 if diff < 0 else 0.0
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
                side = _infer_team_side(
                    skey,
                    market_key,
                    ah_dir,
                    home_tokens,
                    away_tokens,
                    home_codes=home_codes,
                    away_codes=away_codes,
                    hint_target=hint_target,
                )
                if side in ("home", "away"):
                    target_diff = int(round(diff if side == "home" else -diff))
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
                stat_val, is_dnp = _resolve_player_stat_with_dnp(
                    skey,
                    market_key,
                    cat_id,
                    actual_metrics,
                    hint_player_name=hint_player,
                )
                if is_dnp:
                    outcome, status = 0.5, "PUSH"
                elif stat_val is not None and line is not None:
                    sv = _safe_float(stat_val)
                    lv = _safe_float(line)
                    if sv is not None and lv is not None:
                        outcome, status = _settle_over_under(sv, lv, direction)

            elif cat_id == "25":  # Atajadas Arquero
                stat_val, is_dnp = _resolve_saves_stat_with_dnp(
                    skey,
                    market_key,
                    actual_metrics,
                    home_tokens=home_tokens,
                    away_tokens=away_tokens,
                    home_codes=home_codes,
                    away_codes=away_codes,
                    player_side_map=player_side_map,
                    hint_target=hint_target,
                    hint_player_name=hint_player,
                )
                if is_dnp:
                    outcome, status = 0.5, "PUSH"
                elif stat_val is not None and line is not None:
                    sv = _safe_float(stat_val)
                    lv = _safe_float(line)
                    if sv is not None and lv is not None:
                        outcome, status = _settle_over_under(sv, lv, direction)

            elif cat_id in ("08", "10"):  # Córners y Tarjetas Equipo
                side = _infer_team_side(
                    skey,
                    market_key,
                    "",
                    home_tokens,
                    away_tokens,
                    home_codes=home_codes,
                    away_codes=away_codes,
                    hint_target=hint_target,
                )
                if side in ("home", "away"):
                    if cat_id == "08":
                        stat_val = (
                            _resolve_first(actual_metrics, *_CORNERS_H_KEYS)
                            if side == "home"
                            else _resolve_first(actual_metrics, *_CORNERS_A_KEYS)
                        )
                    else:
                        stat_val = (
                            _resolve_first(actual_metrics, *_CARDS_H_KEYS)
                            if side == "home"
                            else _resolve_first(actual_metrics, *_CARDS_A_KEYS)
                        )
                    if stat_val is not None and line is not None:
                        sv = _safe_float(stat_val)
                        lv = _safe_float(line)
                        if sv is not None and lv is not None:
                            outcome, status = _settle_over_under(sv, lv, direction)

            else:
                # 05 (total or team goals), 07, 09, 11-16, 18-23, 26-28, 29-40
                stat_val = None
                side_05 = (
                    _infer_team_side(
                        skey,
                        market_key,
                        "",
                        home_tokens,
                        away_tokens,
                        home_codes=home_codes,
                        away_codes=away_codes,
                        hint_target=hint_target,
                    )
                    if cat_id == "05" and hint_target.strip().lower() not in ("total", "match", "ambos", "both")
                    else None
                )
                if cat_id == "05" and side_05 in ("home", "away"):
                    stat_val = (
                        _resolve_first(actual_metrics, *_GOALS_H_KEYS)
                        if side_05 == "home"
                        else _resolve_first(actual_metrics, *_GOALS_A_KEYS)
                    )
                elif cat_id in cat_metric_map:
                    m_key, fn = cat_metric_map[cat_id]
                    if m_key in actual_metrics:
                        stat_val = _safe_float(actual_metrics[m_key])
                    if stat_val is None and fn is not None:
                        try:
                            stat_val = _safe_float(fn(actual_metrics))
                        except Exception:
                            stat_val = None

                if stat_val is not None and line is not None:
                    sv = _safe_float(stat_val)
                    lv = _safe_float(line)
                    if sv is not None and lv is not None:
                        outcome, status = _settle_over_under(sv, lv, direction)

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
    settled.sort(key=lambda s: (s["pick_rank"] is None, s["pick_rank"] or 999, s["selection_key"]))
    return settled


_INSTINCT_DOMAIN_CATS: Dict[str, Tuple[str, ...]] = {
    "sot_bounded_by_shots": ("17", "18", "19", "20", "21", "22", "23", "24"),
    "corners_depend_on_game_state": ("07", "08"),
    "filter_by_current_coach_tenure": ("01", "02", "03", "04", "05", "06", "11", "12"),
    "calendar_all_competitions_21d": ("01", "02", "03", "05", "06", "35", "36", "37", "38", "39", "40"),
    "saves_conditioned_on_rival_sot": ("18", "19", "20", "24", "25"),
    "goal_kicks_from_off_target_shots": ("29", "30", "31"),
    "cards_require_referee_and_tempo_friction": ("09", "10", "26", "27", "28"),
    "shots_overdispersion_negative_binomial": ("11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24"),
    "blocked_shots_count_in_17_not_24": ("07", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24"),
    "xg_vs_goals_small_sample_divergence": ("01", "02", "03", "04", "05", "06"),
    "early_goal_invalidates_low_block": ("04", "05", "07", "08", "09", "10", "18", "19", "20", "25"),
    "referee_card_overdispersion_and_script_collapse": ("09", "10", "26", "27", "28"),
    "blowout_mercy_throttle_and_sot_efficiency": ("07", "08", "11", "12", "13", "18", "19", "20", "38", "39", "40"),
    "defensive_collapse_vs_shot_block": ("04", "05", "18", "19", "20", "24", "25"),
    "set_piece_primary_role_hierarchy": ("17", "24"),
    "blowout_halftime_throttle_asymmetry": ("11", "12", "13", "18", "19", "20"),
    "inst_11_market_line_divergence_guard": ("07", "08", "09", "10", "11", "12", "13", "14", "15", "16", "18", "19", "20", "21", "22", "23", "25", "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36", "37", "38", "39", "40"),
}


def record_post_mortem_and_dream(
    db: PonyHypergraphDB,
    fixture_id: str,
    run_id: str,
    actual_metrics: Dict[str, Any],
    evaluated_outcomes: Optional[List[Dict[str, Any]]] = None,
    new_lessons: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """
    4-Phase Knowledge-Dream loop (Orient -> Gather -> Consolidate -> Prune):
    1. Scores frozen predictions against verified actuals (Brier, Log-loss, BSS, ECE).
    2. Reinforces or decays ONLY run-relevant Instincts idempotently per (fixture_id, run_id)
       (preventing duplicate-audit drift or global inflation to 0.99).
    3. Adds new validated lessons with collision-free IDs and prunes instincts < 0.35.
    """
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    lessons_list = list(new_lessons) if new_lessons else []

    with db._connect() as conn:
        existing_eval_row = conn.execute(
            "SELECT actual_metrics_json, settlement_audit_json FROM actuals_evaluations WHERE fixture_id = ? AND run_id = ?",
            (fixture_id, run_id),
        ).fetchone()
        already_audited = existing_eval_row is not None
        effective_actual_metrics = actual_metrics
        outcomes_to_score: List[Dict[str, Any]] = []
        if evaluated_outcomes:
            dec_r = conn.execute(
                "SELECT selected_ids_json FROM pick_decisions WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            t3_ids: List[str] = json.loads(dec_r["selected_ids_json"]) if dec_r and dec_r["selected_ids_json"] else []
            pred_meta: Dict[str, Tuple[str, float]] = {}
            for pr in conn.execute(
                "SELECT selection_key, category_id, probability_mass FROM predictions WHERE run_id = ?",
                (run_id,),
            ).fetchall():
                pred_meta[str(pr["selection_key"])] = (str(pr["category_id"]).zfill(2), float(pr["probability_mass"]))
            for raw_o in evaluated_outcomes:
                if not isinstance(raw_o, dict):
                    continue
                item_o = dict(raw_o)
                sk_o = str(item_o.get("selection_key") or "")
                if item_o.get("pick_rank") is None and sk_o in t3_ids:
                    item_o["pick_rank"] = t3_ids.index(sk_o) + 1
                if sk_o in pred_meta:
                    if not item_o.get("category_id"):
                        item_o["category_id"] = pred_meta[sk_o][0]
                    if item_o.get("probability") is None:
                        item_o["probability"] = pred_meta[sk_o][1]
                outcomes_to_score.append(item_o)
        elif actual_metrics:
            outcomes_to_score = _auto_settle_from_actual_metrics(conn, run_id, actual_metrics)

        if already_audited and not effective_actual_metrics and existing_eval_row["actual_metrics_json"]:
            try:
                prev_am = json.loads(existing_eval_row["actual_metrics_json"])
                if isinstance(prev_am, dict) and prev_am:
                    effective_actual_metrics = prev_am
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
        if already_audited and not outcomes_to_score and existing_eval_row["settlement_audit_json"]:
            try:
                prev_outcomes = json.loads(existing_eval_row["settlement_audit_json"])
                if isinstance(prev_outcomes, list) and prev_outcomes:
                    outcomes_to_score = prev_outcomes
            except (json.JSONDecodeError, TypeError, ValueError):
                pass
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
                json.dumps(effective_actual_metrics, ensure_ascii=False),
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
                lesson_keys = {l.get("pattern_key") for l in lessons_list}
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

        # Update or insert learned instincts with collision-free hash IDs & Bayesian damping (idempotent per fixture/run)
        if not already_audited:
            for lesson in lessons_list:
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
