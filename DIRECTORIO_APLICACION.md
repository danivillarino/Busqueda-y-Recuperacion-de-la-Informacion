# Directorio de la aplicación

Esta estructura corresponde a la rama
[Sistema-de-busqueda-y-recuperacion](https://github.com/danivillarino/Busqueda-y-Recuperacion-de-la-Informacion/tree/Sistema-de-busqueda-y-recuperacion),
que contiene el proyecto final del sistema de búsqueda y recuperación.

## Archivos principales

```text
docker-compose.yml
ReadMe.md
data/
└── seed_urls.txt

backend/
├── .env.example
├── Dockerfile
├── requirements.txt
├── app/
│   ├── __init__.py
│   ├── config.py
│   ├── main.py
│   ├── solr_client.py
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py
│   ├── crawler/
│   │   ├── __init__.py
│   │   └── crawler.py
│   ├── preprocessing/
│   │   ├── __init__.py
│   │   └── preprocessing.py
│   ├── search/
│   │   ├── __init__.py
│   │   └── search_engine.py
│   ├── semantic/
│   │   ├── __init__.py
│   │   └── synonyms.py
│   └── suggestions/
│       ├── __init__.py
│       └── suggestions.py
└── tests/
    ├── test_api.py
    ├── test_crawler.py
    ├── test_preprocessing.py
    ├── test_search.py
    ├── test_suggestions.py
    └── test_synonyms.py

frontend/
├── .env.example
├── Dockerfile
├── index.html
├── package.json
├── package-lock.json
├── vite.config.js
├── public/
│   └── .gitkeep
└── src/
    ├── App.vue
    ├── main.js
    ├── assets/
    │   ├── .gitkeep
    │   └── main.css
    ├── components/
    │   ├── .gitkeep
    │   ├── ResultCard.vue
    │   ├── SearchBox.vue
    │   ├── SiteFooter.vue
    │   └── SiteHeader.vue
    ├── router/
    │   ├── .gitkeep
    │   └── index.js
    ├── services/
    │   └── searchService.js
    └── views/
        ├── .gitkeep
        ├── AdvancedSearchView.vue
        ├── HomeView.vue
        └── ResultsView.vue

solr/
└── config/
    ├── managed-schema
    ├── solrconfig.xml
    ├── stopwords_es.txt
    └── synonyms_es.txt

docs/
├── api_contract.md
└── screenshots/
    └── .gitkeep
```

## Función de cada directorio

| Directorio o archivo | Función |
| --- | --- |
| `docker-compose.yml` | Orquesta el frontend, backend y Apache Solr. |
| `backend/` | Contiene la API FastAPI, el crawler, el procesamiento de texto, las búsquedas, sugerencias, sinónimos y pruebas. |
| `backend/app/api/` | Define los endpoints REST de la API. |
| `backend/app/crawler/` | Descarga y extrae información de páginas HTML. |
| `backend/app/preprocessing/` | Normaliza texto, elimina acentos y stopwords y aplica stemming. |
| `backend/app/search/` | Ejecuta las búsquedas general, booleana, ponderada y con facetas. |
| `backend/app/semantic/` | Contiene la expansión semántica mediante sinónimos. |
| `backend/app/suggestions/` | Implementa autocompletado y corrección ortográfica. |
| `backend/tests/` | Pruebas automatizadas del backend. |
| `frontend/` | Contiene la interfaz web desarrollada con Vue 3 y Vite. |
| `frontend/src/components/` | Componentes reutilizables de la interfaz. |
| `frontend/src/views/` | Pantallas principales del buscador. |
| `frontend/src/services/` | Comunicación del frontend con la API REST. |
| `solr/config/` | Esquema, configuración del motor de búsqueda, stopwords y sinónimos. |
| `data/seed_urls.txt` | URLs iniciales utilizadas por el crawler. |
| `docs/` | Contrato de la API y recursos de documentación. |

Los directorios generados como `frontend/node_modules/`, `frontend/dist/`,
`backend/__pycache__/` y los archivos compilados no forman parte del código
fuente de la aplicación y no se incluyen en este directorio.
