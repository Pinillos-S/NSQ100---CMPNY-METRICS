# Escenarios por empresa · 2027-01-01

¿Cuánto tendrían que crecer las ventas para que el precio por acción subiera un 10 % anual durante cinco años, sin dividendos?

Crecimiento anual compuesto de ventas. La primera columna reproduce el [caso común](EXPECTATIVAS.md) con margen neto del 10 % y PER 20. Las tres siguientes solo cambian el margen. La última añade acciones al caso intermedio.

| Empresa | Común | Margen bajo | Intermedio | Margen alto | Intermedio con más acciones |
|---|---:|---:|---:|---:|---:|
| ELVA | 15,6 % | 79,7 % | 32,7 % | 15,6 % | 39,4 % |
| HUT | 77,6 % | 104,0 % | 71,2 % | 54,6 % | 73,0 % |
| IREN | 36,5 % | 73,6 % | 36,5 % | 18,8 % | 39,4 % |
| KRMN | 35,9 % | 56,1 % | 45,9 % | 35,9 % | 46,4 % |
| RIOT | 48,0 % | 88,3 % | 54,7 % | 36,4 % | 56,5 % |
| WOLF | 14,7 % | 81,8 % | 31,8 % | 14,7 % | 33,0 % |
| WULF | 66,2 % | 129,3 % | 84,1 % | 60,2 % | 87,9 % |

## Cómo interpretar las pruebas

Importes en millones de USD. Ventas iniciales del ejercicio de ELVA o del último trimestre de la captura multiplicado por cuatro. La mezcla de negocios puede cambiar. Consulta el [contraste de proyectos](CONTRASTE_EJECUCION.md) para evaluar la escala sin sumar rentas a las ventas iniciales.

Ventas necesarias = capitalización conciliada × 1,10⁵ × (1 + aumento acumulado de acciones) / (PER × margen neto en tanto por uno). Las filas de PER varían solo el múltiplo del caso intermedio en ±25 %. Los márgenes son pruebas de sensibilidad sin probabilidades asignadas. Si el beneficio final es nulo o negativo, el PER deja de ser aplicable.

Para WOLF y ELVA se prueba el ejercicio máximo de los warrants indicados sin atribuirles ingresos de caja ni dar por cumplidas las condiciones. Para los demás se simula una ampliación puntual al precio de la captura por el 10 % del importe de referencia indicado en cada ficha. Esa fracción es arbitraria y permite comparar el efecto mecánico de emitir acciones. No mide un déficit de financiación ni presupone que haya que financiar dos veces deuda ya colocada. Se mantiene el margen constante, sin modelar el uso de los fondos.

Los saldos son históricos y el de WOLF es parcial. Los escenarios no constituyen previsiones ni precios objetivo.

## ELVA

