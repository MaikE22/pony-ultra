#!/usr/bin/env python3
"""
Deterministic Lifecycle Hook Gate for PONY-ULTRA 3.6 (D:\\GOAL\\scripts\\hook_gate.py).
Integrates:
- SessionStart: Injects Temporal-Core UTC timestamp, SQLite Hypergraph stats, active Instincts,
  and confirms RTK + Graphify + pony-ultra-mcp status.
- PreToolUse (run_command | write_file | edit_file):
  * Blocks destructive shell commands.
  * Validates `input_bundle.json` BEFORE disk write/edit: blocks forbidden periods (1T/2T/HT-FT),
    invalid category IDs outside 01..40, missing player_profiles for Categories 17/24, or malformed JSON.
- Zero wasted PostToolUse process spawns.
"""
import json
import os
import sys
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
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
        "Þ": "TH",
        "þ": "th",
        "İ": "I",
        "ı": "i",
        "Ş": "S",
        "ş": "s",
        "Ğ": "G",
        "ğ": "g",
    }
)

_FORBIDDEN_MARKET_KEYWORDS = ("1t", "2t", "ht/ft", "1st_half", "2nd_half", "mitad", "descanso")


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

    # 1. Alias lookup
    if raw_clean in aliases:
        alias_target = aliases[raw_clean]
        if alias_target in all_profiles:
            return True, "OK", alias_target
        raw_clean = alias_target

    # 2. Exact match
    if raw_clean in all_profiles:
        return True, "OK", raw_clean

    # 3. NFKD normalized match (accents, lowercase, punctuation folding)
    norm_target = _normalize_player_slug(raw_clean)
    if not norm_target:
        return False, "nombre de jugador vacío o no especificado.", None

    norm_map = {_normalize_player_slug(p): p for p in all_profiles}
    if norm_target in norm_map:
        return True, "OK", norm_map[norm_target]

    # 5. Token subset or surname match (strictly non-empty tokens to prevent empty wildcard match)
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
        surname_matches = [p for p in all_profiles if _normalize_player_slug(p).split()[-1] == target_surname]
        if len(surname_matches) == 1:
            return True, "OK", surname_matches[0]
        elif len(surname_matches) > 1:
            return False, f"apunta a jugador='{raw_clean}' con apellido ambiguo (coincide con: {surname_matches}).", None

    return False, f"apunta a jugador='{raw_clean}' no declarado en player_profiles.", None


def read_stdin_json(timeout_sec: float = 0.5) -> dict:
    if sys.stdin.isatty():
        return {}
    result = {}
    done = threading.Event()

    def _reader():
        nonlocal result
        try:
            line = sys.stdin.readline()
            if line and line.strip():
                clean = line.strip()
                if clean.startswith("{") and clean.endswith("}"):
                    try:
                        result = json.loads(clean)
                        return
                    except Exception:
                        pass
                rest = sys.stdin.read()
                result = json.loads(line + rest)
        except Exception:
            result = {}
        finally:
            done.set()

    t = threading.Thread(target=_reader, daemon=True)
    t.start()
    done.wait(timeout_sec)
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
    for cfg_path in (
        BASE_DIR / "mcp_config.json",
        BASE_DIR / ".agents" / "plugins" / "pony-ultra" / "mcp_config.json",
        Path.home() / ".gemini" / "config" / "mcp_config.json",
    ):
        if cfg_path.is_file():
            try:
                data = json.loads(cfg_path.read_text(encoding="utf-8"))
                servers = data.get("mcpServers")
                if isinstance(servers, dict) and servers:
                    return "+".join(str(k) for k in servers.keys())
            except Exception:
                continue
    return "OFF"


def get_instincts_summary() -> str:
    import shutil
    import sqlite3
    from datetime import datetime, timezone

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    local_bin = Path.home() / ".local" / "bin"
    rtk_ok = bool(shutil.which("rtk")) or (local_bin / "rtk.exe").exists() or (local_bin / "rtk").exists()
    graphify_ok = bool(shutil.which("graphify")) or (local_bin / "graphify.exe").exists() or (local_bin / "graphify").exists()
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
        cur.execute("SELECT COUNT(*) FROM runs")
        runs_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM nodes")
        nodes_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM causal_edges")
        edges_count = cur.fetchone()[0]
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
        _ = read_stdin_json()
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

    if nodes is not None or edges is not None or set_piece_info is not None or (
        isinstance(h_raw, list) and len(h_raw) >= 4
    ) or (isinstance(a_raw, list) and len(a_raw) >= 4):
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
        if confirmed_starters_count > 11:
            errors.append(
                f"{side_key}.player_profiles declara {confirmed_starters_count} titulares confirmados (starter_confirmed=True), excediendo el máximo reglamentario de 11."
            )

        rec_list = reconciled_by_side.get(side_key)
        for idx, (p_name, orig_dict) in enumerate(orig_entries):
            p_dict = dict(orig_dict)
            if rec_list and idx < len(rec_list):
                rec_entry = rec_list[idx]
                for rk in ("role", "role_inferred_by", "penalty_taker", "fk_taker", "pk_unverified"):
                    if rk not in p_dict and rk in rec_entry:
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

                if not str(orig_dict.get("role") or "").strip():
                    if str(p_dict.get("role") or "").strip():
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


