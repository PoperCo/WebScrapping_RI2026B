import csv
import hashlib
import io
import json
from datetime import datetime
from email.message import Message
from pathlib import Path
from unittest.mock import Mock
from urllib.error import HTTPError, URLError

import pytest

from src import crawler as rastreador

COPIAS_DE_PRUEBA = Path(__file__).parent / "fixtures" / "m1"
PAGINA_2 = rastreador.URL_INICIAL + "catalogue/page-2.html"


def catalogo(*enlaces_fichas: str, enlace_siguiente: str | None = None) -> bytes:
    tarjetas = "".join(
        f'<article class="product_pod"><h3><a href="{enlace}">Libro</a></h3></article>'
        for enlace in enlaces_fichas
    )
    paginacion = ""
    if enlace_siguiente is not None:
        paginacion = f'<ul class="pager"><li class="next"><a href="{enlace_siguiente}">next</a></li></ul>'
    return f"<html><body>{tarjetas}{paginacion}</body></html>".encode()


def test_ultimas_paginas_del_catalogo_y_archivos_guardados(tmp_path):
    pagina_49 = rastreador.URL_INICIAL + "catalogue/page-49.html"
    pagina_50 = rastreador.URL_INICIAL + "catalogue/page-50.html"
    primera_pagina = catalogo("catalogue/muestra_1/index.html", enlace_siguiente="catalogue/page-49.html")
    html_pagina_49 = (COPIAS_DE_PRUEBA / "integrante-a" / "catalogue-page-49.html").read_bytes()
    html_pagina_50 = (COPIAS_DE_PRUEBA / "integrante-a" / "catalogue-page-50.html").read_bytes()
    respuestas = {rastreador.URL_INICIAL: primera_pagina, pagina_49: html_pagina_49, pagina_50: html_pagina_50}
    solicitudes = []

    def descargar(url):
        solicitudes.append(url)
        return respuestas[url]

    resultado = rastreador.rastrear(descargar)
    assert solicitudes == [rastreador.URL_INICIAL, pagina_49, pagina_50]
    assert resultado.paginas_visitadas == 3
    assert resultado.llego_a_la_ultima_pagina
    assert resultado.errores == []
    assert len(resultado.fichas) == 41

    destino = tmp_path / "m1"
    rastreador.guardar_resultados(resultado, destino)
    with (destino / "urls.csv").open(encoding="utf-8", newline="") as manifiesto:
        filas = list(csv.DictReader(manifiesto))
    assert len(filas) == 41
    url_matilda = "https://books.toscrape.com/catalogue/matilda_32/index.html"
    matilda = next(fila for fila in filas if fila["source_url"] == url_matilda)
    assert matilda["catalogue_url"] == pagina_49
    assert matilda["doc_id"] == hashlib.sha256(url_matilda.encode("utf-8")).hexdigest()
    assert matilda["discovered_at"].endswith("Z")
    assert datetime.fromisoformat(matilda["discovered_at"]).utcoffset().total_seconds() == 0
    assert (destino / "catalogue" / "page-0003.html").read_bytes() == html_pagina_50
    informe = json.loads((destino / "crawl_report.json").read_text(encoding="utf-8"))
    assert informe["catalogue_pages"][-1] == {
        "catalogue_url": pagina_50, "html_path": "catalogue/page-0003.html"
    }
    assert informe["url_difference"] == -959
    assert not informe["complete"]

    with pytest.raises(FileExistsError):
        rastreador.guardar_resultados(resultado, destino)


def test_elimina_duplicados_conserva_la_consulta_y_detecta_ciclos():
    primera_url = rastreador.URL_INICIAL + "catalogue/muestra_1/index.html?b=2&a=%2F"
    segunda_url = rastreador.URL_INICIAL + "catalogue/muestra_1/index.html?a=%2F&b=2"
    primera_pagina = catalogo(
        "catalogue/muestra_1/index.html?b=2&amp;a=%2F#one",
        enlace_siguiente="catalogue/page-2.html",
    )
    segunda_pagina = catalogo(
        "https://BOOKS.TOSCRAPE.COM:443/catalogue/muestra_1/index.html?b=2&amp;a=%2F#two",
        "muestra_1/index.html?a=%2F&amp;b=2",
        "https://example.org/catalogue/muestra_3/index.html",
        "category/books/travel_2/index.html",
        "../media/cover.jpg",
        enlace_siguiente="../index.html#top",
    )
    descargar = Mock(side_effect=[primera_pagina, segunda_pagina])
    resultado = rastreador.rastrear(descargar)

    assert [llamada.args[0] for llamada in descargar.call_args_list] == [rastreador.URL_INICIAL, PAGINA_2]
    assert list(resultado.fichas) == [primera_url, segunda_url]
    assert resultado.fichas[primera_url]["catalogue_url"] == rastreador.URL_INICIAL
    assert resultado.fichas[primera_url]["doc_id"] != resultado.fichas[segunda_url]["doc_id"]
    assert resultado.duplicados == 1
    assert resultado.enlaces_de_fichas_descartados == 3
    assert [error["kind"] for error in resultado.errores] == ["pagination_cycle"]
    assert not resultado.llego_a_la_ultima_pagina


