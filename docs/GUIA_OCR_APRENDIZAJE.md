# Asistente OCR y memoria de decisiones · candidata 0.8.10

## Alcance de esta candidata: primera página y orientación

El asistente analiza exclusivamente la **página física 1 de cada TIFF**, aunque el visor muestre otra. Analizar pendientes aplica el mismo alcance a cada archivo; Recordar y los reintentos también. Una lectura válida de esa página es completa para este alcance. Una página vacía, ilegible o con evidencia insuficiente no provoca lectura de las siguientes. La codificación manual sigue disponible y el visor conserva todas las páginas.

El resultado muestra **«OCR: solo página 1 de N»** y el giro adicional aplicado al OCR en sentido horario, o **«Orientación no confirmada»**. La corrección usa OSD separado antes del reconocimiento español y solo admite cuartos de vuelta. Una evidencia débil, fallo o ausencia de OSD conserva la imagen entregada por el lector. No se aplica enderezado fino ni se elige el giro por un código de catálogo o cantidad de caracteres. El lector ya respeta la etiqueta de orientación TIFF; no se aplica de nuevo. Los bytes y versiones originales y el giro manual del visor se conservan.

La caché y las sugerencias incluyen el alcance y la revisión de preprocesamiento. Los resultados anteriores incompatibles no se aceptan; hay que analizar explícitamente. Los ejemplos anteriores se conservan con su estado histórico, pero no influyen automáticamente sin procedencia compatible con esta revisión. Una nueva decisión humana con Recordar puede aprender de la primera página. No hay reprocesamiento masivo ni borrado del historial.

En TIFF multipágina se excluyen reglas que requieran la última página o comprobar una ausencia en páginas no leídas. La página 1 no se transforma en «última» por ser la única analizada. Si falta evidencia queda la elección humana; SUGGEST_ONLY permanece obligatorio. La simulación declarativa de casos completos no certifica por sí sola su elegibilidad en este alcance.

**Revisión separada:** `.development/ocr-primera-pagina-20261124/REVISAR_OCR_PRIMERA_PAGINA.bat`, puerto 8772. Cuenta ficticia en CUENTA_DEMO.txt de esa preparación. No utiliza la cuenta ni los datos de la operación. Esta candidata no se ha instalado; la diaria permanece en 0.8.9-dev. El apartado siguiente conserva antecedentes de la extensión OCR y sus procedimientos; no es una orden de instalación.

Guía de la versión 0.8.8-dev con extensión OCR 1. La activación requiere el procedimiento de respaldo y validación; consulta el estado de instalación antes de usarla. Todo se procesa localmente, sin enviar TIFF, texto ni decisiones a servicios externos.

## Uso cotidiano

1. Abre el expediente y su estación de codificación. Selecciona el TIFF y espera a que se vea la página.
2. El panel derecho conserva **Catálogo manual** y añade **Asistente OCR**. «Recordar mis códigos para sugerencias» está marcado inicialmente y es visible en ambos modos. Desmárcalo para excluir una decisión.
3. Puedes asignar el código habitual con el catálogo o el atajo. Solo una decisión individual alimenta la memoria; las asignaciones por lote no enseñan al asistente. Si el OCR está ocupado o no disponible, el código humano se conserva.
4. Al terminar la lectura OCR, se recuerda el encabezado documental si contiene evidencia suficiente. No cualquier clic se transforma en aprendizaje. No se aprende de seleccionar, ampliar, girar la vista o ejecutar un análisis sin decisión.
5. En otro TIFF similar, abre Asistente OCR y pulsa **Analizar este TIFF**. Verás el código sugerido, su procedencia, términos documentales y página. «Analizar pendientes» encola hasta 20 archivos activos sin código, sin asignarlos.
6. Revisa la imagen, marca la casilla de cotejo y acepta, elige otro código, rechaza, omite o reporta el resultado. El motivo prellenado es editable: ajústalo a lo que realmente comprobaste. Aceptar solo codifica; no confirma escaneo, conteo físico, revisión administrativa ni entrega.

