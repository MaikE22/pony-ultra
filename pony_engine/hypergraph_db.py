"""
PonyHypergraph DB v3.6 (SQLite-WAL + Flow Centrality + Temporal-Core + Sheaf Contradiction Detector).
Integra los avances de:
- colbymchenry/codegraph & marcosotomac/agent-mem (SQLite WAL, sub-ms local queries, zero daemon)
- Graphify-Labs/graphify (EXTRACTED / INFERRED / AMBIGUOUS epistemic tags + God Nodes)
- ousghao/xt-scouting-engine (Betweenness / Flow Bridge Centrality across 2-hop tactical chains)
- JingxuanC/causal-memory (caused / enabled / prevented / contradicts edges)
- yash194/recall (Sheaf H^1 frustrated cycle / contradiction detection)
- Evanyuan-builder/temporal-core (Explicit time-to-kickoff awareness and regime gating)
- affaan-m/ECC & VictorGjn/agent-skills (Instincts with confidence + Knowledge-Dream consolidation)
"""
import hashlib
import json
import math
import os
import re
import sqlite3
import unicodedata
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

from .catalog_40 import CATALOG_BY_ID
from .team_aliases import canonical_team_slug, expand_team_alias_tokens, fold_identifier


def _slugify_ascii(text: str) -> str:
    return fold_identifier(text).replace(" ", "_")


def _safe_finite_float_or_none(raw_val: Any) -> Optional[float]:
    if raw_val is None or isinstance(raw_val, bool):
        return None
    try:
        val = float(raw_val)
    except (ValueError, TypeError):
        return None
    return val if math.isfinite(val) else None

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "memory" / "pony_hypergraph.sqlite"


def get_default_db_path() -> Path:
    env_path = os.environ.get("PONY_DB_PATH", "").strip()
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def open_connection(db_path: Optional[Any] = None) -> sqlite3.Connection:
    """Opens a configured SQLite WAL connection with Row factory. Caller must close it."""
    target = Path(db_path) if db_path else get_default_db_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn

VALID_EPISTEMIC_STATUS = ("EXTRACTED", "INFERRED", "AMBIGUOUS", "NO_DISPONIBLE", "CALCULATED")
EPISTEMIC_FACTOR: Dict[str, float] = {
    "EXTRACTED": 1.00,
    "CALCULATED": 0.95,
    "INFERRED": 0.75,
    "AMBIGUOUS": 0.45,
    "NO_DISPONIBLE": 0.25,
}
VALID_EDGE_RELATIONS = (
    "caused",
    "enabled",
    "prevented",
    "supports",
    "contradicts",
    "supersedes",
    "duel_matchup",
    "replaces",
    "correlates_with",
)
REL_FACTOR: Dict[str, float] = {
    "caused": 1.00,
    "prevented": 1.00,
    "contradicts": 0.96,
    "enabled": 0.94,
    "duel_matchup": 0.92,
    "replaces": 0.90,
    "supports": 0.88,
    "supersedes": 0.85,
    "correlates_with": 0.78,
}
_EDGE_RELATION_ALIASES: Dict[str, str] = {
    "caused": "caused",
    "causes": "caused",
    "cause": "caused",
    "drives": "caused",
    "drove": "caused",
    "enabled": "enabled",
    "enables": "enabled",
    "enable": "enabled",
    "amplified": "enabled",
    "amplifies": "enabled",
    "amplify": "enabled",
    "boosted": "enabled",
    "boosts": "enabled",
    "boost": "enabled",
    "prevented": "prevented",
    "prevents": "prevented",
    "prevent": "prevented",
    "inhibited": "prevented",
    "inhibits": "prevented",
    "inhibit": "prevented",
    "attenuated": "prevented",
    "attenuates": "prevented",
    "attenuate": "prevented",
    "blocked": "prevented",
    "blocks": "prevented",
    "block": "prevented",
    "suppressed": "prevented",
    "suppresses": "prevented",
    "suppress": "prevented",
    "constrained": "prevented",
    "constrains": "prevented",
    "constrain": "prevented",
    "reduced": "prevented",
    "reduces": "prevented",
    "reduce": "prevented",
    "limited": "prevented",
    "limits": "prevented",
    "contradicts": "contradicts",
    "contradict": "contradicts",
    "contradicted": "contradicts",
    "opposes": "contradicts",
    "opposed": "contradicts",
    "conflicts_with": "contradicts",
    "supports": "supports",
    "support": "supports",
    "supported": "supports",
    "supersedes": "supersedes",
    "supersede": "supersedes",
    "duel_matchup": "duel_matchup",
    "replaces": "replaces",
    "replace": "replaces",
    "replaced": "replaces",
    "correlates_with": "correlates_with",
    "correlates": "correlates_with",
    "correlated_with": "correlates_with",
}


def _normalize_edge_relation_and_polarity(
    raw_relation: Any,
    raw_polarity: Any = None,
) -> Tuple[str, int]:
    """
    Normalizes agent/bundle edge relation synonyms (including 'attenuated', 'inhibited',
    'prevents', 'blocks', 'enables', 'causes') onto VALID_EDGE_RELATIONS and preserves
    explicit negative polarity (< 0) without ever flipping inhibitory edges to excitatory.
    """
    rel_clean = str(raw_relation or "").strip().lower().replace("-", "_").replace(" ", "_")
    canon_rel = _EDGE_RELATION_ALIASES.get(rel_clean)
    if canon_rel is None:
        canon_rel = rel_clean if rel_clean in VALID_EDGE_RELATIONS else "supports"

    explicit_pol: Optional[int] = None
    if raw_polarity is not None and not isinstance(raw_polarity, bool):
        try:
            p_int = int(float(raw_polarity))
            if p_int < 0:
                explicit_pol = -1
            elif p_int > 0:
                explicit_pol = 1
        except (ValueError, TypeError):
            explicit_pol = None

    if explicit_pol == -1 and canon_rel not in ("prevented", "contradicts"):
        canon_rel = "prevented"
    polarity = -1 if (canon_rel in ("prevented", "contradicts") or explicit_pol == -1) else 1
    return canon_rel, polarity


def _parse_signed_line_tail(text: str, cat_id: str = "") -> Tuple[Optional[float], str]:
    """
    Extracts a trailing signed or unsigned numeric threshold line from market/category keys
    such as 'cat_06_home_m1_75' (-1.75), 'mkt_06_away_p1_5' (+1.5), 'cat_06_away_minus_1_5' (-1.5),
    'mkt_05_over_2_5' (2.5), or inline 'cat_07_o8_5' (8.5, preserving 'o').
    Returns (parsed_line_or_none, remaining_prefix_without_line).
    """
    s_l = str(text or "").strip().lower()
    if not s_l:
        return None, ""

    # Inline compact Over/Under prefix (e.g. 'o8_5', 'u2_5', 'total_o9_5')
    m_inline_ou = re.search(r"(?:^|_)([ou])(\d+(?:[._]\d+)?)$", s_l)
    if m_inline_ou:
        try:
            lv = float(m_inline_ou.group(2).replace("_", "."))
            prefix = s_l[: m_inline_ou.start(2)].strip("_")
            return lv, prefix
        except ValueError:
            pass

    m_ln = re.search(
        r"(?:^|[_\s])(?:(minus|neg|plus)[_\s-]*|([mp])(?=\d))?([+-]?\d+(?:[._]\d+)?)$",
        s_l,
    )
    if not m_ln:
        return None, s_l

    word_sign = m_ln.group(1)
    short_sign = m_ln.group(2)
    num_tok = m_ln.group(3)

    # Guard: in 1X2 / DC / DNB (01, 02, 03), trailing '_1' or '_2' denotes outcome side, not a line
    if cat_id in ("01", "02", "03") and num_tok in ("1", "2") and not word_sign and not short_sign:
        return None, s_l

    # Guard: short 'm'/'p' sign prefix applies to Handicap (06) or fractional thresholds ('m1_5', 'p0_5')
    if short_sign and cat_id != "06" and "_" not in num_tok and "." not in num_tok:
        return None, s_l

    try:
        val = float(num_tok.replace("_", "."))
    except ValueError:
        return None, s_l

    if (word_sign in ("minus", "neg") or short_sign == "m") and val > 0:
        val = -val
    elif (word_sign == "plus" or short_sign == "p") and val < 0:
        val = abs(val)

    rest_core = s_l[: m_ln.start()].strip(" _-")
    return val, rest_core


COMMUNITY_NAMES: Dict[int, str] = {
    0: "Context, Referee & Environment",
    1: "Home Tactical & Attacking Chain",
    2: "Away Tactical & Counter/Block Chain",
    3: "Volume & Discipline Markets (Shots/Corners/Cards/Passes)",
    4: "Goal, Result & SOT/Saves Markets",
}


def _effective_edge_weight(
    weight: float,
    epistemic_tag: str = "EXTRACTED",
    relation: str = "supports",
    sample_n: int = 0,
    counter_hypothesis: str = "",
) -> float:
    """
    Computes calibrated effective causal edge weight incorporating:
    - Epistemic reliability factor (EXTRACTED=1.0, INFERRED=0.75, AMBIGUOUS=0.45)
    - Causal relation mechanism strength (caused/prevented=1.0 > enabled=0.94 > correlates_with=0.78)
    - Empirical Bayes sample_n reliability (neutral 1.0 when sample_n <= 0 or n=10; penalized for n < 6, boosted for n >= 15)
    - Popperian counter-hypothesis modulation (1.0 when empty, 0.94 when flagging rotation/DNP risk, 1.04 when falsifiable)
    """
    ep_f = EPISTEMIC_FACTOR.get(str(epistemic_tag or "EXTRACTED"), 0.60)
    rel_f = REL_FACTOR.get(str(relation or "supports"), 0.88)
    n_int = int(sample_n) if sample_n is not None else 0
    if n_int <= 0:
        sample_f = 1.0
    else:
        n_val = max(1, n_int)
        sample_f = min(1.08, max(0.72, math.sqrt(n_val / (n_val + 4.0)) / math.sqrt(10.0 / 14.0)))

    ch = str(counter_hypothesis or "").strip()
    if not ch:
        ch_f = 1.0
    elif any(tok in ch.upper() for tok in ("DNP", "SUPLENTE", "NO TITULAR", "BAJA CONFIRMADA", "DESCARTAD")):
        ch_f = 0.94
    else:
        ch_f = 1.04

    return float(weight) * ep_f * rel_f * sample_f * ch_f


def _detect_tactical_traps(
    nodes: List[Any],
    edges: List[Any],
) -> List[str]:
    """
    Detects structural tactical traps from non-inhibited node semantics and edge topology:
    - STERILE_POSSESSION_TRAP: High possession/buildup loop facing low-block / central shot-block wall.
    - LOW_BLOCK_COUNTER_TRAP: High-line / territorial obligation exposed to vertical counter-attack transitions.
    - HIGH_PRESS_BUILDUP_TRAP: High PPDA press disrupting short buildup passes and forcing turnovers/fouls.
    """
    in_net: Dict[str, float] = {}
    for e in (edges or []):
        try:
            if isinstance(e, sqlite3.Row):
                tgt = str(e["target_node_id"] or "")
                raw_rel = e["relation"] if "relation" in e.keys() else "supports"
                raw_pol = e["polarity"] if "polarity" in e.keys() else None
                raw_w = e["weight"] if "weight" in e.keys() else 1.0
            elif isinstance(e, dict):
                tgt = str(e.get("target_node_id") or e.get("target") or "")
                raw_rel = e.get("relation") or e.get("mechanism") or "supports"
                raw_pol = e.get("polarity")
                raw_w = e.get("weight", e.get("impact_weight", e.get("confidence", 1.0)))
            else:
                continue
            _, pol = _normalize_edge_relation_and_polarity(raw_rel, raw_pol)
            w_parsed = _safe_finite_float_or_none(raw_w)
            w = w_parsed if w_parsed is not None else 1.0
            if tgt:
                in_net[tgt] = in_net.get(tgt, 0.0) + pol * w
        except Exception:
            continue
    inhibited_ids = {k for k, v in in_net.items() if v < -1e-6}

    has_possession_loop = False
    has_low_or_central_block = False
    has_high_line_or_obligation = False
    has_vertical_counter = False
    has_high_press = False

    for n in nodes:
        raw_nid = str(n["node_id"] if isinstance(n, (dict, sqlite3.Row)) else "")
        if raw_nid in inhibited_ids:
            continue
        raw_lbl = str(n["label"] if isinstance(n, (dict, sqlite3.Row)) else "")
        nid_u = _slugify_ascii(raw_nid).upper()
        lbl_u = _slugify_ascii(raw_lbl).upper()
        combined = f"{nid_u} {lbl_u}"
        raw_lbl_ascii = unicodedata.normalize("NFKD", raw_lbl).encode("ascii", "ignore").decode("ascii").upper()
        raw_comb = f"{raw_nid.upper()} {raw_lbl_ascii}"
        is_low_possession_desc = (
            any(
                neg in combined
                for neg in (
                    "NO_POSSESSION",
                    "SIN_POSESION",
                    "BAJA_POSESION",
                    "LOW_POSSESSION",
                    "WITHOUT_POSSESSION",
                    "MENOS_DE_50_POSESION",
                    "UNDER_50_POSSESSION",
                )
            )
            or bool(re.search(r"<\s*(?:50|[1-4]?\d)\s*%", raw_comb))
            or bool(re.search(r"\b(?:[1-4]?\d)\s*(?:-\s*[1-4]?\d)?\s*%\s*(?:DE\s+)?(?:POSESION|POSSESSION|POS)\b", raw_comb))
            or bool(re.search(r"\bPESE\s+A\b[^.;]*?\b(?:POSESION|POSSESSION|POS)\b", raw_comb))
        )
        if not is_low_possession_desc and (
            any(
                k in combined
                for k in ("POSSESSION", "POSESION", "STERILE", "ESTERIL", "BUILDUP", "CONTROL_DE_POSESION")
            )
            or bool(re.search(r"\b[5-9]\d(?:\.\d+)?\s*%\s*(?:DE\s+)?(?:POSESION|POSSESSION|POS)\b", raw_comb))
        ):
            has_possession_loop = True
        if any(k in combined for k in ("LOW_BLOCK", "BLOQUE_BAJO", "CENTRAL_BLOCK", "SHOT_BLOCK", "MURO", "LINEA_DE_5", "5_ATRAS", "REPLIEGUE")) and not any(neg in combined for neg in ("SIN_BLOQUE", "NO_BLOCK", "NO_SHOT_BLOCK")):
            has_low_or_central_block = True
        if any(k in combined for k in ("HIGH_LINE", "LINEA_ALTA", "ADELANTAD", "OBLIGAD", "SIEGE", "ASEDIO")):
            has_high_line_or_obligation = True
        if any(k in combined for k in ("COUNTER", "CONTRAATAQUE", "TRANSICION", "TRANSITION", "DIRECT", "VERTICAL", "DOBLE_9", "DOBLE_PUNTA")):
            has_vertical_counter = True
        if any(k in combined for k in ("HIGH_PRESS", "PRESION_ALTA", "PRESION_TRAS_PERDIDA", "GEGENPRESS")):
            has_high_press = True
        elif "PPDA" in combined:
            m_ppda = re.search(r"\bPPDA[_\s:=]*(\d+(?:[._]\d+)?)\b", raw_comb)
            if m_ppda:
                try:
                    if float(m_ppda.group(1).replace("_", ".")) <= 10.8:
                        has_high_press = True
                except ValueError:
                    has_high_press = True
            else:
                has_high_press = True

    traps: List[str] = []
    if has_possession_loop and has_low_or_central_block:
        traps.append("STERILE_POSSESSION_TRAP")
    if (has_high_line_or_obligation or has_high_press) and has_vertical_counter and has_low_or_central_block:
        traps.append("LOW_BLOCK_COUNTER_TRAP")
    if has_high_press and has_possession_loop:
        traps.append("HIGH_PRESS_BUILDUP_TRAP")
    return traps


