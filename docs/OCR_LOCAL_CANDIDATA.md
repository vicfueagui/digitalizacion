> Actualización 0.8.8: el motor descrito conserva los límites del ensayo. La activación operativa se prepara mediante configuración ligada a versión/ruta y extensión OCR 1. Ver GUIA_OCR_APRENDIZAJE.md y DESPLIEGUE_OCR_V088.md. Los antecedentes siguientes describen el incremento 3.

# OCR local · incremento 3 de la candidata

Fecha: 2026-11-10. Base web 0.8.7-dev; **no es una actualización instalable ni está activada en operación**.

## Motor comprobado y procedencia

Tesseract v5.5.3.20260724 y Leptonica 1.87.0 ejecutados en Windows x64. Modelo español spa de tessdata_fast, commit 87416418657359cb625c412a48b6e1d6d41c29bd, SHA-256 6f2e04d02774a18f01bed44b1111f2cd7f3ba7ac9dc4373cd3f898a40ea6b464. Tesseract y el modelo se distribuyen bajo Apache-2.0; el binario incluye bibliotecas con sus propias licencias. Se conservaron los avisos del proveedor y del modelo; no se redistribuyeron binarios en GitHub.

Ruta local: .development/ocr-etapa2-20261109/runtime/tesseract-5.5.3. El runtime-manifest.json fija 57 archivos de motor/modelo. El instalador oficial descargado tiene SHA-256 bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4; tamaño 26,573,224 bytes, cotejados con la publicación GitHub. Se EXTRAJO su contenido (sin ejecutar el instalador) mediante 7-Zip 26.06 aislado. 7zr extrajo 7z.exe/7z.dll/licencia de la distribución oficial; 7z extrajo Tesseract. No hubo cambios de PATH, registro, Python ni paquetes del runtime diario. Descargas y huellas en descargas/fuentes.json y tessdata-fuentes.json de la preparación. El motor opera sin Internet.

