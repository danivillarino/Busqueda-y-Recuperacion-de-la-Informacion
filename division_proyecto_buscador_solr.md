# División del trabajo: Sistema de búsqueda y recuperación de información en español

**Equipo de 4 personas · Motor: Apache Solr · Backend: Python + FastAPI · Frontend: Vue.js 3 + Vite**

## 1. Objetivo y restricciones

Desarrollar una aplicación web de búsqueda y recuperación de información en español utilizando Apache Solr como motor de búsqueda.

El sistema recopilará páginas HTML, procesará su contenido, lo indexará y permitirá realizar búsquedas con diferentes mecanismos de recuperación. La arquitectura estará dividida en tres partes:

- **Backend:** Python. Contiene la lógica del sistema, el crawling, el procesamiento lingüístico y las operaciones de búsqueda.
- **API:** FastAPI. Expone las funcionalidades del backend mediante endpoints REST que intercambian datos en formato JSON.
- **Frontend:** Vue.js 3 + Vite. Presenta la interfaz y consume la API mediante solicitudes HTTP. No se conecta directamente con Solr.
- **Motor de búsqueda:** Apache Solr. Almacena el índice y ejecuta las consultas.

**Funcionalidades obligatorias:**

1. Crawling de páginas HTML (4 pts.).
2. Preprocesamiento de texto en español (4 pts.).
3. Búsqueda booleana (2 pts.).
4. Relevancia ponderada (4 pts.).
5. Sugerencias en el llenado (3 pts.).
6. Sugerencias de corrección (3 pts.).
7. Búsqueda facetada (4 pts.).
8. Resultados con snippets (2 pts.).
9. Expansión semántica mediante sinonimia (4 pts.).

**Puntuación máxima obligatoria: 26 puntos.** Se podrán agregar hasta 4 puntos adicionales mediante dos funcionalidades nuevas.

**Tecnologías acordadas:**

| Tecnología | Uso |
|---|---|
| Python | Lenguaje del backend y lógica de la aplicación. |
| FastAPI | API REST que conecta el frontend con los módulos del backend. |
| Vue.js 3 | Desarrollo de la interfaz web. |
| Vite | Herramienta de desarrollo y construcción del frontend Vue. |
| Apache Solr | Motor de búsqueda e indexación. |
| Requests | Solicitudes HTTP desde Python, incluida la comunicación con Solr. |
| BeautifulSoup | Extracción de contenido HTML. |
| Git y GitHub | Control de versiones e integración. |

## 2. Arquitectura y comunicación

La comunicación debe seguir este flujo:

```text
Usuario
   |
   v
Frontend (Vue.js 3 + Vite)
   |
   | HTTP / JSON
   v
API REST (FastAPI)
   |
   v
Backend (Python)
   |
   +---- Crawler e indexación
   +---- Preprocesamiento y sinonimia
   +---- Motor de búsqueda
   +---- Sugerencias y corrección
   |
   | HTTP
   v
Apache Solr
```

**Reglas de arquitectura:**

1. Vue.js solo debe comunicarse con FastAPI.
2. FastAPI recibe y valida los parámetros, llama a las funciones del backend y devuelve respuestas JSON.
3. Los módulos Python se comunican con Solr mediante un cliente compartido.
4. No se debe implementar lógica de búsqueda en Vue.
5. La interfaz puede desarrollarse con datos simulados mientras los módulos del backend todavía están en construcción, siempre respetando el contrato de la API.

## 3. Estructura de carpetas

