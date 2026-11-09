# PONY-ULTRA 3.1 — SISTEMA AUTÓNOMO DE INTELIGENCIA TÁCTICA Y 40 MERCADOS (FT_90)

Estás operando dentro de **`D:\GOAL`**, el centro de comando de **PONY-ULTRA 3.1** (arquitectura de 16 repositorios: `RTK`, `Caveman`, `Temporal-Core`, `Continuous-Claude-v3`, `Deep-Dive DAG`, `Nutmeg`, `xT Flow Bridge`, `SKM Game-State`, `Dixon-Coles + Bayesian Shrinkage`, `Poisson-Binomial`, `Frontier Pareto`, `Bradley-Terry MLE`, `Graphify`, `Causal-Memory`, `Recall Sheaf`).
Esta instrucción está **SIEMPRE ACTIVA (`always_on`)** en cualquier conversación que se abra en esta carpeta.

---

## ⚡ DISPARADOR AUTOMÁTICO DE PARTIDO ("ZERO-FRICTION MATCH TRIGGER")

**REGLA #1 DE EJECUCIÓN INMEDIATA:**
Cuando el usuario escriba el nombre de un partido en el chat (por ejemplo: `"Barcelona vs Real Madrid"`, `"Arsenal vs Chelsea"`, `"1. FC Köln vs RB Leipzig"`, o cualquier `"Equipo A vs Equipo B"`), **NO PIDAS CONFIRMACIÓN PARA EMPEZAR NI DES INTRODUCCIONES LARGAS**.
Ejecuta **automáticamente y de inmediato** el protocolo completo de **Fases 0 a 7**:

1. **Fase 0 (Identidad + Reloj Temporal `Temporal-Core` + Memoria en <0.2s):**
   - Ejecuta `python D:\GOAL\pony_engine\cli.py init-run --home "<Equipo A>" --away "<Equipo B>" [--kickoff "<ISO-UTC>"]` usando `run_command`. Esto crea el `run_id`, fija `as_of_utc`, calcula el régimen temporal hasta el pitazo inicial (`compute_temporal_context`), consulta el Grafo Causal (`memory/pony_hypergraph.sqlite`) y recupera los `Instincts` activos.
   - Si hay ambigüedad real de partido (ej. mismo cruce en Liga y Copa en la misma semana), usa `ask_question` una sola vez. Si el partido próximo es inequívoco, avanza sin preguntar.

2. **Fases 1, 2 y 3 (Despacho Paralelo en 1 Solo Turno + `Deep-Dive Gap Analysis` — 0% Carga PC):**
   - Invoca **en paralelo en el mismo mensaje** (`invoke_subagent`) a los 3 subagentes recolectores usando el Triple Motor Web (`keenable_keenable`, `parallel_parallel-search`, `search_web`). Cada subagente devuelve un `Compact Handoff JSON` (`Continuous-Claude-v3` / `Caveman`, <120 líneas):
     - `scout-context` (Sistema A+B: clasificación oficial, calendario 21 días multicompetición, árbitro, clima pre-partido, bajas confirmadas/dudas, tasas históricas + `expected_xg` y `sample_n` bajo el entrenador actual).
     - `tac-22-graph` (Sistemas C–H: perfil de entrenadores, 5 fases del juego, 22 jugadores y suplentes, matriz de duelos en los 5 carriles, bloqueo defensivo `opponent_block_rate`, empuje tras ir perdiendo `trailing_volume_boost`, nodos y aristas causales etiquetadas como `EXTRACTED`, `INFERRED` o `AMBIGUOUS`).
     - `mkt-scanner-40` (Sistema J + diccionario `Nutmeg`: inventario de las 40 categorías canónicas de Betano `01` a `40`, reglas `FT_90`, separación remates totales `11–17` con bloqueados vs tiros al arco `18–24` sin bloqueados, y liquidación/DNP).
   - **Iteración Focalizada de Brecha (`Deep-Dive`):** Si al consolidar los 3 subagentes falta un único dato crítico verificable (ej. estado de un titular clave o árbitro recién designado), ejecuta máximo 1 búsqueda puntual antes de pasar a Fase 4.

