import requests

CIRCUITOS = {
    "Galvez": (-34.694, -58.459),
    "Interlagos": (-23.701, -46.697),
    "Monza": (45.620, 9.281),
    "Spa": (50.437, 5.971),
    "Suzuka": (34.843, 136.541),
}

FUENTES = {
    "clima": {
        "url": "https://api.open-meteo.com/v1/forecast",
        "variables": ["temperature_2m", "precipitation", "wind_speed_10m"],
    },
    "calidad_aire": {
        "url": "https://air-quality-api.open-meteo.com/v1/air-quality",
        "variables": ["pm2_5", "pm10", "nitrogen_dioxide", "us_aqi"],
    },
}

def extraer(fuente: str, inicio: str, fin: str) -> list:
    """Pide a una fuente de Open-Meteo los datos horarios de todos los circuitos entre inicio y fin."""
    config = FUENTES[fuente]
    params = {
        "latitude": ",".join(str(lat) for lat, _ in CIRCUITOS.values()),
        "longitude": ",".join(str(lon) for _, lon in CIRCUITOS.values()),
        "hourly": ",".join(config["variables"]),
        "start_hour": inicio,
        "end_hour": fin,
        "timezone": "GMT",
    }
    respuesta = requests.get(config["url"], params=params, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()