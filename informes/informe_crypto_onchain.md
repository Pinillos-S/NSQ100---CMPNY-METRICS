# 2027-01-01 — Monitor On-Chain & Listados Crypto (Div. 2) v1.4.1

*Sincronizado con `sync_monitores.json` (2026-12-31).*

## 0. Termómetro Macro On-Chain (Liquidez Stablecoins)

- **Capitalización total Stablecoins:** **$280.10B** (7d: **+0.2%** · 30d: **-0.4%**)
- **Principales:** **USDT** $169.05B (-2.4% 30d) · **USDC** $68.80B (-0.0% 30d) · **USDe** $5.08B (+5.0% 30d) · **USDS** $5.03B (+30.8% 30d)

## 1. Foto oficial On-Chain — Anclas y Vigilancia (Carril C)

RUNE usa el módulo `thorchain-dex` para TVL, comisiones e ingresos. El precio corresponde al token.

| Nivel / Rol | Token | Precio | MCap (Rango) | FDV (MCap/FDV) | TVL | Fees 30d (an.) | Rev. 30d | Holders Revenue 30d | P/Fees (MCap / FDV) | Listados Tier-1 |
|---|---|---:|---|---|---|---|---|---|---:|---|
| Ancla On-Chain | AAVE | $96.100 | $1.48B (Medio (0.5–2.5B)) | $1.54B (97% 🟢) | $14.14B | $72.2M ($866.5M/a) | $20.6M | $0 | 1.7× / 1.8× | BN Spot + CB Spot |
| Ancla On-Chain | HYPE | $72.170 | $16.94B (Ancla (>2.5B)) | $68.40B (25% 🔴) | $7.29B | $110.7M ($1.33B/a) | $83.4M | $83.4M | 12.7× / 51.5× | BN Spot + CB Spot |
| Ancla On-Chain | UNI | $4.860 | $2.94B (Ancla (>2.5B)) | $4.29B (69% 🟡) | $2.70B | $50.3M ($603.3M/a) | $6.4M | $6.4M | 4.9× / 7.1× | BN Spot + CB Spot |
| Candidata 7,0/10 | SKY | $0.0440 | $1.02B (Medio (0.5–2.5B)) | $1.03B (99% 🟢) | $4.70B | $27.3M ($327.1M/a) | $15.6M | $7.4M | 3.1× / 3.1× | BN Spot + CB Spot |
| ⏳ Pendiente | PENDLE | $0.9926 | $173.1M (Núcleo (50–500M)) | $290.4M (60% 🟡) | $467.8M | $512k ($6.1M/a) | $508k | $333k | 28.2× / 47.3× | BN Spot + CB Spot |
| ⏳ Pendiente | ENA | $0.1253 | $1.70B (Medio (0.5–2.5B)) | $1.88B (91% 🟢) | $5.46B | $22.6M ($271.7M/a) | $227k | $0 | 6.3× / 6.9× | BN Spot + CB Spot |
| ⏳ Pendiente | JTO | $0.1743 | $96.3M (Núcleo (50–500M)) | $174.3M (55% 🟡) | $598.2M | $5.2M ($62.6M/a) | $278k | $4k | 1.5× / 2.8× | BN Spot + CB Spot |
| ⏳ Pendiente | MORPHO | $1.500 | $1.07B (Medio (0.5–2.5B)) | $1.50B (71% 🟡) | $9.01B | $37.8M ($453.8M/a) | $0 | $0 | 2.3× / 3.3× | BN Spot + CB Spot |
| ⏳ Pendiente | RAY | $1.270 | $342.9M (Núcleo (50–500M)) | $704.7M (49% 🔴) | $682.1M | $7.5M ($90.3M/a) | $1.2M | $720k | 3.8× / 7.8× | BN Spot + CB Spot |
| Vig. débil 4,5/10 | AERO | $0.4017 | $320.3M (Núcleo (50–500M)) | $857.9M (37% 🔴) | $271.6M | $9.8M ($117.0M/a) | $7.4M | $7.2M | 2.7× / 7.3× | BN Spot + CB Spot |
| Vig. débil 4,5/10 | RUNE | $0.4706 | $154.6M (Núcleo (50–500M)) | $166.4M (93% 🟢) | $48.5M | $4.0M ($47.9M/a) | $1.1M | $36k | 3.2× / 3.5× | BN Spot |

