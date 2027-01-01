# Seguimiento de compromisos condicionados

**Léeme antes de cambiar nada (personas e IA).**

## La idea

Encontrar empresas y protocolos donde un documento recoja un compromiso condicionado (inyección de capital,
acuerdo comercial, asociación), idealmente con una empresa ancla sólida. Auditar si es factible que se cumpla,
seguir los avances y decidir. Cuantos más avances verificables, mayor la posibilidad de invertir, buscando
movimientos de un 15-20 % o más, sin intentar acertar el momento exacto.

- No es un bot de trading. El código no dice cuándo entrar ni salir; el precio es solo contexto.
- Varios mercados sirven para ampliar candidatos. Filtran el ancla, la auditoría y la nota.
- El ancla no garantiza nada: para eso está la auditoría.
- Los ejemplos explican la idea; no son reglas.

## Flujo

1. `monitores/` descubren empresas y hechos.
2. `herramientas/clasificar.py` guarda la nota; `dossier_auditoria.py` reúne documentos.
3. `herramientas/compromisos.py` sigue cada compromiso: cláusula, condiciones, plazo, avances y tu diario.
4. La IA lee y evalúa. Yo decido.

## Estados de un compromiso

`por_auditar` → `activo` → `cumplido` / `fallido` / `descartado`

Se anota desde **Actions → Compromisos → Run workflow → anotar** (o editando `datos/compromisos.json`).

## Límites

Las reglas automáticas de entrada y salida probadas no demostraron ventaja. La idea central no está
confirmada ni descartada: el diario de `compromisos.json` es la prueba hacia delante.
La búsqueda de cláusulas es por patrones: se salta algunas y trae ruido. Los tokens se anotan a mano.

## Fase 2 · De la noticia a la hipótesis

Los flujos Nasdaq, S&P 500 y Crypto SEC revisan cada informe recién generado. Buscan menciones conjuntas de las dos partes dentro del mismo titular o bloque documental, usando las relaciones del piloto y las referencias a anclas del registro. Las coincidencias se acumulan en `datos/indicios_<monitor>.json`. El proceso solo lee las noticias disponibles, así que una interrupción de RSS puede dejar huecos.

El primer barrido del 31/12/2026 encontró una mención conjunta de Micron y Wolfspeed en prensa. La relación figuraba en el registro, pero el titular no acredita un contrato nuevo. Las menciones de Amazon sin Electrovaya se excluyeron. La hora de captura corresponde al barrido. No indica cuándo se conoció públicamente la información.

Cada monitor evita repetir la misma combinación de fuente y partes. Los anexos del mismo acceso SEC cuentan como una sola fuente. Distintos enlaces, especialmente los de agregadores, pueden describir el mismo hecho. Antes de registrar una hipótesis hay que revisar el documento original, contrastarlo con los antecedentes y comprobar que el resultado sigue abierto.

### Radar de narrativas de EE. UU.

El flujo **Radar de narrativas** toma una muestra diaria a las 12:37 UTC y admite ejecución manual en main. También se puede ejecutar con `python -m herramientas.narrativas`. La primera ejecución con datos crea `informes/NARRATIVAS.md` y `datos/historial_narrativas.json`. Se conserva una muestra por día UTC durante 90 días. Una repetición con menos fuentes del mismo día no reemplaza la muestra.

- Google Trends señala picos de interés. Contamos las consultas coincidentes y los días en que aparecen durante la última semana. Se pueden perder picos entre capturas. No mide aprobación ni el volumen total de búsquedas.
- Google News aporta titulares de negocios y tecnología de las últimas 24 horas. Se eliminan títulos idénticos normalizados. La cuota de cada tema se compara con su media en los siete días anteriores tras tres días comparables. Los huecos se indican con s/d.
- Las consultas sin clasificar y las frases de dos palabras repetidas en distintos medios sirven para proponer temas. Revisar los ejemplos antes de ampliar `datos/temas_mercado.json`. Los cambios de configuración reinician la comparación.
- Ocho temas se vinculan a los proyectos del piloto. Se separan las menciones directas de la exposición indirecta y se compara la rentabilidad ajustada de siete acciones con SPY a 5 y 20 sesiones, mediante Yahoo Finance. Son ventanas retrospectivas.
- Una renegociación mencionada en prensa abre una pregunta. Antes de registrar una hipótesis, comparar los documentos originales, las obligaciones de las partes y el efecto económico. El radar no cambia valoraciones ni atribuye causalidad.

### Registro prospectivo

1. Comprobar el proyecto, la contraparte y su papel en `datos/relaciones_ancla.json`. Si falta una relación, documentarla para futuros anuncios. El alta debe ser anterior al día UTC de publicación.
2. En **Actions → Registrar hipótesis de ancla → Run workflow**, seleccionar `main`. Proporcionar el enlace directo, la hora pública con zona horaria y el hecho. Si se desconoce la hora, mantener el caso fuera de la muestra prospectiva.
3. Definir el efecto esperado, una métrica con umbral, periodo, fuente de comprobación, condición de refutación y vencimiento futuro. El formulario comprueba los campos y las fechas. La calidad de la fuente y el criterio económico requieren revisión humana.
4. La ejecución guarda en `datos/hipotesis_ancla/<id>.json` la hora UTC del servidor, la revisión de Git y una copia de la relación. Una segunda ejecución para la misma fuente, ancla y proyecto se rechaza. Si la rama avanza durante el guardado, revisar el fallo y relanzar sin retrotraer la fecha.

El registro mantiene las hipótesis separadas del diario y de los ejemplos retrospectivos. El plazo de evaluación empieza al registrar la hipótesis, nunca en la fecha anterior del anuncio. No se debe cambiar una ficha para adaptarla a información posterior.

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

El radar cuenta entradas que ha podido leer en cada informe. Un cero en coincidencias nuevas se refiere a esas entradas. No mide la cobertura de todas las publicaciones. Una fuente ya revisada para una combinación de proveedor y ancla puede generar una alerta para otra combinación. Las fuentes del piloto retrospectivo quedan excluidas del registro prospectivo. El visor de SEC y los anexos del mismo acceso se agrupan.

El balance cuenta fichas, indica cuántas fuentes distintas se identificaron y señala las compartidas. Dos hipótesis sobre un mismo anuncio pueden describir mecanismos económicos distintos y compartir la reacción bursátil. No deben interpretarse como observaciones independientes. Varias URL también pueden describir el mismo hecho, por lo que sigue siendo necesaria la revisión humana.

Al descargar los precios, el evaluador exige que el proveedor identifique a la empresa como acción y a ambos comparadores como ETF en USD. Una identificación ausente o incompatible deja la comparación incompleta. La idoneidad del sector se comprueba manualmente antes de registrar. No se sustituye el ETF después de conocer los resultados.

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
