"""
Canonical Bilingual Team Alias & Slug Normalization (PONY-ULTRA 3.6).
Unifies ES/EN team naming across Hypergraph fixtures (`fix_*`), causal graph
parameter bridges, and Graphify community partitioning.
"""
import re
import unicodedata
from typing import Any, Dict, List, Optional, Set


_TRANSLIT_MAP = str.maketrans(
    {
        "Ø": "O",
        "ø": "o",
        "Ł": "L",
        "ł": "l",
        "Æ": "AE",
        "æ": "ae",
        "Œ": "OE",
        "œ": "oe",
        "ß": "ss",
        "Đ": "D",
        "đ": "d",
        "Ð": "D",
        "ð": "d",
        "Þ": "TH",
        "þ": "th",
        "İ": "I",
        "ı": "i",
        "Ş": "S",
        "ş": "s",
        "Ğ": "G",
        "ğ": "g",
        "Ħ": "H",
        "ħ": "h",
        "Ŧ": "T",
        "ŧ": "t",
        "Ŋ": "NG",
        "ŋ": "ng",
    }
)


def _fold_ascii(text: str) -> str:
    raw = str(text or "").strip().translate(_TRANSLIT_MAP).lower()
    norm = unicodedata.normalize("NFKD", raw).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", norm).strip()


def fold_identifier(text: str) -> str:
    """Folds Unicode football identifiers (Nordic/Polish/German/Turkish/Spanish) to lowercase ASCII."""
    return _fold_ascii(text)


