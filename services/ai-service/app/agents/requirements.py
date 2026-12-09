from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

import httpx
from api_contract import StrictModel
from pydantic import Field, ValidationError, model_validator


class Requirements(StrictModel):
    city: str | None = None
    check_in: date | None = None
    check_out: date | None = None
    nights: int | None = Field(default=None, ge=1, le=30)
    guests: int | None = Field(default=None, ge=1, le=16)
    max_price_per_night: float | None = Field(default=None, ge=0, le=10000)
    min_rating: float | None = Field(default=None, ge=0, le=5)
    required_amenities: list[str] = Field(default_factory=list)
    property_types: list[str] = Field(default_factory=list)
    soft_preferences: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def dates_are_a_valid_pair(self) -> Requirements:
        if (self.check_in is None) != (self.check_out is None):
            raise ValueError("check_in and check_out must be provided together")
        if self.check_in and self.check_out:
            nights = (self.check_out - self.check_in).days
            if not 1 <= nights <= 30:
                raise ValueError("check_out must be 1 to 30 nights after check_in")
        return self


@dataclass(frozen=True)
class ParsedRequest:
    requirements: Requirements
    warnings: list[str]
    parser: dict[str, str]
    search_blocked: bool = False


class ParserUnavailable(Exception):
    pass


_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}
_NUMBER = r"(?:\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")"
_MONTH = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December|"
    r"Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)
_AMENITIES = {
    "wifi": ("wifi", "wi-fi", "wireless internet"),
    "kitchen": ("kitchen",),
    "parking": ("parking", "garage"),
    "pool": ("pool", "swimming pool"),
    "air_conditioning": ("air conditioning", "air-conditioned", "a/c"),
    "heating": ("heating",),
    "washer": ("washer", "washing machine"),
    "dryer": ("dryer", "tumble dryer"),
    "workspace": ("workspace", "dedicated workspace", "work desk"),
    "gym": ("gym", "fitness center", "fitness centre"),
    "ev_charger": ("ev charger", "electric vehicle charger"),
    "tv": ("tv", "television"),
    "hot_tub": ("hot tub", "jacuzzi"),
    "bbq": ("bbq", "barbecue", "barbeque"),
    "balcony": ("balcony",),
    "fireplace": ("fireplace",),
}
_PROPERTY_TYPES = {
    "APARTMENT": "apartment", "HOUSE": "house", "CONDO": "condo", "ROOM": "room",
    "CABIN": "cabin", "LOFT": "loft", "VILLA": "villa",
}
_PREFERENCES = ("quiet", "downtown", "walkable", "pet-friendly", "family-friendly", "near transit")
_ISO_RANGE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\s+(?:to|through|until|[-–])\s+(\d{4}-\d{2}-\d{2})\b", re.I)
_MONTH_RANGE = re.compile(
    rf"\b(?:from\s+)?(?P<month1>{_MONTH})\s+(?P<day1>\d{{1,2}})(?:st|nd|rd|th)?"
    rf"(?:,\s*(?P<year1>\d{{4}}))?\s+(?:to|through|until|[-–])\s+"
    rf"(?P<month2>{_MONTH})\s+(?P<day2>\d{{1,2}})(?:st|nd|rd|th)?"
    rf"(?:,\s*(?P<year2>\d{{4}}))?\b",
    re.I,
)
_DATE_SIGNAL = re.compile(
    rf"\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?\b|"
    r"\b(?:check[\s-]?in|check[\s-]?out|next weekend|this weekend|next week|this week)\b",
    re.I,
)
_DATE_KEYWORD = re.compile(r"\b(?:from|between)\b", re.I)
_MONTH_DAY = re.compile(rf"\b{_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?\b", re.I)
_MONTH_DATE = re.compile(
    rf"\b(?P<month>{_MONTH})\s+(?P<day>\d{{1,2}})(?:st|nd|rd|th)?"
    rf"(?:,\s*(?P<year>\d{{4}}))?\b",
    re.I,
)
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _number(value: str) -> int:
    return int(value) if value.isdigit() else _NUMBER_WORDS[value.lower()]


