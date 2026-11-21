---
name: analizar-partido
description: >-
  Flujo maestro PONY-ULTRA 3.6 (Fases 0 a 7) con Progressive Reference Architecture (PRA),
  RTK Compact Digest, Dixon-Coles + Shrinkage Bayesiano, Graphify Knowledge Graph,
  Frontera de Pareto 4D, Torneo Bradley-Terry MLE y Telemetría Langfuse Pro Cloud OTLP v4.
  Activar automáticamente cuando el usuario escriba el nombre de un partido ("Equipo A vs Equipo B").
---

# Router Maestro: Analizar Partido (Fases 0–7 — PONY-ULTRA 3.6)

Este router ejecuta el DAG completo de **PONY-ULTRA 3.6** sin desperdiciar tokens. Lee únicamente la referencia de la fase activa según la tabla `"Read When"`:

| Referencia | Archivo | Read When (Cuándo leer) |
| :--- | :--- | :--- |
| **Fases 0–3: Ingesta, Reloj Temporal y Mercado** | [references/fases-0-3-ingesta.md](references/fases-0-3-ingesta.md) | Al iniciar el partido (`pony_init_run` / `init-run`), fijar `as_of_utc`/`kickoff_utc` y despachar en paralelo a `scout-context`, `tac-22-graph` y `mkt-scanner-40`. |
| **Fases 4–5: Táctica, Graphify, Dixon-Coles y Simulación** | [references/fases-4-5-tactica-modelos.md](references/fases-4-5-tactica-modelos.md) | Al construir y validar `input_bundle.json` (`pony_validate_bundle`), parametrizar `TeamParams` (incluyendo `expected_xg`, `opponent_block_rate`, `trailing_volume_boost`, `expected_passes`, `dixon_coles_rho`) y correr las 5,000 simulaciones `FT_90`. |
| **Fases 6–7: Pareto, Bradley-Terry, Langfuse OTLP v4 y Reporte** | [references/fases-6-7-seleccion-k.md](references/fases-6-7-seleccion-k.md) | Al leer el `RTK Compact Digest`, verificar `LF_TRACE(SYNCED)`, `orphan=False`, `BT_CR < 0.10`, auditar el Top 3 con `Frontier Grill-Me` y formatear la respuesta final. |

## Ejecución Rápida Sin Cuellos de Botella (4 Pasos)
1. **Inicializar Run + Reloj Temporal (<0.1s):**
   Usa `pony_init_run` MCP o `python "D:\GOAL\pony_engine\cli.py" init-run --home "<Local>" --away "<Visitante>" [--kickoff "<ISO-UTC>"]`.
2. **Investigación Paralela + Iteración de Brecha `Deep-Dive` + Guardias v3.6 (1 Turno):**
   - Invoca en paralelo (`invoke_subagent`) a `scout-context`, `tac-22-graph` y `mkt-scanner-40`. Si queda una única brecha crítica verificable, haz 1 consulta focalizada antes de Fase 4.
   - **Plan-Mode `run_workflow` Guard:** `run_workflow` ejecuta Python puro y determinista (nunca lances `agent(type_name="self")` ni `call_tool` dentro del script). Para despachar agentes usa `invoke_subagent` directo y transfiere todas las ofertas válidas de `mkt-scanner-40` hacia `input_bundle.json` sin descartarlas.
   - **`OFFICIAL_XI_WINDOW` Gate (`<=1.25h`):** Cuando `temporal_regime == OFFICIAL_XI_WINDOW`, verifica titularidad real (`<= 11` jugadores con `starter_confirmed: true` por equipo, roles y bajas) en `player_profiles` antes de simular; en `MATCHDAY_24H` o previo usa `starter_confirmed: false` con `status: "PROJECTED_STARTER"` y `expected_minutes`. Incluye siempre cada proveedor citado en `offers` dentro de `sources`.
   - **Main Outcome Edges Rule (`01`/`02`/`03`/`06`):** En `causal_edges`, conecta explícitamente aristas causales hacia los mercados principales de resultado (`mkt_01`, `mkt_02`, `mkt_03`, `mkt_06`) ofrecidos para evitar orfandad causal en K1.
3. **Motor Determinista Python v3.6 + `Graphify` + `Langfuse OTLP v4` + `RTK Compact Digest` (simulación/CLI `<0.6s`, pipeline completo con sync OTLP `<1.2s`, SLA global `<2s`):**
   Escribe `D:\GOAL\runs\<run_id>\input_bundle.json`, valida con `pony_validate_bundle` MCP (`validate_bundle_dict`: `reasoning_coefficient >= 0.90`, `lazy_agent_flags == []`, `unknown_categories_count == 0`, `orphan_offers_count == 0`, `xg_divergence_warn`, `player_role_audit_ok`; complementando al hook `PreToolUse` en `hook_gate.py`) y ejecuta `pony_run_pipeline` MCP o:
   `python "D:\GOAL\pony_engine\cli.py" run-pipeline --run-id <run_id>`
   - **Capacidades Integradas v3.6 (`40/40` + `inst_07..11`):** Cobertura benchmark **`40/40`** sin colisiones (`existing_offers=offers`), cosecha automática de `observations`/`sources`, `compute_effective_team_shots` (supresión por `expected_xga`, `possession_share`, `field_tilt` y shrinkage corto), **`inst_07_xg_divergence_guard`** (`75/25` xG/Goles en `n <= 8`), **`inst_08_early_goal_block_collapse`** (`DEF_CRISIS`/`3_CBS_OUT`/`BLOWOUT`), **`inst_09_referee_card_dispersion`** (promedio arbitral de carrera vs muestra corta + Gamma-Poisson `k=4.5` y tarjetas asimétricas líder/rezagado), **kernel de 5 guiones HT** (`script_distribution` + **`inst_10_blowout_throttle_sot_shift`**), muestreo de `player_profiles[]` **invariante al orden** + tope **`PlayerShare.role` + guardia 4-señales `poacher_isolation_risk`**, **`inst_11_market_line_divergence_guard`** y veto **`CROSS_DIRECTION_SHEAF_CONFLICT`** (`frust >= 0.40`).
   - **Importante (`RTK Proxy Rule`):** La salida estándar ya incluye el `RTK COMPACT DIGEST` (<40 líneas) con `LF_TRACE(SYNCED)` (13 Spans OTLP v4 + 21 Scores pre-partido), Top 3 (`orphan=False`, `frust < 0.40`, `$|\phi| \le 0.42$` intra-familia / `$\le 0.45$` universal), `script_distribution`, Frontera de Pareto, Bradley-Terry (`CR`), Matriz de Dependencias, God Nodes y Certificado K2. **No leas por bloques `5_candidates_evaluated.json` ni `comparisons_*.json`** salvo auditoría puntual.
4. **Auditoría Adversarial y Entrega:**
   Aplica `frontier-grill-me` a los picks seleccionados y entrega bajo el formato de `.agents/rules/03-adhd-executive-output.md`.
