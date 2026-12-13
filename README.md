#.
# API CRUD de estudiantes con FastAPI, PostgreSQL y Docker Compose

API CRUD de estudiantes de un máster desarrollada con FastAPI y Docker Compose, con PostgreSQL como base de datos.

## Requisitos previos

- Docker con Docker Compose

## Instalación y ejecución

### 1. Construir y ejecutar los contenedores

```bash
docker compose up -d --build
```

Construye la imagen de la aplicación a partir de `app/Dockerfile` y levanta los dos contenedores. La aplicación espera a que la base de datos esté lista (`healthcheck`).

### 2. Verificar que los servicios están corriendo

```bash
docker compose ps
```

### 3. Ver los logs

```bash
# Todos los logs
docker compose logs

# Logs de un servicio
docker compose logs app
docker compose logs db
```

### 4. Detener los contenedores

```bash
docker compose down
```

### 5. Detener y eliminar el volumen (borra los datos)

```bash
docker compose down -v
```

## Arquitectura

| Servicio | Contenedor | Imagen | Puerto | Red | Volumen |
|---|---|---|---|---|---|
| `app` | `estudiantes-app` | Construida desde `./app` | `8080:8080` | `estudiantes-net` | — |
| `db` | `estudiantes-db` | `postgres:16-alpine` | `5432` (solo en la red) | `estudiantes-net` | `estudiantes-data` |

- La aplicación se conecta a la base de datos usando el **nombre del servicio** `db` como hostname: `postgresql+psycopg2://pontia:pontia@db:5432/master`.
- Los datos de PostgreSQL persisten en el volumen con nombre `estudiantes-data`.
- Los dos contenedores se comunican a través de la red personalizada `estudiantes-net`.

## Endpoints de la API

La API está disponible en `http://localhost:8080`.

| Método | Ruta | Descripción | Códigos |
|---|---|---|---|
| `GET` | `/estudiantes` | Lista todos los estudiantes | 200 |
| `GET` | `/estudiantes/{id}` | Obtiene un estudiante por id | 200, 404 si no existe, 422 si el id no es numérico |
| `POST` | `/estudiantes` | Crea un estudiante | 201, 422 si los datos no son válidos |
| `DELETE` | `/estudiantes/{id}` | Elimina un estudiante por id | 204, 404 si no existe |

Cuerpo de `POST /estudiantes`:

```json
{
  "nombre": "Ana",
  "apellidos": "García López",
  "email": "ana.garcia@example.com"
}
```

- `nombre` y `apellidos`: texto no vacío (un número devuelve 422).
- `email`: correo electrónico válido.
- `id_estudiante` lo genera la base de datos.

## Documentación interactiva

- **Swagger UI**: `http://localhost:8080/docs`
- **ReDoc**: `http://localhost:8080/redoc`

## Logging

La aplicación escribe en stdout, así que los logs se ven con `docker compose logs app`. Se registran:

- La conexión a la base de datos al arrancar (host, puerto y base).
- Cada petición HTTP (método, ruta, código y duración).
- Las operaciones de creación, lectura y eliminación.
- Los errores: entidades no encontradas (404), validaciones fallidas (422), errores de base de datos y errores inesperados.

## Tests

Con los contenedores levantados, desde la raíz del proyecto:

```bash
pip install -r tests/requirements.txt
python -m pytest tests -v
```

Los tests crean los estudiantes de `datos.json`, prueban los cuatro endpoints y sus errores, y borran lo creado al terminar.

## Estructura del proyecto

```
├── docker-compose.yml      # servicios app y db, red y volumen
├── README.md
├── .gitignore
├── datos.json              # estudiantes de ejemplo para los tests
├── app/
│   ├── Dockerfile          # imagen de la aplicación
│   ├── .dockerignore
│   ├── requirements.txt    # dependencias de Python
│   └── main.py             # aplicación FastAPI
└── tests/
    ├── requirements.txt
    └── test_api.py         # tests automatizados (pytest)
```
