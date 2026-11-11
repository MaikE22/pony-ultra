import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261110_f1cca25956")
run_dir.mkdir(parents=True, exist_ok=True)
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "Once Caldas",
    "expected_goals": 1.32,
    "expected_xg": 1.28,
    "expected_shots": 13.0,
    "sot_accuracy_rate": 0.355,
    "opponent_block_rate": 0.29,
    "expected_corners": 5.0,
    "expected_fouls": 13.6,
    "expected_cards": 2.7,
    "expected_goal_kicks": 7.8,
    "expected_throw_ins": 21.0,
    "expected_tackles": 17.2,
    "expected_passes": 385.0,
    "overdispersion_k": 8.5,
    "sample_n": 10,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.18,
    "referee_discipline_multiplier": 1.14,
    "player_profiles": [
        {"player": "Dayro Moreno", "position": "ST", "share": 0.31, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 90},
        {"player": "Michael Barrios", "position": "LW", "share": 0.16, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Jefry Zapata", "position": "RW", "share": 0.15, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Mateo García", "position": "CM", "share": 0.09, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Alejandro García", "position": "CAM", "share": 0.10, "sot_rate": 0.31, "starter_confirmed": True, "expected_minutes": 76}
    ]
}

away_params = {
    "name": "Atletico Nacional",
    "expected_goals": 1.42,
    "expected_xg": 1.40,
    "expected_shots": 14.0,
    "sot_accuracy_rate": 0.37,
    "opponent_block_rate": 0.28,
    "expected_corners": 5.5,
    "expected_fouls": 13.8,
    "expected_cards": 2.8,
    "expected_goal_kicks": 7.4,
    "expected_throw_ins": 19.8,
    "expected_tackles": 16.6,
    "expected_passes": 445.0,
    "overdispersion_k": 8.5,
    "sample_n": 10,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.22,
    "referee_discipline_multiplier": 1.14,
    "player_profiles": [
        {"player": "Alfredo Morelos", "position": "ST", "share": 0.27, "sot_rate": 0.38, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Edwin Cardona", "position": "CAM", "share": 0.21, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Marino Hinestroza", "position": "RW", "share": 0.15, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Andrés Sarmiento", "position": "LW", "share": 0.12, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 72},
        {"player": "Andrés Román", "position": "RB", "share": 0.08, "sot_rate": 0.31, "starter_confirmed": True, "expected_minutes": 88}
    ]
}

nodes = [
    {"node_id": "N_CTX_PALOGRANDE_2160M_GUARNE_PARITY", "node_type": "context_environmental", "label": "Estadio Palogrande Manizales (2.160 msnm, 15C): Nacional entrena a 2.150 msnm en Guarne (0 penalizacion hipoxica) y la menor densidad del aire acelera el remate exterior", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_ABS_OSPINA_ROTATION", "node_type": "player_profile", "label": "Rotacion bajo palos en Atletico Nacional (Luis Marquinez titular) + gestion fisica de Juan Manuel Zapata; plantel titular completo en Once Caldas", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_HERRERA_DIRECT_VOLUME", "node_type": "tactical_system", "label": "Once Caldas (4-2-3-1, Hernan Dario Herrera): bloque compacto (PPDA 11.4, 47% posesion), transicion vertical con Michael Barrios y Jefry Zapata y descarga a Dayro Moreno", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_NACIONAL_WIDE_OVERLOAD", "node_type": "tactical_system", "label": "Atletico Nacional (4-2-3-1, Efrain Juarez / Diego Arias): 53% posesion (~445 pases/90, PPDA 9.8), amplitud profunda con Andres Roman y Marino Hinestroza y creacion de Edwin Cardona", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_BILATERAL_CENTRAL_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Doble cerrojo frontal de centrales (Tesillo + Aguirre en Nacional y Jorge Cardona + Palacios en Once Caldas, block_rate=0.28-0.29) desviando tiros a corner", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_DAYRO_MORENO_HUB", "node_type": "player_profile", "label": "Dayro Moreno (31% share de tiro en Once Caldas, 90 min, penales, tiros libres y media distancia en Palogrande)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_MORELOS_CARDONA_AXIS", "node_type": "player_profile", "label": "Alfredo Morelos (27% share, 38% SOT) y Edwin Cardona (21% share, 35% SOT, balon parado) concentran el 48% de los 14.0 remates proyectados de Nacional", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_REFEREE_ARARAT_SANTIAGO_RIGOR", "node_type": "context_referee", "label": "Arbitraje Dimayor (Nolberto Ararat / Bismarks Santiago, 26.8 faltas/p, 5.15 amarillas/p, 0.28 rojas/p): alto rigor disciplinario en clasico regional", "epistemic_tag": "EXTRACTED"},
    {"node_id": "cat_02_dc_x2", "node_type": "market_target", "label": "Doble Oportunidad - Empate o Atletico Nacional (X2)", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_04_btts_yes", "node_type": "market_target", "label": "Ambos Equipos Marcan - Si", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_07_corners_over_8.5", "node_type": "market_target", "label": "Corners Totales - Mas de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_away_over_4.5", "node_type": "market_target", "label": "Corners Atletico Nacional - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_09_cards_total_over_4.5", "node_type": "market_target", "label": "Tarjetas Totales - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_10_cards_away_over_2.5", "node_type": "market_target", "label": "Tarjetas Atletico Nacional - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_11_shots_home_over_11.5", "node_type": "market_target", "label": "Remates Once Caldas - Mas de 11.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_12_shots_away_over_12.5", "node_type": "market_target", "label": "Remates Atletico Nacional - Mas de 12.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_13_shots_total_over_23.5", "node_type": "market_target", "label": "Remates Totales - Mas de 23.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_over_10.5", "node_type": "market_target", "label": "Remates Alt Once Caldas - Mas de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_over_10.5", "node_type": "market_target", "label": "Remates Alt Atletico Nacional - Mas de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_16_shots_alt_total_over_21.5", "node_type": "market_target", "label": "Remates Alt Totales - Mas de 21.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_dayro_over_2.5", "node_type": "market_target", "label": "Remates Dayro Moreno - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_morelos_over_2.5", "node_type": "market_target", "label": "Remates Alfredo Morelos - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_cardona_over_1.5", "node_type": "market_target", "label": "Remates Edwin Cardona - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_21_sot_alt_home_over_3.5", "node_type": "market_target", "label": "Tiros al Arco Alt Once Caldas - Mas de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_22_sot_alt_away_over_3.5", "node_type": "market_target", "label": "Tiros al Arco Alt Atletico Nacional - Mas de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_23_sot_alt_total_over_7.5", "node_type": "market_target", "label": "Tiros al Arco Alt Totales - Mas de 7.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_24_sot_dayro_over_1.5", "node_type": "market_target", "label": "Tiros al Arco Dayro Moreno - Mas de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_24_sot_morelos_over_0.5", "node_type": "market_target", "label": "Tiros al Arco Alfredo Morelos - Mas de 0.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_25_saves_home_over_3.5", "node_type": "market_target", "label": "Atajadas James Aguirre (Once Caldas) - Mas de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_26_fouls_total_over_25.5", "node_type": "market_target", "label": "Faltas Totales - Mas de 25.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_29_gkicks_home_over_7.5", "node_type": "market_target", "label": "Saques de Meta Once Caldas - Mas de 7.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_CTX_PALOGRANDE_2160M_GUARNE_PARITY", "target": "N_PLAYER_DAYRO_MORENO_HUB", "relation": "enabled", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "La altitud de Manizales (2.160 msnm) y el cesped rapido por humedad (85%) potencian el disparo de media y larga distancia de Dayro Moreno", "counter_hypothesis": "Aislamiento total de Dayro sin balones frontales", "sample_n": 10},
    {"source": "N_CTX_PALOGRANDE_2160M_GUARNE_PARITY", "target": "N_PLAYER_MORELOS_CARDONA_AXIS", "relation": "enabled", "weight": 1.41, "epistemic_tag": "EXTRACTED", "why": "Nacional entrena a 2.150 msnm en Guarne manteniendo su ritmo fisico intacto en los 90 minutos y aprovechando el vuelo rapido para los tiros de Edwin Cardona", "counter_hypothesis": "Desgaste temprano visitante", "sample_n": 10},
    {"source": "N_PLAYER_DAYRO_MORENO_HUB", "target": "cat_17_shots_dayro_over_2.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "Dayro Moreno absorbe el 31% de los remates de Once Caldas (~4.03 tiros esperados en 90 minutos, incluyendo bloqueados Opta y tiros libres)", "counter_hypothesis": "Menos de 3 intentos de Dayro en su casa", "sample_n": 10},
    {"source": "N_PLAYER_DAYRO_MORENO_HUB", "target": "cat_24_sot_dayro_over_1.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Dayro registra 36% de punteria al arco (~1.45 SOT esperados) y ejecuta los penaltis locales", "counter_hypothesis": "Bloqueo frontal de Tesillo y Aguirre filtra sus tiros", "sample_n": 10},
    {"source": "N_PLAYER_MORELOS_CARDONA_AXIS", "target": "cat_17_shots_morelos_over_2.5", "relation": "caused", "weight": 1.41, "epistemic_tag": "EXTRACTED", "why": "Alfredo Morelos concentra el 27% de la cuota de tiro verdolaga (~3.78 remates esperados) atacando los centros de Roman e Hinestroza", "counter_hypothesis": "Sustitucion temprana", "sample_n": 10},
    {"source": "N_PLAYER_MORELOS_CARDONA_AXIS", "target": "cat_24_sot_morelos_over_0.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Morelos registra 38% de precision entre los tres palos (~1.44 SOT esperados)", "counter_hypothesis": "Bloqueo total de Jorge Cardona", "sample_n": 10},
    {"source": "N_PLAYER_MORELOS_CARDONA_AXIS", "target": "cat_17_shots_cardona_over_1.5", "relation": "caused", "weight": 1.43, "epistemic_tag": "EXTRACTED", "why": "Edwin Cardona absorbe el 21% de los tiros de Nacional (~2.94 remates esperados) incluyendo tiros libres y media distancia a 2.160m", "counter_hypothesis": "Cardona se limita a pasar sin rematar", "sample_n": 10},
    {"source": "N_COACH_HERRERA_DIRECT_VOLUME", "target": "N_BILATERAL_CENTRAL_SHOT_BLOCK", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "El intercambio de ataques directos y remates desde la frontal choca con los bloques de Tesillo/Aguirre y Cardona/Palacios", "counter_hypothesis": "Defensas abiertas sin oposicion", "sample_n": 10},
    {"source": "N_BILATERAL_CENTRAL_SHOT_BLOCK", "target": "cat_07_corners_over_8.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "El desborde de Barrios/Zapata y Roman/Hinestroza mas el 28-29% de tiros bloqueados proyecta 10.5 corners totales (>8.5)", "counter_hypothesis": "Juego centralizado sin llegadas por banda", "sample_n": 10},
    {"source": "N_COACH_NACIONAL_WIDE_OVERLOAD", "target": "cat_08_corners_away_over_4.5", "relation": "caused", "weight": 1.41, "epistemic_tag": "EXTRACTED", "why": "La profundidad de Andres Roman y Marino Hinestroza por banda derecha genera 5.5+ corners para Atletico Nacional", "counter_hypothesis": "Nacional replegado todo el partido", "sample_n": 10},
    {"source": "N_BILATERAL_CENTRAL_SHOT_BLOCK", "target": "cat_16_shots_alt_total_over_21.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "Instinto 06: los remates bloqueados cuentan como Remates Totales Opta, sosteniendo una media combinada de 27.0 tiros (13.0 OC + 14.0 NAL)", "counter_hypothesis": "Ritmo lento con menos de 20 tiros", "sample_n": 10},
    {"source": "N_BILATERAL_CENTRAL_SHOT_BLOCK", "target": "cat_13_shots_total_over_23.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Alto volumen bilateral de media distancia en Palogrande (27.0 remates proyectados)", "counter_hypothesis": "Partido trabado sin disparos", "sample_n": 10},
    {"source": "N_COACH_HERRERA_DIRECT_VOLUME", "target": "cat_14_shots_alt_home_over_10.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Once Caldas promedia 13.0 remates en casa impulsado por Dayro Moreno, Barrios y Zapata (>10.5)", "counter_hypothesis": "Once Caldas sin pisar campo rival", "sample_n": 10},
    {"source": "N_COACH_HERRERA_DIRECT_VOLUME", "target": "cat_11_shots_home_over_11.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Insistencia rematadora del equipo del Arriero Herrera en Manizales", "counter_hypothesis": "Expulsion temprana local", "sample_n": 10},
    {"source": "N_COACH_NACIONAL_WIDE_OVERLOAD", "target": "cat_15_shots_alt_away_over_10.5", "relation": "caused", "weight": 1.43, "epistemic_tag": "EXTRACTED", "why": "Atletico Nacional proyecta 14.0 remates totales con Morelos, Cardona, Hinestroza y Sarmiento (>10.5)", "counter_hypothesis": "Nacional especulando sin patear al arco", "sample_n": 10},
    {"source": "N_COACH_NACIONAL_WIDE_OVERLOAD", "target": "cat_12_shots_away_over_12.5", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "Superioridad posesiva (53%) y transiciones 3v3 de Nacional generando 14.0 tiros", "counter_hypothesis": "Bloqueo de salida visitante", "sample_n": 10},
    {"source": "N_COACH_NACIONAL_WIDE_OVERLOAD", "target": "cat_22_sot_alt_away_over_3.5", "relation": "caused", "weight": 1.41, "epistemic_tag": "EXTRACTED", "why": "Nacional proyecta ~5.2 SOT en 90 minutos, superando la linea alternativa de 3.5 tiros al arco", "counter_hypothesis": "Falta total de punteria verdolaga", "sample_n": 10},
    {"source": "N_COACH_HERRERA_DIRECT_VOLUME", "target": "cat_21_sot_alt_home_over_3.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Once Caldas proyecta ~4.6 SOT en Palogrande con Dayro y Barrios", "counter_hypothesis": "Menos de 3 tiros al arco locales", "sample_n": 10},
    {"source": "N_PLAYER_MORELOS_CARDONA_AXIS", "target": "cat_25_saves_home_over_3.5", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "Instinto 05: los ~5.2 SOT esperados de Nacional sobre cesped humedo exigen 4+ paradas de James Aguirre", "counter_hypothesis": "Baja exigencia al arquero local", "sample_n": 10},
    {"source": "N_COACH_NACIONAL_WIDE_OVERLOAD", "target": "cat_02_dc_x2", "relation": "enabled", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Aclimatacion total de Nacional (Guarne 2.150m) y mayor xG esperado (1.40 vs 1.28) respaldan el X2 visitante", "counter_hypothesis": "Triunfo local por balon parado", "sample_n": 10},
    {"source": "N_ABS_OSPINA_ROTATION", "target": "cat_04_btts_yes", "relation": "enabled", "weight": 1.37, "epistemic_tag": "EXTRACTED", "why": "Ambos ataques superan 1.28 xG (Dayro Moreno vs Alfredo Morelos/Cardona) con rotacion en el arco visitante", "counter_hypothesis": "Empate 0-0 cerrado", "sample_n": 10},
    {"source": "N_REFEREE_ARARAT_SANTIAGO_RIGOR", "target": "cat_09_cards_total_over_4.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "Arbitraje de 5.15 amarillas y 0.28 rojas/partido (multiplicador 1.14x) sobre una base de 5.5 tarjetas en un clasico de alta friccion", "counter_hypothesis": "Partido sin faltas tacticas", "sample_n": 10},
    {"source": "N_REFEREE_ARARAT_SANTIAGO_RIGOR", "target": "cat_10_cards_away_over_2.5", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "Campuzano, Guzmán y Tesillo cortan las transiciones de Barrios y Dayro Moreno", "counter_hypothesis": "Menos de 2 amarillas visitantes", "sample_n": 10},
    {"source": "N_REFEREE_ARARAT_SANTIAGO_RIGOR", "target": "cat_26_fouls_total_over_25.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Media combinada de 27.4 faltas esperadas (13.6 OC + 13.8 NAL) en duelo directo por cuadrangulares", "counter_hypothesis": "Fluidez inusual sin cortes", "sample_n": 10},
    {"source": "N_COACH_NACIONAL_WIDE_OVERLOAD", "target": "cat_29_gkicks_home_over_7.5", "relation": "caused", "weight": 1.37, "epistemic_tag": "INFERRED", "why": "Los 14.0 remates y centros profundos de Nacional generan ~7.8 saques de meta para James Aguirre", "counter_hypothesis": "Pocos tiros desviados visitantes", "sample_n": 10}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Once Caldas", "target": "home", "direction": "1", "line": None, "odds_decimal": 2.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Atletico Nacional", "target": "away", "direction": "2", "line": None, "odds_decimal": 2.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Once Caldas o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Atletico Nacional (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 1.44, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "DNB - Atletico Nacional", "target": "away", "direction": "2", "line": 0.0, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Equipos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Equipos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.28, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_away_plus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - Atletico Nacional +0.5", "target": "away", "direction": "away", "line": 0.5, "odds_decimal": 1.44, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Corners Totales - Mas de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 1.92, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_away_over_4.5", "category_id": "08", "market_title": "Corners Atletico Nacional - Mas de 4.5", "target": "away", "direction": "over", "line": 4.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_total_over_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Mas de 4.5", "target": "total", "direction": "over", "line": 4.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_away_over_2.5", "category_id": "10", "market_title": "Tarjetas Atletico Nacional - Mas de 2.5", "target": "away", "direction": "over", "line": 2.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_over_11.5", "category_id": "11", "market_title": "Remates Once Caldas - Mas de 11.5", "target": "home", "direction": "over", "line": 11.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_over_12.5", "category_id": "12", "market_title": "Remates Atletico Nacional - Mas de 12.5", "target": "away", "direction": "over", "line": 12.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_over_23.5", "category_id": "13", "market_title": "Remates Totales - Mas de 23.5", "target": "total", "direction": "over", "line": 23.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_over_10.5", "category_id": "14", "market_title": "Remates Alt Once Caldas - Mas de 10.5", "target": "home", "direction": "over", "line": 10.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_over_10.5", "category_id": "15", "market_title": "Remates Alt Atletico Nacional - Mas de 10.5", "target": "away", "direction": "over", "line": 10.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_21.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 21.5", "target": "total", "direction": "over", "line": 21.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_dayro_over_2.5", "category_id": "17", "market_title": "Remates Dayro Moreno - Mas de 2.5", "target": "Dayro Moreno", "player_name": "Dayro Moreno", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_morelos_over_2.5", "category_id": "17", "market_title": "Remates Alfredo Morelos - Mas de 2.5", "target": "Alfredo Morelos", "player_name": "Alfredo Morelos", "direction": "over", "line": 2.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_cardona_over_1.5", "category_id": "17", "market_title": "Remates Edwin Cardona - Mas de 1.5", "target": "Edwin Cardona", "player_name": "Edwin Cardona", "direction": "over", "line": 1.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_over_3.5", "category_id": "18", "market_title": "Tiros al Arco Once Caldas - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_over_4.5", "category_id": "19", "market_title": "Tiros al Arco Atletico Nacional - Mas de 4.5", "target": "away", "direction": "over", "line": 4.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_over_8.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Once Caldas - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_over_3.5", "category_id": "22", "market_title": "Tiros al Arco Alt Atletico Nacional - Mas de 3.5", "target": "away", "direction": "over", "line": 3.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_over_7.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Mas de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_dayro_over_1.5", "category_id": "24", "market_title": "Tiros al Arco Dayro Moreno - Mas de 1.5", "target": "Dayro Moreno", "player_name": "Dayro Moreno", "direction": "over", "line": 1.5, "odds_decimal": 2.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_morelos_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Alfredo Morelos - Mas de 0.5", "target": "Alfredo Morelos", "player_name": "Alfredo Morelos", "direction": "over", "line": 0.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_home_over_3.5", "category_id": "25", "market_title": "Atajadas James Aguirre (Once Caldas) - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_over_25.5", "category_id": "26", "market_title": "Faltas Totales - Mas de 25.5", "target": "total", "direction": "over", "line": 25.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_over_12.5", "category_id": "27", "market_title": "Faltas Once Caldas - Mas de 12.5", "target": "home", "direction": "over", "line": 12.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_over_12.5", "category_id": "28", "market_title": "Faltas Atletico Nacional - Mas de 12.5", "target": "away", "direction": "over", "line": 12.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gkicks_home_over_7.5", "category_id": "29", "market_title": "Saques de Meta Once Caldas - Mas de 7.5", "target": "home", "direction": "over", "line": 7.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gkicks_away_over_6.5", "category_id": "30", "market_title": "Saques de Meta Atletico Nacional - Mas de 6.5", "target": "away", "direction": "over", "line": 6.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throwins_home_over_19.5", "category_id": "32", "market_title": "Saques de Banda Once Caldas - Mas de 19.5", "target": "home", "direction": "over", "line": 19.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throwins_away_over_18.5", "category_id": "33", "market_title": "Saques de Banda Atletico Nacional - Mas de 18.5", "target": "away", "direction": "over", "line": 18.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throwins_total_over_38.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 38.5", "target": "total", "direction": "over", "line": 38.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_15.5", "category_id": "35", "market_title": "Entradas Once Caldas - Mas de 15.5", "target": "home", "direction": "over", "line": 15.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_over_15.5", "category_id": "36", "market_title": "Entradas Atletico Nacional - Mas de 15.5", "target": "away", "direction": "over", "line": 15.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_31.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 31.5", "target": "total", "direction": "over", "line": 31.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_over_355.5", "category_id": "38", "market_title": "Pases Once Caldas - Mas de 355.5", "target": "home", "direction": "over", "line": 355.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_over_405.5", "category_id": "39", "market_title": "Pases Atletico Nacional - Mas de 405.5", "target": "away", "direction": "over", "line": 405.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_over_785.5", "category_id": "40", "market_title": "Pases Totales - Mas de 785.5", "target": "total", "direction": "over", "line": 785.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": False, "offer_status": "NOT_OFFERED_VERIFIED", "access_status": "VISITED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261110_f1cca25956",
    "fixture_id": "fix_once_caldas_vs_atletico_nacional_2026-11-10",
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
print("Saved input_bundle.json successfully.")
