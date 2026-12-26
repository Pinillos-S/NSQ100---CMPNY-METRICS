# Seguimiento de compromisos condicionados

**Léeme antes de cambiar nada (personas e IA).**

## La idea

Encontrar empresas y protocolos donde un documento recoja un compromiso condicionado (inyección de capital,
acuerdo comercial, asociación), idealmente con una empresa ancla sólida. Auditar si es factible que se cumpla,
seguir los avances y decidir. Cuantos más avances verificables, mayor la posibilidad de invertir, buscando
movimientos de un 15-20 % o más, sin intentar acertar el momento exacto.

- No es un bot de trading. El código no dice cuándo entrar ni salir; el precio es solo contexto.
- Varios mercados sirven para ampliar candidatos. Filtran el ancla, la auditoría y la nota.
- El ancla no garantiza nada: para eso está la auditoría.
- Los ejemplos explican la idea; no son reglas.

## Flujo

1. `monitores/` descubren empresas y hechos.
2. `herramientas/clasificar.py` guarda la nota; `dossier_auditoria.py` reúne documentos.
3. `herramientas/compromisos.py` sigue cada compromiso: cláusula, condiciones, plazo, avances y tu diario.
4. La IA lee y evalúa. Yo decido.

## Estados de un compromiso

`por_auditar` → `activo` → `cumplido` / `fallido` / `descartado`

Se anota desde **Actions → Compromisos → Run workflow → anotar** (o editando `datos/compromisos.json`).

## Límites

Las reglas automáticas de entrada y salida probadas no demostraron ventaja. La idea central no está
confirmada ni descartada: el diario de `compromisos.json` es la prueba hacia delante.
La búsqueda de cláusulas es por patrones: se salta algunas y trae ruido. Los tokens se anotan a mano.
