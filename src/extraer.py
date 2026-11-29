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