# Despliegue OCR web 0.8.8-dev

El usuario solicitó instalar la asistencia OCR con los datos originales. Esta guía describe el procedimiento; no certifica su ejecución. El cierre vigente se registra en docs/CONTEXTO_PROYECTO.md y en el estado de la preparación.

La ampliación añade 11 tablas OCR y sus índices/disparadores en una transacción, sin cambiar el núcleo 9, TIFF 5, las tablas anteriores, códigos, IDs, cuentas o entregas. Antes de activar se cotejan todas las filas y columnas previas, DDL, archivos y componentes privados. El instalador ensaya cortes y rechaza cambios posteriores al respaldo.

Secuencia supervisada: respaldo nuevo del estado vigente y runtime OCR; restauración en copia privada; ampliación OCR y lectura de TIFF sobre copia; cotejo de conservación; sustitución de código por manifiesto; ampliación atómica en operación; activación ligada a ruta/versión/runtime; arranque HTTP/CSRF y cotejo final. Cada fase guarda un estado. No repetir una fase terminada ni restaurar un resguardo anterior sobre trabajo nuevo. Conservar la preparación, runtime y resguardos.

No se instalan paquetes ni se cambia Python. Tesseract aislado conserva su manifiesto fijado, respaldado por el procedimiento. La ausencia o alteración del motor deja disponible la codificación manual y presenta OCR no disponible. La activación de OCR no se copia automáticamente al restaurar un respaldo.

Inicio tras cierre verificado: INICIAR.bat, cuenta existente, puerto 8765. La base OCR se inicia vacía: no importa muestras, cuentas ni reglas ficticias, y no analiza documentos antiguos al arrancar. El operador pide análisis o asigna individualmente un código con Recordar. Toda sugerencia requiere cotejo y confirmación. Cero reglas Access equivalentes certificadas; revisión semántica y evaluación independiente siguen pendientes.

Si hay una interrupción, consultar plan.json y ejecucion.json de la preparación/resguardo. No quitar marcas pendientes ni ejecutar un instalador distinto. No volver a código anterior sin revisar compatibilidad y conservar trabajo posterior. Ante problemas del motor continuar manualmente; desactivar OCR requiere conservar su configuración y reiniciar de forma supervisada.
