"""Part 1 — Tool unit tests.
Run: python backend/tests/test_tools.py  (from astroagent/ root)
"""
from __future__ import annotations

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from astroagent.tools import (
    compute_birth_chart,
    geocode_place,
    get_daily_transits,
    knowledge_lookup,
    SIGNS,
)

_PASS = 0
_FAIL = 0
_FAILURES: list[dict] = []


def check(name: str, condition: bool, expected: str = "", received: str = "") -> None:
    global _PASS, _FAIL
    if condition:
        print(f"  PASS  {name}")
        _PASS += 1
    else:
        print(f"  FAIL  {name}")
        if expected:
            print(f"        expected : {expected}")
        if received:
            print(f"        received : {received}")
        _FAIL += 1
        _FAILURES.append({"name": name, "expected": expected, "received": received})


# ── geocode_place ────────────────────────────────────────────────────


def test_geocode_place() -> None:
    print("\n=== geocode_place ===")

    # Valid city
    r = geocode_place.invoke({"place": "Mumbai, India"})
    check("Mumbai no error key",       "error" not in r,       "no error",  str(r.get("error", "")))
    check("Mumbai has lat",            "lat" in r)
    check("Mumbai has lon",            "lon" in r)
    check("Mumbai has timezone",       "timezone" in r)
    check("Mumbai has display_name",   "display_name" in r)
    if "lat" in r:
        check("Mumbai lat is float",   isinstance(r["lat"], float), "float", type(r["lat"]).__name__)

    # Valid city with country
    r2 = geocode_place.invoke({"place": "Paris, France"})
    check("Paris no error",            "error" not in r2)
    check("Paris has lat",             "lat" in r2)
    check("Paris has lon",             "lon" in r2)
    check("Paris has timezone",        "timezone" in r2)
    check("Paris has display_name",    "display_name" in r2)

    # Ambiguous short name
    r3 = geocode_place.invoke({"place": "London"})
    check("London returns a result",   "lat" in r3 and "error" not in r3,
          "lat in result", str(r3))

    # Gibberish
    r4 = geocode_place.invoke({"place": "xyznotaplace123"})
    check("Gibberish returns error",   "error" in r4, "error key", str(r4))
    check("Gibberish no crash",        True)

    # Empty string
    r5 = geocode_place.invoke({"place": ""})
    check("Empty string returns error", "error" in r5, "error key", str(r5))
    check("Empty string no crash",      True)


# ── compute_birth_chart ──────────────────────────────────────────────