**Datos publicados** · En 2026 ganó 0,8 M sin el beneficio fiscal de 12,5 M, sobre ventas de 70,5 M. Amazon puede adquirir hasta 13.880.345 acciones. La consolidación completa exige compras acumuladas de 280 M. [Documento SEC](https://www.sec.gov/Archives/edgar/data/1844450/000149315226056741/ex99-1.htm)

**Supuestos** · El 1,1 % aproxima el margen sin ese efecto fiscal. Llegar al 5 % o al 10 % exige absorber gastos con más volumen. Las compras condicionantes no son ventas aseguradas.

**Prueba de dilución** · Ejercicio de 13.880.345 warrants sobre [un saldo de 50.235.896 acciones](https://www.sec.gov/Archives/edgar/data/1844450/000149315226057934/form40f.htm). Ventas iniciales de 70,5 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 14,5 | 145,2 | 15,6 % |
| Margen bajo | 1,1 % | 20 | 0,0 % | 14,5 | 1.320,2 | 79,7 % |
| Intermedio | 5,0 % | 20 | 0,0 % | 14,5 | 290,5 | 32,7 % |
| Margen alto | 10,0 % | 20 | 0,0 % | 14,5 | 145,2 | 15,6 % |
| Más acciones | 5,0 % | 20 | 27,6 % | 18,5 | 370,7 | 39,4 % |
| PER menor | 5,0 % | 15 | 0,0 % | 19,4 | 387,3 | 40,6 % |
| PER mayor | 5,0 % | 25 | 0,0 % | 11,6 | 232,4 | 26,9 % |

## HUT

**Datos publicados** · La filial de River Bend emitió 3.250 M al 6,192 %. Sobre el principal inicial equivale a unos 201,2 M de intereses anuales. [Documento SEC](https://www.sec.gov/Archives/edgar/data/1964789/000119312526446146/hut-20260930.htm)

**Supuestos** · La deuda ya se emitió. El 12 % y el 20 % exigen que la entrega y ocupación cubran intereses y depreciación. La renta contractual por sí sola no acredita ese margen.

**Prueba de dilución** · Emisión de 325,0 M a 51,89 USD sobre [un saldo de 120.037.556 acciones](https://www.sec.gov/Archives/edgar/data/1964789/000119312526446146/hut-20260930.htm). Ventas iniciales de 284,0 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 501,6 | 5.015,9 | 77,6 % |
| Margen bajo | 5,0 % | 20 | 0,0 % | 501,6 | 10.031,9 | 104,0 % |
| Intermedio | 12,0 % | 20 | 0,0 % | 501,6 | 4.179,9 | 71,2 % |
| Margen alto | 20,0 % | 20 | 0,0 % | 501,6 | 2.508,0 | 54,6 % |
| Más acciones | 12,0 % | 20 | 5,2 % | 527,8 | 4.398,0 | 73,0 % |
| PER menor | 12,0 % | 15 | 0,0 % | 668,8 | 5.573,3 | 81,4 % |
| PER mayor | 12,0 % | 25 | 0,0 % | 401,3 | 3.344,0 | 63,8 % |

## IREN

**Datos publicados** · En el primer trimestre fiscal de 2027, la nube de IA aportó 200 M de 228 M. Para 15.000 M de inversión restante prevista, la empresa identificó 9.000 M de recursos y 6.000 M sujetos al mercado. [Documento SEC](https://www.sec.gov/Archives/edgar/data/1878848/000187884826000065/irenreportsq1-fy27result.htm)

**Supuestos** · La referencia son los 6.000 M aún por captar en ese plan. La utilización de GPU y su depreciación separan el caso de baja rentabilidad del 20 % neto. Anticipos y deuda también pueden financiar la expansión.

**Prueba de dilución** · Emisión de 600,0 M a 12,63 USD sobre [un saldo de 424.357.381 acciones](https://www.sec.gov/Archives/edgar/data/1878848/000187884826000066/R1.htm). Ventas iniciales de 912,0 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 431,6 | 4.316,2 | 36,5 % |
| Margen bajo | 3,0 % | 20 | 0,0 % | 431,6 | 14.387,2 | 73,6 % |
| Intermedio | 10,0 % | 20 | 0,0 % | 431,6 | 4.316,2 | 36,5 % |
| Margen alto | 20,0 % | 20 | 0,0 % | 431,6 | 2.158,1 | 18,8 % |
| Más acciones | 10,0 % | 20 | 11,2 % | 479,9 | 4.799,4 | 39,4 % |
| PER menor | 10,0 % | 15 | 0,0 % | 575,5 | 5.754,9 | 44,5 % |
| PER mayor | 10,0 % | 25 | 0,0 % | 345,3 | 3.452,9 | 30,5 % |

## KRMN

**Datos publicados** · En el tercer trimestre de 2026 obtuvo 13,3 M antes de impuestos y 20,9 M netos gracias a un beneficio fiscal de 7,6 M. La deuda a largo plazo sin la parte corriente era de 851,5 M. [Documento SEC](https://www.sec.gov/Archives/edgar/data/2040127/000119312526449899/krmn-ex99_1.htm)

**Supuestos** · El 7 % aproxima el margen antes de impuestos del trimestre. Mantenerlo después de impuestos requiere mejoras operativas o menores costes financieros. El 10 % prueba si se sostiene el margen publicado.

**Prueba de dilución** · Emisión de 85,1 M a 35,05 USD sobre [un saldo de 132.533.708 acciones](https://www.sec.gov/Archives/edgar/data/2040127/000119312526450476/krmn-20260930.htm). Ventas iniciales de 808,0 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 374,0 | 3.740,4 | 35,9 % |
| Margen bajo | 5,0 % | 20 | 0,0 % | 374,0 | 7.480,8 | 56,1 % |
| Intermedio | 7,0 % | 20 | 0,0 % | 374,0 | 5.343,4 | 45,9 % |
| Margen alto | 10,0 % | 20 | 0,0 % | 374,0 | 3.740,4 | 35,9 % |
| Más acciones | 7,0 % | 20 | 1,8 % | 380,9 | 5.441,4 | 46,4 % |
| PER menor | 7,0 % | 15 | 0,0 % | 498,7 | 7.124,6 | 54,6 % |
| PER mayor | 7,0 % | 25 | 0,0 % | 299,2 | 4.274,8 | 39,5 % |

## RIOT

**Datos publicados** · Corsicana prevé reembolsos de hasta 4 M por MW efectivo. A 910 MW serían como máximo 3.640 M. Si no se consigue financiación en las condiciones pactadas, se aplican créditos contra rentas con un interés anual del 12 %. [Documento SEC](https://www.sec.gov/Archives/edgar/data/1167419/000110465926122417/riot-20260930x10q.htm)

**Supuestos** · La referencia es el máximo condicionado. El extremo bajo explora la presión sobre el cobro de rentas. El 15 % exige entregas, control de costes y una contribución suficiente del resto del negocio.

**Prueba de dilución** · Emisión de 364,0 M a 17,00 USD sobre [un saldo de 375.183.965 acciones](https://www.sec.gov/Archives/edgar/data/1167419/000110465926122417/riot-20260930x10q.htm). Ventas iniciales de 724,0 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 513,6 | 5.135,9 | 48,0 % |
| Margen bajo | 3,0 % | 20 | 0,0 % | 513,6 | 17.119,7 | 88,3 % |
| Intermedio | 8,0 % | 20 | 0,0 % | 513,6 | 6.419,9 | 54,7 % |
| Margen alto | 15,0 % | 20 | 0,0 % | 513,6 | 3.423,9 | 36,4 % |
| Más acciones | 8,0 % | 20 | 5,7 % | 542,9 | 6.786,3 | 56,5 % |
| PER menor | 8,0 % | 15 | 0,0 % | 684,8 | 8.559,9 | 63,9 % |
| PER mayor | 8,0 % | 25 | 0,0 % | 410,9 | 5.135,9 | 48,0 % |

## WOLF

**Datos publicados** · El margen bruto GAAP fue del −22 % en el primer trimestre fiscal de 2027. El compromiso de préstamo por 1.500 M era condicional. Micron declaró warrants prefinanciados por 2.883.398 acciones. [Documento SEC](https://www.sec.gov/Archives/edgar/data/895419/000089541926000075/ex991q1-27.htm)

**Supuestos** · Incluso el 1 % neto exige recuperar primero el margen bruto y cubrir gastos e intereses. El saldo parcial ya recoge las 5.721.299 acciones emitidas a Micron.

**Prueba de dilución** · Ejercicio de 2.883.398 warrants sobre [un saldo de 59.303.177 acciones](https://www.sec.gov/Archives/edgar/data/895419/000110465926140573/xslSCHEDULE_13G_X02/primary_doc.xml). Ventas iniciales de 620,0 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 123,2 | 1.232,1 | 14,7 % |
| Margen bajo | 1,0 % | 20 | 0,0 % | 123,2 | 12.320,6 | 81,8 % |
| Intermedio | 5,0 % | 20 | 0,0 % | 123,2 | 2.464,1 | 31,8 % |
| Margen alto | 10,0 % | 20 | 0,0 % | 123,2 | 1.232,1 | 14,7 % |
| Más acciones | 5,0 % | 20 | 4,9 % | 129,2 | 2.583,9 | 33,0 % |
| PER menor | 5,0 % | 15 | 0,0 % | 164,3 | 3.285,5 | 39,6 % |
| PER mayor | 5,0 % | 25 | 0,0 % | 98,6 | 1.971,3 | 26,0 % |

## WULF

**Datos publicados** · Raylan colocó 5.250 M al 10,25 % con vencimiento en 2031. El cupón sobre el principal inicial equivale a 538,1 M anuales. [Documento SEC](https://www.sec.gov/Archives/edgar/data/1083301/000162828026081321/wulf-20261228.htm)

**Supuestos** · El coste del bono ya colocado y la refinanciación cerca del horizonte justifican probar márgenes bajos. Alcanzar el 12 % dependería también de los demás activos y del coste futuro de la deuda.

**Prueba de dilución** · Emisión de 525,0 M a 9,54 USD sobre [un saldo de 501.521.605 acciones](https://www.sec.gov/Archives/edgar/data/1083301/000162828026071671/R1.htm). Ventas iniciales de 304,0 M.

| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |
|---|---:|---:|---:|---:|---:|---:|
| Común | 10,0 % | 20 | 0,0 % | 385,3 | 3.853,1 | 66,2 % |
| Margen bajo | 2,0 % | 20 | 0,0 % | 385,3 | 19.265,7 | 129,3 % |
| Intermedio | 6,0 % | 20 | 0,0 % | 385,3 | 6.421,9 | 84,1 % |
| Margen alto | 12,0 % | 20 | 0,0 % | 385,3 | 3.211,0 | 60,2 % |
| Más acciones | 6,0 % | 20 | 11,0 % | 427,6 | 7.126,6 | 87,9 % |
| PER menor | 6,0 % | 15 | 0,0 % | 513,8 | 8.562,5 | 95,0 % |
| PER mayor | 6,0 % | 25 | 0,0 % | 308,3 | 5.137,5 | 76,0 % |

## Sin cálculo

- AZAD · Pendiente de validar símbolo, moneda y mercado.
- ONDS · Faltan datos de mercado en las tres capturas.
- PEPTIDREAM · Pendiente de validar símbolo, moneda y mercado.
- XE · El monitor no ofrece capitalización.
