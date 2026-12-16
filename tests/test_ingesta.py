from pathlib import Path
import duckdb
import pandas as pd
import pytest
from src import ingesta
from src.ingesta import limpiar_datos, normalizar_nombre_columna


def test_normalizar_nombre_columna():
    assert normalizar_nombre_columna("ORDEN ELECTRÓNICA") == "orden_electronica"
    assert normalizar_nombre_columna("  FECHA_FORMALIZACIÓN ") == "fecha_formalizacion"


def test_limpiar_datos_separa_cuarentena():
    df_prueba = pd.DataFrame({
        "ORDEN ELECTRÓNICA": ["OCAM-2026-1", "OCAM-2026-2", "OCAM-2026-3"],
        "RUC_PROVEEDOR": ["20123456789", "123", "20987654321"],
        "RUC_ENTIDAD": ["20100011122", "20100011122", "20100011122"],
        "SUB_TOTAL": [100.0, 50.0, -10.0],
        "IGV": [18.0, 9.0, -1.8],
        "TOTAL": [118.0, 59.0, -11.8],
        "FECHA_PROCESO": ["2026-08-01", "2026-08-02", "2026-08-03"],
        "FECHA_FORMALIZACIÓN": ["2026-08-05", "2026-08-06", "2026-08-07"],
        "FECHA_ÚLTIMO_ESTADO": ["2026-08-10", "2026-08-11", "2026-08-12"],
    })

    df_limpio, df_cuarentena = limpiar_datos(df_prueba)

    assert len(df_limpio) == 1
    assert len(df_cuarentena) == 2
    assert df_limpio.iloc[0]["orden_electronica"] == "OCAM-2026-1"
    assert df_cuarentena.iloc[0]["motivo_rechazo"] == "RUC proveedor invalido"
    assert df_cuarentena.iloc[1]["motivo_rechazo"] == "total no positivo"


def test_limpiar_datos_elimina_duplicados():
    df_duplicado = pd.DataFrame({
        "ORDEN ELECTRÓNICA": ["OCAM-2026-1", "OCAM-2026-1"],
        "RUC_PROVEEDOR": ["20123456789", "20123456789"],
        "RUC_ENTIDAD": ["20100011122", "20100011122"],
        "SUB_TOTAL": [100.0, 200.0],
        "IGV": [18.0, 36.0],
        "TOTAL": [118.0, 236.0],
        "FECHA_PROCESO": ["2026-08-01", "2026-08-01"],
        "FECHA_FORMALIZACIÓN": ["2026-08-05", "2026-08-05"],
        "FECHA_ÚLTIMO_ESTADO": ["2026-08-10", "2026-08-10"],
    })

    df_limpio, _ = limpiar_datos(df_duplicado)

    assert len(df_limpio) == 1
    assert df_limpio.iloc[0]["total"] == 236.0


def test_leer_csv_sin_archivos_lanza_error(tmp_path, monkeypatch):
    monkeypatch.setattr(ingesta, "RUTA_DATA", tmp_path)

    with pytest.raises(FileNotFoundError):
        ingesta.leer_csv()


def test_pipeline_completo_con_csv_de_muestra(tmp_path, monkeypatch):
    ruta_muestra = Path(__file__).resolve().parent.parent / "data" / "sample"
    ruta_db = tmp_path / "prueba.duckdb"
    monkeypatch.setattr(ingesta, "RUTA_DATA", ruta_muestra)
    monkeypatch.setattr(ingesta, "RUTA_DB", ruta_db)

    df_crudo = ingesta.leer_csv()
    df_limpio, df_cuarentena = ingesta.limpiar_datos(df_crudo)
    ingesta.cargar_a_duckdb(df_limpio, df_cuarentena)

    with duckdb.connect(str(ruta_db)) as con:
        total_limpias = con.execute("SELECT COUNT(*) FROM ordenes_limpias").fetchone()[0]
        total_cuarentena = con.execute("SELECT COUNT(*) FROM ordenes_cuarentena").fetchone()[0]

    assert total_limpias == 4
    assert total_cuarentena == 3


def test_limpiar_datos_detecta_igv_inconsistente_y_total_no_numerico():
    df_prueba = pd.DataFrame({
        "ORDEN ELECTRÓNICA": ["OCAM-1", "OCAM-2", "OCAM-3"],
        "RUC_PROVEEDOR": ["20123456789"] * 3,
        "RUC_ENTIDAD": ["20100011122"] * 3,
        "SUB_TOTAL": [100.0, 100.0, 100.0],
        "IGV": [18.0, 18.0, 18.0],
        "TOTAL": [118.0, 150.0, "abc"],
        "FECHA_PROCESO": ["2026-08-01"] * 3,
        "FECHA_FORMALIZACIÓN": ["2026-08-05"] * 3,
        "FECHA_ÚLTIMO_ESTADO": ["2026-08-10"] * 3,
    })

    df_limpio, df_cuarentena = limpiar_datos(df_prueba)

    assert len(df_limpio) == 1
    motivos = dict(zip(df_cuarentena["orden_electronica"], df_cuarentena["motivo_rechazo"]))
    assert motivos["OCAM-2"] == "sub_total + igv distinto de total"
    assert "total no numerico" in motivos["OCAM-3"]