# Actualización 0.8.11-dev: reportes CSV y etapas

Fuente 0.8.10-dev; sin migraciones 9/5/OCR1 ni cambio de Python, Django,
motor, modelos OCR o dependencias. Se conservan las reglas y su publicación,
memoria, caché, trabajos OCR, cuentas, expedientes, TIFF e historia.

Reportes CSV autenticados por filtros, columnas y orden, 14 predeterminadas y
etapas/fechas/cantidades adicionales. Ver REPORTES_CSV.md. Solo metadatos SQL.

Preparación privada reportes-actualizacion-0811-20261215. El usuario autorizó
instalar sin demo. Antes de desplegar se requiere pausa ACTUAL de aplicación,
consolas, demos, escáner, importaciones y escrituras; verificar puertos y bloqueo.
Un ejecutor independiente con respaldo nuevo, restauración, validación, install,
smoke de lectura con cola OCR retenida y cotejo completo. Nunca relanzar sin
consultar estado y procesos. No restaurar históricos sobre trabajo posterior.

El fallo histórico de smoke 0.8.10 se conserva. No se repite aquella instalación
ni se certifica una conservación que no quedó comprobada. El snapshot anterior
no tenía atajos faltantes; el registro antiguo no guardó diferencias posteriores
suficientes para atribuir una causa única. Esta actualización conserva y verifica
el estado vigente y añade diagnóstico privado por familias/tablas/archivos, sin
imprimir datos personales ni aceptar diferencias como una nueva línea base.

El smoke usa PRAGMA query_only para las consultas de negocio y la mesa técnica
de metadatos sin completar atajos. El uso normal de la mesa mantiene su conducta.
Cualquier diferencia no prevista detiene el cierre. No se publica ninguna regla
ni se sincroniza GitHub. Mantener .development, runtimes, paquetes y resguardos.
