# Prueba independiente aportada por Martin Cusme en la revisión del PR #4.
import csv
from hashlib import sha256
from pathlib import Path

from src import downloader


def test_actualizacion_con_html_incompleto_preserva_la_ficha_anterior(tmp_path):
    url = "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html"
    doc_id = sha256(url.encode("utf-8")).hexdigest()
    ficha_real = (Path(__file__).parent / "fixtures/m1/book-01.html").read_bytes()
    comienzo, etiqueta, _ = ficha_real.partition(b'<div class="col-sm-6 product_main">')
    assert etiqueta
    ficha_incompleta = comienzo + etiqueta

    manifiesto = tmp_path / "urls.csv"
    with manifiesto.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.writer(archivo)
        escritor.writerow(("doc_id", "source_url", "catalogue_url", "discovered_at"))
        escritor.writerow((doc_id, url, "https://books.toscrape.com/", "2026-12-28T17:44:25Z"))

    datos = tmp_path / "raw"

    def descargar_original(direccion):
        return downloader.RespuestaFicha(direccion, 200, "text/html", ficha_real)

    def descargar_incompleta(direccion):
        return downloader.RespuestaFicha(direccion, 200, "text/html", ficha_incompleta)

    captura = downloader.adquirir(manifiesto, datos, descargar_original)
    assert captura["coverage"] == 1
    informe = downloader.adquirir(manifiesto, datos, descargar_incompleta, actualizar=True)
    destino = datos / "books" / f"{doc_id}.html"
    with (datos / "m2/crawl_log.csv").open(encoding="utf-8", newline="") as archivo:
        filas = list(csv.DictReader(archivo))

    assert [fila["status"] for fila in filas] == ["ok", "error"]
    assert informe["failed_books"] == 1
    assert destino.read_bytes() == ficha_real
