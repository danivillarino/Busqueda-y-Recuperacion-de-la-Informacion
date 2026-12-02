# Luma Search

Luma Search es un buscador y sistema de recuperación de información en español.
Utiliza **Apache Solr** para indexar y consultar documentos obtenidos de páginas
HTML, y proporciona una interfaz web desarrollada con Vue.

## Características

- Crawling de páginas HTML y extracción de título, descripción, contenido,
  dominio, categoría e idioma.
- Preprocesamiento de texto en español: normalización, eliminación de acentos,
  tokenización, stopwords y stemming.
- Búsqueda general en título, descripción y contenido.
- Búsqueda booleana con los operadores `AND`, `OR` y `NOT`.
- Relevancia ponderada mediante pesos configurables para título, descripción y
  contenido.
- Sugerencias de autocompletado.
- Sugerencias de corrección ortográfica.
- Búsqueda facetada por categoría, dominio e idioma.
- Resultados con fragmentos destacados donde aparece el término buscado.
- Expansión semántica mediante sinónimos en español.

## Arquitectura

| Componente | Tecnología | Dirección |
|---|---|---|
| Interfaz web | Vue 3 y Vite | <http://localhost:5173> |
| API REST | FastAPI y Python | <http://localhost:8000> |
| Motor de búsqueda | Apache Solr 9.8 | <http://localhost:8983/solr/#/> |

El proyecto está organizado de la siguiente manera:

- `frontend/`: interfaz web y llamadas a la API.
- `backend/`: API, crawler, preprocesamiento, búsquedas y sugerencias.
- `solr/config/`: esquema, analizadores, stopwords y sinónimos.
- `data/seed_urls.txt`: URL semilla propuestas para el crawler.

## Requisitos

- Docker Desktop con Docker Compose.
- Puertos disponibles: `5173`, `8000` y `8983`.

No es necesario instalar Python o Node.js para ejecutar el proyecto con Docker.

## Ejecutar el proyecto

Desde la raíz del repositorio, abre PowerShell y ejecuta:

```powershell
docker compose up -d --build
```

Para detener los contenedores sin eliminar los datos:

```powershell
docker compose stop
```

Para volver a iniciarlos:

```powershell
docker compose start
```

Para detenerlos y eliminarlos, conservando el volumen de Solr:

```powershell
docker compose down
```

Para recrear completamente los contenedores y el índice de Solr:

```powershell
docker compose down --volumes --remove-orphans
docker compose up -d --build
```

Después de iniciar los servicios:

- Abre <http://localhost:5173> para usar el buscador.
- Abre <http://localhost:8000/docs> para consultar la documentación de la API.
- Abre <http://localhost:8983/solr/#/> para administrar Solr.

## Configuración de Solr

El núcleo `buscador_es` se crea automáticamente con la configuración de
`solr/config/managed-schema`, `solr/config/solrconfig.xml`,
`solr/config/stopwords_es.txt` y `solr/config/synonyms_es.txt`.

Los documentos deben tener los siguientes campos:

| Campo | Tipo | Uso |
|---|---|---|
| `id` | cadena | Identificador único. |
| `url` | cadena | Dirección del documento. |
| `title` | texto español | Título. |
| `description` | texto español | Descripción. |
| `content` | texto español | Contenido completo. |
| `domain` | cadena | Dominio consultable y facetado. |
| `category` | cadena | Categoría consultable y facetada. |
| `language` | cadena | Idioma consultable y facetado. |
| `crawled_at` | fecha | Fecha de descarga e indexación. |

## Usar el buscador

En la página principal se puede escribir una consulta y consultar resultados
generales. En **Búsqueda avanzada** están disponibles:

- Búsqueda booleana con operador `AND`, `OR` o `NOT`.
- Pesos de relevancia para título, descripción y contenido.
- Filtros por categoría y dominio.
- Búsqueda con facetas.

Ejemplos de consultas:

```text
programación
datos AND recuperación
python OR datos
automóvil
base de datos
```

## Ejecutar el crawling

Las páginas de `data/seed_urls.txt` se descargan automáticamente al iniciar
Docker en la configuración actual, porque `AUTO_CRAWLER_ENABLED=true` está
definido en Docker Compose. Para desactivarlo, cambia esa variable a `false`.
La ejecución se realiza en segundo
plano al iniciar el backend y puede repetir el rastreo al reiniciarlo; Solr
deduplica los documentos por URL.

Para rastrear e indexar manualmente esas páginas, abre
<http://localhost:8000/docs>, usa `POST /api/crawler/run` y envía:

```json
{
  "start_urls": [
    "https://www.gob.mx/",
    "https://www.inegi.org.mx/",
    "https://elpais.com/mexico/"
  ],
  "max_pages": 10,
  "max_depth": 1
}
```

También puedes ejecutarlo desde PowerShell:

```powershell
$body = @{
  start_urls = @(
    "https://www.gob.mx/",
    "https://www.inegi.org.mx/",
    "https://elpais.com/mexico/"
  )
  max_pages = 10
  max_depth = 1
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri "http://localhost:8000/api/crawler/run" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

`max_depth` representa cuántos niveles de enlaces se pueden seguir desde cada
semilla y `max_pages` limita las páginas visitadas por ejecución. El crawler
respeta `robots.txt` y solo acepta las páginas HTML de los dominios definidos
en `CRAWLER_ALLOWED_HOSTS`.

## API

Ejemplos de peticiones locales:

```text
http://localhost:8000/api/health
http://localhost:8000/api/search?query=programacion
http://localhost:8000/api/search/boolean?query=datos%20AND%20informacion&operator=AND
http://localhost:8000/api/search/weighted?query=python&title_weight=10&description_weight=3&content_weight=1
http://localhost:8000/api/search/facets?query=datos&category=Educación
http://localhost:8000/api/search/suggestions?prefix=pro&limit=10
http://localhost:8000/api/search/spellcheck?query=progrmacion
```

La documentación interactiva completa está disponible en
<http://localhost:8000/docs>.

## Ejecución sin Docker

### Backend

```powershell
Set-Location .\backend
python -m pip install -r requirements.txt
$env:SOLR_URL = "http://localhost:8983/solr"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

```powershell
Set-Location .\frontend
npm install
npm run dev -- --host 0.0.0.0
```

## Pruebas

Ejecutar las pruebas del backend:

```powershell
Set-Location .\backend
python -m pip install -r requirements.txt
python -m pytest -q
```

Comprobar la compilación del frontend:

```powershell
Set-Location .\frontend
npm run build
```

## Verificar los servicios

Comprueba el estado de los contenedores:

```powershell
docker compose ps
```

Comprueba la conexión entre el backend y Solr:

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```
