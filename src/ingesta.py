import logging
import sys
import unicodedata
from pathlib import Path
import duckdb
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RUTA_LOG = BASE_DIR / "logs" / "ingesta.log"
RUTA_DATA = BASE_DIR / "data" / "raw"
RUTA_DB = BASE_DIR / "data" / "peru_compras.duckdb"
TOLERANCIA_IGV = 0.05  # diferencia maxima aceptada por redondeo (soles)


def configurar_logs():
    RUTA_LOG.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - [%(levelname)s] - %(message)s",
        datefmt="%d/%m/%Y %H:%M:%S",
        handlers=[
            logging.FileHandler(RUTA_LOG, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def leer_csv() -> pd.DataFrame:
    archivos = list(RUTA_DATA.glob("*.csv"))
    if not archivos:
        logging.error("No hay archivos CSV en data/raw")
        raise FileNotFoundError("Faltan los archivos CSV")

    tablas = []
    for archivo in archivos:
        logging.info(f"Leyendo archivo: {archivo.name}")
        df = pd.read_csv(archivo, sep=None, engine="python", encoding="latin-1")
        logging.info(f" -> {len(df)} filas cargadas")
        tablas.append(df)

    df_total = pd.concat(tablas, ignore_index=True)
    logging.info(f"Total consolidado: {len(df_total)} filas")
    return df_total


def normalizar_nombre_columna(nombre: str) -> str:
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", nombre)
        if unicodedata.category(c) != "Mn"
    )
    return sin_tildes.strip().lower().replace(" ", "_")


def limpiar_datos(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    logging.info("Iniciando limpieza y validacion de calidad...")
    df = df.copy()

    df.columns = [normalizar_nombre_columna(col) for col in df.columns]

    filas_antes = len(df)
    df = df.drop_duplicates(subset=["orden_electronica"], keep="last")
    duplicados = filas_antes - len(df)
    if duplicados > 0:
        logging.warning(f"Se eliminaron {duplicados} ordenes duplicadas.")

    for col in ["sub_total", "igv", "total"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    for col in ["fecha_proceso", "fecha_formalizacion", "fecha_ultimo_estado"]:
        df[col] = pd.to_datetime(df[col], errors="coerce")

    for col in ["ruc_proveedor", "ruc_entidad"]:
        df[col] = df[col].astype(str).str.replace(r"\.0$", "", regex=True).str.strip()

    # 1. Reglas individuales
    regla_orden = df["orden_electronica"].notna()
    regla_total_numerico = df["total"].notna()
    regla_total = df["total"] > 0
    montos_completos = df[["sub_total", "igv", "total"]].notna().all(axis=1)
    regla_igv = (
        (df["sub_total"] + df["igv"] - df["total"]).abs() <= TOLERANCIA_IGV
    ) | ~montos_completos
    regla_ruc_prov = df["ruc_proveedor"].str.match(r"^(10|20)\d{9}$", na=False)
    regla_ruc_ent = df["ruc_entidad"].str.match(r"^(10|20)\d{9}$", na=False)

    condicion_valida = (
        regla_orden & regla_total & regla_igv & regla_ruc_prov & regla_ruc_ent
    )

    df_limpio = df[condicion_valida].copy()
    df_cuarentena = df[~condicion_valida].copy()

    # 2. Asignar motivo(s) de rechazo a las filas en cuarentena
    df_cuarentena["motivo_rechazo"] = ""
    df_cuarentena.loc[~regla_orden, "motivo_rechazo"] += "orden sin numero; "
    df_cuarentena.loc[~regla_total_numerico, "motivo_rechazo"] += "total no numerico; "
    df_cuarentena.loc[regla_total_numerico & ~regla_total, "motivo_rechazo"] += "total no positivo; "
    df_cuarentena.loc[~regla_igv, "motivo_rechazo"] += "sub_total + igv distinto de total; "
    df_cuarentena.loc[~regla_ruc_prov, "motivo_rechazo"] += "RUC proveedor invalido; "
    df_cuarentena.loc[~regla_ruc_ent, "motivo_rechazo"] += "RUC entidad invalido; "
    df_cuarentena["motivo_rechazo"] = df_cuarentena["motivo_rechazo"].str.rstrip("; ")

    logging.info(f"Registros validos listos para carga: {len(df_limpio)}")
    logging.warning(f"Registros enviados a cuarentena: {len(df_cuarentena)}")

    return df_limpio, df_cuarentena


def cargar_a_duckdb(df_limpio: pd.DataFrame, df_cuarentena: pd.DataFrame):
    logging.info(f"Conectando a la base de datos: {RUTA_DB.name}")
    with duckdb.connect(str(RUTA_DB)) as con:
        con.execute("CREATE OR REPLACE TABLE ordenes_limpias AS SELECT * FROM df_limpio")
        con.execute("CREATE OR REPLACE TABLE ordenes_cuarentena AS SELECT * FROM df_cuarentena")

        total_db = con.execute("SELECT COUNT(*) FROM ordenes_limpias").fetchone()[0]
        logging.info(f"Carga finalizada. Filas verificadas en 'ordenes_limpias': {total_db}")


if __name__ == "__main__":
    configurar_logs()
    logging.info("Inicio de la ingesta")
    try:
        df_crudo = leer_csv()
        df_limpio, df_cuarentena = limpiar_datos(df_crudo)
        cargar_a_duckdb(df_limpio, df_cuarentena)
        logging.info("Pipeline finalizado exitosamente.")
    except Exception as e:
        logging.critical(f"Error en el proceso: {e}")
        sys.exit(1)