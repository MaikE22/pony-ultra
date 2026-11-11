import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261109_425be491a2")
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "Junior",
    "expected_goals": 1.45,
    "expected_xg": 1.28,
    "expected_shots": 13.5,
    "sot_accuracy_rate": 0.333,
    "expected_corners": 5.2,
    "expected_fouls": 12.5,
    "expected_cards": 2.2,
    "expected_tackles": 15.2,
    "expected_goal_kicks": 7.4,
    "expected_throw_ins": 21.0,
    "expected_passes": 470.0,
    "opponent_block_rate": 0.28,
    "trailing_volume_boost": 1.20,
    "xi_uncertainty": 0.065,
    "sample_n": 8,
    "player_profiles": [
        {"player": "Carlos Bacca", "position": "CF", "share": 0.26, "sot_rate": 0.44, "starter_confirmed": True},
        {"player": "Jose Enamorado", "position": "RW", "share": 0.18, "sot_rate": 0.36, "starter_confirmed": True},
        {"player": "Yimmi Chara", "position": "AM", "share": 0.16, "sot_rate": 0.38, "starter_confirmed": True},
        {"player": "Deiber Caicedo", "position": "LW", "share": 0.14, "sot_rate": 0.35, "starter_confirmed": True},
        {"player": "Victor Cantillo", "position": "CM", "share": 0.08, "sot_rate": 0.28, "starter_confirmed": True},
        {"player": "Didier Moreno", "position": "DM", "share": 0.06, "sot_rate": 0.25, "starter_confirmed": True}
    ]
}

away_params = {
    "name": "Cucuta",
    "expected_goals": 0.95,
    "expected_xg": 1.15,
    "expected_shots": 9.8,
    "sot_accuracy_rate": 0.347,
    "expected_corners": 3.6,
    "expected_fouls": 12.8,
    "expected_cards": 2.8,
    "expected_tackles": 17.1,
    "expected_goal_kicks": 8.6,
    "expected_throw_ins": 23.5,
    "expected_passes": 330.0,
    "opponent_block_rate": 0.31,
    "trailing_volume_boost": 1.12,
    "xi_uncertainty": 0.065,
    "sample_n": 8,
    "player_profiles": [
        {"player": "Jaime Peralta", "position": "CF", "share": 0.30, "sot_rate": 0.38, "starter_confirmed": True},
        {"player": "Gustavo Torres", "position": "RW", "share": 0.22, "sot_rate": 0.36, "starter_confirmed": True},
        {"player": "Mauricio Duarte", "position": "LB", "share": 0.15, "sot_rate": 0.30, "starter_confirmed": True},
        {"player": "Leider Berdugo", "position": "AM", "share": 0.12, "sot_rate": 0.32, "starter_confirmed": True}
    ]
}