def _assign_tactical_communities(
    g_nodes: List[Dict[str, Any]],
    g_links: List[Dict[str, Any]],
    fixture_id: str = "",
) -> None:
    """
    Deterministic 5-community tactical & market partition for Graphify MCP parity
    (`get_community`, `graph_stats`, `graphify://surprises`, `graphify://questions`).
    Mutates `g_nodes` in place with `community` (int) and `community_name` (str).
    """
    vol_cats = {f"{i:02d}" for i in range(7, 18)} | {f"{i:02d}" for i in range(26, 41)}
    comm_by_id: Dict[str, int] = {}

    generic_words = {"fix", "women", "fc", "sc", "cf", "ac", "cd", "club", "de", "del", "al", "el", "la"}
    home_team_toks: set[str] = set()
    away_team_toks: set[str] = set()
    if "_vs_" in fixture_id:
        h_part, a_part = fixture_id.lower().split("_vs_", 1)
        h_base = re.sub(r"^fix_", "", h_part)
        a_base = re.sub(r"_\d{4}-\d{2}-\d{2}$", "", a_part)
        h_raw = {t for t in h_base.split("_") if len(t) >= 3 and t not in generic_words}
        a_raw = {t for t in a_base.split("_") if len(t) >= 3 and t not in generic_words}
        h_alias = {
            t.lower()
            for t in expand_team_alias_tokens(h_base.replace("_", " "))
            if len(t) >= 4 and t.lower() not in generic_words
        }
        a_alias = {
            t.lower()
            for t in expand_team_alias_tokens(a_base.replace("_", " "))
            if len(t) >= 4 and t.lower() not in generic_words
        }
        home_team_toks = (h_raw | h_alias) - (a_raw | a_alias)
        away_team_toks = (a_raw | a_alias) - (h_raw | h_alias)

    # Pass 1: Classify explicit context and market nodes, plus lexical home/away tactical nodes
    node_meta: Dict[str, Tuple[str, str, str, set[str]]] = {}
    for n in g_nodes:
        nid = str(n.get("id", ""))
        nid_l = nid.lower()
        ntype_l = str(n.get("node_type", "")).lower()
        lbl_l = _slugify_ascii(str(n.get("label", "")))
        lbl_match = re.sub(r"_(?:vs|contra)_.*", "", lbl_l)
        toks_in_node = set(nid_l.split("_")) | set(lbl_match.split("_"))
        node_meta[nid] = (nid_l, ntype_l, lbl_match, toks_in_node)

        if nid_l.startswith(("mkt_", "cat_")) or "market" in ntype_l:
            m = re.match(r"^(?:mkt|cat)_(\d{2})(?:_|\b)", nid_l)
            cat_code = m.group(1) if m else ""
            if cat_code in vol_cats or any(k in nid_l for k in ("corner", "shot", "foul", "card", "pass", "tackle", "throw", "goal_kick")):
                comm_by_id[nid] = 3
            else:
                comm_by_id[nid] = 4
        elif any(k in ntype_l for k in ("context", "referee", "weather", "environment", "venue")) or nid_l.startswith(("n_ctx", "n_ref", "n_context", "n_weather", "n_altitude")):
            comm_by_id[nid] = 0
        elif re.search(r"\b(?:away|visitante)\b", nid_l.replace("_", " ")) or re.search(r"\b(?:away|visitante)\b", lbl_match.replace("_", " ")) or (away_team_toks and (toks_in_node & away_team_toks) and not (toks_in_node & home_team_toks)):
            comm_by_id[nid] = 2
        elif re.search(r"\b(?:home|local)\b", nid_l.replace("_", " ")) or re.search(r"\b(?:home|local)\b", lbl_match.replace("_", " ")) or (home_team_toks and (toks_in_node & home_team_toks) and not (toks_in_node & away_team_toks)):
            comm_by_id[nid] = 1

    # Pass 2: Topology propagation (outgoing + incoming neighbors) for remaining tactical/coach/player nodes
    out_targets: Dict[str, List[str]] = {}
    in_sources: Dict[str, List[str]] = {}
    for link in g_links:
        src = str(link.get("source", ""))
        tgt = str(link.get("target", ""))
        out_targets.setdefault(src, []).append(tgt)
        in_sources.setdefault(tgt, []).append(src)

    home_only_cats = {"11", "14", "18", "21", "27", "32", "35", "38"}
    away_only_cats = {"12", "15", "19", "22", "28", "33", "36", "39"}

    def _context_team_hint(ref_id: str) -> Optional[int]:
        c_existing = comm_by_id.get(ref_id)
        if c_existing in (1, 2):
            return c_existing
        ref_l = ref_id.lower()
        if re.search(r"\b(?:away|visitante)\b", ref_l.replace("_", " ")):
            return 2
        if re.search(r"\b(?:home|local)\b", ref_l.replace("_", " ")):
            return 1
        meta = node_meta.get(ref_id)
        if meta:
            _, _, _, ref_toks = meta
            is_a = bool(away_team_toks and (ref_toks & away_team_toks))
            is_h = bool(home_team_toks and (ref_toks & home_team_toks))
            if is_a and not is_h:
                return 2
            if is_h and not is_a:
                return 1
        return None

    def _is_gk_node(nid: str) -> bool:
        meta = node_meta.get(nid)
        if not meta:
            return False
        nid_l, _, lbl_match, _ = meta
        text = f"{nid_l.replace('_', ' ')} {lbl_match.replace('_', ' ')}"
        return bool(re.search(r"\b(?:gk|goalkeeper|portero|arquero|atajadas|saves)\b", text))

    def _is_opposing_attack_chain(src_id: str) -> bool:
        meta = node_meta.get(src_id)
        src_u = src_id.upper()
        lbl_u = meta[2].upper() if meta else ""
        comb = f"{src_u} {lbl_u}"
        if any(d in comb for d in ("LOW_BLOCK", "BLOQUE_BAJO", "DEF_CRISIS", "DEF_PATCH", "ZAGA", "CONCEDE", "BLOCK")):
            return False
        return any(k in comb for k in ("PRESS", "GEGENPRESS", "ATTACK", "ATAQUE", "COUNTER", "CONTRA", "TRANSITION", "TRANSICION", "WIDE_FUNNEL", "FUNNEL", "SIEGE", "ASEDIO", "OFFENSIVE", "CONTROL"))

    for _pass in range(3):
        for n in g_nodes:
            nid = str(n.get("id", ""))
            if nid in comm_by_id:
                continue
            away_votes = 0
            home_votes = 0
            is_gk = _is_gk_node(nid)
            nid_meta = node_meta.get(nid)
            nid_ntype_l = nid_meta[1] if nid_meta else ""
            is_player_node = nid.upper().startswith("N_PLAYER_") or "player" in nid_ntype_l

            for t in out_targets.get(nid, []):
                m_cat = re.match(r"^(?:mkt|cat)_(\d{2})(?:_|\b)", t.lower())
                if m_cat:
                    c_code = m_cat.group(1)
                    if c_code in home_only_cats:
                        home_votes += 2
                        continue
                    if c_code in away_only_cats:
                        away_votes += 2
                        continue
                t_hint = _context_team_hint(t)
                if t_hint == 2:
                    away_votes += 1
                elif t_hint == 1:
                    home_votes += 1

            for s in in_sources.get(nid, []):
                s_meta = node_meta.get(s)
                s_ntype_l = s_meta[1] if s_meta else ""
                s_id_l = s.lower()
                if is_player_node and ("duel" in s_ntype_l or "_vs_" in s_id_l or "_contra_" in s_id_l):
                    continue
                s_hint = _context_team_hint(s)
                if s_hint in (1, 2):
                    if is_gk and _is_opposing_attack_chain(s):
                        if s_hint == 1:
                            away_votes += 1
                        else:
                            home_votes += 1
                    else:
                        if s_hint == 2:
                            away_votes += 1
                        else:
                            home_votes += 1

            if away_votes > home_votes:
                comm_by_id[nid] = 2
            elif home_votes > away_votes:
                comm_by_id[nid] = 1

    for n in g_nodes:
        nid = str(n.get("id", ""))
        cid = comm_by_id.get(nid)
        if cid is None:
            ntype_l = str(n.get("node_type", "")).lower()
            cid = 0 if any(k in ntype_l for k in ("risk", "context", "env", "ref")) else 1
        n["community"] = cid
        n["community_name"] = COMMUNITY_NAMES.get(cid, f"Community {cid}")


def compute_temporal_context(as_of_utc: str, kickoff_utc: Optional[str] = None) -> Dict[str, Any]:
    """
    Inspired by Evanyuan-builder/temporal-core (Aher et al. 2026):
    Explicitly computes the temporal delta between as_of_utc and kickoff_utc,
    determining the mandatory lineup uncertainty regime (EARLY_LOOKAHEAD, PRE_MATCH_24H, OFFICIAL_XI_WINDOW, POST_KICKOFF_AUDIT).
    """
    try:
        t_asof = datetime.fromisoformat(str(as_of_utc or "").strip().replace("Z", "+00:00"))
        if t_asof.tzinfo is None:
            t_asof = t_asof.replace(tzinfo=timezone.utc)
        else:
            t_asof = t_asof.astimezone(timezone.utc)
    except Exception:
        t_asof = datetime.now(timezone.utc)

    ko_clean = str(kickoff_utc or "").strip()
    if not ko_clean or ko_clean.upper() in ("", "NONE", "NULL", "UNSPECIFIED") or ko_clean == as_of_utc:
        return {
            "as_of_utc": as_of_utc,
            "kickoff_utc": "UNSPECIFIED",
            "hours_to_kickoff": None,
            "temporal_regime": "STANDARD_PRE_MATCH",
            "recommended_xi_uncertainty_floor": 0.065,
            "lineup_expectation": "PROJECTED_STARTER",
            "kickoff_verified": False,
            "temporal_warning": "KICKOFF_UNSPECIFIED: cannot rule out POST_KICKOFF leakage; pass --kickoff / kickoff_utc",
        }

    try:
        t_ko = datetime.fromisoformat(ko_clean.replace("Z", "+00:00"))
        if t_ko.tzinfo is None:
            t_ko = t_ko.replace(tzinfo=timezone.utc)
        else:
            t_ko = t_ko.astimezone(timezone.utc)
        delta_hours = (t_ko - t_asof).total_seconds() / 3600.0
    except Exception:
        return {
            "as_of_utc": as_of_utc,
            "kickoff_utc": "UNSPECIFIED",
            "hours_to_kickoff": None,
            "temporal_regime": "STANDARD_PRE_MATCH",
            "recommended_xi_uncertainty_floor": 0.065,
            "lineup_expectation": "PROJECTED_STARTER",
            "kickoff_verified": False,
            "temporal_warning": "KICKOFF_UNSPECIFIED: cannot rule out POST_KICKOFF leakage; pass --kickoff / kickoff_utc",
        }

    if delta_hours < -0.05:
        return {
            "as_of_utc": as_of_utc,
            "kickoff_utc": ko_clean,
            "hours_to_kickoff": round(delta_hours, 2),
            "temporal_regime": "POST_KICKOFF_AUDIT",
            "recommended_xi_uncertainty_floor": 0.065,
            "lineup_expectation": "POST_KICKOFF_VERIFICATION_REQUIRED",
            "temporal_leakage_warning": True,
        }
    elif delta_hours <= 1.25:
        regime = "OFFICIAL_XI_WINDOW"
        xi_floor = 0.015
        lineup_exp = "CONFIRMED_STARTER_REQUIRED"
    elif delta_hours <= 24.0:
        regime = "MATCHDAY_24H"
        xi_floor = 0.050
        lineup_exp = "PROJECTED_STARTER_PRESS_CONFIRMED"
    else:
        regime = "EARLY_LOOKAHEAD_48H_PLUS"
        xi_floor = 0.085
        lineup_exp = "PROJECTED_STARTER_WITH_ROTATION_RISK"

    return {
        "as_of_utc": as_of_utc,
        "kickoff_utc": ko_clean,
        "hours_to_kickoff": round(delta_hours, 2),
        "temporal_regime": regime,
        "recommended_xi_uncertainty_floor": xi_floor,
        "lineup_expectation": lineup_exp,
    }


_FOUNDATIONAL_INSTINCTS: Tuple[Tuple[str, str, str, float], ...] = (
    (
        "inst_01_sot_thinning",
        "sot_bounded_by_shots",
        "Nunca estimar SOT con Poisson independiente de Remates; usar Binomial Thinning SOT | Shots ~ Bin(Shots, p_sot) para garantizar SOT <= Shots.",
        0.98,
    ),
    (
        "inst_02_corners_state_dep",
        "corners_depend_on_game_state",
        "Los córners de un favorito suben en estado 0-0 o perdiendo y caen tras ponerse +2; ponderar el kernel de transición de estados H3.",
        0.91,
    ),
    (
        "inst_03_coach_regime",
        "filter_by_current_coach_tenure",
        "Prohibido mezclar estadísticas de un entrenador anterior con el técnico actual sin penalización por cambio de régimen (Sistema B4/C1).",
        0.95,
    ),
    (
        "inst_04_multicomp_rest",
        "calendar_all_competitions_21d",
        "El descanso efectivo se mide en todas las competiciones (Liga + Copa + Continental) en ventana de 21 días, nunca solo en Liga (Sistema A3).",
        0.96,
    ),
    (
        "inst_05_saves_opponent_sot",
        "saves_conditioned_on_rival_sot",
        "Las atajadas del arquero A dependen directamente de los tiros al arco (SOT) generados por el equipo rival B y la tasa de bloqueo defensivo.",
        0.94,
    ),
    (
        "inst_06_blocked_shots_split",
        "blocked_shots_count_in_17_not_24",
        "Ante defensas centrales de alto bloqueo frontal, priorizar Remates Totales (11-17) y Córners (07-08) sobre Tiros al Arco (18-24) porque Opta/Betano contabiliza los tiros bloqueados en Remates pero no en SOT.",
        0.95,
    ),
    (
        "inst_07_xg_divergence_guard",
        "xg_vs_goals_small_sample_divergence",
        "Cuando |expected_xg - expected_goals| >= 0.65 en muestras cortas (sample_n <= 8), ponderar 75% xG / 25% Goles para evitar subestimar la tasa latente de creación por varianza de definición.",
        0.94,
    ),
    (
        "inst_08_early_goal_block_collapse",
        "early_goal_invalidates_low_block",
        "Un gol temprano (0-20') o ventaja >=2 al descanso rompe el guion de bloque bajo pasivo, elevando transiciones abiertas, SOT y tarjetas por frustración.",
        0.93,
    ),
    (
        "inst_09_referee_card_dispersion",
        "referee_card_overdispersion_and_script_collapse",
        "Las tarjetas siguen distribución Gamma-Poisson sobredispersa (k~4.5) y caen cuando no hay fricción táctica temprana; nunca usar Binomial pura sobre faltas sin sobredispersión.",
        0.93,
    ),
    (
        "inst_10_blowout_throttle_sot_shift",
        "blowout_mercy_throttle_and_sot_efficiency",
        "Con ventaja >=3 al descanso (guion BLOWOUT_MERCY_THROTTLE), el favorito reduce su volumen bruto de remates en el 2T (~0.78x) pero incrementa su precisión SOT por colapso estructural del bloque rival.",
        0.94,
    ),
    (
        "inst_11_market_line_divergence_guard",
        "inst_11_market_line_divergence_guard",
        "Penalizar/vetar en K1/K2 cuando el promedio crudo de remates de equipo sufrió compresión física significativa por defensa rival/muestra corta (shot_comp_ratio >= 0.14) sobre líneas elevadas, o cuando exista divergencia z extrema.",
        0.90,
    ),
)

_EXPECTED_TABLES = {
    "fixtures",
    "runs",
    "source_registry",
    "nodes",
    "causal_edges",
    "observations",
    "predictions",
    "comparisons",
    "pick_decisions",
    "actuals_evaluations",
    "instincts",
    "prompt_cache",
}
_EXPECTED_INDEXES = {
    "idx_nodes_fixture",
    "idx_nodes_fixture_run",
    "idx_edges_fixture_run",
    "idx_predictions_run",
    "idx_comparisons_run",
    "idx_observations_run",
    "idx_pick_decisions_run",
    "idx_source_registry_run",
}


