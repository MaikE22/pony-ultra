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
from .team_aliases import _TRANSLIT_MAP, expand_team_alias_tokens, fold_identifier

_CLAUSE_SPLIT_RE = re.compile(r"[+;\n|]+")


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


def _resolve_simulated_player_key(raw_name: str, available_players: List[str]) -> Optional[str]:
    """
    Robust player name resolution for simulation lookup.
    Matches exact, Nordic/Polish/German transliterated fold_identifier slugs,
    and unique token/surname subsets. Returns canonical key from available_players or None.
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


_CENTRAL_STRIKER_ROLES = {
    "ST", "CF", "STRIKER", "9", "FORWARD", "FW", "DELANTERO", "POACHER", "CENTRODELANTERO"
}
_PERIMETER_CREATOR_ROLES = {
    "AM", "W", "WINGER", "LW", "RW", "CAM", "CM", "SS", "10", "MEDIAPUNTA", "EXTREMO", "INTERIOR"
}
_DEFENSIVE_OR_GK_ROLES = {
    "GK", "CB", "FB", "DM", "LB", "RB", "WB", "LWB", "RWB", "PORTERO", "ARQUERO"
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
        names_list = [str(p.get("player") or "") for p in team_obj.player_profiles if isinstance(p, dict) and p.get("player")]
        pen_entry = sp.get(f"{side}_pen_taker")
        if isinstance(pen_entry, dict) and pen_entry.get("player"):
            matched_k = _resolve_simulated_player_key(str(pen_entry["player"]), names_list)
            unverified = (
                pen_entry.get("verified_with_costarters") is False
                or str(pen_entry.get("epistemic_tag", "")).strip().upper() == "AMBIGUOUS"
            )
            for p in team_obj.player_profiles:
                if not isinstance(p, dict):
                    continue
                if matched_k and p.get("player") == matched_k:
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
                            f"Set-piece audit ({side}): '{p.get('player')}' -> penalty_taker=False (not in verified {side}_pen_taker)"
                        )
                    elif "penalty_taker" not in p and "is_pk_taker" not in p:
                        p["penalty_taker"] = False

        fk_entry = sp.get(f"{side}_fk_taker")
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
    rest_days: Optional[float] = None
    matches_21d: Optional[int] = None
    ppda: Optional[float] = None
    field_tilt: Optional[float] = None
    set_piece_xg_share: Optional[float] = None
    gk_save_rate: Optional[float] = None
    wide_funnel_attack: bool = False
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
            if entry.get("shots_per90") is not None and entry.get("share") is None:
                entry["share"] = max(0.02, float(entry["shots_per90"]) / max(8.0, float(self.expected_shots)))
            if entry.get("sot_per90") is not None and entry.get("sot_rate") is None and float(entry.get("shots_per90") or 0.0) > 0:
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
    _generic_toks = {"WOMEN", "FEMENINO", "FEMININE", "FEMININO", "LADIES", "FEMMINILE", "FRAUEN", "FEMENIL", "CLUB", "UNITED"}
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
    applied_corner_funnel = False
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

            if not applied_corner_funnel and _is_corner_funnel:
                old_ch, old_ca = home.expected_corners, away.expected_corners
                if _w_owner in ("home", ""):
                    home.expected_corners = round(home.expected_corners * 1.03, 3)
                    home.expected_throw_ins = round(home.expected_throw_ins * 1.025, 3)
                    home.wide_funnel_attack = True
                if _w_owner in ("away", ""):
                    away.expected_corners = round(away.expected_corners * 1.03, 3)
                    away.expected_throw_ins = round(away.expected_throw_ins * 1.025, 3)
                    away.wide_funnel_attack = True
                applied_corner_funnel = True
                modulations.append(
                    f"Graph node '{n.get('node_id')}' -> corners boost ({old_ch},{old_ca}) -> ({home.expected_corners},{away.expected_corners}) [wide_funnel={_w_owner or 'both'}]"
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
        has_fatigue_signal = any(
            w in comb_u for w in ("FATIG", "CALEND", "REST", "DESCANSO", "21D", "ROTAC", "MULTICOMP", "FRAGIL", "VIAJE")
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
            if has_symm_fatigue_kw or (m_h and m_a):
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
            corner_atten = 0.88 if is_3cbs else 0.94
            if def_owner == "home" and not applied_def_collapse_home:
                old_ba = away.opponent_block_rate
                old_sa = away.sot_accuracy_rate
                old_ga = away.expected_goals
                old_ca = away.expected_corners
                away.opponent_block_rate = max(0.18, round(away.opponent_block_rate - 0.04, 4))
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
                old_bh = home.opponent_block_rate
                old_sh_acc = home.sot_accuracy_rate
                old_gh = home.expected_goals
                old_ch = home.expected_corners
                home.opponent_block_rate = max(0.18, round(home.opponent_block_rate - 0.04, 4))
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
        _ref_lenient = bool(
            re.search(r"(?<!\bNO\s)(?<!\bNON\s)(?<!\bSIN\s)\b(?:LENIENT|PERMISIV\w*|BAJO\s+RIGOR|FLUIDO)\b", _ref_space)
        ) or (_ref_card_avg is not None and _ref_card_avg < 4.2)
        _ref_strict_kw = bool(
            re.search(r"(?<!\bNO\s)(?<!\bNON\s)(?<!\bSIN\s)\b(?:RIGOR|FRICTION|ESTRICTO|STRICT|ALTO\s+RIGOR|HIGH\s+CARDS)\b", _ref_space)
        )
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

    # 8. Structured rest_days <= 3 / matches_21d >= 5 congestion fallback (when not symmetric & not already triggered by fatigue node)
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
            team_obj.xi_uncertainty = round(min(0.35, max(float(team_obj.xi_uncertainty), 0.065)), 4)
            if team_obj.xi_uncertainty > old_xi:
                modulations.append(
                    f"TeamParams '{side_lbl}.coach_tenure_matches={team_obj.coach_tenure_matches}' -> {side_lbl}.xi_uncertainty {old_xi}->{team_obj.xi_uncertainty}"
                )
        if getattr(team_obj, "coach_touchline_ban", False):
            old_xi = team_obj.xi_uncertainty
            team_obj.xi_uncertainty = round(min(0.35, max(float(team_obj.xi_uncertainty), 0.060)), 4)
            if team_obj.xi_uncertainty > old_xi:
                modulations.append(
                    f"TeamParams '{side_lbl}.coach_touchline_ban=True' -> {side_lbl}.xi_uncertainty {old_xi}->{team_obj.xi_uncertainty}"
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
        if abs(xg_val - raw_target) >= 0.65 and n <= 8:
            eff_weight = max(xg_blend_weight, 0.75)
            if shrinkage_k is None:
                k = min(k, 1.8)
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
    disc_mult = 0.5 * (home.referee_discipline_multiplier + away.referee_discipline_multiplier)
    foul_mult_h = float(home.referee_foul_multiplier) if home.referee_foul_multiplier is not None else disc_mult
    foul_mult_a = float(away.referee_foul_multiplier) if away.referee_foul_multiplier is not None else disc_mult

    alpha_1 = 0.46
    alpha_2 = 0.54
    k_h1 = max(2.0, home.overdispersion_k * alpha_1)
    k_h2 = max(2.0, home.overdispersion_k * alpha_2)
    k_a1 = max(2.0, away.overdispersion_k * alpha_1)
    k_a2 = max(2.0, away.overdispersion_k * alpha_2)

    # Canonical order-invariant player profile table + isolated deterministic per-player RNGs
    prepared_team_profiles: Dict[str, List[Tuple[str, str, Dict[str, Any], random.Random]]] = {}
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
        prepared_team_profiles[side_tag] = [
            (
                p_nm,
                p_sl,
                p_dict,
                random.Random((seed * 1000003 + zlib.crc32(f"{side_tag}:{p_sl or p_nm}".encode("utf-8"))) & 0x7FFFFFFF),
            )
            for p_sl, p_nm, p_dict in canon_items
        ]

    # Precompute loop-invariant team scalars, Gamma constants & player attributes once before n_sims loop
    r_rand = rng.random
    r_gauss = rng.gauss
    r_binom = rng.binomialvariate
    _exp = math.exp
    _log = math.log
    _log2 = math.log2
    _sg = _GAMMA_SG_MAGICCONST

    gc_tempo = _gamma_consts(10.0)
    gc_card = _gamma_consts(4.5)
    gc_k_h1 = _gamma_consts(k_h1) if 1.0 < k_h1 <= 500.0 else None
    gc_k_h2 = _gamma_consts(k_h2) if 1.0 < k_h2 <= 500.0 else None
    gc_k_a1 = _gamma_consts(k_a1) if 1.0 < k_a1 <= 500.0 else None
    gc_k_a2 = _gamma_consts(k_a2) if 1.0 < k_a2 <= 500.0 else None
    gc_12 = _gamma_consts(12.0)
    gc_20 = _gamma_consts(20.0)
    gc_18 = _gamma_consts(18.0)
    gc_5_5 = _gamma_consts(5.5)
    gc_11_0 = _gamma_consts(11.0)
    inv_12 = 1.0 / 12.0
    inv_20 = 1.0 / 20.0
    inv_18 = 1.0 / 18.0

    h_tvb = home.trailing_volume_boost
    a_tvb = away.trailing_volume_boost
    h_field_tilt = float(getattr(home, "field_tilt", 0.50) or 0.50)
    a_field_tilt = float(getattr(away, "field_tilt", 0.50) or 0.50)
    h_exp_corners = home.expected_corners
    a_exp_corners = away.expected_corners
    h_exp_fouls = home.expected_fouls
    a_exp_fouls = away.expected_fouls
    h_exp_cards = home.expected_cards
    a_exp_cards = away.expected_cards
    h_exp_tackles = home.expected_tackles
    a_exp_tackles = away.expected_tackles
    h_exp_throwins = home.expected_throw_ins
    a_exp_throwins = away.expected_throw_ins
    h_exp_passes = home.expected_passes
    a_exp_passes = away.expected_passes
    inv_h_fouls = 1.0 / max(1.0, h_exp_fouls)
    inv_a_fouls = 1.0 / max(1.0, a_exp_fouls)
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

    # Precompute loop-invariant per-player attributes ONCE before the 5,000-sim loop
    side_precomputed: List[Tuple[str, float, Tuple[str, ...], List[Tuple[Any, ...]], List[float], List[float], List[int], List[int]]] = []
    for side_tag, team_obj, default_sot_p in (
        ("home", home, eff_sot_h),
        ("away", away, eff_sot_a),
    ):
        team_block_r = team_obj.opponent_block_rate
        block_atten = 1.0 - 0.32 * max(0.0, team_block_r - 0.25)
        wide_funnel = bool(getattr(team_obj, "wide_funnel_attack", False))
        xi_unc_ge = team_obj.xi_uncertainty >= 0.055
        high_block = team_block_r >= 0.26
        gk_zero_names: List[str] = []
        active_profs: List[Tuple[Any, ...]] = []
        sot_rates_buf: List[float] = []

        for p_name, _p_slug, p, p_rng in prepared_team_profiles[side_tag]:
            p_role = str(p.get("role") or "").strip().upper()
            raw_share_num = float(p.get("share", 0.0) or 0.0)
            if p_role == "GK" and raw_share_num <= 0.0:
                gk_zero_names.append(p_name)
                continue
            p_shots_p90 = float(p.get("shots_per90", 0.0) or 0.0)
            raw_share_val = p.get("share")
            base_share = min(0.60, max(0.01, float(raw_share_val if raw_share_val is not None else 0.18)))
            role_sot_mult = 1.0
            if p_role in ("DM", "CB", "FB", "GK") and p_shots_p90 < 1.8:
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
            p_status = str(p.get("status") or "").strip().upper()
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
                mode = 0
                g_c = gc_5_5 if poacher_isolated else gc_18
                g_beta = 1.0 / (5.5 if poacher_isolated else 18.0)
                min_f = min(1.0, max(0.35, exp_mins / 90.0))
                n1, t1 = base_share_norm * min_f, base_share_trail * min_f
                n2, t2 = 0.0, 0.0
            elif is_projected_starter and exp_mins >= 55.0:
                mode = 1
                g_c = gc_11_0
                g_beta = 1.0 / 11.0
                cameo_f = min(0.50, max(0.30, exp_mins / 180.0))
                proj_f = min(0.95, max(0.45, exp_mins / 90.0))
                n1, t1 = base_share_norm * cameo_f, base_share_trail * cameo_f
                n2, t2 = base_share_norm * proj_f, base_share_trail * proj_f
            else:
                mode = 2
                g_c = (0.0, 0.0, 0.0, 0.0)
                g_beta = 0.0
                bench_f = min(0.55, max(0.20, exp_mins / 90.0))
                n1, t1 = base_share_norm * bench_f, base_share_trail * bench_f
                n2, t2 = base_share_norm, base_share_trail

            raw_sot_val = p.get("sot_rate")
            raw_p_sot = float(raw_sot_val if raw_sot_val is not None else default_sot_p)
            p_sot_rate = min(0.75, max(0.10, raw_p_sot * block_atten * role_sot_mult))
            sot_rates_buf.append(p_sot_rate)
            active_profs.append(
                (
                    p_name,
                    mode,
                    n1,
                    t1,
                    n2,
                    t2,
                    g_c[0],
                    g_c[1],
                    g_c[2],
                    g_c[3],
                    g_beta,
                    p_sot_rate,
                    p_rng.random,
                    p_rng.binomialvariate,
                )
            )
        m_len = len(active_profs)
        side_precomputed.append(
            (
                side_tag,
                default_sot_p,
                tuple(gk_zero_names),
                active_profs,
                sot_rates_buf,
                [0.0] * m_len,
                [0] * m_len,
                [0] * m_len,
            )
        )

    script_counts: Dict[str, int] = {
        "0_0_DEADLOCK_SIEGE": 0,
        "BALANCED_1_1_FRICTION": 0,
        "HIGH_EVENT_DRAW_TRANSITION": 0,
        "EARLY_BREAKTHROUGH_OPEN": 0,
        "BLOWOUT_MERCY_THROTTLE": 0,
    }

    records_append = records.append
    for sim_idx in range(n_sims):
        # Shared tempo/state factor (Sistema H4/I5)
        tempo = _fast_gamma(gc_tempo[0], gc_tempo[1], gc_tempo[2], gc_tempo[3], 0.1, r_rand)
        pace_shift = 1.0 + pace_correlation * (tempo - 1.0)

        # --- PHASE 1 (0-45') ---
        m_sh_1 = eff_shots_home * alpha_1 * pace_shift
        if m_sh_1 <= 0.0:
            shots_h_1 = 0
        elif gc_k_h1 is not None:
            shots_h_1 = _fast_poisson(_fast_gamma(gc_k_h1[0], gc_k_h1[1], gc_k_h1[2], gc_k_h1[3], m_sh_1 / k_h1, r_rand), r_rand, r_gauss)
        else:
            shots_h_1 = _sample_neg_binomial(m_sh_1, k_h1, rng)

        m_sa_1 = eff_shots_away * alpha_1 * pace_shift
        if m_sa_1 <= 0.0:
            shots_a_1 = 0
        elif gc_k_a1 is not None:
            shots_a_1 = _fast_poisson(_fast_gamma(gc_k_a1[0], gc_k_a1[1], gc_k_a1[2], gc_k_a1[3], m_sa_1 / k_a1, r_rand), r_rand, r_gauss)
        else:
            shots_a_1 = _sample_neg_binomial(m_sa_1, k_a1, rng)

        sot_h_1 = _fast_binom_const(shots_h_1, eff_sot_h, c_eff_sot_h, gt_eff_sot_h, r_rand, r_binom)
        sot_a_1 = _fast_binom_const(shots_a_1, eff_sot_a, c_eff_sot_a, gt_eff_sot_a, r_rand, r_binom)
        goals_h_1 = _fast_binom_const(sot_h_1, p_goal_given_sot_home, c_pgoal_h, gt_pgoal_h, r_rand, r_binom)
        goals_a_1 = _fast_binom_const(sot_a_1, p_goal_given_sot_away, c_pgoal_a, gt_pgoal_a, r_rand, r_binom)

        # --- 5-SCRIPT HALFTIME GAME-STATE TRANSITION KERNEL (Sistema H3 + inst_08 + inst_10) ---
        diff_1 = goals_h_1 - goals_a_1
        tot_1 = goals_h_1 + goals_a_1
        eff_sot_h_2 = eff_sot_h
        eff_sot_a_2 = eff_sot_a

        abs_diff_1 = diff_1 if diff_1 >= 0 else -diff_1
        if abs_diff_1 >= 3:
            script_name = "BLOWOUT_MERCY_THROTTLE"
            if diff_1 >= 3:
                state_vol_h = 0.76 * 0.985
                state_vol_a = 0.95 * 0.985
                eff_sot_h_2 = min(0.80, eff_sot_h * 1.14)
                eff_sot_a_2 = max(0.05, eff_sot_a * 0.94)
            else:
                state_vol_a = 0.76 * 0.985
                state_vol_h = 0.95 * 0.985
                eff_sot_a_2 = min(0.80, eff_sot_a * 1.14)
                eff_sot_h_2 = max(0.05, eff_sot_h * 0.94)
        elif abs_diff_1 == 1 or abs_diff_1 == 2:
            script_name = "EARLY_BREAKTHROUGH_OPEN"
            if diff_1 > 0:
                state_vol_a = a_tvb * 0.985
                state_vol_h = (0.90 if diff_1 >= 2 else 0.97) * 0.985
                eff_sot_h_2 = min(0.80, eff_sot_h * 1.08)
                eff_sot_a_2 = min(0.80, eff_sot_a * 1.03)
            else:
                state_vol_h = h_tvb * 0.985
                state_vol_a = (0.90 if diff_1 <= -2 else 0.97) * 0.985
                eff_sot_a_2 = min(0.80, eff_sot_a * 1.08)
                eff_sot_h_2 = min(0.80, eff_sot_h * 1.03)
        elif tot_1 >= 4:
            script_name = "HIGH_EVENT_DRAW_TRANSITION"
            state_vol_h = 1.03 * 0.985
            state_vol_a = 1.03 * 0.985
            eff_sot_h_2 = min(0.80, eff_sot_h * 1.05)
            eff_sot_a_2 = min(0.80, eff_sot_a * 1.05)
        elif tot_1 >= 2:
            script_name = "BALANCED_1_1_FRICTION"
            state_vol_h = 0.985
            state_vol_a = 0.985
        else:
            script_name = "0_0_DEADLOCK_SIEGE"
            state_vol_h = 0.985
            state_vol_a = 0.985
        script_counts[script_name] += 1

        # --- PHASE 2 (45-90') ---
        m_sh_2 = eff_shots_home * alpha_2 * pace_shift * state_vol_h
        if m_sh_2 <= 0.0:
            shots_h_2 = 0
        elif gc_k_h2 is not None:
            shots_h_2 = _fast_poisson(_fast_gamma(gc_k_h2[0], gc_k_h2[1], gc_k_h2[2], gc_k_h2[3], m_sh_2 / k_h2, r_rand), r_rand, r_gauss)
        else:
            shots_h_2 = _sample_neg_binomial(m_sh_2, k_h2, rng)

        m_sa_2 = eff_shots_away * alpha_2 * pace_shift * state_vol_a
        if m_sa_2 <= 0.0:
            shots_a_2 = 0
        elif gc_k_a2 is not None:
            shots_a_2 = _fast_poisson(_fast_gamma(gc_k_a2[0], gc_k_a2[1], gc_k_a2[2], gc_k_a2[3], m_sa_2 / k_a2, r_rand), r_rand, r_gauss)
        else:
            shots_a_2 = _sample_neg_binomial(m_sa_2, k_a2, rng)

        sot_h_2 = _fast_binom(shots_h_2, eff_sot_h_2, r_rand, r_binom)
        sot_a_2 = _fast_binom(shots_a_2, eff_sot_a_2, r_rand, r_binom)
        goals_h_2 = _fast_binom_const(sot_h_2, p_goal_given_sot_home, c_pgoal_h, gt_pgoal_h, r_rand, r_binom)
        goals_a_2 = _fast_binom_const(sot_a_2, p_goal_given_sot_away, c_pgoal_a, gt_pgoal_a, r_rand, r_binom)

        shots_h = shots_h_1 + shots_h_2
        shots_a = shots_a_1 + shots_a_2
        sot_h = sot_h_1 + sot_h_2
        sot_a = sot_a_1 + sot_a_2
        goals_h = goals_h_1 + goals_h_2
        goals_a = goals_a_1 + goals_a_2

        # 3. Balanced Dixon-Coles low-score dependence coupling (preserves both home & away marginal goal means)
        if goals_h <= 1 and goals_a <= 1 and dixon_coles_rho != 0.0:
            tau = dixon_coles_tau(goals_h, goals_a, lam_goals_h, lam_goals_a, dixon_coles_rho)
            if dixon_coles_rho < 0.0 and (goals_h + goals_a == 1) and tau < 1.0 and r_rand() < min(0.90, 1.0 - tau):
                if r_rand() < 0.50:
                    goals_h, goals_a = 0, 0
                else:
                    goals_h, goals_a = 1, 1
            elif dixon_coles_rho > 0.0 and (goals_h == goals_a) and tau < 1.0 and r_rand() < min(0.90, 1.0 - tau):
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
        saves_h = max(0, sot_a - goals_a)
        saves_a = max(0, sot_h - goals_h)

        # 5. Corners & Goal Kicks (physically coupled via off-target/blocked shots + Gamma-Poisson overdispersion)
        off_target_h = max(0, shots_h - sot_h)
        off_target_a = max(0, shots_a - sot_a)
        shot_corners_h = _fast_binom_const(off_target_h, defl_rate_h, c_defl_h, gt_defl_h, r_rand, r_binom)
        shot_corners_a = _fast_binom_const(off_target_a, defl_rate_a, c_defl_a, gt_defl_a, r_rand, r_binom)

        corner_state_mult_h = h_tvb if (goals_h < goals_a or diff_1 < 0) else (0.92 if goals_h >= goals_a + 2 else 1.0)
        corner_state_mult_a = a_tvb if (goals_a < goals_h or diff_1 > 0) else (0.92 if goals_a >= goals_h + 2 else 1.0)

        corner_base_h = max(0.5, (h_exp_corners * corner_state_mult_h) - corner_sub_h)
        corner_base_a = max(0.5, (a_exp_corners * corner_state_mult_a) - corner_sub_a)
        corners_h = _fast_poisson(_fast_gamma(12.0, gc_12[1], gc_12[2], gc_12[3], corner_base_h * inv_12, r_rand), r_rand, r_gauss) + shot_corners_h
        corners_a = _fast_poisson(_fast_gamma(12.0, gc_12[1], gc_12[2], gc_12[3], corner_base_a * inv_12, r_rand), r_rand, r_gauss) + shot_corners_a

        missed_clear_h = max(0, off_target_h - shot_corners_h)
        missed_clear_a = max(0, off_target_a - shot_corners_a)
        gk_state_h = 1.05 if diff_1 >= 1 else (0.95 if diff_1 < 0 else 1.0)
        gk_state_a = 1.05 if diff_1 <= -1 else (0.95 if diff_1 > 0 else 1.0)
        gkicks_h = _fast_poisson(_fast_gamma(12.0, gc_12[1], gc_12[2], gc_12[3], gk_base_h * gk_state_h * inv_12, r_rand), r_rand, r_gauss) + _fast_binom_const(missed_clear_a, p_gk_given_miss, c_pgk_miss, gt_pgk_miss, r_rand, r_binom)
        gkicks_a = _fast_poisson(_fast_gamma(12.0, gc_12[1], gc_12[2], gc_12[3], gk_base_a * gk_state_a * inv_12, r_rand), r_rand, r_gauss) + _fast_binom_const(missed_clear_h, p_gk_given_miss, c_pgk_miss, gt_pgk_miss, r_rand, r_binom)

        # 6. Fouls & Cards (damped tempo + asymmetric leading/trailing card modulation + Gamma-Poisson, inst_09)
        foul_pace = (1.0 + 0.28 * (tempo - 1.0)) * (1.03 if abs_diff_1 <= 1 else 0.96)
        foul_state_h = 0.88 if (goals_h - goals_a >= 2 or diff_1 >= 2) else (1.06 if (goals_a - goals_h >= 2 or diff_1 <= -2) else 1.0)
        foul_state_a = 0.88 if (goals_a - goals_h >= 2 or diff_1 <= -2) else (1.06 if (goals_h - goals_a >= 2 or diff_1 >= 2) else 1.0)
        mf_h = h_exp_fouls * foul_pace * foul_mult_h * foul_state_h
        mf_a = a_exp_fouls * foul_pace * foul_mult_a * foul_state_a
        fouls_h = _fast_poisson(_fast_gamma(20.0, gc_20[1], gc_20[2], gc_20[3], mf_h * inv_20, r_rand), r_rand, r_gauss) if mf_h > 0.0 else 0
        fouls_a = _fast_poisson(_fast_gamma(20.0, gc_20[1], gc_20[2], gc_20[3], mf_a * inv_20, r_rand), r_rand, r_gauss) if mf_a > 0.0 else 0
        card_disp = _fast_gamma(4.5, gc_card[1], gc_card[2], gc_card[3], 1.0 / 4.5, r_rand)
        if script_name == "BLOWOUT_MERCY_THROTTLE":
            if goals_h - goals_a >= 2:
                card_state_h, card_state_a = 0.72, 1.08
            elif goals_a - goals_h >= 2:
                card_state_h, card_state_a = 1.08, 0.72
            else:
                card_state_h = card_state_a = 0.85
        elif goals_h - goals_a >= 2 or diff_1 >= 2:
            card_state_h, card_state_a = 0.76, 1.12
        elif goals_a - goals_h >= 2 or diff_1 <= -2:
            card_state_h, card_state_a = 1.12, 0.76
        elif abs(goals_h - goals_a) <= 1 and (goals_h + goals_a) >= 2:
            card_state_h = card_state_a = 1.06
        else:
            card_state_h = card_state_a = 0.98
        p_card_h = min(0.48, max(0.02, (h_exp_cards * card_state_h * card_disp) * inv_h_fouls))
        p_card_a = min(0.48, max(0.02, (a_exp_cards * card_state_a * card_disp) * inv_a_fouls))
        cards_h = _fast_binom(fouls_h, p_card_h, r_rand, r_binom)
        cards_a = _fast_binom(fouls_a, p_card_a, r_rand, r_binom)

        # 7. Tackles, Throw-ins & Passes (coupled to damped tempo, fouls, rival shot pressure, and game state)
        fouls_total = fouls_h + fouls_a
        tackle_tempo = 1.0 + 0.35 * (tempo - 1.0)
        duel_factor_h = 0.50 * tackle_tempo + 0.25 * (fouls_a * inv_a_fouls) + 0.25 * (shots_a * inv_a_eff_sh)
        duel_factor_a = 0.50 * tackle_tempo + 0.25 * (fouls_h * inv_h_fouls) + 0.25 * (shots_h * inv_h_eff_sh)
        mt_h = h_exp_tackles * (0.45 + 0.55 * duel_factor_h)
        mt_a = a_exp_tackles * (0.45 + 0.55 * duel_factor_a)
        tackles_h = _fast_poisson(_fast_gamma(18.0, gc_18[1], gc_18[2], gc_18[3], mt_h * inv_18, r_rand), r_rand, r_gauss) if mt_h > 0.0 else 0
        tackles_a = _fast_poisson(_fast_gamma(18.0, gc_18[1], gc_18[2], gc_18[3], mt_a * inv_18, r_rand), r_rand, r_gauss) if mt_a > 0.0 else 0
        tackles_total = tackles_h + tackles_a

        lat_factor = max(0.75, min(1.30, 1.0 + 0.18 * (tempo - 1.0) + 0.10 * (tackles_total * inv_tackles_total - 1.0)))
        mth_h = h_exp_throwins * lat_factor
        mth_a = a_exp_throwins * lat_factor
        throwins_h = _fast_poisson(_fast_gamma(18.0, gc_18[1], gc_18[2], gc_18[3], mth_h * inv_18, r_rand), r_rand, r_gauss) if mth_h > 0.0 else 0
        throwins_a = _fast_poisson(_fast_gamma(18.0, gc_18[1], gc_18[2], gc_18[3], mth_a * inv_18, r_rand), r_rand, r_gauss) if mth_a > 0.0 else 0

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
        pass_state_h = trail_pass_h if diff_1 < 0 else (0.91 if diff_1 >= 1 else 1.0)
        pass_state_a = trail_pass_a if diff_1 > 0 else (0.91 if diff_1 <= -1 else 1.0)
        mu_pass_h = h_exp_passes * bip_factor * pass_state_h
        mu_pass_a = a_exp_passes * bip_factor * pass_state_a
        sig_pass_h = max(48.0, 0.138 * mu_pass_h)
        sig_pass_a = max(48.0, 0.138 * mu_pass_a)
        passes_h = max(80, int(round(r_gauss(mu_pass_h, sig_pass_h))))
        passes_a = max(80, int(round(r_gauss(mu_pass_a, sig_pass_a))))

        # 8. Order-invariant player-level shots & SOT conditioned symmetrically on team totals
        player_stats: Dict[str, Tuple[int, int]] = {}
        for side_tag, default_sot_p, gk_zeros, active_profs, sot_rates_buf, eff_shares, p_shots, p_sots in side_precomputed:
            for gk_nm in gk_zeros:
                player_stats[gk_nm] = (0, 0)
            m_cnt = len(active_profs)
            if m_cnt == 0:
                continue
            if side_tag == "home":
                team_shots = shots_h
                team_sot = sot_h
                team_trailing = diff_1 < 0
            else:
                team_shots = shots_a
                team_sot = sot_a
                team_trailing = diff_1 > 0

            sum_eff_shares = 0.0
            for idx_p, tup in enumerate(active_profs):
                _pn, mode, n1, t1, n2, t2, g_alpha, g_ainv, g_bbb, g_ccc, g_beta, _psr, p_rand, _p_binom = tup
                if mode == 0:
                    while True:
                        u1 = p_rand()
                        if not 1e-7 < u1 < 0.9999999:
                            continue
                        u2 = 1.0 - p_rand()
                        v = _log(u1 / (1.0 - u1)) / g_ainv
                        x = g_alpha * _exp(v)
                        z = u1 * u1 * u2
                        r_g = g_bbb + g_ccc * v - x
                        if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                            share_disp = x * g_beta
                            break
                    base_v = t1 if team_trailing else n1
                    eff_sh = base_v * share_disp
                    if eff_sh > 0.70:
                        eff_sh = 0.70
                elif mode == 1:
                    u_rot = p_rand()
                    if u_rot < 0.10:
                        eff_sh = t1 if team_trailing else n1
                    else:
                        while True:
                            u1 = p_rand()
                            if not 1e-7 < u1 < 0.9999999:
                                continue
                            u2 = 1.0 - p_rand()
                            v = _log(u1 / (1.0 - u1)) / g_ainv
                            x = g_alpha * _exp(v)
                            z = u1 * u1 * u2
                            r_g = g_bbb + g_ccc * v - x
                            if r_g + _sg - 4.5 * z >= 0.0 or r_g >= _log(z):
                                share_disp = x * g_beta
                                break
                        base_v = t2 if team_trailing else n2
                        eff_sh = base_v * share_disp
                        if eff_sh > 0.70:
                            eff_sh = 0.70
                else:
                    u_rot = p_rand()
                    if u_rot < 0.25:
                        eff_sh = 0.0
                    elif u_rot < 0.80:
                        eff_sh = t1 if team_trailing else n1
                    else:
                        eff_sh = t2 if team_trailing else n2
                eff_shares[idx_p] = eff_sh
                if eff_sh > 0.0:
                    sum_eff_shares += eff_sh

            if sum_eff_shares > 0.92:
                scale_sh = 0.92 / sum_eff_shares
                for idx_p in range(m_cnt):
                    eff_shares[idx_p] *= scale_sh

            total_p_shots = 0
            if team_shots > 0:
                for idx_p in range(m_cnt):
                    eff_sh = eff_shares[idx_p]
                    if eff_sh <= 0.0:
                        p_shots[idx_p] = 0
                    elif eff_sh >= 1.0:
                        p_shots[idx_p] = team_shots
                        total_p_shots += team_shots
                    else:
                        tup = active_profs[idx_p]
                        p_rand = tup[12]
                        if team_shots == 1:
                            sh_val = 1 if p_rand() < eff_sh else 0
                        elif eff_sh <= 0.5 and team_shots * eff_sh < 10.0:
                            c_b = _log2(1.0 - eff_sh)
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
                            sh_val = tup[13](team_shots, eff_sh)
                        p_shots[idx_p] = sh_val
                        total_p_shots += sh_val
            else:
                for idx_p in range(m_cnt):
                    p_shots[idx_p] = 0

            # Enforce sum(player_shots) <= team_shots proportionally via Hamilton largest-remainder + sim_idx rotation (zero alphabetical bias)
            if total_p_shots > team_shots and total_p_shots > 0:
                excess = total_p_shots - team_shots
                exact_cuts = [(sh * excess) / total_p_shots for sh in p_shots]
                floor_cuts = [min(sh, int(ex)) for sh, ex in zip(p_shots, exact_cuts)]
                rem_excess = excess
                for idx_e, fc in enumerate(floor_cuts):
                    p_shots[idx_e] -= fc
                    rem_excess -= fc
                if rem_excess == 1:
                    best_i = -1
                    best_key = (1.0, m_cnt)
                    for i in range(m_cnt):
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
                        for i in range(m_cnt)
                        if p_shots[i] > 0
                    ]
                    cands.sort()
                    for _, _, i in cands[:rem_excess]:
                        p_shots[i] -= 1
                total_p_shots = team_shots

            if team_sot > 0 and total_p_shots > 0:
                p_shot_sot_exp = 0.0
                for idx_p in range(m_cnt):
                    sh_val = p_shots[idx_p]
                    if sh_val > 0:
                        p_shot_sot_exp += sh_val * sot_rates_buf[idx_p]
                expected_p_sot_cond = p_shot_sot_exp + max(0, team_shots - total_p_shots) * default_sot_p
                cond_sot_scale = min(2.25, max(0.0, team_sot / expected_p_sot_cond)) if expected_p_sot_cond > 1e-6 else 0.0
                total_p_sot = 0
                if cond_sot_scale > 0.0:
                    for idx_p in range(m_cnt):
                        sh_val = p_shots[idx_p]
                        if sh_val <= 0:
                            p_sots[idx_p] = 0
                        else:
                            tup = active_profs[idx_p]
                            p_s = sot_rates_buf[idx_p] * cond_sot_scale
                            if p_s > 0.98:
                                p_s = 0.98
                            p_rand = tup[12]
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
                                sot_val = tup[13](sh_val, p_s)
                            p_sots[idx_p] = sot_val
                            total_p_sot += sot_val

                    # Enforce sum(player_sot) <= team_sot via Hamilton largest-remainder + sim_idx rotation (zero alphabetical bias)
                    if total_p_sot > team_sot and total_p_sot > 0:
                        excess_s = total_p_sot - team_sot
                        exact_cuts_s = [(st * excess_s) / total_p_sot for st in p_sots]
                        floor_cuts_s = [min(st, int(ex)) for st, ex in zip(p_sots, exact_cuts_s)]
                        rem_excess_s = excess_s
                        for idx_e, fc in enumerate(floor_cuts_s):
                            p_sots[idx_e] -= fc
                            rem_excess_s -= fc
                        if rem_excess_s == 1:
                            best_i = -1
                            best_key = (1.0, m_cnt)
                            for i in range(m_cnt):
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
                                for i in range(m_cnt)
                                if p_sots[i] > 0
                            ]
                            cands_s.sort()
                            for _, _, i in cands_s[:rem_excess_s]:
                                p_sots[i] -= 1
                else:
                    for idx_p in range(m_cnt):
                        p_sots[idx_p] = 0
            else:
                for idx_p in range(m_cnt):
                    p_sots[idx_p] = 0

            for idx_p in range(m_cnt):
                sh_val = p_shots[idx_p]
                sot_val = p_sots[idx_p]
                player_stats[active_profs[idx_p][0]] = (sh_val, sot_val if sot_val <= sh_val else sh_val)

        records_append(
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
                "script": script_name,
                "players": player_stats,
            }
        )

    invariants_ok, invariant_errors = verify_simulation_invariants(records)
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
        "script_distribution": {k: round(v / max(1, n_sims), 4) for k, v in script_counts.items()},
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


def _resolve_offer_side(offer: Dict[str, Any], home: TeamParams, away: TeamParams) -> str:
    """
    Resolves whether an offer targets 'home', 'away', or 'total' across explicit tags
    ('home'/'away'/'local'/'visitante'/'1'/'2'), player profiles (e.g., Cat 25 GK saves
    with target='player' and player_name='Caoimhín Kelleher'), or ES/EN team alias tokens.
    """
    target = str(offer.get("target", "") or "").strip().lower()
    if target in ("home", "local", "1"):
        return "home"
    if target in ("away", "visitante", "2"):
        return "away"
    raw_player = str(offer.get("player_name") or "").strip()
    if target in ("total", "both", "ambos") and not raw_player:
        return "total"

    cand_player = raw_player or (
        str(offer.get("target", "")).strip()
        if target not in ("", "player", "total", "match", "both", "ambos")
        else ""
    )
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

    haystack = " ".join(
        [
            str(offer.get("target") or ""),
            str(offer.get("selection_key") or ""),
            str(offer.get("market_title") or offer.get("market_key") or ""),
        ]
    )
    hay_norm = f" {_normalize_player_slug(haystack).upper()} "
    h_tokens_raw = expand_team_alias_tokens(home.name) if home.name else []
    a_tokens_raw = expand_team_alias_tokens(away.name) if away.name else []
    shared_tokens = set(h_tokens_raw) & set(a_tokens_raw)
    h_tokens = sorted([t for t in h_tokens_raw if t not in shared_tokens], key=len, reverse=True)
    a_tokens = sorted([t for t in a_tokens_raw if t not in shared_tokens], key=len, reverse=True)
    h_hit = any(t in hay_norm and _word_boundary_pattern(t).search(hay_norm) for t in h_tokens)
    a_hit = any(t in hay_norm and _word_boundary_pattern(t).search(hay_norm) for t in a_tokens)
    if h_hit and not a_hit:
        return "home"
    if a_hit and not h_hit:
        return "away"
    if h_hit and a_hit:
        return "ambiguous"
    if shared_tokens and any(t in hay_norm and _word_boundary_pattern(t).search(hay_norm) for t in shared_tokens):
        return "ambiguous"

    skey_title = " ".join(
        [
            str(offer.get("selection_key") or ""),
            str(offer.get("market_title") or offer.get("market_key") or ""),
        ]
    )
    comb_u = f" {_normalize_player_slug(skey_title).upper()} "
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


try:
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None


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
) -> Any:
    np_adv_cache = cache_entry["np_adv_cache"]
    cached = np_adv_cache.get(stress_sig)
    if cached is not None:
        return cached
    np_cols = cache_entry["np_cols"]
    n = cache_entry["len"]
    t = np_cols.get("tempo")
    if t is None:
        t = _np.fromiter((r["tempo"] for r in records), dtype=_np.float64, count=n)
        np_cols["tempo"] = t
    d1 = np_cols.get("_d1")
    if d1 is None:
        d1 = _np.fromiter((r["goals_h_1"] - r["goals_a_1"] for r in records), dtype=_np.int64, count=n)
        np_cols["_d1"] = d1
    gs = np_cols.get("_g1_sum")
    if gs is None:
        gs = _np.fromiter((r["goals_h_1"] + r["goals_a_1"] for r in records), dtype=_np.int64, count=n)
        np_cols["_g1_sum"] = gs

    group, sub, is_h, is_a, ah_gt0 = stress_sig
    if group == 0:
        f = np_cols.get("fouls_total")
        if f is None:
            f = _np.fromiter((r["fouls_total"] for r in records), dtype=_np.float64, count=n)
            np_cols["fouls_total"] = f
        if sub == 0:
            cond_d = (d1 >= 1) if is_h else ((-d1 >= 1) if is_a else (_np.abs(d1) >= 2))
            mask = (t < 0.93) | (f >= 26) | cond_d
        else:
            cond_d = (d1 < 0) if is_h else ((-d1 < 0) if is_a else (d1 == 0))
            mask = ((t > 1.06) & (f <= 20)) | cond_d
    elif group == 1:
        if sub == 0:
            cond_d = (d1 >= 2) if is_h else ((-d1 >= 2) if is_a else (_np.abs(d1) >= 2))
            mask = (t < 0.92) | cond_d
        else:
            cond_d = (d1 < 0) if is_h else ((-d1 < 0) if is_a else (_np.abs(d1) == 1))
            mask = (t > 1.08) | cond_d
    elif group == 2:
        if sub == 0:
            mask = (t < 0.92) | (_np.abs(d1) >= 2)
        else:
            mask = (t > 1.08) | ((_np.abs(d1) <= 1) & (gs >= 1))
    elif group == 3:
        if sub == 0:
            cond_d = (-d1 >= 1) if is_h else ((d1 >= 1) if is_a else (_np.abs(d1) >= 2))
            mask = (t < 0.92) | cond_d
        else:
            cond_d = (-d1 < 0) if is_h else ((d1 < 0) if is_a else (_np.abs(d1) == 1))
            mask = (t > 1.08) | cond_d
    elif group == 4:
        if sub == 0:
            mask = _np.abs(d1) >= 2
        elif sub == 1:
            mask = (d1 == 0) & (t < 0.92)
        elif sub == 2:
            mask = (t < 0.90) | (d1 <= (-2 if ah_gt0 else -1))
        else:
            mask = (t < 0.90) | (d1 >= (2 if ah_gt0 else 1))
    elif group == 5:
        mask = (t > 1.10) | (gs >= 2)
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
        if sub == 0:  # saves/gkicks over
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

    non_push_denom = (n - pushes) if cat_id in ("03", "06") and n > pushes else n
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
            "raw_team_expected_shots": None,
            "effective_team_shots": None,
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

    resolved_side = _resolve_offer_side(offer, home, away)
    raw_p_name = offer.get("player_name") or offer.get("target") or ""
    if str(raw_p_name).strip().lower() in ("home", "away", "local", "visitante", "match"):
        raw_p_name = offer.get("player_name") or ""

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
    elif cat_id in _METRIC_MAP:
        direct_key = _METRIC_MAP[cat_id]
    elif cat_id == "06" and resolved_side not in ("home", "away"):
        side_ambiguous = True

    lv = float(line) if line is not None else 0.0
    player_idx = 0 if cat_id == "17" else 1
    is_home_target = cat_id in ("11", "14", "18", "21", "27", "29", "32", "35", "38") or resolved_side == "home"
    is_away_target = cat_id in ("12", "15", "19", "22", "28", "30", "33", "36", "39") or resolved_side == "away"

    # Pre-resolve Sistema H5 stress rule outside the simulation loop
    if cat_id in ("38", "39", "40"):
        stress_sig = (0, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("07", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "21", "22", "23", "24"):
        stress_sig = (1, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("09", "10", "26", "27", "28", "35", "36", "37"):
        stress_sig = (2, 0 if direction == "over" else 1, False, False, False)
    elif cat_id in ("25", "29", "30", "31"):
        stress_sig = (3, 0 if direction == "over" else 1, is_home_target, is_away_target, False)
    elif cat_id in ("01", "02", "03", "06"):
        if direction in ("x", "draw", "empate"):
            stress_sig = (4, 0, False, False, False)
        elif direction in ("12", "home_or_away", "1_2"):
            stress_sig = (4, 1, False, False, False)
        elif (cat_id in ("01", "02", "03") and direction in ("1", "home", "local", "1x", "home_or_draw", "1_x")) or (cat_id == "06" and resolved_side == "home"):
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
    hit_vector: List[int] = []
    hit_append = hit_vector.append
    chunks: List[int] = []
    chunk = 0
    bit = 1
    hw_chunks: List[int] = []
    hw_chunk = 0
    has_half_win = False

    if _np is not None and cache_entry is not None and (direct_key is None or direct_key in r0):
        np_cols = cache_entry["np_cols"]
        np_adv = _compute_adverse_mask_np(cache_entry, records, stress_sig)
        stress_trials = int(np_adv.sum())
        hw_bool = None

        if direct_key is not None or cat_id in ("17", "24"):
            if direct_key is not None:
                stat_arr = np_cols.get(direct_key)
                if stat_arr is None:
                    stat_arr = _np.fromiter((r[direct_key] for r in records), dtype=_np.float64, count=n)
                    np_cols[direct_key] = stat_arr
            else:
                p_cache_key = (resolved_player_key, player_idx)
                stat_arr = cache_entry["np_player_cols"].get(p_cache_key)
                if stat_arr is None:
                    stat_arr = _np.fromiter(
                        (r["players"].get(resolved_player_key, _ZERO_PAIR)[player_idx] for r in records),
                        dtype=_np.float64,
                        count=n,
                    )
                    cache_entry["np_player_cols"][p_cache_key] = stat_arr

            push_bool = _np.abs(stat_arr - lv) < 1e-9
            pushes = float(push_bool.sum())
            if direction == "over":
                hit_bool = (~push_bool) & (stat_arr > lv)
            elif direction == "under":
                hit_bool = (~push_bool) & (stat_arr < lv)
            else:
                hit_bool = _np.zeros(n, dtype=_np.bool_)
            wins = float(hit_bool.sum())
            stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
        else:
            gh_arr = np_cols.get("goals_h")
            if gh_arr is None:
                gh_arr = _np.fromiter((r["goals_h"] for r in records), dtype=_np.int64, count=n)
                np_cols["goals_h"] = gh_arr
            ga_arr = np_cols.get("goals_a")
            if ga_arr is None:
                ga_arr = _np.fromiter((r["goals_a"] for r in records), dtype=_np.int64, count=n)
                np_cols["goals_a"] = ga_arr
            gd_arr = np_cols.get("goal_diff")
            if gd_arr is None:
                gd_arr = _np.fromiter((r["goal_diff"] for r in records), dtype=_np.float64, count=n)
                np_cols["goal_diff"] = gd_arr

            if cat_id == "01":
                stat_arr = gd_arr
                if direction in ("1", "home", "local"):
                    hit_bool = gh_arr > ga_arr
                elif direction in ("x", "draw", "empate"):
                    hit_bool = gh_arr == ga_arr
                elif direction in ("2", "away", "visitante"):
                    hit_bool = ga_arr > gh_arr
                else:
                    hit_bool = _np.zeros(n, dtype=_np.bool_)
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
                    hit_bool = _np.zeros(n, dtype=_np.bool_)
                wins = float(hit_bool.sum())
                stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
            elif cat_id == "03":
                stat_arr = gd_arr
                push_bool = gh_arr == ga_arr
                pushes = float(push_bool.sum())
                if direction in ("1", "home", "local"):
                    hit_bool = gh_arr > ga_arr
                elif direction in ("2", "away", "visitante"):
                    hit_bool = ga_arr > gh_arr
                else:
                    hit_bool = _np.zeros(n, dtype=_np.bool_)
                wins = float(hit_bool.sum())
                stress_hits = float((hit_bool & np_adv).sum()) if stress_trials else 0.0
            elif cat_id == "04":
                btts_arr = np_cols.get("_btts")
                if btts_arr is None:
                    btts_arr = ((gh_arr >= 1) & (ga_arr >= 1)).astype(_np.float64)
                    np_cols["_btts"] = btts_arr
                stat_arr = btts_arr
                if direction in ("yes", "si", "sí"):
                    hit_bool = btts_arr == 1.0
                elif direction == "no":
                    hit_bool = btts_arr == 0.0
                else:
                    hit_bool = _np.zeros(n, dtype=_np.bool_)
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
                push_exact = _np.abs(adj) < 1e-9
                hw_bool = _np.abs(adj - 0.25) < 1e-9
                hl_bool = _np.abs(adj + 0.25) < 1e-9
                hit_bool = adj > 0.25
                pushes = float(push_exact.sum()) + 0.5 * float(hw_bool.sum() + hl_bool.sum())
                wins = float(hit_bool.sum()) + 0.5 * float(hw_bool.sum())
                stress_hits = (
                    float((hit_bool & np_adv).sum()) + 0.5 * float((hw_bool & np_adv).sum())
                    if stress_trials
                    else 0.0
                )
            else:
                stat_arr = _np.zeros(n, dtype=_np.float64)
                hit_bool = _np.zeros(n, dtype=_np.bool_)

        hit_u8 = hit_bool.astype(_np.uint8)
        hit_vector = hit_u8.tolist()
        hit_mask = int.from_bytes(_np.packbits(hit_u8, bitorder="little").tobytes(), "little")
        half_win_mask = (
            int.from_bytes(_np.packbits(hw_bool.astype(_np.uint8), bitorder="little").tobytes(), "little")
            if (hw_bool is not None and hw_bool.any())
            else 0
        )

        non_push_denom = (n - pushes) if cat_id in ("03", "06") and n > pushes else n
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
                mode_01 = 1 if direction in ("1", "home", "local") else (0 if direction in ("x", "draw", "empate") else (2 if direction in ("2", "away", "visitante") else -1))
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
                mode_03 = 1 if direction in ("1", "home", "local") else (2 if direction in ("2", "away", "visitante") else -1)
                for gh, ga, is_adv in zip(gh_col, ga_col, adv_col):
                    if gh == ga:
                        pushes += 1.0
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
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
                    elif 0.25 - 1e-9 < adj < 0.25 + 1e-9:
                        wins += 0.5
                        pushes += 0.5
                        hit_append(0)
                        hw_chunk |= bit
                        has_half_win = True
                        if is_adv:
                            stress_trials += 1
                            stress_hits += 0.5
                    elif -0.25 - 1e-9 < adj < -0.25 + 1e-9:
                        pushes += 0.5
                        hit_append(0)
                        if is_adv:
                            stress_trials += 1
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
            if direct_key is not None:
                val = float(r[direct_key])
                stat_append(val)
                if lv_lo < val < lv_hi:
                    pushes += 1.0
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
                elif direction == "over" and val > lv:
                    win_inc = 1.0
                    hit = 1
                elif direction == "under" and val < lv:
                    win_inc = 1.0
                    hit = 1
            elif cat_id == "01":
                stat_append(float(r["goal_diff"]))
                gh, ga = r["goals_h"], r["goals_a"]
                if direction in ("1", "home", "local") and gh > ga:
                    win_inc = 1.0
                    hit = 1
                elif direction in ("x", "draw", "empate") and gh == ga:
                    win_inc = 1.0
                    hit = 1
                elif direction in ("2", "away", "visitante") and ga > gh:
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
                elif direction in ("1", "home", "local") and gh > ga:
                    win_inc = 1.0
                    hit = 1
                elif direction in ("2", "away", "visitante") and ga > gh:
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
                elif 0.25 - 1e-9 < adj < 0.25 + 1e-9:
                    win_inc = 0.5
                    pushes += 0.5
                    half_win = 1
                elif -0.25 - 1e-9 < adj < -0.25 + 1e-9:
                    pushes += 0.5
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
            else:
                is_adverse = (t_val < 0.92) or ((g1_h + g1_a) == 0)
            if is_adverse:
                stress_trials += 1
                stress_hits += win_inc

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
            z_raw = (lv - expected_stat) / max(0.25, std_stat)
            z_buffer = z_raw - (0.12 * skew if is_count_cat else 0.0)
        else:
            z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    else:
        z_buffer = (prob - 0.50) / math.sqrt(max(0.01, prob * (1.0 - prob)))
    tail_exp = max(-60.0, min(60.0, -1.75 * z_buffer))
    tail_safety = 1.0 / (1.0 + math.exp(tail_exp))

    # Endogenous stress survival (Sistema H5 — never exceeds baseline prob on low-prob picks)
    p_stress = (stress_hits / stress_trials) if stress_trials >= 20 else prob
    if cat_id in ("07", "08") and direction == "over":
        p_stress = min(p_stress, prob * 0.95)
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
                    starter_confirmed = bool(prof.get("starter_confirmed", True))
                    player_role = str(prof.get("role") or "").strip().upper()
                    player_status = str(prof.get("status") or "").strip().upper()
                    is_pk_or_fk = _is_pk_or_fk_taker(prof)
                    poacher_isolation_risk = _has_poacher_isolation_risk(prof, prof_team)
                    matched_prof = True
                    break
            if matched_prof:
                break
        if has_any_profiles and not matched_prof:
            starter_confirmed = False
            offer_status = "NO_DISPONIBLE"
        elif not resolved_player_key:
            offer_status = "NO_DISPONIBLE"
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
                if isinstance(p, dict) and str(p.get("role") or "").strip().upper() == "GK"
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
                starter_confirmed = bool(matched_gk.get("starter_confirmed", True))
                player_role = str(matched_gk.get("role") or "GK").strip().upper()
                player_status = str(matched_gk.get("status") or "").strip().upper()
                if not starter_confirmed:
                    xi_mult = 1.60
                break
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
    rival_effective_shots: Optional[float] = None
    rival_field_tilt: Optional[float] = None
    rival_expected_sot: Optional[float] = None
    if cat_id == "25" and resolved_side in ("home", "away"):
        gk_side = resolved_side
        rival_team = away if resolved_side == "home" else home
        rival_effective_shots = sim_bundle.get("effective_shots_away" if resolved_side == "home" else "effective_shots_home")
        rival_field_tilt = round(float(getattr(rival_team, "field_tilt", 0.50) or 0.50), 4)
        base_r_shots = float(rival_effective_shots if rival_effective_shots is not None else rival_team.expected_shots)
        rival_expected_sot = round(base_r_shots * float(rival_team.sot_accuracy_rate), 3)

    offer_key = str(offer.get("selection_key") or "")
    return {
        "selection_key": offer_key,
        "category_id": cat_id,
        "market_title": offer.get("market_title", offer_key),
        "direction": direction,
        "line": line,
        "target": offer.get("target", ""),
        "raw_team_expected_shots": raw_team_expected_shots,
        "effective_team_shots": effective_team_shots,
        "gk_side": gk_side,
        "rival_effective_shots": rival_effective_shots,
        "rival_field_tilt": rival_field_tilt,
        "rival_expected_sot": rival_expected_sot,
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
