# Market Analysis

**¿Qué empresas pueden convertir una tendencia de mercado o un contrato anunciado en caja para sus accionistas?** Market Analysis reúne documentos, sigue proyectos y contrasta lo que las empresas pueden ejecutar con el crecimiento que exigiría su valoración bajo distintos supuestos.

[Análisis integrado](informes/ANALISIS_INTEGRADO.md) · [Mapa de relaciones](informes/RELACIONES_ANCLA.md) · [Próximos hitos](informes/MATERIALIZACION_ANCLA.md) · [Guía de operación](GUIA_OPERATIVA.md)

## Por dónde empezar

El piloto del **1 de enero de 2027** cubre **11 empresas, 14 proyectos y 18 relaciones** entre proyectos y contrapartes. El análisis financiero integrado abarca **7 empresas** con datos comparables. Los informes tienen fecha de corte y pueden reflejar periodos distintos.

| Si quieres saber… | Empieza por… | Qué comprobar |
|---|---|---|
| Qué investigar primero | [Análisis integrado](informes/ANALISIS_INTEGRADO.md) | Qué hecho pendiente podría cambiar la conclusión de cada empresa |
| Quién depende de quién | [Relaciones](informes/RELACIONES_ANCLA.md) y [exposición económica](informes/EXPOSICION_ECONOMICA.md) | Si la contraparte actúa como cliente, financiador o garante y qué importe está comprometido |
| Cuánto podría aportar un proyecto al proveedor | [Dell y Jacobs](informes/MATERIALIDAD_PROVEEDORES.md) | Comparar ventas, beneficio, cartera y capitalización. Reproducir el corte con `python -m herramientas.materialidad_proveedores` |
| Qué escala tienen River Bend, Kilby y el suministro de AZAD | [Energía e infraestructura](informes/PROVEEDORES_ENERGIA.md) | Distinguir umbrales, pedidos y entregas. Reproducir con `python -m herramientas.proveedores_energia` |
| Qué proveedores quedan por investigar | [Buscador de proveedores](informes/PROVEEDORES_EMERGENTES.md) | Revisar importe atribuible, concentración de clientes, caja y riesgo de dilución |
| Qué se ha verificado del pedido de WOODMAN | [Auditoría de SuperX](informes/AUDITORIA_SUPX.md) | Distinguir anticipo, entrega, ingresos, rentabilidad y dilución. Reproducir con `python -m herramientas.auditoria_supx` |
| Qué aporta Apex AI a SuperX | [Apex AI y SuperX](informes/AUDITORIA_APEX_AI.md) | Separar control, participación económica y anticipos. Reproducir con `python -m herramientas.auditoria_apex` |
| Qué cubren los mínimos de TSS | [Auditoría de TSS](informes/AUDITORIA_TSSI.md) | Distinguir cuota fija, volumen y margen. Reproducir con `python -m herramientas.auditoria_tssi` |
| Qué financia Opus Bloom | [Auditoría de Tecogen](informes/AUDITORIA_TGEN.md) | Distinguir financiación, pedidos y caja. Reproducir con `python -m herramientas.auditoria_tgen` |
| Qué proveedor investigar primero | [SuperX, TSS y Tecogen](informes/COMPARATIVA_EMERGENTES.md) | Comparar evidencia comercial, márgenes y flujo operativo. Reproducir con `python -m herramientas.comparar_emergentes` |
| Qué compra Google en Mammoth Solar | [Auditoría de Eos](informes/AUDITORIA_EOSE.md) | Distinguir ventas vinculadas, caja, créditos fiscales y dilución. Reproducir con `python -m herramientas.auditoria_eose` |
| Qué implica la colaboración de Navitas con NVIDIA | [Auditoría de Navitas](informes/AUDITORIA_NVTS.md) | Distinguir pruebas, producción y capacidad contratada con X-FAB. Reproducir con `python -m herramientas.auditoria_nvts` |
| Qué debe entregar Applied Optoelectronics | [Auditoría de AAOI](informes/AUDITORIA_AAOI.md) | Separar compromisos, capacidad, cobros y financiación. Reproducir con `python -m herramientas.auditoria_aaoi` |
| Qué margen y caja generan Powell y AAON | [Auditoría conjunta](informes/AUDITORIA_POWL_AAON.md) | Comparar nueve meses y separar pedidos, marcas y segmentos. Reproducir con `python -m herramientas.auditoria_powl_aaon` |
| Qué crecimiento exigirían las valoraciones de los ocho proveedores | [Comparativa y escenarios](informes/OCHO_PROVEEDORES.md) | Ventas de doce meses, caja y efecto de nuevas emisiones. Reproducir con `python -m herramientas.ocho_proveedores` |
| Cómo cambia el valor por acción según la ejecución | [24 escenarios individuales](informes/ESCENARIOS_PROVEEDORES.md) | Ventas de 2027, márgenes, financiación y valoración en 2031. Reproducir con `python -m herramientas.escenarios_proveedores` |
| Cómo cambia el orden de los ocho proveedores | [Comparación por acción](informes/COMPARACION_PROVEEDORES.md) | Rentabilidad anual condicional y posición en nueve variantes de financiación. Reproducir con `python -m herramientas.comparacion_proveedores` |
| Cuándo compensa el riesgo | [Umbrales por acción](informes/RIESGO_PROVEEDORES.md) | Peso favorable mínimo bajo distintas condiciones de financiación y reglas de calibración |
| Cuánta financiación haría falta | [Liquidez y dilución](informes/LIQUIDEZ_PROVEEDORES.md) | Prueba mensual desde el balance de cada proveedor hasta diciembre de 2027 |
| Qué previsiones cumplieron los proveedores | [Historial de ejecución](informes/EJECUCION_PROVEEDORES.md) | Ventas, márgenes, revisiones, hitos y financiación. Reproducir con `python -m herramientas.ejecucion_proveedores` |
| Qué tendría que cambiar para justificar el precio | [Sensibilidad de ocho proveedores](informes/SENSIBILIDAD_PROVEEDORES.md) | Umbrales de ventas, crecimiento y margen con 384 combinaciones de ejecución, financiación y PER |
| Qué empresas ganan atención | [Cruce de ocho proveedores](informes/CRUCE_PROVEEDORES.md) | Valoración fija, rendimiento frente a SPY, prensa, Trends e hitos |
| Qué se ha cumplido | [Compromisos](informes/COMPROMISOS.md) y [materialización](informes/MATERIALIZACION_ANCLA.md) | Contrato, financiación, ejecución, dilución y próxima comprobación |
| Qué crecimiento exige el precio | [Expectativas](informes/EXPECTATIVAS.md), [escenarios](informes/ESCENARIOS_EMPRESA.md) y [viabilidad](informes/VIABILIDAD_CRECIMIENTO.md) | Cómo cambian las ventas necesarias con el margen, el múltiplo y las nuevas acciones |
| Cuánto dinero puede llegar a la matriz | [Liquidez](informes/LIQUIDEZ.md), [financiación](informes/FINANCIACION_PROYECTOS.md) y [caja de proyectos](informes/CAJA_PROYECTOS.md) | Qué queda después de la inversión, las restricciones y el servicio de la deuda |

