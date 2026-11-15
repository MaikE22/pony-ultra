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
   - (1) **Entrenador actual, régimen táctico (`ppda`, `field_tilt`) y muestra `sample_n`** bajo su mando (revisar `xg_divergence_warn`: si `|expected_xg - expected_goals| >= 0.65` y `sample_n <= 8`, confirmar la fuente para `inst_07_xg_divergence_guard`).
   - (2) **Titularidad proyectada (`starter_confirmed: true`), `dnp_rule_verified: true` y `Set-Piece & Role Gate` (`player_role_audit_ok`)** del jugador/arquero objetivo en mercados `17`, `24` o `25` (`role` explícito `striker`/`winger`/`am`/`dm`/`cb`/`fb`/`gk`, `penalty_taker`/`fk_taker`, `gk_save_rate` / `PSxG`).
   - (3) **Calendario multicompetición cuantificado de 21 días** (`rest_days`, `matches_21d` incluyendo Liga + Copa + Continental).
   - (4) **Árbitro designado y rigor disciplinario** (`referee_discipline_multiplier`, ratio faltas/tarjeta en nodo `N_REF_*` cuando se evalúan mercados `09`, `10`, `26`–`28`).
   - (5) **Tasa de bloqueo defensivo (`opponent_block_rate`), `expected_xg`, `set_piece_xg_share` y alertas de crisis defensiva** (`>=3` centrales fuera / `DEF_CRISIS` para `inst_08`).
2. **Iteración Focalizada (Máximo 1 Ronda Adicional):**
   - Si existe una brecha verificable en los 5 pilares, lanza **1 única búsqueda quirúrgica** con `keenable_keenable` o `parallel_parallel-search` apuntando exclusivamente al dato faltante.
   - Si tras esa consulta el dato sigue sin publicarse oficialmente antes de `as_of_utc`, regístralo honestamente como `NO_DISPONIBLE(causa)`, documenta las categorías no ofrecidas en `not_offered_verified_categories` y refleja la mayor incertidumbre en `xi_uncertainty`.
