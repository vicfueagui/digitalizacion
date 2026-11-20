## Volver a Expedientes conservando filtros · web 0.8.7

Al abrir un expediente desde una búsqueda, usa **Volver a Expedientes y filtros** para recuperar esa misma búsqueda, su orden y página. El origen se conserva al pasar por Conteo, Codificación, formularios y entregas, también al guardar o cancelar. Cada enlace lleva su propio origen; dos pestañas con búsquedas distintas conservan sus respectivos filtros.

En la parte superior del expediente hay un solo botón de regreso. Si llegaste directamente, muestra **Volver a Expedientes** y abre la lista general. El acceso **Expedientes** del menú lateral abre siempre la lista general; **Limpiar** elimina los filtros expresamente. Atrás y Adelante del navegador recuperan la pantalla completa sin guardar expedientes en la caché de HTMX.

## Requisitos, incidencias y formularios · web 0.8.6

En el expediente abre **Requisitos y pendientes**. Cada fila indica lo registrado y ofrece el acceso al paso que falta; un estado de correcciones no oculta la confirmación del escaneo. Los permisos de cada cuenta siguen vigentes.

1. Confirma el conteo, importa los TIFF y coteja las hojas físicas con las imágenes. Abre **Confirmar escaneo**, lee el motivo y marca la casilla solo cuando esté completo. Tener archivos codificados no confirma por sí solo el escaneo.
2. Si hay una incidencia abierta, corrige primero el problema. Usa **Resolver esta incidencia**, completa la solución y cómo la comprobaste, y marca su confirmación. Se conserva el problema original y el historial. Confirmar el escaneo no cierra incidencias ni reescaneos.
3. Completa la codificación y valida. **Organizar / entregar** prepara el expediente completo actualizado. Si sus documentos, conteos y datos no cambiaron, reutiliza la misma entrega y lo informa; si cambiaron, crea otra y conserva las anteriores. Organizar no resuelve pendientes ni aprueba.
4. En la última entrega usa **Revisar**, coteja el manifiesto y documentos, registra y atiende observaciones si corresponde, y usa **Terminar revisión**. Después el perfil autorizado pulsa **Aprobar**. Los formularios explican los requisitos faltantes con enlaces antes de permitir el envío. Las entregas históricas siguen disponibles para consulta y exportación.

Las casillas tienen tamaño visible y un área de texto que también se puede pulsar. Con teclado: Tab para llegar y barra espaciadora para marcar. Ninguna confirmación humana viene marcada. Los motivos tienen una sugerencia editable; cuando describen un problema o solución, hay que completar la plantilla con hechos reales. Un texto sugerido no sustituye el cotejo.

Las incidencias, observaciones de revisión y solicitudes de reescaneo son registros distintos. Atiende el registro concreto indicado en pendientes; no repitas Organizar para intentar cerrarlos. Si la cuenta no tiene permiso, solicita apoyo al perfil señalado por el sistema.

# Expedientes, estación TIFF y exportación · 0.8.5

Esta guía describe la actualización 0.8.5-dev preparada sobre la web 0.8.4. La aplicación diaria conserva 0.8.4-dev hasta activar el paquete validado durante una pausa actual; el estado instalado vigente se documenta al inicio del contexto del proyecto. No copies archivos sobre la instalación ni abras una candidata sobre datos originales.

## Abrir y orientarse

En operación usa **C:\Digitalizacion\INICIAR.bat**, puerto 8765 y tu cuenta existente. Para terminar el servicio, cierra su consola con Ctrl+C. Las demostraciones tienen oficina y cuenta ficticias propias; no uses sus credenciales en operación ni cargues documentos reales en ellas.

## Cuando la sesión vence o la imagen tarda

La sesión tiene un plazo configurado de una hora; consultar imágenes no garantiza que se renueve. Si tras una pausa la estación deja de responder, vuelve a iniciar sesión y abre el expediente. No es necesario reinstalar ni restaurar una base antigua. En la corrección 0.8.4, una respuesta de sesión vencida muestra **Revisa tu acceso** y **Volver a iniciar sesión**. No se repite automáticamente una codificación ni otra escritura. Los ajustes sin guardar se perderán al salir: tendrás que prepararlos de nuevo. Si una operación quedó sin respuesta, revisa su historial antes de repetirla.

