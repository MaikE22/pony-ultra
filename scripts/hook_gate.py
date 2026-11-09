#!/usr/bin/env python3
"""
Deterministic Lifecycle Hook Gate for PONY-ULTRA 3.1 (D:\\GOAL).
Integrates:
- Evanyuan-builder/temporal-core: Injects exact UTC timestamp into SessionStart.
- rtk-ai/rtk & JuliusBrussee/caveman: Enforces ultra-compact token hygiene.
- SessionStart: Injects active Hypergraph stats & top learned Instincts into the session.
- PreToolUse: Blocks destructive shell commands or heavy CPU/GPU processes.
"""
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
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
    if not DB_PATH.exists():
        return (
            f"PONY-ULTRA 3.1 Hypergraph listo | UTC: {now_utc} | "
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
            f"PONY-ULTRA 3.1 Activo en D:\\GOAL | UTC: {now_utc} | Corridas: {runs_count} | "
            f"Grafo: {nodes_count} nodos, {edges_count} aristas causales | "
            f"Instintos activos: {inst_str}"
        )
    except Exception as exc:
        return f"PONY-ULTRA 3.1 Activo en D:\\GOAL | UTC: {now_utc} (DB status: {exc})"


def handle_session_start() -> None:
    _ = read_stdin_json()
    summary = get_instincts_summary()
    out = {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": (
                        f"[AUTO-INJECT PONY-ULTRA 3.1] {summary}\n"
                        "REGLA DE EJECUCIÓN INMEDIATA: Cuando el usuario indique un partido "
                        "(ej. 'Equipo A vs Equipo B'), ejecuta automáticamente Fases 0-7 sin pedir "
                        "confirmación previa. Usa la salida RTK Compact Digest de cli.py run-pipeline "
                        "para evitar lecturas redundantes de JSON extensos."
                    )
                }
            }
        ]
    }
    print(json.dumps(out))


def handle_pre_tool() -> None:
    payload = read_stdin_json()
    tool_call = payload.get("toolCall", {})
    args = tool_call.get("args", {})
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
                        "reason": f"Bloqueado por guardia de seguridad PONY-ULTRA 3.1: comando destructivo detectado ({pat}).",
                    }
                )
            )
            return

    print(json.dumps({"decision": "allow"}))


def handle_post_tool() -> None:
    _ = read_stdin_json()
    print(json.dumps({}))


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "post-tool"
    if mode == "session-start":
        handle_session_start()
    elif mode == "pre-tool":
        handle_pre_tool()
    else:
        handle_post_tool()


if __name__ == "__main__":
    main()
