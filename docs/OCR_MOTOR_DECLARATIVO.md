# Motor OCR declarativo: incremento 2

Continuidad 2026-11-10: el incremento 3 ya añade OCR nativo, cola/caché, API y ensayo completo web de respaldo/restauración. Consultar OCR_LOCAL_CANDIDATA.md y OCR_ETAPA2_ESTADO.md. Las menciones de siguiente paso y backup pendiente de este documento describen el cierre histórico del incremento 2; aceptación humana y gobernanza todavía están pendientes.

Este incremento es un simulador offline integrado como módulos del código candidato. No instala OCR ni habilita acciones en la estación web diaria. Las reglas de demostración son inventadas y no reproducen el algoritmo Access.

## Contratos y límites implementados

`app/ocr/contracts.py`: página OCR, candidato, evidencia y sugerencia. Se separan versión de motor OCR, normalizador, motor de reglas, huella de reglas y huella del conjunto de códigos. Antes de integrar con datos reales, la clave de caché deberá incorporar también la huella completa del catálogo (etiquetas/ámbito), versión TIFF, configuración/modelo OCR y transformaciones; la huella del conjunto de códigos por sí sola no detecta cambios de etiqueta.

`normalization.py`: NFKD, mayúsculas, separación de puntuación y espacios; conserva texto original y offsets por token, línea y página. No cambia 0/O ni 1/I, no inventa sinónimos ni arregla letras OCR por adivinación. Máximo 100,000 caracteres/página, 100 páginas y 500,000 caracteres totales por simulación. Presupuesto de búsqueda de dos segundos, comprobado durante el recorrido: al agotarlo se devuelve LIMITE_TIEMPO sin sugerencias parciales. Las coordenadas físicas permanecen en el contrato OCR; no se inventan cuando el texto sintético no las tiene.

`rules.py`: hasta 500 reglas, 20 condiciones por grupo, 250 caracteres por condición. Formato estricto y campos desconocidos rechazados. ALL y ANY se satisfacen dentro de la misma página; NONE veta el documento. Frases/tokens por límites de palabra; ámbitos anywhere, heading (primeras cinco líneas), first_page, last_page y same_line (la frase individual debe estar en una línea). No soporta regex, proximidad, funciones VBA ni SQL: se rechazan, no se interpretan parcialmente. Exige frase de dos o más palabras; una palabra aislada nunca es evidencia suficiente.

Devuelve hasta tres candidatos con regla, página, línea, offsets y fragmento mínimo privado. Puntaje = suma de pesos declarados distintos por código (cada regla cuenta una vez); prioridad solo ordena alternativas. No se anuncia probabilidad/porcentaje de acierto. Empate, más de una clase, contradicción entre páginas, fuente obsoleta, código inexistente y falta de texto/evidencia provocan abstención. Ninguna respuesta autoriza autoaplicar.

## Importación y gobierno

`knowledge.py` recibe una conexión del escritor propietario: no crea otro hilo ni otra conexión. La inicialización es explícita y no se importa desde el arranque. Nuevas tablas: ocr_imports, ocr_drafts y ocr_knowledge_events. No modifica catalogos. La vista previa tiene huella revisable, lista de altas/cuarentena/colisiones, y se recalcula dentro de BEGIN IMMEDIATE antes de aplicar. Fallos revierten toda la operación. La misma fuente/contenido/catálogo no duplica entradas ni eventos. Una revisión con el mismo ID y diferente contenido requiere resolución; códigos no vigentes u orígenes sin validar quedan en cuarentena. Las claves Access se guardan como origen externo.

Los contenidos importados son inmutables. Revertir marca la importación y conserva las filas y eventos históricos; no reactiva ni borra decisiones. Reenviar una importación revertida no la activa. **Publicación deshabilitada en este incremento**: pendientes evaluación de equivalencia, editor/revisión, permisos y aprobación humana del incremento 5. Los resultados reales Access recuperados no fueron convertidos a reglas ni importados como activos.

## Demostración y reanudación

Desde C:/Digitalizacion ejecutar `.development\ocr-etapa2-20261109\SIMULAR_OCR_ETAPA2.bat`. Muestra casos inventados y códigos/abstenciones, no abre ninguna base ni TIFF y no inicia servidor. Todavía no hay una demo web OCR: no utilizar INICIAR.bat para buscar estas funciones.

Pruebas: `python -B .development/ocr-etapa2-20261109/ejecutar_pruebas_motor.py`, utilizando el intérprete moderno o el legado por ruta absoluta. La prueba respalda/restaura SQLite en memoria; **no equivale al ensayo completo de backup del candidato web con TIFF y cuentas**, pendiente tras añadir cola/caché.

Para revertir el desarrollo basta conservar/apartar esta candidata sin tocar operación. Para revertir importaciones ficticias usar KnowledgeRepository.revert con responsable/motivo. No borrar fuentes ni resguardos; no restaurar bases anteriores encima de trabajo nuevo.

Próximo: motor Tesseract local, límites de proceso/imagen, cola persistente y caché por versión; después integración con Engine.call, selección/CSRF/permisos y aceptación por CodingService.assign. No queda autorizada instalación OCR en operación.
