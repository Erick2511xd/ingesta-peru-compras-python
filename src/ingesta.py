import logging
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
RUTA_LOG = BASE_DIR / "logs" / "ingesta.log"
RUTA_DATA = BASE_DIR / "data" / "raw"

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

def leer_csv():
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

if __name__ == "__main__":
    configurar_logs()
    logging.info("Inicio de la ingesta")
    try:
        df = leer_csv()
        logging.info(f"Columnas detectadas: {list(df.columns)}")
    except Exception as e:
        logging.critical(f"Error en el proceso: {e}")

