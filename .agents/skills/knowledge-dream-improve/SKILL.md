---
name: knowledge-dream-improve
description: >-
  Ciclo de auto-mejora continua en 4 fases (Orient -> Gather -> Consolidate -> Prune)
  para auditar resultados reales post-partido, calcular Brier/Log-Loss y evolucionar Instincts.
---

# Knowledge-Dream & Instincts v2 (Auto-Mejora Continua Post-Partido)

Activa esta skill cuando el usuario pida evaluar cómo salieron los picks de un partido ya jugado (`post-mortem` o `evaluar partido`).

## Las 4 Fases (`Orient -> Gather -> Consolidate -> Prune`)
1. **Orient:** Localiza el `run_id` y `7_master_receipt.json` congelado antes del partido en `D:\GOAL\runs\<run_id>\`.
2. **Gather:** Busca con `multi-web-reach` el acta oficial final (`FT_90`) del partido (goles, remates, SOT, córners, tarjetas, faltas, atajadas).
3. **Consolidate:** Crea `post_mortem_input.json` comparando las probabilidades congeladas contra los resultados reales (`0` o `1`) y extrae lecciones causales (`confidence_delta` positivo si el mecanismo se cumplió, negativo si falló).
4. **Prune:** Ejecuta:
   `python "D:\GOAL\pony_engine\cli.py" post-mortem --file "D:\GOAL\runs\<run_id>\post_mortem_input.json"`
   Esto actualiza la tabla `actuals_evaluations`, recalcula `Brier Score` y `Log-Loss`, ajusta los `Instincts` y desactiva automáticamente cualquier instinto cuya confianza caiga por debajo de `0.35`.
