"""Preparación de la base al arrancar: tablas, administrador y primera carga de datos."""

import logging

from sqlalchemy.orm import Session

from .auth import hash_password
from .config import settings
from .database import Base
from .loaders.load_data import cargar_datos_desde_pipeline
from .models import Ruta, Usuario

logger = logging.getLogger("uvicorn.error")


def preparar_base(db: Session) -> None:
    Base.metadata.create_all(bind=db.get_bind())

    existe = db.query(Usuario).filter(Usuario.username == settings.ADMIN_USERNAME).first()
    if settings.ADMIN_PASSWORD and not existe:
        db.add(
            Usuario(
                username=settings.ADMIN_USERNAME,
                email=f"{settings.ADMIN_USERNAME}@aeropredict.local",
                password_hash=hash_password(settings.ADMIN_PASSWORD),
            )
        )
        db.commit()
        logger.info("Usuario administrador creado: %s", settings.ADMIN_USERNAME)

    if db.query(Ruta.id).first() is None:
        logger.info("Base vacía: cargando los datos de %s", settings.DATA_PROCESSED_PATH)
        resultado = cargar_datos_desde_pipeline(db)
        for error in resultado["errores"]:
            logger.error("No se pudieron cargar los datos: %s", error)
