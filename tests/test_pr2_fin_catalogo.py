# Prueba aportada por David Cuasquer (@PoperCo) en la revisión del PR #2.

import pytest

from src import crawler


@pytest.mark.parametrize(
    ("contenido_final", "fin_esperado"),
    [
        (
            '<article class="product_pod"><h3>'
            '<a href="libro_2/index.html">Libro 2</a></h3></article>',
            True,
        ),
        ("<h1>Catálogo temporalmente no disponible</h1>", False),
        (
            '<article class="product_pod"><h3>'
            '<a href="category/books_1/index.html">Categoría</a></h3></article>',
            False,
        ),
    ],
    ids=["pagina-valida", "html-sin-fichas", "solo-enlaces-descartados"],
)
def test_fin_del_catalogo_exige_una_pagina_valida(contenido_final, fin_esperado):
    inicio = crawler.URL_INICIAL
    segunda = inicio + "catalogue/page-2.html"
    paginas = {
        inicio: b"""
            <html><body>
            <article class="product_pod"><h3>
            <a href="catalogue/libro_1/index.html">Libro 1</a></h3></article>
            <ul class="pager"><li class="next">
            <a href="catalogue/page-2.html">next</a></li></ul>
            </body></html>
        """,
        segunda: f"<html><body>{contenido_final}</body></html>".encode("utf-8"),
    }

    resultado = crawler.rastrear(paginas.__getitem__)

    assert resultado.paginas_visitadas == 2
    assert resultado.resumen()["reached_last_page"] is fin_esperado
