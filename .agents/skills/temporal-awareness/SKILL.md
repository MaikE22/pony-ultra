---
name: temporal-awareness
description: >-
  Conciencia temporal estricta y prevención de filtración futura (basada en Evanyuan-builder/temporal-core).
  Calcula el horizonte entre as_of_utc y kickoff_utc e impone el piso automático de xi_uncertainty.
---

# Temporal Awareness (`Evanyuan-builder/temporal-core`)

## 1. Corte Temporal Inmutable (`as_of_utc` vs `kickoff_utc`)
- Cada corrida fija `as_of_utc` en `0_fixture.json` y calcula su distancia en horas hasta `kickoff_utc` mediante `compute_temporal_context` (o la herramienta MCP `pony_temporal_check`).
- Prohibido usar eventos posteriores a `as_of_utc` cuando se audita o reproduce una corrida histórica.

## 2. Regímenes de Incertidumbre de Alineación (`xi_uncertainty` Floor)
`cli.py run-pipeline` aplica automáticamente `max(team.xi_uncertainty, recommended_xi_uncertainty_floor)` según la ventana temporal:
- **`OFFICIAL_XI_WINDOW` ($\le 1.25\text{ h}$ antes del pitazo):** Alineaciones oficiales publicadas; piso `0.015`. Exige `CONFIRMED_STARTER` para mercados de jugador (`17`, `24`, `25`).
- **`MATCHDAY_24H` ($1.25\text{ h}$ a $24\text{ h}$):** Ruedas de prensa cerradas y convocatorias listas; piso `0.050`.
- **`EARLY_LOOKAHEAD_48H_PLUS` ($> 24\text{ h}$):** Riesgo de rotación o molestias en entrenamientos; piso `0.085`.
