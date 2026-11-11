import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261110_4e3278f576")
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "Real Madrid Women",
    "expected_goals": 2.15,
    "expected_xg": 2.10,
    "expected_shots": 16.4,
    "sot_accuracy_rate": 0.378,
    "opponent_block_rate": 0.29,
    "expected_corners": 6.4,
    "expected_fouls": 10.4,
    "expected_cards": 1.4,
    "expected_goal_kicks": 6.8,
    "expected_throw_ins": 18.5,
    "expected_tackles": 14.8,
    "expected_passes": 505.0,
    "overdispersion_k": 8.5,
    "sample_n": 11,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.22,
    "referee_discipline_multiplier": 0.92,
    "player_profiles": [
        {"player": "Caroline Weir", "position": "CAM", "share": 0.22, "sot_rate": 0.42, "starter_confirmed": True, "expected_minutes": 86},
        {"player": "Signe Bruun", "position": "ST", "share": 0.20, "sot_rate": 0.41, "starter_confirmed": True, "expected_minutes": 76},
        {"player": "Alba Redondo", "position": "ST", "share": 0.18, "sot_rate": 0.40, "starter_confirmed": False, "expected_minutes": 68},
        {"player": "Linda Caicedo", "position": "LW", "share": 0.16, "sot_rate": 0.38, "starter_confirmed": True, "expected_minutes": 75},
        {"player": "Athenea del Castillo", "position": "RW", "share": 0.14, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 80}
    ]
}

