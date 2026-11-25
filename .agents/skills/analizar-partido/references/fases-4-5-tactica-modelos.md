# Referencia Hoja 2: Fases 4 y 5 (Esquema Completo `input_bundle.json`, Grafo C–H y Simulación v3.6 I)

## Esquema Canónico Completo de `D:\GOAL\runs\<run_id>\input_bundle.json`
*(Incluye el 100% de las claves leídas por `cli.py`, `simulator_ft90.py`, `selector_k.py` y `validate_bundle_dict` para obtener `REASONING >= 0.92 S_ELITE` y `lazy_agent_flags == []`):*
```json
{
  "fixture_id": "fix_home_vs_away_2026-11-25",
  "run_id": "run_20261125_abcdef1234",
  "competition": "UEFA Champions League",
  "season": "2026/27",
  "as_of_utc": "2026-11-25T16:30:00Z",
  "kickoff_utc": "2026-11-25T20:00:00Z",
  "venue": "Nombre Exacto Estadio",
  "referee": {
    "name": "Nombre Arbitro",
    "sample_n": 8,
    "yellows_per_match": 3.5,
    "fouls_per_match": 22.4,
    "career_sample_n": 240,
    "career_yellows_per_match": 3.85,
    "career_fouls_per_match": 23.1,
    "epistemic_tag": "EXTRACTED"
  },
  "set_piece_audit": {
    "home_pen_taker": {"player": "Delantero Local", "verified_with_costarters": true, "epistemic_tag": "EXTRACTED"},
    "home_fk_taker": {"players": ["Interior Local"], "verified_with_costarters": true, "epistemic_tag": "EXTRACTED"},
    "away_pen_taker": {"player": "Delantero Visitante", "verified_with_costarters": false, "epistemic_tag": "AMBIGUOUS"}
  },
  "player_aliases": {},
  "seed": 42,
  "n_sims": 5000,
  "dixon_coles_rho": -0.10,
  "min_robustness_threshold": 0.52,
  "home_params": {
    "name": "Equipo Local",
    "coach": "DT Local",
    "coach_tenure_matches": 24,
    "coach_touchline_ban": false,
    "formation": "4-3-3",
    "rest_days": 4.0,
    "matches_21d": 3,
    "expected_goals": 1.65,
    "expected_xg": 1.72,
    "expected_xga": 1.05,
    "league_prior_goals": 1.45,
    "shrinkage_k": 5.0,
    "expected_shots": 15.2,
    "expected_shots_against": 10.6,
    "sot_accuracy_rate": 0.37,
    "opponent_block_rate": 0.26,
    "possession_share": 0.58,
    "field_tilt": 0.60,
    "ppda": 9.2,
    "gk_save_rate": 0.74,
    "set_piece_xg_share": 0.22,
    "wide_funnel_attack": true,
    "trailing_volume_boost": 1.18,
    "expected_corners": 5.8,
    "expected_fouls": 10.8,
    "expected_cards": 1.9,
    "expected_goal_kicks": 6.6,
    "expected_throw_ins": 18.5,
    "expected_tackles": 15.8,
    "expected_passes": 535.0,
    "overdispersion_k": 8.0,
    "sample_n": 10,
    "xi_uncertainty": 0.06,
    "player_profiles": [
      {"player": "Portero Local", "role": "GK", "status": "PROJECTED_STARTER", "starter_confirmed": false, "expected_minutes": 90, "share": 0.0, "sot_rate": 0.0, "shots_per90": 0.0, "penalty_taker": false, "fk_taker": false},
      {"player": "Delantero Local", "role": "ST", "status": "PROJECTED_STARTER", "starter_confirmed": false, "expected_minutes": 84, "share": 0.24, "sot_rate": 0.42, "shots_per90": 3.6, "penalty_taker": true, "fk_taker": false}
    ]
  },
  "away_params": {
    "name": "Equipo Visitante",
    "coach": "DT Visitante",
    "coach_tenure_matches": 18,
    "coach_touchline_ban": false,
    "formation": "5-3-2",
    "rest_days": 4.0,
    "matches_21d": 3,
    "expected_goals": 1.10,
    "expected_xg": 1.18,
    "expected_xga": 1.42,
    "league_prior_goals": 1.35,
    "shrinkage_k": 5.0,
    "expected_shots": 10.8,
    "expected_shots_against": 14.4,
    "sot_accuracy_rate": 0.33,
    "opponent_block_rate": 0.24,
    "possession_share": 0.42,
    "field_tilt": 0.40,
    "ppda": 13.1,
    "gk_save_rate": 0.72,
    "set_piece_xg_share": 0.26,
    "wide_funnel_attack": false,
    "trailing_volume_boost": 1.15,
    "expected_corners": 4.4,
    "expected_fouls": 12.6,
    "expected_cards": 2.4,
    "expected_goal_kicks": 8.5,
    "expected_throw_ins": 17.5,
    "expected_tackles": 17.2,
    "expected_passes": 410.0,
    "overdispersion_k": 8.0,
    "sample_n": 10,
    "xi_uncertainty": 0.07,
    "player_profiles": [
      {"player": "Portero Visitante", "role": "GK", "status": "PROJECTED_STARTER", "starter_confirmed": false, "expected_minutes": 90, "share": 0.0, "sot_rate": 0.0, "shots_per90": 0.0, "penalty_taker": false, "fk_taker": false},
      {"player": "Delantero Visitante", "role": "ST", "status": "PROJECTED_STARTER", "starter_confirmed": false, "expected_minutes": 82, "share": 0.22, "sot_rate": 0.38, "shots_per90": 2.4, "penalty_taker": false, "fk_taker": false}
    ]
  },
  "nodes": [
    {"node_id": "N_PRESS_HOME", "node_type": "TACTICAL_MECHANISM", "label": "HIGH_PRESS_BUILDUP_TRAP Local PPDA 9.2 y embudo derecho", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_BLOCK_AWAY", "node_type": "TACTICAL_MECHANISM", "label": "LOW_BLOCK 5-3-2 Visitante con bloqueo central (26%)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_CTX_REF", "node_type": "CONTEXT_REFEREE", "label": "Arbitro: 3.50 amarillas/p (n=8), carrera 3.85 amarillas/p y 23.1 faltas/p (n=240)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_DELANTERO_LOCAL", "node_type": "PLAYER", "label": "Delantero Local (ST)", "epistemic_tag": "EXTRACTED"}
  ],
  "causal_edges": [
    {"source": "N_PRESS_HOME", "target": "cat_01_home", "relation": "enabled", "why": "60% field_tilt y superioridad xG local", "weight": 0.80, "epistemic_tag": "EXTRACTED", "counter_hypothesis": "Contragolpe visitante aislado", "sample_n": 10},
    {"source": "N_PRESS_HOME", "target": "mkt_11_remates_local_over_13_5", "relation": "caused", "why": "Recuperaciones altas y centros generan 15.2 remates/p", "weight": 0.84, "epistemic_tag": "EXTRACTED", "counter_hypothesis": "Salida larga al 9 evita perdidas", "sample_n": 10},
    {"source": "N_BLOCK_AWAY", "target": "cat_05_over", "relation": "prevented", "why": "Muro de 5 defensores bloquea pasillo central", "weight": 0.72, "epistemic_tag": "EXTRACTED", "counter_hypothesis": "Gol antes del 20 rompe bloque", "sample_n": 10},
    {"source": "N_BLOCK_AWAY", "target": "cat_06_home_m1_75", "relation": "contradicts", "why": "Bloque 5-3-2 contradice victoria por 3+ goles", "weight": 0.70, "epistemic_tag": "EXTRACTED", "counter_hypothesis": "Roja temprana visitante", "sample_n": 10},
    {"source": "N_PLAYER_DELANTERO_LOCAL", "target": "cat_17", "relation": "caused", "why": "3.6 tiros/90 y penalero verificado", "weight": 0.82, "epistemic_tag": "EXTRACTED", "counter_hypothesis": "Sustitucion min 84", "sample_n": 10}
  ],
  "offers": [
    {"selection_key": "mkt_01_match_1", "category_id": "01", "market_title": "1X2 FT_90", "direction": "1", "line": null, "target": "match", "odds_decimal": 1.65, "provider": "Betano", "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
    {"selection_key": "mkt_11_remates_local_over_13_5", "category_id": "11", "market_title": "Remates Local Mas de 13.5 FT_90", "direction": "over", "line": 13.5, "target": "home", "odds_decimal": 1.85, "provider": "Betano", "settlement_period": "FT_90", "offer_status": "AVAILABLE"},
    {"selection_key": "mkt_17_del_local_over_2_5", "category_id": "17", "market_title": "Delantero Local Remates Mas de 2.5 FT_90", "direction": "over", "line": 2.5, "target": "Delantero Local", "player_name": "Delantero Local", "odds_decimal": 1.78, "provider": "Betano", "settlement_period": "FT_90", "offer_status": "AVAILABLE", "dnp_rule_verified": true}
  ],
  "not_offered_verified_categories": ["29", "30", "31", "32", "33", "34"],
  "sources": [
    {"source_id": "src_betano", "url": "https://betano.com/...", "provider": "Betano", "published_at_utc": "2026-11-25T15:00:00Z", "epistemic_tag": "EXTRACTED"},
    {"source_id": "src_fbref", "url": "https://fbref.com/...", "provider": "FBref", "published_at_utc": "2026-11-24T22:00:00Z", "epistemic_tag": "EXTRACTED"},
    {"source_id": "src_understat", "url": "https://understat.com/...", "provider": "Understat", "published_at_utc": "2026-11-24T20:00:00Z", "epistemic_tag": "EXTRACTED"},
    {"source_id": "src_tm", "url": "https://transfermarkt.com/...", "provider": "Transfermarkt", "published_at_utc": "2026-11-25T10:00:00Z", "epistemic_tag": "EXTRACTED"}
  ],
  "observations": [
    {"subject_id": "home", "metric": "expected_xg", "value": 1.72, "period": "FT_90", "provider": "Understat", "published_at_utc": "2026-11-24T20:00:00Z", "epistemic_tag": "EXTRACTED"},
    {"subject_id": "away", "metric": "expected_shots_against", "value": 14.4, "period": "FT_90", "provider": "FBref", "published_at_utc": "2026-11-24T22:00:00Z", "epistemic_tag": "EXTRACTED"}
  ]
}
```
*(En corridas reales declara siempre los **11 perfiles completos por equipo** en `player_profiles`, `>= 8` entradas en `observations` y partición exacta `01..40` entre `offers` y `not_offered_verified_categories`.)*