```text
proyecto/
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                       # Persona 4: aplicación FastAPI
│   │   ├── config.py                     # Integración
│   │   ├── solr_client.py                # Integración
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py                 # Persona 4: endpoints
│   │   ├── crawler/
│   │   │   ├── __init__.py
│   │   │   └── crawler.py                # Persona 1
│   │   ├── preprocessing/
│   │   │   ├── __init__.py
│   │   │   └── preprocessing.py          # Persona 2
│   │   ├── semantic/
│   │   │   ├── __init__.py
│   │   │   └── synonyms.py               # Persona 2
│   │   ├── search/
│   │   │   ├── __init__.py
│   │   │   └── search_engine.py          # Persona 3
│   │   └── suggestions/
│   │       ├── __init__.py
│   │       └── suggestions.py            # Persona 4
│   ├── tests/
│   │   ├── test_crawler.py
│   │   ├── test_preprocessing.py
│   │   ├── test_search.py
│   │   ├── test_synonyms.py
│   │   ├── test_suggestions.py
│   │   └── test_api.py
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── assets/
│   │   ├── components/
│   │   ├── views/
│   │   ├── services/
│   │   │   └── searchService.js          # Solicitudes a FastAPI
│   │   ├── router/
│   │   ├── App.vue
│   │   └── main.js
│   ├── public/
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
│
├── solr/
│   └── config/
│       ├── managed-schema
│       ├── solrconfig.xml
│       ├── stopwords_es.txt
│       └── synonyms_es.txt
│
├── data/
│   └── seed_urls.txt
│
├── docs/
│   ├── api_contract.md
│   └── screenshots/
│
├── .gitignore
├── docker-compose.yml
└── README.md
```

## 4. Nombres y configuraciones acordados

### Configuración general

- Nombre de la colección/core de Solr: `buscador_es`.
- URL de Solr: `http://localhost:8983/solr`.
- URL base del backend: `http://localhost:8000`.
- URL de desarrollo del frontend Vite: normalmente `http://localhost:5173`.
- Idioma principal: español.
- Identificador de documentos: URL normalizada.

### Campos del índice de Solr

| Campo | Tipo | Descripción |
|---|---|---|
| `id` | string | Identificador único del documento. |
| `url` | string | URL original de la página. |
| `title` | text_es | Título de la página. |
| `content` | text_es | Contenido principal. |
| `description` | text_es | Descripción de la página. |
| `domain` | string | Dominio de origen. |
| `category` | string | Categoría del documento. |
| `language` | string | Idioma del documento. |
| `crawled_at` | pdate | Fecha de recopilación. |

Los campos `title`, `content` y `description` utilizarán el analizador de español configurado por la Persona 2. Los nombres y tipos definitivos deben coincidir con el esquema/configset de la versión de Solr que se utilice.

### Rutas de la API

| Método | Ruta | Funcionalidad |
|---|---|---|
| GET | `/api/search` | Búsqueda general. |
| GET | `/api/search/boolean` | Búsqueda booleana. |
| GET | `/api/search/weighted` | Búsqueda ponderada. |
| GET | `/api/search/facets` | Búsqueda facetada. |
| GET | `/api/search/suggestions` | Sugerencias de búsqueda. |
| GET | `/api/search/spellcheck` | Corrección ortográfica. |
| POST | `/api/crawler/run` | Ejecutar crawling e indexación. |
| GET | `/api/health` | Comprobar conexión y disponibilidad. |

### Parámetros generales

- `query`: consulta del usuario.
- `page`: página solicitada, comienza en 1.
- `page_size`: resultados por página, predeterminado 10.
- `operator`: operador booleano.
- `sort_by`: criterio de ordenamiento.
- `filters`: filtros seleccionados.
- `include_facets`: incluir facetas.
- `include_snippets`: incluir fragmentos.
- `expand_synonyms`: aplicar expansión semántica.

## 5. Responsabilidades y funciones

### Persona 1: Crawling e indexación de páginas HTML

**Archivo:** `backend/app/crawler/crawler.py`

**Responsabilidad:** recopilar páginas web en español, extraer su información y enviar los documentos al índice de Solr utilizando el cliente compartido `solr_client.py`.

Funciones:

- `normalize_url(url, base_url)`: convierte una URL relativa en absoluta y normaliza su formato. Devuelve una URL (`str`).
- `crawl_url(url)`: descarga una página HTML. Devuelve un diccionario con el contenido HTML, URL y código de respuesta (`dict`).
- `clean_html_content(html)`: elimina etiquetas HTML, scripts, estilos y elementos innecesarios. Devuelve texto limpio (`str`).
- `extract_page_data(html, url)`: extrae título, contenido, descripción, dominio y otros metadatos. Devuelve un documento (`dict`).
- `extract_links(html, base_url)`: obtiene los enlaces de una página y los convierte en URLs absolutas. Devuelve una lista (`list[str]`).
- `crawl_website(start_url, max_pages, max_depth)`: recorre un sitio desde una URL inicial respetando los límites. Devuelve una lista de documentos (`list[dict]`).
- `run_crawler(start_urls, max_pages, max_depth)`: coordina el crawling y la indexación mediante `solr_client.add_documents()`. Devuelve un resumen (`dict`) con páginas visitadas, indexadas y errores.

