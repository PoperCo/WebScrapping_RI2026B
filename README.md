# Books to Scrape

Proyecto en Python para extraer datos del catálogo de Books to Scrape y evaluar su uso en un buscador.

## M1. Descubrimiento de URLs

Desde la raíz del repositorio, instala las dependencias y ejecuta las pruebas con Python 3.13.

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```

Para recorrer el catálogo, coordina la ejecución según la [política de solicitudes](docs/architecture.md#política-de-solicitudes).

```bash
python -m src.crawler --carpeta-salida data/raw/m1-run
```

La captura del proyecto está en [data/raw/m1](data/raw/m1/). M2 puede usar [urls.csv](data/raw/m1/urls.csv) como entrada. El [informe](data/raw/m1/crawl_report.json) registra la cobertura y relaciona cada instantánea del catálogo con su URL.

Usa una carpeta de salida nueva para repetir el recorrido. El argumento `--pausa SEGUNDOS` permite incrementar la pausa entre solicitudes. Si el recorrido queda incompleto, la CLI conserva la captura parcial y devuelve un código de salida distinto de cero.

[Especificación de M1](docs/specifications/m1-crawler.md)

## M2. Adquisición de las fichas

Coordina la captura según la [política de solicitudes del equipo](docs/architecture.md#política-de-solicitudes) y ejecuta desde la raíz del repositorio con las dependencias instaladas.

```bash
python -m src.downloader
```

La entrada es `data/raw/m1/urls.csv`. Se guardan los HTML en `data/raw/books/` y se registran los intentos y la cobertura en `data/raw/m2/crawl_log.csv` y `data/raw/m2/coverage.json`. El registro incluye la ruta y el SHA-256 de cada copia válida.

Repite el mismo comando para reanudar una captura. El programa reutiliza las copias verificadas. Usa `--actualizar` para pedir una copia nueva de las fichas ya guardadas, `--pausa SEGUNDOS` para incrementar la pausa y `--manifiesto` y `--directorio-datos` para trabajar con otra colección.

La CLI devuelve un código distinto de cero si la cobertura queda incompleta, hay fallos terminales o se detiene por limitación. Para ejecutar las pruebas locales, usa `python -m pytest -q`. [Especificación de M2](docs/specifications/m2-downloader.md)

## M3. Extracción clásica

Ejecuta desde la raíz del repositorio con el manifiesto de M1 y la captura de M2 disponibles localmente.

```bash
python -m src.classical_batch
python -m pytest -q
```

El extractor crea [books_classical.csv](data/processed/m3/books_classical.csv) y registra los campos ausentes y los problemas de adquisición en [books_classical_errors.csv](data/processed/m3/books_classical_errors.csv). El [informe](data/processed/m3/books_classical_report.json) resume cuántas fichas se procesaron y si hubo UPC repetidos. La extracción y sus pruebas usan HTML local. Para escribir otra copia de las salidas, usa `--salida` con otra carpeta.

[Especificación de M3](docs/specifications/m3-classical-scraper.md)
