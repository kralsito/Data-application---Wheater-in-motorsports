import os
from datetime import datetime, timezone

import pandas as pd

from extraer import FUENTES

def nombre_tabla(fuente: str) -> str:
    """Devuelve el nombre completo de la tabla bronze de una fuente, con su schema entre comillas."""
    return f'"{os.environ["REDSHIFT_SCHEMA"]}".bronze_{fuente}'


def columnas(fuente: str) -> list[str]:
    """Columnas de la tabla raw, en el orden en que se insertan."""
    return ["fecha_hora", "circuito", *FUENTES[fuente]["variables"]]


def sql_crear_tabla(tabla: str, fuente: str) -> str:
    """Arma el CREATE TABLE de la tabla raw de una fuente."""
    variables = ",\n    ".join(f"{v} FLOAT8" for v in FUENTES[fuente]["variables"])
    return f"""
CREATE TABLE IF NOT EXISTS {tabla} (
    fecha_hora TIMESTAMP NOT NULL,
    circuito VARCHAR(50) NOT NULL,
    {variables},
    cargado_en TIMESTAMP DEFAULT GETDATE()
)"""


def sql_insertar(tabla: str, cols: list[str], cantidad_filas: int) -> str:
    """Arma un INSERT de varias filas en una sola sentencia."""
    fila = "(" + ", ".join(["%s"] * len(cols)) + ")"
    valores = ", ".join([fila] * cantidad_filas)
    return f"INSERT INTO {tabla} ({', '.join(cols)}) VALUES {valores}"


def a_utc_sin_zona(momento: datetime) -> datetime:
    """Redshift TIMESTAMP no guarda zona horaria: se pasa todo a UTC y se le quita la zona."""
    return momento.astimezone(timezone.utc).replace(tzinfo=None)


def preparar_filas(df: pd.DataFrame, cols: list[str]) -> list:
    """Convierte el DataFrame en una lista plana de valores listos para el INSERT."""
    datos = df[cols].copy()
    datos["fecha_hora"] = datos["fecha_hora"].dt.tz_convert("UTC").dt.tz_localize(None)
    datos = datos.astype(object).where(datos.notna(), None)
    return [valor for fila in datos.itertuples(index=False) for valor in fila]


def conectar():
    """Abre una conexión a Redshift con las credenciales de las variables de entorno."""
    import redshift_connector

    return redshift_connector.connect(
        host=os.environ["REDSHIFT_HOST"],
        port=int(os.environ["REDSHIFT_PORT"]),
        database=os.environ["REDSHIFT_DB"],
        user=os.environ["REDSHIFT_USER"],
        password=os.environ["REDSHIFT_PASSWORD"],
    )


def cargar_ventana(conexion, fuente: str, df: pd.DataFrame, inicio: datetime, fin: datetime) -> int:
    """Reemplaza en Redshift los datos de la ventana [inicio, fin) por los del DataFrame."""
    tabla = nombre_tabla(fuente)
    cols = columnas(fuente)
    cursor = conexion.cursor()
    try:
        cursor.execute(sql_crear_tabla(tabla, fuente))
        cursor.execute(
            f"DELETE FROM {tabla} WHERE fecha_hora >= %s AND fecha_hora < %s",
            (a_utc_sin_zona(inicio), a_utc_sin_zona(fin)),
        )
        if len(df) > 0:
            cursor.execute(sql_insertar(tabla, cols, len(df)), preparar_filas(df, cols))
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()
    return len(df)

