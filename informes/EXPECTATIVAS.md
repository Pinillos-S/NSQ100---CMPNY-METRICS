# Crecimiento requerido bajo distintos supuestos · 2027-01-01

¿Qué ventas necesitaría cada empresa dentro de cinco años para que el precio por acción creciera un 10 % anual, sin dividendos?

El escenario central supone un margen neto final del 10 %, un PER final de 20 veces y un número de acciones estable. Son supuestos comunes para explorar sensibilidad. El precio por sí solo no revela qué espera el mercado.

## Escenario central

Millones de USD salvo porcentajes. Cada empresa figura una vez, aunque tenga varios proyectos. La capitalización es orientativa. Se contrasta la captura del monitor con las referencias SEC cuando están disponibles. La fecha es la de captura, no una garantía de cotización de cierre.

| Empresa | Capitalización | Ventas de referencia | Beneficio neto año 5 | Ventas año 5 | Crecimiento anual compuesto |
|---|---:|---:|---:|---:|---:|
| [ELVA](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe.md) | 180,3 | 70,5 (FY2026) | 14,5 | 145,2 | 15,6 % |
| [HUT](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe_crypto_sec.md) | 6.229,0 | 284,0 (4 × trimestre) | 501,6 | 5.015,9 | 77,6 % |
| [IREN](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe_crypto_sec.md) | 5.360,0 | 912,0 (4 × trimestre) | 431,6 | 4.316,2 | 36,5 % |
| [KRMN](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe_sp500.md) | 4.645,0 | 808,0 (4 × trimestre) | 374,0 | 3.740,4 | 35,9 % |
| [RIOT](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe_crypto_sec.md) | 6.378,0 | 724,0 (4 × trimestre) | 513,6 | 5.135,9 | 48,0 % |
| [WOLF](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe.md) | 1.530,0 | 620,0 (4 × trimestre) | 123,2 | 1.232,1 | 14,7 % |
| [WULF](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/fe610fca599c5555530cc1e88e3d7696d158cd7d/informes/informe_crypto_sec.md) | 4.785,0 | 304,0 (4 × trimestre) | 385,3 | 3.853,1 | 66,2 % |

## Sensibilidad del crecimiento anual de ventas

Cada columna cambia un único supuesto frente al escenario central. Un valor negativo significa que el margen y el múltiplo supuestos permitirían alcanzar el objetivo incluso con menores ventas.

| Empresa | Margen 5 % | Central | Margen 20 % | PER 15 | PER 25 | Acciones +5 % anual |
|---|---:|---:|---:|---:|---:|---:|
| ELVA | 32,7 % | 15,6 % | 0,6 % | 22,4 % | 10,5 % | 21,3 % |
| HUT | 104,0 % | 77,6 % | 54,6 % | 88,1 % | 69,8 % | 86,5 % |
| IREN | 56,8 % | 36,5 % | 18,8 % | 44,5 % | 30,5 % | 43,3 % |
| KRMN | 56,1 % | 35,9 % | 18,3 % | 43,9 % | 29,9 % | 42,7 % |
| RIOT | 70,0 % | 48,0 % | 28,8 % | 56,7 % | 41,5 % | 55,4 % |
| WOLF | 31,8 % | 14,7 % | -0,1 % | 21,5 % | 9,7 % | 20,5 % |
| WULF | 90,9 % | 66,2 % | 44,7 % | 76,0 % | 58,9 % | 74,5 % |

## Cómo interpretar las cifras

- Capitalización final = capitalización inicial × (1 + crecimiento anual del precio)⁵ × (1 + aumento anual de acciones)⁵.
- Beneficio atribuible al accionista ordinario = capitalización final / PER final. Ventas requeridas = beneficio / margen neto final.
- El crecimiento anual es la raíz quinta del cociente entre ventas requeridas y ventas de referencia, menos uno. Se calcula antes de redondear.
- Multiplicar por cuatro un trimestre aproxima un ritmo anual y puede distorsionar negocios estacionales. No representa ventas de doce meses observadas.
- El PER exige beneficio positivo al final. Para emisores con pérdidas, alcanzar el margen supuesto requiere además un cambio de rentabilidad. El modelo no comprueba si el capital disponible, la capacidad y los costes permiten ese cambio.
- El margen neto incluye el efecto de intereses e impuestos. No se descuentan otra vez las deudas ni se imputan los importes de los contratos como ventas adicionales. La sensibilidad de acciones no modela el destino de los fondos captados.

## Empresas sin cálculo

- **AZAD** · Pendiente de validar símbolo, moneda y mercado.
- **ONDS** · Faltan datos de mercado en las tres capturas.
- **PEPTIDREAM** · Pendiente de validar símbolo, moneda y mercado.
- **XE** · El monitor no ofrece capitalización.

## Trazabilidad

Los enlaces de cada empresa apuntan a la versión exacta de su monitor. Los precios, acciones y datos contables pueden corresponder a fechas distintas. Las cifras no son estimaciones independientes de valor razonable.
- [ELVA · ventas netas anuales del emisor](https://www.sec.gov/Archives/edgar/data/1844450/000149315226056741/ex99-1.htm).

## Contraste de las acciones en circulación

Se conserva la capitalización de la captura si la diferencia cabe en el redondeo del precio y la capitalización. En caso contrario se usa el precio mostrado por el monitor multiplicado por el saldo documentado. Son referencias históricas, no recuentos en tiempo real ni cifras plenamente diluidas.

| Emisor | Fecha del saldo o ajuste | Acciones | Precio USD | Captura M USD | Usada M USD | Alcance |
|---|---|---:|---:|---:|---:|---|
| [ELVA](https://www.sec.gov/Archives/edgar/data/1844450/000149315226057934/form40f.htm) | 2026-09-30 | 50.235.896 | 3,59 | 123,0 | 180,3 | Portada del 40-F. La tabla de movimientos coincide. El texto del MD&A difiere en una acción. |
| [HUT](https://www.sec.gov/Archives/edgar/data/1964789/000119312526446146/hut-20260930.htm) | 2026-11-02 | 120.037.556 | 51,89 | 6.229,0 | 6.229,0 | Portada del 10-Q. |
| [IREN](https://www.sec.gov/Archives/edgar/data/1878848/000187884826000066/R1.htm) | 2026-10-30 | 424.357.381 | 12,63 | 5.360,0 | 5.360,0 | Clase A de la portada XBRL. No se agregan los dos títulos de clase B. |
| [KRMN](https://www.sec.gov/Archives/edgar/data/2040127/000119312526450476/krmn-20260930.htm) | 2026-11-02 | 132.533.708 | 35,05 | 4.645,0 | 4.645,0 | Portada del 10-Q. |
| [RIOT](https://www.sec.gov/Archives/edgar/data/1167419/000110465926122417/riot-20260930x10q.htm) | 2026-11-02 | 375.183.965 | 17,00 | 6.378,0 | 6.378,0 | Portada del 10-Q. |
| [WOLF](https://www.sec.gov/Archives/edgar/data/895419/000110465926140573/xslSCHEDULE_13G_X02/primary_doc.xml) | 2026-12-18 | 59.303.177 | 25,80 | 1.382,0 | 1.530,0 | Saldo de octubre más acciones emitidas a Micron. Se excluyen 2.883.398 warrants prefinanciados. Estimación parcial. |
| [WULF](https://www.sec.gov/Archives/edgar/data/1083301/000162828026071671/R1.htm) | 2026-11-02 | 501.521.605 | 9,54 | 4.785,0 | 4.785,0 | Portada XBRL del 10-Q. |
