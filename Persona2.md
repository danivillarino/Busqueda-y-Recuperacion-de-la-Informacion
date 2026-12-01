# Persona 2: preprocesamiento del español y expansión semántica

Este documento describe el módulo de preprocesamiento de texto en español, la
configuración lingüística de Solr y la expansión de consultas mediante
sinónimos: cómo probarlos y cómo conectarlos con los demás componentes del
proyecto.

## Alcance del módulo

Los archivos de Persona 2 son:

- `backend/app/preprocessing/preprocessing.py`: normalización, acentos,
  tokenización, stopwords y stemming en Python.
- `backend/app/semantic/synonyms.py`: carga, validación, consulta y expansión
  de sinónimos.
- `solr/config/managed-schema`: campos del índice y analizadores de español.
- `solr/config/stopwords_es.txt`: palabras vacías (las usan Solr **y** Python).
- `solr/config/synonyms_es.txt`: grupos de sinónimos (los usan Solr **y**
  Python).
- `backend/tests/test_preprocessing.py` y `backend/tests/test_synonyms.py`:
  pruebas unitarias, de configuración y de integración.

Sus responsabilidades son:

- Configurar en Solr la tokenización, las minúsculas, el tratamiento de
  acentos, las stopwords y el stemming del español (tipo de campo `text_es`).
- Configurar la expansión de consultas con `SynonymGraphFilterFactory`.
- Ofrecer en Python las mismas operaciones, con resultados idénticos a los de
  Solr, para pruebas y para los casos en que el backend necesite tokens.
- Mantener y documentar el diccionario de sinónimos.

El módulo no indexa documentos ni ejecuta búsquedas: eso corresponde a
Persona 1 y Persona 3.

## Python y Solr analizan igual

El analizador `text_es` y `preprocess_text()` aplican los mismos pasos en el
mismo orden, y leen los mismos archivos de stopwords y sinónimos:

| Paso | Solr (`text_es`) | Python |
|---|---|---|
| 0. Quitar caracteres invisibles y tildes descompuestas | `PatternReplaceCharFilterFactory` | `normalize_text()` + `remove_accents()` |
| 1. Tokenizar | `StandardTokenizerFactory` | `tokenize_text()` |
| 2. Minúsculas | `LowerCaseFilterFactory` | `str.lower()` |
| 3. Quitar acentos (incluida la ñ) | `ASCIIFoldingFilterFactory` | `remove_accents()` |
| 4. Sinónimos (**solo al consultar**) | `SynonymGraphFilterFactory` | `expand_query()` |
| 5. Stopwords | `StopFilterFactory` | `remove_stopwords()` |
| 6. Stemming ligero | `SpanishLightStemFilterFactory` | `stem_text()` (traducción del stemmer de Lucene) |

Ejemplo: `"Los niños estudian programación en las escuelas"` produce
`["nin", "estudian", "programacion", "escuel"]` en Python y en Solr.

Decisiones tomadas:

- **Los sinónimos se aplican solo al consultar.** Cambiar sinónimos no
  requiere reindexar, solo recargar el core; el índice no crece y las frases
  de varias palabras funcionan sin `FlattenGraphFilter`.
- **Los acentos se quitan antes de aplicar stopwords y sinónimos.** Las
  búsquedas funcionan igual con o sin acentos. Por eso `stopwords_es.txt` y
  `synonyms_es.txt` se escriben **sin acentos**.
- **Se usa un stemmer ligero** (`SpanishLightStem`) en lugar de Snowball: solo
  quita género y número, con menos falsos positivos.
- **Stopwords:** se usa la lista Snowball de español, sin
  `estado/estados/estada/estadas`, que en un corpus mexicano son palabras de
  contenido ("Estado de México").
- **Se conservan los valores originales:** todos los campos acordados son
  `stored="true"`. El análisis solo afecta al índice, no al texto almacenado.

## Contrato de funciones

### `preprocessing.py`

| Función | Resultado |
|---|---|
| `normalize_text(text)` | Texto con espacios unificados y sin caracteres invisibles; conserva mayúsculas, acentos y puntuación. `None` devuelve `""`. |
| `remove_accents(text)` | Copia sin diacríticos (`"año"` → `"ano"`). El original no cambia. |
| `tokenize_text(text)` | Tokens con su forma original (`"¿Qué es?"` → `["Qué", "es"]`). |
| `remove_stopwords(tokens, language="spanish")` | Tokens sin palabras vacías, sin distinguir mayúsculas ni acentos. Otro idioma lanza `ValueError`. |
| `stem_text(tokens)` | Raíces en minúscula (`["perros"]` → `["perr"]`). |
| `preprocess_text(text)` | Cadena completa: los términos tal como los indexa Solr. |
| `get_stopwords()` | Adicional: el conjunto de stopwords que comparten Solr y Python. |

