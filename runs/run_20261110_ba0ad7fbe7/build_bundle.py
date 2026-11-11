import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261110_ba0ad7fbe7")
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "Aurora",
    "expected_goals": 1.62,
    "expected_xg": 1.55,
    "expected_shots": 15.0,
    "sot_accuracy_rate": 0.365,
    "opponent_block_rate": 0.28,
    "expected_corners": 6.0,
    "expected_fouls": 13.5,
    "expected_cards": 2.7,
    "expected_goal_kicks": 6.4,
    "expected_throw_ins": 22.2,
    "expected_tackles": 14.8,
    "expected_passes": 415.0,
    "overdispersion_k": 8.5,
    "sample_n": 14,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.18,
    "referee_discipline_multiplier": 1.08,
    "player_profiles": [
        {"player": "Jair Reinoso", "position": "ST", "share": 0.25, "sot_rate": 0.39, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Rodrigo Ramallo", "position": "LW", "share": 0.21, "sot_rate": 0.37, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Carlos Sejas", "position": "CM", "share": 0.16, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 88},
        {"player": "Dario Torrico", "position": "AM", "share": 0.15, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 80},
        {"player": "Renny Simisterra", "position": "CF", "share": 0.13, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 75}
    ]
}

away_params = {
    "name": "Universitario de Vinto",
    "expected_goals": 1.08,
    "expected_xg": 1.15,
    "expected_shots": 10.0,
    "sot_accuracy_rate": 0.345,
    "opponent_block_rate": 0.25,
    "expected_corners": 3.8,
    "expected_fouls": 14.2,
    "expected_cards": 2.9,
    "expected_goal_kicks": 8.3,
    "expected_throw_ins": 20.0,
    "expected_tackles": 16.2,
    "expected_passes": 325.0,
    "overdispersion_k": 8.5,
    "sample_n": 14,
    "xi_uncertainty": 0.065,
    "trailing_volume_boost": 1.14,
    "referee_discipline_multiplier": 1.08,
    "player_profiles": [
        {"player": "Oswaldo Blanco", "position": "ST", "share": 0.26, "sot_rate": 0.37, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Tommy Tobar", "position": "CF", "share": 0.24, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Maximiliano Nunez", "position": "RW", "share": 0.16, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Raul Castro", "position": "CM", "share": 0.14, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 85}
    ]
}

nodes = [
    {"node_id": "N_CTX_COCHABAMBA_DERBY_2558M", "node_type": "context_environmental", "label": "Derbi cochabambino en Felix Capriles (2.558 msnm): simetria fisiologica sin ventaja de fatiga por altura, pero alta aceleracion balistica en tiros de media distancia y centros", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_ORTEMAN_WIDE_ATTACK", "node_type": "tactical_system", "label": "Sergio Orteman (Aurora 4-2-3-1): amplitud exterior, presion tras perdida e incentivo de Copa Libertadores (15.0 remates y 6.0 corners/90)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_GODOY_COMPACT_BLOCK", "node_type": "tactical_system", "label": "Pablo Godoy / Thiago Leitao (U. de Vinto 4-4-2): bloque medio-bajo compacto cerrando carril central y transiciones directas", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_DUEL_VINTO_CENTRAL_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Bloqueo frontal de Lencinas y Gimenez (U. de Vinto) ante remates interiores de Aurora (block_rate=0.28)", "epistemic_tag": "INFERRED"},
    {"node_id": "N_TACTIC_WIDE_FUNNEL_CORNERS", "node_type": "tactical_mechanism", "label": "Embudo exterior de Ramallo, Sejas y Torrico forzando centros y desvios a corner en el Capriles", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_REINOSO_RAMALLO_VOLUME", "node_type": "player_profile", "label": "Jair Reinoso + Rodrigo Ramallo + Carlos Sejas concentran 62% del volumen de remate de Aurora con disparo frecuente de media distancia", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_BLANCO_TOBAR_TRANSITION", "node_type": "player_profile", "label": "Doble referencia Oswaldo Blanco + Tommy Tobar (50% cuota de tiro visitante) en juego directo y pelota parada", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_REFEREE_MAIJA_DERBY_FRICTION", "node_type": "context_referee", "label": "Arbitro Anyelo Maija (27.2 faltas/p, 5.1 amarillas/p) en derbi regional de alta friccion en mediocampo", "epistemic_tag": "EXTRACTED"},
    {"node_id": "cat_02_dc_1x", "node_type": "market_target", "label": "Doble Oportunidad - Aurora o Empate (1X)", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_07_corners_over_8.5", "node_type": "market_target", "label": "Corners Totales - Mas de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_home_over_4.5", "node_type": "market_target", "label": "Corners Aurora - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_home_over_5.5", "node_type": "market_target", "label": "Corners Aurora - Mas de 5.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_09_cards_over_4.5", "node_type": "market_target", "label": "Tarjetas Totales - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_11_shots_home_over_13.5", "node_type": "market_target", "label": "Remates Aurora - Mas de 13.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_over_11.5", "node_type": "market_target", "label": "Remates Alt Aurora - Mas de 11.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_under_11.5", "node_type": "market_target", "label": "Remates Alt U. de Vinto - Menos de 11.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_16_shots_alt_total_over_21.5", "node_type": "market_target", "label": "Remates Alt Totales - Mas de 21.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_reinoso_over_2.5", "node_type": "market_target", "label": "Remates Jair Reinoso - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_blanco_over_1.5", "node_type": "market_target", "label": "Remates Oswaldo Blanco - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_22_sot_alt_away_under_4.5", "node_type": "market_target", "label": "Tiros al Arco Alt U. de Vinto - Menos de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_26_fouls_total_over_25.5", "node_type": "market_target", "label": "Faltas Totales - Mas de 25.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_38_passes_home_over_375.5", "node_type": "market_target", "label": "Pases Aurora - Mas de 375.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_CTX_COCHABAMBA_DERBY_2558M", "target": "N_PLAYER_REINOSO_RAMALLO_VOLUME", "relation": "enabled", "weight": 1.25, "epistemic_tag": "EXTRACTED", "why": "La altitud de 2.558m acelera los disparos de media distancia de Sejas, Ramallo y Reinoso", "counter_hypothesis": "Ritmo pausado en mediocampo", "sample_n": 14},
    {"source": "N_COACH_ORTEMAN_WIDE_ATTACK", "target": "N_TACTIC_WIDE_FUNNEL_CORNERS", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Ataque exterior de Aurora por bandas genera 6.0 corners promedio en el Felix Capriles", "counter_hypothesis": "Juego interior exclusivo", "sample_n": 14},
    {"source": "N_COACH_GODOY_COMPACT_BLOCK", "target": "N_DUEL_VINTO_CENTRAL_SHOT_BLOCK", "relation": "caused", "weight": 1.30, "epistemic_tag": "EXTRACTED", "why": "Doble linea de 4 visitante cierra el carril central y bloquea ~28% de tiros frontales", "counter_hypothesis": "Defensa adelantada abierta", "sample_n": 14},
    {"source": "N_DUEL_VINTO_CENTRAL_SHOT_BLOCK", "target": "N_TACTIC_WIDE_FUNNEL_CORNERS", "relation": "enabled", "weight": 1.25, "epistemic_tag": "INFERRED", "why": "Tiros bloqueados por Lencinas/Gimenez se desvian hacia la linea de fondo produciendo corners", "counter_hypothesis": "Rebotes controlados por el arquero", "sample_n": 14},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_07_corners_over_8.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Suma del asedio exterior de Aurora (6.0) y contragolpes de Vinto (3.8) supera 8.5 corners", "counter_hypothesis": "Duelo trabado en circulo central", "sample_n": 14},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_08_corners_home_over_4.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "Aurora supera 4.5 corners propios de forma sistematica cuando lleva el peso ofensivo en el Capriles", "counter_hypothesis": "Goleada temprana en 1T que frene ataques", "sample_n": 14},
    {"source": "N_TACTIC_WIDE_FUNNEL_CORNERS", "target": "cat_08_corners_home_over_5.5", "relation": "caused", "weight": 1.30, "epistemic_tag": "INFERRED", "why": "El volumen de centros de Ramallo y Torrico proyecta 6+ corners de Aurora", "counter_hypothesis": "Baja posesion en campo rival", "sample_n": 14},
    {"source": "N_PLAYER_REINOSO_RAMALLO_VOLUME", "target": "cat_14_shots_alt_home_over_11.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Aurora promedia 15.0 remates totales y los tiros bloqueados suman en Opta/Betano (Instinto 06)", "counter_hypothesis": "Falta de progresion a 3/4 de cancha", "sample_n": 14},
    {"source": "N_PLAYER_REINOSO_RAMALLO_VOLUME", "target": "cat_11_shots_home_over_13.5", "relation": "caused", "weight": 1.32, "epistemic_tag": "EXTRACTED", "why": "Alta frecuencia de remate exterior de Aurora buscando el cupo a Libertadores", "counter_hypothesis": "Control pasivo del balon", "sample_n": 14},
    {"source": "N_PLAYER_REINOSO_RAMALLO_VOLUME", "target": "cat_16_shots_alt_total_over_21.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Los derbis cochabambinos en el Capriles registran 24-27 remates combinados sin fatiga de altura", "counter_hypothesis": "Partido cerrado sin espacios", "sample_n": 14},
    {"source": "N_PLAYER_REINOSO_RAMALLO_VOLUME", "target": "cat_17_shots_reinoso_over_2.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Jair Reinoso absorbe 25% de la cuota de tiros de Aurora y ejecuta penales/tiros libres", "counter_hypothesis": "Sustitucion temprana", "sample_n": 14},
    {"source": "N_COACH_ORTEMAN_WIDE_ATTACK", "target": "cat_02_dc_1x", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Superioridad de plantilla e incentivo directo por Copa Libertadores de Aurora en el Capriles", "counter_hypothesis": "Eficacia maxima de Vinto en contragolpe", "sample_n": 14},
    {"source": "N_COACH_ORTEMAN_WIDE_ATTACK", "target": "cat_38_passes_home_over_375.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Aurora monopoliza la tenencia (~56%) ante el bloque 4-4-2 de Universitario de Vinto", "counter_hypothesis": "Transiciones directas sin elaboracion", "sample_n": 14},
    {"source": "N_COACH_GODOY_COMPACT_BLOCK", "target": "cat_22_sot_alt_away_under_4.5", "relation": "caused", "weight": 1.30, "epistemic_tag": "EXTRACTED", "why": "Plan reactivo de U. de Vinto genera 3.4 SOT esperados al priorizar orden defensivo", "counter_hypothesis": "Partido roto de ida y vuelta", "sample_n": 14},
    {"source": "N_COACH_GODOY_COMPACT_BLOCK", "target": "cat_15_shots_alt_away_under_11.5", "relation": "caused", "weight": 1.25, "epistemic_tag": "INFERRED", "why": "U. de Vinto dosifica salidas y promedia ~10.0 remates totales ante Aurora", "counter_hypothesis": "Desventaja temprana obliga a Vinto a volcarse al ataque", "sample_n": 14},
    {"source": "N_PLAYER_BLANCO_TOBAR_TRANSITION", "target": "cat_17_shots_blanco_over_1.5", "relation": "caused", "weight": 1.28, "epistemic_tag": "EXTRACTED", "why": "Oswaldo Blanco concentra 26% de los remates de U. de Vinto en juego directo y balones aereos", "counter_hypothesis": "Aislamiento total sin envios largos", "sample_n": 14},
    {"source": "N_REFEREE_MAIJA_DERBY_FRICTION", "target": "cat_09_cards_over_4.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Rigurosidad de Anyelo Maija (5.1 amarillas/p) y friccion clasica del duelo regional", "counter_hypothesis": "Arbitraje permisivo", "sample_n": 14},
    {"source": "N_REFEREE_MAIJA_DERBY_FRICTION", "target": "cat_26_fouls_total_over_25.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Cortes tacticos reiterados en mediocampo (27.2 faltas/p con Maija)", "counter_hypothesis": "Fluidez continua sin faltas", "sample_n": 14}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Aurora", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.83, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Universitario de Vinto", "target": "away", "direction": "2", "line": None, "odds_decimal": 3.90, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Aurora o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.22, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o U. de Vinto (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_12", "category_id": "02", "market_title": "Doble Oportunidad - Aurora o U. de Vinto (12)", "target": "home_away", "direction": "12", "line": None, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "DNB - Aurora", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.36, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "DNB - Universitario de Vinto", "target": "away", "direction": "2", "line": None, "odds_decimal": 2.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 1.98, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.88, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_2.5", "category_id": "05", "market_title": "Goles Totales - Menos de 2.5", "target": "total", "direction": "under", "line": 2.5, "odds_decimal": 1.92, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.35, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_handicap_home_minus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - Aurora -0.5", "target": "home", "direction": "home", "line": -0.5, "odds_decimal": 1.83, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_handicap_away_plus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - U. de Vinto +0.5", "target": "away", "direction": "away", "line": 0.5, "odds_decimal": 1.92, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Corners Totales - Mas de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Corners Aurora - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Corners Aurora - Mas de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_over_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Mas de 4.5", "target": "total", "direction": "over", "line": 4.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas U. de Vinto - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_over_13.5", "category_id": "11", "market_title": "Remates Aurora - Mas de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_under_10.5", "category_id": "12", "market_title": "Remates U. de Vinto - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_over_23.5", "category_id": "13", "market_title": "Remates Totales - Mas de 23.5", "target": "total", "direction": "over", "line": 23.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_over_11.5", "category_id": "14", "market_title": "Remates Alt Aurora - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_under_11.5", "category_id": "15", "market_title": "Remates Alt U. de Vinto - Menos de 11.5", "target": "away", "direction": "under", "line": 11.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_21.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 21.5", "target": "total", "direction": "over", "line": 21.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_reinoso_over_2.5", "category_id": "17", "market_title": "Remates Jair Reinoso - Mas de 2.5", "target": "Jair Reinoso", "player_name": "Jair Reinoso", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_blanco_over_1.5", "category_id": "17", "market_title": "Remates Oswaldo Blanco - Mas de 1.5", "target": "Oswaldo Blanco", "player_name": "Oswaldo Blanco", "direction": "over", "line": 1.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco Aurora - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco U. de Vinto - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_over_7.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Mas de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Aurora - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt U. de Vinto - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_over_6.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Mas de 6.5", "target": "total", "direction": "over", "line": 6.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_reinoso_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Jair Reinoso - Mas de 0.5", "target": "Jair Reinoso", "player_name": "Jair Reinoso", "direction": "over", "line": 0.5, "odds_decimal": 1.36, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_blanco_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Oswaldo Blanco - Mas de 0.5", "target": "Oswaldo Blanco", "player_name": "Oswaldo Blanco", "direction": "over", "line": 0.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_away_over_3.5", "category_id": "25", "market_title": "Atajadas Arquero U. de Vinto - Mas de 3.5", "target": "away", "direction": "over", "line": 3.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_over_25.5", "category_id": "26", "market_title": "Faltas Totales - Mas de 25.5", "target": "total", "direction": "over", "line": 25.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_over_12.5", "category_id": "27", "market_title": "Faltas Aurora - Mas de 12.5", "target": "home", "direction": "over", "line": 12.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_over_13.5", "category_id": "28", "market_title": "Faltas U. de Vinto - Mas de 13.5", "target": "away", "direction": "over", "line": 13.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gkicks_home_under_7.5", "category_id": "29", "market_title": "Saques de Meta Aurora - Menos de 7.5", "target": "home", "direction": "under", "line": 7.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gkicks_away_over_8.5", "category_id": "30", "market_title": "Saques de Meta U. de Vinto - Mas de 8.5", "target": "away", "direction": "over", "line": 8.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throwins_home_over_20.5", "category_id": "32", "market_title": "Saques de Banda Aurora - Mas de 20.5", "target": "home", "direction": "over", "line": 20.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throwins_away_over_19.5", "category_id": "33", "market_title": "Saques de Banda U. de Vinto - Mas de 19.5", "target": "away", "direction": "over", "line": 19.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throwins_total_over_40.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 40.5", "target": "total", "direction": "over", "line": 40.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_14.5", "category_id": "35", "market_title": "Entradas Aurora - Mas de 14.5", "target": "home", "direction": "over", "line": 14.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_over_15.5", "category_id": "36", "market_title": "Entradas U. de Vinto - Mas de 15.5", "target": "away", "direction": "over", "line": 15.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_30.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 30.5", "target": "total", "direction": "over", "line": 30.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_over_375.5", "category_id": "38", "market_title": "Pases Aurora - Mas de 375.5", "target": "home", "direction": "over", "line": 375.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_under_340.5", "category_id": "39", "market_title": "Pases U. de Vinto - Menos de 340.5", "target": "away", "direction": "under", "line": 340.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_over_715.5", "category_id": "40", "market_title": "Pases Totales - Mas de 715.5", "target": "total", "direction": "over", "line": 715.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261110_ba0ad7fbe7",
    "fixture_id": "fix_aurora_vs_universitario_de_vinto_2026-11-10",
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