Al elegir un TIFF aparece **Cargando la página seleccionada…**. Espera a ver la imagen antes de codificar. El visor no conserva la imagen anterior bajo el nombre del nuevo archivo. Si falla una consulta o tarda demasiado, **Reintentar vista** vuelve a consultar la imagen; no vuelve a codificar. Ante una sesión vencida se ofrece el acceso, no un reintento de la operación.

**Ctrl + Shift + número** mantiene el grupo HL: pulsa todos los dígitos y suelta Ctrl para aplicar. Durante la carga el atajo se descarta con un aviso; no queda en espera para aplicarse después a otro documento. Mantener pulsado un dígito no lo añade varias veces. También puedes usar **Secuencia numérica**, elegir HL, escribir el número y pulsar Enter.

En Expedientes, filtra por nombre/CURP, folio, responsable y estado. El resumen y la tabla corresponden al mismo ámbito de ciclos principales. Una CURP con varios legajos ocupa varias filas. Las hojas físicas, los TIFF activos y las páginas digitales tienen columnas distintas. Los conteos pendientes no se convierten en cero confirmado. Una incidencia sin resolver sigue siendo una incidencia aunque sus TIFF hayan cambiado.

Abre el expediente y pulsa **Estación de codificación**, o utiliza **Codificar** desde la tabla o la mesa TIFF. El catálogo permanece a la derecha, la imagen al centro y los archivos a la izquierda. La navegación general se oculta dentro de la estación; Menú permite recuperarla. Volver al expediente conserva el acceso a los filtros de origen cuando se llegó desde la tabla.

Arrastra los separadores o enfócalos con Tab y usa las flechas. Restablecer distribución recupera los tres paneles. Puedes ocultar voluntariamente cada lateral y usar pantalla completa. La distribución y la vista se guardan en tu cuenta. En una ventana demasiado estrecha se avisa que hay desplazamiento horizontal; el catálogo no desaparece silenciosamente.

## Archivos e importación

Las cuatro vistas comparten documento activo, selección, búsqueda y orden:

- **Iconos:** símbolo TIFF y estado; no descarga las imágenes del lote.
- **Lista:** nombres compactos; pasa el puntero o enfoca el botón para consultar el nombre completo.
- **Detalles:** columnas de nombre, código/estado, páginas, tamaño, fecha fuente e importación/creación. Las cabeceras permiten ordenar; el panel tiene desplazamiento horizontal propio.
- **Miniaturas:** primera página, nombre y páginas, con tamaño ajustable. Se solicitan de forma diferida; la caché del servidor se limita a 64 entradas y 16 MiB. Se ajustan al tamaño visible y la escala de pantalla; las vistas no crean TIFF nuevos.

Importar TIFF admite varios archivos. Importar carpeta utiliza el selector de carpetas del navegador y toma **solo los TIFF directamente dentro de ella**. Las subcarpetas y otras extensiones se indican como omitidas. La selección inicial muestra nombres, cantidad, tamaño y destino. Después, el servidor comprueba el contenido de todas las páginas, límites y duplicados; una extensión .tif no basta.

Confirma únicamente después de revisar el lote. Cancelar no añade documentos al expediente. El límite existente es 100 archivos y 200 MB por lote, con páginas de hasta 36 millones de píxeles en modos admitidos. Los contenidos idénticos ya activos en la misma integración se omiten conservando sus identidades. Un retirado permite elegir explícitamente el registro y versión que quieres recuperar. Otra integración o legajo conserva su propia identidad. Las importaciones pueden terminar parcialmente: el resultado indica completados y pendientes; no repitas ciegamente una solicitud interrumpida.

Los nombres válidos se conservan con su extensión. Si comienzan con un código del catálogo activo, ingresan codificados; los demás quedan pendientes. Ante un nombre ocupado por otro contenido, escribe un nombre alternativo y vuelve a revisar: no se sobrescribe ni se añade un sufijo silenciosamente. La procedencia conserva el nombre original aunque elijas otro. Si el archivo coincide con un original que ya tiene una edición, no se sustituye automáticamente la versión actual.

