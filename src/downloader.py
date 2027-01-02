"""Adquiere y conserva el HTML de las fichas descubiertas por M1."""

import argparse
import csv
import io
import json
import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import monotonic, sleep
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from lxml import etree, html

from .crawler import (
    COLUMNAS_MANIFIESTO,
    ESTADOS_TRANSITORIOS,
    RUTA_FICHA,
    URL_INICIAL,
    SinRedirecciones,
    segundos_de_espera,
    validar_url,
)

COLUMNAS_REGISTRO = (
    "doc_id", "source_url", "final_url", "status", "http_status", "fetched_at",
    "elapsed_ms", "bytes", "html_path", "sha256", "error",
)
ESTRUCTURA_FICHA = etree.XPath(
    '//article[contains(concat(" ", normalize-space(@class), " "), " product_page ")]'
    '[.//*[contains(concat(" ", normalize-space(@class), " "), " product_main ")]'
    '//h1[normalize-space()]]'
    '[.//table[contains(concat(" ", normalize-space(@class), " "), " table-striped ")]'
    '//tr[th[normalize-space()="UPC"]]/td]'
)


@dataclass(frozen=True)
class Ficha:
    doc_id: str
    source_url: str

    @property
    def ruta_html(self) -> str:
        return f"books/{self.doc_id}.html"


@dataclass(frozen=True)
class RespuestaFicha:
    final_url: str | None = None
    http_status: int | None = None
    tipo_contenido: str | None = None
    contenido: bytes = b""
    retry_after: str | None = None
    error_red: str | None = None

    @property
    def reintentable(self) -> bool:
        return self.error_red is not None or self.http_status in ESTADOS_TRANSITORIOS


class ClienteFichasHTTP:
    def __init__(self):
        self.cliente_http = build_opener(SinRedirecciones())

    def __call__(self, url: str) -> RespuestaFicha:
        solicitud = Request(url, headers={
            "Accept": "text/html",
            "User-Agent": "WebScrapping_RI2026B/1.0 (adquisición educativa)",
        })
        final_url = None
        estado = None
        try:
            with self.cliente_http.open(solicitud, timeout=15) as respuesta:
                final_url = respuesta.geturl()
                estado = respuesta.status
                tipo = respuesta.headers.get_content_type()
                contenido = b""
                if estado == 200 and final_url == url and tipo == "text/html":
                    contenido = respuesta.read()
                return RespuestaFicha(
                    final_url, estado, tipo, contenido, respuesta.headers.get("Retry-After")
                )
        except HTTPError as error:
            with error:
                return RespuestaFicha(
                    error.geturl(), error.code, retry_after=error.headers.get("Retry-After")
                )
        except (URLError, OSError, HTTPException) as error:
            return RespuestaFicha(final_url, estado, error_red=f"{type(error).__name__}: {error}")


def leer_manifiesto(ruta: Path) -> list[Ficha]:
    fichas = {}
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo, strict=True)
        if not lector.fieldnames or not set(COLUMNAS_MANIFIESTO).issubset(lector.fieldnames):
            raise ValueError("El manifiesto no contiene las columnas de M1.")
        for fila in lector:
            url = fila.get("source_url")
            doc_id = fila.get("doc_id")
            if not url or validar_url(URL_INICIAL, url, RUTA_FICHA) != url:
                raise ValueError(f"URL de ficha inválida en la línea {lector.line_num}.")
            if sha256(url.encode("utf-8")).hexdigest() != doc_id:
                raise ValueError(f"doc_id incompatible con source_url en la línea {lector.line_num}.")
            fichas[url] = Ficha(doc_id, url)
    if not fichas:
        raise ValueError("El manifiesto no contiene fichas.")
    return list(fichas.values())


