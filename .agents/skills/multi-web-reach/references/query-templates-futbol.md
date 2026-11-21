# Plantillas de Búsqueda Quirúrgica por Sistema (A–J)

> **Regla de Schema MCP:** En `parallel_parallel-search.web_search`, pasa siempre un `objective` descriptivo en lenguaje natural y 2–3 `search_queries` de **3 a 6 palabras clave sin comillas** (nunca frases entrecomilladas). En `keenable_keenable.search_web_pages`, pasa la descripción semántica completa con `query_time = as_of_utc`.

- **Contexto, Calendario 21d, Árbitro y Bajas (Sistema A):**
  - `objective`: `Verify official kickoff UTC, designated referee, confirmed injuries/suspensions and matches played in the last 21 days for <Local> vs <Visitante> before <as_of_utc>`
  - `search_queries` (3–6 palabras, sin comillas):
    - `<Local> <Visitante> lineup injuries referee`
    - `<Local> <Visitante> results schedule 2026`
    - `<Árbitro> referee yellow cards fouls`
- **Estadísticas Avanzadas por Equipo, Portero y Jugador (Sistema B/D):**
  - `objective`: `Extract current-coach per-90 stats (xG, xGA, shots, SOT, blocked shots, corners, fouls, tackles, passes, goalkeeper save rate, player shot share) for <Local> and <Visitante>`
  - `search_queries` (3–6 palabras, sin comillas):
    - `<Local> <Visitante> xG shots corners`
    - `<Jugador> shots on target minutes`
    - `<Arquero> saves percentage PSxG stats`
- **Táctica de Entrenadores, PPDA, Field Tilt, xT y Balón Parado (Sistema C/E/F/G):**
  - `objective`: `Analyze current manager tactical setup, PPDA, field tilt, shot-blocking structure and verified penalty/free-kick takers with co-starters for <Local> vs <Visitante>`
  - `search_queries` (3–6 palabras, sin comillas):
    - `<Entrenador> tactical pressing PPDA formation`
    - `<Local> <Visitante> penalty taker stats`
- **Oferta de 40 Mercados y Liquidación Betano/Opta FT_90 (Sistema J — 5 Bloques Obligatorios):**
  - `objective`: `Inventory FT_90 market lines and identifying decimal odds across all 5 blocks (01-06 main/AH/goals, 07-10 corners/cards, 11-23 team shots/SOT alternatives, 17/24/25 player shots/SOT & GK saves, 26-40 Opta stats) for <Local> vs <Visitante>`
  - `search_queries` (5 bloques, 3–6 palabras, sin comillas):
    - Bloque 1 (`01–06`): `<Local> <Visitante> Betano asian handicap goals`
    - Bloque 2 (`07–10`): `<Local> <Visitante> Betano corners yellow cards`
    - Bloque 3 (`11–16, 18–23`): `<Local> <Visitante> team shots target lines`
    - Bloque 4 (`17, 24, 25`): `<Local> <Visitante> player shots goalkeeper saves`
    - Bloque 5 (`26–40`): `<Local> <Visitante> Betano Opta fouls tackles passes`
