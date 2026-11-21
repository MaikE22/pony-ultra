---
name: caveman-compress
description: >-
  Compresión quirúrgica de tokens y handoffs entre subagentes (basada en JuliusBrussee/caveman y rtk-ai/rtk).
  Elimina prosa de relleno y exige bloques JSON compactos (<120 líneas) sin pérdida de datos técnicos.
---

# Caveman Compress & RTK Token Hygiene (`JuliusBrussee/caveman` + `rtk-ai/rtk`)

## 1. Reglas de Compresión para Subagentes (`SCOUT-CTX`, `TAC-22`, `MKT-SCAN`)
- **Cero artículos de relleno, saludos o introducciones:** Ve directo al bloque JSON estructurado.
- **Límite compacto por handoff:** `<120 líneas` para `scout-context` y `tac-22-graph` (diccionarios planos `shots_pg`, `sot_pg`, `expected_xg`, `expected_shots_against`, `opponent_block_rate`, `trailing_volume_boost`, `sample_n`), y formato de **`1 línea por oferta` (hasta `<160 líneas`)** para `mkt-scanner-40` de modo que capture 80–120 ofertas reales sin truncar mercados.
- **Preservación 100% de exactitud:** Nunca abrevies nombres oficiales de jugadores, IDs de nodos (`N_PLAYER_*`, `mkt_*`), fechas UTC (`as_of_utc`, `kickoff_utc`) ni URLs verificadas.

## 2. Uso del Binario Real `rtk` (`C:\Users\Jazmin\.local\bin\rtk.exe`) y `RTK Compact Digest`
- El plugin `.agents/plugins/rtk` reescribe automáticamente comandos ruidosos (`git`, etc.) mediante `rtk hook antigravity`.
- Para inspeccionar cualquier JSON grande sin gastar ventana de contexto, usa:
  `rtk json <archivo.json> --depth 3`
- Al ejecutar `cli.py run-pipeline` (o la herramienta MCP `pony_run_pipeline`), lee directamente el `RTK COMPACT DIGEST` impreso en consola (`7_rtk_compact_digest.txt`) en lugar de abrir `5_candidates_evaluated.json` o `comparisons_*.json` por partes.
