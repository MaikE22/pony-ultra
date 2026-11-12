"""
Sistema J2, J5 y B3 — Catálogo Canónico Inmutable de 40 Mercados de Betano (FT_90),
Diccionario de Liquidación y Armonización de Proveedores (inspirado en withqwerty/nutmeg & football-docs),
y Hándicap Asiático Exacto de 5 Estados.
"""
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class MarketSpec:
    category_id: str
    key: str
    family: str
    distribution_required: str
    submarkets: str
    is_player_market: bool = False
    parent_category_id: Optional[str] = None
    settlement_rule_id: str = "OPTA_FT90_STANDARD"


CANONICAL_40_MARKETS: Tuple[MarketSpec, ...] = (
    MarketSpec("01", "1x2", "goals_result", "goles conjuntos y 3 resultados", "1, X, 2", False, None, "FT90_GOALS_REG"),
    MarketSpec("02", "doble_oportunidad", "goals_result", "suma coherente del 1X2", "1X, X2, 12", False, None, "FT90_GOALS_REG"),
    MarketSpec("03", "dnb", "goals_result", "victoria/empate con push", "local/visitante", False, None, "FT90_DNB_PUSH"),
    MarketSpec("04", "ambos_marcan", "goals_btts", "P(goles A>=1 y B>=1)", "si/no", False, None, "FT90_BTTS"),
    MarketSpec("05", "goles_mas_menos", "goals_total", "distribucion goles totales", "todas las lineas ofrecidas", False, None, "FT90_GOALS_OU"),
    MarketSpec("06", "handicap", "goals_handicap", "diferencia de goles, asiatico .0/.25/.5/.75, 5 estados", "lineas de ambos equipos", False, None, "FT90_ASIAN_5STATE"),
    MarketSpec("07", "corners_totales", "corners", "suma conjunta de corners", "over/under", False, None, "OPTA_CORNERS_TAKEN"),
    MarketSpec("08", "corners_equipo", "corners", "conteos locales/visitante", "equipos + lineas", False, None, "OPTA_CORNERS_TAKEN"),
    MarketSpec("09", "tarjetas_totales", "cards", "faltas y disciplina conjunta", "total y alternativas ofrecidas", False, None, "BETANO_CARDS_PITCH_PLAYERS"),
    MarketSpec("10", "tarjetas_equipo", "cards", "disciplina por equipo", "sublineas equipo", False, None, "BETANO_CARDS_PITCH_PLAYERS"),
    MarketSpec("11", "remates_local", "shots", "tiros locales", "o/u", False, None, "OPTA_SHOTS_INCLUDES_BLOCKED"),
    MarketSpec("12", "remates_visitante", "shots", "tiros visitante", "o/u", False, None, "OPTA_SHOTS_INCLUDES_BLOCKED"),
    MarketSpec("13", "remates_total", "shots", "suma consistente de tiros", "o/u", False, None, "OPTA_SHOTS_INCLUDES_BLOCKED"),
    MarketSpec("14", "remates_alternativas_local", "shots", "misma distribucion que 11", "alternativas sin contar doble", False, "11", "OPTA_SHOTS_INCLUDES_BLOCKED"),
    MarketSpec("15", "remates_alternativas_visitante", "shots", "misma distribucion que 12", "alternativas sin contar doble", False, "12", "OPTA_SHOTS_INCLUDES_BLOCKED"),
    MarketSpec("16", "remates_alternativas_total", "shots", "misma distribucion que 13", "alternativas sin contar doble", False, "13", "OPTA_SHOTS_INCLUDES_BLOCKED"),
    MarketSpec("17", "remates_jugador", "shots_player", "tiros equipo condicionados a rol/minutos", "jugadores y lineas", True, None, "OPTA_PLAYER_SHOTS_DNP_VOID"),
    MarketSpec("18", "tiros_arco_local", "sot", "SOT local condicionados a remates", "o/u", False, None, "OPTA_SOT_EXCLUDES_BLOCKED_POST"),
    MarketSpec("19", "tiros_arco_visitante", "sot", "SOT visitante condicionados", "o/u", False, None, "OPTA_SOT_EXCLUDES_BLOCKED_POST"),
    MarketSpec("20", "tiros_arco_total", "sot", "SOT conjunto de ambos", "o/u", False, None, "OPTA_SOT_EXCLUDES_BLOCKED_POST"),
    MarketSpec("21", "tiros_arco_alternativas_local", "sot", "misma distribucion que 18", "alternativas", False, "18", "OPTA_SOT_EXCLUDES_BLOCKED_POST"),
    MarketSpec("22", "tiros_arco_alternativas_visitante", "sot", "misma distribucion que 19", "alternativas", False, "19", "OPTA_SOT_EXCLUDES_BLOCKED_POST"),
    MarketSpec("23", "tiros_arco_alternativas_total", "sot", "misma distribucion que 20", "alternativas", False, "20", "OPTA_SOT_EXCLUDES_BLOCKED_POST"),
    MarketSpec("24", "tiros_arco_jugador", "sot_player", "SOT jugador condicionado a minutos/tiros", "jugadores y lineas", True, None, "OPTA_PLAYER_SOT_DNP_VOID"),
    MarketSpec("25", "atajadas_arquero", "saves", "intervenciones y SOT rivales", "arquero/equipo/total como sublineas ofrecidas", True, None, "OPTA_GK_SAVES_VS_SOT"),
    MarketSpec("26", "faltas_total", "fouls", "faltas locales+visitante, arbitro", "o/u", False, None, "OPTA_FOULS_CONCEDED"),
    MarketSpec("27", "faltas_local", "fouls", "faltas local", "o/u", False, None, "OPTA_FOULS_CONCEDED"),
    MarketSpec("28", "faltas_visitante", "fouls", "faltas visitante", "o/u", False, None, "OPTA_FOULS_CONCEDED"),
    MarketSpec("29", "saques_meta_local", "goal_kicks", "salidas fondo / saques adjudicados", "o/u", False, None, "OPTA_GOAL_KICKS_TAKEN"),
    MarketSpec("30", "saques_meta_visitante", "goal_kicks", "idem visitante", "o/u", False, None, "OPTA_GOAL_KICKS_TAKEN"),
    MarketSpec("31", "saques_meta_total", "goal_kicks", "suma coherente", "o/u", False, None, "OPTA_GOAL_KICKS_TAKEN"),
    MarketSpec("32", "saques_banda_local", "throw_ins", "salidas lateral adjudicadas", "o/u", False, None, "OPTA_THROW_INS_TAKEN"),
    MarketSpec("33", "saques_banda_visitante", "throw_ins", "idem visitante", "o/u", False, None, "OPTA_THROW_INS_TAKEN"),
    MarketSpec("34", "saques_banda_total", "throw_ins", "suma coherente", "o/u", False, None, "OPTA_THROW_INS_TAKEN"),
    MarketSpec("35", "entradas_local", "tackles", "oportunidades de disputa, definicion proveedor", "o/u", False, None, "OPTA_TACKLES_ATTEMPTED_WON_CHECK"),
    MarketSpec("36", "entradas_visitante", "tackles", "idem visitante", "o/u", False, None, "OPTA_TACKLES_ATTEMPTED_WON_CHECK"),
    MarketSpec("37", "entradas_total", "tackles", "suma definicionalmente compatible", "o/u", False, None, "OPTA_TACKLES_ATTEMPTED_WON_CHECK"),
    MarketSpec("38", "pases_local", "passes", "ritmo/posesiones, pases observados y modelos", "o/u", False, None, "OPTA_PASSES_ATTEMPTED"),
    MarketSpec("39", "pases_visitante", "passes", "idem visitante", "o/u", False, None, "OPTA_PASSES_ATTEMPTED"),
    MarketSpec("40", "pases_total", "passes", "suma coherente", "o/u", False, None, "OPTA_PASSES_ATTEMPTED"),
)

