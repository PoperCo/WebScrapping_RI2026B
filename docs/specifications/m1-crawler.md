# M1. Descubrimiento de URLs

**Desarrollador** · Martin Cusme (A)

**Revisor** · David Cuasquer (B)

## Propósito y entradas

El rastreador parte de `https://books.toscrape.com/`, sigue el enlace siguiente de cada página del catálogo y registra las URLs de las fichas. La entrada es el HTML del catálogo. La interfaz `rastrear(descargar_pagina: Callable[[str], bytes]) -> ResultadoRastreo` permite usar respuestas locales en las pruebas. La CLI se ejecuta desde la raíz del repositorio con `python -m src.crawler`.

## Alcance y solicitudes

- Los enlaces se toman de `article.product_pod h3 > a[href]` para fichas y de `ul.pager > li.next > a[href]` para paginación. Se resuelve cada `href` desde la URL del documento. Se descartan fragmentos y se conserva la cadena de consulta tal como aparece en la URL.
- Se aceptan URLs HTTPS de `books.toscrape.com`. El rastreador solicita la portada y las páginas `/catalogue/page-N.html`. Registra las fichas `/catalogue/<nombre>/index.html` para M2. El nombre empieza con una letra o un número y puede contener letras ASCII, números, guiones y guiones bajos. Se excluyen categorías, imágenes, enlaces externos y redirecciones.
- La adquisición sigue la política acordada en [Arquitectura](../architecture.md#política-de-solicitudes). La ejecución es secuencial, con un mínimo de un segundo entre solicitudes, un timeout de 15 segundos y hasta tres reintentos con esperas crecientes para fallos transitorios. El argumento `--pausa` permite respetar una pausa más larga acordada por el equipo.
- Si el servidor devuelve HTTP 429 se respeta `Retry-After` cuando está presente. Si se repite la limitación durante los reintentos de una página, se detiene el recorrido y se conserva el informe parcial. Los errores HTTP permanentes, el contenido ajeno a HTML, los enlaces siguientes fuera de alcance y los ciclos se registran en el informe. La paginación finaliza sin error al llegar a una página válida sin enlace siguiente.

## Salidas e interfaz con M2

La CLI guarda una carpeta de salida con `urls.csv`, `crawl_report.json` y las respuestas HTML originales bajo `catalogue/`. La captura de entrega se guarda en `data/raw/m1/`. Por defecto la CLI usa `data/raw/m1-run/`. `--carpeta-salida` permite elegir otra carpeta para cada ejecución. El informe relaciona cada copia HTML con su URL y registra páginas visitadas y guardadas, fichas únicas, duplicados, descartes, errores y diferencias frente a las 50 páginas y 1.000 fichas anunciadas. La CLI devuelve código de salida distinto de cero si el recorrido queda incompleto.

M2 lee `urls.csv` en UTF-8, con una fila por ficha, en orden de descubrimiento. La primera página que contiene una URL determina `catalogue_url`.

| Columna | Tipo y significado |
|---|---|
| `doc_id` | Cadena hexadecimal de 64 caracteres. SHA-256 de `source_url` codificada en UTF-8. |
| `source_url` | URL absoluta normalizada de la ficha. |
| `catalogue_url` | URL absoluta de la página de catálogo donde se descubrió la ficha. |
| `discovered_at` | Fecha y hora ISO 8601 en UTC, con sufijo `Z`. |

Por ejemplo, desde `https://books.toscrape.com/catalogue/page-49.html`, el enlace `matilda_32/index.html#detail` produce `https://books.toscrape.com/catalogue/matilda_32/index.html`. M2 usa esa URL y el `doc_id` correspondiente para descargar y nombrar el HTML de la ficha.

## Criterios de aceptación

1. La paginación termina en la última página. Cada página se visita una vez y un ciclo queda registrado.
2. El manifiesto contiene fichas únicas del sitio con identificadores reproducibles. Se conservan los parámetros de consulta.
3. La captura de catálogo conserva los bytes HTTP. Las respuestas fallidas quedan registradas en el informe.
4. El informe documenta la cobertura y justifica las diferencias con el catálogo anunciado mediante los errores y los descartes observados.
5. `python -m pytest -q` verifica enlaces relativos, página final, duplicados, ciclos, enlaces externos, errores HTTP y casos de limitación con fixtures y dobles de prueba. B aporta casos independientes durante la revisión.
