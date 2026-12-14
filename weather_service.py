"""
Weather helper for NEXUS OS (Phase 7.2).

Uses Open-Meteo: free, no API key. Answers are cached for 15 minutes,
which is how often Open-Meteo refreshes its data anyway.
"""

import os
import time

import requests

CITY = os.environ.get("WEATHER_CITY", "Mysuru")
LATITUDE = float(os.environ.get("WEATHER_LAT", "12.29791"))
LONGITUDE = float(os.environ.get("WEATHER_LON", "76.63925"))

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = 10            # seconds to wait before giving up
ATTEMPTS = 2            # one retry, for short network hiccups
CACHE_SECONDS = 900     # reuse an answer for 15 minutes

_cache = {"time": 0, "data": None}


class WeatherError(Exception):
    """Something went wrong getting the weather. The message is safe to show."""


# Open-Meteo describes the sky with WMO weather codes.
WEATHER_TEXT = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Heavy drizzle",
    56: "Freezing drizzle",
    57: "Freezing drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    66: "Freezing rain",
    67: "Freezing rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    77: "Snow grains",
    80: "Light showers",
    81: "Showers",
    82: "Heavy showers",
    85: "Snow showers",
    86: "Snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with hail",
    99: "Thunderstorm with hail",
}


def describe(code):
    """A WMO weather code as plain words."""
    return WEATHER_TEXT.get(code, "Unknown")


def _fetch():
    """Ask Open-Meteo, retrying once if the network hiccups."""
    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "timezone": "auto",
        "forecast_days": 5,
    }

    for attempt in range(ATTEMPTS):
        try:
            response = requests.get(FORECAST_URL, params=params, timeout=TIMEOUT)
            break
        except requests.RequestException:
            if attempt == ATTEMPTS - 1:
                raise WeatherError("Couldn't reach the weather service. Try again in a moment.")
            time.sleep(1)

    if not response.ok:
        raise WeatherError(f"The weather service returned an error ({response.status_code}).")

    return response.json()


def get_weather():
    """Current conditions plus a 5-day forecast, in the shape the dashboard needs."""
    now = time.time()
    if _cache["data"] is not None and now - _cache["time"] < CACHE_SECONDS:
        return _cache["data"]

    raw = _fetch()

    try:
        current = raw["current"]
        daily = raw["daily"]

        data = {
            "city": CITY,
            "temperature": current["temperature_2m"],
            "humidity": current["relative_humidity_2m"],
            "wind": current["wind_speed_10m"],
            "condition": describe(current["weather_code"]),
            "forecast": [
                {
                    "date": daily["time"][i],
                    "max": daily["temperature_2m_max"][i],
                    "min": daily["temperature_2m_min"][i],
                    "condition": describe(daily["weather_code"][i]),
                }
                for i in range(len(daily["time"]))
            ],
        }
    except (KeyError, IndexError, TypeError):
        raise WeatherError("The weather service sent data in an unexpected format.")

    _cache["time"] = now
    _cache["data"] = data
    return data


if __name__ == "__main__":
    # Quick test: run  py weather_service.py
    try:
        print(get_weather())
    except WeatherError as error:
        print("Error:", error)