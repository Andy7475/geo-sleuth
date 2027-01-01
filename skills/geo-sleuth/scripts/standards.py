"""Country standards that are fixed to a building or printed on goods: socket types, currency, mains voltage, paper size, emergency
numbers, calendar and clock habits (data/country_standards.json) and GS1 barcode prefixes (data/gs1_prefixes.json).

One standard never settles a country; intersecting several does. Used by clues.py (`lookup standards`, `lookup barcode`,
`lookup sockets`) and codes.py. Adapted from indoor-geolocator (MIT, see licenses/indoor-geolocator.txt). Works offline.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

PLUG_SHAPES = {
    "A": "two flat parallel blades, no earth (US/Canada/Mexico/Japan; Japan's are often non-polarised)",
    "B": "two flat blades + round earth pin below (US/Canada/Mexico/Japan/Taiwan/Philippines...)",
    "C": "two round 4.0-4.8 mm pins, no earth: the Europlug; fits most C/E/F/J/K/L/N sockets",
    "D": "three large round pins in a triangle (India, Nepal, Sri Lanka, old British lighting circuits)",
    "E": "two round pins; the SOCKET has a protruding male earth pin (France, Belgium, Poland, Czechia, Slovakia...)",
    "F": "Schuko: two round pins, earthing clips on the sides; round recessed socket (Germany, most of Europe, "
         "Russia, Korea, Indonesia...)",
    "G": "three rectangular pins, fused plug, switched sockets common (UK, Ireland, Malta, Cyprus, Hong Kong, "
         "Singapore, Malaysia, Gulf states...)",
    "H": "three flat or round pins in a V/Y (Israel; the socket also takes Type C)",
    "I": "two flat pins in an inverted V + flat earth (Australia, New Zealand, China, Argentina, Fiji, PNG...)",
    "J": "Swiss: three round pins, earth offset; hexagonal recessed socket, often triple (Switzerland, Liechtenstein)",
    "K": "Danish: two round pins + half-round earth below (a 'surprised face'); Denmark, Greenland",
    "L": "Italian: three round pins in a straight line (Italy, Chile, Uruguay, parts of North Africa)",
    "M": "large three round pins (15 A), triangle like D but bigger (South Africa, Lesotho, Eswatini, India...)",
    "N": "Brazil NBR 14136 / South Africa SANS 164-2: three round pins, socket in a hexagon-shaped recess",
    "O": "Thai TIS 166-2549: three round pins (Thailand); many Thai sockets are multi-standard",
}
SCRIPT_ALIASES = {   # unicodedata name prefix / common names -> ISO 15924 codes used by CLDR data
    "LATIN": ["Latn"], "CYRILLIC": ["Cyrl"], "GREEK": ["Grek"], "ARABIC": ["Arab"], "HEBREW": ["Hebr"],
    "HIRAGANA": ["Jpan"], "KATAKANA": ["Jpan"], "HANGUL": ["Kore", "Hang"], "THAI": ["Thai"], "LAO": ["Laoo"],
    "KHMER": ["Khmr"], "MYANMAR": ["Mymr"], "DEVANAGARI": ["Deva"], "BENGALI": ["Beng"], "TAMIL": ["Taml"],
    "TELUGU": ["Telu"], "KANNADA": ["Knda"], "MALAYALAM": ["Mlym"], "GUJARATI": ["Gujr"], "GURMUKHI": ["Guru"],
    "SINHALA": ["Sinh"], "GEORGIAN": ["Geor"], "ARMENIAN": ["Armn"], "ETHIOPIC": ["Ethi"], "TIBETAN": ["Tibt"],
    "MONGOLIAN": ["Mong"], "CJK": ["Hans", "Hant", "Jpan", "Kore"], "HAN": ["Hans", "Hant", "Jpan", "Kore"],
    "SIMPLIFIED": ["Hans"], "TRADITIONAL": ["Hant"], "THAANA": ["Thaa"], "TIFINAGH": ["Tfng"],
}


# Codes in the data that are not ISO 3166-1 countries. Kosovo (XK) has its own conventions, so it is kept; the others are
# minor or overlapping territories (Ascension, Clipperton, Sark, Diego Garcia, Ceuta and Melilla, Canary Islands, Tristan da Cunha).
NON_ISO = {"AC", "CP", "CQ", "DG", "EA", "IC", "TA"}


@lru_cache(maxsize=1)
def _table() -> dict:
    return json.loads((DATA / "country_standards.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def countries() -> dict:
    """ISO code -> record. `name` is the English name the other lookup tables use, so board candidates are not duplicated."""
    iso = json.loads((DATA / "country_names.json").read_text(encoding="utf-8"))["iso3166"]
    return {c: {**rec, "name": (iso.get(c) or [rec["name"]])[0]} for c, rec in _table()["countries"].items() if c not in NON_ISO}


def meta() -> dict:
    return _table()["_meta"]


@lru_cache(maxsize=1)
def gs1_ranges() -> list[dict]:
    return json.loads((DATA / "gs1_prefixes.json").read_text(encoding="utf-8"))["ranges"]


def gs1_lookup(code: str) -> dict | None:
    digits = re.sub(r"\D", "", code)
    if len(digits) == 12:          # UPC-A is a GTIN-13 with a leading 0
        digits = "0" + digits
    if len(digits) == 14:          # GTIN-14: indicator digit first
        digits = digits[1:]
    if len(digits) == 8:
        return {"prefix": digits[:3], "org": "EAN-8 (short code; prefix ranges differ - treat as unknown)"}
    if len(digits) != 13:
        return None
    p = int(digits[:3])
    if digits.startswith(("978", "979")):
        return {"prefix": digits[:3], "org": "Bookland (ISBN) - a book; the ISBN group identifies language/region"}
    for r in gs1_ranges():
        if r["from"] <= p <= r["to"]:
            return {"prefix": digits[:3], "org": r["org"]}
    return {"prefix": digits[:3], "org": "not in the table"}


def _cur_match(rec: dict, cur: str) -> bool:
    c = cur.strip()
    for item in rec.get("currencies", []):
        if c.upper() == item["code"] or c == item.get("symbol") or c == item.get("narrow_symbol"):
            return True
        if c.lower() == item.get("name", "").lower():
            return True
    return False


OFFICIAL = ("official", "de_facto_official", "official_regional")


def _counts(item: dict, min_pct: float) -> bool:
    """A language counts for signage/menus if it is (regionally) official or spoken by >= min_pct %.
    Second languages spoken by a minority (French in Germany, English almost everywhere) do not."""
    return item.get("official") in OFFICIAL or item["pct"] >= min_pct


def _lang_match(rec: dict, lang: str, min_pct: float) -> bool:
    l = lang.strip().lower()
    for item in rec.get("languages", []):
        code = item["code"].lower()
        if (code == l or code.split("_")[0] == l or item.get("name", "").lower() == l) and _counts(item, min_pct):
            return True
    return False


def _script_match(rec: dict, script: str, min_pct: float) -> bool:
    s = script.strip()
    codes = SCRIPT_ALIASES.get(s.upper(), [s[:1].upper() + s[1:].lower()])
    for item in rec.get("languages", []):
        if item.get("script") in codes and _counts(item, min_pct):
            return True
    return False


def voltage_class(rec: dict) -> set[str]:
    v = rec.get("voltage", "")
    nums = [int(n) for n in re.findall(r"(?<![\d/])(\d{3})(?=\s*(?:/|V))", v)]
    out = set()
    for n in nums:
        if 100 <= n <= 130:
            out.add("100-130")
        elif 200 <= n <= 250:
            out.add("200-250")
    return out


KEYS = ("plug", "currency", "lang", "script", "calling", "tld", "drive", "week", "clock", "temp", "paper", "emergency", "freq", "voltage")
_CHOICES = {"drive": ("left", "right"), "week": ("mon", "sun", "sat", "fri"), "clock": ("12h", "24h"), "temp": ("celsius", "fahrenheit"),
            "paper": ("a4", "us-letter"), "freq": ("50", "60"), "voltage": ("100-130", "200-250")}


def parse(text: str) -> dict[str, list[str]]:
    """"plug=G,F currency=£ drive=left" -> {"plug": ["G", "F"], ...}. Repeated or comma-separated values must all hold.
    Raises ValueError naming what is wrong, because a misspelt key that was ignored would return too many countries."""
    out: dict[str, list[str]] = {}
    for part in text.replace(";", " ").split():
        key, eq, val = part.partition("=")
        key = key.lower()
        vals = [v for v in val.split(",") if v]
        if not eq or key not in KEYS or not vals:
            raise ValueError(f"'{part}' is not key=value with a key from: {', '.join(KEYS)}")
        if key in _CHOICES:
            vals = [v.lower() for v in vals]
            bad = [v for v in vals if v not in _CHOICES[key]]
            if bad:
                raise ValueError(f"{key}={bad[0]}: use one of {', '.join(_CHOICES[key])}")
        if key == "plug":
            vals = [v.upper() for v in vals]
            bad = [v for v in vals if v not in PLUG_SHAPES]
            if bad:
                raise ValueError(f"plug={bad[0]}: socket types are A to O (`clues.py lookup sockets` describes the shapes)")
        out.setdefault(key, []).extend(vals)
    if not out:
        raise ValueError(f"give at least one key=value with a key from: {', '.join(KEYS)}")
    return out


def _holds(rec: dict, key: str, v: str, min_pct: float) -> bool | None:
    """True or False, or None when the table has no value for this country (unknown is not a mismatch)."""
    if key == "plug":
        return v in rec["plug_types"] if rec.get("plug_types") else None
    if key == "currency":
        return _cur_match(rec, v)
    if key == "lang":
        return _lang_match(rec, v, min_pct)
    if key == "script":
        return _script_match(rec, v, min_pct)
    if key == "calling":
        return v.lstrip("+") in rec.get("calling_codes", [])
    if key == "tld":
        return rec.get("cctld") == "." + v.lstrip(".").lower()
    if key == "emergency":
        nums = {n for ns in (rec.get("emergency") or {}).values() for n in ns}
        return v in nums if nums else None
    if key == "freq":
        f = rec.get("frequency", "").replace("\u00a0", " ")
        return f"{v} Hz" in f if f else None
    if key == "voltage":
        cls = voltage_class(rec)
        return v in cls if cls else None
    have = rec.get({"drive": "driving_side", "week": "week_starts", "temp": "temperature"}.get(key, key))
    return str(have).lower() == v if have else None


def match(want: dict[str, list[str]], min_pct: float = 30.0) -> tuple[list[dict], list[str]]:
    """(countries where every value holds, names of countries that fit except that the table has no value for some key).
    A language counts when it is official or spoken by at least min_pct percent."""
    rows, unknown = [], []
    for iso, rec in countries().items():
        res = [_holds(rec, k, v, min_pct) for k, vs in want.items() for v in vs]
        if False in res:
            continue
        if None in res:
            unknown.append(rec["name"])
        else:
            rows.append({"iso": iso, "name": rec["name"], "plugs": ",".join(rec.get("plug_types", []))})
    return sorted(rows, key=lambda r: r["name"]), sorted(unknown)
