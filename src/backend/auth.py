"""Contraseñas y tokens JWT."""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from sqlalchemy.orm import Session

from .config import settings
from .models import Usuario


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())


def create_access_token(username: str) -> str:
    expira = datetime.now(UTC) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": username, "exp": expira}, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )


def verify_token(token: str) -> str | None:
    """Devuelve el nombre de usuario del token, o None si es inválido o venció."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]).get("sub")
    except jwt.InvalidTokenError:
        return None


def authenticate_usuario(db: Session, username: str, password: str) -> Usuario | None:
    usuario = db.query(Usuario).filter(Usuario.username == username).first()
    if usuario is None or not usuario.activo:
        return None
    return usuario if verify_password(password, usuario.password_hash) else None
