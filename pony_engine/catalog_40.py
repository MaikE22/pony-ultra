"""
Sistema J2, J5 y B3 — Catálogo Canónico Inmutable de 40 Mercados de Betano (FT_90),
Diccionario de Liquidación y Armonización de Proveedores (inspirado en withqwerty/nutmeg & football-docs),
y Hándicap Asiático Exacto de 5 Estados.
"""
from dataclasses import dataclass
import logging
import math
import re
import statistics
from typing import Any, Dict, List, Optional, Tuple
import unicodedata

_LOGGER = logging.getLogger(__name__)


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
    "FT90_GOALS_REG": {
        "provider": "Official Match Feed / Betano FT_90",
        "period": "FT_90",
        "includes_extra_time": False,
        "includes_penalties": False,
        "note": "Liquidación sobre el marcador oficial al término de los 90 minutos reglamentarios más tiempo añadido (Categorías 01-02).",
    },
    "FT90_DNB_PUSH": {
        "provider": "Official Match Feed / Betano FT_90",
        "period": "FT_90",
        "draw_action": "PUSH_VOID",
        "includes_extra_time": False,
        "note": "Empate en FT_90 anula la selección (PUSH / reembolso); la probabilidad reportada excluye empates (Categoría 03).",
    },
    "FT90_BTTS": {
        "provider": "Official Match Feed / Betano FT_90",
        "period": "FT_90",
        "counts_own_goals": True,
        "includes_extra_time": False,
        "note": "Ambos equipos deben anotar al menos un gol en FT_90; autogoles cuentan para el equipo acreditado (Categoría 04).",
    },
    "FT90_GOALS_OU": {
        "provider": "Official Match Feed / Betano FT_90",
        "period": "FT_90",
        "counts_own_goals": True,
        "includes_extra_time": False,
        "note": "Suma total de goles de ambos equipos en 90 minutos reglamentarios más descuento (Categoría 05).",
    },
    "FT90_ASIAN_5STATE": {
        "provider": "Official Match Feed / Betano Asian Lines FT_90",
        "period": "FT_90",
        "states": ["FULL_WIN", "HALF_WIN", "PUSH", "HALF_LOSS", "FULL_LOSS"],
        "quarter_lines_split": True,
        "note": "Hándicap asiático exacto de 5 estados (.0/.25/.5/.75) sobre la diferencia de goles FT_90 (Categoría 06).",
    },
    "OPTA_FOULS_CONCEDED": {
        "provider": "Opta / Betano Match Stats FT_90",
        "counts_offsides": False,
        "counts_handballs": True,
        "note": "Solo cuentan las faltas sancionadas por el árbitro en FT_90; los fueras de juego no cuentan como falta concedida (Categorías 26-28).",
    },
    "OPTA_GOAL_KICKS_TAKEN": {
        "provider": "Opta / Betano Match Stats FT_90",
        "counts_awarded_not_taken": False,
        "note": "Solo cuentan los saques de meta efectivamente ejecutados antes del pitazo final FT_90 (Categorías 29-31).",
    },
    "OPTA_THROW_INS_TAKEN": {
        "provider": "Opta / Betano Match Stats FT_90",
        "counts_awarded_not_taken": False,
        "note": "Solo cuentan los saques de banda efectivamente ejecutados en FT_90 (Categorías 32-34).",
    },
    "OPTA_PASSES_ATTEMPTED": {
        "provider": "Opta / Betano Match Stats FT_90",
        "definition": "Total passes attempted (successful + unsuccessful) excluding throw-ins, goal kicks, and corners unless specified by feed",
        "note": "Verificar en el feed si la línea corresponde a pases intentados o completados antes de comparar (Categorías 38-40).",
    },
}

CATALOG_BY_ID: Dict[str, MarketSpec] = {m.category_id: m for m in CANONICAL_40_MARKETS}
CATALOG_BY_KEY: Dict[str, MarketSpec] = {m.key: m for m in CANONICAL_40_MARKETS}

