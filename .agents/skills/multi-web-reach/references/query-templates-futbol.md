# Plantillas de Búsqueda Quirúrgica por Sistema (A–J)

> **Regla de Schema MCP:** En `parallel_parallel-search.web_search`, pasa siempre un `objective` descriptivo en lenguaje natural y 2–3 `search_queries` de **3 a 6 palabras clave sin comillas** (nunca frases entrecomilladas). En `keenable_keenable.search_web_pages`, pasa la descripción semántica completa con `query_time = as_of_utc`. Registra siempre la fecha real de publicación (`published_at_utc <= as_of_utc`) de cada fuente.

- **Contexto, Estadio, Calendario 21d, Árbitro (Reciente vs Carrera) y Bajas (Sistema A):**
  - `objective`: `Verify official kickoff UTC, exact stadium venue, current head coaches and tenure matches, designated referee career and tournament card/foul averages, confirmed injuries/suspensions and previous matches played in the last 21 days for <Local> vs <Visitante> before <as_of_utc>`
  - `search_queries` (3–6 palabras, sin comillas):
    - `<Local> <Visitante> lineup injuries referee`
    - `<Local> <Visitante> fixtures results 2026`
    - `<Árbitro> referee career yellow cards`
- **Estadísticas Avanzadas por Equipo (16 Slots Físicos), Portero y 22 Jugadores (Sistema B/D):**
  - `objective`: `Extract current-coach per-90 stats (xG, xGA, shots, shots against, SOT accuracy, blocked shots, possession, corners, fouls, cards, tackles, throw-ins, goal kicks, passes, goalkeeper save rate, 11+11 projected starters roles and shot shares) for <Local> and <Visitante>`
  - `search_queries` (3–6 palabras, sin comillas):
    - `<Local> <Visitante> xG xGA shots possession`
    - `<Local> <Visitante> predicted XI player shots`
    - `<Arquero> save percentage PSxG stats`
- **Táctica de Entrenadores, 5 Fases, PPDA, Field Tilt y Balón Parado (Sistema C/E/F/G):**
  - `objective`: `Analyze current manager formation, 5-phase tactical setup, PPDA, field tilt, shot-blocking structure, 5-lane matchups and verified single primary penalty and free-kick takers with co-starters for <Local> vs <Visitante>`
  - `search_queries` (3–6 palabras, sin comillas):
    - `<Entrenador> tactical pressing PPDA formation`
    - `<Local> <Visitante> penalty kick taker`
- **Oferta Competitiva de 40 Mercados y Liquidación Betano/Opta FT_90 (Sistema J — 5 Bloques sin Relleno Trivial):**
  - `objective`: `Inventory competitive central FT_90 market lines and identifying decimal odds across all 5 blocks (01-06 1X2/DC/DNB/BTTS/Total Match Goals/Asian Handicap, 07-10 corners/cards, 11-23 team shots/SOT, 17/24/25 player shots/SOT & GK saves, 26-40 Opta fouls/kicks/throw-ins/tackles/passes) for <Local> vs <Visitante>, avoiding ultra-floor trivial padding`
  - `search_queries` (5 bloques, 3–6 palabras, sin comillas):
    - Bloque 1 (`01–06`): `<Local> <Visitante> Betano asian handicap odds`
    - Bloque 2 (`07–10`): `<Local> <Visitante> Betano corners cards lines`
    - Bloque 3 (`11–16, 18–23`): `<Local> <Visitante> team shots target odds`
    - Bloque 4 (`17, 24, 25`): `<Local> <Visitante> player shots goalkeeper saves`
    - Bloque 5 (`26–40`): `<Local> <Visitante> Betano Opta fouls tackles passes`
