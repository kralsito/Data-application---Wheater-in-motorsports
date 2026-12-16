import os
from datetime import timedelta

import pandas as pd
import pendulum
from airflow.sdk import dag, get_current_context, task
from airflow.timetables.interval import CronDataIntervalTimetable

from calidad import validar
from carga import cargar_ventana, conectar
from extraer import CIRCUITOS, FUENTES, extraer, transformar
from modelo import transformar_ventana
from staging import guardar_parquet, ventana_para_api

STAGING_DIR = os.environ.get("STAGING_DIR", "/opt/airflow/data/staging")


@dag(
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["open-meteo"],
)
def pipeline_clima_aire():
    """Extrae clima y calidad del aire de los circuitos, los valida, los carga en Redshift y arma las capas silver y gold."""

    @task
    def extraer_a_staging(fuente: str) -> str:
        contexto = get_current_context()
        inicio = contexto["data_interval_start"]
        fin = contexto["data_interval_end"]

        start_hour, end_hour = ventana_para_api(inicio, fin)
        datos = extraer(fuente, start_hour, end_hour)
        df = transformar(datos, list(CIRCUITOS.keys()))

        ruta = guardar_parquet(df, STAGING_DIR, fuente, inicio.strftime("%Y-%m-%d"))
        return str(ruta)

    @task(retries=0)
    def validar_staging(fuente: str, ruta: str) -> str:
        contexto = get_current_context()
        df = pd.read_parquet(ruta)
        validar(df, fuente, contexto["data_interval_start"], contexto["data_interval_end"])
        return ruta

    @task
    def cargar_a_redshift(fuente: str, ruta: str) -> int:
        contexto = get_current_context()
        inicio = contexto["data_interval_start"]
        fin = contexto["data_interval_end"]

        df = pd.read_parquet(ruta)
        conexion = conectar()
        try:
            return cargar_ventana(conexion, fuente, df, inicio, fin)
        finally:
            conexion.close()

    @task
    def transformar_en_dw() -> None:
        contexto = get_current_context()
        conexion = conectar()
        try:
            transformar_ventana(conexion, contexto["data_interval_start"], contexto["data_interval_end"])
        finally:
            conexion.close()

    cargas = []
    for fuente in FUENTES:
        ruta = extraer_a_staging.override(task_id=f"extraer_{fuente}")(fuente)
        ruta_validada = validar_staging.override(task_id=f"validar_{fuente}")(fuente, ruta)
        cargas.append(cargar_a_redshift.override(task_id=f"cargar_{fuente}")(fuente, ruta_validada))

    cargas >> transformar_en_dw()


pipeline_clima_aire()