---
name: deep-dive-gap
description: >-
  Matriz de cobertura e iteración focalizada de brechas (basada en kimsb2429/deep-dive-skill).
  Detecta incógnitas críticas tras la primera ronda de subagentes y lanza máximo 1 consulta quirúrgica antes de simular.
---

# Deep-Dive Gap Analysis (`kimsb2429/deep-dive-skill`)

## Protocolo de Detección y Cierre de Brechas (Entre Fase 3 y Fase 4)
1. **Construcción de Matriz de Cobertura de 5 Pilares (`deep_dive_5_pillars` + Auditoría `xg_divergence_warn` / `player_role_audit_ok` en `validate_bundle_dict`):**
   Al recibir los handoffs de `scout-context`, `tac-22-graph` y `mkt-scanner-40`, ejecuta `pony_validate_bundle` y verifica si alguno de los siguientes **5 pilares críticos** quedó en `AMBIGUOUS`/`UNKNOWN` o disparó advertencia automática:
   - (1) **Entrenador actual, régimen táctico (`ppda`, `field_tilt`), calidad de oposición en `expected_xga` y muestra `sample_n`:** revisa `xg_divergence_warn` (`|expected_xg - expected_goals| >= 0.65` con `sample_n <= 8` -> `inst_07`) y detecta si `expected_xga > 2.2` proviene de enfrentamientos previos ante potencias cuando el rival hoy planta `LOW_BLOCK` (`opponent_block_rate >= 0.255`), o si la presión alta rival (`ppda <= 10.5`) suprime remates/córners del equipo con `field_tilt <= 0.45`.
   - (2) **Titularidad acorde al régimen temporal (`OFFICIAL_XI_WINDOW` `<=1.25h`: `starter_confirmed: true` máx. `11` por equipo y `<=1` GK; `MATCHDAY_24H`/`EARLY_LOOKAHEAD` `>1.25h`: `starter_confirmed: false` + `status: "PROJECTED_STARTER"` + `expected_minutes >= 55`), `dnp_rule_verified: true`, `Set-Piece & Role Gate` (`player_role_audit_ok`) y volumen SOT rival en `Cat 25`:** exige `role` canónico explícito (`ST`/`W`/`AM`/`CM`/`DM`/`FB`/`CB`/`GK`), `penalty_taker`/`fk_taker`, `gk_save_rate` / `PSxG` y confirma el volumen ofensivo real del equipo rival (`rival_effective_shots` / `rival_expected_sot`) para distinguir entre un portero asediado y el arquero ocioso de un favorito dominante (`gk_idle_dominant_trap`).
   - (3) **Calendario multicompetición cuantificado de 21 días:** `rest_days`, `matches_21d` incluyendo Liga + Copa + Continental, distinguiendo descanso simétrico (`|d_rest|<=1, |d_m21|<=1`) de asimetría real.
   - (4) **Árbitro designado y rigor disciplinario:** `referee_discipline_multiplier`, media de carrera vs muestra corta (`n<=6`), faltas/p y ratio faltas/tarjeta en nodo `N_REF_*` cuando se evalúan mercados `09`, `10`, `26`–`28`.
   - (5) **Tasa de bloqueo defensivo (`opponent_block_rate`), `expected_xg`, `set_piece_xg_share` y crisis defensiva estructural:** bajas múltiples de centrales/laterales (`DEF_CRISIS` / `3_CBS_OUT`) que activan `inst_08` (mayor SOT limpio por pasillo central y menor desvío a córner).
2. **Iteración Focalizada (Máximo 1 Ronda Adicional):**
   - Si existe una brecha verificable en los 5 pilares, lanza **1 única búsqueda quirúrgica** con `keenable_keenable`, `parallel_parallel-search` o `search_web` apuntando exclusivamente al dato faltante antes de simular.
   - Si tras esa consulta el dato sigue sin publicarse oficialmente antes de `as_of_utc`, regístralo honestamente como `NO_DISPONIBLE(causa)`, documenta las categorías no ofrecidas en `not_offered_verified_categories` y refleja la mayor incertidumbre en `xi_uncertainty`.
