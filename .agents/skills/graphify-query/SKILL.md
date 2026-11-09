---
name: graphify-query
description: >-
  Consulta estructural y exportación del Grafo Causal en formato Graphify (Graphify-Labs/graphify).
  Conecta graphify-out/graph.json con el CLI graphify, el servidor graphify-mcp y el puente compute_market_graph_support.
---

# Graphify Knowledge Graph & MCP Bridge (`Graphify-Labs/graphify`)

## 1. Exportación Automática en Cada Corrida
Cada ejecución de `cli.py run-pipeline` (o `pony_run_pipeline` MCP) exporta automáticamente el grafo causal del partido en formato `NetworkX node-link` compatible con `Graphify`:
- `D:\GOAL\runs\<run_id>\graphify-out\graph.json`
- `D:\GOAL\graphify-out\graph.json` (grafo activo del workspace conectado a `graphify-mcp`).

## 2. Conexión Directa Grafo → Selector (`compute_market_graph_support`)
El grafo NO es decorativo:
- `hypergraph_db.py` calcula para cada nodo de mercado (`mkt_*`) su soporte causal directo (`caused`/`enabled` ponderado por `EXTRACTED=1.0`, `INFERRED=0.75`, `AMBIGUOUS=0.45`) más el flujo de 2 saltos (`two_hop_flow` desde `God Nodes` tácticos/jugadores) menos las aristas inhibitorias (`prevented`/`contradicts`).
- `selector_k.py` integra automáticamente `graph_causal_support` dentro del `tactical_support_score` de cada candidata elegible.

## 3. Comandos CLI y Herramientas MCP Disponibles
- **CLI `graphify` (`C:\Users\Jazmin\.local\bin\graphify.exe`):**
  - `graphify explain "<node_id>" --graph D:\GOAL\graphify-out\graph.json`
  - `graphify path "<source_node>" "<target_market>" --graph D:\GOAL\graphify-out\graph.json`
- **MCP `pony-ultra-mcp` (`pony_query_hypergraph`) y `graphify-mcp`:**
  - Permiten consultar `god_nodes`, `sheaf_contradictions`, `market_graph_support` y caminos más cortos sin leer archivos crudos.
