"""Descubre las URLs de los libros y guarda las páginas del catálogo."""

import argparse
import csv
import hashlib
import json
import math
import re
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import etree, html

DOMINIO = "books.toscrape.com"
URL_INICIAL = f"https://{DOMINIO}/"
PAGINAS_ESPERADAS = 50
FICHAS_ESPERADAS = 1_000
COLUMNAS_MANIFIESTO = ("doc_id", "source_url", "catalogue_url", "discovered_at")
RUTA_CATALOGO = re.compile(r"/(?:catalogue/page-[0-9]+\.html)?")
RUTA_FICHA = re.compile(r"/catalogue/(?!category/)[a-zA-Z0-9][a-zA-Z0-9_-]*/index\.html")
ENLACES_FICHAS = etree.XPath(
    '//article[contains(concat(" ", normalize-space(@class), " "), " product_pod ")]/h3/a/@href'
)
ENLACES_SIGUIENTES = etree.XPath(
    '//ul[contains(concat(" ", normalize-space(@class), " "), " pager ")]'
    '/li[contains(concat(" ", normalize-space(@class), " "), " next ")]/a/@href'
)
ESTADOS_TRANSITORIOS = {408, 429, 500, 502, 503, 504}


class ErrorDescarga(Exception):
    """Indica que falló una solicitud de catálogo."""

    def __init__(self, mensaje: str, *, detener_rastreo: bool = False):
        super().__init__(mensaje)
        self.detener_rastreo = detener_rastreo


class SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, solicitud, respuesta, codigo, mensaje, cabeceras, nueva_url):
        # Conserva la URL validada e impide que la solicitud siga redirecciones.
        return None


def segundos_de_espera(valor: str | None) -> float:
    if not valor:
        return 0
    valor = valor.strip()
    if valor.isascii() and valor.isdecimal():
        return float(valor)
    try:
        fecha_reintento = parsedate_to_datetime(valor)
    except (TypeError, ValueError, OverflowError):
        return 0
    if fecha_reintento.tzinfo is None:
        fecha_reintento = fecha_reintento.replace(tzinfo=timezone.utc)
    return max(0, (fecha_reintento - datetime.now(timezone.utc)).total_seconds())


class DescargadorCatalogoHTTP:
    def __init__(self, pausa: float = 1):
        if not math.isfinite(pausa) or pausa < 1:
            raise ValueError("La pausa debe ser de al menos un segundo.")
        self.pausa = pausa
        self.cliente_http = build_opener(SinRedirecciones())
        self.instante_proxima_solicitud = 0.0

    def __call__(self, url: str) -> bytes:
        limitacion_detectada = False
        solicitud = Request(url, headers={
            "Accept": "text/html",
            "User-Agent": "WebScrapping_RI2026B/1.0 (rastreador educativo)",
        })
        for intento in range(4):
            espera_restante = self.instante_proxima_solicitud - monotonic()
            if espera_restante > 0:
                sleep(espera_restante)
            espera_indicada = 0.0
            try:
                with self.cliente_http.open(solicitud, timeout=15) as respuesta:
                    if respuesta.status != 200 or respuesta.headers.get_content_type() != "text/html":
                        raise ErrorDescarga(
                            f"Respuesta de catálogo inesperada: HTTP {respuesta.status}, "
                            f"{respuesta.headers.get_content_type()}."
                        )
                    return respuesta.read()
            except HTTPError as error:
                estado = error.code
                mensaje = f"HTTP {estado}"
                espera_indicada = segundos_de_espera(error.headers.get("Retry-After"))
                error.close()
                if estado == 429 and limitacion_detectada:
                    raise ErrorDescarga(
                        f"{mensaje} repetido; recorrido detenido.", detener_rastreo=True
                    ) from None
                limitacion_detectada = limitacion_detectada or estado == 429
                if estado not in ESTADOS_TRANSITORIOS:
                    raise ErrorDescarga(mensaje) from None
            except (URLError, TimeoutError, ConnectionError, HTTPException) as error:
                mensaje = f"{type(error).__name__}: {error}"
            finally:
                self.instante_proxima_solicitud = monotonic() + self.pausa

            if intento == 3:
                raise ErrorDescarga(f"{mensaje} tras cuatro intentos.", detener_rastreo=limitacion_detectada)
            espera_reintento = max(2**intento, espera_indicada)
            self.instante_proxima_solicitud = max(
                self.instante_proxima_solicitud, monotonic() + espera_reintento
            )


