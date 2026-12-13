import logging
import os
import sys
import time
from contextlib import asynccontextmanager
from typing import List

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import Integer, String, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

# ---------------------------------------------------------------------------
# Logging (a stdout, visible con "docker compose logs app")
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("estudiantes-api")

# ---------------------------------------------------------------------------
# Base de datos
# ---------------------------------------------------------------------------
# "db" es el nombre del servicio de base de datos en docker-compose.yml
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://pontia:pontia@db:5432/master")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


class Estudiante(Base):
    __tablename__ = "estudiantes"

    id_estudiante: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    apellidos: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Esquemas Pydantic (validación de entrada y salida)
# ---------------------------------------------------------------------------
class EstudianteCreate(BaseModel):
    # strict: un número no se acepta como texto -> 422
    model_config = ConfigDict(strict=True)

    nombre: str = Field(min_length=1, max_length=100)
    apellidos: str = Field(min_length=1, max_length=150)
    email: EmailStr


class EstudianteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_estudiante: int
    nombre: str
    apellidos: str
    email: str


# ---------------------------------------------------------------------------
# Arranque: comprobar conexión y crear tablas
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    url = make_url(DATABASE_URL)
    logger.info("Conectando a la base de datos en host '%s', puerto %s, base '%s'", url.host, url.port, url.database)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    logger.info("Conexión a la base de datos establecida")
    Base.metadata.create_all(bind=engine)
    logger.info("Tabla 'estudiantes' creada/verificada")
    yield
    logger.info("Aplicación detenida")


app = FastAPI(title="CRUD API Estudiantes", version="1.0.0", lifespan=lifespan)


# ---------------------------------------------------------------------------
# Middleware de trazabilidad: una línea por petición
# ---------------------------------------------------------------------------
@app.middleware("http")
async def log_requests(request: Request, call_next):
    inicio = time.perf_counter()
    response = await call_next(request)
    duracion = (time.perf_counter() - inicio) * 1000
    logger.info("%s %s -> %s (%.1f ms)", request.method, request.url.path, response.status_code, duracion)
    return response


# ---------------------------------------------------------------------------
# Manejo de errores
# ---------------------------------------------------------------------------
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errores = [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")} for e in exc.errors()]
    logger.warning("Validación fallida en %s %s: %s", request.method, request.url.path, errores)
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": errores})


@app.exception_handler(SQLAlchemyError)
async def db_exception_handler(request: Request, exc: SQLAlchemyError):
    logger.error("Error de base de datos en %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": "Error de base de datos"})


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Error inesperado en %s %s", request.method, request.url.path)
    return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content={"detail": "Error interno del servidor"})


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------
@app.get("/")
def root():
    return {"message": "CRUD API Estudiantes"}


@app.get("/estudiantes", response_model=List[EstudianteResponse])
def listar_estudiantes(db: Session = Depends(get_db)):
    """Lista todos los estudiantes."""
    estudiantes = db.query(Estudiante).order_by(Estudiante.id_estudiante).all()
    logger.info("Lectura: listado de estudiantes (%d encontrados)", len(estudiantes))
    return estudiantes


@app.get("/estudiantes/{id_estudiante}", response_model=EstudianteResponse)
def obtener_estudiante(id_estudiante: int, db: Session = Depends(get_db)):
    """Recupera un estudiante por su id."""
    estudiante = db.get(Estudiante, id_estudiante)
    if estudiante is None:
        logger.warning("Lectura: estudiante %d no encontrado", id_estudiante)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado")
    logger.info("Lectura: estudiante %d recuperado", id_estudiante)
    return estudiante


@app.post("/estudiantes", response_model=EstudianteResponse, status_code=status.HTTP_201_CREATED)
def crear_estudiante(datos: EstudianteCreate, db: Session = Depends(get_db)):
    """Crea un estudiante."""
    estudiante = Estudiante(**datos.model_dump())
    db.add(estudiante)
    db.commit()
    db.refresh(estudiante)
    logger.info("Creación: estudiante %d creado (%s)", estudiante.id_estudiante, estudiante.email)
    return estudiante


@app.delete("/estudiantes/{id_estudiante}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_estudiante(id_estudiante: int, db: Session = Depends(get_db)):
    """Borra un estudiante por su id."""
    estudiante = db.get(Estudiante, id_estudiante)
    if estudiante is None:
        logger.warning("Eliminación: estudiante %d no encontrado", id_estudiante)
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Estudiante no encontrado")
    db.delete(estudiante)
    db.commit()
    logger.info("Eliminación: estudiante %d borrado", id_estudiante)
