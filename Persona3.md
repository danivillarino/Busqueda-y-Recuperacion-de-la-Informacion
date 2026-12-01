# Persona 3: motor de búsqueda y recuperación de información

Este documento describe el módulo de búsqueda, la configuración de Solr que lo
acompaña, cómo probarlo y cómo se conecta con los demás módulos.

## Alcance del módulo

Archivos de Persona 3:

- `backend/app/search/search_engine.py`: búsqueda general, booleana,
  ponderada, facetada, snippets y coordinación de resultados.
- `solr/config/solrconfig.xml`: handlers y componentes de búsqueda
  (`/select`, resaltado, corrector ortográfico y autocompletado).
- `backend/tests/test_search.py`: pruebas unitarias, de configuración y de
  integración.

El módulo no indexa (Persona 1), no configura el analizador ni los sinónimos
(Persona 2) y no expone endpoints (Persona 4). Toda la comunicación con Solr
pasa por `execute_query()` de `backend/app/solr_client.py`.

## Contrato de funciones

| Función | Qué hace | Devuelve |
|---|---|---|
| `search_documents(query, page=1, page_size=10, sort_by="relevance")` | Búsqueda general con edismax y los pesos iniciales. | Respuesta completa (`dict`) |
| `validate_boolean_query(query)` | Comprueba la sintaxis booleana. | `bool` |
| `build_boolean_query(terms, operator)` | Une términos con AND, OR o NOT. | `str` |
| `boolean_search(query, operator="AND", page=1, page_size=10)` | Búsqueda booleana. | Respuesta completa |
| `build_weighted_query(query, field_weights)` | Parámetros de edismax con `qf` ponderado. | `dict` de parámetros |
| `weighted_search(query, field_weights, page=1, page_size=10)` | Búsqueda ponderada ordenada por `score`. | Respuesta completa |
| `get_facets(query="*:*", facet_fields=None)` | Facetas y conteos. | `{"category": {"tecnologia": 4, ...}, ...}` |
| `filter_search(query, filters, page=1, page_size=10)` | Búsqueda con filtros; incluye facetas. | Respuesta completa |
| `generate_snippets(query, document_ids)` | Fragmentos resaltados de `content`. | `{id: snippet}` |
| `sort_results(results, sort_by)` | Ordena por `relevance` o `date`. | `list[dict]` |
| `get_search_results(query, filters=None, page=1, page_size=10, operator=None, sort_by="relevance", include_facets=True, include_snippets=True, expand_synonyms=True)` | Coordina todo lo anterior. | Respuesta completa |

Todas las funciones de búsqueda devuelven la estructura acordada:

```json
{
  "query": "programacion",
  "total_results": 25,
  "page": 1,
  "page_size": 10,
  "results": [
    {
      "id": "https://ejemplo.com/python",
      "title": "Introducción a Python",
      "url": "https://ejemplo.com/python",
      "description": "Descripción...",
      "snippet": "La <mark>programación</mark> permite...",
      "score": 4.52,
      "category": "tecnologia",
      "domain": "ejemplo.com",
      "language": "es",
      "crawled_at": "2026-11-30T10:00:00Z"
    }
  ],
  "facets": {"category": {"tecnologia": 20, "ciencia": 5}},
  "suggestions": [],
  "correction": null
}
```

Los parámetros inválidos (página 0, `page_size` mayor que 100, `sort_by`
desconocido, filtros o pesos no permitidos, consulta booleana mal escrita)
lanzan `InvalidQueryError`, que es una subclase de `ValueError`. Los errores de
conexión con Solr se propagan como excepciones de `requests`, que la API ya
convierte en 502 y 504.

## Cómo funciona cada búsqueda

### Búsqueda general y relevancia ponderada

- Se usa **edismax** con `qf="title^5 description^3 content^1"` (pesos
  iniciales). `weighted_search` permite cambiarlos; un peso `0` excluye el
  campo de la búsqueda.
- `mm="2<-1 5<75%"`: con una o dos palabras se exigen todas; con tres a cinco,
  todas menos una; con más, el 75 %.
- La relevancia es el `score` de Solr; no se calcula en Python.
- El texto del usuario se escapa por completo (`:`, `{`, `*`, `^`…) y se envía
  con `uf=-*`, así que no puede consultar otros campos ni usar parámetros
  locales. Las frases entre comillas balanceadas se respetan.
- `*:*` devuelve todos los documentos (útil para explorar con facetas).

### Búsqueda booleana

- Admite términos, frases entre comillas, paréntesis y `AND`, `OR`, `NOT`
  (en la búsqueda booleana también en minúsculas). Precedencia:
  `NOT` > `AND` > `OR`. `python NOT videojuegos` equivale a
  `python AND NOT videojuegos`.
- Si la consulta no trae operadores, los términos se unen con `operator`:
  - `("python java", "OR")` → `python OR java`
  - `("python videojuegos", "NOT")` → `python NOT videojuegos` (el primer
    término es obligatorio y los demás se excluyen)
  - `("videojuegos", "NOT")` → `NOT videojuegos` (todo menos ese término)
