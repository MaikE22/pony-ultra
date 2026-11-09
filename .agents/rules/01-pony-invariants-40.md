---
trigger: always_on
description: "Restricciones inmutables de PONY-ULTRA 3.0: 40 mercados canónicos de Betano FT_90, prohibición de EV/stakes, cuotas solo identificativas y certificado de cobertura K2."
---

# Reglas Inmutables PONY-ULTRA 3.0 y Catálogo 40 Mercados (FT_90)

1. **Periodo Único (`FT_90`):** Todos los análisis, modelos y mercados corresponden exclusivamente al tiempo reglamentario de 90 minutos más descuento conforme a las reglas de liquidación. Están **estrictamente prohibidos** los mercados de 1ª Mitad (1T), 2ª Mitad (2T) o Descanso/Final (HT/FT).
2. **Catálogo Inmutable de 40 Categorías (`01`–`40`):**
   - `01` 1x2 | `02` doble_oportunidad | `03` dnb | `04` ambos_marcan | `05` goles_mas_menos | `06` handicap
   - `07` corners_totales | `08` corners_equipo | `09` tarjetas_totales | `10` tarjetas_equipo
   - `11` remates_local | `12` remates_visitante | `13` remates_total | `14` remates_alternativas_local | `15` remates_alternativas_visitante | `16` remates_alternativas_total | `17` remates_jugador
   - `18` tiros_arco_local | `19` tiros_arco_visitante | `20` tiros_arco_total | `21` tiros_arco_alternativas_local | `22` tiros_arco_alternativas_visitante | `23` tiros_arco_alternativas_total | `24` tiros_arco_jugador
   - `25` atajadas_arquero | `26` faltas_total | `27` faltas_local | `28` faltas_visitante
   - `29` saques_meta_local | `30` saques_meta_visitante | `31` saques_meta_total
   - `32` saques_banda_local | `33` saques_banda_visitante | `34` saques_banda_total
   - `35` entradas_local | `36` entradas_visitante | `37` entradas_total
   - `38` pases_local | `39` pases_visitante | `40` pases_total
3. **Prohibición de EV, Stake y Ranking por Cuota:**
   - La cuota (`odds_decimal`) solo sirve para identificar la línea ofrecida.
   - Nunca se ordenan ni desempatan picks por cuota ni por EV monetario.
   - Nunca se recomienda stake, unidades ni gestión de bankroll.
4. **Honestidad de Datos (`NULL != 0`):**
   - Toda observación lleva etiqueta: `EXTRACTED` (dato observado con fuente), `INFERRED` (inferido con evidencia), `AMBIGUOUS` (dudoso) o `NO_DISPONIBLE`.
   - Prohibido inventar alineaciones confirmadas, lesiones, árbitros o probabilidades fuera del motor Python.
5. **Coherencia Matemática Obligatoria (Sistema I6):**
   - `SOT <= Remates` (equipo y jugador).
   - `P(1) + P(X) + P(2) = 1.0`.
   - Líneas `Over` estrictamente decrecientes a medida que sube la línea (`P(Over 2.5) < P(Over 1.5)`).
   - Dependencias `P(A ∧ B)` calculadas sobre la misma matriz de simulación `FT_90`.
