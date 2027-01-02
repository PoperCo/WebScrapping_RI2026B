import csv
import json
from hashlib import sha256
from pathlib import Path
from unittest.mock import Mock

import pytest

from src import downloader as descarga


HTML_FICHA = (Path(__file__).parent / "fixtures/m1/book-01.html").read_bytes()
URL_LIBRO = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
URL_OTRO = "https://books.toscrape.com/catalogue/another-book_2/index.html"


def id_de(url):
    return sha256(url.encode("utf-8")).hexdigest()


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    manifiesto = tmp_path / "urls.csv"
    datos = tmp_path / "raw"
    esperas = []
    monkeypatch.setattr(descarga, "monotonic", lambda: sum(esperas))
    monkeypatch.setattr(descarga, "sleep", esperas.append)

    def escribir_manifiesto(*urls):
        with manifiesto.open("w", encoding="utf-8", newline="") as archivo:
            escritor = csv.writer(archivo)
            escritor.writerow(descarga.COLUMNAS_MANIFIESTO)
            for url in urls:
                escritor.writerow([id_de(url), url, descarga.URL_INICIAL, "2026-12-28T17:44:25Z"])

    escribir_manifiesto(URL_LIBRO)
    return manifiesto, datos, esperas, escribir_manifiesto


def leer_registro(datos):
    with (datos / "m2/crawl_log.csv").open(encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        assert lector.fieldnames == list(descarga.COLUMNAS_REGISTRO)
        return list(lector)


def respuesta_valida(url):
    return descarga.RespuestaFicha(url, 200, "text/html", HTML_FICHA)


def test_guarda_bytes_originales_y_reporta_cobertura_por_url_unica(entorno):
    manifiesto, datos, _, escribir_manifiesto = entorno
    escribir_manifiesto(URL_LIBRO, URL_LIBRO)
    solicitar = Mock(side_effect=respuesta_valida)

    resumen = descarga.adquirir(manifiesto, datos, solicitar)

    solicitar.assert_called_once_with(URL_LIBRO)
    assert (resumen["unique_urls"], resumen["valid_books"], resumen["coverage"]) == (1, 1, 1)
    assert json.loads((datos / "m2/coverage.json").read_text(encoding="utf-8")) == resumen
    fila, = leer_registro(datos)
    assert fila["status"] == "ok"
    assert fila["source_url"] == fila["final_url"] == URL_LIBRO
    assert fila["http_status"] == "200" and fila["fetched_at"].endswith("Z")
    assert fila["html_path"] == f"books/{id_de(URL_LIBRO)}.html"
    assert (datos / fila["html_path"]).read_bytes() == HTML_FICHA
    assert fila["bytes"] == str(len(HTML_FICHA))
    assert fila["sha256"] == sha256(HTML_FICHA).hexdigest()


@pytest.mark.parametrize(("respuesta", "error"), [
    (descarga.RespuestaFicha(URL_LIBRO, 404), "HTTP 404"),
    (descarga.RespuestaFicha(URL_LIBRO, 302), "HTTP 302"),
    (descarga.RespuestaFicha(URL_LIBRO, 200, "image/png"), "Tipo de contenido"),
    (descarga.RespuestaFicha(URL_LIBRO, 200, "text/html", b"<h1>Error</h1>"), "estructura de una ficha"),
])
def test_registra_respuestas_invalidas_sin_guardar_archivos(entorno, respuesta, error):
    manifiesto, datos, _, _ = entorno
    solicitar = Mock(return_value=respuesta)

    resumen = descarga.adquirir(manifiesto, datos, solicitar)

    solicitar.assert_called_once_with(URL_LIBRO)
    assert resumen["coverage"] == 0
    assert not list((datos / "books").iterdir())
    fila, = leer_registro(datos)
    assert fila["status"] == "error" and error in fila["error"]
    assert fila["html_path"] == fila["sha256"] == ""


def test_timeout_respeta_el_limite_de_reintentos(entorno):
    manifiesto, datos, esperas, _ = entorno
    cliente = descarga.ClienteFichasHTTP()
    cliente.cliente_http.open = Mock(side_effect=TimeoutError("simulado"))

    resumen = descarga.adquirir(manifiesto, datos, cliente)

    assert esperas == [1, 2, 4]
    assert cliente.cliente_http.open.call_count == 4
    assert all(llamada.kwargs["timeout"] == 15 for llamada in cliente.cliente_http.open.call_args_list)
    assert resumen["failed_books"] == 1
    assert all("TimeoutError" in fila["error"] and fila["final_url"] == "" for fila in leer_registro(datos))


def test_respeta_retry_after_y_detiene_la_captura_ante_otro_429(entorno):
    manifiesto, datos, esperas, escribir_manifiesto = entorno
    escribir_manifiesto(URL_LIBRO, URL_OTRO)
    solicitar = Mock(side_effect=[
        descarga.RespuestaFicha(URL_LIBRO, 429, retry_after="8"),
        descarga.RespuestaFicha(URL_LIBRO, 429),
    ])

    resumen = descarga.adquirir(manifiesto, datos, solicitar)

    assert esperas == [8]
    assert solicitar.call_count == 2
    assert resumen["stopped_by_rate_limit"] and resumen["unprocessed"] == 1
    assert [fila["http_status"] for fila in leer_registro(datos)] == ["429", "429"]


def test_retry_after_del_ultimo_intento_espacia_la_siguiente_ficha(entorno):
    manifiesto, datos, esperas, escribir_manifiesto = entorno
    escribir_manifiesto(URL_LIBRO, URL_OTRO)
    solicitar = Mock(side_effect=[
        descarga.RespuestaFicha(URL_LIBRO, 503),
        descarga.RespuestaFicha(URL_LIBRO, 503),
        descarga.RespuestaFicha(URL_LIBRO, 503),
        descarga.RespuestaFicha(URL_LIBRO, 429, retry_after="9"),
        respuesta_valida(URL_OTRO),
    ])

    resumen = descarga.adquirir(manifiesto, datos, solicitar)

    assert esperas == [1, 2, 4, 9]
    assert resumen["failed_books"] == resumen["valid_books"] == 1
    assert not resumen["stopped_by_rate_limit"]


def test_pausa_entre_fichas_y_reanuda_solo_copia_alterada(entorno):
    manifiesto, datos, esperas, escribir_manifiesto = entorno
    escribir_manifiesto(URL_LIBRO, URL_OTRO)
    descarga.adquirir(manifiesto, datos, respuesta_valida)
    assert esperas == [1]

    (datos / "books" / f"{id_de(URL_OTRO)}.html").write_bytes(b"contenido cambiado")
    solicitar = Mock(side_effect=respuesta_valida)
    resumen = descarga.adquirir(manifiesto, datos, solicitar)

    solicitar.assert_called_once_with(URL_OTRO)
    assert (resumen["reused"], resumen["downloaded"], resumen["valid_books"]) == (1, 1, 2)
    assert len(leer_registro(datos)) == 3


def test_reanuda_aunque_el_registro_tenga_una_ultima_fila_incompleta(entorno):
    manifiesto, datos, _, _ = entorno
    descarga.adquirir(manifiesto, datos, respuesta_valida)
    ruta_registro = datos / "m2/crawl_log.csv"
    with ruta_registro.open("ab") as archivo:
        archivo.write(b"fila interrumpida")
    solicitar = Mock()

    resumen = descarga.adquirir(manifiesto, datos, solicitar)

    solicitar.assert_not_called()
    assert resumen["reused"] == 1
    assert len(leer_registro(datos)) == 1


def test_actualizacion_fallida_conserva_copia_y_registro_originales(entorno):
    manifiesto, datos, _, _ = entorno
    descarga.adquirir(manifiesto, datos, respuesta_valida)

    resumen = descarga.adquirir(
        manifiesto, datos, Mock(return_value=descarga.RespuestaFicha(URL_LIBRO, 404)), actualizar=True
    )

    assert resumen["valid_books"] == resumen["failed_books"] == 1
    filas = leer_registro(datos)
    assert [fila["status"] for fila in filas] == ["ok", "error"]
    assert (datos / filas[0]["html_path"]).read_bytes() == HTML_FICHA


def test_actualizacion_truncada_despues_del_upc_conserva_la_copia(entorno):
    manifiesto, datos, _, _ = entorno
    descarga.adquirir(manifiesto, datos, respuesta_valida)

    inicio_upc = HTML_FICHA.index(b"<th>UPC</th>")
    corte = HTML_FICHA.index(b"</tr>", inicio_upc) + len(b"</tr>")
    truncada = HTML_FICHA[:corte]
    respuesta = descarga.RespuestaFicha(URL_LIBRO, 200, "text/html", truncada)

    informe = descarga.adquirir(manifiesto, datos, Mock(return_value=respuesta), actualizar=True)

    filas = leer_registro(datos)
    assert [fila["status"] for fila in filas] == ["ok", "error"]
    assert "falta el cierre </html>" in filas[-1]["error"]
    assert informe["valid_books"] == informe["failed_books"] == 1
    destino = datos / filas[0]["html_path"]
    assert destino.read_bytes() == HTML_FICHA


@pytest.mark.parametrize(("titulo", "encabezado"), [
    ("", "UPC"),
    ("Libro", "Product Type"),
])
def test_rechaza_html_cerrado_sin_marcadores_minimos(entorno, titulo, encabezado):
    manifiesto, datos, _, _ = entorno
    contenido = (
        '<html><body><article class="product_page">'
        f'<div class="product_main"><h1>{titulo}</h1></div>'
        f'<table class="table-striped"><tr><th>{encabezado}</th><td>valor</td></tr></table>'
        '</article></body></html>'
    ).encode("utf-8")
    respuesta = descarga.RespuestaFicha(URL_LIBRO, 200, "text/html", contenido)

    informe = descarga.adquirir(manifiesto, datos, Mock(return_value=respuesta))

    assert informe["valid_books"] == 0
    fila, = leer_registro(datos)
    assert fila["status"] == "error" and "estructura de una ficha" in fila["error"]
    assert not list((datos / "books").iterdir())


def test_acepta_ficha_cerrada_sin_datos_opcionales(entorno):
    manifiesto, datos, _, _ = entorno
    contenido = (
        b'<html><body><article class="product_page">'
        b'<div class="product_main"><h1>Libro</h1></div>'
        b'<table class="table-striped"><tr><th>UPC</th><td></td></tr></table>'
        b'</article></body></html>'
    )
    respuesta = descarga.RespuestaFicha(URL_LIBRO, 200, "text/html", contenido)

    informe = descarga.adquirir(manifiesto, datos, Mock(return_value=respuesta))

    assert informe["valid_books"] == 1
    fila, = leer_registro(datos)
    assert (datos / fila["html_path"]).read_bytes() == contenido


def test_reanudacion_reemplaza_html_truncado_registrado_antes_como_valido(entorno):
    manifiesto, datos, _, _ = entorno
    descarga.adquirir(manifiesto, datos, respuesta_valida)
    fila, = leer_registro(datos)
    ruta = datos / fila["html_path"]
    truncada = HTML_FICHA.rsplit(b"</html>", 1)[0]
    ruta.write_bytes(truncada)
    fila["bytes"] = str(len(truncada))
    fila["sha256"] = sha256(truncada).hexdigest()
    with (datos / "m2/crawl_log.csv").open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=descarga.COLUMNAS_REGISTRO)
        escritor.writeheader()
        escritor.writerow(fila)

    solicitar = Mock(side_effect=respuesta_valida)
    informe = descarga.adquirir(manifiesto, datos, solicitar)

    solicitar.assert_called_once_with(URL_LIBRO)
    assert informe["downloaded"] == 1 and informe["reused"] == 0
    assert ruta.read_bytes() == HTML_FICHA


def test_fallo_de_escritura_se_registra_sin_publicar_html(entorno, monkeypatch):
    manifiesto, datos, _, _ = entorno
    reemplazar = Path.replace

    def negar_reemplazo_html(temporal, destino):
        if destino.suffix == ".html":
            raise PermissionError("simulado")
        return reemplazar(temporal, destino)

    monkeypatch.setattr(Path, "replace", negar_reemplazo_html)

    resumen = descarga.adquirir(manifiesto, datos, respuesta_valida)

    assert resumen["failed_books"] == 1
    assert not list((datos / "books").iterdir())
    fila, = leer_registro(datos)
    assert fila["status"] == "error" and "Error de escritura" in fila["error"]


def test_rechaza_manifiesto_fuera_de_alcance_antes_de_hacer_solicitudes(entorno):
    manifiesto, datos, _, escribir_manifiesto = entorno
    escribir_manifiesto("https://example.com/catalogue/book_1/index.html")
    solicitar = Mock()

    with pytest.raises(ValueError, match="URL de ficha inválida"):
        descarga.adquirir(manifiesto, datos, solicitar)

    solicitar.assert_not_called()
    assert not datos.exists()
