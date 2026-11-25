#!/usr/bin/env python3
"""
Deterministic Lifecycle Hook Gate for PONY-ULTRA 3.6 (D:\\GOAL\\scripts\\hook_gate.py).
Integrates:
- SessionStart: Injects Temporal-Core UTC timestamp, SQLite Hypergraph stats, active Instincts,
  and confirms RTK + Graphify + pony-ultra-mcp status.
- PreToolUse (run_command | write_file | edit_file):
  * Blocks destructive shell commands (including shell, base64 -EncodedCommand, rtk, and uv wrappers).
  * Validates `input_bundle.json` BEFORE disk write/edit: blocks forbidden periods (1T/2T/HT-FT),
    invalid category IDs outside 01..40, missing player_profiles for Categories 17/24, or malformed JSON.
- Zero wasted PostToolUse process spawns.
"""
from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import re
    from typing import Any, Dict, List, Optional, Set, Tuple

_DEFAULT_BASE_DIR = Path(__file__).absolute().parent.parent
BASE_DIR = _DEFAULT_BASE_DIR
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

__version__ = "3.6.0"

DB_PATH = BASE_DIR / "memory" / "pony_hypergraph.sqlite"

_TRANSLIT_MAP = str.maketrans(
    {
        "Ø": "O",
        "ø": "o",
        "Ł": "L",
        "ł": "l",
        "Æ": "AE",
        "æ": "ae",
        "Œ": "OE",
        "œ": "oe",
        "ß": "ss",
        "Đ": "D",
        "đ": "d",
        "Ð": "D",
        "ð": "d",
        "Þ": "TH",
        "þ": "th",
        "İ": "I",
        "ı": "i",
        "Ş": "S",
        "ş": "s",
        "Ğ": "G",
        "ğ": "g",
        "Ħ": "H",
        "ħ": "h",
        "Ŧ": "T",
        "ŧ": "t",
        "Ŋ": "NG",
        "ŋ": "ng",
        "Ə": "E",
        "ə": "e",
    }
)

_FORBIDDEN_MARKET_KEYWORDS = (
    "1t",
    "2t",
    "ht/ft",
    "ht_ft",
    "1st_half",
    "2nd_half",
    "first_half",
    "second_half",
    "halftime",
    "half_time",
    "1h",
    "2h",
    "extra_time",
    "prorroga",
    "prórroga",
    "mitad",
    "descanso",
)
_SHORT_BOUNDED_PERIOD_KEYWORDS = frozenset({"1h", "2h", "1t", "2t"})
_SUBSTRING_FORBIDDEN_KEYWORDS = tuple(
    k for k in _FORBIDDEN_MARKET_KEYWORDS if k not in _SHORT_BOUNDED_PERIOD_KEYWORDS
)

_INVALID_ROLE_PLACEHOLDERS = frozenset(
    {
        "",
        "?",
        "-",
        "N/A",
        "NA",
        "NONE",
        "NULL",
        "TBD",
        "UNKNOWN",
        "UNSPECIFIED",
        "PENDING",
        "PLAYER",
        "STARTER",
        "TITULAR",
        "NO_DISPONIBLE",
    }
)
_UNAVAILABLE_PLAYER_STATUSES = frozenset(
    {
        "OUT",
        "INJURED",
        "SUSPENDED",
        "UNAVAILABLE",
        "RULED_OUT",
        "ABSENT",
        "BAJA",
        "LESIONADO",
        "SUSPENDIDO",
        "DNP",
    }
)
_BENCH_OR_DOUBTFUL_STATUSES = frozenset(
    {
        "BENCH",
        "SUB",
        "SUBSTITUTE",
        "SUPLENTE",
        "RESERVE",
        "DOUBTFUL",
        "QUESTIONABLE",
        "DUDA",
    }
)
_PROJECTED_STARTER_STATUSES = frozenset(
    {"PROJECTED_STARTER", "STARTER", "PROBABLE_STARTER", "LIKELY_STARTER"}
)
_GK_ROLES_UPPER = frozenset({"GK", "GOALKEEPER", "PORTERO", "ARQUERO", "1"})
_FIXED_HOME_MONOTONIC_CATS = frozenset({"11", "14", "18", "21", "27", "29", "32", "35", "38"})
_FIXED_AWAY_MONOTONIC_CATS = frozenset({"12", "15", "19", "22", "28", "30", "33", "36", "39"})
_FIXED_TOTAL_MONOTONIC_CATS = frozenset({"07", "09", "13", "16", "20", "23", "26", "31", "34", "37", "40"})

_COMPILED_FORBIDDEN_PERIOD_RES: Any = None


def _is_valid_player_role(raw_role: Any) -> bool:
    if raw_role is None or isinstance(raw_role, bool):
        return False
    cleaned = str(raw_role).strip()
    if not cleaned:
        return False
    return cleaned.upper() not in _INVALID_ROLE_PLACEHOLDERS


def _is_active_xi_candidate(p_dict: Dict[str, Any]) -> bool:
    if p_dict.get("starter_projected") is False:
        return False
    status_u = str(p_dict.get("status") or "").strip().upper()
    if status_u in _UNAVAILABLE_PLAYER_STATUSES or status_u in _BENCH_OR_DOUBTFUL_STATUSES:
        return False
    if p_dict.get("starter_confirmed") is False and status_u and status_u not in _PROJECTED_STARTER_STATUSES:
        return False
    return True


def _extract_bundle_nodes_edges(bundle: Dict[str, Any]) -> Tuple[List[Any], List[Any]]:
    raw_nodes = bundle.get("nodes")
    if raw_nodes is None:
        raw_nodes = bundle.get("graph_nodes")
    if raw_nodes is None:
        raw_nodes = bundle.get("causal_nodes")
    raw_edges = bundle.get("causal_edges")
    if raw_edges is None:
        raw_edges = bundle.get("graph_edges")
    if raw_edges is None:
        raw_edges = bundle.get("edges")
    return (raw_nodes if isinstance(raw_nodes, list) else []), (raw_edges if isinstance(raw_edges, list) else [])


def _extract_coach_name(side_params: Dict[str, Any], bundle: Dict[str, Any], side_prefix: str) -> Optional[str]:
    for cand in (
        side_params.get("coach") if "coach" in side_params else None,
        side_params.get("coach_name") if "coach_name" in side_params else None,
        bundle.get(f"{side_prefix}_coach") if f"{side_prefix}_coach" in bundle else None,
    ):
        if cand is None:
            continue
        if isinstance(cand, dict):
            s = str(cand.get("name") or cand.get("coach") or "").strip()
        else:
            s = str(cand).strip()
        return s
    return None


def _get_forbidden_period_regexes() -> Tuple[Any, Any]:
    global _COMPILED_FORBIDDEN_PERIOD_RES
    if _COMPILED_FORBIDDEN_PERIOD_RES is None:
        import re

        short_re = re.compile(r"(?:^|[^a-z0-9])(1h|2h|1t|2t)(?:$|[^a-z0-9])")
        phrase_re = re.compile(
            r"(?:^|[^a-z0-9])("
            r"1st[\s\-]+half|2nd[\s\-]+half|first[\s\-]+half|second[\s\-]+half|"
            r"half[\s\-]+time|ht[\s]*[/\-][\s]*ft|extra[\s\-]+time|"
            r"primer[\s\-]+tiempo|segundo[\s\-]+tiempo|1er[\s\-]+tiempo|2do[\s\-]+tiempo|"
            r"1[ªa][\s\-]+parte|2[ªa][\s\-]+parte"
            r")(?:$|[^a-z0-9])"
        )
        _COMPILED_FORBIDDEN_PERIOD_RES = (short_re, phrase_re)
    return _COMPILED_FORBIDDEN_PERIOD_RES


def _find_forbidden_period_keyword(text: str, extra_keywords: Any = ()) -> Optional[str]:
    """Detects forbidden non-FT_90 period markers in selection_key or market_title."""
    if not text:
        return None
    low = str(text).strip().lower()
    if not low:
        return None
    for kw in _SUBSTRING_FORBIDDEN_KEYWORDS:
        if kw in low:
            return kw
    if extra_keywords:
        for kw in extra_keywords:
            kw_l = str(kw).strip().lower()
            if (
                kw_l
                and kw_l not in _SHORT_BOUNDED_PERIOD_KEYWORDS
                and kw_l not in _SUBSTRING_FORBIDDEN_KEYWORDS
                and kw_l in low
            ):
                return kw_l
    short_re, phrase_re = _get_forbidden_period_regexes()
    if any(tok in low for tok in ("1h", "2h", "1t", "2t")):
        m = short_re.search(low)
        if m:
            return m.group(1)
    if any(tok in low for tok in ("half", "ht", "time", "tiempo", "parte")):
        m_p = phrase_re.search(low)
        if m_p:
            return m_p.group(1)
    return None


def _get_db_path() -> Path:
    env_p = os.environ.get("PONY_DB_PATH", "").strip()
    return Path(env_p) if env_p else DB_PATH


def _normalize_player_slug(name: str) -> str:
    """Normalize player name via transliteration + NFKD decomposition (stdlib-only, handles Nordic/Polish/German chars)."""
    if not name:
        return ""
    import re
    import unicodedata

    raw = str(name).strip().translate(_TRANSLIT_MAP).lower()
    norm = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", norm).strip()


def _resolve_player_target(
    target: str,
    all_profiles: Set[str],
    aliases: Optional[Dict[str, str]] = None,
) -> Tuple[bool, str, Optional[str]]:
    """
    Resolves candidate player name (target or player_name) against all_profiles.
    Returns (ok: bool, error_msg: str, resolved_canonical: str | None).
    """
    if not all_profiles:
        return True, "OK", target

    raw_clean = str(target).strip()
    aliases = aliases or {}

    # 1. Alias lookup (exact + case-insensitive fallback)
    if raw_clean in aliases:
        alias_target = aliases[raw_clean]
        if alias_target in all_profiles:
            return True, "OK", alias_target
        raw_clean = alias_target
    elif aliases:
        low_clean = raw_clean.lower()
        for ak, av in aliases.items():
            if str(ak).strip().lower() == low_clean:
                if av in all_profiles:
                    return True, "OK", av
                raw_clean = str(av).strip()
                break

    # 2. Exact match
    if raw_clean in all_profiles:
        return True, "OK", raw_clean

    # 3. NFKD normalized match (accents, lowercase, punctuation folding)
    norm_target = _normalize_player_slug(raw_clean)
    if not norm_target:
        return False, "nombre de jugador vacío o no especificado.", None

    norm_map: Dict[str, List[str]] = {}
    for p in all_profiles:
        ps = _normalize_player_slug(p)
        if ps:
            norm_map.setdefault(ps, []).append(p)
    if norm_target in norm_map:
        cands_exact = norm_map[norm_target]
        if len(cands_exact) == 1:
            return True, "OK", cands_exact[0]
        return False, f"apunta a jugador='{raw_clean}' que es ambiguo (coincide con múltiples perfiles: {cands_exact}).", None

    # 4. Token subset or surname match (strictly non-empty tokens to prevent empty wildcard match)
    target_tokens = set(norm_target.split())
    if target_tokens:
        matches = []
        for p in all_profiles:
            p_tokens = set(_normalize_player_slug(p).split())
            if p_tokens and (target_tokens.issubset(p_tokens) or p_tokens.issubset(target_tokens)):
                matches.append(p)
        if len(matches) == 1:
            return True, "OK", matches[0]
        elif len(matches) > 1:
            return False, f"apunta a jugador='{raw_clean}' que es ambiguo (coincide con múltiples perfiles: {matches}).", None

        # Check single surname
        target_surname = norm_target.split()[-1]
        surname_matches = [
            p for p in all_profiles
            if _normalize_player_slug(p).split() and _normalize_player_slug(p).split()[-1] == target_surname
        ]
        if len(surname_matches) == 1:
            return True, "OK", surname_matches[0]
        elif len(surname_matches) > 1:
            return False, f"apunta a jugador='{raw_clean}' con apellido ambiguo (coincide con: {surname_matches}).", None

    return False, f"apunta a jugador='{raw_clean}' no declarado en player_profiles.", None


