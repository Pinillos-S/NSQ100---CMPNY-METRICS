# Liquidez y dilución hasta diciembre de 2027

Corte documental del 02/01/2027. Cifras en millones de USD salvo precio y porcentajes. Cada simulación empieza en el balance enlazado y termina en diciembre de 2027. Los saldos negativos cuantifican financiación hipotética. No son saldos observados ni fechas de insolvencia.

## Si se repitiese el flujo libre histórico

El mes 1 es el siguiente al balance. El guion indica que no se cruza cero en el horizonte. La caja excluye efectivo restringido, inversiones cortas y crédito. Principal recoge pagos seleccionados de financiación en el balance, repartidos uniformemente en doce meses para la prueba. Los pagos posteriores singulares se detallan aparte.

| Empresa | Balance | Caja | Flujo libre anual | Principal | Saldo simulado final | Primer mes negativo desde balance |
|---|---|---:|---:|---:|---:|---:|
| [POWL](https://www.sec.gov/Archives/edgar/data/80420/000008042026000143/powl-20260930.htm) | 2026-09-30 | 860,825 | 415,23 | 0,00 | 1.379,86 | — |
| [AAON](https://www.sec.gov/Archives/edgar/data/824142/000082414226000088/aaon-20260930.htm) | 2026-09-30 | 0,013 | -34,38 | 0,00 | -42,96 | 1 |
| [TSSI](https://www.sec.gov/Archives/edgar/data/1320760/000165495426009564/tssi_10q.htm) | 2026-09-30 | 53,965 | -8,76 | 5,35 | 37,67 | — |
| [AAOI](https://www.sec.gov/Archives/edgar/data/1158114/000143774926035282/aaoi20260930_10q.htm) | 2026-09-30 | 605,413 | -1.300,00 | 59,99 | -1.107,44 | 6 |
| [TGEN](https://www.sec.gov/Archives/edgar/data/1537435/000153743526000097/tgen-20260930.htm) | 2026-09-30 | 5,333 | -9,35 | 0,34 | -6,69 | 7 |
| [EOSE](https://www.sec.gov/Archives/edgar/data/1805077/000162828026070529/eose-20260930.htm) | 2026-09-30 | 271,162 | -442,55 | 0,00 | -255,03 | 9 |
| [NVTS](https://www.sec.gov/Archives/edgar/data/1821769/000162828026069551/nvts-20260930.htm) | 2026-09-30 | 531,479 | -76,41 | 0,34 | 264,63 | — |
| [SUPX](https://www.sec.gov/Archives/edgar/data/1897087/000121390026113814/ea0308507-20f_superx.htm) | 2026-06-30 | 98,937 | -80,76 | 2,22 | -18,34 | 16 |

## Financiación mínima para evitar saldos negativos al cierre de cada mes

Se congela el flujo operativo de los [últimos doce meses](OCHO_PROVEEDORES.md). Se multiplica la diferencia entre flujo operativo y libre por 0,5, 1 o 1,5 y se resta del operativo. Es una aproximación a la inversión incluida en el flujo libre del proveedor. Puede incluir anticipos. No se vuelve a restar el flujo de inversión total. No se presupone que una reducción de inversión permita mantener el crecimiento comercial.

| Empresa | Inversión al 50 % | Referencia | Inversión al 150 % |
|---|---:|---:|---:|
| POWL | 0,00 | 0,00 | 0,00 |
| AAON | 0,00 | 42,96 | 168,33 |
| TSSI | 0,00 | 0,00 | 0,00 |
| AAOI | 361,33 | 1.107,44 | 1.853,54 |
| TGEN | 6,57 | 6,69 | 6,82 |
| EOSE | 173,34 | 255,03 | 336,71 |
| NVTS | 0,00 | 0,00 | 0,00 |
| SUPX | 13,12 | 18,34 | 23,56 |

## Si toda la brecha de referencia se cubriera con acciones

Emisión teórica única sin comisiones. El precio se reduce respecto al cierre del 31/12/2026. La dilución mide la reducción de la participación del accionista previo, acciones nuevas divididas por el total posterior. Se mantienen las [acciones publicadas de partida](../datos/ocho_proveedores_2027-01-01.json). La capacidad legal y la demanda de mercado pueden impedir la operación.

| Empresa | USD | Nuevas a descuento del 20 % (M) | Sin descuento | Descuento 20 % | Descuento 40 % |
|---|---:|---:|---:|---:|---:|
| POWL | 153,31 | 0,00 | 0,00 % | 0,00 % | 0,00 % |
| AAON | 82,03 | 0,65 | 0,63 % | 0,79 % | 1,05 % |
| TSSI | 5,24 | 0,00 | 0,00 % | 0,00 % | 0,00 % |
| AAOI | 29,13 | 47,52 | 28,46 % | 33,21 % | 39,87 % |
| TGEN | 1,42 | 5,89 | 13,51 % | 16,33 % | 20,65 % |
| EOSE | 1,60 | 199,24 | 30,32 % | 35,23 % | 42,03 % |
| NVTS | 6,54 | 0,00 | 0,00 % | 0,00 % | 0,00 % |
| SUPX | 3,73 | 6,15 | 9,61 % | 11,73 % | 15,05 % |

## Ajustes posteriores al balance

| Empresa | Mes del modelo | Importe | Concepto y fuente |
|---|---|---:|---|
| AAOI | 2026-10 | 74,39 | [Última parte estimada del tercer ATM, 588 menos 513,61 ya registrados en septiembre](https://www.sec.gov/Archives/edgar/data/1158114/000143774926035282/aaoi20260930_10q.htm) |
| AAOI | 2026-11 | -102,25 | [Compra de edificios antes de ajustes](https://www.sec.gov/Archives/edgar/data/1158114/000168316826008616/aaoi_8k.htm) |
| EOSE | 2026-12 | 27,00 | [Primer cobro 45X aproximado, incluido en el rango total](https://investors.eose.com/news-releases/news-release-details/eos-energy-receive-1485-million-net-proceeds-through-sale) |
| NVTS | 2026-10 | -126,00 | [Claros, efectivo neto aproximado](https://www.sec.gov/Archives/edgar/data/1821769/000162828026069551/nvts-20260930.htm) |
| NVTS | 2026-12 | -20,00 | [X-FAB, 25 menos 5 abonados previamente](https://www.sec.gov/Archives/edgar/data/1821769/000110465926137088/tm2631838d1_8k.htm) |
| NVTS | 2027-06 | -25,00 | [X-FAB, supuesto de cumplimiento de hitos del segundo trimestre](https://www.sec.gov/Archives/edgar/data/1821769/000110465926137088/tm2631838d1_8k.htm) |
| SUPX | 2026-07 | 26,89 | [Principal emitido a la par](https://www.sec.gov/Archives/edgar/data/1897087/000121390026113814/ea0308507-20f_superx.htm) |
| SUPX | 2026-08 | 7,76 | [Anticipo estimado del 20 % del pedido de 38,8 M](https://www.sec.gov/Archives/edgar/data/1897087/000121390026093254/ea030329801ex99-1.htm) |
| SUPX | 2027-07 | -28,57 | [Devolución y 365 días de interés al 6,22163 %](https://www.sec.gov/Archives/edgar/data/1897087/000121390026079883/ea0297787-6k_superx.htm) |

El importe de octubre de AAOI es una diferencia aproximada entre el total neto anunciado y el tramo de septiembre. La liquidación puede diferir del registro contable. Para NVTS el segundo tramo depende de hitos. Para SUPX el supuesto de reembolso no incluye intereses de demora.

## Lectura por empresa

- **POWL**. Sin saldo dispuesto en la línea estadounidense. La reversión de anticipos de clientes puede reducir el flujo.
- **AAON**. Barrido de caja contra la línea renovable. Había 212,637 M disponibles frente a 386,709 M utilizados. La financiación por deuda se ilustra aparte. Usando la línea para la brecha de referencia quedarían 169,68 M sin disponer, antes de intereses y condiciones.
- **TSSI**. Principal de 1,031 M en T4 de 2026 y 4,319 M en 2027. Los alquileres ordinarios se mantienen en el flujo. Berry Creek puede elevarlos.
- **AAOI**. Deuda corriente sin renovación. No se descuentan otra vez las aceptaciones comerciales. No se supone uso de la nueva línea de 30 M ni del préstamo para equipos de 170 M.
- **TGEN**. Principal corriente de arrendamientos financieros. El pasivo de adquisición de 0,635 M puede incrementar la necesidad si se liquida en caja. El programa Opus no se trata como financiación de Tecogen. La dirección estimaba recursos suficientes para doce meses bajo su plan operativo. Esta prueba mantiene el consumo histórico durante quince meses.
- **EOSE**. Excluye caja restringida. No se añade la financiación DOE ni cuotas 45X condicionadas. La nota vincula parte de la caja restringida al mínimo de liquidez de 15 M. No se resta dos veces.
- **NVTS**. Arrendamiento financiero corriente. Se simula el segundo tramo X-FAB. No se incluye el tramo previsto para 2028 ni la penalización contingente por capacidad ociosa.
- **SUPX**. Otros préstamos corrientes. Se supone pago de la nota en efectivo, sin conversión ni warrants. Se excluye el saldo de WOODMAN mientras no se acredite el cobro. El 20-F estima cobertura de circulante por doce meses desde la emisión de las cuentas, sujeta a cobros. El cálculo parte de junio y abarca dieciocho meses.

## Límites

Se usan 15 meses desde septiembre y 18 desde junio para SUPX. No se dispone de una conciliación diaria. El modelo no incorpora todos los vencimientos posteriores a doce meses, renovación de líneas, pagos intramensuales, cambios de circulante, costes financieros futuros adicionales ni un colchón de seguridad. Las compras singulares se superponen a un ritmo histórico que podría no repetirse. Una brecha nula no garantiza solvencia. La fecha de publicación de las acciones puede ser posterior al balance.

[Insumos y fuentes](../datos/liquidez_proveedores_2027-01-02.json) · Reproducir con `python -m herramientas.liquidez_proveedores`.
