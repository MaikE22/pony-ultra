---
name: causal-graphify
description: >-
  Convierte los hallazgos tácticos y estadísticos del partido en un Grafo Causal dentro de
  pony_hypergraph.sqlite (inspirado en Graphify, Causal-Memory y Recall).
---

# Causal-Graphify (God Nodes + Aristas Causales + Detección de Contradicciones)

Cada hecho táctico o estadístico debe registrarse en el `input_bundle.json` como **Nodos** y **Aristas Causales**:

## 1. Etiquetas Epistémicas Obligatorias (`Graphify`)
- `EXTRACTED`: Dato observado directamente en fuente verificada (ej. media de 14.8 tiros en 12 partidos con el DT actual).
- `INFERRED`: Inferencia táctica respaldada por datos (ej. lateral profundo contra extremo que no repliega genera superioridad 2v1 en carril externo).
- `AMBIGUOUS`: Duda explícita (ej. titularidad en duda de un mediocentro clave).

## 2. Tipos de Nodo y Semántica Exacta Reconocida (`node_type` + Trampas Tácticas)
Usa exactamente estos tipos y palabras clave para que `_detect_tactical_traps` y `apply_causal_graph_to_params` modularicen `TeamParams` y `selector_k.py` sin falsos positivos:
- `TACTICAL_MECHANISM` / `TACTICAL_DUEL` / `tactic`: emparejamientos en 5 carriles, bloqueos defensivos (`SHOT_BLOCK`, `LOW_BLOCK`), embudos exteriores (`WIDE_FUNNEL`, identificando al dueño para no sesgar al rival), presión alta (`PPDA`, `HIGH_PRESS`, `GEGENPRESS`) y transiciones verticales (`COUNTER`, `DIRECT`).
- `CONTEXT_RISK`: fatiga asimétrica, bajas defensivas (`DEF_CRISIS`, `3_CBS_OUT`, `DEFENSIVE_COLLAPSE`, `BLOWOUT`) con el dueño explícito para activar `inst_08` (ruptura de bloque, mayor SOT central y atenuación de córners `0.88x/0.94x`, salvo cuando el mismo equipo sostiene un `LOW_BLOCK` activo sin `3_CBS_OUT`), o fragilidad visitante. Nota: si existe descanso simétrico (`SIMETRIC`/`3d ambos`), etiquétalo explícitamente para evitar penalización doble.
- `CONTEXT_REFEREE` / `REFEREE`: árbitro confirmado; incluir tasa reciente (`n=...`) y **tasa de carrera (`carrera X.XX amarillas/p`)** más faltas/p en nodo `N_CTX_REF_*`.
- `CONTEXT_ENVIRONMENTAL`: altitud (`>=2000 msnm`) o calor extremo (`>=28 C`, indicando grados exactos en `C`).
- `COACH`, `PLAYER`, `MARKET`: entrenador actual, perfiles clave (con `role`, `penalty_taker`/`fk_taker`, y nodo `N_PLAYER_*` separado para portero local y visitante en `cat_25`) y `selection_key` (`mkt_*` o `cat_XX`). Si no existen `sources`/`observations` manuales, `load_graph_bundle` y `cli.py` sintetizan `source_registry` y cosechan métricas numéricas desde `TeamParams`.

## 3. Tipos de Relación Causal (`Causal-Memory`), Trampas Tácticas y Coherencia Sheaf
- `caused`: Mecanismo directo que produce la estadística.
- `enabled`: Condición táctica o de contexto que facilita el desenlace.
- `prevented`: Mecanismo defensivo o de control que **inhibe** la estadística (fundamental para mercados `Under` y para frenar trampas como `cat_05_over` ante `LOW_BLOCK`, `cat_07_over` tras ruptura central `3_CBS_OUT`, o `cat_25_over` sobre el arquero del favorito dominante bajo `HIGH_PRESS_BUILDUP_TRAP`).
- `contradicts`: Evidencia contraria directa (activa `Sheaf Contradictions` en `hypergraph_db.py`). Además, **`detect_sheaf_contradictions`** en `hypergraph_db.py` emite automáticamente **`CROSS_DIRECTION_SHEAF_CONFLICT`** con `frustration_score >= 0.42` cuando el pool contiene ofertas en direcciones incompatibles (`1`/`1X`/`Home AH` vs `2`/`X2`/`Away AH`, `04` `yes` vs `no`, o `Over` vs `Under` solapados), mientras `selector_k.py` veta candidatos con `frustration_penalty >= 0.40`.
- **Trampas Tácticas Enlazadas (`_detect_tactical_traps` -> `selector_k.py`):**
  - `STERILE_POSSESSION_TRAP`: posesión alta/estéril ante `LOW_BLOCK`/`SHOT_BLOCK` -> penaliza `Cat 05`/SOT Over, favorece volumen de tiros/córners.
  - `LOW_BLOCK_COUNTER_TRAP`: línea alta/asedio + `LOW_BLOCK` rival + transición directa -> penaliza `Cat 05 Over` / `Cat 04 Sí`, favorece `1X`/`DNB 1`, `Cat 05 Under` y volumen local.
  - `HIGH_PRESS_BUILDUP_TRAP`: `PPDA`/`HIGH_PRESS` + posesión dominante -> favorece mercados de presión/tiros/SOT del dominante y penaliza córners excesivos cuando además existe `DEF_CRISIS` (`3_CBS_OUT`) o `Cat 25 Over` del arquero ocioso cuyo rival tiene volumen suprimido.