El navegador envía bytes, no rutas del servidor. La fecha de modificación comunicada por el navegador se identifica como **fecha del archivo fuente**, no como prueba de cuándo se escaneó. La fecha de creación original de Windows no está disponible. Un derivado se identifica como tal y no recibe una fecha fuente inventada.

## Selección y codificación

El documento activo es el que ves en el centro. Las casillas, Ctrl+clic y Shift+clic forman una selección independiente. Visibles selecciona el resultado filtrado; Limpiar selección deja de seleccionar. Si un filtro oculta parte de la selección, el contador lo indica y una operación pide elegir expresamente trabajar solo con los visibles; Cancelar permite revisar el alcance.

**El clic en un código aplica al TIFF activo.** Para codificar varios, marca Aplicar a selección, elige el código y revisa los destinatarios antes de confirmar. El servicio reserva nombres sin sobrescribir. Los completados se retiran de la selección para evitar repetir el lote. Avanzar al pendiente usa el orden anterior al renombrado, y busca el siguiente TIFF activo sin código.

Busca por código, título o descripción y filtra DP/FP/HL. Cada fila muestra código, título y atajo; el botón de información despliega título y descripción completos, también con teclado. Todos y Favoritos utilizan el mismo diseño compacto. La CURP se muestra completa y puede seleccionarse para copiar. Las estrellas y Todos/Favoritos pertenecen a tu cuenta; no cambian el catálogo global. Los favoritos mantienen el orden en que se añadieron. El respaldo web incluye estas preferencias junto con las cuentas.

Los números que aparecen en cada fila se pueden usar con **Secuencia numérica**: pulsa ese botón (o F6 cuando el navegador lo entregue a la página), selecciona DP/FP o HL, escribe todos los dígitos y pulsa Enter. Por ejemplo, DP-15 usa 15 en DP/FP; FP-20 usa 120; HL-100 usa 100 en HL. No hace falta escribir DP-15 ni otro código completo. Un número desconocido o de más de tres dígitos no asigna un prefijo.

Los atajos heredados Ctrl/Ctrl+Shift y dígitos se conservan si el navegador los entrega; la acción espera a soltar Ctrl. Edge puede reservar combinaciones para pestañas y controles. El botón de secuencia evita depender de esas combinaciones. No hay captura global del teclado. Los campos de búsqueda, motivos y otros formularios mantienen sus teclas normales.

F7/F8 cambia de TIFF; RePág/AvPág de página; +/− amplía/reduce; F ajusta; Ctrl+S guarda ajustes; Ctrl+Z deshace un ajuste; F2 renombra; Ctrl+O importa; Ctrl+A selecciona visibles; Supr prepara retiro con motivo.

## Revisar y editar

La cabecera muestra la identidad, folio, legajo, ciclo e integración. La imagen indica **Actual, Ajustes sin guardar, Original o Revisión**. Original y revisiones son evidencias de consulta; vuelve a Actual para editar.

Usa Ajustar, Ancho o 100%, rueda para zoom, Shift+rueda para desplazar y arrastre para recorrer la imagen. Los giros de 90° y 180° se añaden a los ajustes pendientes. Grados admite valores con signo entre −180 y 180. El giro fino interpola píxeles y puede convertir una página binaria a gris; revisa el resultado.

Recortar permite arrastrar un rectángulo. La vista previa reducida muestra el resultado propuesto; confirmar lo añade a los ajustes pendientes. Cancelar conserva la imagen anterior. Deshacer elimina el último ajuste pendiente; Descartar elimina todos; Sin ajustes permite comparar con la versión guardada. **Guardar ajustes** procesa el TIFF fuente completo con la operación aplicada solo a la página elegida y conserva el contenido anterior. Si el resultado no cambia los píxeles ni los metadatos relevantes, no crea otra versión.

Cambiar de documento, página, código o enlace interno con ajustes pendientes ofrece Guardar / Descartar / Cancelar. Al cerrar o recargar la pestaña, el navegador solo permite su aviso genérico de cambios pendientes: cancela el cierre y usa Guardar o Descartar dentro de la estación. No puede ofrecerse un diálogo personalizado después de cerrar la pestaña.

