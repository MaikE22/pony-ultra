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
| **Fases 4–5: Táctica, Graphify, Dixon-Coles y Simulación** | [references/fases-4-5-tactica-modelos.md](references/fases-4-5-tactica-modelos.md) | Al construir y validar `input_bundle.json` (`pony_validate_bundle`), parametrizar `TeamParams` (16/16 slots avanzados + `11+11` `player_profiles` + `"nodes"`/`"causal_edges"`) y correr las 5.000 simulaciones `FT_90`. |
| **Fases 6–7: Pareto, Bradley-Terry, Langfuse OTLP v4 y Reporte** | [references/fases-6-7-seleccion-k.md](references/fases-6-7-seleccion-k.md) | Al leer el `RTK Compact Digest`, verificar `LF_TRACE(SYNCED)`, `orphan=False`, `BT_CR < 0.10`, auditar el Top 3 con `Frontier Grill-Me` y formatear la respuesta final. |

## Ejecución Rápida Sin Cuellos de Botella (4 Pasos)
1. **Inicializar Run + Reloj Temporal (<0.1s):**
   Usa `pony_init_run` MCP o `python "D:\GOAL\pony_engine\cli.py" init-run --home "<Local>" --away "<Visitante>" [--kickoff "<ISO-UTC>"]`.
2. **Investigación Paralela + Iteración de Brecha `Deep-Dive` + Guardias v3.6 (1 Turno):**
   - Invoca en paralelo (`invoke_subagent`) a `scout-context`, `tac-22-graph` y `mkt-scanner-40`. Si queda una única brecha crítica verificable en los 5 pilares, haz máximo 1 consulta focalizada antes de Fase 4.
   - **Plan-Mode `run_workflow` Guard:** `run_workflow` ejecuta Python puro y determinista (nunca lances `agent()` ni `call_tool` dentro del script). Transfiere todas las ofertas competitivas válidas de `mkt-scanner-40` hacia `input_bundle.json` sin descartarlas, filtrando relleno ultra-piso (`odds_decimal <= 1.04` o escaleras extremas triviales) y garantizando que **`Cat 05` contenga exclusivamente Goles Totales del Partido (`target: "total"`, nunca Goles de Equipo)**.
   - **`OFFICIAL_XI_WINDOW` Gate (`<=1.25h`) y `11+11` Titulares:** Declara siempre los `11+11` titulares con `role` explícito en `player_profiles`. En `OFFICIAL_XI_WINDOW` con XI oficial publicado usa `starter_confirmed: true` (`<= 11` por equipo); fuera de ella (`>1.25h`) usa `starter_confirmed: false` con `status: "PROJECTED_STARTER"` y `expected_minutes >= 55`. Incluye en `sources[]` (`published_at_utc <= as_of_utc`) cada `"provider"` citado en `offers[]` y `observations[]`.
   - **Grafo `"nodes"` y `"causal_edges"` Canónico:** Conecta aristas con relaciones `VALID_EDGE_RELATIONS` (`caused`/`enabled`/`supports` + contrapesos inhibitorios `prevented` y al menos 1 `contradicts`, nunca `inhibited`/`attenuated`) hacia resultados principales (`01`/`02`/`03`/`04`/`05`/`06`), volumen (`07–23`), jugadores/GK individuales (`N_PLAYER_<SLUG> -> cat_17/24/25`) y `26–40` respaldados por `EXTRACTED`.
3. **Motor Determinista Python v3.6 + `Graphify` + `Langfuse OTLP v4` + `RTK Compact Digest` (simulación/CLI `<0.6s`, pipeline completo con sync OTLP `<1.2s`, SLA global `<2s`):**
   Escribe `D:\GOAL\runs\<run_id>\input_bundle.json`, valida con `pony_validate_bundle` MCP (`valid == True`, `reasoning_coefficient >= 0.90`, `lazy_agent_flags == []`, `unknown_categories_count == 0`, `orphan_offers_count == 0`, `player_role_audit_ok == True`) y ejecuta `pony_run_pipeline` MCP o:
   `python "D:\GOAL\pony_engine\cli.py" run-pipeline --run-id <run_id>`
   - **Capacidades Integradas v3.6 (`40/40` + `inst_07..11`):** Cobertura benchmark **`40/40`** sin colisiones, `compute_effective_team_shots` (`expected_shots_against`, `expected_xga`, `ppda`, `possession_share`, `field_tilt`), **`inst_07_xg_divergence_guard`** (`75/25` xG/Goles en `n <= 8`), **`inst_08_early_goal_block_collapse`** (`DEF_CRISIS`/`3_CBS_OUT`/`BLOWOUT`), **`inst_09_referee_card_dispersion`** (promedio arbitral de carrera vs muestra corta + Gamma-Poisson `k=4.5`), **kernel de 5 guiones HT** (`script_distribution` + **`inst_10_blowout_throttle_sot_shift`**), muestreo de `player_profiles[]` **invariante al orden** + **`PlayerShare.role` + `poacher_isolation_risk`**, **`inst_11_market_line_divergence_guard`** y veto **`CROSS_DIRECTION_SHEAF_CONFLICT`** (`frust >= 0.40`).
   - **Importante (`RTK Proxy Rule`):** Lee directamente el `RTK COMPACT DIGEST` (<40 líneas) con `LF_TRACE(SYNCED)`, `REASONING`, Top 3, `script_distribution`, Frontera de Pareto, Bradley-Terry (`CR`), Matriz de Dependencias, God Nodes y Certificado K2 sin abrir JSONs extensos salvo anomalía puntual.
4. **Auditoría Adversarial y Entrega:**
   Aplica `frontier-grill-me` a los picks seleccionados y entrega con profundidad táctica (5 fases, 5 carriles, XI probable, árbitro y respuestas de DT) bajo `.agents/rules/03-adhd-executive-output.md`.
