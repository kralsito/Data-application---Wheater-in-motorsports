from datetime import datetime

import pandas as pd

from extraer import CIRCUITOS, FUENTES

RANGOS = {
    "temperature_2m": (-60, 60),
    "precipitation": (0, 500),
    "wind_speed_10m": (0, 400),
    "pm2_5": (0, 2000),
    "pm10": (0, 3000),
    "nitrogen_dioxide": (0, 2000),
    "us_aqi": (0, 1000),
}
MAX_PROPORCION_NULOS = 0.25


class ErrorDeCalidad(Exception):
    """Los datos no pasaron los controles de calidad y no deben cargarse."""


def validar(df: pd.DataFrame, fuente: str, inicio: datetime, fin: datetime) -> None:
    """Revisa cantidad de filas, ventana, nulos, duplicados y rangos. Si algo falla, frena el pipeline."""
    errores = []

    horas = int((fin - inicio).total_seconds() // 3600)
    esperadas = len(CIRCUITOS) * horas
    if len(df) != esperadas:
        errores.append(f"se esperaban {esperadas} filas y llegaron {len(df)}")

    for columna in ["fecha_hora", "circuito"]:
        if df[columna].isna().any():
            errores.append(f"hay nulos en la columna clave {columna}")

    fuera_de_ventana = ((df["fecha_hora"] < inicio) | (df["fecha_hora"] >= fin)).sum()
    if fuera_de_ventana:
        errores.append(f"{fuera_de_ventana} filas fuera de la ventana [{inicio}, {fin})")

    duplicados = df.duplicated(subset=["circuito", "fecha_hora"]).sum()
    if duplicados:
        errores.append(f"{duplicados} filas duplicadas por circuito y hora")

    for columna in FUENTES[fuente]["variables"]:
        proporcion_nulos = df[columna].isna().mean()
        if proporcion_nulos > MAX_PROPORCION_NULOS:
            errores.append(f"{columna} tiene {proporcion_nulos:.0%} de nulos")
        if columna in RANGOS:
            minimo, maximo = RANGOS[columna]
            fuera_de_rango = (~df[columna].dropna().between(minimo, maximo)).sum()
            if fuera_de_rango:
                errores.append(f"{columna} tiene {fuera_de_rango} valores fuera de [{minimo}, {maximo}]")

    if errores:
        raise ErrorDeCalidad(f"{fuente}: " + "; ".join(errores))