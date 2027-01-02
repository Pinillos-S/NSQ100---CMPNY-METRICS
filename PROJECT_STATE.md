# Estado de trabajo · 02/01/2027

Base `c89e596` con #69 y #70 integrados. Rama `investigacion/lumentum-nvidia`. Integración a cargo de Dot.

[Corning y Meta](informes/CORNING_META.md) y [Lumentum y NVIDIA](informes/LUMENTUM_NVIDIA.md) quedan fuera de los ocho puestos originales. Lumentum confirmó la adquisición de Greensboro. La inversión de NVIDIA en preferentes y las ventas de componentes se contabilizan por separado. Sin desglose de caja del contrato. Revisar entregas, cobros y la operación con Marvell.

Siguiente bloque de fase 7. Registrar la versión, el corte de entrada y los informes de cada intento de publicación, incluidos los fallidos. Mantener las alertas en simulación.

- Fase 3. [Liquidez](informes/LIQUIDEZ_PROVEEDORES.md) y [umbrales de riesgo](informes/RIESGO_PROVEEDORES.md) calculados para ocho empresas. No hay probabilidades calibradas a cinco años.
- Fase 4. [Radar](informes/CRUCE_PROVEEDORES.md) con dos capturas reales en el corte, separadas por 4,51 horas. Solo la más reciente entra en la ventana semanal. Comprobar el último historial al reanudar.
- Fase 5. [Comparación por acción](informes/COMPARACION_PROVEEDORES.md) generada para ocho empresas a partir del mismo cierre.
- Fase 6. [Protocolo del primer contraste](informes/REGISTRO_PROVEEDORES.md) con los ocho puestos congelados. Los casos de evaluación son sintéticos.

## Resultado del bloque

[Guías de ventas y margen del T4 de 2026](informes/EJECUCION_PROVEEDORES.md) separadas de los resultados observados. Frente a cuatro veces la guía de ventas, el central de 2027 exige entre −1,37 % y +7,60 % en AAOI y entre +35,76 % y +44,52 % en NVTS. El escenario de NVTS ya usa el punto medio de su guía. Se mantienen los puestos del PR #66 y el registro del #67. 483 pruebas locales superadas.

TSSI conserva el primer puesto central en nueve variantes de financiación, sujeto a concentración de clientes. AAOI pasa del segundo puesto al cuarto al incorporar la financiación de referencia. Los títulos disponibles de la convocatoria no cubren la emisión simulada. SUPX pasa del séptimo puesto central al primero favorable, lo que refleja la sensibilidad del resultado a los supuestos.

El PR #67 se abrió el 02/01/2027 a las 02:07:49 UTC, antes de la fecha efectiva del 03/01/2027 a las 00:00 UTC. Base prevista el 04/01. Tras los cierres del 05/01, 11/01 y 02/02, esperar al día siguiente en Nueva York y ejecutar `python -m herramientas.registro_proveedores --evaluar`. Conservar cada JSON por separado. Sin observaciones prospectivas todavía. Quedan pendientes el contraste económico y las ventanas completas de prensa.

## Fase 7 · Recuperación del radar (02/01/2027)

Base `ed68bad`, rama `fase7/recuperacion-radar`. El flujo diario abría el cruce con redirección antes de terminar el cálculo. Un error podía dejar un archivo vacío en el directorio de trabajo, aunque el paso fallido impedía el commit. Ahora `python -m herramientas.narrativas` genera historial, radar y cruce antes de sustituirlos. Un fallo se propaga al registro de ejecución y se restauran las sustituciones previas. El commit sigue siendo la unidad de publicación. La restauración local requiere que el proceso siga vivo y el disco permita recuperar las copias.

Prueba aislada con `python -m unittest discover -s tests -p test_narrativas.py`. Se fuerza un error de cálculo y otro al sustituir el tercer archivo. Se compara cada byte con el corte previo y se reintenta tras retirar el fallo de escritura. Sin consultas externas ni muestras añadidas. Con el historial y el texto del radar ya guardados se reprodujo el cruce del 02/01 sin diferencias. Suite completa local de 485 pruebas superada con Python 3.12.

Dos capturas no cubren 14 días. Los comunicados de [AAOI](https://www.sec.gov/Archives/edgar/data/1158114/000168316826008351/aaoi_ex9901.htm) y [NVTS](https://www.sec.gov/Archives/edgar/data/1821769/000162828026069489/exhibit991-navitassemicond.htm) de noviembre son guías del T4. No se verificaron resultados del T4 ni ha llegado la fecha base bursátil. Sin alertas predictivas.

## Reproducción

Ejecutar desde la raíz con Python 3.12.

```bash
python -m herramientas.liquidez_proveedores
python -m herramientas.riesgo_proveedores
python -m herramientas.cruce_proveedores
python -m herramientas.ejecucion_proveedores
python -m herramientas.comparacion_proveedores
python -m herramientas.registro_proveedores
python -m unittest discover -s tests
```

El tercer comando imprime el cruce calculado a partir del historial disponible. La publicación diaria lo guarda en el repositorio. Seguir [la cola](BACKLOG.md).
