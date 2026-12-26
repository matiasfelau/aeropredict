"""
Router de reportes y análisis.

Endpoints:
- GET /api/reportes/ocupacion — ocupación por ruta en un período
- GET /api/reportes/tendencias — tendencias de una ruta
- GET /api/reportes/alertas — rutas con ocupación baja/elevada
- GET /api/reportes/top-rutas — rutas con mayor tráfico
- GET /api/reportes/aerolineas — participación por aerolínea
"""

from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, desc, func, or_
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Ruta, RutaAerolinea
from ..schemas import (
    OcupacionPorRuta,
    TendenciaRuta,
    AlertaOcupacion,
    RutaTopTrafic,
    ParticipacionAerolinea,
    PaginatedResponse,
)

router = APIRouter()


@router.get("/ocupacion", response_model=PaginatedResponse)
def reportar_ocupacion(
    db: Annotated[Session, Depends(get_db)],
    anio: int = Query(..., ge=2017),
    mes: int = Query(..., ge=1, le=12),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """
    Reporte de ocupación por ruta en un período específico.

    Query params:
    - anio: Año (requerido)
    - mes: Mes (requerido)
    - limit: Número de resultados (default 50)
    - offset: Desplazamiento (default 0)

    Returns:
        PaginatedResponse con lista de OcupacionPorRuta
    """
    query = db.query(Ruta).filter(
        (Ruta.anio == anio) & (Ruta.mes == mes)
    )

    total = query.count()
    items = query.order_by(desc(Ruta.pasajeros), Ruta.id).offset(offset).limit(limit).all()

    ocupaciones = [
        OcupacionPorRuta(
            ruta=item.ruta,
            anio=item.anio,
            mes=item.mes,
            factor_ocupacion=item.factor_ocupacion,
            pasajeros=item.pasajeros,
            asientos=item.asientos,
            vuelos=item.vuelos,
        )
        for item in items
    ]

    return PaginatedResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=ocupaciones,
    )


@router.get("/tendencias", response_model=list[TendenciaRuta])
def obtener_tendencias(
    db: Annotated[Session, Depends(get_db)],
    ruta: str = Query(..., min_length=1),
    meses: int = Query(12, ge=1, le=60),
):
    """
    Evolución mensual de una ruta en los últimos N meses con datos.

    La búsqueda es parcial: si el texto coincide con varias rutas, cada mes suma los
    pasajeros y asientos de todas ellas.

    Query params:
    - ruta: Nombre de la ruta o parte de él (requerido)
    - meses: Número de meses a consultar (default 12, max 60)

    Returns:
        Lista de TendenciaRuta ordenada cronológicamente
    """
    items = (
        db.query(
            Ruta.anio,
            Ruta.mes,
            func.sum(Ruta.pasajeros).label("pasajeros"),
            func.sum(Ruta.asientos).label("asientos"),
        )
        .filter(Ruta.ruta.ilike(f"%{ruta}%"))
        .group_by(Ruta.anio, Ruta.mes)
        .order_by(desc(Ruta.anio), desc(Ruta.mes))
        .limit(meses)
        .all()
    )

    if not items:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontraron datos para la ruta '{ruta}'",
        )

    return [
        TendenciaRuta(
            anio=item.anio,
            mes=item.mes,
            factor_ocupacion=item.pasajeros / item.asientos if item.asientos else 0,
            pasajeros=item.pasajeros,
            asientos=item.asientos,
        )
        for item in reversed(items)
    ]


@router.get("/alertas", response_model=list[AlertaOcupacion])
def obtener_alertas(
    db: Annotated[Session, Depends(get_db)],
    limite: int = Query(100, ge=1, le=1000),
):
    """
    Rutas del último mes cargado con ocupación baja (< UMBRAL_BAJA_OCUPACION) o
    elevada (>= UMBRAL_OCUPACION_ELEVADA).

    Query params:
    - limite: Número máximo de alertas a retornar (default 100)

    Returns:
        Lista de AlertaOcupacion ordenada por factor de ocupación
    """
    ultimo = db.query(Ruta.anio, Ruta.mes).order_by(desc(Ruta.anio), desc(Ruta.mes)).first()
    if ultimo is None:
        return []

    baja = Ruta.factor_ocupacion < settings.UMBRAL_BAJA_OCUPACION
    elevada = Ruta.factor_ocupacion >= settings.UMBRAL_OCUPACION_ELEVADA
    items = (
        db.query(Ruta)
        .filter(and_(Ruta.anio == ultimo.anio, Ruta.mes == ultimo.mes), or_(baja, elevada))
        .order_by(Ruta.factor_ocupacion, Ruta.id)
        .limit(limite)
        .all()
    )

    alertas = []
    for item in items:
        es_baja = item.factor_ocupacion < settings.UMBRAL_BAJA_OCUPACION
        alertas.append(
            AlertaOcupacion(
                ruta=item.ruta,
                tipo="baja" if es_baja else "elevada",
                factor_ocupacion=item.factor_ocupacion,
                umbral=(
                    settings.UMBRAL_BAJA_OCUPACION
                    if es_baja
                    else settings.UMBRAL_OCUPACION_ELEVADA
                ),
                anio=item.anio,
                mes=item.mes,
            )
        )
    return alertas


