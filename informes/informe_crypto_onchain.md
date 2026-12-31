# 2026-12-31 — Monitor On-Chain & Listados Crypto (Div. 2) v1.4.1

*Sincronizado con `sync_monitores.json` (2026-12-31).*

## 0. Termómetro Macro On-Chain (Liquidez Stablecoins)

- **Capitalización total Stablecoins:** **$280.22B** (7d: **+0.5%** · 30d: **+0.0%**)
- **Principales:** **USDT** $169.27B (-2.2% 30d) · **USDC** $69.06B (+0.2% 30d) · **USDe** $5.08B (+4.5% 30d) · **USDS** $4.76B (+53.1% 30d)

## 1. Foto oficial On-Chain — Anclas y Vigilancia (Carril C)

RUNE usa el módulo `thorchain-dex` para TVL, comisiones e ingresos. El precio corresponde al token.

| Nivel / Rol | Token | Precio | MCap (Rango) | FDV (MCap/FDV) | TVL | Fees 30d (an.) | Rev. 30d | Holders Revenue 30d | P/Fees (MCap / FDV) | Listados Tier-1 |
|---|---|---:|---|---|---|---|---|---|---:|---|
| Ancla On-Chain | AAVE | $92.750 | $1.43B (Medio (0.5–2.5B)) | $1.48B (97% 🟢) | $14.27B | $72.5M ($869.6M/a) | $20.6M | $0 | 1.6× / 1.7× | BN Spot + CB Spot |
| Ancla On-Chain | HYPE | $69.600 | $16.34B (Ancla (>2.5B)) | $65.95B (25% 🔴) | $7.27B | $110.9M ($1.33B/a) | $83.5M | $83.5M | 12.3× / 49.6× | BN Spot + CB Spot |
| Ancla On-Chain | UNI | $4.760 | $2.88B (Ancla (>2.5B)) | $4.21B (69% 🟡) | $2.73B | $51.3M ($615.7M/a) | $6.4M | $6.4M | 4.7× / 6.8× | BN Spot + CB Spot |
| Candidata 7,0/10 | SKY | $0.0423 | $977.8M (Medio (0.5–2.5B)) | $987.0M (99% 🟢) | $4.52B | $27.3M ($327.1M/a) | $15.5M | $7.4M | 3.0× / 3.0× | BN Spot + CB Spot |
| ⏳ Pendiente | PENDLE | $0.9753 | $170.0M (Núcleo (50–500M)) | $285.3M (60% 🟡) | $469.2M | $517k ($6.2M/a) | $514k | $336k | 27.4× / 46.0× | BN Spot + CB Spot |
| ⏳ Pendiente | ENA | $0.1213 | $1.65B (Medio (0.5–2.5B)) | $1.82B (91% 🟢) | $5.47B | $18.1M ($216.7M/a) | $254k | $0 | 7.6× / 8.4× | BN Spot + CB Spot |
| ⏳ Pendiente | JTO | $0.1691 | $93.4M (Núcleo (50–500M)) | $169.0M (55% 🟡) | $590.6M | $5.3M ($63.1M/a) | $283k | $4k | 1.5× / 2.7× | BN Spot + CB Spot |
| ⏳ Pendiente | MORPHO | $1.480 | $1.05B (Medio (0.5–2.5B)) | $1.48B (71% 🟡) | $9.02B | $37.8M ($454.1M/a) | $0 | $0 | 2.3× / 3.3× | BN Spot + CB Spot |
| ⏳ Pendiente | RAY | $1.260 | $341.1M (Núcleo (50–500M)) | $700.9M (49% 🔴) | $698.6M | $7.6M ($91.3M/a) | $1.2M | $728k | 3.7× / 7.7× | BN Spot + CB Spot |
| Vig. débil 4,5/10 | AERO | $0.4019 | $320.4M (Núcleo (50–500M)) | $858.3M (37% 🔴) | $272.1M | $9.8M ($117.4M/a) | $7.4M | $7.3M | 2.7× / 7.3× | BN Spot + CB Spot |
| Vig. débil 4,5/10 | RUNE | $0.4639 | $152.4M (Núcleo (50–500M)) | $164.1M (93% 🟢) | $48.3M | $4.1M ($49.7M/a) | $1.2M | $38k | 3.1× / 3.3× | BN Spot |

