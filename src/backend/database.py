"""Motor y sesiones de base de datos."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

from .config import settings

_ES_SQLITE = settings.DATABASE_URL.startswith("sqlite")

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if _ES_SQLITE else {},
    pool_pre_ping=not _ES_SQLITE,
)
SessionLocal = sessionmaker(autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db
