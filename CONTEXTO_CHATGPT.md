# Estado público de Digitalización 0.8.11

Respaldo de fuentes preparado el 18 de diciembre de 2026. La instalación local 0.8.11-dev terminó verificada el 15 de diciembre: respaldo nuevo, restauración y validación de copia, instalación, prueba de arranque y cotejo final aprobados. Código y runtime coincidentes, datos y cuenta preservados. No hay instalación pendiente ni deben repetirse ejecutores históricos.

Python web 3.14.8 x64, Django 5.2.17; esquemas núcleo 9 / TIFF 5 / OCR 1 sin migraciones en esta actualización. Dependencias fijadas en requirements-modern.txt; código compartido compatible con sintaxis 3.8. No se redistribuyen el entorno ni los binarios/modelos OCR.

Reportes CSV autenticados: filtros de Expedientes, sistema, legajo y fechas inclusivas; todas las coincidencias, selección y orden de 131 columnas, 14 predeterminadas, etapas/fechas/visitas/intervalos y cantidades de conteo, escaneo, codificación, revisión, incidencias y entregas. Fechas no acreditadas y duraciones desconocidas quedan vacías. No se inventan volúmenes históricos ni se suman entregas al inventario activo. UTF-8/BOM, punto y coma y protección contra fórmulas.

OCR limitado a la primera página física, independiente del visor. La orientación usa evidencia OSD cuando está disponible y es suficiente; un fallo conserva la imagen del lector y la opción de codificación manual. Memoria y reglas requieren procedencia compatible; aceptar códigos siempre requiere intervención humana. No hay exactitud real de OCR medida ni equivalencia Access certificada. No se publican reglas operativas al respaldar código.

Pruebas previas de la preparación 0.8.11: 27 de dominio, 23 HTTP, 14 DOM, seis de regresión dirigida y 32 de instalación ficticia, aprobadas con solapamientos. Prueba real de arranque: HTTP 200, anónimo protegido, CSRF 403, DEBUG desactivado, recursos por huella y reporte de 162 filas; consultas de negocio de solo lectura y cola OCR retenida durante esa comprobación, sin alterar datos o cuentas. El inicio normal conserva la cola habitual. La revisión de demo fue dispensada por el usuario y no se certifica renderizado visual.

El fallo histórico de comprobación 0.8.10 se conserva como antecedente, sin repetirlo ni atribuir una causa única. El cierre vigente verifica el estado actual mediante la nueva ejecución 0.8.11; no certifica retroactivamente aquel intento ni restaura datos antiguos sobre trabajo posterior.

Esta copia pública omite datos, cuentas, configuración, documentos personales, evidencias privadas, fuentes Access y sus informes, reglas/ejemplos operativos, prompts y runtimes. El historial de ramas anteriores se conserva, sin certificar todo su contenido. El usuario autorizó expresamente este respaldo en GitHub; no hay publicación ni sincronización futuras automáticas.

Consultar README.md y docs/RESPALDO_GITHUB_0811.md para alcance, comprobación y recuperación. La operación existente puede seguir usando INICIAR.bat y su misma cuenta. Este respaldo no modifica la aplicación ni sus datos.


Comprobación de este respaldo, 18 de diciembre de 2026: 56/56 pruebas Python y 14/14 comprobaciones DOM ejecutadas desde la copia preparada, con datos temporales y guarda de acceso a bases/imágenes. Sintaxis de 166 fuentes Python comprobada. No se reejecutó toda la suite histórica ni se certifica renderizado visual.
