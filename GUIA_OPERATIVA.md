# Guía de operación de Market Analysis

[Volver al README](README.md) · [Registro prospectivo](README.md#registro-prospectivo) · [Hitos](#avisos-automáticos-de-hitos) · [Modelos financieros](#crecimiento-requerido-por-la-valoración)

Ejecuta los comandos desde la raíz del repositorio. Antes de cambiar datos, comprueba el identificador de empresa, el proyecto, la fuente y el corte que estás reproduciendo.

## Dossiers y compromisos

Los [monitores](monitores/) descubren candidatos. [Clasificar](herramientas/clasificar.py) guarda la nota y [Dossier de auditoría](herramientas/dossier_auditoria.py) reúne documentos. Comprueba el carril del activo en el [registro](datos/registro_clasificacion.json) antes de generar el dossier. El carril de documentación puede diferir del monitor que descubrió el activo.

[Compromisos](herramientas/compromisos.py) permite seguir la cláusula, las condiciones, el plazo y los avances. Para anotar una revisión utiliza **Actions → Compromisos → Run workflow → anotar** o edita [el diario](datos/compromisos.json). Una ficha pasa de `por_auditar` a `activo` y puede terminar como `cumplido`, `fallido` o `descartado`. La búsqueda por patrones puede omitir cláusulas o incluir referencias irrelevantes. Los tokens se anotan a mano.

## Hipótesis y resultados

Para abrir una ficha, sigue los [pasos de registro](README.md#registro-prospectivo). Mantén separados el diario de compromisos, los ejemplos retrospectivos y los resultados de hipótesis registradas antes de conocer su desenlace.

### Seguimiento de precios

Al registrar, elige un ETF sectorial estadounidense en USD que represente la actividad y comprueba su símbolo. El formulario solo valida el formato y que difiera de la empresa y de SPY. La ficha fija ambos comparadores y los horizontes. Las fichas anteriores sin método quedan fuera.

**Actions → Evaluar hipótesis de ancla** genera el artefacto `seguimiento-ancla` de martes a sábado a las 06:17 UTC o por ejecución manual. Incluye una tabla Markdown y un JSON con las fichas compatibles, cierres utilizados y resultados sin redondear. No modifica el diario, las fichas ni las clasificaciones. Para conservar una serie de cortes, descarga los artefactos antes de que caduquen.

- La base es el cierre de la primera sesión XNYS posterior al día local de registro en Nueva York. Se excluye el día en curso. Se omite la reacción inmediata al anuncio.
- Se usan cierres ajustados en USD de Yahoo Finance en las mismas fechas para los tres símbolos. A 1, 5 y 20 sesiones desde la base, se calcula `100 × (cierre final / cierre base − 1)`. Se resta por separado la rentabilidad de SPY y la del ETF sectorial.
- Si falta un cierre necesario, la fila queda incompleta. Los precios históricos pueden revisarse. Una diferencia positiva solo describe el comportamiento relativo durante esa ventana.
- Al vencer, revisa los criterios originales frente a documentos públicos y conserva la fuente y fecha de la evidencia. El informe señala la revisión pendiente. El cierre económico se registra manualmente.

Para ejecutar localmente con fichas, instala `exchange-calendars>=4.6,<5` y ejecuta `python -m herramientas.evaluar_hipotesis`. Sin fichas no se necesita el paquete ni acceso a precios.

### Revisión económica al vencimiento

En **Actions → Cerrar hipótesis de ancla**, selecciona `main` e introduce el número del archivo de la hipótesis sin la extensión. Compara la métrica observada, el umbral y el periodo con los criterios originales. Justifica por escrito el resultado.

- **Confirmada** si se cumple el criterio de confirmación, o **refutada** si se cumple el de refutación. Ambas requieren un enlace HTTPS directo distinto del anuncio y la hora pública con zona. La publicación debe ser posterior al registro y como máximo del instante de vencimiento.
- **No concluyente** si la evidencia es insuficiente o contradictoria. Explica qué se revisó y qué falta. Si no hay documento en plazo, deja vacíos tanto la fuente como la hora. El silencio de la empresa por sí solo no implica refutación.

El revisor comprueba el contenido y la hora real de publicación. El flujo valida los campos y las fechas declaradas. Guarda un único cierre en `datos/resultados_ancla/<id>.json` con autor, fecha, revisión Git y copia de la ficha. Para corregir un error, abre un PR documentado. Si cambia la ficha original, el informe detiene la evaluación y señala la discrepancia.

La siguiente ejecución de **Evaluar hipótesis de ancla** muestra el balance por estado en Markdown y la justificación completa en el JSON. Las hipótesis abiertas, pendientes de revisión y no concluyentes se cuentan por separado. El seguimiento de precios conserva sus propios horizontes aunque ya exista un cierre económico.

### Controles de la muestra

El radar de anclas cuenta entradas que ha podido leer en cada informe. Un cero en coincidencias nuevas se refiere a esas entradas. No mide la cobertura de todas las publicaciones. Una fuente ya revisada para una combinación de proveedor y ancla puede generar una alerta para otra combinación. Las fuentes del piloto retrospectivo quedan excluidas del registro prospectivo. El visor de SEC y los anexos del mismo acceso se agrupan.

El balance cuenta fichas, indica cuántas fuentes distintas se identificaron y señala las compartidas. Dos hipótesis sobre un mismo anuncio pueden describir mecanismos económicos distintos y compartir la reacción bursátil. No deben interpretarse como observaciones independientes. Varias URL también pueden describir el mismo hecho, por lo que sigue siendo necesaria la revisión humana.

Al descargar los precios, el evaluador exige que el proveedor identifique a la empresa como acción y a ambos comparadores como ETF en USD. Una identificación ausente o incompatible deja la comparación incompleta. La idoneidad del sector se comprueba manualmente antes de registrar. No se sustituye el ETF después de conocer los resultados.

## Proyectos y contrapartes

### Descubrimiento de contrapartes

Los tres monitores buscan documentos de terceros que citan a sus anclas. El radar conserva también las citas estructuradas de 8-K y 6-K sin pareja registrada en `datos/indicios_<monitor>.json`, con estado `por_verificar`. Agrupa los anexos por CIK del emisor, acceso SEC y ancla dentro de cada monitor. El símbolo puede faltar. La fecha del documento se conserva separada de la captura.

Antes de añadir un proyecto, abre el documento, verifica las entidades y comprueba si la cita corresponde a un acuerdo, un competidor o una referencia incidental. El radar no añade empresas, asigna puntuaciones ni crea hipótesis. Solo examina los documentos que los monitores incorporan a sus informes.

Azad Engineering y PeptiDream cuentan con documentos específicos revisados de los emisores. Sus identificadores internos permiten buscar menciones en los informes disponibles. El sistema no descarga automáticamente avisos de sus bolsas locales. Ambas fichas permanecen fuera del registro prospectivo con precios hasta validar el instrumento, la moneda y el calendario aplicable.

### Seguimiento de ejecución de los proyectos

Consulta [el informe de materialización](informes/MATERIALIZACION_ANCLA.md) o ejecuta `python -m herramientas.materializacion_ancla --corte 2027-01-01`. El filtro opcional `--ancla Google` conserva una fila por proyecto. Para consultar el calendario a otra fecha, cambia el corte. La consulta utiliza la evidencia guardada y no descarga actualizaciones ni envía alertas.

Cada revisión en `datos/materializacion_ancla.json` incluye contrato, financiación, ejecución, dilución y plazos. Un valor nulo indica evidencia insuficiente. La fuente principal procede de la ficha del proyecto. Las referencias complementarias se guardan en la revisión. Para actualizar un hito, añade otra ficha con el mismo identificador y una fecha de registro posterior. Conserva la versión previa. La fecha de revisión puede referirse a un objetivo anterior al alta si queda pendiente de contrastar.

Las fechas del calendario son puntos de comprobación elegidos a partir de los objetivos publicados. No constituyen vencimientos legales. El informe no modifica hipótesis, compromisos ni puntuaciones. Para estimar probabilidades harían falta resultados prospectivos comparables y una comprobación de su calibración.

### Avisos automáticos de hitos

Cada ejecución de Nasdaq, S&P 500 y Crypto SEC revisa su informe recién generado. Los avisos aparecen en el resumen de GitHub Actions y se conservan en `datos/hitos_<monitor>.json` a partir del primer hallazgo. No se envían mensajes externos adicionales. Para repetir la revisión sobre el informe local, ejecuta `python -m herramientas.hitos_ancla crypto_sec`, sustituyendo el monitor por `nasdaq` o `sp500` cuando corresponda.

- **Calendario.** Cada proyecto pertenece al monitor de su empresa. Al alcanzar la fecha UTC de comprobación se registra un aviso por revisión. Sigue visible en el resumen hasta incorporar una revisión posterior en `datos/materializacion_ancla.json` que retire o reprograme la fecha. Una fecha alcanzada no demuestra un retraso.
- **Documentos.** Los tres monitores pueden encontrar referencias a cualquier proyecto. El análisis busca expresiones en español e inglés en los titulares y extractos disponibles. Exige coincidencia del emisor por nombre, símbolo o CIK del documento SEC y términos específicos del proyecto. Para Rockdale se exige además AMD. Guarda enlace, extracto, expresión, categoría, hora UTC de captura y revisión vigente. La hora de captura no indica cuándo se publicó la noticia.
- **Revisión.** Contrasta el original, la contraparte, el alcance, las fechas y las negaciones. Las palabras detectadas también pueden aparecer en previsiones, desmentidos o cláusulas de riesgo. Cada combinación de proyecto, fuente normalizada y tema se conserva una vez por monitor. Los anexos del mismo acceso SEC se agrupan. Dos enlaces distintos pueden relatar el mismo hecho.
- **Límites.** El sistema no descarga documentos adicionales ni revisa bolsas locales. Puede omitir novedades sin términos identificables o sin extracto. Para incorporar otro proyecto con seguimiento, añade sus términos a `PROYECTOS` y comprueba la cobertura en las pruebas. Si falla el análisis, el flujo intenta guardar primero el informe y después señala el error. Revisa esa versión del informe antes de que otra ejecución la sustituya.

Los avisos son un historial de detecciones pendientes de contraste en el momento de la captura. No actualizan por sí solos el estado del proyecto, las hipótesis, el diario ni las notas.

## Modelos financieros

### Crecimiento requerido por la valoración

[Escenarios por empresa](informes/EXPECTATIVAS.md) a partir de una captura fija. Ejecuta `python -m herramientas.expectativas` para reproducirla. El cálculo parte de la capitalización, el crecimiento hipotético del precio por acción y la posible emisión de acciones. Después aplica un PER y un margen neto al final del horizonte para despejar las ventas necesarias. Los escenarios ilustran sensibilidad, sin establecer una previsión de consenso ni una recomendación.

Para actualizar, crea otra captura con fecha y revisión Git de los informes y pásala mediante `--captura`. Verifica moneda, periodo de ventas y número de acciones tras emisiones. Documenta por qué se excluye cada empresa sin cifras comparables. Los resultados se calculan una sola vez por emisor, independientemente de cuántos proyectos tenga. El informe no incorpora automáticamente nuevos precios.

### Contraste entre valoración y ejecución

Ejecuta `python -m herramientas.contraste_ejecucion` para reproducir [el contraste](informes/CONTRASTE_EJECUCION.md). Compara las ventas requeridas en el quinto año con las magnitudes anuales disponibles de los proyectos, sin sumarlas a los ingresos existentes. Una media contractual o una renta a plena capacidad no garantizan facturación en ese ejercicio. Los importes de proyectos distintos no se acumulan.

Ejecuta `python -m herramientas.escenarios_empresa` para reproducir los [escenarios por empresa](informes/ESCENARIOS_EMPRESA.md). Cada prueba aísla el efecto del margen neto, el PER o el aumento de acciones sobre el crecimiento necesario. Se conserva la captura conciliada y se distinguen los datos publicados de los supuestos.

Ejecuta `python -m herramientas.viabilidad_crecimiento` para reproducir la [evaluación de viabilidad](informes/VIABILIDAD_CRECIMIENTO.md). Contrasta el escenario intermedio con los plazos, la capacidad y la financiación de los proyectos. También calcula el crecimiento necesario si las ventas se estancan en 2027.

Ejecuta `python -m herramientas.liquidez` para reproducir la [prueba de cobertura de caja](informes/LIQUIDEZ.md). Usa los balances de septiembre de 2026 y distingue consumo operativo, inversión, vencimientos y financiación restringida. Los meses se cuentan desde el cierre de cada balance.

Ejecuta `python -m herramientas.financiacion_proyectos` para reproducir la [conciliación de financiación por proyecto](informes/FINANCIACION_PROYECTOS.md). Separa desembolsos, fondos retenidos, garantías de la matriz y escenarios de financiación y dilución.

Ejecuta `python -m herramientas.caja_proyectos` para reproducir el [análisis de caja tras el servicio de la deuda](informes/CAJA_PROYECTOS.md). Contrasta los modelos de River Bend y Justified con las emisiones definitivas e identifica los datos pendientes para Horizon y los dos contratos de RIOT.

Empieza por el [análisis integrado de siete empresas](informes/ANALISIS_INTEGRADO.md) para consultar prioridades de investigación, escenarios conjuntos, evidencias y próximos hitos. Se reproduce con `python -m herramientas.analisis_integrado` y conserva el corte del 1 de enero de 2027.

El [modelo de GPU de IREN](informes/IREN_HORIZON.md) separa cobros de Microsoft, coste de energía, servicio de deuda y renovación de equipos en Horizon 1–4. Se reproduce con `python -m herramientas.iren_horizon`.

El [análisis de RIOT](informes/RIOT_INFRAESTRUCTURA.md) compara deuda y créditos contra rentas en Corsicana, separa los dos contratos de Rockdale y contrasta el riesgo de reposición con Horizon. Se reproduce con `python -m herramientas.riot_infraestructura`.

La [suma de partes de RIOT](informes/RIOT_SOTP.md) incorpora los activos financieros, el principal exigible, los gastos corporativos y los negocios existentes. Se reproduce con `python -m herramientas.riot_sotp`.

La captura original de expectativas se conserva. La versión `datos/expectativas_2027-01-01_conciliadas.json` mantiene las capitalizaciones originales y añade precio y CIK para contrastarlas con `datos/acciones_contrastadas.json`. Este registro manual se alimenta de documentos SEC revisados. Para una actualización, conserva las referencias anteriores y añade fecha del saldo, publicación, fuente y alcance. Solo se añade una emisión si está documentada, con fecha efectiva posterior a la del saldo de partida. No se incluyen derechos sin ejercer. Un saldo más reciente prevalece sobre la estimación anterior.

Los tres monitores aplican el control tanto en la estimación rápida como en la ficha. Ante saldos intermedios incompatibles se omite la capitalización. Si se sustituye el número de acciones, la dilución interanual queda sin calcular hasta disponer de una base comparable. Los controles se limitan a los emisores y documentos revisados. Las nuevas emisiones no se incorporan automáticamente a este registro.
