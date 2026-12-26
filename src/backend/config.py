"""Configuración del backend, tomada de variables de entorno o de un archivo .env."""

import secrets
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from src import config as datos


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "AeroPredict Backend"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api"

    DATABASE_URL: str = "sqlite:///./aeropredict.db"

    # Sin SECRET_KEY se genera una por arranque: las sesiones se pierden al reiniciar.
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30

    # El usuario administrador se crea al arrancar solo si hay contraseña definida.
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str | None = None

    CORS_ORIGINS: list[str] = ["http://localhost:3000"]

    DATA_PROCESSED_PATH: Path = datos.PROCESSED_DIR

    UMBRAL_BAJA_OCUPACION: float = datos.UMBRAL_BAJA_OCUPACION
    UMBRAL_OCUPACION_ELEVADA: float = datos.UMBRAL_OCUPACION_ELEVADA


settings = Settings()
