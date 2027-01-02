# Ocho proveedores · valoración por escenarios · 2027-01-02

**Cómo leer la tabla.** El valor descontado es el precio de entrada compatible con exigir un 10 % anual durante cinco años bajo cada conjunto de supuestos. La diferencia central compara ese valor con el cierre del 31 de diciembre de 2026. La última columna mide la variación anual compuesta del precio hasta 2031 desde ese cierre, sin dividendos. Importes por acción en USD.

| Empresa | Cierre | Adverso descontado | Central descontado | Favorable descontado | Diferencia central | Precio central 2031 | Variación anual central |
|---|---:|---:|---:|---:|---:|---:|---:|
| POWL | 153,31 | 33,22 | 116,44 | 232,69 | -24,05 % | 187,52 | 4,11 % |
| AAON | 82,03 | 16,77 | 65,24 | 144,04 | -20,47 % | 105,07 | 5,08 % |
| TSSI | 5,24 | 0,34 | 5,94 | 17,09 | 13,27 % | 9,56 | 12,77 % |
| AAOI | 29,13 | s/v | 24,10 | 89,27 | -17,26 % | 38,82 | 5,91 % |
| TGEN | 1,42 | s/v | 0,63 | 4,47 | -55,85 % | 1,01 | -6,59 % |
| EOSE | 1,60 | s/v | 0,65 | 6,30 | -59,67 % | 1,04 | -8,27 % |
| NVTS | 6,54 | s/v | 1,83 | 12,57 | -72,09 % | 2,94 | -14,78 % |
| SUPX | 3,73 | s/v | 1,08 | 19,24 | -70,94 % | 1,75 | -14,09 % |

**s/v** indica que el negocio seguiría en pérdidas y el PER carece de interpretación. El accionista podría perder todo el capital. Los extremos ilustran hipótesis y no delimitan la pérdida máxima ni forman un intervalo de confianza.

## Cuánto depende el resultado del margen y de la financiación

El margen mínimo iguala el valor descontado central al cierre, manteniendo ventas, acciones y PER finales. Las dos últimas columnas aíslan el efecto aritmético de las nuevas acciones sin modificar la producción. Sin financiación adicional algunas empresas podrían no alcanzar esas ventas.

| Empresa | Margen central | Margen mínimo | Aumento acumulado de acciones | Valor sin emisión | Con emisión |
|---|---:|---:|---:|---:|---:|
| POWL | 16,00 % | 21,07 % | 2,00 % | 118,77 | 116,44 |
| AAON | 10,00 % | 12,57 % | 1,00 % | 65,89 | 65,24 |
| TSSI | 5,00 % | 4,41 % | 6,00 % | 6,29 | 5,94 |
| AAOI | 8,00 % | 9,67 % | 25,00 % | 30,13 | 24,10 |
| TGEN | 4,00 % | 9,06 % | 30,00 % | 0,82 | 0,63 |
| EOSE | 3,00 % | 7,44 % | 50,00 % | 0,97 | 0,65 |
| NVTS | 12,00 % | 43,00 % | 20,00 % | 2,19 | 1,83 |
| SUPX | 2,00 % | 6,88 % | 30,00 % | 1,41 | 1,08 |

**Prueba de sensibilidad de TSS.** Con las ventas, el margen y las acciones centrales, el PER final necesario para alcanzar el rendimiento exigido sería 17,66. Un PER de 15 reduciría el valor descontado a 4,45 USD. El riesgo de concentración hace que la elección del múltiplo sea decisiva.

## Método y límites

