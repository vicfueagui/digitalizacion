# Reportes CSV configurables · candidata 0.8.11-dev

En **Reportes CSV**, indica los filtros, marca las columnas y pulsa **Actualizar
vista previa**. **Descargar CSV** incluye todos los resultados coincidentes,
aunque Expedientes muestre solo una página o la vista previa tenga como máximo
50 filas. El botón **Reporte de estos resultados** de Expedientes conserva su
búsqueda, folio, digitalizador, estado, prioridad, pendientes y orden.

También puedes filtrar por sistema, legajo e intervalo de fechas. Elige qué fecha
debe usarse; desde y hasta son inclusivos. Las filas sin esa fecha se excluyen del
intervalo y la pantalla informa cuántas se excluyeron. No indicar intervalo incluye
también los expedientes sin fecha. Una búsqueda vacía produce un CSV con encabezados.

Marca o desmarca columnas. Los botones de flecha cambian su orden; **Todas**,
**Ninguna** y **Restablecer predeterminadas** facilitan la selección. Es obligatorio
elegir al menos una. El formulario funciona sin JavaScript para selección y descarga;
las flechas y botones de selección masiva requieren JavaScript.

## Columnas predeterminadas

| Encabezado CSV | Significado |
|---|---|
| ID | ID del ciclo principal de trabajo |
| Folio | Folio de la integración actual |
| Fecha_folio | Fecha registrada del folio actual |
| Digitalizador | Responsable actual registrado del ciclo |
| Sistema | Sistema normalizado o declarado en la recepción actual |
| Nombre | Nombre registrado de la persona |
| Curp | CURP registrada, sin certificar RENAPO |
| legajo | Número de legajo |
| Fecha_fisicos | Última confirmación auditada del conteo de la integración actual, cuando todos los conteos están confirmados |
| cantidad_fisicos | Suma de hojas confirmadas de las integraciones del ciclo; vacío si hay pendientes |
| Fecha_digitales | Fecha de confirmación de escaneo vigente de la integración actual |
| cantidad_digitales | Número de TIFF activos del ciclo principal |
| Fecha codificado | Última asignación de código auditada, solo si todos los TIFF activos tienen código vigente y fecha disponible |
| cantidad paginas | Suma de páginas de esos TIFF activos |

Las columnas adicionales son Estado, Prioridad, Integracion, Conteos_pendientes,
TIFF_codificados, TIFF_sin_codificar, Ultima_importacion, Folios_asociados,
ID_expediente y No_digitales_legado. Esta última es la cantidad histórica declarada;
no sustituye el inventario actual. Última importación registra ingreso al sistema,
no la fecha física de escaneo.

## Alcance y fechas

Una fila por CURP/legajo principal activo, igual que Expedientes. No se suman ciclos
históricos ni snapshots de entregas. Los TIFF de las distintas integraciones del
mismo ciclo sí forman su inventario vigente. El filtro de folio busca también
folios asociados, mientras la columna Folio muestra el actual; usa Folios_asociados
para ver esa relación. No se cambia el principal por aplicar un filtro.

Una fecha ausente, ambigua o sin evento auditable queda vacía. No se utiliza la
fecha de hoy, creación técnica o modificación de un archivo como sustituto de un
hito físico. Las fechas de fuentes históricas no validadas no se convierten en
confirmaciones operativas. Si el inventario cambia y pierde vigencia la confirmación
de escaneo, su fecha deja de presentarse como confirmada.

## Formato

CSV UTF-8 con BOM y separador punto y coma, compatible con el formato de indicadores
existente. Se preservan acentos, comillas y saltos de línea. Los textos que podrían
iniciar fórmulas se protegen con apóstrofo. Para conservar ceros y formatos de folio
en Excel, importa las columnas de identificadores como texto.

La exportación requiere sesión local y no modifica expedientes, conteos, codificación,
entregas, cuentas ni archivos TIFF. Se construye con consultas SQL de metadatos.

## Revisión de esta entrega

Candidata aislada, todavía no instalada. Acceso privado en la preparación
`reportes-csv-0811-20261215`, lanzador REVISAR_REPORTES_CSV.bat, puerto 8773;
cuenta ficticia en CUENTA_DEMO.txt de esa carpeta. La aplicación diaria sigue
en 8765 con su cuenta habitual. Conservar las preparaciones y respaldos.

## Etapas, fechas y cantidades seleccionables

Las 14 columnas predeterminadas se conservan. Hay 131 columnas seleccionables.
Cada una de las 12 etapas tiene primera/última entrada, última salida, entradas
registradas, horas de intervalos cerrados e intervalos con duración válida.
Las altas técnicas por importación no acreditan etapas. No se estiman horas de
intervalos abiertos; horas desconocidas quedan vacías y un intervalo real de cero
segundos conserva cero. Los intervalos con fin anterior al inicio o mezcla de
fecha con/sin zona no suman duración. Las fechas conservan el registro original.

La etapa derivada actual, la etapa almacenada y el grupo de tablero se ofrecen
por separado. Inicio_etapa_actual requiere un intervalo abierto de esa misma
etapa registrada; no se reconstruye retroactivamente al calcular el estado.

Puedes anexar integraciones, bloques, hojas parciales confirmadas, cantidades de
la integración actual, páginas con/sin código vigente, confirmaciones vigentes,
observaciones e incidencias pendientes, reescaneos, entregas, cantidades de la
última entrega, revisión y validación. Los indicadores vigentes proceden de la
misma matriz de hechos del sistema. Las cantidades actuales no se atribuyen a
etapas históricas: no existe un volumen histórico por etapa cuando no fue guardado.
Las cantidades de la última entrega corresponden a esa versión y no se suman al
inventario activo. Las últimas revisión/validación registradas no certifican vigencia.

Usa Buscar columna para encontrar una etapa, fecha o cantidad sin desmarcar las
selecciones. Limpia la búsqueda para reordenar. Los intervalos de fecha incluyen
todo el día final, también cuando la columna contiene hora y zona.

El usuario autorizó el despliegue sin revisión de demo. La activación en diaria
requiere cerrar ensayos, pausa actual, respaldo nuevo y validación con datos actuales.