**Estructura del documento:**

```python
{
    "id": "https://ejemplo.com/articulo",
    "url": "https://ejemplo.com/articulo",
    "title": "Introducción a Python",
    "content": "Contenido completo...",
    "description": "Descripción del artículo",
    "domain": "ejemplo.com",
    "category": "tecnologia",
    "language": "es",
    "crawled_at": "2026-11-30T10:00:00Z"
}
```

**Consideraciones:**

- Evitar indexar URLs duplicadas.
- Manejar errores HTTP y timeouts.
- No indexar páginas vacías.
- Respetar `robots.txt` y las políticas de los sitios.
- Utilizar los nombres de campos establecidos en el esquema de Solr.
- No modificar el analizador lingüístico; esa responsabilidad corresponde a la Persona 2.
- No crear una segunda implementación de comunicación con Solr: utilizar `solr_client.py`.

**Entregable:** crawler funcional que recopile e indexe páginas HTML en Solr.

---

### Persona 2: Preprocesamiento de texto en español y expansión semántica

**Archivos:**

- `backend/app/preprocessing/preprocessing.py`
- `backend/app/semantic/synonyms.py`
- `solr/config/managed-schema`
- `solr/config/stopwords_es.txt`
- `solr/config/synonyms_es.txt`

**Responsabilidad:** configurar el procesamiento lingüístico del español y la expansión de consultas mediante sinónimos.

#### A. Preprocesamiento de texto

Funciones:

- `normalize_text(text)`: normaliza espacios, saltos de línea y caracteres innecesarios sin destruir el contenido original. Devuelve texto (`str`).
- `remove_accents(text)`: elimina diacríticos para comparaciones normalizadas cuando se solicite. Devuelve texto (`str`). El texto original debe conservarse.
- `tokenize_text(text)`: divide un texto en tokens. Devuelve una lista (`list[str]`).
- `remove_stopwords(tokens, language="spanish")`: elimina palabras vacías del español. Devuelve una lista (`list[str]`).
- `stem_text(tokens)`: aplica stemming. Devuelve una lista (`list[str]`).
- `preprocess_text(text)`: coordina las operaciones anteriores y devuelve una lista de tokens procesados (`list[str]`).

Estas funciones de Python sirven para pruebas y para los casos en que el backend necesite procesar texto explícitamente. La configuración de análisis de Solr también procesará los campos indexados y las consultas. El equipo debe evitar aplicar dos veces el mismo procesamiento.

#### B. Configuración lingüística en Solr

Configurar y probar:

- Tokenización.
- Conversión a minúsculas.
- Eliminación de stopwords.
- Tratamiento de acentos.
- Stemming del español.
- Analizadores de indexación y consulta.

Se utilizará el tipo de campo `text_es` para los campos textuales. La configuración de los analizadores de indexación y consulta debe ser coherente. Conservar los valores originales de los documentos en los campos almacenados.

#### C. Expansión semántica mediante sinonimia

Funciones:

- `load_synonyms(file_path)`: carga el archivo de sinónimos. Devuelve un diccionario (`dict[str, list[str]]`).
- `get_synonyms(term)`: obtiene los sinónimos de un término. Devuelve una lista (`list[str]`).
- `validate_synonyms(file_path)`: comprueba que el archivo tenga un formato válido. Devuelve un booleano (`bool`).
- `expand_query(query)`: obtiene términos equivalentes a partir del diccionario. Devuelve una lista (`list[str]`).

**Ejemplo de `synonyms_es.txt`:**

```text
automóvil, coche, auto, carro
computadora, ordenador, pc
teléfono móvil, celular
inteligencia artificial, IA
```

