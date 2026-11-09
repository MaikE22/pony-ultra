---
name: analizar-partido
description: >-
  Flujo maestro PONY-ULTRA 3.1 (Fases 0 a 7) con Progressive Reference Architecture (PRA),
  RTK Compact Digest, Dixon-Coles + Shrinkage Bayesiano, Frontera de Pareto 4D y Torneo Bradley-Terry MLE.
  Activar automáticamente cuando el usuario escriba el nombre de un partido ("Equipo A vs Equipo B").
---

# Router Maestro: Analizar Partido (Fases 0–7 — PONY-ULTRA 3.1)

Este router ejecuta el DAG completo de **PONY-ULTRA 3.1** sin desperdiciar tokens. Lee únicamente la referencia de la fase activa según la tabla `"Read When"`:

| Referencia | Archivo | Read When (Cuándo leer) |
| :--- | :--- | :--- |
| **Fases 0–3: Ingesta, Reloj Temporal y Mercado** | [references/fases-0-3-ingesta.md](references/fases-0-3-ingesta.md) | Al iniciar el partido (`init-run`), fijar `as_of_utc`/`kickoff_utc` y despachar a `scout-context`, `tac-22-graph` y `mkt-scanner-40`. |
| **Fases 4–5: Táctica, Dixon-Coles y Simulación** | [references/fases-4-5-tactica-modelos.md](references/fases-4-5-tactica-modelos.md) | Al construir `input_bundle.json`, parametrizar `TeamParams` (incluyendo `expected_xg`, `opponent_block_rate`, `trailing_volume_boost`, `dixon_coles_rho`) y correr las 5.000 simulaciones `FT_90`. |
| **Fases 6–7: Pareto, Bradley-Terry y Reporte** | [references/fases-6-7-seleccion-k.md](references/fases-6-7-seleccion-k.md) | Al leer el `RTK Compact Digest`, auditar el Top 3 con `Frontier Grill-Me`, verificar `consistency_ratio < 0.10` y formatear la respuesta final. |

## Ejecución Rápida Sin Cuellos de Botella (4 Pasos)
1. **Inicializar Run + Reloj Temporal (<0.1s):**
   `python "D:\GOAL\pony_engine\cli.py" init-run --home "<Local>" --away "<Visitante>" [--kickoff "<ISO-UTC>"]`
2. **Investigación Paralela + Iteración de Brecha `Deep-Dive` (1 Turno):**
   Invoca en paralelo (`invoke_subagent`) a `scout-context`, `tac-22-graph` y `mkt-scanner-40`. Si queda una única brecha crítica verificable, haz 1 consulta focalizada antes de Fase 4.
3. **Motor Determinista Python v3.1 + `RTK Compact Digest` (<0.5s):**
   Escribe `D:\GOAL\runs\<run_id>\input_bundle.json` y ejecuta:
   `python "D:\GOAL\pony_engine\cli.py" run-pipeline --run-id <run_id>`
   - **Importante (`RTK Proxy Rule`):** La salida estándar ya incluye el `RTK COMPACT DIGEST` (<40 líneas) con Top 3, Frontera de Pareto, Bradley-Terry (`CR`), Matriz de Dependencias, God Nodes y Certificado K2. **No leas por bloques `5_candidates_evaluated.json` ni `comparisons_*.json`** salvo auditoría puntual.
4. **Auditoría Adversarial y Entrega:**
   Aplica `frontier-grill-me` a los picks seleccionados y entrega bajo el formato de `.agents/rules/03-adhd-executive-output.md`.
