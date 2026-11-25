---
name: causal-graphify
description: >-
  Convierte los hallazgos tácticos y estadísticos del partido en un Grafo Causal dentro de
  pony_hypergraph.sqlite (inspirado en Graphify, Causal-Memory y Recall).
---

# Causal-Graphify (God Nodes + Aristas Causales + Detección de Contradicciones)

Cada hecho táctico o estadístico debe registrarse en `input_bundle.json` bajo las claves exactas **`"nodes"`** y **`"causal_edges"`** (prohibido usar `"causal_nodes"`, `"graph_nodes"` o `"edges"`):

## 1. Etiquetas Epistémicas Obligatorias y Propagación (`Graphify`)
- `EXTRACTED`: Dato observado directamente en fuente verificada con `published_at_utc <= as_of_utc`.
- `INFERRED`: Inferencia táctica respaldada por datos. **Regla de propagación:** toda arista en `causal_edges` cuyo nodo `"source"` sea `INFERRED` debe llevar `"epistemic_tag": "INFERRED"` (evita falsas escaladas epistémicas en `validate_bundle_dict`).
- `AMBIGUOUS`: Duda explícita (ej. titularidad en duda o cobrador de penales rotativo).

## 2. Tipos de Nodo y Semántica Exacta Reconocida (`node_type` + Trampas Tácticas)
Usa exactamente estos tipos y palabras clave para que `_detect_tactical_traps` y `apply_causal_graph_to_params` modulen `TeamParams` y `selector_k.py` sin falsos disparos:
- `TACTICAL_MECHANISM` / `TACTICAL_DUEL`: duelos en los 5 carriles, bloqueos defensivos (`SHOT_BLOCK`, `LOW_BLOCK`), embudos exteriores (`WIDE_FUNNEL`, identificando explícitamente al equipo dueño), presión alta (`PPDA`, `HIGH_PRESS`, `GEGENPRESS`) y transiciones verticales (`COUNTER`, `DIRECT`).
- `CONTEXT_RISK`: bajas defensivas (`DEF_CRISIS`, `3_CBS_OUT`, `DEFENSIVE_COLLAPSE`, `BLOWOUT`) con el dueño explícito para activar `inst_08` (mayor SOT limpio central y atenuación de córners `0.88x/0.94x`, salvo `LOW_BLOCK` activo sin `3_CBS_OUT`), o fatiga diferencial real. **Guardia de Descanso Simétrico:** si ambos equipos tienen descanso similar (`|d_rest| <= 1`), usa explícitamente `"SIMETRIC"` si mencionas descanso y **no incluyas palabras como `"FRAGIL"`, `"FATIG"`, `"ROTAC"` o `"VIAJE"` en nodos de lesiones**, pues activarían por error la penalización `inst_04_multicomp_rest`.
- `CONTEXT_REFEREE`: nodo `N_CTX_REF_*` con árbitro confirmado, incluyendo tasa reciente (`n=...`) y **tasa de carrera (`carrera X.XX amarillas/p`)** más faltas/p.
- `CONTEXT_ENVIRONMENTAL`: altitud (`>=2000 msnm`) o calor extremo (`>=28 C`, indicando grados exactos en `C`).
- `COACH`, `PLAYER`, `MARKET`: entrenadores actuales, nodos `N_PLAYER_<SLUG>` individuales (sin `"vs <Rival>"` en `label`, incluyendo nodos separados para cada jugador/arquero ofertado en `cat_17`, `cat_24` y `cat_25` para evitar orfandad por aislamiento `graphed_player_cats`) y mercados (`mkt_*` o `cat_XX`).

## 3. Relaciones Canónicas (`VALID_EDGE_RELATIONS`), Contrapesos y Coherencia Sheaf
En `causal_edges`, cada objeto requiere `"source"`, `"target"`, `"relation"`, `"weight"` (`0.30–1.00`), `"epistemic_tag"`, `"why"`, `"counter_hypothesis"` y `"sample_n"`. Solo existen 9 relaciones canónicas en `hypergraph_db.py` (**prohibido usar `"inhibited"` o `"attenuated"`**, que se degradan a `"supports"` positivo):
- **Excitatorias (`polarity = +1`):** `caused`, `enabled`, `supports`, `duel_matchup`, `replaces`, `supersedes`, `correlates_with`.
- **Inhibitorias (`polarity = -1`):**
  - `prevented`: Mecanismo defensivo o estructural que suprime la estadística (`cat_05_over` ante `LOW_BLOCK`, `cat_07_over` tras ruptura central `3_CBS_OUT`, `cat_25_home_over` en portero ocioso bajo `HIGH_PRESS_BUILDUP_TRAP`).
  - `contradicts`: Evidencia contraria directa contra líneas frágiles o infladas (incluye **al menos 1 arista `contradicts`** en todo grafo para garantizar `has_inhibitory_edge = True` y cero `LAZY_NO_INHIBITORY_COUNTER_EDGES`).
- **Prevención de `CROSS_DIRECTION_SHEAF_CONFLICT` (`frustration_score >= 0.42`):** `detect_sheaf_contradictions` penaliza cuando `causal_edges` otorga masa excitatoria positiva simultánea a direcciones mutuamente excluyentes (`1/1X/Home AH` vs `2/X2/Away AH`, `cat_04_yes` vs `cat_04_no`, o `Over` vs `Under` invertidos). Respalda excitatoriamente un solo sentido táctico y enlaza el sentido opuesto con `prevented` o `contradicts`.
- **Respaldo `EXTRACTED` en `Cat 26–40`:** Prohibido emitir aristas excitatorias especulativas hacia faltas, saques, entradas o pases (`26–40`) sin observación estadística `EXTRACTED`.
