# Qué tendría que cambiar para justificar el cierre del 31/12/2026

Análisis del 02/01/2027 · Rentabilidad exigida del 10,00 % anual durante cinco años, sin dividendos. Cada prueba conserva la fecha y las acciones de partida de los [24 escenarios](ESCENARIOS_PROVEEDORES.md). Las cifras son condiciones del modelo y no predicciones.

## Cómo interpretar las diferencias

- **TSSI** es la única que cubre el cierre con las hipótesis centrales y PER 20. Con PER 15 necesita mejorar el crecimiento o el margen. Un cliente representó el 99 % de los ingresos del tercer trimestre de 2026. La pérdida de volumen de ese cliente podría afectar a ambas variables a la vez.
- **AAOI** cubre el cierre con PER 25 sin mejorar la ejecución central. En el tercer trimestre tuvo beneficio neto y pérdida operativa. Para sostener la tesis con PER 20 interesa la rentabilidad de las entregas, además de su volumen.
- **AAON y POWL** quedan por debajo incluso con PER 25 central. En AAON, el margen favorable basta con PER 20. En POWL se necesita combinar mayor crecimiento con más ventas iniciales o margen superior.
- **TGEN y EOSE** cubren el cierre con el margen favorable y PER 20. En EOSE, el margen bruto del trimestre fue negativo. Conviene separar las ganancias por derivados de las mejoras de producción antes de atribuir un margen neto sostenible.
- **NVTS y SUPX** necesitan combinar al menos tres y dos cambios, respectivamente, con PER 20. La homologación de un componente o el cobro de un pedido aislado aportan información sobre la ejecución, pero por sí solos no establecen el crecimiento y la rentabilidad de varios años.

Los hechos operativos proceden de las auditorías enlazadas al final. Las combinaciones se limitan a los supuestos ensayados.

## Cuánto depende la valoración del PER de 2031

Valor descontado por acción en USD con el negocio y la emisión del caso central. El último dato es el PER de salida que igualaría el valor descontado al cierre.

| Empresa | Cierre | PER 15 | PER 20 | PER 25 | PER necesario |
|---|---:|---:|---:|---:|---:|
| POWL | 153,31 | 87,33 | 116,44 | 145,55 | 26,33 |
| AAON | 82,03 | 48,93 | 65,24 | 81,55 | 25,15 |
| TSSI | 5,24 | 4,45 | 5,94 | 7,42 | 17,66 |
| AAOI | 29,13 | 18,08 | 24,10 | 30,13 | 24,17 |
| TGEN | 1,42 | 0,47 | 0,63 | 0,78 | 45,30 |
| EOSE | 1,60 | 0,48 | 0,65 | 0,81 | 49,59 |
| NVTS | 6,54 | 1,37 | 1,83 | 2,28 | 71,67 |
| SUPX | 3,73 | 0,81 | 1,08 | 1,36 | 68,82 |

## Qué tendría que conseguir el negocio con PER 20

Cada flecha va del supuesto central al umbral de equilibrio. Se cambia una sola variable por columna. El crecimiento se aplica cuatro veces entre 2027 y 2031. El margen es neto sobre ventas de 2031.

| Empresa | Ventas 2027 (M USD) | Crecimiento anual (%) | Margen neto (%) |
|---|---:|---:|---:|
| POWL | 1.488,44 → 1.959,80 | 10,00 → 17,83 | 16,00 → 21,07 |
| AAON | 2.988,60 → 3.757,63 | 10,00 → 16,48 | 10,00 → 12,57 |
| TSSI | 210,17 → 185,55 | 8,00 → 4,69 | 5,00 → 4,41 |
| AAOI | 1.657,06 → 2.002,74 | 15,00 → 20,58 | 8,00 → 9,67 |
| TGEN | 31,48 → 71,30 | 12,00 → 37,40 | 4,00 → 9,06 |
| EOSE | 459,00 → 1.138,18 | 20,00 → 50,58 | 3,00 → 7,44 |
| NVTS | 89,60 → 321,08 | 45,00 → 99,50 | 12,00 → 43,00 |
| SUPX | 150,00 → 516,14 | 15,00 → 56,63 | 2,00 → 6,88 |

## Qué combinaciones bastarían

Se prueban 16 combinaciones por PER y empresa. Cada letra sustituye una hipótesis central por la favorable. **V** cambia las ventas iniciales de 2027, **G** el crecimiento posterior, **M** el margen neto final y **D** reduce la emisión acumulada de acciones. Por ejemplo, **VM** exige a la vez ventas y margen favorables.

| Empresa | PER 15 | PER 20 | PER 25 |
|---|---|---|---|
| POWL | Ninguna | VG o GM | V o G o M |
| AAON | VGM | M o VG | V o G o M o D |
| TSSI | G o M | Central | Central |
| AAOI | M o VG | V o G o M | Central |
| TGEN | VM o GM | M o VGD | M o VG |
| EOSE | M | M | M o VGD |
| NVTS | VGM | VGM o GMD | VG o GM |
| SUPX | VM o VGD o GMD | VG o VM o GM | V o M |

Cada alternativa alcanza el cierre sin que un subconjunto de sus cambios lo consiga. Central ya lo alcanza sin cambios. Ninguna indica que ni una combinación de las ensayadas basta. Los cálculos usan valores sin redondear. No se asignan probabilidades. Una expansión rápida puede requerir más capital, de modo que algunas combinaciones podrían ser difíciles de sostener simultáneamente.

## Qué comprobar en los resultados

Los hitos se toman de las auditorías del corte. Una autorización de acciones no determina las emisiones y un pedido anunciado no equivale a ventas reconocidas. El [radar](CRUCE_PROVEEDORES.md) se actualiza por separado.

| Empresa | Evidencia para revisar los supuestos |
|---|---|
| [POWL](AUDITORIA_POWL_AAON.md) | Conversión de cartera en ventas y caja, separando anticipos de clientes. |
| [AAON](AUDITORIA_POWL_AAON.md) | Utilización de Memphis y recuperación del margen a medida que sube la producción. |
| [TSSI](AUDITORIA_TSSI.md) | Margen neto sostenible del 5 % en el escenario central y continuidad del cliente dominante. Vigilar cancelaciones. |
| [AAOI](AUDITORIA_AAOI.md) | Votación del 29/01/2027 sobre ampliar acciones autorizadas de 120 a 200 millones. La emisión efectiva y las entregas de 800G se miden por separado. |
| [TGEN](AUDITORIA_TGEN.md) | Contrato comercial del programa de Opus Bloom y revisión del memorando el 15/09/2027. El memorando por sí solo no genera ventas. |
| [EOSE](AUDITORIA_EOSE.md) | Mejora del margen bruto y cobros de créditos 45X, descontando lo ya recibido. Separar ventas a vinculadas. |
| [NVTS](AUDITORIA_NVTS.md) | Pruebas de 800 V y cumplimiento de los hitos de X-FAB asociados a 25 M USD en el segundo trimestre de 2027. |
| [SUPX](AUDITORIA_SUPX.md) | Cobro del saldo y aceptación del pedido WOODMAN de 38,8 M USD. El objetivo de noviembre ya pasó y eso por sí solo no acredita impago. |

Reproducción con `python -m herramientas.sensibilidad_proveedores`. [Supuestos](../datos/escenarios_proveedores_2027-01-02.json) · [Precios y acciones](../datos/ocho_proveedores_2027-01-01.json).