@router.get("/top-rutas", response_model=list[RutaTopTrafic])
def obtener_top_rutas(
    db: Annotated[Session, Depends(get_db)],
    periodo: str = Query("mes", pattern="^(mes|anio)$"),
    anio: Optional[int] = Query(None, ge=2017),
    mes: Optional[int] = Query(None, ge=1, le=12),
    limit: int = Query(10, ge=1, le=100),
):
    """
    Obtiene las rutas con mayor tráfico (pasajeros totales).

    Query params:
    - periodo: "mes" (requiere anio y mes) o "anio" (requiere anio)
    - anio: Año (requerido)
    - mes: Mes (requerido si periodo=mes)
    - limit: Número de rutas a retornar (default 10)

    Returns:
        Lista de RutaTopTrafic ordenada por pasajeros totales
    """
    query = db.query(
        Ruta.ruta,
        func.sum(Ruta.pasajeros).label("pasajeros_total"),
        func.sum(Ruta.asientos).label("asientos_total"),
    ).group_by(Ruta.ruta)

    if periodo == "mes":
        if anio is None or mes is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="anio y mes son requeridos cuando periodo=mes",
            )
        query = query.filter((Ruta.anio == anio) & (Ruta.mes == mes))
    elif periodo == "anio":
        if anio is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="anio es requerido cuando periodo=anio",
            )
        query = query.filter(Ruta.anio == anio)

    items = (
        query.order_by(desc("pasajeros_total"))
        .limit(limit)
        .all()
    )

    top_rutas = [
        RutaTopTrafic(
            ruta=item.ruta,
            pasajeros_total=item.pasajeros_total,
            factor_ocupacion_promedio=(
                item.pasajeros_total / item.asientos_total if item.asientos_total else 0
            ),
        )
        for item in items
    ]

    return top_rutas


@router.get("/aerolineas", response_model=list[ParticipacionAerolinea])
def obtener_participacion_aerolineas(
    db: Annotated[Session, Depends(get_db)],
    anio: int = Query(..., ge=2017),
    limit: int = Query(20, ge=1, le=100),
):
    """
    Obtiene la participación de mercado de cada aerolínea en un año.

    Query params:
    - anio: Año (requerido)
    - limit: Número de aerolíneas a retornar (default 20)

    Returns:
        Lista de ParticipacionAerolinea ordenada por pasajeros totales
    """
    total_pasajeros = db.query(func.sum(Ruta.pasajeros)).filter(Ruta.anio == anio).scalar()

    if total_pasajeros is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No se encontraron datos para el año {anio}",
        )

    pasajeros = func.sum(RutaAerolinea.pasajeros)
    items = (
        db.query(
            RutaAerolinea.aerolinea,
            pasajeros.label("pasajeros"),
            func.sum(RutaAerolinea.asientos).label("asientos"),
            func.sum(RutaAerolinea.vuelos).label("vuelos"),
        )
        .join(RutaAerolinea.ruta)
        .filter(Ruta.anio == anio)
        .group_by(RutaAerolinea.aerolinea)
        .order_by(desc(pasajeros), RutaAerolinea.aerolinea)
        .limit(limit)
        .all()
    )

    return [
        ParticipacionAerolinea(
            aerolinea=item.aerolinea,
            pasajeros_total=item.pasajeros,
            vuelos_total=item.vuelos,
            factor_ocupacion_promedio=item.pasajeros / item.asientos if item.asientos else 0,
            porcentaje_mercado=item.pasajeros / total_pasajeros * 100 if total_pasajeros else 0,
        )
        for item in items
    ]
