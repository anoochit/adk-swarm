"""Real-time environment tools: live weather forecast and timezone datetime."""

from datetime import datetime, timezone as dt_timezone
import json
from typing import Any
import urllib.parse
import urllib.request
import zoneinfo


def get_weather_forecast(location: str = "London") -> dict[str, Any]:
    """Fetches real-time weather conditions and forecast using the wttr.in service.

    Args:
        location: City or location name (e.g., 'London', 'Tokyo', 'Bangkok', 'New York').
    """
    clean_loc = location.strip()
    encoded_loc = urllib.parse.quote(clean_loc)
    url = f"https://wttr.in/{encoded_loc}?format=j1"
    req = urllib.request.Request(url, headers={"User-Agent": "curl/7.68.0"})

    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))

        current = data["current_condition"][0]
        nearest = data.get("nearest_area", [{}])[0]
        area_name = nearest.get("areaName", [{}])[0].get("value", clean_loc)
        country = nearest.get("country", [{}])[0].get("value", "")

        forecast_days = []
        for d in data.get("weather", [])[:3]:
            forecast_days.append({
                "date": d.get("date"),
                "avgtemp_C": d.get("avgtempC"),
                "avgtemp_F": d.get("avgtempF"),
                "condition": (
                    d.get("hourly", [{}])[0]
                    .get("weatherDesc", [{}])[0]
                    .get("value", "N/A")
                ),
            })

        return {
            "status": "success",
            "location": f"{area_name}, {country}".strip(", "),
            "temperature_C": current.get("temp_C"),
            "temperature_F": current.get("temp_F"),
            "condition": current.get("weatherDesc", [{}])[0].get("value", "Unknown"),
            "humidity": f"{current.get('humidity')}%",
            "wind_speed_kmh": current.get("windspeedKmph"),
            "wind_dir": current.get("winddir16Point"),
            "forecast_3_days": forecast_days,
        }
    except Exception as e:
        return {
            "status": "error",
            "location": clean_loc,
            "message": f"Failed to retrieve weather for '{clean_loc}': {e!s}",
        }


def get_current_datetime(timezone: str = "UTC") -> dict[str, Any]:
    """Returns the current date, time, weekday, and ISO timestamp for the given timezone.

    Args:
        timezone: Valid IANA timezone name (e.g. 'UTC', 'Asia/Bangkok', 'America/New_York', 'Europe/London'). Defaults to 'UTC'.
    """
    tz_str = timezone.strip()
    try:
        if tz_str.upper() == "UTC":
            now = datetime.now(dt_timezone.utc)
            tz_used = "UTC"
        else:
            tz = zoneinfo.ZoneInfo(tz_str)
            now = datetime.now(tz)
            tz_used = tz_str

        return {
            "status": "success",
            "timezone": tz_used,
            "datetime_iso": now.isoformat(),
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M:%S"),
            "weekday": now.strftime("%A"),
            "unix_timestamp": int(now.timestamp()),
        }
    except Exception as e:
        now_utc = datetime.now(dt_timezone.utc)
        return {
            "status": "warning",
            "message": f"Timezone '{timezone}' invalid or unavailable ({e!s}). Falling back to UTC.",
            "timezone": "UTC",
            "datetime_iso": now_utc.isoformat(),
            "date": now_utc.strftime("%Y-%m-%d"),
            "time": now_utc.strftime("%H:%M:%S"),
            "weekday": now_utc.strftime("%A"),
            "unix_timestamp": int(now_utc.timestamp()),
        }
