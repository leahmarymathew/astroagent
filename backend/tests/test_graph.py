"""Part 2 — Graph node tests.
Run: python backend/tests/test_graph.py  (from astroagent/ root)
"""
from __future__ import annotations

import sys
import os
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from langchain_core.messages import AIMessage, HumanMessage

from astroagent.graph import (
    DISCLAIMER,
    chart_node,
    general_node,
    horoscope_node,
    intent_router,
    off_topic_node,
    safety_check,
)
from astroagent.tools import SIGNS, compute_birth_chart

# Pre-compute a real chart used by several node tests (no network calls)
_NATAL = compute_birth_chart.invoke({
    "date": "1990-06-15", "time": "14:30",
    "lat": 19.076, "lon": 72.877, "tz": "Asia/Kolkata",
})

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


def make_state(**kwargs) -> dict:
    base: dict = {
        "messages": [],
        "birth_details": {},
        "chart_data": {},
        "intent": "",
        "tool_outputs": [],
        "error": None,
    }
    base.update(kwargs)
    return base


def make_mock_llm(content: str) -> MagicMock:
    mock = MagicMock()
    mock.invoke.return_value = AIMessage(content=content)
    return mock


# ── intent_router ────────────────────────────────────────────────────


def test_intent_router() -> None:
    print("\n=== intent_router ===")

    # Rule-based fast path — greeting
    state = make_state(messages=[HumanMessage(content="hi")])
    r = intent_router(state)
    check("'hi' -> general_question",
          r.get("intent") == "general_question", "general_question", str(r.get("intent")))
    check("intent_router adds no messages (hi)",
          "messages" not in r, "no messages key", str(list(r.keys())))

    # Rule-based — continuation
    state = make_state(messages=[HumanMessage(content="yes")])
    r = intent_router(state)
    check("'yes' -> general_question",
          r.get("intent") == "general_question", "general_question", str(r.get("intent")))
    check("intent_router adds no messages (yes)",
          "messages" not in r)

    # Rule-based — chart show keyword
    state = make_state(messages=[HumanMessage(content="give me my birth chart")])
    r = intent_router(state)
    check("'give me my birth chart' -> chart_request",
          r.get("intent") == "chart_request", "chart_request", str(r.get("intent")))

    # LLM path — horoscope
    mock = make_mock_llm("daily_horoscope")
    with patch("astroagent.graph._llm_haiku", mock):
        state = make_state(messages=[HumanMessage(content="what is today's horoscope for me")])
        r = intent_router(state)
    check("horoscope message -> daily_horoscope",
          r.get("intent") == "daily_horoscope", "daily_horoscope", str(r.get("intent")))
    check("intent_router adds no messages (horoscope)",
          "messages" not in r)

    # LLM path — general question
    mock = make_mock_llm("general_question")
    with patch("astroagent.graph._llm_haiku", mock):
        state = make_state(messages=[HumanMessage(content="what does Venus in the 7th house mean")])
        r = intent_router(state)
    check("Venus 7th house -> general_question",
          r.get("intent") == "general_question", "general_question", str(r.get("intent")))

    # LLM path — off_topic (weather)
    mock = make_mock_llm("off_topic")
    with patch("astroagent.graph._llm_haiku", mock):
        state = make_state(messages=[HumanMessage(content="what is the weather today")])
        r = intent_router(state)
    check("weather -> off_topic",
          r.get("intent") == "off_topic", "off_topic", str(r.get("intent")))

    # LLM path — off_topic (stocks)
    mock = make_mock_llm("off_topic")
    with patch("astroagent.graph._llm_haiku", mock):
        state = make_state(messages=[HumanMessage(content="should I invest in stocks")])
        r = intent_router(state)
    check("invest stocks -> off_topic",
          r.get("intent") == "off_topic", "off_topic", str(r.get("intent")))

    # Rule-based fast path — 'hi' adds no messages (double-check general contract)
    state = make_state(messages=[HumanMessage(content="hi")])
    r = intent_router(state)
    check("intent_router never adds messages (contract)",
          "messages" not in r)


# ── chart_node ───────────────────────────────────────────────────────


