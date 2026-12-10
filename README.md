# Repositorio DIGITALPODER

Catálogo web de la bibliografía sobre digitalización, género y África del proyecto DIGITALPODER (PID2024-161343OB-I00, Universidad de Granada). La web se publica con GitHub Pages y se actualiza sola a partir de la matriz bibliográfica que el equipo mantiene en Google Drive.

## Cómo funciona

1. El equipo edita la matriz en Drive (`Matriz_bibliografica_DIGITALPODER.xlsm`).
2. Cada hora, una tarea automática de GitHub descarga la matriz, la convierte en `data/repositorio.json` y vuelve a publicar la web.
3. Si la matriz no ha cambiado, no se publica nada nuevo. Si la descarga falla, la web sigue mostrando la última versión buena.

Para ver un cambio sin esperar a la hora siguiente, entra en la pestaña **Actions** del repositorio, elige **Actualizar y publicar el repositorio** y pulsa **Run workflow**.

## Puesta en marcha (una sola vez)

1. **Crear el repositorio.** En GitHub, *New repository*, nombre `repositorio-digitalpoder`, visibilidad pública. Sube el contenido de esta carpeta (incluida la carpeta oculta `.github`).
2. **Compartir la matriz.** En Drive, botón *Compartir* de la matriz → *Acceso general* → *Cualquier persona con el enlace* → *Lector*.
3. **Guardar el identificador de la matriz.** Es la parte del enlace de Drive entre `/d/` y `/view`. En GitHub: *Settings* → *Secrets and variables* → *Actions* → *New repository secret*. Nombre `MATRIZ_DRIVE_ID`, valor el identificador.
4. **Activar Pages.** *Settings* → *Pages* → *Source*: **GitHub Actions**.
5. **Primera publicación.** *Actions* → *Actualizar y publicar el repositorio* → *Run workflow*. Al terminar, la web queda en `https://<usuario>.github.io/repositorio-digitalpoder/`.

## PDF en acceso abierto

Si un artículo tiene una versión legal y gratuita, su ficha muestra el botón **Descargar PDF**, que lleva al PDF del editor o de un repositorio institucional. La web no aloja copias de textos de terceros.

La tarea automática busca en Crossref el DOI de las fichas que no lo tienen y consulta en Unpaywall si existe una versión abierta. Los resultados se guardan en `data/cache_doi.json` y `data/cache_oa.json`, y el acceso abierto se revisa cada 30 días. Ambos servicios piden un correo de contacto, que se configura en *Settings* → *Secrets and variables* → *Actions* → pestaña *Variables*, con el nombre `CONTACTO_EMAIL`. Sin esa variable, la web funciona igual pero no busca PDF nuevos.

## Datos de digitalización

La pestaña **Datos de digitalización** muestra cifras de Guinea-Bisáu y Cabo Verde y gráficos comparativos con África.

- **Fichas y gráficos con fuente bibliográfica u oficial:** están en `data/datos_pais.json`. Cada ficha lleva el país (`gb`, `cv` o `ssa` para el contexto regional), el tema, la cifra, el texto, la fuente y el enlace. Para añadir o corregir una cifra, se edita ese archivo en GitHub (lápiz → *Commit changes*) y la web se vuelve a publicar sola.
- **Indicadores del Banco Mundial:** `scripts/indicadores_bm.py` descarga de la API de los World Development Indicators el uso de internet (total y por sexo), las líneas móviles, la banda ancha, la electricidad, la titularidad de cuentas (Global Findex), el trabajo por cuenta propia y la participación laboral por sexo, para Guinea-Bisáu, Cabo Verde, África Occidental y Central y África Subsahariana. Se ejecuta en la tarea automática como mucho una vez por semana (o al pulsar *Run workflow*) y guarda `data/indicadores_bm.json`. Si la API falla, se conservan los datos anteriores.
- Los gráficos usan Chart.js 4.4.1 (licencia MIT), que se carga desde jsDelivr. Si no carga, cada gráfico sigue ofreciendo sus datos en tabla («Ver los datos»).

