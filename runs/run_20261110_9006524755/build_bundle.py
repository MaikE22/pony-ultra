import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261110_9006524755")
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "UD Las Palmas",
    "expected_goals": 1.48,
    "expected_xg": 1.42,
    "expected_shots": 12.6,
    "sot_accuracy_rate": 0.358,
    "opponent_block_rate": 0.29,
    "expected_corners": 5.5,
    "expected_fouls": 12.2,
    "expected_cards": 2.1,
    "expected_goal_kicks": 6.5,
    "expected_throw_ins": 19.5,
    "expected_tackles": 14.8,
    "expected_passes": 515.0,
    "overdispersion_k": 8.5,
    "sample_n": 12,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.20,
    "referee_discipline_multiplier": 1.10,
    "player_profiles": [
        {"player": "Jese Rodriguez", "position": "CF", "share": 0.22, "sot_rate": 0.40, "starter_confirmed": True, "expected_minutes": 76},
        {"player": "Manu Fuster", "position": "LW", "share": 0.19, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 84},
        {"player": "Ivan Jaime", "position": "AM", "share": 0.16, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Taisei Miyashiro", "position": "RW", "share": 0.14, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 75},
        {"player": "Kirian Rodriguez", "position": "CM", "share": 0.11, "sot_rate": 0.31, "starter_confirmed": True, "expected_minutes": 88}
    ]
}

away_params = {
    "name": "CD Eldense",
    "expected_goals": 0.78,
    "expected_xg": 0.82,
    "expected_shots": 7.8,
    "sot_accuracy_rate": 0.315,
    "opponent_block_rate": 0.22,
    "expected_corners": 3.2,
    "expected_fouls": 14.4,
    "expected_cards": 3.1,
    "expected_goal_kicks": 8.8,
    "expected_throw_ins": 19.8,
    "expected_tackles": 17.4,
    "expected_passes": 335.0,
    "overdispersion_k": 8.5,
    "sample_n": 12,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.12,
    "referee_discipline_multiplier": 1.10,
    "player_profiles": [
        {"player": "Mariano Carmona", "position": "ST", "share": 0.24, "sot_rate": 0.32, "starter_confirmed": True, "expected_minutes": 76},
        {"player": "Roberto Lopez", "position": "SS", "share": 0.22, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Fidel Chaves", "position": "LM", "share": 0.16, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Jorge Rastrojo", "position": "RM", "share": 0.14, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 72}
    ]
}

