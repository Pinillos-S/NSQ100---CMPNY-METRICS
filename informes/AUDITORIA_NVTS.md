# Navitas Semiconductor · NVTS · 2027-01-01

**Prioridad de seguimiento — comprobar si los pedidos de prueba pasan a producción.** NVIDIA incluye a Navitas entre varios proveedores de silicio de su ecosistema de 800 V. Navitas ha comprometido capital para fabricar componentes. La demanda de un comprador concreto sigue sin cuantificarse.

## Qué se puede atribuir a NVIDIA

| Evidencia | Interpretación |
|---|---|
| NVIDIA identifica a Navitas junto con otros fabricantes | Participación técnica corroborada. Cuota de mercado y exclusividad desconocidas. |
| Navitas describe una placa de 800 V a 12 V con NVIDIA y un diseño con Microchip | Son colaboraciones distintas. Ninguna permite calcular unidades vendidas. |
| En noviembre la dirección comunicó pedidos para sistemas de transición de ±400 V o 800 V | Esperaba aumentar los suministros en el primer semestre de 2027. Falta conocer comprador, importe y entregas de cada programa. |
| Para sistemas nativos de 800 V, un cliente que atiende a grandes operadores encargó pruebas | No se identificó al cliente como NVIDIA. La dirección esperaba producción antes de terminar 2027 y una contribución relevante en 2028. |

Los pedidos mencionados en la conferencia pueden solaparse con la cartera. Se mantienen sin importe en el [catálogo](PROVEEDORES_EMERGENTES.md). Navitas incluye también redes y energía en su categoría de infraestructura de IA.

## X-FAB · Navitas es quien compra

El contrato del 11 de diciembre de 2026 reserva capacidad de fabricación de carburo de silicio en Texas hasta el 31 de diciembre de 2035. No se asigna esa capacidad a una placa o cliente específico. Importes en millones de USD.

| Tramo | M USD | Condición |
|---|---:|---|
| Primero | 25,00 | Incluye 5,00 previos. El efectivo nuevo implícito es 20,00 según el 8-K. |
| Segundo trimestre de 2027 | 25,00 | Fecha prevista, sujeta a hitos de producción. |
| Segundo trimestre de 2028 | 50,00 | Fecha prevista, sujeta a hitos de producción. |

**Exposición por capacidad ociosa.** Quedan 75,00 M sujetos a hitos. Además, Navitas asume costes fijos de capacidad comprometida sin utilizar hasta 15,00 M por año natural. Se descuentan los mismos costes que X-FAB recupere de otro cliente. El tope no representa un gasto previsto.

**Recuperación del anticipo.** Desde el primer trimestre de 2029, la compensación ordinaria trimestral equivale al 30 % del procesamiento elegible de obleas facturado y pagado. Para compensar 100,00 M solo por esta vía harían falta **333,33 M** de procesamiento acumulado. Los cargos por capacidad ociosa quedan excluidos. El cálculo omite posibles créditos por reventa de capacidad, ayudas públicas y liquidación anticipada. La garantía de la matriz de X-FAB cubre obligaciones de devolución específicas. La recuperación íntegra depende de la causa de terminación.

## Ventas, caja y acciones

En nueve meses hasta septiembre, las ventas sumaron 33,12 M (-14,25 % interanual). El tercer trimestre creció un 38,36 %. El distribuidor A concentró el 63 % de las ventas acumuladas. No se identifica al usuario final a partir del distribuidor.

La pérdida operativa fue de 89,33 M y la neta de 299,11 M. Esta última incluye 210,98 M de pérdida por revaloración de obligaciones de pago contingente, ajustada en el estado de flujos.

| Caja consolidada, incluida la restringida | M USD |
|---|---:|
| Inicio de 2026 | 238,60 |
| Explotación | -66,91 |
| Inversión | -7,78 |
| Financiación | 367,93 |
| Cierre de septiembre | 531,84 |

La colocación de acciones en mercado aportó 373,10 M después de costes de emisión, ya incluidos en financiación. Los 531,48 M de caja y equivalentes a septiembre preceden a la adquisición de Claros y al contrato definitivo con X-FAB. No representan la caja actual.

El 6 de octubre, Claros supuso unos 126,00 M de efectivo neto y 6.912.669 acciones. De septiembre al 2 de noviembre, las acciones pasaron de 262.162.970 a 269.507.528. Tras identificar las de Claros, queda una variación neta de 431.889 acciones sin atribuir aquí. Si se emiten las 1.289.869 adicionales por hitos, una posición fija perdería otro 0,48 % de peso relativo sobre la base de noviembre, manteniendo lo demás constante.

## Próximas comprobaciones

1. Cierre de 2026 · separar ingresos de centros de datos, redes y adquisición de Claros. Contrastar caja y anticipos con los pagos comunicados.
2. Primer semestre de 2027 · buscar entregas, aceptación y cobros de los sistemas de transición. Verificar por separado el segundo tramo de X-FAB.
3. Cierre de 2027 · contrastar fabricación en serie de 800 V nativos con los pedidos de prueba. Si se retrasa, revisar capacidad ociosa y plazos de recuperación.

- [NVIDIA · proveedores de silicio](https://developer.nvidia.com/blog/building-the-800-vdc-ecosystem-for-efficient-scalable-ai-factories/)
- [Navitas · resultados y placa de 800 V a 12 V](https://www.sec.gov/Archives/edgar/data/1821769/000162828026069489/exhibit991-navitassemicond.htm)
- [Conferencia del 3 de noviembre · página 6](https://ir.navitassemi.com/static-files/6470d1c3-dce4-4da5-9fa9-e99e4d2bb480#page=6)
- [10-Q · septiembre de 2026, incluida la nota 16](https://www.sec.gov/Archives/edgar/data/1821769/000162828026069551/nvts-20260930.htm)
- [8-K · acuerdo con X-FAB](https://www.sec.gov/Archives/edgar/data/1821769/000110465926137088/tm2631838d1_8k.htm)
- [Contrato · apartados 4, 5 y 6](https://www.sec.gov/Archives/edgar/data/1821769/000110465926137088/tm2631838d1_ex10-1.htm)

Reproducir con `python -m herramientas.auditoria_nvts`.