# Nutmeg-inspired Provider Settlement Dictionary (Sistema B3 & J5)
NUTMEG_SETTLEMENT_DICTIONARY: Dict[str, Dict[str, Any]] = {
    "OPTA_SHOTS_INCLUDES_BLOCKED": {
        "provider": "Opta / Betano Standard",
        "counts_blocked_shots": True,
        "counts_woodwork": True,
        "counts_own_goals": False,
        "note": "Todo intento claro de gol (a puerta, fuera o bloqueado por defensor) cuenta como Remate (Categorías 11-17).",
    },
    "OPTA_SOT_EXCLUDES_BLOCKED_POST": {
        "provider": "Opta / Betano Standard",
        "counts_blocked_shots": False,
        "counts_woodwork_non_goal": False,
        "counts_own_goals": False,
        "note": "Solo disparos que entran a gol o habrían entrado de no ser atajados por el portero o despejados por el último hombre en línea (Categorías 18-24).",
    },
    "OPTA_PLAYER_SHOTS_DNP_VOID": {
        "provider": "Opta / Betano Player Props",
        "dnp_policy": "STARTER_OR_PARTICIPATION_CHECK_REQUIRED",
        "counts_blocked_shots": True,
        "note": "Requiere verificar si el jugador es titular proyectado/confirmado; disparos bloqueados SÍ suman en Categoría 17.",
    },
    "OPTA_PLAYER_SOT_DNP_VOID": {
        "provider": "Opta / Betano Player Props",
        "dnp_policy": "STARTER_OR_PARTICIPATION_CHECK_REQUIRED",
        "counts_blocked_shots": False,
        "note": "Disparos bloqueados por centrales o al poste sin entrar NO suman como Tiro al Arco (Categoría 24).",
    },
    "OPTA_GK_SAVES_VS_SOT": {
        "provider": "Opta / Betano GK Props",
        "identity": "Saves_GK_A = max(0, SOT_Team_B - Goals_From_SOT_Team_B - LastLine_Def_Clearances)",
        "note": "Atajadas del arquero están condicionadas directamente a los SOT generados por el rival (Categoría 25).",
    },
    "OPTA_CORNERS_TAKEN": {
        "provider": "Opta / Betano Standard",
        "counts_awarded_not_taken": False,
        "note": "Solo cuentan los córners efectivamente ejecutados antes del pitazo final FT_90 (Categorías 07-08).",
    },
    "BETANO_CARDS_PITCH_PLAYERS": {
        "provider": "Betano Official Settlement",
        "counts_non_playing_staff_bench": False,
        "max_cards_per_player": "Check specific rule (1 yellow=1, red=1 or 2 points depending on card-count vs booking-points submarket)",
        "note": "Tarjetas mostradas a entrenadores o suplentes sin entrar al campo suelen excluirse (Categorías 09-10).",
    },
    "OPTA_TACKLES_ATTEMPTED_WON_CHECK": {
        "provider": "Opta Total Tackles",
        "definition": "Total tackles (entries where defender dispossesses ball carrier or puts ball out of play)",
        "note": "No mezclar intercepciones pasivas con entradas (Categorías 35-37).",
    },
}