Si cambias de TIFF durante el análisis, la respuesta anterior no cambia la selección ni se aplica al nuevo TIFF. Si cambia el documento, catálogo, memoria o conjunto publicado, la aceptación pendiente se rechaza y exige revisión nueva. El vencimiento de sesión muestra el aviso habitual para volver a ingresar. Comprueba el historial antes de repetir una escritura sin respuesta.

## Qué significa aprender aquí

Es memoria local de ejemplos confirmados, no entrenamiento estadístico, reconocimiento universal ni equivalencia con Access. Compara términos de encabezados con un vocabulario documental cerrado y pares de palabras. No guarda cifras ni palabras desconocidas como características; omite líneas nominativas identificadas y patrones de identificadores. Los términos del vocabulario pueden coincidir con palabras de uso personal: esta reducción no equivale a anonimización certificada del OCR. El resultado OCR completo sigue siendo privado en su caché, con los límites del incremento 3.

El umbral de similitud es un criterio mecánico inicial, **no un porcentaje de acierto**. Un título y una cédula requieren evidencia distinta; CON/SIN/NO se distinguen. Si hay códigos contradictorios entre ejemplos o páginas, el asistente se abstiene de proponer una aceptación directa. El operador puede elegir manualmente después de revisar. Los ejemplos del propio archivo no se usan para justificar su sugerencia.

Corregir el código retira la influencia del ejemplo anterior del mismo TIFF y conserva el historial. Un ejemplo deja de ser elegible si cambian su contenido, versión, código activo o catálogo. En **Administración → Conocimiento OCR**, Responsable/Administrador puede retirar explícitamente ejemplos erróneos. Retirar un ejemplo no borra ni recodifica documentos. El límite inicial es de 5,000 ejemplos históricos y 5,000 trabajos; al alcanzarlo se conserva la codificación manual y se requiere revisión técnica de capacidad. No hay purga automática de evidencias.

Los ejemplos operativos no se incorporan por sí solos a un dataset de entrenamiento o de evaluación. Para eso se necesita revisión y anonimización del responsable, grupos por persona/expediente, separación de datos y un conjunto independiente congelado. La aplicación automática de códigos permanece deshabilitada.

## Revisión y publicación de reglas

El panel acepta un editor JSON declarativo, con permisos y confirmación. Nunca ejecuta expresiones libres, macros, SQL ni código proporcionado. Secuencia: **borrador → pruebas e impacto → aprobación → publicación local**. El contenido queda inmutable desde el borrador. Para cambiarlo se crea otra revisión.

Cada regla debe tener una frase diferencial, código vigente y casos positivos y negativos. Se ejecutan también las regresiones del conjunto publicado, acumuladas entre versiones; no se puede cambiar silenciosamente la expectativa de un caso histórico. Una prueba fallida bloquea aprobación/publicación. Cambiar el catálogo o la versión activa entre pruebas y publicación invalida el paso pendiente. Solo existe un conjunto publicado; reemplazarlo retira el anterior y conserva sus eventos.

«Retirar conjunto» detiene su uso. «Crear revisión desde esta versión» recupera el contenido como otro borrador y exige probarlo y aprobarlo otra vez. No reescribe sugerencias ni decisiones anteriores. Las importaciones Access en cuarentena del incremento 2 no se publican automáticamente a través de este panel.

Contrato de entrada:

```json
{
  "rules": ["objetos completos según app/ocr/rule.schema.json"],
  "cases": [
    {
      "id": "caso-titulo-positivo",
      "pages": ["TITULO PROFESIONAL"],
      "expected_code": "FP-01",
      "expected_abstention": null,
      "group": "grupo-anonimo-001",
      "source": "invented"
    }
  ]
}
```

El ejemplo muestra la estructura, no es un conjunto publicable. `rules` requiere objetos, no cadenas; usa el esquema y los ejemplos ficticios de tests/test_ocr_governance.py para preparar un conjunto completo. Cada caso tiene ID único, 1–10 páginas de texto acotado, grupo anónimo y procedencia `invented` o `reviewed_anonymous`. Si el código esperado es nulo, debe declarar el motivo de abstención esperado. Cada regla referencia al menos un positivo y un negativo. Máximo 200 casos / 500,000 caracteres por versión; simulación acotada. El origen debe estar revisado (`approved_human` o fuente Access validada y trazada), sin afirmar que una regla inventada proviene de Access. Los códigos declarativos actuales admiten DP/FP/HL y dos dígitos; los demás códigos canónicos siguen disponibles manualmente y en memoria de ejemplos.