def validar_url(url_base: str, enlace: str, ruta_permitida: re.Pattern[str]) -> str | None:
    if not enlace.strip():
        return None
    try:
        partes = urlsplit(urljoin(url_base, enlace.strip()))
    except ValueError:
        return None
    if partes.scheme != "https" or partes.netloc.lower() not in {DOMINIO, f"{DOMINIO}:443"}:
        return None
    ruta = partes.path or "/"
    if ruta == "/index.html":
        ruta = "/"
    if not ruta_permitida.fullmatch(ruta):
        return None
    return urlunsplit(("https", DOMINIO, ruta, partes.query, ""))


@dataclass
class ResultadoRastreo:
    fichas: dict[str, dict[str, str]] = field(default_factory=dict)
    paginas: dict[str, bytes] = field(default_factory=dict, repr=False)
    errores: list[dict[str, str]] = field(default_factory=list)
    paginas_visitadas: int = 0
    duplicados: int = 0
    enlaces_de_fichas_descartados: int = 0
    llego_a_la_ultima_pagina: bool = False

    @property
    def completo(self) -> bool:
        return (self.llego_a_la_ultima_pagina and not self.errores
                and len(self.paginas) == PAGINAS_ESPERADAS and len(self.fichas) == FICHAS_ESPERADAS)

    def registrar_error(self, url_pagina: str, tipo: str, mensaje: str) -> None:
        self.errores.append({"catalogue_url": url_pagina, "kind": tipo, "message": mensaje})

    def resumen(self) -> dict:
        return {
            "complete": self.completo,
            "reached_last_page": self.llego_a_la_ultima_pagina,
            "pages_visited": self.paginas_visitadas,
            "pages_saved": len(self.paginas),
            "expected_pages": PAGINAS_ESPERADAS,
            "unique_urls": len(self.fichas),
            "expected_urls": FICHAS_ESPERADAS,
            "url_difference": len(self.fichas) - FICHAS_ESPERADAS,
            "duplicates": self.duplicados,
            "ignored_book_links": self.enlaces_de_fichas_descartados,
            "errors": self.errores,
        }


def descubrir_fichas(documento, url_pagina: str, resultado: ResultadoRastreo) -> bool:
    enlaces = ENLACES_FICHAS(documento)
    if not enlaces:
        resultado.registrar_error(url_pagina, "empty_catalogue", "No se encontraron enlaces a fichas.")
        return False
    fecha_descubrimiento = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    hay_fichas_validas = False
    for enlace in enlaces:
        url_ficha = validar_url(url_pagina, enlace, RUTA_FICHA)
        if url_ficha is None:
            resultado.enlaces_de_fichas_descartados += 1
            continue
        hay_fichas_validas = True
        if url_ficha in resultado.fichas:
            resultado.duplicados += 1
        else:
            resultado.fichas[url_ficha] = {
                "doc_id": hashlib.sha256(url_ficha.encode("utf-8")).hexdigest(),
                "source_url": url_ficha,
                "catalogue_url": url_pagina,
                "discovered_at": fecha_descubrimiento,
            }

    if not hay_fichas_validas:
        resultado.registrar_error(
            url_pagina, "no_valid_book_links", "Todos los enlaces a fichas fueron descartados."
        )
    return hay_fichas_validas


