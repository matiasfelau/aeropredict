"""Entrenamiento y evaluación del modelo de demanda.

    python -m src.ia.train_model

El modelo estima el factor de ocupación (pasajeros / asientos) de una ruta en un mes;
los pasajeros salen de multiplicarlo por los asientos ofrecidos. Así aprende solo la
parte incierta: los asientos ya explican casi todo el volumen de pasajeros.
"""

from __future__ import annotations

import time
from datetime import datetime

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    r2_score,
    root_mean_squared_error,
)
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import TargetEncoder

from src import config

MODEL_PATH = config.BASE_DIR / "models" / "demand_model.joblib"
REPORTE_PATH = config.REPORTS_DIR / "ia_model_metrics.md"

VARIABLES = ["anio", "mes", "ruta", "clasificacion_vuelo", "asientos", "vuelos"]
CATEGORICAS = ["ruta", "clasificacion_vuelo"]
ULTIMO_ANIO_ENTRENAMIENTO = 2024


def cargar_datos() -> pd.DataFrame:
    """Base mensual por ruta, sin la pandemia (2020-03 a 2021-06), que rompe la estacionalidad."""
    df = pd.read_csv(config.SALIDA_MENSUAL_RUTA)
    periodo = df["anio"] * 100 + df["mes"]
    return df[~periodo.between(202003, 202106)]


def construir_modelo() -> Pipeline:
    # TargetEncoder resume cada ruta en un número (su ocupación media). Son más de mil
    # categorías y HistGradientBoostingRegressor admite hasta 255. El objetivo se declara
    # continuo para que no lo tome como una clasificación con miles de clases.
    codificador = TargetEncoder(
        target_type="continuous", cv=KFold(n_splits=5, shuffle=True, random_state=42)
    )
    return Pipeline(
        [
            (
                "preprocessor",
                ColumnTransformer([("cat", codificador, CATEGORICAS)], remainder="passthrough"),
            ),
            (
                "regressor",
                HistGradientBoostingRegressor(
                    random_state=42, max_iter=200, learning_rate=0.08, max_depth=6
                ),
            ),
        ]
    )


def estimar_pasajeros(modelo: Pipeline, df: pd.DataFrame) -> pd.Series:
    return modelo.predict(df[VARIABLES]).clip(0, 1) * df["asientos"]


def regla_simple(entrenamiento: pd.DataFrame, prueba: pd.DataFrame) -> pd.Series:
    """Referencia sin modelo: asientos ofrecidos por la ocupación histórica de la ruta."""
    totales = entrenamiento.groupby("ruta")[["pasajeros", "asientos"]].sum()
    por_ruta = totales["pasajeros"] / totales["asientos"]
    general = entrenamiento["pasajeros"].sum() / entrenamiento["asientos"].sum()
    return prueba["asientos"] * prueba["ruta"].map(por_ruta).fillna(general)


def medir(reales: pd.Series, estimados: pd.Series) -> dict[str, float]:
    return {
        "mae": round(float(mean_absolute_error(reales, estimados)), 2),
        "rmse": round(float(root_mean_squared_error(reales, estimados)), 2),
        "mape": round(float(mean_absolute_percentage_error(reales, estimados)), 4),
        "r2": round(float(r2_score(reales, estimados)), 4),
    }


def entrenar() -> tuple[Pipeline, dict]:
    """Entrena con los datos hasta 2024 y evalúa con los posteriores, que no vio."""
    df = cargar_datos()
    es_entrenamiento = df["anio"] <= ULTIMO_ANIO_ENTRENAMIENTO
    entrenamiento, prueba = df[es_entrenamiento], df[~es_entrenamiento]

    inicio = time.perf_counter()
    modelo = construir_modelo()
    modelo.fit(
        entrenamiento[VARIABLES],
        entrenamiento["pasajeros"] / entrenamiento["asientos"],
        regressor__sample_weight=entrenamiento["asientos"],
    )
    duracion = time.perf_counter() - inicio

    metadatos = {
        "modelo": "HistGradientBoostingRegressor + TargetEncoder",
        "variable_objetivo": "factor_ocupacion",
        "registros_entrenamiento": len(entrenamiento),
        "registros_prueba": len(prueba),
        **medir(prueba["pasajeros"], estimar_pasajeros(modelo, prueba)),
        "referencia": medir(prueba["pasajeros"], regla_simple(entrenamiento, prueba)),
        "fecha_entrenamiento": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "variables_usadas": VARIABLES,
        "tiempo_entrenamiento_seg": round(duracion, 2),
    }
    return modelo, metadatos


def redactar_reporte(m: dict) -> str:
    ref = m["referencia"]
    return f"""# Métricas del modelo de demanda

> Generado por `python -m src.ia.train_model`.

- **Modelo:** `{m["modelo"]}` (scikit-learn)
- **Estima:** el factor de ocupación; los pasajeros son ese factor por los asientos ofrecidos
- **Variables:** {", ".join(f"`{v}`" for v in m["variables_usadas"])}
- **Entrenamiento:** {m["registros_entrenamiento"]:,} registros hasta {ULTIMO_ANIO_ENTRENAMIENTO}, sin 2020-03 a 2021-06
- **Prueba:** {m["registros_prueba"]:,} registros posteriores

Las métricas se calculan en pasajeros por ruta y mes. La referencia es una regla sin
modelo: los asientos ofrecidos por la ocupación histórica de la ruta.

| Métrica | Modelo | Referencia |
|---|---:|---:|
| Error absoluto medio (MAE) | {m["mae"]:,.1f} | {ref["mae"]:,.1f} |
| Raíz del error cuadrático medio (RMSE) | {m["rmse"]:,.1f} | {ref["rmse"]:,.1f} |
| Error porcentual medio (MAPE) | {m["mape"]:.1%} | {ref["mape"]:.1%} |
| R² | {m["r2"]:.4f} | {ref["r2"]:.4f} |

## Cómo leerlas

- El R² es alto también en la referencia: los asientos ofrecidos ya explican casi todo el
  volumen. Lo que aporta el modelo es la diferencia entre las dos columnas.
- El MAPE lo dominan las rutas con pocos pasajeros por mes, donde un error chico en
  cantidad es grande en porcentaje.
"""


def main() -> None:
    modelo, metadatos = entrenar()

    MODEL_PATH.parent.mkdir(exist_ok=True)
    joblib.dump({"modelo": modelo, "metadatos": metadatos}, MODEL_PATH, compress=3)
    REPORTE_PATH.write_text(redactar_reporte(metadatos), encoding="utf-8")

    print(f"Modelo guardado en {MODEL_PATH}")
    print(f"Reporte guardado en {REPORTE_PATH}")
    print({clave: metadatos[clave] for clave in ("mae", "rmse", "mape", "r2", "referencia")})


if __name__ == "__main__":
    main()