**Consideraciones:**

- Configurar `SynonymGraphFilterFactory` en el analizador apropiado, especialmente considerando el análisis de consultas y las reglas de Solr.
- Evitar expandir dos veces una consulta.
- Conservar los términos originales.
- Probar búsquedas con términos equivalentes.
- Documentar cómo agregar nuevos sinónimos.
- Coordinar con la Persona 3 los cambios de configuración que afecten las consultas.

Las funciones Python permiten administrar y consultar el diccionario; la expansión efectiva del motor debe quedar configurada y probada en Solr.

**Entregable:** analizador de español funcional y expansión semántica mediante sinonimia.

---

### Persona 3: Motor de búsqueda y recuperación de información

**Archivo:** `backend/app/search/search_engine.py`

**Responsabilidad:** implementar las consultas al índice de Solr y recuperar documentos de acuerdo con los criterios de búsqueda establecidos. Debe utilizar `solr_client.py` para comunicarse con Solr.

#### A. Búsqueda general

- `search_documents(query, page=1, page_size=10, sort_by="relevance")`: realiza una búsqueda general. Devuelve un diccionario con total de resultados, documentos y puntuaciones (`dict`).

#### B. Búsqueda booleana

- `validate_boolean_query(query)`: comprueba que la consulta tenga sintaxis válida. Devuelve un booleano (`bool`).
- `build_boolean_query(terms, operator)`: construye la expresión booleana utilizando términos y operador. Devuelve una consulta (`str`).
- `boolean_search(query, operator="AND", page=1, page_size=10)`: realiza una búsqueda con operadores AND, OR o NOT. Devuelve resultados (`dict`).

Ejemplos:

```text
python AND programación
python OR java
python NOT videojuegos
```

Se deben utilizar los mecanismos de consulta de Solr y validar los operadores. No concatenar texto arbitrario del usuario en consultas sin validación ni escape apropiado.

#### C. Relevancia ponderada

- `build_weighted_query(query, field_weights)`: construye los parámetros de búsqueda con pesos por campo. Devuelve un diccionario (`dict`).
- `weighted_search(query, field_weights, page=1, page_size=10)`: realiza una búsqueda ponderada y devuelve resultados (`dict`).

Pesos iniciales propuestos:

```python
field_weights = {
    "title": 5.0,
    "description": 3.0,
    "content": 1.0
}
```

Utilizar `edismax` de Solr y el parámetro `qf` para establecer los pesos. La puntuación (`score`) devuelta por Solr será la referencia para la relevancia; no recalcularla manualmente.

#### D. Búsqueda facetada

- `get_facets(query="*:*", facet_fields=None)`: obtiene facetas y cantidades. Devuelve un diccionario (`dict`).
- `filter_search(query, filters, page=1, page_size=10)`: realiza una búsqueda aplicando filtros seleccionados. Devuelve resultados (`dict`).

Campos iniciales de facetas:

- `category`
- `domain`
- `language`

Utilizar las funciones de facetas de Solr y verificar los conteos. Definir y probar si los conteos corresponden a la consulta actual y cómo interactúan con los filtros.

#### E. Resultados con snippets

- `generate_snippets(query, document_ids)`: obtiene fragmentos relevantes de los documentos solicitados. Devuelve un diccionario que relaciona identificadores con fragmentos (`dict`).

Solr generará los fragmentos mediante `HighlightComponent`. Configuración inicial:

```text
hl=true
hl.fl=content
hl.fragsize=150
```

El tamaño de 150 caracteres puede ajustarse durante las pruebas. Siempre que sea posible, solicitar el resaltado junto con la consulta de búsqueda para evitar una segunda petición innecesaria.

#### F. Coordinación de resultados

- `sort_results(results, sort_by)`: organiza resultados por relevancia o fecha. Devuelve una lista (`list[dict]`).
- `get_search_results(query, filters=None, page=1, page_size=10, operator=None, sort_by="relevance", include_facets=True, include_snippets=True, expand_synonyms=True)`: coordina la búsqueda y devuelve la respuesta completa (`dict`).

**Estructura de respuesta acordada:**

