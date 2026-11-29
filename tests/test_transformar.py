from extraer import transformar

RESPUESTA_EJEMPLO = [
    {
        "hourly": {
            "time": ["2026-11-28T00:00", "2026-11-28T01:00"],
            "pm2_5": [8.1, 7.4],
        }
    },
    {
        "hourly": {
            "time": ["2026-11-28T00:00", "2026-11-28T01:00"],
            "pm2_5": [21.0, 23.5],
        }
    },
]

def test_fecha_hora_es_datetime_en_utc():
    df = transformar(RESPUESTA_EJEMPLO, ["Galvez", "Monza"])
    assert "fecha_hora" in df.columns
    assert "time" not in df.columns
    assert str(df["fecha_hora"].dt.tz) == "UTC"

def test_una_fila_por_circuito_y_hora():
    df = transformar(RESPUESTA_EJEMPLO, ["Galvez", "Monza"])
    assert len(df) == 4
    assert df["circuito"].value_counts().to_dict() == {"Galvez": 2, "Monza": 2}