def cargar_exitos(ruta: Path) -> dict[str, dict[str, str]]:
    # Cada fila ocupa una línea: una interrupción puede dejar el final sin salto de línea.
    with ruta.open("a+b") as archivo:
        archivo.seek(0)
        contenido = archivo.read()
        fin = contenido.rfind(b"\n") + 1
        if fin < len(contenido):
            archivo.truncate(fin)
    exitos = {}
    if fin == 0:
        return exitos
    lector = csv.DictReader(io.StringIO(contenido[:fin].decode("utf-8")), strict=True)
    if tuple(lector.fieldnames or ()) != COLUMNAS_REGISTRO:
        raise ValueError("Las columnas de crawl_log.csv no coinciden con la especificación de M2.")
    for fila in lector:
        if None in fila or None in fila.values() or fila["status"] not in {"ok", "error"}:
            raise ValueError(f"Fila inválida en crawl_log.csv: {lector.line_num}.")
        if fila["status"] == "ok":
            exitos[fila["doc_id"]] = fila
    return exitos


def error_en_html(contenido: bytes) -> str | None:
    try:
        documento = html.fromstring(contenido)
    except (etree.ParserError, ValueError):
        return "HTML inválido."
    if not ESTRUCTURA_FICHA(documento):
        return "El HTML recibido no contiene la estructura de una ficha."
    # El parser completa etiquetas ausentes. El cierre debe estar en los bytes recibidos.
    if not contenido.rstrip().lower().endswith(b"</html>"):
        return "HTML incompleto: falta el cierre </html>."
    return None


def comprobar_copia(directorio: Path, ficha: Ficha, registro: dict[str, str]) -> bool:
    if registro["source_url"] != ficha.source_url or registro["html_path"] != ficha.ruta_html:
        return False
    try:
        contenido = (directorio / ficha.ruta_html).read_bytes()
    except OSError:
        return False
    return (
        str(len(contenido)) == registro["bytes"]
        and sha256(contenido).hexdigest() == registro["sha256"]
        and error_en_html(contenido) is None
    )


def escribir_bytes_atomicos(ruta: Path, contenido: bytes) -> None:
    with NamedTemporaryFile(dir=ruta.parent, prefix=f".{ruta.name}.", delete=False) as archivo:
        temporal = Path(archivo.name)
        try:
            archivo.write(contenido)
            archivo.flush()
            os.fsync(archivo.fileno())
            archivo.close()
            temporal.replace(ruta)
        finally:
            archivo.close()
            temporal.unlink(missing_ok=True)


def comprobar_respuesta(ficha: Ficha, respuesta: RespuestaFicha) -> str | None:
    if respuesta.error_red is not None:
        return respuesta.error_red
    if respuesta.http_status != 200:
        return f"HTTP {respuesta.http_status}"
    if respuesta.final_url != ficha.source_url:
        return "La URL efectiva difiere de la ficha solicitada."
    if respuesta.tipo_contenido != "text/html":
        return f"Tipo de contenido inesperado: {respuesta.tipo_contenido}."
    return error_en_html(respuesta.contenido)


def guardar_intento(
    directorio: Path, ficha: Ficha, respuesta: RespuestaFicha, inicio: float
) -> dict[str, str | int]:
    error = comprobar_respuesta(ficha, respuesta)
    if error is None:
        try:
            escribir_bytes_atomicos(directorio / ficha.ruta_html, respuesta.contenido)
        except OSError as problema:
            error = f"Error de escritura: {problema}"

    exito = error is None
    return {
        "doc_id": ficha.doc_id,
        "source_url": ficha.source_url,
        "final_url": respuesta.final_url or "",
        "status": "ok" if exito else "error",
        "http_status": respuesta.http_status if respuesta.http_status is not None else "",
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "elapsed_ms": round((monotonic() - inicio) * 1000),
        "bytes": len(respuesta.contenido) if exito else "",
        "html_path": ficha.ruta_html if exito else "",
        "sha256": sha256(respuesta.contenido).hexdigest() if exito else "",
        "error": " ".join(error.splitlines()) if error else "",
    }


