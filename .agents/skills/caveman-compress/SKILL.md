---
name: caveman-compress
description: >-
  Compresión quirúrgica de tokens y handoffs entre subagentes (basada en JuliusBrussee/caveman y rtk-ai/rtk).
  Elimina prosa de relleno y exige bloques JSON compactos (<120 a <160 líneas, 1 objeto por línea) sin pérdida de datos técnicos.
---

# Caveman Compress & RTK Token Hygiene (`JuliusBrussee/caveman` + `rtk-ai/rtk`)

## 1. Reglas de Compresión Calibrada para Subagentes (`SCOUT-CTX`, `TAC-22`, `MKT-SCAN`)
- **Cero artículos de relleno, saludos o introducciones:** Devuelve directamente el bloque JSON estructurado.
- **Formato `1 Objeto = 1 Línea` en Listas para Cero Truncamiento:**
  - `scout-context` (`<120 líneas`): usa estrictamente las claves reales de `TeamParams` (`expected_goals`, `expected_xg`, `expected_xga`, `expected_shots`, `expected_shots_against`, `sot_accuracy_rate`, `opponent_block_rate`, `gk_save_rate`, `set_piece_xg_share`, `rest_days`, `matches_21d`, `coach`, `coach_tenure_matches`, `sample_n` — **prohibido usar claves inexistentes como `shots_pg`, `sot_pg` o `expected_sot`**) + `"venue"`, `"referee"`, `"set_piece_audit"`, `"sources"` (1 línea/fuente) y `"observations"` (1 línea/observación).
  - `tac-22-graph` (`<150 líneas`, `1 línea por perfil/nodo/arista`): incluye `formation`, `possession_share`, `field_tilt`, `ppda`, `wide_funnel_attack`, `trailing_volume_boost`, síntesis de **5 fases + 5 carriles**, los **`11+11` perfiles titulares completos** en `player_profiles` (`role`, `share`, `sot_rate`, `shots_per90`, `expected_minutes`, `starter_confirmed`, `status`, `penalty_taker`, `fk_taker`), y todos los `"nodes"` y `"causal_edges"` sin truncar.
  - `mkt-scanner-40` (`<160 líneas`, `1 línea por oferta`): captura las `45–120` ofertas reales competitivas de los 5 bloques (sin relleno ultra-piso `odds_decimal <= 1.04` ni escaleras triviales), `"not_offered_verified_categories"`, `"player_aliases"` y `"sources"`.
- **Preservación 100% de exactitud:** Nunca abrevies nombres oficiales de jugadores en `player_profiles`, IDs de nodos (`N_PLAYER_*`, `mkt_*`, `cat_*`), fechas ISO-UTC (`as_of_utc`, `kickoff_utc`, `published_at_utc`) ni URLs verificadas.

## 2. Uso del Binario Real `rtk` (`C:\Users\Jazmin\.local\bin\rtk.exe`) y `RTK Compact Digest`
- El plugin `.agents/plugins/rtk` reescribe automáticamente comandos ruidosos (`git`, etc.) mediante `rtk hook antigravity`.
- Para inspeccionar cualquier JSON grande sin gastar ventana de contexto, usa: `rtk json <archivo.json> --depth 3`.
- Al ejecutar `cli.py run-pipeline` (o `pony_run_pipeline` MCP), lee directamente el `RTK COMPACT DIGEST` impreso en consola (`7_rtk_compact_digest.txt`) en lugar de abrir `5_candidates_evaluated.json` o `comparisons_*.json` por partes.
