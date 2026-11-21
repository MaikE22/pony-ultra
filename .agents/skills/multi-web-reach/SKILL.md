---
name: multi-web-reach
description: >-
  Router de búsqueda web multi-motor inspirado en Agent-Reach. Combina Keenable MCP,
  Parallel Search MCP y Google Search nativo en paralelo respetando el corte as_of_utc.
---

# Multi-Web Reach (Triple Motor de Investigación Futbolística)

Cuando necesites extraer datos del partido (Sistemas A–H y J), utiliza los **3 motores de búsqueda** en paralelo sin abrir navegadores pesados:

1. **Motor 1 — Keenable MCP (`call_mcp_tool` -> `keenable_keenable`):**
   - `search_web_pages`: Usa descripciones semánticas ricas y el parámetro `query_time` igual a `as_of_utc` cuando hagas backtesting o quieras garantizar cero filtración futura.
   - `fetch_page_content`: Extrae el contenido completo en Markdown limpio de reportes tácticos, actas oficiales o páginas de estadísticas.
2. **Motor 2 — Parallel Search MCP (`call_mcp_tool` -> `parallel_parallel-search`):**
   - `web_search`: Incluye siempre el campo obligatorio `objective` (descripción en lenguaje natural de lo que buscas, respetando `as_of_utc`) junto con `search_queries` (2 a 3 consultas concisas de **3 a 6 palabras clave sin comillas**, nunca frases largas entrecomilladas).
   - `web_fetch`: Extrae el contenido completo en Markdown de URLs específicas de estadísticas, previas tácticas o reglas de liquidación.
3. **Motor 3 — Búsqueda Nativa (`search_web`):**
   - Ideal para contrastar rápido noticias de lesionados, ruedas de prensa del entrenador, árbitro designado y cuotas de referencia.
4. **Complementos Open-Source de Datos Futbolísticos (Batch / Bajo Demanda, Sin Bloat):**
   - Para auditorías retrospectivas o ingesta tabular verificable (xG, PSxG, tiros por jugador, ClubElo, eventos Opta/StatsBomb) sin lanzar daemons pesados, apóyate en librerías Python especializadas (`soccerdata` para FBref/Sofascore/Understat/ClubElo/WhoScored, `statsbombpy`, `kloppy`, `penaltyblog` para validación Dixon-Coles/MatchFlow); opcionalmente, servidores MCP externos ligeros (`football-data-mcp` / `mcp-soccer-data`, **opcionales y no configurados actualmente en `mcp_config.json`**) pueden integrarse si el entorno requiere consultas estructuradas de fixtures.

Para ver las plantillas exactas por sistema A–J, lee [references/query-templates-futbol.md](references/query-templates-futbol.md).
