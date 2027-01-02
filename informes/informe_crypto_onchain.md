# 2027-01-02 — Monitor On-Chain & Listados Crypto (Div. 2) v1.4.1

*Sincronizado con `sync_monitores.json` (2026-12-31).*

## 0. Termómetro Macro On-Chain (Liquidez Stablecoins)

- **Capitalización total Stablecoins:** **$280.03B** (7d: **+0.2%** · 30d: **-0.4%**)
- **Principales:** **USDT** $169.07B (-2.3% 30d) · **USDC** $68.68B (+0.1% 30d) · **USDe** $5.07B (+5.2% 30d) · **USDS** $5.05B (+31.7% 30d)

## 1. Foto oficial On-Chain — Anclas y Vigilancia (Carril C)

RUNE usa el módulo `thorchain-dex` para TVL, comisiones e ingresos. El precio corresponde al token.

| Nivel / Rol | Token | Precio | MCap (Rango) | FDV (MCap/FDV) | TVL | Fees 30d (an.) | Rev. 30d | Holders Revenue 30d | P/Fees (MCap / FDV) | Listados Tier-1 |
|---|---|---:|---|---|---|---|---|---|---:|---|
| Ancla On-Chain | AAVE | $89.870 | $1.39B (Medio (0.5–2.5B)) | $1.44B (97% 🟢) | $13.54B | $72.1M ($865.1M/a) | $18.7M | $0 | 1.6× / 1.7× | BN Spot + CB Spot |
| Ancla On-Chain | HYPE | $67.650 | $15.87B (Ancla (>2.5B)) | $64.10B (25% 🔴) | $7.20B | $111.7M ($1.34B/a) | $83.4M | $83.4M | 11.8× / 47.8× | BN Spot + CB Spot |
| Ancla On-Chain | UNI | $4.380 | $2.65B (Ancla (>2.5B)) | $3.87B (69% 🟡) | $2.60B | $49.2M ($589.9M/a) | $6.3M | $6.3M | 4.5× / 6.6× | BN Spot + CB Spot |
| Candidata 7,0/10 | SKY | $0.0431 | $995.5M (Medio (0.5–2.5B)) | $1.00B (99% 🟢) | $4.70B | $27.3M ($327.4M/a) | $15.6M | $7.4M | 3.0× / 3.1× | BN Spot + CB Spot |
| ⏳ Pendiente | PENDLE | $0.9145 | $159.4M (Núcleo (50–500M)) | $267.6M (60% 🟡) | $462.8M | $507k ($6.1M/a) | $503k | $330k | 26.2× / 44.0× | BN Spot + CB Spot |
| ⏳ Pendiente | ENA | $0.1128 | $1.53B (Medio (0.5–2.5B)) | $1.69B (91% 🟢) | $5.45B | $22.6M ($271.4M/a) | $225k | $0 | 5.6× / 6.2× | BN Spot + CB Spot |
| ⏳ Pendiente | JTO | $0.1572 | $86.8M (Núcleo (50–500M)) | $157.2M (55% 🟡) | $569.8M | $5.2M ($62.2M/a) | $277k | $3k | 1.4× / 2.5× | BN Spot + CB Spot |
| ⏳ Pendiente | MORPHO | $1.350 | $962.5M (Medio (0.5–2.5B)) | $1.35B (71% 🟡) | $8.78B | $37.7M ($452.5M/a) | $0 | $0 | 2.1× / 3.0× | BN Spot + CB Spot |
| ⏳ Pendiente | RAY | $1.190 | $322.6M (Núcleo (50–500M)) | $663.0M (49% 🔴) | $649.6M | $7.3M ($87.4M/a) | $1.1M | $698k | 3.7× / 7.6× | BN Spot + CB Spot |
| Vig. débil 4,5/10 | AERO | $0.3651 | $291.2M (Núcleo (50–500M)) | $779.7M (37% 🔴) | $266.4M | $9.7M ($116.4M/a) | $7.3M | $7.2M | 2.5× / 6.7× | BN Spot + CB Spot |
| Vig. débil 4,5/10 | RUNE | $0.4504 | $148.0M (Núcleo (50–500M)) | $159.3M (93% 🟢) | $46.8M | $3.8M ($45.5M/a) | $1.1M | $34k | 3.3× / 3.5× | BN Spot |

*Fuentes: DeFiLlama (`TVL`, `Fees`, `Revenue`, `Holders Revenue` agregados por `parentProtocol`), CoinGecko (`MCap`, `FDV`, `Precio`) y APIs en vivo de Coinbase/Binance. MCap/FDV: 🟢 ≥75% · 🟡 50–74% · 🔴 15–49% (overhang alto) · 🔴⚠️ <15% (overhang extremo o dato distorsionado por migración).*