Los originales conservan sus bytes. El servicio verifica las páginas no editadas, DPI y píxeles; guarda con compresión Deflate sin pérdida. La rotación fina y el recorte sí alteran la página elegida. Se conservan las etiquetas descriptivas y perfil ICC admitidos, **no se promete conservar todas las etiquetas privadas del escáner**. Las vistas reducidas nunca son la fuente de la escritura.

Revisiones permite consultar una versión y restaurarla creando otra revisión. Reescaneo mantiene separados número de página digital y referencia física: no deduzcas uno del otro. Retirar y Recuperar requieren motivo y conservan evidencia; no borran el original.

## Dividir, extraer y unir

Estas funciones actúan sobre versiones actuales de TIFF activos de **la misma integración actual, ciclo y legajo**. Las integraciones anteriores se consultan; no se mezclan con otra recepción para derivar páginas. Los diálogos muestran fuentes, orden, salidas previstas y efecto sobre las páginas activas.

**Dividir** ofrece una página por archivo, antes/después de la página actual, puntos de corte, grupos de N y rangos completos. Los puntos indican cortes después de esas páginas. En rangos completos usa, por ejemplo, `1-3;4-6;7-10`. Cada página debe aparecer exactamente una vez; un hueco o solapamiento se rechaza. La opción recomendada sustituye la fuente mediante retiro trazable después de verificar todos los resultados.

**Extraer** permite página actual, lista no consecutiva o rangos, como `1,3,5-7`. Elige un TIFF multipágina o uno por página. Copiar conserva la fuente activa y **aumenta** las páginas del inventario. Mover conserva el total: se retira la fuente y se crean resultados más un remanente con identidad nueva, si quedan páginas. La procedencia conserva la relación con la fuente; no se fabrica un TIFF vacío.

**Unir** requiere al menos dos seleccionados. Las flechas del diálogo cambian el orden de los archivos. Cada fuente también permite escribir su orden de páginas, por ejemplo `3,1-2`; debe incluir todas sus páginas una sola vez. La vista previa enumera el orden exacto. Confirma el TIFF multipágina previsto y decide conservar las fuentes activas o sustituirlas mediante retiro trazable. Para tomar solo algunas páginas, prepara antes una extracción.

Los derivados quedan **pendientes de codificación** por defecto. Conservar código exige selección explícita y que todas las fuentes compartan un mismo código activo. Una unión de códigos distintos nunca hereda silenciosamente el primero. Las identidades nuevas registran por página el ID y versión fuente, número de página y operación; consulta esa procedencia desde Revisiones. El límite por operación es de 500 fuentes y 2000 páginas.

Se prepara y verifica cada salida antes de activar las altas y los retiros en una única transacción de metadatos. La base y el disco no forman una transacción única. Si se interrumpe antes de confirmar, las fuentes siguen activas y el trabajo bloquea nuevas escrituras hasta **Recuperar operación**. La preparación fallida se conserva fuera del inventario; no se elimina automáticamente. Si el commit terminó, la recuperación no lo deshace ni duplica los resultados. Tras una respuesta incierta, revisa el historial antes de formular otra operación.

Estas operaciones invalidan el inventario/validación vigente. Las entregas históricas permanecen intactas, las incidencias y reescaneos siguen pendientes y **el conteo físico no cambia**. Organizar / entregar genera después otra entrega completa actualizada; todavía requiere revisión y aprobación. Los derivados se excluyen de Ingresos TIFF para no presentarlos como nuevos escaneos/importaciones.

## Exportar una entrega a una carpeta de tu elección

En Expedientes → Entregas completas y revisión, pulsa **Exportar copia** en la fila de la entrega que necesitas. La pantalla muestra su número, CURP, estado y cuántos TIFF hay en cada categoría. Exportar una entrega anterior conserva esa versión exacta; no incorpora cambios posteriores del expediente ni equivale a aprobarla.

