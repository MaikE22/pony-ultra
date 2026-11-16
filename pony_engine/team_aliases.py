"""
Canonical Bilingual Team Alias & Slug Normalization (PONY-ULTRA 3.6).
Unifies ES/EN team naming across Hypergraph fixtures (`fix_*`), causal graph
parameter bridges, and Graphify community partitioning.
"""
import re
import unicodedata
from typing import Dict, List, Set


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
        "Þ": "TH",
        "þ": "th",
        "İ": "I",
        "ı": "i",
        "Ş": "S",
        "ş": "s",
        "Ğ": "G",
        "ğ": "g",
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
    "romania": {"rumania", "rumania"},
    "ukraine": {"ucrania"},
    "serbia": {"serbia"},
    "slovenia": {"eslovenia"},
    "slovakia": {"eslovaquia"},
    "finland": {"finlandia"},
    "iceland": {"islandia"},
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
    "usa": {"estados unidos", "united states", "eeuu"},
    "canada": {"canada"},
    "japan": {"japon"},
    "south korea": {"corea del sur", "korea republic"},
    "morocco": {"marruecos"},
    "senegal": {"senegal"},
    "egypt": {"egipto"},
    "ivory coast": {"costa de marfil", "cote divoire"},
    "south africa": {"sudafrica"},
    "algeria": {"argelia"},
    "tunisia": {"tunez"},
    "cameroon": {"camerun"},
    "nigeria": {"nigeria"},
    "ghana": {"ghana"},
    "russia": {"rusia"},
    "bosnia and herzegovina": {"bosnia", "bosnia y herzegovina"},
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
    # Also try stripping leading common words or trailing noise only on exact token match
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
    canon = ALIAS_TO_CANONICAL.get(folded, folded)
    forms: Set[str] = {folded, canon}
    if canon in CANONICAL_TEAM_ALIASES:
        forms.update(_fold_ascii(a) for a in CANONICAL_TEAM_ALIASES[canon])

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