# Map canonical lowercase English ASCII name -> known aliases (ES/EN/alternate spellings)
CANONICAL_TEAM_ALIASES: Dict[str, Set[str]] = {
    "norway": {"noruega"},
    "wales": {"gales"},
    "denmark": {"dinamarca"},
    "portugal": {"portugal"},
    "netherlands": {"paises bajos", "holanda", "holland"},
    "greece": {"grecia"},
    "italy": {"italia"},
    "france": {"francia"},
    "spain": {"espana"},
    "germany": {"alemania"},
    "england": {"inglaterra"},
    "scotland": {"escocia"},
    "northern ireland": {"irlanda del norte"},
    "ireland": {"irlanda", "republic of ireland", "republica de irlanda"},
    "belgium": {"belgica"},
    "switzerland": {"suiza"},
    "sweden": {"suecia"},
    "poland": {"polonia"},
    "croatia": {"croacia"},
    "austria": {"austria"},
    "hungary": {"hungria"},
    "turkey": {"turquia", "turkiye"},
    "czech republic": {"republica checa", "chequia", "czechia"},
    "north macedonia": {"macedonia del norte"},
    "romania": {"rumania"},
    "bulgaria": {"bulgaria"},
    "ukraine": {"ucrania"},
    "serbia": {"serbia"},
    "slovenia": {"eslovenia"},
    "slovakia": {"eslovaquia"},
    "finland": {"finlandia"},
    "iceland": {"islandia"},
    "albania": {"albania"},
    "andorra": {"andorra"},
    "armenia": {"armenia"},
    "azerbaijan": {"azerbaiyan"},
    "belarus": {"bielorrusia"},
    "cyprus": {"chipre"},
    "estonia": {"estonia"},
    "faroe islands": {"islas feroe", "feroe"},
    "georgia": {"georgia"},
    "gibraltar": {"gibraltar"},
    "israel": {"israel"},
    "kazakhstan": {"kazajistan", "kazajstan"},
    "kosovo": {"kosovo"},
    "latvia": {"letonia"},
    "liechtenstein": {"liechtenstein"},
    "lithuania": {"lituania"},
    "malta": {"malta"},
    "moldova": {"moldavia"},
    "montenegro": {"montenegro"},
    "san marino": {"san marino"},
    "brazil": {"brasil"},
    "argentina": {"argentina"},
    "colombia": {"colombia"},
    "peru": {"peru"},
    "bolivia": {"bolivia"},
    "chile": {"chile"},
    "ecuador": {"ecuador"},
    "uruguay": {"uruguay"},
    "paraguay": {"paraguay"},
    "venezuela": {"venezuela"},
    "mexico": {"mexico"},
    "usa": {"estados unidos", "united states", "united states of america", "eeuu", "ee uu", "u s a"},
    "canada": {"canada"},
    "japan": {"japon"},
    "south korea": {"corea del sur", "korea republic"},
    "morocco": {"marruecos"},
    "senegal": {"senegal"},
    "egypt": {"egipto"},
    "ivory coast": {"costa de marfil", "cote divoire", "cote d ivoire"},
    "south africa": {"sudafrica"},
    "algeria": {"argelia"},
    "tunisia": {"tunez"},
    "cameroon": {"camerun"},
    "nigeria": {"nigeria"},
    "ghana": {"ghana"},
    "russia": {"rusia"},
    "bosnia and herzegovina": {"bosnia", "bosnia y herzegovina", "bosnia herzegovina"},
    "luxembourg": {"luxemburgo"},
    "new zealand": {"nueva zelanda"},
    "australia": {"australia"},
    "saudi arabia": {"arabia saudita", "arabia saudi"},
    "qatar": {"catar", "qatar"},
    "fc koln": {"1 fc koln", "koln", "cologne", "colonia"},
    "bayern munich": {"bayern munchen", "fc bayern munich", "fc bayern munchen", "bayern de munich"},
    "borussia dortmund": {"dortmund", "bvb", "bvb 09"},
    "bayer leverkusen": {"leverkusen", "bayer 04 leverkusen"},
    "rb leipzig": {"leipzig", "rasenballsport leipzig"},
    "eintracht frankfurt": {"frankfurt", "sge"},
    "paris saint germain": {"psg", "paris sg"},
    "inter milan": {"internazionale", "fc internazionale", "inter de milan", "inter"},
    "ac milan": {"milan", "ac milan"},
    "atletico madrid": {"atletico de madrid", "atletico"},
    "real madrid": {"real madrid cf"},
    "barcelona": {"fc barcelona", "barca"},
    "athletic bilbao": {"athletic club", "athletic club bilbao"},
    "manchester united": {"man united", "man utd"},
    "manchester city": {"man city"},
    "tottenham hotspur": {"tottenham", "spurs"},
    "sporting cp": {"sporting lisbon", "sporting de lisboa", "sporting"},
    "red star belgrade": {"crvena zvezda", "estrella roja"},
    "fenerbahce": {"fenerbahce sk"},
    "besiktas": {"besiktas jk"},
    "galatasaray": {"galatasaray sk"},
    # Liga MX
    "fc juarez": {"juarez", "bravos de juarez", "bravos juarez", "cd juarez"},
    "atlas": {"atlas fc", "club atlas", "rojinegros del atlas"},
    "puebla": {"club puebla", "puebla fc", "la franja"},
    "atletico san luis": {"atletico de san luis", "san luis", "club atletico de san luis"},
    "club america": {"america", "cf america", "aguilas del america"},
    "guadalajara": {"chivas", "cd guadalajara", "chivas guadalajara"},
    "cruz azul": {"cd cruz azul", "maquina celeste"},
    "pumas unam": {"pumas", "unam", "club universidad nacional"},
    "tigres uanl": {"tigres", "uanl"},
    "monterrey": {"cf monterrey", "rayados", "rayados de monterrey"},
    "toluca": {"deportivo toluca", "toluca fc"},
    "club leon": {"leon", "fc leon"},
    "pachuca": {"cf pachuca", "tuzos"},
    "necaxa": {"club necaxa"},
    "mazatlan": {"mazatlan fc"},
    "queretaro": {"queretaro fc", "gallos blancos"},
    "club tijuana": {"tijuana", "xolos", "xolos de tijuana"},
    "santos laguna": {"club santos laguna"},
    # Ligue 1 / Ligue 2
    "estac troyes": {"es troyes ac", "troyes", "troyes ac"},
    "le havre": {"le havre ac", "havre ac"},
    "olympique marseille": {"marseille", "om", "olympique de marseille", "marsella"},
    "olympique lyonnais": {"lyon", "olympique lyon", "ol lyonnes"},
    "as monaco": {"monaco"},
    "losc lille": {"lille", "lille osc"},
    "ogc nice": {"nice", "niza"},
    "stade rennais": {"rennes", "stade rennais fc"},
    "rc lens": {"lens", "racing club de lens"},
    # Serie A / Italy
    "as roma": {"roma", "as roma spa"},
    "napoli": {"ssc napoli", "societa sportiva calcio napoli"},
    "juventus": {"juventus fc", "juve"},
    "atalanta": {"atalanta bc"},
    "lazio": {"ss lazio"},
    "fiorentina": {"acf fiorentina"},
    "bologna": {"bologna fc", "bologna fc 1909"},
    "torino": {"torino fc"},
    "parma": {"parma calcio", "parma calcio 1913"},
    # LaLiga / Spain
    "real betis": {"betis", "real betis balompie"},
    "sevilla": {"sevilla fc"},
    "espanyol": {"rcd espanyol"},
    "deportivo alaves": {"alaves", "cd alaves"},
    "ud las palmas": {"las palmas"},
    # Primeira Liga / Eredivisie / Belgium / Scotland
    "benfica": {"sl benfica", "sport lisboa e benfica"},
    "fc porto": {"porto", "futebol clube do porto"},
    "ajax": {"afc ajax", "ajax amsterdam"},
    "psv eindhoven": {"psv"},
    "feyenoord": {"feyenoord rotterdam"},
    "krc genk": {"genk", "racing genk"},
    "club brugge": {"club brugge kv", "brujas"},
    "celtic": {"celtic fc"},
    "rangers": {"rangers fc", "glasgow rangers"},
    # Brasileirao
    "flamengo": {"flamengo rj", "cr flamengo", "clube de regatas do flamengo"},
    "palmeiras": {"se palmeiras", "sociedade esportiva palmeiras"},
    "cruzeiro": {"cruzeiro ec", "cruzeiro mg"},
    "coritiba": {"coritiba pr", "coritiba fc"},
    "santos": {"santos sp", "santos fc"},
    "athletico paranaense": {"athletico pr", "club athletico paranaense"},
    "corinthians": {"sc corinthians", "corinthians sp"},
    "sao paulo": {"sao paulo fc"},
    "gremio": {"gremio fbpa"},
    "internacional": {"sc internacional", "inter rs"},
    "botafogo": {"botafogo rj", "botafogo fr"},
    "fluminense": {"fluminense fc", "fluminense rj"},
    "vasco da gama": {"vasco", "cr vasco da gama"},
    "atletico mineiro": {"clube atletico mineiro", "galo"},
    "red bull bragantino": {"rb bragantino", "bragantino"},
    "ec vitoria": {"vitoria", "vitoria ba", "esporte clube vitoria"},
    # England / Premier League & Championship
    "arsenal": {"arsenal fc"},
    "chelsea": {"chelsea fc"},
    "liverpool": {"liverpool fc"},
    "fulham": {"fulham fc"},
    "southampton": {"southampton fc", "saints"},
    "derby county": {"derby", "derby county fc"},
    "newcastle united": {"newcastle", "newcastle utd"},
    "aston villa": {"aston villa fc"},
    "west ham united": {"west ham", "west ham utd"},
    "brighton": {"brighton and hove albion", "brighton hove albion"},
    "wolverhampton": {"wolves", "wolverhampton wanderers"},
    "nottingham forest": {"nottm forest"},
    # Saudi Pro League
    "al nassr": {"al nassr fc"},
    "al ahli": {"al ahli sfc", "al ahli saudi"},
}

