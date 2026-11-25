"""
Sistema I v3.6 — Motor Estadístico, Modulación desde Grafo Causal, Simulación Conjunta FT_90 en 2 Fases (0-45' / 45-90'),
Acoplamiento Físico Completo (Goles, Tiros, SOT, Atajadas, Córners, Saques de Meta, Faltas, Tarjetas, Entradas, Banda, Pases),
Supervivencia Empírica al Estrés (H5), Margen Estructural (z_buffer / tail_safety) y Método Delta en CI95.
"""
from dataclasses import dataclass, field
from functools import lru_cache
import math
import random
import re
import struct
import unicodedata
import zlib
from typing import Any, Dict, List, Optional, Tuple

from .catalog_40 import CATALOG_BY_ID, asian_handicap_5_state
from .team_aliases import (
    _TRANSLIT_MAP,
    expand_team_3letter_codes,
    expand_team_alias_tokens,
    fold_identifier,
)

_CLAUSE_SPLIT_RE = re.compile(r"[+;\n|]+")
_PLAYER_SUFFIX_CANON = {"jr": "junior", "sr": "senior"}


@lru_cache(maxsize=4096)
def _norm_ascii_cached(text: str) -> str:
    return unicodedata.normalize("NFKD", text.translate(_TRANSLIT_MAP).upper()).encode("ascii", "ignore").decode("ascii")


def _norm_ascii(text: str) -> str:
    return _norm_ascii_cached(text if type(text) is str else str(text))


@lru_cache(maxsize=4096)
def _normalize_player_slug_cached(name: str) -> str:
    return fold_identifier(name)


def _normalize_player_slug(name: str) -> str:
    if type(name) is str:
        return _normalize_player_slug_cached(name)
    return fold_identifier(name)


@lru_cache(maxsize=4096)
def _word_boundary_pattern(tok: str) -> re.Pattern:
    return re.compile(rf"\b{re.escape(tok)}\b")


def _canon_player_tokens(slug: str) -> List[str]:
    return [_PLAYER_SUFFIX_CANON.get(t, t) for t in slug.split() if t]


def _initial_and_token_match(short_toks: List[str], full_toks: List[str]) -> bool:
    """Matches abbreviated names such as ['j', 'alvarez'] -> ['julian', 'alvarez'] in order."""
    if not short_toks or not full_toks or len(short_toks) > len(full_toks):
        return False
    if not any(len(t) >= 2 for t in short_toks):
        return False
    f_idx = 0
    f_len = len(full_toks)
    for st in short_toks:
        matched = False
        while f_idx < f_len:
            ft = full_toks[f_idx]
            f_idx += 1
            if st == ft or (len(st) == 1 and ft.startswith(st)):
                matched = True
                break
        if not matched:
            return False
    return True


def _resolve_simulated_player_key(raw_name: str, available_players: List[str]) -> Optional[str]:
    """
    Robust player name resolution for simulation lookup.
    Matches exact, Nordic/Polish/German/Icelandic transliterated fold_identifier slugs,
    Jr./Sr. suffix variants, initial+surname abbreviations ('J. Alvarez'), and unique
    token/surname subsets. Returns canonical key from available_players or None.
    """
    if not raw_name or not available_players:
        return None
    raw_clean = str(raw_name).strip()
    if raw_clean in available_players:
        return raw_clean

    norm_target = _normalize_player_slug(raw_clean)
    if not norm_target:
        return None

    norm_map = {_normalize_player_slug(p): p for p in available_players}
    if norm_target in norm_map:
        return norm_map[norm_target]

    t_list = _canon_player_tokens(norm_target)
    target_tokens = set(t_list)
    if target_tokens:
        cand_tok_lists = [(p, _canon_player_tokens(_normalize_player_slug(p))) for p in available_players]
        canon_joined = " ".join(t_list)
        exact_canon = [p for p, pt in cand_tok_lists if " ".join(pt) == canon_joined]
        if len(exact_canon) == 1:
            return exact_canon[0]

        matches = []
        for p, pt in cand_tok_lists:
            p_tokens = set(pt)
            if p_tokens and (target_tokens.issubset(p_tokens) or p_tokens.issubset(target_tokens)):
                matches.append(p)
        if len(matches) == 1:
            return matches[0]

        init_matches = [
            p
            for p, pt in cand_tok_lists
            if _initial_and_token_match(t_list, pt) or _initial_and_token_match(pt, t_list)
        ]
        if len(init_matches) == 1:
            return init_matches[0]

        target_surname = t_list[-1]
        surname_matches = [p for p, pt in cand_tok_lists if pt and pt[-1] == target_surname]
        if len(surname_matches) == 1:
            return surname_matches[0]

    return None


_CENTRAL_STRIKER_ROLES = {
    "ST", "CF", "STRIKER", "9", "FORWARD", "FW", "DELANTERO", "POACHER", "CENTRODELANTERO"
}
_PERIMETER_CREATOR_ROLES = {
    "AM", "W", "WINGER", "LW", "RW", "CAM", "CM", "SS", "10", "MEDIAPUNTA", "EXTREMO", "INTERIOR"
}
_GK_ROLES = {
    "GK", "GOALKEEPER", "PORTERO", "ARQUERO", "POR", "ARQ"
}
_DEFENSIVE_OR_GK_ROLES = _GK_ROLES | {
    "CB", "LCB", "RCB", "FB", "DM", "CDM", "LB", "RB", "WB", "LWB", "RWB", "DEF", "DF"
}

_CLAUSE_ROLE_PATTERNS: Tuple[Tuple[Tuple[str, ...], str], ...] = (
    (("(ST)", "(CF)", "(FW)", "(9)", "#9", "9 FOCAL", "REFERENCIA #9", "REFERENCIA DE AREA", "DELANTERO", "CENTRODELANTERO", "STRIKER", "POACHER", "EN AREA RIVAL"), "ST"),
    (("(AM)", "(CAM)", "CREADOR", "MEDIAPUNTA", "ENGANCHE"), "AM"),
    (("(W)", "(LW)", "(RW)", "EXTREMO", "WINGER"), "W"),
    (("(DM)", "PIVOTE", "CONTENCION"), "DM"),
    (("(CM)", "INTERIOR", "MEDIOCENTRO"), "CM"),
    (("(FB)", "(LB)", "(RB)", "(WB)", "LATERAL", "CARRILERO"), "FB"),
    (("(CB)", "ZAGUERO", "DEFENSA CENTRAL"), "CB"),
    (("(GK)", "PORTERO", "ARQUERO", "GOALKEEPER"), "GK"),
)


def _is_central_striker_role(role_val: Any) -> bool:
    return str(role_val or "").strip().upper() in _CENTRAL_STRIKER_ROLES


def _is_pk_or_fk_taker(prof: Dict[str, Any]) -> bool:
    pk_flag = bool(prof.get("penalty_taker") or prof.get("is_pk_taker")) and not prof.get("pk_unverified")
    return bool(pk_flag or prof.get("fk_taker"))


def _has_perimeter_creator_cannibalization(prof: Dict[str, Any], team: "TeamParams") -> bool:
    """True when non-striker creators absorb >= 0.28 of team shot share, starving a pure #9."""
    profs = getattr(team, "player_profiles", None)
    if not isinstance(profs, list) or not profs:
        return False
    target_slug = _normalize_player_slug(str(prof.get("player") or prof.get("player_name") or ""))
    many_profiles = len(profs) >= 4
    perimeter_sum = 0.0
    for tp in profs:
        if not isinstance(tp, dict) or tp is prof:
            continue
        tp_slug = _normalize_player_slug(str(tp.get("player") or tp.get("player_name") or ""))
        if target_slug and tp_slug == target_slug:
            continue
        tp_role = str(tp.get("role") or "").strip().upper()
        tp_share = float(tp.get("share", 0.0) or 0.0)
        if tp_role in _PERIMETER_CREATOR_ROLES or (
            many_profiles
            and tp_role not in _CENTRAL_STRIKER_ROLES
            and tp_role not in _DEFENSIVE_OR_GK_ROLES
            and tp_share >= 0.11
        ):
            perimeter_sum += tp_share
    return perimeter_sum >= 0.28


def _has_poacher_isolation_risk(prof: Dict[str, Any], team: "TeamParams") -> bool:
    """Detects isolated central #9 without set-piece floor via 4 structural signals."""
    if not isinstance(prof, dict):
        return False
    if not _is_central_striker_role(prof.get("role")):
        return False
    if _is_pk_or_fk_taker(prof):
        return False
    many_profiles = isinstance(team.player_profiles, list) and len(team.player_profiles) >= 4
    high_corner_throw = many_profiles and float(team.expected_corners) >= 6.0 and float(team.expected_throw_ins) >= 18.0
    return bool(
        team.opponent_block_rate >= 0.27
        or getattr(team, "wide_funnel_attack", False)
        or _has_perimeter_creator_cannibalization(prof, team)
        or high_corner_throw
    )


def _extract_player_clauses_from_segs(
    segs: List[str],
    search_tokens: List[str],
    other_player_tokens_u: List[str],
) -> List[str]:
    """Fast clause extraction over pre-normalized, pre-split uppercase ASCII segments."""
    if not segs or not search_tokens:
        return []
    clauses: List[str] = []
    for seg in segs:
        match_start = -1
        match_end = -1
        matched_tok = ""
        for tok in search_tokens:
            if tok not in seg:
                continue
            m = _word_boundary_pattern(tok).search(seg)
            if m:
                match_start = m.start()
                match_end = m.end()
                matched_tok = tok
                break
        if match_start < 0:
            continue
        next_pos = len(seg)
        seg_after = seg[match_end:]
        matched_words = matched_tok.split()
        for other_tok in other_player_tokens_u:
            if (
                not other_tok
                or len(other_tok) < 3
                or other_tok == matched_tok
                or other_tok in matched_words
                or other_tok not in seg_after
            ):
                continue
            m_oth = _word_boundary_pattern(other_tok).search(seg_after)
            if m_oth:
                cand_pos = match_end + m_oth.start()
                if cand_pos < next_pos:
                    next_pos = cand_pos
        clauses.append(seg[max(0, match_start - 12) : next_pos])
    return clauses


def _extract_player_clauses(
    raw_text: str,
    player_slug_u: str,
    player_surname_u: str,
    other_player_tokens_u: List[str],
) -> List[str]:
    """Extract bounded local uppercase ASCII clauses belonging strictly to the target player."""
    text_u = _norm_ascii(raw_text)
    if not text_u:
        return []
    search_tokens = sorted(
        [t for t in {player_slug_u, player_surname_u} if t],
        key=len,
        reverse=True,
    )
    segs = [s.strip() for s in _CLAUSE_SPLIT_RE.split(text_u) if s.strip()]
    return _extract_player_clauses_from_segs(segs, search_tokens, other_player_tokens_u)


def reconcile_player_profiles_from_context(
    home: "TeamParams",
    away: "TeamParams",
    nodes: Optional[List[Dict[str, Any]]] = None,
    edges: Optional[List[Dict[str, Any]]] = None,
    set_piece_info: Optional[Dict[str, Any]] = None,
) -> List[str]:
    """
    Reconciles omitted `role`, `penalty_taker`, and `fk_taker` fields on `home`/`away`
    `player_profiles` using structured `set_piece_gate`/`set_piece_audit`, Hypergraph
    nodes/edges (bounded per-player clauses), teammate exclusion, and lineup fallback.
    """
    mods: List[str] = []
    team_pairs = (("home", home), ("away", away))

    # Pre-compute unique surnames across both rosters to avoid cross-player collisions
    surname_counts: Dict[str, int] = {}
    all_profiles_flat: List[Tuple[str, Dict[str, Any], str, str]] = []
    for side, team_obj in team_pairs:
        if not isinstance(team_obj.player_profiles, list):
            continue
        for p in team_obj.player_profiles:
            if not isinstance(p, dict):
                continue
            raw_name = str(p.get("player") or p.get("player_name") or p.get("name") or "").strip()
            if not raw_name:
                continue
            slug_u = _normalize_player_slug(raw_name).upper()
            parts = slug_u.split()
            surname_u = parts[-1] if parts and len(parts[-1]) >= 4 else ""
            if surname_u:
                surname_counts[surname_u] = surname_counts.get(surname_u, 0) + 1
            all_profiles_flat.append((side, p, slug_u, surname_u))

    # 1. Reconcile structured set_piece_info (set_piece_gate / set_piece_audit)
    sp = set_piece_info if isinstance(set_piece_info, dict) else {}
    for side, team_obj in team_pairs:
        if not isinstance(team_obj.player_profiles, list) or not team_obj.player_profiles:
            continue
        names_list = [
            str(p.get("player") or p.get("player_name") or p.get("name") or "")
            for p in team_obj.player_profiles
            if isinstance(p, dict) and (p.get("player") or p.get("player_name") or p.get("name"))
        ]
        pen_entry = (
            sp.get(f"{side}_pen_taker")
            or sp.get(f"{side}_penalty_taker")
            or sp.get(f"{side}_pk_taker")
        )
        if isinstance(pen_entry, dict) and pen_entry.get("player"):
            matched_k = _resolve_simulated_player_key(str(pen_entry["player"]), names_list)
            unverified = (
                pen_entry.get("verified_with_costarters") is False
                or str(pen_entry.get("epistemic_tag", "")).strip().upper() == "AMBIGUOUS"
            )
            for p in team_obj.player_profiles:
                if not isinstance(p, dict):
                    continue
                p_ident = str(p.get("player") or p.get("player_name") or p.get("name") or "")
                if matched_k and p_ident == matched_k:
                    if unverified:
                        p["pk_unverified"] = True
                        p["penalty_taker"] = False
                        if "is_pk_taker" in p:
                            p["is_pk_taker"] = False
                        mods.append(f"Set-piece audit ({side}): '{matched_k}' marked pk_unverified=True, penalty_taker=False")
                    else:
                        if not (p.get("penalty_taker") or p.get("is_pk_taker")):
                            p["penalty_taker"] = True
                            mods.append(f"Set-piece audit ({side}): '{matched_k}' -> penalty_taker=True")
                elif not unverified:
                    if matched_k and (p.get("penalty_taker") or p.get("is_pk_taker")):
                        p["penalty_taker"] = False
                        if "is_pk_taker" in p:
                            p["is_pk_taker"] = False
                        mods.append(
                            f"Set-piece audit ({side}): '{p_ident}' -> penalty_taker=False (not in verified {side}_pen_taker)"
                        )
                    elif "penalty_taker" not in p and "is_pk_taker" not in p:
                        p["penalty_taker"] = False

        fk_entry = sp.get(f"{side}_fk_taker") or sp.get(f"{side}_free_kick_taker")
        if isinstance(fk_entry, dict) and (fk_entry.get("player") or fk_entry.get("players")):
            raw_fk_list = fk_entry.get("players") if isinstance(fk_entry.get("players"), list) else [fk_entry.get("player")]
            matched_fk_set = set()
            for raw_fk in raw_fk_list:
                if not raw_fk:
                    continue
                for part in re.split(r"\s*[/,]\s*", str(raw_fk)):
                    part_s = part.strip()
                    if part_s:
                        mk_fk = _resolve_simulated_player_key(part_s, names_list)
                        if mk_fk:
                            matched_fk_set.add(mk_fk)
            fk_unverified = (
                fk_entry.get("verified_with_costarters") is False
                or str(fk_entry.get("epistemic_tag", "")).strip().upper() == "AMBIGUOUS"
            )
            if matched_fk_set and not fk_unverified:
                for p in team_obj.player_profiles:
                    if not isinstance(p, dict):
                        continue
                    p_nm = p.get("player")
                    if p_nm in matched_fk_set:
                        if not p.get("fk_taker"):
                            p["fk_taker"] = True
                            mods.append(f"Set-piece audit ({side}): '{p_nm}' -> fk_taker=True")
                    elif p.get("fk_taker"):
                        p["fk_taker"] = False
                        mods.append(f"Set-piece audit ({side}): '{p_nm}' -> fk_taker=False (not in verified {side}_fk_taker)")

    # 2. Scan Hypergraph nodes & edges using bounded per-player clauses (pre-normalized & pre-split once)
    node_prepped = []
    for n in (nodes or []):
        if not isinstance(n, dict):
            continue
        nid_u = _norm_ascii(n.get("node_id", ""))
        nid_spaced = nid_u.replace("_", " ")
        raw_ntxt = _norm_ascii(f"{n.get('label', '')} ; {n.get('description', '')}")
        nsegs = [s.strip() for s in _CLAUSE_SPLIT_RE.split(raw_ntxt) if s.strip()]
        if nsegs:
            node_prepped.append((nid_u, nid_spaced, nsegs))

    edge_prepped = []
    for e in (edges or []):
        if not isinstance(e, dict) or not e.get("why"):
            continue
        raw_etxt = _norm_ascii(str(e["why"]))
        esegs = [s.strip() for s in _CLAUSE_SPLIT_RE.split(raw_etxt) if s.strip()]
        if esegs:
            edge_prepped.append(esegs)

    all_toks_per_entry: List[Tuple[str, Dict[str, Any], str, str, List[str]]] = []
    for side, p, slug_u, surname_u in all_profiles_flat:
        uniq_sur = surname_u if (surname_u and surname_counts.get(surname_u, 0) == 1) else ""
        toks = sorted([t for t in {slug_u, uniq_sur} if t], key=len, reverse=True)
        all_toks_per_entry.append((side, p, slug_u, uniq_sur, toks))

    for idx, (side, p, slug_u, uniq_sur, self_toks) in enumerate(all_toks_per_entry):
        other_toks = [
            tok
            for j, (_, _, _, _, otoks) in enumerate(all_toks_per_entry)
            if j != idx
            for tok in otoks
        ]
        matched_clauses: List[str] = []
        matched_single_nids: List[str] = []
        for nid_u, nid_spaced, nsegs in node_prepped:
            cls_list = _extract_player_clauses_from_segs(nsegs, self_toks, other_toks)
            if cls_list:
                matched_clauses.extend(cls_list)
                # Only use node_id suffix if no other profile appears in that node's text or node_id
                if any(t in nid_spaced and _word_boundary_pattern(t).search(nid_spaced) for t in self_toks) and not any(
                    ot in nid_spaced and _word_boundary_pattern(ot).search(nid_spaced) for ot in other_toks
                ):
                    matched_single_nids.append(nid_u)
        for esegs in edge_prepped:
            matched_clauses.extend(_extract_player_clauses_from_segs(esegs, self_toks, other_toks))

        if not str(p.get("role") or "").strip():
            inferred_role = ""
            for clause in matched_clauses:
                for kw_tuple, role_code in _CLAUSE_ROLE_PATTERNS:
                    if any(kw in clause for kw in kw_tuple):
                        inferred_role = role_code
                        break
                if inferred_role:
                    break
            if not inferred_role:
                for nid_u in matched_single_nids:
                    if nid_u.endswith("_9") or "_ST_" in nid_u or nid_u.endswith("_ST"):
                        inferred_role = "ST"
                        break
                    if nid_u.endswith("_GK") or "_GK_" in nid_u:
                        inferred_role = "GK"
                        break
            if inferred_role:
                p["role"] = inferred_role
                p["role_inferred_by"] = "graph_clause"
                mods.append(f"Graph/clause reconciler ({side}): '{p.get('player')}' -> role={inferred_role}")

        for clause in matched_clauses:
            neg_pk = any(neg in clause for neg in ("NO PENAL", "SIN PENAL", "SIN BALON PARADO"))
            if not neg_pk and not p.get("pk_unverified") and "penalty_taker" not in p and "is_pk_taker" not in p:
                if any(k in clause for k in ("LANZADOR #1 DE PENAL", "COBRADOR #1", "1ER PENAL", "EJECUTANTE UNICO DE PENAL", "(PENAL", "PENAL/TL", "PENALTY_TAKER")):
                    p["penalty_taker"] = True
                    mods.append(f"Graph/clause reconciler ({side}): '{p.get('player')}' -> penalty_taker=True")
            if not neg_pk and "fk_taker" not in p:
                if any(k in clause for k in ("(TL)", "PENAL/TL", "FALTAS DIRECTAS", "TIROS LIBRES", "TIRO LIBRE")):
                    p["fk_taker"] = True

    # 3. Teammate PK exclusion, lineup-distribution #9 fallback & conservative penalty_taker default
    for side, team_obj in team_pairs:
        if not isinstance(team_obj.player_profiles, list) or not team_obj.player_profiles:
            continue
        profs = [p for p in team_obj.player_profiles if isinstance(p, dict)]
        has_team_pk = any(bool(tp.get("penalty_taker") or tp.get("is_pk_taker")) for tp in profs)
        if has_team_pk:
            for p in profs:
                if "penalty_taker" not in p and "is_pk_taker" not in p:
                    p["penalty_taker"] = False

        if len(profs) >= 4:
            titled_count = sum(1 for tp in profs if str(tp.get("role") or "").strip())
            has_striker = any(_is_central_striker_role(tp.get("role")) for tp in profs)
            if titled_count >= 3 and not has_striker:
                cands = [
                    tp for tp in profs
                    if not str(tp.get("role") or "").strip()
                    and bool(tp.get("starter_confirmed", True))
                    and float(tp.get("share", 0.0) or 0.0) >= 0.18
                    and not _is_pk_or_fk_taker(tp)
                ]
                if cands:
                    best = max(cands, key=lambda x: float(x.get("share", 0.0) or 0.0))
                    best["role"] = "ST"
                    best["role_inferred_by"] = "lineup_highest_share_fallback"
                    mods.append(f"Lineup fallback ({side}): '{best.get('player')}' (share={best.get('share')}) -> role=ST")

        for p in profs:
            if _is_central_striker_role(p.get("role")) and "penalty_taker" not in p and "is_pk_taker" not in p:
                p["penalty_taker"] = False
                mods.append(f"Role default ({side}): '{p.get('player')}' -> penalty_taker=False")

    return mods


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
    referee_foul_multiplier: Optional[float] = None
    # Optional tactical, coach & calendar context metrics (v3.6)
    coach: str = ""
    coach_tenure_matches: Optional[int] = None
    coach_touchline_ban: bool = False
    formation: str = ""
    possession_share: Optional[float] = None
    expected_xga: Optional[float] = None
    expected_shots_against: Optional[float] = None
    rest_days: Optional[float] = None
    matches_21d: Optional[int] = None
    ppda: Optional[float] = None
    field_tilt: Optional[float] = None
    set_piece_xg_share: Optional[float] = None
    gk_save_rate: Optional[float] = None
    wide_funnel_attack: bool = False
    unavailable: List[str] = field(default_factory=list)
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
        def _normalize_profile_entry(raw_entry: Dict[str, Any], default_name: str = "") -> Dict[str, Any]:
            entry = dict(raw_entry)
            resolved_nm = str(entry.get("player") or entry.get("player_name") or entry.get("name") or default_name).strip()
            if resolved_nm:
                entry.setdefault("player", resolved_nm)
            if not str(entry.get("role") or "").strip() and str(entry.get("position") or "").strip():
                entry["role"] = str(entry["position"]).strip()
            if entry.get("shots_per90") is not None and entry.get("share") is None:
                entry["share"] = max(0.02, float(entry["shots_per90"]) / max(8.0, float(self.expected_shots)))
            if entry.get("sot_rate") is not None:
                try:
                    sr_v = float(entry["sot_rate"])
                    if 1.0 < sr_v <= 100.0:
                        entry["sot_rate"] = sr_v / 100.0
                except (TypeError, ValueError):
                    pass
            elif entry.get("sot_per90") is not None and float(entry.get("shots_per90") or 0.0) > 0:
                entry["sot_rate"] = min(0.75, max(0.10, float(entry["sot_per90"]) / float(entry["shots_per90"])))
            if "starter_projected" in entry and "starter_confirmed" not in entry:
                entry["starter_confirmed"] = bool(entry["starter_projected"])
            return entry

        if isinstance(self.player_profiles, dict):
            normalized_profiles: List[Dict[str, Any]] = []
            for p_name, p_data in self.player_profiles.items():
                if isinstance(p_data, dict):
                    normalized_profiles.append(_normalize_profile_entry(p_data, str(p_name)))
                elif isinstance(p_data, (int, float)):
                    normalized_profiles.append({"player": str(p_name), "share": float(p_data)})
            self.player_profiles = normalized_profiles
        elif isinstance(self.player_profiles, list):
            self.player_profiles = [
                _normalize_profile_entry(p) if isinstance(p, dict) else p
                for p in self.player_profiles
                if isinstance(p, dict)
            ]
        else:
            self.player_profiles = []

        if isinstance(self.unavailable, (list, tuple, set)):
            self.unavailable = [str(x).strip() for x in self.unavailable if str(x or "").strip()]
        else:
            self.unavailable = []
        if self.unavailable and self.player_profiles:
            unavail_slugs = set()
            for u_raw in self.unavailable:
                u_up = u_raw.upper()
                if any(q in u_up for q in ("DOUBT", "DUDA", "QUESTIONABLE", "PROBABLE")):
                    continue
                u_clean = re.sub(r"\([^)]*\)", "", u_raw).strip()
                u_slug = _normalize_player_slug(u_clean)
                if u_slug and len(u_slug) >= 4:
                    unavail_slugs.add(u_slug)
            if unavail_slugs:
                for p_ent in self.player_profiles:
                    if not isinstance(p_ent, dict):
                        continue
                    p_sl = _normalize_player_slug(str(p_ent.get("player") or ""))
                    if p_sl and p_sl in unavail_slugs:
                        p_ent["status"] = "UNAVAILABLE"
                        p_ent["starter_confirmed"] = False

        if self.rest_days is not None:
            self.rest_days = max(0.0, float(self.rest_days))
        if self.matches_21d is not None:
            self.matches_21d = max(0, int(self.matches_21d))
        if self.ppda is not None:
            self.ppda = min(30.0, max(3.0, float(self.ppda)))
        if self.field_tilt is not None:
            self.field_tilt = min(0.90, max(0.10, float(self.field_tilt)))
        if self.set_piece_xg_share is not None:
            sp_sh = float(self.set_piece_xg_share)
            if sp_sh > 1.0:
                sp_sh /= 100.0
            self.set_piece_xg_share = min(0.75, max(0.0, sp_sh))
        if self.gk_save_rate is None and self.player_profiles:
            for p_ent in self.player_profiles:
                if not isinstance(p_ent, dict):
                    continue
                if str(p_ent.get("role") or "").strip().upper() in _GK_ROLES and p_ent.get("gk_save_rate") is not None:
                    if str(p_ent.get("status") or "").strip().upper() not in ("UNAVAILABLE", "OUT", "INJURED", "SUSPENDED", "BENCH"):
                        try:
                            self.gk_save_rate = float(p_ent["gk_save_rate"])
                            break
                        except (TypeError, ValueError):
                            pass
        if self.gk_save_rate is not None:
            gks = float(self.gk_save_rate)
            if gks > 1.0:
                gks /= 100.0
            self.gk_save_rate = min(0.92, max(0.40, gks))
        self.coach = str(self.coach or "").strip()
        if self.coach_tenure_matches is not None:
            self.coach_tenure_matches = max(0, int(self.coach_tenure_matches))
        self.coach_touchline_ban = bool(self.coach_touchline_ban)
        if self.expected_xga is not None:
            self.expected_xga = max(0.05, min(6.0, float(self.expected_xga)))
        if self.expected_shots_against is not None:
            self.expected_shots_against = max(4.0, min(35.0, float(self.expected_shots_against)))
        self.formation = str(self.formation or "").strip()
        if self.possession_share is not None:
            ps = float(self.possession_share)
            if ps > 1.0:
                ps /= 100.0
            self.possession_share = min(0.85, max(0.15, ps))
        if self.referee_foul_multiplier is not None:
            self.referee_foul_multiplier = min(1.35, max(0.70, float(self.referee_foul_multiplier)))
        self.wide_funnel_attack = bool(self.wide_funnel_attack)


