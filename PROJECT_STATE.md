# Estado de trabajo · 02/01/2027

Base verificada en main hasta el PR #64 incluido. [PR #65](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/pull/65) · Rama de continuación `autonomia/viabilidad-radar`. Comprobar en GitHub si ya está integrada antes de retomar. La integración corresponde a Dot.

- Fase 3. [Liquidez](informes/LIQUIDEZ_PROVEEDORES.md) y [umbrales de riesgo](informes/RIESGO_PROVEEDORES.md) calculados para ocho empresas. No hay probabilidades calibradas a cinco años.
- Fase 4. [Radar](informes/CRUCE_PROVEEDORES.md) con dos capturas reales en el corte, separadas por 4,51 horas. Solo la más reciente entra en la ventana semanal. Comprobar el último historial al reanudar.
- 464 pruebas superadas en local y en GitHub sobre el commit 1037190. Vista previa del radar correcta. Informes reproducidos e historial sin modificar. Revisar la última ejecución antes de integrar.

## Resultado del bloque

Al mantener el ritmo histórico de flujo libre, POWL, TSSI y NVTS no requieren capital adicional en el horizonte simulado. En AAON la línea disponible al corte cubre la brecha teórica. En AAOI, TGEN, EOSE y SUPX el resultado depende especialmente de inversión, refinanciación y cobros. El escenario de emisión íntegra de acciones es una prueba de sensibilidad. Para AAOI, con 25 % de peso adverso hipotético, el peso favorable que permitiría alcanzar la meta anual del 10 % pasa del 16,96 % al 30,09 % al incorporar la financiación de referencia.

La próxima tarea independiente es definir la comparación de oportunidades sin convertir umbrales de equilibrio en probabilidades. Mantener en paralelo la recogida de prensa. No se requiere regenerar dossiers para este bloque.

## Reproducción

Ejecutar desde la raíz con Python 3.12.

```bash
python -m herramientas.liquidez_proveedores
python -m herramientas.riesgo_proveedores
python -m herramientas.cruce_proveedores
python -m unittest discover -s tests
```

El tercer comando imprime el cruce calculado a partir del historial disponible. La publicación diaria lo guarda en el repositorio. Seguir [la cola](BACKLOG.md) y avanzar el diseño de comparación si no hay suficiente historia de prensa.
