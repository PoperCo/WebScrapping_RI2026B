# Arquitectura

## Módulos y organización del equipo

**Integrante A** — Martin Cusme

**Integrante B** — David Cuasquer

| Módulo | Desarrolla | Revisa | Salida principal |
|---|---|---|---|
| M1. Crawler | A | B | `urls.csv` |
| M2. Downloader | B | A | HTML local y `crawl_log.csv` |
| M3. Extractor clásico | A | B | `books_classical.csv` |
| M4. Extractor LLM | B | A | `books_llm.csv`, evidencias e inferencias |
| M5. Validación | A | B | Métricas de extracción y robustez |
| M6. Construcción del corpus | B | A | Corpus A, B y C |
| M7. Motor de búsqueda | A | B | Rankings reproducibles |
| M8. Evaluación de recuperación | B | A | Métricas por consulta y sistema |

## Exploración del catálogo

La exploración abarca la [portada](../tests/fixtures/m1/catalogue-page-01.html), la [segunda página](../tests/fixtures/m1/catalogue-page-02.html) y la [tercera página](../tests/fixtures/m1/catalogue-page-03.html).

- **Paginación.** El selector `ul.pager li.next > a` encuentra `catalogue/page-2.html` en la portada, `page-3.html` en la segunda y `page-4.html` en la tercera. Cada ruta se resuelve desde la URL de la página en la que aparece.
- **Enlaces a fichas.** El selector `article.product_pod h3 > a` encuentra 20 enlaces en cada página de referencia. Por ejemplo, en la portada aparece `catalogue/a-light-in-the-attic_1000/index.html`.
- **HTML y DOM.** Los enlaces de paginación y de fichas estaban en la respuesta HTTP de las tres páginas y coincidieron con el DOM. Están disponibles sin ejecutar JavaScript.
- **Supuestos y posible fallo.** El avance está en un enlace dentro de `li.next` y cada tarjeta conserva el enlace a la ficha bajo su título `h3`. Si cambia la clase `next`, el recorrido puede terminar antes de llegar al final.

Las observaciones por atributo y por integrante se registran en el [diccionario de datos](data_dictionary.md).

### Portada y fin del catálogo

Revisé la [portada](../tests/fixtures/m1/catalogue-page-01.html), la [página 49](../tests/fixtures/m1/integrante-a/catalogue-page-49.html) y la [página 50](../tests/fixtures/m1/integrante-a/catalogue-page-50.html). En cada una encontré 20 fichas con `article.product_pod h3 a[href]`.

- **Paginación.** `ul.pager > li.next a[href]` devuelve `catalogue/page-2.html` en la portada y `page-50.html` en la página 49. En la 50 solo aparece `ul.pager > li.previous a[href]`, con `page-49.html`. La ausencia de `li.next` corresponde al fin del recorrido en esta muestra.
- **Rutas relativas.** En la página 49, `matilda_32/index.html` se resuelve desde la URL del catálogo como `/catalogue/matilda_32/index.html`. Los enlaces a fichas en la portada incluyen el prefijo relativo `catalogue/`.
- **HTML y DOM.** Los enlaces de las tarjetas y la paginación coincidieron al comparar el HTML recibido por HTTP con el DOM de las copias locales inspeccionado en Edge con JavaScript desactivado.
- **Supuesto y posible fallo.** Cuando aparece `li.next`, su enlace apunta a otra página. Si el sitio añadiera en la última página un enlace de avance deshabilitado con `href="#"`, el selector lo encontraría y, al resolverlo, volvería a la misma página.
- **Acceso.** En esta inspección, la consulta a [robots.txt](https://books.toscrape.com/robots.txt) también devolvió HTTP 404. Se aplica la política de solicitudes acordada por el equipo.

## Indicaciones de acceso

La consulta a [robots.txt](https://books.toscrape.com/robots.txt) devolvió HTTP 404 al intentar acceder a esta en reiteradas ocasiones.

### Política de solicitudes

El equipo realizará las solicitudes a Books to Scrape de forma secuencial, con una pausa de al menos un segundo entre solicitudes al sitio. Si el sitio o el profesor indican un límite más restrictivo, se aplicará dicho límite.

Antes de iniciar una ejecución contra el sitio, el integrante avisará al compañero y confirmará que no hay otra ejecución en curso. Al terminar, notificará al compañero que la ejecución ha finalizado.

Cada solicitud tendrá un tiempo máximo de espera de 15 segundos. Ante errores transitorios, se realizarán como máximo tres reintentos con tiempos de espera crecientes.

Si el servidor responde HTTP 429, se respetará `Retry-After` cuando esté presente. Si la limitación continúa, se detendrá la ejecución y se registrará lo ocurrido.

Las solicitudes se limitarán al sitio Books to Scrape y no se descargarán imágenes, únicamente se registrarán sus URLs.

Las pruebas y los experimentos posteriores utilizarán los HTML guardados o respuestas simuladas, según corresponda.
