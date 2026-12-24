# Walk-Forward Blind — Veredicto de Timing Swing (v1.1)

## Auditoría de Blindaje Anti-Lookahead
- **Fecha de corte solicitada (`--fecha-corte`):** `2025-12-31`
- **Activos cargados:** `17/18` · **Fuentes:** `bench:yfinance=3, ninguna=1, yfinance=17`
- **Máxima fecha de vela descargada en memoria:** `2025-12-31` *(verificado <= corte)*
- **Máxima fecha `filingDate` SEC en memoria:** `2025-12-29` (1159 filings cargados; verificado <= corte)
- **Slippage aplicado:** `0.15%` por lado · **Ejecución:** Open `t+1` · **Modo:** `CIEGO (CASO_01..CASO_N)`
- **Casos omitidos (<80 velas):** CASO_03 (velas=66, fuente=ninguna)

## Bloque `IS` (2022-01-01 → 2024-06-30)

| Variante | Trades | Win% | Profit Factor | Gan. Med% | Pérd. Med% | Esperanza% | Días Med. | Booms Capturados | Retraso Entrada% | Trades en Trampas | Ret. en Trampas% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `BREAKOUT_20D` | 28 | 35.7% | **2.22** | +30.2% | -7.57% | +5.92% | 6.0d | **4/94 (4%)** | 31.8% | 3 | +27.1% |
| `POCKET_PIVOT` | 44 | 50.0% | **5.82** | +40.84% | -7.02% | +16.91% | 16.0d | **10/94 (11%)** | 31.5% | 3 | +97.3% |
| `BREAKOUT_CON_SEC` | 17 | 41.2% | **2.44** | +26.04% | -7.46% | +6.34% | 12d | **2/94 (2%)** | 28.5% | 1 | -8.1% |
| `POCKET_CON_SEC` | 33 | 48.5% | **5.54** | +41.57% | -7.06% | +16.51% | 16d | **5/94 (5%)** | 31.4% | 2 | +54.0% |

## Bloque `OOS` (2024-07-01 → 2025-12-31)

| Variante | Trades | Win% | Profit Factor | Gan. Med% | Pérd. Med% | Esperanza% | Días Med. | Booms Capturados | Retraso Entrada% | Trades en Trampas | Ret. en Trampas% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `BREAKOUT_20D` | 20 | 25.0% | **1.08** | +27.37% | -8.47% | +0.49% | 5.5d | **4/54 (7%)** | 28.2% | 5 | -37.8% |
| `POCKET_PIVOT` | 44 | 31.8% | **1.82** | +30.2% | -7.72% | +4.34% | 8.0d | **9/54 (17%)** | 23.8% | 11 | +69.6% |
| `BREAKOUT_CON_SEC` | 8 | 25.0% | **2.54** | +61.94% | -8.14% | +9.38% | 4.5d | **1/54 (2%)** | 13.6% | 2 | -16.3% |
| `POCKET_CON_SEC` | 21 | 23.8% | **1.89** | +45.02% | -7.43% | +5.06% | 5d | **3/54 (6%)** | 14.7% | 3 | -24.4% |

## Desglose por activo — Bloque `OOS` (anonimizado)

| ID | Vertical | Filings SEC | Booms reales (≥50%) | `BREAKOUT_20D` (Cap / Sum%) | `POCKET_PIVOT` (Cap / Sum%) | `BREAKOUT_CON_SEC` (Cap / Sum%) | `POCKET_CON_SEC` (Cap / Sum%) |
|---|---|---:|---:|---|---|---|---|
| **CASO_01** | `CRYPTO_SEC` | 136 | 3 | 0/3 · -8.1% (1t) | 0/3 · +0.0% (0t) | 0/3 · -8.1% (1t) | 0/3 · +0.0% (0t) |
| **CASO_02** | `CRYPTO_SEC` | 50 | 2 | 0/2 · -8.4% (1t) | 0/2 · -8.1% (1t) | 0/2 · +0.0% (0t) | 0/2 · +0.0% (0t) |
| **CASO_04** | `SP500` | 60 | 5 | 0/5 · -16.3% (2t) | 0/5 · -24.0% (5t) | 0/5 · -8.1% (1t) | 0/5 · -7.8% (3t) |
| **CASO_05** | `NASDAQ100` | 40 | 2 | 0/2 · -8.1% (1t) | 0/2 · -17.3% (3t) | 0/2 · -8.1% (1t) | 0/2 · -8.1% (1t) |
| **CASO_06** | `SP500` | 57 | 3 | 0/3 · +0.0% (0t) | 0/3 · +8.3% (2t) | 0/3 · +0.0% (0t) | 0/3 · -8.1% (1t) |
| **CASO_07** | `CRYPTO_SEC` | 78 | 3 | 0/3 · -8.1% (1t) | 0/3 · -24.4% (3t) | 0/3 · +0.0% (0t) | 0/3 · -8.1% (1t) |
| **CASO_08** | `SP500` | 35 | 3 | 0/3 · -19.3% (3t) | 0/3 · -27.6% (5t) | 0/3 · -8.1% (1t) | 0/3 · -16.5% (3t) |
| **CASO_09** | `SP500` | 85 | 3 | 0/3 · -16.3% (2t) | 1/3 · +86.0% (3t) | 0/3 · -8.1% (1t) | 0/3 · -8.1% (1t) |
| **CASO_10** | `CRYPTO_SEC` | 86 | 4 | 0/4 · +0.0% (0t) | 0/4 · +11.0% (1t) | 0/4 · +0.0% (0t) | 0/4 · +0.0% (0t) |
| **CASO_11** | `NASDAQ100` | 67 | 3 | 0/3 · -20.9% (1t) | 1/3 · -20.7% (5t) | 0/3 · +0.0% (0t) | 1/3 · +1.5% (4t) |
| **CASO_12** | `SP500` | 51 | 3 | 0/3 · -5.3% (1t) | 1/3 · +25.2% (2t) | 0/3 · +0.0% (0t) | 0/3 · +0.0% (0t) |
| **CASO_13** | `NASDAQ100` | 55 | 4 | 1/4 · +0.3% (1t) | 1/4 · -7.8% (2t) | 0/4 · +0.0% (0t) | 0/4 · -8.1% (1t) |
| **CASO_14** | `CRYPTO_SEC` | 125 | 4 | 0/4 · +0.0% (0t) | 1/4 · +64.6% (1t) | 0/4 · +0.0% (0t) | 1/4 · +64.6% (1t) |
| **CASO_15** | `CRYPTO_SEC` | 64 | 3 | 0/3 · +0.0% (0t) | 0/3 · +0.0% (0t) | 0/3 · +0.0% (0t) | 0/3 · +0.0% (0t) |
| **CASO_16** | `SP500` | 37 | 3 | 1/3 · +53.5% (4t) | 2/3 · +72.3% (6t) | 0/3 · +59.9% (2t) | 0/3 · +65.5% (2t) |
| **CASO_17** | `NASDAQ100` | 81 | 2 | 1/2 · +10.9% (1t) | 1/2 · +22.0% (1t) | 0/2 · +0.0% (0t) | 0/2 · +0.0% (0t) |
| **CASO_18** | `NASDAQ100` | 52 | 4 | 1/4 · +55.8% (1t) | 1/4 · +31.4% (4t) | 1/4 · +55.8% (1t) | 1/4 · +39.6% (3t) |

> *Nota: para desvelar qué empresa corresponde a cada `CASO_XX` tras evaluar las métricas, abre `clave_desvelar.json` o relanza con `--revelar`.*