### `synonyms.py`

| Función | Resultado |
|---|---|
| `load_synonyms(file_path)` | `{"coche": ["automovil", "auto", "carro"], ...}`, normalizado y sin que un término sea sinónimo de sí mismo. |
| `get_synonyms(term)` | Sinónimos del término, sin distinguir mayúsculas ni acentos. `[]` si no tiene. |
| `validate_synonyms(file_path)` | `True` o `False`. |
| `expand_query(query)` | Términos originales y después sus equivalentes. |
| `find_synonym_errors(file_path)` | Adicional: errores con número de línea, para saber por qué falla la validación. |

Ejemplo:

```python
from app.semantic.synonyms import expand_query

expand_query("Coche rojo")
# ["Coche", "rojo", "automovil", "auto", "carro"]
```

`expand_query` conserva los términos originales y expande un solo nivel, sin
duplicados. Reconoce frases como "telefono movil". `get_synonyms` y
`expand_query` usan `solr/config/synonyms_es.txt` por defecto y vuelven a leer
el archivo si cambia.

## Campos del esquema

Los campos acordados en la sección 4 del documento de división conservan sus
nombres y tipos:

| Campo | Tipo |
|---|---|
| `id`, `url`, `domain`, `category`, `language` | `string` |
| `title`, `content`, `description` | `text_es` |
| `crawled_at` | `pdate` |

Además, Solr llena estos **campos derivados** con `copyField`. El crawler no
los envía, así que no cambian nada para Persona 1:

| Campo | Tipo | Uso |
|---|---|---|
| `title_nosyn`, `description_nosyn`, `content_nosyn` | `text_es_nosyn` | Buscar **sin** sinónimos cuando `expand_synonyms=false`. |
| `spell` | `text_spell` | Corrector ortográfico: sugiere palabras con acento (`programación`), no raíces. |

Los campos derivados son una propuesta para Persona 3 y Persona 4; pueden
retirarse si el equipo no los usa.

## Requisitos

- Python y las dependencias de `backend/requirements.txt`. El módulo no agrega
  dependencias nuevas.
- Para las pruebas de integración: Solr activo con el core `buscador_es`
  creado con la configuración de `solr/config`.

## Preparar Solr con la configuración del proyecto

El core debe crearse con los archivos de `solr/config`. Si se crea solo con
`solr-precreate buscador_es`, Solr usa su esquema genérico y no aplica el
análisis de español. Desde PowerShell, en la raíz del repositorio:

```powershell
docker run -d --name solr -p 8983:8983 `
  -v "${PWD}\solr\config:/opt/solr/server/solr/configsets/buscador_es/conf" `
  solr:9.8 solr-precreate buscador_es /opt/solr/server/solr/configsets/buscador_es
```

Si ya existe un contenedor `solr` con el esquema genérico, hay que eliminarlo
(`docker rm -f solr`) y crearlo de nuevo. Si se usó un volumen, también hay que
borrarlo, porque conserva el core anterior. Después se vuelve a indexar con el
crawler de Persona 1.

Este comando no se probó con Docker. Las pruebas se hicieron con Solr 9.8.1
instalado localmente, la misma versión que usa la imagen `solr:9.8`.

**Importante:** `solr/config/solrconfig.xml` sigue vacío (corresponde a
Persona 3) y el core no arranca sin él. El `solrconfig.xml` por defecto de
Solr tampoco sirve tal cual: activa el modo *schemaless* y hace referencia a
`text_general` y `_text_`, que no existen en este esquema. Para las pruebas se
usó uno mínimo con:

- `/select` con `df=content`.
- `SpellCheckComponent` con `queryAnalyzerFieldType=text_spell`,
  `field=spell` y `DirectSolrSpellChecker`.

El nombre de archivo `managed-schema` (sin `.xml`) funciona en Solr 9.8.1.

Para verificar que el esquema se cargó:

```powershell
Invoke-RestMethod "http://localhost:8983/solr/buscador_es/schema/fieldtypes/text_es"
```

## Instalar dependencias y ejecutar las pruebas

Desde la raíz del repositorio:

```powershell
Set-Location .\backend
python -m pip install -r requirements.txt
python -m pytest tests/test_preprocessing.py tests/test_synonyms.py -v
```

Sin Solr se ejecutan las pruebas unitarias y de configuración; las de
integración aparecen como *skipped*. Para ejecutarlas también con Solr activo:

```powershell
$env:SOLR_INTEGRATION = "1"
python -m pytest tests -v
Remove-Item Env:SOLR_INTEGRATION
```

Las pruebas de integración de sinónimos **escriben** tres documentos con id
`test-persona2-*` en el core y los borran al terminar, aunque fallen.

### Qué cubren las pruebas

