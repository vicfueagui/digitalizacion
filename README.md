# Digitalización web 0.8.11

Respaldo de las fuentes de **0.8.11-dev**, preparado el 18 de diciembre de 2026. Incluye código de negocio y web, recursos y licencias, perfiles de dependencias, pruebas ficticias, herramientas y documentación pública revisada. Los 180 archivos de la versión instalada se conservan sin cambios.

El sistema gestiona recepción, folios, expedientes e integraciones, conteo físico, TIFF, codificación, revisión, incidencias y entregas. **Reportes CSV** permite filtrar todas las coincidencias y elegir, buscar y ordenar 131 columnas, con 14 predeterminadas y fechas, etapas y cantidades adicionales. El OCR examina la primera página física y requiere confirmación humana; no autoaplica códigos.

## Guías

- [Estado y pruebas comprobadas](CONTEXTO_CHATGPT.md).
- [Reportes CSV y significado de las columnas](docs/REPORTES_CSV.md).
- [Estación TIFF](docs/GUIA_ESTACION_TIFF_V082.md).
- [OCR y Recordar](docs/GUIA_OCR_APRENDIZAJE.md).
- [Alcance del respaldo y recuperación](docs/RESPALDO_GITHUB_0811.md).
- [Cierre de la actualización de reportes](docs/ACTUALIZACION_REPORTES_V0811.md).

## Alcance

La instalación local 0.8.11 se verificó el 15 de diciembre de 2026, núcleo 9 / TIFF 5 / OCR 1. Esta publicación conserva fuentes: no contiene expedientes, bases, TIFF, Access, reglas o ejemplos operativos, cuentas, contraseñas, configuración local, respaldos privados ni entornos Python/binarios/modelos OCR. Los documentos de continuidad públicos son resúmenes; las evidencias operativas completas permanecen privadas. Las guías históricas conservadas describen su versión y no sustituyen este estado.

Una clonación no activa automáticamente una oficina. No copiar estos archivos encima de una instalación en uso. La aplicación diaria ya instalada sigue usando INICIAR.bat y la cuenta existente. Una recuperación requiere también el respaldo privado de datos, configuración y runtime, un entorno compatible y una activación supervisada.

## Desarrollo y comprobación

Usar una carpeta separada y datos ficticios. El perfil web comprobado es Python 3.14.8 x64 con requirements-modern.txt; el perfil de negocio legado conserva sintaxis 3.8. Los recursos web se sirven localmente y sus licencias están en webapp/static/vendor. No se actualizan dependencias mediante este respaldo.

Con un entorno de desarrollo preparado y sus dependencias instaladas:

```text
python -B tools/probar_respaldo_0811.py --resultado resultado-nuevo.json
node tests/test_reports_panel.cjs
```

El primer comando ejecuta pruebas de reportes, exportador, contrato OCR y flujo manual con bases e imágenes temporales. No necesita Tesseract para el contrato simulado. El segundo comprueba el comportamiento DOM del selector de columnas; no certifica renderizado visual. Los demás tests históricos se conservan como fuentes y no se declara que toda la suite antigua haya sido reejecutada o aprobada.

MANIFIESTO_RESPALDO.json enumera tamaños y huellas de los archivos publicados; ORIGEN_INSTALADO_0811.json permite cotejar los 180 archivos exactos. La rama fechada conserva main y los respaldos anteriores, sin vigilancia ni sincronización automática.


Comprobación de este respaldo, 18 de diciembre de 2026: 56/56 pruebas Python y 14/14 comprobaciones DOM ejecutadas desde la copia preparada, con datos temporales y guarda de acceso a bases/imágenes. Sintaxis de 166 fuentes Python comprobada. No se reejecutó toda la suite histórica ni se certifica renderizado visual.
