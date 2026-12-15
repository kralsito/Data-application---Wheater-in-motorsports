from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from carga import a_utc_sin_zona, preparar_filas, sql_insertar, nombre_tabla

def test_insert_tiene_un_placeholder_por_valor():
    sql = sql_insertar("esquema.raw_clima", ["a", "b", "c"], 2)
    assert sql.count("%s") == 6
    assert sql.startswith("INSERT INTO esquema.raw_clima (a, b, c) VALUES")


def test_preparar_filas_quita_zona_y_convierte_nulos():
    df = pd.DataFrame({
        "fecha_hora": pd.to_datetime(["2026-12-04T00:00", "2026-12-04T01:00"], utc=True),
        "circuito": ["Monza", "Monza"],
        "pm2_5": [21.0, np.nan],
    })
    valores = preparar_filas(df, ["fecha_hora", "circuito", "pm2_5"])
    assert len(valores) == 6
    assert valores[0] == datetime(2026, 12, 4, 0, 0)
    assert valores[0].tzinfo is None
    assert valores[5] is None


def test_a_utc_sin_zona_convierte_desde_otra_zona():
    buenos_aires = timezone(timedelta(hours=-3))
    momento = datetime(2026, 12, 4, 21, 0, tzinfo=buenos_aires)
    assert a_utc_sin_zona(momento) == datetime(2026, 12, 5, 0, 0)

def test_nombre_tabla_pone_comillas_al_schema(monkeypatch):
    monkeypatch.setenv("REDSHIFT_SCHEMA", "2026_mi_schema")
    assert nombre_tabla("clima") == '"2026_mi_schema".raw_clima'    