1. Pulsa **Elegir carpeta y exportar** en Edge o Chrome. Elige una carpeta de destino o una memoria USB y permite al navegador guardar allí. Puedes cancelar el selector sin generar una copia.
2. El sistema verifica la entrega y crea dentro del destino una carpeta llamada exactamente como la **CURP**. Dentro coloca **HL-* en FEDERAL** y **DP-*/FP-* en PERSONALES**, conservando los nombres y las páginas de la entrega. Solo crea las categorías que contienen archivos. También guarda manifest.json para comprobar la entrega sin la base de datos.
3. Espera **Exportación completa y verificada**. Se comparan los bloques recibidos y los archivos leídos nuevamente desde el destino, con memoria acotada. Mantén esta página abierta hasta terminar.
4. Si ya existe esa CURP en el destino, elige otra carpeta para conservar ambas exportaciones. No se mezclan entregas ni se reemplazan archivos existentes. Si falta espacio, se interrumpe la conexión o vence la sesión, queda **INCOMPLETA.txt**: no distribuyas esa carpeta; conserva su contenido y repite expresamente en otro destino después de resolver el problema.

Usa una carpeta destinada a entregas, fuera de los datos y respaldos del sistema. No ejecutes el BAT antiguo sobre los archivos internos: el BAT movía TIFF sueltos; esta función copia la entrega conservada sin mover el expediente ni alterar su historial. Una clasificación histórica incoherente se rechaza para revisión y no se reclasifica silenciosamente. La copia verificada permanece válida si solo falla su registro posterior en el historial; el aviso lo distingue y no solicita repetirla.

El navegador elige el destino en el equipo donde se está usando la aplicación. No se abre un selector en el servidor ni se envía una ruta libre para escribir arbitrariamente. La función requiere el selector de carpetas de Edge/Chrome en la dirección local del sistema. Si no está disponible, se muestra un aviso; no se exporta automáticamente a reportes.

## Contenido, entregas y recuperación

El nombre que ves es independiente de la ubicación interna del archivo. Renombrar, codificar, retirar y recuperar cambian sus datos de registro; no necesitan otra copia TIFF. Dos documentos de legajos distintos pueden usar los mismos bytes y conservar IDs, integración e historial propios. Una edición real conserva el contenido previo y añade únicamente el contenido nuevo que haga falta.

**Organizar / entregar** conserva una instantánea completa con los nombres, códigos, páginas y versiones revisados. Repetirlo sin cambios devuelve la misma entrega. Una entrega interna contiene un manifiesto y referencias al almacén: para llevarla a otra carpeta o equipo utiliza **Exportar entrega**, que genera y verifica una salida autónoma con los TIFF y su manifiesto. Copiar solo la carpeta interna no constituye una entrega autónoma ni un respaldo completo. Las entregas anteriores se consultan con su versión original. No se puede publicar una entrega vacía.

El respaldo completo conserva SQLite, contenido e históricos; en la web incluye además configuración, cuentas, preferencias y solicitudes. Una carpeta con TIFF sueltos no reconstruye por sí sola el expediente. Las herramientas de conciliación y almacenamiento están conectadas a la candidata; sus recorridos de conciliación y compactación ya se comprobaron en Edge con datos ficticios; la regresión integrada de la candidata se comprueba con datos ficticios y su evidencia se conserva en la validación local. No se ha compactado ningún expediente real. El espacio retirado del almacén se informa aparte del espacio que ocupa el resguardo.


## Conciliar o recuperar una integración

Desde la estación pulsa **Conciliar / recuperar**; también hay acceso en **Administración → Recuperación y conciliación**. Se requiere permiso de administración. Comprueba nombre, CURP, legajo, ciclo e integración: no crees otro ciclo para ocultar documentos retirados.

1. En cada documento elige Sin cambio, Recuperar, Retirar o una versión concreta. Las versiones que coinciden con el contenido original se identifican. Recuperar/restablecer mantiene la identidad; el nombre aprobado debe ser válido y no colisionar.
2. Si tienes una carpeta de referencia, selecciónala o carga TIFF individuales (hasta 100 y 200 MB). Esto copia bytes temporales; no mueve ni borra tu carpeta original. Selecciona el ID al que pertenece una fuente si corresponde. El nombre por sí solo no basta para identificarla.
3. Pulsa **Preparar vista previa**. Revisa acciones, IDs, versiones, nombres, códigos, páginas y totales. Los documentos sin decisión se conservan. Si aparece una coincidencia histórica, elige esa versión en la tabla de documentos y omite la fuente equivalente. Las decisiones ambiguas impiden aplicar el plan.
4. Escribe el motivo y confirma **Respaldar y aplicar plan**. Primero se verifica un respaldo completo privado; después se activan todas las decisiones en una transacción. Los conteos físicos, IDs, integraciones y entregas anteriores se conservan. El inventario vigente se invalida; las incidencias no se resuelven solas.
5. Descarga el informe privado del diario y actualiza la consulta. Revisa pendientes, valida y usa Organizar / entregar para obtener la entrega completa actualizada. El informe puede contener datos y rutas: no es un archivo para compartir públicamente.

