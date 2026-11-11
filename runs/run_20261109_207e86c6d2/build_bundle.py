import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261109_207e86c6d2")

bundle = {
  "fixture_id": "fix_mushuc_runa_vs_delfin_2026-11-09",
  "run_id": "run_20261109_207e86c6d2",
  "seed": 42,
  "n_sims": 5000,
  "min_robustness_threshold": 0.52,
  "home_params": {
    "name": "Mushuc Runa",
    "expected_goals": 1.58,
    "expected_xg": 1.52,
    "expected_shots": 14.8,
    "sot_accuracy_rate": 0.35,
    "opponent_block_rate": 0.28,
    "expected_corners": 6.4,
    "expected_fouls": 12.0,
    "expected_cards": 2.2,
    "expected_goal_kicks": 6.5,
    "expected_throw_ins": 19.0,
    "expected_tackles": 14.0,
    "expected_passes": 430.0,
    "overdispersion_k": 8.0,
    "sample_n": 10,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.20,
    "player_profiles": [
      {"player": "Ronie Carrillo", "share": 0.23, "sot_rate": 0.42, "starter_confirmed": True, "expected_minutes": 85},
      {"player": "Ángel Gracia", "share": 0.14, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 90},
      {"player": "Elian Caicedo", "share": 0.13, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 75},
      {"player": "Mauricio Alonso", "share": 0.12, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 75},
      {"player": "Joaquín Verges", "share": 0.12, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Jean Estacio", "share": 0.08, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 85}
    ]
  },
  "away_params": {
    "name": "Delfín SC",
    "expected_goals": 0.78,
    "expected_xg": 0.72,
    "expected_shots": 8.6,
    "sot_accuracy_rate": 0.31,
    "opponent_block_rate": 0.22,
    "expected_corners": 3.4,
    "expected_fouls": 14.5,
    "expected_cards": 2.8,
    "expected_goal_kicks": 9.2,
    "expected_throw_ins": 17.0,
    "expected_tackles": 17.5,
    "expected_passes": 310.0,
    "overdispersion_k": 8.0,
    "sample_n": 10,
    "xi_uncertainty": 0.10,
    "trailing_volume_boost": 1.10,
    "player_profiles": [
      {"player": "Jostin Alman", "share": 0.30, "sot_rate": 0.38, "starter_confirmed": True, "expected_minutes": 85},
      {"player": "Maikel Mieles", "share": 0.18, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 75},
      {"player": "Erick Reyes", "share": 0.10, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Marcos Mejía", "share": 0.10, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Luis Castro", "share": 0.09, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 80},
      {"player": "Cristian García", "share": 0.08, "sot_rate": 0.25, "starter_confirmed": True, "expected_minutes": 90}
    ]
  },
  "nodes": [
    {
      "node_id": "N_CONTEXT_ALTITUDE",
      "node_type": "context_environmental",
      "label": "Altitud extrema Echaleche (3.250 msnm, 690 hPa): acelera balística del balón y reduce consumo VO2 máx",
      "epistemic_tag": "EXTRACTED",
      "payload": {"altitude_msnm": 3250, "pressure_hpa": 690}
    },
    {
      "node_id": "N_CONTEXT_DELFIN_FATIGUE",
      "node_type": "context_fatigue",
      "label": "Fatiga y desventaja fisiológica Delfín: equipo costero (6 msnm), 4 PJ en 14d, solo 3 días de descanso post Copa Ecuador vs IDV",
      "epistemic_tag": "EXTRACTED",
      "payload": {"rest_days": 3, "origin_msnm": 6}
    },
    {
      "node_id": "N_TACTIC_VELEZ_DIRECT",
      "node_type": "tactical_system",
      "label": "Planteamiento Paúl Vélez: 4-2-3-1 de asedio vertical con remates lejanos y centros continuos",
      "epistemic_tag": "EXTRACTED",
      "payload": {"possession": 0.58, "shots_home_avg": 15.5}
    },
    {
      "node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "node_type": "tactical_mechanism",
      "label": "Desdoblamiento exterior Gracia/Montaño: centros tensos y desvíos a córner de la zaga visitante",
      "epistemic_tag": "EXTRACTED",
      "payload": {"corners_home_avg": 5.6}
    },
    {
      "node_id": "N_H2H_ECHALECHE_DOMINANCE",
      "node_type": "historical_precedent",
      "label": "Dominio histórico en Echaleche: victorias 1-0 (2026), 2-0 (2025) y 5-0 (2024) de Mushuc Runa sobre Delfín",
      "epistemic_tag": "EXTRACTED",
      "payload": {"h2h_home_wins": 3}
    },
    {
      "node_id": "N_PLAYER_CARRILLO_TARGET",
      "node_type": "player_profile",
      "label": "Ronie Carrillo (Mushuc Runa): referencia de área con 23% de cuota rematadora",
      "epistemic_tag": "EXTRACTED",
      "payload": {"shot_share": 0.23, "sot_rate": 0.42}
    },
    {
      "node_id": "N_PLAYER_GRACIA_LONG_SHOTS",
      "node_type": "player_profile",
      "label": "Ángel Gracia (Mushuc Runa): especialista en tiros libres y remates desde fuera del área favorecido por altitud",
      "epistemic_tag": "EXTRACTED",
      "payload": {"shot_share": 0.14, "sot_rate": 0.35}
    },
    {
      "node_id": "cat_01_1x2_home",
      "node_type": "market_target",
      "label": "1X2 - Mushuc Runa Ganador FT_90",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_02_double_chance_1x",
      "node_type": "market_target",
      "label": "Doble Oportunidad - Mushuc Runa o Empate (1X)",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_08_corners_home_over_5.5",
      "node_type": "market_target",
      "label": "Córners Mushuc Runa - Más de 5.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_08_corners_home_over_4.5",
      "node_type": "market_target",
      "label": "Córners Mushuc Runa - Más de 4.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_07_corners_over_8.5",
      "node_type": "market_target",
      "label": "Córners Totales - Más de 8.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_07_corners_over_9.5",
      "node_type": "market_target",
      "label": "Córners Totales - Más de 9.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_11_shots_home_over_13.5",
      "node_type": "market_target",
      "label": "Remates Mushuc Runa - Más de 13.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_14_shots_alt_home_over_11.5",
      "node_type": "market_target",
      "label": "Remates Alternativos Mushuc Runa - Más de 11.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_12_shots_away_under_9.5",
      "node_type": "market_target",
      "label": "Remates Delfín SC - Menos de 9.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_15_shots_alt_away_under_10.5",
      "node_type": "market_target",
      "label": "Remates Alternativos Delfín - Menos de 10.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_17_shots_carrillo_over_2.5",
      "node_type": "market_target",
      "label": "Remates Ronie Carrillo - Más de 2.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_17_shots_gracia_over_1.5",
      "node_type": "market_target",
      "label": "Remates Ángel Gracia - Más de 1.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_19_sot_away_under_3.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Delfín SC - Menos de 3.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_22_sot_alt_away_under_4.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Alt Delfín - Menos de 4.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_24_sot_carrillo_over_0.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Ronie Carrillo - Más de 0.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_25_saves_heras_over_3.5",
      "node_type": "market_target",
      "label": "Atajadas Brian Heras - Más de 3.5",
      "epistemic_tag": "CALCULATED"
    }
  ],
  "causal_edges": [
    {
      "source": "N_CONTEXT_ALTITUDE",
      "target": "cat_11_shots_home_over_13.5",
      "relation": "caused",
      "weight": 0.95,
      "epistemic_tag": "EXTRACTED",
      "why": "La menor densidad atmosférica (690 hPa a 3.250 m) reduce la resistencia del aire y estimula remates de media y larga distancia de Mushuc Runa.",
      "counter_hypothesis": "Elaboración en corto sin disparos exteriores.",
      "sample_n": 10
    },
    {
      "source": "N_CONTEXT_ALTITUDE",
      "target": "cat_14_shots_alt_home_over_11.5",
      "relation": "caused",
      "weight": 0.96,
      "epistemic_tag": "EXTRACTED",
      "why": "Línea alternativa ultraconservadora garantizada por el caudal ofensivo promedio de 15.5 tiros de Mushuc en Echaleche.",
      "counter_hypothesis": "Partido anormalmente trabado con menos de 12 remates locales.",
      "sample_n": 10
    },
    {
      "source": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "target": "cat_08_corners_home_over_5.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Centros laterales continuos de Gracia y Montaño desviados por los centrales de Delfín a saque de esquina.",
      "counter_hypothesis": "Despejes hacia saque de banda o recepción aérea limpia de Heras.",
      "sample_n": 10
    },
    {
      "source": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "target": "cat_08_corners_home_over_4.5",
      "relation": "caused",
      "weight": 0.95,
      "epistemic_tag": "EXTRACTED",
      "why": "Línea base de córners locales asegurada por el volumen ofensivo en Echaleche (media de 5.6 córners).",
      "counter_hypothesis": "Defensa de Delfín no concede saques de esquina.",
      "sample_n": 10
    },
    {
      "source": "N_CONTEXT_DELFIN_FATIGUE",
      "target": "cat_12_shots_away_under_9.5",
      "relation": "caused",
      "weight": 0.93,
      "epistemic_tag": "EXTRACTED",
      "why": "La combinación de 4 partidos en 14 días y el impacto del déficit de oxígeno a 3.250m reduce severamente las aproximaciones ofensivas de Delfín en el 2T.",
      "counter_hypothesis": "Contragolpes veloces sin merma física.",
      "sample_n": 10
    },
    {
      "source": "N_CONTEXT_DELFIN_FATIGUE",
      "target": "cat_19_sot_away_under_3.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Delfín apenas promedia 3.2 tiros al arco en altura fuera de casa y la fatiga limita la precisión en los últimos 30 minutos.",
      "counter_hypothesis": "Eficacia plena en tiros libres o penaltis.",
      "sample_n": 10
    },
    {
      "source": "N_PLAYER_CARRILLO_TARGET",
      "target": "cat_17_shots_carrillo_over_2.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Carrillo asume el 23% de los remates del equipo (3.4 tiros/90 en casa) finalizando centros y segundas jugadas.",
      "counter_hypothesis": "Marcaje pegajoso de Gariglio que le impida girar.",
      "sample_n": 10
    },
    {
      "source": "N_PLAYER_GRACIA_LONG_SHOTS",
      "target": "cat_17_shots_gracia_over_1.5",
      "relation": "caused",
      "weight": 0.90,
      "epistemic_tag": "EXTRACTED",
      "why": "Ángel Gracia ejecuta todos los tiros libres directos y dispara desde fuera del área aprovechando la velocidad del balón en altura.",
      "counter_hypothesis": "Juego sin faltas en la frontal del área.",
      "sample_n": 10
    },
    {
      "source": "N_H2H_ECHALECHE_DOMINANCE",
      "target": "cat_01_1x2_home",
      "relation": "supports",
      "weight": 0.91,
      "epistemic_tag": "EXTRACTED",
      "why": "Mushuc Runa ha ganado 3 de los últimos 3 duelos en Echaleche contra Delfín con un balance de 8 goles a favor y 0 en contra.",
      "counter_hypothesis": "Delfín repite la victoria conseguida en Manta a nivel del mar.",
      "sample_n": 3
    },
    {
      "source": "N_H2H_ECHALECHE_DOMINANCE",
      "target": "cat_02_double_chance_1x",
      "relation": "supports",
      "weight": 0.95,
      "epistemic_tag": "EXTRACTED",
      "why": "La fortaleza de local en Echaleche y el desgaste de Delfín otorgan un colchón estadístico del 1X superior al 80%.",
      "counter_hypothesis": "Sorpresa histórica de Delfín ganando a 3.250m.",
      "sample_n": 3
    },
    {
      "source": "N_TACTIC_VELEZ_DIRECT",
      "target": "cat_25_saves_heras_over_3.5",
      "relation": "caused",
      "weight": 0.91,
      "epistemic_tag": "EXTRACTED",
      "why": "El asedio de disparos lejanos y centros exige constantes intervenciones del portero Brian Heras.",
      "counter_hypothesis": "Disparos desviados fuera de los tres palos.",
      "sample_n": 10
    }
  ],
  "offers": [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Mushuc Runa", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.65, "stress_test_survival": 0.66},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Delfín SC", "target": "away", "direction": "2", "line": None, "odds_decimal": 4.90, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.45, "stress_test_survival": 0.40},
    {"selection_key": "cat_02_double_chance_1x", "category_id": "02", "market_title": "Doble Oportunidad - Mushuc Runa o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.16, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_02_double_chance_12", "category_id": "02", "market_title": "Doble Oportunidad - Mushuc Runa o Delfín (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.76},
    {"selection_key": "cat_02_double_chance_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Delfín (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.55, "stress_test_survival": 0.52},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "Empate No Cuenta (DNB) - Mushuc Runa", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "Empate No Cuenta (DNB) - Delfín SC", "target": "away", "direction": "2", "line": None, "odds_decimal": 3.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.45, "stress_test_survival": 0.42},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Equipos Marcan - Sí", "target": "both", "direction": "yes", "line": None, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.65, "stress_test_survival": 0.62},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Equipos Marcan - No", "target": "both", "direction": "no", "line": None, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Total de Goles - Más de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.72, "stress_test_survival": 0.70},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Total de Goles - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.90, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.76},
    {"selection_key": "cat_05_goals_over_1.5", "category_id": "05", "market_title": "Total de Goles - Más de 1.5", "target": "total", "direction": "over", "line": 1.5, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.85, "stress_test_survival": 0.84},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Total de Goles - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.30, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.86, "stress_test_survival": 0.85},
    {"selection_key": "cat_06_ah_home_minus_0.75", "category_id": "06", "market_title": "Hándicap Asiático - Mushuc Runa -0.75", "target": "home", "direction": "home", "line": -0.75, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_06_ah_home_minus_1.0", "category_id": "06", "market_title": "Hándicap Asiático - Mushuc Runa -1.0", "target": "home", "direction": "home", "line": -1.0, "odds_decimal": 2.20, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.74, "stress_test_survival": 0.72},
    {"selection_key": "cat_06_ah_away_plus_1.0", "category_id": "06", "market_title": "Hándicap Asiático - Delfín SC +1.0", "target": "away", "direction": "away", "line": 1.0, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.75, "stress_test_survival": 0.73},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Córners Totales - Más de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_07_corners_under_9.5", "category_id": "07", "market_title": "Córners Totales - Menos de 9.5", "target": "total", "direction": "under", "line": 9.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.72, "stress_test_survival": 0.70},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Córners Totales - Más de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Córners Mushuc Runa - Más de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Córners Mushuc Runa - Más de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.94, "stress_test_survival": 0.92},
    {"selection_key": "cat_08_corners_away_under_3.5", "category_id": "08", "market_title": "Córners Delfín SC - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.85, "stress_test_survival": 0.83},
    {"selection_key": "cat_09_cards_over_5.5", "category_id": "09", "market_title": "Tarjetas Totales - Más de 5.5", "target": "total", "direction": "over", "line": 5.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_10_cards_home_over_2.5", "category_id": "10", "market_title": "Tarjetas Mushuc Runa - Más de 2.5", "target": "home", "direction": "over", "line": 2.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.77},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas Delfín SC - Más de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_11_shots_home_over_13.5", "category_id": "11", "market_title": "Remates Mushuc Runa - Más de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.92, "stress_test_survival": 0.90},
    {"selection_key": "cat_11_shots_home_over_14.5", "category_id": "11", "market_title": "Remates Mushuc Runa - Más de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 2.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_12_shots_away_under_9.5", "category_id": "12", "market_title": "Remates Delfín SC - Menos de 9.5", "target": "away", "direction": "under", "line": 9.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_12_shots_away_under_8.5", "category_id": "12", "market_title": "Remates Delfín SC - Menos de 8.5", "target": "away", "direction": "under", "line": 8.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_13_shots_total_over_22.5", "category_id": "13", "market_title": "Remates Totales - Más de 22.5", "target": "total", "direction": "over", "line": 22.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.83, "stress_test_survival": 0.81},
    {"selection_key": "cat_14_shots_alt_home_over_11.5", "category_id": "14", "market_title": "Remates Alternativos Mushuc Runa - Más de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.95, "stress_test_survival": 0.93},
    {"selection_key": "cat_15_shots_alt_away_under_10.5", "category_id": "15", "market_title": "Remates Alternativos Delfín - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_16_shots_alt_total_under_25.5", "category_id": "16", "market_title": "Remates Alternativos Totales - Menos de 25.5", "target": "total", "direction": "under", "line": 25.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_17_shots_carrillo_over_2.5", "category_id": "17", "market_title": "Remates Ronie Carrillo - Más de 2.5", "target": "Ronie Carrillo", "player_name": "Ronie Carrillo", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_17_shots_gracia_over_1.5", "category_id": "17", "market_title": "Remates Ángel Gracia - Más de 1.5", "target": "Ángel Gracia", "player_name": "Ángel Gracia", "direction": "over", "line": 1.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.89, "stress_test_survival": 0.87},
    {"selection_key": "cat_17_shots_alman_over_1.5", "category_id": "17", "market_title": "Remates Jostin Alman - Más de 1.5", "target": "Jostin Alman", "player_name": "Jostin Alman", "direction": "over", "line": 1.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.74, "stress_test_survival": 0.72},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco Mushuc Runa - Más de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.86, "stress_test_survival": 0.84},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco Delfín SC - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_20_sot_total_over_7.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Más de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.83, "stress_test_survival": 0.81},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Mushuc Runa - Más de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt Delfín - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.38, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_23_sot_alt_total_over_6.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Más de 6.5", "target": "total", "direction": "over", "line": 6.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_24_sot_carrillo_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Ronie Carrillo - Más de 0.5", "target": "Ronie Carrillo", "player_name": "Ronie Carrillo", "direction": "over", "line": 0.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.89, "stress_test_survival": 0.87},
    {"selection_key": "cat_24_sot_gracia_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Ángel Gracia - Más de 0.5", "target": "Ángel Gracia", "player_name": "Ángel Gracia", "direction": "over", "line": 0.5, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.87, "stress_test_survival": 0.85},
    {"selection_key": "cat_25_saves_heras_over_3.5", "category_id": "25", "market_title": "Atajadas Brian Heras - Más de 3.5", "target": "away", "player_name": "Brian Heras", "direction": "over", "line": 3.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_26_fouls_total_over_25.5", "category_id": "26", "market_title": "Faltas Totales - Más de 25.5", "target": "total", "direction": "over", "line": 25.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_27_fouls_home_over_11.5", "category_id": "27", "market_title": "Faltas Mushuc Runa - Más de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.77},
    {"selection_key": "cat_28_fouls_away_over_13.5", "category_id": "28", "market_title": "Faltas Delfín SC - Más de 13.5", "target": "away", "direction": "over", "line": 13.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.81},
    {"selection_key": "cat_29_gkicks_home_under_6.5", "category_id": "29", "market_title": "Saques de Meta Mushuc Runa - Menos de 6.5", "target": "home", "direction": "under", "line": 6.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_30_gkicks_away_over_8.5", "category_id": "30", "market_title": "Saques de Meta Delfín SC - Más de 8.5", "target": "away", "direction": "over", "line": 8.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.83, "stress_test_survival": 0.82},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Más de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.79, "stress_test_survival": 0.78},
    {"selection_key": "cat_32_throwins_home_over_18.5", "category_id": "32", "market_title": "Saques de Banda Mushuc Runa - Más de 18.5", "target": "home", "direction": "over", "line": 18.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.76, "stress_test_survival": 0.75},
    {"selection_key": "cat_33_throwins_away_over_16.5", "category_id": "33", "market_title": "Saques de Banda Delfín SC - Más de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.75, "stress_test_survival": 0.74},
    {"selection_key": "cat_34_throwins_total_over_38.5", "category_id": "34", "market_title": "Saques de Banda Totales - Más de 38.5", "target": "total", "direction": "over", "line": 38.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.77, "stress_test_survival": 0.76},
    {"selection_key": "cat_35_tackles_home_over_13.5", "category_id": "35", "market_title": "Entradas Mushuc Runa - Más de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.77, "stress_test_survival": 0.76},
    {"selection_key": "cat_36_tackles_away_over_16.5", "category_id": "36", "market_title": "Entradas Delfín SC - Más de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_37_tackles_total_over_30.5", "category_id": "37", "market_title": "Entradas Totales - Más de 30.5", "target": "total", "direction": "over", "line": 30.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_38_passes_home_over_410.5", "category_id": "38", "market_title": "Pases Mushuc Runa - Más de 410.5", "target": "home", "direction": "over", "line": 410.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.81},
    {"selection_key": "cat_39_passes_away_under_330.5", "category_id": "39", "market_title": "Pases Delfín SC - Menos de 330.5", "target": "away", "direction": "under", "line": 330.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.83},
    {"selection_key": "cat_40_passes_total_over_730.5", "category_id": "40", "market_title": "Pases Totales - Más de 730.5", "target": "total", "direction": "over", "line": 730.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79}
  ]
}

out_file = run_dir / "input_bundle.json"
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(bundle, f, indent=2, ensure_ascii=False)

print(f"input_bundle.json generated: {len(bundle['offers'])} offers, {len(bundle['nodes'])} nodes, {len(bundle['causal_edges'])} edges.")