_WOMEN_SUFFIX_TOKENS: Set[str] = {
    "women",
    "womens",
    "femenino",
    "femenina",
    "femenil",
    "femminile",
    "feminine",
    "frauen",
    "damer",
    "ladies",
}

ALIAS_TO_CANONICAL: Dict[str, str] = {}
for _canon, _aliases in CANONICAL_TEAM_ALIASES.items():
    _c_fold = _fold_ascii(_canon)
    ALIAS_TO_CANONICAL[_c_fold] = _c_fold
    for _al in _aliases:
        _a_fold = _fold_ascii(_al)
        if _a_fold:
            ALIAS_TO_CANONICAL[_a_fold] = _c_fold


def canonical_team_name(name: str) -> str:
    """Returns canonical English ASCII team name when recognized, else folded ASCII input."""
    folded = _fold_ascii(name)
    if not folded:
        return ""
    if folded in ALIAS_TO_CANONICAL:
        return ALIAS_TO_CANONICAL[folded]
    parts = folded.split()
    if len(parts) >= 2 and parts[-1] in _WOMEN_SUFFIX_TOKENS:
        base_folded = " ".join(parts[:-1])
        base_canon = ALIAS_TO_CANONICAL.get(base_folded, base_folded)
        return f"{base_canon} women"
    return folded


