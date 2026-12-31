# Auditoría de la fase 1 · sincronización del 2026-12-31

48 activos y 22 fichas de compromiso. El diario contiene 165 accesos únicos vistos.

## Monitores

| Vertical | Informe | Sincronización | Filas |
|---|---|---|---:|
| NASDAQ100 | 2026-12-31 | 2026-12-31 | 8 |
| SP500 | 2026-12-30 | 2026-12-23 | 9 |
| CRYPTO_SEC | 2026-12-30 | 2026-12-23 | 7 |
| CRYPTO_ONCHAIN | 2026-12-31 | 2026-12-31 | 11 |

## Dossiers y métricas

Se busca el último dossier por símbolo y carril para cada activo en seguimiento o en cola. Las anclas clasificadas como ANCLA y los descartados solo se incluyen si tienen métricas. La presencia de un fichero no certifica el contenido.

| Activo | Carril | Último dossier | Métricas del registro |
|---|---|---|---|
| XE | SEC | [2026-12-31](../dossiers/dossier_SEC_XE_2026-12-31.md) | 0/3 verificadas · 3 pendientes · 0 inconsistentes |
| WOLF | SEC | [2026-12-31](../dossiers/dossier_SEC_WOLF_2026-12-31.md) | 0/1 verificadas · 1 pendientes · 0 inconsistentes |
| ELVA | SEC | [2026-12-31](../dossiers/dossier_SEC_ELVA_2026-12-31.md) | 0/3 verificadas · 3 pendientes · 0 inconsistentes |
| KRMN | SEC | [2026-12-31](../dossiers/dossier_SEC_KRMN_2026-12-31.md) | 0/8 verificadas · 8 pendientes · 0 inconsistentes |
| ONDS | SEC | [2026-12-31](../dossiers/dossier_SEC_ONDS_2026-12-31.md) | — |
| AZAD | INTL | [2026-12-31](../dossiers/dossier_INTL_AZAD.NS_2026-12-31.md) | — |
| PEPTIDREAM | INTL | [2026-12-31](../dossiers/dossier_INTL_4587.T_2026-12-31.md) | — |
| COIN | SEC | fuera de alcance | 0/2 verificadas · 2 pendientes · 0 inconsistentes |
| CRCL | SEC | fuera de alcance | 0/2 verificadas · 2 pendientes · 0 inconsistentes |
| WULF | SEC | falta | 0/5 verificadas · 5 pendientes · 0 inconsistentes |
| IREN | SEC | [2026-12-31](../dossiers/dossier_SEC_IREN_2026-12-31.md) | 0/9 verificadas · 9 pendientes · 0 inconsistentes |
| HUT | SEC | [2026-12-31](../dossiers/dossier_SEC_HUT_2026-12-31.md) | 0/2 verificadas · 2 pendientes · 0 inconsistentes |
| RIOT | SEC | [2026-12-31](../dossiers/dossier_SEC_RIOT_2026-12-31.md) | 0/3 verificadas · 3 pendientes · 0 inconsistentes |
| SKY | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_SKY_2026-12-31.md) | 0/5 verificadas · 5 pendientes · 0 inconsistentes |
| AERO | ONCHAIN | falta | 0/5 verificadas · 5 pendientes · 0 inconsistentes |
| RUNE | ONCHAIN | falta | 0/6 verificadas · 6 pendientes · 0 inconsistentes |
| CARDS | ONCHAIN | fuera de alcance | 0/6 verificadas · 6 pendientes · 0 inconsistentes |
| CAP | ONCHAIN | fuera de alcance | 0/2 verificadas · 2 pendientes · 0 inconsistentes |
| AAVE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_AAVE_2026-12-31.md) | 0/2 verificadas · 2 pendientes · 0 inconsistentes |
| HYPE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_HYPE_2026-12-31.md) | — |
| UNI | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_UNI_2026-12-26.md) | — |
| PENDLE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_PENDLE_2026-12-31.md) | — |
| ENA | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_ENA_2026-12-26.md) | — |
| JTO | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_JTO_2026-12-26.md) | — |
| MORPHO | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_MORPHO_2026-12-31.md) | — |
| RAY | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_RAY_2026-12-26.md) | 0/1 verificadas · 1 pendientes · 0 inconsistentes |

Dossiers disponibles para 19 de 22 activos. Estos activos reúnen 53 métricas. De las 65 métricas del registro completo, 0 figuran como verificadas con evidencia estructurada. Una métrica sin evidencia completa requiere contraste con la fuente original.

## Diferencias de integridad

Sin diferencias en identificadores, niveles, exportaciones, composición de monitores e informe del diario.

## Seguimiento

- SP500 · actualizar el informe con la sincronización vigente
- CRYPTO_SEC · actualizar el informe con la sincronización vigente
- CRYPTO_ONCHAIN · revisar la fuente con HTTP 451. Su ausencia no equivale a cero
- Generar dossier SEC de WULF
- Generar dossier ONCHAIN de AERO
- Generar dossier ONCHAIN de RUNE
- Revisar las métricas por activo y periodo antes de usarlas para comparar empresas. Registrar fuente, URL, fecha del dato, fecha de consulta, tipo y estado sin reemplazar valores históricos con cifras actuales.

Para repetir la comprobación desde la raíz, ejecutar `python -m herramientas.auditar_fase1`. El comando escribe en la salida estándar y devuelve un código de error si hay diferencias de integridad.