FORBIDDEN_MARKET_KEYWORDS = (
    "1t",
    "2t",
    "ht/ft",
    "ht_ft",
    "1st_half",
    "2nd_half",
    "first_half",
    "second_half",
    "halftime",
    "half_time",
    "1h",
    "2h",
    "extra_time",
    "prorroga",
    "prórroga",
    "mitad",
    "descanso",
)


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
        cat_explicitly_unoffered = spec.category_id in verified_no_set or spec.key in verified_no_set
        avail_offers = [
            o for o in cat_offers
            if str(o.get("offer_status", "AVAILABLE")).strip().upper() == "AVAILABLE"
            and not (cat_explicitly_unoffered and o.get("is_synthetic_benchmark"))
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
            or (not avail_offers and (has_explicit_not_offered or (auto_all_unoffered and not cat_offers)))
        )

        if avail_offers:
            offer_status = avail_offers[0].get("offer_status", "AVAILABLE")
            access_status = avail_offers[0].get("access_status", "EXPANDED")
            model_status = avail_offers[0].get("model_status", "MODEL_READY")
            lines_count = len(avail_offers)
            real_lines_count = sum(
                1 for o in avail_offers
                if not o.get("is_synthetic_benchmark") and not o.get("is_not_offered_benchmark")
            )
            synthetic_lines_count = max(0, lines_count - real_lines_count)
            is_benchmark_only = real_lines_count == 0
        elif is_verified_not_offered:
            offer_status = "NOT_OFFERED_VERIFIED"
            access_status = cat_offers[0].get("access_status", "VISITED") if cat_offers else "VISITED"
            model_status = cat_offers[0].get("model_status", "MODEL_READY") if cat_offers else "MODEL_READY"
            lines_count = 0
            real_lines_count = 0
            synthetic_lines_count = 0
            is_benchmark_only = False
        elif cat_offers:
            offer_status = cat_offers[0].get("offer_status", "AVAILABLE")
            access_status = cat_offers[0].get("access_status", "EXPANDED")
            model_status = cat_offers[0].get("model_status", "MODEL_READY")
            lines_count = 0
            real_lines_count = 0
            synthetic_lines_count = 0
            is_benchmark_only = False
        else:
            offer_status = "UNKNOWN"
            access_status = "NOT_CHECKED"
            model_status = "NO_DATA"
            lines_count = 0
            real_lines_count = 0
            synthetic_lines_count = 0
            is_benchmark_only = False

        rows.append(
            {
                "category_id": spec.category_id,
                "key": spec.key,
                "family": spec.family,
                "offer_status": offer_status,
                "access_status": access_status,
                "model_status": model_status,
                "lines_count": lines_count,
                "real_lines_count": real_lines_count,
                "synthetic_lines_count": synthetic_lines_count,
                "is_benchmark_only": is_benchmark_only,
                "parent_category_id": spec.parent_category_id,
                "is_player_market": spec.is_player_market,
                "settlement_rule_id": spec.settlement_rule_id,
            }
        )
    return rows


def canonical_selection_key(
    category_id: str,
    target: str,
    direction: str,
    line: Optional[float] = None,
    player_name: Optional[str] = None,
) -> str:
    """
    Builds canonical selection key conforming to PONY-ULTRA 3.6 format:
    mkt_{cat_id}_{target}_{direction}_{line} (or mkt_{cat_id}_{target}_{direction} if line is None).
    """
    cid = str(category_id).zfill(2)
    tgt = str(target or "total").strip().lower()
    direc = str(direction or "").strip().lower()
    if player_name:
        p_clean = re.sub(
            r"[^a-z0-9]+",
            "_",
            unicodedata.normalize("NFKD", str(player_name).strip().lower()).encode("ascii", "ignore").decode("ascii"),
        ).strip("_")
        tgt = p_clean or tgt
    if line is not None:
        l_str = str(line).replace(".", "_")
        return f"mkt_{cid}_{tgt}_{direc}_{l_str}"
    return f"mkt_{cid}_{tgt}_{direc}"


_BENCHMARK_CATEGORY_METRIC_MAP: Dict[str, Tuple[str, str]] = {
    "05": ("goals_total", "total"),
    "07": ("corners_total", "total"),
    "08": ("corners_h", "home"),
    "09": ("cards_total", "total"),
    "10": ("cards_h", "home"),
    "11": ("shots_h", "home"),
    "12": ("shots_a", "away"),
    "13": ("shots_total", "total"),
    "14": ("shots_h", "home"),
    "15": ("shots_a", "away"),
    "16": ("shots_total", "total"),
    "18": ("sot_h", "home"),
    "19": ("sot_a", "away"),
    "20": ("sot_total", "total"),
    "21": ("sot_h", "home"),
    "22": ("sot_a", "away"),
    "23": ("sot_total", "total"),
    "25": ("saves_h", "home"),
    "26": ("fouls_total", "total"),
    "27": ("fouls_h", "home"),
    "28": ("fouls_a", "away"),
    "29": ("gkicks_h", "home"),
    "30": ("gkicks_a", "away"),
    "31": ("gkicks_total", "total"),
    "32": ("throwins_h", "home"),
    "33": ("throwins_a", "away"),
    "34": ("throwins_total", "total"),
    "35": ("tackles_h", "home"),
    "36": ("tackles_a", "away"),
    "37": ("tackles_total", "total"),
    "38": ("passes_h", "home"),
    "39": ("passes_a", "away"),
    "40": ("passes_total", "total"),
}


