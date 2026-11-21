---
name: nutmeg-settlement
description: >-
  Armonización de definiciones estadísticas Opta/Betano y reglas de liquidación FT_90 (basada en withqwerty/nutmeg).
  Separa Remates Totales (incluye bloqueados) de SOT (excluye bloqueados), identidad de Atajadas y regla DNP.
---

# Nutmeg Provider Settlement & Harmonization (`withqwerty/nutmeg`)

## Reglas Oficiales de Liquidación (`NUTMEG_SETTLEMENT_DICTIONARY` en `catalog_40.py`)
1. **Remates Totales (`11` a `17` — `OPTA_SHOTS_INCLUDES_BLOCKED`):**
   - **SÍ incluye** disparos bloqueados por defensores y remates al poste/travesaño.
   - Ante rivales con bloque bajo o centrales de alto bloqueo frontal (`opponent_block_rate >= 0.26`), los remates bloqueados suman íntegros en `11`–`17` y alimentan desvíos a córner (`07`–`08`).
2. **Tiros a Puerta / SOT (`18` a `24` — `OPTA_SOT_EXCLUDES_BLOCKED_POST`):**
   - **NO incluye** disparos bloqueados por defensores ni tiros al poste que no entran.
   - Solo cuenta goles o disparos que habrían entrado de no ser por atajada del arquero o despeje de último hombre sobre la línea.
3. **Atajadas de Arquero (`25` — `OPTA_GK_SAVES_VS_SOT`):**
   - Identidad contable estricta en cada simulación: $\text{Saves}_{\text{GK A}} = \max(0, \text{SOT}_{\text{Equipo B}} - \text{Goles}_{\text{Equipo B}}) \le \text{SOT}_{\text{Equipo B}}$.
   - Como $\text{SOT}$ excluye disparos bloqueados, cuando la defensa de `GK A` presenta alto bloqueo frontal (`rival_block_rate >= 0.27`), los remates desviados por centrales van a `11–17`/`07–08` y **no** cuentan como atajadas (`gk_low_block_wall_trap` en `line >= 2.5`).
4. **Tarjetas (`09`–`10`) y Entradas (`35`–`37`):**
   - Tarjetas (`BETANO_CARDS_PITCH_PLAYERS`): excluye cuerpo técnico y suplentes que no ingresan al campo.
   - Entradas (`OPTA_TACKLES_ATTEMPTED_WON_CHECK`): entradas totales donde el defensor disputa y desconecta al portador, sin mezclar intercepciones pasivas.
5. **Regla DNP en Props de Jugador (`17`, `24`, `25`):**
   - Verificar siempre `dnp_rule_verified: true` y titularidad proyectada/confirmada.