*Fuentes: DeFiLlama (`TVL`, `Fees`, `Revenue`, `Holders Revenue` agregados por `parentProtocol`), CoinGecko (`MCap`, `FDV`, `Precio`) y APIs en vivo de Coinbase/Binance. MCap/FDV: 🟢 ≥75% · 🟡 50–74% · 🔴 15–49% (overhang alto) · 🔴⚠️ <15% (overhang extremo o dato distorsionado por migración).*

## 2. Radar Pre-Listado Tier-1 (50M$ – 500M$ MCap con ingresos reales)

| Protocolo | Token | Categoría | MCap | MCap/FDV | Vol 24h | TVL | Fees 30d | Rev. 30d | Holders Revenue 30d | P/Fees | Estado Tier-1 |
|---|---|---|---:|---|---:|---:|---:|---:|---|---:|---|
| deBridge | DBR | Bridge | $102.2M | 65% 🟡 | $2.0M | $1.2M | $310k | $310k | $477k | 27.5× | Falta Binance |
| SUNSwap V2 | SUN | Dexs | $251.5M | 97% 🟢 | $11.3M | $518.8M | $1.1M | $105k | $40k | 19.0× | Falta Coinbase |

*Filtro anti-humo: Pool pre-filtrado hasta 180 protocolos agregados por `gecko_id` (Fees 30d ≥ $250k o Rev. ≥ $100k), Volumen 24h ≥ $1M y ausente en Binance Spot y/o Coinbase Spot. 🔴⚠️ <15%: overhang extremo o migración.*

## 3. Detector de Listados Tier-1 (APIs en vivo + Roadmap / Alpha)

- Cobertura parcial de listados. Fuentes sin actualizar · Binance Futures

### Anuncios Roadmap / Binance Alpha / Listados