CATALOG_BY_ID: Dict[str, MarketSpec] = {m.category_id: m for m in CANONICAL_40_MARKETS}
CATALOG_BY_KEY: Dict[str, MarketSpec] = {m.key: m for m in CANONICAL_40_MARKETS}

FORBIDDEN_MARKET_KEYWORDS = ("1t", "2t", "ht/ft", "1st_half", "2nd_half", "mitad", "descanso")


def validate_catalog_exact_40() -> Tuple[bool, List[str]]:
    """Verifies that the canonical catalog has exactly 40 markets (IDs 01 to 40) with no mutations."""
    errors: List[str] = []
    if len(CANONICAL_40_MARKETS) != 40:
        errors.append(f"Expected 40 markets, found {len(CANONICAL_40_MARKETS)}")
    expected_ids = [f"{i:02d}" for i in range(1, 41)]
    actual_ids = [m.category_id for m in CANONICAL_40_MARKETS]
    if actual_ids != expected_ids:
        errors.append(f"ID mismatch: {actual_ids} != {expected_ids}")
    return (len(errors) == 0, errors)


def is_period_allowed(period: str) -> bool:
    """Enforces FT_90 only constraint."""
    p = (period or "").strip().lower()
    if any(k in p for k in FORBIDDEN_MARKET_KEYWORDS):
        return False
    return p in ("ft_90", "ft", "90m", "regular_time")


