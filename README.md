# Pipeline de Ingesta y Calidad de Datos — PERÚ COMPRAS
![CI - Pruebas Unitarias](https://github.com/Erick2511xd/ingesta-peru-compras-python/actions/workflows/ci.yml/badge.svg)

Pipeline ETL automatizado en Python para extraer, limpiar, validar y cargar órdenes de compra electrónicas de **PERÚ COMPRAS** hacia una base de datos analítica local (**DuckDB**), implementando separación de datos en cuarentena, observabilidad mediante `logging` y pruebas unitarias con `pytest`.

## Arquitectura del Proyecto

```text
├── data/
│   ├── raw/                  # Archivos CSV crudos de entrada (ignorados en Git)
│   └── peru_compras.duckdb   # Base de datos analítica generada (ignorada en Git)
├── logs/
│   └── ingesta.log           # Bitácora de auditoría con fecha, hora y niveles de alerta
├── src/
│   └── ingesta.py            # Lógica principal de extracción, calidad y carga (ETL)
├── tests/
│   └── test_ingesta.py       # Pruebas unitarias automatizadas con pytest
├── .gitignore
└── requirements.txt
```

## Reglas de Calidad y Transformación Implementadas

1. **Estandarización de Esquema:** Normalización de encabezados eliminando tildes y espacios hacia formato `snake_case`.
2. **Deduplicación:** Eliminación de registros duplicados por `orden_electronica` conservando la última aparición registrada en los archivos consolidados (`keep="last"`).
3. **Validación de Formato Tributario (RUC):** Verificación mediante expresión regular (`^(10|20)\d{9}$`) para validar que proveedores y entidades cuenten con 11 dígitos e inicien con prefijo válido de persona natural (10) o jurídica (20) en Perú.
4. **Integridad Financiera:** Conversión de tipos numéricos (`sub_total`, `igv`, `total`) y descarte de órdenes con montos iguales o menores a cero.
5. **Patrón Cuarentena:** Los registros válidos se cargan en la tabla `ordenes_limpias`, mientras que los defectuosos se aíslan en `ordenes_cuarentena` para auditoría sin detener el pipeline.

## Cómo ejecutar el proyecto

1. **Clonar el repositorio y activar el entorno virtual:**
   ```bash
   git clone https://github.com/Erick2511xd/ingesta-peru-compras-python.git
   cd ingesta-peru-compras-python
   python -m venv .venv
   .venv\Scripts\activate
   ```

2. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Ejecutar las pruebas unitarias:**
   ```bash
   python -m pytest -v
   ```

4. **Ejecutar el pipeline de ingesta:**
   *(Colocar previamente los archivos `.csv` de PERÚ COMPRAS dentro de `data/raw/`)*
   ```bash
   python src/ingesta.py
   ```