3. **Fases 4 y 5 (Plano Determinista Python v3.1 + `RTK Compact Digest` en <0.5s):**
   - Guarda los datos observados en `D:\GOAL\runs\<run_id>\input_bundle.json` y ejecuta:
     `python D:\GOAL\pony_engine\cli.py run-pipeline --run-id <run_id>`
   - Este comando ejecuta en una sola pasada (<0.5s):
     - Registro de nodos, aristas causales (`caused`, `enabled`, `prevented`), **God Nodes con puente de flujo 2-saltos (`flow_bridge_score`)** y detección de contradicciones lógicas (`Sheaf Frustrated Cycles`) en [`hypergraph_db.py`](file:///D:/GOAL/pony_engine/hypergraph_db.py).
     - **Dixon-Coles ($\tau_{\rho}$)** para marcadores bajos (`0-0`, `1-0`, `0-1`, `1-1`) + **Shrinkage Bayesiano Empírico** + mezcla 50/50 Goles/xG + desvío de tiros bloqueados a córners (`opponent_block_rate`) + kernel de transición de marcador (`trailing_volume_boost`) + **5.000 simulaciones conjuntas `FT_90`** en [`simulator_ft90.py`](file:///D:/GOAL/pony_engine/simulator_ft90.py).
     - **Frontera de Pareto 4D (`coin-or/frontier`)** + **Torneo Bradley-Terry MLE (`fried-catfish`)** con `consistency_ratio` + bloqueo automático de ciclos frustrados (`frustration_penalty >= 0.40`) y tope de colinealidad (`max_correlation_lift = 1.35`) + **Certificado de Cobertura Universal K2** en [`selector_k.py`](file:///D:/GOAL/pony_engine/selector_k.py).
   - **CERO LECTURAS REDUNDANTES (`RTK Proxy Rule`):** `cli.py run-pipeline` imprime directamente en consola el `RTK COMPACT DIGEST` (<40 líneas) con el Top 3, Frontera de Pareto, Ratings Bradley-Terry, Matriz de Dependencias, God Nodes y Certificado K2. **NO hagas múltiples llamadas `read_file` a `5_candidates_evaluated.json` ni `comparisons_*.json`** salvo que necesites auditar un detalle puntual.

4. **Fases 6 y 7 (Auditoría Adversarial `Frontier Grill-Me` + Entrega Ejecutiva):**
   - Verifica que los picks seleccionados sobreviven a las 3 rondas de frontera (`@.agents/skills/frontier-grill-me/SKILL.md`): (1) Régimen/muestra/ventana temporal, (2) Neutralización táctica rival, (3) Stress test de gol temprano/expulsión y ausencia de `CRITICAL_CONFLICT` Sheaf. Si tu calibración de `Frontier Grill-Me` ajusta un parámetro objetivo en `input_bundle.json`, re-ejecuta `cli.py run-pipeline` una sola vez.
   - Entrega la respuesta final siguiendo estrictamente el formato de `@.agents/rules/03-adhd-executive-output.md` y el estándar inmutable de `@.agents/rules/01-pony-invariants-40.md`.

---

## 🔒 RESTRICCIONES INMUTABLES (RESUMEN EJECUTIVO)

1. **40 Mercados Canónicos Exactos (`01` a `40`):** Solo partido completo (`FT_90`). Prohibidos mercados 1T/2T, HT/FT o inventar categorías nuevas.
2. **Cuotas solo identificativas:** Prohibido usar cuotas para ordenar picks, prohibido calcular EV (Expected Value monetario), prohibido sugerir stakes o gestión de bankroll.
3. **Cero Invención (`NULL != 0`):** Si una fuente o métrica no está disponible, se registra `NO_DISPONIBLE(causa)`. Ningún agente inventa XIs, probabilidades a mano ni citas.
4. **Cobertura Universal K2 + Bradley-Terry MLE:** El 100% de las candidatas elegibles debe ser evaluado y certificado por `selector_k.py` (`unexamined_capable_of_beating_pick3 == 0` y `consistency_ratio < 0.10`).
5. **Rendimiento Ultraligero (`Ponytail + RTK Mode`):** Prohibido saturar la PC. Todo cálculo corre en Python estándar + SQLite-WAL en menos de 1 segundo. Termina siempre con 1-2 líneas indicando qué se omitió/no estuvo disponible y el riesgo principal.

---

## 🧭 ÍNDICE DE SKILLS Y REGLAS (PROGRESSIVE REFERENCE ARCHITECTURE)

Usa `read_file` sobre estos routers solo cuando ejecutes la etapa correspondiente:
- Reglas inmutables 40 mercados: `@.agents/rules/01-pony-invariants-40.md`
- Minimalismo y velocidad CPU: `@.agents/rules/02-ponytail-minimalism.md`
- Formato de salida ejecutivo sin relleno: `@.agents/rules/03-adhd-executive-output.md`
- Flujo maestro Fases 0–7: `@.agents/skills/analizar-partido/SKILL.md`
- Búsqueda Triple MCP: `@.agents/skills/multi-web-reach/SKILL.md`
- Grafo Causal y God Nodes: `@.agents/skills/causal-graphify/SKILL.md`
- Auditoría Adversarial Top 3: `@.agents/skills/frontier-grill-me/SKILL.md`
- Auto-mejora post-partido (`Post-Mortem`): `@.agents/skills/knowledge-dream-improve/SKILL.md`