Si no aplicarás el lote cargado, usa **Cancelar lote y liberar sus temporales**. Solo libera esa preparación propia, si no la necesita una operación pendiente. Una preparación interrumpida se conserva. Al completar la conciliación se liberan sus bytes de carga; se mantiene el diario.

Ante una interrupción, abre la operación pendiente en Administración y confirma **Reanudar**. Si el respaldo quedó incompleto, **Reintentar en otro respaldo** conserva el anterior y usa otra carpeta. Las demás escrituras se bloquean hasta comprobar el resultado. No repitas la importación ni restaures un respaldo antiguo sobre trabajo reciente.

## Analizar y compactar almacenamiento

En **Administración → Analizar / compactar almacenamiento**, pulsa Analizar. Revisa las rutas conocidas, contenidos únicos, bytes aparentes y exclusiones; descarga el mapa privado si necesitas el detalle completo. Analizar no retira archivos.

Para aplicar, escribe el motivo y confirma el plan. El respaldo se verifica antes de activar las referencias y retirar duplicados conocidos; cada contenido único sigue conservado. Se mantienen archivos desconocidos, protegidos de solo lectura, enlaces múltiples y preparaciones abiertas. No se cambia el atributo de lectura sola para forzar un borrado. Las entregas históricas conservan sus manifiestos.

El informe separa bytes de rutas retiradas y bytes del respaldo conservado: no son espacio libre neto del disco ni una medición de espacio asignado. Si no hay cambios necesarios, se informa sin generar otra compactación. No hay limpieza automática.

Los nombres automáticos de resguardo son breves para respetar los límites de rutas de esta HP. Si un destino sigue resultando demasiado largo, la comprobación lo rechaza; no se omiten archivos para completar el respaldo. Mantén el incompleto separado y utiliza un destino más corto mediante el procedimiento de recuperación autorizado.

## Etapas y tablero de trabajo

La etapa y la siguiente acción se calculan con los registros del expediente. Ya no hay que escoger un nombre de etapa después de trabajar. Expedientes, detalle, indicadores y tablero comparten la misma regla.

| Hecho comprobado | Qué sigue |
| --- | --- |
| Recepción sin aceptar o responsable sin asignar | Cotejar recepción o asignar digitalizador |
| Conteo abierto | Registrar bloques y confirmar las hojas físicas de la integración |
| Conteo confirmado, sin TIFF de la integración actual | Incorporar la documentación nueva |
| Hay TIFF, pero no confirmación física | Cotejar el expediente y confirmar escaneo completo |
| Escaneo completo, códigos pendientes | Codificar los documentos activos |
| Documentos codificados | Validar inventario y Organizar / entregar completo |
| Entrega vigente preparada | Iniciar revisión de esa entrega exacta |
| Observaciones, reescaneos o incidencias pendientes | Resolver y validar con evidencia; importar no los resuelve |
| Revisión iniciada y cotejo completo | Terminar revisión documental expresamente |
| Revisión terminada y validación vigente | Por aprobar: falta aprobación del responsable |
| Entrega aprobada | Cerrado; la devolución física se registra por separado |

Confirmar escaneo significa haber cotejado la documentación física de la integración, no que exista al menos un TIFF. Añadir o retirar documentos o cambiar su número de páginas vuelve a exigir cotejo. Girar una página, por sí solo, no indica que falte escanear otra hoja; sí obliga a validar su nueva imagen antes de entregar. Una integración nueva tiene conteo y confirmación propios.

