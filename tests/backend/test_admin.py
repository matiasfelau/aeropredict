"""Tests del arranque y de los endpoints de administración."""

import shutil

import pandas as pd
import pytest

from src import config
from src.backend.config import settings
from src.backend.inicio import preparar_base
from src.backend.models import Ruta, RutaAerolinea, Usuario


@pytest.fixture
def datos_reducidos(tmp_path, monkeypatch):
    """Copia de los entregables reales con solo el último mes, para que la carga sea rápida."""
    for archivo in (config.SALIDA_MENSUAL_RUTA, config.SALIDA_MENSUAL_RUTA_AEROLINEA):
        df = pd.read_csv(archivo)
        df[(df["anio"] == 2026) & (df["mes"] == 4)].to_csv(tmp_path / archivo.name, index=False)
    shutil.copy(config.SALIDA_AEROPUERTOS, tmp_path)
    monkeypatch.setattr(settings, "DATA_PROCESSED_PATH", tmp_path)
    return tmp_path


def test_arranque_carga_datos_y_crea_administrador(db, client, datos_reducidos, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", "una-clave")

    preparar_base(db)
    preparar_base(db)  # un segundo arranque no debe duplicar nada

    assert db.query(Usuario).count() == 1
    assert db.query(Ruta).count() == 399
    assert db.query(RutaAerolinea).count() > 399
    assert client.get("/api/aeropuertos").json()["total"] == 49


def test_sin_clave_no_se_crea_administrador(db, datos_reducidos, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", None)

    preparar_base(db)

    assert db.query(Usuario).count() == 0


def test_rutas_internacionales_quedan_sin_provincia(db, client, datos_reducidos):
    preparar_base(db)

    ruta = db.query(Ruta).filter(Ruta.origen_localidad == "Madrid").first()

    assert client.get(f"/api/rutas/{ruta.id}").json()["origen_provincia"] == ""


def test_alertas_incluyen_ocupacion_baja_y_elevada(db, client, datos_reducidos):
    preparar_base(db)

    tipos = [alerta["tipo"] for alerta in client.get("/api/reportes/alertas?limite=1000").json()]

    assert (tipos.count("baja"), tipos.count("elevada")) == (52, 129)


def test_recarga_informa_el_resultado(client, headers_admin, datos_reducidos):
    primera = client.post("/admin/reload-data", headers=headers_admin).json()
    segunda = client.post("/admin/reload-data", headers=headers_admin).json()
    (datos_reducidos / "base_mensual_ruta.csv").unlink()
    fallida = client.post("/admin/reload-data", headers=headers_admin).json()

    assert (primera["exitoso"], primera["rutas_nuevas"]) == (True, 399)
    assert (segunda["rutas_nuevas"], segunda["rutas_actualizadas"]) == (0, 399)
    assert not fallida["exitoso"] and fallida["errores"]


def test_ultima_carga(client, headers_admin, datos_reducidos):
    client.post("/admin/reload-data", headers=headers_admin)

    datos = client.get("/admin/last-sync", headers=headers_admin).json()

    assert datos["rutas_totales"] == 399
    assert datos["ultimo_sync"].endswith("Z")
    assert datos["reporte_calidad_mas_reciente"]["periodo_fin"] == "2026-04-01"
    assert datos["reporte_calidad_mas_reciente"]["aerolineas_unicas"] > 1


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer inventado"}])
def test_administracion_exige_token(client, headers):
    assert client.get("/admin/last-sync", headers=headers).status_code == 401
