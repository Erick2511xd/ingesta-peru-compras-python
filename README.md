# Pipeline de Ingesta y Calidad de Datos — PERÚ COMPRAS
![CI - Pruebas Unitarias](https://github.com/Erick2511xd/ingesta-peru-compras-python/actions/workflows/ci.yml/badge.svg)

Pipeline ETL automatizado en Python para extraer, limpiar, validar y cargar órdenes de compra electrónicas de **PERÚ COMPRAS** hacia una base de datos analítica local (**DuckDB**), implementando separación de datos en cuarentena, observabilidad mediante `logging` y pruebas unitarias con `pytest`.

## Arquitectura del Proyecto

```text
├── .github/workflows/
│   └── ci.yml                # Integración continua: ejecuta pytest en cada push
├── data/
│   ├── raw/                  # Archivos CSV crudos de entrada (ignorados en Git)
│   ├── sample/               # CSV de muestra para probar sin datos reales
│   └── peru_compras.duckdb   # Base de datos analítica generada (ignorada en Git)
├── logs/
│   └── ingesta.log           # Bitácora de auditoría con fecha, hora y niveles de alerta
├── src/
│   └── ingesta.py            # Lógica principal de extracción, calidad y carga (ETL)
├── tests/
│   └── test_ingesta.py       # Pruebas unitarias y de punta a punta con pytest
├── .gitignore
└── requirements.txt
```

## Reglas de Calidad y Transformación Implementadas

1. **Estandarización de Esquema:** Normalización de encabezados eliminando tildes y espacios hacia formato `snake_case`.
2. **Deduplicación:** Eliminación de registros duplicados por `orden_electronica` conservando la última aparición registrada en los archivos consolidados (`keep="last"`).
3. **Validación de Formato Tributario (RUC):** Verificación mediante expresión regular (`^(10|20)\d{9}$`) para validar que proveedores y entidades cuenten con 11 dígitos e inicien con prefijo válido de persona natural (10) o jurídica (20) en Perú.
4. **Integridad Financiera:** Conversión de tipos numéricos (`sub_total`, `igv`, `total`) y descarte de órdenes con total no numérico o con montos iguales o menores a cero.
5. **Consistencia del IGV:** Verificación de que `sub_total + igv` coincida con `total`, con una tolerancia de 0.05 soles por redondeo (`TOLERANCIA_IGV`).
6. **Patrón Cuarentena:** Los registros válidos se cargan en la tabla `ordenes_limpias`, mientras que los defectuosos se aíslan en `ordenes_cuarentena` junto con la columna `motivo_rechazo` (puede incluir varios motivos), para auditoría sin detener el pipeline.

## Resultado con datos reales

Ejecución sobre 3 archivos mensuales de PERÚ COMPRAS (agosto a octubre de 2026): 17,623 órdenes consolidadas, 17,623 válidas y 0 en cuarentena.

## Manejo de errores

Si el pipeline falla (por ejemplo, si no hay archivos CSV en `data/raw/`), registra el error en nivel `CRITICAL` y termina con código de salida `1`, lo que permite detectar el fallo desde un programador de tareas o un pipeline de CI.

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
   *(No requiere datos reales: el test de punta a punta usa el CSV de `data/sample/`, con 8 filas que producen 4 registros válidos, 3 en cuarentena y 1 duplicado eliminado.)*

4. **Ejecutar el pipeline de ingesta:**
   *(Colocar previamente los archivos `.csv` de PERÚ COMPRAS dentro de `data/raw/`)*
   ```bash
   python src/ingesta.py
   ```

## Decisiones de diseño y limitaciones

- **Carga completa, no incremental:** cada ejecución recrea las tablas (`CREATE OR REPLACE`). Es idempotente y simple, pero con grandes volúmenes convendría una carga incremental o un upsert.
- **Deduplicación por orden de lectura:** `keep="last"` conserva la última fila según el orden de los archivos, no según una fecha de actualización.
- **RUC validado solo por formato:** no se verifica el dígito verificador ni la existencia en SUNAT.
- **Codificación fija:** los CSV se leen con `latin-1`, que es la que usan los reportes de PERÚ COMPRAS.
- **Tolerancia del IGV:** 0.05 soles, configurable con la constante `TOLERANCIA_IGV`.