def read_stdin_json(timeout_sec: float = 0.5) -> dict:
    if sys.stdin.isatty():
        return {}
    if hasattr(sys.stdin, "getvalue"):
        try:
            raw_mem = sys.stdin.read()
            return json.loads(raw_mem) if raw_mem and raw_mem.strip() else {}
        except Exception:
            return {}

    prefix_str = ""
    if os.name == "nt":
        try:
            import _winapi
            import msvcrt
            import stat

            fd = sys.stdin.fileno()
            st_mode = os.fstat(fd).st_mode
            if stat.S_ISREG(st_mode):
                chunks_reg: List[bytes] = []
                while True:
                    blk = os.read(fd, 65536)
                    if not blk:
                        break
                    chunks_reg.append(blk)
                raw_reg = b"".join(chunks_reg).decode("utf-8", errors="replace").strip()
                return json.loads(raw_reg) if raw_reg else {}
            if stat.S_ISFIFO(st_mode):
                osf_handle = msvcrt.get_osfhandle(fd)
                _, avail, _ = _winapi.PeekNamedPipe(osf_handle, 0)
                if avail > 0:
                    pipe_chunks: List[bytes] = []
                    while avail > 0:
                        blk = os.read(fd, min(avail, 65536))
                        if not blk:
                            break
                        pipe_chunks.append(blk)
                        try:
                            _, avail, _ = _winapi.PeekNamedPipe(osf_handle, 0)
                        except OSError:
                            break
                    raw_pipe = b"".join(pipe_chunks).decode("utf-8", errors="replace")
                    stripped_pipe = raw_pipe.strip()
                    if not stripped_pipe:
                        return {}
                    try:
                        return json.loads(stripped_pipe)
                    except ValueError:
                        # Multi-chunk payload still arriving on pipe; continue in bounded reader thread
                        prefix_str = raw_pipe
        except Exception:
            pass

    result = {}
    started = threading.Event()
    done = threading.Event()
    if prefix_str:
        started.set()

    def _reader():
        nonlocal result
        try:
            if prefix_str:
                rest_all = sys.stdin.read()
                full_txt = (prefix_str + (rest_all or "")).strip()
                if full_txt:
                    result = json.loads(full_txt)
                return
            line = sys.stdin.readline()
            if not line:
                return
            started.set()
            if line.strip():
                clean = line.strip()
                if clean.startswith("{") and clean.endswith("}"):
                    try:
                        result = json.loads(clean)
                        return
                    except Exception:
                        pass
                rest = sys.stdin.read()
                result = json.loads(line + rest)
            else:
                rest = sys.stdin.read()
                if rest and rest.strip():
                    result = json.loads(rest)
        except Exception:
            result = {}
        finally:
            done.set()

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    first_wait = min(timeout_sec, 0.035)
    if not done.wait(first_wait) and started.is_set() and timeout_sec > first_wait:
        done.wait(timeout_sec - first_wait)
    return result


def _has_langfuse_credentials() -> bool:
    pub = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    sec = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    if pub and sec:
        return True
    env_path = BASE_DIR / ".env"
    if env_path.is_file():
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k == "LANGFUSE_PUBLIC_KEY" and not pub:
                    pub = v
                elif k == "LANGFUSE_SECRET_KEY" and not sec:
                    sec = v
        except Exception:
            pass
    return bool(pub and sec)


def _configured_mcp_tag() -> str:
    cfg_paths: List[Path] = [
        BASE_DIR / "mcp_config.json",
        BASE_DIR / ".agents" / "plugins" / "pony-ultra" / "mcp_config.json",
    ]
    local_plugins_dir = BASE_DIR / ".agents" / "plugins"
    if local_plugins_dir.is_dir():
        for p_cfg in sorted(local_plugins_dir.glob("*/mcp_config.json")):
            if p_cfg not in cfg_paths:
                cfg_paths.append(p_cfg)
    if BASE_DIR == _DEFAULT_BASE_DIR:
        home_gemini = Path.home() / ".gemini" / "config"
        cfg_paths.append(home_gemini / "mcp_config.json")
        home_plugins_dir = home_gemini / "plugins"
        if home_plugins_dir.is_dir():
            for p_cfg in sorted(home_plugins_dir.glob("*/mcp_config.json")):
                if p_cfg not in cfg_paths:
                    cfg_paths.append(p_cfg)

    merged_servers: Dict[str, None] = {}
    for cfg_path in cfg_paths:
        if cfg_path.is_file():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                servers = data.get("mcpServers")
                if isinstance(servers, dict):
                    for k in servers.keys():
                        s_key = str(k).strip()
                        if s_key:
                            merged_servers[s_key] = None
            except Exception:
                continue
    return "+".join(merged_servers.keys()) if merged_servers else "OFF"


def get_instincts_summary() -> str:
    import shutil
    import sqlite3
    from datetime import datetime, timezone

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    local_bin = Path.home() / ".local" / "bin"
    rtk_ok = (local_bin / "rtk.exe").is_file() or (local_bin / "rtk").is_file() or bool(shutil.which("rtk"))
    graphify_ok = (local_bin / "graphify.exe").is_file() or (local_bin / "graphify").is_file() or bool(shutil.which("graphify"))
    lf_ok = _has_langfuse_credentials()
    mcp_tag = _configured_mcp_tag()
    tools_tag = (
        f"RTK={'ON' if rtk_ok else 'OFF'} | Graphify={'ON' if graphify_ok else 'OFF'} | "
        f"Langfuse={'PRO-CLOUD' if lf_ok else 'LOCAL'} | MCP={mcp_tag}"
    )

    db_target = _get_db_path()
    if not db_target.exists():
        return (
            f"PONY-ULTRA 3.6 Hypergraph listo | UTC: {now_utc} | {tools_tag} | "
            "Escribe 'Equipo A vs Equipo B' para iniciar Fases 0-7."
        )
    conn = None
    try:
        db_uri = f"{db_target.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(db_uri, uri=True, timeout=5.0)
        cur = conn.cursor()
        cur.execute(
            "SELECT (SELECT COUNT(*) FROM runs), (SELECT COUNT(*) FROM nodes), (SELECT COUNT(*) FROM causal_edges)"
        )
        runs_count, nodes_count, edges_count = cur.fetchone()
        cur.execute(
            "SELECT pattern_key, rule_text, confidence FROM instincts "
            "WHERE active = 1 ORDER BY confidence DESC, pattern_key ASC LIMIT 12"
        )
        instincts = cur.fetchall()
        inst_str = "; ".join(
            [f"[{k} ({c:.2f})]: {r}" for k, r, c in instincts]
        ) if instincts else "Sin instintos adicionales aún."
        return (
            f"PONY-ULTRA 3.6 Activo en D:\\GOAL | UTC: {now_utc} | {tools_tag} | Corridas: {runs_count} | "
            f"Grafo: {nodes_count} nodos, {edges_count} aristas causales | "
            f"Instintos activos: {inst_str}"
        )
    except Exception as exc:
        return f"PONY-ULTRA 3.6 Activo en D:\\GOAL | UTC: {now_utc} (DB status: {exc})"
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def handle_session_start() -> None:
    try:
        summary = get_instincts_summary()
        out = {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": (
                            f"[AUTO-INJECT PONY-ULTRA 3.6] {summary}\n"
                            "REGLA DE EJECUCIÓN INMEDIATA: Cuando el usuario indique un partido "
                            "(ej. 'Equipo A vs Equipo B'), ejecuta automáticamente Fases 0-7 sin pedir "
                            "confirmación previa. Usa la salida RTK Compact Digest de cli.py run-pipeline "
                            "(o pony_run_pipeline MCP) para evitar lecturas redundantes de JSON extensos."
                        )
                    }
                }
            ]
        }
        print(json.dumps(out))
    except Exception as exc:
        fallback = {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": f"[AUTO-INJECT PONY-ULTRA 3.6] Ready (startup notice: {exc})"
                    }
                }
            ]
        }
        print(json.dumps(fallback))


_STRIKER_ROLES_LOWER = {
    "st", "cf", "striker", "9", "forward", "fw", "delantero", "poacher", "centrodelantero"
}


def _extract_profile_list_for_reconcile(raw_profs: Any, team_name: str) -> List[Dict[str, Any]]:
    from pony_engine.simulator_ft90 import TeamParams

    t = TeamParams(name=team_name, player_profiles=raw_profs if isinstance(raw_profs, (list, dict)) else [])
    sanitized: List[Dict[str, Any]] = []
    for p in (t.player_profiles if isinstance(t.player_profiles, list) else []):
        if not isinstance(p, dict):
            continue
        copy_p = dict(p)
        if "share" in copy_p:
            try:
                copy_p["share"] = float(copy_p["share"])
            except (TypeError, ValueError):
                copy_p["share"] = 0.0
        sanitized.append(copy_p)
    return sanitized


