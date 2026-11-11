import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261109_6678cb7cfa")

bundle = {
  "fixture_id": "fix_fratria_vs_sportist_svoge_2026-11-09",
  "run_id": "run_20261109_6678cb7cfa",
  "seed": 42,
  "n_sims": 5000,
  "min_robustness_threshold": 0.52,
  "home_params": {
    "name": "FC Fratria",
    "expected_goals": 1.55,
    "expected_xg": 1.48,
    "expected_shots": 14.8,
    "sot_accuracy_rate": 0.34,
    "opponent_block_rate": 0.32,
    "expected_corners": 6.5,
    "expected_fouls": 11.2,
    "expected_cards": 1.8,
    "expected_goal_kicks": 6.5,
    "expected_throw_ins": 19.0,
    "expected_tackles": 15.0,
    "expected_passes": 480.0,
    "overdispersion_k": 8.0,
    "sample_n": 10,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.15,
    "player_profiles": [
      {"player": "Georgi Trifonov", "share": 0.24, "sot_rate": 0.42, "starter_confirmed": True, "expected_minutes": 85},
      {"player": "Vladyslav Vakula", "share": 0.21, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 90},
      {"player": "Denislav Angelov", "share": 0.16, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 75},
      {"player": "Iliyan Kapitanov", "share": 0.10, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Rumen Rumenov", "share": 0.09, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 80},
      {"player": "Timur Korablin", "share": 0.08, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 85}
    ]
  },
  "away_params": {
    "name": "Sportist Svoge",
    "expected_goals": 0.55,
    "expected_xg": 0.52,
    "expected_shots": 7.2,
    "sot_accuracy_rate": 0.28,
    "opponent_block_rate": 0.20,
    "expected_corners": 2.8,
    "expected_fouls": 14.5,
    "expected_cards": 2.6,
    "expected_goal_kicks": 9.8,
    "expected_throw_ins": 17.5,
    "expected_tackles": 18.2,
    "expected_passes": 310.0,
    "overdispersion_k": 8.0,
    "sample_n": 10,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.08,
    "player_profiles": [
      {"player": "Dimitar Zakonov", "share": 0.30, "sot_rate": 0.32, "starter_confirmed": True, "expected_minutes": 90},
      {"player": "Clifford Jourson", "share": 0.25, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 85},
      {"player": "Junior Nzila", "share": 0.09, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 80},
      {"player": "Martin Krastev", "share": 0.09, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 70},
      {"player": "Antonio Popov", "share": 0.08, "sot_rate": 0.25, "starter_confirmed": True, "expected_minutes": 75}
    ]
  },
  "nodes": [
    {
      "node_id": "N_COACH_RODE",
      "node_type": "coach_regime",
      "label": "Renārs Rode (DT Fratria): 4-2-3-1 posesión 56% y PPDA 10.5 con juego asociativo",
      "epistemic_tag": "EXTRACTED",
      "payload": {"possession": 0.56, "ppda": 10.5}
    },
    {
      "node_id": "N_COACH_SIRAKOV",
      "node_type": "coach_regime",
      "label": "Zahari Sirakov (DT Svoge): 5-3-2 bloque bajo 25-30m PPDA 14.2 ultradefensivo fuera de casa",
      "epistemic_tag": "EXTRACTED",
      "payload": {"possession": 0.44, "ppda": 14.2}
    },
    {
      "node_id": "N_TACTIC_SVOGE_LOW_BLOCK",
      "node_type": "tactical_system",
      "label": "Bloque bajo Svoge con alta tasa de rechaces frontales y desvíos (opponent_block_rate 0.32)",
      "epistemic_tag": "EXTRACTED",
      "payload": {"block_rate": 0.32}
    },
    {
      "node_id": "N_TACTIC_FRATRIA_WIDE_OVERLOAD",
      "node_type": "tactical_system",
      "label": "Desdoblamiento exterior Fratria con Vakula y Angelov generando centros y saques de esquina",
      "epistemic_tag": "EXTRACTED",
      "payload": {"crosses_pg": 18.5, "corners_pg": 5.6}
    },
    {
      "node_id": "N_H2H_FRATRIA_DOMINANCE",
      "node_type": "historical_precedent",
      "label": "Dominio H2H absoluto Fratria: 4 victorias en 4 duelos directos oficiales (3-0, 2-1, 2-0, 1-0)",
      "epistemic_tag": "EXTRACTED",
      "payload": {"h2h_wins_ratio": 1.0, "aggregate_score": "8-1"}
    },
    {
      "node_id": "N_SVOGE_AWAY_STERILITY",
      "node_type": "context_asymmetry",
      "label": "Esterilidad ofensiva fuera de casa de Svoge: 0V-3E-4D con solo 3 goles anotados en 7 salidas",
      "epistemic_tag": "EXTRACTED",
      "payload": {"away_goals_pg": 0.43, "away_shots_pg": 6.9}
    },
    {
      "node_id": "N_PLAYER_TRIFONOV",
      "node_type": "player_profile",
      "label": "Georgi Trifonov (ST Fratria): 24% cuota rematadora, 42% precisión SOT",
      "epistemic_tag": "EXTRACTED",
      "payload": {"shot_share": 0.24, "sot_rate": 0.42}
    },
    {
      "node_id": "N_PLAYER_VAKULA",
      "node_type": "player_profile",
      "label": "Vladyslav Vakula (AML Fratria): 21% cuota rematadora, desborde 1v1 y disparos desde el vértice",
      "epistemic_tag": "EXTRACTED",
      "payload": {"shot_share": 0.21, "sot_rate": 0.33}
    },
    {
      "node_id": "cat_01_1x2_home",
      "node_type": "market_target",
      "label": "1X2 - FC Fratria Ganador FT_90",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_01_1x2_away",
      "node_type": "market_target",
      "label": "1X2 - Sportist Svoge Ganador FT_90",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_02_double_chance_1x",
      "node_type": "market_target",
      "label": "Doble Oportunidad - FC Fratria o Empate (1X)",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_08_corners_home_over_4.5",
      "node_type": "market_target",
      "label": "Córners FC Fratria - Más de 4.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_08_corners_home_over_5.5",
      "node_type": "market_target",
      "label": "Córners FC Fratria - Más de 5.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_11_shots_home_over_11.5",
      "node_type": "market_target",
      "label": "Remates FC Fratria - Más de 11.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_12_shots_away_under_8.5",
      "node_type": "market_target",
      "label": "Remates Sportist Svoge - Menos de 8.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_14_shots_alt_home_over_9.5",
      "node_type": "market_target",
      "label": "Remates Alternativos Fratria - Más de 9.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_15_shots_alt_away_under_9.5",
      "node_type": "market_target",
      "label": "Remates Alternativos Svoge - Menos de 9.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_17_shots_vakula_over_2.5",
      "node_type": "market_target",
      "label": "Remates Vladyslav Vakula - Más de 2.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_17_shots_trifonov_over_2.5",
      "node_type": "market_target",
      "label": "Remates Georgi Trifonov - Más de 2.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_18_sot_home_over_4.5",
      "node_type": "market_target",
      "label": "Tiros al Arco FC Fratria - Más de 4.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_19_sot_away_under_2.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Sportist Svoge - Menos de 2.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_21_sot_alt_home_over_3.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Alt Fratria - Más de 3.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_24_sot_trifonov_over_0.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Georgi Trifonov - Más de 0.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_24_sot_vakula_over_0.5",
      "node_type": "market_target",
      "label": "Tiros al Arco Vladyslav Vakula - Más de 0.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_07_corners_over_8.5",
      "node_type": "market_target",
      "label": "Córners Totales - Más de 8.5",
      "epistemic_tag": "CALCULATED"
    },
    {
      "node_id": "cat_05_goals_under_2.5",
      "node_type": "market_target",
      "label": "Total de Goles - Menos de 2.5",
      "epistemic_tag": "CALCULATED"
    }
  ],
  "causal_edges": [
    {
      "source": "N_COACH_RODE",
      "target": "N_TACTIC_FRATRIA_WIDE_OVERLOAD",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Rode implementa un esquema 4-2-3-1 con amplitud obligatoria de extremos para desbordar bloques cerrados.",
      "counter_hypothesis": "Juego directo precipitado por el centro.",
      "sample_n": 10
    },
    {
      "source": "N_COACH_SIRAKOV",
      "target": "N_TACTIC_SVOGE_LOW_BLOCK",
      "relation": "caused",
      "weight": 0.94,
      "epistemic_tag": "EXTRACTED",
      "why": "Sirakov repliega a Svoge en 5-3-2 en campo propio a 25m de su arco para rascar empates fuera de casa.",
      "counter_hypothesis": "Presión adelantada agresiva en salida rival.",
      "sample_n": 10
    },
    {
      "source": "N_TACTIC_SVOGE_LOW_BLOCK",
      "target": "cat_12_shots_away_under_8.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "El repliegue masivo deja a Zakonov aislado y reduce el volumen ofensivo de Svoge fuera de casa a menos de 7 remates.",
      "counter_hypothesis": "Transiciones rápidas con acierto pleno en contragolpe.",
      "sample_n": 10
    },
    {
      "source": "N_SVOGE_AWAY_STERILITY",
      "target": "cat_12_shots_away_under_8.5",
      "relation": "caused",
      "weight": 0.94,
      "epistemic_tag": "EXTRACTED",
      "why": "Svoge promedia solo 6.9 tiros por partido como visitante en la temporada y acumula 0 victorias fuera.",
      "counter_hypothesis": "Reacción de orgullo anotando múltiples ocasiones.",
      "sample_n": 7
    },
    {
      "source": "N_SVOGE_AWAY_STERILITY",
      "target": "cat_19_sot_away_under_2.5",
      "relation": "caused",
      "weight": 0.93,
      "epistemic_tag": "EXTRACTED",
      "why": "Svoge apenas promedia 1.8 tiros a puerta por partido de visitante en 7 salidas (solo 3 goles marcados).",
      "counter_hypothesis": "Tiros libres directos o penaltis que sumen SOT.",
      "sample_n": 7
    },
    {
      "source": "N_TACTIC_FRATRIA_WIDE_OVERLOAD",
      "target": "cat_08_corners_home_over_4.5",
      "relation": "caused",
      "weight": 0.94,
      "epistemic_tag": "EXTRACTED",
      "why": "El desborde reiterado de Vakula y Angelov por las bandas genera despejes de la zaga de Svoge a saque de esquina (Fratria promedia 5.6 corners de local).",
      "counter_hypothesis": "Despejes laterales a banda o intercepciones aéreas del arquero.",
      "sample_n": 10
    },
    {
      "source": "N_TACTIC_FRATRIA_WIDE_OVERLOAD",
      "target": "cat_08_corners_home_over_5.5",
      "relation": "caused",
      "weight": 0.91,
      "epistemic_tag": "EXTRACTED",
      "why": "La persistencia en 0-0 ante el bloque bajo de Svoge eleva el volumen de tiros bloqueados y córners locales por encima de 5.",
      "counter_hypothesis": "Gol rápido local que aminore la insistencia por bandas.",
      "sample_n": 10
    },
    {
      "source": "N_TACTIC_FRATRIA_WIDE_OVERLOAD",
      "target": "cat_11_shots_home_over_11.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "El asedio posicional con más del 56% de posesión permite a Fratria superar con holgura los 12 remates totales en Albena.",
      "counter_hypothesis": "Interrupciones reiteradas por faltas tácticas de Svoge.",
      "sample_n": 10
    },
    {
      "source": "N_TACTIC_FRATRIA_WIDE_OVERLOAD",
      "target": "cat_14_shots_alt_home_over_9.5",
      "relation": "caused",
      "weight": 0.95,
      "epistemic_tag": "EXTRACTED",
      "why": "Línea alternativa ultraconservadora garantizada por el caudal ofensivo sostenido de Fratria.",
      "counter_hypothesis": "Partido atípico con menos de 10 remates de Fratria.",
      "sample_n": 10
    },
    {
      "source": "N_SVOGE_AWAY_STERILITY",
      "target": "cat_15_shots_alt_away_under_9.5",
      "relation": "caused",
      "weight": 0.95,
      "epistemic_tag": "EXTRACTED",
      "why": "Svoge solo ha superado los 9 remates en 1 de 7 salidas en toda la temporada.",
      "counter_hypothesis": "Goleada en contra que fuerce a Svoge a rematar a la desesperada.",
      "sample_n": 7
    },
    {
      "source": "N_PLAYER_VAKULA",
      "target": "cat_17_shots_vakula_over_2.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Vakula asume el 21% de los remates de Fratria (3.1 remates/90) y encara permanentemente desde la izquierda.",
      "counter_hypothesis": "Sustitución prematura en el minuto 60.",
      "sample_n": 10
    },
    {
      "source": "N_PLAYER_TRIFONOV",
      "target": "cat_17_shots_trifonov_over_2.5",
      "relation": "caused",
      "weight": 0.92,
      "epistemic_tag": "EXTRACTED",
      "why": "Trifonov es la referencia terminal de área de Fratria con 24% de remates del equipo (3.5 tiros/90 de local).",
      "counter_hypothesis": "Aislamiento ante los tres centrales de Svoge.",
      "sample_n": 10
    },
    {
      "source": "N_H2H_FRATRIA_DOMINANCE",
      "target": "cat_01_1x2_home",
      "relation": "supports",
      "weight": 0.93,
      "epistemic_tag": "EXTRACTED",
      "why": "Fratria ha ganado los 4 duelos directos oficiales previos ante Sportist Svoge de forma consecutiva.",
      "counter_hypothesis": "Ruptura estadística de la serie con empate de Svoge.",
      "sample_n": 4
    },
    {
      "source": "N_H2H_FRATRIA_DOMINANCE",
      "target": "cat_02_double_chance_1x",
      "relation": "supports",
      "weight": 0.96,
      "epistemic_tag": "EXTRACTED",
      "why": "Fratria nunca ha cedido puntos ante Sportist Svoge en competiciones oficiales (4 victorias en 4 PJ).",
      "counter_hypothesis": "Victoria histórica de Svoge.",
      "sample_n": 4
    },
    {
      "source": "N_TACTIC_SVOGE_LOW_BLOCK",
      "target": "cat_01_1x2_away",
      "relation": "contradicts",
      "weight": 0.93,
      "epistemic_tag": "EXTRACTED",
      "why": "El planteamiento pasivo y la carencia de gol fuera de casa (3 goles en 7 PJ) frustran las opciones de victoria visitante de Svoge.",
      "counter_hypothesis": "Gol milagroso a balón parado y resistencia en el 90+.",
      "sample_n": 14
    },
    {
      "source": "N_COACH_RODE",
      "target": "cat_01_1x2_home",
      "relation": "supports",
      "weight": 0.88,
      "epistemic_tag": "EXTRACTED",
      "why": "Rode consolida una estructura de 4 victorias y 2 empates en 7 partidos de local en Vtora Liga.",
      "counter_hypothesis": "Empate sin goles.",
      "sample_n": 10
    }
  ],
  "offers": [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - FC Fratria", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.37, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 4.33, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.65, "stress_test_survival": 0.66},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Sportist Svoge", "target": "away", "direction": "2", "line": None, "odds_decimal": 9.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.35, "stress_test_survival": 0.30},
    {"selection_key": "cat_02_double_chance_1x", "category_id": "02", "market_title": "Doble Oportunidad - Fratria o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.07, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.94, "stress_test_survival": 0.92},
    {"selection_key": "cat_02_double_chance_12", "category_id": "02", "market_title": "Doble Oportunidad - Fratria o Svoge (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.18, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_02_double_chance_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Svoge (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 2.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.52, "stress_test_survival": 0.50},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "Empate No Cuenta (DNB) - FC Fratria", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.11, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.92, "stress_test_survival": 0.90},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "Empate No Cuenta (DNB) - Sportist Svoge", "target": "away", "direction": "2", "line": None, "odds_decimal": 6.20, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.38, "stress_test_survival": 0.35},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Equipos Marcan - Sí", "target": "both", "direction": "yes", "line": None, "odds_decimal": 2.20, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.55, "stress_test_survival": 0.52},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Equipos Marcan - No", "target": "both", "direction": "no", "line": None, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Total de Goles - Más de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.70, "stress_test_survival": 0.68},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Total de Goles - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.91, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.78},
    {"selection_key": "cat_05_goals_over_1.5", "category_id": "05", "market_title": "Total de Goles - Más de 1.5", "target": "total", "direction": "over", "line": 1.5, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.86, "stress_test_survival": 0.85},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Total de Goles - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.30, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.89, "stress_test_survival": 0.88},
    {"selection_key": "cat_06_ah_home_minus_1.0", "category_id": "06", "market_title": "Hándicap Asiático - FC Fratria -1.0", "target": "home", "direction": "home", "line": -1.0, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_06_ah_home_minus_1.5", "category_id": "06", "market_title": "Hándicap Asiático - FC Fratria -1.5", "target": "home", "direction": "home", "line": -1.5, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.74, "stress_test_survival": 0.72},
    {"selection_key": "cat_06_ah_away_plus_1.5", "category_id": "06", "market_title": "Hándicap Asiático - Sportist Svoge +1.5", "target": "away", "direction": "away", "line": 1.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.75, "stress_test_survival": 0.74},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Córners Totales - Más de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_07_corners_under_8.5", "category_id": "07", "market_title": "Córners Totales - Menos de 8.5", "target": "total", "direction": "under", "line": 8.5, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.65, "stress_test_survival": 0.63},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Córners Totales - Más de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.76},
    {"selection_key": "cat_07_corners_under_9.5", "category_id": "07", "market_title": "Córners Totales - Menos de 9.5", "target": "total", "direction": "under", "line": 9.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.74, "stress_test_survival": 0.72},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Córners FC Fratria - Más de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Córners FC Fratria - Más de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.86, "stress_test_survival": 0.84},
    {"selection_key": "cat_08_corners_away_under_3.5", "category_id": "08", "market_title": "Córners Sportist Svoge - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_09_cards_over_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Más de 4.5", "target": "total", "direction": "over", "line": 4.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.76, "stress_test_survival": 0.75},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas Sportist Svoge - Más de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_11_shots_home_over_11.5", "category_id": "11", "market_title": "Remates FC Fratria - Más de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_11_shots_home_over_12.5", "category_id": "11", "market_title": "Remates FC Fratria - Más de 12.5", "target": "home", "direction": "over", "line": 12.5, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_12_shots_away_under_8.5", "category_id": "12", "market_title": "Remates Sportist Svoge - Menos de 8.5", "target": "away", "direction": "under", "line": 8.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_12_shots_away_under_7.5", "category_id": "12", "market_title": "Remates Sportist Svoge - Menos de 7.5", "target": "away", "direction": "under", "line": 7.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.81, "stress_test_survival": 0.79},
    {"selection_key": "cat_13_shots_total_over_19.5", "category_id": "13", "market_title": "Remates Totales - Más de 19.5", "target": "total", "direction": "over", "line": 19.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_14_shots_alt_home_over_9.5", "category_id": "14", "market_title": "Remates Alternativos Fratria - Más de 9.5", "target": "home", "direction": "over", "line": 9.5, "odds_decimal": 1.38, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.94, "stress_test_survival": 0.92},
    {"selection_key": "cat_14_shots_alt_home_over_10.5", "category_id": "14", "market_title": "Remates Alternativos Fratria - Más de 10.5", "target": "home", "direction": "over", "line": 10.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.92, "stress_test_survival": 0.90},
    {"selection_key": "cat_15_shots_alt_away_under_9.5", "category_id": "15", "market_title": "Remates Alternativos Svoge - Menos de 9.5", "target": "away", "direction": "under", "line": 9.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.94, "stress_test_survival": 0.92},
    {"selection_key": "cat_16_shots_alt_total_under_22.5", "category_id": "16", "market_title": "Remates Alternativos Totales - Menos de 22.5", "target": "total", "direction": "under", "line": 22.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.85, "stress_test_survival": 0.84},
    {"selection_key": "cat_17_shots_vakula_over_2.5", "category_id": "17", "market_title": "Remates Vladyslav Vakula - Más de 2.5", "target": "Vladyslav Vakula", "player_name": "Vladyslav Vakula", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.92, "stress_test_survival": 0.90},
    {"selection_key": "cat_17_shots_trifonov_over_2.5", "category_id": "17", "market_title": "Remates Georgi Trifonov - Más de 2.5", "target": "Georgi Trifonov", "player_name": "Georgi Trifonov", "direction": "over", "line": 2.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_17_shots_zakonov_over_1.5", "category_id": "17", "market_title": "Remates Dimitar Zakonov - Más de 1.5", "target": "Dimitar Zakonov", "player_name": "Dimitar Zakonov", "direction": "over", "line": 1.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.75, "stress_test_survival": 0.74},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco FC Fratria - Más de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.82},
    {"selection_key": "cat_19_sot_away_under_2.5", "category_id": "19", "market_title": "Tiros al Arco Sportist Svoge - Menos de 2.5", "target": "away", "direction": "under", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.91, "stress_test_survival": 0.89},
    {"selection_key": "cat_20_sot_total_over_6.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Más de 6.5", "target": "total", "direction": "over", "line": 6.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.80},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Fratria - Más de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.90, "stress_test_survival": 0.88},
    {"selection_key": "cat_22_sot_alt_away_under_3.5", "category_id": "22", "market_title": "Tiros al Arco Alt Svoge - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.93, "stress_test_survival": 0.91},
    {"selection_key": "cat_23_sot_alt_total_over_5.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Más de 5.5", "target": "total", "direction": "over", "line": 5.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_24_sot_vakula_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Vladyslav Vakula - Más de 0.5", "target": "Vladyslav Vakula", "player_name": "Vladyslav Vakula", "direction": "over", "line": 0.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.89, "stress_test_survival": 0.87},
    {"selection_key": "cat_24_sot_trifonov_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Georgi Trifonov - Más de 0.5", "target": "Georgi Trifonov", "player_name": "Georgi Trifonov", "direction": "over", "line": 0.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.88, "stress_test_survival": 0.86},
    {"selection_key": "cat_25_saves_debarliev_over_2.5", "category_id": "25", "market_title": "Atajadas Petar Debarliev - Más de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "starter_projected": True, "tactical_support_score": 0.87, "stress_test_survival": 0.85},
    {"selection_key": "cat_26_fouls_total_over_22.5", "category_id": "26", "market_title": "Faltas Totales - Más de 22.5", "target": "total", "direction": "over", "line": 22.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_27_fouls_home_over_10.5", "category_id": "27", "market_title": "Faltas FC Fratria - Más de 10.5", "target": "home", "direction": "over", "line": 10.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.77, "stress_test_survival": 0.76},
    {"selection_key": "cat_28_fouls_away_over_12.5", "category_id": "28", "market_title": "Faltas Sportist Svoge - Más de 12.5", "target": "away", "direction": "over", "line": 12.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.81, "stress_test_survival": 0.80},
    {"selection_key": "cat_29_gkicks_home_under_6.5", "category_id": "29", "market_title": "Saques de Meta Fratria - Menos de 6.5", "target": "home", "direction": "under", "line": 6.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_30_gkicks_away_over_7.5", "category_id": "30", "market_title": "Saques de Meta Svoge - Más de 7.5", "target": "away", "direction": "over", "line": 7.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.82, "stress_test_survival": 0.81},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Más de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.77},
    {"selection_key": "cat_32_throwins_home_over_18.5", "category_id": "32", "market_title": "Saques de Banda Fratria - Más de 18.5", "target": "home", "direction": "over", "line": 18.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.76, "stress_test_survival": 0.75},
    {"selection_key": "cat_33_throwins_away_over_16.5", "category_id": "33", "market_title": "Saques de Banda Svoge - Más de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.75, "stress_test_survival": 0.74},
    {"selection_key": "cat_34_throwins_total_over_36.5", "category_id": "34", "market_title": "Saques de Banda Totales - Más de 36.5", "target": "total", "direction": "over", "line": 36.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.77, "stress_test_survival": 0.76},
    {"selection_key": "cat_35_tackles_home_over_14.5", "category_id": "35", "market_title": "Entradas FC Fratria - Más de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.78, "stress_test_survival": 0.77},
    {"selection_key": "cat_36_tackles_away_over_16.5", "category_id": "36", "market_title": "Entradas Sportist Svoge - Más de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.81, "stress_test_survival": 0.80},
    {"selection_key": "cat_37_tackles_total_over_28.5", "category_id": "37", "market_title": "Entradas Totales - Más de 28.5", "target": "total", "direction": "over", "line": 28.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79},
    {"selection_key": "cat_38_passes_home_over_420.5", "category_id": "38", "market_title": "Pases FC Fratria - Más de 420.5", "target": "home", "direction": "over", "line": 420.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.84, "stress_test_survival": 0.83},
    {"selection_key": "cat_39_passes_away_under_340.5", "category_id": "39", "market_title": "Pases Sportist Svoge - Menos de 340.5", "target": "away", "direction": "under", "line": 340.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.85, "stress_test_survival": 0.84},
    {"selection_key": "cat_40_passes_total_over_740.5", "category_id": "40", "market_title": "Pases Totales - Más de 740.5", "target": "total", "direction": "over", "line": 740.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "is_synthetic_test": False, "dnp_rule_verified": True, "tactical_support_score": 0.80, "stress_test_survival": 0.79}
  ]
}

out_file = run_dir / "input_bundle.json"
with open(out_file, "w", encoding="utf-8") as f:
    json.dump(bundle, f, indent=2, ensure_ascii=False)

print(f"input_bundle.json generated: {len(bundle['offers'])} offers, {len(bundle['nodes'])} nodes, {len(bundle['causal_edges'])} edges.")
