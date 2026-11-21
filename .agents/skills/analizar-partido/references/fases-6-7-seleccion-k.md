# Referencia Hoja 3: Fases 6 y 7 (Pareto 4D, Bradley-Terry MLE, Certificado K2 y Reporte Final)

1. **Lectura Directa del `RTK Compact Digest` (`7_rtk_compact_digest.txt`):**
   - `cli.py run-pipeline` (y `pony_run_pipeline` MCP) imprimen las tablas clave en `<40` líneas (`SCRIPTS:`, `GOD NODES`, `SHEAF CONTRADICTIONS`, `PARETO FRONTIER & BRADLEY-TERRY TOP 8`, `SELECTED TOP 3`, `DEPENDENCIES`). No abras JSON extensos salvo para auditar una anomalía específica.

2. **Verificación del Certificado K2 + Torneo Bradley-Terry (`7_master_receipt.json`):**
   - `total_elegibles == evaluadas_universalmente` y `unexamined_capable_of_beating_pick3 == 0`.
   - `bradley_terry_consistency_ratio < 0.10` (`unresolved == 0`) y `pareto_frontier_count >= 1`.
   - Confirmar `0` huérfanos en el Top 3 (`graph_orphan == False`) y `universal_robustness_score >= 0.52`.

3. **Auditoría de Trampas Tácticas, Asimetría `Cat 25` y Diversidad Ortogonal:**
   - **`LOW_BLOCK_COUNTER_TRAP`:** Si está activa, auditar que ningún pick de `Cat 05 Over` o `Cat 04 Sí` dependa de `expected_xga` extremo inflado ni de `p_goal_given_sot > 0.42`.
   - **`HIGH_PRESS_BUILDUP_TRAP` & `DEF_CRISIS` (`3_CBS_OUT`):** Verificar que ante bajas múltiples de centrales los córners reflejen la atenuación hacia pasillo central (`0.88x`/`0.94x`) y muestren caída coherente en `Stress` (`Stress < P`).
   - **Doble Compuerta `Cat 25` (`atajadas_arquero`):** Aprobar en `line >= 1.5` solo si el arquero elegido enfrenta volumen limpio real sin activar `gk_idle_dominant_trap` (favorito dominante `PPDA <= 10.5` / `possession >= 0.58` / `field_tilt >= 0.58` ante rival suprimido `<=12.2` tiros, `<=0.44` tilt o `<3.60` SOT) ni `gk_low_block_wall_trap` (`line >= 2.5` con `rival_block_rate >= 0.27`, donde los tiros bloqueados por centrales son excluidos de SOT/Atajadas por Opta).
   - **Diversidad de 3 Familias Canónicas:** Cuando `>= 3` familias califican sobre umbral, confirmar que Pick 1, Pick 2 y Pick 3 provienen de **3 familias estadísticas distintas** (prohibida concentración dual `Cat 07 + Cat 08` o `Cat 09 + Cat 10`).

4. **Revisión de `sheaf_contradictions`, `dependency_matrix` y Render Ejecutivo (`03-adhd-executive-output.md`):**
   - Todo candidato con `frustration_penalty >= 0.40` (`CROSS_DIRECTION_SHEAF_CONFLICT` / `CRITICAL_CONFLICT`) queda vetado y se reporta como trampa neutralizada.
   - Confirmar `P(A)`, `P(B)`, `P(A ∧ B)`, `P(B | A) <= 1.0`, `correlation_lift <= 1.35`, `|phi| <= 0.42` intra-familia y `|phi| <= 0.45` universal.
   - Entregar en exactamente las 4 secciones de `03-adhd-executive-output.md` con línea de estado inicial, evidencia `EXTRACTED`/`INFERRED`, supervivencias del Grill-Me, ausencia de EV/stake y cierre Ponytail obligatorio de 2 líneas (`Omitido / No verificado` y `Riesgo crítico`).
