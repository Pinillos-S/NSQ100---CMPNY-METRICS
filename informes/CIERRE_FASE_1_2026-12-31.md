# Auditoría de la fase 1 · sincronización del 2026-12-31

48 activos y 22 fichas de compromiso. El diario contiene 165 accesos únicos vistos.

## Monitores

| Vertical | Informe | Sincronización | Filas |
|---|---|---|---:|
| NASDAQ100 | 2026-12-31 | 2026-12-31 | 8 |
| SP500 | 2026-12-31 | 2026-12-31 | 9 |
| CRYPTO_SEC | 2026-12-31 | 2026-12-31 | 7 |
| CRYPTO_ONCHAIN | 2026-12-31 | 2026-12-31 | 11 |

## Dossiers y métricas

Se busca el último dossier por símbolo y carril para cada activo en seguimiento o en cola. Las anclas clasificadas como ANCLA y los descartados solo se incluyen si tienen métricas. La presencia de un fichero no certifica el contenido.

| Activo | Carril | Último dossier | Métricas del registro |
|---|---|---|---|
| XE | SEC | [2026-12-31](../dossiers/dossier_SEC_XE_2026-12-31.md) | 3/3 verificadas · 0 pendientes · 0 inconsistentes |
| WOLF | SEC | [2026-12-31](../dossiers/dossier_SEC_WOLF_2026-12-31.md) | 1/1 verificadas · 0 pendientes · 0 inconsistentes |
| ELVA | SEC | [2026-12-31](../dossiers/dossier_SEC_ELVA_2026-12-31.md) | 3/3 verificadas · 0 pendientes · 0 inconsistentes |
| KRMN | SEC | [2026-12-31](../dossiers/dossier_SEC_KRMN_2026-12-31.md) | 8/8 verificadas · 0 pendientes · 0 inconsistentes |
| ONDS | SEC | [2026-12-31](../dossiers/dossier_SEC_ONDS_2026-12-31.md) | — |
| AZAD | INTL | [2026-12-31](../dossiers/dossier_INTL_AZAD.NS_2026-12-31.md) | — |
| PEPTIDREAM | INTL | [2026-12-31](../dossiers/dossier_INTL_4587.T_2026-12-31.md) | — |
| COIN | SEC | fuera de alcance | 2/2 verificadas · 0 pendientes · 0 inconsistentes |
| CRCL | SEC | fuera de alcance | 2/2 verificadas · 0 pendientes · 0 inconsistentes |
| WULF | SEC | [2026-12-31](../dossiers/dossier_SEC_WULF_2026-12-31.md) | 3/5 verificadas · 2 pendientes · 0 inconsistentes |
| IREN | SEC | [2026-12-31](../dossiers/dossier_SEC_IREN_2026-12-31.md) | 8/9 verificadas · 1 pendientes · 0 inconsistentes |
| HUT | SEC | [2026-12-31](../dossiers/dossier_SEC_HUT_2026-12-31.md) | 2/2 verificadas · 0 pendientes · 0 inconsistentes |
| RIOT | SEC | [2026-12-31](../dossiers/dossier_SEC_RIOT_2026-12-31.md) | 3/3 verificadas · 0 pendientes · 0 inconsistentes |
| SKY | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_SKY_2026-12-31.md) | 3/5 verificadas · 2 pendientes · 0 inconsistentes |
| AERO | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_AERO_2026-12-31.md) | 3/5 verificadas · 2 pendientes · 0 inconsistentes |
| RUNE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_RUNE_2026-12-31.md) | 3/6 verificadas · 3 pendientes · 0 inconsistentes |
| CARDS | ONCHAIN | fuera de alcance | 1/6 verificadas · 5 pendientes · 0 inconsistentes |
| CAP | ONCHAIN | fuera de alcance | 2/2 verificadas · 0 pendientes · 0 inconsistentes |
| AAVE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_AAVE_2026-12-31.md) | 2/2 verificadas · 0 pendientes · 0 inconsistentes |
| HYPE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_HYPE_2026-12-31.md) | — |
| UNI | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_UNI_2026-12-26.md) | — |
| PENDLE | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_PENDLE_2026-12-31.md) | — |
| ENA | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_ENA_2026-12-26.md) | — |
| JTO | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_JTO_2026-12-26.md) | — |
| MORPHO | ONCHAIN | [2026-12-31](../dossiers/dossier_ONCHAIN_MORPHO_2026-12-31.md) | — |
| RAY | ONCHAIN | [2026-12-26](../dossiers/dossier_ONCHAIN_RAY_2026-12-26.md) | 1/1 verificadas · 0 pendientes · 0 inconsistentes |

Dossiers disponibles para 22 de 22 activos. Estos activos reúnen 53 métricas. De las 65 métricas del registro completo, 50 figuran como verificadas con evidencia estructurada. Una métrica sin evidencia completa requiere contraste con la fuente original.

## Diferencias de integridad

Sin diferencias en identificadores, niveles, exportaciones, composición de monitores e informe del diario.

## Seguimiento

- IREN · el informe no acredita la inclusión de hardware. Regenerar Crypto SEC.
- RUNE · el monitor no identifica el módulo DEX. Regenerar On-Chain.
- CRYPTO_ONCHAIN · revisar la fuente con HTTP 451. Su ausencia no equivale a cero
- Revisar las métricas por activo y periodo antes de usarlas para comparar empresas. Registrar fuente, URL, fecha del dato, fecha de consulta, tipo y estado sin reemplazar valores históricos con cifras actuales.

Para repetir la comprobación desde la raíz, ejecutar `python -m herramientas.auditar_fase1`. El comando escribe en la salida estándar y devuelve un código de error si hay diferencias de integridad.
