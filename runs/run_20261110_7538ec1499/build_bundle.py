import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261110_7538ec1499")
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "Al Mokawloon Al Arab",
    "expected_goals": 1.42,
    "expected_xg": 1.50,
    "expected_shots": 13.2,
    "sot_accuracy_rate": 0.345,
    "opponent_block_rate": 0.31,
    "expected_corners": 5.5,
    "expected_fouls": 13.0,
    "expected_cards": 2.1,
    "expected_goal_kicks": 6.6,
    "expected_throw_ins": 21.8,
    "expected_tackles": 15.3,
    "expected_passes": 432.0,
    "overdispersion_k": 8.5,
    "sample_n": 12,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.18,
    "referee_discipline_multiplier": 1.02,
    "player_profiles": [
        {"player": "Shady Hussein", "position": "ST", "share": 0.24, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Idrissa Thiam", "position": "LW", "share": 0.22, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 84},
        {"player": "Mido Gaber", "position": "RW", "share": 0.20, "sot_rate": 0.32, "starter_confirmed": True, "expected_minutes": 80},
        {"player": "Joseph Ochaya", "position": "LB", "share": 0.10, "sot_rate": 0.29, "starter_confirmed": True, "expected_minutes": 90},
        {"player": "Mostafa Gamal", "position": "CM", "share": 0.09, "sot_rate": 0.27, "starter_confirmed": True, "expected_minutes": 86}
    ]
}

