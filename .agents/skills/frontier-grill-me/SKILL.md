---
name: frontier-grill-me
description: >-
  Interrogatorio adversarial por Rondas de Frontera (inspirado en mattpocock/grilling)
  aplicado por RED-JUDGE para someter a prueba de estrés a los candidatos del Top 3.
---

# Frontier Grill-Me (Auditoría Adversarial en 3 Rondas de Frontera)

Antes de aprobar **Pick 1, Pick 2 y Pick 3**, somete a cada candidato a las **3 Rondas de Frontera** en orden, buscando activamente falsificar el argumento del pick:

## Ronda 1: Frontera de Validez de Datos, Pureza `Cat 05`, `inst_07`, Bloque Bajo vs `xGA` y `Set-Piece & Role Gate`
- ¿El tamaño de muestra (`sample_n`) pertenece exclusivamente al entrenador actual y pondera exigencia competitiva + localía (sin extrapolar goleadas domésticas crudas a visitas continentales)? Si `|expected_xg - expected_goals| >= 0.65` y `sample_n <= 8`, ¿actuó **`inst_07_xg_divergence_guard`** (`75% xG / 25% Goals`)?
- **Pureza Estructural `Cat 05` y Filtro Anti-Trivial:** ¿Todo candidato de `Cat 05` evalúa estrictamente Goles Totales del Partido (`target: "total"`, jamás "Goles de Equipo `home`/`away`")? ¿Se descartaron líneas triviales de información nula (`01/02/03` con `P > 89%` o escaleras piso ultra-bajas sin señal táctica)?
- **Test de Conversión en Bloque Bajo (`LOW_BLOCK_COUNTER_TRAP`):** Si el rival plantea bloque 5-atrás/compacto (`opponent_block_rate >= 0.255`) y trae un `expected_xga` inflado de partidos ante potencias, ¿se contuvo `shrunk_lambda` y se evitó una conversión irreal `goals / SOT > 0.42` que infle `Cat 05 Over` o `Cat 04 Sí`?
- ¿Hay bajas o rotaciones por calendario 21d, o un jugador `DM`/`CB`/`FB` (`share <= 0.14`, `0.90x` SOT) o `#9` aislado sin penal verificado (`poacher_isolation_risk`) inflado en `17`/`24`?

## Ronda 2: Frontera de Neutralización en 5 Carriles (`prevented`), `3_CBS_OUT` y Doble Compuerta `Cat 25`
- ¿Qué ajuste del DT rival en los **5 carriles** neutraliza este mecanismo, o qué crisis defensiva (`DEF_CRISIS`/`3_CBS_OUT`/`BLOWOUT` -> **`inst_08`**) rompe el bloque bajo, eleva los SOT limpios centrales y atenúa los desvíos a córner (`0.88x`/`0.94x`)? Desafía todo `Cat 07/08 Over` si `Stress ≈ P` o si carece de respaldo no huérfano (`orphan == False`).
- **Test de Doble Compuerta en Arqueros (`Cat 25`):** Verifica `own_ppda`/`own_possession_share`/`own_field_tilt` frente a `rival_effective_shots`, `rival_field_tilt`, `rival_expected_sot`, `rival_block_rate`, `gk_idle_dominant_trap` y `gk_low_block_wall_trap`. Rechaza tanto al portero ocioso del favorito dominante (`line >= 1.5` con rival en `<=12.2` remates, `<=0.44` tilt o `<=3.60` SOT) como las líneas elevadas `line >= 2.5` detrás de un muro de bloqueo (`rival_block_rate >= 0.27`, pues Opta excluye bloqueados de SOT y Atajadas).
- ¿El duelo individual en ese carril favorece realmente al atacante frente a su marcador directo hoy?

## Ronda 3: Frontera de los 5 Guiones al Descanso (`inst_09`/`inst_10`), Diversidad de 3 Familias, Sheaf y Colinealidad
- Audita **`script_distribution`**: ¿sobrevive el pick bajo los 5 regímenes (`0_0_DEADLOCK_SIEGE`, `BALANCED_1_1_FRICTION`, `HIGH_EVENT_DRAW_TRANSITION`, `EARLY_BREAKTHROUGH_OPEN`, **`BLOWOUT_MERCY_THROTTLE`** `inst_10` con `diff_1 >= 3` -> `0.76x` remates / `1.14x` SOT y rotación temprana `60-70'` de extremos)? ¿La línea de tarjetas soporta la sobredispersión Gamma-Poisson **`inst_09_referee_card_dispersion`** (`k=4.5`) y la media histórica de carrera arbitral frente a muestras cortas (`n<=6`)?
- **Test de Diversidad Ortogonal Top 3:** Si califican `>= 3` familias canónicas distintas, verifica que los 3 picks pertenezcan a **3 familias estadísticas diferentes** (veta duplicados `Cat 07 + Cat 08` Córners o `Cat 09 + Cat 10` Tarjetas).
- Verifica ausencia de **`CROSS_DIRECTION_SHEAF_CONFLICT`** (`frust < 0.40`), `lift <= 1.35`, `|phi| <= 0.42` intra-familia y `|phi| <= 0.45` universal (`P(B|A) <= 1.0` incl. AH `.25/.75`), `BT_CR < 0.10`, ausencia de divergencia injustificada (`inst_11`) y dependencia `P(A ∧ B)` en `selector_k.py`.
