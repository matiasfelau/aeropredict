"""Entrada de la API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import SessionLocal
from .inicio import preparar_base
from .routers import admin, aeropuertos, auth, prediccion, reportes, rutas


@asynccontextmanager
async def lifespan(_: FastAPI):
    with SessionLocal() as db:
        preparar_base(db)
    yield


app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = settings.API_PREFIX
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(rutas.router, prefix=f"{API}/rutas", tags=["rutas"])
app.include_router(aeropuertos.router, prefix=f"{API}/aeropuertos", tags=["aeropuertos"])
app.include_router(reportes.router, prefix=f"{API}/reportes", tags=["reportes"])
app.include_router(prediccion.router, prefix=API, tags=["prediccion"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])


@app.get("/", tags=["root"])
def root():
    return {"message": "AeroPredict Backend API", "version": settings.APP_VERSION, "docs": "/docs"}


@app.get("/health", tags=["health"])
def health_check():
    return {"status": "ok", "service": "AeroPredict Backend"}
