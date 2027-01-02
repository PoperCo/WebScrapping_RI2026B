from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from src.classical_scraper import CAMPOS_FICHA, COLUMNAS_LIBROS, extraer_ficha

URL_ORIGEN = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
COPIAS_DE_PRUEBA_M1 = Path(__file__).parent / "fixtures" / "m1"
MOMENTO = datetime(2027, 1, 1, 20, 30, tzinfo=timezone(timedelta(hours=-5)))

HTML_FICHA = """
<ul class="breadcrumb">
    <li><a href="../../index.html">Home</a></li>
    <li><a href="../category/books_1/index.html">Books</a></li>
    <li><a href="../category/books/travel_2/index.html">Travel</a></li>
    <li>Título abreviado</li>
</ul>
<article class="contenedor product_page">
    <section class="product_main ficha">
        <h1>Crónica de un viaje por montañas, ciudades y costas &amp; lo que
        aprendimos al cruzar el océano con una libreta y una brújula</h1>
        <p class="destacado star-rating Five"></p>
    </section>
    <div id="product_gallery"><img src="../../media/portada.jpg?tam=2"></div>
    <section id="product_description"><h2>Descripción</h2></section>
    <p>Una crónica de&nbsp;<em>niñez</em>.<br>Otra línea con café.<script>oculto</script></p>
    <table class="table-striped compacta"><tbody>
        <tr><th>Number of reviews</th><td>0</td></tr>
        <tr><th>Price (excl. tax)</th><td>£19.00</td></tr>
        <tr><th>UPC</th><td>00012345</td></tr>
        <tr><th>Availability</th><td>In stock (0 available)</td></tr>
        <tr><th>Price (incl. tax)</th><td> £ 21.70 </td></tr>
    </tbody></table>
</article>
"""


def test_extrae_todos_los_campos_de_una_ficha_real():
    archivo = COPIAS_DE_PRUEBA_M1 / "book-01.html"
    resultado = extraer_ficha(archivo.read_bytes(), "doc-origen", URL_ORIGEN, momento=MOMENTO)
    fila = resultado.fila

    assert tuple(fila) == COLUMNAS_LIBROS
    assert fila["doc_id"] == "doc-origen" and fila["source_url"] == URL_ORIGEN
    assert fila["book_id"] == "a897fe39b1053632"
    assert fila["title"] == "A Light in the Attic"
    assert fila["category"] == "Poetry"
    assert fila["description"].startswith("It's hard to imagine a world without A Light in the Attic.")
    assert fila["price"] == Decimal("51.77")
    assert fila["currency"] == "GBP"
    assert fila["rating"] == 3
    assert fila["available_stock"] == 22
    assert fila["number_of_reviews"] == 0
    assert fila["image_url"] == "https://books.toscrape.com/media/cache/fe/72/fe72f0532301ec28892ae79a629a293c.jpg"
    assert fila["scraped_at"] == "2027-01-02T01:30:00Z"
    assert resultado.incidencias == {}


def test_conserva_upc_titulo_unicode_precio_con_impuestos_y_ceros():
    resultado = extraer_ficha(HTML_FICHA.encode("utf-8"), "doc", URL_ORIGEN)
    fila = resultado.fila

    assert fila["book_id"] == "00012345"
    assert fila["title"] == (
        "Crónica de un viaje por montañas, ciudades y costas & lo que "
        "aprendimos al cruzar el océano con una libreta y una brújula"
    )
    assert fila["category"] == "Travel"
    assert fila["description"] == "Una crónica de niñez. Otra línea con café."
    assert fila["price"] == Decimal("21.70")
    assert fila["price"].as_tuple().exponent == -2
    assert fila["currency"] == "GBP"
    assert fila["rating"] == 5
    assert fila["available_stock"] == fila["number_of_reviews"] == 0
    assert fila["image_url"] == "https://books.toscrape.com/media/portada.jpg?tam=2"
    assert resultado.incidencias == {}


def test_conserva_fila_parcial_si_faltan_descripcion_valoracion_o_cantidad():
    modificado = (
        HTML_FICHA.replace('id="product_description"', 'id="seccion_movida"')
        .replace("star-rating Five", "valoracion Five")
        .replace("In stock (0 available)", "In stock")
    )
    resultado = extraer_ficha(modificado.encode("utf-8"), "doc", URL_ORIGEN)

    assert resultado.fila["title"].startswith("Crónica")
    assert resultado.fila["number_of_reviews"] == 0
    assert set(resultado.incidencias) == {"description", "rating", "available_stock"}
    assert all(resultado.fila[campo] is None for campo in resultado.incidencias)


def test_registra_separadamente_campos_con_formatos_invalidos():
    modificado = (
        HTML_FICHA.replace("£ 21.70", "£ -21.70")
        .replace("star-rating Five", "star-rating Five Three")
        .replace("(0 available)", "(-2 available)")
        .replace("<td>0</td>", "<td>-1</td>")
        .replace("../../media/portada.jpg?tam=2", "data:image/png;base64,AAAA")
    )
    resultado = extraer_ficha(modificado.encode("utf-8"), "doc", URL_ORIGEN)

    assert set(resultado.incidencias) == {
        "price", "rating", "available_stock", "number_of_reviews", "image_url"
    }
    assert resultado.fila["currency"] == "GBP"
    assert all(resultado.fila[campo] is None for campo in resultado.incidencias)


def test_no_infiere_moneda_si_solo_aparece_el_importe():
    resultado = extraer_ficha(HTML_FICHA.replace("£ 21.70", "21.70").encode("utf-8"), "doc", URL_ORIGEN)

    assert resultado.fila["price"] == Decimal("21.70")
    assert resultado.fila["currency"] is None
    assert set(resultado.incidencias) == {"currency"}


def test_lee_el_texto_con_la_codificacion_declarada():
    contenido = '<meta charset="iso-8859-1">' + HTML_FICHA.replace("&nbsp;", " ")
    resultado = extraer_ficha(contenido.encode("iso-8859-1"), "doc", URL_ORIGEN)

    assert resultado.fila["description"] == "Una crónica de niñez. Otra línea con café."
    assert resultado.fila["price"] == Decimal("21.70")


def test_registra_todos_los_campos_si_el_html_no_se_puede_leer():
    resultado = extraer_ficha(b"", "doc", URL_ORIGEN)

    assert resultado.fila["doc_id"] == "doc" and resultado.fila["source_url"] == URL_ORIGEN
    assert set(resultado.incidencias) == set(CAMPOS_FICHA)
    assert all(resultado.fila[campo] is None for campo in CAMPOS_FICHA)
