import os
from datetime import timedelta

import pendulum
from airflow.sdk import dag, get_current_context, task

from extraer import CIRCUITOS, FUENTES, extraer, transformar
from staging import guardar_parquet, ventana_para_api
from airflow.timetables.interval import CronDataIntervalTimetable

STAGING_DIR = os.environ.get("STAGING_DIR", "/opt/airflow/data/staging")


@dag(
    schedule=CronDataIntervalTimetable("0 0 * * *", timezone="UTC"),
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["open-meteo"],
)
def pipeline_clima_aire():
    """Extrae clima y calidad del aire de los circuitos y los guarda en staging, una ventana diaria por corrida."""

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

    for fuente in FUENTES:
        extraer_a_staging.override(task_id=f"extraer_{fuente}")(fuente)


pipeline_clima_aire()