def canonical_team_slug(name: str) -> str:
    """Returns canonical snake_case ASCII slug for unified fixture_id construction."""
    canon = canonical_team_name(name)
    return re.sub(r"[^a-z0-9]+", "_", canon).strip("_")


def expand_team_alias_tokens(name: str) -> List[str]:
    """
    Expands a team name into uppercased ASCII tokens across all known ES/EN aliases
    (tokens of length >= 4), preserving uniqueness and determinism.
    """
    folded = _fold_ascii(name)
    canon = canonical_team_name(name)
    forms: Set[str] = {folded, canon}
    if canon in CANONICAL_TEAM_ALIASES:
        forms.update(_fold_ascii(a) for a in CANONICAL_TEAM_ALIASES[canon])
    elif canon.endswith(" women"):
        base_c = canon[:-6].strip()
        forms.add(base_c)
        if base_c in CANONICAL_TEAM_ALIASES:
            forms.update(_fold_ascii(a) for a in CANONICAL_TEAM_ALIASES[base_c])

    tokens: Set[str] = set()
    for form in forms:
        if not form:
            continue
        upper_form = form.upper()
        if len(upper_form) >= 4:
            tokens.add(upper_form)
        for tok in upper_form.replace("_", " ").split():
            if len(tok) >= 4:
                tokens.add(tok)
    return sorted(tokens)


class _CaseInsensitiveCodeMap(dict):
    """Case-insensitive 3-letter FIFA/UEFA/ISO code lookup preserving lowercase canonical values."""

    def __contains__(self, key: object) -> bool:
        return isinstance(key, str) and super().__contains__(key.strip().lower())

    def __getitem__(self, key: str) -> str:
        return super().__getitem__(str(key).strip().lower())

    def get(self, key: Any, default: Any = None) -> Any:  # type: ignore[override]
        if not isinstance(key, str):
            return default
        return super().get(key.strip().lower(), default)


# Official 3-letter FIFA / UEFA / ISO-3166 alpha-3 codes -> canonical lowercase English team name.
# Kept strictly separate from `expand_team_alias_tokens` (>= 4 chars) and omits English prose word "and".
FIFA_3LETTER_CODES: Dict[str, str] = _CaseInsensitiveCodeMap(
    {
        "alb": "albania",
        "alg": "algeria",
        "arg": "argentina",
        "arm": "armenia",
        "aus": "australia",
        "aut": "austria",
        "aze": "azerbaijan",
        "bel": "belgium",
        "bgr": "bulgaria",
        "bih": "bosnia and herzegovina",
        "blr": "belarus",
        "bol": "bolivia",
        "bra": "brazil",
        "bul": "bulgaria",
        "can": "canada",
        "che": "switzerland",
        "chi": "chile",
        "civ": "ivory coast",
        "cmr": "cameroon",
        "col": "colombia",
        "cro": "croatia",
        "cyp": "cyprus",
        "cze": "czech republic",
        "den": "denmark",
        "deu": "germany",
        "dnk": "denmark",
        "ecu": "ecuador",
        "egy": "egypt",
        "eng": "england",
        "esp": "spain",
        "est": "estonia",
        "fin": "finland",
        "fra": "france",
        "fro": "faroe islands",
        "geo": "georgia",
        "ger": "germany",
        "gha": "ghana",
        "gib": "gibraltar",
        "grc": "greece",
        "gre": "greece",
        "hrv": "croatia",
        "hun": "hungary",
        "irl": "ireland",
        "isl": "iceland",
        "isr": "israel",
        "ita": "italy",
        "jpn": "japan",
        "kaz": "kazakhstan",
        "kor": "south korea",
        "kos": "kosovo",
        "ksa": "saudi arabia",
        "kvx": "kosovo",
        "lie": "liechtenstein",
        "ltu": "lithuania",
        "lux": "luxembourg",
        "lva": "latvia",
        "mar": "morocco",
        "mda": "moldova",
        "mex": "mexico",
        "mkd": "north macedonia",
        "mlt": "malta",
        "mne": "montenegro",
        "ned": "netherlands",
        "nga": "nigeria",
        "nir": "northern ireland",
        "nld": "netherlands",
        "nor": "norway",
        "nzl": "new zealand",
        "par": "paraguay",
        "per": "peru",
        "pol": "poland",
        "por": "portugal",
        "prt": "portugal",
        "qat": "qatar",
        "roi": "ireland",
        "rom": "romania",
        "rou": "romania",
        "rsa": "south africa",
        "rus": "russia",
        "sco": "scotland",
        "sen": "senegal",
        "slo": "slovenia",
        "smr": "san marino",
        "spa": "spain",
        "srb": "serbia",
        "sui": "switzerland",
        "svk": "slovakia",
        "svn": "slovenia",
        "swe": "sweden",
        "tun": "tunisia",
        "tur": "turkey",
        "ukr": "ukraine",
        "uru": "uruguay",
        "usa": "usa",
        "ven": "venezuela",
        "wal": "wales",
    }
)


