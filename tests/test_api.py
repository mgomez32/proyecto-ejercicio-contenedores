"""Tests de la API de estudiantes.

Requieren los contenedores levantados (docker compose up -d --build).
Ejecutar desde la raíz del proyecto:  python -m pytest tests -v
"""
import json
import os
from pathlib import Path

import pytest
import requests

BASE_URL = os.getenv("API_URL", "http://localhost:8080")
URL = f"{BASE_URL}/estudiantes"
DATOS = Path(__file__).resolve().parent.parent / "datos.json"


def cargar_datos():
    with open(DATOS, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def estudiantes_creados():
    """Crea los estudiantes de datos.json y los borra al terminar el test."""
    creados = []
    for estudiante in cargar_datos():
        r = requests.post(URL, json=estudiante)
        assert r.status_code == 201, r.text
        creados.append(r.json())
    yield creados
    for e in creados:
        requests.delete(f"{URL}/{e['id_estudiante']}")


# ---------------------------------------------------------------------------
# POST /estudiantes
# ---------------------------------------------------------------------------
def test_crear_estudiantes(estudiantes_creados):
    datos = cargar_datos()
    assert len(estudiantes_creados) == len(datos)
    for creado, original in zip(estudiantes_creados, datos):
        assert isinstance(creado["id_estudiante"], int)
        assert creado["nombre"] == original["nombre"]
        assert creado["apellidos"] == original["apellidos"]
        assert creado["email"] == original["email"]


@pytest.mark.parametrize(
    "payload, campo",
    [
        ({"nombre": 123, "apellidos": "Pérez", "email": "a@example.com"}, "nombre"),
        ({"nombre": "Ana", "apellidos": 456, "email": "a@example.com"}, "apellidos"),
        ({"nombre": "Ana", "apellidos": "Pérez", "email": "no-es-un-email"}, "email"),
        ({"nombre": "", "apellidos": "Pérez", "email": "a@example.com"}, "nombre"),
        ({"apellidos": "Pérez", "email": "a@example.com"}, "nombre"),
    ],
    ids=["nombre_numerico", "apellidos_numerico", "email_invalido", "nombre_vacio", "falta_nombre"],
)
def test_crear_estudiante_invalido_devuelve_422(payload, campo):
    r = requests.post(URL, json=payload)
    assert r.status_code == 422
    campos_con_error = [err["loc"][-1] for err in r.json()["detail"]]
    assert campo in campos_con_error


# ---------------------------------------------------------------------------
# GET /estudiantes
# ---------------------------------------------------------------------------
def test_listar_estudiantes(estudiantes_creados):
    r = requests.get(URL)
    assert r.status_code == 200
    ids_listados = {e["id_estudiante"] for e in r.json()}
    for e in estudiantes_creados:
        assert e["id_estudiante"] in ids_listados


# ---------------------------------------------------------------------------
# GET /estudiantes/{id}
# ---------------------------------------------------------------------------
def test_obtener_estudiante(estudiantes_creados):
    for e in estudiantes_creados:
        r = requests.get(f"{URL}/{e['id_estudiante']}")
        assert r.status_code == 200
        assert r.json() == e


def test_obtener_estudiante_inexistente_devuelve_404():
    r = requests.get(f"{URL}/999999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Estudiante no encontrado"


def test_obtener_estudiante_id_no_numerico_devuelve_422():
    r = requests.get(f"{URL}/abc")
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# DELETE /estudiantes/{id}
# ---------------------------------------------------------------------------
def test_borrar_estudiante(estudiantes_creados):
    id_borrar = estudiantes_creados[0]["id_estudiante"]

    r = requests.delete(f"{URL}/{id_borrar}")
    assert r.status_code == 204

    r = requests.get(f"{URL}/{id_borrar}")
    assert r.status_code == 404


def test_borrar_estudiante_inexistente_devuelve_404():
    r = requests.delete(f"{URL}/999999")
    assert r.status_code == 404
