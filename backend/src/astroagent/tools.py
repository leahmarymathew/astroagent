from __future__ import annotations

from datetime import datetime
from typing import Any

import faiss
import numpy as np
import pytz
import swisseph as swe
from geopy.geocoders import Nominatim
from langchain_core.tools import tool
from sentence_transformers import SentenceTransformer
from timezonefinder import TimezoneFinder

SIGNS = [
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
    "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
]

PLANET_IDS: dict[str, int] = {
    "Sun": swe.SUN,
    "Moon": swe.MOON,
    "Mercury": swe.MERCURY,
    "Venus": swe.VENUS,
    "Mars": swe.MARS,
    "Jupiter": swe.JUPITER,
    "Saturn": swe.SATURN,
    "Uranus": swe.URANUS,
    "Neptune": swe.NEPTUNE,
    "Pluto": swe.PLUTO,
}

ASPECT_DEFS = [
    ("conjunction", 0.0, 8.0),
    ("opposition", 180.0, 8.0),
    ("trine", 120.0, 8.0),
    ("square", 90.0, 8.0),
    ("sextile", 60.0, 6.0),
]

_geolocator = Nominatim(user_agent="astroagent/1.0")
_tf = TimezoneFinder()

_KNOWLEDGE_CORPUS = [
    "The Sun sign represents your core identity, ego, and conscious self. It describes your fundamental nature and the qualities you express most naturally.",
    "The Moon sign governs your emotions, instincts, and subconscious patterns. It reflects how you process feelings and what you need to feel emotionally secure.",
    "The Rising sign (Ascendant) represents your outer personality and how others first perceive you. It acts as the mask you present to the world.",
    "Aries is ruled by Mars and represents courage and initiative. Taurus is ruled by Venus and represents stability, sensuality, and material values.",
    "Gemini is ruled by Mercury and represents curiosity and communication. Cancer is ruled by the Moon and represents nurturing, emotion, and home.",
    "Leo is ruled by the Sun and represents creativity and leadership. Virgo is ruled by Mercury and represents analysis, service, and precision.",
    "Libra is ruled by Venus and represents balance and partnership. Scorpio is ruled by Pluto and represents transformation, depth, and intensity.",
    "Sagittarius is ruled by Jupiter and represents philosophy and adventure. Capricorn is ruled by Saturn and represents ambition and discipline.",
    "Aquarius is ruled by Uranus and represents innovation and community. Pisces is ruled by Neptune and represents spirituality, empathy, and dreams.",
    "The First House rules the self and physical appearance. The Second House governs finances, possessions, and self-worth.",
    "The Third House rules communication and siblings. The Fourth House represents home, family, and emotional roots.",
    "The Fifth House rules creativity, romance, and pleasure. The Sixth House governs daily work, health habits, and service.",
    "The Seventh House rules partnerships and marriage. The Eighth House represents transformation, shared resources, and deep psychological change.",
    "The Ninth House rules higher education, philosophy, and long-distance travel. The Tenth House (Midheaven) governs career and public reputation.",
    "The Eleventh House rules friendships and social causes. The Twelfth House represents the hidden self, solitude, and the unconscious mind.",
    "A conjunction (0°) blends planetary energies powerfully and intensely. An opposition (180°) creates tension calling for balance between two life areas.",
    "A trine (120°) represents harmony, natural talent, and ease of flow between energies. A square (90°) creates dynamic tension that demands growth.",
    "A sextile (60°) represents cooperative opportunity that rewards effort. Aspects reveal the core relational themes of a natal chart.",
    "Saturn returns occur around ages 29, 58, and 87, marking major transitions and calls to greater responsibility and maturity.",
    "Mercury retrograde periods invite review and reflection rather than launching new initiatives. Jupiter transits bring expansion and opportunity.",
    "Venus transits activate themes of love, beauty, and values. Mars transits energize action, ambition, and sometimes conflict.",
    "The North Node points toward soul growth and life purpose. The South Node represents past-life patterns and innate comfort zones.",
]

_embed_model = SentenceTransformer("all-MiniLM-L6-v2")
_corpus_embeddings = _embed_model.encode(_KNOWLEDGE_CORPUS, normalize_embeddings=True).astype(np.float32)
_faiss_index = faiss.IndexFlatIP(_corpus_embeddings.shape[1])
_faiss_index.add(_corpus_embeddings)


def _longitude_to_sign(longitude: float) -> tuple[str, float]:
    idx = int(longitude / 30) % 12
    degree = longitude % 30
    return SIGNS[idx], round(degree, 4)


def _get_julian_day(date: str, time: str, tz: str) -> float:
    tz_obj = pytz.timezone(tz)
    dt_naive = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
    dt_local = tz_obj.localize(dt_naive)
    dt_utc = dt_local.astimezone(pytz.utc)
    hour_decimal = dt_utc.hour + dt_utc.minute / 60.0 + dt_utc.second / 3600.0
    return swe.julday(dt_utc.year, dt_utc.month, dt_utc.day, hour_decimal)


