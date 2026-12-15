import os
from datetime import datetime

from carga import a_utc_sin_zona, nombre_tabla, sql_insertar
from extraer import CIRCUITOS

COLUMNAS_DIM_CIRCUITO = ["circuito", "pais", "continente", "latitud", "longitud"]


def esquema() -> str:
    """Schema de Redshift entre comillas, porque puede empezar con un número."""
    return f'"{os.environ["REDSHIFT_SCHEMA"]}"'


# --- Silver: tabla de hechos (una fila por circuito y por hora) ---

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


# --- Silver: dimensión de circuitos con historial (SCD tipo 2) ---

ATRIBUTOS_SCD2 = ["pais", "continente", "latitud", "longitud"]


def sql_crear_dim_circuito() -> str:
    return f"""
CREATE TABLE IF NOT EXISTS {esquema()}.silver_dim_circuito (
    circuito_sk BIGINT IDENTITY(1, 1),
    circuito VARCHAR(50) NOT NULL,
    pais VARCHAR(50),
    continente VARCHAR(30),
    latitud FLOAT8,
    longitud FLOAT8,
    valido_desde TIMESTAMP NOT NULL,
    valido_hasta TIMESTAMP,
    es_actual BOOLEAN NOT NULL,
    PRIMARY KEY (circuito_sk)
)"""


def sql_crear_staging_circuito() -> list[str]:
    return [
        "DROP TABLE IF EXISTS stg_circuito",
        """
CREATE TEMP TABLE stg_circuito (
    circuito VARCHAR(50),
    pais VARCHAR(50),
    continente VARCHAR(30),
    latitud FLOAT8,
    longitud FLOAT8
)""",
    ]


def filas_dim_circuito() -> list:
    """Valores de la configuración de circuitos, en una lista plana lista para el INSERT."""
    valores = []
    for nombre, datos in CIRCUITOS.items():
        valores += [nombre, datos["pais"], datos["continente"], datos["lat"], datos["lon"]]
    return valores


def sql_cerrar_versiones_cambiadas() -> str:
    """Cierra la versión actual de los circuitos cuyos atributos cambiaron en la configuración."""
    cambios = " OR ".join(f"d.{col} <> s.{col}" for col in ATRIBUTOS_SCD2)
    return f"""
UPDATE {esquema()}.silver_dim_circuito AS d
SET valido_hasta = SYSDATE, es_actual = FALSE
FROM stg_circuito AS s
WHERE d.circuito = s.circuito
  AND d.es_actual
  AND ({cambios})"""


def sql_cerrar_versiones_eliminadas() -> str:
    """Cierra la versión actual de los circuitos que ya no están en la configuración."""
    return f"""
UPDATE {esquema()}.silver_dim_circuito
SET valido_hasta = SYSDATE, es_actual = FALSE
WHERE es_actual
  AND circuito NOT IN (SELECT circuito FROM stg_circuito)"""


def sql_insertar_versiones_nuevas() -> str:
    """Inserta una versión actual para los circuitos nuevos y para los que acaban de cambiar."""
    return f"""
INSERT INTO {esquema()}.silver_dim_circuito
    (circuito, pais, continente, latitud, longitud, valido_desde, valido_hasta, es_actual)
SELECT s.circuito, s.pais, s.continente, s.latitud, s.longitud, SYSDATE, NULL, TRUE
FROM stg_circuito AS s
LEFT JOIN {esquema()}.silver_dim_circuito AS d
    ON d.circuito = s.circuito
   AND d.es_actual
WHERE d.circuito IS NULL"""


# --- Silver: dimensión de tiempo (una fila por hora) ---

def sql_crear_dim_tiempo() -> str:
    return f"""
CREATE TABLE IF NOT EXISTS {esquema()}.silver_dim_tiempo (
    fecha_hora TIMESTAMP NOT NULL,
    fecha DATE,
    hora SMALLINT,
    dia_semana SMALLINT,
    es_fin_de_semana BOOLEAN,
    mes SMALLINT,
    anio SMALLINT,
    PRIMARY KEY (fecha_hora)
)"""


def sql_borrar_dim_tiempo() -> str:
    return f"""
DELETE FROM {esquema()}.silver_dim_tiempo
WHERE fecha_hora >= %s AND fecha_hora < %s"""


def sql_insertar_dim_tiempo() -> str:
    return f"""
INSERT INTO {esquema()}.silver_dim_tiempo
SELECT DISTINCT fecha_hora,
       TRUNC(fecha_hora),
       EXTRACT(HOUR FROM fecha_hora),
       DATE_PART(dow, fecha_hora),
       DATE_PART(dow, fecha_hora) IN (0, 6),
       EXTRACT(MONTH FROM fecha_hora),
       EXTRACT(YEAR FROM fecha_hora)
FROM {esquema()}.silver_mediciones_horarias
WHERE fecha_hora >= %s AND fecha_hora < %s"""


# --- Gold: vista de consumo ---

def sql_crear_gold_diario() -> list[str]:
    return [
        f"DROP VIEW IF EXISTS {esquema()}.gold_resumen_diario",
        f"""
CREATE VIEW {esquema()}.gold_resumen_diario AS
SELECT m.circuito,
       c.pais,
       c.continente,
       t.fecha,
       ROUND(AVG(m.temperatura_c), 1) AS temperatura_promedio_c,
       ROUND(SUM(m.precipitacion_mm), 1) AS precipitacion_total_mm,
       ROUND(AVG(m.viento_kmh), 1) AS viento_promedio_kmh,
       ROUND(AVG(m.pm2_5), 1) AS pm2_5_promedio,
       MAX(m.us_aqi) AS us_aqi_maximo
FROM {esquema()}.silver_mediciones_horarias AS m
JOIN {esquema()}.silver_dim_circuito AS c ON c.circuito = m.circuito AND c.es_actual
JOIN {esquema()}.silver_dim_tiempo AS t ON t.fecha_hora = m.fecha_hora
GROUP BY m.circuito, c.pais, c.continente, t.fecha""",
    ]


def transformar_ventana(conexion, inicio: datetime, fin: datetime) -> None:
    """Reconstruye las tablas silver para la ventana [inicio, fin) y la vista gold, en una sola transacción."""
    ventana = (a_utc_sin_zona(inicio), a_utc_sin_zona(fin))
    cursor = conexion.cursor()
    try:
        cursor.execute(sql_crear_silver())
        cursor.execute(sql_borrar_silver(), ventana)
        cursor.execute(sql_insertar_silver(), ventana)

        cursor.execute(sql_crear_dim_circuito())
        for sentencia in sql_crear_staging_circuito():
            cursor.execute(sentencia)
        cursor.execute(
            sql_insertar("stg_circuito", COLUMNAS_DIM_CIRCUITO, len(CIRCUITOS)),
            filas_dim_circuito(),
        )
        cursor.execute(sql_cerrar_versiones_cambiadas())
        cursor.execute(sql_cerrar_versiones_eliminadas())
        cursor.execute(sql_insertar_versiones_nuevas())

        cursor.execute(sql_crear_dim_tiempo())
        cursor.execute(sql_borrar_dim_tiempo(), ventana)
        cursor.execute(sql_insertar_dim_tiempo(), ventana)

        for sentencia in sql_crear_gold_diario():
            cursor.execute(sentencia)
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        cursor.close()