@pytest.mark.parametrize("enlace", [
    "/catalogue/../index.html",
    "https://books.toscrape.com/catalogue/../index.html",
    "//books.toscrape.com/catalogue/../index.html",
    "https://books.toscrape.com/catalogue/./index.html",
    "https://books.toscrape.com/catalogue/%2e%2e/index.html",
    "https://books.toscrape.com/catalogue/nombre%2Fotro/index.html",
])
def test_descarta_rutas_que_no_son_fichas(enlace):
    ruta_valida = "catalogue/muestra-1_2/index.html"
    descargar = Mock(return_value=catalogo(enlace, ruta_valida))

    resultado = rastreador.rastrear(descargar)

    assert list(resultado.fichas) == [rastreador.URL_INICIAL + ruta_valida]
    assert resultado.enlaces_de_fichas_descartados == 1


@pytest.mark.parametrize("enlace", [
    "//example.org/catalogue/page-2.html",
    "http://books.toscrape.com/catalogue/page-2.html",
    "catalogue/category/books_1/index.html",
])
def test_descarta_enlaces_siguientes_fuera_del_catalogo(enlace):
    descargar = Mock(return_value=catalogo("catalogue/muestra_1/index.html", enlace_siguiente=enlace))
    resultado = rastreador.rastrear(descargar)

    descargar.assert_called_once_with(rastreador.URL_INICIAL)
    assert len(resultado.fichas) == 1
    assert resultado.errores[0]["kind"] == "out_of_scope_next"


def test_conserva_resultados_parciales_ante_errores_http():
    paginas = {
        rastreador.URL_INICIAL: (COPIAS_DE_PRUEBA / "catalogue-page-01.html").read_bytes(),
        PAGINA_2: (COPIAS_DE_PRUEBA / "catalogue-page-02.html").read_bytes(),
    }
    url_faltante = rastreador.URL_INICIAL + "catalogue/page-3.html"

    def descargar(url):
        if url == url_faltante:
            raise rastreador.ErrorDescarga("HTTP 404")
        return paginas[url]

    resultado = rastreador.rastrear(descargar)
    assert resultado.paginas_visitadas == 3
    assert len(resultado.paginas) == 2
    assert len(resultado.fichas) == 40
    assert resultado.errores == [
        {"catalogue_url": url_faltante, "kind": "fetch_error", "message": "HTTP 404"}
    ]
    assert not resultado.completo


def error_http(estado, espera_indicada=None):
    cabeceras = Message()
    if espera_indicada is not None:
        cabeceras["Retry-After"] = espera_indicada
    return HTTPError(rastreador.URL_INICIAL, estado, "Error simulado", cabeceras, io.BytesIO())


@pytest.fixture
def reloj_simulado(monkeypatch):
    esperas = []
    monkeypatch.setattr(rastreador, "monotonic", lambda: sum(esperas))
    monkeypatch.setattr(rastreador, "sleep", esperas.append)
    return esperas


def test_respeta_retry_after_y_se_detiene_si_se_repite_el_429(reloj_simulado):
    descargar = rastreador.DescargadorCatalogoHTTP()
    descargar.cliente_http.open = Mock(side_effect=[error_http(429, "7"), error_http(429)])

    resultado = rastreador.rastrear(descargar)

    assert reloj_simulado == [7.0]
    assert descargar.cliente_http.open.call_count == 2
    assert "HTTP 429 repetido" in resultado.errores[0]["message"]
    assert resultado.paginas == {}
    assert not resultado.completo


def test_reintenta_hasta_tres_veces_si_el_error_es_temporal(reloj_simulado):
    descargar = rastreador.DescargadorCatalogoHTTP()
    descargar.cliente_http.open = Mock(side_effect=[
        URLError("timeout"), error_http(503), error_http(503), error_http(503)
    ])

    with pytest.raises(rastreador.ErrorDescarga, match="cuatro intentos"):
        descargar(rastreador.URL_INICIAL)

    assert reloj_simulado == [1, 2, 4]
    assert descargar.cliente_http.open.call_count == 4
    assert all(llamada.kwargs["timeout"] == 15 for llamada in descargar.cliente_http.open.call_args_list)


@pytest.mark.parametrize("estado", [302, 404])
def test_no_reintenta_errores_permanentes(estado, reloj_simulado):
    descargar = rastreador.DescargadorCatalogoHTTP()
    descargar.cliente_http.open = Mock(side_effect=error_http(estado))

    with pytest.raises(rastreador.ErrorDescarga, match=f"HTTP {estado}"):
        descargar(rastreador.URL_INICIAL)

    assert reloj_simulado == []
    descargar.cliente_http.open.assert_called_once()


def test_comprueba_el_tipo_de_contenido_y_la_pausa_entre_paginas(reloj_simulado):
    cabeceras = Message()
    cabeceras["Content-Type"] = "text/html; charset=utf-8"
    with io.BytesIO(b"<html></html>") as respuesta_valida, io.BytesIO(b"image") as respuesta_invalida:
        respuesta_valida.headers = cabeceras
        respuesta_valida.status = 200
        respuesta_invalida.headers = Message()
        respuesta_invalida.headers["Content-Type"] = "image/jpeg"
        respuesta_invalida.status = 200
        descargar = rastreador.DescargadorCatalogoHTTP(pausa=2)
        descargar.cliente_http.open = Mock(side_effect=[respuesta_valida, respuesta_invalida])

        assert descargar(rastreador.URL_INICIAL) == b"<html></html>"
        with pytest.raises(rastreador.ErrorDescarga, match="image/jpeg"):
            descargar(PAGINA_2)

    assert reloj_simulado == [2]