```python
{
    "query": "programacion",
    "total_results": 25,
    "page": 1,
    "page_size": 10,
    "results": [
        {
            "id": "doc_001",
            "title": "Introducción a Python",
            "url": "https://ejemplo.com/python",
            "description": "Descripción...",
            "snippet": "La programación permite...",
            "score": 4.52,
            "category": "tecnologia",
            "domain": "ejemplo.com"
        }
    ],
    "facets": {},
    "suggestions": [],
    "correction": None
}
```

**Consideraciones:**

- No calcular manualmente la relevancia si Solr ya proporciona su puntuación.
- Utilizar los campos establecidos en el esquema.
- Manejar consultas vacías y consultas sin resultados.
- Validar operadores booleanos.
- Respetar la paginación.
- Evitar que los filtros alteren incorrectamente los conteos de facetas.
- Utilizar la misma configuración lingüística y de sinónimos que la Persona 2.

**Entregable:** módulo de búsqueda funcional con búsqueda booleana, relevancia ponderada, facetas y snippets.

---

### Persona 4: Sugerencias, corrección ortográfica, API e interfaz Vue.js

**Archivos:**

- `backend/app/suggestions/suggestions.py`
- `backend/app/api/routes.py`
- `backend/app/main.py`
- `frontend/`

**Responsabilidad:** implementar las sugerencias y correcciones, exponer los módulos del backend mediante FastAPI y desarrollar la interfaz en Vue.js 3 + Vite.

#### A. Sugerencias durante el llenado

- `get_search_suggestions(prefix, limit=10)`: obtiene sugerencias relacionadas con el texto escrito. Devuelve una lista (`list[str]`).
- `format_suggestions(suggestions)`: organiza las sugerencias para enviarlas a la interfaz. Devuelve un diccionario (`dict`).

Se utilizará `SuggestComponent` de Solr.

Ejemplo:

```text
Usuario escribe: progra

Sugerencias:
- programación
- programación web
- programación en Python
- programación orientada a objetos
```

#### B. Corrección ortográfica

- `get_spelling_suggestions(query)`: obtiene alternativas para una consulta posiblemente incorrecta. Devuelve una lista (`list[str]`).
- `check_query_spelling(query)`: comprueba si existen posibles errores ortográficos. Devuelve un diccionario (`dict`).

Se utilizará `SpellCheckComponent` de Solr.

Ejemplo:

```text
Consulta: programacion en pythn

Corrección sugerida:
programación en Python
```

#### C. API con FastAPI

Funciones auxiliares:

- `format_search_response(results)`: adapta los resultados del buscador al formato de respuesta de la API. Devuelve un diccionario (`dict`).
- `handle_search_request(request_data)`: valida los parámetros y coordina la llamada al módulo de búsqueda. Devuelve una respuesta (`dict`).
- `check_api_health()`: comprueba la disponibilidad del backend y de Solr. Devuelve un diccionario (`dict`).
- `validate_search_parameters(request_data)`: comprueba que los parámetros recibidos sean válidos. Devuelve los datos validados o errores de validación.

Implementar los endpoints acordados en `backend/app/api/routes.py` y registrar el router en `main.py`. FastAPI debe encargarse de validar parámetros y serializar las respuestas. Configurar CORS para permitir el origen local del frontend durante el desarrollo.

**Importante:** el endpoint `POST /api/crawler/run` puede iniciar muchas solicitudes externas. No debe quedar expuesto sin controles; limitar su uso al entorno o a los usuarios autorizados que el equipo defina.

#### D. Interfaz web con Vue.js 3 + Vite

Desarrollar la interfaz utilizando componentes y vistas de Vue. La comunicación con FastAPI debe centralizarse en `frontend/src/services/searchService.js`.

Implementar:

- Cuadro de búsqueda.
- Autocompletado mientras se escribe.
- Sugerencia de corrección ortográfica.
- Visualización de resultados.
- Título y URL de cada documento.
- Snippets con términos resaltados.
- Puntuación de relevancia.
- Filtros por categoría y dominio.
- Paginación.
- Selección del tipo de búsqueda.
- Mensajes cuando no existan resultados.
- Indicadores de carga y errores.