TEAM_PARAM_FIELDS = set(TeamParams.__dataclass_fields__.keys())
_TEAM_PARAM_KEY_ALIASES: Dict[str, str] = {
    "coach_name": "coach",
    "manager": "coach",
    "dt": "coach",
    "tenure_matches": "coach_tenure_matches",
    "coach_matches": "coach_tenure_matches",
    "touchline_ban": "coach_touchline_ban",
    "coach_suspended": "coach_touchline_ban",
    "xg": "expected_xg",
    "xga": "expected_xga",
    "shots_against": "expected_shots_against",
    "shots_pg": "expected_shots",
    "corners_pg": "expected_corners",
    "fouls_pg": "expected_fouls",
    "cards_pg": "expected_cards",
    "tackles_pg": "expected_tackles",
    "passes_pg": "expected_passes",
    "sot_rate": "sot_accuracy_rate",
    "block_rate": "opponent_block_rate",
    "possession": "possession_share",
    "save_rate": "gk_save_rate",
    "goal_kicks": "expected_goal_kicks",
    "expected_gkicks": "expected_goal_kicks",
    "throw_ins": "expected_throw_ins",
    "expected_throwins": "expected_throw_ins",
    "missing_players": "unavailable",
    "injuries": "unavailable",
}


def team_params_from_config(cfg: Dict[str, Any]) -> Tuple["TeamParams", List[str]]:
    """Builds TeamParams mapping common agent key aliases (including expected_sot -> sot_accuracy_rate) and returning unknown keys."""
    known: Dict[str, Any] = {}
    unknown: List[str] = []
    raw_exp_sot: Any = None
    for k, v in cfg.items():
        if k in TEAM_PARAM_FIELDS:
            known[k] = v
        elif k in ("expected_sot", "sot_pg"):
            raw_exp_sot = v
        elif k in _TEAM_PARAM_KEY_ALIASES:
            canon_k = _TEAM_PARAM_KEY_ALIASES[k]
            if canon_k not in cfg and canon_k not in known and v is not None:
                known[canon_k] = v
        else:
            unknown.append(k)
    if (
        raw_exp_sot is not None
        and "sot_accuracy_rate" not in cfg
        and "sot_rate" not in cfg
        and "sot_accuracy_rate" not in known
    ):
        try:
            sot_v = float(raw_exp_sot)
            sh_v = float(known.get("expected_shots", 12.5) or 12.5)
            if sot_v > 0.0 and sh_v > 0.0:
                known["sot_accuracy_rate"] = round(min(0.85, max(0.05, sot_v / sh_v)), 4)
        except (TypeError, ValueError):
            pass
    unknown.sort()
    return TeamParams(**known), unknown


