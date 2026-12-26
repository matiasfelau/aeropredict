"""Carga en la base los CSV que genera el pipeline de datos."""

import logging
from datetime import date
from typing import Any

import pandas as pd
from sqlalchemy import insert, update
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Aeropuerto, ReporteCalidad, Ruta, RutaAerolinea

logger = logging.getLogger("uvicorn.error")

CLAVE_RUTA = ["anio", "mes", "ruta", "clasificacion_vuelo"]
METRICAS = ["pasajeros", "asientos", "vuelos", "factor_ocupacion"]
UBICACION = ["origen_localidad", "origen_provincia", "destino_localidad", "destino_provincia"]
DATOS_AEROPUERTO = ["nombre", "localidad", "provincia", "pais", "latitud", "longitud"]


def cargar_datos_desde_pipeline(db: Session) -> dict[str, Any]:
    """
    Agrega las filas nuevas de los CSV y actualiza las que ya existen.

    Todo se guarda en una sola transacción: si algo falla no queda nada a medias, y
    el motivo se devuelve en ``errores``.
    """
    resultado = {
        "exitoso": True,
        "rutas_nuevas": 0,
        "rutas_actualizadas": 0,
        "aeropuertos_nuevos": 0,
        "aeropuertos_actualizados": 0,
        "errores": [],
    }

    try:
        rutas = _leer_csv("base_mensual_ruta.csv")
        aeropuertos = _leer_csv("aeropuertos_limpio.csv")

        resultado["rutas_nuevas"], resultado["rutas_actualizadas"] = _cargar_rutas(db, rutas)
        aerolineas = _cargar_rutas_aerolinea(db)
        resultado["aeropuertos_nuevos"], resultado["aeropuertos_actualizados"] = (
            _cargar_aeropuertos(db, aeropuertos)
        )
        _registrar_carga(db, rutas, aerolineas)

        db.commit()
        logger.info("Carga completa: %s", resultado)
    except Exception as error:
        db.rollback()
        logger.exception("Falló la carga de datos")
        resultado.update(exitoso=False, errores=[str(error)])

    return resultado


def _leer_csv(nombre: str) -> pd.DataFrame:
    """Lee un entregable del pipeline. Las rutas internacionales no tienen provincia."""
    df = pd.read_csv(settings.DATA_PROCESSED_PATH / nombre)
    provincias = [columna for columna in df.columns if columna.endswith("provincia")]
    return df.astype({columna: "object" for columna in provincias}).fillna(
        {columna: "" for columna in provincias}
    )


def _guardar(db: Session, modelo, filas: list[dict], ids: dict, clave) -> tuple[int, int]:
    """Inserta las filas cuya clave no está en ``ids`` y actualiza las demás."""
    nuevas = [fila for fila in filas if clave(fila) not in ids]
    existentes = [{"id": ids[clave(fila)], **fila} for fila in filas if clave(fila) in ids]

    if nuevas:
        db.execute(insert(modelo), nuevas)
    if existentes:
        db.execute(update(modelo), existentes)

    return len(nuevas), len(existentes)


def _ids_de_rutas(db: Session) -> dict[tuple, int]:
    columnas = [getattr(Ruta, nombre) for nombre in CLAVE_RUTA]
    return {tuple(clave): id_ for id_, *clave in db.query(Ruta.id, *columnas)}


def _clave_de_ruta(fila: dict) -> tuple:
    return tuple(fila[nombre] for nombre in CLAVE_RUTA)


def _cargar_rutas(db: Session, df: pd.DataFrame) -> tuple[int, int]:
    filas = df[CLAVE_RUTA + UBICACION + METRICAS].to_dict("records")
    return _guardar(db, Ruta, filas, _ids_de_rutas(db), _clave_de_ruta)


def _cargar_rutas_aerolinea(db: Session) -> int:
    """Carga el desglose por aerolínea, que es opcional. Devuelve cuántas aerolíneas hay."""
    if not (settings.DATA_PROCESSED_PATH / "base_mensual_ruta_aerolinea.csv").exists():
        return 0

    df = _leer_csv("base_mensual_ruta_aerolinea.csv")
    rutas = _ids_de_rutas(db)
    filas = [
        {"ruta_id": rutas[_clave_de_ruta(fila)], **{k: fila[k] for k in ["aerolinea", *METRICAS]}}
        for fila in df.to_dict("records")
        if _clave_de_ruta(fila) in rutas
    ]
    consulta = db.query(RutaAerolinea.id, RutaAerolinea.ruta_id, RutaAerolinea.aerolinea)
    ids = {(ruta_id, aerolinea): id_ for id_, ruta_id, aerolinea in consulta}
    _guardar(db, RutaAerolinea, filas, ids, lambda fila: (fila["ruta_id"], fila["aerolinea"]))

    return int(df["aerolinea"].nunique())


def _cargar_aeropuertos(db: Session, df: pd.DataFrame) -> tuple[int, int]:
    if df.empty:
        return 0, 0

    filas = [
        {"codigo_oaci": fila["codigo"].upper(), **{k: fila[k] for k in DATOS_AEROPUERTO}}
        for fila in df.to_dict("records")
    ]
    ids = {codigo: id_ for id_, codigo in db.query(Aeropuerto.id, Aeropuerto.codigo_oaci)}
    return _guardar(db, Aeropuerto, filas, ids, lambda fila: fila["codigo_oaci"])


def _registrar_carga(db: Session, rutas: pd.DataFrame, aerolineas: int) -> None:
    meses = rutas["anio"] * 12 + rutas["mes"] - 1
    primero, ultimo = (date(int(m) // 12, int(m) % 12 + 1, 1) for m in (meses.min(), meses.max()))
    db.add(
        ReporteCalidad(
            total_registros=len(rutas),
            rutas_unicas=int(rutas["ruta"].nunique()),
            aerolineas_unicas=aerolineas,
            periodo_inicio=primero,
            periodo_fin=ultimo,
        )
    )
