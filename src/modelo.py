import os
from datetime import datetime

from carga import a_utc_sin_zona, nombre_tabla


def esquema() -> str:
    """Schema de Redshift entre comillas, porque puede empezar con un número."""
    return f'"{os.environ["REDSHIFT_SCHEMA"]}"'


def sql_crear_silver() -> str:
    return f"""
CREATE TABLE IF NOT EXISTS {esquema()}.silver_mediciones_horarias (
    fecha_hora TIMESTAMP NOT NULL,
    circuito VARCHAR(50) NOT NULL,
    temperatura_c FLOAT8,
    precipitacion_mm FLOAT8,
    viento_kmh FLOAT8,
    pm2_5 FLOAT8,
    pm10 FLOAT8,
    no2 FLOAT8,
    us_aqi FLOAT8,
    actualizado_en TIMESTAMP DEFAULT GETDATE()
)"""


def sql_borrar_silver() -> str:
    return f"""
DELETE FROM {esquema()}.silver_mediciones_horarias
WHERE fecha_hora >= %s AND fecha_hora < %s"""


def sql_insertar_silver() -> str:
    return f"""
INSERT INTO {esquema()}.silver_mediciones_horarias
    (fecha_hora, circuito, temperatura_c, precipitacion_mm, viento_kmh, pm2_5, pm10, no2, us_aqi)
SELECT c.fecha_hora,
       c.circuito,
       c.temperature_2m,
       c.precipitation,
       c.wind_speed_10m,
       a.pm2_5,
       a.pm10,
       a.nitrogen_dioxide,
       a.us_aqi
FROM {nombre_tabla("clima")} AS c
LEFT JOIN {nombre_tabla("calidad_aire")} AS a
    ON a.circuito = c.circuito
   AND a.fecha_hora = c.fecha_hora
WHERE c.fecha_hora >= %s AND c.fecha_hora < %s"""


def sql_crear_gold_diario() -> str:
    return f"""
CREATE OR REPLACE VIEW {esquema()}.gold_resumen_diario AS
SELECT circuito,
       TRUNC(fecha_hora) AS fecha,
       ROUND(AVG(temperatura_c), 1) AS temperatura_promedio_c,
       ROUND(SUM(precipitacion_mm), 1) AS precipitacion_total_mm,
       ROUND(AVG(viento_kmh), 1) AS viento_promedio_kmh,
       ROUND(AVG(pm2_5), 1) AS pm2_5_promedio,
       MAX(us_aqi) AS us_aqi_maximo
FROM {esquema()}.silver_mediciones_horarias
GROUP BY circuito, TRUNC(fecha_hora)"""


def transformar_ventana(conexion, inicio: datetime, fin: datetime) -> None:
    """Reconstruye la capa silver para la ventana [inicio, fin) y actualiza la vista gold."""
    ventana = (a_utc_sin_zona(inicio), a_utc_sin_zona(fin))
    cursor = conexion.cursor()
    try:
        cursor.execute(sql_crear_silver())
        cursor.execute(sql_borrar_silver(), ventana)
        cursor.execute(sql_insertar_silver(), ventana)
        cursor.execute(sql_crear_gold_diario())
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()