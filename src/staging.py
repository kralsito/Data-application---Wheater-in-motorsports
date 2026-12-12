from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd


def ventana_para_api(inicio: datetime, fin: datetime) -> tuple[str, str]:
    """Convierte la ventana [inicio, fin) de Airflow en el rango inclusivo que espera Open-Meteo."""
    if fin <= inicio:
        raise ValueError(f"Ventana vacía o invertida: inicio={inicio}, fin={fin}")
    ultima_hora = fin - timedelta(hours=1)
    formato = "%Y-%m-%dT%H:%M"
    return inicio.strftime(formato), ultima_hora.strftime(formato)


def guardar_parquet(df: pd.DataFrame, carpeta_base: str, fuente: str, fecha: str) -> Path:
    """Guarda el DataFrame en staging, en un archivo por fuente y por fecha. Si ya existe, lo reemplaza."""
    ruta = Path(carpeta_base) / fuente / f"fecha={fecha}" / "datos.parquet"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(ruta, index=False)
    return ruta