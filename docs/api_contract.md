# Contrato de la API

La interfaz Vue se comunica únicamente con FastAPI. La URL base local es
`http://localhost:8000/api`; el frontend puede cambiarla con
`VITE_API_URL` (ver `frontend/.env.example`). Las respuestas y solicitudes usan
JSON cuando corresponde.

## Búsquedas

Todos los endpoints de búsqueda aceptan `query` (obligatorio, 1–500
caracteres), `page` (desde 1) y `page_size` (1–100, predeterminado 10).
La respuesta estándar es:

```json
{
  "query": "energías renovables",
  "total_results": 23,
  "page": 1,
  "page_size": 10,
  "results": [
    {
      "id": "https://ejemplo.gob.mx/recurso",
      "url": "https://ejemplo.gob.mx/recurso",
      "title": "Recurso de ejemplo",
      "snippet": "Fragmento del documento...",
      "score": 1.25
    }
  ],
  "facets": {},
  "suggestions": [],
  "correction": null
}
```

Los valores de `results`, `facets`, `suggestions` y `correction` dependen del
índice y de la implementación del motor de búsqueda. La interfaz no sustituye
un error del servicio con resultados simulados.

| Método y ruta | Parámetros adicionales | Descripción |
|---|---|---|
| `GET /api/search` | `sort_by=relevance\|date`, `category` y `domain` repetibles, `language` | Búsqueda general; incluye facetas si el motor las devuelve. |
| `GET /api/search/boolean` | `operator=AND\|OR\|NOT` | Búsqueda booleana. |
| `GET /api/search/weighted` | `title_weight`, `description_weight`, `content_weight` (0–20) | Relevancia ponderada por campo; al menos un peso debe ser positivo. |
| `GET /api/search/facets` | `category` y `domain` repetibles, `language` | Búsqueda facetada con filtros opcionales. |

Ejemplo:

```text
GET http://localhost:8000/api/search?query=energ%C3%ADa&page=1&page_size=10&category=ciencia
```

Las búsquedas booleana y ponderada no aceptan filtros adicionales en la API
actual. Para filtros, usa la búsqueda general o la búsqueda facetada.

## Sugerencias y corrección

| Método y ruta | Parámetros | Respuesta |
|---|---|---|
| `GET /api/search/suggestions` | `prefix` (1–200), `limit` (1–20; predeterminado 10) | `{"suggestions":["..."]}` |
| `GET /api/search/spellcheck` | `query` (1–500) | `{"original_query":"...","corrections":[],"suggested_query":null,"has_correction":false}` |

Estas funciones requieren que los handlers/components `suggest` y SpellCheck
estén configurados en Solr. Si no existen, FastAPI devuelve un error HTTP; la
interfaz informa que las sugerencias no están disponibles.

## Salud y crawler

`GET /api/health` informa el estado de FastAPI y la conexión a Solr. Un backend
accesible con Solr desconectado puede responder `status: "degraded"`.

`POST /api/crawler/run` recibe:

```json
{
  "start_urls": ["https://www.gob.mx/"],
  "max_pages": 10,
  "max_depth": 1
}
```

El endpoint está deshabilitado de forma predeterminada
(`ENABLE_CRAWLER_API=false`). Para habilitarlo, establece
`ENABLE_CRAWLER_API=true` y limita `CRAWLER_ALLOWED_HOSTS` a una lista separada
por comas de hosts permitidos. El servidor rechaza dominios fuera de esa lista.

## Ejecución local

1. Ajusta las variables de backend tomando `backend/.env.example` como
   referencia y expórtalas al proceso o configúralas en el entorno de ejecución.
   FastAPI no carga automáticamente un archivo `.env`.
2. Ejecuta FastAPI en `http://localhost:8000`.
3. Copia `frontend/.env.example` a `frontend/.env` si la API usa otra URL;
   Vite carga este archivo automáticamente.
4. Ejecuta Vite desde `frontend/`; su origen predeterminado es
   `http://localhost:5173`, permitido por `CORS_ORIGINS`.

El frontend requiere que la API, Solr y las funciones de búsqueda de
`backend/app/search/search_engine.py` estén implementadas y configuradas. Si
falta el motor, la API responde `503` explícitamente.