## Guardias Poacher Isolation, Relaciones Canónicas & Validación Pre-Hook (`Cat 17/24`)
- **Claves Exactas y Relaciones Canónicas:** `cli.py` lee exclusivamente `"nodes"` y `"causal_edges"` (nunca `"causal_nodes"`, `"graph_nodes"` ni `"edges"`). Las únicas relaciones válidas en `causal_edges[].relation` son `VALID_EDGE_RELATIONS`: `"caused"`, `"enabled"`, `"supports"`, `"prevented"`, `"contradicts"`, `"duel_matchup"`, `"replaces"`, `"supersedes"`, `"correlates_with"`. Incluye siempre `"prevented"` más al menos una arista `"contradicts"` para satisfacer tanto `polarity = -1` en SQLite como `has_inhibitory_edge = True` en `compute_reasoning_completeness_audit`.
- **`reconcile_player_profiles_from_context`:** Reconcilia `role` / `penalty_taker` / `pk_unverified` usando `set_piece_audit` (`home_pen_taker.player` y `away_pen_taker.player` deben ser un nombre único sin `"/"`), cláusulas acotadas de nodos/aristas y asignación por defecto `penalty_taker=False` en `#9` sin penal verificado.
- **`poacher_isolation_risk` (4 señales):** Si un delantero centro (`ST/CF/STRIKER/9`) sin balón parado verificado activa cualquiera de: (1) `opponent_block_rate >= 0.27`, (2) `wide_funnel_attack=True`, (3) canibalización perimetral (`sum(share) >= 0.28`), o (4) `len(player_profiles) >= 4` con `expected_corners >= 6.0` y `expected_throw_ins >= 18.0`, el simulador aplica atenuación (`0.22 * 0.78`), **`Gamma(5.5)`**, `xi_mult=1.85`, supervivencia `* 0.88` y veto preventivo en K2 cuando existen `>= 2` colectivos robustos.
- **Regla Pre-Hook (`hook_gate.py` / `pony_mcp_server.py`):** Exige `starter_confirmed` booleano (`<= 11` en `true`), `share` en `[0.0, 0.60]`, rechaza con error a todo `#9` sin penal verificado con `share > 0.30`, verifica monotonicidad de `odds_decimal` por `(parent_cat, target, direction)` y bloquea `Cat 06` fuera de cuartos `.0/.25/.5/.75`.