def rastrear(descargar_pagina: Callable[[str], bytes]) -> ResultadoRastreo:
    resultado = ResultadoRastreo()
    pendientes = deque([URL_INICIAL])
    visitadas = set()
    while pendientes:
        url = pendientes.popleft()
        visitadas.add(url)
        resultado.paginas_visitadas += 1
        try:
            contenido = descargar_pagina(url)
        except ErrorDescarga as error:
            resultado.registrar_error(url, "fetch_error", str(error))
            if error.detener_rastreo:
                break
            continue

        resultado.paginas[url] = contenido
        try:
            documento = html.fromstring(contenido, parser=html.HTMLParser(encoding="utf-8"))
        except (etree.ParserError, ValueError) as error:
            resultado.registrar_error(url, "invalid_html", str(error))
            continue

        pagina_valida = descubrir_fichas(documento, url, resultado)
        enlaces_siguientes = ENLACES_SIGUIENTES(documento)
        if len(enlaces_siguientes) > 1:
            resultado.registrar_error(url, "multiple_next_links", "Se encontró más de un enlace siguiente.")
        if pagina_valida and not enlaces_siguientes:
            resultado.llego_a_la_ultima_pagina = True

        for enlace in enlaces_siguientes:
            url_siguiente = validar_url(url, enlace, RUTA_CATALOGO)
            if url_siguiente is None:
                resultado.registrar_error(url, "out_of_scope_next", f"Enlace siguiente fuera de alcance: {enlace!r}")
            elif url_siguiente in visitadas:
                resultado.registrar_error(url, "pagination_cycle", f"El enlace siguiente vuelve a {url_siguiente}.")
            elif url_siguiente not in pendientes:
                pendientes.append(url_siguiente)
    return resultado


def guardar_resultados(resultado: ResultadoRastreo, carpeta_salida: Path) -> None:
    if carpeta_salida.exists():
        raise FileExistsError(carpeta_salida)
    carpeta_salida.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=carpeta_salida.parent) as carpeta_temporal:
        captura = Path(carpeta_temporal) / "captura"
        catalogo = captura / "catalogue"
        catalogo.mkdir(parents=True)
        archivos_de_paginas = []
        for numero, (url, contenido) in enumerate(resultado.paginas.items(), start=1):
            ruta = catalogo / f"page-{numero:04d}.html"
            ruta.write_bytes(contenido)
            archivos_de_paginas.append({"catalogue_url": url, "html_path": ruta.relative_to(captura).as_posix()})
        with (captura / "urls.csv").open("w", encoding="utf-8", newline="") as manifiesto:
            escritor = csv.DictWriter(manifiesto, fieldnames=COLUMNAS_MANIFIESTO, lineterminator="\n")
            escritor.writeheader()
            escritor.writerows(resultado.fichas.values())
        informe = {**resultado.resumen(), "catalogue_pages": archivos_de_paginas}
        (captura / "crawl_report.json").write_text(
            json.dumps(informe, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        captura.rename(carpeta_salida)


def principal() -> int:
    analizador = argparse.ArgumentParser(description="Descubre las URLs del catálogo de Books to Scrape.")
    analizador.add_argument("--carpeta-salida", "--output-dir", type=Path, default=Path("data/raw/m1-run"))
    analizador.add_argument("--pausa", "--delay", type=float, default=1, metavar="SEGUNDOS")
    argumentos = analizador.parse_args()
    if argumentos.carpeta_salida.exists():
        analizador.error(f"La carpeta de salida ya existe: {argumentos.carpeta_salida}")
    try:
        descargar_pagina = DescargadorCatalogoHTTP(argumentos.pausa)
    except ValueError as error:
        analizador.error(str(error))

    resultado = rastrear(descargar_pagina)
    guardar_resultados(resultado, argumentos.carpeta_salida)
    print(json.dumps(resultado.resumen(), ensure_ascii=False, indent=2))
    return 0 if resultado.completo else 1


if __name__ == "__main__":
    raise SystemExit(principal())
