# OCR · piloto y evaluación pendientes

Estado: evaluación de calidad pendiente. El usuario autorizó preparar la instalación 0.8.8 con datos originales; este documento no afirma su finalización ni autoriza envíos externos. No existe todavía una medida de exactitud real del asistente.

## Antes de trabajar con originales

Primero revisar la demo y el flujo de trabajo: código individual con Recordar, sugerencia del siguiente TIFF, corrección, retiro de ejemplo, conflicto, expiración de sesión y regreso al modo manual. Comprobar tamaño de textos, casillas y uso del teclado en el HP con la resolución habitual. La prueba automatizada no sustituye esta jornada humana.

Para el piloto real, definir alcance y responsable, obtener autorización para usar una copia privada nueva y confirmar una pausa actual si se necesita respaldar operación. Validar la copia antes de abrirla con código nuevo. Mantener la base diaria, sus TIFF y entregas intactos. La 0.8.8 distingue demo de operación mediante una activación ligada a la instalación y ruta; no colocar DEMO.json sobre datos reales. El modo operativo requiere migración OCR 1 y runtime cotejados por el instalador. Instalar asistencia con cotejo humano no certifica la exactitud del clasificador.

## Regla tabular de Access → regla revisada

Por cada propuesta conservar en privado: huella del ACCDB, tabla/PK original, campos usados, transformación, código local, versión del catálogo, evidencia de interpretación, casos positivos y negativos, revisor y fecha. No identificar por posición de fila ni equiparar IDs entre sistemas. No ejecutar las consultas o macros recuperadas.

De las 1,252 filas recuperadas no se ha certificado equivalencia de ninguna regla con el antiguo algoritmo. Tampoco se ha cuantificado cuántas son ambiguas frente a cuántas son transformables: requiere revisión semántica. Los 64 códigos coinciden, pero 61 títulos difieren; no sustituir los títulos locales por esa coincidencia. Las alertas de posibles datos personales permanecen privadas y requieren anonimización antes de convertirse en casos de prueba.

El responsable puede empezar por pocos tipos bien diferenciados y ampliar después. Cada regla debe explicar la frase, exclusiones, zona/página, código y alcance. El panel solo publica si sus casos y las regresiones previas pasan; pasar casos inventados no demuestra equivalencia con Access ni precisión real.

## Dataset independiente y medición

1. Etiquetar referencias mediante revisión humana independiente de la sugerencia. Registrar desacuerdos y resolverlos antes de medir; aceptar una sugerencia no es por sí solo verdad de referencia.
2. Agrupar por persona/expediente antes de separar desarrollo, validación y prueba. Todas las páginas, integraciones y duplicados de la misma persona permanecen en un único grupo. Usar IDs opacos, sin CURP ni nombres en reportes compartibles.
3. Congelar y versionar un holdout que nunca alimente la memoria. La memoria automática actual no se usa mientras se evalúa ese conjunto; de lo contrario habría contaminación. Conservar huellas, criterios de inclusión, exclusiones y número real de grupos/documentos/páginas por clase.
4. Incluir códigos frecuentes y raros, tipos casi iguales, negativos/desconocidos, manuscritos, sellos, mala legibilidad, giros y páginas contradictorias. No elegir solo documentos fáciles. Reportar clases ausentes y no extrapolar aciertos a ellas.
5. Medir cobertura, abstención, precisión por código y selectiva, matriz de confusión, falsos positivos críticos y correcciones humanas. Informar numeradores/denominadores, origen, versión y límites de incertidumbre por clase. Un cero en el denominador se presenta como sin muestra, nunca como 100 %.
6. Registrar latencia OCR separada de cola/reintentos, p50/p95, RAM pico observada, fallos y tiempo humano total. CER/WER exige transcripción de referencia y se reporta por separado de la clasificación.

No hay umbral de producción autorizado ni porcentaje garantizado. Decidir con errores concretos por clase, costo de revisión, tiempos y trazabilidad. La autoaplicación permanece deshabilitada aun si la prueba resulta favorable.

## Salida y reversión

Conservar la evaluación, dataset privado, reglas y cambios de memoria con sus versiones. Si la ayuda empeora el trabajo, retirar el conjunto o ejemplo y continuar manualmente. Retirar no recodifica ni borra decisiones históricas. Recuperar una regla anterior crea un borrador nuevo que pasa otra vez por pruebas y aprobación.

Cualquier instalación posterior requiere paquete y manifiesto propios, migración compatible preparada, respaldo nuevo del trabajo vigente, restauración/ensayo sobre copia y comprobaciones de arranque/conservación. No reutilizar las pausas ni respaldos de la instalación 0.8.7. No hay publicación ni sincronización automática con GitHub o ChatGPT.
