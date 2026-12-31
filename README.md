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
