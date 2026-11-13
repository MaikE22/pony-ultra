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
2. **Investigación Paralela + Iteración de Brecha `Deep-Dive` (1 Turno):**
   Invoca en paralelo (`invoke_subagent`) a `scout-context`, `tac-22-graph` y `mkt-scanner-40`. Si queda una única brecha crítica verificable, haz 1 consulta focalizada antes de Fase 4.
3. **Motor Determinista Python v3.6 + `Graphify` + `Langfuse OTLP v4` + `RTK Compact Digest` (<1.2s):**
   Escribe `D:\GOAL\runs\<run_id>\input_bundle.json`, valida con `pony_validate_bundle` MCP y ejecuta `pony_run_pipeline` MCP o:
   `python "D:\GOAL\pony_engine\cli.py" run-pipeline --run-id <run_id>`
   - **Importante (`RTK Proxy Rule`):** La salida estándar ya incluye el `RTK COMPACT DIGEST` (<40 líneas) con `LF_TRACE(SYNCED)`, Top 3 (`orphan=False`, `frust < 0.40`), Frontera de Pareto, Bradley-Terry (`CR`), Matriz de Dependencias, God Nodes y Certificado K2. **No leas por bloques `5_candidates_evaluated.json` ni `comparisons_*.json`** salvo auditoría puntual.
4. **Auditoría Adversarial y Entrega:**
   Aplica `frontier-grill-me` a los picks seleccionados y entrega bajo el formato de `.agents/rules/03-adhd-executive-output.md`.