class PonyHypergraphDB:
    def __init__(self, db_path: Optional[Any] = None, read_only: bool = False) -> None:
        self.db_path = Path(db_path) if db_path else get_default_db_path()
        self.read_only = bool(read_only)
        if not self.read_only:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        if self.read_only:
            uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=5.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only=ON;")
            conn.execute("PRAGMA busy_timeout=5000;")
            conn.execute("PRAGMA temp_store=MEMORY;")
            try:
                yield conn
            finally:
                conn.close()
            return

        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute("PRAGMA temp_store=MEMORY;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _is_schema_ready(self) -> bool:
        """Lightweight read-only check so opening an already migrated DB performs zero DDL/seed writes."""
        try:
            if not self.db_path.exists() or self.db_path.stat().st_size == 0:
                return False
            uri = f"{self.db_path.resolve().as_uri()}?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2.0)
            try:
                jm = conn.execute("PRAGMA journal_mode").fetchone()
                if not jm or str(jm[0]).lower() != "wal":
                    return False
                tables = {
                    r[0]
                    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
                }
                if not _EXPECTED_TABLES.issubset(tables):
                    return False
                indexes = {
                    r[0]
                    for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
                }
                if not _EXPECTED_INDEXES.issubset(indexes):
                    return False

                node_cols = conn.execute("PRAGMA table_info('nodes')").fetchall()
                node_pk = [r[1] for r in sorted(node_cols, key=lambda x: int(x[5])) if int(r[5]) > 0]
                if node_pk != ["fixture_id", "run_id", "node_id"]:
                    return False

                src_cols = conn.execute("PRAGMA table_info('source_registry')").fetchall()
                src_pk = [r[1] for r in sorted(src_cols, key=lambda x: int(x[5])) if int(r[5]) > 0]
                if src_pk != ["run_id", "source_id"]:
                    return False

                inst_ids = [item[0] for item in _FOUNDATIONAL_INSTINCTS]
                placeholders = ",".join("?" for _ in inst_ids)
                cnt_row = conn.execute(
                    f"SELECT COUNT(DISTINCT instinct_id) FROM instincts WHERE instinct_id IN ({placeholders})",
                    inst_ids,
                ).fetchone()
                if not cnt_row or int(cnt_row[0]) < len(inst_ids):
                    return False
                return True
            finally:
                conn.close()
        except Exception:
            return False

    def _init_schema(self) -> None:
        if self._is_schema_ready():
            return
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS fixtures (
                    fixture_id TEXT PRIMARY KEY,
                    competition TEXT NOT NULL,
                    season TEXT NOT NULL,
                    home_team TEXT NOT NULL,
                    away_team TEXT NOT NULL,
                    kickoff_utc TEXT,
                    venue TEXT,
                    referee TEXT DEFAULT 'REFEREE_UNCONFIRMED',
                    status TEXT DEFAULT 'SCHEDULED',
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    as_of_utc TEXT NOT NULL,
                    dataset_kind TEXT NOT NULL DEFAULT 'real',
                    model_version TEXT NOT NULL DEFAULT 'pony-ultra-3.6',
                    schema_version TEXT NOT NULL DEFAULT 'pony-3.6',
                    seed INTEGER NOT NULL DEFAULT 42,
                    status TEXT NOT NULL DEFAULT 'INITIALIZED',
                    receipt_sha256 TEXT,
                    FOREIGN KEY (fixture_id) REFERENCES fixtures(fixture_id)
                );

                CREATE TABLE IF NOT EXISTS source_registry (
                    source_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    url TEXT NOT NULL,
                    provider TEXT NOT NULL,
                    published_at_utc TEXT,
                    captured_at_utc TEXT NOT NULL,
                    as_of_valid INTEGER NOT NULL DEFAULT 1,
                    content_sha256 TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                    PRIMARY KEY (run_id, source_id)
                );

                CREATE TABLE IF NOT EXISTS nodes (
                    node_id TEXT NOT NULL,
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL DEFAULT '',
                    node_type TEXT NOT NULL,
                    label TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                    payload_json TEXT NOT NULL DEFAULT '{}',
                    source_id TEXT,
                    updated_at_utc TEXT NOT NULL,
                    PRIMARY KEY (fixture_id, run_id, node_id)
                );

                CREATE TABLE IF NOT EXISTS causal_edges (
                    edge_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    source_node_id TEXT NOT NULL,
                    target_node_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    weight REAL NOT NULL DEFAULT 1.0,
                    polarity INTEGER NOT NULL DEFAULT 1,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                    mechanism_why TEXT NOT NULL,
                    counter_hypothesis TEXT DEFAULT '',
                    sample_n INTEGER DEFAULT 0,
                    source_id TEXT,
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS observations (
                    observation_id TEXT PRIMARY KEY,
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    subject_id TEXT NOT NULL,
                    metric TEXT NOT NULL,
                    value REAL,
                    period TEXT NOT NULL DEFAULT 'FT_90',
                    provider TEXT NOT NULL,
                    published_at_utc TEXT,
                    captured_at_utc TEXT NOT NULL,
                    epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED'
                );

                CREATE TABLE IF NOT EXISTS predictions (
                    run_id TEXT NOT NULL,
                    market_key TEXT NOT NULL,
                    category_id TEXT NOT NULL,
                    selection_key TEXT NOT NULL,
                    line REAL,
                    direction TEXT,
                    probability_mass REAL NOT NULL,
                    push_mass REAL NOT NULL DEFAULT 0.0,
                    expected_stat REAL NOT NULL,
                    mc_std_error REAL NOT NULL DEFAULT 0.0,
                    ci_low REAL NOT NULL,
                    ci_high REAL NOT NULL,
                    status TEXT NOT NULL DEFAULT 'MODEL_READY',
                    PRIMARY KEY (run_id, selection_key)
                );

                CREATE TABLE IF NOT EXISTS comparisons (
                    run_id TEXT NOT NULL,
                    id_a TEXT NOT NULL,
                    id_b TEXT NOT NULL,
                    preference TEXT NOT NULL,
                    supporting_evidence TEXT NOT NULL,
                    contrary_evidence TEXT NOT NULL,
                    unresolved INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (run_id, id_a, id_b)
                );

                CREATE TABLE IF NOT EXISTS pick_decisions (
                    run_id TEXT PRIMARY KEY,
                    selected_ids_json TEXT NOT NULL,
                    reasons_json TEXT NOT NULL,
                    coverage_certificate_json TEXT NOT NULL,
                    dependencies_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS actuals_evaluations (
                    fixture_id TEXT NOT NULL,
                    run_id TEXT NOT NULL,
                    verified_at_utc TEXT NOT NULL,
                    actual_metrics_json TEXT NOT NULL,
                    brier_score REAL,
                    log_loss REAL,
                    settlement_audit_json TEXT NOT NULL,
                    PRIMARY KEY (fixture_id, run_id)
                );

                CREATE TABLE IF NOT EXISTS instincts (
                    instinct_id TEXT PRIMARY KEY,
                    pattern_key TEXT UNIQUE NOT NULL,
                    rule_text TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.70,
                    evidence_count INTEGER NOT NULL DEFAULT 1,
                    active INTEGER NOT NULL DEFAULT 1,
                    updated_at_utc TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS prompt_cache (
                    prompt_name TEXT PRIMARY KEY,
                    item_type TEXT NOT NULL DEFAULT 'prompt',
                    source_path TEXT NOT NULL,
                    content_sha256 TEXT NOT NULL,
                    version_label TEXT NOT NULL DEFAULT 'v3.6',
                    langfuse_synced INTEGER NOT NULL DEFAULT 0,
                    updated_at_utc TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_nodes_fixture ON nodes(fixture_id);
                CREATE INDEX IF NOT EXISTS idx_edges_fixture_run ON causal_edges(fixture_id, run_id);
                CREATE INDEX IF NOT EXISTS idx_predictions_run ON predictions(run_id);
                CREATE INDEX IF NOT EXISTS idx_comparisons_run ON comparisons(run_id);
                CREATE INDEX IF NOT EXISTS idx_observations_run ON observations(run_id);
                CREATE INDEX IF NOT EXISTS idx_pick_decisions_run ON pick_decisions(run_id);
                """
            )
            # Idempotent v3.6.1 migration: upgrade PK to (fixture_id, run_id, node_id) preserving historical snapshots
            node_cols = conn.execute("PRAGMA table_info(nodes)").fetchall()
            col_names = {r[1] for r in node_cols}
            pk_cols = [r[1] for r in sorted(node_cols, key=lambda x: int(x[5])) if int(r[5]) > 0]
            if pk_cols != ["fixture_id", "run_id", "node_id"] or "run_id" not in col_names:
                conn.execute("DROP TABLE IF EXISTS nodes_v36_mig")
                conn.execute(
                    """
                    CREATE TABLE nodes_v36_mig (
                        node_id TEXT NOT NULL,
                        fixture_id TEXT NOT NULL,
                        run_id TEXT NOT NULL DEFAULT '',
                        node_type TEXT NOT NULL,
                        label TEXT NOT NULL,
                        epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                        payload_json TEXT NOT NULL DEFAULT '{}',
                        source_id TEXT,
                        updated_at_utc TEXT NOT NULL,
                        PRIMARY KEY (fixture_id, run_id, node_id)
                    )
                    """
                )
                if "run_id" in col_names:
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO nodes_v36_mig
                            (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                        SELECT node_id, fixture_id, COALESCE(run_id, ''), node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc
                        FROM nodes
                        """
                    )
                else:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO nodes_v36_mig
                            (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                        SELECT n.node_id, n.fixture_id, r.run_id, n.node_type, n.label, n.epistemic_tag, n.payload_json, n.source_id, n.updated_at_utc
                        FROM nodes n
                        JOIN runs r ON r.fixture_id = n.fixture_id
                        """
                    )
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO nodes_v36_mig
                            (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                        SELECT n.node_id, n.fixture_id, '', n.node_type, n.label, n.epistemic_tag, n.payload_json, n.source_id, n.updated_at_utc
                        FROM nodes n
                        WHERE NOT EXISTS (SELECT 1 FROM runs r WHERE r.fixture_id = n.fixture_id)
                        """
                    )
                conn.execute("DROP TABLE nodes")
                conn.execute("ALTER TABLE nodes_v36_mig RENAME TO nodes")
                conn.execute("CREATE INDEX IF NOT EXISTS idx_nodes_fixture ON nodes(fixture_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_nodes_fixture_run ON nodes(fixture_id, run_id)")

            # Idempotent v3.6.2 migration: upgrade source_registry PK to (run_id, source_id) preserving all rows
            src_cols = conn.execute("PRAGMA table_info('source_registry')").fetchall()
            src_pk_cols = [r[1] for r in sorted(src_cols, key=lambda x: int(x[5])) if int(r[5]) > 0]
            if src_pk_cols != ["run_id", "source_id"]:
                conn.execute("DROP TABLE IF EXISTS source_registry_v36_mig")
                conn.execute(
                    """
                    CREATE TABLE source_registry_v36_mig (
                        source_id TEXT NOT NULL,
                        run_id TEXT NOT NULL,
                        url TEXT NOT NULL,
                        provider TEXT NOT NULL,
                        published_at_utc TEXT,
                        captured_at_utc TEXT NOT NULL,
                        as_of_valid INTEGER NOT NULL DEFAULT 1,
                        content_sha256 TEXT NOT NULL,
                        epistemic_tag TEXT NOT NULL DEFAULT 'EXTRACTED',
                        PRIMARY KEY (run_id, source_id)
                    )
                    """
                )
                conn.execute(
                    """
                    INSERT OR REPLACE INTO source_registry_v36_mig
                        (source_id, run_id, url, provider, published_at_utc, captured_at_utc, as_of_valid, content_sha256, epistemic_tag)
                    SELECT source_id, COALESCE(run_id, ''), url, provider, published_at_utc, captured_at_utc, as_of_valid, content_sha256, epistemic_tag
                    FROM source_registry
                    """
                )
                conn.execute("DROP TABLE source_registry")
                conn.execute("ALTER TABLE source_registry_v36_mig RENAME TO source_registry")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_source_registry_run ON source_registry(run_id)")
            self._seed_foundational_instincts(conn)

    def _seed_foundational_instincts(self, conn: sqlite3.Connection) -> None:
        existing_ids = {
            r[0] for r in conn.execute("SELECT instinct_id FROM instincts").fetchall()
        }
        missing = [item for item in _FOUNDATIONAL_INSTINCTS if item[0] not in existing_ids]
        if not missing:
            return
        now = datetime.now(timezone.utc).isoformat()
        for iid, key, rule, conf in missing:
            conn.execute(
                """
                INSERT OR IGNORE INTO instincts (instinct_id, pattern_key, rule_text, confidence, evidence_count, active, updated_at_utc)
                VALUES (?, ?, ?, ?, 5, 1, ?)
                """,
                (iid, key, rule, conf, now),
            )

    def init_fixture_and_run(
        self,
        home_team: str,
        away_team: str,
        competition: str = "PENDING_VERIFICATION",
        season: str = "2026/27",
        kickoff_utc: Optional[str] = None,
        as_of_utc: Optional[str] = None,
        seed: int = 42,
    ) -> Dict[str, Any]:
        now_utc = as_of_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        raw_ko = str(kickoff_utc or "").strip()
        ko_clean: Optional[str] = None if (not raw_ko or raw_ko.upper() in ("NONE", "NULL", "UNSPECIFIED")) else raw_ko
        h_slug = canonical_team_slug(home_team)
        a_slug = canonical_team_slug(away_team)
        slug = f"{h_slug}_vs_{a_slug}"
        date_anchor = (ko_clean or now_utc)[:10]

        with self._connect() as conn:
            fixture_id = f"fix_{slug}_{date_anchor}"
            try:
                anchor_d = datetime.strptime(date_anchor, "%Y-%m-%d").date()
            except ValueError:
                anchor_d = None
            if anchor_d is not None:
                existing_rows = conn.execute(
                    "SELECT fixture_id, home_team, away_team, kickoff_utc, created_at_utc FROM fixtures"
                ).fetchall()
                for row in existing_rows:
                    if canonical_team_slug(row["home_team"]) == h_slug and canonical_team_slug(row["away_team"]) == a_slug:
                        row_date_str = str(row["kickoff_utc"] or row["created_at_utc"] or "")[:10]
                        try:
                            row_d = datetime.strptime(row_date_str, "%Y-%m-%d").date()
                            if abs((row_d - anchor_d).days) <= 1:
                                fixture_id = str(row["fixture_id"])
                                break
                        except ValueError:
                            continue

            run_hash = hashlib.sha256(f"{fixture_id}_{now_utc}_{seed}".encode("utf-8")).hexdigest()[:10]
            run_id = f"run_{now_utc[:10].replace('-', '')}_{run_hash}"

            conn.execute(
                """
                INSERT INTO fixtures (fixture_id, competition, season, home_team, away_team, kickoff_utc, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(fixture_id) DO UPDATE SET
                    kickoff_utc = COALESCE(excluded.kickoff_utc, fixtures.kickoff_utc),
                    competition = CASE
                        WHEN fixtures.competition = 'PENDING_VERIFICATION' AND excluded.competition != 'PENDING_VERIFICATION'
                        THEN excluded.competition
                        ELSE fixtures.competition
                    END
                """,
                (fixture_id, competition, season, home_team, away_team, ko_clean, now_utc),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO runs (run_id, fixture_id, as_of_utc, seed, status, model_version, schema_version)
                VALUES (?, ?, ?, ?, 'INITIALIZED', 'pony-ultra-3.6', 'pony-3.6')
                """,
                (run_id, fixture_id, now_utc, seed),
            )

        temporal_ctx = compute_temporal_context(now_utc, kickoff_utc)
        return {
            "fixture_id": fixture_id,
            "run_id": run_id,
            "home_team": home_team,
            "away_team": away_team,
            "competition": competition,
            "as_of_utc": now_utc,
            "seed": seed,
            "temporal_core": temporal_ctx,
            "active_instincts": self.get_active_instincts(),
        }

    def _fetch_nodes_for_run(
        self,
        conn: sqlite3.Connection,
        fixture_id: str,
        run_id: Optional[str] = None,
        columns: str = "node_id, node_type, label, epistemic_tag",
    ) -> List[sqlite3.Row]:
        """Fetches run-scoped nodes with clean legacy fallback to run_id='' or latest run."""
        if run_id:
            rows = conn.execute(
                f"SELECT {columns} FROM nodes WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchall()
            if rows:
                return rows
            return conn.execute(
                f"SELECT {columns} FROM nodes WHERE fixture_id = ? AND run_id = ''",
                (fixture_id,),
            ).fetchall()
        latest_run = conn.execute(
            "SELECT run_id FROM runs WHERE fixture_id = ? ORDER BY as_of_utc DESC LIMIT 1",
            (fixture_id,),
        ).fetchone()
        if latest_run:
            rows = conn.execute(
                f"SELECT {columns} FROM nodes WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, latest_run["run_id"]),
            ).fetchall()
            if rows:
                return rows
        return conn.execute(
            f"SELECT {columns} FROM nodes WHERE fixture_id = ? GROUP BY node_id",
            (fixture_id,),
        ).fetchall()

    def upsert_node(
        self,
        node_id: str,
        fixture_id: str,
        node_type: str,
        label: str,
        epistemic_tag: str = "EXTRACTED",
        payload: Optional[Dict[str, Any]] = None,
        source_id: Optional[str] = None,
        run_id: str = "",
    ) -> None:
        tag = epistemic_tag if epistemic_tag in VALID_EPISTEMIC_STATUS else "AMBIGUOUS"
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO nodes (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (node_id, fixture_id, run_id or "", node_type, label, tag, json.dumps(payload or {}, ensure_ascii=False), source_id, now_utc),
            )

    def add_causal_edge(
        self,
        fixture_id: str,
        run_id: str,
        source_node_id: str,
        target_node_id: str,
        relation: str,
        mechanism_why: str,
        weight: float = 1.0,
        epistemic_tag: str = "EXTRACTED",
        counter_hypothesis: str = "",
        sample_n: int = 0,
        source_id: Optional[str] = None,
        polarity: Optional[int] = None,
    ) -> str:
        rel, eff_polarity = _normalize_edge_relation_and_polarity(relation, polarity)
        tag = epistemic_tag if epistemic_tag in VALID_EPISTEMIC_STATUS else "INFERRED"
        edge_id = hashlib.sha256(
            f"{run_id}:{source_node_id}:{rel}:{target_node_id}".encode("utf-8")
        ).hexdigest()[:14]
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        w_val = _safe_finite_float_or_none(weight)
        eff_weight = w_val if w_val is not None else 1.0

        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO causal_edges
                (edge_id, fixture_id, run_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n, source_id, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    edge_id,
                    fixture_id,
                    run_id,
                    source_node_id,
                    target_node_id,
                    rel,
                    eff_weight,
                    eff_polarity,
                    tag,
                    mechanism_why,
                    counter_hypothesis,
                    int(sample_n),
                    source_id,
                    now_utc,
                ),
            )
        return edge_id

    def get_run_graph_for_params(
        self,
        fixture_id: str,
        run_id: str,
        conn: Optional[sqlite3.Connection] = None,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """Returns sanitized persisted nodes (with merged payload) & edges for apply_causal_graph_to_params."""
        cm = nullcontext(conn) if conn is not None else self._connect()
        with cm as conn:
            node_rows = self._fetch_nodes_for_run(
                conn, fixture_id, run_id, "node_id, node_type, label, epistemic_tag, payload_json, source_id"
            )
            edge_rows = conn.execute(
                "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n, source_id FROM causal_edges WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchall()
        sanitized_nodes: List[Dict[str, Any]] = []
        for nr in node_rows:
            d: Dict[str, Any] = {
                "node_id": nr["node_id"],
                "node_type": nr["node_type"],
                "label": nr["label"],
                "epistemic_tag": nr["epistemic_tag"],
            }
            if nr["source_id"] is not None:
                d["source_id"] = nr["source_id"]
            try:
                p_obj = json.loads(nr["payload_json"] or "{}")
                if isinstance(p_obj, dict):
                    for k, v in p_obj.items():
                        d.setdefault(k, v)
            except Exception:
                pass
            sanitized_nodes.append(d)
        sanitized_edges: List[Dict[str, Any]] = [
            {
                "source": er["source_node_id"],
                "target": er["target_node_id"],
                "relation": er["relation"],
                "weight": float(er["weight"]),
                "polarity": int(er["polarity"]),
                "epistemic_tag": er["epistemic_tag"],
                "why": er["mechanism_why"],
                "counter_hypothesis": er["counter_hypothesis"],
                "sample_n": int(er["sample_n"] or 0),
                "source_id": er["source_id"],
            }
            for er in edge_rows
        ]
        return sanitized_nodes, sanitized_edges

    def compute_god_nodes(
        self,
        fixture_id: str,
        top_k: int = 5,
        run_id: Optional[str] = None,
        conn: Optional[sqlite3.Connection] = None,
    ) -> List[Dict[str, Any]]:
        """
        Inspired by Graphify-Labs/graphify + ousghao/xt-scouting-engine:
        Computes degree, excitatory/inhibitory mass, and 2-hop Flow Bridge Centrality
        (how strongly a node acts as a tactical connector between context/absence/coach -> market outcome).
        Includes both excitatory and inhibitory bridge flow, excludes market leaf nodes when non-market
        nodes exist, and ranks by composite god_node_score first.
        """
        cm = nullcontext(conn) if conn is not None else self._connect()
        with cm as conn:
            nodes = self._fetch_nodes_for_run(conn, fixture_id, run_id, "node_id, node_type, label, epistemic_tag")
            if run_id:
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, weight, polarity FROM causal_edges WHERE fixture_id = ? AND run_id = ?",
                    (fixture_id, run_id),
                ).fetchall()
            else:
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, weight, polarity FROM causal_edges WHERE fixture_id = ?",
                    (fixture_id,),
                ).fetchall()

        in_pos: Dict[str, float] = {}
        out_pos: Dict[str, float] = {}
        in_neg: Dict[str, float] = {}
        out_neg: Dict[str, float] = {}
        degree_map: Dict[str, int] = {}

        for e in edges:
            u = e["source_node_id"]
            v = e["target_node_id"]
            w = float(e["weight"])
            pol = int(e["polarity"])
            degree_map[u] = degree_map.get(u, 0) + 1
            degree_map[v] = degree_map.get(v, 0) + 1
            if pol > 0:
                out_pos[u] = out_pos.get(u, 0.0) + w
                in_pos[v] = in_pos.get(v, 0.0) + w
            else:
                out_neg[u] = out_neg.get(u, 0.0) + w
                in_neg[v] = in_neg.get(v, 0.0) + w

        def _is_market_node(row: Any) -> bool:
            nid_l = str(row["node_id"]).lower()
            ntype_l = str(row["node_type"]).lower()
            return nid_l.startswith(("mkt_", "cat_")) or "market" in ntype_l

        all_node_objs: List[Any] = list(nodes)
        known_node_ids = {str(n["node_id"]) for n in all_node_objs}
        for ep_id in degree_map:
            if ep_id not in known_node_ids:
                known_node_ids.add(ep_id)
                all_node_objs.append(
                    {
                        "node_id": ep_id,
                        "node_type": "market" if ep_id.lower().startswith(("mkt_", "cat_")) else "implicit",
                        "label": ep_id,
                        "epistemic_tag": "INFERRED",
                    }
                )

        non_market_nodes = [n for n in all_node_objs if not _is_market_node(n)]
        candidate_nodes = non_market_nodes if non_market_nodes else all_node_objs

        results: List[Dict[str, Any]] = []
        for n in candidate_nodes:
            nid = n["node_id"]
            deg = degree_map.get(nid, 0)
            exc = in_pos.get(nid, 0.0) + out_pos.get(nid, 0.0)
            inh = in_neg.get(nid, 0.0) + out_neg.get(nid, 0.0)
            # Bridge centrality: nodes that both receive upstream context and emit downstream (excitatory or inhibitory) impact
            in_total = in_pos.get(nid, 0.0) + in_neg.get(nid, 0.0)
            out_total = out_pos.get(nid, 0.0) + out_neg.get(nid, 0.0)
            flow_bridge = (in_total + 0.5) * (out_total + 0.5)
            composite = deg + 0.6 * (exc + inh) + 0.4 * flow_bridge
            results.append(
                {
                    "node_id": nid,
                    "node_type": n["node_type"],
                    "label": n["label"],
                    "epistemic_tag": n["epistemic_tag"],
                    "degree": deg,
                    "excitatory_mass": round(exc, 4),
                    "inhibitory_mass": round(inh, 4),
                    "flow_bridge_score": round(flow_bridge, 4),
                    "god_node_score": round(composite, 4),
                }
            )

        results.sort(
            key=lambda r: (r["god_node_score"], r["flow_bridge_score"], r["degree"], r["excitatory_mass"]),
            reverse=True,
        )
        return results[:top_k]

    def detect_sheaf_contradictions(
        self,
        fixture_id: str,
        run_id: str,
        conn: Optional[sqlite3.Connection] = None,
    ) -> List[Dict[str, Any]]:
        """
        Inspired by yash194/recall (Sheaf H^1 frustrated cycles) & JingxuanC/causal-memory (inhibitory edges):
        Detects when a target node receives conflicting excitatory ('caused'/'enabled'/'supports')
        and inhibitory ('prevented'/'contradicts') causal flows, including:
        1. Direct 1-hop weighted conflicts (modulated by epistemic_tag, relation, sample_n, counter_hypothesis).
        2. 2-hop propagated bridge inhibition (when an upstream bridge node u feeding target v via (u, v)
           is itself inhibited by an upstream negative edge x -| u, or when a root r reaches v via parallel
           signed paths of opposite net polarity).
        """
        cm = nullcontext(conn) if conn is not None else self._connect()
        with cm as conn:
            nodes = self._fetch_nodes_for_run(conn, fixture_id, run_id, "node_id, node_type, label")
            edges = conn.execute(
                """
                SELECT edge_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n
                FROM causal_edges
                WHERE fixture_id = ? AND run_id = ?
                """,
                (fixture_id, run_id),
            ).fetchall()

        player_primary_slug: Dict[str, str] = {}
        for n in nodes:
            raw_nid = str(n["node_id"])
            ntype_u = str(n["node_type"]).upper()
            raw_lbl = str(n["label"])
            if raw_nid.upper().startswith("N_PLAYER_") or ntype_u in ("PLAYER", "PLAYER_ROLE"):
                lbl_head = re.split(r"\s*(?:\(|:|,|\[|\s-\s)", raw_lbl, maxsplit=1)[0].strip()
                lbl_slug = _slugify_ascii(lbl_head)
                nid_body = re.sub(r"^N_PLAYER_", "", raw_nid, flags=re.IGNORECASE)
                nid_slug = _slugify_ascii(nid_body)
                p_sl = lbl_slug or nid_slug
                if p_sl:
                    player_primary_slug[raw_nid] = p_sl

        by_target: Dict[str, List[Dict[str, Any]]] = {}
        player_cat_buckets: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
        for e in edges:
            d = dict(e)
            d["eff_weight"] = _effective_edge_weight(
                weight=float(d["weight"]),
                epistemic_tag=str(d.get("epistemic_tag", "EXTRACTED")),
                relation=str(d.get("relation", "supports")),
                sample_n=int(d.get("sample_n") or 0),
                counter_hypothesis=str(d.get("counter_hypothesis") or ""),
            )
            src_id = str(d["source_node_id"])
            tgt_id = str(d["target_node_id"])
            tgt_l = tgt_id.lower()
            m_generic_pcat = re.match(r"^(?:cat|mkt)_(\d{2})$", tgt_l)
            if src_id in player_primary_slug and m_generic_pcat and m_generic_pcat.group(1) in ("17", "24", "25"):
                pcid = m_generic_pcat.group(1)
                player_cat_buckets.setdefault((pcid, player_primary_slug[src_id]), []).append(d)
            else:
                by_target.setdefault(tgt_id, []).append(d)

        # Combine each graphed player's own edges with non-player match-wide edges on cat_17/24/25
        # without ever cross-contaminating teammates' excitatory vs bench/inhibitory player edges.
        for (pcid, p_slug), p_edges in player_cat_buckets.items():
            shared_cat_edges = list(by_target.get(f"cat_{pcid}", [])) + list(by_target.get(f"mkt_{pcid}", []))
            by_target[f"player_cat:{pcid}:{p_slug}"] = p_edges + shared_cat_edges

        contradictions: List[Dict[str, Any]] = []
        for target_id, incoming in by_target.items():
            pos = [x for x in incoming if int(x["polarity"]) > 0]
            neg = [x for x in incoming if int(x["polarity"]) < 0]

            pos_w = sum(float(x["eff_weight"]) for x in pos)
            neg_w = sum(float(x["eff_weight"]) for x in neg)
            sup_mechs = [str(x["mechanism_why"]) for x in pos]
            inh_mechs = [str(x["mechanism_why"]) for x in neg]

            # 2-hop propagated bridge inhibition: x --(neg)--> u --(pos)--> target_id
            prop_neg_w = 0.0
            for pos_edge in pos:
                bridge_u = pos_edge["source_node_id"]
                u_incoming = by_target.get(bridge_u, [])
                u_neg = [ux for ux in u_incoming if int(ux["polarity"]) < 0]
                for ux in u_neg:
                    contrib = 0.55 * min(float(pos_edge["eff_weight"]), float(ux["eff_weight"]))
                    prop_neg_w += contrib
                    inh_mechs.append(f"[2-hop via {bridge_u}] {ux['mechanism_why']}")

            total_neg_w = neg_w + prop_neg_w
            if pos_w > 0.0 and total_neg_w > 0.0:
                frustration_score = min(pos_w, total_neg_w) / max(pos_w + total_neg_w, 1e-9)
                contradictions.append(
                    {
                        "target_node_id": target_id,
                        "frustration_score": round(frustration_score, 4),
                        "excitatory_weight": round(pos_w, 3),
                        "inhibitory_weight": round(total_neg_w, 3),
                        "supporting_mechanisms": sup_mechs,
                        "inhibiting_mechanisms": inh_mechs,
                        "status": "CRITICAL_CONFLICT" if total_neg_w >= pos_w * 0.6 else "MODERATE_TENSION",
                    }
                )

        # 3. Cross-direction & cross-market Sheaf semantic conflicts on positively supported targets
        flagged_targets = {c["target_node_id"] for c in contradictions}
        pos_mass: Dict[str, float] = {}
        pos_mechs: Dict[str, List[str]] = {}
        for tid, inc in by_target.items():
            pw = sum(float(x["eff_weight"]) for x in inc if int(x["polarity"]) > 0)
            nw = sum(float(x["eff_weight"]) for x in inc if int(x["polarity"]) < 0)
            if pw > nw and pw > 0.0:
                pos_mass[tid] = pw
                pos_mechs[tid] = [str(x["mechanism_why"]) for x in inc if int(x["polarity"]) > 0]

        def _extract_line(s: str) -> Optional[float]:
            s_l = str(s or "").strip().lower()
            m_c = re.match(r"^(?:mkt|cat)_(\d{2})(?:_|$)", s_l)
            c_hint = m_c.group(1) if m_c else ""
            val, _ = _parse_signed_line_tail(s_l, cat_id=c_hint)
            return val

        home_outcome_nodes: List[Tuple[str, float, Optional[float]]] = []
        away_outcome_nodes: List[Tuple[str, float, Optional[float]]] = []
        btts_yes_nodes: List[Tuple[str, float]] = []
        btts_no_nodes: List[Tuple[str, float]] = []
        totals_over_nodes: List[Tuple[str, float, Optional[float]]] = []
        totals_under_nodes: List[Tuple[str, float, Optional[float]]] = []
        ou_over_groups: Dict[Tuple[str, str], List[Tuple[str, float, Optional[float]]]] = {}
        ou_under_groups: Dict[Tuple[str, str], List[Tuple[str, float, Optional[float]]]] = {}

        for tid, pw in pos_mass.items():
            tl = tid.lower()
            ln = _extract_line(tl)
            if tl.startswith(("mkt_01", "cat_01", "mkt_02", "cat_02", "mkt_03", "cat_03", "mkt_06", "cat_06")):
                if any(tok in tl for tok in ("_home_", "_local_", "_1x")) or tl.endswith(("_1", "_home", "_local")):
                    home_outcome_nodes.append((tid, pw, ln))
                elif any(tok in tl for tok in ("_away_", "_visitante_", "_x2")) or tl.endswith(("_2", "_away", "_visitante")):
                    away_outcome_nodes.append((tid, pw, ln))
            elif tl.startswith(("mkt_04", "cat_04")):
                if re.search(r"(?:^|_)(?:yes|si|btts_yes|ambos_si)(?:_|$)", tl):
                    btts_yes_nodes.append((tid, pw))
                elif re.search(r"(?:^|_)(?:no|btts_no|ambos_no)(?:_|$)", tl):
                    btts_no_nodes.append((tid, pw))
            else:
                m_ou_cat = re.match(r"^(?:mkt|cat)_(\d{2})(?:_|$)", tl)
                if m_ou_cat:
                    c_ou = m_ou_cat.group(1)
                    c_int = int(c_ou)
                    if c_int == 5 or 7 <= c_int <= 40:
                        spec_ou = CATALOG_BY_ID.get(c_ou)
                        p_cat_ou = (
                            str(spec_ou.parent_category_id).zfill(2)
                            if (spec_ou and spec_ou.parent_category_id)
                            else c_ou
                        )
                        if c_ou in ("11", "14", "18", "21", "27", "29", "32", "35", "38"):
                            subj_ou = "home"
                        elif c_ou in ("12", "15", "19", "22", "28", "30", "33", "36", "39"):
                            subj_ou = "away"
                        elif c_ou in ("17", "24", "25"):
                            p_sl, has_p = _extract_player_query_slug(tl, c_ou, "")
                            if has_p and p_sl:
                                subj_ou = f"player:{p_sl}"
                            elif any(t in tl for t in ("_home_", "_local_")) or tl.endswith(("_home", "_local")):
                                subj_ou = "home"
                            elif any(t in tl for t in ("_away_", "_visitante_")) or tl.endswith(("_away", "_visitante")):
                                subj_ou = "away"
                            else:
                                subj_ou = "total"
                        elif any(t in tl for t in ("_home_", "_local_")) or tl.endswith(("_home", "_local")):
                            subj_ou = "home"
                        elif any(t in tl for t in ("_away_", "_visitante_")) or tl.endswith(("_away", "_visitante")):
                            subj_ou = "away"
                        else:
                            subj_ou = "total"

                        if re.search(r"(?:_(?:over|mas)(?:_|$)|_o(?=\d|$|_))", tl):
                            ou_over_groups.setdefault((p_cat_ou, subj_ou), []).append((tid, pw, ln))
                            if c_ou == "05":
                                totals_over_nodes.append((tid, pw, ln))
                        elif re.search(r"(?:_(?:under|menos)(?:_|$)|_u(?=\d|$|_))", tl):
                            ou_under_groups.setdefault((p_cat_ou, subj_ou), []).append((tid, pw, ln))
                            if c_ou == "05":
                                totals_under_nodes.append((tid, pw, ln))

        def _emit_cross_conflict(weak_id: str, w_weak: float, w_opp: float, opp_ids: List[str], reason: str) -> None:
            if weak_id in flagged_targets:
                return
            flagged_targets.add(weak_id)
            raw_f = min(w_weak, w_opp) / max(w_weak + w_opp, 1e-9)
            f_score = round(max(0.42, raw_f), 4)
            contradictions.append(
                {
                    "target_node_id": weak_id,
                    "frustration_score": f_score,
                    "excitatory_weight": round(w_weak, 3),
                    "inhibitory_weight": round(w_opp, 3),
                    "supporting_mechanisms": pos_mechs.get(weak_id, []),
                    "inhibiting_mechanisms": [f"[CROSS-DIRECTION CONFLICT vs {', '.join(opp_ids)}] {reason}"],
                    "status": "CROSS_DIRECTION_SHEAF_CONFLICT",
                }
            )

        # Opposing Home Cover / AH vs Away Win / Margin AH
        if home_outcome_nodes and away_outcome_nodes:
            tot_h_mass = sum(w for _, w, _ in home_outcome_nodes)
            tot_a_mass = sum(w for _, w, _ in away_outcome_nodes)
            for h_id, h_w, h_line in home_outcome_nodes:
                for a_id, a_w, a_line in away_outcome_nodes:
                    # Incompatible if direct 1X/1 vs 2/X2, or opposing AH lines (Home +X vs Away -Y where Y >= X - 0.5)
                    is_ah_pair = ("_06_" in h_id.lower() and "_06_" in a_id.lower())
                    incompatible_ah = (
                        is_ah_pair
                        and h_line is not None
                        and a_line is not None
                        and ((h_line + a_line <= 0.25) and not (h_line > 0 and a_line > 0))
                    )
                    direct_1x2_clash = (not is_ah_pair and "_06_" not in h_id.lower() and "_06_" not in a_id.lower())
                    if incompatible_ah or direct_1x2_clash or ((not is_ah_pair) and tot_a_mass >= tot_h_mass * 1.25):
                        if tot_h_mass <= tot_a_mass:
                            _emit_cross_conflict(
                                h_id,
                                tot_h_mass,
                                tot_a_mass,
                                [x[0] for x in away_outcome_nodes],
                                "Soporte causal pro-local incompatible con dominio/hándicap visitante en el mismo grafo.",
                            )
                        else:
                            _emit_cross_conflict(
                                a_id,
                                tot_a_mass,
                                tot_h_mass,
                                [x[0] for x in home_outcome_nodes],
                                "Soporte causal pro-visitante incompatible con cobertura local en el mismo grafo.",
                            )

        # Incompatible Yes vs No on BTTS (Cat 04)
        if btts_yes_nodes and btts_no_nodes:
            tot_yes_mass = sum(w for _, w in btts_yes_nodes)
            tot_no_mass = sum(w for _, w in btts_no_nodes)
            for y_id, y_w in btts_yes_nodes:
                for n_id, n_w in btts_no_nodes:
                    if tot_no_mass <= tot_yes_mass:
                        _emit_cross_conflict(
                            n_id,
                            n_w,
                            tot_yes_mass,
                            [x[0] for x in btts_yes_nodes],
                            f"Soporte causal BTTS Sí ({', '.join(x[0] for x in btts_yes_nodes)}) contradice BTTS No ({n_id}) en el mismo grafo.",
                        )
                    else:
                        _emit_cross_conflict(
                            y_id,
                            y_w,
                            tot_no_mass,
                            [x[0] for x in btts_no_nodes],
                            f"Soporte causal BTTS No ({', '.join(x[0] for x in btts_no_nodes)}) contradice BTTS Sí ({y_id}) en el mismo grafo.",
                        )

        # Incompatible Over vs Under across all O/U categories (Cat 05 and 07..40) grouped by (parent_cat, subject)
        for grp_key in sorted(set(ou_over_groups) & set(ou_under_groups)):
            p_cat_ou, subj_ou = grp_key
            over_list = ou_over_groups[grp_key]
            under_list = ou_under_groups[grp_key]
            tot_o_mass = sum(w for _, w, _ in over_list)
            tot_u_mass = sum(w for _, w, _ in under_list)
            for o_id, o_w, o_line in over_list:
                for u_id, u_w, u_line in under_list:
                    if o_line is None or u_line is None or o_line >= u_line:
                        if tot_u_mass <= tot_o_mass:
                            _emit_cross_conflict(
                                u_id,
                                u_w,
                                tot_o_mass if len(over_list) > 1 else o_w,
                                [x[0] for x in over_list],
                                f"Hipótesis Over (Cat {p_cat_ou} {subj_ou}: {', '.join(x[0] for x in over_list)}) contradice {u_id}.",
                            )
                        else:
                            _emit_cross_conflict(
                                o_id,
                                o_w,
                                tot_u_mass if len(under_list) > 1 else u_w,
                                [x[0] for x in under_list],
                                f"Hipótesis Under (Cat {p_cat_ou} {subj_ou}: {', '.join(x[0] for x in under_list)}) contradice {o_id}.",
                            )

        # Attacking overload (Away AH -1.5 + Match 2 + BTTS/Over support) contradicting passive Under <= 3.5
        if totals_under_nodes and away_outcome_nodes:
            away_margin_ids = [aid for aid, _, aln in away_outcome_nodes if "_06_" in aid.lower() and (aln is None or aln <= -1.0)]
            btts_yes_mass = sum(pw for tid, pw in pos_mass.items() if ("04" in tid and "yes" in tid.lower()))
            away_overload_mass = sum(aw for aid, aw, _ in away_outcome_nodes) + btts_yes_mass + sum(ow for _, ow, _ in totals_over_nodes)
            if away_margin_ids and (btts_yes_mass > 0.0 or totals_over_nodes):
                for u_id, u_w, u_line in totals_under_nodes:
                    if (u_line is None or u_line <= 3.5) and u_w < away_overload_mass * 0.85:
                        _emit_cross_conflict(
                            u_id,
                            u_w,
                            away_overload_mass,
                            away_margin_ids,
                            "Sobrecarga ofensiva visitante + goles esperados contradice Under de línea baja.",
                        )

        return contradictions

    def get_active_instincts(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT instinct_id, pattern_key, rule_text, confidence, evidence_count FROM instincts WHERE active = 1 ORDER BY confidence DESC, instinct_id ASC"
            ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # v3.6 — Bulk graph loading, market graph support, Graphify export, persistence
    # ------------------------------------------------------------------
    def load_graph_bundle(
        self,
        fixture_id: str,
        run_id: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
        sources: Optional[List[Any]] = None,
        observations: Optional[List[Dict[str, Any]]] = None,
        as_of_utc: Optional[str] = None,
    ) -> Dict[str, int]:
        """
        Single-transaction load of all nodes, causal edges, registered sources and observations
        of a run (1 connection instead of N).
        Nodes (for this fixture_id), edges (for this run_id), sources (for this run_id), and
        observations (for this run_id) are replaced cleanly so edits to input_bundle.json never
        leave ghost records or stale data in SQLite or Graphify.
        Disconnected `market_target` nodes (0 edges) are automatically pruned on load.
        Preserves all node payload metadata and extracts observations without data loss.
        """
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        normalized_edges: List[Tuple[str, str, Dict[str, Any]]] = []
        edge_endpoints = set()
        for e in (edges or []):
            if not isinstance(e, dict):
                continue
            src_ep = str(e.get("source") or e.get("source_node_id") or "").strip()
            tgt_ep = str(e.get("target") or e.get("target_node_id") or "").strip()
            if not src_ep or not tgt_ep:
                continue
            edge_endpoints.add(src_ep)
            edge_endpoints.add(tgt_ep)
            normalized_edges.append((src_ep, tgt_ep, e))

        loaded_nodes = 0
        loaded_sources = 0
        loaded_observations = 0

        def _parse_utc_dt(raw_ts: Any) -> Optional[datetime]:
            s_ts = str(raw_ts or "").strip()
            if not s_ts or s_ts.upper() in ("NONE", "NULL", "UNSPECIFIED"):
                return None
            try:
                dt = datetime.fromisoformat(s_ts.replace("Z", "+00:00"))
                return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)
            except Exception:
                return None

        with self._connect() as conn:
            conn.execute("DELETE FROM causal_edges WHERE run_id = ?", (run_id,))
            conn.execute("DELETE FROM nodes WHERE fixture_id = ? AND run_id = ?", (fixture_id, run_id))

            effective_as_of_str = str(as_of_utc or "").strip()
            if not effective_as_of_str:
                run_row = conn.execute("SELECT as_of_utc FROM runs WHERE run_id = ?", (run_id,)).fetchone()
                if run_row and run_row["as_of_utc"]:
                    effective_as_of_str = str(run_row["as_of_utc"]).strip()
            run_as_of_dt = _parse_utc_dt(effective_as_of_str)

            # 1. Insert sources into source_registry (auto-synthesize from nodes/edges if bundle omits root sources)
            conn.execute("DELETE FROM source_registry WHERE run_id = ?", (run_id,))
            effective_sources = list(sources) if sources else []
            if not effective_sources:
                seen_src_keys = set()
                for n in nodes:
                    if isinstance(n, dict):
                        s_ref = str(n.get("source_id") or n.get("source") or "").strip()
                        prov_ref = str(n.get("provider") or "").strip()
                        key_s = s_ref or prov_ref
                        if key_s and key_s not in seen_src_keys:
                            seen_src_keys.add(key_s)
                            effective_sources.append(
                                {
                                    "source_id": s_ref if s_ref.startswith("src_") else f"src_{hashlib.sha256(f'{run_id}:{key_s}'.encode('utf-8')).hexdigest()[:12]}",
                                    "url": s_ref if "://" in s_ref else f"bundle://{fixture_id}/{key_s}",
                                    "provider": prov_ref or "bundle_node_source",
                                    "epistemic_tag": str(n.get("epistemic_tag") or n.get("epistemic_status") or "EXTRACTED"),
                                }
                            )
                if not effective_sources:
                    effective_sources.append(
                        {
                            "source_id": f"src_{hashlib.sha256(f'{run_id}:bundle'.encode('utf-8')).hexdigest()[:12]}",
                            "url": f"bundle://runs/{run_id}/input_bundle.json",
                            "provider": "pony_bundle_manifest",
                            "epistemic_tag": "EXTRACTED",
                        }
                    )

            if effective_sources:
                seen_source_ids: Dict[str, str] = {}
                for item in effective_sources:
                    if isinstance(item, str):
                        url = item.strip()
                        if not url:
                            continue
                        source_id = f"src_{hashlib.sha256(f'{run_id}:{url}'.encode('utf-8')).hexdigest()[:12]}"
                        provider = url.split("/")[2] if "://" in url else url.split()[0]
                        pub_utc = None
                        cap_utc = now_utc
                        valid = 1
                        c_sha = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
                        tag = "EXTRACTED"
                    elif isinstance(item, dict):
                        url = str(item.get("url") or item.get("source") or item.get("name") or "").strip()
                        if not url:
                            continue
                        source_id = str(item.get("source_id") or f"src_{hashlib.sha256(f'{run_id}:{url}'.encode('utf-8')).hexdigest()[:12]}")
                        provider = str(item.get("provider") or (url.split("/")[2] if "://" in url else "web"))
                        pub_utc = item.get("published_at_utc") or item.get("published_at")
                        cap_utc = str(item.get("captured_at_utc") or item.get("captured_at") or now_utc)
                        valid = int(item.get("as_of_valid", 1))
                        c_sha = str(item.get("content_sha256") or hashlib.sha256(url.encode("utf-8")).hexdigest()[:16])
                        tag = str(item.get("epistemic_tag", "EXTRACTED"))
                        if tag not in VALID_EPISTEMIC_STATUS:
                            tag = "EXTRACTED"
                    else:
                        continue

                    pub_dt = _parse_utc_dt(pub_utc)
                    if pub_dt is not None and run_as_of_dt is not None and pub_dt > run_as_of_dt:
                        valid = 0

                    if source_id in seen_source_ids:
                        if seen_source_ids[source_id] == url:
                            continue
                        suffix_h = hashlib.sha256(f"{run_id}:{source_id}:{url}".encode("utf-8")).hexdigest()[:6]
                        source_id = f"{source_id}_{suffix_h}"
                    seen_source_ids[source_id] = url

                    conn.execute(
                        """
                        INSERT OR REPLACE INTO source_registry
                        (source_id, run_id, url, provider, published_at_utc, captured_at_utc, as_of_valid, content_sha256, epistemic_tag)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (source_id, run_id, url, provider, pub_utc, cap_utc, valid, c_sha, tag),
                    )
                    loaded_sources += 1

            # 2. Insert explicit observations (always clear prior observations for this run first)
            conn.execute("DELETE FROM observations WHERE run_id = ?", (run_id,))
            if observations:
                for obs in observations:
                    if not isinstance(obs, dict):
                        continue
                    subj = str(obs.get("subject_id", ""))
                    metric = str(obs.get("metric", ""))
                    period = str(obs.get("period", "FT_90"))
                    obs_id = str(obs.get("observation_id") or f"obs_{hashlib.sha256(f'{run_id}:{subj}:{metric}:{period}'.encode('utf-8')).hexdigest()[:14]}")
                    val = _safe_finite_float_or_none(obs.get("value"))
                    prov = str(obs.get("provider", "extractor"))
                    pub_utc = obs.get("published_at_utc")
                    cap_utc = str(obs.get("captured_at_utc", now_utc))
                    tag = str(obs.get("epistemic_tag", "EXTRACTED"))
                    if tag not in VALID_EPISTEMIC_STATUS:
                        tag = "EXTRACTED"
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO observations
                        (observation_id, fixture_id, run_id, subject_id, metric, value, period, provider, published_at_utc, captured_at_utc, epistemic_tag)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (obs_id, fixture_id, run_id, subj, metric, val, period, prov, pub_utc, cap_utc, tag),
                    )
                    loaded_observations += 1

            # 3. Insert nodes with full metadata retention and embedded observation harvesting
            declared_ids = set()
            for node in nodes:
                nid = str(node["node_id"])
                ntype = str(node.get("node_type", "tactical"))
                # Prune disconnected market_target nodes if edges are present, retaining canonical market nodes
                is_canonical_cat = (nid.startswith("cat_") and len(nid) <= 6) or ntype == "canonical_market"
                if normalized_edges and ("market" in ntype.lower() or nid.startswith(("cat_", "mkt_"))) and nid not in edge_endpoints and not is_canonical_cat:
                    continue
                declared_ids.add(nid)
                loaded_nodes += 1
                raw_ntag = node.get("epistemic_tag") or node.get("epistemic_status") or "EXTRACTED"
                tag = raw_ntag if raw_ntag in VALID_EPISTEMIC_STATUS else "AMBIGUOUS"

                # Retain full payload and any top-level metadata fields without dropping anything
                payload = dict(node.get("payload") or {})
                reserved_keys = {
                    "node_id",
                    "fixture_id",
                    "node_type",
                    "label",
                    "epistemic_tag",
                    "payload",
                    "payload_json",
                    "source_id",
                    "updated_at_utc",
                }
                for k, v in node.items():
                    if k not in reserved_keys and k not in payload:
                        payload[k] = v

                # If node contains embedded observations, persist them into observations table as well
                node_obs = node.get("observations")
                if isinstance(node_obs, list):
                    for nobs in node_obs:
                        if isinstance(nobs, dict):
                            n_subj = str(nobs.get("subject_id") or nid)
                            n_metric = str(nobs.get("metric", ""))
                            n_period = str(nobs.get("period", "FT_90"))
                            n_obs_id = str(nobs.get("observation_id") or f"obs_{hashlib.sha256(f'{run_id}:{n_subj}:{n_metric}:{n_period}'.encode('utf-8')).hexdigest()[:14]}")
                            n_val = _safe_finite_float_or_none(nobs.get("value"))
                            n_prov = str(nobs.get("provider", "node_extractor"))
                            n_tag = str(nobs.get("epistemic_tag", tag))
                            if n_tag not in VALID_EPISTEMIC_STATUS:
                                n_tag = "EXTRACTED"
                            conn.execute(
                                """
                                INSERT OR REPLACE INTO observations
                                (observation_id, fixture_id, run_id, subject_id, metric, value, period, provider, published_at_utc, captured_at_utc, epistemic_tag)
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                                """,
                                (n_obs_id, fixture_id, run_id, n_subj, n_metric, n_val, n_period, n_prov, nobs.get("published_at_utc"), now_utc, n_tag),
                            )
                            loaded_observations += 1

                conn.execute(
                    """
                    INSERT OR REPLACE INTO nodes (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        nid,
                        fixture_id,
                        run_id,
                        ntype,
                        node.get("label", nid),
                        tag,
                        json.dumps(payload, ensure_ascii=False),
                        node.get("source_id"),
                        now_utc,
                    ),
                )

            # 4. Insert endpoints and edges
            for src_ep, tgt_ep, e in normalized_edges:
                for ep in (src_ep, tgt_ep):
                    if ep not in declared_ids:
                        declared_ids.add(ep)
                        loaded_nodes += 1
                        ep_type = "market_target" if ep.startswith(("cat_", "mkt_")) else "tactical"
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO nodes (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                            VALUES (?, ?, ?, ?, ?, 'CALCULATED', '{}', NULL, ?)
                            """,
                            (ep, fixture_id, run_id, ep_type, ep, now_utc),
                        )
                rel, polarity = _normalize_edge_relation_and_polarity(
                    e.get("relation") or e.get("mechanism") or "supports",
                    e.get("polarity"),
                )
                raw_etag = e.get("epistemic_tag") or e.get("epistemic_status") or "EXTRACTED"
                tag = raw_etag if raw_etag in VALID_EPISTEMIC_STATUS else "INFERRED"
                edge_id = hashlib.sha256(f"{run_id}:{src_ep}:{rel}:{tgt_ep}".encode("utf-8")).hexdigest()[:14]
                raw_w = _safe_finite_float_or_none(e.get("weight"))
                if raw_w is None:
                    raw_w = _safe_finite_float_or_none(e.get("impact_weight"))
                if raw_w is None:
                    raw_w = _safe_finite_float_or_none(e.get("confidence"))
                edge_weight = raw_w if raw_w is not None else 1.0
                try:
                    raw_sn = e.get("sample_n")
                    edge_sample_n = int(raw_sn) if (raw_sn is not None and not isinstance(raw_sn, bool)) else 10
                except (ValueError, TypeError):
                    edge_sample_n = 10
                conn.execute(
                    """
                    INSERT OR REPLACE INTO causal_edges
                    (edge_id, fixture_id, run_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n, source_id, created_at_utc)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        edge_id,
                        fixture_id,
                        run_id,
                        src_ep,
                        tgt_ep,
                        rel,
                        edge_weight,
                        polarity,
                        tag,
                        e.get("why", e.get("mechanism_why", "")),
                        e.get("counter_hypothesis", ""),
                        edge_sample_n,
                        e.get("source_id"),
                        now_utc,
                    ),
                )

            # 5. Scaffold all 40 canonical market nodes (Solution 3 / Feature 7)
            from .catalog_40 import CANONICAL_40_MARKETS
            for spec in CANONICAL_40_MARKETS:
                cid = f"cat_{spec.category_id}"
                if cid not in declared_ids:
                    declared_ids.add(cid)
                    loaded_nodes += 1
                    c_payload = json.dumps({
                        "category_id": spec.category_id,
                        "key": spec.key,
                        "family": spec.family,
                        "is_player_market": spec.is_player_market,
                        "settlement_rule_id": spec.settlement_rule_id,
                    })
                    conn.execute(
                        """
                        INSERT OR REPLACE INTO nodes
                        (node_id, fixture_id, run_id, node_type, label, epistemic_tag, payload_json, source_id, updated_at_utc)
                        VALUES (?, ?, ?, 'canonical_market', ?, 'EXTRACTED', ?, NULL, ?)
                        """,
                        (
                            cid,
                            fixture_id,
                            run_id,
                            f"Mercado Canónico {spec.category_id}: {spec.key} ({spec.family})",
                            c_payload,
                            now_utc,
                        ),
                    )

            # 6. Scaffold default causal connections from macro context to canonical market nodes
            ref_node_id: Optional[str] = None
            for n in nodes:
                nid_u = str(n.get("node_id", "")).upper()
                lbl_u = str(n.get("label", "")).upper()
                nt_u = str(n.get("node_type", "")).upper()
                if "REFEREE" in nid_u or "REFEREE" in nt_u or "ARBITRO" in lbl_u or "ÁRBITRO" in lbl_u:
                    ref_node_id = str(n["node_id"])
                    break

            scaffolded_edges = 0
            targeted_cats = set()
            for ep in edge_endpoints:
                m_ep = re.match(r"^(?:cat|mkt)_(\d{2})(?:_|\b)", str(ep).lower())
                if m_ep:
                    targeted_cats.add(f"cat_{m_ep.group(1)}")

            if ref_node_id:
                for dcat in ("cat_09", "cat_10", "cat_26", "cat_27", "cat_28"):
                    if dcat not in edge_endpoints and dcat not in targeted_cats:
                        edge_id = hashlib.sha256(f"{run_id}:{ref_node_id}:enabled:{dcat}".encode("utf-8")).hexdigest()[:14]
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO causal_edges
                            (edge_id, fixture_id, run_id, source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n, source_id, created_at_utc)
                            VALUES (?, ?, ?, ?, ?, 'enabled', 0.85, 1, 'EXTRACTED', 'Criterio disciplinario arbitral influye en tarjetas y faltas', '', 15, NULL, ?)
                            """,
                            (edge_id, fixture_id, run_id, ref_node_id, dcat, now_utc),
                        )
                        edge_endpoints.add(dcat)
                        scaffolded_edges += 1
        return {
            "nodes_loaded": loaded_nodes,
            "edges_loaded": len(normalized_edges) + scaffolded_edges,
            "explicit_edges_loaded": len(normalized_edges),
            "scaffolded_edges_loaded": scaffolded_edges,
            "sources_loaded": loaded_sources,
            "observations_loaded": loaded_observations,
        }

    def get_sources(self, run_id: str) -> List[Dict[str, Any]]:
        """Returns all registered sources for run_id from source_registry."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT source_id, run_id, url, provider, published_at_utc, captured_at_utc, as_of_valid, content_sha256, epistemic_tag "
                "FROM source_registry WHERE run_id = ?",
                (run_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_observations(self, run_id: str, fixture_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Returns all recorded observations for run_id (and optionally fixture_id) from observations table."""
        with self._connect() as conn:
            if fixture_id:
                rows = conn.execute(
                    "SELECT observation_id, fixture_id, run_id, subject_id, metric, value, period, provider, published_at_utc, captured_at_utc, epistemic_tag "
                    "FROM observations WHERE run_id = ? AND fixture_id = ?",
                    (run_id, fixture_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT observation_id, fixture_id, run_id, subject_id, metric, value, period, provider, published_at_utc, captured_at_utc, epistemic_tag "
                    "FROM observations WHERE run_id = ?",
                    (run_id,),
                ).fetchall()
        return [dict(r) for r in rows]

    def compute_market_graph_support(
        self,
        fixture_id: str,
        run_id: str,
        conn: Optional[sqlite3.Connection] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """
        Graph -> Selector bridge v3.6 (Graphify + Causal-Memory + Signed 2-Hop & 3-Hop Flow + Instinct 06 + Tactical Traps):
        For every target node (markets included) computes:
          direct_pos  = sum(w_eff) over incoming positive edges (modulated by epistemic_tag, relation, sample_n, counter_hypothesis)
          direct_neg  = sum(w_eff) over incoming negative edges (prevented/contradicts)
          two_hop     = 0.50 * sum(pol_uv * w_uv * tanh(0.60 * (in_pos[u] - 0.85 * in_neg[u])))
          three_hop   = 0.25 * sum(pol_uv * w_uv * tanh(0.50 * two_hop_net[u]))
          raw         = direct_pos + two_hop + three_hop - direct_neg
          graph_support = clamp(0.55 + 0.43 * tanh(0.85 * raw), 0.05, 0.98) if raw >= 0
                          else clamp(0.55 * exp(1.15 * raw), 0.05, 0.55)
        Also detects active shot-blocking duel nodes (`inst_06_blocked_shots_split`) and structural `tactical_traps`.
        """
        cm = nullcontext(conn) if conn is not None else self._connect()
        with cm as conn:
            nodes = self._fetch_nodes_for_run(conn, fixture_id, run_id, "node_id, node_type, label")
            edges = conn.execute(
                """
                SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, counter_hypothesis, sample_n
                FROM causal_edges
                WHERE fixture_id = ? AND run_id = ?
                """,
                (fixture_id, run_id),
            ).fetchall()
            fix_row = conn.execute(
                "SELECT home_team, away_team FROM fixtures WHERE fixture_id = ?",
                (fixture_id,),
            ).fetchone()
            obs_rows = conn.execute(
                "SELECT subject_id, metric, value FROM observations WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchall()

        in_pos: Dict[str, float] = {}
        in_neg: Dict[str, float] = {}
        incoming_edges_by_target: Dict[str, List[Tuple[str, float, int]]] = {}
        n_edges: Dict[str, int] = {}
        edge_tuples: List[Tuple[str, str, float, int]] = []
        for e in edges:
            v = str(e["target_node_id"])
            u = str(e["source_node_id"])
            pol = 1 if int(e["polarity"]) > 0 else -1
            w = _effective_edge_weight(
                weight=float(e["weight"]),
                epistemic_tag=str(e["epistemic_tag"]),
                relation=str(e["relation"]),
                sample_n=int(e["sample_n"] or 0),
                counter_hypothesis=str(e["counter_hypothesis"] or ""),
            )
            edge_tuples.append((u, v, w, pol))
            n_edges[v] = n_edges.get(v, 0) + 1
            incoming_edges_by_target.setdefault(v, []).append((u, w, pol))
            if pol > 0:
                in_pos[v] = in_pos.get(v, 0.0) + w
            else:
                in_neg[v] = in_neg.get(v, 0.0) + w

        inhibited_nodes = {nid for nid in (set(in_pos) | set(in_neg)) if in_neg.get(nid, 0.0) > in_pos.get(nid, 0.0) + 1e-6}
        has_shot_block_duel = False
        has_explicit_block_signal = False
        has_block_collapse_mismatch = False
        has_def_crisis = False
        player_node_slugs: Dict[str, List[str]] = {}
        player_full_slug: Dict[str, str] = {}
        for n in nodes:
            raw_nid = str(n["node_id"])
            ntype_u = str(n["node_type"]).upper()
            raw_lbl = str(n["label"])
            if raw_nid.upper().startswith("N_PLAYER_") or ntype_u in ("PLAYER", "PLAYER_ROLE"):
                slugs: List[str] = []
                lbl_head = re.split(r"\s*(?:\(|:|,|\[|\s-\s)", raw_lbl, maxsplit=1)[0].strip()
                lbl_slug = _slugify_ascii(lbl_head)
                if lbl_slug:
                    slugs.append(lbl_slug)
                    player_full_slug[raw_nid] = lbl_slug
                nid_body = re.sub(r"^N_PLAYER_", "", raw_nid, flags=re.IGNORECASE)
                nid_slug = _slugify_ascii(nid_body)
                if nid_slug and nid_slug not in slugs:
                    slugs.append(nid_slug)
                if slugs:
                    player_node_slugs[raw_nid] = slugs

            if raw_nid in inhibited_nodes:
                continue
            nid_u = raw_nid.upper()
            lbl_u = raw_lbl.upper()
            if (
                any(k in nid_u or k in lbl_u for k in ("BLOWOUT", "DEFENSIVE_COLLAPSE", "GOLEADA"))
                and not any(neg in nid_u or neg in lbl_u for neg in ("NO BLOWOUT", "NO_BLOWOUT", "SIN GOLEADA", "SIN_GOLEADA"))
            ):
                has_block_collapse_mismatch = True
            if (
                any(k in nid_u or k in lbl_u for k in ("DEF_CRISIS", "3_CBS_OUT", "DEFENSIVE_COLLAPSE", "3_CENTRALES"))
                and not any(neg in nid_u or neg in lbl_u for neg in ("NO_DEF_CRISIS", "SIN_CRISIS"))
            ):
                has_def_crisis = True
            if any(neg in nid_u or neg in lbl_u for neg in ("SIN BLOQUE", "SIN_BLOQUE", "NO BLOCK", "NO_BLOCK", "NO SHOT BLOCK")):
                continue
            explicit_blk = (
                "LOW_BLOCK" in nid_u
                or "LOW_BLOCK" in lbl_u
                or "LOW BLOCK" in lbl_u
                or "SHOT_BLOCK" in nid_u
                or "SHOT_BLOCK" in lbl_u
                or "SHOT BLOCK" in lbl_u
                or "BLOQUE BAJO" in lbl_u
                or "BLOQUE_BAJO" in nid_u
                or "BLOQUE_BAJO" in lbl_u
                or "BLOQUEO" in lbl_u
            )
            if explicit_blk:
                has_explicit_block_signal = True
                has_shot_block_duel = True
            elif (
                "BLOCK" in nid_u
                or ("BLOQUE" in lbl_u and any(w in lbl_u for w in ("SHOT", "REMAT", "TIRO", "BAJO", "COMPACT")))
            ):
                has_shot_block_duel = True
        if has_block_collapse_mismatch and not has_explicit_block_signal:
            has_shot_block_duel = False

        tactical_traps = _detect_tactical_traps(nodes, edges)

        # Determine dominant_side ("home" or "away") from observations, tactical/context nodes, and volume edges
        home_dom_score = 0.0
        away_dom_score = 0.0
        h_name_raw = str(fix_row["home_team"] if fix_row else "")
        a_name_raw = str(fix_row["away_team"] if fix_row else "")
        if not h_name_raw and "_vs_" in fixture_id:
            hp, ap = fixture_id.lower().split("_vs_", 1)
            h_name_raw = re.sub(r"^fix_", "", hp).replace("_", " ")
            a_name_raw = re.sub(r"_\d{4}-\d{2}-\d{2}$", "", ap).replace("_", " ")
        h_dom_toks = {t.upper() for t in expand_team_alias_tokens(h_name_raw)} | {
            t.upper() for t in h_name_raw.replace("_", " ").split() if len(t) >= 3
        }
        a_dom_toks = {t.upper() for t in expand_team_alias_tokens(a_name_raw)} | {
            t.upper() for t in a_name_raw.replace("_", " ").split() if len(t) >= 3
        }
        common_dom_toks = h_dom_toks & a_dom_toks
        h_dom_toks -= common_dom_toks
        a_dom_toks -= common_dom_toks

        for orow in obs_rows:
            subj_u = _slugify_ascii(str(orow["subject_id"] or "")).upper()
            met_l = str(orow["metric"] or "").strip().lower()
            val_f = _safe_finite_float_or_none(orow["value"])
            if val_f is None:
                continue
            subj_toks = set(subj_u.split("_"))
            is_h_obs = subj_u in ("HOME", "LOCAL") or bool(h_dom_toks and (subj_toks & h_dom_toks))
            is_a_obs = subj_u in ("AWAY", "VISITANTE") or bool(a_dom_toks and (subj_toks & a_dom_toks))
            if met_l in ("possession_share", "field_tilt"):
                if is_h_obs and val_f >= 0.55:
                    home_dom_score += 2.0 * (val_f - 0.50) * 10.0
                elif is_a_obs and val_f >= 0.55:
                    away_dom_score += 2.0 * (val_f - 0.50) * 10.0

        for n in nodes:
            raw_nid = str(n["node_id"])
            if raw_nid in inhibited_nodes:
                continue
            nid_u = _slugify_ascii(raw_nid).upper()
            lbl_u = _slugify_ascii(str(n["label"])).upper()
            head_u = re.sub(r"_(?:VS|CONTRA)_.*", "", f"{nid_u}_{lbl_u}")
            ntoks = set(head_u.split("_"))
            is_h_n = bool({"HOME", "LOCAL"} & ntoks) or bool(h_dom_toks and (ntoks & h_dom_toks) and not (ntoks & a_dom_toks))
            is_a_n = bool({"AWAY", "VISITANTE"} & ntoks) or bool(a_dom_toks and (ntoks & a_dom_toks) and not (ntoks & h_dom_toks))
            comb_u = f"{nid_u} {lbl_u}"
            if any(k in comb_u for k in ("HIGH_PRESS", "PRESION_ALTA", "GEGENPRESS", "SIEGE", "ASEDIO", "WIDE_FUNNEL", "CONTROL_DE_POSESION")):
                if is_h_n:
                    home_dom_score += 1.5
                elif is_a_n:
                    away_dom_score += 1.5
            if any(k in comb_u for k in ("LOW_BLOCK", "BLOQUE_BAJO", "REPLIEGUE", "5_ATRAS", "LINEA_DE_5", "DEF_CRISIS", "3_CBS_OUT")) and not any(
                neg in comb_u for neg in ("SIN_BLOQUE", "NO_BLOCK", "NO_DEF_CRISIS")
            ):
                if is_h_n:
                    away_dom_score += 1.5
                elif is_a_n:
                    home_dom_score += 1.5

        for tgt_k, pos_w_val in in_pos.items():
            tk_l = tgt_k.lower()
            if tk_l.startswith(("cat_11", "mkt_11", "cat_14", "mkt_14", "cat_18", "mkt_18", "cat_38", "mkt_38")):
                home_dom_score += 0.5 * pos_w_val
            elif tk_l.startswith(("cat_12", "mkt_12", "cat_15", "mkt_15", "cat_19", "mkt_19", "cat_39", "mkt_39")):
                away_dom_score += 0.5 * pos_w_val

        dominant_side = "away" if away_dom_score > home_dom_score + 0.5 else "home"

        # Precompute 1-hop net signal and 2-hop flow for every node in the graph
        net_1hop_map: Dict[str, float] = {}
        all_touched_nodes = set(in_pos.keys()) | set(in_neg.keys()) | set(incoming_edges_by_target.keys())
        for nid in all_touched_nodes:
            net_1hop_map[nid] = in_pos.get(nid, 0.0) - 0.85 * in_neg.get(nid, 0.0)

        two_hop_map: Dict[str, float] = {}
        for v, inc_list in incoming_edges_by_target.items():
            two_hop_map[v] = 0.50 * sum(
                pol_uv * w_uv * math.tanh(0.60 * net_1hop_map.get(u, 0.0))
                for u, w_uv, pol_uv in inc_list
                if abs(net_1hop_map.get(u, 0.0)) > 1e-9
            )

        # Player-specific causal support under player_cat:<cid>:<norm_slug> for player categories (17, 24, 25)
        graphed_player_cats: set[str] = set()
        player_cat_direct_edges: Dict[Tuple[str, str], List[Tuple[str, float, int]]] = {}
        player_cat_mkt_edges: Dict[Tuple[str, str], List[Tuple[str, float, int]]] = {}
        for u, v, w, pol in edge_tuples:
            if u not in player_node_slugs:
                continue
            vl = v.lower()
            m_pcat = re.match(r"^(?:cat|mkt)_(\d{2})(?:_|\b)", vl)
            if m_pcat and m_pcat.group(1) in ("17", "24", "25"):
                pcid = m_pcat.group(1)
                graphed_player_cats.add(pcid)
                if vl in (f"cat_{pcid}", f"mkt_{pcid}"):
                    player_cat_direct_edges.setdefault((pcid, u), []).append((u, w, pol))
                else:
                    player_cat_mkt_edges.setdefault((pcid, u), []).append((u, w, pol))

        player_cat_all_edges: Dict[Tuple[str, str], List[Tuple[str, float, int]]] = {}
        for key_cu in set(player_cat_direct_edges) | set(player_cat_mkt_edges):
            player_cat_all_edges[key_cu] = player_cat_direct_edges.get(key_cu) or player_cat_mkt_edges.get(key_cu, [])

        def _score_edge_subset(inc_subset: List[Tuple[str, float, int]]) -> Dict[str, Any]:
            pos = sum(w_uv for _, w_uv, pol_uv in inc_subset if pol_uv > 0)
            neg = sum(w_uv for _, w_uv, pol_uv in inc_subset if pol_uv < 0)
            two_h = 0.50 * sum(
                pol_uv * w_uv * math.tanh(0.60 * net_1hop_map.get(u, 0.0))
                for u, w_uv, pol_uv in inc_subset
                if abs(net_1hop_map.get(u, 0.0)) > 1e-9
            )
            three_h = 0.25 * sum(
                pol_uv * w_uv * math.tanh(0.50 * two_hop_map.get(u, 0.0))
                for u, w_uv, pol_uv in inc_subset
                if abs(two_hop_map.get(u, 0.0)) > 1e-9
            )
            raw_sig = pos + two_h + three_h - neg
            if raw_sig >= 0.0:
                g_sup_val = min(0.98, max(0.05, 0.55 + 0.43 * math.tanh(0.85 * raw_sig)))
            else:
                g_sup_val = min(0.55, max(0.05, 0.55 * math.exp(1.15 * raw_sig)))
            return {
                "graph_support": round(g_sup_val, 4),
                "direct_pos": round(pos, 4),
                "direct_neg": round(neg, 4),
                "two_hop_flow": round(two_h, 4),
                "three_hop_flow": round(three_h, 4),
                "raw_signal": round(raw_sig, 4),
                "n_edges": len(inc_subset),
            }

        support: Dict[str, Dict[str, Any]] = {
            "__meta__": {
                "has_shot_block_duel": has_shot_block_duel,
                "has_def_crisis": has_def_crisis,
                "total_edges": len(edges),
                "tactical_traps": tactical_traps,
                "dominant_side": dominant_side,
                "graphed_player_cats": sorted(graphed_player_cats),
            }
        }

        # Populate player_cat:<cid>:<norm_slug> without summing teammates
        slug_collisions: Dict[Tuple[str, str], int] = {}
        for (pcid, u) in player_cat_all_edges:
            for sl in player_node_slugs.get(u, []):
                slug_collisions[(pcid, sl)] = slug_collisions.get((pcid, sl), 0) + 1

        for (pcid, u), inc_sub in player_cat_all_edges.items():
            entry = _score_edge_subset(inc_sub)
            entry["player_node_id"] = u
            if u in player_full_slug:
                entry["player_label_slug"] = player_full_slug[u]
            slugs_u = player_node_slugs.get(u, [])
            for idx_s, sl in enumerate(slugs_u):
                # Always keep primary label slug; skip colliding secondary short node_id aliases
                if idx_s > 0 and slug_collisions.get((pcid, sl), 0) > 1:
                    continue
                support[f"player_cat:{pcid}:{sl}"] = dict(entry)

        for v, count in n_edges.items():
            vl = v.lower()
            m_cat_v = re.match(r"^(?:cat|mkt)_(\d{2})$", vl)
            if m_cat_v and m_cat_v.group(1) in graphed_player_cats:
                cid_v = m_cat_v.group(1)
                inc_v = incoming_edges_by_target.get(v, [])
                player_inc = [item for item in inc_v if item[0] in player_node_slugs]
                non_player_inc = [item for item in inc_v if item[0] not in player_node_slugs]
                if player_inc:
                    # Average across distinct player nodes instead of summing all teammates into cat_24/17/25
                    n_players_v = max(1, len({item[0] for item in player_inc}))
                    avg_player_inc = [(u_i, w_i / n_players_v, p_i) for u_i, w_i, p_i in player_inc]
                    entry_v = _score_edge_subset(avg_player_inc + non_player_inc)
                    entry_v["n_edges"] = count
                    support[v] = entry_v
                    continue
            support[v] = _score_edge_subset(incoming_edges_by_target.get(v, []))
        return support

    def resolve_market_graph_support(
        self,
        sel_key: str,
        cat_id: str,
        target: str,
        direction: str,
        family: str,
        graph_map: Dict[str, Any],
        line: Optional[Any] = None,
        player_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        return resolve_market_graph_support(
            sel_key=sel_key,
            cat_id=cat_id,
            target=target,
            direction=direction,
            family=family,
            graph_map=graph_map,
            line=line,
            player_name=player_name,
        )

    def export_graphify_json(
        self,
        fixture_id: str,
        run_id: str,
        out_path: Path,
        extra_out_paths: Optional[List[Path]] = None,
        conn: Optional[sqlite3.Connection] = None,
    ) -> Dict[str, int]:
        """
        Exports the run's causal hypergraph in Graphify-Labs/graphify node-link format in a single DB query.
        Assigns deterministic 5-cluster tactical communities (`community`, `community_name`) on nodes and
        `confidence_score` on links for full `graphify-mcp` parity (`get_community`, `graph_stats`, `surprises`).
        Writes to `out_path` and any `extra_out_paths`.
        """
        cm = nullcontext(conn) if conn is not None else self._connect()
        with cm as conn:
            nodes = self._fetch_nodes_for_run(conn, fixture_id, run_id, "node_id, node_type, label, epistemic_tag")
            edges = conn.execute(
                "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis, sample_n FROM causal_edges WHERE fixture_id = ? AND run_id = ?",
                (fixture_id, run_id),
            ).fetchall()

        connected_ids = {e["source_node_id"] for e in edges} | {e["target_node_id"] for e in edges}
        filtered_nodes = [
            n for n in nodes
            if not edges or (n["node_id"] in connected_ids) or str(n["node_id"]).startswith("cat_") or n["node_type"] == "canonical_market"
        ]
        node_ids = {n["node_id"] for n in filtered_nodes}
        g_nodes = [
            {
                "id": n["node_id"],
                "label": n["label"],
                "file_type": "concept",
                "source_file": f"runs/{run_id}/input_bundle.json",
                "node_type": n["node_type"],
                "epistemic_tag": n["epistemic_tag"],
            }
            for n in filtered_nodes
        ]
        # Guarantee all 40 canonical market nodes are always present in the exported graph
        from .catalog_40 import CANONICAL_40_MARKETS
        for spec in CANONICAL_40_MARKETS:
            cid = f"cat_{spec.category_id}"
            if cid not in node_ids:
                node_ids.add(cid)
                g_nodes.append(
                    {
                        "id": cid,
                        "label": f"Mercado Canónico {spec.category_id}: {spec.key} ({spec.family})",
                        "file_type": "concept",
                        "source_file": f"runs/{run_id}/input_bundle.json",
                        "node_type": "canonical_market",
                        "epistemic_tag": "EXTRACTED",
                    }
                )
        g_links = []
        for e in edges:
            for endpoint in (e["source_node_id"], e["target_node_id"]):
                if endpoint not in node_ids:
                    node_ids.add(endpoint)
                    g_nodes.append(
                        {
                            "id": endpoint,
                            "label": endpoint,
                            "file_type": "concept",
                            "source_file": f"runs/{run_id}/input_bundle.json",
                            "node_type": "market" if endpoint.startswith("mkt_") else "implicit",
                            "epistemic_tag": "INFERRED",
                        }
                    )
            conf = e["epistemic_tag"] if e["epistemic_tag"] in ("EXTRACTED", "INFERRED", "AMBIGUOUS") else "INFERRED"
            conf_score = round(
                min(
                    1.0,
                    max(
                        0.10,
                        _effective_edge_weight(
                            weight=1.0,
                            epistemic_tag=str(e["epistemic_tag"]),
                            relation=str(e["relation"]),
                            sample_n=int(e["sample_n"] or 0),
                            counter_hypothesis=str(e["counter_hypothesis"] or ""),
                        ),
                    ),
                ),
                3,
            )
            g_links.append(
                {
                    "source": e["source_node_id"],
                    "target": e["target_node_id"],
                    "relation": e["relation"],
                    "confidence": conf,
                    "confidence_score": conf_score,
                    "source_file": f"runs/{run_id}/input_bundle.json",
                    "weight": float(e["weight"]),
                    "polarity": int(e["polarity"]),
                    "rationale": e["mechanism_why"],
                    "counter_hypothesis": e["counter_hypothesis"] or "",
                    "sample_n": int(e["sample_n"] or 0),
                }
            )
        _assign_tactical_communities(g_nodes, g_links, fixture_id=fixture_id)
        communities_count = len({n.get("community") for n in g_nodes if n.get("community") is not None})
        payload = {
            "directed": True,
            "multigraph": False,
            "graph": {"fixture_id": fixture_id, "run_id": run_id, "communities_count": communities_count},
            "nodes": g_nodes,
            "links": g_links,
        }
        serialized = json.dumps(payload, indent=2, ensure_ascii=False)
        for p in [Path(out_path)] + [Path(x) for x in (extra_out_paths or [])]:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(serialized, encoding="utf-8")
        return {"nodes": len(g_nodes), "links": len(g_links), "communities": communities_count}

    def explain_node(self, fixture_id: str, node_id: str, run_id: Optional[str] = None) -> Dict[str, Any]:
        """Returns node metadata plus all incoming and outgoing causal edges."""
        with self._connect() as conn:
            if run_id:
                node_row = conn.execute(
                    "SELECT node_id, node_type, label, epistemic_tag, payload_json FROM nodes WHERE fixture_id = ? AND run_id = ? AND node_id = ?",
                    (fixture_id, run_id, node_id),
                ).fetchone() or conn.execute(
                    "SELECT node_id, node_type, label, epistemic_tag, payload_json FROM nodes WHERE fixture_id = ? AND run_id = '' AND node_id = ?",
                    (fixture_id, node_id),
                ).fetchone()
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis FROM causal_edges WHERE fixture_id = ? AND run_id = ? AND (source_node_id = ? OR target_node_id = ?)",
                    (fixture_id, run_id, node_id, node_id),
                ).fetchall()
            else:
                node_row = conn.execute(
                    "SELECT node_id, node_type, label, epistemic_tag, payload_json FROM nodes WHERE fixture_id = ? AND node_id = ? ORDER BY updated_at_utc DESC LIMIT 1",
                    (fixture_id, node_id),
                ).fetchone()
                edges = conn.execute(
                    "SELECT source_node_id, target_node_id, relation, weight, polarity, epistemic_tag, mechanism_why, counter_hypothesis FROM causal_edges WHERE fixture_id = ? AND (source_node_id = ? OR target_node_id = ?)",
                    (fixture_id, node_id, node_id),
                ).fetchall()
        return {
            "node": dict(node_row) if node_row else {"node_id": node_id, "status": "IMPLICIT_OR_MARKET_NODE"},
            "incoming": [dict(e) for e in edges if e["target_node_id"] == node_id],
            "outgoing": [dict(e) for e in edges if e["source_node_id"] == node_id],
        }

    def persist_run_outputs(
        self,
        run_id: str,
        evaluated: List[Dict[str, Any]],
        comparisons: List[Dict[str, Any]],
        selected: List[Dict[str, Any]],
        coverage_certificate: Dict[str, Any],
        dependency_matrix: List[Dict[str, Any]],
        receipt_sha256: str,
    ) -> None:
        """Persists predictions, comparisons and pick decisions in one transaction (used by post-mortem/Dream)."""
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute("DELETE FROM predictions WHERE run_id = ?", (run_id,))
            conn.execute("DELETE FROM comparisons WHERE run_id = ?", (run_id,))
            for c in evaluated:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO predictions (run_id, market_key, category_id, selection_key, line, direction, probability_mass, push_mass, expected_stat, mc_std_error, ci_low, ci_high, status)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MODEL_READY')
                    """,
                    (
                        run_id,
                        c.get("market_title", c["selection_key"]),
                        c.get("category_id", ""),
                        c["selection_key"],
                        c.get("line"),
                        c.get("direction"),
                        float(c.get("probability", 0.0)),
                        float(c.get("push_probability", 0.0)),
                        float(c.get("expected_stat", 0.0)),
                        float(c.get("uncertainty_bands", {}).get("monte_carlo_se", 0.0)),
                        float(c.get("ci_95_low", 0.0)),
                        float(c.get("ci_95_high", 0.0)),
                    ),
                )
            for cmp in comparisons:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO comparisons (run_id, id_a, id_b, preference, supporting_evidence, contrary_evidence, unresolved)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (run_id, cmp["id_a"], cmp["id_b"], cmp["preference"], cmp["supporting_evidence"], cmp["contrary_evidence"], int(cmp["unresolved"])),
                )
            conn.execute(
                """
                INSERT OR REPLACE INTO pick_decisions (run_id, selected_ids_json, reasons_json, coverage_certificate_json, dependencies_json, created_at_utc)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    json.dumps([s["selection_key"] for s in selected]),
                    json.dumps(coverage_certificate.get("razones_y_limites", []), ensure_ascii=False),
                    json.dumps(coverage_certificate, ensure_ascii=False),
                    json.dumps(dependency_matrix, ensure_ascii=False),
                    now_utc,
                ),
            )
            conn.execute(
                "UPDATE runs SET status = 'PIPELINE_COMPLETE', receipt_sha256 = ? WHERE run_id = ?",
                (receipt_sha256, run_id),
            )

    def list_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT r.run_id, r.fixture_id, r.as_of_utc, r.status, r.receipt_sha256, f.home_team, f.away_team, f.competition, f.kickoff_utc
                FROM runs r LEFT JOIN fixtures f ON f.fixture_id = r.fixture_id
                ORDER BY r.as_of_utc DESC LIMIT ?
                """,
                (int(limit),),
            ).fetchall()
        return [dict(r) for r in rows]

    def upsert_prompt_cache(
        self,
        prompt_name: str,
        item_type: str,
        source_path: str,
        content_sha256: str,
        version_label: str = "v3.6",
        langfuse_synced: bool = True,
    ) -> None:
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO prompt_cache (prompt_name, item_type, source_path, content_sha256, version_label, langfuse_synced, updated_at_utc)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (prompt_name, item_type, source_path, content_sha256, version_label, 1 if langfuse_synced else 0, now_utc),
            )

    def list_prompt_cache(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT prompt_name, item_type, source_path, content_sha256, version_label, langfuse_synced, updated_at_utc FROM prompt_cache ORDER BY item_type, prompt_name"
            ).fetchall()
        return [dict(r) for r in rows]


def _is_subsequence(short: str, long: str) -> bool:
    it = iter(long)
    return all(ch in it for ch in short)


def _player_slug_matches(q_slug: str, c_slug: str, c_full_slug: str = "") -> bool:
    if not q_slug or not c_slug:
        return False
    if q_slug == c_slug:
        return True
    qt = [t for t in q_slug.split("_") if t]
    ct = [t for t in c_slug.split("_") if t]
    ft = [t for t in c_full_slug.split("_") if t] if c_full_slug else ct
    if not qt or not ct:
        return False

    # Check compatibility of first names whenever both full names have >= 2 tokens
    def _first_name_compatible(a_first: str, b_first: str) -> bool:
        if a_first == b_first:
            return True
        if a_first.startswith(b_first) or b_first.startswith(a_first):
            return True
        if len(a_first) >= 4 and len(b_first) >= 4:
            if _is_subsequence(a_first, b_first) or _is_subsequence(b_first, a_first):
                return True
        return False

    if len(qt) >= 2 and len(ft) >= 2:
        # Surname must align (either exact last token or multi-word surname suffix match)
        if qt[-1] != ft[-1]:
            return False
        if len(qt[-1]) < 4:
            return False
        return _first_name_compatible(qt[0], ft[0])

    # Single-token query or single-token candidate (e.g. "haaland" vs "erling_haaland" or "tzolis" vs "christos_tzolis")
    if len(qt) == 1 and len(qt[0]) >= 4:
        return qt[0] in ct or qt[0] in ft
    if len(ct) == 1 and len(ct[0]) >= 4 and len(qt) >= 2:
        if ct[0] != qt[-1]:
            return False
        if len(ft) >= 2:
            return _first_name_compatible(qt[0], ft[0])
        return True
    return False


def _extract_player_query_slug(
    sel_key: str,
    cat_id: str,
    target: str,
    player_name: Optional[str] = None,
) -> Tuple[str, bool]:
    generic_targets = {
        "",
        "home",
        "away",
        "local",
        "visitante",
        "match",
        "total",
        "player",
        "team",
        "over",
        "under",
        "shots",
        "sot",
        "saves",
    }
    if player_name and str(player_name).strip():
        p_slug = _slugify_ascii(str(player_name))
        if p_slug and p_slug not in generic_targets:
            return p_slug, True
    tgt_slug = _slugify_ascii(str(target or ""))
    if tgt_slug and tgt_slug not in generic_targets:
        return tgt_slug, True
    s_raw = _slugify_ascii(str(sel_key or ""))
    if s_raw.startswith((f"mkt_{cat_id}_", f"cat_{cat_id}_")):
        body = re.sub(rf"^(?:mkt|cat)_{re.escape(cat_id)}_(?:player_)?(?:shots_|sot_|saves_)?", "", s_raw)
        body = re.sub(r"(?:^|_)(?:over|under|o|u)(?:_\d+(?:_\d+)?)?(?:_(?:shots|sot|saves))?$", "", body)
        body = re.sub(r"_(?:shots|sot|saves)$", "", body)
        body = body.strip("_")
        if body and body not in generic_targets:
            return body, True
    return "", False


def resolve_market_graph_support(
    sel_key: str,
    cat_id: str,
    target: str,
    direction: str,
    family: str,
    graph_map: Dict[str, Any],
    line: Optional[Any] = None,
    player_name: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Hierarchical causal support resolution (Sistema K / Graphify / Feature 5):
    Resolves causal support for a market offer by checking candidates in order of specificity:
    1. sel_key
    2. mkt_{cat_id}_{target}_{direction}_{line}
    3. cat_{cat_id}_{target}_{direction}_{line}
    4. mkt_{cat_id}_{target}_{direction}
    5. cat_{cat_id}_{target}_{direction}
    6. player_cat:{cat_id}:{norm_player} (for Cat 17/24 or Cat 25 with explicit player)
    7. cat_{cat_id}_{direction}
    8. cat_{cat_id}_{target}
    9. cat_{cat_id}
    10. mkt_{cat_id}
    11. fam_{family}_{direction}
    12. fam_{family}
    When `cat_id` is present in `__meta__.graphed_player_cats`, Cat 17/24 (and Cat 25 with explicit player)
    will NOT leak teammates' generic `cat_{cid}` support; un-graphed players return None (`graph_orphan=True`).
    """
    if not graph_map or not isinstance(graph_map, dict):
        return None

    cid = str(cat_id or "").zfill(2)
    tgt = str(target or "").strip().lower()
    direc = str(direction or "").strip().lower()
    fam = str(family or "").strip().lower()

    meta_obj = graph_map.get("__meta__")
    graphed_player_cats: set[str] = set()
    if isinstance(meta_obj, dict):
        raw_gpc = meta_obj.get("graphed_player_cats")
        if raw_gpc is None:
            raw_gpc = meta_obj.get("graphed_player_categories")
        if isinstance(raw_gpc, (list, tuple, set)):
            graphed_player_cats = {str(x).zfill(2) for x in raw_gpc}

    player_slug, has_explicit_player = _extract_player_query_slug(
        sel_key=sel_key,
        cat_id=cid,
        target=tgt,
        player_name=player_name,
    )

    # Determine line string (either from explicit argument or extracted from sel_key)
    l_raw: Optional[str] = str(line).strip() if line is not None else None
    if l_raw is None and sel_key:
        prefix_mkt = f"mkt_{cid}_{tgt}_{direc}_"
        prefix_cat = f"cat_{cid}_{tgt}_{direc}_"
        s_lower = str(sel_key).strip().lower()
        if s_lower.startswith(prefix_mkt):
            l_raw = str(sel_key).strip()[len(prefix_mkt):]
        elif s_lower.startswith(prefix_cat):
            l_raw = str(sel_key).strip()[len(prefix_cat):]

    l_str = l_raw.replace(".", "_") if l_raw else None
    l_dot = l_raw.replace("_", ".") if l_raw else None

    exact_candidates: List[str] = []
    if sel_key:
        exact_candidates.append(str(sel_key).strip())

    # Line-specific candidates (including signed handicap aliases m1_75 / minus_1_75 / p1_5 / plus_1_5)
    line_variants: List[str] = []
    if l_raw:
        for lv_cand in (l_str, l_dot):
            if lv_cand and lv_cand not in line_variants:
                line_variants.append(lv_cand)
        lf_parsed = _safe_finite_float_or_none(l_dot)
        if lf_parsed is not None:
            abs_f = abs(lf_parsed)
            abs_tok = (f"{abs_f:g}" if abs_f != int(abs_f) else f"{abs_f:.1f}").replace(".", "_")
            if lf_parsed < 0:
                for sv in (f"m{abs_tok}", f"minus_{abs_tok}", f"neg_{abs_tok}"):
                    if sv not in line_variants:
                        line_variants.append(sv)
            elif lf_parsed > 0 and cid == "06":
                for sv in (f"p{abs_tok}", f"plus_{abs_tok}"):
                    if sv not in line_variants:
                        line_variants.append(sv)

    if cid and tgt and line_variants:
        for lv_v in line_variants:
            if direc:
                exact_candidates.append(f"mkt_{cid}_{tgt}_{direc}_{lv_v}")
                exact_candidates.append(f"cat_{cid}_{tgt}_{direc}_{lv_v}")
            if cid == "06":
                exact_candidates.append(f"mkt_{cid}_{tgt}_{lv_v}")
                exact_candidates.append(f"cat_{cid}_{tgt}_{lv_v}")

    # Market & Category with target and direction
    if cid and tgt and direc:
        exact_candidates.append(f"mkt_{cid}_{tgt}_{direc}")
        exact_candidates.append(f"cat_{cid}_{tgt}_{direc}")

    def _package_support(val: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(val, dict):
            return None
        n_edges = int(val.get("n_edges") or 0)
        if n_edges <= 0:
            return None
        res = dict(val)
        sup = res.get("graph_support")
        if sup is None:
            sup = res.get("causal_support", 0.70)
        res["graph_support"] = float(sup)
        res["causal_support"] = float(sup)

        flow = res.get("flow_bridge_score")
        if flow is None:
            flow = res.get("two_hop_flow", 0.0)
        res["flow_bridge_score"] = float(flow)
        res["two_hop_flow"] = float(flow)
        res.setdefault("has_contradiction", bool(res.get("has_contradiction", False)))
        res.setdefault("n_edges", n_edges)
        res.setdefault("support_source", "direct")
        return res

    def _norm(s: Any) -> str:
        return str(s or "").strip().lower().replace(".", "_")

    # Normalized lookup map for case- and delimiter-insensitive matching
    norm_map: Dict[str, Dict[str, Any]] = {}
    for k, v in graph_map.items():
        if isinstance(v, dict):
            nk = _norm(k)
            if nk not in norm_map or int(v.get("n_edges") or 0) > int(norm_map[nk].get("n_edges") or 0):
                norm_map[nk] = v

    def _lookup_cand(cand: str) -> Optional[Dict[str, Any]]:
        if not cand:
            return None
        val = graph_map.get(cand)
        res = _package_support(val)
        if res is not None:
            return res
        cand_alt = cand.replace(".", "_") if "." in cand else cand.replace("_", ".")
        val_alt = graph_map.get(cand_alt)
        res = _package_support(val_alt)
        if res is not None:
            return res
        val_norm = norm_map.get(_norm(cand))
        res = _package_support(val_norm)
        if res is not None:
            res.setdefault("support_source", "direct")
            return res
        return None

    def _lookup_player_cat(target_cid: str, p_slug: str) -> Optional[Dict[str, Any]]:
        if not p_slug:
            return None
        direct_key = f"player_cat:{target_cid}:{p_slug}"
        direct_res = _package_support(graph_map.get(direct_key) or norm_map.get(_norm(direct_key)))
        if direct_res is not None:
            direct_res["support_source"] = "player_specific"
            return direct_res
        prefix = f"player_cat:{target_cid}:"
        matched: List[Tuple[str, Dict[str, Any]]] = []
        matched_nodes: set[str] = set()
        for gk, gv in graph_map.items():
            if not isinstance(gk, str) or not gk.startswith(prefix) or not isinstance(gv, dict):
                continue
            cand_slug = gk[len(prefix):]
            c_full = str(gv.get("player_label_slug") or "")
            if _player_slug_matches(p_slug, cand_slug, c_full):
                pkg = _package_support(gv)
                if pkg is not None:
                    matched.append((gk, pkg))
                    nid_ref = str(gv.get("player_node_id") or c_full or cand_slug)
                    matched_nodes.add(nid_ref)
        if len(matched_nodes) == 1 and matched:
            best = matched[0][1]
            best["support_source"] = "player_specific"
            return best
        return None

    # 1. Exact mkt_* / sel_key lookup first
    for cand in exact_candidates:
        hit = _lookup_cand(cand)
        if hit is not None:
            return hit

    # 2. Player-specific lookup (Cat 17, Cat 24, or Cat 25 with explicit player)
    enforce_player_specificity = (cid in ("17", "24")) or (cid == "25" and has_explicit_player)
    if enforce_player_specificity and player_slug:
        p_hit = _lookup_player_cat(cid, player_slug)
        if p_hit is not None:
            return p_hit

    # If graph has explicit N_PLAYER_* edges for this player category, never leak teammates' cat_XX support!
    if enforce_player_specificity and cid in graphed_player_cats:
        sibling_p_cands = {"17": ["24"], "24": ["17"], "25": []}.get(cid, [])
        if player_slug:
            for sib_cid in sibling_p_cands:
                sib_p_hit = _lookup_player_cat(sib_cid, player_slug)
                if sib_p_hit is not None:
                    sib_p_hit["graph_support"] = round(float(sib_p_hit["graph_support"]) * 0.90, 4)
                    sib_p_hit["causal_support"] = round(float(sib_p_hit["causal_support"]) * 0.90, 4)
                    sib_p_hit["support_source"] = "family_inherited"
                    sib_p_hit["inherited_from_category"] = sib_cid
                    return sib_p_hit
        return None

    spec_cur = CATALOG_BY_ID.get(cid)
    parent_cid = str(spec_cur.parent_category_id).zfill(2) if (spec_cur and spec_cur.parent_category_id) else ""

    def _canon_dir(d_val: str) -> str:
        dl = str(d_val or "").strip().lower()
        if dl in ("over", "mas", "más", "o"):
            return "over"
        if dl in ("under", "menos", "u"):
            return "under"
        if dl in ("yes", "si", "sí", "btts_yes", "ambos_si"):
            return "yes"
        if dl in ("no", "btts_no", "ambos_no"):
            return "no"
        if dl in ("1", "home", "local", "1x", "home_or_draw", "1_x"):
            return "home_side"
        if dl in ("2", "away", "visitante", "x2", "draw_or_away", "x_2"):
            return "away_side"
        if dl in ("x", "draw", "empate"):
            return "draw"
        return dl

    def _opposite_canon_dirs(c_dir: str) -> set[str]:
        return {
            "over": {"under"},
            "under": {"over"},
            "yes": {"no"},
            "no": {"yes"},
            "home_side": {"away_side"},
            "away_side": {"home_side"},
        }.get(c_dir, set())

    def _canon_subj(c_code: str, t_val: str, c_dir: str) -> str:
        if c_code in ("11", "14", "18", "21", "27", "29", "32", "35", "38"):
            return "home"
        if c_code in ("12", "15", "19", "22", "28", "30", "33", "36", "39"):
            return "away"
        tl = str(t_val or "").strip().lower()
        if tl in ("home", "local"):
            return "home"
        if tl in ("away", "visitante"):
            return "away"
        if c_code in ("01", "02", "03", "06"):
            if c_dir == "home_side":
                return "home"
            if c_dir == "away_side":
                return "away"
        if tl in ("total", "match", ""):
            return "total"
        return tl

    def _parse_graph_market_key(gk: str) -> Optional[Tuple[str, str, str, Optional[float]]]:
        gk_l = str(gk or "").strip().lower()
        m_k = re.match(r"^(?:mkt|cat)_(\d{2})(?:_(.+))?$", gk_l)
        if not m_k:
            return None
        g_cid = m_k.group(1)
        rest = m_k.group(2) or ""
        if not rest:
            return (g_cid, "total", "", None)
        g_line, rest_core = _parse_signed_line_tail(rest, cat_id=g_cid)
        toks = [t for t in rest_core.replace(".", "_").split("_") if t]
        g_cdir = ""
        if any(t in ("over", "mas", "o") for t in toks):
            g_cdir = "over"
        elif any(t in ("under", "menos", "u") for t in toks):
            g_cdir = "under"
        elif any(t in ("yes", "si", "ambos_si") for t in toks):
            g_cdir = "yes"
        elif any(t in ("no", "ambos_no") for t in toks):
            g_cdir = "no"
        elif g_cid in ("01", "02", "03", "06"):
            if any(t in ("1", "1x", "home", "local") for t in toks):
                g_cdir = "home_side"
            elif any(t in ("2", "x2", "away", "visitante") for t in toks):
                g_cdir = "away_side"
            elif any(t in ("x", "draw", "empate") for t in toks):
                g_cdir = "draw"
        raw_t = "home" if any(t in ("home", "local") for t in toks) else ("away" if any(t in ("away", "visitante") for t in toks) else "total")
        g_subj = _canon_subj(g_cid, raw_t, g_cdir)
        return (g_cid, g_subj, g_cdir, g_line)

    q_cdir = _canon_dir(direc)
    if not q_cdir and cid in ("01", "02", "03", "06"):
        if tgt in ("home", "local"):
            q_cdir = "home_side"
        elif tgt in ("away", "visitante"):
            q_cdir = "away_side"
    q_subj = _canon_subj(cid, tgt, q_cdir)
    q_line_val = _safe_finite_float_or_none(l_dot) if l_dot is not None else None
    rel_cids = {cid} | ({parent_cid} if parent_cid else set())

    # 3. Directional category candidates (before sister-line and before undirected category)
    dir_cat_candidates: List[str] = []
    if cid and direc:
        dir_cat_candidates.append(f"cat_{cid}_{direc}")
        dir_cat_candidates.append(f"mkt_{cid}_{direc}")
    if parent_cid:
        if tgt and direc:
            dir_cat_candidates.append(f"mkt_{parent_cid}_{tgt}_{direc}")
            dir_cat_candidates.append(f"cat_{parent_cid}_{tgt}_{direc}")
        if direc:
            dir_cat_candidates.append(f"cat_{parent_cid}_{direc}")
            dir_cat_candidates.append(f"mkt_{parent_cid}_{direc}")

    for cand in dir_cat_candidates:
        hit = _lookup_cand(cand)
        if hit is not None:
            return hit

    # 4. Sister-line directional inheritance (0.95x): same (cid/parent_cid, subject, canonical_direction)
    if q_cdir and not enforce_player_specificity:
        sister_matches: List[Tuple[int, float, str, Dict[str, Any]]] = []
        for gk, gv in graph_map.items():
            if not isinstance(gk, str) or gk == "__meta__":
                continue
            parsed_gk = _parse_graph_market_key(gk)
            if parsed_gk is None:
                continue
            g_cid, g_subj, g_cdir, g_line = parsed_gk
            if g_cid not in rel_cids or g_cdir != q_cdir or g_subj != q_subj:
                continue
            # Prevent Asian Handicap underdog cover (+line) from falsely lending sister support to multi-goal favorite margin (-line)
            if g_cid == "06" and g_line is not None and q_line_val is not None and q_line_val < g_line - 1.25:
                continue
            pkg = _package_support(gv)
            if pkg is None:
                continue
            cat_rank = 0 if g_cid == cid else 1
            line_dist = abs(g_line - q_line_val) if (g_line is not None and q_line_val is not None) else 999.0
            sister_matches.append((cat_rank, line_dist, gk, pkg))
        if sister_matches:
            sister_matches.sort(key=lambda x: (x[0], x[1], x[2]))
            best_sis = dict(sister_matches[0][3])
            best_sis["graph_support"] = round(float(best_sis["graph_support"]) * 0.95, 4)
            best_sis["causal_support"] = round(float(best_sis["causal_support"]) * 0.95, 4)
            best_sis["support_source"] = "sister_line"
            best_sis["inherited_from_node"] = sister_matches[0][2]
            return best_sis

    # Check if graph_map has excitatory support on the OPPOSITE direction/side for this category & subject
    # and zero excitatory support on the query's own direction/side (blocks false positive fallback via cat_XX)
    opp_cdirs = _opposite_canon_dirs(q_cdir)
    has_own_dir_excitatory = False
    has_opp_dir_excitatory = False
    if opp_cdirs:
        for gk, gv in graph_map.items():
            if not isinstance(gk, str) or gk == "__meta__":
                continue
            parsed_gk = _parse_graph_market_key(gk)
            if parsed_gk is None:
                continue
            g_cid, g_subj, g_cdir, _ = parsed_gk
            if g_cid not in rel_cids or not g_cdir:
                continue
            if cid not in ("01", "02", "03", "06") and g_subj != q_subj:
                continue
            pkg = _package_support(gv)
            if pkg is None:
                continue
            g_sup = float(pkg.get("graph_support", 0.55))
            d_pos = float(pkg.get("direct_pos", 0.0))
            d_neg = float(pkg.get("direct_neg", 0.0))
            is_excitatory = g_sup > 0.55 and d_pos >= d_neg
            if g_cdir == q_cdir and is_excitatory:
                has_own_dir_excitatory = True
            elif g_cdir in opp_cdirs and is_excitatory:
                has_opp_dir_excitatory = True

    block_undirected_positive = bool(opp_cdirs and has_opp_dir_excitatory and not has_own_dir_excitatory)

    def _GuardUndirectedHit(hit_dict: Dict[str, Any], is_undirected: bool) -> Dict[str, Any]:
        if is_undirected and block_undirected_positive and float(hit_dict.get("graph_support", 0.55)) > 0.55:
            res_b = dict(hit_dict)
            raw_s = float(res_b["graph_support"])
            att_s = round(max(0.20, min(0.45, 1.10 - raw_s)), 4)
            res_b["graph_support"] = att_s
            res_b["causal_support"] = att_s
            res_b["two_hop_flow"] = 0.0
            res_b["three_hop_flow"] = 0.0
            res_b["flow_bridge_score"] = 0.0
            res_b["support_source"] = "opposite_blocked"
            return res_b
        return hit_dict

    candidates: List[Tuple[str, bool]] = []
    has_side_clash = (
        (tgt in ("home", "local") and q_cdir == "away_side")
        or (tgt in ("away", "visitante") and q_cdir == "home_side")
    )

    if cid and tgt and not has_side_clash:
        is_undir_tgt = tgt in ("total", "match") or cid not in ("01", "02", "03", "06")
        candidates.append((f"cat_{cid}_{tgt}", is_undir_tgt))

    # Category level (undirected)
    if cid:
        candidates.append((f"cat_{cid}", True))
        candidates.append((f"mkt_{cid}", True))

    # Parent category level (e.g. cat 14 -> 11, cat 21 -> 18) before generic family lookup
    if parent_cid:
        if tgt and not has_side_clash:
            is_undir_ptgt = tgt in ("total", "match") or parent_cid not in ("01", "02", "03", "06")
            candidates.append((f"cat_{parent_cid}_{tgt}", is_undir_ptgt))
        candidates.append((f"cat_{parent_cid}", True))
        candidates.append((f"mkt_{parent_cid}", True))

    # Family level
    if fam and direc:
        candidates.append((f"fam_{fam}_{direc}", False))
    if fam:
        candidates.append((f"fam_{fam}", True))

    # Additional syntactic variants
    if fam and tgt and direc:
        candidates.append((f"{fam}_{tgt}_{direc}", False))
    if fam and direc:
        candidates.append((f"{fam}_{direc}", False))
    if fam and tgt and not has_side_clash:
        candidates.append((f"{fam}_{tgt}", True))
    if fam:
        candidates.append((fam, True))

    for cand, is_undir in candidates:
        hit = _lookup_cand(cand)
        if hit is not None:
            return _GuardUndirectedHit(hit, is_undir)

    # Post-family sibling inheritance (*0.90 discount, marked 'family_inherited', strictly intra-domain)
    FAMILY_SIBLINGS: Dict[str, List[str]] = {
        "01": ["02", "03", "06"],
        "02": ["01", "03", "06"],
        "03": ["01", "02", "06"],
        "04": ["05", "01"],
        "05": ["04", "06", "01"],
        "06": ["01", "02", "03", "05"],
        "07": ["08"],
        "08": ["07"],
        "09": ["10"],
        "10": ["09"],
        "11": ["13", "14", "18"],
        "12": ["13", "15", "19"],
        "13": ["11", "12", "16", "20"],
        "14": ["11", "13"],
        "15": ["12", "13"],
        "16": ["13", "11", "12"],
        "17": ["24"],
        "18": ["20", "21", "11"],
        "19": ["20", "22", "12"],
        "20": ["18", "19", "23", "13"],
        "21": ["18", "11"],
        "22": ["19", "12"],
        "23": ["20", "13"],
        "24": ["17"],
        "25": ["18", "19", "20"],
        "26": ["27", "28"],
        "27": ["26", "28"],
        "28": ["26", "27"],
        "29": ["31", "30"],
        "30": ["31", "29"],
        "31": ["29", "30"],
        "32": ["34", "33"],
        "33": ["34", "32"],
        "34": ["32", "33"],
        "35": ["37", "36"],
        "36": ["37", "35"],
        "37": ["35", "36"],
        "38": ["40", "39"],
        "39": ["40", "38"],
        "40": ["38", "39"],
    }
    sibling_cands: List[Tuple[str, str, bool]] = []
    for sib_cid in FAMILY_SIBLINGS.get(cid, []):
        if sib_cid in graphed_player_cats and enforce_player_specificity:
            if player_slug:
                sib_p_hit = _lookup_player_cat(sib_cid, player_slug)
                if sib_p_hit is not None:
                    sib_p_hit["graph_support"] = round(float(sib_p_hit["graph_support"]) * 0.90, 4)
                    sib_p_hit["causal_support"] = round(float(sib_p_hit["causal_support"]) * 0.90, 4)
                    sib_p_hit["support_source"] = "family_inherited"
                    sib_p_hit["inherited_from_category"] = sib_cid
                    return sib_p_hit
            continue
        sib_spec = CATALOG_BY_ID.get(sib_cid)
        sib_fam = str(sib_spec.family).strip().lower() if sib_spec else ""
        if tgt and direc:
            sibling_cands.append((sib_cid, f"mkt_{sib_cid}_{tgt}_{direc}", False))
            sibling_cands.append((sib_cid, f"cat_{sib_cid}_{tgt}_{direc}", False))
        if direc:
            sibling_cands.append((sib_cid, f"cat_{sib_cid}_{direc}", False))
        if tgt and not has_side_clash:
            is_undir_stgt = tgt in ("total", "match") or sib_cid not in ("01", "02", "03", "06")
            sibling_cands.append((sib_cid, f"cat_{sib_cid}_{tgt}", is_undir_stgt))
        sibling_cands.append((sib_cid, f"cat_{sib_cid}", True))
        sibling_cands.append((sib_cid, f"mkt_{sib_cid}", True))
        if sib_fam and direc:
            sibling_cands.append((sib_cid, f"fam_{sib_fam}_{direc}", False))
        if sib_fam:
            sibling_cands.append((sib_cid, f"fam_{sib_fam}", True))

    for sib_cid, s_cand, is_undir_sib in sibling_cands:
        sib_res = _lookup_cand(s_cand)
        if sib_res is not None:
            sib_res["graph_support"] = round(float(sib_res["graph_support"]) * 0.90, 4)
            sib_res["causal_support"] = round(float(sib_res["causal_support"]) * 0.90, 4)
            sib_res["support_source"] = "family_inherited"
            sib_res["inherited_from_category"] = sib_cid
            return _GuardUndirectedHit(sib_res, is_undir_sib)

    return None

