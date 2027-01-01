# RIOT · ¿Cuánto efectivo dejan los alquileres de centros de datos?

1 de enero de 2027 · Millones de USD. Importes por proyecto antes de impuestos, estructura corporativa, reservas y distribuciones. Se excluyen minería, ventas de bitcoin, opciones de renovación y valor de reventa.

## Quién asume el riesgo de obsolescencia

En Corsicana el cliente instala, posee y opera los módulos y el cómputo. Asume el consumo eléctrico y paga la renta de la capacidad entregada aunque no la utilice. RIOT construye las plataformas, conserva y mantiene la infraestructura eléctrica y reembolsa hasta 4 M por MW efectivo de módulos. No se le imputa una segunda compra de GPU.

En Horizon, IREN compra el equipo y conserva el riesgo de reposición. En Corsicana importan más la aceptación de cada bloque, la solvencia del arrendatario, los costes eléctricos de infraestructura y el precio de la financiación. La potencia contratada no acredita cobros.

## Corsicana · dos formas de pagar los módulos

Los 910 MW implican 1.820,0 M de obras y un máximo de 3.640,0 M de reembolsos. A 130 USD/kW al mes son 1.419,6 M anuales de renta inicial a plena entrega. El margen operativo estimado por RIOT es del 99 % antes de los créditos.

- **A · Deuda de proyecto.** Se simula financiar el 85 % de los costes directos al 8 % nominal anual, con desembolsos por fase. RIOT abona los módulos al activarse cada fase. No hay un préstamo definitivo acreditado en esta prueba.
- **B · Créditos contra rentas.** Si no se logra la financiación en las condiciones pactadas, el cliente anticipa los módulos y recupera su importe más un 12 % anual mediante menores rentas. Se supone que RIOT paga las obras con recursos propios.

| Magnitud | A · Deuda | B · Créditos |
|---|---:|---:|
| Deuda desembolsada | 4.641,0 | 0,0 |
| Obra y módulos pagados por RIOT menos deuda | 819,0 | 1.820,0 |
| Máximo desembolso acumulado antes de recuperar caja | 1.820,0 | 1.820,0 |
| Rentas brutas de todo el plazo | 27.456,2 | 27.456,2 |
| Cuotas o créditos acumulados, incluido principal | 8.106,1 | 8.024,8 |
| Caja operativa 2029 tras cuotas o créditos | 919,3 | 924,6 |
| VAN de los flujos de RIOT al 10 % | 7.348,0 | 6.484,6 |

**Punto de indiferencia.** Con el 85 % de financiación y descuento efectivo anual del 10 %, el VAN de ambas vías se iguala con deuda al 11,49 % nominal anual. Por debajo de ese tipo, la vía A tiene mayor VAN en este modelo. Al 8 % la diferencia es de 863,5 M. No se incluyen comisiones ni reservas. La vía B depende de las condiciones del contrato y no es una opción de libre elección.

La vía B puede dejar más efectivo anual porque la matriz aporta más capital propio. Para comparar, el valor actual neto (VAN) incorpora tanto el desembolso de obra como los flujos de financiación. Se usa el mismo descuento ilustrativo para aislar las diferencias de calendario. No representa el coste de capital específico de cada alternativa.

## Desde la entrega hasta el cobro

| Año | Renta bruta | Cuotas A | Caja A | Créditos B | Caja B |
|---|---:|---:|---:|---:|---:|
| 2027 | 156,0 | 56,9 | 97,5 | 56,5 | 97,9 |
| 2028 | 1.116,2 | 408,6 | 696,4 | 405,0 | 700,1 |
| 2029 | 1.457,8 | 523,9 | 919,3 | 518,6 | 924,6 |
| 2030 | 1.501,5 | 523,9 | 962,6 | 518,6 | 967,9 |
| 2031 | 1.546,5 | 523,9 | 1.007,1 | 518,6 | 1.012,5 |
| 2043 | 1.276,2 | 305,6 | 957,8 | 302,5 | 960,9 |

Caja anual = renta × margen operativo menos cuotas o créditos. Excluye movimientos de inversión y disposiciones. El año 2043 solo incluye siete meses.

En 2031 la renta bruta simulada de Corsicana supone el 24,1 % de los 6.419,9 M de ventas exigidos en el [escenario intermedio de RIOT](ANALISIS_INTEGRADO.md). Es una comparación de escala. El tratamiento contable y los créditos pueden alterar los ingresos reconocidos.

## Pruebas de resistencia

| Supuesto | Aporte propio antes de rentas | Caja operativa 2029 tras financiación | VAN al 10 % |
|---|---:|---:|---:|
| Deuda al 6 % | 819,0 | 982,0 | 7.803,3 |
| Deuda al 8 % | 819,0 | 919,3 | 7.348,0 |
| Deuda al 10 % | 819,0 | 852,5 | 6.863,2 |
| Deuda al 12 % | 819,0 | 781,9 | 6.351,1 |
| Solo 80 % financiado | 1.092,0 | 950,1 | 7.325,8 |
| 90 % financiado | 546,0 | 888,4 | 7.370,3 |
| Dos meses más hasta cobrar | 819,0 | 909,2 | 7.127,3 |
| Obra +20 % y margen del 90 % | 1.183,0 | 788,1 | 5.887,0 |
| Créditos y dos meses más | 1.820,0 | 915,5 | 6.283,9 |