nodes = [
    {"node_id": "N_COACH_FARIAS_POSSESSION", "node_type": "tactical_system", "label": "Posesion ofensiva Junior y canalizacion exterior", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_REDIN_LOW_BLOCK", "node_type": "tactical_system", "label": "Bloque bajo reactivo Cucuta 4-4-2", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_METROPOLITANO_HEAT_HUMIDITY", "node_type": "context_environmental", "label": "Calor y humedad Barranquilla fatiga visitante 2T CUCUTA", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS", "node_type": "tactical_mechanism", "label": "Ataque por carriles externos forzando corners Junior", "epistemic_tag": "INFERRED"},
    {"node_id": "N_CUCUTA_LOW_BLOCK_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Bloqueo central Cucuta frente a remates de Junior", "epistemic_tag": "INFERRED"},
    {"node_id": "N_DUEL_ENAMORADO_DUARTE", "node_type": "duel_matchup", "label": "Duelo 1v1 Enamorado vs Mauricio Duarte banda derecha", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_BACCA_BOX_OCCUPANCY", "node_type": "player_profile", "label": "Fijacion y remate Carlos Bacca en area penal", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_DIDIER_TRANSITION_SCREEN", "node_type": "tactical_mechanism", "label": "Pantalla defensiva Didier Moreno frenando contras Cucuta", "epistemic_tag": "INFERRED"},
    {"node_id": "cat_08_corners_home_over_5.5", "node_type": "market_target", "label": "Corners Junior - Mas de 5.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_07_corners_over_8.5", "node_type": "market_target", "label": "Corners Totales - Mas de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_11_shots_home_over_13.5", "node_type": "market_target", "label": "Remates Junior - Mas de 13.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_12_shots_away_under_9.5", "node_type": "market_target", "label": "Remates Cucuta - Menos de 9.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_over_11.5", "node_type": "market_target", "label": "Remates Alt Junior - Mas de 11.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_under_10.5", "node_type": "market_target", "label": "Remates Alt Cucuta - Menos de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_38_passes_home_over_450.5", "node_type": "market_target", "label": "Pases Junior - Mas de 450.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_39_passes_away_under_350.5", "node_type": "market_target", "label": "Pases Cucuta - Menos de 350.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_bacca_over_2.5", "node_type": "market_target", "label": "Remates Carlos Bacca - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_enamorado_over_1.5", "node_type": "market_target", "label": "Remates Jose Enamorado - Mas de 1.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_COACH_FARIAS_POSSESSION", "target": "N_TACTIC_WIDE_FUNNEL_CORNERS", "relation": "caused", "weight": 1.25, "epistemic_tag": "EXTRACTED", "why": "Farias prioriza desborde 2v1 en bandas", "counter_hypothesis": "Ataques por carril central", "sample_n": 18},
    {"source": "N_DUEL_ENAMORADO_DUARTE", "target": "N_TACTIC_WIDE_FUNNEL_CORNERS", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Enamorado supera a Duarte y genera centros cortados a corner", "counter_hypothesis": "Duarte anticipa sin conceder tiro de esquina", "sample_n": 14},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_07_corners_over_8.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "INFERRED", "why": "Volumen alto de centros rechazados hacia linea de fondo", "counter_hypothesis": "Cucuta despeja al lateral", "sample_n": 22},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_08_corners_home_over_5.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "INFERRED", "why": "Junior monopoliza llegadas a linea final", "counter_hypothesis": "Bajo ritmo en 1T", "sample_n": 20},
    {"source": "N_COACH_REDIN_LOW_BLOCK", "target": "N_CUCUTA_LOW_BLOCK_SHOT_BLOCK", "relation": "caused", "weight": 1.30, "epistemic_tag": "EXTRACTED", "why": "Doble linea de 4 acumula hombres en balcon del area", "counter_hypothesis": "Bloque medio adelantado", "sample_n": 16},
    {"source": "N_CUCUTA_LOW_BLOCK_SHOT_BLOCK", "target": "cat_11_shots_home_over_13.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "INFERRED", "why": "Tiros bloqueados suman en remates totales Opta/Betano (Inst 06)", "counter_hypothesis": "Pases extra sin rematar", "sample_n": 24},
    {"source": "N_CUCUTA_LOW_BLOCK_SHOT_BLOCK", "target": "cat_14_shots_alt_home_over_11.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "INFERRED", "why": "Tiros bloqueados suman en remates totales Opta/Betano (Inst 06)", "counter_hypothesis": "Pases extra sin rematar", "sample_n": 24},
    {"source": "N_METROPOLITANO_HEAT_HUMIDITY", "target": "N_COACH_REDIN_LOW_BLOCK", "relation": "caused", "weight": 1.30, "epistemic_tag": "EXTRACTED", "why": "Humedad del 82% colapsa lineas de Cucuta en 2T a su propio arco", "counter_hypothesis": "Cucuta sostiene presion media 90min", "sample_n": 15},
    {"source": "N_METROPOLITANO_HEAT_HUMIDITY", "target": "cat_12_shots_away_under_9.5", "relation": "caused", "weight": 1.25, "epistemic_tag": "INFERRED", "why": "Fatiga reduce volumen de llegada visitante a 6-8 tiros", "counter_hypothesis": "Contragolpes veloces sin desgaste", "sample_n": 14},
    {"source": "N_METROPOLITANO_HEAT_HUMIDITY", "target": "cat_15_shots_alt_away_under_10.5", "relation": "caused", "weight": 1.25, "epistemic_tag": "INFERRED", "why": "Fatiga reduce volumen de llegada visitante", "counter_hypothesis": "Contragolpes veloces sin desgaste", "sample_n": 14},
    {"source": "N_PLAYER_BACCA_BOX_OCCUPANCY", "target": "cat_17_shots_bacca_over_2.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Bacca concentra 26% remates del equipo (esperanza > 3.2 remates)", "counter_hypothesis": "Sustitucion temprana <60min", "sample_n": 19},
    {"source": "N_DUEL_ENAMORADO_DUARTE", "target": "cat_17_shots_enamorado_over_1.5", "relation": "caused", "weight": 1.20, "epistemic_tag": "INFERRED", "why": "Enamorado diagonaliza con perfil cambiado buscando el segundo palo", "counter_hypothesis": "Solo busca centros aereos", "sample_n": 16},
    {"source": "N_DIDIER_TRANSITION_SCREEN", "target": "cat_39_passes_away_under_350.5", "relation": "caused", "weight": 1.20, "epistemic_tag": "INFERRED", "why": "Recuperacion tras perdida corta circuitos de pase de Cucuta", "counter_hypothesis": "Cucuta conserva posesion pasiva", "sample_n": 17},
    {"source": "N_COACH_FARIAS_POSSESSION", "target": "cat_38_passes_home_over_450.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Circulacion de Cantillo y centrales supera 450 pases ante bloque replegado", "counter_hypothesis": "Juego directo vertical", "sample_n": 20}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Junior", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Cucuta", "target": "away", "direction": "2", "line": None, "odds_decimal": 4.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Junior o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.16, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Cucuta (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_12", "category_id": "02", "market_title": "Doble Oportunidad - Junior o Cucuta (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.25, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "DNB - Junior", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.22, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "DNB - Cucuta", "target": "away", "direction": "2", "line": None, "odds_decimal": 3.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Goles Totales - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.98, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.30, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_handicap_home_minus_0.75", "category_id": "06", "market_title": "Handicap Asiatico - Junior -0.75", "target": "home", "direction": "home", "line": -0.75, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_handicap_away_plus_0.75", "category_id": "06", "market_title": "Handicap Asiatico - Cucuta +0.75", "target": "away", "direction": "away", "line": 0.75, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Corners Totales - Mas de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Corners Junior - Mas de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_away_under_3.5", "category_id": "08", "market_title": "Corners Cucuta - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_over_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Mas de 4.5", "target": "total", "direction": "over", "line": 4.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_home_over_2.5", "category_id": "10", "market_title": "Tarjetas Junior - Mas de 2.5", "target": "home", "direction": "over", "line": 2.5, "odds_decimal": 1.90, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas Cucuta - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_over_13.5", "category_id": "11", "market_title": "Remates Junior - Mas de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_under_9.5", "category_id": "12", "market_title": "Remates Cucuta - Menos de 9.5", "target": "away", "direction": "under", "line": 9.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_over_22.5", "category_id": "13", "market_title": "Remates Totales - Mas de 22.5", "target": "total", "direction": "over", "line": 22.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_over_11.5", "category_id": "14", "market_title": "Remates Alt Junior - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_under_10.5", "category_id": "15", "market_title": "Remates Alt Cucuta - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_20.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 20.5", "target": "total", "direction": "over", "line": 20.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_bacca_over_2.5", "category_id": "17", "market_title": "Remates Carlos Bacca - Mas de 2.5", "target": "Carlos Bacca", "player_name": "Carlos Bacca", "direction": "over", "line": 2.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_enamorado_over_1.5", "category_id": "17", "market_title": "Remates Jose Enamorado - Mas de 1.5", "target": "Jose Enamorado", "player_name": "Jose Enamorado", "direction": "over", "line": 1.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco Junior - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco Cucuta - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_over_7.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Mas de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Junior - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt Cucuta - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_over_6.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Mas de 6.5", "target": "total", "direction": "over", "line": 6.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_bacca_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Carlos Bacca - Mas de 0.5", "target": "Carlos Bacca", "player_name": "Carlos Bacca", "direction": "over", "line": 0.5, "odds_decimal": 1.38, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_enamorado_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Jose Enamorado - Mas de 0.5", "target": "Jose Enamorado", "player_name": "Jose Enamorado", "direction": "over", "line": 0.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_away_over_3.5", "category_id": "25", "market_title": "Atajadas Arquero Cucuta - Mas de 3.5", "target": "away", "direction": "over", "line": 3.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_over_24.5", "category_id": "26", "market_title": "Faltas Totales - Mas de 24.5", "target": "total", "direction": "over", "line": 24.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_over_11.5", "category_id": "27", "market_title": "Faltas Junior - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_over_13.5", "category_id": "28", "market_title": "Faltas Cucuta - Mas de 13.5", "target": "away", "direction": "over", "line": 13.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gkicks_home_under_7.5", "category_id": "29", "market_title": "Saques de Meta Junior - Menos de 7.5", "target": "home", "direction": "under", "line": 7.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gkicks_away_over_7.5", "category_id": "30", "market_title": "Saques de Meta Cucuta - Mas de 7.5", "target": "away", "direction": "over", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throwins_home_over_18.5", "category_id": "32", "market_title": "Saques de Banda Junior - Mas de 18.5", "target": "home", "direction": "over", "line": 18.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throwins_away_over_19.5", "category_id": "33", "market_title": "Saques de Banda Cucuta - Mas de 19.5", "target": "away", "direction": "over", "line": 19.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throwins_total_over_38.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 38.5", "target": "total", "direction": "over", "line": 38.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_14.5", "category_id": "35", "market_title": "Entradas Junior - Mas de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_over_16.5", "category_id": "36", "market_title": "Entradas Cucuta - Mas de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_31.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 31.5", "target": "total", "direction": "over", "line": 31.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_over_450.5", "category_id": "38", "market_title": "Pases Junior - Mas de 450.5", "target": "home", "direction": "over", "line": 450.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_under_350.5", "category_id": "39", "market_title": "Pases Cucuta - Menos de 350.5", "target": "away", "direction": "under", "line": 350.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_over_800.5", "category_id": "40", "market_title": "Pases Totales - Mas de 800.5", "target": "total", "direction": "over", "line": 800.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261109_425be491a2",
    "fixture_id": "fix_junior_vs_cucuta_2026-11-09",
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
