"""
Weather check for: Vaughan, Toronto, Bengaluru, Hyderabad, Karnal, Vizag
Run every 4 hours via cron. Logs to weather_log.csv and prints a summary.
"""

import requests
import csv
import os
from datetime import datetime

API_KEY = os.environ.get("OPENWEATHER_API_KEY", "")
LOG_FILE = "weather_log.csv"

CITIES = {
    "Vaughan":   {"lat": 43.8361, "lon": -79.4985},
    "Toronto":   {"lat": 43.6532, "lon": -79.3832},
    "Bengaluru": {"lat": 12.9716, "lon": 77.5946},
    "Hyderabad": {"lat": 17.3850, "lon": 78.4867},
    "Karnal":    {"lat": 29.6857, "lon": 76.9905},
    "Vizag":     {"lat": 17.6868, "lon": 83.2185},
}

BASE_URL = "https://api.openweathermap.org/data/2.5/weather"

# --- WhatsApp alert config (CallMeBot) ---
CALLMEBOT_PHONE = os.environ.get("CALLMEBOT_PHONE", "")
CALLMEBOT_APIKEY = os.environ.get("CALLMEBOT_APIKEY", "")
WHATSAPP_ALERTS_ENABLED = True

# Alert thresholds
RAIN_KEYWORDS = ["rain", "thunderstorm", "drizzle"]
HEAT_THRESHOLD_C = 40
COLD_THRESHOLD_C = 2


def send_whatsapp_alert(message):
    if not WHATSAPP_ALERTS_ENABLED:
        return
    url = "https://api.callmebot.com/whatsapp.php"
    params = {
        "phone": CALLMEBOT_PHONE,
        "text": message,
        "apikey": CALLMEBOT_APIKEY,
    }
    try:
        requests.get(url, params=params, timeout=10)
    except Exception as e:
        print(f"WhatsApp alert failed: {e}")


def check_alerts(results):
    alerts = []
    for r in results:
        if "error" in r:
            continue
        cond = r["condition"].lower()
        if any(k in cond for k in RAIN_KEYWORDS):
            alerts.append(f"Rain alert - {r['city']}: {r['condition']} ({r['temp_c']}C)")
        if r["temp_c"] >= HEAT_THRESHOLD_C:
            alerts.append(f"Extreme heat - {r['city']}: {r['temp_c']}C")
        if r["temp_c"] <= COLD_THRESHOLD_C:
            alerts.append(f"Very cold - {r['city']}: {r['temp_c']}C")
    return alerts


def fetch_weather(city, coords):
    params = {
        "lat": coords["lat"],
        "lon": coords["lon"],
        "appid": API_KEY,
        "units": "metric",
    }
    try:
        resp = requests.get(BASE_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        return {
            "city": city,
            "temp_c": data["main"]["temp"],
            "feels_like_c": data["main"]["feels_like"],
            "humidity": data["main"]["humidity"],
            "condition": data["weather"][0]["description"],
            "wind_speed": data["wind"]["speed"],
        }
    except Exception as e:
        return {"city": city, "error": str(e)}


def log_results(results):
    file_exists = os.path.isfile(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["timestamp", "city", "temp_c", "feels_like_c",
                              "humidity", "condition", "wind_speed"])
        for r in results:
            if "error" not in r:
                writer.writerow([
                    datetime.now().isoformat(timespec="minutes"),
                    r["city"], r["temp_c"], r["feels_like_c"],
                    r["humidity"], r["condition"], r["wind_speed"]
                ])


def main():
    results = [fetch_weather(c, coords) for c, coords in CITIES.items()]
    print(f"\nWeather check — {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("-" * 60)
    for r in results:
        if "error" in r:
            print(f"{r['city']:<12} ERROR: {r['error']}")
        else:
            print(f"{r['city']:<12} {r['temp_c']:>5.1f}°C "
                  f"(feels {r['feels_like_c']:.1f}°C)  "
                  f"{r['condition']:<20} humidity {r['humidity']}%  "
                  f"wind {r['wind_speed']} m/s")
    log_results(results)

    alerts = check_alerts(results)
    if alerts:
        summary_lines = [f"{r['city']}: {r['temp_c']}C, {r['condition']}"
                          for r in results if "error" not in r]
        message = "Weather Alert\n" + "\n".join(alerts) + "\n\nFull update:\n" + "\n".join(summary_lines)
        send_whatsapp_alert(message)
        print("\nWhatsApp alert sent.")
    else:
        print("\nNo alert conditions triggered.")


if __name__ == "__main__":
    main()