def _reconcile_set_pieces_stdlib(
    entries: List[Tuple[str, Dict[str, Any]]],
    side_prefix: str,
    set_piece_info: Optional[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    import re

    out = [dict(d) for _, d in entries]
    if not out or not isinstance(set_piece_info, dict):
        return out
    names_set = {nm for nm, _ in entries if nm and nm != "?"}
    if not names_set:
        return out

    pen_entry = (
        set_piece_info.get(f"{side_prefix}_pen_taker")
        or set_piece_info.get(f"{side_prefix}_penalty_taker")
        or set_piece_info.get(f"{side_prefix}_pk_taker")
    )
    if isinstance(pen_entry, dict) and pen_entry.get("player"):
        raw_pen_p = str(pen_entry["player"]).strip()
        ok_p, _, matched_k = _resolve_player_target(raw_pen_p, names_set)
        if not ok_p:
            matched_k = None
        unverified = (
            pen_entry.get("verified_with_costarters") is False
            or str(pen_entry.get("epistemic_tag", "")).strip().upper() == "AMBIGUOUS"
        )
        for idx, (nm, _) in enumerate(entries):
            p = out[idx]
            if matched_k and nm == matched_k:
                if unverified:
                    p["pk_unverified"] = True
                    p["penalty_taker"] = False
                    if "is_pk_taker" in p:
                        p["is_pk_taker"] = False
                elif not (p.get("penalty_taker") or p.get("is_pk_taker")):
                    p["penalty_taker"] = True
            elif not unverified:
                if matched_k and (p.get("penalty_taker") or p.get("is_pk_taker")):
                    p["penalty_taker"] = False
                    if "is_pk_taker" in p:
                        p["is_pk_taker"] = False
                elif "penalty_taker" not in p and "is_pk_taker" not in p:
                    p["penalty_taker"] = False

    fk_entry = set_piece_info.get(f"{side_prefix}_fk_taker") or set_piece_info.get(f"{side_prefix}_free_kick_taker")
    if isinstance(fk_entry, dict) and (fk_entry.get("player") or fk_entry.get("players")):
        raw_fk_list = fk_entry.get("players") if isinstance(fk_entry.get("players"), list) else [fk_entry.get("player")]
        matched_fk_set: Set[str] = set()
        for raw_fk in raw_fk_list:
            if not raw_fk:
                continue
            for part in re.split(r"\s*[/,]\s*", str(raw_fk)):
                part_s = part.strip()
                if part_s:
                    ok_fk, _, mk_fk = _resolve_player_target(part_s, names_set)
                    if ok_fk and mk_fk:
                        matched_fk_set.add(mk_fk)
        fk_unverified = (
            fk_entry.get("verified_with_costarters") is False
            or str(fk_entry.get("epistemic_tag", "")).strip().upper() == "AMBIGUOUS"
        )
        if matched_fk_set and not fk_unverified:
            for idx, (nm, _) in enumerate(entries):
                p = out[idx]
                if nm in matched_fk_set:
                    p["fk_taker"] = True
                elif p.get("fk_taker"):
                    p["fk_taker"] = False
    return out


def _profiles_need_context_reconcile(
    h_raw: Any,
    a_raw: Any,
    nodes: Optional[List[Dict[str, Any]]],
    edges: Optional[List[Dict[str, Any]]],
    set_piece_info: Optional[Dict[str, Any]],
) -> bool:
    has_graph_ctx = bool(nodes or edges)
    has_any_ctx = bool(has_graph_ctx or set_piece_info)
    for raw_profs in (h_raw, a_raw):
        items = (
            raw_profs
            if isinstance(raw_profs, list)
            else (list(raw_profs.values()) if isinstance(raw_profs, dict) else [])
        )
        if not items:
            continue
        for p in items:
            if not isinstance(p, dict):
                continue
            if not _is_valid_player_role(p.get("role")):
                if has_any_ctx or len(items) >= 4:
                    return True
            raw_sh = p.get("share")
            if raw_sh is not None and not isinstance(raw_sh, bool):
                try:
                    if (
                        float(raw_sh) > 0.22
                        and has_graph_ctx
                        and not isinstance(set_piece_info, dict)
                        and "penalty_taker" not in p
                        and "is_pk_taker" not in p
                    ):
                        return True
                except (TypeError, ValueError):
                    pass
    return False


def _validate_player_profiles_list(
    h_raw: Any,
    a_raw: Any,
    nodes: Optional[List[Dict[str, Any]]] = None,
    edges: Optional[List[Dict[str, Any]]] = None,
    set_piece_info: Optional[Dict[str, Any]] = None,
    home_name: str = "Home",
    away_name: str = "Away",
) -> Tuple[List[str], List[str]]:
    """
    Validates starter_confirmed type and physical shot share bounds across home/away player_profiles.
    Reconciles omitted role / penalty_taker from graph nodes, causal edges, set_piece_info, and lineup
    fallback before enforcing central striker caps. Returns (errors, warnings).
    """
    errors: List[str] = []
    warnings: List[str] = []

    raw_by_side = (("home_params", home_name, h_raw), ("away_params", away_name, a_raw))
    reconciled_by_side: Dict[str, List[Dict[str, Any]]] = {}

    if _profiles_need_context_reconcile(h_raw, a_raw, nodes, edges, set_piece_info):
        from pony_engine.simulator_ft90 import TeamParams, reconcile_player_profiles_from_context

        h_temp = TeamParams(name=home_name, player_profiles=_extract_profile_list_for_reconcile(h_raw, home_name))
        a_temp = TeamParams(name=away_name, player_profiles=_extract_profile_list_for_reconcile(a_raw, away_name))
        reconcile_player_profiles_from_context(
            h_temp,
            a_temp,
            nodes=nodes,
            edges=edges,
            set_piece_info=set_piece_info,
        )
        reconciled_by_side["home_params"] = h_temp.player_profiles
        reconciled_by_side["away_params"] = a_temp.player_profiles

    for side_key, _, raw_profs in raw_by_side:
        orig_entries: List[Tuple[str, Dict[str, Any]]] = []
        if isinstance(raw_profs, list):
            for p in raw_profs:
                if isinstance(p, dict):
                    orig_entries.append((str(p.get("player") or p.get("player_name") or p.get("name") or "?"), p))
        elif isinstance(raw_profs, dict):
            for p_k, p_v in raw_profs.items():
                if isinstance(p_v, dict):
                    orig_entries.append((str(p_v.get("player") or p_k), p_v))

        confirmed_starters_count = sum(
            1 for _, orig_d in orig_entries if orig_d.get("starter_confirmed") is True
        )
        projected_starters_count = sum(
            1
            for _, orig_d in orig_entries
            if str(orig_d.get("status") or "").strip().upper() in _PROJECTED_STARTER_STATUSES
            and orig_d.get("starter_projected") is not False
        )
        active_xi_entries = [orig_d for _, orig_d in orig_entries if _is_active_xi_candidate(orig_d)]
        if confirmed_starters_count > 11:
            errors.append(
                f"{side_key}.player_profiles declara {confirmed_starters_count} titulares confirmados (starter_confirmed=True), excediendo el máximo reglamentario de 11."
            )
        if projected_starters_count > 11:
            warnings.append(
                f"{side_key}.player_profiles declares {projected_starters_count} PROJECTED_STARTER entries (> 11 XI limit)."
            )
        if 0 < len(orig_entries) < 11:
            warnings.append(
                f"{side_key}.player_profiles declares only {len(orig_entries)} players (< 11 expected for XI/squad completeness)."
            )
        elif len(orig_entries) >= 11:
            if len(active_xi_entries) < 11:
                warnings.append(
                    f"{side_key}.player_profiles has {len(orig_entries)} squad entries but only {len(active_xi_entries)} active XI starter candidates (< 11 after excluding bench/injured/doubtful)."
                )
            active_gk_cnt = sum(
                1
                for d_xi in active_xi_entries
                if str(d_xi.get("role") or "").strip().upper() in _GK_ROLES_UPPER
            )
            if active_gk_cnt > 1 and (confirmed_starters_count == 11 or projected_starters_count == 11 or len(active_xi_entries) == 11):
                warnings.append(
                    f"{side_key}.player_profiles declares {active_gk_cnt} active goalkeeper (GK) starters in XI (expected 1)."
                )

        rec_list = reconciled_by_side.get(side_key)
        if rec_list is None and isinstance(set_piece_info, dict):
            rec_list = _reconcile_set_pieces_stdlib(
                orig_entries,
                "home" if side_key == "home_params" else "away",
                set_piece_info,
            )
        for idx, (p_name, orig_dict) in enumerate(orig_entries):
            p_dict = dict(orig_dict)
            if rec_list and idx < len(rec_list):
                rec_entry = rec_list[idx]
                if not _is_valid_player_role(p_dict.get("role")):
                    for rk in ("role", "role_inferred_by"):
                        if rk in rec_entry:
                            p_dict[rk] = rec_entry[rk]
                for rk in ("penalty_taker", "is_pk_taker", "fk_taker", "pk_unverified"):
                    if rk in rec_entry:
                        p_dict[rk] = rec_entry[rk]

            if "starter_confirmed" in orig_dict and not isinstance(orig_dict.get("starter_confirmed"), bool):
                errors.append(
                    f"Perfil de jugador '{p_name}' en {side_key} tiene starter_confirmed inválido (debe ser booleano true/false)."
                )
            if "share" in orig_dict and orig_dict.get("share") is not None:
                try:
                    sh_val = float(orig_dict["share"])
                except (TypeError, ValueError):
                    errors.append(
                        f"Perfil de jugador '{p_name}' en {side_key} tiene share no numérico: {orig_dict.get('share')!r}."
                    )
                    continue
                if sh_val < 0.0 or sh_val > 0.60:
                    errors.append(
                        f"Perfil de jugador '{p_name}' en {side_key} tiene share fuera de rango [0.0, 0.60]: {sh_val}."
                    )
                    continue

                if not _is_valid_player_role(orig_dict.get("role")):
                    if _is_valid_player_role(p_dict.get("role")):
                        warnings.append(
                            f"Perfil '{p_name}' en {side_key} omitió 'role' explícito; reconciliado a '{p_dict['role']}' desde {p_dict.get('role_inferred_by', 'context')}."
                        )
                    elif sh_val > 0.22:
                        warnings.append(
                            f"Perfil '{p_name}' en {side_key} con share={sh_val} omitió 'role' explícito y no pudo reconciliarse."
                        )

                role_l = str(p_dict.get("role") or "").strip().lower()
                is_pk_or_fk = bool(
                    p_dict.get("penalty_taker") or p_dict.get("is_pk_taker") or p_dict.get("fk_taker")
                ) and not bool(p_dict.get("pk_unverified"))
                if role_l in _STRIKER_ROLES_LOWER and not is_pk_or_fk:
                    if sh_val > 0.30:
                        errors.append(
                            f"Perfil de delantero '{p_name}' ({p_dict.get('role')}) sin balón parado verificado (penalty_taker=False) excede el tope físico de share ({sh_val} > 0.30)."
                        )
                    elif sh_val > 0.22:
                        warnings.append(
                            f"Poacher isolation risk on '{p_name}' (role={p_dict.get('role')}, share={sh_val}, penalty_taker=False): simulator applies Gamma(5.5) dispersion & share cap"
                        )
    return errors, warnings


def _parse_iso_utc(raw_ts: Any) -> Optional[Any]:
    if raw_ts is None or isinstance(raw_ts, bool):
        return None
    s = str(raw_ts).strip()
    if not s or s.upper() in ("NONE", "NULL", "UNSPECIFIED", "TBD"):
        return None
    from datetime import datetime, timezone

    if s.endswith(("Z", "z")):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt


def _is_referee_confirmed_state(bundle: Dict[str, Any]) -> Tuple[bool, bool]:
    """Returns (has_confirmed_referee, is_explicitly_unconfirmed)."""
    unconfirmed_markers = (
        "REFEREE_UNCONFIRMED",
        "UNCONFIRMED",
        "POR CONFIRMAR",
        "POR_CONFIRMAR",
        "SIN CONFIRMAR",
        "SIN_CONFIRMAR",
        "NO CONFIRMADO",
        "TBD",
    )
    invalid_empty = {"", "NONE", "NULL", "UNSPECIFIED"}
    explicit_unconfirmed = False
    has_confirmed = False

    cand_r = bundle.get("referee")
    r_str = ""
    if isinstance(cand_r, dict):
        r_str = str(cand_r.get("name") or cand_r.get("referee") or "").strip()
    elif isinstance(cand_r, str):
        r_str = cand_r.strip()
    if r_str:
        r_up = r_str.upper()
        if any(m in r_up for m in unconfirmed_markers):
            explicit_unconfirmed = True
        elif r_up not in invalid_empty:
            has_confirmed = True

    nodes, _ = _extract_bundle_nodes_edges(bundle)
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid_u = str(n.get("node_id") or "").strip().upper()
        ntype_u = str(n.get("node_type") or "").strip().upper()
        lbl_u = str(n.get("label") or "").strip().upper()
        if "REF" in nid_u or "REF" in ntype_u or "ARBITR" in lbl_u or "ÁRBITR" in lbl_u:
            comb_u = f"{nid_u} {lbl_u}"
            if any(m in comb_u for m in unconfirmed_markers):
                explicit_unconfirmed = True
            else:
                has_confirmed = True

    return (has_confirmed and not explicit_unconfirmed), explicit_unconfirmed


def _build_bundle_graph_support_map(nodes: List[Any], edges: List[Any]) -> Dict[str, Dict[str, Any]]:
    """
    Builds an in-memory graph support map from bundle nodes[] and causal_edges[] with 1:1 parity
    on __meta__.graphed_player_cats, player_cat:{cid}:{slug}, and referee discipline scaffolding
    (matching PonyHypergraphDB.load_graph_bundle) for accurate orphan_offers detection.
    """
    import re

    edge_support_map: Dict[str, Dict[str, Any]] = {}
    player_node_slugs: Dict[str, List[str]] = {}
    player_full_slug: Dict[str, str] = {}
    ref_node_id: Optional[str] = None

    for n in (nodes or []):
        if not isinstance(n, dict):
            continue
        raw_nid = str(n.get("node_id") or "").strip()
        if not raw_nid:
            continue
        nid_u = raw_nid.upper()
        ntype_u = str(n.get("node_type") or "").strip().upper()
        raw_lbl = str(n.get("label") or "").strip()
        lbl_u = raw_lbl.upper()
        if ref_node_id is None and (
            "REFEREE" in nid_u or "REFEREE" in ntype_u or "ARBITRO" in lbl_u or "ÁRBITRO" in lbl_u
        ):
            ref_node_id = raw_nid
        if nid_u.startswith("N_PLAYER_") or ntype_u in ("PLAYER", "PLAYER_ROLE"):
            slugs: List[str] = []
            lbl_head = re.split(r"\s*(?:\(|:|,|\[|\s-\s)", raw_lbl, maxsplit=1)[0].strip()
            lbl_slug = _normalize_player_slug(lbl_head).replace(" ", "_")
            if lbl_slug:
                slugs.append(lbl_slug)
                player_full_slug[raw_nid] = lbl_slug
            nid_body = re.sub(r"^N_PLAYER_", "", raw_nid, flags=re.IGNORECASE)
            nid_slug = _normalize_player_slug(nid_body).replace(" ", "_")
            if nid_slug and nid_slug not in slugs:
                slugs.append(nid_slug)
            if slugs:
                player_node_slugs[raw_nid] = slugs

    graphed_player_cats: Set[str] = set()
    player_cat_direct_counts: Dict[Tuple[str, str], int] = {}
    player_cat_mkt_counts: Dict[Tuple[str, str], int] = {}
    edge_endpoints: Set[str] = set()
    targeted_cats: Set[str] = set()

    for edge in (edges or []):
        if not isinstance(edge, dict):
            continue
        src = str(edge.get("source") or edge.get("source_node_id") or "").strip()
        tgt = str(edge.get("target") or edge.get("target_node_id") or "").strip()
        if not tgt:
            continue
        if src:
            edge_endpoints.add(src)
        edge_endpoints.add(tgt)
        entry = edge_support_map.setdefault(tgt, {"n_edges": 0, "graph_support": 0.70})
        entry["n_edges"] = int(entry["n_edges"]) + 1
        if src in player_node_slugs:
            tl = tgt.lower()
            m_pcat = re.match(r"^(?:cat|mkt)_(\d{2})(?:_|\b)", tl)
            if m_pcat and m_pcat.group(1) in ("17", "24", "25"):
                pcid = m_pcat.group(1)
                graphed_player_cats.add(pcid)
                if tl in (f"cat_{pcid}", f"mkt_{pcid}"):
                    player_cat_direct_counts[(pcid, src)] = player_cat_direct_counts.get((pcid, src), 0) + 1
                else:
                    player_cat_mkt_counts[(pcid, src)] = player_cat_mkt_counts.get((pcid, src), 0) + 1

    if ref_node_id:
        for ep in edge_endpoints:
            m_ep = re.match(r"^(?:cat|mkt)_(\d{2})(?:_|\b)", ep.lower())
            if m_ep:
                targeted_cats.add(f"cat_{m_ep.group(1)}")
        for dcat in ("cat_09", "cat_10", "cat_26", "cat_27", "cat_28"):
            if dcat not in edge_endpoints and dcat not in targeted_cats:
                edge_support_map[dcat] = {"n_edges": 1, "graph_support": 0.70}

    if edge_support_map or graphed_player_cats:
        edge_support_map["__meta__"] = {"graphed_player_cats": sorted(graphed_player_cats)}

    all_pcu = set(player_cat_direct_counts) | set(player_cat_mkt_counts)
    slug_collisions: Dict[Tuple[str, str], int] = {}
    for pcid, u in all_pcu:
        for sl in player_node_slugs.get(u, []):
            slug_collisions[(pcid, sl)] = slug_collisions.get((pcid, sl), 0) + 1

    for pcid, u in all_pcu:
        cnt = player_cat_direct_counts.get((pcid, u)) or player_cat_mkt_counts.get((pcid, u), 0)
        p_entry: Dict[str, Any] = {
            "n_edges": cnt,
            "graph_support": 0.70,
            "player_node_id": u,
        }
        if u in player_full_slug:
            p_entry["player_label_slug"] = player_full_slug[u]
        for idx_s, sl in enumerate(player_node_slugs.get(u, [])):
            if idx_s > 0 and slug_collisions.get((pcid, sl), 0) > 1:
                continue
            edge_support_map[f"player_cat:{pcid}:{sl}"] = dict(p_entry)

    return edge_support_map


def _normalize_monotonic_subject(
    cat_id: str,
    parent_cat: str,
    target: str,
    canon_p: str = "",
    offer: Optional[Dict[str, Any]] = None,
) -> str:
    if cat_id in ("17", "24", "25"):
        raw_p = str(
            canon_p
            or (offer.get("player_name") if isinstance(offer, dict) else "")
            or (offer.get("goalkeeper_name") if isinstance(offer, dict) else "")
            or ""
        ).strip()
        if raw_p:
            return _normalize_player_slug(raw_p)
        if cat_id in ("17", "24"):
            return _normalize_player_slug(target)
    if parent_cat in _FIXED_HOME_MONOTONIC_CATS:
        return "home"
    if parent_cat in _FIXED_AWAY_MONOTONIC_CATS:
        return "away"
    if parent_cat in _FIXED_TOTAL_MONOTONIC_CATS:
        return "total"
    tl = str(target or "").strip().lower()
    if tl in ("home", "local", "1"):
        return "home"
    if tl in ("away", "visitante", "2"):
        return "away"
    if tl in ("", "match", "total", "both", "ambos"):
        return "total"
    return tl


def _evaluate_monotonic_groups(
    monotonic_groups: Dict[Tuple[str, str, str], List[Tuple[float, float, str, str]]],
    *,
    spanish_errors: bool = False,
) -> Tuple[List[str], List[str]]:
    """
    Checks Over/Under odds monotonicity per (parent_cat, normalized_subject, direction).
    Enforces strict hard errors within the same bookmaker/provider (or untagged provider),
    and emits non-blocking cross-provider vig warnings across distinct named bookmakers
    so valid multi-bookmaker lines are never falsely rejected.
    """
    errors: List[str] = []
    warnings: List[str] = []

    for (p_cat, tgt, dir_k), items in monotonic_groups.items():
        if len(items) < 2:
            continue
        by_prov: Dict[str, List[Tuple[float, float, str, str]]] = {}
        for it in items:
            by_prov.setdefault(it[3], []).append(it)

        for prov_k, p_items in by_prov.items():
            if len(p_items) < 2:
                continue
            sorted_p = sorted(p_items, key=lambda x: x[0])
            for i in range(len(sorted_p) - 1):
                l1, o1, k1, _ = sorted_p[i]
                l2, o2, k2, _ = sorted_p[i + 1]
                if l2 <= l1 + 1e-6:
                    continue
                if dir_k == "over" and o2 < o1 - 1e-6:
                    if spanish_errors:
                        errors.append(
                            f"Invariante de monotonicidad violada (Cat {p_cat} OVER '{tgt}'): "
                            f"'{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})."
                        )
                    else:
                        errors.append(
                            f"Non-monotonic OVER odds in Cat {p_cat} ({tgt}): '{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})"
                        )
                elif dir_k == "under" and o2 > o1 + 1e-6:
                    if spanish_errors:
                        errors.append(
                            f"Invariante de monotonicidad violada (Cat {p_cat} UNDER '{tgt}'): "
                            f"'{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})."
                        )
                    else:
                        errors.append(
                            f"Non-monotonic UNDER odds in Cat {p_cat} ({tgt}): '{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})"
                        )

        if len(by_prov) > 1:
            sorted_all = sorted(items, key=lambda x: x[0])
            for i in range(len(sorted_all) - 1):
                l1, o1, k1, pr1 = sorted_all[i]
                l2, o2, k2, pr2 = sorted_all[i + 1]
                if l2 <= l1 + 1e-6 or pr1 == pr2:
                    continue
                if not pr1 or not pr2:
                    if dir_k == "over" and o2 < o1 - 1e-6:
                        if spanish_errors:
                            errors.append(
                                f"Invariante de monotonicidad violada (Cat {p_cat} OVER '{tgt}'): "
                                f"'{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})."
                            )
                        else:
                            errors.append(
                                f"Non-monotonic OVER odds in Cat {p_cat} ({tgt}): '{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})"
                            )
                    elif dir_k == "under" and o2 > o1 + 1e-6:
                        if spanish_errors:
                            errors.append(
                                f"Invariante de monotonicidad violada (Cat {p_cat} UNDER '{tgt}'): "
                                f"'{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})."
                            )
                        else:
                            errors.append(
                                f"Non-monotonic UNDER odds in Cat {p_cat} ({tgt}): '{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2})"
                            )
                else:
                    if (dir_k == "over" and o2 < o1 - 1e-6) or (dir_k == "under" and o2 > o1 + 1e-6):
                        warnings.append(
                            f"Cross-provider {dir_k.upper()} odds vig inversion in Cat {p_cat} ({tgt}): "
                            f"'{k1}' ({pr1}, line={l1}, odds={o1}) vs '{k2}' ({pr2}, line={l2}, odds={o2})"
                        )

    return errors, warnings


def _validate_not_offered_categories(bundle: Dict[str, Any]) -> Tuple[List[str], List[str], Dict[str, Any]]:
    """Validates not_offered_verified_categories against canonical 01..40 and active offers[]."""
    from pony_engine.catalog_40 import CATALOG_BY_ID, CATALOG_BY_KEY

    errors: List[str] = []
    warnings: List[str] = []
    has_explicit_field = any(
        k in bundle and bundle.get(k) is not None
        for k in ("not_offered_verified_categories", "verified_not_offered_categories", "not_offered_categories")
    )
    raw_items: List[Any] = []
    for k in ("not_offered_verified_categories", "verified_not_offered_categories", "not_offered_categories"):
        val = bundle.get(k)
        if val is None:
            continue
        if isinstance(val, str):
            raw_items.extend(s.strip() for s in val.split(",") if s.strip())
        elif isinstance(val, (list, tuple, set)):
            raw_items.extend(val)
        else:
            errors.append(f"'{k}' debe ser una lista de IDs canónicos ('01'..'40'), recibido {type(val).__name__}.")

    verified_no_set: Set[str] = set()
    wildcard_all = False
    for item in raw_items:
        if isinstance(item, dict):
            c_str = str(item.get("category_id") or item.get("key") or item.get("category") or "").strip()
        elif isinstance(item, bool):
            errors.append(f"not_offered_verified_categories contiene valor inválido: {item!r}.")
            continue
        else:
            c_str = str(item).strip()
        if not c_str:
            continue
        if c_str.upper() in ("ALL_OTHER", "ALL_REMAINING", "AUTO", "*", "TRUE"):
            wildcard_all = True
            continue
        if c_str in CATALOG_BY_ID:
            verified_no_set.add(c_str)
        elif c_str.lower() in CATALOG_BY_KEY:
            verified_no_set.add(CATALOG_BY_KEY[c_str.lower()].category_id)
        else:
            resolved_cid = ""
            try:
                cand_cid = f"{int(c_str):02d}"
                if cand_cid in CATALOG_BY_ID:
                    resolved_cid = cand_cid
            except ValueError:
                cand_cid = c_str.zfill(2)
                if cand_cid in CATALOG_BY_ID:
                    resolved_cid = cand_cid
            if resolved_cid:
                verified_no_set.add(resolved_cid)
            else:
                errors.append(
                    f"not_offered_verified_categories contiene category_id inválido '{item}' (debe estar en '01'..'40')."
                )

    available_cats: Set[str] = set()
    not_offered_offer_cats: Set[str] = set()
    for o in (bundle.get("offers") or []):
        if not isinstance(o, dict):
            continue
        cid = str(o.get("category_id", "")).zfill(2)
        if cid not in CATALOG_BY_ID:
            continue
        st = str(o.get("offer_status", "AVAILABLE")).strip().upper()
        if st in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE"):
            not_offered_offer_cats.add(cid)
        elif not o.get("is_synthetic_benchmark", False):
            available_cats.add(cid)

    overlap = sorted(available_cats & verified_no_set)
    if overlap:
        errors.append(
            f"Conflicto en inventario 40: categoría(s) {overlap} declaradas simultáneamente como AVAILABLE en offers[] y en not_offered_verified_categories."
        )

    all_40 = set(CATALOG_BY_ID.keys())
    unknown_cats = [] if wildcard_all else sorted(all_40 - available_cats - verified_no_set - not_offered_offer_cats)
    if has_explicit_field and unknown_cats and not errors:
        warnings.append(
            f"{len(unknown_cats)} canonical category(ies) left UNKNOWN (neither in offers[] nor not_offered_verified_categories): {unknown_cats[:10]}"
        )

    return errors, warnings, {
        "offered_categories": sorted(available_cats),
        "not_offered_verified_categories": sorted(verified_no_set | (not_offered_offer_cats - available_cats)),
        "unknown_categories": unknown_cats,
    }


def _validate_offer_structure(
    offer: Dict[str, Any],
    sel_key: str,
    cat_id: str,
    home_name: str = "",
    away_name: str = "",
) -> Optional[str]:
    """Validates market_title FT_90 keywords, Cat 06 Asian quarter lines/sides, and O/U line+direction."""
    import math
    import re

    mkt_title = str(offer.get("market_title") or "")
    bad_title_kw = _find_forbidden_period_keyword(mkt_title)
    if bad_title_kw:
        return (
            f"Oferta '{sel_key}' viola la invariante FT_90 en market_title='{mkt_title}' "
            f"(término prohibido '{bad_title_kw}')."
        )

    raw_line = offer.get("line")
    dir_l = str(offer.get("direction") or "").strip().lower()
    tgt_l = str(offer.get("target") or "").strip().lower()

    if cat_id == "06":
        if raw_line is None or isinstance(raw_line, bool):
            return f"Oferta '{sel_key}' (Cat 06 Handicap Asiático) requiere 'line' numérica (.0/.25/.5/.75), recibido {raw_line!r}."
        try:
            f_line = float(raw_line)
        except (TypeError, ValueError):
            return f"Oferta '{sel_key}' (Cat 06 Handicap Asiático) tiene 'line' no numérica: {raw_line!r}."
        if not math.isfinite(f_line) or abs(f_line * 4.0 - round(f_line * 4.0)) > 1e-6:
            return (
                f"Oferta '{sel_key}' (Cat 06 Handicap Asiático) requiere línea exacta de cuartos "
                f"(.0/.25/.5/.75), recibido line={raw_line!r}."
            )
        if dir_l in ("x", "draw", "empate", "tie", "over", "under") or tgt_l in (
            "x",
            "draw",
            "empate",
            "tie",
            "total",
            "both",
            "ambos",
        ):
            return (
                f"Oferta '{sel_key}' (Cat 06 Handicap Asiático) requiere lado de equipo explícito "
                f"(target/direction home/away; Hándicap Europeo 3-way u Over/Under prohibido)."
            )
        side_ok = tgt_l in ("home", "away", "local", "visitante", "1", "2") or dir_l in (
            "home",
            "away",
            "local",
            "visitante",
            "1",
            "2",
        )
        if not side_ok:
            comb_txt = f"{tgt_l} {sel_key} {mkt_title}".lower()
            side_matches = set(re.findall(r"(?:^|[^a-z0-9])(home|away|local|visitante)(?:$|[^a-z0-9])", comb_txt))
            h_kw = bool(side_matches & {"home", "local"})
            a_kw = bool(side_matches & {"away", "visitante"})
            if h_kw != a_kw:
                side_ok = True
            elif home_name or away_name:
                from pony_engine.team_aliases import expand_team_alias_tokens, fold_identifier

                h_toks = set(expand_team_alias_tokens(home_name)) if home_name else set()
                a_toks = set(expand_team_alias_tokens(away_name)) if away_name else set()
                h_uniq = h_toks - a_toks
                a_uniq = a_toks - h_toks
                hay = f" {fold_identifier(f'{tgt_l} {sel_key} {mkt_title}').upper()} "
                h_hit = any(f" {tk} " in hay for tk in h_uniq)
                a_hit = any(f" {tk} " in hay for tk in a_uniq)
                if h_hit != a_hit:
                    side_ok = True
            elif tgt_l not in ("", "match"):
                side_ok = True
        if not side_ok:
            return (
                f"Oferta '{sel_key}' (Cat 06 Handicap Asiático) requiere lado de equipo explícito "
                f"(target/direction home/away; Hándicap Europeo 3-way u Over/Under prohibido)."
            )

    elif cat_id == "05" or (cat_id.isdigit() and 7 <= int(cat_id) <= 40):
        if raw_line is None or isinstance(raw_line, bool):
            return f"Oferta '{sel_key}' (Cat {cat_id}) requiere 'line' numérica != None."
        try:
            f_line = float(raw_line)
        except (TypeError, ValueError):
            return f"Oferta '{sel_key}' (Cat {cat_id}) tiene 'line' no numérica: {raw_line!r}."
        if not math.isfinite(f_line):
            return f"Oferta '{sel_key}' (Cat {cat_id}) tiene 'line' no finita: {raw_line!r}."
        if dir_l not in ("over", "under"):
            return f"Oferta '{sel_key}' (Cat {cat_id}) requiere direction en ('over', 'under'), recibido {offer.get('direction')!r}."

    return None


def _collect_bundle_hygiene_warnings(bundle: Dict[str, Any]) -> List[str]:
    """Collects non-blocking provenance, temporal leakage, and physical coherence warnings (stdlib-only)."""
    import re

    warnings: List[str] = []
    nodes, edges = _extract_bundle_nodes_edges(bundle)
    offers = bundle.get("offers") or []
    sources = bundle.get("sources") or []
    observations = bundle.get("observations") or []
    h_params = bundle.get("home_params") or {}
    a_params = bundle.get("away_params") or {}

    if "nodes" not in bundle and ("graph_nodes" in bundle or "causal_nodes" in bundle):
        warnings.append("Bundle uses legacy node key ('graph_nodes'/'causal_nodes'); prefer canonical 'nodes'")
    if "causal_edges" not in bundle and ("graph_edges" in bundle or "edges" in bundle):
        warnings.append("Bundle uses legacy edge key ('graph_edges'/'edges'); prefer canonical 'causal_edges'")

    node_epistemic: Dict[str, str] = {}
    has_low_block_node = False
    for n in nodes:
        if isinstance(n, dict) and n.get("node_id"):
            nid = str(n["node_id"]).strip()
            ntag = str(n.get("epistemic_tag") or n.get("epistemic_status") or "EXTRACTED").strip().upper()
            node_epistemic[nid] = ntag
            comb_n = f"{nid} {n.get('label', '')}".upper()
            if (
                any(k in comb_n for k in ("LOW_BLOCK", "SHOT_BLOCK", "BLOQUE BAJO", "BLOQUE_BAJO"))
                and not any(neg in comb_n for neg in ("SIN BLOQUE", "SIN_BLOQUE", "NO BLOCK", "NO_BLOCK"))
            ):
                has_low_block_node = True

    escalated: List[str] = []
    non_canonical_rels: List[str] = []
    legacy_edge_ep_keys = 0
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        if ("source" not in edge and "source_node_id" in edge) or ("target" not in edge and "target_node_id" in edge):
            legacy_edge_ep_keys += 1
        etag = str(edge.get("epistemic_tag") or edge.get("epistemic_status") or "EXTRACTED").strip().upper()
        src = str(edge.get("source") or edge.get("source_node_id") or "").strip()
        tgt = str(edge.get("target") or edge.get("target_node_id") or "").strip()
        rel_l = str(edge.get("relation") or edge.get("mechanism") or edge.get("edge_type") or "").strip().lower()
        if rel_l in ("inhibited", "attenuated"):
            non_canonical_rels.append(f"{src}->{tgt}({rel_l})")
        if etag == "EXTRACTED" and src and node_epistemic.get(src) == "INFERRED":
            escalated.append(f"{src}->{tgt}")
    if escalated:
        warnings.append(
            f"{len(escalated)} causal_edge(s) with epistemic_tag='EXTRACTED' connect from INFERRED node(s): {escalated[:4]}"
        )
    if legacy_edge_ep_keys:
        warnings.append(
            f"{legacy_edge_ep_keys} causal_edge(s) use 'source_node_id'/'target_node_id' instead of canonical 'source'/'target'"
        )
    if non_canonical_rels:
        warnings.append(
            f"{len(non_canonical_rels)} causal_edge(s) use non-canonical relation ('inhibited'/'attenuated'); prefer 'prevented' or 'contradicts': {non_canonical_rels[:4]}"
        )

    source_providers_exact: Set[str] = set()
    source_provider_tokens: Set[str] = set()
    seen_source_ids: Set[str] = set()
    dup_source_ids: List[str] = []
    t_clock = bundle.get("temporal_clock") if isinstance(bundle.get("temporal_clock"), dict) else {}
    raw_as_of = bundle.get("as_of_utc") if bundle.get("as_of_utc") is not None else t_clock.get("as_of_utc")
    as_of_dt = _parse_iso_utc(raw_as_of)
    future_leaks: List[str] = []
    missing_src_pub: List[str] = []

    for idx_s, src in enumerate(sources):
        if not isinstance(src, dict):
            continue
        sid = str(src.get("source_id") or "").strip()
        if sid:
            if sid in seen_source_ids and sid not in dup_source_ids:
                dup_source_ids.append(sid)
            seen_source_ids.add(sid)
        prov = str(src.get("provider") or "").strip().lower()
        if prov:
            source_providers_exact.add(prov)
            for tok in re.split(r"[_/,\s\-]+", prov):
                if tok:
                    source_provider_tokens.add(tok)
        raw_src_pub = str(src.get("published_at_utc") or "").strip()
        if not raw_src_pub:
            missing_src_pub.append(sid or prov or f"source_{idx_s}")
        if as_of_dt is not None:
            pub_dt = _parse_iso_utc(src.get("published_at_utc"))
            if pub_dt is not None and pub_dt > as_of_dt:
                future_leaks.append(f"source:{sid or prov or idx_s}({src.get('published_at_utc')})")

    if dup_source_ids:
        warnings.append(f"Duplicate source_id(s) in sources[]: {dup_source_ids[:8]}")
    if missing_src_pub:
        warnings.append(f"Source(s) in sources[] missing 'published_at_utc' timestamp: {missing_src_pub[:6]}")

    def _is_provider_backed(raw_p: str) -> bool:
        pl = raw_p.lower()
        if pl in source_providers_exact or pl in source_provider_tokens:
            return True
        toks = [t for t in re.split(r"[_/,\s\-]+", pl) if t]
        return len(toks) > 1 and all(t in source_provider_tokens for t in toks)

    missing_providers: List[str] = []
    seen_missing_prov: Set[str] = set()
    has_discipline_offers = False
    cat05_team_targets: List[str] = []
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        if str(offer.get("offer_status", "AVAILABLE")).strip().upper() in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE"):
            continue
        cid_o = str(offer.get("category_id", "")).zfill(2)
        if cid_o in ("09", "10", "26", "27", "28"):
            has_discipline_offers = True
        if cid_o == "05":
            tgt_o = str(offer.get("target") or "").strip().lower()
            if tgt_o in ("home", "away", "local", "visitante") and not offer.get("is_synthetic_benchmark"):
                cat05_team_targets.append(f"{offer.get('selection_key', '?')}({tgt_o})")
        raw_prov = str(offer.get("provider") or offer.get("bookmaker") or "").strip()
        if not raw_prov:
            continue
        prov_l = raw_prov.lower()
        if not _is_provider_backed(raw_prov):
            if prov_l not in seen_missing_prov:
                seen_missing_prov.add(prov_l)
                missing_providers.append(raw_prov)
    if cat05_team_targets:
        warnings.append(
            f"Cat 05 ('goles_mas_menos') offer(s) specify team target instead of canonical match 'total': {cat05_team_targets[:6]}"
        )
    if missing_providers:
        warnings.append(
            f"Offer provider(s) absent from sources[]: {missing_providers[:8]}"
        )

    _internal_obs_providers = {"pony_engine_params_topup", "pony_engine", "calculated", "internal"}
    missing_obs_providers: List[str] = []
    seen_missing_obs: Set[str] = set()
    for idx_o, obs in enumerate(observations):
        if not isinstance(obs, dict):
            continue
        oprov = str(obs.get("provider") or "").strip()
        if oprov and oprov.lower() not in _internal_obs_providers:
            if not _is_provider_backed(oprov):
                ol = oprov.lower()
                if ol not in seen_missing_obs:
                    seen_missing_obs.add(ol)
                    missing_obs_providers.append(oprov)
        if as_of_dt is not None:
            pub_dt = _parse_iso_utc(obs.get("published_at_utc"))
            if pub_dt is not None and pub_dt > as_of_dt:
                future_leaks.append(f"obs:{obs.get('metric', idx_o)}({obs.get('published_at_utc')})")

    if missing_obs_providers:
        warnings.append(
            f"Observation provider(s) absent from sources[]: {missing_obs_providers[:8]}"
        )
    if future_leaks:
        warnings.append(
            f"TEMPORAL_FUTURE_LEAK: {len(future_leaks)} entry(ies) have published_at_utc > as_of_utc ({bundle.get('as_of_utc')}): {future_leaks[:6]}"
        )

    def _norm_share(val: Any) -> Optional[float]:
        if val is None or isinstance(val, bool):
            return None
        try:
            fv = float(val)
            return (fv / 100.0) if fv > 1.0 else fv
        except (TypeError, ValueError):
            return None

    if isinstance(h_params, dict) and isinstance(a_params, dict):
        pos_h = _norm_share(h_params.get("possession_share"))
        pos_a = _norm_share(a_params.get("possession_share"))
        if pos_h is not None and pos_a is not None and abs((pos_h + pos_a) - 1.0) > 0.08:
            warnings.append(
                f"Possession share sum={pos_h + pos_a:.3f} deviates >0.08 from 1.00 (home={pos_h:.3f}, away={pos_a:.3f})"
            )

        tilt_h = _norm_share(h_params.get("field_tilt"))
        tilt_a = _norm_share(a_params.get("field_tilt"))
        if tilt_h is not None and tilt_a is not None and abs((tilt_h + tilt_a) - 1.0) > 0.08:
            warnings.append(
                f"Field tilt sum={tilt_h + tilt_a:.3f} deviates >0.08 from 1.00 (home={tilt_h:.3f}, away={tilt_a:.3f})"
            )

        comp_raw = str(bundle.get("competition") or "").strip()
        comp_u = comp_raw.upper()
        _intl_kws = (
            "NATIONS LEAGUE",
            "WORLD CUP",
            "MUNDIAL",
            "COPA AMERICA",
            "COPA AMÉRICA",
            "EURO ",
            "EUROPEAN QUALIF",
            "WCQ",
            "ELIMINATORIA",
            "CLASIFICATORIA",
            "INTERNATIONAL FRIENDLY",
            "AMISTOSO INTERNACIONAL",
            "AFCON",
            "GOLD CUP",
            "ASIAN CUP",
            "FIFA",
        )
        _club_cont_kws = ("CHAMPIONS LEAGUE", "EUROPA LEAGUE", "CONFERENCE LEAGUE", "LIBERTADORES", "SUDAMERICANA", "CLUB WORLD")
        is_intl_fifa = any(k in comp_u for k in _intl_kws) and not any(ck in comp_u for ck in _club_cont_kws)
        if is_intl_fifa:
            try:
                hm21 = int(h_params["matches_21d"]) if h_params.get("matches_21d") is not None else 0
                am21 = int(a_params["matches_21d"]) if a_params.get("matches_21d") is not None else 0
                if hm21 > 3 or am21 > 3:
                    warnings.append(
                        f"FIFA/international competition '{comp_raw}' declares matches_21d > 3 (home={hm21}, away={am21})"
                    )
            except (TypeError, ValueError):
                pass

        for side_lbl, own_p, riv_p in (("Home", h_params, a_params), ("Away", a_params, h_params)):
            try:
                xga_v = float(own_p["expected_xga"]) if own_p.get("expected_xga") is not None else None
                riv_blk = float(riv_p.get("opponent_block_rate") or 0.0)
                own_blk = float(own_p.get("opponent_block_rate") or 0.0)
                if xga_v is not None and xga_v > 2.2 and (riv_blk >= 0.255 or own_blk >= 0.255 or has_low_block_node):
                    warnings.append(
                        f"{side_lbl} expected_xga={xga_v:.2f} > 2.2 coexists with LOW_BLOCK / opponent_block_rate >= 0.255"
                    )
            except (TypeError, ValueError):
                pass

    has_conf_ref, explicit_unconf_ref = _is_referee_confirmed_state(bundle)
    if explicit_unconf_ref:
        warnings.append("Referee is explicitly unconfirmed (REFEREE_UNCONFIRMED)")
    elif has_discipline_offers and not has_conf_ref:
        warnings.append("Discipline offers (Cat 09/10/26-28) present without confirmed referee")

    if offers and not (bundle.get("set_piece_audit") or bundle.get("set_piece_gate")):
        warnings.append("Missing top-level 'set_piece_audit' / 'set_piece_gate' metadata")

    raw_ko = bundle.get("kickoff_utc") if bundle.get("kickoff_utc") is not None else t_clock.get("kickoff_utc")
    ko_dt = _parse_iso_utc(raw_ko)
    if as_of_dt is not None and ko_dt is not None:
        h_ko = round((ko_dt - as_of_dt).total_seconds() / 3600.0, 2)
        if h_ko < 0.0:
            warnings.append(
                f"POST_KICKOFF_AUDIT: as_of_utc is {abs(h_ko):.2f}h AFTER kickoff_utc (post-kickoff audit mode only)"
            )
        elif 0.0 <= h_ko <= 1.25:
            total_profs_n = 0
            conf_profs_n = 0
            for side_k in ("home_params", "away_params"):
                side_d = bundle.get(side_k) if isinstance(bundle.get(side_k), dict) else {}
                raw_pr = side_d.get("player_profiles")
                items_pr = raw_pr if isinstance(raw_pr, list) else (list(raw_pr.values()) if isinstance(raw_pr, dict) else [])
                for p_it in items_pr:
                    if isinstance(p_it, dict):
                        total_profs_n += 1
                        if p_it.get("starter_confirmed") is True:
                            conf_profs_n += 1
            if total_profs_n > 0 and conf_profs_n == 0:
                warnings.append(
                    f"OFFICIAL_XI_WINDOW ({h_ko:.2f}h to kickoff) active with 0 starter_confirmed=True in player_profiles"
                )

    floor_odds_offers: List[str] = []
    missing_odds_offers: List[str] = []
    for idx_fo, off_fo in enumerate(offers):
        if not isinstance(off_fo, dict):
            continue
        if off_fo.get("is_synthetic_benchmark") or str(off_fo.get("offer_status", "AVAILABLE")).strip().upper() != "AVAILABLE":
            continue
        raw_fo_odds = off_fo.get("odds_decimal")
        if raw_fo_odds is None:
            missing_odds_offers.append(str(off_fo.get("selection_key") or f"offer_{idx_fo}"))
        elif not isinstance(raw_fo_odds, bool):
            try:
                if float(raw_fo_odds) <= 1.04:
                    floor_odds_offers.append(str(off_fo.get("selection_key") or f"offer_{idx_fo}"))
            except (TypeError, ValueError):
                pass
    if missing_odds_offers:
        warnings.append(
            f"Offer(s) missing identifying odds_decimal: {missing_odds_offers[:6]}"
        )
    if floor_odds_offers:
        warnings.append(
            f"Offer(s) with floor odds_decimal <= 1.04 (low informational discrimination): {floor_odds_offers[:6]}"
        )

    return warnings


def compute_reasoning_completeness_audit(
    bundle: Dict[str, Any],
    *,
    orphan_offers_count: Optional[int] = None,
    unknown_categories_count: Optional[int] = None,
    offered_categories_count: Optional[int] = None,
    not_offered_verified_count: Optional[int] = None,
    epistemic_extracted_ratio: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Computes a deterministic 7-dimension Reasoning & Completeness Coefficient in [0.0, 1.0]
    and flags 'lazy agent' shortcuts (shallow market scans, missing 22 profiles, orphan offers,
    missing inhibitory counter-mechanisms, missing venue/set-piece/coach/calendar, or weak provenance).
    """
    nodes, edges = _extract_bundle_nodes_edges(bundle)
    offers = bundle.get("offers") or []
    sources = bundle.get("sources") or []
    observations = bundle.get("observations") or []
    h_params = bundle.get("home_params") if isinstance(bundle.get("home_params"), dict) else {}
    a_params = bundle.get("away_params") if isinstance(bundle.get("away_params"), dict) else {}

    if unknown_categories_count is None or offered_categories_count is None or not_offered_verified_count is None:
        _, _, cov_meta = _validate_not_offered_categories(bundle)
        unknown_cnt = len(cov_meta["unknown_categories"])
        offered_cats_cnt = len(cov_meta["offered_categories"])
        not_off_cnt = len(cov_meta["not_offered_verified_categories"])
    else:
        unknown_cnt = int(unknown_categories_count)
        offered_cats_cnt = int(offered_categories_count)
        not_off_cnt = int(not_offered_verified_count)

    real_offers = [
        o
        for o in offers
        if isinstance(o, dict)
        and not o.get("is_synthetic_benchmark")
        and str(o.get("offer_status", "AVAILABLE")).strip().upper() == "AVAILABLE"
    ]
    real_offers_cnt = len(real_offers)

    if orphan_offers_count is None:
        try:
            from pony_engine.catalog_40 import CATALOG_BY_ID
            from pony_engine.hypergraph_db import resolve_market_graph_support

            e_map = _build_bundle_graph_support_map(nodes, edges)
            orph_cnt = 0
            for o in real_offers:
                cid = str(o.get("category_id", "")).zfill(2)
                spec = CATALOG_BY_ID.get(cid)
                sk = str(o.get("selection_key", ""))
                pn = str(o.get("player_name") or o.get("goalkeeper_name") or "") or None
                if not e_map or resolve_market_graph_support(
                    sel_key=sk,
                    cat_id=cid,
                    target=str(o.get("target", "")),
                    direction=str(o.get("direction", "")).strip().lower(),
                    family=spec.family if spec else "",
                    graph_map=e_map,
                    line=o.get("line"),
                    player_name=pn,
                ) is None:
                    orph_cnt += 1
        except Exception:
            orph_cnt = 0
    else:
        orph_cnt = int(orphan_offers_count)

    def _extract_profs(raw_p: Any) -> List[Dict[str, Any]]:
        if isinstance(raw_p, list):
            return [p for p in raw_p if isinstance(p, dict)]
        if isinstance(raw_p, dict):
            return [v for v in raw_p.values() if isinstance(v, dict)]
        return []

    h_profs = _extract_profs(h_params.get("player_profiles"))
    a_profs = _extract_profs(a_params.get("player_profiles"))
    h_xi_profs = [p for p in h_profs if _is_active_xi_candidate(p)]
    a_xi_profs = [p for p in a_profs if _is_active_xi_candidate(p)]
    h_prof_cnt = len(h_xi_profs)
    a_prof_cnt = len(a_xi_profs)
    roles_complete = bool(
        h_xi_profs
        and a_xi_profs
        and all(_is_valid_player_role(p.get("role")) for p in (h_xi_profs + a_xi_profs))
    )

    edges_cnt = sum(1 for e in edges if isinstance(e, dict))
    nodes_cnt = sum(1 for n in nodes if isinstance(n, dict))
    _inhib_rels = {
        "prevented",
        "prevents",
        "contradicts",
        "contradicted",
        "inhibited",
        "inhibits",
        "blocked",
        "blocks",
        "attenuated",
        "attenuates",
        "constrained",
        "constrains",
        "counteracts",
        "suppresses",
        "suppressed",
    }
    has_inhibitory_edge = False
    for e in edges:
        if not isinstance(e, dict):
            continue
        rel = str(
            e.get("relation")
            or e.get("mechanism")
            or e.get("relation_type")
            or e.get("edge_type")
            or ""
        ).strip().lower()
        try:
            w_val = float(e.get("weight", 0.5))
        except (TypeError, ValueError):
            w_val = 0.5
        try:
            pol_val = float(e.get("polarity", 1))
        except (TypeError, ValueError):
            pol_val = 1.0
        if rel in _inhib_rels or w_val < 0.0 or pol_val < 0.0:
            has_inhibitory_edge = True
            break

    # Dimension 1 (0.18): Full 40-category partition without unaccounted categories
    d1_partition = max(0.0, 1.0 - (unknown_cnt / 40.0))

    # Dimension 2 (0.16): Commercial offer depth & multi-category coverage
    partitioned_total = min(40, offered_cats_cnt + not_off_cnt)
    if unknown_cnt == 0 and (real_offers_cnt >= 45 or (offered_cats_cnt > 0 and real_offers_cnt >= max(16, offered_cats_cnt * 2))):
        d2_offers = 1.0
    else:
        d2_offers = min(
            1.0,
            0.55 * min(1.0, real_offers_cnt / 45.0) + 0.45 * (partitioned_total / 40.0),
        )

    # Dimension 3 (0.16): 22-player XI profiles & explicit tactical roles
    d3_profiles = (
        0.45 * min(1.0, h_prof_cnt / 11.0)
        + 0.45 * min(1.0, a_prof_cnt / 11.0)
        + (0.10 if roles_complete else 0.0)
    )

    # Dimension 4 (0.16): Causal graph connectivity, zero orphans & counter-mechanism edges
    zero_orphan_ratio = max(0.0, 1.0 - (orph_cnt / max(1, real_offers_cnt))) if real_offers_cnt > 0 else 0.0
    d4_graph = (
        0.55 * zero_orphan_ratio
        + 0.25 * min(1.0, edges_cnt / 16.0)
        + 0.20 * (1.0 if has_inhibitory_edge else 0.35)
    )

    # Dimension 5 (0.14): 5 Scout context sub-pillars (coach+tenure, rest+21d, referee, venue, set_piece_audit)
    h_coach = _extract_coach_name(h_params, bundle, "home") or ""
    a_coach = _extract_coach_name(a_params, bundle, "away") or ""
    coach_ok = (
        bool(h_coach and h_coach.upper() != "DT_UNCONFIRMED")
        and bool(a_coach and a_coach.upper() != "DT_UNCONFIRMED")
        and h_params.get("coach_tenure_matches") is not None
        and a_params.get("coach_tenure_matches") is not None
    )
    rest_ok = (
        h_params.get("rest_days") is not None
        and a_params.get("rest_days") is not None
        and h_params.get("matches_21d") is not None
        and a_params.get("matches_21d") is not None
    )
    has_conf_ref, explicit_unconf_ref = _is_referee_confirmed_state(bundle)
    ref_ok = bool(has_conf_ref and not explicit_unconf_ref)
    _inv_venue = {"", "NONE", "NULL", "UNSPECIFIED", "VENUE_UNCONFIRMED", "UNCONFIRMED", "NO_DISPONIBLE", "TBD", "UNKNOWN"}
    venue_ok = False
    for cv in (
        bundle.get("venue"),
        bundle.get("stadium"),
        (bundle.get("venue_weather") or {}).get("venue") if isinstance(bundle.get("venue_weather"), dict) else None,
        (bundle.get("venue_weather") or {}).get("stadium") if isinstance(bundle.get("venue_weather"), dict) else None,
        (bundle.get("venue_weather") or {}).get("name") if isinstance(bundle.get("venue_weather"), dict) else None,
        (bundle.get("fixture_meta") or {}).get("venue") if isinstance(bundle.get("fixture_meta"), dict) else None,
        (bundle.get("context") or {}).get("venue") if isinstance(bundle.get("context"), dict) else None,
    ):
        if isinstance(cv, dict):
            cv_s = str(cv.get("name") or cv.get("venue") or cv.get("stadium") or "").strip()
        elif isinstance(cv, str):
            cv_s = cv.strip()
        else:
            cv_s = ""
        if cv_s and cv_s.upper() not in _inv_venue:
            venue_ok = True
            break
    set_piece_ok = bool(bundle.get("set_piece_audit") or bundle.get("set_piece_gate"))
    d5_context = 0.20 * sum(1.0 for flag in (coach_ok, rest_ok, ref_ok, venue_ok, set_piece_ok) if flag)

    # Dimension 6 (0.10): Advanced physics parametrization across both teams (16 slots)
    _phys_keys = (
        "expected_xg",
        "expected_xga",
        "expected_shots_against",
        "possession_share",
        "field_tilt",
        "ppda",
        "gk_save_rate",
        "formation",
    )
    filled_phys = 0
    for side_p in (h_params, a_params):
        for pk in _phys_keys:
            if side_p.get(pk) is not None and str(side_p.get(pk)).strip() != "":
                filled_phys += 1
    d6_physics = filled_phys / 16.0

    # Dimension 7 (0.10): Provenance, timestamps & epistemic honesty
    t_clock = bundle.get("temporal_clock") if isinstance(bundle.get("temporal_clock"), dict) else {}
    as_of_dt = _parse_iso_utc(bundle.get("as_of_utc") if bundle.get("as_of_utc") is not None else t_clock.get("as_of_utc"))
    valid_src_cnt = 0
    src_ts_ok = True
    for s in sources:
        if isinstance(s, dict) and str(s.get("url") or s.get("provider") or "").strip():
            valid_src_cnt += 1
            p_str = str(s.get("published_at_utc") or "").strip()
            if not p_str:
                src_ts_ok = False
            elif as_of_dt is not None:
                p_dt = _parse_iso_utc(p_str)
                if p_dt is not None and p_dt > as_of_dt:
                    src_ts_ok = False
        elif isinstance(s, str) and s.strip():
            valid_src_cnt += 1
            src_ts_ok = False

    obs_valid_cnt = 0
    obs_ts_ok = True
    for ob in observations:
        if isinstance(ob, dict) and str(ob.get("metric") or "").strip():
            obs_valid_cnt += 1
            if as_of_dt is not None and ob.get("published_at_utc"):
                ob_dt = _parse_iso_utc(ob.get("published_at_utc"))
                if ob_dt is not None and ob_dt > as_of_dt:
                    obs_ts_ok = False

    if epistemic_extracted_ratio is None:
        all_ep = [n for n in nodes if isinstance(n, dict)] + [e for e in edges if isinstance(e, dict)]
        if all_ep:
            ext_n = sum(
                1
                for x in all_ep
                if str(x.get("epistemic_tag") or x.get("epistemic_status") or "EXTRACTED").upper() in ("EXTRACTED", "CALCULATED")
            )
            ep_ratio = ext_n / len(all_ep)
        else:
            ep_ratio = 0.0
    else:
        ep_ratio = float(epistemic_extracted_ratio)

    zero_leaks_and_ts = bool(valid_src_cnt > 0 and src_ts_ok and obs_ts_ok)
    d7_provenance = (
        0.35 * min(1.0, valid_src_cnt / 4.0)
        + 0.30 * min(1.0, obs_valid_cnt / 8.0)
        + (0.20 if zero_leaks_and_ts else 0.0)
        + 0.15 * min(1.0, ep_ratio / 0.60)
    )

    coeff = round(
        0.18 * d1_partition
        + 0.16 * d2_offers
        + 0.16 * d3_profiles
        + 0.16 * d4_graph
        + 0.14 * d5_context
        + 0.10 * d6_physics
        + 0.10 * d7_provenance,
        4,
    )

    lazy_flags: List[str] = []
    if unknown_cnt > 0:
        lazy_flags.append("LAZY_UNKNOWN_CATEGORIES")
    if real_offers_cnt < 25 and (offered_cats_cnt >= 10 or not_off_cnt < 25):
        lazy_flags.append("LAZY_MKT_SCANNER_SHALLOW_OFFERS")
    if h_prof_cnt < 11 or a_prof_cnt < 11 or not roles_complete:
        lazy_flags.append("LAZY_INCOMPLETE_22_PROFILES")
    if orph_cnt > 0:
        lazy_flags.append("LAZY_TAC22_ORPHAN_OFFERS")
    if edges_cnt > 0 and not has_inhibitory_edge:
        lazy_flags.append("LAZY_NO_INHIBITORY_COUNTER_EDGES")
    if not (coach_ok and rest_ok and venue_ok and set_piece_ok):
        lazy_flags.append("LAZY_SCOUT_MISSING_PILLARS")
    if filled_phys < 12:
        lazy_flags.append("LAZY_MISSING_ADVANCED_PHYSICS")
    if valid_src_cnt < 3 or obs_valid_cnt < 4 or not zero_leaks_and_ts:
        lazy_flags.append("LAZY_WEAK_PROVENANCE_OR_TIMESTAMPS")

    if coeff >= 0.92 and not lazy_flags:
        grade = "S_ELITE"
    elif coeff >= 0.85:
        grade = "A_HIGH"
    elif coeff >= 0.70:
        grade = "B_ACCEPTABLE"
    else:
        grade = "C_LAZY_INCOMPLETE"

    return {
        "reasoning_coefficient": coeff,
        "reasoning_grade": grade,
        "lazy_agent_flags": lazy_flags,
        "dimensions": {
            "d1_catalog_40_partition": round(d1_partition, 4),
            "d2_commercial_offer_depth": round(d2_offers, 4),
            "d3_tactical_22_profiles_and_roles": round(d3_profiles, 4),
            "d4_causal_graph_and_zero_orphans": round(d4_graph, 4),
            "d5_context_5_pillars": round(d5_context, 4),
            "d6_advanced_physics_16_slots": round(d6_physics, 4),
            "d7_provenance_and_temporal": round(d7_provenance, 4),
        },
        "counts": {
            "real_offers": real_offers_cnt,
            "offered_categories": offered_cats_cnt,
            "not_offered_verified_categories": not_off_cnt,
            "unknown_categories": unknown_cnt,
            "home_profiles": h_prof_cnt,
            "away_profiles": a_prof_cnt,
            "nodes": nodes_cnt,
            "causal_edges": edges_cnt,
            "orphan_offers": orph_cnt,
            "has_inhibitory_edge": has_inhibitory_edge,
            "filled_physics_slots": filled_phys,
            "valid_sources": valid_src_cnt,
            "valid_observations": obs_valid_cnt,
        },
    }


def _validate_input_bundle_content(raw_content: str) -> tuple[bool, str]:
    try:
        bundle = json.loads(raw_content)
    except Exception as exc:
        return False, f"input_bundle.json contiene JSON inválido: {exc}"
    if not isinstance(bundle, dict):
        return False, "input_bundle.json debe ser un objeto JSON en la raíz."

    from pony_engine.catalog_40 import CATALOG_BY_ID, FORBIDDEN_MARKET_KEYWORDS, is_period_allowed

    for req_key in ("fixture_id", "home_params", "away_params", "offers"):
        if req_key not in bundle:
            return False, f"input_bundle.json omite la clave obligatoria '{req_key}'."

    h_params = bundle.get("home_params") or {}
    a_params = bundle.get("away_params") or {}
    h_raw = h_params.get("player_profiles")
    a_raw = a_params.get("player_profiles")
    if h_raw is None:
        h_raw = []
    if a_raw is None:
        a_raw = []
    if not isinstance(h_raw, (list, dict)) or not isinstance(a_raw, (list, dict)):
        return False, "home_params/away_params 'player_profiles' debe ser list o dict (recibido tipo inválido)."

    nodes_list, edges_list = _extract_bundle_nodes_edges(bundle)
    prof_errors, prof_warnings = _validate_player_profiles_list(
        h_raw,
        a_raw,
        nodes=nodes_list or None,
        edges=edges_list or None,
        set_piece_info=bundle.get("set_piece_gate") or bundle.get("set_piece_audit"),
        home_name=str(h_params.get("name") or "Home"),
        away_name=str(a_params.get("name") or "Away"),
    )
    if prof_errors:
        return False, prof_errors[0]

    no_errors, no_warnings, _ = _validate_not_offered_categories(bundle)
    if no_errors:
        return False, no_errors[0]

    hygiene_warnings = list(prof_warnings) + list(no_warnings) + _collect_bundle_hygiene_warnings(bundle)
    profile_status_by_name: Dict[str, str] = {}
    for p_cont in (h_raw, a_raw):
        p_iter = (
            p_cont
            if isinstance(p_cont, list)
            else ([dict(pv, player=pv.get("player") or pk) for pk, pv in p_cont.items() if isinstance(pv, dict)] if isinstance(p_cont, dict) else [])
        )
        for p_it in p_iter:
            if isinstance(p_it, dict):
                p_nm = str(p_it.get("player") or p_it.get("player_name") or p_it.get("name") or "").strip()
                if p_nm:
                    profile_status_by_name[p_nm] = str(p_it.get("status") or "").strip().upper()

    h_profiles = (
        {str(p.get("player") or p.get("player_name") or p.get("name") or "").strip() for p in h_raw if isinstance(p, dict)}
        if isinstance(h_raw, list)
        else {str(v.get("player") or k).strip() if isinstance(v, dict) else str(k).strip() for k, v in h_raw.items()}
    )
    a_profiles = (
        {str(p.get("player") or p.get("player_name") or p.get("name") or "").strip() for p in a_raw if isinstance(p, dict)}
        if isinstance(a_raw, list)
        else {str(v.get("player") or k).strip() if isinstance(v, dict) else str(k).strip() for k, v in a_raw.items()}
    )
    all_profiles = {p for p in (h_profiles | a_profiles) if p}
    player_aliases = bundle.get("player_aliases") or {}

    seen_sel_keys: set[str] = set()
    monotonic_groups: dict[tuple[str, str, str], list[tuple[float, float, str, str]]] = {}

    for idx, offer in enumerate(bundle.get("offers", [])):
        if not isinstance(offer, dict):
            return False, f"Oferta #{idx} no es un objeto JSON válido."
        sel_key = str(offer.get("selection_key", f"offer_{idx}"))
        if sel_key in seen_sel_keys:
            return False, f"Oferta duplicada con selection_key='{sel_key}' en input_bundle.json."
        seen_sel_keys.add(sel_key)

        offer_status = str(offer.get("offer_status", "AVAILABLE")).strip().upper()
        if offer_status in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE"):
            continue

        cat_id = str(offer.get("category_id", "")).zfill(2)
        raw_settle = offer.get("settlement_period")
        raw_period = offer.get("period")
        if raw_settle and raw_period:
            period = str(raw_period) if not is_period_allowed(str(raw_period)) else str(raw_settle)
        else:
            period = str(raw_settle or raw_period or "FT_90")
        target = str(offer.get("target", ""))
        if cat_id not in CATALOG_BY_ID:
            return False, f"Oferta '{sel_key}' usa category_id='{cat_id}' fuera del catálogo canónico 01..40."
        if (
            not is_period_allowed(period)
            or (raw_period and not is_period_allowed(str(raw_period)))
            or _find_forbidden_period_keyword(sel_key, extra_keywords=FORBIDDEN_MARKET_KEYWORDS) is not None
        ):
            return False, f"Oferta '{sel_key}' viola la invariante FT_90 (periodo='{raw_period or period}'). Prohibidos mercados 1T/2T/HT-FT."

        struct_err = _validate_offer_structure(
            offer,
            sel_key,
            cat_id,
            home_name=str(h_params.get("name") or ""),
            away_name=str(a_params.get("name") or ""),
        )
        if struct_err:
            return False, struct_err

        # P-03: Evaluate offer.get("player_name") or offer.get("target")
        candidate_player = offer.get("player_name") or offer.get("target") or ""
        if str(candidate_player).strip().lower() in ("home", "away", "local", "visitante", "match"):
            candidate_player = offer.get("player_name") or ""

        canon_p = ""
        if cat_id in ("17", "24"):
            if not all_profiles:
                return False, (
                    f"Oferta de jugador '{sel_key}' (Cat {cat_id}) requiere 'player_profiles' "
                    "no vacío en home_params/away_params."
                )
            if not candidate_player:
                return False, f"Oferta de jugador '{sel_key}' (Cat {cat_id}) no especifica un jugador en 'player_name' ni 'target'."
            ok_p, msg_p, canon_p = _resolve_player_target(candidate_player, all_profiles, aliases=player_aliases)
            if not ok_p:
                return False, f"Oferta de jugador '{sel_key}' {msg_p}"
            if canon_p and "player_name" not in offer:
                offer["player_name"] = canon_p
            if canon_p and profile_status_by_name.get(canon_p) in _UNAVAILABLE_PLAYER_STATUSES:
                hygiene_warnings.append(
                    f"Player offer '{sel_key}' (Cat {cat_id}) targets unavailable player '{canon_p}' (status={profile_status_by_name[canon_p]})"
                )
        elif cat_id == "25" and all_profiles:
            cand_gk = candidate_player or offer.get("goalkeeper_name") or ""
            if cand_gk:
                ok_gk, _, c_gk = _resolve_player_target(cand_gk, all_profiles, aliases=player_aliases)
                if ok_gk and c_gk:
                    canon_p = c_gk
                    if profile_status_by_name.get(canon_p) in _UNAVAILABLE_PLAYER_STATUSES:
                        hygiene_warnings.append(
                            f"GK offer '{sel_key}' (Cat 25) targets unavailable goalkeeper '{canon_p}' (status={profile_status_by_name[canon_p]})"
                        )

        if cat_id in ("17", "24", "25") and offer.get("dnp_rule_verified") is False:
            return False, f"Oferta de jugador/arquero '{sel_key}' (Cat {cat_id}) tiene dnp_rule_verified=False."
        if cat_id == "25" and (canon_p or offer.get("player_name") or offer.get("goalkeeper_name")):
            if offer.get("dnp_rule_verified") is None:
                hygiene_warnings.append(f"GK offer '{sel_key}' (Cat 25) omitted explicit dnp_rule_verified=True")
            if canon_p:
                for p_cont in (h_raw, a_raw):
                    p_iter = p_cont if isinstance(p_cont, list) else ([dict(pv, player=pk) for pk, pv in p_cont.items() if isinstance(pv, dict)] if isinstance(p_cont, dict) else [])
                    for p_it in p_iter:
                        if isinstance(p_it, dict) and str(p_it.get("player") or p_it.get("player_name") or p_it.get("name") or "").strip() == canon_p:
                            if p_it.get("starter_confirmed") is False:
                                hygiene_warnings.append(f"GK offer '{sel_key}' (Cat 25) targets unconfirmed starter '{canon_p}' (starter_confirmed=False)")
                            break

        direction = str(offer.get("direction", "")).strip().lower()
        line_val = offer.get("line")
        odds_val = offer.get("odds_decimal")
        if odds_val is not None and not offer.get("is_synthetic_benchmark"):
            import math as _math

            if isinstance(odds_val, bool):
                return False, f"Oferta '{sel_key}' tiene odds_decimal booleano inválido: {odds_val!r}."
            try:
                f_odds_chk = float(odds_val)
            except (TypeError, ValueError):
                return False, f"Oferta '{sel_key}' tiene odds_decimal no numérico: {odds_val!r} (debe ser > 1.0)."
            if not _math.isfinite(f_odds_chk) or f_odds_chk <= 1.0:
                return False, f"Oferta '{sel_key}' tiene odds_decimal inválido: {odds_val!r} (debe ser número finito > 1.0)."
        if (
            direction in ("over", "under")
            and line_val is not None
            and odds_val is not None
            and not offer.get("is_synthetic_benchmark")
        ):
            try:
                f_line = float(line_val)
                f_odds = float(odds_val)
                spec = CATALOG_BY_ID[cat_id]
                parent_cat = spec.parent_category_id or cat_id
                subj_key = _normalize_monotonic_subject(cat_id, parent_cat, target, canon_p=canon_p, offer=offer)
                prov_key = str(offer.get("provider") or offer.get("bookmaker") or "").strip().lower()
                grp_key = (parent_cat, subj_key, direction)
                monotonic_groups.setdefault(grp_key, []).append((f_line, f_odds, sel_key, prov_key))
            except (TypeError, ValueError):
                pass

    mono_errors, mono_warnings = _evaluate_monotonic_groups(monotonic_groups, spanish_errors=True)
    if mono_errors:
        return False, mono_errors[0]
    hygiene_warnings.extend(mono_warnings)
    if hygiene_warnings:
        return True, "OK | WARN: " + "; ".join(hygiene_warnings)
    return True, "OK"


_SAFE_READONLY_COMMANDS = {
    "rg", "ripgrep", "grep", "egrep", "fgrep", "findstr", "select-string", "sls",
    "git", "echo", "write-output", "write-host", "cat", "gc", "get-content", "type",
    "head", "tail", "less", "more", "pytest", "ls", "dir", "gci", "get-childitem",
}
_DESTRUCTIVE_VERBS = {
    "rm", "remove-item", "ri", "clear-content", "clc",
    "del", "erase", "rd", "rmdir", "format", "format-volume",
}
_SHELL_WRAPPERS = {"cmd", "powershell", "pwsh", "bash", "sh"}
_TRANSPARENT_CMD_WRAPPERS = {"rtk", "uv"}


def _split_command_segments(cmd: str) -> List[str]:
    """Splits a shell command line into pipeline/statement segments outside quotes and PowerShell here-strings."""
    segments: List[str] = []
    cur: List[str] = []
    in_single = False
    in_double = False
    in_here_single = False
    in_here_double = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
        if in_here_single:
            cur.append(ch)
            if ch == "\n" and cmd[i + 1 : i + 3] == "'@":
                cur.append("'@")
                i += 3
                in_here_single = False
                continue
            i += 1
            continue
        if in_here_double:
            cur.append(ch)
            if ch == "\n" and cmd[i + 1 : i + 3] == '"@':
                cur.append('"@')
                i += 3
                in_here_double = False
                continue
            i += 1
            continue
        if not in_single and not in_double and ch == "@" and i + 2 < n:
            if cmd[i + 1] == "'" and cmd[i + 2] in ("\r", "\n"):
                in_here_single = True
                cur.append("@'")
                i += 2
                continue
            if cmd[i + 1] == '"' and cmd[i + 2] in ("\r", "\n"):
                in_here_double = True
                cur.append('@"')
                i += 2
                continue
        if ch == "'" and not in_double:
            in_single = not in_single
            cur.append(ch)
        elif ch == '"' and not in_single:
            in_double = not in_double
            cur.append(ch)
        elif not in_single and not in_double:
            if cmd[i : i + 2] in ("&&", "||"):
                seg = "".join(cur).strip()
                if seg:
                    segments.append(seg)
                cur = []
                i += 2
                continue
            if ch in (";", "|", "&", "\r", "\n"):
                seg = "".join(cur).strip()
                if seg:
                    segments.append(seg)
                cur = []
                i += 1
                continue
            cur.append(ch)
        else:
            cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail:
        segments.append(tail)
    return segments


def _is_protected_target(raw_arg: str, verb: str) -> bool:
    """Checks whether a normalized path argument targets a root drive, D:\\GOAL\\memory, or pony_hypergraph.sqlite."""
    import re

    cleaned = raw_arg.strip().strip('"').strip("'").strip()
    if not cleaned:
        return False
    lowered = cleaned.lower()
    for prefix in ("-path:", "-literalpath:", "--path=", "--target="):
        if lowered.startswith(prefix):
            cleaned = cleaned[len(prefix) :].strip().strip('"').strip("'")
            lowered = cleaned.lower()
            break

    norm = lowered.replace("/", "\\").strip()
    if not norm:
        return False

    if verb in ("format", "format-volume"):
        if re.match(r"^[a-z]:(?:[\\].*)?$", norm) or norm.startswith("\\\\") or norm in ("\\", "\\*"):
            return True
        return False

    if norm in ("\\", "\\*"):
        return True
    if re.match(r"^[a-z]:\\*\*?$", norm):
        return True
    if "pony_hypergraph.sqlite" in norm:
        return True

    norm_trimmed = norm.rstrip("\\")
    if norm_trimmed in ("d:\\goal", "d:\\goal\\*", "d:\\goal\\memory", "d:\\goal\\memory\\*"):
        return True
    if norm_trimmed.startswith("d:\\goal\\memory\\"):
        return True
    rel = norm_trimmed.lstrip(".\\")
    if rel in ("memory", "memory\\*") or rel.startswith("memory\\"):
        return True
    return False


def _detect_destructive_command(cmd: str, depth: int = 0) -> Optional[str]:
    """Detects destructive PowerShell/cmd/POSIX commands targeting root drives or D:\\GOAL\\memory."""
    if not cmd or depth > 4:
        return None
    import shlex

    for seg in _split_command_segments(cmd):
        seg_clean = seg.lstrip()
        while seg_clean.startswith("&"):
            seg_clean = seg_clean[1:].lstrip()
        if not seg_clean:
            continue
        try:
            tokens = shlex.split(seg_clean, posix=False)
        except ValueError:
            tokens = seg_clean.split()
        if not tokens:
            continue
        while len(tokens) > 1 and tokens[0].strip('"\'') == "&":
            tokens = tokens[1:]
        tok0 = tokens[0].strip('"\'').lstrip("&").strip('"\'')
        if not tok0:
            continue
        head = Path(tok0.replace("\\", "/")).name.lower()
        if head.endswith(".exe"):
            head = head[:-4]

        if head in _SAFE_READONLY_COMMANDS:
            continue

        if head in _TRANSPARENT_CMD_WRAPPERS:
            rem = tokens[1:]
            while rem:
                r0 = rem[0].strip('"\'')
                r0_l = r0.lower()
                if r0_l in ("bypass", "proxy", "run") or r0.startswith("-"):
                    rem = rem[1:]
                    continue
                break
            if rem:
                matched_w = _detect_destructive_command(" ".join(rem), depth=depth + 1)
                if matched_w:
                    return matched_w
            continue

        if head in _SHELL_WRAPPERS:
            for idx, tok in enumerate(tokens[1:], start=1):
                flag_l = tok.strip('"\'').lower()
                if flag_l in ("/c", "-c", "-command"):
                    inner_tokens = tokens[idx + 1 :]
                    if inner_tokens:
                        if len(inner_tokens) == 1:
                            inner_cmd = inner_tokens[0].strip().strip('"').strip("'")
                        else:
                            inner_cmd = " ".join(t.strip('"\'') for t in inner_tokens)
                        matched = _detect_destructive_command(inner_cmd, depth=depth + 1)
                        if matched:
                            return matched
                    break
                if head in ("powershell", "pwsh") and flag_l in ("-e", "-ec", "-enc", "-encodedcommand"):
                    if idx + 1 < len(tokens):
                        import base64

                        b64_tok = tokens[idx + 1].strip().strip('"').strip("'")
                        try:
                            dec_cmd = base64.b64decode(b64_tok).decode("utf-16le", errors="ignore")
                        except Exception:
                            dec_cmd = ""
                        if dec_cmd:
                            matched_enc = _detect_destructive_command(dec_cmd, depth=depth + 1)
                            if matched_enc:
                                return matched_enc
                    break
            continue

        if head in _DESTRUCTIVE_VERBS:
            import re

            for tok in tokens[1:]:
                tok_clean = tok.strip('"\'')
                tok_low = tok_clean.lower()
                if tok_low.startswith(("-path:", "-literalpath:", "--path=", "--target=")):
                    if _is_protected_target(tok_clean, head):
                        return f"{head} -> {tok_clean}"
                    continue
                if tok_clean.startswith("-") or (
                    head in ("del", "erase", "rd", "rmdir", "format")
                    and re.match(r"^/[a-zA-Z]+(?::.*)?$", tok_clean)
                ):
                    continue
                if _is_protected_target(tok_clean, head):
                    return f"{head} -> {tok_clean}"
    return None


def handle_pre_tool() -> None:
    try:
        payload = read_stdin_json()
        tool_call = payload.get("toolCall", {})
        tool_name = str(tool_call.get("name", "")).lower()
        args = tool_call.get("args", {})

        if tool_name == "run_command":
            cmd = str(args.get("CommandLine", ""))
            destructive_hit = _detect_destructive_command(cmd)
            if destructive_hit:
                print(
                    json.dumps(
                        {
                            "decision": "deny",
                            "reason": f"Bloqueado por guardia de seguridad PONY-ULTRA 3.6: comando destructivo detectado ({destructive_hit}).",
                        }
                    )
                )
                return

        elif tool_name == "write_file":
            raw_path = str(args.get("Path", ""))
            if Path(raw_path.replace("\\", "/")).name.lower() == "input_bundle.json":
                content = str(args.get("Content", ""))
                ok, msg = _validate_input_bundle_content(content)
                if not ok:
                    print(
                        json.dumps(
                            {
                                "decision": "deny",
                                "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.6: {msg}",
                            }
                        )
                    )
                    return

        elif tool_name == "edit_file":
            raw_path = str(args.get("Path", ""))
            if Path(raw_path.replace("\\", "/")).name.lower() == "input_bundle.json":
                target_str = str(args.get("Target", ""))
                replacement_raw = str(args.get("Replacement", ""))
                file_obj = Path(raw_path)
                validated_full_patch = False

                if file_obj.exists() and target_str:
                    try:
                        existing_text = file_obj.read_text(encoding="utf-8")
                    except Exception as read_exc:
                        print(
                            json.dumps(
                                {
                                    "decision": "deny",
                                    "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.6 (edit_file): no se pudo leer/validar input_bundle.json existente ({type(read_exc).__name__}).",
                                }
                            )
                        )
                        return
                    if target_str in existing_text:
                        patched_text = existing_text.replace(target_str, replacement_raw)
                        ok, msg = _validate_input_bundle_content(patched_text)
                        if not ok:
                            print(
                                json.dumps(
                                    {
                                        "decision": "deny",
                                        "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.6 (edit_file): {msg}",
                                    }
                                )
                            )
                            return
                        validated_full_patch = True

                if not validated_full_patch:
                    replacement = replacement_raw.lower()
                    for kw in _FORBIDDEN_MARKET_KEYWORDS:
                        if f'"{kw}"' in replacement or f"_{kw}_" in replacement:
                            print(
                                json.dumps(
                                    {
                                        "decision": "deny",
                                        "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.6: edición en input_bundle.json introduce término prohibido no-FT_90 ({kw}).",
                                    }
                                )
                            )
                            return

        print(json.dumps({"decision": "allow"}))
    except Exception as exc:
        try:
            if "site" not in sys.modules:
                import site

                site.main()
            from pony_engine.sentry_telemetry import capture_sentry_exception, flush_sentry

            capture_sentry_exception(
                exc,
                component="hook_gate",
                tags={"hook.mode": "pre_tool"},
                lazy_init=True,
            )
            flush_sentry(timeout=1.0)
        except Exception:
            pass
        print(
            json.dumps(
                {
                    "decision": "deny",
                    "reason": f"Bloqueado por fallo interno inesperado en PreToolUse Gate (fail-closed): {type(exc).__name__}",
                }
            )
        )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure") and not hasattr(sys.stdout, "getvalue"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stdin, "reconfigure") and not hasattr(sys.stdin, "getvalue"):
        try:
            sys.stdin.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre-tool"
    if mode == "session-start":
        handle_session_start()
    else:
        handle_pre_tool()


if __name__ == "__main__":
    main()
