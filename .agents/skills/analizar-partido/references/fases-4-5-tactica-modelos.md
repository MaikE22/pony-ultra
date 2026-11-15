# Referencia Hoja 2: Fases 4 y 5 (Grafo Táctico C–H y Simulación v3.6 I)

## Esquema de `D:\GOAL\runs\<run_id>\input_bundle.json`
```json
{
  "fixture_id": "fix_...",
  "run_id": "run_...",
  "kickoff_utc": "2026-11-09T14:30:00Z",
  "seed": 42,
  "n_sims": 5000,
  "dixon_coles_rho": -0.11,
  "min_robustness_threshold": 0.52,
  "home_params": {
    "name": "Equipo Local",
    "coach": "DT Local",
    "coach_tenure_matches": 12,
    "expected_goals": 1.55,
    "expected_xg": 1.48,
    "expected_xga": 1.10,
    "league_prior_goals": 1.45,
    "shrinkage_k": 5.0,
    "expected_shots": 14.2,
    "sot_accuracy_rate": 0.36,
    "opponent_block_rate": 0.25,
    "wide_funnel_attack": false,
    "trailing_volume_boost": 0.14,
    "expected_corners": 5.8,
    "expected_fouls": 11.2,
    "expected_cards": 2.1,
    "expected_goal_kicks": 6.8,
    "expected_throw_ins": 18.0,
    "expected_tackles": 16.0,
    "expected_passes": 485.0,
    "overdispersion_k": 8.0,
    "sample_n": 12,
    "xi_uncertainty": 0.06,
    "player_profiles": [
      {"player": "Delantero Local", "share": 0.26, "sot_rate": 0.42, "starter_confirmed": true}
    ]
  },
  "away_params": {
    "name": "Equipo Visitante",
    "coach": "DT Visitante",
    "coach_tenure_matches": 10,
    "expected_goals": 1.10,
    "expected_xg": 1.18,
    "expected_xga": 1.42,
    "league_prior_goals": 1.25,
    "shrinkage_k": 5.0,
    "expected_shots": 10.8,
    "sot_accuracy_rate": 0.33,
    "opponent_block_rate": 0.24,
    "trailing_volume_boost": 0.15,
    "expected_corners": 4.4,
    "expected_fouls": 12.6,
    "expected_cards": 2.6,
    "expected_goal_kicks": 8.5,
    "expected_throw_ins": 17.5,
    "expected_tackles": 17.5,
    "expected_passes": 410.0,
    "overdispersion_k": 8.0,
    "sample_n": 12,
    "xi_uncertainty": 0.08,
    "player_profiles": [
      {"player": "Delantero Visitante", "share": 0.24, "sot_rate": 0.38, "starter_confirmed": true}
    ]
  },
  "nodes": [
    {"node_id": "n_press_home", "node_type": "tactical_mechanism", "label": "Presión alta Local en salida", "epistemic_tag": "EXTRACTED"}
  ],
  "causal_edges": [
    {
      "source": "n_press_home",
      "target": "mkt_11_remates_local_over_12.5",
      "relation": "caused",
      "why": "Recuperaciones en tercio alto generan remates rápidos",
      "weight": 0.85,
      "epistemic_tag": "EXTRACTED",
      "counter_hypothesis": "Si el visitante salta líneas con balón largo al 9, reduce pérdidas en salida",
      "sample_n": 12
    }
  ],
  "offers": [
    {
      "selection_key": "mkt_11_remates_local_over_12.5",
      "category_id": "11",
      "market_title": "Remates Local Más de 12.5",
      "direction": "over",
      "line": 12.5,
      "target": "home",
      "odds_decimal": 1.85,
      "settlement_period": "FT_90",
      "tactical_support_score": 0.82,
      "stress_test_survival": 0.80
    }
  ]
}
```

## Guardias Poacher Isolation & Validación Pre-Hook (`Cat 17/24`)
- **`wide_funnel_attack` (`TeamParams`):** Se activa manualmente o automáticamente desde nodos `CORNER`/`WIDE_FUNNEL`/`EMBUDO` en `apply_causal_graph_to_params`.
- **`poacher_isolation_risk`:** Si un delantero centro (`role` en `ST/CF/STRIKER/9/...`) sin balón parado (`penalty_taker=False`, `is_pk_taker=False`, `fk_taker=False`) enfrenta `opponent_block_rate >= 0.27` o `wide_funnel_attack=True`, el simulador aplica tope/atenuación de cuota (`0.22 * 0.78`), sobredispersión **`Gamma(5.5)`** (en lugar de `18.0`), expansión de `CI95` (`xi_mult=1.85`), atenuación de supervivencia (`* 0.88`) y veto preventivo en Selector K2 / Langfuse Round 1 cuando existan >=2 mercados colectivos robustos.
- **Regla Pre-Hook (`hook_gate.py` / `pony_mcp_server.py`):** Exige `starter_confirmed` booleano, `share` en `[0.0, 0.60]` y **`share <= 0.30`** para delanteros centro sin balón parado (`penalty_taker=False`).