away_params = {
    "name": "WE SC",
    "expected_goals": 0.76,
    "expected_xg": 0.85,
    "expected_shots": 8.2,
    "sot_accuracy_rate": 0.315,
    "opponent_block_rate": 0.25,
    "expected_corners": 3.4,
    "expected_fouls": 14.5,
    "expected_cards": 2.5,
    "expected_goal_kicks": 9.0,
    "expected_throw_ins": 21.0,
    "expected_tackles": 17.2,
    "expected_passes": 315.0,
    "overdispersion_k": 8.5,
    "sample_n": 12,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.12,
    "referee_discipline_multiplier": 1.02,
    "player_profiles": [
        {"player": "Ismaila Bamba", "position": "ST", "share": 0.27, "sot_rate": 0.32, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Zeyad Tarek", "position": "RW", "share": 0.25, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Wisdom Fernando", "position": "CM", "share": 0.14, "sot_rate": 0.25, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Mohamed Adel", "position": "DM", "share": 0.10, "sot_rate": 0.22, "starter_confirmed": True, "expected_minutes": 88}
    ]
}

nodes = [
    {"node_id": "N_COACH_MEKKY_KOMSAN_DOMINANCE", "node_type": "tactical_system", "label": "Al Mokawloon Al Arab (4-2-3-1): dominio territorial en Osman Ahmed Osman Stadium (~58% posesion, 432 pases/90) con proyeccion constante de Joseph Ochaya", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_ANWAR_ZUBAIRU_LOW_BLOCK", "node_type": "tactical_system", "label": "WE SC / Telecom Egypt (4-4-2): bloque bajo compacto e invicto (0.67 GC/p, ~315 pases/90) que protege el embudo central y cede la iniciativa", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_WESC_CENTRAL_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Muro central de WE SC (Hakam + Attia + doble pivote) con alta tasa de bloqueo frontal (block_rate=0.31) ante tiros interiores", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS", "node_type": "tactical_mechanism", "label": "Asedio exterior de Joseph Ochaya, Idrissa Thiam y Mido Gaber generando centros y desvios a corner (5.5 locales) y saques de meta rivales", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_CTX_EGYPT_PRO_LEAGUE_LOW_TEMPO", "node_type": "context_environmental", "label": "Derbi intracapitalino de El Cairo (0 km viaje): ritmo pausado y cerrojo tactico tipico del futbol egipcio en estados 0-0 y 1-0", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_REFEREE_ABOU_SHANAB", "node_type": "context_referee", "label": "Arbitro Islam Abou Shanab (EFA, 26.5 faltas/p, 4.4 amarillas/p): sanciona sistematicamente las faltas tacticas en transicion", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_SHADY_GABER_VOLUME", "node_type": "player_profile", "label": "Shady Hussein (24% cuota) + Idrissa Thiam (22% cuota) + Mido Gaber (20% cuota) concentran el 66% del volumen ofensivo de Al Mokawloon", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_TAREK_BAMBA_COUNTER", "node_type": "player_profile", "label": "Zeyad Tarek y Ismaila Bamba aislados en contragolpe largo (8.2 tiros y 2.6 SOT esperados de WE SC)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "cat_02_dc_1x", "node_type": "market_target", "label": "Doble Oportunidad - Al Mokawloon o Empate (1X)", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_05_goals_under_2.5", "node_type": "market_target", "label": "Goles Totales - Menos de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_05_goals_under_3.5", "node_type": "market_target", "label": "Goles Totales - Menos de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_home_over_4.5", "node_type": "market_target", "label": "Corners Al Mokawloon - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_12_shots_away_under_9.5", "node_type": "market_target", "label": "Remates WE SC - Menos de 9.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_over_10.5", "node_type": "market_target", "label": "Remates Alt Al Mokawloon - Mas de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_under_10.5", "node_type": "market_target", "label": "Remates Alt WE SC - Menos de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_shady_over_1.5", "node_type": "market_target", "label": "Remates Shady Hussein - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_gaber_over_1.5", "node_type": "market_target", "label": "Remates Mido Gaber - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_19_sot_away_under_3.5", "node_type": "market_target", "label": "Tiros al Arco WE SC - Menos de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_22_sot_alt_away_under_4.5", "node_type": "market_target", "label": "Tiros al Arco Alt WE SC - Menos de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_23_sot_alt_total_under_8.5", "node_type": "market_target", "label": "Tiros al Arco Alt Totales - Menos de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_30_gkicks_away_over_7.5", "node_type": "market_target", "label": "Saques de Meta WE SC - Mas de 7.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_38_passes_home_over_385.5", "node_type": "market_target", "label": "Pases Al Mokawloon - Mas de 385.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_39_passes_away_under_355.5", "node_type": "market_target", "label": "Pases WE SC - Menos de 355.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_COACH_MEKKY_KOMSAN_DOMINANCE", "target": "cat_38_passes_home_over_385.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Al Mokawloon lleva el peso posicional en Nasr City (~58% posesion y 432 pases esperados) frente al repliegue de WE SC", "counter_hypothesis": "Gol tempranero local que ceda la pelota", "sample_n": 12},
    {"source": "N_COACH_ANWAR_ZUBAIRU_LOW_BLOCK", "target": "cat_39_passes_away_under_355.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "El bloque bajo 4-4-2 de WE SC y la salida directa hacia Bamba/Tarek limitan su circulacion a ~315 pases", "counter_hypothesis": "WE SC obligado a proponer por ir perdiendo desde el 1T", "sample_n": 12},
    {"source": "N_COACH_ANWAR_ZUBAIRU_LOW_BLOCK", "target": "N_WESC_CENTRAL_SHOT_BLOCK", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Doble linea de 4 visitante acumula 8 efectivos frente al area absorbiendo el 31% de los tiros frontales", "counter_hypothesis": "Defensa adelantada con espacios interiores", "sample_n": 12},
    {"source": "N_WESC_CENTRAL_SHOT_BLOCK", "target": "N_TACTIC_WIDE_FUNNEL_CORNERS", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "El embudo central obliga a Al Mokawloon a descargar sobre Ochaya, Thiam y Gaber en las bandas", "counter_hypothesis": "Rupturas limpias por el eje central", "sample_n": 12},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_08_corners_home_over_4.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Centros constantes de Joseph Ochaya y tiros bloqueados por Hakam/Attia proyectan ~6.0 corners locales", "counter_hypothesis": "Ventaja 2-0 rapida que frene el asedio local", "sample_n": 12},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_30_gkicks_away_over_7.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "INFERRED", "why": "Centros pasados y disparos desviados ante bloque cerrado fuerzan 9.0 saques de meta de WE SC", "counter_hypothesis": "Alta efectividad entre los tres palos", "sample_n": 12},
    {"source": "N_WESC_CENTRAL_SHOT_BLOCK", "target": "cat_14_shots_alt_home_over_10.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Instinto 06: los remates bloqueados suman en Remates Totales Opta, sosteniendo 13.2 tiros de Al Mokawloon", "counter_hypothesis": "Posesion horizontal sin finalizacion", "sample_n": 12},
    {"source": "N_WESC_CENTRAL_SHOT_BLOCK", "target": "cat_23_sot_alt_total_under_8.5", "relation": "caused", "weight": 1.36, "epistemic_tag": "EXTRACTED", "why": "Instinto 06: el alto bloqueo frontal (31%->42% modulado) filtra los disparos antes de la porteria", "counter_hypothesis": "Partido roto de ida y vuelta", "sample_n": 12},
    {"source": "N_COACH_ANWAR_ZUBAIRU_LOW_BLOCK", "target": "cat_22_sot_alt_away_under_4.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "Plan reactivo de WE SC produce apenas ~2.6 SOT esperados como visitante ante un candidato al ascenso", "counter_hypothesis": "Multiples contragolpes mano a mano", "sample_n": 12},
    {"source": "N_COACH_ANWAR_ZUBAIRU_LOW_BLOCK", "target": "cat_19_sot_away_under_3.5", "relation": "caused", "weight": 1.34, "epistemic_tag": "EXTRACTED", "why": "Baja frecuencia de tiro a puerta visitante (2.6 SOT esperados) frente a la presion tras perdida local", "counter_hypothesis": "Acierto elevado de Zeyad Tarek desde media distancia", "sample_n": 12},
    {"source": "N_PLAYER_TAREK_BAMBA_COUNTER", "target": "cat_15_shots_alt_away_under_10.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Aislamiento ofensivo de Bamba y Tarek restringe a WE SC a ~8.2 remates totales", "counter_hypothesis": "Desventaja temprana obliga a WE SC a volcarse al ataque", "sample_n": 12},
    {"source": "N_PLAYER_TAREK_BAMBA_COUNTER", "target": "cat_12_shots_away_under_9.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "EXTRACTED", "why": "WE SC prioriza orden defensivo y dosifica sus subidas en el Osman Ahmed Osman", "counter_hypothesis": "Volumen alto de tiros lejanos visitantes", "sample_n": 12},
    {"source": "N_CTX_EGYPT_PRO_LEAGUE_LOW_TEMPO", "target": "cat_05_goals_under_3.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Friccion tactica egipcia y cerrojo de WE SC (0.67 GC/p) mantienen el marcador bajo control (<3.5 goles)", "counter_hypothesis": "Intercambio temprano de goles en los primeros 15 minutos", "sample_n": 12},
    {"source": "N_CTX_EGYPT_PRO_LEAGUE_LOW_TEMPO", "target": "cat_05_goals_under_2.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "EXTRACTED", "why": "Baja tasa de conversion frente a bloques bajos en la liga egipcia", "counter_hypothesis": "Penalti y expulsion en el primer tiempo", "sample_n": 12},
    {"source": "N_COACH_MEKKY_KOMSAN_DOMINANCE", "target": "cat_02_dc_1x", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Jerarquia de plantilla de Premier League y fortaleza local de Al Mokawloon en Nasr City respaldan el 1X", "counter_hypothesis": "Gol aislado de WE SC a balon parado y cerrojo total", "sample_n": 12},
    {"source": "N_PLAYER_SHADY_GABER_VOLUME", "target": "cat_17_shots_shady_over_1.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Shady Hussein absorbe el 24% de los remates de Al Mokawloon (esperanza ~3.2 tiros)", "counter_hypothesis": "Sustitucion temprana", "sample_n": 12},
    {"source": "N_PLAYER_SHADY_GABER_VOLUME", "target": "cat_17_shots_gaber_over_1.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "EXTRACTED", "why": "Mido Gaber (20% cuota) recorta hacia adentro desde banda derecha para rematar (incluye bloqueados)", "counter_hypothesis": "Se limita a centrar sin disparar", "sample_n": 12}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Al Mokawloon Al Arab", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - WE SC", "target": "away", "direction": "2", "line": None, "odds_decimal": 5.20, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Al Mokawloon o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o WE SC (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_12", "category_id": "02", "market_title": "Doble Oportunidad - Al Mokawloon o WE SC (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "DNB - Al Mokawloon Al Arab", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.24, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "DNB - WE SC", "target": "away", "direction": "2", "line": None, "odds_decimal": 3.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Goles Totales - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 2.18, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.24, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_home_minus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - Al Mokawloon -0.5", "target": "home", "direction": "home", "line": -0.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_away_plus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - WE SC +0.5", "target": "away", "direction": "away", "line": 0.5, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_total_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_total_under_9.5", "category_id": "07", "market_title": "Corners Totales - Menos de 9.5", "target": "total", "direction": "under", "line": 9.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Corners Al Mokawloon - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Corners Al Mokawloon - Mas de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.92, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_total_over_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Mas de 4.5", "target": "total", "direction": "over", "line": 4.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas WE SC - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_over_11.5", "category_id": "11", "market_title": "Remates Al Mokawloon - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_under_9.5", "category_id": "12", "market_title": "Remates WE SC - Menos de 9.5", "target": "away", "direction": "under", "line": 9.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_under_22.5", "category_id": "13", "market_title": "Remates Totales - Menos de 22.5", "target": "total", "direction": "under", "line": 22.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_over_10.5", "category_id": "14", "market_title": "Remates Alt Al Mokawloon - Mas de 10.5", "target": "home", "direction": "over", "line": 10.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_under_10.5", "category_id": "15", "market_title": "Remates Alt WE SC - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_18.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 18.5", "target": "total", "direction": "over", "line": 18.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_shady_over_1.5", "category_id": "17", "market_title": "Remates Shady Hussein - Mas de 1.5", "target": "Shady Hussein", "player_name": "Shady Hussein", "direction": "over", "line": 1.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_gaber_over_1.5", "category_id": "17", "market_title": "Remates Mido Gaber - Mas de 1.5", "target": "Mido Gaber", "player_name": "Mido Gaber", "direction": "over", "line": 1.5, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_over_3.5", "category_id": "18", "market_title": "Tiros al Arco Al Mokawloon - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco WE SC - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_under_7.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Menos de 7.5", "target": "total", "direction": "under", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_over_2.5", "category_id": "21", "market_title": "Tiros al Arco Alt Al Mokawloon - Mas de 2.5", "target": "home", "direction": "over", "line": 2.5, "odds_decimal": 1.38, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt WE SC - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.32, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_under_8.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Menos de 8.5", "target": "total", "direction": "under", "line": 8.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_shady_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Shady Hussein - Mas de 0.5", "target": "Shady Hussein", "player_name": "Shady Hussein", "direction": "over", "line": 0.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_thiam_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Idrissa Thiam - Mas de 0.5", "target": "Idrissa Thiam", "player_name": "Idrissa Thiam", "direction": "over", "line": 0.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_away_over_2.5", "category_id": "25", "market_title": "Atajadas Arquero WE SC - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_over_25.5", "category_id": "26", "market_title": "Faltas Totales - Mas de 25.5", "target": "total", "direction": "over", "line": 25.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_over_12.5", "category_id": "27", "market_title": "Faltas Al Mokawloon - Mas de 12.5", "target": "home", "direction": "over", "line": 12.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_over_13.5", "category_id": "28", "market_title": "Faltas WE SC - Mas de 13.5", "target": "away", "direction": "over", "line": 13.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gkicks_home_under_7.5", "category_id": "29", "market_title": "Saques de Meta Al Mokawloon - Menos de 7.5", "target": "home", "direction": "under", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gkicks_away_over_7.5", "category_id": "30", "market_title": "Saques de Meta WE SC - Mas de 7.5", "target": "away", "direction": "over", "line": 7.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throwins_home_over_20.5", "category_id": "32", "market_title": "Saques de Banda Al Mokawloon - Mas de 20.5", "target": "home", "direction": "over", "line": 20.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throwins_away_over_19.5", "category_id": "33", "market_title": "Saques de Banda WE SC - Mas de 19.5", "target": "away", "direction": "over", "line": 19.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throwins_total_over_40.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 40.5", "target": "total", "direction": "over", "line": 40.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_14.5", "category_id": "35", "market_title": "Entradas Al Mokawloon - Mas de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_over_16.5", "category_id": "36", "market_title": "Entradas WE SC - Mas de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_31.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 31.5", "target": "total", "direction": "over", "line": 31.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_over_385.5", "category_id": "38", "market_title": "Pases Al Mokawloon - Mas de 385.5", "target": "home", "direction": "over", "line": 385.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_under_355.5", "category_id": "39", "market_title": "Pases WE SC - Menos de 355.5", "target": "away", "direction": "under", "line": 355.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_under_765.5", "category_id": "40", "market_title": "Pases Totales - Menos de 765.5", "target": "total", "direction": "under", "line": 765.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261110_7538ec1499",
    "fixture_id": "fix_al_mokawloon_al_arab_vs_we_sc_2026-11-10",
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
