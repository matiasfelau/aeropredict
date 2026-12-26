# Métricas del modelo de demanda

> Generado por `python -m src.ia.train_model`.

- **Modelo:** `HistGradientBoostingRegressor + TargetEncoder` (scikit-learn)
- **Estima:** el factor de ocupación; los pasajeros son ese factor por los asientos ofrecidos
- **Variables:** `anio`, `mes`, `ruta`, `clasificacion_vuelo`, `asientos`, `vuelos`
- **Entrenamiento:** 28,815 registros hasta 2024, sin 2020-03 a 2021-06
- **Prueba:** 6,231 registros posteriores

Las métricas se calculan en pasajeros por ruta y mes. La referencia es una regla sin
modelo: los asientos ofrecidos por la ocupación histórica de la ruta.

| Métrica | Modelo | Referencia |
|---|---:|---:|
| Error absoluto medio (MAE) | 416.4 | 448.1 |
| Raíz del error cuadrático medio (RMSE) | 879.2 | 935.9 |
| Error porcentual medio (MAPE) | 35.6% | 32.9% |
| R² | 0.9944 | 0.9937 |

## Cómo leerlas

- El R² es alto también en la referencia: los asientos ofrecidos ya explican casi todo el
  volumen. Lo que aporta el modelo es la diferencia entre las dos columnas.
- El MAPE lo dominan las rutas con pocos pasajeros por mes, donde un error chico en
  cantidad es grande en porcentaje.
