# Notas del gold standard de extracción

## Muestra y anotación

La [muestra fija](sample_50.csv) contiene las mismas 50 fichas y asignaciones que se registraron al seleccionar con semilla 42. Usa `doc_id` para vincular cada fila con la copia original indicada en `html_path`, dentro de `data/raw/`.

El [CSV de referencia](gold_extraction.csv) conserva las 25 anotaciones de David y añade un borrador para las 25 fichas asignadas a Martin. El borrador se preparó con ayuda de IA a partir de los HTML originales y se cotejó con esas copias locales. Se conservaron los 25 registros anteriores y no se usaron las salidas de los extractores como referencia.

En el bloque asignado a Martin, la ficha *Alice in Wonderland (Alice's Adventures in Wonderland #1)* carece de la sección de descripción. Su campo `description` queda vacío.

## Reglas de comparación propuestas

- Comparar título, categoría y descripción con la misma normalización de Unicode y espacios. Conservar mayúsculas, acentos, signos, palabras y repeticiones del texto de la ficha. La descripción corresponde al párrafo visible de la ficha, incluso si termina en `...more`.
- Leer el UPC como texto y conservar ceros iniciales. Comparar `price` como decimal, sin símbolo monetario, y `currency` como código ISO en mayúsculas. En esta captura `£` corresponde a `GBP`.
- Comparar `rating`, `available_stock` y `number_of_reviews` como enteros. El campo vacío representa un valor ausente. Un `0` explícito representa un valor conocido.
- Comparar la URL de la portada después de resolverla desde `source_url`. Conservar los parámetros de la URL si existen. Solo se registra el enlace de la imagen.

## Revisión cruzada

Martin verificará las 25 fichas anotadas por David y David verificará las 25 fichas asignadas a Martin. Cada integrante cotejará los diez campos con el HTML original. Si hay un desacuerdo, se registrará el `doc_id`, el campo, el valor observado, la evidencia del HTML y la decisión acordada. La revisión cruzada y el cierre de la versión de referencia siguen pendientes.
