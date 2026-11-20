# Digitalización web 0.8.8

Respaldo de código y documentación revisada de la versión **0.8.8-dev**. Incluye la estación TIFF, integraciones, revisión y entregas, filtros de navegación y el asistente OCR con memoria de decisiones confirmadas.

**Esta rama contiene fuentes; no es un respaldo de expedientes ni un instalador listo para sustituir una oficina existente.** No incluye cuentas, configuración privada, bases, TIFF, Access, entornos Python ni binarios de Tesseract. La aplicación diaria ya instalada se abre con INICIAR.bat y la cuenta existente; no requiere descargar este repositorio.

## Guías

- [Estado, arquitectura, pruebas y pendientes](CONTEXTO_CHATGPT.md).
- [Estación de codificación TIFF](docs/GUIA_ESTACION_TIFF_V082.md).
- [Asistente OCR y Recordar](docs/GUIA_OCR_APRENDIZAJE.md).
- [Despliegue supervisado OCR](docs/DESPLIEGUE_OCR_V088.md).
- [Evaluación independiente pendiente](docs/OCR_PILOTO_Y_EVALUACION.md).

La documentación congelada de las candidatas conserva antecedentes de desarrollo. El estado público vigente es 0.8.8 instalada y verificada, núcleo 9 / TIFF 5 / OCR 1. No hay reglas Access equivalentes certificadas ni autoaplicación de códigos.

## Desarrollo y recuperación

Servidor: Python 3.14.8 y dependencias fijadas en requirements-modern.txt. El negocio compartido conserva compatibilidad 3.8.10. Trabajar en una carpeta separada con datos ficticios; revisar el destino antes de ejecutar un comando. No abrir datos reales con scripts de demo ni retirar marcas de actualización. Un entorno nuevo requiere preparación, runtime y activación propios.

Antes de migrar o recuperar una oficina: cierre coordinado, respaldo privado nuevo, restauración y validación sobre copia, comprobación de compatibilidad, instalación supervisada y cotejo final. No restaurar sobre trabajo posterior. El repositorio no reemplaza estos pasos.

MANIFIESTO_RESPALDO.json identifica las fuentes elegidas. Los 181 archivos procedentes del paquete instalado conservan sus bytes; se omitieron tres informes internos de Access. La documentación pública de continuidad se redactó aparte sin modificar el código operativo. Las pruebas históricas del respaldo anterior se conservan como fuentes de referencia; no se afirma que todas hayan sido reejecutadas contra esta copia.

Los recursos web de terceros incluyen sus licencias originales. Los binarios/modelos OCR permanecen en el runtime privado, con procedencia y licencias documentadas; no se redistribuyen aquí.

Para compartir contexto, preparar el intérprete local indicado por EXPORTAR_CONTEXTO.bat y ejecutar ese comando. Genera un adjunto manual y reporta omisiones; no sincroniza automáticamente con ChatGPT ni GitHub.