def _collect_bundle_hygiene_warnings(bundle: Dict[str, Any]) -> List[str]:
    """Collects non-blocking provenance and epistemic escalation warnings (stdlib-only)."""
    import re

    warnings: List[str] = []
    nodes = bundle.get("nodes") or []
    edges = bundle.get("causal_edges") or []
    offers = bundle.get("offers") or []
    sources = bundle.get("sources") or []

    node_epistemic: Dict[str, str] = {}
    for n in nodes:
        if isinstance(n, dict) and n.get("node_id"):
            nid = str(n["node_id"]).strip()
            ntag = str(n.get("epistemic_tag") or n.get("epistemic_status") or "EXTRACTED").strip().upper()
            node_epistemic[nid] = ntag

    escalated: List[str] = []
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        etag = str(edge.get("epistemic_tag") or edge.get("epistemic_status") or "EXTRACTED").strip().upper()
        src = str(edge.get("source") or edge.get("source_node_id") or "").strip()
        if etag == "EXTRACTED" and src and node_epistemic.get(src) == "INFERRED":
            tgt = str(edge.get("target") or edge.get("target_node_id") or "").strip()
            escalated.append(f"{src}->{tgt}")
    if escalated:
        warnings.append(
            f"{len(escalated)} causal_edge(s) with epistemic_tag='EXTRACTED' connect from INFERRED node(s): {escalated[:4]}"
        )

    source_providers_exact: Set[str] = set()
    source_provider_tokens: Set[str] = set()
    for src in sources:
        if not isinstance(src, dict):
            continue
        prov = str(src.get("provider") or "").strip().lower()
        if prov:
            source_providers_exact.add(prov)
            for tok in re.split(r"[_/,\s]+", prov):
                if tok:
                    source_provider_tokens.add(tok)

    missing_providers: List[str] = []
    seen_missing_prov: Set[str] = set()
    for offer in offers:
        if not isinstance(offer, dict):
            continue
        if str(offer.get("offer_status", "AVAILABLE")).strip().upper() == "NOT_OFFERED_VERIFIED":
            continue
        raw_prov = str(offer.get("provider") or "").strip()
        if not raw_prov:
            continue
        prov_l = raw_prov.lower()
        if prov_l not in source_providers_exact and prov_l not in source_provider_tokens:
            if prov_l not in seen_missing_prov:
                seen_missing_prov.add(prov_l)
                missing_providers.append(raw_prov)
    if missing_providers:
        warnings.append(
            f"Offer provider(s) absent from sources[]: {missing_providers[:8]}"
        )
    return warnings