def _city(text: str) -> str | None:
    matches = re.finditer(
        r"\b(?:in|near|around|visit(?:ing)?|to(?!\s+(?:visit|visiting|see|explore|go|find|book|rent|stay)))"
        r"\s+([A-Za-z][A-Za-z .'-]{1,58}?)(?=\s+(?:for|with|from|on|during|under|below|less than|at|starting|"
        r"between|and|check[\s-]?in|check[\s-]?out|"
        # a time or place word ends the city: "Rome this weekend", "Austin in July", "New York tomorrow", "Tahoe by the lake"
        r"in|next|this|last|over|until|till|through|by|before|after|while|tomorrow|today|tonight|early|late|mid|"
        + _MONTH
        + r")\b"
        r"|[,;.!?]|$)",
        text,
        re.I,
    )
    for match in matches:
        city = " ".join(match.group(1).split()).strip(" .,-")
        if (
            re.match(r"^(?:a|an|the)\b", city, re.I)
            or re.match(rf"^{_MONTH}\b", city, re.I)
            or re.search(r"\d", city)
            or city.lower() in {"downtown", "a city", "the beach", "the coast"}
        ):
            continue
        city = re.sub(r"^(?:downtown|central)\s+", "", city, flags=re.I)
        if city:
            return city
    return _leading_city(text)


def _leading_city(text: str) -> str | None:
    """The short form "San Jose, 2 guests, ...": capitalised words, a comma, then the party. Nothing else is guessed."""
    match = _LEADING_CITY.match(text)
    if match is None:
        return None
    city = " ".join(match.group("city").split())
    first = city.split()[0].lower()
    if first in _NOT_A_CITY or re.match(rf"^{_MONTH}\b", city, re.I):
        return None
    return city


def _guests(text: str) -> tuple[int | None, str | None]:
    people = r"(?:adults?|grown[- ]?ups?|guests?|people|persons?|friends?|travell?ers?)"
    children = r"(?:children|child|kids?|infants?|babies)"
    mixed_party = re.search(
        rf"\b({_NUMBER})\s+{people}\s+(?:and|,)\s+({_NUMBER})\s+{children}\b",
        text,
        re.I,
    )
    if mixed_party:
        value = _number(mixed_party.group(1)) + _number(mixed_party.group(2))
    else:
        explicit = re.search(rf"\b({_NUMBER})\s+{people}\b", text, re.I)
        if not explicit:
            explicit = re.search(
                rf"\b(?:for|party of|group of)\s+({_NUMBER})"
                rf"(?=\s*(?:guests?|people|persons?|adults?)?\b"
                rf"(?:\s+(?:with|in|from|on|at|near)\b|[,;.!?]|$))",
                text,
                re.I,
            )
        if not explicit:
            if re.search(r"\b(?:a|as a|for a|me and my)\s+(?:couple|partner|wife|husband|girlfriend|boyfriend)\b(?!\s+of)", text, re.I):
                return 2, None
            if re.search(r"\b(?:solo|just me|by myself|only me)\b", text, re.I):
                return 1, None
            return None, None
        value = _number(explicit.group(1))
    if not 1 <= value <= 16:
        return None, "Guest count must be between 1 and 16."
    return value, None


def _month_number(month: str) -> int:
    return datetime.strptime(month[:3].title(), "%b").month


def _date_range(text: str) -> tuple[date | None, date | None, str | None, bool]:
    iso_match = _ISO_RANGE.search(text)
    if iso_match:
        try:
            check_in, check_out = (date.fromisoformat(value) for value in iso_match.groups())
        except ValueError:
            return None, None, "The requested dates are not valid calendar dates.", True
        return _validate_dates(check_in, check_out)

    month_match = _MONTH_RANGE.search(text)
    if month_match:
        groups = month_match.groupdict()
        year1, year2 = groups["year1"], groups["year2"]
        if year1 is None and year2 is None:
            upcoming = _next_occurrence(
                _month_number(groups["month1"]), int(groups["day1"]),
                _month_number(groups["month2"]), int(groups["day2"]),
            )
            if upcoming is None:
                return None, None, "Please include the year for the requested dates.", True
            return _validate_dates(*upcoming)
        try:
            check_in = date(int(year1 or year2), _month_number(groups["month1"]), int(groups["day1"]))
            check_out = date(int(year2 or year1), _month_number(groups["month2"]), int(groups["day2"]))
        except ValueError:
            return None, None, "The requested dates are not valid calendar dates.", True
        return _validate_dates(check_in, check_out)

    if _DATE_SIGNAL.search(text):
        return None, None, "Please provide check-in and check-out dates in a supported explicit format.", True
    if _DATE_KEYWORD.search(text) and re.search(rf"\b{_MONTH}\b", text, re.I):
        return None, None, "Please provide check-in and check-out dates in a supported explicit format.", True
    return None, None, None, False


