# Primer contraste bursátil del orden central

Registro efectivo previsto para 2027-01-03T00:00:00Z. Solo será válido si la versión queda en GitHub antes de ese instante. Si se incumple, descartar este inicio y registrar otra cohorte. Conservar el commit del PR y cualquier rectificación por separado.

[Orden de referencia de #66](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/c64c0d38d96ff11d9f337ea825fd876283153308/informes/COMPARACION_PROVEEDORES.md) con inversión al ritmo histórico y emisión al 80 % del cierre. Se congela el orden completo, incluidos los casos con restricciones de capital. El 31/12/2026 solo sirve para la valoración.

| Puesto | Empresa | Referencia sectorial |
|---:|---|---|
| 1 | TSSI | XLK |
| 2 | AAON | XLI |
| 3 | POWL | XLI |
| 4 | AAOI | XLK |
| 5 | TGEN | XLI |
| 6 | EOSE | XLI |
| 7 | SUPX | XLK |
| 8 | NVTS | XLK |

## Criterio fijado antes de observar los cierres

Hipótesis exploratoria a 20 sesiones. La empresa mejor situada en cada par superará a la otra en retorno ajustado menos retorno de su propio sector en puntos porcentuales. Se cuentan los 28 pares sin redondear. Un saldo de concordantes menos discordantes positivo apoya la dirección prevista, uno negativo la contradice y cero es inconcluso. Los empates aportan cero. Los pares comparten empresas y no son observaciones independientes.

Base prevista el 04/01/2027. Cortes descriptivos el 05/01 y 11/01, principal el 02/02. Se aplica el [calendario NYSE](https://www.nyse.com/trade/hours-calendars) consultado el 02/01/2027 con festivo el 18/01. Ante cierre extraordinario, suspender el cálculo y documentar el calendario corregido. Se espera hasta el día siguiente en Nueva York.

Se usan cierres ajustados en USD de Yahoo Finance y la [fórmula del proyecto](../GUIA_OPERATIVA.md#hipótesis-y-resultados). El exceso frente a [SPY](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy) se muestra aparte. Restar el mismo mercado a todos conserva el orden.

Las fichas de State Street consultadas el 02/01/2027 sustentan el alcance de [XLK](https://www.ssga.com/us/en/intermediary/etfs/state-street-technology-select-sector-spdr-etf-xlk) para hardware, comunicaciones y chips y de [XLI](https://www.ssga.com/us/en/intermediary/etfs/state-street-industrial-select-sector-spdr-etf-xli) para equipos industriales. La asignación por actividad es un supuesto. No implica pertenencia al índice ni controla tamaño o riesgo de financiación.

Si falta una acción o referencia, conservar el caso y omitir el saldo de ese horizonte. Documentar suspensiones, adquisiciones y exclusiones con fuentes antes de interpretar el resultado. No sustituir empresas ni imputar ceros. Una ventana corta no valida el precio a 2031, la ejecución económica ni una alerta.

Tras cada corte, ejecutar `python -m herramientas.registro_proveedores --evaluar` y conservar el JSON fechado con cierres, cobertura y errores. Este documento fija el protocolo y no contiene resultados.
