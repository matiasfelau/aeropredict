"""Predicción de demanda y ocupación para una ruta y un mes."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.backend.config import settings
from src.backend.models import Ruta
from src.ia.train_model import MODEL_PATH, VARIABLES, entrenar, estimar_pasajeros

# Valores para rutas sin historia cuando no se indican asientos ni vuelos.
ASIENTOS_POR_DEFECTO = 3000
VUELOS_POR_DEFECTO = 20

RECOMENDACIONES = {
    "Baja": ("Baja ocupación", "Evaluar promociones o revisar la frecuencia de vuelos."),
    "Media": ("Ocupación normal", "Mantener las frecuencias actuales y monitorear la evolución."),
    "Alta": (
        "Alta demanda esperada",
        "Monitorear la disponibilidad o evaluar un refuerzo de la oferta de asientos.",
    ),
}


@lru_cache(maxsize=1)
def obtener_modelo() -> tuple[Pipeline, dict]:
    """Modelo guardado por ``train_model`` o, si no está, entrenado en el momento."""
    if MODEL_PATH.exists():
        guardado = joblib.load(MODEL_PATH)
        return guardado["modelo"], guardado["metadatos"]
    return entrenar()


def predecir(
    db: Session,
    origen_localidad: str,
    destino_localidad: str,
    anio: int,
    mes: int,
    clasificacion_vuelo: str,
    asientos: int | None = None,
    vuelos: int | None = None,
) -> dict[str, Any]:
    """Estima pasajeros y ocupación. Lo que no se indique se toma del promedio histórico."""
    ruta = f"{origen_localidad} - {destino_localidad}"
    de_la_ruta = (Ruta.ruta == ruta, Ruta.clasificacion_vuelo == clasificacion_vuelo)

    if asientos is None or vuelos is None:
        promedio = db.query(func.avg(Ruta.asientos), func.avg(Ruta.vuelos)).filter(*de_la_ruta).one()
        asientos_medios, vuelos_medios = promedio
        if asientos is None:
            asientos = round(asientos_medios or ASIENTOS_POR_DEFECTO)
        if vuelos is None:
            vuelos = round(vuelos_medios or VUELOS_POR_DEFECTO)

    modelo, _ = obtener_modelo()
    entrada = pd.DataFrame(
        [[anio, mes, ruta, clasificacion_vuelo, asientos, vuelos]], columns=VARIABLES
    )
    pasajeros = round(float(estimar_pasajeros(modelo, entrada).iloc[0]))
    ocupacion = pasajeros / asientos if asientos else 0.0

    if ocupacion < settings.UMBRAL_BAJA_OCUPACION:
        nivel_ocupacion = "Baja"
    elif ocupacion < settings.UMBRAL_OCUPACION_ELEVADA:
        nivel_ocupacion = "Media"
    else:
        nivel_ocupacion = "Alta"
    alerta, recomendacion = RECOMENDACIONES[nivel_ocupacion]

    return {
        "ruta": ruta,
        "pasajeros_predichos": pasajeros,
        "asientos": asientos,
        "ocupacion_predicha": round(ocupacion, 4),
        "nivel_demanda": _nivel_demanda(db, pasajeros, de_la_ruta, clasificacion_vuelo),
        "nivel_ocupacion": nivel_ocupacion,
        "alerta": alerta,
        "recomendacion": recomendacion,
    }


def _nivel_demanda(db: Session, pasajeros: int, de_la_ruta: tuple, clasificacion: str) -> str:
    """Compara con los terciles de la ruta o, si tiene poca historia, de su clasificación."""
    historia = db.query(Ruta.pasajeros).filter(*de_la_ruta).all()
    if len(historia) < 5:
        historia = db.query(Ruta.pasajeros).filter(Ruta.clasificacion_vuelo == clasificacion).all()

    bajo, alto = np.percentile(historia, [33.3, 66.7]) if len(historia) >= 5 else (1000, 5000)
    if pasajeros < bajo:
        return "Baja"
    return "Media" if pasajeros < alto else "Alta"