def resolve_fifa_code(code: str, allow_ambiguous: bool = False) -> Optional[str]:
    """Resolves a 3-letter FIFA/UEFA/ISO team code (e.g. 'GER', 'NED', 'GRE', 'SRB') to canonical team name."""
    c = str(code or "").strip().lower()
    if len(c) != 3 or not c.isalnum():
        return None
    if c == "and":
        return "andorra" if allow_ambiguous else None
    if c == "por" and not allow_ambiguous:
        # Still allow explicit resolve_fifa_code("POR") -> "portugal" when called directly on a code token
        return "portugal"
    return FIFA_3LETTER_CODES.get(c)


_CANONICAL_TO_3LETTER_CODES: Dict[str, Set[str]] = {}
for _code_k, _canon_v in FIFA_3LETTER_CODES.items():
    if _code_k not in ("and", "por"):
        _CANONICAL_TO_3LETTER_CODES.setdefault(_canon_v, set()).add(_code_k.upper())

for _club_canon, _club_codes in (
    ("manchester city", ("MCI",)),
    ("manchester united", ("MUN",)),
    ("arsenal", ("ARS",)),
    ("chelsea", ("CHE",)),
    ("liverpool", ("LIV",)),
    ("tottenham hotspur", ("TOT",)),
    ("newcastle united", ("NEW",)),
    ("aston villa", ("AVL",)),
    ("west ham united", ("WHU",)),
    ("brighton", ("BHA",)),
    ("paris saint germain", ("PSG",)),
    ("as monaco", ("ASM",)),
    ("real madrid", ("RMA",)),
    ("barcelona", ("BAR", "FCB")),
    ("atletico madrid", ("ATM",)),
    ("athletic bilbao", ("ATH",)),
    ("sevilla", ("SEV",)),
    ("real betis", ("BET",)),
    ("bayern munich", ("FCB",)),
    ("borussia dortmund", ("BVB",)),
    ("bayer leverkusen", ("B04",)),
    ("rb leipzig", ("RBL",)),
    ("eintracht frankfurt", ("SGE",)),
    ("inter milan", ("INT",)),
    ("ac milan", ("MIL",)),
    ("juventus", ("JUV",)),
    ("napoli", ("NAP",)),
    ("as roma", ("ROM",)),
    ("atalanta", ("ATA",)),
    ("lazio", ("LAZ",)),
    ("fiorentina", ("FIO",)),
    ("benfica", ("BEN", "SLB")),
    ("fc porto", ("FCP",)),
    ("sporting cp", ("SCP",)),
    ("ajax", ("AJA",)),
    ("psv eindhoven", ("PSV",)),
):
    _CANONICAL_TO_3LETTER_CODES.setdefault(_club_canon, set()).update(_club_codes)


def expand_team_3letter_codes(name: str) -> List[str]:
    """Returns unambiguous uppercase 3-letter FIFA/UEFA/club codes for a team name."""
    canon = canonical_team_name(name)
    if not canon:
        return []
    base = canon[:-6].strip() if canon.endswith(" women") else canon
    codes = set(_CANONICAL_TO_3LETTER_CODES.get(canon, ())) | set(_CANONICAL_TO_3LETTER_CODES.get(base, ()))
    return sorted(codes)