- Se mantienen los [precios, recuentos SEC y periodos del estudio inverso](OCHO_PROVEEDORES.md). El tramo 2027 aproxima el primer año de negocio. Powell cierra en septiembre y SuperX en junio. El descuento se aplica al precio al final de 2031.
- Las ventas del primer año son A × factor A + B × factor B, en millones de USD. Luego crecen durante cuatro años. Anualizar un trimestre solo fija una escala y puede exagerar un pico de demanda.
- El beneficio de 2031 se calcula con el margen neto atribuible a los accionistas ordinarios. Multiplicarlo por el PER y dividirlo entre las acciones finales da el precio terminal. Se descuenta cinco años. La caja y la deuda no se suman por separado a un múltiplo de beneficio neto.
- Los factores, tasas, márgenes y emisiones son hipótesis del análisis. Los PER 15, 20 y 25 mantienen la escala de la comparativa anterior. Un PER común y una misma rentabilidad exigida facilitan la comparación, pero no compensan por igual el riesgo de empresas maduras y deficitarias.
- No se asignan probabilidades ni se asume que los contratos sean cobros. La nueva emisión es acumulada, incluye posibles conversiones y evita contar dos veces instrumentos potenciales. No se modelan las fechas de financiación ni la solvencia intermedia.

## Hipótesis por empresa

### POWL

[Auditoría](AUDITORIA_POWL_AAON.md)

A = 1.300,00 M. Cartera prevista para el ejercicio 2027. B = 1.256,25 M. Ventas anuales de referencia para trabajo nuevo.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,80 | 0,05 | 1.102,81 | 3 % | 1.241,22 | 11 % | 15 | 5 % | 136,53 |
| Central | 1,00 | 0,15 | 1.488,44 | 10 % | 2.179,22 | 16 % | 20 | 2 % | 348,68 |
| Favorable | 1,00 | 0,30 | 1.676,87 | 16 % | 3.036,21 | 18 % | 25 | 0 % | 546,52 |

El central supone conversión completa de los 1.300 M previstos y trabajo nuevo equivalente al 15 % de las ventas históricas. El margen queda por debajo del 17,59 % fiscal. Los anticipos pueden revertirse y los pedidos de centros de datos ya forman parte del negocio.

### AAON