def apply_causal_graph_to_params(
    home: TeamParams,
    away: TeamParams,
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    active_instincts: Optional[List[Dict[str, Any]]] = None,
    set_piece_info: Optional[Dict[str, Any]] = None,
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
    raw_h_toks = [_norm_ascii(t) for t in expand_team_alias_tokens(home.name)] + home_u.replace("_", " ").split()
    raw_a_toks = [_norm_ascii(t) for t in expand_team_alias_tokens(away.name)] + away_u.replace("_", " ").split()
    home_toks = list(dict.fromkeys(t for t in raw_h_toks if len(t) >= 4)) or ([home_u] if home_u else [])
    away_toks = list(dict.fromkeys(t for t in raw_a_toks if len(t) >= 4)) or ([away_u] if away_u else [])
    # Strip tokens shared by both team names (e.g. "WOMEN", "FEMENINO") and generic club words:
    # a shared token makes every node look like it belongs to both sides (Inter Women vs Man City Women bug).
    _generic_toks = {"WOMEN", "WOMENS", "FEMENINO", "FEMININE", "LADIES", "FEMMINILE", "FRAUEN", "FEMENIL", "CLUB", "UNITED"}
    _shared_toks = set(home_toks) & set(away_toks)
    home_toks = [t for t in home_toks if t not in _shared_toks and t not in _generic_toks] or ([home_u] if home_u else [])
    away_toks = [t for t in away_toks if t not in _shared_toks and t not in _generic_toks] or ([away_u] if away_u else [])

    def _first_team_mention(text_u: str) -> str:
        """Return 'home'/'away'/'' by earliest word-bounded team-token mention in text."""
        text_norm = f" {re.sub(r'[^A-Z0-9]+', ' ', text_u).strip()} "
        pos_h = min(
            [m.start() for t in home_toks for m in [re.search(rf"\b{re.escape(t)}\b", text_norm)] if m]
            or [10 ** 9]
        )
        pos_a = min(
            [m.start() for t in away_toks for m in [re.search(rf"\b{re.escape(t)}\b", text_norm)] if m]
            or [10 ** 9]
        )
        if pos_h == pos_a == 10 ** 9:
            return ""
        return "home" if pos_h < pos_a else "away"

    applied_block_for_home_shots = False
    applied_block_for_away_shots = False
    applied_corner_funnel_home = False
    applied_corner_funnel_away = False
    applied_altitude = False
    applied_heat = False
    applied_referee = False
    applied_press_duel = False
    applied_fatigue_home = False
    applied_fatigue_away = False
    applied_def_collapse_home = False
    applied_def_collapse_away = False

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

    init_block_h = home.opponent_block_rate
    init_block_a = away.opponent_block_rate
    delta_block_h = 0.0
    delta_block_a = 0.0

    def _recompute_block_h() -> None:
        val = round(init_block_h + delta_block_h, 4)
        home.opponent_block_rate = max(0.18, min(0.42, val))

    def _recompute_block_a() -> None:
        val = round(init_block_a + delta_block_a, 4)
        away.opponent_block_rate = max(0.18, min(0.42, val))

    has_active_block_def_home = False
    has_active_block_def_away = False
    for _pn in nodes:
        if not isinstance(_pn, dict):
            continue
        _pnid = _norm_ascii(_pn.get("node_id", ""))
        if _pnid in inhibited_nodes:
            continue
        _pntype = _norm_ascii(_pn.get("node_type", ""))
        _plbl_u = _norm_ascii(str(_pn.get("label", "")))
        _pis_ref_or_env = (
            "REFEREE" in _pntype or "REFEREE" in _pnid or "REF_" in _pnid or "ARBITR" in _plbl_u
            or "ENVIRONMENTAL" in _pntype or "ENV" in _pntype or "ALTITUD" in _plbl_u or "ALTITUDE" in _pnid
            or "CLIMA" in _plbl_u or "WEATHER" in _pnid or "CALOR" in _plbl_u or "HEAT" in _pnid
        )
        _pis_cw = ("CORNER" in _pnid or "WIDE" in _pnid)
        _pb_words = f"{_pnid.replace('_', ' ')} {_plbl_u}"
        if (
            not _pis_ref_or_env
            and not _pis_cw
            and not re.search(r"\b(?:SIN\s+BLOQUE\w*|NO\s+(?:SHOT\s+)?BLOCK\w*|UNBLOCKED)\b", _pb_words)
            and (
                "SHOT_BLOCK" in _pnid
                or "LOW_BLOCK" in _pnid
                or "CENTRAL_BLOCK" in _pnid
                or "COMPACT_BLOCK" in _pnid
                or "BLOQUE BAJO" in _plbl_u
                or "BLOQUEO" in _plbl_u
            )
        ):
            if "BILATERAL" in _pnid or "BILATERAL" in _plbl_u or "AMBOS BLOQUES" in _plbl_u:
                has_active_block_def_home = True
                has_active_block_def_away = True
            else:
                _p_owner = _first_team_mention(_pnid.replace("_", " ")) or _first_team_mention(_plbl_u)
                if ("HOME" in _pnid and "AWAY" not in _pnid) or (_p_owner == "home" and "VISITANTE" not in _plbl_u):
                    has_active_block_def_home = True
                else:
                    has_active_block_def_away = True

    rest_symm = (
        home.rest_days is not None
        and away.rest_days is not None
        and abs(float(home.rest_days) - float(away.rest_days)) <= 1.0
    )
    m21_symm = (
        home.matches_21d is None
        or away.matches_21d is None
        or abs(int(home.matches_21d) - int(away.matches_21d)) <= 1
    )
    both_m21_symm = (
        home.rest_days is None
        and away.rest_days is None
        and home.matches_21d is not None
        and away.matches_21d is not None
        and abs(int(home.matches_21d) - int(away.matches_21d)) <= 1
    )
    is_symmetric_calendar = (rest_symm and m21_symm) or both_m21_symm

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

        # 1. Shot-blocking tactical/duel node (single-lock per team, excludes referee/env/corner & negated block nodes)
        matched_block_branch = False
        block_text_words = f"{nid.replace('_', ' ')} {label_u}"
        if (
            not is_ref_or_env
            and not is_corner_or_wide
            and not re.search(r"\b(?:SIN\s+BLOQUE\w*|NO\s+(?:SHOT\s+)?BLOCK\w*|UNBLOCKED)\b", block_text_words)
            and (
                "SHOT_BLOCK" in nid
                or "LOW_BLOCK" in nid
                or "CENTRAL_BLOCK" in nid
                or "MIDBLOCK" in nid
                or "COMPACT_BLOCK" in nid
                or "BLOCK" in nid
                or "BLOQUE BAJO" in label_u
                or "BLOQUEO" in label_u
            )
        ):
            matched_block_branch = True
            delta_b = min(0.055, round(0.06 * block_inst_conf, 4))
            if "BILATERAL" in nid or "BILATERAL" in label_u or "AMBOS BLOQUES" in label_u:
                if not applied_block_for_home_shots:
                    old_bh = home.opponent_block_rate
                    delta_block_h += 0.75 * delta_b
                    _recompute_block_h()
                    applied_block_for_home_shots = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (bilateral) -> home.opponent_block_rate {old_bh} -> {home.opponent_block_rate}"
                    )
                if not applied_block_for_away_shots:
                    old_ba = away.opponent_block_rate
                    delta_block_a += 0.75 * delta_b
                    _recompute_block_a()
                    applied_block_for_away_shots = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (bilateral) -> away.opponent_block_rate {old_ba} -> {away.opponent_block_rate}"
                    )
            else:
                _owner = _first_team_mention(nid.replace("_", " ")) or _first_team_mention(label_u)
                mentions_home_def = ("HOME" in nid and "AWAY" not in nid) or (
                    _owner == "home" and "VISITANTE" not in label_u
                )
                if mentions_home_def:
                    if not applied_block_for_away_shots:
                        old_b = away.opponent_block_rate
                        delta_block_a += delta_b
                        _recompute_block_a()
                        applied_block_for_away_shots = True
                        modulations.append(
                            f"Graph node '{n.get('node_id')}' -> away.opponent_block_rate {old_b} -> {away.opponent_block_rate}"
                        )
                else:
                    if not applied_block_for_home_shots:
                        old_b = home.opponent_block_rate
                        delta_block_h += delta_b
                        _recompute_block_h()
                        applied_block_for_home_shots = True
                        modulations.append(
                            f"Graph node '{n.get('node_id')}' -> home.opponent_block_rate {old_b} -> {home.opponent_block_rate}"
                        )

        # 2. Wide funnel / high corner & touchline throw-in mechanism node (per-side lock)
        _is_tactical_or_player_node = (
            ntype in ("TACTICAL_MECHANISM", "TACTICAL", "TACTIC", "TACTICAL_SYSTEM", "PLAYER", "PLAYER_ROLE")
            or "TACTIC" in ntype
        )
        _is_corner_funnel = ("CORNER" in nid or "WIDE_FUNNEL" in nid or "EMBUDO" in label_u) and (
            ntype in ("TACTICAL_MECHANISM", "TACTICAL", "TACTIC", "TACTICAL_SYSTEM") or "TACTIC" in ntype
        )
        _is_wide_attack_only = _is_tactical_or_player_node and not matched_block_branch and (
            "WIDE_COUNTER" in nid or "POR BANDA" in label_u or "POR BANDAS" in label_u or "CARGA POR BANDA" in label_u
        )
        if _is_corner_funnel or _is_wide_attack_only:
            _w_owner = _first_team_mention(nid.replace("_", " ")) or _first_team_mention(label_u)
            if not _w_owner:
                h_pm = sum(
                    1
                    for p in (home.player_profiles if isinstance(home.player_profiles, list) else [])
                    if isinstance(p, dict)
                    and p.get("player")
                    and _norm_ascii(str(p["player"]).split()[-1]) in label_u
                    and len(str(p["player"]).split()[-1]) >= 4
                )
                a_pm = sum(
                    1
                    for p in (away.player_profiles if isinstance(away.player_profiles, list) else [])
                    if isinstance(p, dict)
                    and p.get("player")
                    and _norm_ascii(str(p["player"]).split()[-1]) in label_u
                    and len(str(p["player"]).split()[-1]) >= 4
                )
                if h_pm > a_pm:
                    _w_owner = "home"
                elif a_pm > h_pm:
                    _w_owner = "away"
            if not _w_owner:
                if ("HOME" in nid or ("LOCAL" in label_u and _is_corner_funnel)) and ("AWAY" not in nid and "VISITANT" not in label_u):
                    _w_owner = "home"
                elif ("AWAY" in nid or "VISITANT" in label_u) and ("HOME" not in nid and "LOCAL" not in label_u):
                    _w_owner = "away"

            if _is_corner_funnel:
                do_h_cf = (_w_owner in ("home", "")) and not applied_corner_funnel_home
                do_a_cf = (_w_owner in ("away", "")) and not applied_corner_funnel_away
                if do_h_cf or do_a_cf:
                    old_ch, old_ca = home.expected_corners, away.expected_corners
                    if do_h_cf:
                        home.expected_corners = round(home.expected_corners * 1.03, 3)
                        home.expected_throw_ins = round(home.expected_throw_ins * 1.025, 3)
                        home.wide_funnel_attack = True
                        applied_corner_funnel_home = True
                    if do_a_cf:
                        away.expected_corners = round(away.expected_corners * 1.03, 3)
                        away.expected_throw_ins = round(away.expected_throw_ins * 1.025, 3)
                        away.wide_funnel_attack = True
                        applied_corner_funnel_away = True
                    _wf_tag = "both" if (do_h_cf and do_a_cf) else ("home" if do_h_cf else "away")
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' -> corners boost ({old_ch},{old_ca}) -> ({home.expected_corners},{away.expected_corners}) [wide_funnel={_wf_tag}]"
                    )
            elif _is_wide_attack_only and _w_owner:
                if _w_owner == "home" and not home.wide_funnel_attack:
                    home.wide_funnel_attack = True
                    modulations.append(f"Graph node '{n.get('node_id')}' -> home.wide_funnel_attack=True")
                elif _w_owner == "away" and not away.wide_funnel_attack:
                    away.wide_funnel_attack = True
                    modulations.append(f"Graph node '{n.get('node_id')}' -> away.wide_funnel_attack=True")

        desc_u = _norm_ascii(str(n.get("description", "")))
        comb_u = f"{nid} {label_u} {desc_u}"
        comb_words = comb_u.replace("_", " ").split()
        is_def_crisis_node = not is_ref_or_env and (
            "DEFENSIVE_COLLAPSE" in comb_u
            or "DEF_CRISIS" in comb_u
            or "CRISIS_DEFENS" in comb_u
            or "3_CBS_OUT" in comb_u
            or "3 CBS" in comb_u
            or ("BAJAS" in comb_u and (
                any(w in comb_u for w in ("CENTRAL", "DEFEN", "ZAGA", "CB", "LATERAL", "LATERALES", "FULLBACK", "CARRILERO"))
                or any(w in comb_words for w in ("LB", "RB"))
            ))
            or ("DEPLETED" in comb_u and (
                any(w in comb_u for w in ("DEFEN", "BACKLINE", "CB", "LATERAL", "FULLBACK", "CARRILERO"))
                or any(w in comb_words for w in ("LB", "RB"))
            ))
            or (
                any(w in comb_u for w in ("OUT", "INJUR", "SUSPEND", "MISSING", "BAJA"))
                and (
                    any(w in comb_u for w in ("FULLBACK", "LATERAL", "LATERALES", "CARRILERO"))
                    or any(w in comb_words for w in ("LB", "RB"))
                )
            )
        )
        _FATIGUE_CORE_KW = ("FATIG", "CALEND", "REST", "DESCANSO", "21D", "ROTAC", "MULTICOMP", "VIAJE", "TRAVEL", "JET_LAG")
        has_explicit_asym_travel_or_rot = any(w in comb_u for w in ("VIAJE", "TRAVEL", "JET_LAG", "ROTAC"))
        has_fatigue_signal = (
            any(w in comb_u for w in _FATIGUE_CORE_KW)
            or (
                (not is_symmetric_calendar)
                and ("FRAGIL" in comb_u)
                and not any(w in comb_u for w in ("ABSENC", "AUSENC", "INJUR", "LESION", "SUSPEND", "DOUBT", "DUDA"))
            )
        )
        _SYMM_KEYWORDS = ("SIMETRIC", "SYMMETRIC", "AMBOS", "EQUAL_REST", "PARIDAD", "IGUAL_DESCANSO", "BOTH_TEAMS")
        has_symm_fatigue_kw = any(w in comb_u for w in _SYMM_KEYWORDS)
        xi_bumped_this_node = False

        # 3. Multi-competition fatigue / away fragility context risk (requires non-negated fatigue signal; skips symmetric rest)
        comb_space = f" {comb_u.replace('_', ' ')} "
        has_neg_fatigue = bool(re.search(r"\b(?:NO\s+FATIG\w*|SIN\s+FATIG\w*|WELL\s+RESTED|DESCANSAD\w*)\b", comb_space))
        if has_fatigue_signal and (not has_neg_fatigue) and (not is_def_crisis_node) and (
            ntype in ("CONTEXT_RISK", "RISK")
            or "FRAGILITY" in nid
            or "FATIGUE" in nid
            or "FATIGA" in label_u
            or ("BAJAS" in label_u and "DEF" in nid)
        ):
            label_clean = re.sub(r"[^A-Z0-9]+", " ", label_u).strip()
            nid_label_clean = re.sub(r"[^A-Z0-9]+", " ", f"{nid} {label_u}").strip()
            home_clean = re.sub(r"[^A-Z0-9]+", " ", home_u).strip()
            away_clean = re.sub(r"[^A-Z0-9]+", " ", away_u).strip()
            m_h = (
                bool(home_clean and re.search(rf"\b{re.escape(home_clean)}\b", label_clean))
                or any(re.search(rf"\b{re.escape(t)}\b", comb_space) for t in home_toks)
                or bool(re.search(r"\bHOME\b", nid_label_clean))
            )
            m_a = (
                bool(away_clean and re.search(rf"\b{re.escape(away_clean)}\b", label_clean))
                or any(re.search(rf"\b{re.escape(t)}\b", comb_space) for t in away_toks)
                or bool(re.search(r"\bAWAY\b", nid_label_clean))
            )
            if has_symm_fatigue_kw or (m_h and m_a) or (is_symmetric_calendar and not has_explicit_asym_travel_or_rot):
                modulations.append(
                    f"Graph node '{n.get('node_id')}' symmetric/bilateral rest -> skipped differential fatigue penalty"
                )
            else:
                penalty = round(0.04 * rest_inst_conf, 4)
                if m_a or _first_team_mention(label_u) == "away":
                    if not applied_fatigue_away:
                        old_g = away.expected_goals
                        away.expected_goals = round(max(0.4, away.expected_goals * (1.0 - penalty)), 4)
                        away.xi_uncertainty = round(min(0.35, away.xi_uncertainty + 0.015), 4)
                        home.trailing_volume_boost = round(min(1.40, home.trailing_volume_boost + 0.02), 4)
                        applied_fatigue_away = True
                        xi_bumped_this_node = True
                        modulations.append(
                            f"Graph node '{n.get('node_id')}' (inst_04_multicomp_rest) -> away.expected_goals {old_g} -> {away.expected_goals}, away.xi_uncertainty={away.xi_uncertainty}"
                        )
                elif m_h and not applied_fatigue_home:
                    old_g = home.expected_goals
                    home.expected_goals = round(max(0.4, home.expected_goals * (1.0 - penalty)), 4)
                    home.xi_uncertainty = round(min(0.35, home.xi_uncertainty + 0.015), 4)
                    applied_fatigue_home = True
                    xi_bumped_this_node = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' -> home.expected_goals {old_g} -> {home.expected_goals}"
                    )

        # 3b. Defensive line injury crisis / structural block collapse override (inst_08)
        if is_def_crisis_node:
            def_owner = _first_team_mention(nid.replace("_", " ")) or _first_team_mention(comb_u)
            is_3cbs = ("3_CBS" in comb_u or "3_CB" in comb_u or "3_CENTRALES" in comb_u)
            is_structural_collapse = is_3cbs or ("DEFENSIVE_COLLAPSE" in comb_u) or ("BLOWOUT" in comb_u)
            corner_atten = 0.88 if is_3cbs else 0.94
            if def_owner == "home" and not applied_def_collapse_home:
                if has_active_block_def_home and not is_structural_collapse:
                    old_xih = home.xi_uncertainty
                    if not xi_bumped_this_node:
                        home.xi_uncertainty = round(min(0.35, home.xi_uncertainty + 0.015), 4)
                    applied_def_collapse_home = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (inst_08_def_crisis_home_preserved_low_block) -> home.xi_uncertainty {old_xih}->{home.xi_uncertainty}"
                    )
                else:
                    old_ba = away.opponent_block_rate
                    old_sa = away.sot_accuracy_rate
                    old_ga = away.expected_goals
                    old_ca = away.expected_corners
                    delta_block_a -= 0.04
                    _recompute_block_a()
                    away.sot_accuracy_rate = min(0.65, round(away.sot_accuracy_rate + 0.025, 4))
                    away.expected_goals = round(away.expected_goals * 1.04, 4)
                    away.expected_corners = max(1.0, round(away.expected_corners * corner_atten, 3))
                    if not xi_bumped_this_node:
                        home.xi_uncertainty = round(min(0.35, home.xi_uncertainty + 0.015), 4)
                    applied_def_collapse_home = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (inst_08_def_crisis_home) -> away.block {old_ba}->{away.opponent_block_rate}, away.sot_acc {old_sa}->{away.sot_accuracy_rate}, away.xg_g {old_ga}->{away.expected_goals}, away.corners {old_ca}->{away.expected_corners}"
                    )
            elif def_owner == "away" and not applied_def_collapse_away:
                if has_active_block_def_away and not is_structural_collapse:
                    old_xia = away.xi_uncertainty
                    if not xi_bumped_this_node:
                        away.xi_uncertainty = round(min(0.35, away.xi_uncertainty + 0.015), 4)
                    applied_def_collapse_away = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (inst_08_def_crisis_away_preserved_low_block) -> away.xi_uncertainty {old_xia}->{away.xi_uncertainty}"
                    )
                else:
                    old_bh = home.opponent_block_rate
                    old_sh_acc = home.sot_accuracy_rate
                    old_gh = home.expected_goals
                    old_ch = home.expected_corners
                    delta_block_h -= 0.04
                    _recompute_block_h()
                    home.sot_accuracy_rate = min(0.65, round(home.sot_accuracy_rate + 0.025, 4))
                    home.expected_goals = round(home.expected_goals * 1.04, 4)
                    home.expected_corners = max(1.0, round(home.expected_corners * corner_atten, 3))
                    if not xi_bumped_this_node:
                        away.xi_uncertainty = round(min(0.35, away.xi_uncertainty + 0.015), 4)
                    applied_def_collapse_away = True
                    modulations.append(
                        f"Graph node '{n.get('node_id')}' (inst_08_def_crisis_away) -> home.block {old_bh}->{home.opponent_block_rate}, home.sot_acc {old_sh_acc}->{home.sot_accuracy_rate}, home.xg_g {old_gh}->{home.expected_goals}, home.corners {old_ch}->{home.expected_corners}"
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

        # 6. Referee discipline rigor / lenience node (single-lock per match; blends career mean vs tiny-sample outlier)
        _ref_text_u = f"{label_u} {_norm_ascii(str(n.get('description', '')))}"
        _card_matches = re.findall(r"(\d+(?:[.,]\d+)?)\s*(?:amarillas|tarjetas|(?:yellow\s+)?cards|yc)\b", _ref_text_u, re.IGNORECASE)
        _career_m = re.search(
            r"(?:(?:CARRERA|CAREER|HISTORIC\w*)[\s:]+(?:DE\s+)?(\d+(?:[.,]\d+)?)\s*(?:AMARILLAS|TARJETAS|(?:YELLOW\s+)?CARDS|YC)\b|(\d+(?:[.,]\d+)?)\s*(?:AMARILLAS|TARJETAS|(?:YELLOW\s+)?CARDS|YC)\b[^.;]{0,25}\b(?:CARRERA|CAREER))",
            _ref_text_u,
            re.IGNORECASE,
        )
        _short_sample_m = re.search(r"\bN\s*=\s*(\d+)\b", _ref_text_u, re.IGNORECASE)
        _short_n = int(_short_sample_m.group(1)) if _short_sample_m else None
        if _career_m and _card_matches:
            _career_raw = _career_m.group(1) or _career_m.group(2)
            _first_yc = float(_card_matches[0].replace(",", "."))
            _career_yc = float(_career_raw.replace(",", "."))
            if _short_n is not None and _short_n <= 6:
                _ref_card_avg = round(0.30 * _first_yc + 0.70 * _career_yc, 4)
            else:
                _ref_card_avg = round(0.45 * _first_yc + 0.55 * _career_yc, 4)
        elif _card_matches:
            _vals_yc = [float(v.replace(",", ".")) for v in _card_matches]
            _ref_card_avg = _vals_yc[-1] if (len(_vals_yc) > 1 and _short_n is not None and _short_n <= 6) else _vals_yc[0]
        else:
            _ref_card_avg = None
        _ref_space = f"{nid.replace('_', ' ')} {_ref_text_u.replace('_', ' ')}"
        _ref_lenient_kw = bool(
            re.search(r"(?<!\bNO\s)(?<!\bNON\s)(?<!\bSIN\s)\b(?:LENIENT|PERMISIV\w*|BAJO\s+RIGOR|FLUIDO)\b", _ref_space)
        )
        _ref_strict_kw = bool(
            re.search(r"(?<!\bNO\s)(?<!\bNON\s)(?<!\bSIN\s)\b(?:RIGOR|FRICTION|ESTRICTO|STRICT|ALTO\s+RIGOR|HIGH\s+CARDS)\b", _ref_space)
        )
        _ref_lenient = _ref_lenient_kw or (not _ref_strict_kw and _ref_card_avg is not None and _ref_card_avg < 3.55)
        _ref_strict_num = _ref_card_avg is not None and _ref_card_avg >= 4.2
        if not applied_referee and is_ref:
            _ref_edge_strict = False
            _ref_edge_lenient = False
            if _ref_card_avg is None and edges:
                for _e in edges:
                    if not isinstance(_e, dict):
                        continue
                    _esrc = _norm_ascii(_e.get("source") or _e.get("source_id") or _e.get("source_node_id") or "")
                    if _esrc != nid:
                        continue
                    _etgt = _norm_ascii(_e.get("target") or _e.get("target_id") or _e.get("target_node_id") or "")
                    if not any(_ck in _etgt for _ck in ("MKT_09", "MKT_10", "CAT_09", "CAT_10", "CARD", "TARJETA")):
                        continue
                    _erel = str(_e.get("relation") or _e.get("relation_type") or _e.get("mechanism") or "enabled").strip().lower()
                    _eneg = _erel in ("prevented", "inhibited", "contradicts", "suppressed", "neutralized", "attenuated") or float(_e.get("polarity", 1) or 1) < 0
                    if ("OVER" in _etgt and not _eneg) or ("UNDER" in _etgt and _eneg):
                        _ref_edge_strict = True
                    elif ("UNDER" in _etgt and not _eneg) or ("OVER" in _etgt and _eneg):
                        _ref_edge_lenient = True
            _eff_lenient = _ref_lenient or (_ref_edge_lenient and not _ref_strict_kw and not _ref_edge_strict)
            if not _eff_lenient and (
                _ref_strict_kw
                or _ref_strict_num
                or (_ref_edge_strict and not _ref_edge_lenient)
                or (_ref_card_avg is None and any(k in nid for k in ("CARDS", "TARJETAS")))
            ):
                old_dm = home.referee_discipline_multiplier
                _step_h = 1.05 if home.referee_discipline_multiplier <= 1.01 else 1.02
                _step_a = 1.05 if away.referee_discipline_multiplier <= 1.01 else 1.02
                home.referee_discipline_multiplier = round(min(1.22, home.referee_discipline_multiplier * _step_h), 4)
                away.referee_discipline_multiplier = round(min(1.22, away.referee_discipline_multiplier * _step_a), 4)
                applied_referee = True
                modulations.append(
                    f"Graph node '{n.get('node_id')}' (referee_rigor) -> disc_mult {old_dm}->{home.referee_discipline_multiplier}"
                )
            elif _eff_lenient:
                old_dm = home.referee_discipline_multiplier
                _step_h = 0.95 if home.referee_discipline_multiplier >= 0.99 else 0.98
                _step_a = 0.95 if away.referee_discipline_multiplier >= 0.99 else 0.98
                home.referee_discipline_multiplier = round(max(0.80, home.referee_discipline_multiplier * _step_h), 4)
                away.referee_discipline_multiplier = round(max(0.80, away.referee_discipline_multiplier * _step_a), 4)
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

    # 8. Structured rest_days <= 3 / matches_21d >= 5 congestion fallback (when not symmetric & not already triggered by fatigue node)
    if is_symmetric_calendar:
        modulations.append(
            "TeamParams 'calendar_21d' symmetric rest (|d_rest|<=1, |d_m21|<=1) -> skipped differential congestion penalty"
        )
    else:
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

    # 8b. Coach tenure / touchline ban uncertainty adjustments
    for side_lbl, team_obj in (("home", home), ("away", away)):
        if team_obj.coach_tenure_matches is not None and int(team_obj.coach_tenure_matches) <= 5:
            old_xi = team_obj.xi_uncertainty
            team_obj.xi_uncertainty = round(min(0.35, float(team_obj.xi_uncertainty) + 0.015), 4)
            if team_obj.xi_uncertainty > old_xi:
                modulations.append(
                    f"TeamParams '{side_lbl}.coach_tenure_matches={team_obj.coach_tenure_matches}' -> {side_lbl}.xi_uncertainty {old_xi}->{team_obj.xi_uncertainty}"
                )
        if getattr(team_obj, "coach_touchline_ban", False):
            old_xi = team_obj.xi_uncertainty
            team_obj.xi_uncertainty = round(min(0.35, float(team_obj.xi_uncertainty) + 0.015), 4)
            if team_obj.xi_uncertainty > old_xi:
                modulations.append(
                    f"TeamParams '{side_lbl}.coach_touchline_ban=True' -> {side_lbl}.xi_uncertainty {old_xi}->{team_obj.xi_uncertainty}"
                )

    # 8c. Compact back-5 formation structural shot-block prior when no explicit block node already fired
    _back5_formations = ("5-3-2", "5-4-1", "5-2-3")
    if (
        str(getattr(away, "formation", "") or "").strip() in _back5_formations
        and not applied_block_for_home_shots
        and home.opponent_block_rate < 0.265
    ):
        old_bh = home.opponent_block_rate
        delta_block_h += min(0.025, max(0.0, 0.275 - old_bh))
        _recompute_block_h()
        applied_block_for_home_shots = True
        if home.opponent_block_rate > old_bh:
            modulations.append(
                f"TeamParams 'away.formation={away.formation}' -> home.opponent_block_rate {old_bh}->{home.opponent_block_rate}"
            )
    if (
        str(getattr(home, "formation", "") or "").strip() in _back5_formations
        and not applied_block_for_away_shots
        and away.opponent_block_rate < 0.265
    ):
        old_ba = away.opponent_block_rate
        delta_block_a += min(0.025, max(0.0, 0.275 - old_ba))
        _recompute_block_a()
        applied_block_for_away_shots = True
        if away.opponent_block_rate > old_ba:
            modulations.append(
                f"TeamParams 'home.formation={home.formation}' -> away.opponent_block_rate {old_ba}->{away.opponent_block_rate}"
            )

    modulations.extend(
        reconcile_player_profiles_from_context(
            home,
            away,
            nodes=nodes,
            edges=edges,
            set_piece_info=set_piece_info,
        )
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
    opponent: Optional[TeamParams] = None,
    def_weight: float = 0.50,
) -> float:
    """
    Inspired by callumfm/dixon-coles + inst_07_xg_divergence_guard:
    1. Blends raw goals expectation with xG (if available). When |xG - goals| >= 0.65 on short sample_n <= 8,
       shifts weight to 75% xG / 25% Goals and dampens prior shrinkage so finishing slumps don't crush lambda.
    2. Optionally blends opponent's expected defensive xGA (`expected_xga`) with weight `def_weight`.
    3. Applies empirical Bayes shrinkage weighted by k / (sample_n + k) toward the league mean.
    """
    prior = float(team.league_prior_goals if league_prior_goals is None else league_prior_goals)
    k = float(team.shrinkage_k if shrinkage_k is None else shrinkage_k)
    n = max(1, int(team.sample_n))
    raw_target = float(team.expected_goals)
    if team.expected_xg is not None and float(team.expected_xg) > 0:
        xg_val = float(team.expected_xg)
        eff_weight = xg_blend_weight
        if abs(xg_val - raw_target) >= 0.65:
            if n <= 8:
                eff_weight = max(xg_blend_weight, 0.75)
                if shrinkage_k is None:
                    k = min(k, 1.8)
            elif n <= 12:
                eff_weight = max(xg_blend_weight, 0.75 - 0.05 * (n - 8))
        raw_target = (1.0 - eff_weight) * raw_target + eff_weight * xg_val

    if opponent is not None and getattr(opponent, "expected_xga", None) is not None and float(opponent.expected_xga) > 0:
        opp_xga_val = float(opponent.expected_xga)
        block_r = float(getattr(team, "opponent_block_rate", 0.25) or 0.25)
        if opp_xga_val > raw_target * 1.25:
            opp_xga_val = min(opp_xga_val, raw_target * (1.28 if block_r >= 0.255 else 1.48))
        dw = min(1.0, max(0.0, float(def_weight)))
        if block_r >= 0.255:
            dw = min(dw, 0.38)
        raw_target = (1.0 - dw) * raw_target + dw * opp_xga_val

    alpha_prior = k / (n + k)
    team_tilt = float(getattr(team, "field_tilt", 0.50) or 0.50)
    prior_eff = min(prior, raw_target * 1.15) if (raw_target < 1.05 and team_tilt < 0.42) else prior
    shrunk = (1.0 - alpha_prior) * raw_target + alpha_prior * prior_eff
    return max(0.15, shrunk)


_GAMMA_LOG4 = math.log(4.0)
_GAMMA_SG_MAGICCONST = 1.0 + math.log(4.5)
_PROJECTED_STARTER_STATUSES = ("PROJECTED_STARTER", "STARTER", "PROBABLE_STARTER", "LIKELY_STARTER")
_UNAVAILABLE_STATUSES = ("UNAVAILABLE", "OUT", "INJURED", "SUSPENDED")
_PAIR_CACHE: List[List[Tuple[int, int]]] = [[(sh, st) for st in range(sh + 1)] for sh in range(32)]


def _gamma_consts(alpha: float) -> Tuple[float, float, float, float]:
    """Precomputes Cheng (1977) Gamma constants for alpha > 1.0 (bit-for-bit identical to stdlib random.gammavariate)."""
    ainv = math.sqrt(2.0 * alpha - 1.0)
    bbb = alpha - _GAMMA_LOG4
    ccc = alpha + ainv
    return alpha, ainv, bbb, ccc


def _fast_gamma(
    alpha: float,
    ainv: float,
    bbb: float,
    ccc: float,
    beta: float,
    r_rand: Any,
    _exp=math.exp,
    _log=math.log,
    _sg=_GAMMA_SG_MAGICCONST,
) -> float:
    while True:
        u1 = r_rand()
        if not 1e-7 < u1 < 0.9999999:
            continue
        u2 = 1.0 - r_rand()
        v = _log(u1 / (1.0 - u1)) / ainv
        x = alpha * _exp(v)
        z = u1 * u1 * u2
        r = bbb + ccc * v - x
        if r + _sg - 4.5 * z >= 0.0 or r >= _log(z):
            return x * beta


def _fast_poisson(
    lam: float,
    r_rand: Any,
    r_gauss: Any,
    _exp=math.exp,
    _sqrt=math.sqrt,
) -> int:
    if lam <= 0.0:
        return 0
    if lam < 30.0:
        L = _exp(-lam)
        k = 0
        p = 1.0
        while p > L:
            k += 1
            p *= r_rand()
        return k - 1
    return max(0, int(round(r_gauss(lam, _sqrt(lam)))))


def _fast_binom_const(
    n: int,
    p: float,
    c_log: float,
    is_gt_half: bool,
    r_rand: Any,
    r_binom: Any,
    _log2=math.log2,
) -> int:
    """Bit-for-bit identical binomial using precomputed log2(1-p) for constant p."""
    if n <= 0 or p <= 0.0:
        return 0
    if p >= 1.0:
        return n
    if n == 1:
        return 1 if r_rand() < p else 0
    if not is_gt_half:
        if n * p < 10.0:
            if not c_log:
                return 0
            x = y = 0
            while True:
                y += int(_log2(r_rand()) / c_log) + 1
                if y > n:
                    return x
                x += 1
        return r_binom(n, p)
    q = 1.0 - p
    if n * q < 10.0:
        if not c_log:
            return n
        x = y = 0
        while True:
            y += int(_log2(r_rand()) / c_log) + 1
            if y > n:
                return n - x
            x += 1
    return r_binom(n, p)


def _fast_binom(n: int, p: float, r_rand: Any, r_binom: Any, _log2=math.log2) -> int:
    """Bit-for-bit identical to random.Random.binomialvariate with fast paths for n==1 and small n*p."""
    if n <= 0 or p <= 0.0:
        return 0
    if p >= 1.0:
        return n
    if n == 1:
        return 1 if r_rand() < p else 0
    if p <= 0.5:
        if n * p < 10.0:
            c = _log2(1.0 - p)
            if not c:
                return 0
            x = y = 0
            while True:
                y += int(_log2(r_rand()) / c) + 1
                if y > n:
                    return x
                x += 1
        return r_binom(n, p)
    q = 1.0 - p
    if n * q < 10.0:
        c = _log2(1.0 - q)
        if not c:
            return n
        x = y = 0
        while True:
            y += int(_log2(r_rand()) / c) + 1
            if y > n:
                return n - x
            x += 1
    return r_binom(n, p)


def _sample_poisson(lam: float, rng: random.Random) -> int:
    return _fast_poisson(lam, rng.random, rng.gauss)


def _sample_neg_binomial(mean: float, k_disp: float, rng: random.Random) -> int:
    if mean <= 0.0:
        return 0
    if k_disp <= 0 or k_disp > 500:
        return _fast_poisson(mean, rng.random, rng.gauss)
    gamma_draw = rng.gammavariate(k_disp, mean / k_disp)
    return _fast_poisson(gamma_draw, rng.random, rng.gauss)


def _sample_binomial(n: int, p: float, rng: random.Random) -> int:
    """Uses Python 3.12+ C-native / fast-path binomial sampling."""
    return _fast_binom(n, p, rng.random, rng.binomialvariate)


def compute_effective_team_shots(
    team: TeamParams,
    opponent: Optional[TeamParams] = None,
) -> float:
    """
    Computes continuous, strictly monotone context-adjusted expected shots combining:
    - Smooth excess shrinkage toward 12.5 when sample_n < 10 (fading linearly over n=6..9)
    - Smooth opponent defensive xGA, relative possession & field-tilt scaling applied to excess
      shots above a structural baseline, guaranteeing d(eff)/d(expected_shots) > 0 everywhere.
    """
    base_shots = max(3.5, float(team.expected_shots))
    n = max(1, int(team.sample_n))
    adj_shots = base_shots
    if n < 10 and adj_shots > 12.5:
        fade_n = 1.0 if n <= 6 else max(0.0, (10 - n) / 4.0)
        alpha_sh = fade_n * min(0.32, 1.4 / (n + 3.5))
        adj_shots = 12.5 + (adj_shots - 12.5) * (1.0 - alpha_sh)

    if (
        opponent is not None
        and getattr(opponent, "expected_shots_against", None) is not None
        and float(opponent.expected_shots_against) > 0
    ):
        opp_sa = max(3.5, min(35.0, float(opponent.expected_shots_against)))
        adj_shots = 0.78 * adj_shots + 0.22 * opp_sa

    ctx_mult = 1.0
    if opponent is not None and getattr(opponent, "expected_xga", None) is not None and float(opponent.expected_xga) > 0:
        opp_xga = float(opponent.expected_xga)
        prior_g = max(0.85, float(team.league_prior_goals or 1.38))
        if opp_xga < prior_g * 0.85:
            opp_ratio = max(0.55, opp_xga / prior_g)
            ctx_mult *= 0.52 + 0.48 * opp_ratio

    team_pos = getattr(team, "possession_share", None)
    opp_pos = getattr(opponent, "possession_share", None) if opponent is not None else None
    if team_pos is not None:
        if opp_pos is not None and (float(team_pos) + float(opp_pos)) > 0.2:
            pos_rel = float(team_pos) / (float(team_pos) + float(opp_pos))
        else:
            pos_rel = float(team_pos)
        if pos_rel < 0.46:
            ctx_mult *= max(0.84, 1.0 - 0.55 * (0.48 - pos_rel))

    if getattr(team, "field_tilt", None) is not None and float(team.field_tilt) < 0.44:
        ctx_mult *= max(0.86, 1.0 - 0.45 * (0.46 - float(team.field_tilt)))

    if (
        opponent is not None
        and getattr(opponent, "ppda", None) is not None
        and getattr(opponent, "possession_share", None) is not None
        and float(opponent.possession_share) >= 0.60
        and float(opponent.ppda) <= 10.5
        and float(getattr(team, "field_tilt", 0.50) or 0.50) <= 0.45
    ):
        ctx_mult *= max(0.88, 1.0 - 0.025 * (10.8 - float(opponent.ppda)))

    if ctx_mult < 1.0 and adj_shots > 6.5:
        slope = max(0.25, 0.15 + 0.85 * ctx_mult)
        adj_shots = 6.5 + (adj_shots - 6.5) * slope

    return max(3.5, round(adj_shots, 4))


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

    lam_goals_h = compute_shrunk_and_blended_lambda(home, opponent=away)
    lam_goals_a = compute_shrunk_and_blended_lambda(away, opponent=home)
    eff_shots_home = compute_effective_team_shots(home, opponent=away)
    eff_shots_away = compute_effective_team_shots(away, opponent=home)

    # Excess opponent shot-blocking (>0.25) compresses effective SOT rate while keeping Total Shots intact (Instinct 01)
    eff_sot_h = min(0.80, max(0.05, home.sot_accuracy_rate * (1.0 - 0.32 * max(0.0, home.opponent_block_rate - 0.25))))
    eff_sot_a = min(0.80, max(0.05, away.sot_accuracy_rate * (1.0 - 0.32 * max(0.0, away.opponent_block_rate - 0.25))))

    home_expected_sot = max(0.5, eff_shots_home * eff_sot_h)
    away_expected_sot = max(0.5, eff_shots_away * eff_sot_a)
    raw_sot_anchor_h = max(0.8, float(home.expected_shots) * float(home.sot_accuracy_rate))
    raw_sot_anchor_a = max(0.8, float(away.expected_shots) * float(away.sot_accuracy_rate))
    use_anchor_h = (float(home.opponent_block_rate) > 0.25) or (eff_shots_home < 9.5)
    use_anchor_a = (float(away.opponent_block_rate) > 0.25) or (eff_shots_away < 9.5)
    conv_denom_h = max(0.5, (0.50 * home_expected_sot + 0.50 * raw_sot_anchor_h) if use_anchor_h else home_expected_sot)
    conv_denom_a = max(0.5, (0.50 * away_expected_sot + 0.50 * raw_sot_anchor_a) if use_anchor_a else away_expected_sot)
    max_conv_h = 0.40 if (eff_shots_home < 9.5 and float(getattr(home, "field_tilt", 0.50) or 0.50) < 0.43) else (0.52 if use_anchor_h else 0.85)
    max_conv_a = 0.40 if (eff_shots_away < 9.5 and float(getattr(away, "field_tilt", 0.50) or 0.50) < 0.43) else (0.52 if use_anchor_a else 0.85)
    p_goal_given_sot_home = min(max_conv_h, max(0.05, lam_goals_h / conv_denom_h))
    p_goal_given_sot_away = min(max_conv_a, max(0.05, lam_goals_a / conv_denom_a))
    if getattr(away, "gk_save_rate", None) is not None and 0.40 <= float(away.gk_save_rate) <= 0.92:
        p_goal_given_sot_home = min(max_conv_h, max(0.05, 0.78 * p_goal_given_sot_home + 0.22 * (1.0 - float(away.gk_save_rate))))
    if getattr(home, "gk_save_rate", None) is not None and 0.40 <= float(home.gk_save_rate) <= 0.92:
        p_goal_given_sot_away = min(max_conv_a, max(0.05, 0.78 * p_goal_given_sot_away + 0.22 * (1.0 - float(home.gk_save_rate))))

    sp_defl_h = 0.015 if (getattr(home, "set_piece_xg_share", None) is not None and float(home.set_piece_xg_share) >= 0.26) else 0.0
    sp_defl_a = 0.015 if (getattr(away, "set_piece_xg_share", None) is not None and float(away.set_piece_xg_share) >= 0.26) else 0.0
    defl_rate_h = min(0.55, max(0.18, 0.22 + 0.30 * home.opponent_block_rate + sp_defl_h))
    defl_rate_a = min(0.55, max(0.18, 0.22 + 0.30 * away.opponent_block_rate + sp_defl_a))
    base_defl_h = min(0.55, max(0.18, 0.22 + 0.30 * min(0.25, home.opponent_block_rate)))
    base_defl_a = min(0.55, max(0.18, 0.22 + 0.30 * min(0.25, away.opponent_block_rate)))

    p_gk_given_miss = 0.55
    exp_miss_clear_h = eff_shots_home * (1.0 - eff_sot_h) * (1.0 - defl_rate_h)
    exp_miss_clear_a = eff_shots_away * (1.0 - eff_sot_a) * (1.0 - defl_rate_a)
    gk_base_h = max(1.2, home.expected_goal_kicks - p_gk_given_miss * exp_miss_clear_a)
    gk_base_a = max(1.2, away.expected_goal_kicks - p_gk_given_miss * exp_miss_clear_h)

    exp_fouls_total = max(2.0, home.expected_fouls + away.expected_fouls)
    exp_tackles_total = max(2.0, home.expected_tackles + away.expected_tackles)
    foul_mult_h = (
        float(home.referee_foul_multiplier)
        if home.referee_foul_multiplier is not None
        else (1.0 + 0.45 * (float(home.referee_discipline_multiplier) - 1.0))
    )
    foul_mult_a = (
        float(away.referee_foul_multiplier)
        if away.referee_foul_multiplier is not None
        else (1.0 + 0.45 * (float(away.referee_discipline_multiplier) - 1.0))
    )

    alpha_1 = 0.46
    alpha_2 = 0.54
    k_h1 = max(2.0, home.overdispersion_k * alpha_1)
    k_h2 = max(2.0, home.overdispersion_k * alpha_2)
    k_a1 = max(2.0, away.overdispersion_k * alpha_1)
    k_a2 = max(2.0, away.overdispersion_k * alpha_2)

    n_sims_pos = max(0, int(n_sims))
    np_mod = _get_np()
    use_vec = np_mod is not None and n_sims_pos >= 64
    use_vec_players = use_vec

    # Canonical order-invariant player profile table + isolated deterministic per-player seeds/RNGs
    prepared_team_profiles: Dict[str, List[Tuple[str, str, Dict[str, Any], int, Optional[random.Random]]]] = {}
    for side_tag, t_obj in (("home", home), ("away", away)):
        raw_profs = t_obj.player_profiles
        if isinstance(raw_profs, dict):
            _t_sh = float(t_obj.expected_shots)
            raw_profs = [
                {
                    "player": k,
                    "share": v.get("share", max(0.02, float(v.get("shots_per90", 1.0)) / max(8.0, _t_sh)))
                    if isinstance(v, dict)
                    else 0.10,
                    **(v if isinstance(v, dict) else {}),
                }
                for k, v in raw_profs.items()
            ]
        canon_items: List[Tuple[str, str, Dict[str, Any]]] = []
        for p in (raw_profs or []):
            if not isinstance(p, dict):
                continue
            p_nm = str(p.get("player") or p.get("player_name") or p.get("name") or "")
            p_sl = _normalize_player_slug(p_nm)
            canon_items.append((p_sl, p_nm, p))
        canon_items.sort(key=lambda item: (item[0], item[1]))
        side_list: List[Tuple[str, str, Dict[str, Any], int, Optional[random.Random]]] = []
        for p_sl, p_nm, p_dict in canon_items:
            p_seed = (seed * 1000003 + zlib.crc32(f"{side_tag}:{p_sl or p_nm}".encode("utf-8"))) & 0x7FFFFFFF
            side_list.append((p_nm, p_sl, p_dict, p_seed, None if use_vec_players else random.Random(p_seed)))
        prepared_team_profiles[side_tag] = side_list

    # Precompute loop-invariant team scalars, Gamma constants & player attributes once before n_sims loop
    r_rand = rng.random
    r_gauss = rng.gauss
    r_binom = rng.binomialvariate
    _exp = math.exp
    _log = math.log
    _log2 = math.log2
    _sqrt = math.sqrt
    _sg = _GAMMA_SG_MAGICCONST

    gc_tempo_0, gc_tempo_1, gc_tempo_2, gc_tempo_3 = _gamma_consts(10.0)
    gc_card_0, gc_card_1, gc_card_2, gc_card_3 = _gamma_consts(3.8)
    gc_k_h1 = _gamma_consts(k_h1) if 1.0 < k_h1 <= 500.0 else None
    gc_k_h2 = _gamma_consts(k_h2) if 1.0 < k_h2 <= 500.0 else None
    gc_k_a1 = _gamma_consts(k_a1) if 1.0 < k_a1 <= 500.0 else None
    gc_k_a2 = _gamma_consts(k_a2) if 1.0 < k_a2 <= 500.0 else None
    if gc_k_h1 is not None:
        kh1_0, kh1_1, kh1_2, kh1_3 = gc_k_h1
    else:
        kh1_0 = kh1_1 = kh1_2 = kh1_3 = 0.0
    if gc_k_h2 is not None:
        kh2_0, kh2_1, kh2_2, kh2_3 = gc_k_h2
    else:
        kh2_0 = kh2_1 = kh2_2 = kh2_3 = 0.0
    if gc_k_a1 is not None:
        ka1_0, ka1_1, ka1_2, ka1_3 = gc_k_a1
    else:
        ka1_0 = ka1_1 = ka1_2 = ka1_3 = 0.0
    if gc_k_a2 is not None:
        ka2_0, ka2_1, ka2_2, ka2_3 = gc_k_a2
    else:
        ka2_0 = ka2_1 = ka2_2 = ka2_3 = 0.0
    _, gc12_1, gc12_2, gc12_3 = _gamma_consts(12.0)
    k_foul_team = 9.2
    _, gcf_1, gcf_2, gcf_3 = _gamma_consts(k_foul_team)
    _, gc18_1, gc18_2, gc18_3 = _gamma_consts(18.0)
    _, gc5_1, gc5_2, gc5_3 = _gamma_consts(5.5)
    _, gc11_1, gc11_2, gc11_3 = _gamma_consts(11.0)
    inv_12 = 1.0 / 12.0
    inv_k_foul = 1.0 / k_foul_team
    inv_18 = 1.0 / 18.0
    inv_5_5 = 1.0 / 5.5
    inv_11_0 = 1.0 / 11.0
    inv_k_card = 1.0 / 3.8

    h_tvb = home.trailing_volume_boost
    a_tvb = away.trailing_volume_boost
    h_exp_corners = home.expected_corners
    a_exp_corners = away.expected_corners
    h_exp_fouls = home.expected_fouls
    a_exp_fouls = away.expected_fouls
    h_exp_cards = home.expected_cards
    a_exp_cards = away.expected_cards
    # Pitch-player card anchor: dampens raw bench/staff/2nd-yellow scrape outliers (>2.35) while preserving <=2.35 baselines
    eff_cards_h = (2.35 + 0.65 * (h_exp_cards - 2.35)) if h_exp_cards > 2.35 else h_exp_cards
    eff_cards_a = (2.35 + 0.65 * (a_exp_cards - 2.35)) if a_exp_cards > 2.35 else a_exp_cards
    h_exp_tackles = home.expected_tackles
    a_exp_tackles = away.expected_tackles
    h_exp_throwins = home.expected_throw_ins
    a_exp_throwins = away.expected_throw_ins
    h_exp_passes = home.expected_passes
    a_exp_passes = away.expected_passes
    inv_h_fouls = 1.0 / max(1.0, h_exp_fouls)
    inv_a_fouls = 1.0 / max(1.0, a_exp_fouls)
    inv_h_fouls_card = inv_h_fouls * (float(home.referee_discipline_multiplier) / max(0.50, foul_mult_h))
    inv_a_fouls_card = inv_a_fouls * (float(away.referee_discipline_multiplier) / max(0.50, foul_mult_a))
    inv_h_eff_sh = 1.0 / max(1.0, eff_shots_home)
    inv_a_eff_sh = 1.0 / max(1.0, eff_shots_away)
    inv_tackles_total = 1.0 / exp_tackles_total
    corner_sub_h = base_defl_h * (eff_shots_home * (1.0 - home.sot_accuracy_rate))
    corner_sub_a = base_defl_a * (eff_shots_away * (1.0 - away.sot_accuracy_rate))
    trail_pass_h = 1.05 + 0.20 * max(0.0, h_tvb - 1.15)
    trail_pass_a = 1.05 + 0.20 * max(0.0, a_tvb - 1.15)

    c_eff_sot_h = _log2(1.0 - eff_sot_h) if eff_sot_h <= 0.5 else _log2(eff_sot_h)
    gt_eff_sot_h = eff_sot_h > 0.5
    c_eff_sot_a = _log2(1.0 - eff_sot_a) if eff_sot_a <= 0.5 else _log2(eff_sot_a)
    gt_eff_sot_a = eff_sot_a > 0.5
    c_pgoal_h = _log2(1.0 - p_goal_given_sot_home) if p_goal_given_sot_home <= 0.5 else _log2(p_goal_given_sot_home)
    gt_pgoal_h = p_goal_given_sot_home > 0.5
    c_pgoal_a = _log2(1.0 - p_goal_given_sot_away) if p_goal_given_sot_away <= 0.5 else _log2(p_goal_given_sot_away)
    gt_pgoal_a = p_goal_given_sot_away > 0.5
    c_defl_h = _log2(1.0 - defl_rate_h) if defl_rate_h <= 0.5 else _log2(defl_rate_h)
    gt_defl_h = defl_rate_h > 0.5
    c_defl_a = _log2(1.0 - defl_rate_a) if defl_rate_a <= 0.5 else _log2(defl_rate_a)
    gt_defl_a = defl_rate_a > 0.5
    c_pgk_miss = _log2(1.0 - p_gk_given_miss) if p_gk_given_miss <= 0.5 else _log2(p_gk_given_miss)
    gt_pgk_miss = p_gk_given_miss > 0.5
    pair_cache = _PAIR_CACHE

    # Precompute loop-invariant per-player attributes ONCE before the 5,000-sim loop
    gk_zero_template: Dict[str, Tuple[int, int]] = {}
    side_precomputed: List[Tuple[Any, ...]] = []
    for side_tag, team_obj, default_sot_p in (
        ("home", home, eff_sot_h),
        ("away", away, eff_sot_a),
    ):
        team_block_r = team_obj.opponent_block_rate
        block_atten = 1.0 - 0.32 * max(0.0, team_block_r - 0.25)
        wide_funnel = bool(getattr(team_obj, "wide_funnel_attack", False))
        xi_unc_ge = team_obj.xi_uncertainty >= 0.055
        high_block = team_block_r >= 0.26
        p_names: List[str] = []
        p_modes: List[int] = []
        p_n1: List[float] = []
        p_t1: List[float] = []
        p_n2: List[float] = []
        p_t2: List[float] = []
        p_cn1: List[float] = []
        p_ct1: List[float] = []
        p_cn2: List[float] = []
        p_ct2: List[float] = []
        p_seeds: List[int] = []
        p_rands: List[Any] = []
        p_binoms: List[Any] = []
        sot_rates_buf: List[float] = []
        active_names_side: List[str] = []

        for p_name, _p_slug, p, p_seed, p_rng in prepared_team_profiles[side_tag]:
            p_role = str(p.get("role") or "").strip().upper()
            p_status = str(p.get("status") or "").strip().upper()
            raw_share_num = float(p.get("share", 0.0) or 0.0)
            if (p_role in _GK_ROLES and raw_share_num <= 0.0) or (p_status in _UNAVAILABLE_STATUSES):
                gk_zero_template[p_name] = (0, 0)
                continue
            active_names_side.append(p_name)
            p_shots_p90 = float(p.get("shots_per90", 0.0) or 0.0)
            raw_share_val = p.get("share")
            base_share = min(0.60, max(0.01, float(raw_share_val if raw_share_val is not None else 0.18)))
            role_sot_mult = 1.0
            if p_role in _DEFENSIVE_OR_GK_ROLES and p_shots_p90 < 1.8:
                base_share = min(base_share, 0.14)
                role_sot_mult = 0.90
            poacher_isolated = _has_poacher_isolation_risk(p, team_obj)
            if poacher_isolated:
                base_share_norm = min(base_share, 0.22) * (0.78 if wide_funnel else 0.84)
                base_share_trail = (base_share_norm * 0.85) if high_block else base_share_norm
                role_sot_mult = min(role_sot_mult, 0.90)
            else:
                base_share_norm = base_share
                base_share_trail = base_share

            starter_ok = bool(p.get("starter_confirmed", True))
            is_projected_starter = p_status in _PROJECTED_STARTER_STATUSES
            raw_exp_mins = p.get("expected_minutes")
            exp_mins = float(
                raw_exp_mins
                if raw_exp_mins is not None
                else (
                    (74.0 if (poacher_isolated and xi_unc_ge) else 90.0)
                    if starter_ok
                    else 28.0
                )
            )
            if starter_ok:
                mode = 3 if poacher_isolated else 0
                min_f = min(1.0, max(0.35, exp_mins / 90.0))
                n1, t1 = base_share_norm * min_f, base_share_trail * min_f
                n2, t2 = 0.0, 0.0
            elif is_projected_starter and exp_mins >= 55.0:
                mode = 1
                cameo_f = min(0.50, max(0.30, exp_mins / 180.0))
                proj_f = min(0.95, max(0.45, exp_mins / 90.0))
                n1, t1 = base_share_norm * cameo_f, base_share_trail * cameo_f
                n2, t2 = base_share_norm * proj_f, base_share_trail * proj_f
            else:
                mode = 2
                bench_f = min(0.55, max(0.20, exp_mins / 90.0))
                n1, t1 = base_share_norm * bench_f, base_share_trail * bench_f
                n2, t2 = base_share_norm, base_share_trail

            raw_sot_val = p.get("sot_rate")
            raw_p_sot = float(raw_sot_val if raw_sot_val is not None else default_sot_p)
            p_sot_rate = min(0.75, max(0.10, raw_p_sot * block_atten * role_sot_mult))
            sot_rates_buf.append(p_sot_rate)
            p_names.append(p_name)
            p_modes.append(mode)
            p_n1.append(n1)
            p_t1.append(t1)
            p_n2.append(n2)
            p_t2.append(t2)
            p_cn1.append(_log2(1.0 - n1) if 0.0 < n1 <= 0.5 else 0.0)
            p_ct1.append(_log2(1.0 - t1) if 0.0 < t1 <= 0.5 else 0.0)
            p_cn2.append(_log2(1.0 - n2) if 0.0 < n2 <= 0.5 else 0.0)
            p_ct2.append(_log2(1.0 - t2) if 0.0 < t2 <= 0.5 else 0.0)
            p_seeds.append(p_seed)
            p_rands.append(p_rng.random if p_rng is not None else None)
            p_binoms.append(p_rng.binomialvariate if p_rng is not None else None)

        for a_nm in active_names_side:
            gk_zero_template[a_nm] = (0, 0)
        m_len = len(p_names)
        side_precomputed.append(
            (
                side_tag == "home",
                default_sot_p,
                m_len,
                tuple(range(m_len)),
                p_names,
                p_modes,
                p_n1,
                p_t1,
                p_n2,
                p_t2,
                p_cn1,
                p_ct1,
                p_cn2,
                p_ct2,
                sot_rates_buf,
                p_seeds,
                p_rands,
                p_binoms,
                [0.0] * m_len,
                [0.0] * m_len,
                [0] * m_len,
                [0] * m_len,
            )
        )

    sc_deadlock = 0
    sc_balanced = 0
    sc_highevent = 0
    sc_early = 0
    sc_blowout = 0
    invariant_errors: List[str] = []

    records = [None] * n_sims_pos  # type: ignore[list-item]
    has_active_players = any(s[2] > 0 for s in side_precomputed)
    if use_vec:
        g_main = np_mod.random.default_rng(seed)

        def _vec_nb(mean_arr: Any, k_val: float) -> Any:
            pos_mean = np_mod.maximum(0.0, mean_arr)
            if 1.0 < k_val <= 500.0:
                lam_arr = g_main.gamma(k_val, pos_mean * (1.0 / k_val))
            else:
                lam_arr = pos_mean
            return g_main.poisson(np_mod.maximum(0.0, lam_arr))

        tempo_arr = g_main.gamma(10.0, 0.1, size=n_sims_pos)
        pace_shift_arr = np_mod.maximum(0.20, 1.0 + pace_correlation * (tempo_arr - 1.0))

        # --- PHASE 1 (0-45') ---
        shots_h_1 = _vec_nb((eff_shots_home * alpha_1) * pace_shift_arr, k_h1)
        shots_a_1 = _vec_nb((eff_shots_away * alpha_1) * pace_shift_arr, k_a1)
        sot_h_1 = g_main.binomial(shots_h_1, eff_sot_h)
        sot_a_1 = g_main.binomial(shots_a_1, eff_sot_a)
        goals_h_1 = g_main.binomial(sot_h_1, p_goal_given_sot_home)
        goals_a_1 = g_main.binomial(sot_a_1, p_goal_given_sot_away)

        # --- 5-SCRIPT HALFTIME GAME-STATE TRANSITION KERNEL (Sistema H3 + inst_08 + inst_10) ---
        diff_1_arr = goals_h_1 - goals_a_1
        tot_1_arr = goals_h_1 + goals_a_1
        abs_diff_1_arr = np_mod.abs(diff_1_arr)

        m_blowout = abs_diff_1_arr >= 3
        m_early = (~m_blowout) & ((abs_diff_1_arr == 1) | (abs_diff_1_arr == 2))
        m_highevent = (~m_blowout) & (~m_early) & (tot_1_arr >= 4)
        m_balanced = (~m_blowout) & (~m_early) & (~m_highevent) & (tot_1_arr >= 2)
        m_deadlock = (~m_blowout) & (~m_early) & (~m_highevent) & (~m_balanced)

        sc_blowout = int(m_blowout.sum())
        sc_early = int(m_early.sum())
        sc_highevent = int(m_highevent.sum())
        sc_balanced = int(m_balanced.sum())
        sc_deadlock = int(m_deadlock.sum())

        script_code = np_mod.zeros(n_sims_pos, dtype=np_mod.int8)
        script_code[m_balanced] = 1
        script_code[m_highevent] = 2
        script_code[m_early] = 3
        script_code[m_blowout] = 4

        state_vol_h = np_mod.full(n_sims_pos, 0.985, dtype=np_mod.float64)
        state_vol_a = np_mod.full(n_sims_pos, 0.985, dtype=np_mod.float64)
        eff_sot_h_2 = np_mod.full(n_sims_pos, eff_sot_h, dtype=np_mod.float64)
        eff_sot_a_2 = np_mod.full(n_sims_pos, eff_sot_a, dtype=np_mod.float64)

        if sc_highevent:
            state_vol_h[m_highevent] = 1.03 * 0.985
            state_vol_a[m_highevent] = 1.03 * 0.985
            eff_sot_h_2[m_highevent] = min(0.80, eff_sot_h * 1.05)
            eff_sot_a_2[m_highevent] = min(0.80, eff_sot_a * 1.05)
        if sc_early:
            m_eh = m_early & (diff_1_arr > 0)
            m_ea = m_early & (diff_1_arr < 0)
            if m_eh.any():
                state_vol_a[m_eh] = a_tvb * 0.985
                state_vol_h[m_eh] = np_mod.where(diff_1_arr[m_eh] >= 2, 0.90 * 0.985, 0.97 * 0.985)
                eff_sot_h_2[m_eh] = min(0.80, eff_sot_h * 1.08)
                eff_sot_a_2[m_eh] = min(0.80, eff_sot_a * 1.03)
            if m_ea.any():
                state_vol_h[m_ea] = h_tvb * 0.985
                state_vol_a[m_ea] = np_mod.where(diff_1_arr[m_ea] <= -2, 0.90 * 0.985, 0.97 * 0.985)
                eff_sot_a_2[m_ea] = min(0.80, eff_sot_a * 1.08)
                eff_sot_h_2[m_ea] = min(0.80, eff_sot_h * 1.03)
        if sc_blowout:
            m_bh = m_blowout & (diff_1_arr >= 3)
            m_ba = m_blowout & (diff_1_arr <= -3)
            if m_bh.any():
                state_vol_h[m_bh] = 0.76 * 0.985
                state_vol_a[m_bh] = 0.95 * 0.985
                eff_sot_h_2[m_bh] = min(0.80, eff_sot_h * 1.14)
                eff_sot_a_2[m_bh] = max(0.05, eff_sot_a * 0.94)
            if m_ba.any():
                state_vol_a[m_ba] = 0.76 * 0.985
                state_vol_h[m_ba] = 0.95 * 0.985
                eff_sot_a_2[m_ba] = min(0.80, eff_sot_a * 1.14)
                eff_sot_h_2[m_ba] = max(0.05, eff_sot_h * 0.94)

        eff_sot_h_2 = np_mod.clip(eff_sot_h_2, 0.0, 1.0)
        eff_sot_a_2 = np_mod.clip(eff_sot_a_2, 0.0, 1.0)

        # --- PHASE 2 (45-90') ---
        shots_h_2 = _vec_nb((eff_shots_home * alpha_2) * pace_shift_arr * state_vol_h, k_h2)
        shots_a_2 = _vec_nb((eff_shots_away * alpha_2) * pace_shift_arr * state_vol_a, k_a2)
        sot_h_2 = g_main.binomial(shots_h_2, eff_sot_h_2)
        sot_a_2 = g_main.binomial(shots_a_2, eff_sot_a_2)
        goals_h_2 = g_main.binomial(sot_h_2, p_goal_given_sot_home)
        goals_a_2 = g_main.binomial(sot_a_2, p_goal_given_sot_away)

        shots_h = shots_h_1 + shots_h_2
        shots_a = shots_a_1 + shots_a_2
        sot_h = sot_h_1 + sot_h_2
        sot_a = sot_a_1 + sot_a_2
        goals_h = goals_h_1 + goals_h_2
        goals_a = goals_a_1 + goals_a_2

        # 3. Balanced Dixon-Coles low-score dependence coupling
        if dixon_coles_rho != 0.0:
            low_mask = (goals_h <= 1) & (goals_a <= 1)
            if low_mask.any():
                t_dc = np_mod.ones(n_sims_pos, dtype=np_mod.float64)
                t_dc[(goals_h == 0) & (goals_a == 0)] = 1.0 - lam_goals_h * lam_goals_a * dixon_coles_rho
                t_dc[(goals_h == 0) & (goals_a == 1)] = 1.0 + lam_goals_h * dixon_coles_rho
                t_dc[(goals_h == 1) & (goals_a == 0)] = 1.0 + lam_goals_a * dixon_coles_rho
                t_dc[(goals_h == 1) & (goals_a == 1)] = 1.0 - dixon_coles_rho
                tau_arr = np_mod.maximum(0.01, t_dc)
                dc_thr = np_mod.minimum(0.90, 1.0 - tau_arr)
                u_dc1 = g_main.random(n_sims_pos)
                u_dc2 = g_main.random(n_sims_pos)
                if dixon_coles_rho < 0.0:
                    flip_m = low_mask & ((goals_h + goals_a) == 1) & (tau_arr < 1.0) & (u_dc1 < dc_thr)
                    if flip_m.any():
                        to_zero = flip_m & (u_dc2 < 0.50)
                        to_one = flip_m & (u_dc2 >= 0.50)
                        goals_h[to_zero] = 0
                        goals_a[to_zero] = 0
                        goals_h[to_one] = 1
                        goals_a[to_one] = 1
                else:
                    flip_m = low_mask & (goals_h == goals_a) & (tau_arr < 1.0) & (u_dc1 < dc_thr)
                    if flip_m.any():
                        to_h = flip_m & (u_dc2 < 0.50)
                        to_a = flip_m & (u_dc2 >= 0.50)
                        goals_h[to_h] = 1
                        goals_a[to_h] = 0
                        goals_h[to_a] = 0
                        goals_a[to_a] = 1
                sot_h = np_mod.maximum(sot_h, goals_h)
                shots_h = np_mod.maximum(shots_h, sot_h)
                sot_a = np_mod.maximum(sot_a, goals_a)
                shots_a = np_mod.maximum(shots_a, sot_a)

        # 4. Goalkeeper Saves = Rival SOT - Rival Goals
        saves_h = np_mod.maximum(0, sot_a - goals_a)
        saves_a = np_mod.maximum(0, sot_h - goals_h)

        # 5. Corners & Goal Kicks
        off_target_h = np_mod.maximum(0, shots_h - sot_h)
        off_target_a = np_mod.maximum(0, shots_a - sot_a)
        shot_corners_h = g_main.binomial(off_target_h, defl_rate_h)
        shot_corners_a = g_main.binomial(off_target_a, defl_rate_a)
        corner_state_mult_h = np_mod.where(
            (goals_h < goals_a) | (diff_1_arr < 0),
            h_tvb,
            np_mod.where(goals_h >= goals_a + 2, 0.92, 1.0),
        )
        corner_state_mult_a = np_mod.where(
            (goals_a < goals_h) | (diff_1_arr > 0),
            a_tvb,
            np_mod.where(goals_a >= goals_h + 2, 0.92, 1.0),
        )
        corner_base_h = np_mod.maximum(0.5, h_exp_corners * corner_state_mult_h - corner_sub_h)
        corner_base_a = np_mod.maximum(0.5, a_exp_corners * corner_state_mult_a - corner_sub_a)
        corners_h = _vec_nb(corner_base_h, 12.0) + shot_corners_h
        corners_a = _vec_nb(corner_base_a, 12.0) + shot_corners_a

        missed_clear_h = np_mod.maximum(0, off_target_h - shot_corners_h)
        missed_clear_a = np_mod.maximum(0, off_target_a - shot_corners_a)
        gk_state_h = np_mod.where(diff_1_arr >= 1, 1.05, np_mod.where(diff_1_arr < 0, 0.95, 1.0))
        gk_state_a = np_mod.where(diff_1_arr <= -1, 1.05, np_mod.where(diff_1_arr > 0, 0.95, 1.0))
        gkicks_h = _vec_nb(gk_base_h * gk_state_h, 12.0) + g_main.binomial(missed_clear_a, p_gk_given_miss)
        gkicks_a = _vec_nb(gk_base_a * gk_state_a, 12.0) + g_main.binomial(missed_clear_h, p_gk_given_miss)

        # 6. Fouls (NegBin k ~ 12.1 empirical overdispersion) & Cards (inst_09 pitch-player & low-friction calibration)
        goal_diff_arr = goals_h - goals_a
        goals_total_arr = goals_h + goals_a
        foul_pace = np_mod.maximum(0.35, 1.0 + 0.50 * (tempo_arr - 1.0)) * np_mod.where(abs_diff_1_arr <= 1, 1.005, 0.94)
        foul_state_h = np_mod.where(
            (goal_diff_arr >= 2) | (diff_1_arr >= 2),
            0.88,
            np_mod.where((goal_diff_arr <= -2) | (diff_1_arr <= -2), 1.05, 1.0),
        )
        foul_state_a = np_mod.where(
            (goal_diff_arr <= -2) | (diff_1_arr <= -2),
            0.88,
            np_mod.where((goal_diff_arr >= 2) | (diff_1_arr >= 2), 1.05, 1.0),
        )
        fouls_h = _vec_nb((h_exp_fouls * foul_mult_h) * foul_pace * foul_state_h, k_foul_team)
        fouls_a = _vec_nb((a_exp_fouls * foul_mult_a) * foul_pace * foul_state_a, k_foul_team)
        fouls_total = fouls_h + fouls_a

        card_disp = g_main.gamma(3.8, inv_k_card, size=n_sims_pos)
        card_state_h = np_mod.where(fouls_total < (0.90 * exp_fouls_total), 0.86, 0.93)
        card_state_a = card_state_h.copy()
        m_close_ge2 = (np_mod.abs(goal_diff_arr) <= 1) & (goals_total_arr >= 2)
        card_state_h[m_close_ge2] = 1.04
        card_state_a[m_close_ge2] = 1.04
        m_a_lead2 = (goal_diff_arr <= -2) | (diff_1_arr <= -2)
        card_state_h[m_a_lead2] = 1.06
        card_state_a[m_a_lead2] = 0.74
        m_h_lead2 = (goal_diff_arr >= 2) | (diff_1_arr >= 2)
        card_state_h[m_h_lead2] = 0.74
        card_state_a[m_h_lead2] = 1.06
        if sc_blowout:
            m_bw_tie = m_blowout & (np_mod.abs(goal_diff_arr) < 2)
            m_bw_h = m_blowout & (goal_diff_arr >= 2)
            m_bw_a = m_blowout & (goal_diff_arr <= -2)
            card_state_h[m_bw_tie] = 0.82
            card_state_a[m_bw_tie] = 0.82
            card_state_h[m_bw_h] = 0.66
            card_state_a[m_bw_h] = 0.96
            card_state_h[m_bw_a] = 0.96
            card_state_a[m_bw_a] = 0.66

        p_card_h = np_mod.clip((eff_cards_h * inv_h_fouls_card) * card_state_h * card_disp, 0.02, 0.48)
        p_card_a = np_mod.clip((eff_cards_a * inv_a_fouls_card) * card_state_a * card_disp, 0.02, 0.48)
        cards_h = g_main.binomial(fouls_h, p_card_h)
        cards_a = g_main.binomial(fouls_a, p_card_a)

        # 7. Tackles, Throw-ins & Passes
        tackle_tempo = 1.0 + 0.35 * (tempo_arr - 1.0)
        duel_factor_h = 0.50 * tackle_tempo + 0.25 * (fouls_a * inv_a_fouls) + 0.25 * (shots_a * inv_a_eff_sh)
        duel_factor_a = 0.50 * tackle_tempo + 0.25 * (fouls_h * inv_h_fouls) + 0.25 * (shots_h * inv_h_eff_sh)
        tackles_h = _vec_nb(h_exp_tackles * (0.45 + 0.55 * duel_factor_h), 18.0)
        tackles_a = _vec_nb(a_exp_tackles * (0.45 + 0.55 * duel_factor_a), 18.0)
        tackles_total = tackles_h + tackles_a

        lat_factor = np_mod.clip(1.0 + 0.18 * (tempo_arr - 1.0) + 0.10 * (tackles_total * inv_tackles_total - 1.0), 0.75, 1.30)
        throwins_h = _vec_nb(h_exp_throwins * lat_factor, 18.0)
        throwins_a = _vec_nb(a_exp_throwins * lat_factor, 18.0)

        dead_balls = corners_h + corners_a + gkicks_h + gkicks_a
        db_ex = np_mod.maximum(0, dead_balls - 25)
        bip_factor = np_mod.clip(1.0 + 0.14 * (tempo_arr - 1.0) - 0.0055 * (fouls_total - 22.5) - 0.004 * db_ex, 0.74, 1.18)
        pass_state_h = np_mod.where(diff_1_arr < 0, trail_pass_h, np_mod.where(diff_1_arr >= 1, 0.91, 1.0))
        pass_state_a = np_mod.where(diff_1_arr > 0, trail_pass_a, np_mod.where(diff_1_arr <= -1, 0.91, 1.0))
        mu_pass_h = h_exp_passes * bip_factor * pass_state_h
        mu_pass_a = a_exp_passes * bip_factor * pass_state_a
        sig_pass_h = np_mod.maximum(48.0, 0.138 * mu_pass_h)
        sig_pass_a = np_mod.maximum(48.0, 0.138 * mu_pass_a)
        passes_h = np_mod.maximum(80, np_mod.rint(g_main.normal(mu_pass_h, sig_pass_h)).astype(np_mod.int64))
        passes_a = np_mod.maximum(80, np_mod.rint(g_main.normal(mu_pass_a, sig_pass_a)).astype(np_mod.int64))

        # 8. Order-invariant vectorized player sampling
        rec_players = [gk_zero_template.copy() for _ in range(n_sims_pos)]
        pre_np_player_cols: Dict[Tuple[str, int], Any] = {}
        if gk_zero_template:
            zero_f_arr = np_mod.zeros(n_sims_pos, dtype=np_mod.float64)
            for z_nm in gk_zero_template:
                pre_np_player_cols[(z_nm, 0)] = zero_f_arr
                pre_np_player_cols[(z_nm, 1)] = zero_f_arr

        if has_active_players:
            for (
                is_home_side,
                default_sot_p,
                m_cnt,
                idx_range,
                p_names,
                p_modes,
                p_n1,
                p_t1,
                p_n2,
                p_t2,
                _p_cn1,
                _p_ct1,
                _p_cn2,
                _p_ct2,
                sot_rates_buf,
                p_seeds,
                _p_rands,
                _p_binoms,
                _eff_shares,
                _c_effs,
                _p_shots,
                _p_sots,
            ) in side_precomputed:
                if m_cnt == 0:
                    continue
                team_shots_arr = shots_h if is_home_side else shots_a
                team_sot_arr = sot_h if is_home_side else sot_a
                trailing_arr = (diff_1_arr < 0) if is_home_side else (diff_1_arr > 0)

                eff_mat = np_mod.empty((m_cnt, n_sims_pos), dtype=np_mod.float64)
                gens: List[Any] = [None] * m_cnt
                for idx_p in idx_range:
                    g = np_mod.random.default_rng(p_seeds[idx_p])
                    gens[idx_p] = g
                    mode = p_modes[idx_p]
                    if mode == 0:
                        disp = g.gamma(18.0, inv_18, size=n_sims_pos)
                        b1_v = np_mod.where(trailing_arr, p_t1[idx_p], p_n1[idx_p])
                        eff_mat[idx_p] = np_mod.minimum(0.70, b1_v * disp)
                    elif mode == 3:
                        disp = g.gamma(5.5, inv_5_5, size=n_sims_pos)
                        b1_v = np_mod.where(trailing_arr, p_t1[idx_p], p_n1[idx_p])
                        eff_mat[idx_p] = np_mod.minimum(0.70, b1_v * disp)
                    elif mode == 1:
                        u_rot = g.random(n_sims_pos)
                        disp = g.gamma(11.0, inv_11_0, size=n_sims_pos)
                        cameo = np_mod.where(trailing_arr, p_t1[idx_p], p_n1[idx_p])
                        full = np_mod.minimum(0.70, np_mod.where(trailing_arr, p_t2[idx_p], p_n2[idx_p]) * disp)
                        eff_mat[idx_p] = np_mod.where(u_rot < 0.10, cameo, full)
                    else:
                        u_rot = g.random(n_sims_pos)
                        b1_v = np_mod.where(trailing_arr, p_t1[idx_p], p_n1[idx_p])
                        b2_v = np_mod.where(trailing_arr, p_t2[idx_p], p_n2[idx_p])
                        eff_mat[idx_p] = np_mod.where(u_rot < 0.25, 0.0, np_mod.where(u_rot < 0.80, b1_v, b2_v))

                sum_eff = eff_mat.sum(axis=0)
                over_92 = sum_eff > 0.92
                if over_92.any():
                    eff_mat[:, over_92] *= (0.92 / sum_eff[over_92])
                eff_mat = np_mod.clip(eff_mat, 0.0, 1.0)

                p_shots_mat = np_mod.empty((m_cnt, n_sims_pos), dtype=np_mod.int64)
                for idx_p in idx_range:
                    p_shots_mat[idx_p] = gens[idx_p].binomial(team_shots_arr, eff_mat[idx_p])

                tot_p = p_shots_mat.sum(axis=0)
                over_sh_mask = (tot_p > team_shots_arr) & (tot_p > 0)
                if over_sh_mask.any():
                    over_sims = np_mod.flatnonzero(over_sh_mask).tolist()
                    sh_sub = p_shots_mat[:, over_sh_mask].T.tolist()
                    tot_sub = tot_p[over_sh_mask].tolist()
                    cap_sub = team_shots_arr[over_sh_mask].tolist()
                    for k_pos, sim_idx in enumerate(over_sims):
                        row_sh = sh_sub[k_pos]
                        t_cap = cap_sub[k_pos]
                        t_tot = tot_sub[k_pos]
                        excess = t_tot - t_cap
                        exact_cuts = [(sh * excess) / t_tot for sh in row_sh]
                        floor_cuts = [sh if sh < int(ex) else int(ex) for sh, ex in zip(row_sh, exact_cuts)]
                        rem_excess = excess
                        for idx_e, fc in enumerate(floor_cuts):
                            row_sh[idx_e] -= fc
                            rem_excess -= fc
                        if rem_excess == 1:
                            best_i = -1
                            best_key = (1.0, m_cnt)
                            for i in idx_range:
                                if row_sh[i] > 0:
                                    k_t = (-(exact_cuts[i] - floor_cuts[i]), (i - sim_idx) % m_cnt)
                                    if k_t < best_key:
                                        best_key = k_t
                                        best_i = i
                            if best_i >= 0:
                                row_sh[best_i] -= 1
                        elif rem_excess > 1:
                            cands = [
                                (-(exact_cuts[i] - floor_cuts[i]), (i - sim_idx) % m_cnt, i)
                                for i in idx_range
                                if row_sh[i] > 0
                            ]
                            cands.sort()
                            for _, _, i in cands[:rem_excess]:
                                row_sh[i] -= 1
                    p_shots_mat[:, over_sh_mask] = np_mod.asarray(sh_sub, dtype=np_mod.int64).T
                    tot_p[over_sh_mask] = team_shots_arr[over_sh_mask]

                sot_rates_arr = np_mod.asarray(sot_rates_buf, dtype=np_mod.float64)
                p_shot_sot_exp = (sot_rates_arr[:, None] * p_shots_mat).sum(axis=0)
                rem_sh = np_mod.maximum(0, team_shots_arr - tot_p)
                expected_p_sot_cond = p_shot_sot_exp + rem_sh * default_sot_p
                active_sot = (team_sot_arr > 0) & (tot_p > 0) & (expected_p_sot_cond > 1e-6)
                if active_sot.any():
                    cond_scale = np_mod.zeros(n_sims_pos, dtype=np_mod.float64)
                    cond_scale[active_sot] = np_mod.minimum(
                        2.25,
                        np_mod.maximum(0.0, team_sot_arr[active_sot] / expected_p_sot_cond[active_sot]),
                    )
                    p_sots_mat = np_mod.empty((m_cnt, n_sims_pos), dtype=np_mod.int64)
                    for idx_p in idx_range:
                        p_s_arr = np_mod.clip(sot_rates_buf[idx_p] * cond_scale, 0.0, 0.98)
                        p_sots_mat[idx_p] = gens[idx_p].binomial(p_shots_mat[idx_p], p_s_arr)
                    tot_sot = p_sots_mat.sum(axis=0)
                    over_sot_mask = (tot_sot > team_sot_arr) & (tot_sot > 0)
                    if over_sot_mask.any():
                        over_sot_sims = np_mod.flatnonzero(over_sot_mask).tolist()
                        st_sub = p_sots_mat[:, over_sot_mask].T.tolist()
                        tot_st_sub = tot_sot[over_sot_mask].tolist()
                        cap_st_sub = team_sot_arr[over_sot_mask].tolist()
                        for k_pos, sim_idx in enumerate(over_sot_sims):
                            row_st = st_sub[k_pos]
                            s_cap = cap_st_sub[k_pos]
                            s_tot = tot_st_sub[k_pos]
                            excess_s = s_tot - s_cap
                            exact_cuts_s = [(st * excess_s) / s_tot for st in row_st]
                            floor_cuts_s = [st if st < int(ex) else int(ex) for st, ex in zip(row_st, exact_cuts_s)]
                            rem_excess_s = excess_s
                            for idx_e, fc in enumerate(floor_cuts_s):
                                row_st[idx_e] -= fc
                                rem_excess_s -= fc
                            if rem_excess_s == 1:
                                best_i = -1
                                best_key = (1.0, m_cnt)
                                for i in idx_range:
                                    if row_st[i] > 0:
                                        k_t = (-(exact_cuts_s[i] - floor_cuts_s[i]), (i - sim_idx) % m_cnt)
                                        if k_t < best_key:
                                            best_key = k_t
                                            best_i = i
                                if best_i >= 0:
                                    row_st[best_i] -= 1
                            elif rem_excess_s > 1:
                                cands_s = [
                                    (-(exact_cuts_s[i] - floor_cuts_s[i]), (i - sim_idx) % m_cnt, i)
                                    for i in idx_range
                                    if row_st[i] > 0
                                ]
                                cands_s.sort()
                                for _, _, i in cands_s[:rem_excess_s]:
                                    row_st[i] -= 1
                        p_sots_mat[:, over_sot_mask] = np_mod.asarray(st_sub, dtype=np_mod.int64).T
                    p_sots_mat = np_mod.minimum(p_sots_mat, p_shots_mat)
                else:
                    p_sots_mat = np_mod.zeros((m_cnt, n_sims_pos), dtype=np_mod.int64)

                for idx_p in idx_range:
                    p_nm = p_names[idx_p]
                    sh_row = p_shots_mat[idx_p]
                    st_row = p_sots_mat[idx_p]
                    pre_np_player_cols[(p_nm, 0)] = sh_row.astype(np_mod.float64)
                    pre_np_player_cols[(p_nm, 1)] = st_row.astype(np_mod.float64)
                    nz_idx = np_mod.flatnonzero(sh_row > 0)
                    if len(nz_idx) > 0:
                        for s_i, sv, tv in zip(nz_idx.tolist(), sh_row[nz_idx].tolist(), st_row[nz_idx].tolist()):
                            rec_players[s_i][p_nm] = pair_cache[sv][tv] if sv < 32 else (sv, tv)

        if bool(((sot_h > shots_h) | (sot_a > shots_a)).any()):
            bad_i = int(np_mod.flatnonzero((sot_h > shots_h) | (sot_a > shots_a))[0])
            invariant_errors.append(f"Sim {bad_i}: SOT > Shots")
        elif bool(((goals_h > sot_h) | (goals_a > sot_a)).any()):
            bad_i = int(np_mod.flatnonzero((goals_h > sot_h) | (goals_a > sot_a))[0])
            invariant_errors.append(f"Sim {bad_i}: Goals > SOT")

        shots_total_arr = shots_h + shots_a
        sot_total_arr = sot_h + sot_a
        saves_total_arr = saves_h + saves_a
        corners_total_arr = corners_h + corners_a
        cards_total_arr = cards_h + cards_a
        gkicks_total_arr = gkicks_h + gkicks_a
        throwins_total_arr = throwins_h + throwins_a
        passes_total_arr = passes_h + passes_a

        _script_names = (
            "0_0_DEADLOCK_SIEGE",
            "BALANCED_1_1_FRICTION",
            "HIGH_EVENT_DRAW_TRANSITION",
            "EARLY_BREAKTHROUGH_OPEN",
            "BLOWOUT_MERCY_THROTTLE",
        )
        records = [
            {
                "tempo": tp,
                "goals_h_1": gh1,
                "goals_a_1": ga1,
                "goals_h": gh,
                "goals_a": ga,
                "goals_total": gt,
                "goal_diff": gd,
                "shots_h": shh,
                "shots_a": sha,
                "shots_total": sht,
                "sot_h": soth,
                "sot_a": sota,
                "sot_total": sott,
                "off_target_or_blocked_h": ofh,
                "off_target_or_blocked_a": ofa,
                "saves_h": svh,
                "saves_a": sva,
                "saves_total": svt,
                "corners_h": ch,
                "corners_a": ca,
                "corners_total": ct,
                "fouls_h": fh,
                "fouls_a": fa,
                "fouls_total": ft,
                "cards_h": cdh,
                "cards_a": cda,
                "cards_total": cdt,
                "gkicks_h": gkh,
                "gkicks_a": gka,
                "gkicks_total": gkt,
                "throwins_h": thh,
                "throwins_a": tha,
                "throwins_total": tht,
                "tackles_h": tkh,
                "tackles_a": tka,
                "tackles_total": tkt,
                "passes_h": psh,
                "passes_a": psa,
                "passes_total": pst,
                "script": _script_names[sc_i],
                "players": pl_d,
            }
            for (
                tp, gh1, ga1, gh, ga, gt, gd,
                shh, sha, sht, soth, sota, sott, ofh, ofa,
                svh, sva, svt, ch, ca, ct, fh, fa, ft,
                cdh, cda, cdt, gkh, gka, gkt, thh, tha, tht,
                tkh, tka, tkt, psh, psa, pst, sc_i, pl_d,
            ) in zip(
                tempo_arr.tolist(),
                goals_h_1.tolist(),
                goals_a_1.tolist(),
                goals_h.tolist(),
                goals_a.tolist(),
                goals_total_arr.tolist(),
                goal_diff_arr.tolist(),
                shots_h.tolist(),
                shots_a.tolist(),
                shots_total_arr.tolist(),
                sot_h.tolist(),
                sot_a.tolist(),
                sot_total_arr.tolist(),
                off_target_h.tolist(),
                off_target_a.tolist(),
                saves_h.tolist(),
                saves_a.tolist(),
                saves_total_arr.tolist(),
                corners_h.tolist(),
                corners_a.tolist(),
                corners_total_arr.tolist(),
                fouls_h.tolist(),
                fouls_a.tolist(),
                fouls_total.tolist(),
                cards_h.tolist(),
                cards_a.tolist(),
                cards_total_arr.tolist(),
                gkicks_h.tolist(),
                gkicks_a.tolist(),
                gkicks_total_arr.tolist(),
                throwins_h.tolist(),
                throwins_a.tolist(),
                throwins_total_arr.tolist(),
                tackles_h.tolist(),
                tackles_a.tolist(),
                tackles_total.tolist(),
                passes_h.tolist(),
                passes_a.tolist(),
                passes_total_arr.tolist(),
                script_code.tolist(),
                rec_players,
            )
        ]

        if len(_SIM_EVAL_CACHE) >= 2:
            _SIM_EVAL_CACHE.clear()
        _SIM_EVAL_CACHE[id(records)] = {
            "records": records,
            "len": n_sims_pos,
            "first": records[0],
            "last": records[-1],
            "sample_players": list(gk_zero_template.keys()),
            "cols": {},
            "np_cols": {
                "tempo": tempo_arr,
                "_d1": diff_1_arr,
                "_g1_sum": tot_1_arr,
                "goals_h": goals_h,
                "goals_a": goals_a,
                "goals_total": goals_total_arr.astype(np_mod.float64),
                "goal_diff": goal_diff_arr.astype(np_mod.float64),
                "shots_h": shots_h.astype(np_mod.float64),
                "shots_a": shots_a.astype(np_mod.float64),
                "shots_total": shots_total_arr.astype(np_mod.float64),
                "sot_h": sot_h.astype(np_mod.float64),
                "sot_a": sot_a.astype(np_mod.float64),
                "sot_total": sot_total_arr.astype(np_mod.float64),
                "saves_h": saves_h.astype(np_mod.float64),
                "saves_a": saves_a.astype(np_mod.float64),
                "saves_total": saves_total_arr.astype(np_mod.float64),
                "corners_h": corners_h.astype(np_mod.float64),
                "corners_a": corners_a.astype(np_mod.float64),
                "corners_total": corners_total_arr.astype(np_mod.float64),
                "fouls_h": fouls_h.astype(np_mod.float64),
                "fouls_a": fouls_a.astype(np_mod.float64),
                "fouls_total": fouls_total.astype(np_mod.float64),
                "cards_h": cards_h.astype(np_mod.float64),
                "cards_a": cards_a.astype(np_mod.float64),
                "cards_total": cards_total_arr.astype(np_mod.float64),
                "gkicks_h": gkicks_h.astype(np_mod.float64),
                "gkicks_a": gkicks_a.astype(np_mod.float64),
                "gkicks_total": gkicks_total_arr.astype(np_mod.float64),
                "throwins_h": throwins_h.astype(np_mod.float64),
                "throwins_a": throwins_a.astype(np_mod.float64),
                "throwins_total": throwins_total_arr.astype(np_mod.float64),
                "tackles_h": tackles_h.astype(np_mod.float64),
                "tackles_a": tackles_a.astype(np_mod.float64),
                "tackles_total": tackles_total.astype(np_mod.float64),
                "passes_h": passes_h.astype(np_mod.float64),
                "passes_a": passes_a.astype(np_mod.float64),
                "passes_total": passes_total_arr.astype(np_mod.float64),
            },
            "player_cols": {},
            "np_player_cols": pre_np_player_cols,
            "adv_cache": {},
            "np_adv_cache": {},
        }

    for sim_idx in range(0 if use_vec else n_sims_pos):
        # Shared tempo/state factor (Sistema H4/I5)
        while True:
            u1 = r_rand()
            if not 1e-7 < u1 < 0.9999999:
                continue
            u2 = 1.0 - r_rand()
            v = _log(u1 / (1.0 - u1)) / gc_tempo_1
            x = gc_tempo_0 * _exp(v)
            z = u1 * u1 * u2
            r_g = gc_tempo_2 + gc_tempo_3 * v - x
            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                tempo = x * 0.1
                break
        pace_shift = max(0.20, 1.0 + pace_correlation * (tempo - 1.0))

        # --- PHASE 1 (0-45') ---
        m_sh_1 = eff_shots_home * alpha_1 * pace_shift
        if m_sh_1 <= 0.0:
            shots_h_1 = 0
        elif gc_k_h1 is not None:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / kh1_1
                x = kh1_0 * _exp(v)
                z = u1 * u1 * u2
                r_g = kh1_2 + kh1_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (m_sh_1 / k_h1)
                    break
            if lam_p <= 0.0:
                shots_h_1 = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                shots_h_1 = k_p - 1
            else:
                shots_h_1 = max(0, int(round(r_gauss(lam_p, _sqrt(lam_p)))))
        else:
            shots_h_1 = _sample_neg_binomial(m_sh_1, k_h1, rng)

        m_sa_1 = eff_shots_away * alpha_1 * pace_shift
        if m_sa_1 <= 0.0:
            shots_a_1 = 0
        elif gc_k_a1 is not None:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / ka1_1
                x = ka1_0 * _exp(v)
                z = u1 * u1 * u2
                r_g = ka1_2 + ka1_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (m_sa_1 / k_a1)
                    break
            if lam_p <= 0.0:
                shots_a_1 = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                shots_a_1 = k_p - 1
            else:
                shots_a_1 = max(0, int(round(r_gauss(lam_p, _sqrt(lam_p)))))
        else:
            shots_a_1 = _sample_neg_binomial(m_sa_1, k_a1, rng)

        if shots_h_1 <= 0 or eff_sot_h <= 0.0:
            sot_h_1 = 0
        elif eff_sot_h >= 1.0:
            sot_h_1 = shots_h_1
        elif shots_h_1 == 1:
            sot_h_1 = 1 if r_rand() < eff_sot_h else 0
        elif not gt_eff_sot_h:
            if shots_h_1 * eff_sot_h < 10.0:
                if not c_eff_sot_h:
                    sot_h_1 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_eff_sot_h) + 1
                        if y_b > shots_h_1:
                            sot_h_1 = x_b
                            break
                        x_b += 1
            else:
                sot_h_1 = r_binom(shots_h_1, eff_sot_h)
        else:
            sot_h_1 = _fast_binom_const(shots_h_1, eff_sot_h, c_eff_sot_h, gt_eff_sot_h, r_rand, r_binom)

        if shots_a_1 <= 0 or eff_sot_a <= 0.0:
            sot_a_1 = 0
        elif eff_sot_a >= 1.0:
            sot_a_1 = shots_a_1
        elif shots_a_1 == 1:
            sot_a_1 = 1 if r_rand() < eff_sot_a else 0
        elif not gt_eff_sot_a:
            if shots_a_1 * eff_sot_a < 10.0:
                if not c_eff_sot_a:
                    sot_a_1 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_eff_sot_a) + 1
                        if y_b > shots_a_1:
                            sot_a_1 = x_b
                            break
                        x_b += 1
            else:
                sot_a_1 = r_binom(shots_a_1, eff_sot_a)
        else:
            sot_a_1 = _fast_binom_const(shots_a_1, eff_sot_a, c_eff_sot_a, gt_eff_sot_a, r_rand, r_binom)

        if sot_h_1 <= 0 or p_goal_given_sot_home <= 0.0:
            goals_h_1 = 0
        elif p_goal_given_sot_home >= 1.0:
            goals_h_1 = sot_h_1
        elif sot_h_1 == 1:
            goals_h_1 = 1 if r_rand() < p_goal_given_sot_home else 0
        elif not gt_pgoal_h:
            if sot_h_1 * p_goal_given_sot_home < 10.0:
                if not c_pgoal_h:
                    goals_h_1 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_pgoal_h) + 1
                        if y_b > sot_h_1:
                            goals_h_1 = x_b
                            break
                        x_b += 1
            else:
                goals_h_1 = r_binom(sot_h_1, p_goal_given_sot_home)
        else:
            goals_h_1 = _fast_binom_const(sot_h_1, p_goal_given_sot_home, c_pgoal_h, gt_pgoal_h, r_rand, r_binom)

        if sot_a_1 <= 0 or p_goal_given_sot_away <= 0.0:
            goals_a_1 = 0
        elif p_goal_given_sot_away >= 1.0:
            goals_a_1 = sot_a_1
        elif sot_a_1 == 1:
            goals_a_1 = 1 if r_rand() < p_goal_given_sot_away else 0
        elif not gt_pgoal_a:
            if sot_a_1 * p_goal_given_sot_away < 10.0:
                if not c_pgoal_a:
                    goals_a_1 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_pgoal_a) + 1
                        if y_b > sot_a_1:
                            goals_a_1 = x_b
                            break
                        x_b += 1
            else:
                goals_a_1 = r_binom(sot_a_1, p_goal_given_sot_away)
        else:
            goals_a_1 = _fast_binom_const(sot_a_1, p_goal_given_sot_away, c_pgoal_a, gt_pgoal_a, r_rand, r_binom)

        # --- 5-SCRIPT HALFTIME GAME-STATE TRANSITION KERNEL (Sistema H3 + inst_08 + inst_10) ---
        diff_1 = goals_h_1 - goals_a_1
        tot_1 = goals_h_1 + goals_a_1
        eff_sot_h_2 = eff_sot_h
        eff_sot_a_2 = eff_sot_a

        abs_diff_1 = diff_1 if diff_1 >= 0 else -diff_1
        if abs_diff_1 >= 3:
            script_name = "BLOWOUT_MERCY_THROTTLE"
            sc_blowout += 1
            if diff_1 >= 3:
                state_vol_h = 0.76 * 0.985
                state_vol_a = 0.95 * 0.985
                _v1 = eff_sot_h * 1.14
                eff_sot_h_2 = 0.80 if _v1 > 0.80 else _v1
                _v2 = eff_sot_a * 0.94
                eff_sot_a_2 = 0.05 if _v2 < 0.05 else _v2
            else:
                state_vol_a = 0.76 * 0.985
                state_vol_h = 0.95 * 0.985
                _v1 = eff_sot_a * 1.14
                eff_sot_a_2 = 0.80 if _v1 > 0.80 else _v1
                _v2 = eff_sot_h * 0.94
                eff_sot_h_2 = 0.05 if _v2 < 0.05 else _v2
        elif abs_diff_1 == 1 or abs_diff_1 == 2:
            script_name = "EARLY_BREAKTHROUGH_OPEN"
            sc_early += 1
            if diff_1 > 0:
                state_vol_a = a_tvb * 0.985
                state_vol_h = (0.90 if diff_1 >= 2 else 0.97) * 0.985
                _v1 = eff_sot_h * 1.08
                eff_sot_h_2 = 0.80 if _v1 > 0.80 else _v1
                _v2 = eff_sot_a * 1.03
                eff_sot_a_2 = 0.80 if _v2 > 0.80 else _v2
            else:
                state_vol_h = h_tvb * 0.985
                state_vol_a = (0.90 if diff_1 <= -2 else 0.97) * 0.985
                _v1 = eff_sot_a * 1.08
                eff_sot_a_2 = 0.80 if _v1 > 0.80 else _v1
                _v2 = eff_sot_h * 1.03
                eff_sot_h_2 = 0.80 if _v2 > 0.80 else _v2
        elif tot_1 >= 4:
            script_name = "HIGH_EVENT_DRAW_TRANSITION"
            sc_highevent += 1
            state_vol_h = 1.03 * 0.985
            state_vol_a = 1.03 * 0.985
            _v1 = eff_sot_h * 1.05
            eff_sot_h_2 = 0.80 if _v1 > 0.80 else _v1
            _v2 = eff_sot_a * 1.05
            eff_sot_a_2 = 0.80 if _v2 > 0.80 else _v2
        elif tot_1 >= 2:
            script_name = "BALANCED_1_1_FRICTION"
            sc_balanced += 1
            state_vol_h = 0.985
            state_vol_a = 0.985
        else:
            script_name = "0_0_DEADLOCK_SIEGE"
            sc_deadlock += 1
            state_vol_h = 0.985
            state_vol_a = 0.985

        # --- PHASE 2 (45-90') ---
        m_sh_2 = eff_shots_home * alpha_2 * pace_shift * state_vol_h
        if m_sh_2 <= 0.0:
            shots_h_2 = 0
        elif gc_k_h2 is not None:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / kh2_1
                x = kh2_0 * _exp(v)
                z = u1 * u1 * u2
                r_g = kh2_2 + kh2_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (m_sh_2 / k_h2)
                    break
            if lam_p <= 0.0:
                shots_h_2 = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                shots_h_2 = k_p - 1
            else:
                shots_h_2 = max(0, int(round(r_gauss(lam_p, _sqrt(lam_p)))))
        else:
            shots_h_2 = _sample_neg_binomial(m_sh_2, k_h2, rng)

        m_sa_2 = eff_shots_away * alpha_2 * pace_shift * state_vol_a
        if m_sa_2 <= 0.0:
            shots_a_2 = 0
        elif gc_k_a2 is not None:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / ka2_1
                x = ka2_0 * _exp(v)
                z = u1 * u1 * u2
                r_g = ka2_2 + ka2_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (m_sa_2 / k_a2)
                    break
            if lam_p <= 0.0:
                shots_a_2 = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                shots_a_2 = k_p - 1
            else:
                shots_a_2 = max(0, int(round(r_gauss(lam_p, _sqrt(lam_p)))))
        else:
            shots_a_2 = _sample_neg_binomial(m_sa_2, k_a2, rng)

        if shots_h_2 <= 0 or eff_sot_h_2 <= 0.0:
            sot_h_2 = 0
        elif eff_sot_h_2 >= 1.0:
            sot_h_2 = shots_h_2
        elif shots_h_2 == 1:
            sot_h_2 = 1 if r_rand() < eff_sot_h_2 else 0
        elif eff_sot_h_2 <= 0.5:
            if shots_h_2 * eff_sot_h_2 < 10.0:
                c_b = _log2(1.0 - eff_sot_h_2)
                if not c_b:
                    sot_h_2 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_b) + 1
                        if y_b > shots_h_2:
                            sot_h_2 = x_b
                            break
                        x_b += 1
            else:
                sot_h_2 = r_binom(shots_h_2, eff_sot_h_2)
        else:
            sot_h_2 = _fast_binom(shots_h_2, eff_sot_h_2, r_rand, r_binom)

        if shots_a_2 <= 0 or eff_sot_a_2 <= 0.0:
            sot_a_2 = 0
        elif eff_sot_a_2 >= 1.0:
            sot_a_2 = shots_a_2
        elif shots_a_2 == 1:
            sot_a_2 = 1 if r_rand() < eff_sot_a_2 else 0
        elif eff_sot_a_2 <= 0.5:
            if shots_a_2 * eff_sot_a_2 < 10.0:
                c_b = _log2(1.0 - eff_sot_a_2)
                if not c_b:
                    sot_a_2 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_b) + 1
                        if y_b > shots_a_2:
                            sot_a_2 = x_b
                            break
                        x_b += 1
            else:
                sot_a_2 = r_binom(shots_a_2, eff_sot_a_2)
        else:
            sot_a_2 = _fast_binom(shots_a_2, eff_sot_a_2, r_rand, r_binom)

        if sot_h_2 <= 0 or p_goal_given_sot_home <= 0.0:
            goals_h_2 = 0
        elif p_goal_given_sot_home >= 1.0:
            goals_h_2 = sot_h_2
        elif sot_h_2 == 1:
            goals_h_2 = 1 if r_rand() < p_goal_given_sot_home else 0
        elif not gt_pgoal_h:
            if sot_h_2 * p_goal_given_sot_home < 10.0:
                if not c_pgoal_h:
                    goals_h_2 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_pgoal_h) + 1
                        if y_b > sot_h_2:
                            goals_h_2 = x_b
                            break
                        x_b += 1
            else:
                goals_h_2 = r_binom(sot_h_2, p_goal_given_sot_home)
        else:
            goals_h_2 = _fast_binom_const(sot_h_2, p_goal_given_sot_home, c_pgoal_h, gt_pgoal_h, r_rand, r_binom)

        if sot_a_2 <= 0 or p_goal_given_sot_away <= 0.0:
            goals_a_2 = 0
        elif p_goal_given_sot_away >= 1.0:
            goals_a_2 = sot_a_2
        elif sot_a_2 == 1:
            goals_a_2 = 1 if r_rand() < p_goal_given_sot_away else 0
        elif not gt_pgoal_a:
            if sot_a_2 * p_goal_given_sot_away < 10.0:
                if not c_pgoal_a:
                    goals_a_2 = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_pgoal_a) + 1
                        if y_b > sot_a_2:
                            goals_a_2 = x_b
                            break
                        x_b += 1
            else:
                goals_a_2 = r_binom(sot_a_2, p_goal_given_sot_away)
        else:
            goals_a_2 = _fast_binom_const(sot_a_2, p_goal_given_sot_away, c_pgoal_a, gt_pgoal_a, r_rand, r_binom)

        shots_h = shots_h_1 + shots_h_2
        shots_a = shots_a_1 + shots_a_2
        sot_h = sot_h_1 + sot_h_2
        sot_a = sot_a_1 + sot_a_2
        goals_h = goals_h_1 + goals_h_2
        goals_a = goals_a_1 + goals_a_2

        # 3. Balanced Dixon-Coles low-score dependence coupling (preserves both home & away marginal goal means)
        if goals_h <= 1 and goals_a <= 1 and dixon_coles_rho != 0.0:
            if goals_h == 0 and goals_a == 0:
                _t_dc = 1.0 - lam_goals_h * lam_goals_a * dixon_coles_rho
            elif goals_h == 0:
                _t_dc = 1.0 + lam_goals_h * dixon_coles_rho
            elif goals_a == 0:
                _t_dc = 1.0 + lam_goals_a * dixon_coles_rho
            else:
                _t_dc = 1.0 - dixon_coles_rho
            tau = _t_dc if _t_dc > 0.01 else 0.01
            _dc_thr = 1.0 - tau
            if _dc_thr > 0.90:
                _dc_thr = 0.90
            if dixon_coles_rho < 0.0 and (goals_h + goals_a == 1) and tau < 1.0 and r_rand() < _dc_thr:
                if r_rand() < 0.50:
                    goals_h, goals_a = 0, 0
                else:
                    goals_h, goals_a = 1, 1
            elif dixon_coles_rho > 0.0 and (goals_h == goals_a) and tau < 1.0 and r_rand() < _dc_thr:
                if r_rand() < 0.50:
                    goals_h, goals_a = 1, 0
                else:
                    goals_h, goals_a = 0, 1
            if goals_h > sot_h:
                sot_h = goals_h
            if sot_h > shots_h:
                shots_h = sot_h
            if goals_a > sot_a:
                sot_a = goals_a
            if sot_a > shots_a:
                shots_a = sot_a

        # 4. Goalkeeper Saves = Rival SOT - Rival Goals (guarantees Saves + Rival_Goals == Rival_SOT)
        saves_h = sot_a - goals_a if sot_a > goals_a else 0
        saves_a = sot_h - goals_h if sot_h > goals_h else 0

        # 5. Corners & Goal Kicks (physically coupled via off-target/blocked shots + Gamma-Poisson overdispersion)
        off_target_h = shots_h - sot_h if shots_h > sot_h else 0
        off_target_a = shots_a - sot_a if shots_a > sot_a else 0

        if off_target_h <= 0 or defl_rate_h <= 0.0:
            shot_corners_h = 0
        elif defl_rate_h >= 1.0:
            shot_corners_h = off_target_h
        elif off_target_h == 1:
            shot_corners_h = 1 if r_rand() < defl_rate_h else 0
        elif not gt_defl_h:
            if off_target_h * defl_rate_h < 10.0:
                if not c_defl_h:
                    shot_corners_h = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_defl_h) + 1
                        if y_b > off_target_h:
                            shot_corners_h = x_b
                            break
                        x_b += 1
            else:
                shot_corners_h = r_binom(off_target_h, defl_rate_h)
        else:
            shot_corners_h = _fast_binom_const(off_target_h, defl_rate_h, c_defl_h, gt_defl_h, r_rand, r_binom)

        if off_target_a <= 0 or defl_rate_a <= 0.0:
            shot_corners_a = 0
        elif defl_rate_a >= 1.0:
            shot_corners_a = off_target_a
        elif off_target_a == 1:
            shot_corners_a = 1 if r_rand() < defl_rate_a else 0
        elif not gt_defl_a:
            if off_target_a * defl_rate_a < 10.0:
                if not c_defl_a:
                    shot_corners_a = 0
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_defl_a) + 1
                        if y_b > off_target_a:
                            shot_corners_a = x_b
                            break
                        x_b += 1
            else:
                shot_corners_a = r_binom(off_target_a, defl_rate_a)
        else:
            shot_corners_a = _fast_binom_const(off_target_a, defl_rate_a, c_defl_a, gt_defl_a, r_rand, r_binom)

        corner_state_mult_h = h_tvb if (goals_h < goals_a or diff_1 < 0) else (0.92 if goals_h >= goals_a + 2 else 1.0)
        corner_state_mult_a = a_tvb if (goals_a < goals_h or diff_1 > 0) else (0.92 if goals_a >= goals_h + 2 else 1.0)

        cb_h_raw = (h_exp_corners * corner_state_mult_h) - corner_sub_h
        corner_base_h = cb_h_raw if cb_h_raw > 0.5 else 0.5
        cb_a_raw = (a_exp_corners * corner_state_mult_a) - corner_sub_a
        corner_base_a = cb_a_raw if cb_a_raw > 0.5 else 0.5

        while True:
            u1 = r_rand()
            if not 1e-7 < u1 < 0.9999999:
                continue
            u2 = 1.0 - r_rand()
            v = _log(u1 / (1.0 - u1)) / gc12_1
            x = 12.0 * _exp(v)
            z = u1 * u1 * u2
            r_g = gc12_2 + gc12_3 * v - x
            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                lam_p = x * (corner_base_h * inv_12)
                break
        if lam_p <= 0.0:
            corners_h = shot_corners_h
        elif lam_p < 30.0:
            L_p = _exp(-lam_p)
            k_p = 0
            p_p = 1.0
            while p_p > L_p:
                k_p += 1
                p_p *= r_rand()
            corners_h = (k_p - 1) + shot_corners_h
        else:
            corners_h = max(0, int(round(r_gauss(lam_p, _sqrt(lam_p))))) + shot_corners_h

        while True:
            u1 = r_rand()
            if not 1e-7 < u1 < 0.9999999:
                continue
            u2 = 1.0 - r_rand()
            v = _log(u1 / (1.0 - u1)) / gc12_1
            x = 12.0 * _exp(v)
            z = u1 * u1 * u2
            r_g = gc12_2 + gc12_3 * v - x
            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                lam_p = x * (corner_base_a * inv_12)
                break
        if lam_p <= 0.0:
            corners_a = shot_corners_a
        elif lam_p < 30.0:
            L_p = _exp(-lam_p)
            k_p = 0
            p_p = 1.0
            while p_p > L_p:
                k_p += 1
                p_p *= r_rand()
            corners_a = (k_p - 1) + shot_corners_a
        else:
            corners_a = max(0, int(round(r_gauss(lam_p, _sqrt(lam_p))))) + shot_corners_a

        missed_clear_h = off_target_h - shot_corners_h if off_target_h > shot_corners_h else 0
        missed_clear_a = off_target_a - shot_corners_a if off_target_a > shot_corners_a else 0
        gk_state_h = 1.05 if diff_1 >= 1 else (0.95 if diff_1 < 0 else 1.0)
        gk_state_a = 1.05 if diff_1 <= -1 else (0.95 if diff_1 > 0 else 1.0)

        while True:
            u1 = r_rand()
            if not 1e-7 < u1 < 0.9999999:
                continue
            u2 = 1.0 - r_rand()
            v = _log(u1 / (1.0 - u1)) / gc12_1
            x = 12.0 * _exp(v)
            z = u1 * u1 * u2
            r_g = gc12_2 + gc12_3 * v - x
            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                lam_p = x * (gk_base_h * gk_state_h * inv_12)
                break
        if lam_p <= 0.0:
            gk_p_h = 0
        elif lam_p < 30.0:
            L_p = _exp(-lam_p)
            k_p = 0
            p_p = 1.0
            while p_p > L_p:
                k_p += 1
                p_p *= r_rand()
            gk_p_h = k_p - 1
        else:
            _gkv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
            gk_p_h = _gkv if _gkv > 0 else 0
        if missed_clear_a <= 0 or p_gk_given_miss <= 0.0:
            _gkc_h = 0
        elif p_gk_given_miss >= 1.0:
            _gkc_h = missed_clear_a
        elif missed_clear_a == 1:
            _gkc_h = 1 if r_rand() < p_gk_given_miss else 0
        elif gt_pgk_miss:
            _q_pgk = 1.0 - p_gk_given_miss
            if missed_clear_a * _q_pgk < 10.0:
                if not c_pgk_miss:
                    _gkc_h = missed_clear_a
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_pgk_miss) + 1
                        if y_b > missed_clear_a:
                            _gkc_h = missed_clear_a - x_b
                            break
                        x_b += 1
            else:
                _gkc_h = r_binom(missed_clear_a, p_gk_given_miss)
        else:
            _gkc_h = _fast_binom_const(missed_clear_a, p_gk_given_miss, c_pgk_miss, gt_pgk_miss, r_rand, r_binom)
        gkicks_h = gk_p_h + _gkc_h

        while True:
            u1 = r_rand()
            if not 1e-7 < u1 < 0.9999999:
                continue
            u2 = 1.0 - r_rand()
            v = _log(u1 / (1.0 - u1)) / gc12_1
            x = 12.0 * _exp(v)
            z = u1 * u1 * u2
            r_g = gc12_2 + gc12_3 * v - x
            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                lam_p = x * (gk_base_a * gk_state_a * inv_12)
                break
        if lam_p <= 0.0:
            gk_p_a = 0
        elif lam_p < 30.0:
            L_p = _exp(-lam_p)
            k_p = 0
            p_p = 1.0
            while p_p > L_p:
                k_p += 1
                p_p *= r_rand()
            gk_p_a = k_p - 1
        else:
            _gkv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
            gk_p_a = _gkv if _gkv > 0 else 0
        if missed_clear_h <= 0 or p_gk_given_miss <= 0.0:
            _gkc_a = 0
        elif p_gk_given_miss >= 1.0:
            _gkc_a = missed_clear_h
        elif missed_clear_h == 1:
            _gkc_a = 1 if r_rand() < p_gk_given_miss else 0
        elif gt_pgk_miss:
            _q_pgk = 1.0 - p_gk_given_miss
            if missed_clear_h * _q_pgk < 10.0:
                if not c_pgk_miss:
                    _gkc_a = missed_clear_h
                else:
                    x_b = y_b = 0
                    while True:
                        y_b += int(_log2(r_rand()) / c_pgk_miss) + 1
                        if y_b > missed_clear_h:
                            _gkc_a = missed_clear_h - x_b
                            break
                        x_b += 1
            else:
                _gkc_a = r_binom(missed_clear_h, p_gk_given_miss)
        else:
            _gkc_a = _fast_binom_const(missed_clear_h, p_gk_given_miss, c_pgk_miss, gt_pgk_miss, r_rand, r_binom)
        gkicks_a = gk_p_a + _gkc_a

        # 6. Fouls (NegBin k ~ 12.1 empirical overdispersion) & Cards (inst_09 pitch-player & low-friction calibration)
        foul_pace = max(0.35, 1.0 + 0.50 * (tempo - 1.0)) * (1.005 if abs_diff_1 <= 1 else 0.94)
        foul_state_h = 0.88 if (goals_h - goals_a >= 2 or diff_1 >= 2) else (1.05 if (goals_a - goals_h >= 2 or diff_1 <= -2) else 1.0)
        foul_state_a = 0.88 if (goals_a - goals_h >= 2 or diff_1 <= -2) else (1.05 if (goals_h - goals_a >= 2 or diff_1 >= 2) else 1.0)
        mf_h = h_exp_fouls * foul_pace * foul_mult_h * foul_state_h
        mf_a = a_exp_fouls * foul_pace * foul_mult_a * foul_state_a
        if mf_h > 0.0:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / gcf_1
                x = k_foul_team * _exp(v)
                z = u1 * u1 * u2
                r_g = gcf_2 + gcf_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (mf_h * inv_k_foul)
                    break
            if lam_p <= 0.0:
                fouls_h = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                fouls_h = k_p - 1
            else:
                _fv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
                fouls_h = _fv if _fv > 0 else 0
        else:
            fouls_h = 0

        if mf_a > 0.0:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / gcf_1
                x = k_foul_team * _exp(v)
                z = u1 * u1 * u2
                r_g = gcf_2 + gcf_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (mf_a * inv_k_foul)
                    break
            if lam_p <= 0.0:
                fouls_a = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                fouls_a = k_p - 1
            else:
                _fv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
                fouls_a = _fv if _fv > 0 else 0
        else:
            fouls_a = 0

        while True:
            u1 = r_rand()
            if not 1e-7 < u1 < 0.9999999:
                continue
            u2 = 1.0 - r_rand()
            v = _log(u1 / (1.0 - u1)) / gc_card_1
            x = gc_card_0 * _exp(v)
            z = u1 * u1 * u2
            r_g = gc_card_2 + gc_card_3 * v - x
            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                card_disp = x * inv_k_card
                break
        if script_name == "BLOWOUT_MERCY_THROTTLE":
            if goals_h - goals_a >= 2:
                card_state_h, card_state_a = 0.66, 0.96
            elif goals_a - goals_h >= 2:
                card_state_h, card_state_a = 0.96, 0.66
            else:
                card_state_h = card_state_a = 0.82
        elif goals_h - goals_a >= 2 or diff_1 >= 2:
            card_state_h, card_state_a = 0.74, 1.06
        elif goals_a - goals_h >= 2 or diff_1 <= -2:
            card_state_h, card_state_a = 1.06, 0.74
        elif -1 <= goals_h - goals_a <= 1 and (goals_h + goals_a) >= 2:
            card_state_h = card_state_a = 1.04
        else:
            card_state_h = card_state_a = 0.86 if (fouls_h + fouls_a) < (0.90 * exp_fouls_total) else 0.93
        _pc_h = (eff_cards_h * card_state_h * card_disp) * inv_h_fouls_card
        p_card_h = 0.02 if _pc_h < 0.02 else (0.48 if _pc_h > 0.48 else _pc_h)
        _pc_a = (eff_cards_a * card_state_a * card_disp) * inv_a_fouls_card
        p_card_a = 0.02 if _pc_a < 0.02 else (0.48 if _pc_a > 0.48 else _pc_a)

        if fouls_h <= 0:
            cards_h = 0
        elif fouls_h == 1:
            cards_h = 1 if r_rand() < p_card_h else 0
        elif fouls_h * p_card_h < 10.0:
            c_b = _log2(1.0 - p_card_h)
            if not c_b:
                cards_h = 0
            else:
                x_b = y_b = 0
                while True:
                    y_b += int(_log2(r_rand()) / c_b) + 1
                    if y_b > fouls_h:
                        cards_h = x_b
                        break
                    x_b += 1
        else:
            cards_h = r_binom(fouls_h, p_card_h)

        if fouls_a <= 0:
            cards_a = 0
        elif fouls_a == 1:
            cards_a = 1 if r_rand() < p_card_a else 0
        elif fouls_a * p_card_a < 10.0:
            c_b = _log2(1.0 - p_card_a)
            if not c_b:
                cards_a = 0
            else:
                x_b = y_b = 0
                while True:
                    y_b += int(_log2(r_rand()) / c_b) + 1
                    if y_b > fouls_a:
                        cards_a = x_b
                        break
                    x_b += 1
        else:
            cards_a = r_binom(fouls_a, p_card_a)

        # 7. Tackles, Throw-ins & Passes (coupled to damped tempo, fouls, rival shot pressure, and game state)
        fouls_total = fouls_h + fouls_a
        tackle_tempo = 1.0 + 0.35 * (tempo - 1.0)
        duel_factor_h = 0.50 * tackle_tempo + 0.25 * (fouls_a * inv_a_fouls) + 0.25 * (shots_a * inv_a_eff_sh)
        duel_factor_a = 0.50 * tackle_tempo + 0.25 * (fouls_h * inv_h_fouls) + 0.25 * (shots_h * inv_h_eff_sh)
        mt_h = h_exp_tackles * (0.45 + 0.55 * duel_factor_h)
        mt_a = a_exp_tackles * (0.45 + 0.55 * duel_factor_a)
        if mt_h > 0.0:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / gc18_1
                x = 18.0 * _exp(v)
                z = u1 * u1 * u2
                r_g = gc18_2 + gc18_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (mt_h * inv_18)
                    break
            if lam_p <= 0.0:
                tackles_h = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                tackles_h = k_p - 1
            else:
                _tv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
                tackles_h = _tv if _tv > 0 else 0
        else:
            tackles_h = 0

        if mt_a > 0.0:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / gc18_1
                x = 18.0 * _exp(v)
                z = u1 * u1 * u2
                r_g = gc18_2 + gc18_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (mt_a * inv_18)
                    break
            if lam_p <= 0.0:
                tackles_a = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                tackles_a = k_p - 1
            else:
                _tv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
                tackles_a = _tv if _tv > 0 else 0
        else:
            tackles_a = 0
        tackles_total = tackles_h + tackles_a

        _lf_raw = 1.0 + 0.18 * (tempo - 1.0) + 0.10 * (tackles_total * inv_tackles_total - 1.0)
        lat_factor = 0.75 if _lf_raw < 0.75 else (1.30 if _lf_raw > 1.30 else _lf_raw)
        mth_h = h_exp_throwins * lat_factor
        mth_a = a_exp_throwins * lat_factor
        if mth_h > 0.0:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / gc18_1
                x = 18.0 * _exp(v)
                z = u1 * u1 * u2
                r_g = gc18_2 + gc18_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (mth_h * inv_18)
                    break
            if lam_p <= 0.0:
                throwins_h = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                throwins_h = k_p - 1
            else:
                _thv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
                throwins_h = _thv if _thv > 0 else 0
        else:
            throwins_h = 0

        if mth_a > 0.0:
            while True:
                u1 = r_rand()
                if not 1e-7 < u1 < 0.9999999:
                    continue
                u2 = 1.0 - r_rand()
                v = _log(u1 / (1.0 - u1)) / gc18_1
                x = 18.0 * _exp(v)
                z = u1 * u1 * u2
                r_g = gc18_2 + gc18_3 * v - x
                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                    lam_p = x * (mth_a * inv_18)
                    break
            if lam_p <= 0.0:
                throwins_a = 0
            elif lam_p < 30.0:
                L_p = _exp(-lam_p)
                k_p = 0
                p_p = 1.0
                while p_p > L_p:
                    k_p += 1
                    p_p *= r_rand()
                throwins_a = k_p - 1
            else:
                _thv = int(round(r_gauss(lam_p, _sqrt(lam_p))))
                throwins_a = _thv if _thv > 0 else 0
        else:
            throwins_a = 0

        dead_balls = corners_h + corners_a + gkicks_h + gkicks_a
        _db_ex = dead_balls - 25
        if _db_ex < 0:
            _db_ex = 0
        _bf_raw = 1.0 + 0.14 * (tempo - 1.0) - 0.0055 * (fouls_total - 22.5) - 0.004 * _db_ex
        bip_factor = 0.74 if _bf_raw < 0.74 else (1.18 if _bf_raw > 1.18 else _bf_raw)
        pass_state_h = trail_pass_h if diff_1 < 0 else (0.91 if diff_1 >= 1 else 1.0)
        pass_state_a = trail_pass_a if diff_1 > 0 else (0.91 if diff_1 <= -1 else 1.0)
        mu_pass_h = h_exp_passes * bip_factor * pass_state_h
        mu_pass_a = a_exp_passes * bip_factor * pass_state_a
        _sph = 0.138 * mu_pass_h
        sig_pass_h = _sph if _sph > 48.0 else 48.0
        _spa = 0.138 * mu_pass_a
        sig_pass_a = _spa if _spa > 48.0 else 48.0
        _ph = int(round(r_gauss(mu_pass_h, sig_pass_h)))
        passes_h = _ph if _ph > 80 else 80
        _pa = int(round(r_gauss(mu_pass_a, sig_pass_a)))
        passes_a = _pa if _pa > 80 else 80

        # 8. Order-invariant player-level shots & SOT conditioned symmetrically on team totals (pure-Python path)
        player_stats = gk_zero_template.copy()
        if has_active_players:
            for (
                is_home_side,
                default_sot_p,
                m_cnt,
                idx_range,
                p_names,
                p_modes,
                p_n1,
                p_t1,
                p_n2,
                p_t2,
                p_cn1,
                p_ct1,
                p_cn2,
                p_ct2,
                sot_rates_buf,
                _p_seeds,
                p_rands,
                p_binoms,
                eff_shares,
                c_effs,
                p_shots,
                p_sots,
            ) in side_precomputed:
                if m_cnt == 0:
                    continue
                if is_home_side:
                    team_shots = shots_h
                    team_sot = sot_h
                    b1 = p_t1 if diff_1 < 0 else p_n1
                    b2 = p_t2 if diff_1 < 0 else p_n2
                    cb1 = p_ct1 if diff_1 < 0 else p_cn1
                    cb2 = p_ct2 if diff_1 < 0 else p_cn2
                else:
                    team_shots = shots_a
                    team_sot = sot_a
                    b1 = p_t1 if diff_1 > 0 else p_n1
                    b2 = p_t2 if diff_1 > 0 else p_n2
                    cb1 = p_ct1 if diff_1 > 0 else p_cn1
                    cb2 = p_ct2 if diff_1 > 0 else p_cn2

                sum_eff_shares = 0.0
                for idx_p in idx_range:
                    mode = p_modes[idx_p]
                    p_rand = p_rands[idx_p]
                    c_pre = 0.0
                    if mode == 0:
                        while True:
                            u1 = p_rand()
                            if not 1e-7 < u1 < 0.9999999:
                                continue
                            u2 = 1.0 - p_rand()
                            v = _log(u1 / (1.0 - u1)) / gc18_1
                            x = 18.0 * _exp(v)
                            z = u1 * u1 * u2
                            r_g = gc18_2 + gc18_3 * v - x
                            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                                share_disp = x * inv_18
                                break
                        eff_sh = b1[idx_p] * share_disp
                        if eff_sh > 0.70:
                            eff_sh = 0.70
                    elif mode == 1:
                        u_rot = p_rand()
                        if u_rot < 0.10:
                            eff_sh = b1[idx_p]
                            c_pre = cb1[idx_p]
                        else:
                            while True:
                                u1 = p_rand()
                                if not 1e-7 < u1 < 0.9999999:
                                    continue
                                u2 = 1.0 - p_rand()
                                v = _log(u1 / (1.0 - u1)) / gc11_1
                                x = 11.0 * _exp(v)
                                z = u1 * u1 * u2
                                r_g = gc11_2 + gc11_3 * v - x
                                if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                                    share_disp = x * inv_11_0
                                    break
                            eff_sh = b2[idx_p] * share_disp
                            if eff_sh > 0.70:
                                eff_sh = 0.70
                    elif mode == 3:
                        while True:
                            u1 = p_rand()
                            if not 1e-7 < u1 < 0.9999999:
                                continue
                            u2 = 1.0 - p_rand()
                            v = _log(u1 / (1.0 - u1)) / gc5_1
                            x = 5.5 * _exp(v)
                            z = u1 * u1 * u2
                            r_g = gc5_2 + gc5_3 * v - x
                            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                                share_disp = x * inv_5_5
                                break
                        eff_sh = b1[idx_p] * share_disp
                        if eff_sh > 0.70:
                            eff_sh = 0.70
                    else:
                        u_rot = p_rand()
                        if u_rot < 0.25:
                            eff_sh = 0.0
                        elif u_rot < 0.80:
                            eff_sh = b1[idx_p]
                            c_pre = cb1[idx_p]
                        else:
                            eff_sh = b2[idx_p]
                            c_pre = cb2[idx_p]
                    eff_shares[idx_p] = eff_sh
                    c_effs[idx_p] = c_pre
                    if eff_sh > 0.0:
                        sum_eff_shares += eff_sh

                scaled = sum_eff_shares > 0.92
                if scaled:
                    scale_sh = 0.92 / sum_eff_shares
                    for idx_p in idx_range:
                        eff_shares[idx_p] *= scale_sh

                total_p_shots = 0
                p_shot_sot_exp = 0.0
                if team_shots > 0:
                    for idx_p in idx_range:
                        eff_sh = eff_shares[idx_p]
                        if eff_sh <= 0.0:
                            p_shots[idx_p] = 0
                        elif eff_sh >= 1.0:
                            p_shots[idx_p] = team_shots
                            total_p_shots += team_shots
                            p_shot_sot_exp += team_shots * sot_rates_buf[idx_p]
                        else:
                            p_rand = p_rands[idx_p]
                            if team_shots == 1:
                                sh_val = 1 if p_rand() < eff_sh else 0
                            elif eff_sh <= 0.5 and team_shots * eff_sh < 10.0:
                                c_b = c_effs[idx_p] if (not scaled and c_effs[idx_p] != 0.0) else _log2(1.0 - eff_sh)
                                if not c_b:
                                    sh_val = 0
                                else:
                                    x_b = y_b = 0
                                    while True:
                                        y_b += int(_log2(p_rand()) / c_b) + 1
                                        if y_b > team_shots:
                                            sh_val = x_b
                                            break
                                        x_b += 1
                            else:
                                sh_val = p_binoms[idx_p](team_shots, eff_sh)
                            p_shots[idx_p] = sh_val
                            if sh_val > 0:
                                total_p_shots += sh_val
                                p_shot_sot_exp += sh_val * sot_rates_buf[idx_p]
                else:
                    for idx_p in idx_range:
                        p_shots[idx_p] = 0

                if total_p_shots > team_shots and total_p_shots > 0:
                    excess = total_p_shots - team_shots
                    exact_cuts = [(sh * excess) / total_p_shots for sh in p_shots]
                    floor_cuts = [sh if sh < int(ex) else int(ex) for sh, ex in zip(p_shots, exact_cuts)]
                    rem_excess = excess
                    for idx_e, fc in enumerate(floor_cuts):
                        p_shots[idx_e] -= fc
                        rem_excess -= fc
                    if rem_excess == 1:
                        best_i = -1
                        best_key = (1.0, m_cnt)
                        for i in idx_range:
                            if p_shots[i] > 0:
                                k_t = (-(exact_cuts[i] - floor_cuts[i]), (i - sim_idx) % m_cnt)
                                if k_t < best_key:
                                    best_key = k_t
                                    best_i = i
                        if best_i >= 0:
                            p_shots[best_i] -= 1
                    elif rem_excess > 1:
                        cands = [
                            (-(exact_cuts[i] - floor_cuts[i]), (i - sim_idx) % m_cnt, i)
                            for i in idx_range
                            if p_shots[i] > 0
                        ]
                        cands.sort()
                        for _, _, i in cands[:rem_excess]:
                            p_shots[i] -= 1
                    total_p_shots = team_shots
                    p_shot_sot_exp = 0.0
                    for idx_p in idx_range:
                        sh_val = p_shots[idx_p]
                        if sh_val > 0:
                            p_shot_sot_exp += sh_val * sot_rates_buf[idx_p]

                if team_sot > 0 and total_p_shots > 0:
                    rem_team_sh = team_shots - total_p_shots
                    expected_p_sot_cond = p_shot_sot_exp + (rem_team_sh if rem_team_sh > 0 else 0) * default_sot_p
                    if expected_p_sot_cond > 1e-6:
                        cs_raw = team_sot / expected_p_sot_cond
                        cond_sot_scale = 2.25 if cs_raw > 2.25 else (cs_raw if cs_raw > 0.0 else 0.0)
                    else:
                        cond_sot_scale = 0.0
                    if cond_sot_scale > 0.0:
                        total_p_sot = 0
                        for idx_p in idx_range:
                            sh_val = p_shots[idx_p]
                            if sh_val <= 0:
                                p_sots[idx_p] = 0
                            else:
                                p_s = sot_rates_buf[idx_p] * cond_sot_scale
                                if p_s > 0.98:
                                    p_s = 0.98
                                p_rand = p_rands[idx_p]
                                if sh_val == 1:
                                    sot_val = 1 if p_rand() < p_s else 0
                                elif p_s <= 0.5 and sh_val * p_s < 10.0:
                                    c_b = _log2(1.0 - p_s)
                                    if not c_b:
                                        sot_val = 0
                                    else:
                                        x_b = y_b = 0
                                        while True:
                                            y_b += int(_log2(p_rand()) / c_b) + 1
                                            if y_b > sh_val:
                                                sot_val = x_b
                                                break
                                            x_b += 1
                                else:
                                    sot_val = p_binoms[idx_p](sh_val, p_s)
                                p_sots[idx_p] = sot_val
                                total_p_sot += sot_val
                                player_stats[p_names[idx_p]] = pair_cache[sh_val][sot_val if sot_val <= sh_val else sh_val] if sh_val < 32 else (sh_val, sot_val if sot_val <= sh_val else sh_val)

                        if total_p_sot > team_sot and total_p_sot > 0:
                            excess_s = total_p_sot - team_sot
                            exact_cuts_s = [(st * excess_s) / total_p_sot for st in p_sots]
                            floor_cuts_s = [st if st < int(ex) else int(ex) for st, ex in zip(p_sots, exact_cuts_s)]
                            rem_excess_s = excess_s
                            for idx_e, fc in enumerate(floor_cuts_s):
                                p_sots[idx_e] -= fc
                                rem_excess_s -= fc
                            if rem_excess_s == 1:
                                best_i = -1
                                best_key = (1.0, m_cnt)
                                for i in idx_range:
                                    if p_sots[i] > 0:
                                        k_t = (-(exact_cuts_s[i] - floor_cuts_s[i]), (i - sim_idx) % m_cnt)
                                        if k_t < best_key:
                                            best_key = k_t
                                            best_i = i
                                if best_i >= 0:
                                    p_sots[best_i] -= 1
                            elif rem_excess_s > 1:
                                cands_s = [
                                    (-(exact_cuts_s[i] - floor_cuts_s[i]), (i - sim_idx) % m_cnt, i)
                                    for i in idx_range
                                    if p_sots[i] > 0
                                ]
                                cands_s.sort()
                                for _, _, i in cands_s[:rem_excess_s]:
                                    p_sots[i] -= 1
                            for idx_p in idx_range:
                                sh_val = p_shots[idx_p]
                                if sh_val > 0:
                                    sot_val = p_sots[idx_p]
                                    if sot_val > sh_val:
                                        sot_val = sh_val
                                    player_stats[p_names[idx_p]] = pair_cache[sh_val][sot_val] if sh_val < 32 else (sh_val, sot_val)
                    else:
                        for idx_p in idx_range:
                            sh_val = p_shots[idx_p]
                            if sh_val > 0:
                                player_stats[p_names[idx_p]] = pair_cache[sh_val][0] if sh_val < 32 else (sh_val, 0)
                elif total_p_shots > 0:
                    for idx_p in idx_range:
                        sh_val = p_shots[idx_p]
                        if sh_val > 0:
                            player_stats[p_names[idx_p]] = pair_cache[sh_val][0] if sh_val < 32 else (sh_val, 0)

        if not invariant_errors:
            if sot_h > shots_h or sot_a > shots_a:
                invariant_errors.append(f"Sim {sim_idx}: SOT > Shots")
            elif goals_h > sot_h or goals_a > sot_a:
                invariant_errors.append(f"Sim {sim_idx}: Goals > SOT")

        records[sim_idx] = {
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
            "script": script_name,
            "players": player_stats,
        }

    if n_sims_pos <= 0:
        invariants_ok = False
        invariant_errors = ["Empty simulation records"]
    else:
        invariants_ok = len(invariant_errors) == 0
    inv_n_sims = 1.0 / max(1, n_sims)
    return {
        "n_sims": n_sims,
        "seed": seed,
        "shrunk_lambda_home": round(lam_goals_h, 4),
        "shrunk_lambda_away": round(lam_goals_a, 4),
        "effective_shots_home": round(eff_shots_home, 3),
        "effective_shots_away": round(eff_shots_away, 3),
        "dixon_coles_rho": dixon_coles_rho,
        "invariants_ok": invariants_ok,
        "invariant_errors": invariant_errors,
        "script_distribution": {
            "0_0_DEADLOCK_SIEGE": round(sc_deadlock * inv_n_sims, 4),
            "BALANCED_1_1_FRICTION": round(sc_balanced * inv_n_sims, 4),
            "HIGH_EVENT_DRAW_TRANSITION": round(sc_highevent * inv_n_sims, 4),
            "EARLY_BREAKTHROUGH_OPEN": round(sc_early * inv_n_sims, 4),
            "BLOWOUT_MERCY_THROTTLE": round(sc_blowout * inv_n_sims, 4),
        },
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


def _apply_player_alias(raw_name: str, player_aliases: Optional[Dict[str, str]] = None) -> str:
    """Resolves a raw player string against optional bundle player_aliases (exact or NFKD-slug)."""
    clean = str(raw_name or "").strip()
    if not clean or not isinstance(player_aliases, dict) or not player_aliases:
        return clean
    if clean in player_aliases and str(player_aliases[clean]).strip():
        return str(player_aliases[clean]).strip()
    slug = _normalize_player_slug(clean)
    if slug:
        for k, v in player_aliases.items():
            if k and v and _normalize_player_slug(str(k)) == slug:
                return str(v).strip()
    return clean


def _resolve_offer_side(
    offer: Dict[str, Any],
    home: TeamParams,
    away: TeamParams,
    player_aliases: Optional[Dict[str, str]] = None,
) -> str:
    """
    Resolves whether an offer targets 'home', 'away', or 'total' across explicit tags
    ('home'/'away'/'local'/'visitante'/'1'/'2'), player profiles (e.g., Cat 25 GK saves
    with target='player' and player_name='Caoimhín Kelleher'), ES/EN team alias tokens,
    or unambiguous 3-letter club/FIFA codes.
    """
    target = str(offer.get("target", "") or "").strip().lower()
    if target in ("home", "local", "1"):
        return "home"
    if target in ("away", "visitante", "2"):
        return "away"
    raw_player = str(offer.get("player_name") or offer.get("goalkeeper_name") or "").strip()
    if target in ("total", "both", "ambos") and not raw_player:
        return "total"
    cat_raw = str(offer.get("category_id") or "").zfill(2)
    if target == "match" and not raw_player and cat_raw not in ("03", "05", "06", "08", "10", "17", "24", "25"):
        return "total"

    cand_player = raw_player or (
        str(offer.get("target", "")).strip()
        if target not in ("", "player", "total", "match", "both", "ambos")
        else ""
    )
    cand_player = _apply_player_alias(cand_player, player_aliases)
    if cand_player:
        home_names = [
            str(p.get("player") or p.get("player_name") or p.get("name") or "")
            for p in (home.player_profiles or [])
            if isinstance(p, dict)
        ]
        away_names = [
            str(p.get("player") or p.get("player_name") or p.get("name") or "")
            for p in (away.player_profiles or [])
            if isinstance(p, dict)
        ]
        in_home = _resolve_simulated_player_key(cand_player, [n for n in home_names if n]) is not None
        in_away = _resolve_simulated_player_key(cand_player, [n for n in away_names if n]) is not None
        if in_home and not in_away:
            return "home"
        if in_away and not in_home:
            return "away"

    skey_str = f"{offer.get('target') or ''} {offer.get('selection_key') or ''}"
    title_str = str(offer.get("market_title") or offer.get("market_key") or "")
    skey_norm = f" {_normalize_player_slug(skey_str).upper()} "
    title_norm = f" {_normalize_player_slug(title_str).upper()} " if title_str else ""

    h_tokens_raw = expand_team_alias_tokens(home.name) if home.name else []
    a_tokens_raw = expand_team_alias_tokens(away.name) if away.name else []
    shared_tokens = set(h_tokens_raw) & set(a_tokens_raw)
    h_tokens = sorted([t for t in h_tokens_raw if t not in shared_tokens], key=len, reverse=True)
    a_tokens = sorted([t for t in a_tokens_raw if t not in shared_tokens], key=len, reverse=True)

    # 1. Check specific target + selection_key first (immune to "Home vs Away - ..." match prefixes in market_title)
    h_sk_hit = any(t in skey_norm and _word_boundary_pattern(t).search(skey_norm) for t in h_tokens)
    a_sk_hit = any(t in skey_norm and _word_boundary_pattern(t).search(skey_norm) for t in a_tokens)
    if h_sk_hit and not a_sk_hit:
        return "home"
    if a_sk_hit and not h_sk_hit:
        return "away"
    if h_sk_hit and a_sk_hit:
        return "ambiguous"
    if shared_tokens and any(t in skey_norm and _word_boundary_pattern(t).search(skey_norm) for t in shared_tokens):
        return "ambiguous"

    h_sk_word = any(t in skey_norm and _word_boundary_pattern(t).search(skey_norm) for t in ("HOME", "LOCAL"))
    a_sk_word = any(t in skey_norm and _word_boundary_pattern(t).search(skey_norm) for t in ("AWAY", "VISITANTE"))
    if h_sk_word and not a_sk_word:
        return "home"
    if a_sk_word and not h_sk_word:
        return "away"

    # 1b. Unambiguous 3-letter club/FIFA code check on target + selection_key
    _reserved_3 = {"MKT", "CAT", "WIN", "YES", "DNB", "SOT", "ALL", "ALT", "TOT", "OVR", "UND"}
    h_3codes = [c for c in expand_team_3letter_codes(home.name) if c not in _reserved_3] if home.name else []
    a_3codes = [c for c in expand_team_3letter_codes(away.name) if c not in _reserved_3] if away.name else []
    shared_3 = set(h_3codes) & set(a_3codes)
    h_3 = [c for c in h_3codes if c not in shared_3]
    a_3 = [c for c in a_3codes if c not in shared_3]
    if h_3 or a_3:
        h_3_hit = any(c in skey_norm and _word_boundary_pattern(c).search(skey_norm) for c in h_3)
        a_3_hit = any(c in skey_norm and _word_boundary_pattern(c).search(skey_norm) for c in a_3)
        if h_3_hit and not a_3_hit:
            return "home"
        if a_3_hit and not h_3_hit:
            return "away"

    # 2. Fallback to market_title / market_key
    if title_norm:
        h_ti_hit = any(t in title_norm and _word_boundary_pattern(t).search(title_norm) for t in h_tokens)
        a_ti_hit = any(t in title_norm and _word_boundary_pattern(t).search(title_norm) for t in a_tokens)
        if h_ti_hit and not a_ti_hit:
            return "home"
        if a_ti_hit and not h_ti_hit:
            return "away"
        if h_ti_hit and a_ti_hit:
            return "ambiguous"
        if shared_tokens and any(t in title_norm and _word_boundary_pattern(t).search(title_norm) for t in shared_tokens):
            return "ambiguous"

    comb_u = f"{skey_norm}{title_norm}"
    h_word = any(t in comb_u and _word_boundary_pattern(t).search(comb_u) for t in ("HOME", "LOCAL"))
    a_word = any(t in comb_u and _word_boundary_pattern(t).search(comb_u) for t in ("AWAY", "VISITANTE"))
    if h_word and not a_word:
        return "home"
    if a_word and not h_word:
        return "away"

    h_prof_hit = False
    a_prof_hit = False
    for side_label, profs in (("home", home.player_profiles or []), ("away", away.player_profiles or [])):
        for p in profs:
            if not isinstance(p, dict):
                continue
            pname = str(p.get("player") or p.get("player_name") or p.get("name") or "")
            pnorm = _normalize_player_slug(pname).upper()
            if not pnorm:
                continue
            parts = pnorm.split()
            surname = parts[-1] if parts and len(parts[-1]) >= 4 else ""
            if (len(pnorm) >= 4 and pnorm in comb_u and _word_boundary_pattern(pnorm).search(comb_u)) or (
                surname and surname in comb_u and _word_boundary_pattern(surname).search(comb_u)
            ):
                if side_label == "home":
                    h_prof_hit = True
                else:
                    a_prof_hit = True
    if h_prof_hit and not a_prof_hit:
        return "home"
    if a_prof_hit and not h_prof_hit:
        return "away"

    if any(k in comb_u for k in (" TOTAL ", " MATCH ", " BOTH ", " AMBOS ")):
        return "total"
    return target or "total"


_SIM_EVAL_CACHE: Dict[int, Dict[str, Any]] = {}
_EMPTY_DICT: Dict[str, Any] = {}
_ZERO_PAIR: Tuple[int, int] = (0, 0)
_BIT64 = 1 << 64
_NP_UNLOADED = object()
_np: Any = _NP_UNLOADED


def _get_np() -> Any:
    """Lazy NumPy loader: avoids ~1.75s cold import in hook_gate/MCP validation while honoring patch.object(_np, None)."""
    global _np
    if _np is _NP_UNLOADED:
        try:
            import numpy as _loaded_np

            _np = _loaded_np
        except ImportError:  # pragma: no cover
            _np = None
    return _np


def _get_sim_eval_cache(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """2-slot identity-checked columnar cache avoiding redundant dict lookups across 40-90 offers."""
    n = len(records)
    rec_id = id(records)
    r0 = records[0]
    r_last = records[-1]
    entry = _SIM_EVAL_CACHE.get(rec_id)
    if (
        entry is not None
        and entry["records"] is records
        and entry["len"] == n
        and entry["first"] is r0
        and entry["last"] is r_last
    ):
        return entry
    if len(_SIM_EVAL_CACHE) >= 2:
        _SIM_EVAL_CACHE.clear()
    entry = {
        "records": records,
        "len": n,
        "first": r0,
        "last": r_last,
        "sample_players": list(r0["players"].keys()),
        "cols": {},
        "np_cols": {},
        "player_cols": {},
        "np_player_cols": {},
        "adv_cache": {},
        "np_adv_cache": {},
    }
    _SIM_EVAL_CACHE[rec_id] = entry
    return entry


def _pack_64bit_chunks(chunks: List[int]) -> int:
    if not chunks:
        return 0
    return int.from_bytes(struct.pack(f"<{len(chunks)}Q", *chunks), "little")


def _compute_adverse_mask_np(
    cache_entry: Dict[str, Any],
    records: List[Dict[str, Any]],
    stress_sig: Tuple[Any, ...],
    np_mod: Any,
) -> Any:
    np_adv_cache = cache_entry["np_adv_cache"]
    cached = np_adv_cache.get(stress_sig)
    if cached is not None:
        return cached
    np_cols = cache_entry["np_cols"]
    n = cache_entry["len"]
    t = np_cols.get("tempo")
    if t is None:
        t = np_mod.fromiter((r["tempo"] for r in records), dtype=np_mod.float64, count=n)
        np_cols["tempo"] = t
    d1 = np_cols.get("_d1")
    if d1 is None:
        d1 = np_mod.fromiter((r["goals_h_1"] - r["goals_a_1"] for r in records), dtype=np_mod.int64, count=n)
        np_cols["_d1"] = d1
    gs = np_cols.get("_g1_sum")
    if gs is None:
        gs = np_mod.fromiter((r["goals_h_1"] + r["goals_a_1"] for r in records), dtype=np_mod.int64, count=n)
        np_cols["_g1_sum"] = gs

    group, sub, is_h, is_a, ah_gt0 = stress_sig
    if group == 0:
        f = np_cols.get("fouls_total")
        if f is None:
            f = np_mod.fromiter((r["fouls_total"] for r in records), dtype=np_mod.float64, count=n)
            np_cols["fouls_total"] = f
        if sub == 0:
            cond_d = (d1 >= 1) if is_h else ((-d1 >= 1) if is_a else (np_mod.abs(d1) >= 2))
            mask = (t < 0.93) | (f >= 26) | cond_d
        else:
            cond_d = (d1 < 0) if is_h else ((-d1 < 0) if is_a else (d1 == 0))
            mask = ((t > 1.06) & (f <= 20)) | cond_d
    elif group == 1:
        if sub == 0:
            cond_d = (d1 >= 2) if is_h else ((-d1 >= 2) if is_a else (np_mod.abs(d1) >= 2))
            mask = (t < 0.92) | cond_d
        else:
            cond_d = (d1 < 0) if is_h else ((-d1 < 0) if is_a else (np_mod.abs(d1) == 1))
            mask = (t > 1.08) | cond_d
    elif group == 2:
        if sub == 0:
            mask = (t < 0.92) | (np_mod.abs(d1) >= 2)
        else:
            mask = (t > 1.08) | ((np_mod.abs(d1) <= 1) & (gs >= 1))
    elif group == 3:
        if sub == 0:
            cond_d = (-d1 >= 1) if is_h else ((d1 >= 1) if is_a else (np_mod.abs(d1) >= 2))
            mask = (t < 0.92) | cond_d
        else:
            cond_d = (-d1 < 0) if is_h else ((d1 < 0) if is_a else (np_mod.abs(d1) == 1))
            mask = (t > 1.08) | cond_d
    elif group == 4:
        if sub == 0:
            mask = np_mod.abs(d1) >= 2
        elif sub == 1:
            mask = (d1 == 0) & (t < 0.92)
        elif sub == 2:
            mask = (t < 0.90) | (d1 <= (-2 if ah_gt0 else -1))
        else:
            mask = (t < 0.90) | (d1 >= (2 if ah_gt0 else 1))
    elif group == 5:
        mask = (t > 1.10) | (gs >= 2)
    elif group == 7:
        if sub == 0:
            cond_d = (d1 >= 2) if is_h else ((-d1 >= 2) if is_a else (np_mod.abs(d1) >= 2))
            mask = (t < 0.92) | cond_d
        else:
            cond_d = (-d1 < 0) if is_h else ((d1 < 0) if is_a else (np_mod.abs(d1) == 1))
            mask = (t > 1.08) | cond_d
    else:
        mask = (t < 0.92) | (gs == 0)

    np_adv_cache[stress_sig] = mask
    return mask


def _compute_adverse_mask_from_cols(
    cache_entry: Dict[str, Any],
    records: List[Dict[str, Any]],
    stress_sig: Tuple[Any, ...],
) -> List[bool]:
    adv_cache = cache_entry["adv_cache"]
    cached = adv_cache.get(stress_sig)
    if cached is not None:
        return cached
    cols = cache_entry["cols"]
    tempo_col = cols.get("tempo")
    if tempo_col is None:
        tempo_col = [r["tempo"] for r in records]
        cols["tempo"] = tempo_col
    d1_col = cols.get("_d1")
    if d1_col is None:
        d1_col = [r["goals_h_1"] - r["goals_a_1"] for r in records]
        cols["_d1"] = d1_col
    g1_sum_col = cols.get("_g1_sum")
    if g1_sum_col is None:
        g1_sum_col = [r["goals_h_1"] + r["goals_a_1"] for r in records]
        cols["_g1_sum"] = g1_sum_col

    group, sub, is_h, is_a, ah_gt0 = stress_sig
    if group == 0:
        fouls_col = cols.get("fouls_total")
        if fouls_col is None:
            fouls_col = [r["fouls_total"] for r in records]
            cols["fouls_total"] = fouls_col
        if sub == 0:  # 38/39/40 over
            if is_h:
                mask = [(t < 0.93) or (f >= 26) or (d1 >= 1) for t, d1, f in zip(tempo_col, d1_col, fouls_col)]
            elif is_a:
                mask = [(t < 0.93) or (f >= 26) or (-d1 >= 1) for t, d1, f in zip(tempo_col, d1_col, fouls_col)]
            else:
                mask = [(t < 0.93) or (f >= 26) or (d1 >= 2 or d1 <= -2) for t, d1, f in zip(tempo_col, d1_col, fouls_col)]
        else:  # 38/39/40 under
            if is_h:
                mask = [(t > 1.06 and f <= 20) or (d1 < 0) for t, d1, f in zip(tempo_col, d1_col, fouls_col)]
            elif is_a:
                mask = [(t > 1.06 and f <= 20) or (-d1 < 0) for t, d1, f in zip(tempo_col, d1_col, fouls_col)]
            else:
                mask = [(t > 1.06 and f <= 20) or (d1 == 0) for t, d1, f in zip(tempo_col, d1_col, fouls_col)]
    elif group == 1:
        if sub == 0:  # corners/shots/sot over
            if is_h:
                mask = [(t < 0.92) or (d1 >= 2) for t, d1 in zip(tempo_col, d1_col)]
            elif is_a:
                mask = [(t < 0.92) or (-d1 >= 2) for t, d1 in zip(tempo_col, d1_col)]
            else:
                mask = [(t < 0.92) or (d1 >= 2 or d1 <= -2) for t, d1 in zip(tempo_col, d1_col)]
        else:
            if is_h:
                mask = [(t > 1.08) or (d1 < 0) for t, d1 in zip(tempo_col, d1_col)]
            elif is_a:
                mask = [(t > 1.08) or (-d1 < 0) for t, d1 in zip(tempo_col, d1_col)]
            else:
                mask = [(t > 1.08) or (d1 == 1 or d1 == -1) for t, d1 in zip(tempo_col, d1_col)]
    elif group == 2:
        if sub == 0:  # cards/fouls/tackles over
            mask = [(t < 0.92) or (d1 >= 2 or d1 <= -2) for t, d1 in zip(tempo_col, d1_col)]
        else:
            mask = [(t > 1.08) or (-1 <= d1 <= 1 and gs >= 1) for t, d1, gs in zip(tempo_col, d1_col, g1_sum_col)]
    elif group == 3:
        if sub == 0:  # gkicks over
            if is_h:
                mask = [(t < 0.92) or (-d1 >= 1) for t, d1 in zip(tempo_col, d1_col)]
            elif is_a:
                mask = [(t < 0.92) or (d1 >= 1) for t, d1 in zip(tempo_col, d1_col)]
            else:
                mask = [(t < 0.92) or (d1 >= 2 or d1 <= -2) for t, d1 in zip(tempo_col, d1_col)]
        else:
            if is_h:
                mask = [(t > 1.08) or (-d1 < 0) for t, d1 in zip(tempo_col, d1_col)]
            elif is_a:
                mask = [(t > 1.08) or (d1 < 0) for t, d1 in zip(tempo_col, d1_col)]
            else:
                mask = [(t > 1.08) or (d1 == 1 or d1 == -1) for t, d1 in zip(tempo_col, d1_col)]
    elif group == 4:
        if sub == 0:
            mask = [(d1 >= 2 or d1 <= -2) for d1 in d1_col]
        elif sub == 1:
            mask = [(d1 == 0 and t < 0.92) for t, d1 in zip(tempo_col, d1_col)]
        elif sub == 2:
            thresh = -2 if ah_gt0 else -1
            mask = [(t < 0.90) or (d1 <= thresh) for t, d1 in zip(tempo_col, d1_col)]
        else:
            thresh = 2 if ah_gt0 else 1
            mask = [(t < 0.90) or (d1 >= thresh) for t, d1 in zip(tempo_col, d1_col)]
    elif group == 5:
        mask = [(t > 1.10) or (gs >= 2) for t, gs in zip(tempo_col, g1_sum_col)]
    elif group == 7:
        if sub == 0:  # Cat 25 saves over (adverse when own team leads comfortably >=2 or slow tempo)
            if is_h:
                mask = [(t < 0.92) or (d1 >= 2) for t, d1 in zip(tempo_col, d1_col)]
            elif is_a:
                mask = [(t < 0.92) or (-d1 >= 2) for t, d1 in zip(tempo_col, d1_col)]
            else:
                mask = [(t < 0.92) or (d1 >= 2 or d1 <= -2) for t, d1 in zip(tempo_col, d1_col)]
        else:  # Cat 25 saves under
            if is_h:
                mask = [(t > 1.08) or (-d1 < 0) for t, d1 in zip(tempo_col, d1_col)]
            elif is_a:
                mask = [(t > 1.08) or (d1 < 0) for t, d1 in zip(tempo_col, d1_col)]
            else:
                mask = [(t > 1.08) or (d1 == 1 or d1 == -1) for t, d1 in zip(tempo_col, d1_col)]
    else:
        mask = [(t < 0.92) or (gs == 0) for t, gs in zip(tempo_col, g1_sum_col)]

    adv_cache[stress_sig] = mask
    return mask


def _finalize_py_eval_stats(
    wins: float,
    pushes: float,
    n: int,
    cat_id: str,
    chunks: List[int],
    hw_chunks: List[int],
    chunk: int,
    hw_chunk: int,
    bit: int,
    has_half_win: bool,
    stat_values: List[float],
) -> Tuple[int, int, float, float, float, float, float]:
    """Packs 64-bit hit masks and computes exact summary statistics for pure-Python eval loops."""
    if bit != 1:
        chunks.append(chunk)
        hw_chunks.append(hw_chunk)
    hit_mask = _pack_64bit_chunks(chunks)
    half_win_mask = _pack_64bit_chunks(hw_chunks) if has_half_win else 0

    non_push_denom = (n - pushes) if (pushes > 0 and n > pushes) else n
    prob = wins / non_push_denom
    push_prob = pushes / n
    stat_n = len(stat_values)
    expected_stat = sum(stat_values) / max(1, stat_n)
    s2 = 0.0
    s3 = 0.0
    for x in stat_values:
        d = x - expected_stat
        d2 = d * d
        s2 += d2
        s3 += d2 * d
    variance = s2 / max(1, stat_n - 1)
    std_stat = math.sqrt(max(1e-6, variance))

    if stat_n > 2 and std_stat > 1e-4:
        m3 = s3 / stat_n
        skew = max(-2.0, min(2.5, m3 / (std_stat ** 3)))
    else:
        skew = 0.0
    return hit_mask, half_win_mask, prob, push_prob, expected_stat, std_stat, skew


def evaluate_offer_on_simulations(
    offer: Dict[str, Any],
    sim_bundle: Dict[str, Any],
    home: TeamParams,
    away: TeamParams,
    player_aliases: Optional[Dict[str, str]] = None,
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
    records = sim_bundle.get("records") or []
    n = len(records)
    cat_id = str(offer.get("category_id", "")).zfill(2)
    direction = str(offer.get("direction", "")).lower()
    line = offer.get("line")
    if n <= 0:
        return {
            "selection_key": offer.get("selection_key", ""),
            "category_id": cat_id,
            "market_title": offer.get("market_title", offer.get("selection_key", "")),
            "direction": direction,
            "line": line,
            "target": offer.get("target", ""),
            "resolved_player": "",
            "raw_team_expected_shots": None,
            "effective_team_shots": None,
            "gk_side": None,
            "own_ppda": None,
            "own_possession_share": None,
            "own_field_tilt": None,
            "rival_effective_shots": None,
            "rival_field_tilt": None,
            "rival_expected_sot": None,
            "rival_block_rate": None,
            "gk_idle_dominant_trap": False,
            "starter_confirmed": True,
            "player_role": "",
            "player_status": "",
            "dnp_rule_verified": bool(offer.get("dnp_rule_verified", False)),
            "is_pk_or_fk_taker": False,
            "poacher_isolation_risk": False,
            "status": "NO_DISPONIBLE",
            "odds_identification_only": offer.get("odds_decimal"),
            "probability": 0.0,
            "push_probability": 0.0,
            "expected_stat": 0.0,
            "std_stat": 0.0,
            "z_buffer": 0.0,
            "tail_safety": 0.0,
            "computed_stress_survival": 0.10,
            "ci_95_low": 0.0,
            "ci_95_high": 0.0,
            "uncertainty_bands": {"monte_carlo_se": 0.0, "parameter_estimation_se": 0.0, "xi_role_uncertainty": 0.0, "sample_n": 0},
            "n_sims": 0,
            "hit_vector": [],
            "hit_mask": 0,
            "half_win_mask": 0,
        }

    resolved_side = _resolve_offer_side(offer, home, away, player_aliases=player_aliases)
    raw_p_name = offer.get("player_name") or offer.get("goalkeeper_name") or offer.get("target") or ""
    if str(raw_p_name).strip().lower() in ("home", "away", "local", "visitante", "match", "total", "player", "ambos", "both"):
        raw_p_name = offer.get("player_name") or offer.get("goalkeeper_name") or ""
    raw_p_name = _apply_player_alias(str(raw_p_name), player_aliases)

    r0 = records[0]
    has_full_cols = (
        n >= 64
        and "tempo" in r0
        and "goals_h_1" in r0
        and "goals_a_1" in r0
        and "fouls_total" in r0
        and "players" in r0
        and "goal_diff" in r0
    )
    cache_entry = _get_sim_eval_cache(records) if has_full_cols else None

    resolved_player_key: Optional[str] = None
    if cat_id in ("17", "24"):
        sample_players = cache_entry["sample_players"] if cache_entry is not None else list(r0.get("players", _EMPTY_DICT).keys())
        resolved_player_key = _resolve_simulated_player_key(str(raw_p_name), sample_players) or str(raw_p_name)

    side_ambiguous = False
    direct_key: Optional[str] = None
    if cat_id in ("08", "10", "25"):
        if resolved_side not in ("home", "away") and (cat_id in ("08", "10") or resolved_side == "ambiguous"):
            side_ambiguous = True
        if cat_id == "08":
            direct_key = "corners_h" if resolved_side == "home" else "corners_a"
        elif cat_id == "10":
            direct_key = "cards_h" if resolved_side == "home" else "cards_a"
        else:
            direct_key = "saves_h" if resolved_side == "home" else ("saves_a" if resolved_side == "away" else "saves_total")
    elif cat_id == "05":
        if resolved_side == "home":
            direct_key = "goals_h"
        elif resolved_side == "away":
            direct_key = "goals_a"
        else:
            if resolved_side == "ambiguous" and str(offer.get("target") or "").strip().lower() not in (
                "",
                "match",
                "total",
                "both",
                "ambos",
            ):
                side_ambiguous = True
            direct_key = "goals_total"
    elif cat_id in _METRIC_MAP:
        direct_key = _METRIC_MAP[cat_id]
    elif cat_id == "06" and resolved_side not in ("home", "away"):
        side_ambiguous = True

    lv = float(line) if line is not None else 0.0
    player_idx = 0 if cat_id == "17" else 1
    is_home_target = cat_id in ("11", "14", "18", "21", "27", "29", "32", "35", "38") or resolved_side == "home"
    is_away_target = cat_id in ("12", "15", "19", "22", "28", "30", "33", "36", "39") or resolved_side == "away"
    c01_is_home = direction in ("1", "home", "local") or (
        direction in ("win", "gana", "victory", "winner", "") and resolved_side == "home"
    )
    c01_is_away = direction in ("2", "away", "visitante") or (
        direction in ("win", "gana", "victory", "winner", "") and resolved_side == "away"
    )
    c01_is_draw = direction in ("x", "draw", "empate", "tie") or (
        direction in ("win", "") and str(offer.get("target") or "").strip().lower() in ("x", "draw", "empate", "tie")
    )
    if cat_id == "01" and not c01_is_home and not c01_is_away and not c01_is_draw:
        side_ambiguous = True
    dnb_is_home = (
        direction in ("1", "home", "local", "dnb_1", "home_dnb", "local_dnb")
        or (direction in ("dnb", "draw_no_bet", "empate_apuesta_no_valida", "win") and resolved_side == "home")
    )
    dnb_is_away = (
        direction in ("2", "away", "visitante", "dnb_2", "away_dnb", "visitante_dnb")
        or (direction in ("dnb", "draw_no_bet", "empate_apuesta_no_valida", "win") and resolved_side == "away")
    )
    if cat_id == "03" and not dnb_is_home and not dnb_is_away:
        side_ambiguous = True

    # Pre-resolve Sistema H5 stress rule outside the simulation loop
    if cat_id in ("38", "39", "40"):
        stress_sig = (0, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("07", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "32", "33", "34"):
        stress_sig = (1, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("09", "10", "26", "27", "28", "35", "36", "37"):
        stress_sig = (2, 0 if direction == "over" else 1, False, False, False)
    elif cat_id == "25":
        stress_sig = (7, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("29", "30", "31"):
        stress_sig = (3, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("01", "02", "03", "06"):
        if (cat_id == "01" and c01_is_draw) or direction in ("x", "draw", "empate"):
            stress_sig = (4, 0, False, False, False)
        elif direction in ("12", "home_or_away", "1_2"):
            stress_sig = (4, 1, False, False, False)
        elif (
            (cat_id == "01" and c01_is_home)
            or (cat_id == "02" and direction in ("1", "home", "local", "1x", "home_or_draw", "1_x"))
            or (cat_id == "03" and dnb_is_home)
            or (cat_id == "06" and resolved_side == "home")
        ):
            stress_sig = (4, 2, False, False, cat_id == "06" and lv > 0.0)
        else:
            stress_sig = (4, 3, False, False, cat_id == "06" and lv > 0.0)
    elif direction in ("under", "no"):
        stress_sig = (5, 0, False, False, False)
    else:
        stress_sig = (6, 0, False, False, False)

    wins = 0.0
    pushes = 0.0
    stress_trials = 0
    stress_hits = 0.0
    stress_pushes = 0.0
    hit_vector: List[int] = []
    hit_append = hit_vector.append
    chunks: List[int] = []
    chunk = 0
    bit = 1
    hw_chunks: List[int] = []
    hw_chunk = 0
    has_half_win = False

    np_mod = _get_np()
    if np_mod is not None and cache_entry is not None and (direct_key is None or direct_key in r0):
        np_cols = cache_entry["np_cols"]
        np_adv = _compute_adverse_mask_np(cache_entry, records, stress_sig, np_mod)
        stress_trials = int(np_adv.sum())
        hw_bool = None

        if direct_key is not None or cat_id in ("17", "24"):
            if direct_key is not None:
                stat_arr = np_cols.get(direct_key)
                if stat_arr is None:
                    stat_arr = np_mod.fromiter((r[direct_key] for r in records), dtype=np_mod.float64, count=n)
                    np_cols[direct_key] = stat_arr
            else:
                p_cache_key = (resolved_player_key, player_idx)
                stat_arr = cache_entry["np_player_cols"].get(p_cache_key)
                if stat_arr is None:
                    stat_arr = np_mod.fromiter(
                        (r["players"].get(resolved_player_key, _ZERO_PAIR)[player_idx] for r in records),
                        dtype=np_mod.float64,
                        count=n,
                    )
                    cache_entry["np_player_cols"][p_cache_key] = stat_arr

            push_bool = np_mod.abs(stat_arr - lv) < 1e-9
            pushes = float(push_bool.sum())
            if direction == "over":
                hit_bool = (~push_bool) & (stat_arr > lv)
            elif direction == "under":
                hit_bool = (~push_bool) & (stat_arr < lv)
            else:
                hit_bool = np_mod.zeros(n, dtype=np_mod.bool_)
            wins = float(hit_bool.sum())
            stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
            stress_pushes = float((push_bool & np_adv).sum()) if (stress_trials and pushes > 0.0) else 0.0
        else:
            gh_arr = np_cols.get("goals_h")
            if gh_arr is None:
                gh_arr = np_mod.fromiter((r["goals_h"] for r in records), dtype=np_mod.int64, count=n)
                np_cols["goals_h"] = gh_arr
            ga_arr = np_cols.get("goals_a")
            if ga_arr is None:
                ga_arr = np_mod.fromiter((r["goals_a"] for r in records), dtype=np_mod.int64, count=n)
                np_cols["goals_a"] = ga_arr
            gd_arr = np_cols.get("goal_diff")
            if gd_arr is None:
                gd_arr = np_mod.fromiter((r["goal_diff"] for r in records), dtype=np_mod.float64, count=n)
                np_cols["goal_diff"] = gd_arr

            if cat_id == "01":
                stat_arr = gd_arr
                if c01_is_home:
                    hit_bool = gh_arr > ga_arr
                elif c01_is_draw:
                    hit_bool = gh_arr == ga_arr
                elif c01_is_away:
                    hit_bool = ga_arr > gh_arr
                else:
                    hit_bool = np_mod.zeros(n, dtype=np_mod.bool_)
                wins = float(hit_bool.sum())
                stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
            elif cat_id == "02":
                stat_arr = gd_arr
                if direction in ("1x", "home_or_draw", "1_x"):
                    hit_bool = gh_arr >= ga_arr
                elif direction in ("x2", "draw_or_away", "x_2"):
                    hit_bool = ga_arr >= gh_arr
                elif direction in ("12", "home_or_away", "1_2"):
                    hit_bool = gh_arr != ga_arr
                else:
                    hit_bool = np_mod.zeros(n, dtype=np_mod.bool_)
                wins = float(hit_bool.sum())
                stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
            elif cat_id == "03":
                stat_arr = gd_arr
                push_bool = gh_arr == ga_arr
                pushes = float(push_bool.sum())
                if dnb_is_home:
                    hit_bool = gh_arr > ga_arr
                elif dnb_is_away:
                    hit_bool = ga_arr > gh_arr
                else:
                    hit_bool = np_mod.zeros(n, dtype=np_mod.bool_)
                wins = float(hit_bool.sum())
                stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
                stress_pushes = float((push_bool & np_adv).sum()) if (stress_trials and pushes > 0.0) else 0.0
            elif cat_id == "04":
                btts_arr = np_cols.get("_btts")
                if btts_arr is None:
                    btts_arr = ((gh_arr >= 1) & (ga_arr >= 1)).astype(np_mod.float64)
                    np_cols["_btts"] = btts_arr
                stat_arr = btts_arr
                if direction in ("yes", "si", "sí"):
                    hit_bool = btts_arr == 1.0
                elif direction == "no":
                    hit_bool = btts_arr == 0.0
                else:
                    hit_bool = np_mod.zeros(n, dtype=np_mod.bool_)
                wins = float(hit_bool.sum())
                stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
            elif cat_id == "06":
                if resolved_side == "home":
                    stat_arr = gd_arr
                else:
                    neg_gd_arr = np_cols.get("_neg_goal_diff")
                    if neg_gd_arr is None:
                        neg_gd_arr = -gd_arr
                        np_cols["_neg_goal_diff"] = neg_gd_arr
                    stat_arr = neg_gd_arr
                adj = stat_arr + lv
                push_exact = np_mod.abs(adj) < 1e-9
                hw_bool = np_mod.abs(adj - 0.25) < 1e-9
                hl_bool = np_mod.abs(adj + 0.25) < 1e-9
                hit_bool = adj > 0.25
                pushes = float(push_exact.sum()) + 0.5 * float(hw_bool.sum() + hl_bool.sum())
                wins = float(hit_bool.sum()) + 0.5 * float(hw_bool.sum())
                stress_hits = (
                    float((hit_bool & np_adv).sum()) + 0.5 * float((hw_bool & np_adv).sum())
                    if stress_trials
                    else 0.0
                )
                stress_pushes = (
                    float((push_exact & np_adv).sum()) + 0.5 * float(((hw_bool | hl_bool) & np_adv).sum())
                    if (stress_trials and pushes > 0.0)
                    else 0.0
                )
            else:
                stat_arr = np_mod.zeros(n, dtype=np_mod.float64)
                hit_bool = np_mod.zeros(n, dtype=np_mod.bool_)

        hit_u8 = hit_bool.astype(np_mod.uint8)
        hit_vector = hit_u8.tolist()
        hit_mask = int.from_bytes(np_mod.packbits(hit_u8, bitorder="little").tobytes(), "little")
        half_win_mask = (
            int.from_bytes(np_mod.packbits(hw_bool.astype(np_mod.uint8), bitorder="little").tobytes(), "little")
            if (hw_bool is not None and hw_bool.any())
            else 0
        )

        non_push_denom = (n - pushes) if (pushes > 0 and n > pushes) else n
        prob = wins / non_push_denom
        push_prob = pushes / n
        expected_stat = float(stat_arr.mean())
        diff_arr = stat_arr - expected_stat
        d2_arr = diff_arr * diff_arr
        variance = float(d2_arr.sum() / max(1, n - 1))
        std_stat = math.sqrt(max(1e-6, variance))
        if n > 2 and std_stat > 1e-4:
            m3 = float((d2_arr * diff_arr).sum() / n)
            skew = max(-2.0, min(2.5, m3 / (std_stat ** 3)))
        else:
            skew = 0.0
    elif cache_entry is not None and (direct_key is None or direct_key in r0):
        cols = cache_entry["cols"]
        adv_col = _compute_adverse_mask_from_cols(cache_entry, records, stress_sig)

        if direct_key is not None or cat_id in ("17", "24"):
            if direct_key is not None:
                val_col = cols.get(direct_key)
                if val_col is None:
                    val_col = [float(r[direct_key]) for r in records]
                    cols[direct_key] = val_col
            else:
                p_cache_key = (resolved_player_key, player_idx)
                val_col = cache_entry["player_cols"].get(p_cache_key)
                if val_col is None:
                    val_col = [float(r["players"].get(resolved_player_key, _ZERO_PAIR)[player_idx]) for r in records]
                    cache_entry["player_cols"][p_cache_key] = val_col

            stat_values = val_col
            lv_lo = lv - 1e-9
            lv_hi = lv + 1e-9
            if direction == "over":
                for val, is_adv in zip(val_col, adv_col):
                    if lv_lo < val < lv_hi:
                        pushes += 1.0
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                            stress_pushes += 1.0
                    elif val > lv:
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
            elif direction == "under":
                for val, is_adv in zip(val_col, adv_col):
                    if lv_lo < val < lv_hi:
                        pushes += 1.0
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                            stress_pushes += 1.0
                    elif val < lv:
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
            else:
                for val, is_adv in zip(val_col, adv_col):
                    if lv_lo < val < lv_hi:
                        pushes += 1.0
                        if is_adv:
                            stress_pushes += 1.0
                    hit_append(0)
                    if is_adv:
                        stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
        else:
            gh_col = cols.get("goals_h")
            if gh_col is None:
                gh_col = [r["goals_h"] for r in records]
                cols["goals_h"] = gh_col
            ga_col = cols.get("goals_a")
            if ga_col is None:
                ga_col = [r["goals_a"] for r in records]
                cols["goals_a"] = ga_col
            gd_col = cols.get("goal_diff")
            if gd_col is None:
                gd_col = [float(r["goal_diff"]) for r in records]
                cols["goal_diff"] = gd_col

            if cat_id == "01":
                stat_values = gd_col
                mode_01 = 1 if c01_is_home else (0 if c01_is_draw else (2 if c01_is_away else -1))
                for gh, ga, is_adv in zip(gh_col, ga_col, adv_col):
                    ok = (gh > ga) if mode_01 == 1 else ((gh == ga) if mode_01 == 0 else ((ga > gh) if mode_01 == 2 else False))
                    if ok:
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
            elif cat_id == "02":
                stat_values = gd_col
                mode_02 = 1 if direction in ("1x", "home_or_draw", "1_x") else (2 if direction in ("x2", "draw_or_away", "x_2") else (3 if direction in ("12", "home_or_away", "1_2") else -1))
                for gh, ga, is_adv in zip(gh_col, ga_col, adv_col):
                    ok = (gh >= ga) if mode_02 == 1 else ((ga >= gh) if mode_02 == 2 else ((gh != ga) if mode_02 == 3 else False))
                    if ok:
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
            elif cat_id == "03":
                stat_values = gd_col
                mode_03 = 1 if dnb_is_home else (2 if dnb_is_away else -1)
                for gh, ga, is_adv in zip(gh_col, ga_col, adv_col):
                    if gh == ga:
                        pushes += 1.0
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                            stress_pushes += 1.0
                    elif (mode_03 == 1 and gh > ga) or (mode_03 == 2 and ga > gh):
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
            elif cat_id == "04":
                btts_col = cols.get("_btts")
                if btts_col is None:
                    btts_col = [1.0 if (gh >= 1 and ga >= 1) else 0.0 for gh, ga in zip(gh_col, ga_col)]
                    cols["_btts"] = btts_col
                stat_values = btts_col
                want = 1.0 if direction in ("yes", "si", "sí") else (0.0 if direction == "no" else -1.0)
                for bv, is_adv in zip(btts_col, adv_col):
                    if bv == want:
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        chunk = 0
                        bit = 1
            elif cat_id == "06":
                if resolved_side == "home":
                    stat_values = gd_col
                else:
                    neg_gd = cols.get("_neg_goal_diff")
                    if neg_gd is None:
                        neg_gd = [-d for d in gd_col]
                        cols["_neg_goal_diff"] = neg_gd
                    stat_values = neg_gd
                for diff, is_adv in zip(stat_values, adv_col):
                    adj = diff + lv
                    if -1e-9 < adj < 1e-9:
                        pushes += 1.0
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                            stress_pushes += 1.0
                    elif 0.25 - 1e-9 < adj < 0.25 + 1e-9:
                        wins += 0.5
                        pushes += 0.5
                        hit_append(0)
                        hw_chunk |= bit
                        has_half_win = True
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 0.5
                            stress_pushes += 0.5
                    elif -0.25 - 1e-9 < adj < -0.25 + 1e-9:
                        pushes += 0.5
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                            stress_pushes += 0.5
                    elif adj > 0.25:
                        wins += 1.0
                        hit_append(1)
                        chunk |= bit
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 1.0
                    else:
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
                    bit <<= 1
                    if bit == _BIT64:
                        chunks.append(chunk)
                        hw_chunks.append(hw_chunk)
                        chunk = 0
                        hw_chunk = 0
                        bit = 1
            else:
                stat_values = [0.0] * n
                hit_vector = [0] * n
                for is_adv in adv_col:
                    if is_adv:
                        stress_trials += 1

        hit_mask, half_win_mask, prob, push_prob, expected_stat, std_stat, skew = _finalize_py_eval_stats(
            wins, pushes, n, cat_id, chunks, hw_chunks, chunk, hw_chunk, bit, has_half_win, stat_values
        )
    else:
        stat_values = []
        stat_append = stat_values.append
        lv_lo = lv - 1e-9
        lv_hi = lv + 1e-9
        group, sub, is_h, is_a, ah_gt0 = stress_sig
        ah_thresh = (-2 if ah_gt0 else -1) if sub == 2 else (2 if ah_gt0 else 1)

        for idx, r in enumerate(records):
            hit = 0
            half_win = 0
            win_inc = 0.0
            push_inc = 0.0
            if direct_key is not None:
                val = float(r[direct_key])
                stat_append(val)
                if lv_lo < val < lv_hi:
                    pushes += 1.0
                    push_inc = 1.0
                elif direction == "over" and val > lv:
                    win_inc = 1.0
                    hit = 1
                elif direction == "under" and val < lv:
                    win_inc = 1.0
                    hit = 1
            elif cat_id in ("17", "24"):
                p_tuple = r.get("players", _EMPTY_DICT).get(resolved_player_key, _ZERO_PAIR)
                val = float(p_tuple[player_idx])
                stat_append(val)
                if lv_lo < val < lv_hi:
                    pushes += 1.0
                    push_inc = 1.0
                elif direction == "over" and val > lv:
                    win_inc = 1.0
                    hit = 1
                elif direction == "under" and val < lv:
                    win_inc = 1.0
                    hit = 1
            elif cat_id == "01":
                stat_append(float(r["goal_diff"]))
                gh, ga = r["goals_h"], r["goals_a"]
                if c01_is_home and gh > ga:
                    win_inc = 1.0
                    hit = 1
                elif c01_is_draw and gh == ga:
                    win_inc = 1.0
                    hit = 1
                elif c01_is_away and ga > gh:
                    win_inc = 1.0
                    hit = 1
            elif cat_id == "02":
                stat_append(float(r["goal_diff"]))
                gh, ga = r["goals_h"], r["goals_a"]
                if direction in ("1x", "home_or_draw", "1_x") and gh >= ga:
                    win_inc = 1.0
                    hit = 1
                elif direction in ("x2", "draw_or_away", "x_2") and ga >= gh:
                    win_inc = 1.0
                    hit = 1
                elif direction in ("12", "home_or_away", "1_2") and gh != ga:
                    win_inc = 1.0
                    hit = 1
            elif cat_id == "03":
                stat_append(float(r["goal_diff"]))
                gh, ga = r["goals_h"], r["goals_a"]
                if gh == ga:
                    pushes += 1.0
                    push_inc = 1.0
                elif dnb_is_home and gh > ga:
                    win_inc = 1.0
                    hit = 1
                elif dnb_is_away and ga > gh:
                    win_inc = 1.0
                    hit = 1
            elif cat_id == "04":
                btts = 1 if (r["goals_h"] >= 1 and r["goals_a"] >= 1) else 0
                stat_append(float(btts))
                if direction in ("yes", "si", "sí") and btts == 1:
                    win_inc = 1.0
                    hit = 1
                elif direction == "no" and btts == 0:
                    win_inc = 1.0
                    hit = 1
            elif cat_id == "06":
                diff = r["goal_diff"] if resolved_side == "home" else -r["goal_diff"]
                stat_append(float(diff))
                adj = diff + lv
                if -1e-9 < adj < 1e-9:
                    pushes += 1.0
                    push_inc = 1.0
                elif 0.25 - 1e-9 < adj < 0.25 + 1e-9:
                    win_inc = 0.5
                    pushes += 0.5
                    push_inc = 0.5
                    half_win = 1
                elif -0.25 - 1e-9 < adj < -0.25 + 1e-9:
                    pushes += 0.5
                    push_inc = 0.5
                elif adj > 0.25:
                    win_inc = 1.0
                    hit = 1

            wins += win_inc
            hit_append(hit)
            if hit == 1:
                chunk |= bit
            elif half_win == 1:
                hw_chunk |= bit
                has_half_win = True
            bit <<= 1
            if bit == _BIT64:
                chunks.append(chunk)
                hw_chunks.append(hw_chunk)
                chunk = 0
                hw_chunk = 0
                bit = 1

            t_val = r.get("tempo", 1.0)
            g1_h = r.get("goals_h_1", 0)
            g1_a = r.get("goals_a_1", 0)
            d1 = g1_h - g1_a
            if group == 0:
                f_tot = r.get("fouls_total", 22)
                if sub == 0:
                    is_adverse = (t_val < 0.93) or (f_tot >= 26) or (d1 >= 1 if is_h else (-d1 >= 1 if is_a else abs(d1) >= 2))
                else:
                    is_adverse = (t_val > 1.06 and f_tot <= 20) or (d1 < 0 if is_h else (-d1 < 0 if is_a else d1 == 0))
            elif group == 1:
                if sub == 0:
                    is_adverse = (t_val < 0.92) or (d1 >= 2 if is_h else (-d1 >= 2 if is_a else abs(d1) >= 2))
                else:
                    is_adverse = (t_val > 1.08) or (d1 < 0 if is_h else (-d1 < 0 if is_a else abs(d1) == 1))
            elif group == 2:
                if sub == 0:
                    is_adverse = (t_val < 0.92) or (abs(d1) >= 2)
                else:
                    is_adverse = (t_val > 1.08) or (abs(d1) <= 1 and (g1_h + g1_a) >= 1)
            elif group == 3:
                if sub == 0:
                    is_adverse = (t_val < 0.92) or (-d1 >= 1 if is_h else (d1 >= 1 if is_a else abs(d1) >= 2))
                else:
                    is_adverse = (t_val > 1.08) or (-d1 < 0 if is_h else (d1 < 0 if is_a else abs(d1) == 1))
            elif group == 4:
                if sub == 0:
                    is_adverse = abs(d1) >= 2
                elif sub == 1:
                    is_adverse = (d1 == 0 and t_val < 0.92)
                elif sub == 2:
                    is_adverse = (t_val < 0.90) or (d1 <= ah_thresh)
                else:
                    is_adverse = (t_val < 0.90) or (d1 >= ah_thresh)
            elif group == 5:
                is_adverse = (t_val > 1.10) or ((g1_h + g1_a) >= 2)
            elif group == 7:
                if sub == 0:
                    is_adverse = (t_val < 0.92) or (d1 >= 2 if is_h else (-d1 >= 2 if is_a else abs(d1) >= 2))
                else:
                    is_adverse = (t_val > 1.08) or (-d1 < 0 if is_h else (d1 < 0 if is_a else abs(d1) == 1))
            else:
                is_adverse = (t_val < 0.92) or ((g1_h + g1_a) == 0)
            if is_adverse:
                stress_trials += 1
                stress_hits += win_inc
                stress_pushes += push_inc

        hit_mask, half_win_mask, prob, push_prob, expected_stat, std_stat, skew = _finalize_py_eval_stats(
            wins, pushes, n, cat_id, chunks, hw_chunks, chunk, hw_chunk, bit, has_half_win, stat_values
        )

    # Structural margin z_buffer (with Cornish-Fisher skewness adjustment on discrete count markets) and tail_safety
    if line is not None and cat_id not in ("01", "02", "03", "04", "06"):
        is_count_cat = cat_id not in ("38", "39", "40")
        if direction == "over":
            z_raw = (expected_stat - lv) / max(0.25, std_stat)
            z_buffer = z_raw + (0.05 * skew if is_count_cat else 0.0)
        elif direction == "under":
            z_buffer = (lv - expected_stat) / max(0.25, std_stat)
        else:
            z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    else:
        z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    tail_exp = max(-60.0, min(60.0, -1.75 * z_buffer))
    tail_safety = 1.0 / (1.0 + math.exp(tail_exp))

    # Endogenous stress survival (Sistema H5 — never exceeds baseline prob on low-prob picks)
    eff_stress_denom = (stress_trials - stress_pushes) if (stress_pushes > 0.0 and stress_trials > stress_pushes) else float(stress_trials)
    p_stress = (stress_hits / eff_stress_denom) if (stress_trials >= 20 and eff_stress_denom > 1e-9) else prob
    if cat_id in ("07", "08") and direction == "over":
        p_stress = min(p_stress, prob * 0.95)
    elif (
        cat_id
        in (
            "11", "12", "13", "14", "15", "16", "17",
            "18", "19", "20", "21", "22", "23", "24", "25",
            "26", "27", "28", "29", "30", "31",
            "32", "33", "34", "35", "36", "37",
        )
        and direction == "over"
    ):
        p_stress = min(p_stress, prob * 0.965)
    retention = min(1.0, p_stress / max(0.05, prob))
    computed_stress_survival = min(0.96, max(0.10, min(prob, p_stress) * (0.72 + 0.28 * retention)))

    # Delta-method and lineup-role sensitive CI95 width
    mc_se = math.sqrt(max(1e-9, prob * (1.0 - prob)) / n)
    sample_n = min(home.sample_n, away.sample_n)
    param_se = 1.0 / math.sqrt(max(4, sample_n * 2))
    xi_unc = 0.5 * (home.xi_uncertainty + away.xi_uncertainty)

    spec = CATALOG_BY_ID.get(cat_id)
    starter_confirmed = True
    offer_status = "NO_DISPONIBLE" if side_ambiguous else "OK"
    poacher_isolation_risk = False
    player_role = ""
    player_status = ""
    resolved_player = ""
    is_pk_or_fk = False
    if spec and spec.is_player_market and cat_id in ("17", "24"):
        has_any_profiles = bool(home.player_profiles or away.player_profiles)
        target_key = resolved_player_key or raw_p_name
        target_norm = _normalize_player_slug(target_key)
        matched_prof = False
        for prof_team in (home, away):
            for prof in (prof_team.player_profiles or []):
                prof_name = str(prof.get("player") or prof.get("player_name") or prof.get("name") or "")
                if prof_name == target_key or _normalize_player_slug(prof_name) == target_norm:
                    resolved_player = prof_name
                    starter_confirmed = bool(prof.get("starter_confirmed", True))
                    player_role = str(prof.get("role") or "").strip().upper()
                    player_status = str(prof.get("status") or "").strip().upper()
                    is_pk_or_fk = _is_pk_or_fk_taker(prof)
                    poacher_isolation_risk = _has_poacher_isolation_risk(prof, prof_team)
                    if player_status in _UNAVAILABLE_STATUSES:
                        starter_confirmed = False
                        offer_status = "NO_DISPONIBLE"
                    matched_prof = True
                    break
            if matched_prof:
                break
        if has_any_profiles and not matched_prof:
            starter_confirmed = False
            offer_status = "NO_DISPONIBLE"
        elif not resolved_player_key:
            offer_status = "NO_DISPONIBLE"
        elif not resolved_player:
            resolved_player = str(resolved_player_key)
        xi_mult = (1.85 if poacher_isolation_risk else 1.15) if starter_confirmed else 2.40
        if poacher_isolation_risk:
            computed_stress_survival = round(max(0.10, computed_stress_survival * 0.88), 4)
    elif cat_id == "25":
        xi_mult = 0.75
        gk_teams = (home,) if resolved_side == "home" else ((away,) if resolved_side == "away" else ())
        gk_target_norm = _normalize_player_slug(raw_p_name) if raw_p_name else ""
        for prof_team in gk_teams:
            gk_profiles = [
                p for p in (prof_team.player_profiles or [])
                if isinstance(p, dict) and str(p.get("role") or "").strip().upper() in _GK_ROLES
            ]
            matched_gk = None
            if gk_target_norm:
                for prof in (prof_team.player_profiles or []):
                    if not isinstance(prof, dict):
                        continue
                    pn = str(prof.get("player") or prof.get("player_name") or prof.get("name") or "")
                    if _normalize_player_slug(pn) == gk_target_norm:
                        matched_gk = prof
                        break
            elif len(gk_profiles) == 1:
                matched_gk = gk_profiles[0]
            if matched_gk is not None:
                resolved_player = str(matched_gk.get("player") or matched_gk.get("player_name") or matched_gk.get("name") or "")
                starter_confirmed = bool(matched_gk.get("starter_confirmed", True))
                player_role = str(matched_gk.get("role") or "GK").strip().upper()
                player_status = str(matched_gk.get("status") or "").strip().upper()
                if player_status in _UNAVAILABLE_STATUSES:
                    starter_confirmed = False
                    offer_status = "NO_DISPONIBLE"
                if not starter_confirmed:
                    xi_mult = 1.60
                break
        if not resolved_player and raw_p_name:
            resolved_player = str(raw_p_name).strip()
    else:
        xi_mult = 0.65

    param_impact = 0.35 * param_se * (0.45 + 0.55 * math.exp(-0.50 * (max(0.0, z_buffer) ** 2)))
    total_half_width = min(0.28, 1.96 * mc_se + param_impact + 0.25 * xi_unc * xi_mult)

    raw_team_expected_shots: Optional[float] = None
    effective_team_shots: Optional[float] = None
    if cat_id in ("11", "14", "18", "21"):
        raw_team_expected_shots = round(float(home.expected_shots), 4)
        effective_team_shots = sim_bundle.get("effective_shots_home")
    elif cat_id in ("12", "15", "19", "22"):
        raw_team_expected_shots = round(float(away.expected_shots), 4)
        effective_team_shots = sim_bundle.get("effective_shots_away")

    gk_side: Optional[str] = None
    own_ppda: Optional[float] = None
    own_possession_share: Optional[float] = None
    own_field_tilt: Optional[float] = None
    rival_effective_shots: Optional[float] = None
    rival_field_tilt: Optional[float] = None
    rival_expected_sot: Optional[float] = None
    rival_block_rate: Optional[float] = None
    gk_idle_dominant_trap: bool = False
    if cat_id == "25" and resolved_side in ("home", "away"):
        gk_side = resolved_side
        own_team = home if resolved_side == "home" else away
        rival_team = away if resolved_side == "home" else home
        rival_block_rate = round(float(getattr(rival_team, "opponent_block_rate", 0.0) or 0.0), 4)
        own_ppda = round(float(own_team.ppda), 4) if getattr(own_team, "ppda", None) is not None else None
        own_possession_share = (
            round(float(own_team.possession_share), 4)
            if getattr(own_team, "possession_share", None) is not None
            else None
        )
        own_field_tilt = (
            round(float(own_team.field_tilt), 4)
            if getattr(own_team, "field_tilt", None) is not None
            else None
        )
        rival_effective_shots = sim_bundle.get("effective_shots_away" if resolved_side == "home" else "effective_shots_home")
        rival_field_tilt = round(float(getattr(rival_team, "field_tilt", 0.50) or 0.50), 4)
        base_r_shots = float(
            rival_effective_shots
            if rival_effective_shots is not None
            else compute_effective_team_shots(rival_team, opponent=own_team)
        )
        eff_r_sot_rate = min(
            0.80,
            max(0.05, float(rival_team.sot_accuracy_rate) * (1.0 - 0.32 * max(0.0, float(rival_team.opponent_block_rate) - 0.25))),
        )
        if rival_field_tilt <= 0.45 and (
            (own_ppda is not None and own_ppda <= 10.5)
            or (own_possession_share is not None and own_possession_share >= 0.60)
        ):
            eff_r_sot_rate = max(0.05, eff_r_sot_rate * 0.84)
        rival_expected_sot = round(base_r_shots * eff_r_sot_rate, 3)
        own_dominant = (
            (own_ppda is not None and own_ppda <= 10.5)
            or (own_possession_share is not None and own_possession_share >= 0.58)
            or (own_field_tilt is not None and own_field_tilt >= 0.58)
        )
        rival_suppressed = (
            base_r_shots <= 12.2
            or rival_field_tilt <= 0.44
            or rival_expected_sot <= 3.60
        )
        gk_idle_dominant_trap = bool(
            direction == "over"
            and lv >= 1.5
            and own_dominant
            and rival_suppressed
        )

    offer_key = str(offer.get("selection_key") or "")
    return {
        "selection_key": offer_key,
        "category_id": cat_id,
        "market_title": offer.get("market_title", offer_key),
        "direction": direction,
        "line": line,
        "target": offer.get("target", ""),
        "resolved_player": resolved_player,
        "raw_team_expected_shots": raw_team_expected_shots,
        "effective_team_shots": effective_team_shots,
        "gk_side": gk_side,
        "own_ppda": own_ppda,
        "own_possession_share": own_possession_share,
        "own_field_tilt": own_field_tilt,
        "rival_effective_shots": rival_effective_shots,
        "rival_field_tilt": rival_field_tilt,
        "rival_expected_sot": rival_expected_sot,
        "rival_block_rate": rival_block_rate,
        "gk_idle_dominant_trap": gk_idle_dominant_trap,
        "starter_confirmed": starter_confirmed,
        "player_role": player_role,
        "player_status": player_status,
        "dnp_rule_verified": bool(offer.get("dnp_rule_verified", False)),
        "is_pk_or_fk_taker": is_pk_or_fk,
        "poacher_isolation_risk": poacher_isolation_risk,
        "status": offer_status,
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
        "n_sims": n,
        "hit_vector": hit_vector,
        "hit_mask": hit_mask,
        "half_win_mask": half_win_mask,
    }