def _angular_diff(a: float, b: float) -> float:
    diff = abs(a - b) % 360
    return diff if diff <= 180 else 360 - diff


def _find_house(longitude: float, cusps: tuple) -> int:
    """Return house number (1-12) for a given ecliptic longitude.

    Supports both 0-indexed cusps (len 12, pyswisseph >=2.10) and
    1-indexed cusps (len 13, older pyswisseph).
    """
    offset = 0 if len(cusps) == 12 else 1
    for i in range(12):
        start = cusps[i + offset]
        end = cusps[(i + 1) % 12 + offset]
        if start <= end:
            if start <= longitude < end:
                return i + 1
        else:
            if longitude >= start or longitude < end:
                return i + 1
    return 1


@tool
def geocode_place(place: str) -> dict:
    """Geocode a place name to latitude, longitude, and IANA timezone."""
    try:
        location = _geolocator.geocode(place, timeout=10)
        if location is None:
            return {"error": f"Could not find location: {place}"}
        timezone = _tf.timezone_at(lat=location.latitude, lng=location.longitude) or "UTC"
        return {
            "lat": location.latitude,
            "lon": location.longitude,
            "timezone": timezone,
            "display_name": location.address,
        }
    except Exception as exc:
        return {"error": str(exc)}


@tool
def compute_birth_chart(date: str, time: str, lat: float, lon: float, tz: str) -> dict:
    """Compute a natal birth chart. date=YYYY-MM-DD, time=HH:MM, lat/lon in decimal degrees, tz=IANA timezone."""
    try:
        jd = _get_julian_day(date, time, tz)
        cusps, ascmc = swe.houses(jd, lat, lon, b"P")
        asc_lon: float = ascmc[0]
        mc_lon: float = ascmc[1]

        planets: dict[str, Any] = {}
        for name, planet_id in PLANET_IDS.items():
            xx, _ = swe.calc_ut(jd, planet_id)
            plon: float = xx[0]
            sign, degree = _longitude_to_sign(plon)
            house = _find_house(plon, cusps)
            planets[name] = {
                "longitude": round(plon, 4),
                "sign": sign,
                "degree": round(degree, 2),
                "house": house,
            }

        offset = 0 if len(cusps) == 12 else 1
        houses = {str(i): round(cusps[i - 1 + offset], 4) for i in range(1, 13)}
        asc_sign, asc_deg = _longitude_to_sign(asc_lon)
        mc_sign, mc_deg = _longitude_to_sign(mc_lon)

        return {
            "planets": planets,
            "houses": houses,
            "ascendant": {"longitude": round(asc_lon, 4), "sign": asc_sign, "degree": round(asc_deg, 2)},
            "midheaven": {"longitude": round(mc_lon, 4), "sign": mc_sign, "degree": round(mc_deg, 2)},
        }
    except ValueError:
        raise
    except Exception as exc:
        return {"error": str(exc)}


@tool
def get_daily_transits(date: str, natal_chart: dict) -> dict:
    """Compute planetary positions for a date (noon UTC) and find aspects to a natal chart."""
    try:
        dt = datetime.strptime(date, "%Y-%m-%d")
        jd = swe.julday(dt.year, dt.month, dt.day, 12.0)

        transits: dict[str, Any] = {}
        for name, planet_id in PLANET_IDS.items():
            xx, _ = swe.calc_ut(jd, planet_id)
            tlon: float = xx[0]
            sign, degree = _longitude_to_sign(tlon)
            transits[name] = {"longitude": round(tlon, 4), "sign": sign, "degree": round(degree, 2)}

        natal_planets = natal_chart.get("planets", {})
        aspects = []
        for t_name, t_data in transits.items():
            for n_name, n_data in natal_planets.items():
                diff = _angular_diff(t_data["longitude"], n_data["longitude"])
                for aspect_name, target, orb in ASPECT_DEFS:
                    if abs(diff - target) <= orb:
                        aspects.append({
                            "transit_planet": t_name,
                            "natal_planet": n_name,
                            "aspect_type": aspect_name,
                            "orb": round(abs(diff - target), 2),
                        })
                        break

        return {"transits": transits, "aspects": aspects}
    except Exception as exc:
        return {"error": str(exc)}


@tool
def knowledge_lookup(query: str) -> dict:
    """Look up relevant astrology reference passages for a given query."""
    q_emb = _embed_model.encode([query], normalize_embeddings=True).astype(np.float32)
    _, indices = _faiss_index.search(q_emb, 3)
    return {"results": [_KNOWLEDGE_CORPUS[int(i)] for i in indices[0]]}
