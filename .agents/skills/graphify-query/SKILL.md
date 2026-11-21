---
name: graphify-query
description: >-
  Consulta estructural y exportación del Grafo Causal en formato Graphify (Graphify-Labs/graphify).
  Conecta graphify-out/graph.json con el CLI graphify, el servidor graphify-mcp y el puente compute_market_graph_support.
---

# Graphify Knowledge Graph & MCP Bridge (`Graphify-Labs/graphify`)

## 1. Exportación Automática en Cada Corrida
Cada ejecución de `cli.py run-pipeline` (o `pony_run_pipeline` MCP) exporta automáticamente el grafo causal del partido en formato `NetworkX node-link` compatible con `Graphify` (con partición determinista en 5 comunidades):
- `D:\GOAL\runs\<run_id>\graphify-out\graph.json` y `D:\GOAL\runs\latest_match_graph.json` (siempre generados en cada corrida).
- `D:\GOAL\graphify-out\graph.json` (grafo activo del workspace conectado a `graphify-mcp`, actualizado automáticamente en corridas reales vía `pony_run_pipeline` MCP cuando `PONY_DB_PATH` no está redirigido, o pasando `--update-workspace-graph` en `cli.py run-pipeline`).

## 2. Conexión Directa Grafo → Selector (`compute_market_graph_support`)
El grafo NO es decorativo:
- `hypergraph_db.py` calcula para cada nodo de mercado (`mkt_*` o su ancestro canónico `cat_XX` / familia `fam_*` vía `resolve_market_graph_support`) su soporte causal directo (`caused`/`enabled` ponderado por `EXTRACTED=1.0`, `INFERRED=0.75`, `AMBIGUOUS=0.45`) más el flujo de 2 saltos (`two_hop_flow` desde `God Nodes` tácticos/jugadores) menos las aristas inhibitorias (`prevented`/`contradicts`).
- `selector_k.py` integra automáticamente `graph_causal_support` dentro del `tactical_support_score` de cada candidata elegible.

## 3. Comandos CLI y Herramientas MCP Disponibles
- **CLI `graphify` (`C:\Users\Jazmin\.local\bin\graphify.exe`):**
  - `graphify query "<término o node_id>" --graph D:\GOAL\graphify-out\graph.json`
  - `graphify god-nodes --graph D:\GOAL\graphify-out\graph.json`
  - `graphify explain "<node_id_exacto>" --graph D:\GOAL\graphify-out\graph.json`
  - `graphify path "<source_node_id>" "<target_node_id>" --graph D:\GOAL\graphify-out\graph.json` *(usa `node_id` exacto como `mkt_05_goals_o25` para evitar ambigüedad con `Over 1.5`; NO uses `graphify affected`, ya que ese subcomando solo inspecciona AST de código y no aristas futbolísticas).*
- **MCP `pony-ultra-mcp` (`pony_query_hypergraph`) y `graphify-mcp`:**
  - En `graphify-mcp`, usa `graph_stats`, `god_nodes`, `query_graph`, `get_node`, `get_neighbors`, `get_community` y `shortest_path` para inspeccionar el grafo del partido (`list_prs`, `get_pr_impact` y `triage_prs` pertenecen a repositorios de código/PRs, no al grafo de partido). Nota: `D:\GOAL\graphify-out\graph.json` y `D:\GOAL\runs\latest_match_graph.json` reflejan la última corrida ejecutada; para corridas específicas o aisladas, pasa `project_path="D:\\GOAL\\runs\\<run_id>"` en `query_graph(question="...", project_path="D:\\GOAL\\runs\\<run_id>")`, inspecciona `D:\GOAL\runs\<run_id>\graphify-out\graph.json` o usa `pony_query_hypergraph(fixture_id, run_id)`.