def _validate_input_bundle_content(raw_content: str) -> tuple[bool, str]:
    try:
        bundle = json.loads(raw_content)
    except Exception as exc:
        return False, f"input_bundle.json contiene JSON inválido: {exc}"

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

    prof_errors, prof_warnings = _validate_player_profiles_list(
        h_raw,
        a_raw,
        nodes=bundle.get("nodes"),
        edges=bundle.get("causal_edges"),
        set_piece_info=bundle.get("set_piece_gate") or bundle.get("set_piece_audit"),
        home_name=str(h_params.get("name") or "Home"),
        away_name=str(a_params.get("name") or "Away"),
    )
    if prof_errors:
        return False, prof_errors[0]
    hygiene_warnings = list(prof_warnings) + _collect_bundle_hygiene_warnings(bundle)
    h_profiles = (
        {str(p.get("player") or p.get("player_name") or p.get("name") or "").strip() for p in h_raw if isinstance(p, dict)}
        if isinstance(h_raw, list)
        else {str(k).strip() for k in h_raw.keys()}
    )
    a_profiles = (
        {str(p.get("player") or p.get("player_name") or p.get("name") or "").strip() for p in a_raw if isinstance(p, dict)}
        if isinstance(a_raw, list)
        else {str(k).strip() for k in a_raw.keys()}
    )
    all_profiles = {p for p in (h_profiles | a_profiles) if p}
    player_aliases = bundle.get("player_aliases") or {}

    seen_sel_keys: set[str] = set()
    monotonic_groups: dict[tuple[str, str, str], list[tuple[float, float, str]]] = {}

    for idx, offer in enumerate(bundle.get("offers", [])):
        if not isinstance(offer, dict):
            return False, f"Oferta #{idx} no es un objeto JSON válido."
        sel_key = str(offer.get("selection_key", f"offer_{idx}"))
        if sel_key in seen_sel_keys:
            return False, f"Oferta duplicada con selection_key='{sel_key}' en input_bundle.json."
        seen_sel_keys.add(sel_key)

        offer_status = str(offer.get("offer_status", "AVAILABLE")).strip().upper()
        if offer_status == "NOT_OFFERED_VERIFIED":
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
            or any(k in sel_key.lower() for k in FORBIDDEN_MARKET_KEYWORDS)
        ):
            return False, f"Oferta '{sel_key}' viola la invariante FT_90 (periodo='{raw_period or period}'). Prohibidos mercados 1T/2T/HT-FT."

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
        elif cat_id == "25" and all_profiles:
            cand_gk = candidate_player or offer.get("goalkeeper_name") or ""
            if cand_gk:
                ok_gk, _, c_gk = _resolve_player_target(cand_gk, all_profiles, aliases=player_aliases)
                if ok_gk and c_gk:
                    canon_p = c_gk

        if cat_id in ("17", "24", "25") and offer.get("dnp_rule_verified") is False:
            return False, f"Oferta de jugador/arquero '{sel_key}' (Cat {cat_id}) tiene dnp_rule_verified=False."

        direction = str(offer.get("direction", "")).strip().lower()
        line_val = offer.get("line")
        odds_val = offer.get("odds_decimal")
        if (
            direction in ("over", "under")
            and line_val is not None
            and odds_val is not None
        ):
            try:
                f_line = float(line_val)
                f_odds = float(odds_val)
                spec = CATALOG_BY_ID[cat_id]
                parent_cat = spec.parent_category_id or cat_id
                subj_key = (
                    _normalize_player_slug(str(canon_p or offer.get("player_name") or offer.get("goalkeeper_name") or target))
                    if cat_id in ("17", "24", "25")
                    else target.strip().lower()
                )
                grp_key = (parent_cat, subj_key, direction)
                monotonic_groups.setdefault(grp_key, []).append((f_line, f_odds, sel_key))
            except (TypeError, ValueError):
                pass

    for (p_cat, tgt, dir_k), items in monotonic_groups.items():
        if len(items) > 1:
            sorted_items = sorted(items, key=lambda x: x[0])
            for i in range(len(sorted_items) - 1):
                l1, o1, k1 = sorted_items[i]
                l2, o2, k2 = sorted_items[i + 1]
                if l2 > l1 + 1e-9:
                    if dir_k == "over" and o2 < o1 - 1e-9:
                        return (
                            False,
                            f"Invariante de monotonicidad violada (Cat {p_cat} OVER '{tgt}'): "
                            f"'{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2}).",
                        )
                    if dir_k == "under" and o2 > o1 + 1e-9:
                        return (
                            False,
                            f"Invariante de monotonicidad violada (Cat {p_cat} UNDER '{tgt}'): "
                            f"'{k1}' (line={l1}, odds={o1}) vs '{k2}' (line={l2}, odds={o2}).",
                        )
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


def _split_command_segments(cmd: str) -> List[str]:
    """Splits a shell command line into pipeline/statement segments outside quotes."""
    segments: List[str] = []
    cur: List[str] = []
    in_single = False
    in_double = False
    i = 0
    n = len(cmd)
    while i < n:
        ch = cmd[i]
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
    if not cmd or depth > 3:
        return None
    import shlex

    for seg in _split_command_segments(cmd):
        try:
            tokens = shlex.split(seg, posix=False)
        except ValueError:
            tokens = seg.split()
        if not tokens:
            continue
        while len(tokens) > 1 and tokens[0].strip('"\'') == "&":
            tokens = tokens[1:]
        head = Path(tokens[0].strip('"\'').replace("\\", "/")).name.lower()
        if head.endswith(".exe"):
            head = head[:-4]

        if head in _SAFE_READONLY_COMMANDS:
            continue

        if head in _SHELL_WRAPPERS:
            for idx, tok in enumerate(tokens[1:], start=1):
                if tok.strip('"\'').lower() in ("/c", "-c", "-command"):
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

                file_obj = Path(raw_path)
                if file_obj.exists() and target_str:
                    try:
                        existing_text = file_obj.read_text(encoding="utf-8")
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
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre-tool"
    if mode == "session-start":
        handle_session_start()
    else:
        handle_pre_tool()


if __name__ == "__main__":
    main()
