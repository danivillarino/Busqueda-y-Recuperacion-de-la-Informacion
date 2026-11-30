# Persona 4: API, sugerencias e interfaz web

Este documento describe las responsabilidades de Persona 4, como ejecutar la
interfaz y la API, como probar el frontend sin depender de los modulos de
Persona 2 o Persona 3 y como integrarlo con el resto del proyecto.

## Alcance del modulo

Persona 4 conecta la interfaz Vue con FastAPI, implementa las rutas acordadas y
consume las sugerencias de Solr. No implementa los algoritmos de
preprocesamiento o busqueda que corresponden a Persona 2 y Persona 3.

Los archivos principales son:

- `backend/app/api/routes.py`: validacion de parametros y endpoints REST.
- `backend/app/main.py`: aplicacion FastAPI, router y CORS.
- `backend/app/suggestions/suggestions.py`: sugerencias y correccion ortografica
  mediante Solr.
- `backend/app/solr_client.py`: cliente compartido; el handler de Solr tambien
  permite consultar SuggestComponent.
- `frontend/src/services/searchService.js`: comunicacion centralizada con la API.
- `frontend/src/components/`: encabezado, cuadro de busqueda, pie de pagina y
  tarjeta de resultado.
- `frontend/src/views/`: buscador, resultados y busqueda avanzada.

La interfaz incluye sugerencias al escribir, correccion ortografica,
resultados con titulo, URL, snippet y relevancia, filtros disponibles,
paginacion y estados visibles de carga, error y cero resultados. No incluye
una pantalla de informacion del proyecto.

## Endpoints utilizados

La URL base local es `http://localhost:8000/api`.

| Metodo y ruta | Funcion |
|---|---|
| `GET /api/search` | Busqueda general y filtros disponibles. |
| `GET /api/search/boolean` | Busqueda con operador AND, OR o NOT. |
| `GET /api/search/weighted` | Busqueda ponderada por titulo, descripcion y contenido. |
| `GET /api/search/facets` | Busqueda facetada. |
| `GET /api/search/suggestions` | Autocompletado mediante SuggestComponent. |
| `GET /api/search/spellcheck` | Correccion mediante SpellCheckComponent. |
| `GET /api/health` | Estado de FastAPI y conexion con Solr. |
| `POST /api/crawler/run` | Solicita crawling; deshabilitado de forma predeterminada. |

Los parametros y respuestas detallados estan en
[`docs/api_contract.md`](./docs/api_contract.md).

## Requisitos para la integracion real

- Python y las dependencias de `backend/requirements.txt`.
- Node.js y npm.
- FastAPI en el puerto `8000`.
- Solr en la URL/coleccion acordadas (`http://localhost:8983/solr/buscador_es`
  por defecto).
- Los endpoints del motor de Persona 3 implementados para ejecutar busquedas.
- SuggestComponent y SpellCheckComponent configurados en Solr para sugerencias
  y correcciones.

El frontend consume FastAPI, nunca Solr directamente. La URL de la API se puede
configurar con `VITE_API_URL`; consulta `frontend/.env.example`. FastAPI permite
por defecto los origenes locales de Vite definidos por `CORS_ORIGINS`.

El crawler remoto permanece deshabilitado salvo que se configure
`ENABLE_CRAWLER_API=true` y una lista restringida en `CRAWLER_ALLOWED_HOSTS`.
No habilitarlo en un entorno accesible publicamente sin controles adicionales.

## Ejecutar localmente

### API

Desde PowerShell:

```powershell
Set-Location .\backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

La API usa las variables de entorno del proceso. `backend/.env.example` sirve
como referencia; FastAPI no carga automaticamente un archivo `.env`.

Verificar el estado:

```powershell
Invoke-RestMethod "http://localhost:8000/api/health"
```

### Frontend

En otra terminal:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Abrir la URL local que imprime Vite, normalmente `http://localhost:5173`.
Para verificar la compilacion de produccion:

```powershell
npm run build
```

## Pruebas del frontend sin Persona 2 ni Persona 3

Se probaron las vistas con respuestas JSON simuladas del API, sin consultar
Solr ni los algoritmos de busqueda de otras personas. Los casos ejecutados
fueron:

1. Sugerencias y correccion de consulta.
2. Busqueda general y renderizado de una tarjeta de resultado.
3. Avance de pagina y actualizacion de resultados.
4. Estado sin resultados y sugerencia alternativa.
5. Error HTTP de la API y mensaje visible de recuperacion.
6. Envio de busqueda avanzada ponderada.

Estos casos pasaron en navegador con respuestas mock. Los archivos temporales
usados para simular la API se retiraron despues de la prueba; no quedan casos,
servidores mock ni datos de prueba en el repositorio. La compilacion de Vite
tambien se verifico con `npm run build`.

Esta prueba valida la interfaz y el contrato que consume, pero no demuestra que
la busqueda real este integrada. Al conectar los modulos definitivos, repetir
las busquedas con FastAPI y Solr activos. Si Persona 3 aun no implementa las
funciones del motor, la API responde `503` explicitamente. Si SuggestComponent
no esta configurado, el endpoint de sugerencias responde un error; la interfaz
lo muestra sin inventar resultados.

## Integracion con las demas personas

### Persona 1: crawling e indexacion

- Persona 4 expone `POST /api/crawler/run`, que llama al crawler existente.
- El endpoint valida URLs y limites y esta deshabilitado por defecto.
- La interfaz no hace crawling ni accede directamente al indice.

### Persona 2: preprocesamiento y analisis de espanol

- La API y la interfaz no vuelven a tokenizar ni procesar el contenido.
- Coordinar los nombres y tipos de campo usados por el esquema de Solr.
- La normalizacion de texto y los analizadores son responsabilidad del modulo
  de Persona 2.

### Persona 3: busqueda

- FastAPI delega las busquedas a las funciones de `backend/app/search/search_engine.py`.
- Persona 4 adapta las solicitudes y respuestas; no implementa los algoritmos
  de recuperacion.
- Al integrar, comprobar busqueda general, booleana, ponderada, facetas,
  snippets, sinonimos y paginacion contra el motor real.

## Estado y limites

- Los resultados simulados solo se usaron durante las pruebas temporales y no
  estan incluidos en la aplicacion.
- Un error de conexion o un `503` del motor se muestra como error, no como una
  lista de resultados ficticios.
- Las sugerencias reales dependen de la configuracion de SuggestComponent en
  Solr; las correcciones dependen de SpellCheckComponent.
- Cambiar la URL o el origen de Vite puede requerir ajustar `VITE_API_URL` y
  `CORS_ORIGINS`, respectivamente.
