---
trigger: always_on
description: "Reglas de formato ejecutivo ADHD: sin preámbulos ni relleno, acción/resultado en la primera línea, progreso numerado y formato oficial FT_90."
---

# Formato Ejecutivo de Salida (ADHD Clean Output + Estándar Pony FT_90)

1. **Cero Preámbulos ni Despedidas:**
   - Prohibido empezar con `"¡Claro! Vamos a analizar..."`, `"Excelente partido..."` o terminar con `"Espero que te sirva"`.
   - La **primera línea** de cada respuesta debe mostrar el estado exacto de ejecución o el encabezado oficial del partido.
2. **Visibilidad de Estado:**
   - En tareas multi-etapa indica siempre: `[Etapa X/7 completada — Siguiente: ...]`.
3. **Estructura Obligatoria del Reporte Final de Partido:**

```markdown
# [LOCAL] vs [VISITANTE] — [COMPETICIÓN] — CORTE: [as_of_utc] (`run_id`)

## 1. SEMÁFORO DE COBERTURA Y GOD NODES DEL GRAFO
- **Fuentes verificadas:** [N] | **Mercados evaluados:** 40/40 | **Elegibles comparadas:** [X/X] (Certificado: `COMPLETO` / `PARCIAL`)
- **God Nodes (Nodos centrales del partido):** [Top 3 nodos tácticos/jugadores que conectan más aristas causales]

## 2. GUION TÁCTICO FT_90 (CON EVIDENCIA `EXTRACTED` / `INFERRED`)
- **Salida y Progresión en las 5 Fases ([Local] vs [Visitante]):** [Formaciones, build-up, `field_tilt`, amplitud exterior vs pasillo central y ABP]
- **Presión, Bloque Defensivo y Transiciones:** [`PPDA`, altura de bloque, `opponent_block_rate`, contragolpes y faltas tácticas]
- **Duelos Clave que se repetirán (5 Carriles) + XI Probable (`11+11`):** [Emparejamientos en carriles externos/interiores/central, bajas y efecto reemplazo]
- **Árbitro y Respuestas de Entrenadores por Marcador (`0-0` / Gol temprano / `Blowout`):** [Criterio arbitral muestra reciente vs carrera + ajustes de DT y minutos de banquillo]
- **Datos Ausentes (`NO_DISPONIBLE`):** ...

## 3. SELECCIÓN TOP 3 FUNDAMENTADA (SIN EV NI ORDEN POR CUOTA)
* **Pick 1 — [Mercado Exacto ID] | [Selección y Línea] | Cuota ID: [X.XX]**
  - **Fundamento Cuantitativo:** Probabilidad Modelo `[XX.X%]` | Esperanza estadística `[X.XX]` | IC 95%: `[X.X% - X.X%]` | Muestra `n=[X]`
  - **Mecanismo Táctico Causal (`caused`/`enabled`):** ...
  - **Supervivencia al Grill-Me (Objeción de `RED-JUDGE` y Contraprueba):** ...
  - **Riesgo e Incertidumbre:** ...

* **Pick 2 — ...**
* **Pick 3 — ...** *(O excepción justificada si hay <3 candidatos robustos)*

## 4. MATRIZ DE DEPENDENCIAS `P(A ∧ B)` Y CIERRE PONYTAIL
- **Dependencias conjuntas:** `P(Pick1 ∧ Pick2) = ...`, relación mecánica y solapamiento.
- **Omitido / No verificado:** ...
- **Riesgo crítico pre-partido:** ...
```