Ejemplo de servicio para consumir la API:

```javascript
const API_URL = "http://localhost:8000/api";

export async function searchDocuments(query, page = 1, pageSize = 10) {
  const params = new URLSearchParams({
    query,
    page: String(page),
    page_size: String(pageSize)
  });

  const response = await fetch(`${API_URL}/search?${params}`);

  if (!response.ok) {
    throw new Error("Error al realizar la búsqueda");
  }

  return await response.json();
}
```

**Consideraciones:**

- No volver a implementar los algoritmos de búsqueda en el frontend.
- Consumir los endpoints de FastAPI.
- No acceder directamente a Solr desde Vue.js.
- Manejar errores HTTP y estados de carga.
- Mantener la comunicación con la API centralizada en `searchService.js`.
- Utilizar variables de entorno de Vite para la URL base de la API cuando corresponda, por ejemplo `VITE_API_URL`.
- Mantener una interfaz consistente y adaptable a distintos tamaños de pantalla.

**Entregable:** API REST funcional con FastAPI e interfaz web Vue.js que integre todas las funcionalidades del buscador.

## 6. Contrato entre módulos

| Función o componente | Implementa | Utiliza |
|---|---|---|
| `crawl_url()` | Persona 1 | Persona 1 |
| `extract_page_data()` | Persona 1 | Persona 1 |
| `clean_html_content()` | Persona 1 | Persona 1 |
| `crawl_website()` | Persona 1 | Persona 1 |
| `run_crawler()` | Persona 1 | API de Persona 4 |
| `normalize_text()` | Persona 2 | Persona 1 y Persona 2, cuando corresponda |
| `tokenize_text()` | Persona 2 | Persona 2 |
| `remove_stopwords()` | Persona 2 | Persona 2 |
| `preprocess_text()` | Persona 2 | Persona 2 |
| `load_synonyms()` | Persona 2 | Persona 2 |
| `expand_query()` | Persona 2 | Persona 2 |
| Configuración `text_es` | Persona 2 | Personas 1 y 3, mediante Solr |
| `search_documents()` | Persona 3 | API de Persona 4 |
| `boolean_search()` | Persona 3 | API de Persona 4 |
| `weighted_search()` | Persona 3 | API de Persona 4 |
| `get_facets()` | Persona 3 | API de Persona 4 |
| `filter_search()` | Persona 3 | API de Persona 4 |
| `generate_snippets()` | Persona 3 | API de Persona 4 |
| `get_search_results()` | Persona 3 | API de Persona 4 |
| `get_search_suggestions()` | Persona 4 | Persona 4 / API |
| `get_spelling_suggestions()` | Persona 4 | Persona 4 / API |
| `handle_search_request()` | Persona 4 | Rutas FastAPI |
| `execute_query()` | Integración | Personas 1, 3 y 4 |
| `add_documents()` | Integración | Persona 1 |
| `check_solr_connection()` | Integración | Persona 4 |

**Reglas del contrato:**

1. No cambiar nombres de funciones ni parámetros sin avisar.
2. No modificar unilateralmente los campos del índice.
3. Las funciones deben conservar los tipos de retorno acordados.
4. Todos deben utilizar la misma instancia y colección de Solr.
5. La comunicación con Solr debe pasar por `solr_client.py`.
6. Los módulos deben poder probarse independientemente.
7. Los cambios que afecten a otros módulos deben comunicarse antes de integrarse.
8. La interfaz Vue debe depender del contrato HTTP de FastAPI, no de las funciones internas de Python.

## 7. Cliente compartido de Solr

**Archivo:** `backend/app/solr_client.py`

Este archivo proporciona una conexión común para los integrantes.

Funciones:

- `get_solr_client()`: obtiene el cliente de Solr. Devuelve una instancia del cliente.
- `execute_query(params)`: ejecuta una consulta en Solr. Devuelve la respuesta (`dict`).
- `add_documents(documents)`: envía documentos a Solr. Devuelve un booleano (`bool`).
- `delete_document_by_id(document_id)`: elimina un documento. Devuelve un booleano (`bool`).
- `commit_changes()`: confirma los cambios realizados en el índice. Devuelve un booleano (`bool`).
- `check_solr_connection()`: verifica la conexión con Solr. Devuelve un booleano (`bool`).

