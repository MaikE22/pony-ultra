#!/usr/bin/env python3
"""
Deterministic Lifecycle Hook Gate for PONY-ULTRA 3.3 (D:\\GOAL\\scripts\\hook_gate.py).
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
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

DB_PATH = BASE_DIR / "memory" / "pony_hypergraph.sqlite"


def read_stdin_json() -> dict:
    try:
        raw = sys.stdin.read()
        if not raw or not raw.strip():
            return {}
        return json.loads(raw)
    except Exception:
        return {}


def get_instincts_summary() -> str:
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rtk_ok = Path(r"C:\Users\Jazmin\.local\bin\rtk.exe").exists()
    graphify_ok = Path(r"C:\Users\Jazmin\.local\bin\graphify.exe").exists()
    lf_ok = (BASE_DIR / ".env").exists()
    tools_tag = (
        f"RTK={'ON' if rtk_ok else 'OFF'} | Graphify={'ON' if graphify_ok else 'OFF'} | "
        f"Langfuse={'PRO-CLOUD' if lf_ok else 'LOCAL'} | MCP=pony-ultra-mcp+graphify-mcp"
    )

    if not DB_PATH.exists():
        return (
            f"PONY-ULTRA 3.3 Hypergraph listo | UTC: {now_utc} | {tools_tag} | "
            "Escribe 'Equipo A vs Equipo B' para iniciar Fases 0-7."
        )
    try:
        conn = sqlite3.connect(str(DB_PATH), timeout=2.0)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM runs")
        runs_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM nodes")
        nodes_count = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM causal_edges")
        edges_count = cur.fetchone()[0]
        cur.execute(
            "SELECT pattern_key, rule_text, confidence FROM instincts "
            "WHERE active = 1 ORDER BY confidence DESC LIMIT 6"
        )
        instincts = cur.fetchall()
        conn.close()
        inst_str = "; ".join(
            [f"[{k} ({c:.2f})]: {r}" for k, r, c in instincts]
        ) if instincts else "Sin instintos adicionales aún."
        return (
            f"PONY-ULTRA 3.3 Activo en D:\\GOAL | UTC: {now_utc} | {tools_tag} | Corridas: {runs_count} | "
            f"Grafo: {nodes_count} nodos, {edges_count} aristas causales | "
            f"Instintos activos: {inst_str}"
        )
    except Exception as exc:
        return f"PONY-ULTRA 3.3 Activo en D:\\GOAL | UTC: {now_utc} (DB status: {exc})"


def handle_session_start() -> None:
    _ = read_stdin_json()
    summary = get_instincts_summary()
    out = {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": (
                        f"[AUTO-INJECT PONY-ULTRA 3.3] {summary}\n"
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


def _validate_input_bundle_content(raw_content: str) -> tuple[bool, str]:
    try:
        bundle = json.loads(raw_content)
    except Exception as exc:
        return False, f"input_bundle.json contiene JSON inválido: {exc}"

    from pony_engine.catalog_40 import CATALOG_BY_ID, FORBIDDEN_MARKET_KEYWORDS, is_period_allowed

    for req_key in ("fixture_id", "home_params", "away_params", "offers"):
        if req_key not in bundle:
            return False, f"input_bundle.json omite la clave obligatoria '{req_key}'."

    h_raw = (bundle.get("home_params") or {}).get("player_profiles", [])
    a_raw = (bundle.get("away_params") or {}).get("player_profiles", [])
    h_profiles = {p.get("player") for p in h_raw if isinstance(p, dict)} if isinstance(h_raw, list) else set(h_raw.keys())
    a_profiles = {p.get("player") for p in a_raw if isinstance(p, dict)} if isinstance(a_raw, list) else set(a_raw.keys())
    all_profiles = {p for p in (h_profiles | a_profiles) if p}

    seen_sel_keys: set[str] = set()
    monotonic_groups: dict[tuple[str, str, str], list[tuple[float, float, str]]] = {}

    for idx, offer in enumerate(bundle.get("offers", [])):
        sel_key = str(offer.get("selection_key", f"offer_{idx}"))
        if sel_key in seen_sel_keys:
            return False, f"Oferta duplicada con selection_key='{sel_key}' en input_bundle.json."
        seen_sel_keys.add(sel_key)

        cat_id = str(offer.get("category_id", "")).zfill(2)
        period = str(offer.get("settlement_period", "FT_90"))
        target = str(offer.get("target", ""))
        if cat_id not in CATALOG_BY_ID:
            return False, f"Oferta '{sel_key}' usa category_id='{cat_id}' fuera del catálogo canónico 01..40."
        if not is_period_allowed(period) or any(k in sel_key.lower() for k in FORBIDDEN_MARKET_KEYWORDS):
            return False, f"Oferta '{sel_key}' viola la invariante FT_90 (periodo='{period}'). Prohibidos mercados 1T/2T/HT-FT."
        if cat_id in ("17", "24") and all_profiles and target not in all_profiles:
            return False, f"Oferta de jugador '{sel_key}' apunta a target='{target}' no declarado en player_profiles."
        if cat_id in ("17", "24", "25") and offer.get("dnp_rule_verified") is False:
            return False, f"Oferta de jugador/arquero '{sel_key}' (Cat {cat_id}) tiene dnp_rule_verified=False."

        offer_status = str(offer.get("offer_status", "AVAILABLE")).upper()
        direction = str(offer.get("direction", "")).strip().lower()
        line_val = offer.get("line")
        odds_val = offer.get("odds_decimal")
        if (
            offer_status != "NOT_OFFERED_VERIFIED"
            and direction in ("over", "under")
            and line_val is not None
            and odds_val is not None
        ):
            try:
                f_line = float(line_val)
                f_odds = float(odds_val)
                spec = CATALOG_BY_ID[cat_id]
                parent_cat = spec.parent_category_id or cat_id
                grp_key = (parent_cat, target.strip().lower(), direction)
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
    return True, "OK"


def handle_pre_tool() -> None:
    payload = read_stdin_json()
    tool_call = payload.get("toolCall", {})
    tool_name = str(tool_call.get("name", "")).lower()
    args = tool_call.get("args", {})

    if tool_name == "run_command":
        cmd = str(args.get("CommandLine", "")).lower()
        forbidden_patterns = [
            "rm -rf /",
            "format d:",
            "format c:",
            "del /f /s /q c:\\",
            "del /f /s /q d:\\goal\\memory",
        ]
        for pat in forbidden_patterns:
            if pat in cmd:
                print(
                    json.dumps(
                        {
                            "decision": "deny",
                            "reason": f"Bloqueado por guardia de seguridad PONY-ULTRA 3.3: comando destructivo detectado ({pat}).",
                        }
                    )
                )
                return

    elif tool_name == "write_file":
        target_path = str(args.get("Path", "")).replace("/", "\\").lower()
        if target_path.endswith("input_bundle.json"):
            content = str(args.get("Content", ""))
            ok, msg = _validate_input_bundle_content(content)
            if not ok:
                print(
                    json.dumps(
                        {
                            "decision": "deny",
                            "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.3: {msg}",
                        }
                    )
                )
                return

    elif tool_name == "edit_file":
        raw_path = str(args.get("Path", ""))
        target_path = raw_path.replace("/", "\\").lower()
        if target_path.endswith("input_bundle.json"):
            target_str = str(args.get("Target", ""))
            replacement_raw = str(args.get("Replacement", ""))
            replacement = replacement_raw.lower()
            from pony_engine.catalog_40 import FORBIDDEN_MARKET_KEYWORDS

            for kw in FORBIDDEN_MARKET_KEYWORDS:
                if f'"{kw}"' in replacement or f"_{kw}_" in replacement:
                    print(
                        json.dumps(
                            {
                                "decision": "deny",
                                "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.3: edición en input_bundle.json introduce término prohibido no-FT_90 ({kw}).",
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
                                        "reason": f"Bloqueado por PreToolUse Gate PONY-ULTRA 3.3 (edit_file): {msg}",
                                    }
                                )
                            )
                            return
                except Exception:
                    pass

    print(json.dumps({"decision": "allow"}))


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "pre-tool"
    if mode == "session-start":
        handle_session_start()
    else:
        handle_pre_tool()


if __name__ == "__main__":
    main()