- **Unitarias:** cada función, con casos límite: textos vacíos o `None`,
  Unicode descompuesto, caracteres invisibles, números, guiones, mayúsculas,
  comas escapadas (`\,`) en el archivo de sinónimos, archivos que no están en
  UTF-8 y recarga del archivo cuando cambia.
- **De configuración (sin Solr):** el XML del esquema es válido y contiene los
  campos acordados con sus tipos; el orden de los filtros coincide con Python;
  la indexación y la consulta solo difieren en los sinónimos; y los archivos
  de stopwords y sinónimos no tienen acentos ni duplicados.
- **De integración (con Solr):**
  - los términos que genera Solr son idénticos a los de Python;
  - se recuperan documentos por sinónimos: "coche" encuentra "automóvil",
    "celular" encuentra "teléfono móvil" e "ia" encuentra "inteligencia
    artificial";
  - los campos `*_nosyn` no expanden sinónimos;
  - la búsqueda no distingue acentos, mayúsculas ni plurales;
  - los valores almacenados conservan acentos y mayúsculas.

Resultados obtenidos con Solr 9.8.1:

- La suite completa del backend (221 pruebas, incluidas las de Persona 1 y
  Persona 4) pasó.
- Un fuzzing de 500 frases aleatorias, con mayúsculas, tildes descompuestas,
  espacios no separables y guiones suaves, no encontró diferencias entre
  Python y Solr.
- Se introdujeron a propósito 9 errores típicos (pruebas de mutación) y en
  todos los casos falló al menos una prueba.

## Cómo agregar sinónimos

Las instrucciones completas están al inicio de `solr/config/synonyms_es.txt`.
En resumen:

1. Agregar una línea con el tipo de relación que se necesite:
   - `coche, automovil, auto, carro`: términos equivalentes entre sí.
   - `pc => computadora`: relación en un solo sentido.

   **No usar acentos ni ñ.**
2. Validar el archivo:
   ```powershell
   Set-Location .\backend
   python -m pytest tests/test_synonyms.py -q
   ```
3. Recargar el core. No hace falta reindexar:
   ```powershell
   Invoke-RestMethod "http://localhost:8983/solr/admin/cores?action=RELOAD&core=buscador_es"
   ```

## Integración con los demás módulos

### Persona 1: crawling e indexación

- Enviar el texto **original** a Solr, como ya se hace. No llamar a
  `preprocess_text()` antes de indexar: Solr ya analiza el texto y se aplicaría
  dos veces.
- El crawler envía exactamente los campos del esquema. Solr acepta su formato
  de fecha con microsegundos (`2026-11-30T10:00:00.123456Z`).
- Si el core se creó con el esquema genérico, hay que recrearlo como se indica
  arriba y reindexar.

### Persona 3: búsqueda

- **No agregar el resultado de `expand_query()` a la consulta `q`**: Solr ya
  expande los sinónimos en `title`, `description` y `content`, y se
  expandirían dos veces.
- Para `expand_synonyms=False`, consultar `title_nosyn`, `description_nosyn` y
  `content_nosyn` con los mismos pesos, por ejemplo
  `qf=title_nosyn^5 description_nosyn^3 content_nosyn^1`. El resaltado
  (`hl.fl=content`) sigue funcionando con los campos originales.
- Al escribir `solrconfig.xml`, no usar `text_general` ni `_text_`; usar
  `df=content` y el corrector ortográfico sobre el campo `spell`, como se
  describe arriba.

### Persona 4: API e interfaz

- La API y la interfaz no deben volver a procesar el texto.
- `expand_query()` sirve para mostrar en la interfaz "también se buscó:
  automóvil, auto, carro" sin repetir la búsqueda.
- El campo `spell` está pensado para `get_spelling_suggestions()`. Con la
  configuración de prueba, `programacion pythn` se corrigió a
  `programación python`.
- `SuggestComponent` puede usar `title`, que está almacenado.

## Límites y cuidados actuales

- **Las palabras de menos de 5 letras no se reducen**, por una regla del
  stemmer de Lucene: "niño" y "niños" no comparten raíz.
- **Los sinónimos se comparan antes del stemming**: "coches" (plural) no
  coincide con la entrada "coche". Si un plural importa, se agrega al grupo.
- **Al quitar acentos, algunas palabras se confunden**: "sería" coincide con
  la stopword "seria", y "año" con "ano". Es el costo de que las búsquedas
  funcionen sin acentos.
- **`tokenize_text()` aproxima al tokenizador de Solr.** Se verificó con las
  frases de prueba y con el fuzzing, pero ante un caso raro manda Solr.
- **Tras cambiar `stopwords_es.txt` hay que recargar el core y reindexar.**
  Tras cambiar `synonyms_es.txt` basta con recargar.
- Las dos limitaciones del stemmer y de los sinónimos están documentadas con
  pruebas, para que no se confundan con errores.