Se utilizará `requests` para comunicarse con la API HTTP de Solr o un cliente Python acordado por el equipo.

**Importante:** no crear diferentes clientes con URLs o colecciones distintas. Todos deben utilizar las mismas variables de configuración definidas en `config.py` y/o el entorno.

## 8. Configuración de procesamiento y búsqueda en Solr

La Persona 2 será responsable del analizador español y del archivo de sinónimos. La Persona 3 será responsable de configurar y probar los componentes de búsqueda. La configuración de `solrconfig.xml` y `managed-schema` debe coordinarse entre ambas personas.

Componentes de Solr propuestos:

| Componente | Funcionalidad |
|---|---|
| `StandardTokenizerFactory` | Tokenización. |
| `LowerCaseFilterFactory` | Conversión a minúsculas. |
| `StopFilterFactory` | Eliminación de stopwords. |
| `ASCIIFoldingFilterFactory` | Normalización de diacríticos para búsqueda. |
| `SpanishLightStemFilterFactory` | Stemming del español. |
| `SynonymGraphFilterFactory` | Expansión de sinónimos. |
| `ExtendedDismaxQParser` | Búsqueda ponderada. |
| `HighlightComponent` | Generación de snippets resaltados. |
| `SuggestComponent` | Autocompletado. |
| `SpellCheckComponent` | Corrección ortográfica. |

La configuración debe verificarse con la versión concreta de Solr utilizada. Debe revisarse qué componentes vienen habilitados en el `solrconfig.xml` del configset elegido y no asumir que basta con crear los archivos de sinónimos o stopwords.

## 9. Estructura de respuesta de la API

La búsqueda general debe regresar una estructura uniforme:

```json
{
  "query": "python",
  "total_results": 10,
  "page": 1,
  "page_size": 10,
  "results": [],
  "facets": {},
  "suggestions": [],
  "correction": null
}
```

Ejemplo de sugerencias:

```json
{
  "suggestions": [
    "programación",
    "programación web",
    "programación en Python"
  ]
}
```

Ejemplo de correcciones:

```json
{
  "original_query": "programacion en pythn",
  "corrections": [
    "programación en Python"
  ]
}
```

Los endpoints especializados pueden devolver estructuras más pequeñas, pero deben documentarse en `docs/api_contract.md`. La Persona 4 debe compartir ejemplos de solicitudes y respuestas con el equipo antes de terminar la interfaz.

## 10. Control de versiones e integración

Utilizar GitHub con las ramas:

- `main`: versión estable.
- `develop`: integración.
- `feature/crawler`: Persona 1.
- `feature/spanish-nlp`: Persona 2.
- `feature/search-engine`: Persona 3.
- `feature/api-vue`: Persona 4.

Todos los cambios se integrarán mediante Pull Requests hacia `develop`.

**Convención de commits:**

- `feat:` nuevas funcionalidades.
- `fix:` corrección de errores.
- `test:` pruebas.
- `docs:` documentación.
- `config:` configuración.
- `refactor:` reorganización del código.

Ejemplos:

```text
feat: implement HTML crawler
feat: configure spanish analyzer
feat: implement boolean search
feat: add spelling suggestions
feat: create Vue search interface
fix: handle duplicated URLs
test: add search integration tests
```

**Reglas:**

1. No trabajar directamente en `main`.
2. Actualizar la rama antes de comenzar nuevas tareas.
3. No integrar funciones que no hayan sido probadas.
4. No modificar archivos compartidos sin avisar.
5. Resolver los conflictos antes de realizar el merge.
6. Mantener actualizada la documentación de los contratos.
7. Revisar que el proyecto pueda ejecutarse desde una instalación limpia.

## 11. Calendario sugerido

