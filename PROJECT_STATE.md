# Estado de trabajo · 02/01/2027

Base comprobada en main con el PR #66 integrado (c64c0d3). Rama de continuación `fase6/registro-orden-proveedores`. Revisar su PR y los cambios posteriores antes de retomar. La integración corresponde a Dot.

- Fase 3. [Liquidez](informes/LIQUIDEZ_PROVEEDORES.md) y [umbrales de riesgo](informes/RIESGO_PROVEEDORES.md) calculados para ocho empresas. No hay probabilidades calibradas a cinco años.
- Fase 4. [Radar](informes/CRUCE_PROVEEDORES.md) con dos capturas reales en el corte, separadas por 4,51 horas. Solo la más reciente entra en la ventana semanal. Comprobar el último historial al reanudar.
- Fase 5. [Comparación por acción](informes/COMPARACION_PROVEEDORES.md) generada para ocho empresas a partir del mismo cierre.
- Fase 6. [Protocolo del primer contraste](informes/REGISTRO_PROVEEDORES.md) con los ocho puestos congelados. 479 pruebas locales superadas. Los casos de evaluación son sintéticos.

## Resultado del bloque

TSSI conserva el primer puesto central en nueve variantes de financiación, sujeto a concentración de clientes. AAOI pasa del segundo puesto al cuarto al incorporar la financiación de referencia. Los títulos disponibles de la convocatoria no cubren la emisión simulada. SUPX pasa del séptimo puesto central al primero favorable, lo que refleja la sensibilidad del resultado a los supuestos.

El registro entra en vigor el 03/01/2027 a las 00:00 UTC si consta en GitHub antes de esa hora. Verificar el sello del PR. Base prevista el 04/01. Tras los cierres del 05/01, 11/01 y 02/02, esperar al día siguiente en Nueva York y ejecutar `python -m herramientas.registro_proveedores --evaluar`. Conservar cada JSON por separado. Sin observaciones prospectivas todavía. Quedan pendientes el contraste económico y las ventanas completas de prensa.

## Reproducción

Ejecutar desde la raíz con Python 3.12.

```bash
python -m herramientas.liquidez_proveedores
python -m herramientas.riesgo_proveedores
python -m herramientas.cruce_proveedores
python -m herramientas.comparacion_proveedores
python -m herramientas.registro_proveedores
python -m unittest discover -s tests
```

El tercer comando imprime el cruce calculado a partir del historial disponible. La publicación diaria lo guarda en el repositorio. Seguir [la cola](BACKLOG.md).
