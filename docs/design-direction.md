# Dirección de diseño — frontend JamundiEco-Vector

Fuente: guías *impeccable*, *tasteskill v2* (reglas de pantallas de aplicación) y la filosofía de motion de Emil Kowalski. Este documento es la especificación visual; quien implemente la sigue sin mezclarla con el diseño anterior.

## 1. Escena y registro

**Escena física.** Una operadora de la secretaría ambiental revisa la cola de reportes en un portátil, en una oficina con luz de día, entre llamadas; un vecino reporta desde el celular, en la calle, bajo sol fuerte. → **Tema claro, alto contraste, denso pero tranquilo.** Es una herramienta de trabajo (registro *product/app*), no una landing.

**Estrategia de color: contenida.** Neutros con un leve tinte hacia el azul del agua + **un** acento. El verde "eco" queda fuera (es el reflejo de categoría). Los colores de prioridad son datos, no marca.

## 2. Tokens (OKLCH, en `globals.css` como custom properties)

| Rol | Valor | Uso |
|---|---|---|
| `--bg` | `oklch(0.985 0.004 240)` | fondo de página |
| `--surface` | `oklch(1 0 0)` | paneles, tabla, formulario |
| `--surface-2` | `oklch(0.962 0.006 240)` | barra lateral, cabeceras de tabla, filas hover |
| `--line` | `oklch(0.905 0.008 240)` | bordes de 1px de controles y tablas (solo ahí) |
| `--ink` | `oklch(0.23 0.02 250)` | texto principal |
| `--ink-2` | `oklch(0.45 0.02 250)` | texto secundario (≥ 4.5:1 sobre `--bg`) |
| `--accent` | `oklch(0.48 0.14 245)` | acción primaria, enlaces, foco |
| `--accent-ink` | `oklch(0.99 0 0)` | texto sobre acento |
| `--accent-soft` | `oklch(0.95 0.03 245)` | fondo de selección/nav activa |
| `--p-alta` | `oklch(0.55 0.19 27)` | prioridad alta |
| `--p-media` | `oklch(0.62 0.14 65)` (texto: `oklch(0.48 0.12 65)`) | prioridad media |
| `--p-baja` | `oklch(0.55 0.10 155)` | prioridad baja |
| `--danger` | `oklch(0.52 0.19 27)` | errores |

Radio: **6px** en controles y paneles, `999px` solo en chips. Sin sombras en reposo; sombra corta (≤ 8px de desenfoque) solo en lo que flota (popup del mapa, toasts, menús). **Cero gradientes. Cero emojis. Cero glassmorphism.**

## 3. Tipografía

Una familia: **Public Sans** (tipografía cívica, vía `next/font/google`, pesos 400/500/600/700). Cifras tabulares (`font-variant-numeric: tabular-nums`) en tablas, KPIs y coordenadas. Escala: 13 / 14 / 16 / 20 / 28 / 40px. Texto corrido 15–16px, interlineado 1.5, medida ≤ 70ch. Títulos `text-wrap: balance`, tracking ≥ -0.02em. Sin mayúsculas pequeñas espaciadas, sin eyebrows, sin numeración 01/02.

## 4. Iconos

**`lucide-react`** (SVG, trazo 1.75, 16–20px, `aria-hidden` cuando acompañan texto; `aria-label` en botones solo-icono). Nunca dentro de cuadrados de color.

## 5. Estructura

- **Ciudadanía** (`/`, `/reportar`): layout propio, sin navegación del operador. `/` es una portada corta: qué es (una frase), acción principal «Reportar un posible criadero», enlace secundario discreto «Acceso operadores». Nada de tarjetas de características con icono.
- **Operador** (`/panel/*`): barra lateral fija en escritorio (marca, Resumen, Mapa, Reportes, enlace «Formulario ciudadano»), barra superior compacta con menú en móvil.
  - **Resumen** (`/panel`): franja de 4 cifras (Total, Pendientes, Atendidos, Prioridad alta) sin iconos; barra apilada de distribución por estado y por prioridad (HTML/CSS, con leyenda en texto); **cola de atención**: tabla de reportes `nuevo`/`en_revision` ordenados por prioridad (score desc), que es lo que un operador abre primero; línea discreta «Incluye N registros de demostración».
  - **Mapa** (`/panel/mapa`): mapa a toda la altura disponible; filtros en una barra compacta encima; leyenda con texto; nota de interpretación debajo, en texto secundario.
  - **Reportes** (`/panel/reportes`): tabla densa (descripción, categoría, estado, prioridad con score, origen, fecha), filtros en línea, paginación, exportar CSV; en móvil las filas se vuelven bloques apilados.
  - **Detalle** (`/panel/reportes/[id]`): dos columnas. Izquierda: descripción, clasificación de IA (como «Sugerencia de la IA, pendiente de revisión humana»), historial como línea de tiempo. Derecha: cambio de estado (botones segmentados con las transiciones válidas + nota + operador), mini-mapa, metadatos (coordenadas, sector, fechas), reportes cercanos, aviso de prueba.

## 6. Datos de demostración

Se identifican con una etiqueta **neutra y pequeña «Demo»** (chip gris, `title="Registro de demostración"`) en lista, detalle, popup del mapa y cola; filtro de origen: «Demostración / Ciudadano». En el mapa, borde punteado con leyenda «Borde punteado: registro de demostración». Nunca la palabra «SIMULADO» en mayúsculas ni banners llamativos, pero tampoco se ocultan: el docente debe poder distinguirlos. Las zonas del mapa se rotulan «geometría de referencia».

## 7. Motion (Emil Kowalski)

```css
--ease-out: cubic-bezier(0.23, 1, 0.32, 1);
--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1);
```