- **[Coinbase Roadmap / Listados]** [Coinbase Derivatives sets December 2036 expiry on 58 stock and ETF perpetual contracts - Crypto Briefing](https://news.google.com/rss/articles/CBMieEFVX3lxTE1XUF85SzdFWmtzMWFKXzRNN1pMb245aHlqVE54aGk5U2NocDh2bGFzVFBaZHVRemtuMWdPOWRCN2ZHSDZmeEhlX1ZmSkxYdGZaUHZDWjl2SHNQdU40TXdXaUxXM3VldGlrcTNEOWRpQjFoZWUwTFE4bw?oc=5) — *Crypto Briefing*
- **[Coinbase Roadmap / Listados]** [A Federal Judge Halts Single Stock Perpetual Trading on Kalshi, Coinbase and Bitnomial - Howl.Link](https://news.google.com/rss/articles/CBMiO0FVX3lxTE5tdTNXVFUyb1h2cEd1NVcwakxIYU15UVA5WWJ3TzdKUXdTY25QOE5NaTdSMWljTmhHLWNz?oc=5) — *Howl.Link*
- **[Coinbase Roadmap / Listados]** [Coinbase Plans to Add Expiration Dates to U.S. Stock Perpetual Futures to Bring Them Within Regulatory Framework - WEEX](https://news.google.com/rss/articles/CBMi_AFBVV95cUxPM0xSMUFGTmFNdlBmdGJ0RkM4WUZiYnZZcmhuNGNMUVZWbmlpSklLc1RtZXQ2R0xUb0VpVUFjbXRMOWJ2VWZqWHMxVnRVOFYwT25pZTY5Q2RlWkZPNFJtMEZ4blN5c2ZwcUdCVW5LRVcyd1R5SVJJckhZcnNxQ3UtSWxMUy00ZXpfNUtNYWJ5VE12SkxxVm9zdV9aTzQzV2lwM255NzlSeGdPelkwWG05WFdmaUpTUUNsZDduRl9fTHRhWUlWWUVmWnhDb09pVHpZeFkwSWRoMUoyd1lyTXZlM2FJSjZFMDNUMk5SQzF3NGZFcFVoQTVPdWs2SzQ?oc=5) — *WEEX*
- **[Coinbase Roadmap / Listados]** [Coinbase Files New Rule After Court Blocks Equity Perpetual Trading - The Crypto Times](https://news.google.com/rss/articles/CBMiqgFBVV95cUxPUUxVUWRVSkJ1dHlVNlJ5Wi03c1lyZU9HbG9tMUM0THZ0UFI3ZkNPa1huVjkzRFZ2NndMMTlyODR6OGxpbWtCSGluNkhZQy1rU3NGRXBMTlZTZ0ltcG9vM1cxekU2OXlFSUVKdXhyaDRGWllvUDhJRWNTc2Q0eDZvbG0tM0dEQkJDMF95LTZUaG40ZlVzeG1mYzU5Sm8zcnBObTlYRWVRT2VBQQ?oc=5) — *The Crypto Times*
- **[Coinbase Roadmap / Listados]** [Coinbase Seeks 2036 Expiration for 58 Stock Perpetual Contracts - TOKENPOST](https://news.google.com/rss/articles/CBMiW0FVX3lxTE1wY0EtZVdNUVR2VEFfZTJnS29zTzNfSklnb3JBeVBqdnBtbUJRRnNfVU5ZSXBvY1VnOUh3NFcyaFg5R1hEeXJNQlpQYzFiTmIzZ2NiUXEyaDZDMmM?oc=5) — *TOKENPOST*
- **[Coinbase Roadmap / Listados]** [Huge DOGECOIN RALLY After Musk Tweet, COINBASE Listing News - NewsBreak: Local News & Alerts](https://news.google.com/rss/articles/CBMiuwFBVV95cUxPVGVPSG1YQ3ZZdHVaZ21NcFVGck5wRExOYml6dlZBNDdMX0owQnR6X29WTUdvOGl3b1lFcWdhYXYxcVBrQzhTa2VCUTYzZHNaelQwQXhpZEk3UE5ucUc1TXdSZExFY3ZWMmtYbjA2RTZLdEllUDJ2VXFCai1TR19GN3V6b1BwUXlMNlpPLTBPUVc0ZnU3ZWFrY19yM0dFWExGT3pjdEU3c3pEeTVWU3FOYjBrandFc2VvVFRV?oc=5) — *NewsBreak: Local News & Alerts*
- **[Binance Alpha / Futures / Listados]** [Binance Alpha Spotlight Market Cap Falls 8.99% in Sector Snapshot - TOKENPOST](https://news.google.com/rss/articles/CBMiWkFVX3lxTE8wWFlGdWI0WVo2OXhjUDRzVHI4QTVwY1NobTZDb2paNldfYUluNzE0R050cTVjMFRiSWdEQzdwLU5vcC1aUURvNEpGVUhZX0F6NFhLLU5PRmZ4QQ?oc=5) — *TOKENPOST*
- **[Binance Alpha / Futures / Listados]** [Binance Alpha Trading Competition: Trade Impossible Cloud Network (ICNT) and Share $200K Worth of Rewards (2026-12-31) - Binance](https://news.google.com/rss/articles/CBMikAFBVV95cUxPV2JoZ2NXYWxZN05JVkJTY2xrM0pZb1pvRm9oUWVzd2QxU2xLUkphU0l5OUN0bWxzTGJIb2lQOGdRaDMzdHRfU1NJOHlvUzQ2UWM2UTMzazRNN3NDOHNEVWtjckI1dG41TXpVZnllNi05Z1RjTXZGRWRaX0d3dXhXRFFnMVdVLTJ1V3dGdzdvLWs?oc=5) — *Binance*

## 4. Novedades por protocolo (Gobernanza Snapshot, Código GitHub y Alertas)

### Aave (AAVE — Ancla On-Chain)
- **Alertas tokenomics:** Holders Revenue reportado de cero en 30 días

### Hyperliquid (HYPE — Ancla On-Chain)
- **Alertas tokenomics:** ⚠️ Overhang alto (MCap/FDV 25%)

### Ethena (ENA — ⏳ Pendiente)
- **Alertas tokenomics:** Holders Revenue reportado de cero en 30 días

### Morpho (MORPHO — ⏳ Pendiente)
- **Alertas tokenomics:** Holders Revenue reportado de cero en 30 días · Liquidez baja (Vol/MCap < 1%)

### Raydium (RAY — ⏳ Pendiente)
- **Alertas tokenomics:** ⚠️ Overhang alto (MCap/FDV 49%)

### Aero (ex-Aerodrome + Velodrome) (AERO — Vig. débil 4,5/10)
- **Alertas tokenomics:** ⚠️ Overhang alto (MCap/FDV 37%) · CoinGecko alternativo (`aero`)

## Avisos técnicos

- Binance Futures API: HTTP 451 (geo-bloqueo IP runner EE. UU.; se usa Binance Spot + radar prensa).
- Catálogos sin actualizar, se conserva la referencia previa si existe · Binance Futures
