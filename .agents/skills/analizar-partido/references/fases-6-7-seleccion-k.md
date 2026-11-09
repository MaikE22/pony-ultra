# Referencia Hoja 3: Fases 6 y 7 (Pareto 4D, Bradley-Terry MLE, Certificado K2 y Reporte Final)

1. **Lectura Directa del `RTK Compact Digest` (`7_rtk_compact_digest.txt`):**
   - `cli.py run-pipeline` imprime en consola todas las tablas necesarias en <40 líneas. No abras `5_candidates_evaluated.json` ni `comparisons_*.json` por tramos salvo que necesites auditar una discrepancia puntual.
2. **Verificación del Certificado K2 + Torneo Bradley-Terry (`7_master_receipt.json`):**
   - `total_elegibles == evaluadas_universalmente`.
   - `unexamined_capable_of_beating_pick3 == 0`.
   - `bradley_terry_consistency_ratio < 0.10` (transitividad verificada por MLE en la frontera de candidatos).
   - `pareto_frontier_count >= 1` (screening 4D sin dominancia).
3. **Revisión de `sheaf_contradictions`:**
   - Cualquier candidata con `frustration_penalty >= 0.40` (`CRITICAL_CONFLICT`) es bloqueada automáticamente del Top 3 por `selector_k.py` y se documenta como trampa detectada en la Sección 1 y Sección 5 del informe.
4. **Verificación de `dependency_matrix` y Colinealidad:**
   - Reportar `P(A)`, `P(B)`, `P(A ∧ B)`, `P(B | A)` y `correlation_lift` para cada par dentro del Top 3 (`max_correlation_lift <= 1.35`).
