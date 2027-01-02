# Comparación de ocho proveedores · 02/01/2027

**Empresas que alcanzan el 10 % anual en el caso central con las nueve variantes de financiación** · TSSI.

Se ordena por variación anual compuesta del precio en USD desde el cierre del 31/12/2026 hasta 2031, sin dividendos. Las hipótesis de ventas, margen y PER proceden de los [escenarios](ESCENARIOS_PROVEEDORES.md). El orden describe esas condiciones. No estima probabilidades, solvencia ni idoneidad de compra.

## Cuánto cambia el orden si mejora el negocio

Financiación de referencia con inversión al ritmo histórico y acciones emitidas al 80 % del cierre. El total de acciones recoge la mayor emisión entre la ya prevista y la necesaria para cubrir la brecha, como en el [análisis de riesgo](RIESGO_PROVEEDORES.md). Tasas anuales en porcentaje.

| Puesto central | Empresa | Central | Adverso | Favorable | Puesto favorable |
|---:|---|---:|---:|---:|---:|
| 1 | [TSSI](AUDITORIA_TSSI.md) | 12,77 | -36,17 | 39,34 | 2 |
| 2 | [AAON](AUDITORIA_POWL_AAON.md) | 5,08 | -19,92 | 22,92 | 7 |
| 3 | [POWL](AUDITORIA_POWL_AAON.md) | 4,11 | -18,99 | 19,57 | 8 |
| 4 | [AAOI](AUDITORIA_AAOI.md) | 2,15 | s/v | 29,85 | 5 |
| 5 | [TGEN](AUDITORIA_TGEN.md) | -6,59 | s/v | 37,28 | 4 |
| 6 | [EOSE](AUDITORIA_EOSE.md) | -8,80 | s/v | 38,69 | 3 |
| 7 | [SUPX](AUDITORIA_SUPX.md) | -14,09 | s/v | 52,72 | 1 |
| 8 | [NVTS](AUDITORIA_NVTS.md) | -14,78 | s/v | 25,36 | 6 |

s/v indica pérdidas que impiden aplicar un PER. Se omite el orden adverso por falta de cobertura. La recuperación cero del ejercicio de estrés no se presenta como cotización prevista.

## Cuánto depende el orden de la financiación

Se cruzan inversión al 50 %, 100 % y 150 % del ritmo histórico con descuentos de emisión del 0 %, 20 % y 40 %. En cada variante todas las empresas usan el mismo par de supuestos. El puesto original usa las emisiones del caso central antes del ajuste. Los extremos de cada fila no tienen por qué coincidir en la misma variante. Brecha y dilución corresponden a la referencia, suponiendo financiación íntegra con capital.

| Empresa | Puesto original | Puestos centrales | Retorno anual central (%) | Brecha (M USD) | Dilución de la emisión (%) |
|---|---:|---:|---:|---:|---:|
| TSSI | 1 | 1–1 | 12,77 a 12,77 | 0,00 | 0,00 |
| AAON | 3 | 2–3 | 4,43 a 5,08 | 42,96 | 0,79 |
| POWL | 4 | 3–4 | 4,11 a 4,11 | 0,00 | 0,00 |
| AAOI | 2 | 2–4 | -4,62 a 5,91 | 1.107,44 | 33,21 |
| TGEN | 5 | 5–5 | -6,59 a -6,59 | 6,69 | 16,33 |
| EOSE | 6 | 6–6 | -13,02 a -8,27 | 255,03 | 35,23 |
| SUPX | 7 | 7–7 | -14,09 a -14,09 | 18,34 | 11,73 |
| NVTS | 8 | 8–8 | -14,78 a -14,78 | 0,00 | 0,00 |

La brecha se simula desde septiembre de 2026 hasta diciembre de 2027, desde junio para SUPX. La dilución de la tabla es la de la emisión aislada, no un porcentaje adicional a sumar al escenario. Una línea de crédito, como la de AAON, podría evitar una emisión. Véanse [balances y ajustes](LIQUIDEZ_PROVEEDORES.md).

## Límites que cambian la interpretación

- **TSSI**. El [10-Q del 05/11/2026](https://www.sec.gov/Archives/edgar/data/1320760/000165495426009564/tssi_10q.htm) atribuye el 99 % de las ventas del trimestre y de los nueve meses a septiembre a un solo cliente. Variar la financiación no simula su pérdida.
- **AAOI**. La [convocatoria del 21/12/2026](https://www.sec.gov/Archives/edgar/data/1158114/000110465926139601/tm2631408-2_def14a.htm) identifica 8,57 M de acciones disponibles al 2026-12-17, excluyendo posibles ventas del programa de noviembre. La emisión simulada de referencia requiere 47,52 M. Con el descuento del 20 % las disponibles aportarían unos 199,66 M USD antes de gastos y quedarían 907,78 M USD por cubrir. La emisión simulada supera esa disponibilidad en 9 de 9 variantes. El puesto presupone financiación suficiente. La ampliación propuesta para la junta del 2027-01-29 no se da por aprobada.
- **SUPX**. El caso favorable depende de convertir pedidos en ventas con margen. El [anticipo documentado](AUDITORIA_SUPX.md) no acredita el pago final ni la aceptación.

## Qué se deja fuera del orden

La brecha de valoración y la tasa anual del mismo escenario son transformaciones crecientes del mismo cociente entre precio terminal y cierre. Sumarlas contaría dos veces esa información. Tampoco se penaliza de nuevo la dilución ya incorporada al precio por acción. Los empates exactos comparten puesto y se calcula antes de redondear.

Se excluyen la [atención](CRUCE_PROVEEDORES.md) y el [historial de ejecución](EJECUCION_PROVEEDORES.md) por cobertura desigual. El intervalo de puestos no mide toda la incertidumbre del negocio. Falta validación fuera de muestra antes de usar el orden en alertas.
