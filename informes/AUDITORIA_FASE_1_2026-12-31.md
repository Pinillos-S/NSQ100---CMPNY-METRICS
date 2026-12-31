# Fase 1 · Auditoría del 31 de diciembre de 2026

**Sin altas recomendadas por el cruce histórico.** Las ocho coincidencias sin vínculo proceden de tres presentaciones de WOLF. No justifican registrar obligaciones futuras nuevas. Quedan 49 accesos sin clasificar y cuatro fichas por auditar. Esta revisión no modifica el diario, las fechas ni las decisiones.

## Alcance reproducible

La [ejecución histórica](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/actions/runs/52978240606) partió de 99 identificadores vistos en la versión `f11d4485b836ac16b2bdd5810346b939e2b04460`. Los índices recientes localizaron 31 de ELVA, 9 de IREN y 10 de WOLF. El lector completó los 50 sin incidencias. La tabla final conserva las referencias aunque caduque el artefacto. Una lectura completa acredita que el lector procesó los documentos, sin garantizar que reconozca cada obligación.

Para evaluar los 49 restantes, cruzar los identificadores originales con los índices históricos de los emisores, conservar la justificación de cada exclusión y reintentar los documentos inaccesibles. No asignar el emisor por el prefijo del acceso ni borrar el historial de vistos.

## WOLF · revisión de las coincidencias