def get_settlement_definition(category_id: str) -> Dict[str, Any]:
    """Returns the Nutmeg-harmonized provider & settlement rules for a given category_id (01-40)."""
    spec = CATALOG_BY_ID.get(str(category_id).zfill(2))
    if not spec:
        return {"provider": "UNKNOWN", "note": "Invalid category_id"}
    return NUTMEG_SETTLEMENT_DICTIONARY.get(
        spec.settlement_rule_id,
        {"provider": "Opta / Betano FT_90", "rule_id": spec.settlement_rule_id},
    )


def asian_handicap_5_state(diff_for_target: int, line: float) -> str:
    """
    Evaluates a single simulated goal difference (target_goals - opponent_goals)
    against an Asian Handicap line (.0, .25, .5, .75).
    Returns one of: FULL_WIN, HALF_WIN, PUSH, HALF_LOSS, FULL_LOSS.
    """
    adjusted = diff_for_target + line
    eps = 1e-9
    if abs(adjusted) < eps:
        return "PUSH"
    if abs(adjusted - 0.25) < eps:
        return "HALF_WIN"
    if abs(adjusted + 0.25) < eps:
        return "HALF_LOSS"
    if adjusted > 0.25:
        return "FULL_WIN"
    return "FULL_LOSS"


def build_default_40_inventory_status(
    observed_offers: Optional[Any] = None,
    verified_not_offered_categories: Optional[Any] = None,
    not_offered_verified_categories: Optional[Any] = None,
    **kwargs: Any,
) -> List[dict]:
    """
    Builds the 40-row inventory matrix required by Sistema J3, separating:
    - offer_status (AVAILABLE, NOT_OFFERED_VERIFIED, UNKNOWN, BLOCKED)
    - access_status (VISITED, EXPANDED, INACCESSIBLE, NOT_CHECKED)
    - model_status (MODEL_READY, NO_DATA, NOT_IMPLEMENTED, UNVERIFIED_SETTLEMENT)

    Accepts both `verified_not_offered_categories` and `not_offered_verified_categories`
    (or bundle dict directly), eliminating UNKNOWN status when categories are verified
    as not offered by the bookmaker.
    """
    raw_not_offered: List[Any] = []

    # If observed_offers is a bundle dict, extract offers and unoffered list
    if isinstance(observed_offers, dict):
        bundle_not_offered = (
            observed_offers.get("not_offered_verified_categories")
            or observed_offers.get("verified_not_offered_categories")
            or observed_offers.get("not_offered_categories")
        )
        if bundle_not_offered:
            if isinstance(bundle_not_offered, (list, tuple, set)):
                raw_not_offered.extend(bundle_not_offered)
            else:
                raw_not_offered.append(bundle_not_offered)
        actual_offers = observed_offers.get("offers", [])
    elif isinstance(observed_offers, (list, tuple)):
        actual_offers = list(observed_offers)
    else:
        actual_offers = []

    # Collect unoffered categories from all possible parameter sources
    for source in (verified_not_offered_categories, not_offered_verified_categories, kwargs.get("not_offered_categories")):
        if source is None:
            continue
        if isinstance(source, str):
            if "," in source:
                raw_not_offered.extend(s.strip() for s in source.split(","))
            else:
                raw_not_offered.append(source.strip())
        elif isinstance(source, (list, tuple, set)):
            raw_not_offered.extend(source)
        else:
            raw_not_offered.append(source)

    # Normalize unoffered category IDs/keys into canonical 2-digit category_ids
    verified_no_set: set = set()
    auto_all_unoffered = False
    for item in raw_not_offered:
        if isinstance(item, dict):
            c_val = str(item.get("category_id") or item.get("key") or item.get("category", "")).strip()
        else:
            c_val = str(item).strip()
        if not c_val:
            continue
        c_upper = c_val.upper()
        if c_upper in ("ALL_OTHER", "ALL_REMAINING", "AUTO", "*", "TRUE"):
            auto_all_unoffered = True
            continue
        c_lower = c_val.lower()
        if c_lower in CATALOG_BY_KEY:
            verified_no_set.add(CATALOG_BY_KEY[c_lower].category_id)
        elif c_val in CATALOG_BY_ID:
            verified_no_set.add(c_val)
        else:
            try:
                num = int(c_val)
                cid = f"{num:02d}"
                if cid in CATALOG_BY_ID:
                    verified_no_set.add(cid)
            except ValueError:
                cid = c_val.zfill(2)
                if cid in CATALOG_BY_ID:
                    verified_no_set.add(cid)

    # Map observed offers by resolved category_id
    observed_by_cat: Dict[str, List[dict]] = {}
    for offer in actual_offers:
        if not isinstance(offer, dict):
            continue
        cid_raw = offer.get("category_id")
        cid = ""
        if cid_raw is not None and str(cid_raw).strip():
            c_str = str(cid_raw).strip()
            if c_str in CATALOG_BY_ID:
                cid = c_str
            else:
                try:
                    cid = f"{int(c_str):02d}"
                except ValueError:
                    if c_str.lower() in CATALOG_BY_KEY:
                        cid = CATALOG_BY_KEY[c_str.lower()].category_id
                    else:
                        cid = c_str.zfill(2)
        elif offer.get("key"):
            k_str = str(offer.get("key")).strip().lower()
            if k_str in CATALOG_BY_KEY:
                cid = CATALOG_BY_KEY[k_str].category_id

        if cid:
            observed_by_cat.setdefault(cid, []).append(offer)

    rows = []
    for spec in CANONICAL_40_MARKETS:
        cat_offers = observed_by_cat.get(spec.category_id, [])
        avail_offers = [
            o for o in cat_offers
            if str(o.get("offer_status", "AVAILABLE")).strip().upper() == "AVAILABLE"
        ]
        has_explicit_not_offered = bool(cat_offers) and any(
            str(o.get("offer_status", "")).strip().upper() in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE")
            for o in cat_offers
        )
        all_not_offered = bool(cat_offers) and all(
            str(o.get("offer_status", "")).strip().upper() in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE")
            for o in cat_offers
        )

        is_verified_not_offered = (
            spec.category_id in verified_no_set
            or spec.key in verified_no_set
            or all_not_offered
            or (not avail_offers and (has_explicit_not_offered or auto_all_unoffered))
        )

        if avail_offers:
            offer_status = avail_offers[0].get("offer_status", "AVAILABLE")
            access_status = avail_offers[0].get("access_status", "EXPANDED")
            model_status = avail_offers[0].get("model_status", "MODEL_READY")
            lines_count = len(avail_offers)
        elif is_verified_not_offered:
            offer_status = "NOT_OFFERED_VERIFIED"
            access_status = cat_offers[0].get("access_status", "VISITED") if cat_offers else "VISITED"
            model_status = cat_offers[0].get("model_status", "MODEL_READY") if cat_offers else "MODEL_READY"
            lines_count = 0
        elif cat_offers:
            offer_status = cat_offers[0].get("offer_status", "AVAILABLE")
            access_status = cat_offers[0].get("access_status", "EXPANDED")
            model_status = cat_offers[0].get("model_status", "MODEL_READY")
            lines_count = 0
        else:
            offer_status = "UNKNOWN"
            access_status = "NOT_CHECKED"
            model_status = "NO_DATA"
            lines_count = 0

        rows.append(
            {
                "category_id": spec.category_id,
                "key": spec.key,
                "family": spec.family,
                "offer_status": offer_status,
                "access_status": access_status,
                "model_status": model_status,
                "lines_count": lines_count,
                "parent_category_id": spec.parent_category_id,
                "is_player_market": spec.is_player_market,
                "settlement_rule_id": spec.settlement_rule_id,
            }
        )
    return rows