## 2. Radar Pre-Listado Tier-1 (50M$ – 500M$ MCap con ingresos reales)

| Protocolo | Token | Categoría | MCap | MCap/FDV | Vol 24h | TVL | Fees 30d | Rev. 30d | Holders Revenue 30d | P/Fees | Estado Tier-1 |
|---|---|---|---:|---|---:|---:|---:|---:|---|---:|---|
| deBridge | DBR | Bridge | $99.1M | 65% 🟡 | $2.1M | $1.2M | $311k | $311k | $494k | 26.5× | Falta Binance |
| SUNSwap V2 | SUN | Dexs | $248.5M | 97% 🟢 | $10.4M | $518.4M | $1.1M | $104k | $40k | 18.7× | Falta Coinbase |

*Filtro anti-humo: Pool pre-filtrado hasta 180 protocolos agregados por `gecko_id` (Fees 30d ≥ $250k o Rev. ≥ $100k), Volumen 24h ≥ $1M y ausente en Binance Spot y/o Coinbase Spot. 🔴⚠️ <15%: overhang extremo o migración.*

## 3. Detector de Listados Tier-1 (APIs en vivo + Roadmap / Alpha)

- Cobertura parcial de listados. Fuentes sin actualizar · Binance Futures

### Anuncios Roadmap / Binance Alpha / Listados

- **[Coinbase Roadmap / Listados]** [Judge Pauses Stock Perpetuals Approvals for Coinbase, Kalshi - CoinMarketCap](https://news.google.com/rss/articles/CBMilwFBVV95cUxNeGNjeEFHWnI0R1ljSHRCYXI1b2pfTUVNclpLSzJ1Mmp0Z2J0T2xNUmRLZ3NnQndlXzFKZTgxMHdIZDZzM3dnMWtic0QtMXItS3JvYzEyMjZfb0dHcXZ0UzNDaUlWWG56bnUyNXAxMjhnenNvUGRmZEJQak9GQ3Y5Y09XdEJubERXY3FfenNxWFNTdEMxaUo4?oc=5) — *CoinMarketCap*
- **[Coinbase Roadmap / Listados]** [US judge blocks Kalshi and Coinbase stock perpetuals over leverage and SEC rules - The News International](https://news.google.com/rss/articles/CBMivwFBVV95cUxOYXA2VjhGMEJMNVJXLXB4eTc0UVp0VE51WlR1XzQwUUFOckVZdkdKTFc4WGVTR2JjVV9LZXotaHZlb3lLNzl5ZU5GRUtvenhnOUE1WDNvaWNqb2lBN1djV3N3OVRucEpFc2pwSHJUZW9YQnNRb3BKQ0Z6Wmd3WWZ4RzNudTJHcU5yRDhGZWNJeTNYX0RmbVpQWWZfTUpxdUcySDJzZWh5RUZrdTFCWEJRV3hDSXZCa05WajVzTDhuWdIBuwFBVV95cUxQaWx3OXRlelVkNVRnZDlBTTBaZ3Q1UjAxcmM2MHZReEU1ZnVJb09qWE5mMXNNVWZwMUNkdURWMHRyUENwcWJ1Z2tUQklVU1NIVVZvMHhRdVFOSURETU14c2VkZ1pubW55cU1WNXV5d3RaSS1Fdi1fWXp6SGVzV1h4MTEyS2J5ZUFDR25jTzZqSWxpWGprMG5iMUVSeUdUaWx0ZUtJWjlmdFo1ZnhxeDdPM0tqOEViVTJoVHB3?oc=5) — *The News International*
- **[Binance Alpha / Futures / Listados]** [Binance Spot Trading - Rapid Note-Taking App For Android - App Store - lorena.sp.gov.br](https://news.google.com/rss/articles/CBMimAFBVV95cUxPMGlTMFFIR2lVbmhnSEU4cHdzbldOb3NZQXo4ZGNES2o2OXR1aWZmcHRwMy1zc3E0MnI5czZYVnppNTBfbUJVWXloN2s2dEkxWkg1SVRJdVYybDRVdXIyNFBMeVBDTUVmYlYyQTBfdjE4RlhtWEhCUVgySGhGSUNEZUtjWTZydjR6SXBWdFdZTHI2SkpITlowLQ?oc=5) — *lorena.sp.gov.br*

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
