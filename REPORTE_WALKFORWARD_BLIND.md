# Walk-Forward Blind — Veredicto de Timing Swing (v1.0)

## Auditoría de Blindaje Anti-Lookahead
- **Fecha de corte solicitada (`--fecha-corte`):** `2025-12-31`
- **Máxima fecha de vela descargada en memoria:** `N/A` *(verificado <= corte)*
- **Máxima fecha `filingDate` SEC en memoria:** `Sin SEC_CONTACT` *(verificado <= corte)*
- **Slippage aplicado:** `0.15%` por lado · **Ejecución:** Open `t+1` · **Modo:** `CIEGO (CASO_01..CASO_N)`

## Bloque `IS` (2022-01-01 → 2024-06-30)

| Variante | Trades | Win% | Profit Factor | Gan. Med% | Pérd. Med% | Esperanza% | Días Med. | Booms Capturados | Retraso Entrada% | Trades en Trampas | Ret. en Trampas% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `BREAKOUT_20D` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |
| `POCKET_PIVOT` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |
| `BREAKOUT_CON_SEC` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |
| `POCKET_CON_SEC` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |

## Bloque `OOS` (2024-07-01 → 2025-12-31)

| Variante | Trades | Win% | Profit Factor | Gan. Med% | Pérd. Med% | Esperanza% | Días Med. | Booms Capturados | Retraso Entrada% | Trades en Trampas | Ret. en Trampas% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `BREAKOUT_20D` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |
| `POCKET_PIVOT` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |
| `BREAKOUT_CON_SEC` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |
| `POCKET_CON_SEC` | 0 | 0.0% | **0.0** | +0.0% | 0.0% | +0.00% | 0.0d | **0/0** | — | 0 | +0.0% |

## Desglose por activo — Bloque `OOS` (anonimizado)

| ID | Vertical | Filings SEC | Booms reales (≥50%) | `BREAKOUT_20D` (Cap / Sum%) | `POCKET_PIVOT` (Cap / Sum%) | `BREAKOUT_CON_SEC` (Cap / Sum%) | `POCKET_CON_SEC` (Cap / Sum%) |
|---|---|---:|---:|---|---|---|---|

> *Nota: para desvelar qué empresa corresponde a cada `CASO_XX` tras evaluar las métricas, abre `clave_desvelar.json` o relanza con `--revelar`.*