## Cómo se investiga una oportunidad

Hay dos puntos de partida. Un documento puede revelar una obligación concreta. Una tendencia puede sugerir dónde buscar beneficiarios. En ambos casos hace falta identificar **el proyecto, la contraparte y el mecanismo económico**.

Por ejemplo, una empresa **ancla** es una contraparte cuya decisión puede afectar al proyecto de otra empresa. Que Microsoft anuncie más inversión en IA puede justificar revisar IREN. Para atribuirle ingresos adicionales hay que identificar qué parte del anuncio afecta a Horizon, qué equipos se han aceptado y cuándo se cobran los servicios.

El [modelo de Horizon 1–4](informes/IREN_HORIZON.md) muestra por qué importa esa distinción. En el escenario central, el EBITDA estimado de cinco años queda 555 millones de USD por debajo de la inversión inicial, antes de intereses, impuestos y gastos corporativos. El valor de reutilizar o vender los equipos al final del contrato puede cambiar la conclusión. Es un supuesto del modelo para ese contrato, no una pérdida observada de IREN.

En RIOT, el recorrido va desde [las rentas y la deuda de cada instalación](informes/RIOT_INFRAESTRUCTURA.md) hasta [la suma de partes de la empresa](informes/RIOT_SOTP.md). El [contraste de ejecución](informes/CONTRASTE_EJECUCION.md) permite comprobar cuánto del crecimiento requerido podría explicar un proyecto sin contar dos veces las ventas.