- La consulta se analiza con una gramática propia y se **vuelve a escribir**
  desde el árbol sintáctico, con cada término entre comillas y con los campos
  y pesos fijados por el backend:

  ```text
  python NOT videojuegos
  →  (+(title:"python"^5 OR description:"python"^3 OR content:"python"^1)
      -(title:"videojuegos"^5 OR description:"videojuegos"^3 OR content:"videojuegos"^1))
  ```

  Nada del texto original llega a Solr como sintaxis.
- Límites: 32 términos y 8 niveles de paréntesis.
- En `get_search_results`, si `operator` es `None` pero la consulta contiene
  `AND`, `OR` o `NOT` en mayúsculas y es válida, también se trata como
  booleana.

### Búsqueda facetada y filtros

- Facetas: `category`, `domain` y `language`, ordenadas por conteo, con
  `facet.mincount=1`.
- Filtros: `{"category": ["a", "b"], "domain": ["x"]}`. Los valores del mismo
  campo se combinan con OR y los campos distintos con AND. Cada filtro es un
  `fq` aparte, con sus valores entre comillas escapadas.
- **Conteos correctos con filtros:** cada `fq` lleva una etiqueta y su propia
  faceta la excluye (`{!tag=...}` / `{!ex=...}`). Al filtrar por categoría
  `tecnologia`, la faceta de categoría sigue mostrando cuántos documentos hay
  en las demás categorías, mientras que las facetas de dominio e idioma sí
  respetan el filtro.

### Snippets

- Los genera el HighlightComponent de Solr (método `unified`) con
  `hl=true`, `hl.fl=content` y `hl.fragsize=150`.
- Los términos encontrados van entre `<mark>` y `</mark>`. Como se usa
  `hl.encoder=html`, el resto del texto está escapado: el snippet es HTML
  seguro y **solo** contiene etiquetas `<mark>`.
- Si el término no aparece en `content` (por ejemplo, solo en el título),
  Solr devuelve el inicio del contenido; si tampoco hay contenido, se usa la
  descripción (escapada y recortada a 150 caracteres).

### Ordenamiento y paginación

- `sort_by="relevance"` → `score desc`; `sort_by="date"` → `crawled_at desc`.
  En ambos casos se desempata por `id` para que la paginación sea estable.
- El orden lo aplica Solr (`sort`, `start`, `rows`), que es lo correcto para
  paginar. `sort_results()` reordena una lista ya obtenida y compara las
  fechas como fechas, no como texto.

### Sinónimos

- Los sinónimos los expande Solr con el analizador `text_es` de Persona 2.
  Este módulo **no** agrega el resultado de `expand_query()` a la consulta,
  para no expandir dos veces.
- Con `expand_synonyms=False` se busca en `title_nosyn`, `description_nosyn`
  y `content_nosyn` con los mismos pesos. Los snippets siguen saliendo de
  `content`.

## `solrconfig.xml`

Estaba vacío y el core no arranca sin él. Contiene:

| Elemento | Para qué |
|---|---|
| `/select` con `df=content` | Búsqueda. No fija `defType`, así las consultas `content:(...)` de las pruebas de Persona 1 y Persona 2 funcionan igual. |
| Valores por defecto de resaltado | `hl=true`, `hl.fl=content`, `hl.fragsize=150`, `<mark>`, `hl.encoder=html`. |
| `SpellCheckComponent` (último componente de `/select`) | Para `get_spelling_suggestions()` de Persona 4. Usa el campo `spell` y el tipo `text_spell` de Persona 2. |
| `SuggestComponent` + handler `/suggest` | Para `get_search_suggestions()` de Persona 4. Sugiere títulos (`AnalyzingInfixLookupFactory`) y se reconstruye en cada commit. |
| `ManagedIndexSchemaFactory` con `mutable=false` | Lee el archivo `managed-schema` de Persona 2 sin reescribirlo. |
| `autoSoftCommit` de 3 s | Los documentos nuevos se vuelven visibles aunque no se haga commit explícito. |

No usa `text_general`, `_text_` ni el modo *schemaless*.

## Preparar Solr

Se usan los mismos archivos de `solr/config` que describe `Persona2.md`. Desde
PowerShell, en la raíz del repositorio y **con el `managed-schema` de
Persona 2 ya integrado**:

```powershell
docker run -d --name solr -p 8983:8983 `
  -v "${PWD}\solr\config:/opt/solr/server/solr/configsets/buscador_es/conf" `
  solr:9.8 solr-precreate buscador_es /opt/solr/server/solr/configsets/buscador_es
```

Si ya existía un contenedor `solr`, eliminarlo (`docker rm -f solr`) y crearlo
de nuevo; después se vuelve a indexar con el crawler de Persona 1. Tras
cambiar `solrconfig.xml` basta con recargar el core:

```powershell
Invoke-RestMethod "http://localhost:8983/solr/admin/cores?action=RELOAD&core=buscador_es"
```

## Ejecutar las pruebas

```powershell
Set-Location .\backend
python -m pip install -r requirements.txt
python -m pytest tests/test_search.py -v
```

