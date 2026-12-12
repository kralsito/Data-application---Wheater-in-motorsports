from datetime import datetime, timezone

import pandas as pd
import pytest
from staging import guardar_parquet, ventana_para_api


def test_ventana_diaria_termina_una_hora_antes():
    inicio = datetime(2026, 12, 5, tzinfo=timezone.utc)
    fin = datetime(2026, 12, 6, tzinfo=timezone.utc)
    assert ventana_para_api(inicio, fin) == ("2026-12-05T00:00", "2026-12-05T23:00")


def test_guardar_dos_veces_no_duplica(tmp_path):
    df = pd.DataFrame({"circuito": ["Monza", "Spa"], "pm2_5": [21.0, 5.0]})
    guardar_parquet(df, tmp_path, "calidad_aire", "2026-12-05")
    ruta = guardar_parquet(df, tmp_path, "calidad_aire", "2026-12-05")
    assert len(pd.read_parquet(ruta)) == 2

def test_ventana_vacia_lanza_error():
    momento = datetime(2026, 12, 5, tzinfo=timezone.utc)
    with pytest.raises(ValueError):
        ventana_para_api(momento, momento)