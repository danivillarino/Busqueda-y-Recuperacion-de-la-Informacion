# Persona 1: crawling e indexacion

Este documento describe el modulo de crawling e indexacion de paginas HTML, como ejecutarlo y como conectarlo con Solr y con los demas componentes del proyecto.

## Alcance del modulo

El codigo principal esta en `backend/app/crawler/crawler.py`. Sus responsabilidades son:

- Normalizar URLs HTTP/HTTPS, resolver enlaces relativos y quitar fragmentos.
- Consultar y aplicar las reglas de `robots.txt` antes de solicitar cada pagina.
- Descargar paginas y devolver el HTML, la URL final y el codigo HTTP.
- Limpiar contenido HTML, eliminando scripts, estilos, navegacion y otros elementos secundarios.
- Evitar solicitudes repetidas y documentos duplicados al combinar URLs semilla.
- Limitar la cantidad total de paginas visitadas por ejecucion.
- Extraer titulo, texto, descripcion y metadatos de una pagina.
- Seguir enlaces dentro del mismo host y puerto, respetando los limites recibidos.
- Enviar documentos a Solr mediante el cliente compartido de `backend/app/solr_client.py`.

El crawler no hace busqueda ni preprocesamiento linguistico. Conserva el texto extraido para que Solr y el modulo de Persona 2 apliquen el analisis de espanol acordado.

## Contrato de funciones

| Funcion | Resultado |
|---|---|
| `normalize_url(url, base_url="")` | URL absoluta normalizada o cadena vacia si no es HTTP/HTTPS valida. |
| `crawl_url(url)` | Diccionario con `html`, `url` final y `status_code`; agrega `error` si falla la solicitud. |
| `clean_html_content(html)` | Texto legible sin etiquetas ni elementos secundarios comunes. |
| `extract_page_data(html, url)` | Documento listo para indexarse en Solr. |
| `extract_links(html, base_url)` | Enlaces HTTP/HTTPS absolutos, unicos en la pagina y sin extensiones de archivo comunes. |
| `crawl_website(start_url, max_pages, max_depth)` | Lista de documentos extraidos de un sitio. No los indexa. |
| `run_crawler(start_urls, max_pages, max_depth)` | Ejecuta el crawling e indexa los documentos mediante `add_documents()`. |

Un documento tiene esta forma:

```python
{
    "id": "https://ejemplo.com/articulo",
    "url": "https://ejemplo.com/articulo",
    "title": "Titulo de la pagina",
    "content": "Texto extraido de la pagina",
    "description": "Descripcion HTML si existe",
    "domain": "ejemplo.com",
    "category": "Categoria si existe",
    "language": "es",
    "crawled_at": "2026-11-30T10:00:00Z"
}
```

Los metadatos que no existan en la pagina se envian como cadenas vacias. `id` se deriva de la URL normalizada; al volver a indexar una URL, Solr puede reemplazar el documento que ya tenga ese mismo identificador.

`run_crawler()` devuelve:

```python
{
    "visited": 1,
    "indexadas": 1,
    "indexed": 1,
    "errores": [],
    "errors": []
}
```

Los nombres en espanol e ingles se mantienen para facilitar la integracion existente. `visited` cuenta intentos de descarga; `indexed` e `indexadas` cuentan documentos enviados correctamente. Los errores HTTP y de indexacion aparecen en ambas listas.

## Requisitos

- Python instalado y las dependencias de `backend/requirements.txt`.
- Solr activo y con el core/coleccion `buscador_es`.
- Acceso de red a las paginas elegidas.

El cliente usa estos valores predeterminados, configurables por variables de entorno:

| Variable | Predeterminado | Uso |
|---|---|---|
| `SOLR_URL` | `http://localhost:8983/solr` | URL base de Solr. |
| `SOLR_COLLECTION` | `buscador_es` | Core o coleccion destino. |
| `REQUEST_TIMEOUT` | `15` | Timeout HTTP en segundos. |
| `USER_AGENT` | `BusquedaRecuperacionCrawler/1.0 (+http://localhost)` | Identificacion en solicitudes web. |

Si Python corre directamente en Windows y Solr en Docker con el puerto `8983` publicado, `localhost` es la direccion correcta. Si Python tambien corre dentro de Docker, configura `SOLR_URL` usando el nombre del servicio/host de Solr dentro de la red de Docker, no `localhost`.

## Preparar Solr con Docker

Desde PowerShell, crear el contenedor solo si aun no existe:

```powershell
docker volume create solr_data
docker run -d --name solr -p 8983:8983 -v solr_data:/var/solr solr:9.8 solr-precreate buscador_es
```

Si el contenedor ya existe y esta detenido:

```powershell
docker start solr
```

Verificar que esta activo y que el puerto esta publicado:

```powershell
docker ps --filter "name=^/solr$"
Invoke-RestMethod "http://localhost:8983/solr/admin/info/system?wt=json"
```

El archivo `docker-compose.yml` del repositorio debe configurarse por el equipo antes de usar `docker compose`; actualmente no sustituye los comandos anteriores.

## Instalar dependencias y ejecutar las pruebas