- Botones y elementos pulsables: `transform: scale(0.97)` en `:active`, `transition: transform 140ms var(--ease-out)`. Nunca `transition: all`.
- Hover solo bajo `@media (hover: hover) and (pointer: fine)`, cambios de color 150ms `ease`.
- Entrada de contenido al cargar datos: filas/cifras con `opacity` + `translateY(6px)`, 220ms, escalonado 30–40ms, máximo ~8 elementos; el contenido es visible por defecto si la animación no corre.
- Toasts con **`sonner`** (de Emil) para: estado guardado, reporte enviado, resultado de la notificación de prueba (el texto dice «simulada» cuando `mode = simulado`).
- Cambio de estado: el chip de estado hace un crossfade corto (opacidad + `blur(2px)` 180ms).
- Esqueletos de carga con pulso de opacidad lento, no shimmer con gradiente.
- `prefers-reduced-motion: reduce` → sin desplazamientos; solo opacidad.
- Sin animación en acciones de teclado repetitivas.

## 8. Textos obligatorios (se conservan, discretos)

Nota del mapa, pie del panel (no diagnostica…), «Sugerencia de la IA, pendiente de revisión humana», confirmación del formulario. Palabras prohibidas en la UI: «probabilidad de contagio», «predicción», «brote», «diagnóstico» (salvo en el descargo «no diagnostica»), «caso confirmado».

---

# Identidad v2 (30-nov): personalidad con la bandera de Jamundí

El panel administrativo se conserva en estructura, pero gana identidad. Reemplaza los tokens de color de la §2 donde se indique.

## Paleta de marca (bandera de Jamundí: amarillo, negro, cruz azul)

| Rol | Valor | Uso |
|---|---|---|
| `--brand-yellow` | `oklch(0.90 0.185 98)` (≈ #FFDD00) | campos grandes de color (hero ciudadano, banda de campaña), ítem activo, resaltados. Siempre con texto `--brand-black` encima |
| `--brand-yellow-soft` | `oklch(0.97 0.06 98)` | fondos suaves de avisos y tarjetas de categoría seleccionada |
| `--brand-blue` | `oklch(0.44 0.16 262)` (≈ #1F47A8) | **reemplaza a `--accent`**: acción primaria, enlaces, foco, zonas del mapa |
| `--brand-blue-soft` | `oklch(0.95 0.03 262)` | fondo de nav activa en superficies claras |
| `--brand-black` | `oklch(0.18 0.01 260)` | barra lateral del panel, pie, banda «Tapa, voltea y limpia» |
| `--p-media` | `oklch(0.66 0.17 50)` (naranja) | **cambia**: ya no ámbar, para no confundirse con el amarillo de marca |

Estrategia: **comprometida** en las páginas ciudadanas (el amarillo ocupa 30–50% de la superficie, como en los afiches de campaña), **contenida** en el panel (negro + amarillo solo en la barra lateral y el estado activo; azul en acciones). Sin gradientes, igual que antes.

## Elementos gráficos (en `frontend/public/img/`)

| Archivo | Qué es | Dónde |
|---|---|---|
| `aedes.webp` | Fotografía macro de un mosquito del género *Aedes* | Hero de la portada, a sangre a la derecha del campo amarillo. Pie: «Mosquito del género Aedes, vector del dengue, el zika y el chikungunya.» |
| `criadero-recipiente_con_agua.webp`, `criadero-llantas.webp`, `criadero-canaleta.webp`, `criadero-canal_o_charco.webp` | Recortes ilustrados de la infografía «¿Dónde se crían los mosquitos?» | Sección «Dónde se crían» de la portada y **selector visual de categoría** del formulario. Mapeo: recipiente_con_agua→recipientes, llantas→llantas, canal_o_charco→canaleta (canales obstruidos), residuos→charcos (basura y botellas). `otro` → sin ilustración (icono lucide) |
| `infografia-criaderos.webp` | Infografía completa de criaderos | Página `/prevencion` |
| `infografia-enfermedades.webp` | Infografía de síntomas y prevención | Página `/prevencion`, **recortada por CSS para ocultar el titular superior (tiene errores tipográficos)**; encabezado propio en HTML |
| `bandera-jamundi.webp` | Bandera de referencia | No se muestra; la marca se dibuja en SVG |

## Marca

- **`BrandMark`** (SVG propio, 2×2 cuartelado amarillo/negro con cruz azul, inspirado en la bandera) junto al wordmark «JamundiEco-Vector». También como `app/icon.svg` (favicon).
- **Nunca** presentarse como canal oficial: el pie dice «Proyecto académico. Colores inspirados en la bandera de Jamundí; no es un canal oficial de la Alcaldía.»

## Nuevas piezas

1. **Portada**: hero en campo amarillo (texto negro, h1 grande, botón negro o azul) + foto del *Aedes* a sangre; sección «Dónde se crían» con las 4 ilustraciones, cada una enlazando a `/reportar?categoria=<valor>`; banda negra con «Tapa, voltea y limpia» en amarillo y tres acciones concretas (iconos lucide); mapa en vivo existente; enlace a `/prevencion`.
2. **`/prevencion`**: página educativa con las dos infografías (texto alternativo descriptivo), acciones de prevención en texto y el descargo médico «Ante síntomas, acude a un servicio de salud. Este sistema no diagnostica.»
3. **Formulario**: selector de categoría visual (radio group accesible con ilustraciones), preseleccionado por `?categoria=`.
4. **Panel**: barra lateral `--brand-black` con `BrandMark`, ítem activo con fondo amarillo y texto negro; franja superior de 4px con los tres colores de la bandera (único ornamento permitido, es identidad); estados vacíos con una ilustración de criadero; miniatura de categoría en el detalle.
