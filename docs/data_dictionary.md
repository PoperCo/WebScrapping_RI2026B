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
