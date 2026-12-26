# Diccionario de datos

## David Cuasquer — Evidencia

La paginación y el acceso al sitio se documentan en [Arquitectura](architecture.md).

### Fichas

| ID | Ficha | Categoría | Copia local |
|---|---|---|---|
| F1 | [A Light in the Attic](https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html) | Poetry | [HTML](../tests/fixtures/m1/book-01.html) |
| F2 | [Tipping the Velvet](https://books.toscrape.com/catalogue/tipping-the-velvet_999/index.html) | Historical Fiction | [HTML](../tests/fixtures/m1/book-02.html) |
| F3 | [Soumission](https://books.toscrape.com/catalogue/soumission_998/index.html) | Fiction | [HTML](../tests/fixtures/m1/book-03.html) |
| F4 | [Sharp Objects](https://books.toscrape.com/catalogue/sharp-objects_997/index.html) | Mystery | [HTML](../tests/fixtures/m1/book-04.html) |
| F5 | [Sapiens: A Brief History of Humankind](https://books.toscrape.com/catalogue/sapiens-a-brief-history-of-humankind_996/index.html) | History | [HTML](../tests/fixtures/m1/book-05.html) |

### Atributos

| Campo | Ejemplo observado | Dónde aparece en el HTML |
|---|---|---|
| UPC | F1 · `a897fe39b1053632` | Fila `UPC` de `table.table-striped`. |
| Título | F2 · Tipping the Velvet | `.product_main h1` |
| Categoría | F3 · Fiction | Último enlace de `ul.breadcrumb > li > a`. |
| Descripción | F1 · «It's hard to imagine a world without A Light in the Attic.» | `#product_description + p` |
| Precio con impuestos | F2 · `£53.74` | Fila `Price (incl. tax)` de `table.table-striped`. |
| Moneda | F2 · `£` (`GBP`) | Símbolo de la misma celda del precio. |
| Valoración | F4 · `Four` equivale a 4 | Clase de `.product_main p.star-rating`. |
| Unidades disponibles | F1 · `In stock (22 available)` | Fila `Availability` de `table.table-striped`. |
| Número de reseñas | F5 · `0` | Fila `Number of reviews` de `table.table-striped`. |
| URL de la portada | F1 · [URL absoluta](https://books.toscrape.com/media/cache/fe/72/fe72f0532301ec28892ae79a629a293c.jpg) | Atributo `src` de `#product_gallery img`, resuelto desde la URL de la ficha. |

### Observaciones

- **HTML y DOM.** Los campos observados en las cinco fichas estaban en la respuesta HTTP y coincidieron con el DOM. Están disponibles sin ejecutar JavaScript.
- **Catálogo y ficha.** El [catálogo](../tests/fixtures/m1/catalogue-page-01.html) muestra `A Light in the ...` en la tarjeta de F1. La ficha muestra el título completo en el encabezado.
- **Supuestos y posible fallo.** El último enlace de la ruta de navegación es la categoría y las filas de la tabla conservan sus encabezados. El párrafo de descripción sigue al bloque `#product_description`. Si se inserta un contenedor entre ambos, `#product_description + p` podría omitirlo.

## Martin Cusme — Evidencia

### Fichas inspeccionadas

| ID | Ficha | Categoría | Copia local |
|---|---|---|---|
| A1 | [Scott Pilgrim's Precious Little Life (Scott Pilgrim #1)](https://books.toscrape.com/catalogue/scott-pilgrims-precious-little-life-scott-pilgrim-1_987/index.html) | Sequential Art | [HTML](../tests/fixtures/m1/integrante-a/scott-pilgrim.html) |
| A2 | [Our Band Could Be Your Life: Scenes from the American Indie Underground, 1981-1991](https://books.toscrape.com/catalogue/our-band-could-be-your-life-scenes-from-the-american-indie-underground-1981-1991_985/index.html) | Music | [HTML](../tests/fixtures/m1/integrante-a/our-band-could-be-your-life.html) |
| A3 | [Meditations](https://books.toscrape.com/catalogue/meditations_33/index.html) | Philosophy | [HTML](../tests/fixtures/m1/integrante-a/meditations.html) |
| A4 | [Matilda](https://books.toscrape.com/catalogue/matilda_32/index.html) | Childrens | [HTML](../tests/fixtures/m1/integrante-a/matilda.html) |
| A5 | [1,000 Places to See Before You Die](https://books.toscrape.com/catalogue/1000-places-to-see-before-you-die_1/index.html) | Travel | [HTML](../tests/fixtures/m1/integrante-a/places-to-see.html) |

### Campos y selectores

Los XPath que comienzan con `.//tr` se evalúan dentro de `table.table-striped`.

| Campo | Ejemplo observado | Selector o regla |
|---|---|---|
| `book_id` | A1 · `3b1c02bac2a429e6` | `.//tr[th[normalize-space()='UPC']]/td` |
| `title` | A4 · `Matilda` | `.product_main > h1` |
| `category` | A3 · `Philosophy` | `ul.breadcrumb > li:nth-last-child(2) > a` |
| `description` | A4 · «Matilda is a little girl who is far too good to be true.» | `#product_description + p` |
| `price` | A2 · `57.25` | `.//tr[th[normalize-space()='Price (incl. tax)']]/td`, parte numérica |
| `currency` | A2 · `£` corresponde a `GBP` | Símbolo en la celda del precio con impuestos |
| `rating` | A1 · `Five` equivale a `5` | Clase `Five` en `.product_main p.star-rating` |
| `available_stock` | A4 · `1` en `In stock (1 available)` | `.//tr[th[normalize-space()='Availability']]/td` |
| `number_of_reviews` | A5 · `0` | `.//tr[th[normalize-space()='Number of reviews']]/td` |
| `image_url` | A5 · `../../media/cache/9e/10/9e106f81f65b293e488718a4f54a6a3f.jpg` | `src` de `#product_gallery img`, resuelto desde la URL de la ficha |

`doc_id` y `source_url` se toman del manifiesto. `scraped_at` se registra en UTC al procesar el HTML.

- **Catálogo y ficha.** La tarjeta de A5 muestra `1,000 Places to See ...` e `In stock`. El atributo `title` del enlace contiene el título completo. La ficha lo repite en el `h1`, muestra una unidad disponible y añade el UPC y el número de reseñas.
- **HTML y DOM.** Los diez atributos coincidieron en las cinco fichas al comparar el HTML de la respuesta con el DOM inspeccionado en Edge con JavaScript desactivado.
- **Supuesto y posible fallo.** La categoría ocupa el penúltimo elemento de la ruta de navegación. Si se añade otro elemento antes del título, el selector podría recuperar una etiqueta distinta. El precio también depende de que se conserve el encabezado `Price (incl. tax)`.
