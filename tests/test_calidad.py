from datetime import datetime, timezone

import pandas as pd
import pytest

from calidad import ErrorDeCalidad, validar
from extraer import CIRCUITOS

INICIO = datetime(2026, 12, 4, tzinfo=timezone.utc)
FIN = datetime(2026, 12, 5, tzinfo=timezone.utc)


def datos_validos() -> pd.DataFrame:
    horas = pd.date_range(INICIO, periods=24, freq="h")
    filas = [
        {"fecha_hora": hora, "circuito": circuito,
         "temperature_2m": 20.0, "precipitation": 0.0, "wind_speed_10m": 10.0}
        for circuito in CIRCUITOS
        for hora in horas
    ]
    return pd.DataFrame(filas)


def test_datos_validos_pasan():
    validar(datos_validos(), "clima", INICIO, FIN)


def test_duplicados_frenan_el_pipeline():
    df = datos_validos()
    df = pd.concat([df, df.head(1)], ignore_index=True)
    with pytest.raises(ErrorDeCalidad, match="duplicadas"):
        validar(df, "clima", INICIO, FIN)


def test_valores_fuera_de_rango_frenan_el_pipeline():
    df = datos_validos()
    df.loc[0, "temperature_2m"] = 200.0
    with pytest.raises(ErrorDeCalidad, match="fuera de"):
        validar(df, "clima", INICIO, FIN)


def test_filas_faltantes_frenan_el_pipeline():
    df = datos_validos().iloc[:-5]
    with pytest.raises(ErrorDeCalidad, match="se esperaban"):
        validar(df, "clima", INICIO, FIN)


def test_demasiados_nulos_frenan_el_pipeline():
    df = datos_validos()
    df["wind_speed_10m"] = None
    with pytest.raises(ErrorDeCalidad, match="nulos"):
        validar(df, "clima", INICIO, FIN)