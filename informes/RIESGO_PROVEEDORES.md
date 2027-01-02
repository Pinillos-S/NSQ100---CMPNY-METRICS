# Riesgo de ejecución y financiación por acción · 02/01/2027

**No hay frecuencias calibradas para asignar probabilidades a 2031.** Este informe calcula qué peso mínimo del caso favorable permitiría alcanzar la exigencia de rentabilidad. Una cifra baja puede deberse a un escenario extremo muy optimista. No indica que sea probable.

## Cuánto quedaría por acción

Importes en USD. Meta de 2031 para obtener un 10,00 % anual compuesto desde el 31/12/2026 sin dividendos. Se aplica la [brecha de financiación de referencia](LIQUIDEZ_PROVEEDORES.md) cubierta con acciones al 80 % del precio. El total de acciones es el mayor entre el de cada [escenario original](ESCENARIOS_PROVEEDORES.md) y el inicial más la emisión necesaria. Solo se incorpora el exceso para evitar duplicidades. Si la emisión original era para otros fines, esta simplificación puede subestimar la dilución.

| Empresa | Cierre | Adverso | Central | Favorable | Meta 2031 | Retorno anual central |
|---|---:|---:|---:|---:|---:|---:|
| POWL | 153,31 | 53,50 | 187,52 | 374,75 | 246,91 | 4,11 % |
| AAON | 82,03 | 27,01 | 105,07 | 230,16 | 132,11 | 5,08 % |
| TSSI | 5,24 | 0,56 | 9,56 | 27,52 | 8,44 | 12,77 % |
| AAOI | 29,13 | 0,00 | 32,41 | 107,54 | 46,91 | 2,15 % |
| TGEN | 1,42 | 0,00 | 1,01 | 6,92 | 2,29 | -6,59 % |
| EOSE | 1,60 | 0,00 | 1,01 | 8,21 | 2,58 | -8,80 % |
| NVTS | 6,54 | 0,00 | 2,94 | 20,25 | 10,53 | -14,78 % |
| SUPX | 3,73 | 0,00 | 1,75 | 30,99 | 6,01 | -14,09 % |

Cuando el PER no permite valorar pérdidas se fuerza recuperación cero como estrés. No equivale a una tasación de liquidación. Se mantienen ventas, márgenes y múltiplos al variar la financiación. La disponibilidad de capital no está garantizada.

## Peso favorable mínimo sobre el total

Cada columna fija un peso adverso hipotético. El caso central absorbe el resto tras descontar ambos extremos. Inviable significa que ni asignando al favorable todo el peso restante se iguala la meta. Los porcentajes se redondean solo para mostrarlos.

| Empresa | Adverso 0 % | Adverso 25 % | Adverso 50 % |
|---|---:|---:|---:|
| POWL | 31,72 % | 49,61 % | inviable |
| AAON | 21,62 % | 37,22 % | inviable |
| TSSI | 0,00 % | 6,30 % | 18,83 % |
| AAOI | 19,31 % | 30,09 % | 40,87 % |
| TGEN | 21,60 % | 25,87 % | 30,14 % |
| EOSE | 21,77 % | 25,27 % | 28,78 % |
| NVTS | 43,87 % | 48,12 % | inviable |
| SUPX | 14,57 % | 16,06 % | 17,56 % |

Si A, C y F son los precios terminales y a es el peso adverso, el mínimo es máx(0, (meta − a·A − (1−a)·C) / (F−C)), siempre que no exceda 1−a. La función `mezcla` calcula la media ponderada terminal y la tasa anual equivalente de esa media. Esta tasa no es la media de los rendimientos anuales de los tres escenarios.

## Sensibilidad al acceso a capital

Peso adverso fijo del 25 % solo como prueba. Se compara la dilución original con la financiación de referencia y con inversión al 150 % del ritmo histórico y acciones emitidas al 60 % del cierre.

| Empresa | Emisión original | Referencia | Mayor inversión y descuento |
|---|---:|---:|---:|
| POWL | 49,61 % | 49,61 % | 49,61 % |
| AAON | 36,68 % | 37,22 % | 40,49 % |
| TSSI | 6,30 % | 6,30 % | 6,30 % |
| AAOI | 16,96 % | 30,09 % | 55,63 % |
| TGEN | 24,73 % | 25,87 % | 27,66 % |
| EOSE | 19,75 % | 25,27 % | 34,86 % |
| NVTS | 48,12 % | 48,12 % | 48,12 % |
| SUPX | 16,06 % | 16,06 % | 17,22 % |

**AAOI** presenta la mayor variación entre columnas. El umbral aumenta cuando la inversión exige nuevas acciones. La [convocatoria de accionistas](AUDITORIA_AAOI.md) muestra que esa capacidad no estaba garantizada. **TSSI** conserva el caso central por encima de la meta, pero el riesgo de concentración se mantiene. **SUPX** tiene un umbral bajo por el amplio salto entre sus casos central y favorable. Su [auditoría](AUDITORIA_SUPX.md) no acredita la conversión completa de los pedidos en efectivo.

## Cuándo se podrán asignar probabilidades

1. Fijar antes del resultado horizonte, fuente, universo, definición de éxito y regla de clasificación. Para contrastar el retorno por acción se usarán los puntos medios entre los tres precios terminales de referencia, con empate asignado al intervalo inferior. Ajustar desdoblamientos y documentar exclusiones de bolsa y adquisiciones.
2. Guardar la previsión original y registrar una sola observación por empresa y horizonte. Separar cumplimiento comercial y bursátil. No usar previsiones revisadas como ensayos nuevos.
3. Comparar por orden temporal con una referencia de frecuencias históricas disponible en cada fecha. Medir calibración por intervalos y error de Brier multiclase fuera de muestra, agrupando dependencias por empresa y ciclo.
4. Publicar las ponderaciones solo si la mejora sobre la referencia se sostiene fuera de muestra, con intervalo del 95 % del diferencial de error por bloques completamente favorable y estabilidad entre periodos. Si faltan resultados maduros o bloques independientes, mantener la abstención.

Los [seis trimestres y dos ejercicios de ejecución](EJECUCION_PROVEEDORES.md) miden otras variables y plazos. No hay resultados observados de 2031 para este corte. Las noticias no modifican las ponderaciones.

Reproducir con `python -m herramientas.riesgo_proveedores`.
