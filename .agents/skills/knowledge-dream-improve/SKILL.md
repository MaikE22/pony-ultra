---
name: knowledge-dream-improve
description: >-
  Ciclo de auto-mejora continua PONY-ULTRA 3.6 en 4 fases (Orient -> Gather -> Consolidate -> Prune)
  para auditar resultados reales post-partido, calcular Brier/Log-Loss, evolucionar Instincts
  y publicar scores empíricos en Langfuse Pro Cloud OTLP v4.
---

# Knowledge-Dream & Instincts v3.6 (Auto-Mejora Continua Post-Partido + Langfuse Scores)

Activa esta skill cuando el usuario pida evaluar cómo salieron los picks de un partido ya jugado (`post-mortem` o `evaluar partido`).

## Las 4 Fases (`Orient -> Gather -> Consolidate -> Prune`)
1. **Orient:** Localiza el `run_id` y `7_master_receipt.json` congelado antes del partido en `D:\GOAL\runs\<run_id>\`.
2. **Gather:** Busca con `multi-web-reach` el acta oficial final (`FT_90`) del partido (goles, remates, SOT, córners, tarjetas, faltas, atajadas, pases).
3. **Consolidate:** Crea `post_mortem_input.json` (usando el campo exacto `"probability"` en `evaluated_outcomes`, no `"predicted_prob"`, más `"actual_outcome"` `0`/`1` y `"confidence_delta"`) comparando las probabilidades congeladas contra los resultados reales y extrae lecciones causales sobre los **11 Instincts fundacionales** (`inst_01`–`inst_06` + `inst_07_xg_divergence_guard`, `inst_08_early_goal_block_collapse`, `inst_09_referee_card_dispersion`, `inst_10_blowout_throttle_sot_shift`, `inst_11_market_line_divergence_guard`).
4. **Prune & Telemetry:** Ejecuta `pony_post_mortem` MCP o:
   `python "D:\GOAL\pony_engine\cli.py" post-mortem --file "D:\GOAL\runs\<run_id>\post_mortem_input.json"`
   Esto actualiza `actuals_evaluations` en SQLite (`PONY_DB_PATH` si está aislado), recalcula `Brier Score` y `Log-Loss`, ajusta los `Instincts` (desactivando cualquiera cuya confianza caiga por debajo de `0.35`) e inyecta automáticamente `empirical_brier_score`, `empirical_log_loss` y `empirical_hit_rate` sobre la traza OTLP v4 del partido en **Langfuse Pro Cloud**.
