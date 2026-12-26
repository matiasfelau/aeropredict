"""Dependencias compartidas por los endpoints."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .auth import verify_token
from .database import get_db
from .models import Usuario

security = HTTPBearer()


def get_current_usuario(
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(security)],
) -> Usuario:
    """Usuario dueño del token. Responde 401 si el token no sirve o el usuario está inactivo."""
    username = verify_token(credentials.credentials)
    usuario = username and db.query(Usuario).filter(Usuario.username == username).first()

    if not usuario or not usuario.activo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido o expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return usuario
