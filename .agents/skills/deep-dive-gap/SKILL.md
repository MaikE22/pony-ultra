---
name: deep-dive-gap
description: >-
  Matriz de cobertura e iteración focalizada de brechas (basada en kimsb2429/deep-dive-skill).
  Detecta incógnitas críticas tras la primera ronda de subagentes y lanza máximo 1 consulta quirúrgica antes de simular.
---

# Deep-Dive Gap Analysis (`kimsb2429/deep-dive-skill`)

## Protocolo de Detección y Cierre de Brechas (Entre Fase 3 y Fase 4)
1. **Matriz de Cobertura de 5 Pilares (`deep_dive_5_pillars`) + Auditoría de 7 Dimensiones (`reasoning_coefficient >= 0.90`, `lazy_agent_flags == []`):**
   Al integrar los handoffs de `scout-context`, `tac-22-graph` y `mkt-scanner-40`, ejecuta `pony_validate_bundle` y verifica los **5 pilares críticos** más la ausencia total de `lazy_agent_flags`:
   - **(1) Entrenador actual (`coach` + `coach_tenure_matches`), 16/16 slots físicos avanzados (`formation`, `ppda`, `field_tilt`, `possession_share`, `expected_xg`, `expected_xga`, `expected_shots_against`, `gk_save_rate`) y `sample_n >= 4`:** revisa `xg_divergence_warn` (`|expected_xg - expected_goals| >= 0.65` con `sample_n <= 8` -> `inst_07`), verifica coherencia aditiva (`pos_h + pos_a ≈ 1.0`, `tilt_h + tilt_a ≈ 1.0`) y detecta si `expected_xga > 2.2` heredado ante potencias coexiste con `LOW_BLOCK` (`opponent_block_rate >= 0.255`) o si una racha doméstica infla goles visitantes en torneo continental.
   - **(2) Los `11+11` Titulares Completos (`player_profiles`), Régimen Temporal (`OFFICIAL_XI_WINDOW <=1.25h`: `starter_confirmed: true` máx. `11` por lado; `>1.25h`: `starter_confirmed: false` + `status: "PROJECTED_STARTER"` + `expected_minutes >= 55`), `Set-Piece & Role Gate` (`player_role_audit_ok == True`, cobrador de penal único en `set_piece_audit`) y Volumen SOT Rival en `Cat 25`:** confirma `role` explícito en los 22 perfiles, `dnp_rule_verified: true` en `17/24/25`, y distingue portero asediado de arquero ocioso dominante (`gk_idle_dominant_trap`) o detrás de muro de bloqueo (`gk_low_block_wall_trap`).
   - **(3) Calendario Multicompetición 21d y Sede (`venue`):** `rest_days` y `matches_21d` (solo partidos previos disputados en Liga + Copa + Continental / FIFA), distinguiendo descanso simétrico (`|d_rest|<=1, |d_m21|<=1`) de fatiga real, más `"venue"` explícito en raíz.
   - **(4) Árbitro Designado y Rigor Disciplinario (`referee_ok`):** `"referee"` en raíz + nodo `N_CTX_REF_*` contrastando media de carrera (`n>=50`) frente a muestra corta (`n<=6`) y faltas/p cuando hay mercados `09`, `10`, `26`–`28`.
   - **(5) Bloqueos (`opponent_block_rate`), Crisis Defensiva (`DEF_CRISIS`/`3_CBS_OUT` -> `inst_08`), Partición `40/40` (`unknown_categories_count == 0`), Cero Huérfanos (`orphan_offers_count == 0`), Contrapeso Inhibitorio (`prevented` + `contradicts`) y Trazabilidad (`sources[]` >= 4 y `observations[]` >= 8 con `published_at_utc <= as_of_utc`).**
2. **Iteración Focalizada (Máximo 1 Ronda Adicional):**
   - Si falta un dato verificable en cualquiera de los 5 pilares, lanza **1 única búsqueda quirúrgica** con `keenable_keenable`, `parallel_parallel-search` o `search_web` apuntando exclusivamente al hueco detectado antes de simular.
   - Si el dato aún no ha sido publicado oficialmente antes de `as_of_utc` (ej. `"REFEREE_UNCONFIRMED"` a 72h), regístralo honestamente sin inventar, documenta `not_offered_verified_categories` y refleja la incertidumbre en `xi_uncertainty`.
