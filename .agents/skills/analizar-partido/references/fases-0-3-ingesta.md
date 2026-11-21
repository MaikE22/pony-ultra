# Referencia Hoja 1: Fases 0 a 3 (Identidad, Temporal-Core, Betano 40 + Nutmeg, XI y Fuentes)

1. **Fase 0 (`0_fixture.json` + `Evanyuan-builder/temporal-core`):**
   - Confirmar identidad exacta de ambos clubes/selecciones (evitar filiales, amistosos o categorías femeninas/juveniles salvo solicitud explícita) y validar competición/estadio.
   - Fijar `as_of_utc` inmutable y `kickoff_utc` ISO-UTC exacto para que `compute_temporal_context` fije el régimen temporal (`OFFICIAL_XI_WINDOW`, `MATCHDAY_24H`, `EARLY_LOOKAHEAD_48H_PLUS`, `STANDARD_PRE_MATCH`, `POST_KICKOFF_AUDIT`) y el piso de `xi_uncertainty` (prohibida filtración futura post-kickoff).
   - Recuperar `active_instincts` desde `pony_hypergraph.sqlite` antes de investigar.

2. **Fase 1 (`1_market_inventory_40.json` + Diccionario `withqwerty/nutmeg` + Betano `FT_90`):**
   - Inventariar las 40 categorías canónicas (`01` a `40`) en `FT_90` (están prohibidos 1T/2T/HT-FT).
   - Registrar cuotas reales únicamente como `odds_identification_only` (`NULL != 0`, con clave canónica `"provider"` en cada oferta y su fuente registrada en `sources[]` con `"published_at_utc"` no nulo) para identificar líneas ofrecidas y poblar `not_offered_verified_categories` (solo tras inspeccionar la pestaña de Estadísticas/Opta del proveedor) sin descartar ofertas válidas del escáner y prohibiendo líneas de relleno `odds_decimal <= 1.04`.
   - Armonización `Nutmeg` (`Instinct 06`): Remates totales (`11`–`17`) **incluyen** tiros bloqueados y postes; Tiros al arco (`18`–`24`) **excluyen** bloqueados y postes; Atajadas (`25`) se asignan al portero titular específico con verificación de regla DNP (`dnp_rule_verified`).

3. **Fase 2 (XI Probable, Rol Posicional y Balón Parado — 22 Perfiles 11+11 + Suplentes Clave):**
   - Clasificar a cada jugador (obligatorio declarar los **11+11 titulares** cuando exista XI/proyección): en `OFFICIAL_XI_WINDOW` con alineación publicada usar exactamente `11` por equipo con `CONFIRMED_STARTER` (`starter_confirmed: true`); fuera de esa ventana usar `PROJECTED_STARTER` (`starter_confirmed: false` + `expected_minutes >= 55`), `DOUBTFUL` o `UNAVAILABLE`.
   - Documentar explícitamente `role` (`ST`, `W`, `AM`, `CM`, `DM`, `FB`, `CB`, `GK`), `share`, `sot_rate`, `shots_per90` y `set_piece_audit` (`penalty_taker`, `fk_taker`, `verified_with_costarters`) para activar el tope de rol y detectar `poacher_isolation_risk`.
   - Capturar bajas de centrales/laterales (`DEF_CRISIS` / `3_CBS_OUT`) para alimentar `inst_08` (ruptura de bloque y pasillos centrales limpios vs córners).

4. **Fase 3 (Cobertura Multi-Competición 21d, Calidad de Rival y Control de Sesgos `Deep-Dive`):**
   - Medir `rest_days` y `matches_21d` incluyendo todas las competiciones (Liga + Copa + Continental, contabilizando estrictamente partidos previos disputados antes de `kickoff_utc` —p. ej., `<= 3` en ventanas FIFA— sin incluir el partido actual) y detectar paridad simétrica de descanso (`|d_rest|<=1, |d_m21|<=1`) para no castigar erróneamente.
   - Filtrar estadísticas (`expected_goals`, `expected_xg`, `expected_shots`, `ppda`, `field_tilt`, `opponent_block_rate`, `possession_share`, `expected_corners`) exclusivamente bajo el **entrenador actual** (`coach_tenure_matches`, `sample_n`) y detectar divergencia `|expected_xg - expected_goals| >= 0.65` (`inst_07`).
   - Contextualizar `expected_xga` por calidad de oposición previa cuando el rival plantea bloque bajo (`opponent_block_rate >= 0.255`) para no inflar artificialmente `Cat 05 Over` o `Cat 04 Sí`; verificar volumen real de remates/SOT del ataque rival antes de proponer `Cat 25 Over` sobre un arquero.
   - Capturar media arbitral en muestra reciente vs **media de carrera + faltas/p** para evitar sesgos de `n<=6`, confirmar `"venue"` en raíz y `"set_piece_audit"`, e invocar `pony_validate_bundle` (pre-vuelo exigiendo `orphan_offers_count == 0`, `published_at_utc` válido y `11+11` `CONFIRMED_STARTER` si aplica `OFFICIAL_XI_WINDOW`) + máximo **1 consulta quirúrgica** (`deep-dive-gap`) ante cualquier incógnita en los 5 pilares críticos.