El total de rentas brutas del modelo difiere en -1,9 % del valor aproximado de 28.000 M anunciado por RIOT. La agrupación por fases omite cobros tempranos por bloques y el anuncio usa cifras redondeadas. Se conserva la diferencia.

El sobrecoste se aplica solo al emplazamiento, sin aumentar la deuda. La demora aproxima la posible extensión de hasta 60 días si faltan módulos. No se presupone que los acreedores absorban los sobrecostes.

## Rockdale · separar contratos

En el tercer trimestre de 2026 los 18,4 M de ingresos de centros de datos incluían 7,7 M de renta base, 0,5 M variables y 10,2 M de reembolsos por acondicionamiento. Anualizar los 18,4 M como renta recurrente inflaría la base.

Prueba de deuda al 8 % sobre el 85 % del coste con cuotas mensuales constantes durante el plazo inicial. Se aplica al resultado operativo medio publicado. Los cobros reales pueden diferir de las rentas lineales y escalonadas.

| Contrato | Inversión | Resultado operativo anual medio | Cuota anual simulada | Diferencia anual |
|---|---:|---:|---:|---:|
| AMD · 50 MW | 169,0 | 50,0 | 20,9 | 29,1 |
| 191 MW · mayor coste | 2.300,0 | 361,0 | 196,2 | 164,8 |
| 191 MW · menor coste | 2.100,0 | 406,0 | 179,2 | 226,8 |

El crédito puente de hasta 573 M del contrato de 191 MW vence el 2027-02-28 tras la prórroga comunicada el 30 de diciembre. En septiembre se habían utilizado 20,8 M de principal. El límite no equivale al saldo actual. La financiación definitiva prevista para el primer trimestre debe verificarse antes de dar por cubierta la obra. No se suma el puente al préstamo simulado.

AMD paga la energía repercutida y reembolsa el acondicionamiento más margen. Los 50 MW incluyen la ampliación contratada y excluyen opciones. Comprobar entregas y cobros por separado. El contrato de 191 MW incluye operación y mantenimiento y prevé 96 MW iniciales en diciembre de 2027.

## Comparación con IREN

Sin deuda y al 10 % anual, Corsicana arroja un VAN de 6.970,0 M sobre sus flujos iniciales contratados, frente a -1.716,3 M en [Horizon](IREN_HORIZON.md). Ambos excluyen valor residual. Corsicana dispone de quince años tras la última fase para recuperar la inversión y Horizon se modela con cinco años equivalentes. El segundo contrato o la reutilización del centro son especialmente relevantes para IREN.

El resultado no ordena las acciones. Excluir el valor final penaliza al contrato más corto. En RIOT se omiten el coste de oportunidad del suelo y de la minería desplazada, las comisiones de financiación, reservas, mantenimiento extraordinario y posibles impagos. El proyecto tampoco es toda la empresa.

## Supuestos y comprobaciones pendientes

El modelo mensual parte de enero de 2027. Para probar la necesidad de caja, adelanta toda la obra al inicio y permite disponer de deuda al activar cada fase. El máximo desembolso depende de ese supuesto. Los importes se expresan al final de cada mes salvo la obra inicial.

Se agrupan 40 bloques en fases de 400, 200 y 310 MW con entrega completa en septiembre de 2027, enero y julio de 2028. El primer cobro se registra al final del mes siguiente. Se omiten rentas parciales anteriores. El alquiler aumenta un 3 % cada doce meses de cada fase. El plazo termina en julio de 2043 sin prórrogas. Cuotas y créditos se amortizan mensualmente hasta esa fecha. Es una aproximación al calendario, no la contabilidad del contrato.

Verificar primero el cierre de Rockdale y sus garantías. Después, comprobar financiación y aceptación de las plataformas de Corsicana, reembolsos efectivos por MW y primera factura. Contrastar la caja disponible para la matriz tras reservas y restricciones.

## Fuentes

- [10-Q de RIOT · notas 3 y 11](https://www.sec.gov/Archives/edgar/data/1167419/000110465926122417/riot-20260930x10q.htm)
- [RIOT · presentación, páginas 9–12 y 18](https://www.sec.gov/Archives/edgar/data/1167419/000110465926122368/riot-ex99d2.htm)
- [RIOT · resultados del tercer trimestre](https://www.sec.gov/Archives/edgar/data/1167419/000110465926122368/riot-ex99d1.htm)
- [RIOT · prórroga del crédito de Rockdale](https://www.riotplatforms.com/riot-extends-573-million-rockdale-interim-financing-facility/)
- [IREN · presentación de Horizon](https://www.sec.gov/Archives/edgar/data/1878848/000114036125040072/ef20058139_ex99-2.htm)
