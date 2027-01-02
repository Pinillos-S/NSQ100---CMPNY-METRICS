# Estado de trabajo · 02/01/2027

Base verificada en main hasta el PR #64 incluido. Rama de continuación `autonomia/viabilidad-radar`. Comprobar en GitHub si ya está integrada antes de retomar. La integración corresponde a Dot.

- Fase 3. [Liquidez](informes/LIQUIDEZ_PROVEEDORES.md) y [umbrales de riesgo](informes/RIESGO_PROVEEDORES.md) calculados para ocho empresas. No hay probabilidades calibradas a cinco años.
- Fase 4. [Radar](informes/CRUCE_PROVEEDORES.md) con dos capturas reales en el corte, separadas por 4,51 horas. Solo la más reciente entra en la ventana semanal. Comprobar el último historial al reanudar.
- Verificación local del bloque completo con 464 pruebas. Revisar la ejecución de GitHub sobre la punta del PR antes de integrar.

Para reproducir el corte, ejecutar desde la raíz con Python 3.12:

```bash
python -m herramientas.liquidez_proveedores
python -m herramientas.riesgo_proveedores
python -m herramientas.cruce_proveedores
python -m unittest discover -s tests
```

El tercer comando imprime el cruce calculado a partir del historial disponible. La publicación diaria lo guarda en el repositorio. Seguir [la cola](BACKLOG.md) y avanzar el diseño de comparación si no hay suficiente historia de prensa.