Desde la raiz del repositorio:

```powershell
Set-Location .\backend
python -m pip install -r requirements.txt
python -m pytest -q
```

Para ejecutar unicamente los casos de crawling:

```powershell
python -m pytest tests/test_crawler.py -q
```

Las pruebas unitarias simulan HTTP y Solr donde corresponde, por lo que sirven aunque Docker no este activo. La suite existente tambien incluye una prueba del formato de escritura del cliente de Solr.

## Ejecutar una prueba real de crawling e indexacion

Desde `backend`, puede probarse una sola pagina sin seguir sus enlaces:

```powershell
@'
from app.crawler.crawler import run_crawler

resultado = run_crawler(
    ["https://www.gob.mx/"],
    max_pages=1,
    max_depth=0,
)
print(resultado)
'@ | python -
```

Una respuesta satisfactoria debe mostrar `visited: 1`, `indexed: 1` y listas de errores vacias. Esto agrega o actualiza el documento de `gob.mx` en el indice compartido; no es una simulacion.

Para leer una muestra de documentos desde el mismo core:

```powershell
python -c "from app.solr_client import execute_query; print(execute_query({'q':'*:*','rows':5}))"
```

Tambien puede verificarse Solr directamente:

```powershell
Invoke-RestMethod "http://localhost:8983/solr/buscador_es/select?q=*:*&rows=5&wt=json"
```

## Usar las URL semilla

`data/seed_urls.txt` contiene actualmente:

```text
https://www.gob.mx/
https://www.inegi.org.mx/
https://elpais.com/mexico/
```

Para procesarlas como paginas iniciales (sin recorrer enlaces), desde `backend`:

```powershell
@'
from pathlib import Path
from app.crawler.crawler import run_crawler

urls = [
    line.strip()
    for line in Path("../data/seed_urls.txt").read_text(encoding="utf-8").splitlines()
    if line.strip() and not line.lstrip().startswith("#")
]
print(run_crawler(urls, max_pages=len(urls), max_depth=0))
'@ | python -
```

La disponibilidad y el contenido de sitios externos pueden cambiar. El resultado depende de que respondan al momento de ejecutar el crawler.

## Integracion con los demas modulos

### Persona 2: preprocesamiento y analisis de espanol

- Los campos enviados a Solr son `title`, `content` y `description`, ademas de los metadatos de la tabla anterior.
- El crawler limpia HTML, pero no tokeniza, elimina stopwords ni aplica stemming.
- Coordinar con Persona 2 el analizador `text_es` del esquema de Solr y evitar procesar el mismo contenido dos veces.
- No cambiar unilateralmente nombres o tipos de campos del indice.

### Persona 3: busqueda

- Persona 3 consulta los documentos desde Solr mediante `backend/app/solr_client.py`.
- Las consultas deben usar los mismos nombres de campo que emite el crawler.
- Confirmar que el core `buscador_es` y el esquema compartido son los mismos para indexacion y busqueda.

### Persona 4: FastAPI

- La ruta acordada es `POST /api/crawler/run`.
- El endpoint debe validar `start_urls`, `max_pages` y `max_depth`, llamar a `run_crawler()` y devolver su resumen JSON.
- El frontend debe comunicarse con FastAPI, no llamar al crawler ni a Solr directamente.
- Restringir el endpoint a usuarios autorizados o al entorno de desarrollo: puede iniciar solicitudes a sitios externos.

Ejemplo de llamada interna desde un endpoint:

```python
from app.crawler.crawler import run_crawler

resultado = run_crawler(
    start_urls=["https://www.gob.mx/"],
    max_pages=1,
    max_depth=0,
)
```

## Limites y cuidados actuales

- Antes de descargar paginas, el crawler consulta `robots.txt` por origen, identifica la solicitud con `USER_AGENT` y aplica `RobotFileParser`, incluidas las URL de destino de redirecciones HTTP. La respuesta se almacena en cache por cinco minutos. Si `robots.txt` responde 404, se permite el acceso; ante otro estado HTTP o un error de conexion, se bloquea el rastreo de forma conservadora y se reporta el motivo.
- Respetar `robots.txt` no reemplaza revisar los terminos del sitio y las politicas del proyecto. Probar primero con limites pequenos y no saturar sitios.
- No hay pausas entre solicitudes ni reintentos automaticos. Probar primero con limites pequenos y no saturar sitios.
- `max_depth=0` solo procesa la URL inicial. `max_pages` limita las visitas intentadas: `crawl_website()` aplica el limite a un sitio y `run_crawler()` comparte el limite entre todas las semillas. Las URLs semilla y los documentos con el mismo identificador se deduplican antes de indexar.
- El campo `language` se obtiene de metadatos HTML cuando estan presentes; no es una deteccion automatica del idioma.
- La configuracion del esquema/analizadores de `solr/config` debe ser coordinada con Persona 2 e integracion. Que Solr acepte una actualizacion no garantiza por si solo que el analisis linguistico definitivo ya este configurado.
- Los errores de una pagina se reportan en `run_crawler()`. `crawl_website()` devuelve solo los documentos obtenidos.