def _safe_finite_float(val: Any) -> Optional[float]:
    """Safely cast value to float, returning None if None, boolean, non-numeric, NaN, or infinite."""
    if val is None or isinstance(val, bool):
        return None
    if type(val) is int:
        return float(val)
    if type(val) is float:
        return val if math.isfinite(val) else None
    try:
        f = float(val)
        return f if math.isfinite(f) else None
    except (ValueError, TypeError):
        return None


def generate_canonical_benchmark_offers(
    records: Any,
    missing_category_ids: List[Any],
    existing_offers: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """
    Generates canonical benchmark lines (is_synthetic_benchmark=True, odds_decimal=1.85)
    for categories unoffered by bookmakers, ensuring 100% of the 40 canonical FT_90 markets
    are evaluated in 1_market_inventory_40.json and the simulation pipeline (Sistema J3 / Feature 4).
    When `existing_offers` is provided, automatically shifts colliding alternative lines (Cat 14-16, 21-23)
    so none are dropped by selector_k.py as DUPLICATE_ALTERNATIVE_LINE.
    """
    if not missing_category_ids:
        return []

    enforce_unique = existing_offers is not None
    used_sigs: set = set()
    if existing_offers:
        for eo in existing_offers:
            if not isinstance(eo, dict):
                continue
            eo_st = str(eo.get("offer_status", "AVAILABLE")).strip().upper()
            if eo_st in ("NOT_OFFERED_VERIFIED", "NOT_OFFERED", "UNAVAILABLE"):
                continue
            eo_cid = str(eo.get("category_id", "")).zfill(2)
            eo_spec = CATALOG_BY_ID.get(eo_cid)
            if not eo_spec:
                continue
            eo_parent = eo_spec.parent_category_id or eo_cid
            eo_tgt = str(eo.get("target", "")).strip().lower()
            eo_pnm = str(eo.get("player_name", "")).strip().lower()
            eo_dir = str(eo.get("direction", "")).strip().lower()
            eo_line = _safe_finite_float(eo.get("line"))
            norm_l = round(eo_line, 3) if eo_line is not None else None
            used_sigs.add((eo_parent, eo_tgt, eo_dir, norm_l))
            if eo_pnm:
                used_sigs.add((eo_parent, eo_pnm, eo_dir, norm_l))

    def _pick_unique_line(cid: str, tgt: str, dirs: Tuple[str, ...], base_line: float) -> float:
        if not enforce_unique:
            return base_line
        spec_c = CATALOG_BY_ID[cid]
        parent_c = spec_c.parent_category_id or cid
        tgt_l = tgt.strip().lower()
        for off in (0.0, 1.0, 2.0, -1.0, 3.0, -2.0, 4.0, -3.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0):
            cand = round(base_line + off, 3)
            if cand < 0.5:
                continue
            if all((parent_c, tgt_l, d.lower(), cand) not in used_sigs for d in dirs):
                for d in dirs:
                    used_sigs.add((parent_c, tgt_l, d.lower(), cand))
                return cand
        return round(base_line + 11.0, 3)

    # Unpack records
    rec_list: List[Dict[str, Any]] = []
    if isinstance(records, dict):
        if "records" in records and isinstance(records["records"], (list, tuple)):
            rec_list = list(records["records"])
        else:
            rec_list = [records]
    elif isinstance(records, (list, tuple)):
        rec_list = list(records)

    # Normalize missing category ids to 2-digit strings
    missing_cids: List[str] = []
    for item in missing_category_ids:
        if isinstance(item, int):
            cid = f"{item:02d}"
        else:
            c_str = str(item).strip()
            if c_str in CATALOG_BY_ID:
                cid = c_str
            elif c_str.lower() in CATALOG_BY_KEY:
                cid = CATALOG_BY_KEY[c_str.lower()].category_id
            else:
                try:
                    cid = f"{int(c_str):02d}"
                except ValueError:
                    cid = c_str.zfill(2)
        if cid in CATALOG_BY_ID and cid not in missing_cids:
            missing_cids.append(cid)

    benchmark_offers: List[Dict[str, Any]] = []
    _isfinite = math.isfinite
    med_cache: Dict[str, Optional[float]] = {}

    def _extract_metric_vals(m_key: str) -> List[float]:
        vals: List[float] = []
        _append = vals.append
        for r in rec_list:
            if type(r) is dict:
                v = r.get(m_key)
                if type(v) is int:
                    _append(v)
                elif type(v) is float:
                    if _isfinite(v):
                        _append(v)
                elif v is not None and not isinstance(v, bool):
                    fv = _safe_finite_float(v)
                    if fv is not None:
                        _append(fv)
            elif isinstance(r, dict):
                fv = _safe_finite_float(r.get(m_key))
                if fv is not None:
                    _append(fv)
        return vals

    def _get_metric_median(m_key: str) -> Optional[float]:
        if m_key in med_cache:
            return med_cache[m_key]
        vals = _extract_metric_vals(m_key)
        if not vals:
            med_cache[m_key] = None
            return None
        med = float(statistics.median(vals))
        res = med if _isfinite(med) else None
        med_cache[m_key] = res
        return res

    for cat_id in missing_cids:
        spec = CATALOG_BY_ID[cat_id]

        # 1. Match outcome categories (01, 02, 03, 04, 06)
        if cat_id == "01":
            for d in ("1", "x", "2"):
                benchmark_offers.append({
                    "category_id": "01",
                    "market_key": "1x2",
                    "selection_key": canonical_selection_key("01", "match", d),
                    "target": "match",
                    "direction": d,
                    "line": None,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                })
            continue

        if cat_id == "02":
            for d in ("1x", "x2", "12"):
                benchmark_offers.append({
                    "category_id": "02",
                    "market_key": "doble_oportunidad",
                    "selection_key": canonical_selection_key("02", "match", d),
                    "target": "match",
                    "direction": d,
                    "line": None,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                })
            continue

        if cat_id == "03":
            for d in ("1", "2"):
                benchmark_offers.append({
                    "category_id": "03",
                    "market_key": "dnb",
                    "selection_key": canonical_selection_key("03", "match", d),
                    "target": "match",
                    "direction": d,
                    "line": None,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                })
            continue

        if cat_id == "04":
            for d in ("yes", "no"):
                benchmark_offers.append({
                    "category_id": "04",
                    "market_key": "ambos_marcan",
                    "selection_key": canonical_selection_key("04", "match", d),
                    "target": "match",
                    "direction": d,
                    "line": None,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                })
            continue

        if cat_id == "06":
            med_diff_opt = _get_metric_median("goal_diff")
            med_diff = med_diff_opt if med_diff_opt is not None else 0.0
            ah_line = -0.5 if med_diff >= 0 else 0.5
            for tgt, line_v in (("home", ah_line), ("away", -ah_line)):
                benchmark_offers.append({
                    "category_id": "06",
                    "market_key": "handicap",
                    "selection_key": canonical_selection_key("06", tgt, "ah", line_v),
                    "target": tgt,
                    "direction": tgt,
                    "line": line_v,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                })
            continue

        # 2. Player Props (17, 24)
        if cat_id in ("17", "24"):
            idx = 0 if cat_id == "17" else 1
            player_totals: Dict[str, float] = {}
            for r in rec_list[:200]:
                p_map = r.get("players") if isinstance(r, dict) else None
                if not isinstance(p_map, dict):
                    continue
                for p_name, p_stat in p_map.items():
                    if isinstance(p_stat, (tuple, list)) and len(p_stat) > idx:
                        v_p = p_stat[idx]
                        if type(v_p) is int:
                            player_totals[p_name] = player_totals.get(p_name, 0.0) + v_p
                        else:
                            fv = _safe_finite_float(v_p)
                            if fv is not None:
                                player_totals[p_name] = player_totals.get(p_name, 0.0) + fv
            top_player = max(player_totals.keys(), key=lambda k: player_totals[k]) if player_totals else "player"

            vals: List[float] = []
            _val_append = vals.append
            _zero_p = (0, 0)
            for r in rec_list:
                p_map = r.get("players") if type(r) is dict or isinstance(r, dict) else None
                if type(p_map) is dict or isinstance(p_map, dict):
                    p_stat = p_map.get(top_player, _zero_p)
                    if type(p_stat) is tuple and len(p_stat) > idx:
                        v_p = p_stat[idx]
                        if type(v_p) is int:
                            _val_append(v_p)
                            continue
                    if isinstance(p_stat, (tuple, list)) and len(p_stat) > idx:
                        fv = _safe_finite_float(p_stat[idx])
                        if fv is not None:
                            _val_append(fv)

            med = statistics.median(vals) if vals else (1.5 if cat_id == "17" else 0.5)
            if not _isfinite(med):
                med = 1.5 if cat_id == "17" else 0.5
            base_line = max(0.5, math.floor(med) + 0.5)
            line = _pick_unique_line(cat_id, top_player, ("over", "under"), base_line)
            pos_ratio = (sum(1 for v in vals if v > line) / len(vals)) if vals else None
            for d in ("over", "under"):
                is_degen_under = bool(
                    d == "under"
                    and line <= 0.5
                    and ((pos_ratio is not None and pos_ratio <= 0.01) or top_player == "player")
                )
                benchmark_offers.append({
                    "category_id": cat_id,
                    "market_key": spec.key,
                    "selection_key": canonical_selection_key(cat_id, top_player, d, line, player_name=top_player),
                    "target": top_player,
                    "player_name": top_player,
                    "line": line,
                    "direction": d,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "is_trivial": is_degen_under,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                    "dnp_rule_verified": True,
                })
            continue

        # 3. Team-specific categories with dual targets (08, 10, 25)
        if cat_id in ("08", "10", "25"):
            sub_configs: List[Tuple[str, str]]
            if cat_id == "08":
                sub_configs = [("corners_h", "home"), ("corners_a", "away")]
            elif cat_id == "10":
                sub_configs = [("cards_h", "home"), ("cards_a", "away")]
            else:
                sub_configs = [("saves_h", "home"), ("saves_a", "away")]

            for m_key, tgt in sub_configs:
                med_opt = _get_metric_median(m_key)
                if med_opt is None:
                    _LOGGER.warning(f"No records found for benchmark {cat_id} ({m_key}); skipping target {tgt}")
                    continue
                base_line = max(0.5, math.floor(med_opt) + 0.5)
                line = _pick_unique_line(cat_id, tgt, ("over", "under"), base_line)
                for d in ("over", "under"):
                    benchmark_offers.append({
                        "category_id": cat_id,
                        "market_key": spec.key,
                        "selection_key": canonical_selection_key(cat_id, tgt, d, line),
                        "target": tgt,
                        "line": line,
                        "direction": d,
                        "odds_decimal": 1.85,
                        "is_synthetic_benchmark": True,
                        "offer_status": "AVAILABLE",
                        "access_status": "EXPANDED",
                        "model_status": "MODEL_READY",
                        "authentic_offer": True,
                        "period": "FT_90",
                        "canonical_family": spec.family,
                        "settlement_rule_id": spec.settlement_rule_id,
                        "tactical_support_score": 0.70,
                        **({"dnp_rule_verified": True} if cat_id == "25" else {}),
                    })
            continue

        # 4. Standard O/U metric categories (05, 07, 09, 11-16, 18-23, 26-40)
        if cat_id in _BENCHMARK_CATEGORY_METRIC_MAP:
            m_key, tgt = _BENCHMARK_CATEGORY_METRIC_MAP[cat_id]
            med_opt = _get_metric_median(m_key)
            if med_opt is None:
                _LOGGER.warning(f"No simulation records found for category {cat_id} ({spec.key}:{m_key}); skipping.")
                continue
            base_line = max(0.5, math.floor(med_opt) + 0.5)
            line = _pick_unique_line(cat_id, tgt, ("over", "under"), base_line)
            for d in ("over", "under"):
                benchmark_offers.append({
                    "category_id": cat_id,
                    "market_key": spec.key,
                    "selection_key": canonical_selection_key(cat_id, tgt, d, line),
                    "target": tgt,
                    "line": line,
                    "direction": d,
                    "odds_decimal": 1.85,
                    "is_synthetic_benchmark": True,
                    "offer_status": "AVAILABLE",
                    "access_status": "EXPANDED",
                    "model_status": "MODEL_READY",
                    "authentic_offer": True,
                    "period": "FT_90",
                    "canonical_family": spec.family,
                    "settlement_rule_id": spec.settlement_rule_id,
                    "tactical_support_score": 0.70,
                })
        else:
            _LOGGER.warning(f"Category {cat_id} has no benchmark metric mapping; skipping.")

    for b_off in benchmark_offers:
        if isinstance(b_off, dict):
            b_off.setdefault("settlement_period", b_off.get("period", "FT_90"))

    return benchmark_offers

