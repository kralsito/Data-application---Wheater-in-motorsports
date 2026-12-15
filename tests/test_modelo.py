from modelo import sql_borrar_silver, sql_insertar_silver


def test_silver_lee_de_bronze_y_usa_schema_entre_comillas(monkeypatch):
    monkeypatch.setenv("REDSHIFT_SCHEMA", "2026_mi_schema")
    sql = sql_insertar_silver()
    assert '"2026_mi_schema".silver_mediciones_horarias' in sql
    assert '"2026_mi_schema".bronze_clima' in sql
    assert '"2026_mi_schema".bronze_calidad_aire' in sql


def test_borrado_e_insercion_usan_la_misma_ventana(monkeypatch):
    monkeypatch.setenv("REDSHIFT_SCHEMA", "x")
    assert sql_borrar_silver().count("%s") == 2
    assert sql_insertar_silver().count("%s") == 2


def test_dim_circuito_tiene_una_fila_por_circuito():
    from extraer import CIRCUITOS
    from modelo import COLUMNAS_DIM_CIRCUITO, filas_dim_circuito

    valores = filas_dim_circuito()
    assert len(valores) == len(CIRCUITOS) * len(COLUMNAS_DIM_CIRCUITO)
    assert valores[:3] == ["Galvez", "Argentina", "América"]


def test_scd2_compara_todos_los_atributos(monkeypatch):
    from modelo import ATRIBUTOS_SCD2, sql_cerrar_versiones_cambiadas

    monkeypatch.setenv("REDSHIFT_SCHEMA", "x")
    sql = sql_cerrar_versiones_cambiadas()
    for columna in ATRIBUTOS_SCD2:
        assert f"d.{columna} <> s.{columna}" in sql


def test_scd2_solo_inserta_si_no_hay_version_actual(monkeypatch):
    from modelo import sql_insertar_versiones_nuevas

    monkeypatch.setenv("REDSHIFT_SCHEMA", "x")
    sql = sql_insertar_versiones_nuevas()
    assert "d.es_actual" in sql
    assert "WHERE d.circuito IS NULL" in sql