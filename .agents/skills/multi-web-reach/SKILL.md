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
   - `web_search`: Envía de 2 a 3 `search_queries` concisas por objetivo en una sola llamada.
3. **Motor 3 — Búsqueda Nativa (`search_web`):**
   - Ideal para contrastar rápido noticias de lesionados, ruedas de prensa del entrenador, árbitro designado y cuotas de referencia.

Para ver las plantillas exactas por sistema A–J, lee [references/query-templates-futbol.md](references/query-templates-futbol.md).