Sin Solr se ejecutan las pruebas unitarias y de configuración; las de
integración aparecen como *skipped*. Con Solr activo:

```powershell
$env:SOLR_INTEGRATION = "1"
python -m pytest tests -v
Remove-Item Env:SOLR_INTEGRATION
```

Las pruebas de integración escriben cuatro documentos con id
`test-persona3-*` y palabras inventadas (`quetzalbit`, `xolotron`,
`tlacuachin`) para no depender del corpus, y los borran al terminar aunque
fallen.

### Qué cubren

- **Unitarias (Solr simulado):** parámetros enviados a Solr en cada tipo de
  búsqueda; escape de intentos de inyección (`id:*`, `{!func}`, rangos,
  `_query_`); sintaxis booleana válida e inválida, precedencia, paréntesis y
  NOT; pesos válidos e inválidos; facetas con y sin filtros (etiquetas
  `tag`/`ex`); snippets, su respaldo y su escape HTML; paginación;
  ordenamiento por fecha; consultas vacías (no llaman a Solr); `*_nosyn`; las
  firmas acordadas; y que los endpoints de Persona 4 funcionan con este motor.
- **De configuración:** `solrconfig.xml` es válido y declara `/select`,
  resaltado, corrector y autocompletado; no usa el esquema genérico; los
  campos y tipos que usa existen en `managed-schema` (se omite mientras ese
  archivo sea la plantilla vacía).
- **De integración (Solr real):** AND, OR y NOT; la ponderación cambia el
  orden; conteos de facetas con filtros; snippets con `<mark>`; paginación sin
  repetidos; orden por fecha; acentos, plurales y sinónimos; consultas sin
  resultados.

### Estado de las pruebas

- La suite completa del backend pasa sin Solr, tanto en esta rama como
  combinada con la rama de Persona 2 (278 pruebas, 52 *skipped* de
  integración).
- **Pendiente:** ejecutar las pruebas de integración con Solr 9.8 activo. En
  el entorno donde se programó el módulo no fue posible descargar Solr, así
  que la configuración y las consultas solo se verificaron con el Solr
  simulado. Si algo falla, el mensaje de la prueba indica qué búsqueda no
  devolvió lo esperado.

## Integración con los demás módulos

### Persona 1: crawling e indexación

- Se usan los campos acordados del esquema; no hace falta cambiar el crawler.
- Con `autoSoftCommit`, los documentos aparecen en la búsqueda en unos
  segundos aunque no se haga commit.

### Persona 2: análisis del español y sinónimos

- Se usan `text_es` (con sinónimos) y los campos `*_nosyn` para
  `expand_synonyms=False`, como propuso Persona 2.
- El corrector usa `spell` / `text_spell`, y el autocompletado usa `title`
  con `text_spell`.
- Las pruebas de configuración comprueban que los campos que usa
  `solrconfig.xml` existen en `managed-schema`.

### Persona 4: API e interfaz

Las rutas actuales funcionan sin cambios (hay una prueba que lo comprueba).
Sugerencias para cuando se integre:

1. **Errores de sintaxis → 422.** Una consulta booleana inválida lanza
   `InvalidQueryError` (`ValueError`). Ahora mismo `handle_search_request` no
   la captura y FastAPI respondería 500. Basta con agregar en `routes.py`:

   ```python
   except ValueError as exc:
       raise HTTPException(status_code=422, detail=str(exc)) from exc
   ```

2. **Resaltado en la interfaz.** `snippet` ya trae los términos marcados por
   Solr con `<mark>` (incluidos plurales, palabras sin acento y sinónimos) y
   el resto escapado. `ResultCard.vue` hoy quita las etiquetas y vuelve a
   resaltar en JavaScript; puede mostrarse directamente con
   `v-html="result.snippet"`.
3. **Facetas.** Se devuelven como `{"category": {"valor": conteo}}`; el
   `facetValues()` actual ya las lee. Los conteos pueden mostrarse junto a
   cada filtro.
4. **Corrección en resultados.** `suggestions` y `correction` se devuelven
   vacíos; si se quiere el aviso "¿Quisiste decir…?" en la página de
   resultados, la API puede llenarlos con `check_query_spelling()`.
5. **Sinónimos.** `get_search_results` acepta `expand_synonyms`; la API ya lo
   valida pero las rutas todavía no lo exponen como parámetro.

## Límites conocidos

- La búsqueda booleana no admite comodines (`progra*`), búsquedas por campo ni
  proximidad; esos caracteres se tratan como texto.
- `NOT` solo excluye documentos: una consulta solo con `NOT` devuelve todo el
  índice menos esos documentos, con la misma puntuación.
- El autocompletado distingue acentos (`programacion` no sugiere
  `programación`) porque `text_spell` los conserva. Si se quiere lo
  contrario, Persona 2 puede agregar un tipo con `ASCIIFoldingFilter` para el
  sugeridor.
- Con un corpus pequeño, `maxQueryFrequency=0.01` hace que una palabra que
  aparece en más del 1 % de los documentos se considere bien escrita; puede
  ajustarse en `solrconfig.xml`.
