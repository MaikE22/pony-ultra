import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261109_0af8a46b0c")

bundle = {
  "fixture_id": "fix_tecnico_universitario_vs_manta_2026-11-09",
  "run_id": "run_20261109_0af8a46b0c",
  "seed": 42,
  "n_sims": 5000,
  "min_robustness_threshold": 0.52,
  "home_params": {
    "name": "Técnico Universitario",
    "expected_goals": 1.55,
    "expected_xg": 1.62,
    "expected_shots": 14.8,
    "sot_accuracy_rate": 0.34,
    "opponent_block_rate": 0.28,
    "expected_corners": 6.4,
    "expected_fouls": 12.0,
    "expected_cards": 2.2,
    "expected_goal_kicks": 6.8,
    "expected_throw_ins": 19.5,
    "expected_tackles": 14.5,
    "expected_passes": 460.0,
    "overdispersion_k": 7.5,
    "sample_n": 12,
    "xi_uncertainty": 0.05,
    "trailing_volume_boost": 1.18,
    "player_profiles": [
      {"player": "Bagner Delgado", "share": 0.24, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 85},
      {"player": "Luis Estupiñán", "share": 0.18, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 82},
      {"player": "Johan Bocanegra", "share": 0.16, "sot_rate": 0.31, "starter_confirmed": True, "expected_minutes": 78},
      {"player": "Diego Ledesma", "share": 0.12, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Matheo Castaño", "share": 0.10, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 90},
      {"player": "Jonathan Majao", "share": 0.06, "sot_rate": 0.25, "starter_confirmed": True, "expected_minutes": 90}
    ]
  },
  "away_params": {
    "name": "Manta FC",
    "expected_goals": 0.85,
    "expected_xg": 0.88,
    "expected_shots": 8.4,
    "sot_accuracy_rate": 0.36,
    "opponent_block_rate": 0.22,
    "expected_corners": 3.2,
    "expected_fouls": 14.5,
    "expected_cards": 2.8,
    "expected_goal_kicks": 8.8,
    "expected_throw_ins": 20.0,
    "expected_tackles": 18.0,
    "expected_passes": 330.0,
    "overdispersion_k": 8.0,
    "sample_n": 12,
    "xi_uncertainty": 0.05,
    "trailing_volume_boost": 1.10,
    "player_profiles": [
      {"player": "Jean Carlos Blanco", "share": 0.30, "sot_rate": 0.38, "starter_confirmed": True, "expected_minutes": 88},
      {"player": "Joaquín Vergés", "share": 0.25, "sot_rate": 0.40, "starter_confirmed": True, "expected_minutes": 90},
      {"player": "Robert Burbano", "share": 0.14, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 75},
      {"player": "Braian Ramírez", "share": 0.09, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Juan Jiménez", "share": 0.08, "sot_rate": 0.25, "starter_confirmed": True, "expected_minutes": 90},
      {"player": "Mateo Ortiz", "share": 0.06, "sot_rate": 0.25, "starter_confirmed": True, "expected_minutes": 90}
    ]
  },
  "nodes": [
    {
      "node_id": "N_CONTEXT_ALTITUDE_BELLAVISTA",
      "node_type": "context_environmental",
      "label": "Altitud 2.580 msnm Bellavista de Ambato: ventaja fisiológica y balística para el Rodillo Rojo ante rival costero (Manta, 6 msnm)",
      "epistemic_tag": "EXTRACTED",
      "payload": {"altitude_msnm": 2580, "origin_msnm": 6}
    },
    {
      "node_id": "N_TACTIC_USUCAR_PRESS_HIGH",
      "node_type": "tactical_system",
      "label": "Francisco Usúcar 4-2-3-1 de presión media-alta y circulación rápida exterior",
      "epistemic_tag": "EXTRACTED",
      "payload": {"possession": 0.57, "shots_home_avg": 14.6}
    },
    {
      "node_id": "N_TACTIC_DUARTE_LOW_BLOCK",
      "node_type": "tactical_system",
      "label": "Raúl Duarte 4-4-2 bloque bajo 30m reactivo cediendo iniciativa",
      "epistemic_tag": "EXTRACTED",
      "payload": {"possession": 0.43, "shots_away_avg": 8.4}
    },
    {
      "node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "node_type": "tactical_mechanism",
      "label": "Desbordes de Estupiñán y Bocanegra forzando centros rasos y desvíos a córner",
      "epistemic_tag": "EXTRACTED",
      "payload": {"corners_home_avg": 6.2}
    },
    {
      "node_id": "N_DUEL_SHOT_BLOCK_MANTA_BOX",
      "node_type": "tactical_mechanism",
      "label": "Bloqueo central de zaga Manta ante remates frontales de Bagner Delgado (opponent_block_rate 0.28)",
      "epistemic_tag": "EXTRACTED",
      "payload": {"block_rate": 0.28}
    },
    {
      "node_id": "N_PLAYER_DELGADO_VOLUME",
      "node_type": "player_profile",
      "label": "Bagner Delgado (Técnico Universitario): rematador central con 24% cuota de disparos",
      "epistemic_tag": "EXTRACTED",
      "payload": {"shot_share": 0.24, "sot_rate": 0.36}
    },
    {
      "node_id": "N_PLAYER_ESTUPINAN_CROSS",
      "node_type": "player_profile",
      "label": "Luis Estupiñán (Técnico Universitario): desborde 1v1 y centros constantes desde banda derecha",
      "epistemic_tag": "EXTRACTED",
      "payload": {"shot_share": 0.18, "sot_rate": 0.33}
    },
    {
      "node_id": "cat_01_1x2_home",
      "node_type": "market_target",
      "label": "1X2 - Técnico Universitario Ganador FT_90",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_02_double_chance_1x",
      "node_type": "market_target",
      "label": "Doble Oportunidad - Técnico Universitario o Empate (1X)",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_08_corners_home_over_4.5",
      "node_type": "market_target",
      "label": "Córners Técnico Universitario - Más de 4.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_08_corners_home_over_5.5",
      "node_type": "market_target",
      "label": "Córners Técnico Universitario - Más de 5.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_07_corners_over_8.5",
      "node_type": "market_target",
      "label": "Córners Totales - Más de 8.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_11_shots_home_over_13.5",
      "node_type": "market_target",
      "label": "Remates Técnico Universitario - Más de 13.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_14_shots_alt_home_over_11.5",
      "node_type": "market_target",
      "label": "Remates Alternativos Técnico - Más de 11.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_12_shots_away_under_9.5",
      "node_type": "market_target",
      "label": "Remates Manta FC - Menos de 9.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_15_shots_alt_away_under_10.5",
      "node_type": "market_target",
      "label": "Remates Alternativos Manta - Menos de 10.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_17_shots_delgado_over_2.5",
      "node_type": "market_target",
      "label": "Remates Bagner Delgado - Más de 2.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_17_shots_estupinan_over_1.5",
      "node_type": "market_target",
      "label": "Remates Luis Estupiñán - Más de 1.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_19_sot_away_under_3.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Manta FC - Menos de 3.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_22_sot_alt_away_under_4.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Alt Manta - Menos de 4.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_24_sot_delgado_over_0.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Bagner Delgado - Más de 0.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_25_saves_sanchez_over_3.5",
      "node_type": "market_target",
      "label": "Atajadas Félix Sánchez - Más de 3.5",
      "epistemic_tag": "CALCULATED"
    }
  ],
  "causal_edges": [
    {
      "source": "N_CONTEXT_ALTITUDE_BELLAVISTA",
      "target": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "relation": "enabled",
      "weight": 0.88,
      "epistemic_tag": "EXTRACTED",
      "why": "El desgaste físico de Manta en 2.580m a partir del 45' abre los costados defensivos para Técnico.",
      "counter_hypothesis": "Manta mantiene repliegue compacto sin desfondarse.",
      "sample_n": 12
    },
    {
      "source": "N_TACTIC_USUCAR_PRESS_HIGH",
      "target": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "La progresión por bandas de Estupiñán y Bocanegra fuerza centros desviados a saque de esquina.",
      "counter_hypothesis": "Ataques contenidos en el centro del campo.",
      "sample_n": 12
    },
    {
      "source": "N_PLAYER_ESTUPINAN_CROSS",
      "target": "cat_08_corners_home_over_4.5",
      "relation": "caused",
      "weight": 0.94,
      "epistemic_tag": "EXTRACTED",
      "why": "Los desbordes 1v1 de Estupiñán generan desvíos permanentes al córner (Técnico promedia 6.2 córners de local).",
      "counter_hypothesis": "Despejes laterales a saque de banda.",
      "sample_n": 12
    },
    {
      "source": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "target": "cat_08_corners_home_over_5.5",
      "relation": "caused",
      "weight": 0.90,
      "epistemic_tag": "EXTRACTED",
      "why": "El asedio exterior sostenido supera los 5 córners locales en el Bellavista.",
      "counter_hypothesis": "Gol rápido que enfríe el partido.",
      "sample_n": 12
    },
    {
      "source": "N_TACTIC_WIDE_FUNNEL_CORNERS",
      "target": "cat_07_corners_over_8.5",
      "relation": "caused",
      "weight": 0.93,
      "epistemic_tag": "EXTRACTED",
      "why": "El volumen de córners locales empuja la línea general por encima de 8.5.",
      "counter_hypothesis": "Manta no suma ningún córner.",
      "sample_n": 12
    },
    {
      "source": "N_DUEL_SHOT_BLOCK_MANTA_BOX",
      "target": "cat_11_shots_home_over_13.5",
      "relation": "caused",
      "weight": 0.91,
      "epistemic_tag": "EXTRACTED",
      "why": "El bloque de 30m de Manta acumula piernas en la frontal; bajo Opta, los tiros bloqueados suman como Remates Totales.",
      "counter_hypothesis": "Tiros que no logran salir de los pies de los delanteros.",
      "sample_n": 12
    },
    {
      "source": "N_TACTIC_USUCAR_PRESS_HIGH",
      "target": "cat_14_shots_alt_home_over_11.5",
      "relation": "caused",
      "weight": 0.95,
      "epistemic_tag": "EXTRACTED",
      "why": "Línea alternativa ultraconservadora garantizada por el promedio de 14.6 tiros de Técnico en casa.",
      "counter_hypothesis": "Partido anormalmente cerrado con menos de 12 tiros.",
      "sample_n": 12
    },
    {
      "source": "N_CONTEXT_ALTITUDE_BELLAVISTA",
      "target": "cat_12_shots_away_under_9.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Manta apenas promedia 8.4 remates fuera y la altitud merma su volumen ofensivo en el 2T.",
      "counter_hypothesis": "Contragolpes constantes con finalización rápida.",
      "sample_n": 12
    },
    {
      "source": "N_CONTEXT_ALTITUDE_BELLAVISTA",
      "target": "cat_19_sot_away_under_3.5",
      "relation": "caused",
      "weight": 0.91,
      "epistemic_tag": "EXTRACTED",
      "why": "Manta registra solo 2.7 tiros al arco por partido en la sierra, neutralizado por la zaga de Usúcar.",
      "counter_hypothesis": "Tiros libres directos peligrosos de Joaquín Vergés.",
      "sample_n": 12
    },
    {
      "source": "N_PLAYER_DELGADO_VOLUME",
      "target": "cat_17_shots_delgado_over_2.5",
      "relation": "caused",
      "weight": 0.91,
      "epistemic_tag": "EXTRACTED",
      "why": "Delgado concentra el 24% de los disparos del equipo con tiros desde media y corta distancia.",
      "counter_hypothesis": "Sustitución prematura en el minuto 65.",
      "sample_n": 12
    },
    {
      "source": "N_CONTEXT_ALTITUDE_BELLAVISTA",
      "target": "cat_01_1x2_home",
      "relation": "supports",
      "weight": 0.88,
      "epistemic_tag": "EXTRACTED",
      "why": "La ventaja física de localía a 2.580m y la necesidad urgente de puntos favorecen el triunfo del Rodillo Rojo.",
      "counter_hypothesis": "Empate 0-0 por falta de puntería.",
      "sample_n": 12
    },
    {
      "source": "N_CONTEXT_ALTITUDE_BELLAVISTA",
      "target": "cat_02_double_chance_1x",
      "relation": "supports",
      "weight": 0.94,
      "epistemic_tag": "EXTRACTED",
      "why": "Técnico Universitario tiene una tasa superior al 80% de no perder en casa frente a equipos de la costa.",
      "counter_hypothesis": "Victoria sorpresiva de Manta.",
      "sample_n": 12
    }
  ],
  "offers": [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Técnico Universitario", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.67, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.65, "stress_test_survival": 0.66},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Manta FC", "target": "away", "direction": "2", "line": None, "odds_decimal": 4.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.45, "stress_test_survival": 0.40},
    {"selection_key": "cat_02_double_chance_1x", "category_id": "02", "market_title": "Doble Oportunidad - Técnico Universitario o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_02_double_chance_12", "category_id": "02", "market_title": "Doble Oportunidad - Técnico Universitario o Manta (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.76},
    {"selection_key": "cat_02_double_chance_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Manta (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.55, "stress_test_survival": 0.52},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "Empate No Cuenta (DNB) - Técnico Universitario", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "Empate No Cuenta (DNB) - Manta FC", "target": "away", "direction": "2", "line": None, "odds_decimal": 3.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.45, "stress_test_survival": 0.42},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Equipos Marcan - Sí", "target": "both", "direction": "yes", "line": None, "odds_decimal": 1.90, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.65, "stress_test_survival": 0.62},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Equipos Marcan - No", "target": "both", "direction": "no", "line": None, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Total de Goles - Más de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.70, "stress_test_survival": 0.68},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Total de Goles - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_05_goals_over_1.5", "category_id": "05", "market_title": "Total de Goles - Más de 1.5", "target": "total", "direction": "over", "line": 1.5, "odds_decimal": 1.30, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.85, "stress_test_survival": 0.84},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Total de Goles - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_06_ah_home_minus_0.75", "category_id": "06", "market_title": "Hándicap Asiático - Técnico Universitario -0.75", "target": "home", "direction": "home", "line": -0.75, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_06_ah_home_minus_1.0", "category_id": "06", "market_title": "Hándicap Asiático - Técnico Universitario -1.0", "target": "home", "direction": "home", "line": -1.0, "odds_decimal": 2.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.74, "stress_test_survival": 0.72},
    {"selection_key": "cat_06_ah_away_plus_1.0", "category_id": "06", "market_title": "Hándicap Asiático - Manta FC +1.0", "target": "away", "direction": "away", "line": 1.0, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.75, "stress_test_survival": 0.73},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Córners Totales - Más de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_07_corners_under_9.5", "category_id": "07", "market_title": "Córners Totales - Menos de 9.5", "target": "total", "direction": "under", "line": 9.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.72, "stress_test_survival": 0.70},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Córners Totales - Más de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.89, "stress_test_survival": 0.87},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Córners Técnico Universitario - Más de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Córners Técnico Universitario - Más de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.94, "stress_test_survival": 0.92},
    {"selection_key": "cat_08_corners_away_under_3.5", "category_id": "08", "market_title": "Córners Manta FC - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.86, "stress_test_survival": 0.84},
    {"selection_key": "cat_09_cards_over_5.5", "category_id": "09", "market_title": "Tarjetas Totales - Más de 5.5", "target": "total", "direction": "over", "line": 5.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_10_cards_home_over_2.5", "category_id": "10", "market_title": "Tarjetas Técnico Universitario - Más de 2.5", "target": "home", "direction": "over", "line": 2.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.77},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas Manta FC - Más de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_11_shots_home_over_13.5", "category_id": "11", "market_title": "Remates Técnico Universitario - Más de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.92, "stress_test_survival": 0.90},
    {"selection_key": "cat_11_shots_home_over_14.5", "category_id": "11", "market_title": "Remates Técnico Universitario - Más de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 2.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_12_shots_away_under_9.5", "category_id": "12", "market_title": "Remates Manta FC - Menos de 9.5", "target": "away", "direction": "under", "line": 9.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_12_shots_away_under_8.5", "category_id": "12", "market_title": "Remates Manta FC - Menos de 8.5", "target": "away", "direction": "under", "line": 8.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_13_shots_total_over_22.5", "category_id": "13", "market_title": "Remates Totales - Más de 22.5", "target": "total", "direction": "over", "line": 22.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.83, "stress_test_survival": 0.81},
    {"selection_key": "cat_14_shots_alt_home_over_11.5", "category_id": "14", "market_title": "Remates Alternativos Técnico - Más de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.95, "stress_test_survival": 0.93},
    {"selection_key": "cat_15_shots_alt_away_under_10.5", "category_id": "15", "market_title": "Remates Alternativos Manta - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_16_shots_alt_total_under_25.5", "category_id": "16", "market_title": "Remates Alternativos Totales - Menos de 25.5", "target": "total", "direction": "under", "line": 25.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_17_shots_delgado_over_2.5", "category_id": "17", "market_title": "Remates Bagner Delgado - Más de 2.5", "target": "Bagner Delgado", "player_name": "Bagner Delgado", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_17_shots_estupinan_over_1.5", "category_id": "17", "market_title": "Remates Luis Estupiñán - Más de 1.5", "target": "Luis Estupiñán", "player_name": "Luis Estupiñán", "direction": "over", "line": 1.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.89, "stress_test_survival": 0.87},
    {"selection_key": "cat_17_shots_blanco_over_1.5", "category_id": "17", "market_title": "Remates Jean Carlos Blanco - Más de 1.5", "target": "Jean Carlos Blanco", "player_name": "Jean Carlos Blanco", "direction": "over", "line": 1.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.74, "stress_test_survival": 0.72},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco Técnico Universitario - Más de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.86, "stress_test_survival": 0.84},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco Manta FC - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_20_sot_total_over_7.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Más de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.83, "stress_test_survival": 0.81},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Técnico - Más de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt Manta - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.38, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_23_sot_alt_total_over_6.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Más de 6.5", "target": "total", "direction": "over", "line": 6.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_24_sot_delgado_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Bagner Delgado - Más de 0.5", "target": "Bagner Delgado", "player_name": "Bagner Delgado", "direction": "over", "line": 0.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.89, "stress_test_survival": 0.87},
    {"selection_key": "cat_24_sot_estupinan_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Luis Estupiñán - Más de 0.5", "target": "Luis Estupiñán", "player_name": "Luis Estupiñán", "direction": "over", "line": 0.5, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.87, "stress_test_survival": 0.85},
    {"selection_key": "cat_25_saves_sanchez_over_3.5", "category_id": "25", "market_title": "Atajadas Félix Sánchez - Más de 3.5", "target": "away", "player_name": "Félix Sánchez", "direction": "over", "line": 3.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_26_fouls_total_over_25.5", "category_id": "26", "market_title": "Faltas Totales - Más de 25.5", "target": "total", "direction": "over", "line": 25.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_27_fouls_home_over_11.5", "category_id": "27", "market_title": "Faltas Técnico Universitario - Más de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.77},
    {"selection_key": "cat_28_fouls_away_over_13.5", "category_id": "28", "market_title": "Faltas Manta FC - Más de 13.5", "target": "away", "direction": "over", "line": 13.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.81},
    {"selection_key": "cat_29_gkicks_home_under_6.5", "category_id": "29", "market_title": "Saques de Meta Técnico - Menos de 6.5", "target": "home", "direction": "under", "line": 6.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_30_gkicks_away_over_8.5", "category_id": "30", "market_title": "Saques de Meta Manta FC - Más de 8.5", "target": "away", "direction": "over", "line": 8.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.83, "stress_test_survival": 0.82},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Más de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.79, "stress_test_survival": 0.78},
    {"selection_key": "cat_32_throwins_home_over_18.5", "category_id": "32", "market_title": "Saques de Banda Técnico - Más de 18.5", "target": "home", "direction": "over", "line": 18.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.76, "stress_test_survival": 0.75},
    {"selection_key": "cat_33_throwins_away_over_16.5", "category_id": "33", "market_title": "Saques de Banda Manta FC - Más de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.75, "stress_test_survival": 0.74},
    {"selection_key": "cat_34_throwins_total_over_37.5", "category_id": "34", "market_title": "Saques de Banda Totales - Más de 37.5", "target": "total", "direction": "over", "line": 37.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.77, "stress_test_survival": 0.76},
    {"selection_key": "cat_35_tackles_home_over_13.5", "category_id": "35", "market_title": "Entradas Técnico Universitario - Más de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.77, "stress_test_survival": 0.76},
    {"selection_key": "cat_36_tackles_away_over_16.5", "category_id": "36", "market_title": "Entradas Manta FC - Más de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_37_tackles_total_over_29.5", "category_id": "37", "market_title": "Entradas Totales - Más de 29.5", "target": "total", "direction": "over", "line": 29.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_38_passes_home_over_400.5", "category_id": "38", "market_title": "Pases Técnico Universitario - Más de 400.5", "target": "home", "direction": "over", "line": 400.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.81},
    {"selection_key": "cat_39_passes_away_under_330.5", "category_id": "39", "market_title": "Pases Manta FC - Menos de 330.5", "target": "away", "direction": "under", "line": 330.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.83},
    {"selection_key": "cat_40_passes_total_over_720.5", "category_id": "40", "market_title": "Pases Totales - Más de 720.5", "target": "total", "direction": "over", "line": 720.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79}
  ]
}

out_file = run_dir / "input_bundle.json"
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(bundle, f, indent=2, ensure_ascii=False)

print(f"input_bundle.json generated: {len(bundle['offers'])} offers, {len(bundle['nodes'])} nodes, {len(bundle['causal_edges'])} edges.")