1. **Primera etapa:** todos revisan este documento, acuerdan nombres de funciones, campos y parámetros, crean el repositorio y levantan Solr. También se define `docs/api_contract.md` para que Persona 4 pueda comenzar la interfaz Vue con respuestas simuladas.
2. **Segunda etapa:** cada integrante desarrolla su módulo y prueba que las funciones respeten el contrato. Persona 4 prepara la estructura Vue + Vite y la conexión base con FastAPI.
3. **Tercera etapa:** Persona 1 indexa el corpus inicial; Persona 2 verifica el procesamiento español; Persona 3 prueba las consultas; Persona 4 integra los endpoints y conecta las vistas Vue.
4. **Cuarta etapa:** se realizan pruebas conjuntas con el mismo corpus y se verifican las nueve funcionalidades obligatorias.
5. **Última etapa:** corrección de errores, capturas de pantalla, README, video de YouTube y empaquetado del ZIP.

## 12. Ejecución local del proyecto

Los comandos exactos pueden variar según las versiones instaladas, pero el flujo de desarrollo será:

### Solr

Iniciar Solr y crear/cargar la colección `buscador_es` con el configset del proyecto. La URL local esperada es `http://localhost:8983/solr`.

### Backend (Python + FastAPI)

Desde la carpeta `backend`:

```bash
python -m venv venv
```

En Windows:

```powershell
venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

La API estará disponible en `http://localhost:8000` y la documentación interactiva de FastAPI en `http://localhost:8000/docs`.

### Frontend (Vue.js 3 + Vite)

Desde la carpeta `frontend`:

```bash
npm install
npm run dev
```

Vite mostrará la dirección local, normalmente `http://localhost:5173`.

El frontend debe utilizar `VITE_API_URL` para apuntar a la API local, por ejemplo `http://localhost:8000/api`. Configurar CORS en FastAPI para permitir el origen de desarrollo de Vite.

## 13. Lista de verificación final

### Crawling e indexación

- [ ] Se pueden recopilar páginas HTML.
- [ ] Se extraen correctamente los títulos y contenidos.
- [ ] Se evitan URLs duplicadas.
- [ ] Los documentos se indexan en Solr.
- [ ] Se manejan errores de conexión y páginas inaccesibles.

### Procesamiento del español

- [ ] Se realiza tokenización.
- [ ] Se eliminan stopwords.
- [ ] Se normalizan mayúsculas y acentos para búsqueda.
- [ ] Se aplica stemming.
- [ ] Se recuperan documentos mediante sinónimos.
- [ ] Se conserva el contenido original de los documentos.

### Motor de búsqueda

- [ ] Funciona AND, OR y NOT.
- [ ] La relevancia ponderada modifica el orden de resultados.
- [ ] Las facetas presentan conteos correctos.
- [ ] Los filtros funcionan.
- [ ] Los snippets resaltan los términos buscados.
- [ ] Funciona la paginación.

### API y frontend

- [ ] FastAPI expone todos los endpoints acordados.
- [ ] La API valida los parámetros y devuelve JSON consistente.
- [ ] Se muestran sugerencias durante la escritura.
- [ ] Se detectan posibles errores ortográficos.
- [ ] Se muestran correcciones.
- [ ] Vue.js consume la API y no se conecta directamente con Solr.
- [ ] Los resultados se muestran correctamente.
- [ ] Se manejan consultas sin resultados, carga y errores.

### Integración y entrega

- [ ] Todos los módulos utilizan la misma colección de Solr.
- [ ] Todos los integrantes respetan los contratos.
- [ ] Solr inicia correctamente.
- [ ] El backend Python inicia correctamente.
- [ ] FastAPI funciona correctamente.
- [ ] El frontend Vue.js inicia correctamente.
- [ ] El frontend se comunica con el backend.
- [ ] Se incluyen las configuraciones de Solr.
- [ ] Se incluyen las dependencias de Python y Node.
- [ ] Se incluyen las instrucciones de instalación y ejecución.
- [ ] Se incluyen capturas de pantalla.
- [ ] Se incluye el enlace al video de YouTube.
- [ ] El ZIP contiene todos los archivos necesarios.

**Nota final:** cada integrante es responsable de probar su módulo individualmente. La Persona 4 coordina la integración de FastAPI y Vue.js, pero todos deben participar en las pruebas finales del sistema.