def _next_occurrence(month1: int, day1: int, month2: int, day2: int) -> tuple[date, date] | None:
    """The next stay with these months and days, for dates written without a year; None when there is none soon.

    Only this year and next are tried, so a date that does not exist then (29 February) is asked about, not guessed.
    """
    today = date.today()
    for year in (today.year, today.year + 1):
        try:
            check_in = date(year, month1, day1)
            check_out = date(year if (month2, day2) > (month1, day1) else year + 1, month2, day2)
        except ValueError:
            continue
        if check_in >= today:
            return check_in, check_out
    return None


def _assumed_year_note(text: str, check_in: date | None) -> str | None:
    """Says which year was assumed, so the guest sees it; None when the guest wrote a year (or no dates were read)."""
    match = _MONTH_RANGE.search(text)
    if check_in is None or _ISO_RANGE.search(text) or match is None or match["year1"] or match["year2"]:
        return None
    return f"No year was given for the dates, so {check_in.year} was assumed."


def _validate_dates(check_in: date, check_out: date) -> tuple[date | None, date | None, str | None, bool]:
    if check_in < date.today():
        return None, None, "The requested check-in date is in the past.", True
    nights = (check_out - check_in).days
    if not 1 <= nights <= 30:
        return None, None, "The requested stay must be between 1 and 30 nights.", True
    return check_in, check_out, None, True


def _grounded_date_pair(text: str, check_in: date, check_out: date) -> bool:
    iso_dates = _ISO_DATE.findall(text)
    if len(iso_dates) >= 2:
        try:
            explicit_dates = date.fromisoformat(iso_dates[0]), date.fromisoformat(iso_dates[1])
        except ValueError:
            return False
        return (check_in, check_out) == explicit_dates
    month_dates = list(_MONTH_DATE.finditer(text))
    if len(month_dates) < 2:
        return False
    first, second = (match.groupdict() for match in month_dates[:2])
    year1, year2 = first["year"], second["year"]
    if year1 is None and year2 is None:
        return False
    try:
        expected_in = date(int(year1 or year2), _month_number(first["month"]), int(first["day"]))
        expected_out = date(int(year2 or year1), _month_number(second["month"]), int(second["day"]))
    except ValueError:
        return False
    return (check_in, check_out) == (expected_in, expected_out)


def _number_is_stated_near(text: str, value: float, cue: str, window: int = 16) -> bool:
    numeric = f"{value:g}"
    forms = [numeric]
    if value.is_integer() and int(value) <= 12:
        forms.append(next((word for word, number in _NUMBER_WORDS.items() if number == int(value)), ""))
    for form in (candidate for candidate in forms if candidate):
        for match in re.finditer(rf"(?<![\w.]){re.escape(form)}(?![\w.])", text, re.I):
            context = text[max(0, match.start() - window):match.end() + window]
            if re.search(cue, context, re.I):
                return True
    return False


def _nightly_currency_amount_is_stated(text: str, value: float) -> bool:
    numeric = f"{value:g}"
    forms = [numeric]
    if value.is_integer() and int(value) <= 12:
        forms.append(next((word for word, number in _NUMBER_WORDS.items() if number == int(value)), ""))
    for form in (candidate for candidate in forms if candidate):
        pattern = rf"(?:\$|USD\s*)\s*{re.escape(form)}(?![\w.])|(?<![\w.]){re.escape(form)}\s*(?:USD|dollars?)"
        for match in re.finditer(pattern, text, re.I):
            context = text[max(0, match.start() - 24):match.end() + 24]
            if re.search(r"(?:nightly|per\s+night|/\s*night|a\s+night)\b", context, re.I):
                return True
    return False


def _amenity_requested(text: str, phrases: tuple[str, ...]) -> bool:
    for phrase in phrases:
        match = re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.I)
        context = text[max(0, match.start() - 24):match.start()] if match else ""
        if match and not re.search(r"(?:no|without|don't need|do not need)\s+$", context, re.I):
            return True
    return False


_NO_CITY = "Please include a destination city."
_NO_NIGHTLY = 'No price limit was applied because the price was not given per night, for example "under $250 per night".'
_LEADING_CITY = re.compile(
    rf"\s*(?P<city>[A-Z][A-Za-z.'-]*(?:\s+[A-Z][A-Za-z.'-]*){{0,3}}?)"
    rf"(?:\s*,\s*(?=(?i:{_NUMBER}\s+(?:guests?|people|persons?|adults?|friends?|travell?ers?))\b)"
    rf"|\s+(?=(?i:for|with|under|from|between|on|at)\b))"
)
_NOT_A_CITY = frozenset({"a", "an", "the", "i", "we", "hi", "hello", "please", "find", "need", "looking", "stay", "trip",
                         "family", "weekend", "cheap", "work", "book", "show", "suggest", "recommend", "any", "something",
                         "somewhere", "place", "room", "house", "home", "apartment", "condo", "cabin", "hotel", "budget"})
