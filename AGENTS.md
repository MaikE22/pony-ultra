# PONY-ULTRA 3.6 — SISTEMA AUTÓNOMO DE INTELIGENCIA TÁCTICA, 40 MERCADOS (FT_90), GRAPHIFY Y LANGFUSE PRO CLOUD

Estás operando dentro de **`D:\GOAL`**, el centro de comando de **PONY-ULTRA 3.6**.
Todos los subsistemas están instalados físicamente, auditados extremo a extremo y conectados sin cuellos de botella:
- **Binarios CLI nativos instalados (`C:\Users\Jazmin\.local\bin\`):** `rtk.exe` (`v1.2.0`), `graphify.exe` y `graphify-mcp.exe` (`Graphify-Labs/graphify[mcp]`).
- **Telemetría y Evaluación en la Nube (`Langfuse Pro Cloud v4.78 ClickHouse EU`):** Conectada vía [`D:\GOAL\pony_engine\langfuse_bridge.py`](file:///D:/GOAL/pony_engine/langfuse_bridge.py) (`https://cloud.langfuse.com`) con trazas deterministas UUIDv5, 13 Spans OTLP v4 (1 Root + 9 Spans de Fase/Herramienta/Evaluador + 3 Spans de Pick), 21 Scores Pre-Partido, Scores Post-Mortem (`Brier`, `Log-Loss`, `Hit Rate`), Dataset `pony-ultra-golden-fixtures` y Prompt Management v2.
- **Plugins locales activos (`D:\GOAL\.agents\plugins\`):** `rtk` (hook `PreToolUse -> rtk hook antigravity`) y `pony-ultra` (`v3.6.0`).
- **4 Servidores MCP conectados (`~/.gemini/config/plugins/{keenable,parallel}/mcp_config.json` + `~/.gemini/config/mcp_config.json` + `.agents/plugins/pony-ultra/mcp_config.json`):** `keenable_keenable`, `parallel_parallel-search`, `pony-ultra-mcp` (12 herramientas en [`pony_mcp_server.py`](file:///D:/GOAL/scripts/pony_mcp_server.py)) y `graphify-mcp` (`D:\GOAL\graphify-out\graph.json`).
- **10 Repositorios verificados (>1.000 estrellas, de 3.949 a 319.318 ⭐) en `D:\GOAL\vendor\`**, **11 Skills físicas en `D:\GOAL\.agents\skills\`** y **6 Agentes en `D:\GOAL\.agents\agents\`**.

---

## ⚡ DISPARADOR AUTOMÁTICO DE PARTIDO ("ZERO-FRICTION MATCH TRIGGER")

**REGLA #1 DE EJECUCIÓN INMEDIATA:**
Cuando el usuario escriba el nombre de un partido en el chat (ej. `"Equipo A vs Equipo B"`), **NO PIDAS CONFIRMACIÓN PARA EMPEZAR NI DES INTRODUCCIONES LARGAS**. Ejecuta de inmediato **Fases 0 a 7**:

1. **Fase 0 (Identidad + Reloj Temporal `Temporal-Core` + Memoria en <0.2s):**
   - Usa la herramienta MCP `pony_init_run` (o ejecuta `python "D:\GOAL\pony_engine\cli.py" init-run --home "<Equipo A>" --away "<Equipo B>" [--kickoff "<ISO-UTC>"]`).
   - Esto crea el `run_id`, fija `as_of_utc`, calcula el régimen `Temporal-Core` (`OFFICIAL_XI_WINDOW`, `MATCHDAY_24H`, `EARLY_LOOKAHEAD_48H_PLUS`) y recupera los `Instincts` de `memory/pony_hypergraph.sqlite`.

2. **Fases 1, 2 y 3 (Despacho Paralelo `Superpowers` + `Deep-Dive Gap Analysis`):**
   - Invoca **en paralelo en el mismo turno** 3 subagentes mediante `invoke_subagent(TypeName="scout-context" | "tac-22-graph" | "mkt-scanner-40", Role=..., Prompt=...)` usando `keenable_keenable`, `parallel_parallel-search` y `search_web`. Cada uno devuelve un JSON compacto (`<120 líneas`, skill `caveman-compress`). *(Guardia Plan-Mode: `run_workflow` ejecuta Python puro y determinista sin `agent()` ni `call_tool`; usa `invoke_subagent` directo para los 3 subagentes y prohibido descartar ofertas válidas extraídas por `mkt-scanner-40` al armar `input_bundle.json`).*
   - Aplica `deep-dive-gap`: si falta 1 dato verificable en los 5 pilares críticos (DT actual + `coach_tenure_matches`, titularidad `starter_confirmed: true` solo en `OFFICIAL_XI_WINDOW` o `starter_confirmed: false` + `status: "PROJECTED_STARTER"` en `MATCHDAY_24H`/`EARLY_LOOKAHEAD`, calendario 21d previo, árbitro, bloqueos/`expected_xga`/xG), haz máximo 1 búsqueda quirúrgica antes de simular.

3. **Fases 4 y 5 (Motor Determinista v3.6 + Puente Grafo `Graphify` → Simulador 2-Fases → Selector `K2` + `RTK Compact Digest`; simulación/CLI `<0.6s`, pipeline completo con sync OTLP `<1.2s`, SLA global `<2s`):**
   - Escribe `D:\GOAL\runs\<run_id>\input_bundle.json` asegurando aristas causales hacia los mercados de resultado principales (`01`/`02`/`03`/`06`) además de volumen/jugadores (validado en tiempo real por el hook `PreToolUse` en [`hook_gate.py`](file:///D:/GOAL/scripts/hook_gate.py) y complementado con validación estructural/`orphan_offers` vía `validate_bundle_dict` en `pony_validate_bundle`) y ejecuta `pony_run_pipeline` MCP (o `python "D:\GOAL\pony_engine\cli.py" run-pipeline --run-id <run_id>`).
   - Este comando conecta extremo a extremo:
     - **Reloj Temporal → Simulación:** Impone automáticamente `max(xi_uncertainty, recommended_xi_uncertainty_floor)` en `home_params` y `away_params`.
     - **Grafo Causal → Parámetros Físicos (`apply_causal_graph_to_params`):** Los nodos y aristas del grafo causal y los `Instincts` activos modulan físicamente `opponent_block_rate`, `expected_corners`, `expected_goals`, `xi_uncertainty` (`coach_tenure_matches`/`coach_touchline_ban`), promedio de carrera arbitral vs muestras cortas (`n<=6`) y `trailing_volume_boost` antes de simular.
     - **Grafo Causal → `Graphify` + Selector `K2`:** Carga nodos y aristas en una sola transacción (`load_graph_bundle`), exporta `runs/<run_id>/graphify-out/graph.json` + `runs/latest_match_graph.json` (y actualiza `D:\GOAL\graphify-out\graph.json` automáticamente en corridas reales de `pony_run_pipeline` MCP o con `--update-workspace-graph` en `cli.py`) en una sola consulta SQLite, calcula `God Nodes` con puente de 2 saltos (`flow_bridge_score`), detecta ciclos frustrados (`detect_sheaf_contradictions`), inyecta el soporte causal (`compute_market_graph_support`) con **penalización a huérfanos del grafo (`graph_orphan`)**, aplica **`inst_11_market_line_divergence_guard`** frente a divergencias extremas línea-modelo y aplica `inst_06_blocked_shots_split` (+0.025 a Remates/Córners, -0.045 a SOT cuando hay duelo de bloqueo de tiros).
     - **Simulación Conjunta `FT_90` en 2 Fases (`0-45'` y `45-90'`, 5.000 iteraciones):** Shrinkage Bayesiano Empírico (`compute_shrunk_and_blended_lambda` + `compute_effective_team_shots` con `expected_xga`, `possession_share`, `field_tilt` y `gk_save_rate`) + dependencia de marcadores bajos `Dixon-Coles` ($\tau_{\rho}$ balanceado sin sesgo de media) + dinámica asimétrica de marcador al descanso/final (`diff_1` y tarjetas asimétricas líder vs rezagado) + saques de meta acoplados a tiros errados del rival + muestreo **100% invariante al orden** de `player_profiles[]` (RNG aislado por jugador + rotación `starter_confirmed: false`) + bitmask entero `hit_mask` (`POPCNT` $O(1)$).
     - **Selección `K2` + Persistencia SQLite:** Cribado de Dominancia de Pareto 4D ortogonal (`ci_95_low`, `tactical_support_score`, `tail_safety`, `stress_test_survival - frustration_penalty`) + Torneo Bradley-Terry MLE calibrado (`BT_CR < 0.10`) + bloqueo de ciclos frustrados (`frustration_penalty >= 0.40`) + filtro dual de colinealidad (`Lift <= 1.35` y correlación Pearson-Bernoulli $|\phi| \le 0.42$ intra-familia / $|\phi| \le 0.45$ universal) + persistencia SQLite (`persist_run_outputs`) + impresión del `RTK COMPACT DIGEST` en consola.

4. **Fases 6 y 7 (`Frontier Grill-Me` + Entrega Ejecutiva):**
   - Somete los candidatos del Top 3 a las 3 rondas de frontera (`@.agents/skills/frontier-grill-me/SKILL.md`) y entrega bajo el formato de `@.agents/rules/03-adhd-executive-output.md` y `@.agents/rules/01-pony-invariants-40.md`.

---

## 🧭 ÍNDICE DE LAS 11 SKILLS FÍSICAS Y 3 REGLAS EN `D:\GOAL\.agents\`

- **Reglas (`always_on`):**
  1. [`01-pony-invariants-40.md`](file:///D:/GOAL/.agents/rules/01-pony-invariants-40.md) — 40 mercados canónicos `FT_90`, cuotas solo identificativas, `NULL != 0`.
  2. [`02-ponytail-minimalism.md`](file:///D:/GOAL/.agents/rules/02-ponytail-minimalism.md) — Minimalismo de ejecución (`<0.6s` simulación/CLI, `<1.2s` pipeline OTLP, `<2s` SLA global, 0% saturación PC).
  3. [`03-adhd-executive-output.md`](file:///D:/GOAL/.agents/rules/03-adhd-executive-output.md) — Estructura ejecutiva de 4 secciones sin relleno.
- **Skills (`D:\GOAL\.agents\skills\`):**
  1. [`analizar-partido`](file:///D:/GOAL/.agents/skills/analizar-partido/SKILL.md) — Router maestro Fases 0–7.
  2. [`superpowers-parallel`](file:///D:/GOAL/.agents/skills/superpowers-parallel/SKILL.md) — Despacho paralelo de subagentes (`obra/superpowers`).
  3. [`multi-web-reach`](file:///D:/GOAL/.agents/skills/multi-web-reach/SKILL.md) — Búsqueda paralela `Keenable` + `Parallel` + `search_web` (`Agent-Reach`).
  4. [`deep-dive-gap`](file:///D:/GOAL/.agents/skills/deep-dive-gap/SKILL.md) — Matriz de brechas en 5 pilares e iteración focalizada (`kimsb2429/deep-dive-skill`).
  5. [`temporal-awareness`](file:///D:/GOAL/.agents/skills/temporal-awareness/SKILL.md) — Horizonte `as_of_utc` vs `kickoff_utc` y piso `xi_uncertainty` (`Evanyuan-builder/temporal-core`).
  6. [`nutmeg-settlement`](file:///D:/GOAL/.agents/skills/nutmeg-settlement/SKILL.md) — Reglas de liquidación Opta/Betano `FT_90` (`withqwerty/nutmeg`).
  7. [`causal-graphify`](file:///D:/GOAL/.agents/skills/causal-graphify/SKILL.md) — Construcción de nodos y aristas causales (`Causal-Memory` + `Recall`).
  8. [`graphify-query`](file:///D:/GOAL/.agents/skills/graphify-query/SKILL.md) — Puente `Graphify` CLI / `graphify-mcp` y soporte causal hacia el simulador y selector (`Graphify-Labs/graphify`).
  9. [`caveman-compress`](file:///D:/GOAL/.agents/skills/caveman-compress/SKILL.md) — Handoffs compactos `<120 líneas` y proxy `rtk` (`JuliusBrussee/caveman` + `rtk-ai/rtk`).
  10. [`frontier-grill-me`](file:///D:/GOAL/.agents/skills/frontier-grill-me/SKILL.md) — Interrogatorio adversarial de 3 rondas (`mattpocock/skills`).
  11. [`knowledge-dream-improve`](file:///D:/GOAL/.agents/skills/knowledge-dream-improve/SKILL.md) — Calibración post-partido Brier/Log-Loss y evolución de `Instincts` (`Continuous-Claude-v3`).
