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

- **Bloque de David.** Se cotejaron con ayuda de IA los diez campos de las 25 fichas anotadas por David con los HTML originales guardados en M2. Coincidieron los 250 campos. No se encontraron desacuerdos ni se cambió el CSV.
- **Campo vacío comprobado.** La ficha de *The Bridge to Consciousness* (`0ab736fe9d9666fe6804fa81fce0c60401cb3955901ee83c6f2fd3f7665e751b`) no contiene una sección de descripción. Su campo `description` queda vacío.
- **Pendiente.** Revisión de las 25 fichas de Martin por David contra los HTML originales. Si encuentra un desacuerdo, se registrará el `doc_id`, el campo, la evidencia y la decisión acordada.
