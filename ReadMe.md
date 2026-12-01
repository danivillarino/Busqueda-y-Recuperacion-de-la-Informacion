# Búsqueda y Recuperación de la Información en la Web

## Integrantes del equipo

- **Andrea Baeza Estrella**
- **Erick Gilberto Gómez Manzanero**
- **Marco Antonio Magaña Mis**
- **Daniela Villarino Budip**

## Presentación del equipo

| NOMBRES                    | FOTO                                                                                            |
| -------------------------- | ----------------------------------------------------------------------------------------------- |
| Andrea Baeza Estrella| <img src="./assets/img/profile_pictures/AndreaBaeza.JPG" width="30%" alt="foto"/>         |
| Erick Gilberto Gómez Manzanero| <img src="./assets/img/profile_pictures/presentacion.jpeg" width="30%" alt="foto"/>         |
| Marco Antonio Magaña Mis | <img src="./assets/img/profile_pictures/MarcoA.jpeg" width="30%" alt="fotoo"/>        |
| Daniela Villarino Budip    | <img src="./assets/img/profile_pictures/dani_villarino.jpg" width="30%" alt="foto"/> |

---


## Estructura del repositorio y ramas del grupo

Las ramas principales de este proyecto se usan para separar las actividades
entregadas del proyecto final. Para abrir el contenido de una rama se puede
usar su dirección en GitHub o cambiar de rama con `git switch`.

| Rama | Contenido | Dirección |
| --- | --- | --- |
| **Modulo-Indizacion_y_Busqueda** | **Actividad:** aplicación Flask con carga de documentos `.txt`, conexión a MySQL/MariaDB, construcción de un índice invertido y búsqueda por relevancia con tf-idf y similitud coseno. Incluye `indexador.py`, `buscador.py`, `esquema.sql`, `templates/`, `static/` y documentos de prueba. | [Abrir rama](https://github.com/danivillarino/Busqueda-y-Recuperacion-de-la-Informacion/tree/Modulo-Indizacion_y_Busqueda) |
| **Modulo-Busqueda-FULLTEXT** | **Actividad:** versión que incorpora búsquedas `MATCH … AGAINST` de MySQL/MariaDB mediante índices FULLTEXT. Conserva el buscador tf-idf anterior para comparar ambos métodos, con modos de lenguaje natural, booleano y expansión, además de una interfaz para mostrar ambos rankings. | [Abrir rama](https://github.com/danivillarino/Busqueda-y-Recuperacion-de-la-Informacion/tree/Modulo-Busqueda-FULLTEXT) |
| **Sistema-de-busqueda-y-recuperacion** | **Proyecto final: sistema de búsqueda y recomendación Luma Search.** Implementa crawling HTML, preprocesamiento en español, búsquedas general y booleana, relevancia ponderada, facetas, autocompletado, corrección ortográfica y expansión semántica. Está dividido en una interfaz Vue 3/Vite, una API FastAPI y Apache Solr, con configuración Docker. | [Abrir rama](https://github.com/danivillarino/Busqueda-y-Recuperacion-de-la-Informacion/tree/Sistema-de-busqueda-y-recuperacion) |

Los dos módulos con prefijo `Modulo-` corresponden a actividades individuales
del curso. La rama
`Sistema-de-busqueda-y-recuperacion` es la integración final del sistema y debe
considerarse el proyecto principal del equipo.

### Contenido principal del proyecto final

```text
frontend/          Interfaz web Vue 3 y Vite
backend/           API FastAPI, crawler y procesamiento de búsquedas
solr/config/       Esquema, analizadores, stopwords y sinónimos de Solr
data/              URL semilla para el crawler
docker-compose.yml Configuración de los servicios
```