Las barreras de posibles identificadores/rutas son conservadoras y no sustituyen una lectura humana completa. No pegues expedientes, datos identificativos ni texto OCR íntegro. Los conjuntos y casos, aunque revisados, permanecen privados en SQLite y sus respaldos. Nada de esto se incluye en el exportador compartible ni se publica en GitHub.

## Interpretar los indicadores

- Uso: decisiones aceptadas/corregidas/rechazadas/omitidas/reportadas; estados del aprendizaje; abstenciones sobre resultados de sugerencia distintos (hasta 5,000 recientes). Varias versiones de un TIFF pueden contarse por separado.
- Tiempos: p50/p95 de hasta 5,000 tareas terminadas, desde creación hasta cierre; incluyen cola y reintentos. No representan tiempo puro del motor ni tiempo humano.
- Simulación de reglas: casos aprobados/total; respondidos/total; códigos correctos/respondidos; abstenciones/total; referencias, predicciones y aciertos por código, matriz y huella del dataset. Las métricas conservan denominadores, incluso cuando son cero. No hay precisión real calculada automáticamente a partir de aceptar sugerencias.
- Pendiente del piloto: conjunto real independiente por persona/expediente, clases frecuentes/raras, manuscritos, sellos, ilegibles, girados y multipágina; falsos positivos críticos, intervalos, RAM pico medida, tiempo humano y transcripciones para CER/WER si existen. El límite de memoria del helper no es una medida de consumo real.

No instalar un modelo de aprendizaje estadístico ni PaddleOCR antes de contar con etiquetas revisadas y una comparación independiente que justifique costo/beneficio. No depende de GPU ni Internet para funcionar.

## Respaldo y recuperación

El código, el runtime OCR y el workspace ficticio son carpetas diferentes. Para respaldar el trabajo usa su función habitual de respaldo; conserva además el código con manifiesto y runtime fijado. El respaldo de negocio conserva trabajos, resultados, decisiones, ejemplos, reglas y eventos. La restauración completa a **otra carpeta nueva** conserva también las cuentas; no activa `.web/ocr.json` automáticamente. En operación la configuración está vinculada a la ruta, versión y runtime validados; una copia restaurada requiere activación propia. Nunca restaurar la candidata encima de datos originales ni reutilizar un respaldo anterior a trabajo posterior.

Las decisiones de código y la intención de aprendizaje se confirman juntas mediante el servicio canónico y una transacción. La lectura es posterior; el reinicio recupera la cola y las intenciones terminadas aún no aprendidas. Los cambios obsoletos se descartan. Una caída después de confirmar código y antes de responder conserva el diario de solicitudes: no repetir ciegamente.

Para abrir solo la candidata, desde la raíz: `.development\ocr-etapa2-20261109\REVISAR_OCR_ETAPA2.bat`. Puerto propio 8770. Credenciales exclusivamente ficticias e instrucciones en `demo-web/GUIA_DEMO_OCR.txt`. La cuenta diaria no se usa. Después de completar la instalación 0.8.8, `INICIAR.bat` abre la versión diaria con OCR y la cuenta existente. No se importa la memoria ni la cuenta ficticia de la demo.

El estado, pruebas exactas, intentos fallidos y manifiesto vigentes se registran en docs/OCR_ETAPA2_ESTADO.md. La evaluación independiente y la validación de reglas Access siguen pendientes; la instalación habilita asistencia con confirmación humana, sin autoaplicación ni análisis masivo del histórico.

Comprobación del cierre de temporales: al cancelar se espera de forma acotada a que Windows libere los archivos propios; se retiran solo nombres permitidos y rutas verificadas, sin recursión. Un bloqueo persistente conserva evidencia y comunica revisión necesaria. Referencia técnica: [temporales en Python](https://docs.python.org/3.14/library/tempfile.html#tempfile.TemporaryDirectory).