## Noticias

La pestaña **Noticias** muestra las novedades de Guinea-Bisáu y Cabo Verde que el equipo registra en la hoja de Google «[GitHub] Noticias DIGITALPODER» (privada).

- La web no lee esa hoja directamente. Lee una copia pública, «Noticias DIGITALPODER – pública (web, no editar)», que trae de la hoja privada solo las columnas que se publican mediante una fórmula `IMPORTRANGE`. La copia se actualiza sola: no hay que tocarla. Las columnas internas no salen nunca de la hoja privada, que puede quedar en *Restringido*.
- La tarea automática lee la copia pública cada hora con `scripts/noticias.py` y genera `data/noticias.json`.
- La web solo muestra la fecha, el país, el título, el comienzo del mini resumen, los temas, el medio y el enlace. Las columnas internas (por qué visibilizarlo, datos clave, verificación, seguimiento) no se publican.
- La foto sale de la columna **Imagen** si se añade una en la hoja privada justo después de *Seguimiento* (columna N) con un enlace a la foto; si no, de la imagen de previsualización de la propia noticia. La web enlaza la foto en su sitio original y no guarda copias. Si una noticia no tiene foto, se muestra un fondo con los colores del país y el tema.
- Para que una fila se publique basta con rellenar al menos el **Título**. Conviene no cambiar los nombres de las columnas Fecha noticia, Título, País, Tema/eje, Mini Resumen, Fuente/medio y Enlace.

## Reglas para que la actualización no se rompa

- **Editar siempre el mismo archivo de Drive.** Si se sube una matriz nueva como archivo aparte, cambia el identificador y la web deja de actualizarse. Para sustituirla por una versión trabajada en local, usa *Gestionar versiones* → *Subir nueva versión* sobre el archivo existente.
- **No cambiar el orden de las nueve primeras columnas** de las hojas de los ejes: País/Región, Año, Referencia corta, Título, Revista/Fuente, Tema clave, Método/Datos, Hallazgos clave, Enlace carpeta.
- **Mantener el comienzo del nombre de cada hoja** (Eje tecnológico, Emprendimiento…, Compatibilidad…, Estrategias…, Marco teórico…, Contextos, Documentación…). Se puede ampliar el nombre, pero no cambiar cómo empieza.
- Para que una ficha muestre el botón de DOI, basta con poner el enlace `https://doi.org/...` en la columna *Enlace carpeta* o incluir el DOI en la columna de la fuente.
- La hoja *Dudas* no se publica.

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | La página web |
| `data/repositorio.json` | Datos que lee la página; lo genera la tarea automática |
| `data/referencias_complementarias.md` | 82 referencias verificadas con DOI. Las que aún no están en la matriz se añaden al catálogo. Cuando se incorporen a la matriz, este archivo se puede vaciar |
| `scripts/build_data.py` | Convierte la matriz en `repositorio.json` y clasifica cada ficha por eje, ámbito geográfico, tipo e idioma |
| `scripts/acceso_abierto.py` | Busca DOI en Crossref y versiones en acceso abierto en Unpaywall |
| `scripts/noticias.py` | Lee la hoja de noticias y busca la foto de cada noticia |
| `scripts/indicadores_bm.py` | Descarga los indicadores del Banco Mundial para la pestaña de datos |
| `data/datos_pais.json` | Fichas y gráficos de Guinea-Bisáu y Cabo Verde con su fuente |
| `data/indicadores_bm.json` | Indicadores del Banco Mundial; lo genera la tarea automática |
| `.github/workflows/actualizar.yml` | La tarea automática que descarga, convierte y publica |

## Probar en local

```
pip install openpyxl
python scripts/build_data.py ruta/a/Matriz_bibliografica_DIGITALPODER.xlsm
python -m http.server
```

y abrir `http://localhost:8000`.