Fuentes primarias consultadas: [publicación Tesseract](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.3), [opciones de línea de comandos](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html), [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast), [7-Zip](https://www.7-zip.org/download.html), [Windows Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects).

## Flujo y límites

El escritor existente Engine.call inicializa las cuatro tablas ocr_jobs, ocr_page_cache, ocr_job_pages y ocr_job_events SOLO al habilitar OCR explícitamente en una demo con marcador DEMO.json. La raíz diaria se rechaza. No se añadieron migraciones productivas ni cambió el esquema de operación 9/5. Si falta el motor, el servidor y la codificación manual continúan disponibles.

Un trabajador toma un documento a la vez. Un helper Python aislado decodifica una página y ejecuta Tesseract con español, OEM 1 y PSM 3/6/11 validado. Sin shell, entrada estándar ni servicios externos. Derivado gris de lado máximo 2,500 píxeles; salida TXT sin normalizar y palabras TSV con coordenadas, dimensiones de origen/derivado y confianza de reconocimiento. La confianza OCR no es probabilidad del código. Cada resultado conserva motor/modelo/transformación/parámetros.

Límites: TIFF 128 MiB; hasta 80 páginas, 20 millones de píxeles por página; 512 MiB de memoria del Job Object para helper + Tesseract, máximo dos procesos en él; 45 segundos por página (40 en el comando OCR), 180 por documento; 100 MiB de temporales por página, cuota residual 200 MiB; texto de página 100,000 caracteres, 20,000 palabras y resultado serializado máximo 2 MiB. Un worker y cola de 32 documentos; máximo 5,000 tareas en esta candidata. No se elevan límites automáticamente ante errores.

El proceso padre supervisa timeout/cancelación sin esperar al escritor durante la ejecución nativa. Cerrar el helper termina sus hijos mediante Job Object. Los derivados se retiran al terminar; residuos planos reconocidos con más de una hora se limpian al analizar otra página, dentro de la carpeta temporal comprobada, sin recursión ni junctions. Archivos inesperados se conservan y bloquean OCR para revisión. No hay tarea programada ni vigilancia externa.

La cola usa clave idempotente por usuario, archivo/versión/estado y configuración. Doble clic devuelve la misma tarea. Cancelación y reintento son explícitos, máximo tres intentos. Un reinicio bajo el bloqueo exclusivo recupera tareas interrumpidas y reutiliza páginas confirmadas. Un arranque con configuración distinta rechaza tareas antiguas. Cambiar código, versión, hash o estado activo invalida un análisis pendiente; nunca aplica un código.

Caché por hash de TIFF + versión + página + motor/modelo + idioma + PSM + transformación. Se comprueba el hash de la fuente también al reutilizar caché. Texto y coordenadas se conservan dentro de la base privada, con caducidad de siete días y cuota lógica de 128 MiB. La cuota mide payloads, no tamaño físico total de SQLite. Al agotarse informa error; no purga resultados vigentes ajenos. Reanalizar explícitamente una tarea cuyo caché caducó la pone de nuevo en cola. Una caché de sugerencias que incluya el catálogo completo y las reglas pertenece al incremento 4; todavía no existe.

## API y respaldo

API bajo expedientes/<work>/ocr/: acceso/estado GET, analizar y accion POST. Autenticación, permisos de codificación y CSRF existentes, ticket firmado por usuario/expediente, versión esperada, propiedad de la tarea y comprobación de archivo. Estado HTTP contiene progreso y códigos técnicos; no rutas ni texto OCR. Un administrador puede consultar/controlar tareas; otro digitalizador no. Los resultados privados serán usados por las sugerencias con aceptación humana en el incremento 4.

Las tablas nuevas viajan con el snapshot de negocio del respaldo web existente. Se ensayó create_web_backup → restore_web_backup a raíz NUEVA con documentos/cuenta y texto, caché/eventos OCR; integridad y relaciones aprobadas. La configuración local .web/ocr.json no se copia como activación: la copia restaurada conserva resultados y no arranca el worker por sí sola. Para habilitarlo en otra candidata hay que verificar motor/ubicación y configurar expresamente su demo. Nunca restaurar encima de operación ni mover datos reales a estas demos.

## Demostración y comprobaciones

Desde C:/Digitalizacion ejecutar .development\ocr-etapa2-20261109\PROBAR_OCR_ETAPA2.bat. Genera cuatro TIFF ficticios (cinco páginas), lee mediante Tesseract y prueba reglas INVENTADAS: dos encabezados distintos, conflicto título/cédula entre páginas y página vacía. Retira los TIFF temporales; no abre bases ni expedientes y no inicia servidor. Resultado observado: 4/4; originales intactos, abstenciones CONFLICTO_MULTIPAGINA y SIN_TEXTO. Una ejecución midió 1,935 y 1,167 ms para documentos de una página, 2,307 ms para el de dos y 1,045 ms para blanco; no son percentiles ni métricas de producción.

Runner probar_incremento3.py: 74/74 en Python 3.14.8 (41 anteriores, 19 de cola y 14 de runtime), 60/60 en Python 3.8.10 (sin ejecutar el helper Pillow moderno). Incluye límite nativo de memoria realmente aplicado, TIFF corrupto, tamaño excesivo, hash/ruta incorrectos, motor ausente, cancelación, timeout, copia SQLite y limpieza prudente. HTTP/worker/respaldo: ver api3-04/resultado.json y OCR_ETAPA2_ESTADO.md para el cierre final. El intento api3-03 falló al añadir la prueba de codificación manual: el arnés omitía el motivo exigido por el servicio existente. Se corrigió el formulario de prueba, conservando la exigencia y el intento fallido. Los controles Python de aislamiento no observan todas las llamadas nativas.

## Pendiente

Incremento 4: controles en la estación, aceptación humana mediante CodingService, auditoría/invalidación, selección y sesión en navegador. Incremento 5: administración de reglas, equivalencias de Access que sí se puedan validar, simulador, métricas y piloto privado aprobado. No hay reglas Access publicadas, precisión real medida, autoaplicación ni interfaz web de sugerencias todavía.

El usuario confirmó que solo dispone de los ACCDB, sin VBA separado. No se le exige conseguir otro archivo para continuar. Las tablas recuperadas permiten proponer reglas revisables; no prueban cómo las ejecutaba Access. Los módulos no recuperados se mantienen PENDIENTE_EXTRACCION y no se simula su equivalencia.
