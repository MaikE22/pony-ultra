---
name: frontier-grill-me
description: >-
  Interrogatorio adversarial por Rondas de Frontera (inspirado en mattpocock/grilling)
  aplicado por RED-JUDGE para someter a prueba de estrés a los candidatos del Top 3.
---

# Frontier Grill-Me (Auditoría Adversarial en 3 Rondas de Frontera)

Antes de aprobar **Pick 1, Pick 2 y Pick 3**, somete a cada candidato a las **3 Rondas de Frontera** en orden:

## Ronda 1: Frontera de Validez de Datos, `inst_07` y `Set-Piece & Role Gate`
- ¿El tamaño de muestra (`sample_n`) pertenece al entrenador actual y a la competición pertinente? Si `|expected_xg - expected_goals| >= 0.65` y `sample_n <= 8`, ¿actuó **`inst_07_xg_divergence_guard`** (`75% xG / 25% Goals`)?
- ¿Hay bajas o rotaciones por calendario multicompetición (21 días) o un jugador de rol `DM`/`CB`/`FB` (`PlayerShare.role`, tope `<= 0.14` y `0.90x` SOT) inflado artificialmente en `17`/`24` frente al cobrador real de penales/TL?

## Ronda 2: Frontera de Neutralización Táctica (`prevented` edges e `inst_08`)
- ¿Qué ajuste del técnico rival neutraliza este mecanismo o qué crisis defensiva (`DEF_CRISIS`/`3_CBS_OUT`/`BLOWOUT` -> **`inst_08_early_goal_block_collapse`**) rompe el bloque bajo y anula la penalización de `blocked_shots`?
- ¿El duelo individual favorece realmente al atacante frente a este defensor específico, o solo frente a defensas débiles?

## Ronda 3: Frontera de los 5 Guiones al Descanso (`inst_09`, `inst_10`), Sheaf y Colinealidad
- Audita **`script_distribution`**: ¿qué pasa con el pick bajo los 5 regímenes (`0_0_DEADLOCK_SIEGE`, `BALANCED_1_1_FRICTION`, `HIGH_EVENT_DRAW_TRANSITION`, `EARLY_BREAKTHROUGH_OPEN`, **`BLOWOUT_MERCY_THROTTLE`** `inst_10` con `diff_1 >= 3` -> `0.76x` remates / `1.14x` SOT)? ¿La línea de tarjetas soporta la sobredispersión Gamma-Poisson **`inst_09_referee_card_dispersion`** (`k=4.5`)?
- Verifica ausencia de **`CROSS_DIRECTION_SHEAF_CONFLICT`** (`frust < 0.40`), `lift <= 1.35`, `|phi| <= 0.42` intra-familia y `|phi| <= 0.45` universal (con `P(B|A) <= 1.0` exacto incl. AH `.25/.75`), `BT_CR < 0.10`, ausencia de divergencia injustificada (`inst_11_market_line_divergence_guard`) y dependencia `P(A ∧ B)` en `selector_k.py`.
