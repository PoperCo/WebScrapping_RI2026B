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
- **Revisión de Martin.** [Pidió cambios](https://github.com/PoperCo/WebScrapping_RI2026B/pull/4#pullrequestreview-6587212206) porque una actualización con HTML truncado reemplazaba una ficha válida. Su caso independiente quedó en `tests/test_revision_m2_html_incompleto.py`.
- **Ayuda de la IA en la corrección.** Le pedí reproducir el caso de Martin, buscar otros casos de truncamiento y comprobar el efecto sobre los archivos ya guardados. Un corte después del UPC mostró que comprobar solo el título y esa fila era insuficiente.
- **Corrección.** Se comprueban el título, la fila UPC y el cierre de la plantilla en los bytes originales antes de guardar o reutilizar una ficha. Una actualización incompleta conserva la copia válida y registra el intento como error.
- **Nueva verificación.** Pasaron 39 pruebas. Una reanudación sin acceso a la red verificó y reutilizó las 1.000 fichas entregadas.
- **Revisión pendiente.** Martin verificará la corrección en el mismo PR.

## M3. Extracción clásica

- **Equipo.** Martin Cusme prepara M3 y David Cuasquer lo revisa.
- **Ayuda de la IA.** Le pedimos revisar la consigna, extraer los datos de una ficha y probar el programa con la captura de M2.
- **Decisiones.** Se busca cada dato por su etiqueta o selector. Los datos ausentes quedan vacíos, las cantidades explícitas de cero se conservan y las filas con campos faltantes siguen en el CSV.
- **Segunda parte.** El programa lee el manifiesto de M1 y el registro de M2, verifica el tamaño y el SHA-256 de los HTML locales y genera `books_classical.csv`, el CSV de incidencias y el informe de M3.
- **Pruebas.** `python -m pytest -q` pasó 49 pruebas. Los casos de M3 cubren fichas reales, texto Unicode, campos vacíos, HTML alterado y UPC repetidos.
- **Resultado.** Se procesaron las 1.000 fichas locales. Dos no tenían descripción. Se conservaron ambas filas y no se encontraron UPC repetidos. [Informe de M3](../data/processed/m3/books_classical_report.json).
- **Issue.** [#5 M3 Extracción clásica de fichas](https://github.com/PoperCo/WebScrapping_RI2026B/issues/5).
- **Pull Request.** [#6 M3 Implementación del extractor clásico](https://github.com/PoperCo/WebScrapping_RI2026B/pull/6).
- **Revisión de David.** [Pidió cambios](https://github.com/PoperCo/WebScrapping_RI2026B/pull/6#pullrequestreview-6588234390). M3 aceptaba una ficha truncada si tenía un registro anterior `ok` y elegía la primera valoración cuando había dos distintas.
- **Ayuda de la IA en la revisión (David).** Le pedí revisar el PR #6 según la especificación de M3, ejecutar la suite y probar con una ficha local cómo se tratan un HTML truncado registrado antes como válido y dos valoraciones contradictorias. Pasaron las 49 pruebas existentes y fallaron los tres casos adicionales en `fac2f92`.
- **Corrección.** M3 comprueba el HTML con la validación actual de M2 antes de extraer los datos. Si la copia falla, se omite y se registra el motivo en `adquisicion`. Si hay valoraciones distintas, `rating` queda vacío, se registra el conflicto y se conservan los demás datos de la ficha.
- **Pruebas de David.** Sus tres casos quedaron en `tests/test_revision_m3.py` y ahora pasan.
- **Resultado de la corrección.** Pasaron las 52 pruebas con `python -m pytest -q`. Al procesar de nuevo la captura local se obtuvieron las mismas 1.000 filas, incluidas las dos fichas sin descripción.
- **Pendiente.** Solicitar una nueva revisión a David en el PR #6.

## Selección de la muestra de 50 fichas

Se partió de las 1.000 fichas del manifiesto de M1 en orden ascendente por `doc_id`. Se incluyeron las dos fichas cuyo HTML original carece de la sección `Product Description`. De las otras 998, se eligieron 48 sin reemplazo con `random.Random(42).sample(ids_restantes_ordenados, 48)`.

Se ordenaron las 50 seleccionadas por `doc_id`. Las primeras 25 se asignaron a David Cuasquer y las restantes a Martin Cusme, con revisión cruzada. [Muestra fija](../data/gold_standard/sample_50.csv).

## Gold standard de extracción

- **Ayuda de la IA.** Se pidió verificar el reparto de la muestra y comprobar que cada `doc_id` esté asignado a un solo integrante.
- **Resultado.** Se conservaron las 25 filas de David y se añadieron las 25 asignadas a Martin. El CSV contiene 50 `doc_id` únicos y coincide con la muestra fija. [CSV de referencia](../data/gold_standard/gold_extraction.csv) · [Notas de anotación](../data/gold_standard/annotation_notes.md).
- **Pendiente.** Martin revisará las 25 fichas de David y David revisará las 25 de Martin, cotejando los campos con los HTML originales. También queda acordar las reglas de comparación antes de congelar la referencia.