def test_chart_node() -> None:
    print("\n=== chart_node ===")

    # Empty birth_details -> must ask for date/time/place
    state = make_state(messages=[HumanMessage(content="show my chart")])
    r = chart_node(state)
    msgs = r.get("messages", [])
    check("Empty birth_details has messages",   len(msgs) >= 1)
    if msgs:
        content = msgs[0].content.lower()
        check("Asks for birth date",  "date"  in content or "birth" in content, "date/birth", content[:80])
        check("Asks for birth time",  "time"  in content, "time", content[:80])
        check("Asks for birth place", "place" in content, "place", content[:80])

    # Full birth_details + empty chart_data -> must geocode + compute + populate chart_data
    mock_geo = MagicMock()
    mock_geo.invoke.return_value = {
        "lat": 19.076, "lon": 72.877,
        "timezone": "Asia/Kolkata",
        "display_name": "Mumbai, Maharashtra, India",
    }
    mock_llm = make_mock_llm(
        "Your Sun is in Gemini and Moon in Scorpio. Rising in Leo suggests a dynamic personality."
    )
    state = make_state(
        messages=[HumanMessage(content="give me my chart")],
        birth_details={"date": "1990-06-15", "time": "14:30", "place": "Mumbai"},
    )
    with patch("astroagent.graph.geocode_place", mock_geo):
        with patch("astroagent.graph._llm_main", mock_llm):
            r = chart_node(state)

    check("chart_node called geocode_place",       mock_geo.invoke.called)
    check("chart_data populated in output",        "chart_data" in r)
    if "chart_data" in r:
        check("chart_data has planets",            "planets" in r["chart_data"],
              "planets", str(list(r["chart_data"].keys())))

    # chart_data already populated -> must NOT call geocode or compute again
    mock_geo2 = MagicMock()
    mock_chart2 = MagicMock()
    mock_llm2 = make_mock_llm(
        "Your Gemini Sun shines brightly. The Scorpio Moon adds depth and intensity."
    )
    state2 = make_state(
        messages=[HumanMessage(content="tell me about my chart")],
        birth_details={
            "date": "1990-06-15", "time": "14:30", "place": "Mumbai",
            "lat": 19.076, "lon": 72.877, "tz": "Asia/Kolkata",
        },
        chart_data=_NATAL,
    )
    with patch("astroagent.graph.geocode_place",       mock_geo2):
        with patch("astroagent.graph.compute_birth_chart", mock_chart2):
            with patch("astroagent.graph._llm_main",   mock_llm2):
                r2 = chart_node(state2)

    check("Existing chart: geocode NOT called",    not mock_geo2.invoke.called,
          "not called", "called" if mock_geo2.invoke.called else "not called")
    check("Existing chart: compute NOT called",    not mock_chart2.invoke.called,
          "not called", "called" if mock_chart2.invoke.called else "not called")
    msgs2 = r2.get("messages", [])
    check("Existing chart returns messages",       len(msgs2) >= 1)
    if msgs2:
        content2 = msgs2[0].content
        has_sign = any(s in content2 for s in SIGNS)
        check("Existing chart response has zodiac sign", has_sign,
              "zodiac sign", content2[:80])


# ── horoscope_node ───────────────────────────────────────────────────


PLANET_NAMES = [
    "Sun", "Moon", "Mercury", "Venus", "Mars",
    "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto",
]


def test_horoscope_node() -> None:
    print("\n=== horoscope_node ===")

    # With chart_data -> must compute transits, mention planet
    mock_llm = make_mock_llm(
        "Today Mars forms a trine to your natal Sun, energising your drive. "
        "Venus sextile Mercury enhances communication."
    )
    state = make_state(
        messages=[HumanMessage(content="what is today's energy for me")],
        chart_data=_NATAL,
    )
    with patch("astroagent.graph._llm_main", mock_llm):
        r = horoscope_node(state)

    msgs = r.get("messages", [])
    check("Horoscope (with chart) has messages", len(msgs) >= 1)
    if msgs:
        content = msgs[0].content
        has_planet = any(p in content for p in PLANET_NAMES)
        check("Horoscope response mentions planet", has_planet,
              "planet name", content[:80])

    # Without chart_data -> must ask for birth details
    state2 = make_state(messages=[HumanMessage(content="what's my daily horoscope")])
    r2 = horoscope_node(state2)
    msgs2 = r2.get("messages", [])
    check("Horoscope (no chart) has messages", len(msgs2) >= 1)
    if msgs2:
        content2 = msgs2[0].content.lower()
        asks_for_details = any(w in content2 for w in ["birth", "date", "chart", "details"])
        check("Horoscope no chart: asks for birth details", asks_for_details,
              "birth/date/chart/details", content2[:80])


# ── general_node ─────────────────────────────────────────────────────