_UNSPECIFIED_PRICE = re.compile(
    r"\b(?:under|below|less than|up to|max(?:imum)?(?: of)?|budget(?: of)?)\s*(?:\$|USD\s*)\s*\d", re.I
)
_NIGHTLY_RATE = re.compile(
    r"(?:under|below|less than|up to|max(?:imum)?(?: of)?)?\s*"
    r"(?P<cur>\$|USD\s*)?\s*(?P<amount>\d+(?:\.\d{1,2})?)\s*(?P<unit>dollars?|USD)?\s*"
    r"(?P<per>/|per\s+|a\s+|each\s+)?\s*(?P<night>nightly|night)\b",
    re.I,
)


def _nightly_budget(text: str) -> float | None:
    """A price per night. "$150 a night", "150/night" and "under 150 per night" are prices; "a 2 night stay" is a length."""
    for match in _NIGHTLY_RATE.finditer(text):
        if match.group("cur") or match.group("unit") or match.group("per") or match.group("night").lower() == "nightly":
            return float(match.group("amount"))
    return None


def _minimum_rating(text: str) -> float | None:
    match = re.search(
        r"\b(?:rating|rated|at least|minimum|min\.?)\s*(?:of\s*)?(\d(?:\.\d)?)\s*"
        r"(?:\+|stars?)?(?![\d.])|\b(\d(?:\.\d)?)\s*\+\s*stars?\b",
        text,
        re.I,
    )
    value = next((part for part in match.groups() if part is not None), None) if match else None
    return float(value) if value else None


def parse_rules(text: str) -> ParsedRequest:
    warnings: list[str] = []
    city = _city(text)
    guests, guest_warning = _guests(text)
    check_in, check_out, date_warning, date_requested = _date_range(text)
    if not city:
        warnings.append(_NO_CITY)
    if guest_warning:
        warnings.append(guest_warning)
    elif guests is None:
        warnings.append("Please include the number of guests.")
    if date_warning:
        warnings.append(date_warning)
    elif note := _assumed_year_note(text, check_in):
        warnings.append(note)
    budget = _nightly_budget(text)
    if budget is None and _UNSPECIFIED_PRICE.search(text) and not re.search(r"\btotal\b", text, re.I):
        warnings.append(_NO_NIGHTLY)

    nights = (check_out - check_in).days if check_in and check_out else None
    if nights is None:
        stay = re.search(rf"\b({_NUMBER})[\s-]+nights?\b", text, re.I)
        nights = _number(stay.group(1)) if stay else None
        if nights is not None and not 1 <= nights <= 30:
            warnings.append("The requested stay must be between 1 and 30 nights.")
            nights = None

    lower = text.lower()
    amenities = [name for name, phrases in _AMENITIES.items() if _amenity_requested(text, phrases)]
    property_type = next((name for name, phrase in _PROPERTY_TYPES.items() if re.search(rf"\b{phrase}\b", lower)), None)
    preferences = [value for value in _PREFERENCES if value in lower]
    requirements = Requirements(
        city=city,
        check_in=check_in,
        check_out=check_out,
        nights=nights,
        guests=guests,
        max_price_per_night=budget,
        min_rating=_minimum_rating(text),
        required_amenities=amenities,
        property_types=[property_type] if property_type else [],
        soft_preferences=preferences,
    )
    return ParsedRequest(
        requirements=requirements,
        warnings=warnings,
        parser={"method": "rules", "model": "deterministic-rules", "version": "1"},
        search_blocked=date_requested and date_warning is not None,
    )


