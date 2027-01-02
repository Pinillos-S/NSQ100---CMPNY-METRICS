# Estado de trabajo · 02/01/2027

Base comprobada en main con el PR #65 integrado (0b381a4). Rama de continuación `fase5/comparacion-proveedores`. Revisar su PR y los cambios posteriores antes de retomar. La integración corresponde a Dot.

- Fase 3. [Liquidez](informes/LIQUIDEZ_PROVEEDORES.md) y [umbrales de riesgo](informes/RIESGO_PROVEEDORES.md) calculados para ocho empresas. No hay probabilidades calibradas a cinco años.
- Fase 4. [Radar](informes/CRUCE_PROVEEDORES.md) con dos capturas reales en el corte, separadas por 4,51 horas. Solo la más reciente entra en la ventana semanal. Comprobar el último historial al reanudar.
- Fase 5. [Comparación por acción](informes/COMPARACION_PROVEEDORES.md) generada para ocho empresas a partir del mismo cierre. 471 pruebas locales superadas y cuatro informes reproducidos.

## Resultado del bloque

TSSI conserva el primer puesto central en nueve variantes de financiación, sujeto a concentración de clientes. AAOI pasa del segundo puesto al cuarto al incorporar la financiación de referencia. Los títulos disponibles de la convocatoria no cubren la emisión simulada. SUPX pasa del séptimo puesto central al primero favorable, lo que refleja la sensibilidad del resultado a los supuestos.

Queda contrastar la clasificación fuera de muestra y observar ventanas completas de prensa. El orden inicial es retrospectivo. Antes de medir resultados futuros, fijar por adelantado una fecha efectiva de registro, referencias, horizontes y tratamiento de exclusiones. No retrotraer el inicio al cierre usado en la valoración.

## Reproducción

Ejecutar desde la raíz con Python 3.12.

```bash
python -m herramientas.liquidez_proveedores
python -m herramientas.riesgo_proveedores
python -m herramientas.cruce_proveedores
python -m herramientas.comparacion_proveedores
python -m unittest discover -s tests
```

El tercer comando imprime el cruce calculado a partir del historial disponible. La publicación diaria lo guarda en el repositorio. Seguir [la cola](BACKLOG.md).
