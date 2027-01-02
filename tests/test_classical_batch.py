import csv
import json
import sys
from hashlib import sha256
from pathlib import Path

import pytest

from src import classical_batch
from src.classical_scraper import COLUMNAS_LIBROS
from src.downloader import COLUMNAS_REGISTRO

HTML_REAL = (Path(__file__).parent / "fixtures/m1/book-01.html").read_bytes()
URL_INICIAL = "https://books.toscrape.com/"
FECHA = "2027-01-01T20:30:00Z"


def preparar_captura(raiz, *contenidos):
    for carpeta in ("m1", "m2", "books"):
        (raiz / carpeta).mkdir(parents=True)
    manifiesto = raiz / "m1/urls.csv"
    registro = raiz / "m2/crawl_log.csv"
    filas_manifiesto = []
    intentos = []
    for numero, contenido in enumerate(contenidos, start=1):
        url = f"{URL_INICIAL}catalogue/muestra_{numero}/index.html"
        doc_id = sha256(url.encode("utf-8")).hexdigest()
        filas_manifiesto.append((doc_id, url, URL_INICIAL, FECHA))
        intento = {
            "doc_id": doc_id, "source_url": url, "final_url": url, "status": "error",
            "http_status": 404, "error": "HTTP 404",
        }
        if contenido is not None:
            ruta = f"books/{doc_id}.html"
            (raiz / ruta).write_bytes(contenido)
            intento.update(
                status="ok", http_status=200, error="", html_path=ruta,
                bytes=len(contenido), sha256=sha256(contenido).hexdigest(),
            )
        intentos.append(intento)

    with manifiesto.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(("doc_id", "source_url", "catalogue_url", "discovered_at"))
        escritor.writerows(filas_manifiesto)
    escribir_registro(registro, intentos)
    return manifiesto, registro, filas_manifiesto, intentos


def escribir_registro(ruta, intentos):
    with ruta.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_REGISTRO)
        escritor.writeheader()
        escritor.writerows(intentos)


def leer_csv(ruta, columnas):
    with ruta.open(encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        assert tuple(lector.fieldnames) == columnas
        return list(lector)


def test_cli_genera_csv_utf8_y_conserva_upc_repetidos_y_filas_parciales(tmp_path, monkeypatch):
    datos = tmp_path / "raw"
    salida = tmp_path / "procesados"
    sin_descripcion = HTML_REAL.replace(b'id="product_description"', b'id="otra_seccion"')
    manifiesto, registro, filas_manifiesto, intentos = preparar_captura(datos, HTML_REAL, sin_descripcion)
    primer_id, segunda_id = (fila[0] for fila in filas_manifiesto)
    with manifiesto.open("a", encoding="utf-8", newline="") as archivo:
        csv.writer(archivo).writerow(filas_manifiesto[0])
    intento_fallido = {**intentos[0], "status": "error", "http_status": 404, "error": "HTTP 404"}
    escribir_registro(registro, [*intentos, intento_fallido])
    registro_original = registro.read_bytes()
    monkeypatch.setattr(sys, "argv", [
        "classical_batch", "--directorio-datos", str(datos), "--salida", str(salida)
    ])

    assert classical_batch.principal() == 0

    libros = leer_csv(salida / "books_classical.csv", COLUMNAS_LIBROS)
    errores = leer_csv(salida / "books_classical_errors.csv", classical_batch.COLUMNAS_ERRORES)
    informe = json.loads((salida / "books_classical_report.json").read_text(encoding="utf-8"))
    assert [libro["doc_id"] for libro in libros] == [primer_id, segunda_id]
    assert [libro["source_url"] for libro in libros] == [fila[1] for fila in filas_manifiesto]
    assert [libro["book_id"] for libro in libros] == ["a897fe39b1053632"] * 2
    assert libros[0]["description"] and libros[1]["description"] == ""
    assert libros[0]["price"] == "51.77" and libros[0]["number_of_reviews"] == "0"
    assert [(fila["doc_id"], fila["campo"]) for fila in errores] == [(segunda_id, "description")]
    assert informe["fichas_extraidas"] == 2 and informe["fichas_parciales"] == 1
    assert informe["nulos_por_campo"]["description"] == 1
    assert informe["upc_duplicados"] == {"a897fe39b1053632": [primer_id, segunda_id]}
    assert registro.read_bytes() == registro_original


def test_omite_html_alterado_html_faltante_y_fichas_sin_exito_m2(tmp_path):
    datos = tmp_path / "raw"
    salida = tmp_path / "procesados"
    manifiesto, registro, filas, intentos = preparar_captura(
        datos, HTML_REAL, HTML_REAL, None, HTML_REAL
    )
    alterada = HTML_REAL.replace(b"A Light", b"A Night", 1)
    assert len(alterada) == len(HTML_REAL) and alterada != HTML_REAL
    (datos / intentos[0]["html_path"]).write_bytes(alterada)
    (datos / intentos[1]["html_path"]).unlink()

    informe = classical_batch.procesar_catalogo(manifiesto, registro, datos, salida)

    libros = leer_csv(salida / "books_classical.csv", COLUMNAS_LIBROS)
    errores = leer_csv(salida / "books_classical_errors.csv", classical_batch.COLUMNAS_ERRORES)
    assert informe["fichas_manifiesto"] == 4 and informe["fichas_omitidas"] == 3
    assert [libro["doc_id"] for libro in libros] == [filas[-1][0]]
    assert [fila["doc_id"] for fila in errores] == [fila[0] for fila in filas[:3]]
    assert all(fila["campo"] == "adquisicion" for fila in errores)
    assert "SHA-256" in errores[0]["error"]
    assert "Falta el HTML" in errores[1]["error"]
    assert "No hay un intento exitoso" in errores[2]["error"]


def test_un_registro_sin_el_contrato_m2_no_publica_archivos(tmp_path):
    datos = tmp_path / "raw"
    salida = tmp_path / "procesados"
    manifiesto, registro, _, _ = preparar_captura(datos, HTML_REAL)
    registro.write_text("doc_id,source_url\n", encoding="utf-8")

    with pytest.raises(ValueError, match="columnas de M2"):
        classical_batch.procesar_catalogo(manifiesto, registro, datos, salida)

    assert not salida.exists()
