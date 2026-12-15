import requests
import pandas as pd

CIRCUITOS = {
    "Galvez": {"lat": -34.694, "lon": -58.459, "pais": "Argentina", "continente": "América"},
    "Interlagos": {"lat": -23.701, "lon": -46.697, "pais": "Brasil", "continente": "América"},
    "Monza": {"lat": 45.620, "lon": 9.281, "pais": "Italia", "continente": "Europa"},
    "Spa": {"lat": 50.437, "lon": 5.971, "pais": "Bélgica", "continente": "Europa"},
    "Suzuka": {"lat": 34.843, "lon": 136.541, "pais": "Japón", "continente": "Asia"},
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
        "latitude": ",".join(str(c["lat"]) for c in CIRCUITOS.values()),
        "longitude": ",".join(str(c["lon"]) for c in CIRCUITOS.values()),
        "hourly": ",".join(config["variables"]),
        "start_hour": inicio,
        "end_hour": fin,
        "timezone": "GMT",
    }
    respuesta = requests.get(config["url"], params=params, timeout=30)
    respuesta.raise_for_status()
    return respuesta.json()

def transformar(respuesta, circuitos: list) -> pd.DataFrame:
    """Convierte el JSON de Open-Meteo en una tabla: una fila por circuito y por hora."""
    if isinstance(respuesta, dict):
        respuesta = [respuesta]

    tablas = []
    for circuito, datos in zip(circuitos, respuesta):
        df = pd.DataFrame(datos["hourly"])
        df["circuito"] = circuito
        tablas.append(df)

    df = pd.concat(tablas, ignore_index=True)
    df["time"] = pd.to_datetime(df["time"], utc=True)
    return df.rename(columns={"time": "fecha_hora"})

if __name__ == "__main__":
    inicio, fin = "2026-11-28T00:00", "2026-11-28T05:00"
    for fuente in FUENTES:
        datos = extraer(fuente, inicio, fin)
        df = transformar(datos, list(CIRCUITOS.keys()))
        print(f"\n=== {fuente}: {len(df)} filas ===")
        print(df.to_string())