*Fuentes: DeFiLlama (`TVL`, `Fees`, `Revenue`, `Holders Revenue` agregados por `parentProtocol`), CoinGecko (`MCap`, `FDV`, `Precio`) y APIs en vivo de Coinbase/Binance. MCap/FDV: 🟢 ≥75% · 🟡 50–74% · 🔴 15–49% (overhang alto) · 🔴⚠️ <15% (overhang extremo o dato distorsionado por migración).*

## 2. Radar Pre-Listado Tier-1 (50M$ – 500M$ MCap con ingresos reales)

| Protocolo | Token | Categoría | MCap | MCap/FDV | Vol 24h | TVL | Fees 30d | Rev. 30d | Holders Revenue 30d | P/Fees | Estado Tier-1 |
|---|---|---|---:|---|---:|---:|---:|---:|---|---:|---|
| deBridge | DBR | Bridge | $102.4M | 65% 🟡 | $2.9M | $1.2M | $310k | $310k | $465k | 27.6× | Falta Binance |
| SUNSwap V2 | SUN | Dexs | $252.0M | 97% 🟢 | $10.3M | $519.2M | $1.1M | $108k | $41k | 18.3× | Falta Coinbase |

*Filtro anti-humo: Pool pre-filtrado hasta 180 protocolos agregados por `gecko_id` (Fees 30d ≥ $250k o Rev. ≥ $100k), Volumen 24h ≥ $1M y ausente en Binance Spot y/o Coinbase Spot. 🔴⚠️ <15%: overhang extremo o migración.*

## 3. Detector de Listados Tier-1 (APIs en vivo + Roadmap / Alpha)

- Cobertura parcial de listados. Fuentes sin actualizar · Binance Futures

### Anuncios Roadmap / Binance Alpha / Listados

- **[Coinbase Roadmap / Listados]** [Court halts single-stock perpetual futures trading on Kalshi, Coinbase, Bitnomial - CNBC](https://news.google.com/rss/articles/CBMivwFBVV95cUxPWENwSnpiOXV3ZTg1MmVKeXFXeWhRVktObE1Va2c5bVg3SmNDTElRWG8wT0JBeUlzd0wwZnUwMHp5R1FkODdjODNSR0pLcklKYnRWdnlyZWtuRFI0TzlSSE0zWDF6SFNLLU5rMzBOQXhjX2N6Y2ZrcFpKejNsWFZaSktkT2FDZmVrWWZnY2pVTFI0TEtjVXpZTjJBOGFEWE1RNWplNUF0aDZwb1hVdTl4QkVnRGZCQjBuSGV3OXlkaw?oc=5) — *CNBC*

## 4. Novedades por protocolo (Gobernanza Snapshot, Código GitHub y Alertas)

### Aave (AAVE — Ancla On-Chain)
- **Alertas tokenomics:** Holders Revenue reportado de cero en 30 días

### Hyperliquid (HYPE — Ancla On-Chain)
- **Alertas tokenomics:** ⚠️ Overhang alto (MCap/FDV 25%)

### Ethena (ENA — ⏳ Pendiente)
- **Alertas tokenomics:** Holders Revenue reportado de cero en 30 días

### Morpho (MORPHO — ⏳ Pendiente)
- **Alertas tokenomics:** Holders Revenue reportado de cero en 30 días

### Raydium (RAY — ⏳ Pendiente)
- **Alertas tokenomics:** ⚠️ Overhang alto (MCap/FDV 49%)

### Aero (ex-Aerodrome + Velodrome) (AERO — Vig. débil 4,5/10)
- **Alertas tokenomics:** ⚠️ Overhang alto (MCap/FDV 37%) · CoinGecko alternativo (`aero`)

## Avisos técnicos

- Binance Futures API: HTTP 451 (geo-bloqueo IP runner EE. UU.; se usa Binance Spot + radar prensa).
- Catálogos sin actualizar, se conserva la referencia previa si existe · Binance Futures