| Fecha de presentación | Fragmentos | Decisión y evidencia |
|---|---:|---|
| [09/03](https://www.sec.gov/Archives/edgar/data/895419/000119312526098608/d113382dex991.htm) | 3 | Renesas. Las aprobaciones ya se habían recibido. El texto explica la reclasificación contable y qué habría ocurrido si las autorizaciones no hubieran llegado. |
| [26/03](https://www.sec.gov/Archives/edgar/data/895419/000119312526126483/d916941dex991.htm) | 2 | La colocación y el anexo describen la misma operación. Los dos millones de warrants prefinanciados originales permiten ejercer a 0,01 USD por acción a elección del titular. Verificar el saldo en [información financiera posterior](https://www.sec.gov/Archives/edgar/data/895419/000089541926000030/R24.htm) antes de estimar dilución. No hay fecha de ejercicio obligatoria en los fragmentos. |
| [09/06](https://www.sec.gov/Archives/edgar/data/895419/000119312526263792/d298553dex991.htm) | 3 | Repite el hecho de marzo sobre Renesas. Dos fragmentos son idénticos y el tercero difiere en puntuación y espaciado. |

Estas presentaciones tampoco resuelven el expediente posterior de Micron.

## Cuatro fichas por auditar

El [registro del corte](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/e284ea636ee94b494d836865352f445829438b33/datos/compromisos.json) contiene 22 fichas, con 8 activas, 4 por auditar y 10 descartadas. Las cuatro pendientes carecen de condiciones estructuradas y anotaciones de decisión.

- **KRMN-2027-03-15.** Usar el 15 de marzo como revisión interna. El [10-Q del tercer trimestre](https://www.sec.gov/Archives/edgar/data/2040127/000119312526450476/krmn-20260930.htm) documenta la remediación en curso. Comprobar por separado la conclusión sobre control interno en el 10-K, el flujo de caja libre anual y la deuda. Definir la fórmula y el límite de deuda antes de evaluar.
- **SKY-2027-03-31.** Fijar numerador, denominador, fuente y un único umbral para la cobertura ALM. Para USDS hacen falta serie, fecha base y ventana de crecimiento. El [mecanismo de conversión PSM](https://sky.money/blog/what-is-the-peg-stability-module) por sí solo no mide la cobertura.
- **XE-2027-03-31.** Separar la continuidad de ARDP con Dow de la decisión final de inversión de Vistra y Amazon. El [anuncio sobre Beaver Valley](https://www.sec.gov/Archives/edgar/data/1692819/000114036126048913/ef20088225_ex99-1.htm) acredita un estudio de viabilidad. Exigir evidencia independiente de financiación y de aprobación de la inversión.
- **ONDS-099531.** El campo de descripción está vacío. El [8-K](https://www.sec.gov/Archives/edgar/data/1646188/000121390026099531/ea0304980-8k_ondas.htm) confirma que Ondas adquirió GATE y Bron el 14/09/2026. La contraprestación la paga Ondas. El [contrato](https://www.sec.gov/Archives/edgar/data/1646188/000121390026099531/ea030498001ex2-1.htm) separa 2 M USD intermedios y 20,5 M USD sujetos a ajustes y depósito en garantía. Revisar este último tramo el **14/06/2027**, nueve meses tras el cierre. Distinguir transferencia al depósito, entrega final al vendedor y pago variable por resultados. Antes de activar la ficha, comprobar las retenciones y la modalidad efectiva de pago.

## Revisiones prioritarias

1. WOLF-500457 conserva el 18/12/2026. El 28/02 del diario es una estimación. Contrastar cobros de Micron y amortización con documentación posterior.
2. RIOT-2026-12-31 y WULF-080583 llegan a su fecha de revisión. Buscar evidencia de pago o prórroga del puente de Rockdale y de cobro del segundo tramo de Abernathy, respectivamente. El calendario por sí solo no resuelve los expedientes.
3. El [monitor de criptoactivos](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/actions/runs/52978264379) terminó en v1.4.1. SKY mostró datos al contado de Binance y Coinbase. Binance Futures devolvió HTTP 451. Registrar esa fuente como indisponible y evitar interpretar su ausencia como volumen cero.

## Registro de lecturas

| Empresa | Fecha | Formulario | Acceso SEC | Documentos leídos | Coincidencias | Diario |
|---|---|---|---|---:|---:|---|
| ELVA | 2026-01-21 | 6-K | [0001654954-26-000517](https://www.sec.gov/Archives/edgar/data/1844450/000165495426000517/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-02-12 | 6-K | [0001654954-26-001163](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001163/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-02-13 | 6-K | [0001654954-26-001206](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001206/elva_6k.htm) | 6 | 0 | sin vínculo |
| ELVA | 2026-02-23 | 6-K | [0001654954-26-001449](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001449/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-02-23 | 6-K | [0001654954-26-001451](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001451/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-02-24 | 6-K | [0001654954-26-001496](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001496/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-02-26 | 6-K | [0001654954-26-001587](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001587/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-03-03 | 6-K | [0001654954-26-001803](https://www.sec.gov/Archives/edgar/data/1844450/000165495426001803/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-04-15 | 6-K | [0001654954-26-003525](https://www.sec.gov/Archives/edgar/data/1844450/000165495426003525/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-05-06 | 6-K | [0001654954-26-004397](https://www.sec.gov/Archives/edgar/data/1844450/000165495426004397/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-05-15 | 6-K | [0001654954-26-004916](https://www.sec.gov/Archives/edgar/data/1844450/000165495426004916/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-05-15 | 6-K | [0001654954-26-004927](https://www.sec.gov/Archives/edgar/data/1844450/000165495426004927/elva_6k.htm) | 5 | 0 | sin vínculo |
| ELVA | 2026-05-27 | 6-K | [0001654954-26-005378](https://www.sec.gov/Archives/edgar/data/1844450/000165495426005378/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-07-15 | 6-K | [0001753926-26-001171](https://www.sec.gov/Archives/edgar/data/1844450/000175392626001171/g085809_6k.htm) | 4 | 2 | ELVA-001171 |
| ELVA | 2026-07-30 | 6-K | [0001654954-26-006991](https://www.sec.gov/Archives/edgar/data/1844450/000165495426006991/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-08-05 | 6-K | [0001654954-26-007285](https://www.sec.gov/Archives/edgar/data/1844450/000165495426007285/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-08-06 | 6-K | [0001654954-26-007331](https://www.sec.gov/Archives/edgar/data/1844450/000165495426007331/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-08-11 | 6-K | [0001654954-26-007467](https://www.sec.gov/Archives/edgar/data/1844450/000165495426007467/elva_6k.htm) | 6 | 2 | ELVA-007467 |
| ELVA | 2026-08-24 | 6-K | [0001654954-26-007811](https://www.sec.gov/Archives/edgar/data/1844450/000165495426007811/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-10-05 | 6-K | [0001753926-26-001897](https://www.sec.gov/Archives/edgar/data/1844450/000175392626001897/g085981_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-10-08 | 6-K | [0001753926-26-001919](https://www.sec.gov/Archives/edgar/data/1844450/000175392626001919/g085988_6k.htm) | 3 | 0 | sin vínculo |
| ELVA | 2026-10-14 | 6-K | [0001654954-26-008942](https://www.sec.gov/Archives/edgar/data/1844450/000165495426008942/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-10-28 | 6-K | [0001654954-26-009178](https://www.sec.gov/Archives/edgar/data/1844450/000165495426009178/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-11-02 | 6-K | [0001654954-26-009338](https://www.sec.gov/Archives/edgar/data/1844450/000165495426009338/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-11-12 | 6-K | [0001654954-26-009672](https://www.sec.gov/Archives/edgar/data/1844450/000165495426009672/elva_6k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-11-30 | 6-K | [0001493152-26-054620](https://www.sec.gov/Archives/edgar/data/1844450/000149315226054620/form6-k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-12-02 | 6-K | [0001493152-26-054907](https://www.sec.gov/Archives/edgar/data/1844450/000149315226054907/form6-k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-12-09 | 6-K | [0001493152-26-055918](https://www.sec.gov/Archives/edgar/data/1844450/000149315226055918/form6-k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-12-09 | 6-K | [0001493152-26-055969](https://www.sec.gov/Archives/edgar/data/1844450/000149315226055969/form6-k.htm) | 2 | 0 | sin vínculo |
| ELVA | 2026-12-15 | 6-K | [0001493152-26-056741](https://www.sec.gov/Archives/edgar/data/1844450/000149315226056741/form6-k.htm) | 2 | 1 | ELVA-056741 |
| ELVA | 2026-12-15 | 6-K | [0001493152-26-056780](https://www.sec.gov/Archives/edgar/data/1844450/000149315226056780/form6-k.htm) | 2 | 0 | sin vínculo |
| IREN | 2026-03-04 | 8-K | [0001140361-26-007905](https://www.sec.gov/Archives/edgar/data/1878848/000114036126007905/ny20064909x3_8k.htm) | 2 | 2 | IREN-007905 |
| IREN | 2026-03-04 | 8-K | [0001140361-26-007919](https://www.sec.gov/Archives/edgar/data/1878848/000114036126007919/ny20064909x2_8k.htm) | 1 | 0 | sin vínculo |
| IREN | 2026-05-11 | 8-K | [0001140361-26-020370](https://www.sec.gov/Archives/edgar/data/1878848/000114036126020370/ef20072983_8k.htm) | 2 | 0 | sin vínculo |
| IREN | 2026-05-12 | 8-K | [0001140361-26-020669](https://www.sec.gov/Archives/edgar/data/1878848/000114036126020669/ef20073131_8k.htm) | 2 | 0 | sin vínculo |
| IREN | 2026-05-14 | 8-K | [0001140361-26-021285](https://www.sec.gov/Archives/edgar/data/1878848/000114036126021285/ef20073507_8k.htm) | 3 | 0 | sin vínculo |
| IREN | 2026-05-26 | 8-K | [0001878848-26-000030](https://www.sec.gov/Archives/edgar/data/1878848/000187884826000030/iren-20260519.htm) | 1 | 1 | IREN-000030 |
| IREN | 2026-06-01 | 8-K | [0001140361-26-023427](https://www.sec.gov/Archives/edgar/data/1878848/000114036126023427/ef20075181_8k.htm) | 1 | 1 | IREN-023427 |
| IREN | 2026-08-04 | 8-K | [0001140361-26-031053](https://www.sec.gov/Archives/edgar/data/1878848/000114036126031053/ny20079234x2_8k.htm) | 2 | 0 | sin vínculo |
| IREN | 2026-08-13 | 8-K | [0001140361-26-032638](https://www.sec.gov/Archives/edgar/data/1878848/000114036126032638/ef20080141_8k.htm) | 2 | 0 | sin vínculo |
| WOLF | 2026-01-30 | 8-K | [0001193125-26-030582](https://www.sec.gov/Archives/edgar/data/895419/000119312526030582/d39825d8k.htm) | 2 | 0 | sin vínculo |
| WOLF | 2026-03-09 | 8-K | [0001193125-26-098608](https://www.sec.gov/Archives/edgar/data/895419/000119312526098608/d113382d8k.htm) | 2 | 3 | sin vínculo |
| WOLF | 2026-03-19 | 8-K | [0001193125-26-116036](https://www.sec.gov/Archives/edgar/data/895419/000119312526116036/d75349d8k.htm) | 5 | 0 | sin vínculo |
| WOLF | 2026-03-26 | 8-K | [0001193125-26-126483](https://www.sec.gov/Archives/edgar/data/895419/000119312526126483/d916941d8k.htm) | 2 | 2 | sin vínculo |
| WOLF | 2026-06-09 | 8-K | [0001193125-26-263792](https://www.sec.gov/Archives/edgar/data/895419/000119312526263792/d298553d8k.htm) | 2 | 3 | sin vínculo |
| WOLF | 2026-07-29 | 8-K | [0000895419-26-000042](https://www.sec.gov/Archives/edgar/data/895419/000089541926000042/wolfspeed-20260728.htm) | 1 | 0 | sin vínculo |
| WOLF | 2026-09-16 | 8-K | [0001193125-26-393237](https://www.sec.gov/Archives/edgar/data/895419/000119312526393237/d45459d8k.htm) | 2 | 3 | WOLF-393237 |
| WOLF | 2026-10-07 | 8-K | [0001193125-26-416987](https://www.sec.gov/Archives/edgar/data/895419/000119312526416987/d122407d8k.htm) | 2 | 1 | WOLF-416987 |
| WOLF | 2026-10-28 | 8-K | [0000895419-26-000070](https://www.sec.gov/Archives/edgar/data/895419/000089541926000070/wolfspeed-20261027.htm) | 1 | 0 | sin vínculo |
| WOLF | 2026-12-17 | 8-K | [0001193125-26-500457](https://www.sec.gov/Archives/edgar/data/895419/000119312526500457/d77365d8k.htm) | 3 | 4 | WOLF-500457 |
