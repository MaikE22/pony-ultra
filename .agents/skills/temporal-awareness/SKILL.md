---
name: temporal-awareness
description: >-
  Conciencia temporal estricta y prevención de filtración futura (basada en Evanyuan-builder/temporal-core).
  Calcula el horizonte entre as_of_utc y kickoff_utc e impone el piso automático de xi_uncertainty.
---

# Temporal Awareness (`Evanyuan-builder/temporal-core`)

## 1. Corte Temporal Inmutable (`as_of_utc` vs `kickoff_utc`) y `published_at_utc`
- Cada corrida fija `as_of_utc` en `0_fixture.json` y calcula su distancia en horas hasta `kickoff_utc` mediante `compute_temporal_context` (o la herramienta MCP `pony_temporal_check`).
- Prohibido usar eventos, estadísticas o fuentes con `published_at_utc > as_of_utc` (`validate_bundle_dict` marca `TEMPORAL_FUTURE_LEAK` y degrada `d7_provenance`).

## 2. Regímenes de Incertidumbre de Alineación (`xi_uncertainty` Floor) y Regla `starter_confirmed`
`cli.py run-pipeline` aplica automáticamente `max(team.xi_uncertainty, recommended_xi_uncertainty_floor)` según la ventana temporal (`hypergraph_db.py`), y `validate_bundle_dict` audita coherencia estricta de `starter_confirmed`:
- **`OFFICIAL_XI_WINDOW` ($\le 1.25\text{ h}$ antes del pitazo, `delta_hours >= -0.05`):** Alineaciones oficiales publicadas; piso `0.015`. Los 11 titulares oficiales llevan `starter_confirmed: true` y `status: "CONFIRMED_STARTER"` (máximo `11` por equipo; nunca dejar `0` confirmados si el XI ya salió).
- **`MATCHDAY_24H` ($1.25\text{ h}$ a $24\text{ h}$):** Ruedas de prensa cerradas y convocatorias listas; piso `0.050`. **Prohibido declarar `starter_confirmed: true` fuera de `OFFICIAL_XI_WINDOW` (`> 1.25h`):** usa `starter_confirmed: false`, `status: "PROJECTED_STARTER"` y `expected_minutes >= 55` en los `11+11` titulares proyectados.
- **`EARLY_LOOKAHEAD_48H_PLUS` ($> 24\text{ h}$):** Riesgo de rotación o molestias en entrenamientos; piso `0.085`. Usa `starter_confirmed: false`, `status: "PROJECTED_STARTER"` y `expected_minutes >= 55`.
- **`STANDARD_PRE_MATCH` (`kickoff_utc` ausente, inválido o igual a `as_of_utc`):** Ventana indeterminada sin `kickoff_utc` verificado (`kickoff_verified=False`, `temporal_warning="KICKOFF_UNSPECIFIED..."`); piso `0.065`.
- **`POST_KICKOFF_AUDIT` (`delta_hours < -0.05`, corte `as_of_utc` posterior al pitazo):** Modo exclusivo de auditoría retrospectiva post-inicio (`temporal_leakage_warning=True`, `lineup_expectation="POST_KICKOFF_VERIFICATION_REQUIRED"`); piso `0.065`.
