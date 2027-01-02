"""Extrae los atributos de una ficha local de Books to Scrape."""

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from urllib.parse import urljoin, urlsplit

from lxml import etree, html

CAMPOS_FICHA = (
    "book_id", "title", "category", "description", "price", "currency",
    "rating", "available_stock", "number_of_reviews", "image_url",
)
COLUMNAS_LIBROS = ("doc_id", *CAMPOS_FICHA, "source_url", "scraped_at")


def tiene_clase(clase: str) -> str:
    return f'contains(concat(" ", normalize-space(@class), " "), " {clase} ")'


FICHA = f'//article[{tiene_clase("product_page")}]'
DETALLE = f'{FICHA}//*[{tiene_clase("product_main")}]'
TITULO = etree.XPath(f'{DETALLE}//h1')
CATEGORIA = etree.XPath(
    f'//ul[{tiene_clase("breadcrumb")}]/li/a[contains(@href, "category/books/")]'
)
DESCRIPCION = etree.XPath(
    f'{FICHA}//*[@id="product_description"]/following-sibling::*[1][self::p]'
)
TABLA = etree.XPath(f'{FICHA}//table[{tiene_clase("table-striped")}]//tr[th and td]')
ESTRELLAS = etree.XPath(f'{DETALLE}//p[{tiene_clase("star-rating")}]/@class')
PORTADA = etree.XPath(f'{FICHA}//*[@id="product_gallery"]//img/@src')

VALORACIONES = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}
MONEDAS = {"£": "GBP", "GBP": "GBP", "€": "EUR", "EUR": "EUR", "USD": "USD"}
PREFIJO_MONEDA = re.compile(r"[£€$]|[A-Z]{3}\b")
NUMERO_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?")
NUMERO_ENTERO = re.compile(r"[0-9]+")
UNIDADES = re.compile(r"\(([0-9]+) available\)$", re.IGNORECASE)
MOTIVOS_NULOS = {
    "price": "Falta el precio con impuestos o su importe no es válido.",
    "currency": "No se identificó la moneda en el precio con impuestos.",
    "rating": "No se encontró una valoración única de una a cinco estrellas.",
    "available_stock": "No se encontró una cantidad disponible.",
    "number_of_reviews": "Falta el número de reseñas o no es un entero no negativo.",
    "image_url": "Falta una URL HTTP o HTTPS de la portada.",
}

Valor = str | Decimal | int | None


@dataclass
class FichaExtraida:
    fila: dict[str, Valor]
    incidencias: dict[str, str]


def analizar_html(contenido: bytes) -> html.HtmlElement:
    try:
        contenido.decode("utf-8")
    except UnicodeDecodeError:
        # Si no es UTF-8, lxml puede leer la codificación declarada en el HTML.
        analizador = html.HTMLParser()
    else:
        analizador = html.HTMLParser(encoding="utf-8")
    documento = html.fromstring(contenido, parser=analizador)
    etree.strip_elements(documento, "script", "style", "template", with_tail=False)
    for salto in documento.iter("br"):
        salto.tail = " " + (salto.tail or "")
    return documento


def texto(nodo: html.HtmlElement) -> str | None:
    return " ".join(nodo.text_content().split()) or None


def primer_texto(nodos: list[html.HtmlElement]) -> str | None:
    return texto(nodos[0]) if nodos else None


def precio_y_moneda(valor: str | None) -> tuple[Decimal | None, str | None]:
    if not valor:
        return None, None
    prefijo = PREFIJO_MONEDA.match(valor)
    moneda = MONEDAS.get(prefijo[0]) if prefijo else None
    importe = valor[prefijo.end():].strip() if prefijo else valor
    precio = Decimal(importe) if NUMERO_DECIMAL.fullmatch(importe) else None
    return precio, moneda


def url_absoluta(url_base: str, rutas: list[str]) -> str | None:
    if not rutas or not rutas[0].strip():
        return None
    try:
        url = urljoin(url_base, rutas[0].strip())
        partes = urlsplit(url)
    except ValueError:
        return None
    return url if partes.scheme in {"http", "https"} and partes.hostname else None


def extraer_ficha(
    contenido: bytes, doc_id: str, url_origen: str, *, momento: datetime | None = None
) -> FichaExtraida:
    momento = momento or datetime.now(timezone.utc)
    if momento.utcoffset() is None:
        raise ValueError("La fecha de procesamiento debe incluir una zona horaria.")
    fecha = momento.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    try:
        documento = analizar_html(contenido)
    except (etree.ParserError, ValueError):
        valores = dict.fromkeys(CAMPOS_FICHA)
        incidencias = dict.fromkeys(CAMPOS_FICHA, "No se pudo leer el HTML de la ficha.")
    else:
        informacion = {}
        for fila in TABLA(documento):
            encabezado = primer_texto(fila.findall("th"))
            informacion.setdefault(encabezado, primer_texto(fila.findall("td")))

        precio, moneda = precio_y_moneda(informacion.get("Price (incl. tax)"))
        stock = UNIDADES.search(informacion.get("Availability") or "")
        resenas = informacion.get("Number of reviews") or ""
        categorias = CATEGORIA(documento)
        valoraciones = {
            VALORACIONES[clase]
            for clases in ESTRELLAS(documento)
            for clase in clases.split()
            if clase in VALORACIONES
        }
        valores = {
            "book_id": informacion.get("UPC"),
            "title": primer_texto(TITULO(documento)),
            "category": texto(categorias[-1]) if categorias else None,
            "description": primer_texto(DESCRIPCION(documento)),
            "price": precio,
            "currency": moneda,
            "rating": next(iter(valoraciones)) if len(valoraciones) == 1 else None,
            "available_stock": int(stock[1]) if stock else None,
            "number_of_reviews": int(resenas) if NUMERO_ENTERO.fullmatch(resenas) else None,
            "image_url": url_absoluta(url_origen, PORTADA(documento)),
        }
        incidencias = {
            campo: MOTIVOS_NULOS.get(campo, "Campo ausente o sin texto.")
            for campo, valor in valores.items() if valor is None
        }
        if len(valoraciones) > 1:
            incidencias["rating"] = "La ficha contiene valoraciones contradictorias."

    return FichaExtraida(
        {"doc_id": doc_id, **valores, "source_url": url_origen, "scraped_at": fecha},
        incidencias,
    )
