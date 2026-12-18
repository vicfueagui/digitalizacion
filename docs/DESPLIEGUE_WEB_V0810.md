# Despliegue web 0.8.10-dev

Actualización compatible sobre 0.8.9-dev, sin migración: núcleo 9 / TIFF 5 / OCR 1.
OCR exclusivamente de la primera página física de cada archivo, incluidos lotes,
reintentos y Recordar; visor, giro manual, entrega y exportación conservan todas las páginas.
OSD separado PSM 0, reconocimiento spa con configuración vigente, giros de cuartos
de vuelta sobre copia temporal. Baja evidencia, fallo o ausencia de OSD conserva
la orientación del lector. No altera TIFF ni elige giros por códigos o caracteres.

El historial OCR, caché, ejemplos, reglas, cuentas y documentos se conservan.
La nueva identidad excluye evidencia anterior incompatible, sin reprocesamiento masivo;
los trabajos pendientes incompatibles requieren un análisis nuevo por el usuario.
No se publican reglas ni se autoaplican códigos. SUGGEST_ONLY y confirmación humana.

Runtime nuevo aislado: .development/ocr-primera-pagina-20261124/runtime/tesseract-5.5.3-osd.
Motor, DLL y spa idénticos al runtime anterior. Únicamente se agregan osd.traineddata
y su licencia, tessdata_fast oficial commit 87416418657359cb625c412a48b6e1d6d41c29bd.
Manifiesto SHA-256 3d15241a7ab5512dd088c12431d142b651b534954a2d8619eb6af62e4977d423.
El runtime anterior se conserva y ambos se respaldan y cotejan.

Procedimiento privado: .development/ocr-actualizacion-0810-20261125. Antes de instalar,
pausa actual confirmada, puertos cerrados y bloqueo exclusivo; respaldo nuevo íntegro,
restauración y validación de copia. Una sola ejecución independiente: prepare,
validate, install, smoke en mantenimiento OCR y cotejo. Consultar ejecucion.json
antes de cualquier reanudación; no repetir instalación ni restaurar sobre trabajo nuevo.
La comprobación retiene la cola para preservar todos sus estados. El inicio normal
vuelve a utilizar las guardas de compatibilidad de la candidata revisada.

INICIAR.bat y la misma cuenta, puerto 8765, después del cierre verificado.
No cambiar Python ni dependencias; ACTUALIZAR.bat no ejecuta este procedimiento.
Las pruebas históricas manuales con expectativas antiguas mantienen fallos ya
reproducidos en 0.8.9; no se certifica exactitud real ni una jornada humana.
