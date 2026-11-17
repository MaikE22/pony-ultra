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

## 2. Tipos de Nodo Reconocidos por el Simulador (`node_type`)
Usa exactamente estos tipos para que `apply_causal_graph_to_params` modularice `TeamParams` sin fallos:
- `TACTICAL_MECHANISM` / `TACTICAL_DUEL` / `tactic`: emparejamientos en 5 carriles, bloqueos defensivos (`SHOT_BLOCK`, `LOW_BLOCK`), embudos hacia córner (`WIDE_FUNNEL`, `CORNER`) y **colapso estructural / crisis defensiva** (`DEF_CRISIS`, `3_CBS_OUT`, `DEFENSIVE_COLLAPSE`, `BLOWOUT`, `GOLEADA`), que activa `inst_08_early_goal_block_collapse` y limpia la penalización plana `blocked_shots` sobre el SOT atacante.
- `CONTEXT_RISK`: fatiga, bajas defensivas (`DEF_CRISIS`/`3_CBS_OUT`) o fragilidad por equipo (`AWAY_FRAGILITY`, `FATIGUE`, `BAJAS`).
- `CONTEXT_REFEREE` / `REFEREE`: árbitro confirmado; incluir tasa numérica si se conoce (ej. `"3.8 amarillas/p"`, `"4.8 amarillas/p"`).
- `CONTEXT_ENVIRONMENTAL`: altitud (`>=2000 msnm`) o calor extremo (`>=30 C`).
- `COACH`, `PLAYER`, `MARKET`: entrenador actual, perfiles clave (con `role` y rol en balón parado) y `selection_key` (`mkt_*` o `cat_XX`). Si no existen `sources`/`observations` manuales, `load_graph_bundle` y `cli.py` sintetizan `source_registry` y cosechan métricas numéricas desde `TeamParams`.

## 3. Tipos de Relación Causal (`Causal-Memory`) y Coherencia Sheaf
- `caused`: Mecanismo directo que produce la estadística.
- `enabled`: Condición táctica o de contexto que facilita el desenlace.
- `prevented`: Mecanismo defensivo o de control que **inhibe** la estadística (fundamental para mercados `Under`, anular mecanismos rivales o descartar `Over` engañosos).
- `contradicts`: Evidencia contraria directa (activa `Sheaf Contradictions` en `hypergraph_db.py`). Además, **`detect_sheaf_contradictions`** en `hypergraph_db.py` emite automáticamente **`CROSS_DIRECTION_SHEAF_CONFLICT`** con `frustration_score >= 0.42` cuando el pool contiene ofertas en direcciones incompatibles (`1`/`1X`/`Home AH` vs `2`/`X2`/`Away AH`, `Over` vs `Under` solapados, o `Away -1.5` con `Under <= 3.5`), mientras que `selector_k.py` aplica su veto duro al candidato cuando `frustration_penalty >= 0.40`.