away_params = {
    "name": "Paris FC Women",
    "expected_goals": 0.92,
    "expected_xg": 0.98,
    "expected_shots": 9.2,
    "sot_accuracy_rate": 0.34,
    "opponent_block_rate": 0.22,
    "expected_corners": 3.6,
    "expected_fouls": 11.8,
    "expected_cards": 1.8,
    "expected_goal_kicks": 8.8,
    "expected_throw_ins": 20.2,
    "expected_tackles": 16.5,
    "expected_passes": 355.0,
    "overdispersion_k": 8.5,
    "sample_n": 10,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.14,
    "referee_discipline_multiplier": 0.92,
    "player_profiles": [
        {"player": "Julie Dufour", "position": "LW", "share": 0.24, "sot_rate": 0.38, "starter_confirmed": True, "expected_minutes": 85},
        {"player": "Kessya Bussy", "position": "ST", "share": 0.21, "sot_rate": 0.37, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Gaëtane Thiney", "position": "CAM", "share": 0.14, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 74}
    ]
}

nodes = [
    {"node_id": "N_CTX_UWCL_MD4_URGENCY", "node_type": "context_environmental", "label": "Urgencia competitiva Real Madrid W (0V-3E-0D, 3 pts) obligado a lograr su primer triunfo en Valdebebas ante Paris FC W (2 pts)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_ABS_CLARA_MATEO_SUSPENDED", "node_type": "player_profile", "label": "Baja por sancion de Clara Mateo (delantera/creadora #1 de Paris FC, roja vs Hacken) reduciendo -14% xG y concentrando tiros en Dufour/Bussy", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_ABS_SANDIE_TOLETTI_OUT", "node_type": "player_profile", "label": "Baja de Sandie Toletti en Real Madrid -> doble pivote Melanie Leupolz + Filippa Angeldahl de alta retencion (~88% pase)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "node_type": "tactical_system", "label": "Real Madrid W (4-2-3-1, Pau Quesada): posesion dominante (~61%, 505 pases/90, PPDA 8.6) y sobrecarga exterior con Olga Carmona, Linda Caicedo y Athenea", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_SOUBEYRAND_MIDLOW_BLOCK", "node_type": "tactical_system", "label": "Paris FC W (4-5-1, Sandrine Soubeyrand): bloque medio-bajo compacto (PPDA 13.8, ~355 pases/90) que protege pasillos interiores", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PFC_CENTRAL_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Muro central de Paris FC (Ould Hocine + Greboval + Korosec) con alta tasa de bloqueo frontal (block_rate=0.29) y despejes a banda/fondo", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_WEIR_BRUUN_AXIS", "node_type": "player_profile", "label": "Caroline Weir (22% cuota de tiro, 42% SOT, balon parado) y Signe Bruun (20% cuota, 41% SOT en area) lideran el volumen rematador local", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_REFEREE_EMILY_HEASLIP", "node_type": "context_referee", "label": "Arbitra Emily Heaslip (ENG, 21.2 faltas/p, 2.85 amarillas/p): criterio fluido europeo con baja tasa de interrupcion", "epistemic_tag": "EXTRACTED"},
    {"node_id": "cat_01_1x2_home", "node_type": "market_target", "label": "1X2 - Real Madrid Femenino", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_02_dc_1x", "node_type": "market_target", "label": "Doble Oportunidad - Real Madrid o Empate (1X)", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_07_corners_over_8.5", "node_type": "market_target", "label": "Corners Totales - Mas de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_home_over_4.5", "node_type": "market_target", "label": "Corners Real Madrid - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_home_over_5.5", "node_type": "market_target", "label": "Corners Real Madrid - Mas de 5.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_09_cards_total_under_4.5", "node_type": "market_target", "label": "Tarjetas Totales - Menos de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_10_cards_home_under_2.5", "node_type": "market_target", "label": "Tarjetas Real Madrid - Menos de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_11_shots_home_over_13.5", "node_type": "market_target", "label": "Remates Real Madrid - Mas de 13.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_12_shots_away_under_10.5", "node_type": "market_target", "label": "Remates Paris FC - Menos de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_over_12.5", "node_type": "market_target", "label": "Remates Alt Real Madrid - Mas de 12.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_under_11.5", "node_type": "market_target", "label": "Remates Alt Paris FC - Menos de 11.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_weir_over_2.5", "node_type": "market_target", "label": "Remates Caroline Weir - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_19_sot_away_under_3.5", "node_type": "market_target", "label": "Tiros al Arco Paris FC - Menos de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_21_sot_alt_home_over_3.5", "node_type": "market_target", "label": "Tiros al Arco Alt Real Madrid - Mas de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_22_sot_alt_away_under_4.5", "node_type": "market_target", "label": "Tiros al Arco Alt Paris FC - Menos de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_24_sot_weir_over_0.5", "node_type": "market_target", "label": "Tiros al Arco Caroline Weir - Mas de 0.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_24_sot_bruun_over_0.5", "node_type": "market_target", "label": "Tiros al Arco Signe Bruun - Mas de 0.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_26_fouls_total_under_24.5", "node_type": "market_target", "label": "Faltas Totales - Menos de 24.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_30_gkicks_away_over_7.5", "node_type": "market_target", "label": "Saques de Meta Paris FC - Mas de 7.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_38_passes_home_over_445.5", "node_type": "market_target", "label": "Pases Real Madrid - Mas de 445.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_39_passes_away_under_395.5", "node_type": "market_target", "label": "Pases Paris FC - Menos de 395.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_CTX_UWCL_MD4_URGENCY", "target": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Tres empates consecutivos en UWCL obligan al Real Madrid a monopolizar balon y atacar desde el minuto 1 en el Alfredo Di Stefano", "counter_hypothesis": "Ritmo conservador especulando con el empate", "sample_n": 11},
    {"source": "N_ABS_SANDIE_TOLETTI_OUT", "target": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "relation": "enabled", "weight": 1.34, "epistemic_tag": "EXTRACTED", "why": "El doble pivote Leupolz + Angeldahl incrementa la seguridad asociativa (~88% precision) en campo rival", "counter_hypothesis": "Perdidas en salida de balon bajo presion", "sample_n": 11},
    {"source": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "target": "cat_38_passes_home_over_445.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "El 61% de posesion local proyecta ~505 pases ante el repliegue 4-5-1 de Paris FC, superando con holgura la linea de 445.5", "counter_hypothesis": "Ventaja 2-0 en 20 minutos que ceda la iniciativa", "sample_n": 11},
    {"source": "N_COACH_SOUBEYRAND_MIDLOW_BLOCK", "target": "cat_39_passes_away_under_395.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Paris FC repliega en bloque medio-bajo (PPDA 13.8) y lanza transiciones directas a Dufour/Bussy (~355 pases esperados)", "counter_hypothesis": "Paris FC monopolizando la posesion en Madrid", "sample_n": 10},
    {"source": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "target": "N_PFC_CENTRAL_SHOT_BLOCK", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "La amplitud de Carmona/Caicedo y Athenea estira a Paris FC pero choca con el embudo central de Ould Hocine, Greboval y Korosec", "counter_hypothesis": "Defensa visitante adelantada dejando pasillos interiores libres", "sample_n": 11},
    {"source": "N_PFC_CENTRAL_SHOT_BLOCK", "target": "cat_08_corners_home_over_4.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "El 29% de bloqueo frontal visitante mas los despejes de Bogaert/De Almeida ante Caicedo y Athenea proyectan 6.4+ corners locales", "counter_hypothesis": "Baja produccion por bandas locales", "sample_n": 11},
    {"source": "N_PFC_CENTRAL_SHOT_BLOCK", "target": "cat_08_corners_home_over_5.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Asedio sostenido por ambos carriles exteriores en Valdebebas impulsa la linea de 5.5 corners del Real Madrid", "counter_hypothesis": "Efectividad inmediata en los primeros centros sin rechaces", "sample_n": 11},
    {"source": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "target": "cat_07_corners_over_8.5", "relation": "caused", "weight": 1.36, "epistemic_tag": "EXTRACTED", "why": "Media combinada de 10.0 corners esperados (6.4 Real Madrid + 3.6 Paris FC en transicion)", "counter_hypothesis": "Juego trabado en el circulo central sin llegadas a linea de fondo", "sample_n": 11},
    {"source": "N_PFC_CENTRAL_SHOT_BLOCK", "target": "cat_14_shots_alt_home_over_12.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "Instinto 06: los tiros bloqueados cuentan como Remates Totales Opta, sosteniendo 16.4 disparos esperados del Real Madrid (>12.5)", "counter_hypothesis": "Circulacion esteril sin disparos desde la frontal", "sample_n": 11},
    {"source": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "target": "cat_11_shots_home_over_13.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Volumen ofensivo estructural de 16.4 remates locales en el Di Stefano con Weir, Bruun, Caicedo y Athenea", "counter_hypothesis": "Expulsion temprana de una jugadora local", "sample_n": 11},
    {"source": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "target": "cat_30_gkicks_away_over_7.5", "relation": "caused", "weight": 1.36, "epistemic_tag": "INFERRED", "why": "El alto volumen de tiros desviados (~10.2 fuera/bloqueados) y centros profundos locales genera ~8.8 saques de meta de Paris FC", "counter_hypothesis": "Precision extrema al arco sin balones por linea de fondo", "sample_n": 11},
    {"source": "N_PLAYER_WEIR_BRUUN_AXIS", "target": "cat_17_shots_weir_over_2.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Caroline Weir absorbe el 22% de los tiros del Real Madrid (~3.6 remates esperados) y ejecuta tiros libres directos", "counter_hypothesis": "Marcaje individual asfixiante de Korosec todo el partido", "sample_n": 11},
    {"source": "N_PLAYER_WEIR_BRUUN_AXIS", "target": "cat_24_sot_weir_over_0.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Weir promedia 42% de punteria al arco (~1.5 SOT esperados en 86 minutos)", "counter_hypothesis": "Todos sus disparos son bloqueados por la defensa", "sample_n": 11},
    {"source": "N_PLAYER_WEIR_BRUUN_AXIS", "target": "cat_24_sot_bruun_over_0.5", "relation": "caused", "weight": 1.36, "epistemic_tag": "EXTRACTED", "why": "Signe Bruun (20% cuota, 41% SOT) remata a bocajarro los centros laterales de Carmona y Athenea", "counter_hypothesis": "Rotacion temprana al descanso por Alba Redondo", "sample_n": 11},
    {"source": "N_ABS_CLARA_MATEO_SUSPENDED", "target": "cat_22_sot_alt_away_under_4.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "La sancion de Clara Mateo merma la finalizacion de Paris FC (-14% xG), dejando a las visitantes en ~3.1 SOT esperados (<4.5)", "counter_hypothesis": "Partido descontrolado de transiciones con 6+ tiros a puerta visitantes", "sample_n": 10},
    {"source": "N_ABS_CLARA_MATEO_SUSPENDED", "target": "cat_19_sot_away_under_3.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Sin Mateo, Dufour y Bussy quedan aisladas ante Lakrar y Maria Mendez (~3.1 SOT proyectados)", "counter_hypothesis": "Acierto extraordinario de media distancia visitante", "sample_n": 10},
    {"source": "N_ABS_CLARA_MATEO_SUSPENDED", "target": "cat_15_shots_alt_away_under_11.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Paris FC sin su referencia ofensiva proyecta 9.2 remates totales ante la presion tras perdida del Real Madrid (PPDA 8.6)", "counter_hypothesis": "Desventaja temprana obliga a Paris FC a lanzar centros constantes", "sample_n": 10},
    {"source": "N_ABS_CLARA_MATEO_SUSPENDED", "target": "cat_12_shots_away_under_10.5", "relation": "caused", "weight": 1.34, "epistemic_tag": "EXTRACTED", "why": "Baja frecuencia de llegada visitante en salidas de UWCL sin Clara Mateo", "counter_hypothesis": "Mas de 11 tiros lejanos en el segundo tiempo", "sample_n": 10},
    {"source": "N_ABS_CLARA_MATEO_SUSPENDED", "target": "cat_02_dc_1x", "relation": "enabled", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "Superioridad estructural del Real Madrid en casa (xG 2.10 vs 0.98) reforzada por la baja de Mateo en Paris FC", "counter_hypothesis": "Victoria sorpresa visitante por errores defensivos locales", "sample_n": 11},
    {"source": "N_CTX_UWCL_MD4_URGENCY", "target": "cat_01_1x2_home", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Diferencial neto de +1.12 xG a favor del Real Madrid Femenino en Valdebebas", "counter_hypothesis": "Cuarto empate consecutivo en fase de liga", "sample_n": 11},
    {"source": "N_COACH_PAU_QUESADA_WIDE_SIEGE", "target": "cat_21_sot_alt_home_over_3.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Real Madrid proyecta ~6.2 tiros a puerta en 90 minutos, superando la linea alternativa de 3.5 SOT", "counter_hypothesis": "Bloqueo total de Paris FC limitando al RM a <=3 SOT", "sample_n": 11},
    {"source": "N_REFEREE_EMILY_HEASLIP", "target": "cat_26_fouls_total_under_24.5", "relation": "caused", "weight": 1.36, "epistemic_tag": "EXTRACTED", "why": "Emily Heaslip promedia 21.2 faltas/partido y ambos conjuntos priorizan orden posicional sobre contacto fisico", "counter_hypothesis": "Final caliente con perdidas de tiempo y faltas tacticas continuas", "sample_n": 11},
    {"source": "N_REFEREE_EMILY_HEASLIP", "target": "cat_09_cards_total_under_4.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Media combinada de 3.2 tarjetas esperadas bajo el arbitraje permisivo de Emily Heaslip (2.85 amarillas/p)", "counter_hypothesis": "Tangana o doble amarilla temprana", "sample_n": 11},
    {"source": "N_REFEREE_EMILY_HEASLIP", "target": "cat_10_cards_home_under_2.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Real Madrid monopoliza el 61% de posesion (1.4 tarjetas base) y Emily Heaslip promedia 2.85 amarillas totales/partido", "counter_hypothesis": "Dos amarillas tacticas seguidas en transicion", "sample_n": 11}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - Real Madrid Femenino", "target": "home", "direction": "1", "line": None, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 3.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Paris FC Feminines", "target": "away", "direction": "2", "line": None, "odds_decimal": 4.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Real Madrid o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 1.20, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Paris FC (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 2.05, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_home", "category_id": "03", "market_title": "DNB - Real Madrid Femenino", "target": "home", "direction": "1", "line": 0.0, "odds_decimal": 1.30, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Equipos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Equipos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 2.10, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_home_minus_0.5", "category_id": "06", "market_title": "Handicap Asiatico - Real Madrid -0.5", "target": "home", "direction": "home", "line": -0.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Corners Totales - Mas de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 1.95, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_4.5", "category_id": "08", "market_title": "Corners Real Madrid - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_home_over_5.5", "category_id": "08", "market_title": "Corners Real Madrid - Mas de 5.5", "target": "home", "direction": "over", "line": 5.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_total_under_4.5", "category_id": "09", "market_title": "Tarjetas Totales - Menos de 4.5", "target": "total", "direction": "under", "line": 4.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_home_under_2.5", "category_id": "10", "market_title": "Tarjetas Real Madrid - Menos de 2.5", "target": "home", "direction": "under", "line": 2.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_over_13.5", "category_id": "11", "market_title": "Remates Real Madrid - Mas de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_under_10.5", "category_id": "12", "market_title": "Remates Paris FC - Menos de 10.5", "target": "away", "direction": "under", "line": 10.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_over_23.5", "category_id": "13", "market_title": "Remates Totales - Mas de 23.5", "target": "total", "direction": "over", "line": 23.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_over_12.5", "category_id": "14", "market_title": "Remates Alt Real Madrid - Mas de 12.5", "target": "home", "direction": "over", "line": 12.5, "odds_decimal": 1.52, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_under_11.5", "category_id": "15", "market_title": "Remates Alt Paris FC - Menos de 11.5", "target": "away", "direction": "under", "line": 11.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_22.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 22.5", "target": "total", "direction": "over", "line": 22.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_weir_over_2.5", "category_id": "17", "market_title": "Remates Caroline Weir - Mas de 2.5", "target": "Caroline Weir", "player_name": "Caroline Weir", "direction": "over", "line": 2.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_caicedo_over_1.5", "category_id": "17", "market_title": "Remates Linda Caicedo - Mas de 1.5", "target": "Linda Caicedo", "player_name": "Linda Caicedo", "direction": "over", "line": 1.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_over_4.5", "category_id": "18", "market_title": "Tiros al Arco Real Madrid - Mas de 4.5", "target": "home", "direction": "over", "line": 4.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_under_3.5", "category_id": "19", "market_title": "Tiros al Arco Paris FC - Menos de 3.5", "target": "away", "direction": "under", "line": 3.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_over_8.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_over_3.5", "category_id": "21", "market_title": "Tiros al Arco Alt Real Madrid - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_under_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt Paris FC - Menos de 4.5", "target": "away", "direction": "under", "line": 4.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_over_7.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Mas de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_weir_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Caroline Weir - Mas de 0.5", "target": "Caroline Weir", "player_name": "Caroline Weir", "direction": "over", "line": 0.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_bruun_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Signe Bruun - Mas de 0.5", "target": "Signe Bruun", "player_name": "Signe Bruun", "direction": "over", "line": 0.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_away_over_3.5", "category_id": "25", "market_title": "Atajadas Arquera Paris FC - Mas de 3.5", "target": "away", "direction": "over", "line": 3.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_under_24.5", "category_id": "26", "market_title": "Faltas Totales - Menos de 24.5", "target": "total", "direction": "under", "line": 24.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_under_11.5", "category_id": "27", "market_title": "Faltas Real Madrid - Menos de 11.5", "target": "home", "direction": "under", "line": 11.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_over_11.5", "category_id": "28", "market_title": "Faltas Paris FC - Mas de 11.5", "target": "away", "direction": "over", "line": 11.5, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gkicks_home_under_7.5", "category_id": "29", "market_title": "Saques de Meta Real Madrid - Menos de 7.5", "target": "home", "direction": "under", "line": 7.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gkicks_away_over_7.5", "category_id": "30", "market_title": "Saques de Meta Paris FC - Mas de 7.5", "target": "away", "direction": "over", "line": 7.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gkicks_total_over_14.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 14.5", "target": "total", "direction": "over", "line": 14.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throwins_home_over_17.5", "category_id": "32", "market_title": "Saques de Banda Real Madrid - Mas de 17.5", "target": "home", "direction": "over", "line": 17.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throwins_away_over_18.5", "category_id": "33", "market_title": "Saques de Banda Paris FC - Mas de 18.5", "target": "away", "direction": "over", "line": 18.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throwins_total_over_36.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 36.5", "target": "total", "direction": "over", "line": 36.5, "odds_decimal": 1.85, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_13.5", "category_id": "35", "market_title": "Entradas Real Madrid - Mas de 13.5", "target": "home", "direction": "over", "line": 13.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_over_15.5", "category_id": "36", "market_title": "Entradas Paris FC - Mas de 15.5", "target": "away", "direction": "over", "line": 15.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_29.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 29.5", "target": "total", "direction": "over", "line": 29.5, "odds_decimal": 1.76, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_over_445.5", "category_id": "38", "market_title": "Pases Real Madrid - Mas de 445.5", "target": "home", "direction": "over", "line": 445.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_under_395.5", "category_id": "39", "market_title": "Pases Paris FC - Menos de 395.5", "target": "away", "direction": "under", "line": 395.5, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_over_825.5", "category_id": "40", "market_title": "Pases Totales - Mas de 825.5", "target": "total", "direction": "over", "line": 825.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261110_4e3278f576",
    "fixture_id": "fix_real_madrid_women_vs_paris_fc_women_2026-11-10",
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