En el tablero arrastra el botón **Mover** a una columna. También puedes pulsarlo con ratón o teclado y elegir destino. El servidor comprueba permiso, requisitos y versión actual. Puede iniciar una revisión ya preparada; si falta conteo, cotejo, resolución o aprobación, abre la acción correspondiente. Cancelar no cambia la tarjeta. Una pestaña antigua debe actualizarse antes de intentar otra vez. Las columnas se desplazan horizontalmente; al arrastrar cerca de sus bordes avanza la vista.

**Por aprobar** y **Cerrados** son columnas diferentes. Para corregir un expediente aprobado, el responsable usa **Reabrir con motivo**. Reabrir escaneo o conteo conserva bloques, documentos y entregas anteriores y exige confirmar de nuevo lo que corresponda. No se elimina evidencia para hacer retroceder una tarjeta.

Abrir una pantalla no escribe historial. Las etapas históricas y sus fechas se conservan; una migración no acredita cuánto tiempo se trabajó ni crea confirmaciones físicas. Una validación indicada como vigente en la tabla refleja los metadatos registrados: Validar, Organizar y Aprobar siguen comprobando integridad de los archivos.

## Jornada ficticia para aceptar la candidata

1. Abre Expedientes, filtra DEMO y comprueba nombres, legajos, hojas, TIFF, páginas y pendientes.
2. Abre la estación desde Codificar. Revisa cuatro vistas, selección, paneles y retorno. Prueba también tu zoom de Windows/navegador.
3. Importa un lote y una carpeta ficticios. Cancela una vista previa y comprueba que no cambió el inventario. Repite un TIFF y observa el duplicado omitido.
4. En un multipágina, gira y recorta; prueba Cancelar, Descartar y Guardar al navegar. Consulta Original y revisiones.
5. Divide un multipágina, extrae una copia y prepara una unión reordenada. Compara los totales y las páginas antes de confirmar.
6. Codifica mediante clic, selección y secuencia numérica. Guarda favoritos; sal y entra para comprobar persistencia.
7. Prueba Mover con ratón y teclado; cancela un conteo o aprobación pendientes y comprueba que no cambió la tarjeta. Confirma escaneo y revisión únicamente sobre los ejemplos ficticios.
8. Retira dos TIFF ficticios con motivo. Abre Conciliar / recuperar, selecciona sus IDs y revisa el plan antes de aplicarlo. Comprueba nombres, versiones, páginas y que los conteos no cambiaron. Organiza de nuevo y consulta la entrega anterior.
9. En Administración, analiza almacenamiento y revisa las exclusiones. Si aplicas un plan, compara el informe de rutas retiradas con el tamaño del respaldo; no son espacio libre neto.
10. Revisa los totales del expediente, las incidencias pendientes y las entregas anteriores. La comodidad de una jornada humana sigue siendo una valoración del operador.

## Activación de la corrección

La actualización 0.8.5 conserva núcleo 9 / TIFF 5 y las dependencias de 0.8.4. No requiere repetir la migración anterior. La instalación necesita una pausa actual de aplicación, consolas y escrituras externas, un respaldo nuevo que incluya el trabajo reciente, validación sobre copia y activación del paquete cotejado. El respaldo anterior al regreso del operador no representa su trabajo posterior.

Conserva código, runtime y resguardos previos. No abras una base TIFF 5 con código que solo admite 4 ni restaures una copia antigua sobre nuevas capturas. Las reparaciones de expedientes y la compactación real se deciden por separado con selección y plan concretos.

## Rendimiento y límites de esta candidata

Las tablas y el tablero consultan metadatos; no abren los TIFF para filtrar. Las miniaturas se reducen con antialias y una caché acotada por versión; su generación deja libre al escritor SQLite. Un cambio de versión obliga a obtener otra imagen. Los índices se limitan a las búsquedas de trabajo comprobadas; se conservan las verificaciones completas al entregar y respaldar.

El ensayo de servicio de esta HP utilizó 30 ciclos, dos poblados y tres imágenes ficticias 2480×3508 a 300 dpi, repetidas en legajos independientes. En ese ensayo, la estación pasó de 26 a 12 consultas; importar, codificar y organizar dos veces conservó tres contenidos, sin copias TIFF internas por entrega. No se promete el mismo tiempo para todos los lotes. La generación inicial, disco, antivirus y tamaño de imágenes influyen. Los respaldos y las exportaciones externas solicitadas ocupan espacio adicional.