class OllamaParser:
    def __init__(self, base_url: str, model: str, *, timeout: float = 8.0, client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self.model = model

    def parse(self, text: str) -> Requirements:
        try:
            response = self.client.post(
                "/api/generate",
                json={
                    "model": self.model,
                    "prompt": (
                        "Extract only facts explicitly stated in this travel request. Use null for unknown scalar "
                        "values and empty arrays for unknown lists. Do not infer city, dates, guest count, budget, "
                        "rating, amenities, property type, or preferences.\n"
                        f"Request: {text}"
                    ),
                    "stream": False,
                    # qwen3 otherwise writes hidden reasoning first and only the JSON is used: measured on a 16-vCPU
                    # node, 885 tokens and 87.8 s with it, 91 tokens and 9.9 s without (same request)
                    "think": False,
                    "format": Requirements.model_json_schema(),
                    "options": {"temperature": 0},
                },
            )
            response.raise_for_status()
            raw = response.json()["response"]
            return Requirements.model_validate_json(raw)
        except (httpx.HTTPError, ValueError, KeyError, TypeError, ValidationError) as exc:
            raise ParserUnavailable(f"Ollama parser failed: {type(exc).__name__}") from exc


def parse_request(text: str, llm: OllamaParser | None = None) -> ParsedRequest:
    rules = parse_rules(text)
    if llm is None:
        return rules
    try:
        extracted = llm.parse(text)
    except ParserUnavailable:
        return ParsedRequest(
            rules.requirements,
            [*rules.warnings, "AI parsing was unavailable; deterministic rules were used."],
            rules.parser,
            rules.search_blocked,
        )

    lower = text.casefold()
    grounded_city = extracted.city if extracted.city and extracted.city.casefold() in lower else None
    grounded_amenities = []
    for item in extracted.required_amenities:
        canonical = next((name for name in _AMENITIES if name.casefold() == item.casefold()), None)
        if canonical and _amenity_requested(text, _AMENITIES[canonical]):
            grounded_amenities.append(canonical)
    # Preferences are a fixed list (the rules know the same six). Free text from the model is not accepted: with the real
    # qwen3:8b it filled this field with amenities, the city, the guest count and the budget, all "present in the text".
    wanted = {item.casefold() for item in extracted.soft_preferences}
    grounded_preferences = [item for item in _PREFERENCES if item in wanted and item in lower]
    grounded_property_types = [
        item.upper()
        for item in extracted.property_types
        if item.upper() in _PROPERTY_TYPES and _PROPERTY_TYPES[item.upper()] in lower
    ]
    scalar_fields = {}
    if (
        rules.requirements.max_price_per_night is None
        and extracted.max_price_per_night is not None
        and _nightly_currency_amount_is_stated(text, extracted.max_price_per_night)
    ):
        scalar_fields["max_price_per_night"] = extracted.max_price_per_night
    if (
        rules.requirements.min_rating is None
        and extracted.min_rating is not None
        and _number_is_stated_near(text, extracted.min_rating, r"\b(?:stars?|rating|rated|score)\b", window=10)
    ):
        scalar_fields["min_rating"] = extracted.min_rating
    warnings = rules.warnings
    search_blocked = rules.search_blocked
    date_fields = {}
    extracted_dates = extracted.check_in is not None and extracted.check_out is not None
    unsupported_date_warning = "Please provide check-in and check-out dates in a supported explicit format."
    if (
        search_blocked
        and unsupported_date_warning in warnings
        and extracted_dates
        and extracted.check_in is not None
        and extracted.check_out is not None
        and _grounded_date_pair(text, extracted.check_in, extracted.check_out)
    ):
        check_in, check_out, date_warning, _ = _validate_dates(extracted.check_in, extracted.check_out)
        if date_warning is None and check_in is not None and check_out is not None:
            date_fields = {
                "check_in": check_in,
                "check_out": check_out,
                "nights": (check_out - check_in).days,
            }
            warnings = [warning for warning in warnings if warning != unsupported_date_warning]
            search_blocked = False
    if "max_price_per_night" in scalar_fields:
        warnings = [warning for warning in warnings if warning != _NO_NIGHTLY]
    # A city the model found (and the text states) answers the rules' "please include a city"; do not leave both on screen.
    if rules.requirements.city is None and grounded_city:
        warnings = [warning for warning in warnings if warning != _NO_CITY]
    requirements = rules.requirements.model_copy(update={
        **scalar_fields,
        **date_fields,
        "city": rules.requirements.city or grounded_city,
        "required_amenities": list(dict.fromkeys([*rules.requirements.required_amenities, *grounded_amenities])),
        "soft_preferences": list(dict.fromkeys([*rules.requirements.soft_preferences, *grounded_preferences])),
        "property_types": rules.requirements.property_types or grounded_property_types,
    })
    return ParsedRequest(
        requirements,
        warnings,
        {"method": "llm", "model": llm.model, "version": "1"},
        search_blocked,
    )