nodes = [
    {"node_id": "N_COACH_SANCHEZ_POSSESSION", "node_type": "tactical_system", "label": "UD Las Palmas (Albert Sanchez 4-2-3-1): posesion asociativa (~62%) y salida limpia con Kirian y Loiodice en Gran Canaria (515 pases/90)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_CALLEJA_LOW_BLOCK", "node_type": "tactical_system", "label": "CD Eldense (Javi Calleja 4-4-2): bloque medio-bajo reactivo (~38% posesion, 335 pases/90) tras viaje insular de 2.000 km y aplazamiento de 24h", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_SERRADELL_RECIO_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Muro central Alex Serradell + Iker Recio + Justin Smith bloqueando tiros frontales de Las Palmas (block_rate=0.29)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS", "node_type": "tactical_mechanism", "label": "Embudo exterior de Manu Fuster, Miyashiro y Pezzolesi generando centros, desvios a corner (5.5 locales) y saques de meta rivales", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_CTX_INSULAR_FATIGUE_ELDENSE", "node_type": "context_environmental", "label": "Desplazamiento aereo Alicante-Gran Canaria + 24h extra de espera por Borrasca Bruna erosiona la transicion ofensiva visitante en 2T", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_REFEREE_MALLO_FERNANDEZ", "node_type": "context_referee", "label": "Arbitro Eder Mallo Fernandez (28.1 faltas/p, 5.55 tarjetas/p) riguroso ante faltas tacticas del bloque visitante", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_KIRIAN_ORGANIZER", "node_type": "player_profile", "label": "Kirian Rodriguez (CM organizador Las Palmas): eje de circulacion con >85 toques por partido y llegada desde segunda linea", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_JESE_FUSTER_ATTACK", "node_type": "player_profile", "label": "Jese Rodriguez (22% cuota) + Manu Fuster (19% cuota) focalizan la finalizacion interior y exterior de Las Palmas", "epistemic_tag": "EXTRACTED"},
    {"node_id": "cat_02_dc_1x", "node_type": "market_target", "label": "Doble Oportunidad - Las Palmas o Empate (1X)", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_05_goals_under_3.5", "node_type": "market_target", "label": "Goles Totales - Menos de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_07_corners_total_over_8.5", "node_type": "market_target", "label": "Corners Totales - Mas de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_home_over_4.5", "node_type": "market_target", "label": "Corners Las Palmas - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_09_cards_total_over_4.5", "node_type": "market_target", "label": "Tarjetas Totales - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_10_cards_away_over_2.5", "node_type": "market_target", "label": "Tarjetas Eldense - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_12_shots_away_under_9.5", "node_type": "market_target", "label": "Remates Eldense - Menos de 9.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_over_10.5", "node_type": "market_target", "label": "Remates Alt Las Palmas - Mas de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_under_10.5", "node_type": "market_target", "label": "Remates Alt Eldense - Menos de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_jese_over_1.5", "node_type": "market_target", "label": "Remates Jese Rodriguez - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_fuster_over_1.5", "node_type": "market_target", "label": "Remates Manu Fuster - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_22_sot_alt_away_under_4.5", "node_type": "market_target", "label": "Tiros al Arco Alt Eldense - Menos de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_30_gk_kicks_away_over_7.5", "node_type": "market_target", "label": "Saques de Meta Eldense - Mas de 7.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_38_passes_home_over_445.5", "node_type": "market_target", "label": "Pases Las Palmas - Mas de 445.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_39_passes_away_under_375.5", "node_type": "market_target", "label": "Pases Eldense - Menos de 375.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_COACH_SANCHEZ_POSSESSION", "target": "N_PLAYER_KIRIAN_ORGANIZER", "relation": "enabled", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "El modelo asociativo de Las Palmas canaliza toda la salida limpia por Kirian y Loiodice", "counter_hypothesis": "Presion hombre a hombre alta", "sample_n": 12},
    {"source": "N_PLAYER_KIRIAN_ORGANIZER", "target": "cat_38_passes_home_over_445.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "Posesion del 62% en Gran Canaria proyecta 515 pases locales frente al bloque bajo de Eldense", "counter_hypothesis": "Gol temprano local que ceda el balon", "sample_n": 12},
    {"source": "N_COACH_CALLEJA_LOW_BLOCK", "target": "cat_39_passes_away_under_375.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "El repliegue 4-4-2 de Calleja y el juego directo hacia Carmona/Rastrojo limitan a Eldense a ~335 pases", "counter_hypothesis": "Eldense monopoliza el balon por detras en el marcador", "sample_n": 12},
    {"source": "N_COACH_CALLEJA_LOW_BLOCK", "target": "N_SERRADELL_RECIO_SHOT_BLOCK", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Doble linea de 4 visitante hunde a Serradell y Recio en la frontal bloqueando ~29% de tiros", "counter_hypothesis": "Defensa adelantada con espacios", "sample_n": 12},
    {"source": "N_SERRADELL_RECIO_SHOT_BLOCK", "target": "N_TACTIC_WIDE_FUNNEL_CORNERS", "relation": "caused", "weight": 1.30, "epistemic_tag": "INFERRED", "why": "Los remates bloqueados por el muro central y el vuelco a bandas con Fuster y Miyashiro generan corners", "counter_hypothesis": "Rechaces frontales limpios", "sample_n": 12},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_08_corners_home_over_4.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Asedio exterior de Las Palmas en casa promedia 5.5+ corners ante bloques bajos", "counter_hypothesis": "Ritmo pausado sin profundidad en banda", "sample_n": 12},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_07_corners_total_over_8.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "EXTRACTED", "why": "Suma de corners de Las Palmas (5.5) y contragolpes de Eldense (3.2) supera 8.5 corners", "counter_hypothesis": "Juego encallado en mediocampo", "sample_n": 12},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_30_gk_kicks_away_over_7.5", "relation": "caused", "weight": 1.30, "epistemic_tag": "INFERRED", "why": "Centros pasados y remates desviados de Las Palmas fuerzan 8.8 saques de meta de Ramon Vila", "counter_hypothesis": "Efectividad total a porteria", "sample_n": 12},
    {"source": "N_SERRADELL_RECIO_SHOT_BLOCK", "target": "cat_14_shots_alt_home_over_10.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Tiros bloqueados suman en Remates Totales Opta (Instinto 06), sosteniendo 12.6 remates locales", "counter_hypothesis": "Posesion esteril sin disparo", "sample_n": 12},
    {"source": "N_CTX_INSULAR_FATIGUE_ELDENSE", "target": "cat_22_sot_alt_away_under_4.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Monopolio de balon local (62%) y fatiga del viaje insular restringen a Eldense a ~2.5 SOT esperados", "counter_hypothesis": "Contragolpes letales constantes", "sample_n": 12},
    {"source": "N_CTX_INSULAR_FATIGUE_ELDENSE", "target": "cat_15_shots_alt_away_under_10.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Eldense promedia apenas 7.8 remates totales como visitante ante equipos de posesion alta", "counter_hypothesis": "Las Palmas cede el balon en 1T", "sample_n": 12},
    {"source": "N_CTX_INSULAR_FATIGUE_ELDENSE", "target": "cat_12_shots_away_under_9.5", "relation": "caused", "weight": 1.34, "epistemic_tag": "EXTRACTED", "why": "Baja produccion ofensiva visitante fuera de Elda (0.83 GF/p y 7.8 tiros/p)", "counter_hypothesis": "Asedio final visitante", "sample_n": 12},
    {"source": "N_COACH_SANCHEZ_POSSESSION", "target": "cat_02_dc_1x", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Control territorial de Las Palmas en Gran Canaria + desgaste logistico de Eldense respaldan el 1X", "counter_hypothesis": "Sorpresa visitante a balon parado", "sample_n": 12},
    {"source": "N_COACH_CALLEJA_LOW_BLOCK", "target": "cat_05_goals_under_3.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Posesion de control de Las Palmas y bloque cerrado 4-4-2 de Calleja producen marcadores bajos (<3.5 goles)", "counter_hypothesis": "Festival ofensivo temprano", "sample_n": 12},
    {"source": "N_REFEREE_MALLO_FERNANDEZ", "target": "cat_09_cards_total_over_4.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Eder Mallo Fernandez promedia 5.55 tarjetas/p y sanciona con rigor los cortes tacticos", "counter_hypothesis": "Partido limpio sin protestas", "sample_n": 12},
    {"source": "N_REFEREE_MALLO_FERNANDEZ", "target": "cat_10_cards_away_over_2.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Eldense defiende 62% del tiempo sin balon y promedia 3.1 tarjetas recibidas por partido", "counter_hypothesis": "Baja intensidad defensiva visitante", "sample_n": 12},
    {"source": "N_PLAYER_JESE_FUSTER_ATTACK", "target": "cat_17_shots_jese_over_1.5", "relation": "caused", "weight": 1.34, "epistemic_tag": "EXTRACTED", "why": "Jese Rodriguez absorbe el 22% de los remates de Las Palmas (esperanza ~2.8 tiros)", "counter_hypothesis": "Sustitucion en el descanso", "sample_n": 12},
    {"source": "N_PLAYER_JESE_FUSTER_ATTACK", "target": "cat_17_shots_fuster_over_1.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "EXTRACTED", "why": "Manu Fuster (84' esp, 19% cuota) diagonaliza desde banda izquierda para rematar en la frontal", "counter_hypothesis": "Se limita a asistir sin disparar", "sample_n": 12}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - UD Las Palmas", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - CD Eldense", "target": "away", "direction": "2", "line": None, "odds_decimal": 4.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Las Palmas o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.18, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Eldense (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 1.98, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_12", "category_id": "02", "market_title": "Doble Oportunidad - Las Palmas o Eldense (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "DNB - UD Las Palmas", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.32, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "DNB - CD Eldense", "target": "away", "direction": "2", "line": None, "odds_decimal": 3.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Goles Totales - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 2.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_home_minus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - Las Palmas -0.5", "target": "home", "direction": "home", "line": -0.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_away_plus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - Eldense +0.5", "target": "away", "direction": "away", "line": 0.5, "odds_decimal": 1.98, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_total_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_total_over_9.5", "category_id": "07", "market_title": "Corners Totales - Mas de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 2.02, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Corners Las Palmas - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Corners Las Palmas - Mas de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.92, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_total_over_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Mas de 4.5", "target": "total", "direction": "over", "line": 4.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_home_over_2.5", "category_id": "10", "market_title": "Tarjetas Las Palmas - Mas de 2.5", "target": "home", "direction": "over", "line": 2.5, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas Eldense - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_over_11.5", "category_id": "11", "market_title": "Remates Las Palmas - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_under_9.5", "category_id": "12", "market_title": "Remates Eldense - Menos de 9.5", "target": "away", "direction": "under", "line": 9.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_over_19.5", "category_id": "13", "market_title": "Remates Totales - Mas de 19.5", "target": "total", "direction": "over", "line": 19.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_over_10.5", "category_id": "14", "market_title": "Remates Alt Las Palmas - Mas de 10.5", "target": "home", "direction": "over", "line": 10.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_under_10.5", "category_id": "15", "market_title": "Remates Alt Eldense - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_18.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 18.5", "target": "total", "direction": "over", "line": 18.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_jese_over_1.5", "category_id": "17", "market_title": "Remates Jese Rodriguez - Mas de 1.5", "target": "Jese Rodriguez", "player_name": "Jese Rodriguez", "direction": "over", "line": 1.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_fuster_over_1.5", "category_id": "17", "market_title": "Remates Manu Fuster - Mas de 1.5", "target": "Manu Fuster", "player_name": "Manu Fuster", "direction": "over", "line": 1.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco Las Palmas - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco Eldense - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_over_6.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Mas de 6.5", "target": "total", "direction": "over", "line": 6.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Las Palmas - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt Eldense - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.32, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_under_9.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Menos de 9.5", "target": "total", "direction": "under", "line": 9.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_jese_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Jese Rodriguez - Mas de 0.5", "target": "Jese Rodriguez", "player_name": "Jese Rodriguez", "direction": "over", "line": 0.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_fuster_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Manu Fuster - Mas de 0.5", "target": "Manu Fuster", "player_name": "Manu Fuster", "direction": "over", "line": 0.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_away_over_2.5", "category_id": "25", "market_title": "Atajadas Arquero Eldense - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_over_25.5", "category_id": "26", "market_title": "Faltas Totales - Mas de 25.5", "target": "total", "direction": "over", "line": 25.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_over_11.5", "category_id": "27", "market_title": "Faltas Las Palmas - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_over_13.5", "category_id": "28", "market_title": "Faltas Eldense - Mas de 13.5", "target": "away", "direction": "over", "line": 13.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gk_kicks_home_under_7.5", "category_id": "29", "market_title": "Saques de Meta Las Palmas - Menos de 7.5", "target": "home", "direction": "under", "line": 7.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gk_kicks_away_over_7.5", "category_id": "30", "market_title": "Saques de Meta Eldense - Mas de 7.5", "target": "away", "direction": "over", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gk_kicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throw_ins_home_over_18.5", "category_id": "32", "market_title": "Saques de Banda Las Palmas - Mas de 18.5", "target": "home", "direction": "over", "line": 18.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throw_ins_away_over_18.5", "category_id": "33", "market_title": "Saques de Banda Eldense - Mas de 18.5", "target": "away", "direction": "over", "line": 18.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throw_ins_total_over_37.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 37.5", "target": "total", "direction": "over", "line": 37.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_14.5", "category_id": "35", "market_title": "Entradas Las Palmas - Mas de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_over_16.5", "category_id": "36", "market_title": "Entradas Eldense - Mas de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_30.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 30.5", "target": "total", "direction": "over", "line": 30.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_over_445.5", "category_id": "38", "market_title": "Pases Las Palmas - Mas de 445.5", "target": "home", "direction": "over", "line": 445.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_under_375.5", "category_id": "39", "market_title": "Pases Eldense - Menos de 375.5", "target": "away", "direction": "under", "line": 375.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_over_810.5", "category_id": "40", "market_title": "Pases Totales - Mas de 810.5", "target": "total", "direction": "over", "line": 810.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261110_9006524755",
    "fixture_id": "fix_las_palmas_vs_eldense_2026-11-10",
    "seed": 42,
    "n_sims": 5000,
    "min_robustness_threshold": 0.52,
    "home_params": home_params,
    "away_params": away_params,
    "nodes": nodes,
    "causal_edges": causal_edges,
    "offers": offers
}

with open(bundle_path, "w", encoding="utf-8") as f:
    json.dump(bundle, f, indent=2, ensure_ascii=False)

print(f"input_bundle.json written: {len(bundle['offers'])} offers, {len(bundle['nodes'])} nodes, {len(bundle['causal_edges'])} edges.")
