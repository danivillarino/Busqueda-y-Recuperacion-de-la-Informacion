---
name: "Luma Search — Sistema de Diseño"
description: "Sistema de diseño minimalista, profesional y luminoso en tonos morados y lavanda para Luma Search, buscador inteligente en español."
---

## Overview

Luma Search es un buscador inteligente de información en español diseñado como un producto SaaS moderno, limpio y confiable. La experiencia visual prioriza la legibilidad, el escaneo rápido de resultados y la claridad jerárquica mediante espacios generosos, tarjetas de bordes suaves con sombras muy sutiles y una paleta morada y lavanda equilibrada.

- **Personalidad:** Preciso, sereno, contemporáneo y accesible.
- **Estilo:** Minimalismo funcional tipo SaaS con capas tonales suaves en lila y lavanda, sin saturación cromática ni ornamentos innecesarios.
- **Idioma:** Español (títulos en estilo oración, etiquetas concisas con verbos de acción).

## Colors

La identidad cromática parte del morado principal (`#7041C6`) y su variante profunda (`#4B278C`) para acciones clave, foco e indicadores de relevancia, equilibrados con superficies en blanco puro (`#FFFFFF`), fondo principal (`#FAF9FC`) y acentos suaves en lila claro (`#F4EFFC`) y lavanda (`#E9DDFB`).

- **Primary (`#7041C6`) y Primary Dark (`#4B278C`):** Botones principales, enlaces activos, resaltado de términos y estados hover/active.
- **Lavender (`#E9DDFB`) y Lilac (`#F4EFFC`):** Contenedores secundarios, chips de filtros activos, resaltado suave de coincidencias (`<mark>`) y fondos de sugerencias.
- **Surface (`#FAF9FC`) y Surface Card (`#FFFFFF`):** Fondo general de la aplicación y tarjetas de resultados limpias.
- **On-Surface (`#292335`) y On-Surface Variant (`#615C66` / `#827B8D`):** Jerarquía tipográfica principal y metadatos secundarios.

```yaml
colors:
  primary: "#7041C6"
  on-primary: "#FFFFFF"
  primary-dark: "#4B278C"
  on-primary-dark: "#FFFFFF"
  primary-hover: "#5E32B0"
  lavender: "#E9DDFB"
  on-lavender: "#292335"
  lilac: "#F4EFFC"
  on-lilac: "#292335"
  surface: "#FAF9FC"
  on-surface: "#292335"
  surface-card: "#FFFFFF"
  on-surface-card: "#292335"
  surface-container-low: "#F4EFFC"
  surface-container: "#E9DDFB"
  on-surface-variant: "#625C6B"
  text-muted: "#6D6678"
  outline: "#D8CEE8"
  outline-variant: "#EAE3F5"
  success: "#166534"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#92400E"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  error: "#BA1A1A"
  on-error: "#FFFFFF"
  error-container: "#FFEDEA"
  on-error-container: "#410002"
```

## Typography

Se utiliza **Inter** para titulares, interfaz y fragmentos de lectura por su excelente legibilidad en pantallas de escritorio y tablet, acompañada de **JetBrains Mono** para operadores booleanos (`AND`, `OR`, `NOT`), pesos de relevancia y rutas técnicas.

```yaml
typography:
  display-lg:
    fontFamily: "Inter"
    fontSize: 44px
    fontWeight: 700
    lineHeight: 52px
    letterSpacing: -0.025em
  display-lg-mobile:
    fontFamily: "Inter"
    fontSize: 30px
    fontWeight: 700
    lineHeight: 38px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.02em
  headline-md:
    fontFamily: "Inter"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 30px
    letterSpacing: -0.015em
  title-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 26px
    letterSpacing: -0.01em
  title-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: -0.005em
  body-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 26px
  body-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 22px
  body-sm:
    fontFamily: "Inter"
    fontSize: 13px
    fontWeight: 400
    lineHeight: 20px
  label-lg:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 500
    lineHeight: 20px
  label-md:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.01em
  mono-sm:
    fontFamily: "JetBrains Mono"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 18px
```

## Layout & Spacing

El sistema emplea una retícula fluida centrada con un ancho máximo de `1280px` para resultados y páginas informativas, y un eje central de `760px` para la pantalla principal del buscador. Todos los espaciados siguen una escala base de `4px` / `8px`.

- **Escritorio (`lg` / `1280px`):** Barra superior fija de `64px`, columna lateral de filtros de `260px` y área principal de resultados fluida.
- **Tablet (`md` / `768px`) y Móvil:** La barra lateral de filtros se colapsa en un panel superior desplegable o chips horizontales, manteniendo la barra de búsqueda siempre accesible.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 48px
  page-margin: 24px
```

## Elevation & Depth

La jerarquía se construye mediante contraste tonal entre `#FAF9FC` (fondo) y `#FFFFFF` (tarjetas), apoyado por bordes suaves (`outline-variant`) y sombras difusas muy sutiles en tarjetas interactivas y menús desplegables de autocompletado.

- **Tarjetas de resultados y paneles:** Fondo `#FFFFFF`, borde `1px` en `#EAE3F5` y sombra ambiental mínima (`0 2px 8px rgba(41, 35, 53, 0.04)`).
- **Barra de búsqueda protagonista y desplegables:** Sombra elevada suave (`0 8px 24px rgba(112, 65, 198, 0.08)`) para destacar el foco principal.
- **Elementos destacados:** Gradientes morados muy discretos (`#7041C6` hacia `#4B278C`) reservados únicamente para el logotipo, botones primarios o insignias de relevancia alta.

## Shapes

Esquinas redondeadas consistentes que transmiten cercanía y precisión tecnológica: bordes amplios (`16px`–`24px`) en la barra de búsqueda y tarjetas principales, y radios medios (`8px`–`12px`) en botones, etiquetas y campos de formulario.

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Las transiciones son rápidas y discretas para reforzar la sensación de velocidad del motor de búsqueda. Se anima únicamente `opacity`, `transform` y color.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tono de voz:** Claro, directo y servicial en español neutro. Evita tecnicismos innecesarios en la búsqueda estándar y explica con sencillez las opciones avanzadas.
- **Mayúsculas:** Estilo oración en títulos, botones y etiquetas (`"Buscar"`, `"Limpiar filtros"`, `"Búsqueda avanzada"`).
- **Estados vacíos y errores:** Siempre explican qué ocurrió y ofrecen una acción concreta (`"Volver a intentar"`, `"Limpiar filtros"`, `"Probar otra consulta"`).
- **Formato numérico:** Separador de miles con punto o coma coherente y tiempos de respuesta con dos decimales (`"1.420 resultados en 0,14 s"`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Chip** → `@components/chip.html` — `chip-action`, `chip-input`, `chip-with-icon`
- **Searchbar** → `@components/searchbar.html` — `searchbar-standard`, `searchbar-with-suggestions`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`
