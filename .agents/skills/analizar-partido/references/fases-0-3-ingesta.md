# Referencia Hoja 1: Fases 0 a 3 (Identidad, Temporal-Core, Betano 40 + Nutmeg, XI y Fuentes)

1. **Fase 0 (`0_fixture.json` + `Evanyuan-builder/temporal-core`):**
   - Confirmar identidad exacta de los dos clubes (evitar filiales, amistosos o categorías femeninas/juveniles salvo que el usuario lo pida).
   - Fijar `as_of_utc` inmutable y `kickoff_utc` para que `compute_temporal_context` determine el régimen temporal (`OFFICIAL_XI_WINDOW`, `MATCHDAY_24H`, `EARLY_LOOKAHEAD_48H_PLUS`, `STANDARD_PRE_MATCH`, `POST_KICKOFF_AUDIT`) y el piso de `xi_uncertainty`.
2. **Fase 1 (`1_market_inventory_40.json` + Diccionario `withqwerty/nutmeg`):**
   - Inventariar las 40 categorías canónicas (`01` a `40`) en `FT_90`.
   - Cuotas solo como `odds_identification_only`.
   - Armonización `Nutmeg` (`Instinct 06`): Remates totales (`11`–`17`) **incluyen** tiros bloqueados y postes; Tiros al arco (`18`–`24`) **excluyen** bloqueados y postes; Atajadas (`25`) se asignan al portero titular específico.
3. **Fase 2 (XI y Disponibilidad):**
   - Clasificar a los 22 jugadores proyectados y suplentes clave en `CONFIRMED_STARTER`, `PROJECTED_STARTER`, `DOUBTFUL`, `UNAVAILABLE`.
4. **Fase 3 (Cobertura de Datos, Históricos e Iteración `Deep-Dive`):**
   - Ventana de 21 días en todas las competiciones (Liga + Copa + Continental).
   - Filtrar métricas por el periodo del entrenador actual (`Instinct 03`).
   - Si tras consolidar subagentes falta un dato crítico verificable, lanzar máximo 1 búsqueda focalizada de brecha (`kimsb2429/deep-dive-skill`).
