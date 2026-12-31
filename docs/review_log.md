# Registro de revisión y uso de IA

## M1. Descubrimiento de URLs

- **Equipo.** Martin Cusme prepara M1 y David Cuasquer lo revisa.
- **Ayuda de la IA.** Le pedimos preparar el programa y las pruebas, verificar que todas las variables estén en español para que el código esté unicamente en un idioma y revisar qué enlaces acepta. El programa sigue el enlace a la página siguiente y guarda en `urls.csv` la lista de fichas que usará M2.
- **Corrección.** Algunos enlaces completos pasaban el filtro aunque tuvieran `..` en el lugar del nombre de la ficha. Ajustamos el filtro y añadimos pruebas para esos casos.
- **Pruebas.** `python -m pytest -q` pasó 17 pruebas sin Internet. También volvimos a revisar las 50 páginas guardadas y obtuvimos los mismos 1.000 enlaces.
- **Recorrido del sitio.** Se guardaron 50 páginas y se encontraron 1.000 fichas, sin errores ni duplicados. Antes de recorrer el catálogo, `robots.txt` devolvió HTTP 404. [Informe del recorrido](../data/raw/m1/crawl_report.json).
- **Issue.** [#1 M1 Descubrimiento de enlaces del catálogo](https://github.com/PoperCo/WebScrapping_RI2026B/issues/1).
- **Pull Request.** [#2 M1 Implementación del crawler del catálogo](https://github.com/PoperCo/WebScrapping_RI2026B/pull/2).
- **Revisión de David.** [Pidió cambios](https://github.com/PoperCo/WebScrapping_RI2026B/pull/2#pullrequestreview-6567800368) porque el crawler podía marcar el fin del catálogo en una página sin fichas válidas.
- **Corrección.** El crawler solo marca el fin si la página tiene al menos una ficha válida y no hay enlace siguiente. Si faltan fichas válidas, el informe explica el motivo y conserva lo encontrado.
- **Prueba de David.** Su prueba quedó en `tests/test_pr2_fin_catalogo.py`. Comprueba una página final válida, una página sin fichas y una página con enlaces descartados.
- **Resultado.** Las 20 pruebas pasaron con `python -m pytest -q`.
- **Pendiente.** Nueva revisión de David antes de integrar el PR a `main`.

## M2. Adquisición y almacenamiento del HTML

- **Equipo.** David Cuasquer desarrolla M2 y Martin Cusme lo revisa.
- **Ayuda de la IA.** Le pedí preparar una especificación final a partir del cuaderno, implementar el downloader y comprobar la reanudación, el registro de fallos y la cobertura. También le pedí preparar el Pull Request y autoricé la captura tras coordinarla con Martin.
- **Decisiones.** Se guardan los bytes originales y se comprueba su SHA-256 antes de reutilizarlos. Se registra cada intento. Una actualización fallida conserva la copia anterior si todavía es válida.
- **Pruebas locales.** `python -m pytest -q` pasó 33 pruebas. Las pruebas de M2 usan una ficha guardada y respuestas HTTP simuladas.
- **Issue.** [#3 M2 Adquisición y almacenamiento de fichas HTML](https://github.com/PoperCo/WebScrapping_RI2026B/issues/3).
- **Captura verificada.** 1.000 fichas válidas de 1.000 URLs en 1002 intentos, con 2 intentos fallidos recuperados. Se verificaron el tamaño y el SHA-256 de cada HTML. Una reanudación de prueba reutilizó las 1.000 copias sin solicitudes. [Registro](../data/raw/m2/crawl_log.csv) · [Cobertura](../data/raw/m2/coverage.json).
- **Pull Request.** [#4 M2 Adquisición y almacenamiento de fichas HTML](https://github.com/PoperCo/WebScrapping_RI2026B/pull/4).
- **Revisión pendiente.** Martin verificará el diff, ejecutará la suite y aportará su caso independiente.
