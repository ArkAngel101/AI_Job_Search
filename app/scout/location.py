"""US / remote-US / non-US classification of free-text job locations."""
import re

from app.scout.dedup import COUNTRY_TOKENS, REMOTE_WORDS, US_STATES, _clean

US_CODES = {code.upper() for code in US_STATES.values()}
_STATE_CODE_RE = re.compile(r"(?:,|^)\s*([A-Z]{2})\b")

NON_US_PLACES = (
    # countries
    "canada", "mexico", "brazil", "argentina", "colombia", "chile", "peru", "uk", "united kingdom", "england",
    "scotland", "wales", "ireland", "germany", "france", "spain", "portugal", "italy", "netherlands", "belgium",
    "switzerland", "austria", "sweden", "norway", "denmark", "finland", "poland", "czechia", "czech republic",
    "romania", "hungary", "greece", "turkey", "israel", "uae", "united arab emirates", "saudi arabia", "egypt",
    "nigeria", "kenya", "south africa", "india", "pakistan", "bangladesh", "sri lanka", "china", "japan", "korea",
    "singapore", "malaysia", "indonesia", "philippines", "vietnam", "thailand", "taiwan", "hong kong",
    "australia", "new zealand", "kuwait", "qatar", "serbia", "bahrain", "oman", "jordan", "lebanon", "ukraine",
    "croatia", "slovakia", "slovenia", "bulgaria", "lithuania", "latvia", "estonia", "iceland", "luxembourg",
    "morocco", "ghana", "ethiopia", "uruguay", "ecuador", "costa rica", "panama", "venezuela", "nepal", "cyprus",
    "malta", "belarus", "russia", "kazakhstan", "uzbekistan", "tbilisi", "armenia", "azerbaijan",
    # regions
    "europe", "emea", "apac", "latam", "asia", "africa", "middle east", "eu",
    # major cities
    "london", "paris", "berlin", "munich", "toronto", "vancouver", "montreal", "ottawa", "dublin", "amsterdam",
    "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "delhi", "gurgaon", "gurugram", "chennai", "tokyo",
    "sydney", "melbourne", "zurich", "stockholm", "madrid", "barcelona", "lisbon", "warsaw", "tel aviv",
    "sao paulo", "mexico city", "dubai", "shanghai", "beijing", "seoul", "taipei", "manila", "krakow",
    "bucharest", "kyiv", "tallinn",
)

# Unambiguous US cities, so a bare "Chicago" or "Seattle" (no state) still counts as US.
US_CITIES = (
    "new york", "new york city", "nyc", "brooklyn", "manhattan", "san francisco", "bay area", "oakland", "san jose",
    "san mateo", "palo alto", "mountain view", "sunnyvale", "menlo park", "redwood city", "cupertino", "santa clara",
    "los angeles", "san diego", "irvine", "seattle", "bellevue", "redmond", "kirkland", "portland", "chicago",
    "boston", "cambridge ma", "austin", "dallas", "houston", "san antonio", "denver", "boulder", "atlanta", "miami",
    "orlando", "tampa", "philadelphia", "pittsburgh", "washington dc", "phoenix", "las vegas", "salt lake city",
    "minneapolis", "detroit", "nashville", "raleigh", "durham", "charlotte", "baltimore", "columbus", "indianapolis",
    "st louis", "kansas city", "cleveland", "cincinnati", "sacramento", "honolulu", "anchorage",
)

# Sources whose API is already limited to the US (a place name without a state is still in the US).
US_ONLY_SOURCES = {"adzuna"}
# Jobs the owner pasted themselves are never dropped for location.
OWNER_ADDED_SOURCES = {"web", "pasted"}


def _word_regex(phrases: tuple[str, ...] | list[str]) -> re.Pattern[str]:
    return re.compile(r"\b(" + "|".join(sorted(phrases, key=len, reverse=True)) + r")\b")


_NON_US_RE = _word_regex(NON_US_PLACES)
_COUNTRY_RE = _word_regex(sorted(COUNTRY_TOKENS))
_STATE_NAME_RE = _word_regex(list(US_STATES))
_CITY_RE = _word_regex(US_CITIES)


def classify_location(location: str) -> str:
    """One of: "us", "remote_us", "remote" (unspecified), "unknown", "non_us"."""
    raw = (location or "").strip()
    if not raw:
        return "unknown"
    text = _clean(raw)
    remote = bool(REMOTE_WORDS.search(text))
    # Unambiguous US evidence: country words or full state names. Two-letter codes are weaker
    # ("Bangalore, IN" is not Indiana), so they only count when no non-US place is named.
    strong_us = bool(_COUNTRY_RE.search(text) or _STATE_NAME_RE.search(text) or _CITY_RE.search(text))
    if _NON_US_RE.search(text) and not strong_us:
        return "non_us"
    weak_us = any(code in US_CODES for code in _STATE_CODE_RE.findall(raw))
    if strong_us or weak_us:
        return "remote_us" if remote else "us"
    return "remote" if remote else "unknown"


def is_us_job(location: str | None, source: str = "") -> bool:
    """Strict US test: the location must be clearly US or remote-US.

    Unknown places, a bare "Remote", and "N/A" are dropped, because they cannot be shown to be in the US.
    Exceptions: US-only APIs (Adzuna) and jobs the owner pasted themselves.
    """
    if source in OWNER_ADDED_SOURCES:
        return True
    kind = classify_location(location or "")
    if kind == "non_us":
        return False
    return source in US_ONLY_SOURCES or kind in ("us", "remote_us")


def is_us_listing(location: str) -> bool:
    """False only for locations that are clearly outside the US (unknown locations pass)."""
    return classify_location(location) != "non_us"
