"""
Router de predicciones.

Endpoints:
- POST /api/prediccion/demanda — pasajeros estimados y nivel de demanda
- POST /api/prediccion/ocupacion — pasajeros estimados y ocupación
- GET /api/modelo/metricas — métricas del modelo
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.ia.predict import obtener_modelo, predecir

from ..database import get_db
from ..schemas import DemandaResponse, ModelMetricasResponse, OcupacionResponse, PrediccionRequest

router = APIRouter()


@router.post("/prediccion/demanda", response_model=DemandaResponse)
def predecir_demanda(payload: PrediccionRequest, db: Annotated[Session, Depends(get_db)]):
    """Estima los pasajeros de una ruta en un mes y clasifica la demanda (Alta, Media, Baja)."""
    return predecir(db, **payload.model_dump())


@router.post("/prediccion/ocupacion", response_model=OcupacionResponse)
def predecir_ocupacion(payload: PrediccionRequest, db: Annotated[Session, Depends(get_db)]):
    """Estima los pasajeros y la ocupación de una ruta en un mes."""
    return predecir(db, **payload.model_dump())


@router.get("/modelo/metricas", response_model=ModelMetricasResponse)
def obtener_metricas_modelo():
    """Métricas del modelo en uso y de la regla simple con la que se compara."""
    return obtener_modelo()[1]