[Auditoría](AUDITORIA_POWL_AAON.md) · [Base adicional](https://www.sec.gov/Archives/edgar/data/824142/000082414226000088/aaon-20260930.htm)

A = 1.588,80 M. Marca BASX, cuatro veces T3. B = 1.240,92 M. Marca AAON, cuatro veces T3.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,75 | 0,90 | 2.308,43 | 3 % | 2.598,16 | 6 % | 15 | 5 % | 155,89 |
| Central | 1,10 | 1,00 | 2.988,60 | 10 % | 4.375,61 | 10 % | 20 | 1 % | 437,56 |
| Favorable | 1,35 | 1,08 | 3.485,07 | 14 % | 5.886,15 | 13 % | 25 | 0 % | 765,20 |

El central exige crecimiento de BASX y estabilidad del resto respecto al ritmo del trimestre. El margen requiere absorber costes de Memphis. No se presupone que se ejecuten las recompras autorizadas.

### TSSI

[Auditoría](AUDITORIA_TSSI.md)

A = 66,18 M. Integración y logística, cuatro veces T3. B = 134,06 M. Otros segmentos, cuatro veces T3.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,60 | 0,60 | 120,14 | 0 % | 120,14 | 1 % | 15 | 15 % | 1,20 |
| Central | 1,15 | 1,00 | 210,17 | 8 % | 285,93 | 5 % | 20 | 6 % | 14,30 |
| Favorable | 1,35 | 1,10 | 236,81 | 14 % | 399,96 | 8 % | 25 | 3 % | 32,00 |

La cuota fija amortigua parte del riesgo, pero no protege el volumen. El cliente principal concentraba el 99 % de las ventas. El central requiere que integración crezca más que la intermediación y que ese cambio sostenga el margen.

### AAOI

[Auditoría](AUDITORIA_AAOI.md)

A = 1.500,00 M. Mínimo anunciado de 800G para 2027. B = 457,06 M. Ventas fuera de centros de datos, cuatro veces T3.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,40 | 0,75 | 942,80 | 5 % | 1.145,98 | -2 % | — | 55 % | -22,92 |
| Central | 0,80 | 1,00 | 1.657,06 | 15 % | 2.898,22 | 8 % | 20 | 25 % | 231,86 |
| Favorable | 1,00 | 1,10 | 2.002,77 | 24 % | 4.734,98 | 13 % | 25 | 12 % | 615,55 |

Los factores del 800G miden ejecución reconocida en el año. Se excluyen otros clientes de centros de datos en el arranque para evitar solapamientos. Los láseres de 2028 y 2029 tendrían que caber dentro del crecimiento posterior. La expansión industrial y los cobros de Digicomm condicionan cuánto capital nuevo hará falta.

### TGEN

[Auditoría](AUDITORIA_TGEN.md) · [Base adicional](https://www.sec.gov/Archives/edgar/data/1537435/000153743526000095/tgenq32026earningsrelease.htm)

A = 31,48 M. Ritmo anual del T3.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,75 | — | 23,61 | 2 % | 25,56 | -10 % | — | 65 % | -2,56 |
| Central | 1,00 | — | 31,48 | 12 % | 49,53 | 4 % | 20 | 30 % | 1,98 |
| Favorable | 1,30 | — | 40,92 | 25 % | 99,91 | 10 % | 25 | 15 % | 9,99 |

El central mantiene el ritmo trimestral antes de crecer y exige cubrir gastos fijos. El favorable depende de instalaciones comerciales repetibles. El programa de Opus Bloom no se suma a ventas ni a caja.

### EOSE

[Auditoría](AUDITORIA_EOSE.md) · [Base adicional](https://www.sec.gov/Archives/edgar/data/1805077/000162828026070528/eoseq3fy26earningsreleas.htm)

A = 765,00 M. Cartera a septiembre de 2026 como referencia de escala.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,35 | — | 267,75 | 6 % | 338,03 | -15 % | — | 100 % | -50,70 |
| Central | 0,60 | — | 459,00 | 20 % | 951,78 | 3 % | 20 | 50 % | 28,55 |
| Favorable | 0,85 | — | 650,25 | 30 % | 1.857,18 | 10 % | 25 | 25 % | 185,72 |

Se ensayan ventas equivalentes a una fracción de la cartera publicada. Parte pudo ejecutarse en 2026. La recuperación exige reducir el coste por batería y ampliar las ventas a terceros. Los créditos fiscales no se contabilizan como pedidos. El aumento de acciones contempla presión de financiación y posibles conversiones.

### NVTS

[Auditoría](AUDITORIA_NVTS.md) · [Base adicional](https://www.sec.gov/Archives/edgar/data/1821769/000162828026069489/exhibit991-navitassemicond.htm)

A = 64,00 M. Cuatro veces el punto medio de la guía del cuarto trimestre.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,90 | — | 57,60 | 15 % | 100,74 | -8 % | — | 40 % | -8,06 |
| Central | 1,40 | — | 89,60 | 45 % | 396,08 | 12 % | 20 | 20 % | 47,53 |
| Favorable | 2,00 | — | 128,00 | 75 % | 1.200,50 | 20 % | 25 | 10 % | 240,10 |

La guía es una previsión. El central exige pasar de ensayos a producción en serie. Incluso el favorable necesita un crecimiento excepcional y beneficio sostenido. Reservar capacidad con X-FAB consume capital antes de generar ventas.

### SUPX

[Auditoría](AUDITORIA_SUPX.md)

A = 1.000,00 M. Umbral de anuncios agregados como escala ilustrativa.

| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Adverso | 0,02 | — | 20,00 | 0 % | 20,00 | -10 % | — | 70 % | -2,00 |
| Central | 0,15 | — | 150,00 | 15 % | 262,35 | 2 % | 20 | 30 % | 5,25 |
| Favorable | 0,45 | — | 450,00 | 25 % | 1.098,63 | 6 % | 25 | 15 % | 65,92 |

Los 1.000 M de referencia mezclan entidades y entregas de varios periodos. No son cartera disponible. Los factores son pruebas de escala, no tasas de cobro. WOODMAN no se suma. El margen atribuible debe absorber costes corporativos y minoritarios de Apex. La base es la más incierta del grupo.

[Supuestos editables](../datos/escenarios_proveedores_2027-01-02.json) · [Base financiera](../datos/ocho_proveedores_2027-01-01.json) · Reproducir con `python -m herramientas.escenarios_proveedores`.