## Estado y hoja de ruta

[Hoja de ruta](ROADMAP.md) · [Estado](PROJECT_STATE.md) · [Tareas](BACKLOG.md) · [Decisiones](DECISIONS.md) · [Cambios](CHANGELOG.md)

El [descubrimiento](informes/CIERRE_FASE_1_2026-12-31.md) y la investigación tienen un corte documentado para el piloto. La fase 3 estudia viabilidad financiera y valoración. En paralelo, la fase 4 recoge [narrativas](informes/NARRATIVAS.md) e [historial](datos/historial_narrativas.json). El registro prospectivo está disponible para validar hipótesis antes de automatizar una clasificación.

### Cómo interpretar una narrativa

El piloto conecta ocho temas con los proyectos y recoge también consultas y expresiones fuera del catálogo. Para investigar una posible mejora contractual, compara el acuerdo anterior con la modificación y revisa anticipos, garantías, plazos, penalizaciones y obligaciones nuevas. Registra quién recibe el beneficio y qué entrega a cambio. El aumento de búsquedas también puede reflejar preocupación. La coincidencia temporal por sí sola no demuestra causalidad.

## Rutina de revisión

1. **Tras cada ejecución**, abre el resumen de GitHub Actions y comprueba las fuentes disponibles. Los flujos de Nasdaq, S&P 500 y Crypto SEC muestran avisos de hitos y coincidencias entre partes. Si falta una fuente, queda un hueco de cobertura.
2. **Ante un aviso**, verifica la entidad, el carril y el documento original. Distingue la fecha pública de la hora de captura. Consulta los [acontecimientos retrospectivos](informes/EVENTOS_ANCLA.md) para reconocer antecedentes.
3. **Si cambia un proyecto**, añade una revisión al historial y conserva la anterior. Si el resultado sigue abierto y cumple los requisitos, [registra una hipótesis](#registro-prospectivo) con criterios medibles.
4. **Al vencimiento**, contrasta la evidencia con los criterios originales. La [guía de operación](GUIA_OPERATIVA.md) explica cómo cerrar la ficha, interpretar los precios y reproducir los informes.

### De una mención a una hipótesis

Los tres monitores documentales guardan indicios en `datos/indicios_<monitor>.json`. Por ejemplo, el barrido del 31 de diciembre de 2026 detectó una mención conjunta de Micron y Wolfspeed. La relación ya figuraba en el registro y el titular no acreditaba un contrato nuevo.

Cada monitor evita repetir la misma combinación de fuente y partes. Los anexos del mismo acceso SEC cuentan como una sola fuente. Distintos enlaces, especialmente los de agregadores, pueden describir el mismo hecho. Antes de registrar una hipótesis hay que revisar el documento original, contrastarlo con los antecedentes y comprobar que el resultado sigue abierto.

### Radar de narrativas de EE. UU.

El flujo **Radar de narrativas** toma una muestra diaria a las 12:37 UTC y admite ejecución manual en main. También se puede ejecutar con `python -m herramientas.narrativas`. Para inspeccionar las fuentes sin escribir en el historial ni sustituir el informe, usa `python -m herramientas.narrativas --vista-previa`. Una vista previa puede tener cobertura parcial. Consulta el [informe diario](informes/NARRATIVAS.md) y el [historial](datos/historial_narrativas.json). Se conserva una muestra por día UTC durante 90 días. Una repetición con menos fuentes del mismo día no reemplaza la muestra.

- Google Trends señala picos de interés. Contamos las consultas coincidentes y los días en que aparecen durante la última semana. Se pueden perder picos entre capturas. No mide aprobación ni el volumen total de búsquedas.
- Google News aporta titulares de negocios y tecnología de las últimas 24 horas. Se eliminan títulos idénticos normalizados. La cuota de cada tema se compara con su media en los siete días anteriores tras tres días comparables. Los huecos se indican con s/d.
- Las consultas sin clasificar y las frases de dos palabras repetidas en distintos medios sirven para proponer temas. Revisar los ejemplos antes de ampliar `datos/temas_mercado.json`. Los cambios de configuración reinician la comparación.
- Ocho temas se vinculan a los proyectos del piloto. Se separan las menciones directas de la exposición indirecta y se compara la rentabilidad ajustada de las siete acciones iniciales y los ocho proveedores con SPY a 5 y 20 sesiones, mediante Yahoo Finance. Son ventanas retrospectivas. El cruce se regenera con `python -m herramientas.cruce_proveedores` tras actualizar el radar. Compara dos semanas completas de prensa y conserva la valoración original.
- Una renegociación mencionada en prensa abre una pregunta. Antes de registrar una hipótesis, comparar los documentos originales, las obligaciones de las partes y el efecto económico. El radar no cambia valoraciones ni atribuye causalidad.

#### Cómo leer las dos muestras de prensa

La **prensa general** permite observar qué temas ganan espacio sin pedirle al buscador que los incluya. La trayectoria experimental usa seis días UTC consecutivos con las mismas secciones y configuración. Cuenta los días con al menos dos medios distintos en cada bloque de tres días. Un bloque tiene presencia sostenida si cumple ese mínimo al menos dos días.

| Bloque anterior | Bloque reciente | Lectura |
|---|---|---|
| Sin presencia sostenida | Con presencia sostenida | Emergente en la muestra |
| Con presencia sostenida | Con presencia sostenida | Persistente |
| Con presencia sostenida | Sin presencia sostenida | Menor presencia |
| Sin presencia sostenida | Sin presencia sostenida | Sin continuidad |

Las clasificaciones de seis y catorce días exigen capturas separadas entre 18 y 30 horas. La tolerancia de seis horas es experimental. En el [cruce semanal](informes/CRUCE_PROVEEDORES.md) se requieren las dos secciones y cuatro de siete días con al menos dos medios para considerar sostenida la presencia. La entrada o la salida debe coincidir con el signo de la variación de cuota. Si discrepan, se informa de señales mixtas. El recuento de Trends y el contraste descriptivo de hoy con días sueltos permanecen separados de estas clasificaciones.

Una base incompleta impide clasificar. Las ventanas de 24 horas pueden solaparse y varios medios pueden repetir una noticia. Los umbrales son exploratorios. No indican la etapa de un ciclo bursátil.

Las **búsquedas dirigidas** consultan Google News por tema y alias de las empresas vinculadas. El radar vuelve a comprobar cada titular y separa las menciones del tema, de las empresas y de ambos juntos. Los adicionales excluyen títulos normalizados ya vistos en prensa general. Si la consulta falla o no devuelve entradas recientes válidas se muestra s/d. El historial conserva todos los titulares dirigidos con mención empresarial desde la incorporación de este control y hasta tres ejemplos por tema. Las fichas de opciones o series históricas identificadas mediante palabras clave cuentan dentro del total bruto y se desglosan aparte. Los indicios de cambios comerciales se etiquetan por procedencia y requieren revisión. Los titulares dirigidos quedan fuera de la cuota, la trayectoria y el descubrimiento de expresiones generales.

#### Exposición indirecta

El radar cruza un tema y una contraparte en el mismo titular, tanto en la prensa general como en las búsquedas dirigidas. Si el proveedor no aparece por sus alias, muestra el proyecto que conviene verificar, el papel contractual de la contraparte y la fuente de la relación. Se agrupan títulos normalizados idénticos. Un mismo anuncio puede apuntar a varios proyectos. La detección por palabras puede confundir entidades, negaciones o negocios ajenos.

El piloto también busca centros de datos junto a turbinas de gas o energía nuclear. Sin contraparte identificada, el cruce solo aporta contexto sectorial. Antes de registrar una hipótesis hay que verificar el emplazamiento, el adjudicatario y el alcance del contrato. Consulta la [revisión de la primera muestra dirigida](informes/REVISION_NARRATIVAS_2027-01-01.md).

#### Cadenas de suministro de IA

Consulta el [mapa de Kilby, Horizon y River Bend](informes/CADENAS_IA.md). El radar contrasta los titulares disponibles con [reglas por proyecto](datos/cadenas_ia.json). Si identifica un proyecto concreto, descarta las rutas incompatibles basadas solo en una contraparte común. Sin una coincidencia específica, marca el proyecto como pendiente de identificar. Los proveedores proceden de documentos anteriores y pueden no aparecer en el titular.

El informe señala qué símbolos faltan en la clasificación y conserva los cruces en `cadenas_ia` dentro del historial. No genera altas, notas ni hipótesis. Las nuevas reglas no alteran las cuotas de prensa general.

#### Descubrimiento de proveedores

El corte del 1 de enero de 2027 incluye ocho proveedores en seguimiento. A SuperX, TSS y Tecogen se añaden Powell Industries (distribución eléctrica), Applied Optoelectronics (óptica), AAON (refrigeración líquida), Eos Energy (almacenamiento) y Navitas (semiconductores de potencia). Solo se calculan ratios de pedido cuando se identifica una orden con importe propio.

El [piloto](informes/PROVEEDORES_EMERGENTES.md) combina dos pasos. El radar diario busca anuncios de contratos en los titulares en inglés de las consultas dirigidas. Identifica posibles emisores por el texto anterior a verbos como *wins* o *secures*. También recoge las citas de terceros de 8-K y 6-K en los archivos de indicios, agrupando anexos del mismo acceso y ancla. La sección de proveedores y el historial separan estas pistas sin verificar de las fichas documentadas. La coincidencia de nombre puede fallar. Un comprador puede aparecer como proveedor.

Para incorporar una pista, comprobar la identidad y el CIK, abrir el contrato y separar pedidos individuales, cifras agregadas y oportunidades. Documentar la capitalización en USD y la fecha en [el catálogo](datos/proveedores_emergentes.json). La primera selección es manual. El filtro excluye símbolos ya registrados, capitalizaciones sin dato o posteriores al corte y capturas con más de siete días de antigüedad respecto al corte. El límite exploratorio de 10.000 M USD incluye microcapitalizaciones. No se actualizan automáticamente precios ni estados financieros.

Ejecutar `python -m herramientas.buscar_proveedores` para consultar la selección o añadir `--max-musd 2000` para limitar el tamaño. El seguimiento diario cuenta menciones de los alias en prensa general y Trends por separado. Estas cifras miden presencia en la muestra, sin puntuar ni dar de alta a ninguna empresa.

### Registro prospectivo

1. Comprobar el proyecto, la contraparte y su papel en `datos/relaciones_ancla.json`. Si falta una relación, documentarla para futuros anuncios. El alta debe ser anterior al día UTC de publicación.
2. En **Actions → Registrar hipótesis de ancla → Run workflow**, seleccionar `main`. Proporcionar el enlace directo, la hora pública con zona horaria y el hecho. Si se desconoce la hora, mantener el caso fuera de la muestra prospectiva.
3. Definir el efecto esperado, una métrica con umbral, periodo, fuente de comprobación, condición de refutación y vencimiento futuro. El formulario comprueba los campos y las fechas. La calidad de la fuente y el criterio económico requieren revisión humana.
4. La ejecución guarda en `datos/hipotesis_ancla/<id>.json` la hora UTC del servidor, la revisión de Git y una copia de la relación. Una segunda ejecución para la misma fuente, ancla y proyecto se rechaza. Si la rama avanza durante el guardado, revisar el fallo y relanzar sin retrotraer la fecha.

El registro mantiene las hipótesis separadas del diario y de los ejemplos retrospectivos. El plazo de evaluación empieza al registrar la hipótesis, nunca en la fecha anterior del anuncio. No se debe cambiar una ficha para adaptarla a información posterior.

## Criterios para interpretar los resultados

- **Prioridad de investigación** indica qué conviene comprobar antes. La IA ayuda a revisar documentos y contrastar escenarios. La decisión de inversión sigue en manos de la persona que investiga.
- **Cierre de cada auditoría.** En la misma sesión, investigar también las dudas detectadas, contrastar las fuentes del emisor con las de las contrapartes cuando se identifiquen y revisar documentos posteriores hasta la fecha de corte. Entregar un único informe final con cálculos y fuentes. Para cada cuestión sin resolver, explicar qué se consultó y distinguir entre información no localizada, fuentes contradictorias y hechos futuros.
- **Un dato desconocido** se conserva sin valor. Una fecha de revisión alcanzada exige comprobar el avance. Por sí sola no demuestra incumplimiento.
- **Un escenario** depende de sus supuestos. El objetivo histórico de estudiar movimientos del 15–20 % y el supuesto del 10 % anual usado en el análisis integrado responden a preguntas distintas. Ninguno representa una rentabilidad esperada.
- **La ventaja de inversión sigue sin demostrarse.** Las reglas automáticas de entrada y salida ensayadas no acreditaron una ventaja. Los casos retrospectivos sirven para diseñar preguntas. La evaluación exige registrar hipótesis antes de conocer el resultado y conservar también los fallos y los casos no concluyentes.