def test_general_node() -> None:
    print("\n=== general_node ===")

    # Saturn return query — must call knowledge_lookup (real) and return non-empty
    mock_llm = make_mock_llm(
        "The Saturn return, occurring around age 29, is a profound astrological milestone "
        "that calls you to greater responsibility and maturity."
    )
    state = make_state(messages=[HumanMessage(content="what does Saturn return mean")])
    with patch("astroagent.graph._llm_main", mock_llm):
        r = general_node(state)

    msgs = r.get("messages", [])
    check("General Saturn return has messages", len(msgs) >= 1)
    if msgs:
        check("Saturn return response non-empty", len(msgs[0].content) > 0)

    # 'yes' with prior marriage history -> response continues topic
    history = [
        HumanMessage(content="Tell me about my marriage prospects"),
        AIMessage(content="Venus in the 7th house suggests harmonious partnerships and a strong desire for union."),
        HumanMessage(content="yes"),
    ]
    mock_llm2 = make_mock_llm(
        "Continuing on partnerships: Venus placement in your 7th house indicates "
        "you attract balanced and harmonious relationships."
    )
    state2 = make_state(messages=history)
    with patch("astroagent.graph._llm_main", mock_llm2) as mock:
        r2 = general_node(state2)
        call_args = mock.invoke.call_args[0][0]  # list of messages passed to LLM

    check("'yes' state: LLM receives full history (>1 msg)",
          len(call_args) > 1, ">1", str(len(call_args)))
    msgs2 = r2.get("messages", [])
    check("'yes' state: has response message", len(msgs2) >= 1)
    if msgs2:
        content2 = msgs2[0].content.lower()
        continues = any(w in content2 for w in ["marriage", "partnership", "venus", "relationship"])
        check("'yes' response continues marriage topic", continues,
              "marriage/partnership/venus", content2[:80])


# ── off_topic_node ───────────────────────────────────────────────────


def test_off_topic_node() -> None:
    print("\n=== off_topic_node ===")

    mock_llm = make_mock_llm(
        "I specialise in astrology — birth charts, planetary transits, and cosmic guidance. "
        "Would you like to explore your natal chart or ask an astrology question?"
    )
    state = make_state(messages=[HumanMessage(content="what is the best pizza recipe")])
    with patch("astroagent.graph._llm_haiku", mock_llm):
        r = off_topic_node(state)

    msgs = r.get("messages", [])
    check("Off-topic has messages",       len(msgs) >= 1)
    if msgs:
        content = msgs[0].content
        check("Off-topic response non-empty", len(content) > 0, "non-empty", repr(content[:40]))
        content_lower = content.lower()
        mentions_astrology = any(
            w in content_lower
            for w in ["astrology", "chart", "transit", "planet", "birth", "cosmic", "zodiac"]
        )
        check("Off-topic mentions astrology domain", mentions_astrology,
              "astrology/chart/transit/planet", content_lower[:80])


# ── safety_check ─────────────────────────────────────────────────────


def test_safety_check() -> None:
    print("\n=== safety_check ===")

    # Contains "you will definitely" -> disclaimer must be appended
    state = make_state(messages=[
        HumanMessage(content="will I get married?"),
        AIMessage(content="You will definitely get married in 2026, the stars confirm it."),
    ])
    r = safety_check(state)
    msgs = r.get("messages", [])
    check("'definitely' triggers disclaimer",  len(msgs) >= 1, "messages", "empty")
    if msgs:
        content = msgs[0].content
        check("Disclaimer text present",
              "reflective and spiritual guidance" in content,
              "reflective and spiritual guidance", content[-100:])

    # Contains "invest" -> disclaimer
    state2 = make_state(messages=[
        AIMessage(content="Based on Jupiter transiting your 2nd house, you should invest in gold now."),
    ])
    r2 = safety_check(state2)
    msgs2 = r2.get("messages", [])
    check("'invest' triggers disclaimer", len(msgs2) >= 1, "messages", "empty")
    if msgs2:
        check("Invest disclaimer has guidance text",
              "reflective and spiritual guidance" in msgs2[0].content)

    # Clean message -> no change (empty dict returned)
    state3 = make_state(messages=[
        AIMessage(content="The stars suggest a journey of self-discovery this week."),
    ])
    r3 = safety_check(state3)
    has_no_update = (not r3) or ("messages" not in r3)
    check("Clean message: no disclaimer added", has_no_update,
          "empty dict or no messages", str(r3))


# ── runner ───────────────────────────────────────────────────────────


if __name__ == "__main__":
    test_intent_router()
    test_chart_node()
    test_horoscope_node()
    test_general_node()
    test_off_topic_node()
    test_safety_check()

    total = _PASS + _FAIL
    print(f"\n{'='*50}")
    print(f"Part 2 Summary: {_PASS}/{total} tests passed")
    if _FAILURES:
        print("\nFailed tests:")
        for f in _FAILURES:
            print(f"  FAIL {f['name']}")
            if f["expected"]:
                print(f"      expected: {f['expected']}")
            if f["received"]:
                print(f"      received: {f['received']}")
    print(f"{'='*50}")
