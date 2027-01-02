"""Genera el CSV clásico, las incidencias y el informe a partir de M1 y M2."""

import argparse
import csv
import io
import json
from collections import defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

from .classical_scraper import CAMPOS_FICHA, COLUMNAS_LIBROS, extraer_ficha
from .downloader import (
    COLUMNAS_REGISTRO, Ficha, error_en_html, escribir_bytes_atomicos, leer_manifiesto,
)

COLUMNAS_ERRORES = ("doc_id", "source_url", "campo", "error")


def leer_intentos_exitosos(ruta: Path) -> dict[str, list[dict[str, str]]]:
    exitos = defaultdict(list)
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        lector = csv.DictReader(archivo, strict=True)
        if not lector.fieldnames or not set(COLUMNAS_REGISTRO).issubset(lector.fieldnames):
            raise ValueError("El registro no contiene las columnas de M2.")
        for fila in lector:
            if None in fila or None in fila.values() or fila["status"] not in {"ok", "error"}:
                raise ValueError(f"Fila inválida en el registro de M2: {lector.line_num}.")
            if fila["status"] == "ok":
                exitos[fila["doc_id"]].append(fila)
    return dict(exitos)


def cargar_copia(
    directorio_datos: Path, ficha: Ficha, intentos: list[dict[str, str]]
) -> bytes:
    if not intentos:
        raise ValueError("No hay un intento exitoso en el registro de M2.")
    contenido = (directorio_datos / ficha.ruta_html).read_bytes()
    longitud = str(len(contenido))
    huella = sha256(contenido).hexdigest()
    for intento in reversed(intentos):
        if (
            intento["source_url"] == intento["final_url"] == ficha.source_url
            and intento["http_status"] == "200"
            and intento["html_path"] == ficha.ruta_html
            and intento["bytes"] == longitud
            and intento["sha256"] == huella
        ):
            error = error_en_html(contenido)
            if error is not None:
                raise ValueError(error)
            return contenido
    raise ValueError("La copia no coincide con el origen, la ruta, el tamaño o el SHA-256 registrados en M2.")


def convertir_csv(filas, columnas: tuple[str, ...]) -> bytes:
    archivo = io.StringIO(newline="")
    escritor = csv.DictWriter(archivo, fieldnames=columnas, lineterminator="\n")
    escritor.writeheader()
    escritor.writerows(filas)
    return archivo.getvalue().encode("utf-8")


def procesar_catalogo(
    manifiesto: Path, registro: Path, directorio_datos: Path, salida: Path
) -> dict:
    fichas = leer_manifiesto(manifiesto)
    exitos = leer_intentos_exitosos(registro)
    filas = []
    incidencias = []
    nulos = dict.fromkeys(CAMPOS_FICHA, 0)
    documentos_por_upc = defaultdict(list)
    parciales = 0
    procesado_en = datetime.now(timezone.utc)

    for ficha in fichas:
        procedencia = {"doc_id": ficha.doc_id, "source_url": ficha.source_url}
        try:
            contenido = cargar_copia(directorio_datos, ficha, exitos.get(ficha.doc_id, []))
        except FileNotFoundError:
            incidencias.append({**procedencia, "campo": "adquisicion", "error": "Falta el HTML local."})
            continue
        except OSError as error:
            incidencias.append({
                **procedencia, "campo": "adquisicion",
                "error": f"No se pudo leer el HTML local: {error.strerror or type(error).__name__}.",
            })
            continue
        except ValueError as error:
            incidencias.append({**procedencia, "campo": "adquisicion", "error": str(error)})
            continue

        resultado = extraer_ficha(contenido, ficha.doc_id, ficha.source_url, momento=procesado_en)
        filas.append(resultado.fila)
        upc = resultado.fila["book_id"]
        if isinstance(upc, str):
            documentos_por_upc[upc].append(ficha.doc_id)
        if resultado.incidencias:
            parciales += 1
        for campo, error in resultado.incidencias.items():
            nulos[campo] += 1
            incidencias.append({**procedencia, "campo": campo, "error": error})

    informe = {
        "fichas_manifiesto": len(fichas),
        "fichas_extraidas": len(filas),
        "fichas_omitidas": len(fichas) - len(filas),
        "fichas_parciales": parciales,
        "nulos_por_campo": nulos,
        "incidencias": len(incidencias),
        "upc_duplicados": {upc: ids for upc, ids in documentos_por_upc.items() if len(ids) > 1},
    }

    salida.mkdir(parents=True, exist_ok=True)
    escribir_bytes_atomicos(salida / "books_classical.csv", convertir_csv(filas, COLUMNAS_LIBROS))
    escribir_bytes_atomicos(salida / "books_classical_errors.csv", convertir_csv(incidencias, COLUMNAS_ERRORES))
    escribir_bytes_atomicos(
        salida / "books_classical_report.json",
        (json.dumps(informe, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )
    return informe


def principal() -> int:
    analizador = argparse.ArgumentParser(description="Extrae los datos de las fichas HTML locales.")
    analizador.add_argument("--directorio-datos", type=Path, default=Path("data/raw"))
    analizador.add_argument("--manifiesto", type=Path)
    analizador.add_argument("--registro", type=Path)
    analizador.add_argument("--salida", type=Path, default=Path("data/processed/m3"))
    argumentos = analizador.parse_args()
    datos = argumentos.directorio_datos
    try:
        informe = procesar_catalogo(
            argumentos.manifiesto or datos / "m1/urls.csv",
            argumentos.registro or datos / "m2/crawl_log.csv",
            datos,
            argumentos.salida,
        )
    except (OSError, ValueError, csv.Error) as error:
        analizador.exit(2, f"Error de extracción: {error}\n")
    print(json.dumps(informe, ensure_ascii=False, indent=2))
    return int(informe["fichas_omitidas"] > 0)


if __name__ == "__main__":
    raise SystemExit(principal())
