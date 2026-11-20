# Digitalización · contexto público 0.8.8

Actualizado: 2026-11-20, America/Mexico_City. Este documento resume el proyecto sin datos de expedientes ni evidencias privadas.

## Estado verificado

Web **0.8.8-dev** instalada en el equipo operativo y comprobada: núcleo 9 / TIFF 5, extensión OCR 1 de 11 tablas. El cierre técnico terminó el 17 de noviembre; el 19 se cotejaron nuevamente los 184 archivos del paquete instalado y los 57 del motor OCR, sin diferencias. Se conserva la etiqueta dev del paquete aceptado. El respaldo de GitHub contiene fuentes y documentación revisada; no es una copia de los datos ni un paquete instalable sobre una oficina existente.

## Propósito y arquitectura

Recepción, expedientes, integraciones, conteo físico, TIFF, codificación, revisión y entregas completas versionadas. Hoja física, archivo digital, página y entrega son unidades diferentes. Integrar documentación mantiene su procedencia y recalcula los totales; Organizar / entregar conserva las entregas anteriores.

Python y SQLite con un escritor de negocio; Django para acceso, permisos y CSRF; Waitress y WhiteNoise para el servidor local. Recursos Bootstrap, HTMX y Chart.js locales. Versiones conservadas en la instalación: Python 3.14.8, Django 5.2.17 LTS, Pillow 12.3.0, Waitress 3.0.2 y WhiteNoise 6.12.0. Negocio compartido compatible con Python 3.8.10. Tesseract 5.5.3.20260724 con español, aislado y fijado por manifiesto; sus binarios no se incluyen en GitHub.

## Cambios recientes

Asistente OCR local con cola, caché, cancelación y reintento; sugerencias con evidencia y aceptación humana. Recordar conserva decisiones individuales para sugerir códigos a documentos similares; corregir retira ejemplos anteriores y los conflictos provocan abstención. Las decisiones por lote no enseñan. Nunca aplica códigos automáticamente ni sustituye confirmaciones físicas, revisión administrativa o entrega.

Administración de ejemplos y reglas declarativas: borrador, pruebas, aprobación, publicación local y retiro con auditoría. Sin ejecutar macros, SQL ni expresiones libres. Indicadores con denominadores; no equivalen a precisión real. Navegación con filtros por recorrido, avisos de sesión vencida, casillas visibles, motivos editables y exportación elegida por el operador a la estructura de identidad/FEDERAL/PERSONALES.

## Verificaciones realizadas

Preparación de 0.8.8: activación/migración 20/20 en cada Python, ensayo de instalación 8/8 y uso operativo ficticio 48/48. Candidata OCR previa: 113/113 moderno, 96/96 compartidas, HTTP/aprendizaje 46, regresión de cola/caché/reinicio 37 y Edge 13 sin excepciones JavaScript. Los conjuntos se solapan; no sumarlos como cobertura independiente. Se conservan localmente los intentos fallidos y sus correcciones.

Instalación real: respaldo nuevo, copia restaurada y validada antes de ampliar operación, conservación de datos/cuentas/documentos, HTTP 200, acceso anónimo redirigido, CSRF 403, OCR disponible y consultas sin cambios de negocio o cuentas. Las cifras operativas, rutas privadas e informes detallados quedan fuera del repositorio público. No se certifica una jornada humana ni exactitud del reconocimiento.

## Pendientes y límites

Evaluación privada independiente por persona/expediente y revisión semántica de reglas Access: **0 equivalencias certificadas**. No se exige VBA separado. No convertir aceptación de sugerencias en verdad de referencia. Mantener confirmación humana y medir errores reales antes de ampliar el alcance. La copia restaurada no activa OCR automáticamente en otra ruta.

## Operación y recuperación

En la instalación ya validada, INICIAR.bat abre el puerto 8765 con la cuenta existente. Una descarga de GitHub no contiene cuentas, configuración, runtime ni bases y no debe copiarse encima de operación. La recuperación necesita el respaldo privado, código/esquema compatibles y runtime validado; preservar siempre el trabajo posterior. Las guías de candidata son antecedentes de preparación: el estado vigente es el de este documento.

## Alcance del respaldo

Rama prevista para esta copia: respaldo/digitalizacion-web-0.8.8-hp-20261120 en vicfueagui/digitalizacion. Main y ramas históricas se conservan. El manifiesto público enumera las fuentes elegidas y sus huellas; el manifiesto del paquete instalado es distinto. Se omiten SQLite, TIFF, expedientes, Access y sus derivados, cuentas, credenciales, respaldos, entornos, registros y documentos privados. Los ejemplos incluidos en código/pruebas son ficticios.

EXPORTAR_CONTEXTO.bat genera un adjunto de texto revisado mediante lista explícita. El exportador no conecta ni sincroniza ChatGPT o GitHub con la carpeta local. No hay push automático, vigilancia continua ni tareas programadas.
