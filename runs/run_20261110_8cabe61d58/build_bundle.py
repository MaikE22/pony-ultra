import json
from pathlib import Path

run_dir = Path(r"D:\GOAL\runs\run_20261110_8cabe61d58")
run_dir.mkdir(parents=True, exist_ok=True)
bundle_path = run_dir / "input_bundle.json"

home_params = {
    "name": "Hacken Women",
    "expected_goals": 0.85,
    "expected_xg": 0.92,
    "expected_shots": 8.8,
    "sot_accuracy_rate": 0.34,
    "opponent_block_rate": 0.24,
    "expected_corners": 3.4,
    "expected_fouls": 10.6,
    "expected_cards": 1.3,
    "expected_goal_kicks": 8.9,
    "expected_throw_ins": 19.5,
    "expected_tackles": 18.2,
    "expected_passes": 365.0,
    "overdispersion_k": 8.5,
    "sample_n": 12,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.15,
    "referee_discipline_multiplier": 0.88,
    "player_profiles": [
        {"player": "Anna Anvegård", "position": "CF", "share": 0.28, "sot_rate": 0.36, "starter_confirmed": True, "expected_minutes": 84},
        {"player": "Tabby Tindell", "position": "RW", "share": 0.22, "sot_rate": 0.34, "starter_confirmed": True, "expected_minutes": 80},
        {"player": "Joy Omewa", "position": "CF", "share": 0.20, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 74},
        {"player": "Thelma Pálmadóttir", "position": "AM", "share": 0.11, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Pernille Sanvig", "position": "CM", "share": 0.08, "sot_rate": 0.28, "starter_confirmed": True, "expected_minutes": 85}
    ]
}

away_params = {
    "name": "Chelsea Women",
    "expected_goals": 2.15,
    "expected_xg": 2.28,
    "expected_shots": 17.6,
    "sot_accuracy_rate": 0.38,
    "opponent_block_rate": 0.31,
    "expected_corners": 7.2,
    "expected_fouls": 10.2,
    "expected_cards": 1.0,
    "expected_goal_kicks": 4.8,
    "expected_throw_ins": 17.8,
    "expected_tackles": 13.5,
    "expected_passes": 560.0,
    "overdispersion_k": 8.5,
    "sample_n": 14,
    "xi_uncertainty": 0.08,
    "trailing_volume_boost": 1.22,
    "referee_discipline_multiplier": 0.88,
    "player_profiles": [
        {"player": "Aggie Beever-Jones", "position": "CF", "share": 0.23, "sot_rate": 0.38, "starter_confirmed": True, "expected_minutes": 78},
        {"player": "Sjoeke Nüsken", "position": "AM", "share": 0.17, "sot_rate": 0.35, "starter_confirmed": True, "expected_minutes": 82},
        {"player": "Sandy Baltimore", "position": "LW", "share": 0.15, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 80},
        {"player": "Alyssa Thompson", "position": "RW", "share": 0.13, "sot_rate": 0.33, "starter_confirmed": True, "expected_minutes": 72},
        {"player": "Wieke Kaptein", "position": "CM", "share": 0.10, "sot_rate": 0.31, "starter_confirmed": True, "expected_minutes": 80},
        {"player": "Erin Cuthbert", "position": "CM", "share": 0.08, "sot_rate": 0.30, "starter_confirmed": True, "expected_minutes": 70}
    ]
}

nodes = [
    {"node_id": "N_CTX_SYNTHETIC_TURF_BRAVIDA", "node_type": "context_environmental", "label": "Bravida Arena Gotemburgo (Cesped sintetico + 6C): bote rapido incrementa tiros perimetrales, corners y saques de meta locales", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_ABS_RAMIREZ_JAMES_OUT", "node_type": "player_profile", "label": "Bajas confirmadas de Mayra Ramirez y Lauren James en Chelsea -> Aggie Beever-Jones (23% cuota) y Sjoeke Nusken (17% cuota) asumen el volumen ofensivo", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_BOMPASTOR_WIDE_SIEGE", "node_type": "tactical_system", "label": "Chelsea W (3-2-4-1, Sonia Bompastor): 63% posesion (~560 pases/90, PPDA 7.9), sobrecarga exterior con Sandy Baltimore y Alyssa Thompson y 0 goles encajados en UWCL", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_COACH_SADIKU_541_LOW_BLOCK", "node_type": "tactical_system", "label": "BK Hacken W (5-4-1, Elena Sadiku): bloque medio-bajo compacto (37% posesion, ~365 pases/90, PPDA 13.8) enfocado en proteger el carril central tras ganar la Damallsvenskan", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_HACKEN_CENTRAL_SHOT_BLOCK", "node_type": "tactical_mechanism", "label": "Muro de 3 centrales de Hacken (Luik + Rybrink + Larsen) con alta tasa de bloqueo frontal (block_rate=0.31) que desvia remates a corner", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_BEEVER_JONES_NUSKEN_AXIS", "node_type": "player_profile", "label": "Aggie Beever-Jones (23% share, 38% SOT) y Sjoeke Nusken (17% share, 35% SOT) concentran el 40% de los 17.6 remates proyectados del Chelsea", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_PLAYER_FALK_SAVES_LOAD", "node_type": "player_profile", "label": "Jennifer Falk (GK Hacken) sometida a alto volumen de tiros al arco rivales (~6.7 SOT esperados de Chelsea)", "epistemic_tag": "EXTRACTED"},
    {"node_id": "N_REFEREE_FABIENNE_MICHEL", "node_type": "context_referee", "label": "Arbitra Fabienne Michel (GER, 21.8 faltas/p, 2.25 amarillas/p): umbral conservador de tarjetas en competicion europea femenina", "epistemic_tag": "EXTRACTED"},
    {"node_id": "cat_01_1x2_away", "node_type": "market_target", "label": "1X2 - Chelsea Women", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_02_dc_x2", "node_type": "market_target", "label": "Doble Oportunidad - Empate o Chelsea (X2)", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_04_btts_no", "node_type": "market_target", "label": "Ambos Equipos Marcan - No", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_07_corners_over_8.5", "node_type": "market_target", "label": "Corners Totales - Mas de 8.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_08_corners_away_over_5.5", "node_type": "market_target", "label": "Corners Chelsea - Mas de 5.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_09_cards_total_under_3.5", "node_type": "market_target", "label": "Tarjetas Totales - Menos de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_10_cards_away_under_1.5", "node_type": "market_target", "label": "Tarjetas Chelsea - Menos de 1.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_11_shots_home_under_10.5", "node_type": "market_target", "label": "Remates Hacken - Menos de 10.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_12_shots_away_over_15.5", "node_type": "market_target", "label": "Remates Chelsea - Mas de 15.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_14_shots_alt_home_under_11.5", "node_type": "market_target", "label": "Remates Alt Hacken - Menos de 11.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_15_shots_alt_away_over_14.5", "node_type": "market_target", "label": "Remates Alt Chelsea - Mas de 14.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_17_shots_beever_jones_over_2.5", "node_type": "market_target", "label": "Remates Aggie Beever-Jones - Mas de 2.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_18_sot_home_under_3.5", "node_type": "market_target", "label": "Tiros al Arco Hacken - Menos de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_21_sot_alt_home_under_4.5", "node_type": "market_target", "label": "Tiros al Arco Alt Hacken - Menos de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_22_sot_alt_away_over_4.5", "node_type": "market_target", "label": "Tiros al Arco Alt Chelsea - Mas de 4.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_24_sot_beever_jones_over_0.5", "node_type": "market_target", "label": "Tiros al Arco Aggie Beever-Jones - Mas de 0.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_24_sot_nusken_over_0.5", "node_type": "market_target", "label": "Tiros al Arco Sjoeke Nusken - Mas de 0.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_25_saves_home_over_3.5", "node_type": "market_target", "label": "Atajadas Jennifer Falk (Hacken) - Mas de 3.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_26_fouls_total_under_23.5", "node_type": "market_target", "label": "Faltas Totales - Menos de 23.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_29_gkicks_home_over_7.5", "node_type": "market_target", "label": "Saques de Meta Hacken - Mas de 7.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_38_passes_home_under_405.5", "node_type": "market_target", "label": "Pases Hacken - Menos de 405.5", "epistemic_tag": "CALCULATED"},
    {"node_id": "cat_39_passes_away_over_505.5", "node_type": "market_target", "label": "Pases Chelsea - Mas de 505.5", "epistemic_tag": "CALCULATED"}
]

causal_edges = [
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_39_passes_away_over_505.5", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "El 3-2-4-1 de Sonia Bompastor monopoliza el 63% de la posesion (~560 pases/90) frente al repliegue 5-4-1 de Elena Sadiku", "counter_hypothesis": "Ventaja de 0-3 en el 1T que reduzca el ritmo asociativo", "sample_n": 14},
    {"source": "N_COACH_SADIKU_541_LOW_BLOCK", "target": "cat_38_passes_home_under_405.5", "relation": "caused", "weight": 1.43, "epistemic_tag": "EXTRACTED", "why": "BK Hacken cede la iniciativa (37% posesion, ~365 pases esperados) y busca envios verticales rapidos sobre cesped sintetico hacia Anvegard y Tindell", "counter_hypothesis": "Hacken monopolizando el balon ante la presion alta del Chelsea", "sample_n": 12},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "N_HACKEN_CENTRAL_SHOT_BLOCK", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "El asedio posicional del Chelsea empuja a Hacken a defender con 5 en el area (Luik, Rybrink y Larsen)", "counter_hypothesis": "Defensa adelantada sueca con espacios a la espalda", "sample_n": 14},
    {"source": "N_HACKEN_CENTRAL_SHOT_BLOCK", "target": "cat_08_corners_away_over_5.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "El 31% de bloqueo frontal de Luik/Rybrink/Larsen mas los desbordes de Baltimore y Thompson proyectan 7.2+ corners del Chelsea", "counter_hypothesis": "Baja produccion por bandas visitantes", "sample_n": 14},
    {"source": "N_CTX_SYNTHETIC_TURF_BRAVIDA", "target": "cat_07_corners_over_8.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "El bote rapido del cesped artificial de Bravida Arena acelera centros y rechaces a linea de fondo (10.6 corners totales proyectados)", "counter_hypothesis": "Juego trabado en mediocampo sin profundidad exterior", "sample_n": 12},
    {"source": "N_HACKEN_CENTRAL_SHOT_BLOCK", "target": "cat_15_shots_alt_away_over_14.5", "relation": "caused", "weight": 1.43, "epistemic_tag": "EXTRACTED", "why": "Instinto 06: los remates bloqueados cuentan en Remates Totales Opta, sosteniendo los 17.6 tiros esperados del Chelsea (>14.5)", "counter_hypothesis": "Posesion horizontal sin finalizacion", "sample_n": 14},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_12_shots_away_over_15.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Asedio constante del Chelsea (17.6 tiros/90) con segunda jugada garantizada por Cuthbert y Kaptein", "counter_hypothesis": "Rotacion masiva temprana pensando en el Man City", "sample_n": 14},
    {"source": "N_CTX_SYNTHETIC_TURF_BRAVIDA", "target": "cat_29_gkicks_home_over_7.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "INFERRED", "why": "El bote rapido del sintetico sumado a los 17.6 tiros visitantes genera ~8.9 saques de meta para Jennifer Falk", "counter_hypothesis": "Precision extrema al arco sin balones desviados", "sample_n": 12},
    {"source": "N_ABS_RAMIREZ_JAMES_OUT", "target": "N_PLAYER_BEEVER_JONES_NUSKEN_AXIS", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Las bajas de Mayra Ramirez y Lauren James concentran la referencia de area en Aggie Beever-Jones (23% share) y las llegadas de Sjoeke Nusken (17% share)", "counter_hypothesis": "Reparto atomizado de tiros entre defensas centrales", "sample_n": 14},
    {"source": "N_PLAYER_BEEVER_JONES_NUSKEN_AXIS", "target": "cat_17_shots_beever_jones_over_2.5", "relation": "caused", "weight": 1.40, "epistemic_tag": "EXTRACTED", "why": "Beever-Jones como #9 titular proyecta ~4.0 remates totales (incluyendo bloqueados Opta)", "counter_hypothesis": "Sustitucion al descanso", "sample_n": 14},
    {"source": "N_PLAYER_BEEVER_JONES_NUSKEN_AXIS", "target": "cat_24_sot_beever_jones_over_0.5", "relation": "caused", "weight": 1.41, "epistemic_tag": "EXTRACTED", "why": "Beever-Jones registra 38% de punteria al arco (~1.5 SOT esperados)", "counter_hypothesis": "Cero remates entre los tres palos", "sample_n": 14},
    {"source": "N_PLAYER_BEEVER_JONES_NUSKEN_AXIS", "target": "cat_24_sot_nusken_over_0.5", "relation": "caused", "weight": 1.37, "epistemic_tag": "EXTRACTED", "why": "Sjoeke Nusken llega desde segunda linea atacando centros de Baltimore y Thompson (35% SOT)", "counter_hypothesis": "Rol estrictamente defensivo en el doble pivote", "sample_n": 14},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "N_PLAYER_FALK_SAVES_LOAD", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "El volumen ofensivo del Chelsea (~6.7 SOT) exige al maximo a la portera local Jennifer Falk", "counter_hypothesis": "Todos los tiros del Chelsea son bloqueados antes del arco", "sample_n": 12},
    {"source": "N_PLAYER_FALK_SAVES_LOAD", "target": "cat_25_saves_home_over_3.5", "relation": "caused", "weight": 1.38, "epistemic_tag": "EXTRACTED", "why": "Instinto 05: ante ~6.7 SOT rivales del Chelsea, Jennifer Falk proyecta ~4.5 atajadas en 90 minutos", "counter_hypothesis": "Baja punteria visitante (<3 SOT)", "sample_n": 12},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_22_sot_alt_away_over_4.5", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "Chelsea promedia ~6.7 SOT por partido, superando con margen la linea alternativa de 4.5 SOT", "counter_hypothesis": "Bloqueo total de la zaga sueca", "sample_n": 14},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_21_sot_alt_home_under_4.5", "relation": "caused", "weight": 1.44, "epistemic_tag": "EXTRACTED", "why": "La defensa rest-defense del Chelsea (0 goles encajados en 3 partidos UWCL, PPDA 7.9) limita a Hacken a ~3.0 SOT esperados", "counter_hypothesis": "Mas de 5 tiros a puerta locales en transicion", "sample_n": 14},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_18_sot_home_under_3.5", "relation": "caused", "weight": 1.36, "epistemic_tag": "EXTRACTED", "why": "Solidez defensiva de Bronze, Buchanan y Buurman restringiendo los remates claros de Anvegard y Tindell", "counter_hypothesis": "Descontrol defensivo visitante", "sample_n": 14},
    {"source": "N_COACH_SADIKU_541_LOW_BLOCK", "target": "cat_14_shots_alt_home_under_11.5", "relation": "caused", "weight": 1.41, "epistemic_tag": "EXTRACTED", "why": "El repliegue 5-4-1 de Hacken (37% posesion) limita su volumen ofensivo a ~8.8 remates totales (<11.5)", "counter_hypothesis": "Hacken volcado al ataque todo el segundo tiempo", "sample_n": 12},
    {"source": "N_COACH_SADIKU_541_LOW_BLOCK", "target": "cat_11_shots_home_under_10.5", "relation": "caused", "weight": 1.35, "epistemic_tag": "EXTRACTED", "why": "Escasa frecuencia de llegada local ante la presion tras perdida del Chelsea", "counter_hypothesis": "Alto volumen de tiros lejanos de Sanvig y Palmadottir", "sample_n": 12},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_02_dc_x2", "relation": "caused", "weight": 1.45, "epistemic_tag": "EXTRACTED", "why": "Chelsea invicto (2V-1E-0D, 0 goles encajados) con diferencial neto de +1.36 xG sobre BK Hacken (1 pt)", "counter_hypothesis": "Victoria sorpresa de Hacken", "sample_n": 14},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_01_1x2_away", "relation": "caused", "weight": 1.39, "epistemic_tag": "EXTRACTED", "why": "Superioridad de plantilla y volumen ofensivo (xG 2.28 vs 0.92) a favor del Chelsea buscando el Top-4 directo", "counter_hypothesis": "Empate cerrado en cesped sintetico", "sample_n": 14},
    {"source": "N_COACH_BOMPASTOR_WIDE_SIEGE", "target": "cat_04_btts_no", "relation": "enabled", "weight": 1.34, "epistemic_tag": "EXTRACTED", "why": "Chelsea suma 3 porterias a cero consecutivas en UWCL (incluyendo visita al Lyon)", "counter_hypothesis": "Gol de Anvegard en contragolpe", "sample_n": 14},
    {"source": "N_REFEREE_FABIENNE_MICHEL", "target": "cat_09_cards_total_under_3.5", "relation": "caused", "weight": 1.42, "epistemic_tag": "EXTRACTED", "why": "Fabienne Michel promedia solo 2.25 amarillas/partido y ambos equipos suman apenas 2.3 tarjetas base esperadas", "counter_hypothesis": "Partido bronco con multiples entradas duras", "sample_n": 12},
    {"source": "N_REFEREE_FABIENNE_MICHEL", "target": "cat_10_cards_away_under_1.5", "relation": "caused", "weight": 1.43, "epistemic_tag": "EXTRACTED", "why": "Chelsea con 63% de posesion promedia 1.0 tarjeta/90 y Fabienne Michel aplica un umbral disciplinario muy permisivo (0.88x)", "counter_hypothesis": "Dos amarillas tacticas seguidas del Chelsea", "sample_n": 14},
    {"source": "N_REFEREE_FABIENNE_MICHEL", "target": "cat_26_fouls_total_under_23.5", "relation": "caused", "weight": 1.37, "epistemic_tag": "EXTRACTED", "why": "Media combinada de 20.8 faltas esperadas (10.6 Hacken + 10.2 Chelsea) bajo arbitraje fluido de Michel (21.8 faltas/p)", "counter_hypothesis": "Interrupciones constantes en el segundo tiempo", "sample_n": 12}
]

offers = [
    {"selection_key": "cat_01_1x2_home", "category_id": "01", "market_title": "1X2 - BK Hacken Women", "target": "home", "direction": "1", "line": None, "odds_decimal": 6.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_draw", "category_id": "01", "market_title": "1X2 - Empate", "target": "draw", "direction": "x", "line": None, "odds_decimal": 4.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_01_1x2_away", "category_id": "01", "market_title": "1X2 - Chelsea Women", "target": "away", "direction": "2", "line": None, "odds_decimal": 1.44, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_1x", "category_id": "02", "market_title": "Doble Oportunidad - Hacken o Empate (1X)", "target": "home_draw", "direction": "1x", "line": None, "odds_decimal": 2.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_02_dc_x2", "category_id": "02", "market_title": "Doble Oportunidad - Empate o Chelsea (X2)", "target": "away_draw", "direction": "x2", "line": None, "odds_decimal": 1.12, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_03_dnb_away", "category_id": "03", "market_title": "DNB - Chelsea Women", "target": "away", "direction": "2", "line": 0.0, "odds_decimal": 1.16, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_yes", "category_id": "04", "market_title": "Ambos Equipos Marcan - Si", "target": "btts", "direction": "yes", "line": None, "odds_decimal": 1.82, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_04_btts_no", "category_id": "04", "market_title": "Ambos Equipos Marcan - No", "target": "btts", "direction": "no", "line": None, "odds_decimal": 1.92, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_over_2.5", "category_id": "05", "market_title": "Goles Totales - Mas de 2.5", "target": "total", "direction": "over", "line": 2.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_05_goals_under_3.5", "category_id": "05", "market_title": "Goles Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_06_ah_away_minus_1.5", "category_id": "06", "market_title": "Handicap Asiatico - Chelsea -1.5", "target": "away", "direction": "away", "line": -1.5, "odds_decimal": 2.15, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_8.5", "category_id": "07", "market_title": "Corners Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_07_corners_over_9.5", "category_id": "07", "market_title": "Corners Totales - Mas de 9.5", "target": "total", "direction": "over", "line": 9.5, "odds_decimal": 1.88, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_away_over_5.5", "category_id": "08", "market_title": "Corners Chelsea - Mas de 5.5", "target": "away", "direction": "over", "line": 5.5, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_08_corners_away_over_6.5", "category_id": "08", "market_title": "Corners Chelsea - Mas de 6.5", "target": "away", "direction": "over", "line": 6.5, "odds_decimal": 1.98, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_09_cards_total_under_3.5", "category_id": "09", "market_title": "Tarjetas Totales - Menos de 3.5", "target": "total", "direction": "under", "line": 3.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_10_cards_away_under_1.5", "category_id": "10", "market_title": "Tarjetas Chelsea - Menos de 1.5", "target": "away", "direction": "under", "line": 1.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_11_shots_home_under_10.5", "category_id": "11", "market_title": "Remates Hacken - Menos de 10.5", "target": "home", "direction": "under", "line": 10.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_12_shots_away_over_15.5", "category_id": "12", "market_title": "Remates Chelsea - Mas de 15.5", "target": "away", "direction": "over", "line": 15.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_13_shots_total_over_24.5", "category_id": "13", "market_title": "Remates Totales - Mas de 24.5", "target": "total", "direction": "over", "line": 24.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_14_shots_alt_home_under_11.5", "category_id": "14", "market_title": "Remates Alt Hacken - Menos de 11.5", "target": "home", "direction": "under", "line": 11.5, "odds_decimal": 1.45, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_15_shots_alt_away_over_14.5", "category_id": "15", "market_title": "Remates Alt Chelsea - Mas de 14.5", "target": "away", "direction": "over", "line": 14.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_16_shots_alt_total_over_23.5", "category_id": "16", "market_title": "Remates Alt Totales - Mas de 23.5", "target": "total", "direction": "over", "line": 23.5, "odds_decimal": 1.55, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_beever_jones_over_2.5", "category_id": "17", "market_title": "Remates Aggie Beever-Jones - Mas de 2.5", "target": "Aggie Beever-Jones", "player_name": "Aggie Beever-Jones", "direction": "over", "line": 2.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_17_shots_nusken_over_1.5", "category_id": "17", "market_title": "Remates Sjoeke Nusken - Mas de 1.5", "target": "Sjoeke Nüsken", "player_name": "Sjoeke Nüsken", "direction": "over", "line": 1.5, "odds_decimal": 1.58, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_18_sot_home_under_3.5", "category_id": "18", "market_title": "Tiros al Arco Hacken - Menos de 3.5", "target": "home", "direction": "under", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_19_sot_away_over_5.5", "category_id": "19", "market_title": "Tiros al Arco Chelsea - Mas de 5.5", "target": "away", "direction": "over", "line": 5.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_20_sot_total_over_8.5", "category_id": "20", "market_title": "Tiros al Arco Totales - Mas de 8.5", "target": "total", "direction": "over", "line": 8.5, "odds_decimal": 1.80, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_21_sot_alt_home_under_4.5", "category_id": "21", "market_title": "Tiros al Arco Alt Hacken - Menos de 4.5", "target": "home", "direction": "under", "line": 4.5, "odds_decimal": 1.38, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_22_sot_alt_away_over_4.5", "category_id": "22", "market_title": "Tiros al Arco Alt Chelsea - Mas de 4.5", "target": "away", "direction": "over", "line": 4.5, "odds_decimal": 1.42, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_23_sot_alt_total_over_7.5", "category_id": "23", "market_title": "Tiros al Arco Alt Totales - Mas de 7.5", "target": "total", "direction": "over", "line": 7.5, "odds_decimal": 1.50, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_beever_jones_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Aggie Beever-Jones - Mas de 0.5", "target": "Aggie Beever-Jones", "player_name": "Aggie Beever-Jones", "direction": "over", "line": 0.5, "odds_decimal": 1.40, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_24_sot_nusken_over_0.5", "category_id": "24", "market_title": "Tiros al Arco Sjoeke Nusken - Mas de 0.5", "target": "Sjoeke Nüsken", "player_name": "Sjoeke Nüsken", "direction": "over", "line": 0.5, "odds_decimal": 1.48, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_25_saves_home_over_3.5", "category_id": "25", "market_title": "Atajadas Jennifer Falk (Hacken) - Mas de 3.5", "target": "home", "direction": "over", "line": 3.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_26_fouls_total_under_23.5", "category_id": "26", "market_title": "Faltas Totales - Menos de 23.5", "target": "total", "direction": "under", "line": 23.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_27_fouls_home_under_11.5", "category_id": "27", "market_title": "Faltas Hacken - Menos de 11.5", "target": "home", "direction": "under", "line": 11.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_28_fouls_away_under_11.5", "category_id": "28", "market_title": "Faltas Chelsea - Menos de 11.5", "target": "away", "direction": "under", "line": 11.5, "odds_decimal": 1.70, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_29_gkicks_home_over_7.5", "category_id": "29", "market_title": "Saques de Meta Hacken - Mas de 7.5", "target": "home", "direction": "over", "line": 7.5, "odds_decimal": 1.65, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_30_gkicks_away_under_6.5", "category_id": "30", "market_title": "Saques de Meta Chelsea - Menos de 6.5", "target": "away", "direction": "under", "line": 6.5, "odds_decimal": 1.68, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_31_gkicks_total_over_13.5", "category_id": "31", "market_title": "Saques de Meta Totales - Mas de 13.5", "target": "total", "direction": "over", "line": 13.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_32_throwins_home_over_18.5", "category_id": "32", "market_title": "Saques de Banda Hacken - Mas de 18.5", "target": "home", "direction": "over", "line": 18.5, "odds_decimal": 1.75, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_33_throwins_away_over_16.5", "category_id": "33", "market_title": "Saques de Banda Chelsea - Mas de 16.5", "target": "away", "direction": "over", "line": 16.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_34_throwins_total_over_35.5", "category_id": "34", "market_title": "Saques de Banda Totales - Mas de 35.5", "target": "total", "direction": "over", "line": 35.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_35_tackles_home_over_16.5", "category_id": "35", "market_title": "Entradas Hacken - Mas de 16.5", "target": "home", "direction": "over", "line": 16.5, "odds_decimal": 1.72, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_36_tackles_away_under_15.5", "category_id": "36", "market_title": "Entradas Chelsea - Menos de 15.5", "target": "away", "direction": "under", "line": 15.5, "odds_decimal": 1.74, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_37_tackles_total_over_30.5", "category_id": "37", "market_title": "Entradas Totales - Mas de 30.5", "target": "total", "direction": "over", "line": 30.5, "odds_decimal": 1.76, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_38_passes_home_under_405.5", "category_id": "38", "market_title": "Pases Hacken - Menos de 405.5", "target": "home", "direction": "under", "line": 405.5, "odds_decimal": 1.62, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_39_passes_away_over_505.5", "category_id": "39", "market_title": "Pases Chelsea - Mas de 505.5", "target": "away", "direction": "over", "line": 505.5, "odds_decimal": 1.60, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True},
    {"selection_key": "cat_40_passes_total_over_885.5", "category_id": "40", "market_title": "Pases Totales - Mas de 885.5", "target": "total", "direction": "over", "line": 885.5, "odds_decimal": 1.78, "settlement_period": "FT_90", "authentic_offer": True, "offer_status": "AVAILABLE", "access_status": "EXPANDED", "model_status": "MODEL_READY", "starter_confirmed": True, "dnp_rule_verified": True}
]

bundle = {
    "schema_version": "pony-3.3",
    "run_id": "run_20261110_8cabe61d58",
    "fixture_id": "fix_hacken_women_vs_chelsea_women_2026-11-10",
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
