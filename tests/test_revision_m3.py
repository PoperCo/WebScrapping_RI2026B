# Pruebas independientes aportadas por David Cuasquer (@PoperCo) en la revisión del PR #6.
import csv
from hashlib import sha256
from pathlib import Path

import pytest

from src import classical_batch, classical_scraper, downloader


def test_m3_excluye_ficha_truncada_con_ok_anterior_de_m2(tmp_path):
    with Path("data/raw/m1/urls.csv").open(encoding="utf-8", newline="") as archivo:
        lector = csv.DictReader(archivo)
        fila_manifiesto = next(lector)
        columnas = lector.fieldnames
    manifiesto = tmp_path / "urls.csv"
    with manifiesto.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=columnas)
        escritor.writeheader()
        escritor.writerow(fila_manifiesto)

    datos = tmp_path / "raw"
    html_path = f'books/{fila_manifiesto["doc_id"]}.html'
    original = (Path("data/raw") / html_path).read_bytes()
    inicio_upc = original.index(b"<th>UPC</th>")
    fin_upc = original.index(b"</tr>", inicio_upc) + len(b"</tr>")
    truncado = original[:fin_upc]
    assert downloader.error_en_html(truncado) is not None
    assert downloader.error_en_html(original) is None
    destino = datos / html_path
    destino.parent.mkdir(parents=True)
    destino.write_bytes(truncado)

    registro = tmp_path / "crawl_log.csv"
    url = fila_manifiesto["source_url"]
    with registro.open("w", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=downloader.COLUMNAS_REGISTRO)
        escritor.writeheader()
        escritor.writerow({
            "doc_id": fila_manifiesto["doc_id"],
            "source_url": url,
            "final_url": url,
            "status": "ok",
            "http_status": 200,
            "fetched_at": "2027-01-01T01:00:00Z",
            "elapsed_ms": 15,
            "bytes": len(truncado),
            "html_path": html_path,
            "sha256": sha256(truncado).hexdigest(),
            "error": "",
        })

    salida = tmp_path / "m3"
    informe = classical_batch.procesar_catalogo(manifiesto, registro, datos, salida)
    with (salida / "books_classical_errors.csv").open(encoding="utf-8", newline="") as archivo:
        incidencias = list(csv.DictReader(archivo))
    print({
        "motivo_m2": downloader.error_en_html(truncado),
        "fichas_extraidas": informe["fichas_extraidas"],
        "fichas_omitidas": informe["fichas_omitidas"],
        "campos_reportados": [fila["campo"] for fila in incidencias],
    })

    assert informe["fichas_extraidas"] == 0
    assert informe["fichas_omitidas"] == 1
    assert [fila["campo"] for fila in incidencias] == ["adquisicion"]


@pytest.mark.parametrize(("primera", "segunda"), [("Three", "Five"), ("Five", "Three")])
def test_m3_reporta_valoraciones_contradictorias(primera, segunda):
    ruta = Path("tests/fixtures/m1/book-01.html")
    original = ruta.read_bytes()
    etiqueta = b'<p class="star-rating Three">'
    assert original.count(etiqueta) == 1
    reemplazo = (
        f'<p class="star-rating {primera}"></p>'
        f'<p class="star-rating {segunda}">'
    ).encode("utf-8")
    modificado = original.replace(etiqueta, reemplazo, 1)

    resultado = classical_scraper.extraer_ficha(
        modificado,
        "revision",
        "https://books.toscrape.com/catalogue/a-light-in-the-attic_1000/index.html",
    )

    assert resultado.fila["title"] == "A Light in the Attic"
    print({"orden": (primera, segunda), "rating": resultado.fila["rating"], "error": resultado.incidencias.get("rating")})
    assert resultado.fila["rating"] is None
    assert "rating" in resultado.incidencias