def adquirir(
    manifiesto: Path,
    directorio: Path,
    solicitar: Callable[[str], RespuestaFicha],
    *,
    pausa: float = 1,
    actualizar: bool = False,
) -> dict[str, int | float | bool]:
    if not math.isfinite(pausa) or pausa < 1:
        raise ValueError("La pausa debe ser de al menos un segundo.")
    fichas = leer_manifiesto(manifiesto)
    (directorio / "books").mkdir(parents=True, exist_ok=True)
    carpeta_registro = directorio / "m2"
    carpeta_registro.mkdir(parents=True, exist_ok=True)
    ruta_registro = carpeta_registro / "crawl_log.csv"
    exitos = cargar_exitos(ruta_registro)
    validas = {
        ficha.doc_id for ficha in fichas
        if ficha.doc_id in exitos and comprobar_copia(directorio, ficha, exitos[ficha.doc_id])
    }
    descargadas = reutilizadas = fallidas = procesadas = intentos = 0
    siguiente_solicitud = 0.0
    recibio_429 = detenido = False

    with ruta_registro.open("a", encoding="utf-8", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=COLUMNAS_REGISTRO, lineterminator="\n")
        if archivo.tell() == 0:
            escritor.writeheader()
        for ficha in fichas:
            procesadas += 1
            if ficha.doc_id in validas and not actualizar:
                reutilizadas += 1
                continue
            for intento in range(4):
                espera = siguiente_solicitud - monotonic()
                if espera > 0:
                    sleep(espera)
                inicio = monotonic()
                respuesta = solicitar(ficha.source_url)
                intentos += 1
                fila = guardar_intento(directorio, ficha, respuesta, inicio)
                escritor.writerow(fila)
                archivo.flush()
                os.fsync(archivo.fileno())
                siguiente_solicitud = monotonic() + pausa
                if fila["status"] == "ok":
                    validas.add(ficha.doc_id)
                    descargadas += 1
                    break
                es_429 = respuesta.http_status == 429
                detenido = es_429 and recibio_429
                recibio_429 = recibio_429 or es_429
                if respuesta.reintentable:
                    espera_reintento = max(2**intento, segundos_de_espera(respuesta.retry_after))
                    siguiente_solicitud = max(siguiente_solicitud, monotonic() + espera_reintento)
                if detenido or intento == 3 or not respuesta.reintentable:
                    fallidas += 1
                    break
            if detenido:
                break

    informe = {
        "unique_urls": len(fichas),
        "valid_books": len(validas),
        "coverage": len(validas) / len(fichas),
        "downloaded": descargadas,
        "reused": reutilizadas,
        "failed_books": fallidas,
        "unprocessed": len(fichas) - procesadas,
        "http_attempts": intentos,
        "stopped_by_rate_limit": detenido,
    }
    escribir_bytes_atomicos(
        carpeta_registro / "coverage.json",
        (json.dumps(informe, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )
    return informe


def principal() -> int:
    analizador = argparse.ArgumentParser(description="Guarda el HTML de las fichas de Books to Scrape.")
    analizador.add_argument("--manifiesto", type=Path, default=Path("data/raw/m1/urls.csv"))
    analizador.add_argument("--directorio-datos", type=Path, default=Path("data/raw"))
    analizador.add_argument("--pausa", type=float, default=1, metavar="SEGUNDOS")
    analizador.add_argument("--actualizar", action="store_true")
    argumentos = analizador.parse_args()
    try:
        informe = adquirir(
            argumentos.manifiesto, argumentos.directorio_datos, ClienteFichasHTTP(),
            pausa=argumentos.pausa, actualizar=argumentos.actualizar,
        )
    except (OSError, ValueError, csv.Error) as error:
        analizador.exit(2, f"Error de adquisición: {error}\n")
    print(json.dumps(informe, ensure_ascii=False, indent=2))
    return int(
        informe["coverage"] != 1 or informe["failed_books"] > 0 or informe["stopped_by_rate_limit"]
    )


if __name__ == "__main__":
    raise SystemExit(principal())