def test_compute_birth_chart() -> None:
    print("\n=== compute_birth_chart ===")

    # Valid input
    r = compute_birth_chart.invoke({
        "date": "1990-06-15", "time": "14:30",
        "lat": 19.076, "lon": 72.877, "tz": "Asia/Kolkata",
    })
    check("Valid chart no error", "error" not in r, "no error", str(r.get("error", "")))

    if "error" not in r:
        planets = r.get("planets", {})
        for name in ["Sun", "Moon", "Mercury", "Venus", "Mars",
                     "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]:
            check(f"Planets has {name}", name in planets)

        for name, data in planets.items():
            check(f"{name} longitude exists",       "longitude" in data)
            check(f"{name} sign exists",            "sign"      in data)
            check(f"{name} degree exists",          "degree"    in data)
            check(f"{name} house exists",           "house"     in data)
            if "longitude" in data:
                check(f"{name} longitude 0-360",
                      0 <= data["longitude"] < 360,
                      "0-360", str(data["longitude"]))
            if "sign" in data:
                check(f"{name} sign valid",
                      data["sign"] in SIGNS, "zodiac sign", data["sign"])
            if "degree" in data:
                check(f"{name} degree 0-30",
                      0 <= data["degree"] < 30,
                      "0-30", str(data["degree"]))
            if "house" in data:
                check(f"{name} house 1-12",
                      1 <= data["house"] <= 12,
                      "1-12", str(data["house"]))

        houses = r.get("houses", {})
        check("Has houses dict",  "houses" in r)
        for i in range(1, 13):
            check(f"Houses has key '{i}'", str(i) in houses,
                  str(i), str(list(houses.keys())[:5]))

        check("Has ascendant",  "ascendant" in r)
        check("Has midheaven",  "midheaven" in r)
        asc = r.get("ascendant", {})
        check("Ascendant is dict", isinstance(asc, dict))

        # Sun in Gemini for June 15, 1990
        sun_sign = planets.get("Sun", {}).get("sign", "")
        check("Sun is Gemini (Jun 15 1990)", sun_sign == "Gemini", "Gemini", sun_sign)

    # Default time "00:00"
    r2 = compute_birth_chart.invoke({
        "date": "1990-06-15", "time": "00:00",
        "lat": 19.076, "lon": 72.877, "tz": "Asia/Kolkata",
    })
    check("Default 00:00 time no crash", "error" not in r2, "no error", str(r2.get("error", "")))

    # Historical date
    r3 = compute_birth_chart.invoke({
        "date": "1955-03-21", "time": "08:00",
        "lat": 28.6, "lon": 77.2, "tz": "Asia/Kolkata",
    })
    check("Historical date valid chart",
          "planets" in r3 and "error" not in r3, "planets", str(r3.get("error", "")))

    # Invalid date (Feb 30)
    raised = False
    error_in_result = False
    try:
        r4 = compute_birth_chart.invoke({
            "date": "2024-02-30", "time": "12:00",
            "lat": 19.076, "lon": 72.877, "tz": "Asia/Kolkata",
        })
        error_in_result = "error" in r4
    except (ValueError, Exception):
        raised = True
    check("Invalid date raises or returns error", raised or error_in_result,
          "ValueError or {error}", "neither")

    # Future date (ephemeris supports it)
    r5 = compute_birth_chart.invoke({
        "date": "2099-01-01", "time": "12:00",
        "lat": 19.076, "lon": 72.877, "tz": "UTC",
    })
    check("Future date valid chart",
          "planets" in r5 and "error" not in r5, "planets", str(r5.get("error", "")))

    # Coordinates 0,0
    r6 = compute_birth_chart.invoke({
        "date": "2000-01-01", "time": "12:00",
        "lat": 0.0, "lon": 0.0, "tz": "UTC",
    })
    check("0,0 coordinates no crash", "error" not in r6, "no error", str(r6.get("error", "")))


# ── get_daily_transits ───────────────────────────────────────────────


def test_get_daily_transits() -> None:
    print("\n=== get_daily_transits ===")

    natal = compute_birth_chart.invoke({
        "date": "1990-06-15", "time": "14:30",
        "lat": 19.076, "lon": 72.877, "tz": "Asia/Kolkata",
    })
    check("Natal chart setup OK", "planets" in natal)

    r = get_daily_transits.invoke({"date": "2024-06-15", "natal_chart": natal})

    check("Transits no error",        "error"    not in r, "no error", str(r.get("error", "")))
    check("Transits has transits key", "transits" in r)
    check("Transits has aspects key",  "aspects"  in r)

    if "transits" in r:
        transits = r["transits"]
        check("Transits has >= 5 planets", len(transits) >= 5, ">=5", str(len(transits)))
        for planet, data in transits.items():
            check(f"Transit {planet} has longitude", "longitude" in data)
            check(f"Transit {planet} has sign",      "sign"      in data)
            check(f"Transit {planet} has degree",    "degree"    in data)

    if "aspects" in r:
        aspects = r["aspects"]
        check("Aspects is list", isinstance(aspects, list), "list", type(aspects).__name__)
        for asp in aspects:
            check("Aspect transit_planet", "transit_planet" in asp)
            check("Aspect natal_planet",   "natal_planet"   in asp)
            check("Aspect aspect_type",    "aspect_type"    in asp)
            check("Aspect orb",            "orb"            in asp)


# ── knowledge_lookup ─────────────────────────────────────────────────


def test_knowledge_lookup() -> None:
    print("\n=== knowledge_lookup ===")

    r = knowledge_lookup.invoke({"query": "what does Mercury retrograde mean"})
    check("Mercury retrograde has results", "results" in r, "results key", str(r.keys()))
    if "results" in r:
        check("Mercury retrograde 3 results", len(r["results"]) == 3, "3", str(len(r["results"])))
        for item in r["results"]:
            check("Result non-empty string", bool(item), "non-empty", repr(item))

    r2 = knowledge_lookup.invoke({"query": "12th house meaning"})
    check("12th house has results", "results" in r2)
    if "results" in r2:
        check("12th house 3 results", len(r2["results"]) == 3, "3", str(len(r2["results"])))
        for item in r2["results"]:
            check("12th house result non-empty", bool(item))

    r3 = knowledge_lookup.invoke({"query": "utter nonsense xyz123"})
    check("Nonsense 3 nearest results",
          "results" in r3 and len(r3["results"]) == 3, "3 results", str(r3))
    check("Nonsense no crash", True)

    try:
        r4 = knowledge_lookup.invoke({"query": ""})
        check("Empty query has results",   "results" in r4)
        check("Empty query no crash",      True)
    except Exception as exc:
        check("Empty query no crash", False, "no crash", str(exc))


# ── runner ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    test_geocode_place()
    test_compute_birth_chart()
    test_get_daily_transits()
    test_knowledge_lookup()

    total = _PASS + _FAIL
    print(f"\n{'='*50}")
    print(f"Part 1 Summary: {_PASS}/{total} tests passed")
    if _FAILURES:
        print("\nFailed tests:")
        for f in _FAILURES:
            print(f"  FAIL {f['name']}")
            if f["expected"]:
                print(f"      expected: {f['expected']}")
            if f["received"]:
                print(f"      received: {f['received']}")
    print(f"{'='*50}")
