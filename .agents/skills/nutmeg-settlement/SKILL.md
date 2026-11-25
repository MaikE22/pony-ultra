---
name: nutmeg-settlement
description: >-
  Armonización de definiciones estadísticas Opta/Betano y reglas de liquidación FT_90 (basada en withqwerty/nutmeg).
  Separa Remates Totales (incluye bloqueados) de SOT (excluye bloqueados), Goles Totales Cat 05, Hándicap Asiático Cat 06, identidad de Atajadas y regla DNP.
---

# Nutmeg Provider Settlement & Harmonization (`withqwerty/nutmeg`)

## Reglas Oficiales de Liquidación (`NUTMEG_SETTLEMENT_DICTIONARY` en `catalog_40.py`)
1. **Goles Totales (`05` — `FT90_GOALS_OU`), DNB (`03` — `FT90_DNB_PUSH`) y Hándicap Asiático (`06` — `FT90_ASIAN_5STATE`):**
   - `Cat 05` (`goles_mas_menos`): liquida **exclusivamente sobre la suma total de goles de ambos equipos (`goals_h + goals_a`, `target: "total"`)** en `FT_90` (autogoles incluidos, prórroga excluida). **Prohibido** clasificar mercados de "Goles de Equipo (`home`/`away`)" dentro de `Cat 05`.
   - `Cat 03` (`dnb`): empate en `FT_90` produce `PUSH / VOID` (`target` y `direction` explícitos `home` o `away`).
   - `Cat 06` (`handicap`): Hándicap Asiático exacto de 5 estados (`FULL_WIN`, `HALF_WIN`, `PUSH`, `HALF_LOSS`, `FULL_LOSS`) con líneas en cuartos exactos (`.0`, `.25`, `.5`, `.75`) y lado de equipo explícito (`home`/`away`; prohibido Hándicap Europeo 3-way).
2. **Remates Totales (`11` a `17` — `OPTA_SHOTS_INCLUDES_BLOCKED`):**
   - **SÍ incluye** disparos bloqueados por defensores y remates al poste/travesaño (excluye autogoles).
   - Ante rivales con bloque bajo o centrales de alto bloqueo frontal (`opponent_block_rate >= 0.26`), los remates bloqueados suman íntegros en `11`–`17` y alimentan desvíos a córner (`07`–`08`, donde solo cuentan córners efectivamente ejecutados antes del pitazo `OPTA_CORNERS_TAKEN`).
3. **Tiros a Puerta / SOT (`18` a `24` — `OPTA_SOT_EXCLUDES_BLOCKED_POST`):**
   - **NO incluye** disparos bloqueados por defensores ni tiros al poste/travesaño que no terminan en gol.
   - Solo cuenta goles o disparos limpios que habrían entrado de no ser por atajada del arquero o despeje de último hombre sobre la línea.
4. **Atajadas de Arquero (`25` — `OPTA_GK_SAVES_VS_SOT`):**
   - Identidad contable estricta en cada simulación: $\text{Saves}_{\text{GK A}} = \max(0, \text{SOT}_{\text{Equipo B}} - \text{Goles}_{\text{Equipo B}}) \le \text{SOT}_{\text{Equipo B}}$.
   - Como $\text{SOT}$ excluye disparos bloqueados, cuando la defensa de `GK A` presenta alto bloqueo frontal (`rival_block_rate >= 0.27`), los remates desviados por centrales van a `11–17`/`07–08` y **no** cuentan como atajadas (`gk_low_block_wall_trap` en `line >= 2.5`).
5. **Tarjetas (`09`–`10`), Faltas (`26`–`28`), Entradas (`35`–`37`) y Pases (`38`–`40`):**
   - Tarjetas (`BETANO_CARDS_PITCH_PLAYERS`): excluye cuerpo técnico y suplentes que no ingresan al campo.
   - Faltas (`OPTA_FOULS_CONCEDED`): solo faltas sancionadas por el árbitro en `FT_90` (fueras de juego excluidos).
   - Entradas (`OPTA_TACKLES_ATTEMPTED_WON_CHECK`): entradas totales desconectando al portador, sin mezclar intercepciones pasivas. Pases (`OPTA_PASSES_ATTEMPTED`): pases totales intentados excluyendo saques de banda, meta y esquina.
6. **Regla DNP en Props Individuales (`17`, `24`, `25`):**
   - Exigir siempre `"dnp_rule_verified": true`, `"player_name"` canónico y titularidad acorde al régimen temporal (`starter_confirmed` + `status`).
