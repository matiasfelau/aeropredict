# Datos

## Fuente

Conectividad Aérea, de la Subsecretaría de Turismo: <https://datos.yvera.gob.ar>. Cada fila resume los vuelos de un día en una ruta, con su aerolínea, pasajeros y asientos. La versión usada tiene 1.048.043 filas y va de enero de 2017 a abril de 2026.

## Pipeline

```bash
pip install -r requirements-dev.txt
python -m src.pipeline                  # descarga los CSV de origen (cientos de MB) y procesa todo
python -m src.pipeline --no-descarga    # usa los que ya están en data/raw/
```

| Módulo | Qué hace |
|---|---|
| `config.py` | URLs, nombres de columnas y umbrales |
| `descarga.py` | Descarga con caché local |
| `texto.py` | Normaliza nombres para poder cruzar vuelos con aeropuertos |
| `limpieza.py` | Aplica las reglas de limpieza y cuenta lo que descarta cada una |
| `agregacion.py` | Arma las bases mensuales y la de aeropuertos |
| `reporte.py` | Escribe [`reports/calidad_datos.md`](../reports/calidad_datos.md) |

## Resultado

| Archivo | Contenido | Filas |
|---|---|---:|
| `base_mensual_ruta.csv` | Una fila por año, mes, ruta y clasificación | 37.402 |
| `base_mensual_ruta_aerolinea.csv` | Lo mismo, abierto por aerolínea | 58.201 |
| `aeropuertos_limpio.csv` | Aeropuertos argentinos con coordenadas | 49 |
| `base_limpia_diaria.parquet` | Base diaria limpia. No se versiona por su tamaño | 1.026.877 |

## Decisiones

- El factor de ocupación mensual es la suma de pasajeros sobre la suma de asientos, no el promedio de los factores diarios.
- «A - B» y «B - A» son rutas distintas.
- Solo se usan vuelos regulares. Es la única regla que descarta filas: 21.166 vuelos.
- Cerca del 21 % de los registros no tiene provincia de origen o destino, porque son localidades de otros países.
- Se considera baja una ocupación menor al 60 % y elevada una de 85 % o más.

El análisis exploratorio está en [`notebooks/01_eda.ipynb`](../notebooks/01_eda.ipynb) y sus gráficos en [`reports/figuras/`](../reports/figuras).
