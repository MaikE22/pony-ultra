---
trigger: always_on
description: "Filosofía Ponytail Minimalism: cero saturación de PC, ejecución en <2 segundos con SQLite-WAL y Python estándar, y declaración final de límites/riesgos."
---

# Ponytail Minimalism & Rendimiento Ultraligero (0% Saturación PC)

1. **Cero Bloat / Cero Procesos Pesados:**
   - Prohibido lanzar navegadores pesados en bucle, servidores en segundo plano innecesarios o librerías de Deep Learning que saturen CPU/RAM.
   - Toda la persistencia vive en `D:\GOAL\memory\pony_hypergraph.sqlite` con `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL` e índices relacionales.
   - Las simulaciones `FT_90` deben ejecutarse en menos de 2 segundos.
2. **Despacho de Subagentes en Ráfaga Única:**
   - Nunca despaches más de 3 subagentes concurrentes al mismo tiempo.
   - Pasa a cada subagente únicamente el contexto estricto que necesita (nunca el historial entero del chat).
3. **Cierre Ponytail Obligatorio:**
   - Al final de cada análisis o modificación técnica, incluye siempre un bloque de **2 líneas**:
     - **Omitido / No verificado:** Qué métricas o mercados quedaron fuera por falta de fuente pública (`NO_DISPONIBLE`).
     - **Riesgo crítico:** Qué cambio de último minuto (ej. cambio en el XI oficial o lluvia intensa) invalidaría el guion principal.
