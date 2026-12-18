# Actualización web 0.8.9-dev

Actualización de código de 0.8.8-dev, núcleo 9 / TIFF 5 / OCR 1, sin migraciones ni sustitución de Python o Tesseract. Conserva tablas, filas, TIFF, cuentas, trabajos OCR, memoria, borradores y estado de publicación.

Mejora los motivos de abstención, el diagnóstico local del motor, los conteos de páginas y la evidencia/revisiones de reglas. Rechaza resultados de otra configuración y respuestas obsoletas. Explica la lectura parcial y conserva el flujo manual y SUGGEST_ONLY con confirmación humana. Publicar reglas continúa siendo una acción separada de Administración: actualizar código no activa borradores.

El procedimiento supervisado preparado fuera de la instalación verifica paquete y fuente, crea un resguardo nuevo, restaura y valida una copia, sustituye solo archivos enumerados, actualiza las dos activaciones y comprueba el servicio/estáticos. La configuración OCR conserva runtime, idioma, PSM, enabled y auto_apply; solo cambian versión y huella del paquete. La comprobación técnica retiene temporalmente la cola y el aprendizaje OCR para cotejar todos sus registros sin reanudarlos. El inicio normal conserva su comportamiento de recuperación y análisis.

Instalar exige autorización y pausa vigente de aplicación, consolas, escáner e importaciones. No ejecutar el actualizador de escritorio ni reutilizar resguardos históricos sobre trabajo posterior. Consultar el plan y estado de ejecución antes de reanudar. Una interrupción deja la marca pendiente y permite continuar el mismo procedimiento solo si código/datos/configuración corresponden al plan; cambios posteriores detienen el proceso para conservarlos.

El paquete no incluye demos, pruebas, casos/reglas inventados, credenciales, bases, TIFF, configuración privada ni informes derivados de Access. El procedimiento no elimina fuentes opcionales preexistentes que queden fuera del nuevo manifiesto. No hay descarga de modelos, publicación de reglas ni sincronización con GitHub.
