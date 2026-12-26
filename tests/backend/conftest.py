import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.backend.auth import hash_password
from src.backend.database import Base, get_db
from src.backend.main import app
from src.backend.models import Usuario


@pytest.fixture
def db():
    """Sesión sobre una base en memoria, nueva para cada test."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    with sessionmaker(autoflush=False, bind=engine)() as sesion:
        yield sesion
    engine.dispose()


@pytest.fixture
def client(db):
    """Cliente de la API conectado a la base del test."""
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def usuario_admin(db):
    admin = Usuario(
        username="admin",
        email="admin@test.local",
        password_hash=hash_password("admin123"),
        activo=True,
    )
    db.add(admin)
    db.commit()
    return admin


@pytest.fixture
def headers_admin(client, usuario_admin):
    """Encabezados con el token del administrador."""
    respuesta = client.post("/auth/login", json={"username": "admin", "password": "admin123"})
    return {"Authorization": f"Bearer {respuesta.json()['access_token']}"}
