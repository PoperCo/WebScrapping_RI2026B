# Registro de revisión y uso de IA

## M1. Descubrimiento de URLs

- **Equipo.** Martin Cusme prepara M1 y David Cuasquer lo revisa.
- **Ayuda de la IA.** Le pedimos preparar el programa y las pruebas, verificar que todas las variables estén en español para que el código esté unicamente en un idioma y revisar qué enlaces acepta. El programa sigue el enlace a la página siguiente y guarda en `urls.csv` la lista de fichas que usará M2.
- **Corrección.** Algunos enlaces completos pasaban el filtro aunque tuvieran `..` en el lugar del nombre de la ficha. Ajustamos el filtro y añadimos pruebas para esos casos.
- **Pruebas.** `python -m pytest -q` pasó 17 pruebas sin Internet. También volvimos a revisar las 50 páginas guardadas y obtuvimos los mismos 1.000 enlaces.
- **Recorrido del sitio.** Se guardaron 50 páginas y se encontraron 1.000 fichas, sin errores ni duplicados. Antes de recorrer el catálogo, `robots.txt` devolvió HTTP 404. [Informe del recorrido](../data/raw/m1/crawl_report.json).
- **Issue.** [#1 M1 Descubrimiento de enlaces del catálogo](https://github.com/PoperCo/WebScrapping_RI2026B/issues/1).
- **Pendiente.** Registrar el Pull Request y recibir la revisión y las pruebas de David.
