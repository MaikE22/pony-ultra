---
name: frontier-grill-me
description: >-
  Interrogatorio adversarial por Rondas de Frontera (inspirado en mattpocock/grilling)
  aplicado por RED-JUDGE para someter a prueba de estrés a los candidatos del Top 3.
---

# Frontier Grill-Me (Auditoría Adversarial en 3 Rondas de Frontera)

Antes de aprobar **Pick 1, Pick 2 y Pick 3**, somete a cada candidato a las **3 Rondas de Frontera** en orden, buscando activamente falsificar el argumento del pick:

## Ronda 1: Frontera de Validez de Datos, `inst_07`, Bloque Bajo vs `xGA` y `Set-Piece & Role Gate`
- ¿El tamaño de muestra (`sample_n`) pertenece al entrenador actual y a la competición pertinente? Si `|expected_xg - expected_goals| >= 0.65` y `sample_n <= 8`, ¿actuó **`inst_07_xg_divergence_guard`** (`75% xG / 25% Goals`)?
- **Test de Conversión en Bloque Bajo (`LOW_BLOCK_COUNTER_TRAP`):** Si el rival plantea bloque 5-atrás/compacto (`opponent_block_rate >= 0.255`) y trae un `expected_xga` inflado de partidos ante selecciones/clubes de élite, ¿se contuvo la mezcla de `lambda` y se evitó una tasa irreal de `goals / SOT` (>40–42% en ataques de `<9.5` remates y `<0.43` tilt) que infle `Cat 05 Over`?
- ¿Hay bajas o rotaciones por calendario multicompetición (21 días) o un jugador de rol `DM`/`CB`/`FB` (`PlayerShare.role`, tope `<= 0.14` y `0.90x` SOT) inflado artificialmente en `17`/`24` frente al cobrador real de penales/TL?

## Ronda 2: Frontera de Neutralización Táctica (`prevented`), `3_CBS_OUT` e Asimetría `Cat 25`
- ¿Qué ajuste del técnico rival neutraliza este mecanismo o qué crisis defensiva (`DEF_CRISIS`/`3_CBS_OUT`/`BLOWOUT` -> **`inst_08`**) rompe el bloque bajo, eleva los SOT limpios centrales y atenúa los desvíos a córner (`0.88x`/`0.94x`)? Desafía todo `Cat 07/08 Over` si `Stress ≈ P` (córners inmunes al ritmo lento o a la goleada).
- **Test de Doble Compuerta en Arqueros (`Cat 25`):** En mercados de atajadas, verifica `own_ppda`/`own_possession_share`/`own_field_tilt` frente a `rival_effective_shots`, `rival_field_tilt`, `rival_expected_sot`, `rival_block_rate`, `gk_idle_dominant_trap` y `gk_low_block_wall_trap`. Rechaza tanto al portero ocioso del favorito dominante (`line >= 1.5` con rival en `<=12.2` remates, `<=0.44` tilt o `<3.60` SOT) como las líneas elevadas `line >= 2.5` cuando la propia defensa levanta un muro de bloqueo (`rival_block_rate >= 0.27`, pues Opta excluye bloqueados de SOT y Atajadas).
- ¿El duelo individual favorece realmente al atacante frente a este defensor específico, o solo frente a defensas débiles?

## Ronda 3: Frontera de los 5 Guiones al Descanso (`inst_09`/`inst_10`), Diversidad de 3 Familias, Sheaf y Colinealidad
- Audita **`script_distribution`**: ¿qué pasa con el pick bajo los 5 regímenes (`0_0_DEADLOCK_SIEGE`, `BALANCED_1_1_FRICTION`, `HIGH_EVENT_DRAW_TRANSITION`, `EARLY_BREAKTHROUGH_OPEN`, **`BLOWOUT_MERCY_THROTTLE`** `inst_10` con `diff_1 >= 3` -> `0.76x` remates / `1.14x` SOT)? ¿La línea de tarjetas soporta la sobredispersión Gamma-Poisson **`inst_09_referee_card_dispersion`** (`k=4.5`) y la media de carrera arbitral?
- **Test de Diversidad Ortogonal Top 3:** Si califican `>= 3` familias canónicas distintas, verifica que los 3 picks pertenezcan a **3 familias estadísticas diferentes** (veta duplicados como `Cat 07 + Cat 08` Córners o `Cat 09 + Cat 10` Tarjetas).
- Verifica ausencia de **`CROSS_DIRECTION_SHEAF_CONFLICT`** (`frust < 0.40`), `lift <= 1.35`, `|phi| <= 0.42` intra-familia y `|phi| <= 0.45` universal (`P(B|A) <= 1.0` incl. AH `.25/.75`), `BT_CR < 0.10`, ausencia de divergencia injustificada (`inst_11`) y dependencia `P(A ∧ B)` en `selector_k.py`.
