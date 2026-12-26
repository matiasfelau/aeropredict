# AeroPredict Argentina

Análisis de la conectividad aérea argentina entre 2017 y 2026: un pipeline que limpia más de un millón de registros públicos, un modelo que estima la demanda de cada ruta, una API y un panel web.

> **In English:** Argentine air traffic analytics built on open government data. A pandas pipeline cleans over one million records, a scikit-learn model estimates monthly demand per route, and a FastAPI and PostgreSQL backend serves a React dashboard. The whole stack starts with one Docker Compose command.

![Panel principal: rutas con más pasajeros y alertas de ocupación](docs/dashboard.png)

## Qué permite ver

- Rutas por mes, con pasajeros, asientos, vuelos, factor de ocupación y desglose por aerolínea.
- Rankings por mes o por año, evolución de una ruta y participación de cada aerolínea.
- Alertas de las rutas que en el último mes quedaron con ocupación baja o elevada.
- Estimación de pasajeros y de ocupación para una ruta y un mes futuros, desde la API.

![Evolución de pasajeros y ocupación de una ruta en 60 meses](docs/tendencias.png)

## Cómo está hecho

```mermaid
flowchart LR
    fuente["Datos abiertos<br/>datos.yvera.gob.ar"] --> pipeline["Pipeline<br/>src/"]
    pipeline --> csv["Bases mensuales<br/>data/processed/"]
    csv --> modelo["Modelo de demanda<br/>src/ia/"]
    csv --> api["API FastAPI<br/>src/backend/"]
    modelo --> api
    api <--> db[("PostgreSQL")]
    api --> web["Panel React<br/>frontend/"]
```

- **Datos:** pandas. El proceso y las decisiones están en [docs/datos.md](docs/datos.md).
- **Modelo:** scikit-learn, `HistGradientBoostingRegressor` con `TargetEncoder` para las más de mil rutas.
- **API:** FastAPI, SQLAlchemy y JWT para la sección de administración.
- **Panel:** React, TypeScript, Vite y Recharts.

## Cómo correrlo

```bash
docker compose up --build
```

La primera vez entrena el modelo y carga los datos, que ya vienen procesados en el repositorio.

| Servicio | Dirección |
|---|---|
| Panel | <http://localhost:3000> |
| API y su documentación interactiva | <http://localhost:8000/docs> |

El usuario de administración es `admin` con clave `admin123`, y se cambia con la variable `ADMIN_PASSWORD`. Los puertos se publican solo en la propia máquina.

<details>
<summary>Sin Docker</summary>

Hace falta Python 3.12 o posterior y Node.js 22. Sin configurar una base usa un archivo SQLite.

```bash
pip install -r requirements.txt
python -m uvicorn src.backend.main:app
```

```bash
cd frontend
npm ci
npm run dev
```

Las variables disponibles están en [`.env.example`](.env.example).

</details>

## El modelo

Estima el factor de ocupación de una ruta en un mes; multiplicado por los asientos ofrecidos da los pasajeros. Se entrena con los datos hasta 2024, sin los meses de la pandemia, y se evalúa con los de 2025 y 2026, que no vio.

| | Modelo | Regla simple |
|---|---:|---:|
| Error absoluto medio, en pasajeros por ruta y mes | 416 | 448 |
| R² | 0,9944 | 0,9937 |

La regla simple es multiplicar los asientos por la ocupación histórica de la ruta. Que esté tan cerca muestra que la oferta de asientos ya explica casi todo el volumen: el modelo reduce el error en un 7 %. El detalle está en [reports/ia_model_metrics.md](reports/ia_model_metrics.md) y se regenera con `python -m src.ia.train_model`.

Ejemplo de consulta:

```bash
curl -X POST http://localhost:8000/api/prediccion/ocupacion \
  -H "Content-Type: application/json" \
  -d '{"origen_localidad": "Ciudad de Buenos Aires", "destino_localidad": "San Carlos de Bariloche",
       "anio": 2026, "mes": 7, "clasificacion_vuelo": "cabotaje"}'
```

## Pruebas

```bash
pip install -r requirements-dev.txt
python -m pytest
```

## Alcance

- La predicción está disponible en la API, pero el panel no tiene una pantalla para usarla.
- Para estimar un mes hay que suponer cuántos asientos se van a ofrecer; si no se indican, se toma el promedio histórico de la ruta.
- Los datos llegan hasta abril de 2026. Para sumar meses hay que correr el pipeline y usar «Recargar datos» en la administración.

Trabajo grupal de 2026 para Ingeniería en Informática, UADE.
