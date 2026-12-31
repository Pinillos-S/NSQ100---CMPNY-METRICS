"""Monitor On-Chain Verificable & Radar Listados Tier-1 — Crypto División 2 (v1.4.1).
Solo usa la librería estándar (Python 3.12). Coste 0 en GitHub Actions.
Fuentes públicas sin API key: DeFiLlama, CoinGecko Free, Coinbase Exchange,
Binance Market Data (data-api.binance.vision), Snapshot GraphQL, GitHub REST y GNews filtrado.

Cambios v1.2 (2026-12-23):
- cargar_defillama() y resolver_llama(): guardado de `k_can` por entrada y soporte `llama_sumar=True`
  para sumar protocolos fusionados cuyos submódulos aún tengan `parentProtocol` separado en DeFiLlama
  (sin doble conteo si ya comparten `k_can`).
- AERO: añadidos slugs `aero-dex` y familia `velodrome*`, activado `llama_sumar=True` y `gecko_ids_alt`
  (`aero`, `aero-finance`) para rescatar TVL, Fees, Revenue, Holders Revenue y circulante post-fusión.
- Alerta transparente en Sección 4 cuando se agregan múltiples `parentProtocol` en DeFiLlama.
"""
import gzip
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# ─── CONFIGURACIÓN ON-CHAIN (CARRIL C: 0–10) ──────────────────────────────────
# Anclas (>2.5B$ o referentes estructurales con ingresos reales verificables)
ANCLAS = {
    "HYPE": {
        "nombre": "Hyperliquid",
        "llama_keys": ["hyperliquid", "hyperliquid-perps"],
        "gecko_id": "hyperliquid",
        "snapshot": "",
        "github": "hyperliquid-dex/hyperliquid-python-sdk",
    },
    "AAVE": {
        "nombre": "Aave",
        "llama_keys": ["aave", "aave-v3"],
        "gecko_id": "aave",
        "snapshot": "aave.eth",
        "github": "aave/aave-v3-core",
    },
    "UNI": {
        "nombre": "Uniswap",
        "llama_keys": ["uniswap", "uniswap-v3"],
        "gecko_id": "uniswap",
        "snapshot": "uniswapgovernance.eth",
        "github": "Uniswap/v4-core",
    },
    "SKY": {
        "nombre": "Sky (ex-MakerDAO)",
        "llama_keys": ["sky", "makerdao", "maker"],
        "gecko_id": "sky",
        "snapshot": "",
        "github": "",
    },
}

# Nivel 1 — CANDIDATAS ON-CHAIN (≥ 7,0 en Rúbrica Carril C)
CANDIDATAS = {}

# Nivel 2 — VIGILANCIA ALTA (6,0–<7,0 o pendientes de auditar en Carril C)
VIGILANCIA_ALTA = {
    "PENDLE": {
        "nombre": "Pendle",
        "nota": "pend. nota",
        "llama_keys": ["pendle"],
        "gecko_id": "pendle",
        "snapshot": "pendlefinance.eth",
        "github": "pendle-finance/pendle-core-v2-public",
    },
    "ENA": {
        "nombre": "Ethena",
        "nota": "pend. nota",
        "llama_keys": ["ethena", "ethena-usde"],
        "gecko_id": "ethena",
        "snapshot": "ethena.eth",
        "github": "",
    },
    "JTO": {
        "nombre": "Jito",
        "nota": "pend. nota",
        "llama_keys": ["jito", "jito-liquid-staking", "jito-mev-tips"],
        "gecko_id": "jito-governance-token",
        "snapshot": "jito.eth",
        "github": "jito-foundation/jito-solana",
    },
    "AERO": {
        "nombre": "Aero (ex-Aerodrome + Velodrome)",
        "nota": "pend. nota",
        "llama_keys": [
            "aero", "aero-dex", "aerodrome", "aerodrome-slipstream", "aerodrome-v1",
            "velodrome", "velodrome-slipstream", "velodrome-v2", "velodrome-v1",
        ],
        "llama_sumar": True,
        "gecko_id": "aerodrome-finance",
        "gecko_ids_alt": ["aero", "aero-finance"],
        "snapshot": "",
        "github": "aerodrome-finance/contracts",
    },
    "MORPHO": {
        "nombre": "Morpho",
        "nota": "pend. nota",
        "llama_keys": ["morpho", "morpho-blue"],
        "gecko_id": "morpho",
        "snapshot": "morpho.eth",
        "github": "morpho-org/morpho-blue",
    },
    "RAY": {
        "nombre": "Raydium",
        "nota": "pend. nota",
        "llama_keys": ["raydium", "raydium-amm"],
        "gecko_id": "raydium",
        "snapshot": "",
        "github": "raydium-io/raydium-clmm",
    },
}

# Nivel 3 — VIGILANCIA DÉBIL (4,0–<6,0 en Rúbrica Carril C)
VIGILANCIA_DEBIL = {}

# Nivel 3 — DESCARTADOS (tokens excluidos del radar automático pre-listado)
DESCARTADOS_SIMBOLOS = {
    "USDT", "USDC", "DAI", "USDS", "USDE", "FDUSD", "PYUSD", "TUSD", "FRAX",
    "BUSD", "GUSD", "USDP", "RLUSD", "EURC", "CRVUSD", "GHO", "LUSD", "USDD",
    "WBTC", "WETH", "STETH", "WSTETH", "CBETH", "RETH", "WEETH", "EZETH",
    "BTC", "ETH", "SOL", "BNB", "XRP", "ADA", "DOGE", "TRX",
}
CATEGORIAS_EXCLUIDAS_RADAR = {"CEX", "Stablecoin", "Basis Trading"}

# Rangos de Market Cap específicos para Tokens (en M$)
MCAP_RADAR_MIN = 50.0        # < 50 M$: demasiado ruido / manipulación
MCAP_RADAR_MAX = 500.0       # 50–500 M$: núcleo asimétrico pre-listado Tier-1
MCAP_CONSOLIDACION = 2_500.0 # 500–2.500 M$: consolidación; > 2.500 M$: ancla

# Umbrales mínimos anti-humo para el Radar Pre-Listado Tier-1
RADAR_FEES_30D_MIN = 250_000.0   # >= 250k $/30d (~3 M$/año en fees reales)
RADAR_REV_30D_MIN = 100_000.0    # >= 100k $/30d en revenue si fees < 250k
RADAR_VOL_24H_MIN = 1_000_000.0  # >= 1 M$/día volumen spot mínimo
MAX_PRE_RADAR = 180              # Pool ampliado para cubrir 2 lotes CoinGecko (per_page=100)
MAX_RADAR_PRELISTADO = 15

# Umbral de alerta de overhang extremo / posible dato distorsionado por migración
OVERHANG_EXTREMO_PCT = 15.0

DIAS = 7
MAX_NOTICIAS = 6

# Consultas filtradas para señales previas de listados Tier-1 (con ventana explícita en GNews)
CONSULTAS_LISTADOS = [
    (
        "Coinbase Roadmap / Listados",
        f'("Coinbase" AND (roadmap OR "will list" OR "lists" OR "listing" OR "adds" OR "support for" OR "spot trading" OR "perpetual")) when:{DIAS}d',
    ),
    (
        "Binance Alpha / Futures / Listados",
        f'("Binance" AND ("Binance Alpha" OR "Will List" OR "Launchpool" OR "Megadrop" OR "HODLer Airdrop" OR "Perpetual Contract" OR "spot trading" OR "new listing")) when:{DIAS}d',
    ),
]

ESTADO = Path("datos/vistos_crypto_onchain.json")
INFORME = Path("informes/informe_crypto_onchain.md")

# ─── PATRONES ANTI-RUIDO Y BANDERAS DE GOBERNANZA ─────────────────────────────
PATRON_RUIDO = re.compile(
    r"\b(coinpedia|u\.today|ambcrypto|cryptopotato|watcher\.guru|zycrypto|"
    r"newsbtc|bitcoinist|beincrypto|coingape|cryptonews|the crypto basic|"
    r"finbold|dailycoin|fxstreet|cryptopolitan|coinchapter|coincodex|"
    r"kalkine|onebullex|aktiencheck|biggo|mlq\.ai|scanx\.trade|"
    r"motley fool|investorplace|analytics insight|blockonomi|nulltx|"
    r"price prediction|could surge|could hit|next 100x|millionaire|to the moon|"
    r"why .+ is pumping|top \d+ altcoins|best crypto to buy|"
    r"could be worth|worth this much|prediction:|a \$\d[\d,]* investment|"
    r"the sun nigeria|electric choice)\b",
    re.I,
)

PATRON_EXCHANGE_TIER1 = re.compile(r"\b(coinbase|binance)\b", re.I)

PATRON_LISTADO_CLAVE = re.compile(
    r"\b(roadmap|binance alpha|alpha spotlight|launchpool|megadrop|hodler airdrop|"
    r"will list|will support|lists\b|listing|adds\s+.{1,40}\s+to\s+(?:the\s+)?roadmap|"
    r"adds\s+(?:support|trading)|perpetual\s+contracts?|perpetuals?|pre-?market|"
    r"spot\s+trading|new\s+listing|listing\s+pair)\b",
    re.I,
)

BANDERAS_GOB_POS = [
    ("fee switch", r"\bfee\s*switch\b"),
    ("buyback / recompra", r"\b(buyback|buy-?back|repurchase|assistance\s+fund)\b"),
    ("burn / quema", r"\b(token\s+burn|burn\s+mechanism|fee\s+burn)\b"),
    ("revenue share", r"\b(revenue\s+shar|real\s+yield|staking\s+rewards?\s+from\s+fees)\b"),
]
BANDERAS_GOB_CAUT = [
    ("treasury spend", r"\b(treasury|grant|budget|allocation)\b"),
    ("emissions / incentives", r"\b(emission|incentive|liquidity\s+mining)\b"),
    ("unlock / vesting", r"\b(unlock|vesting|cliff)\b"),
    ("tokenomics / migration", r"\b(tokenomics|token\s+migration|rebrand)\b"),
]
BANDERAS_GOB_RIESGO = [
    ("mint / inflation", r"\b(mint\s+new|increase\s+supply|inflation\s+rate)\b"),
    ("exploit / pause", r"\b(exploit|hack|emergency\s+pause|bad\s+debt|insolvency)\b"),
    ("delist / sunset", r"\b(delist|sunset|wind\s+down|deprecate)\b"),
]

STOPWORDS_TITULO = {
    "the", "and", "for", "with", "that", "from", "this", "into", "over",
    "after", "about", "amid", "says", "said", "will", "new", "crypto",
    "token", "tokens", "coin", "price", "market", "news", "report",
}


# ─── RED ──────────────────────────────────────────────────────────────────────
def descargar(url, pausa=0.3, reintentos=3, accept="application/json", data=None, headers_extra=None):
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; monitor-crypto-onchain/1.1)",
        "Accept": accept,
        "Accept-Encoding": "gzip",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if headers_extra:
        headers.update(headers_extra)

    for intento in range(reintentos):
        try:
            req = urllib.request.Request(url, data=data, headers=headers)
            with urllib.request.urlopen(req, timeout=35) as r:
                crudo = r.read()
                enc = (r.headers.get("Content-Encoding") or "").lower()
            if "gzip" in enc or crudo[:2] == b"\x1f\x8b":
                crudo = gzip.decompress(crudo)
            time.sleep(pausa)
            return crudo
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and intento < reintentos - 1:
                ra = e.headers.get("Retry-After") if e.headers else None
                espera = int(ra) if ra and ra.isdigit() else min(60, 15 * (2 ** intento))
                time.sleep(espera)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if intento < reintentos - 1:
                time.sleep(5 * (intento + 1))
                continue
            raise


def get_json(url, pausa=0.35, reintentos=3, headers_extra=None):
    return json.loads(descargar(url, pausa=pausa, reintentos=reintentos, headers_extra=headers_extra).decode("utf-8"))


def post_json(url, payload, pausa=0.35, reintentos=3):
    body = json.dumps(payload).encode("utf-8")
    raw = descargar(
        url,
        pausa=pausa,
        reintentos=reintentos,
        data=body,
        headers_extra={"Content-Type": "application/json"},
    )
    return json.loads(raw.decode("utf-8"))


# ─── FORMATEO Y HELPERS ───────────────────────────────────────────────────────
def _a_float(val):
    if val is None or val == "":
        return 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def limpiar_celda(txt):
    return re.sub(r"\s+", " ", str(txt or "")).replace("|", "/").strip()


def fmt_usd(val):
    if val is None:
        return "s/d"
    av = abs(val)
    signo = "-" if val < 0 else ""
    if av >= 1e9:
        return f"{signo}${av / 1e9:,.2f}B"
    if av >= 1e6:
        return f"{signo}${av / 1e6:,.1f}M"
    if av >= 1e3:
        return f"{signo}${av / 1e3:,.0f}k"
    return f"{signo}${av:,.0f}"


def fmt_px(val):
    if val is None:
        return "s/d"
    if val >= 100:
        return f"${val:,.2f}"
    if val >= 1:
        return f"${val:,.3f}"
    return f"${val:,.4f}"


def fmt_pct(val):
    if val is None:
        return "s/d"
    return f"{val:+.1f}%"


def clasificar_mcap_token(mcap):
    if mcap is None or mcap <= 0:
        return "s/d"
    m = mcap / 1e6
    if m < MCAP_RADAR_MIN:
        return "Micro (<50M)"
    if m <= MCAP_RADAR_MAX:
        return "Núcleo (50–500M)"
    if m <= MCAP_CONSOLIDACION:
        return "Medio (0.5–2.5B)"
    return "Ancla (>2.5B)"


def evaluar_overhang(mcap, fdv):
    if not mcap or not fdv or mcap <= 0 or fdv <= 0 or mcap > fdv:
        return None, "s/d"
    ratio = (mcap / fdv) * 100.0
    if ratio >= 75.0:
        eti = f"{ratio:.0f}% 🟢"
    elif ratio >= 50.0:
        eti = f"{ratio:.0f}% 🟡"
    elif ratio >= OVERHANG_EXTREMO_PCT:
        eti = f"{ratio:.0f}% 🔴"
    else:
        eti = f"{ratio:.0f}% 🔴⚠️"
    return ratio, eti


def escanear_banderas_gob(texto):
    if not texto:
        return []
    salida = []
    for icono, lista in (("🟢", BANDERAS_GOB_POS), ("🟡", BANDERAS_GOB_CAUT), ("🔴", BANDERAS_GOB_RIESGO)):
        enc = [eti for eti, pat in lista if re.search(pat, texto, re.I)]
        if enc:
            salida.append(f"{icono} " + ", ".join(enc))
    return salida


def deduplicar_noticias(items, umbral=0.50):
    def tokens(titulo):
        return {w for w in re.findall(r"[a-z0-9]{3,}", titulo.lower()) if w not in STOPWORDS_TITULO}

    unicas, vistas_tok = [], []
    for it in items:
        tok = tokens(it["titulo"])
        dup = False
        if tok:
            for prev in vistas_tok:
                u = tok | prev
                if u and (len(tok & prev) / len(u)) >= umbral:
                    dup = True
                    break
        if not dup:
            unicas.append(it)
            if tok:
                vistas_tok.append(tok)
    return unicas


# ─── 1. MACRO STABLECOINS (DEFILLAMA) ─────────────────────────────────────────
def obtener_macro_stablecoins():
    datos = get_json("https://stablecoins.llama.fi/stablecoins?includePrices=false", pausa=0.4)
    activos = datos.get("peggedAssets", [])
    tot_act = tot_7d = tot_30d = 0.0
    top = []
    for a in activos:
        cur = _a_float((a.get("circulating") or {}).get("peggedUSD"))
        w1 = _a_float((a.get("circulatingPrevWeek") or {}).get("peggedUSD"))
        m1 = _a_float((a.get("circulatingPrevMonth") or {}).get("peggedUSD"))
        if cur <= 0:
            continue
        tot_act += cur
        tot_7d += w1
        tot_30d += m1
        top.append((a.get("symbol", "?"), cur, ((cur - m1) / m1 * 100.0) if m1 > 0 else None))
    top.sort(key=lambda x: x[1], reverse=True)
    chg_7d = ((tot_act - tot_7d) / tot_7d * 100.0) if tot_7d > 0 else None
    chg_30d = ((tot_act - tot_30d) / tot_30d * 100.0) if tot_30d > 0 else None
    return {"total": tot_act, "chg_7d": chg_7d, "chg_30d": chg_30d, "top": top[:4]}


# ─── 2. DEFILLAMA (TVL + FEES + REVENUE + HOLDERS REVENUE) ────────────────────
def _clave_canonica(item, slug_a_padre=None):
    parent = (item.get("parentProtocol") or "").strip()
    if parent:
        return parent.split("#", 1)[-1].strip().lower()
    slug = (item.get("slug") or "").strip().lower()
    if slug_a_padre and slug in slug_a_padre:
        return slug_a_padre[slug]
    return slug or (item.get("name") or "").strip().lower()


def _importe_observado(valor):
    if valor is None or isinstance(valor, bool):
        return None
    try:
        numero = float(valor)
    except (ValueError, TypeError, OverflowError):
        return None
    return numero if abs(numero) < float("inf") else None


def _sumar_importes(a, b):
    return None if a is None or b is None else a + b


def _indice_flujos(filas, padres, prefijo):
    """Prioriza el total de la familia y conserva los módulos sin sumarlos dos veces."""
    familias, res = {}, {}
    campos = ("24h", "7d", "30d")
    for p in filas:
        slug = (p.get("slug") or "").strip().lower()
        padre = _clave_canonica(p, padres)
        if not padre:
            continue
        clave = slug or (p.get("name") or padre).strip().lower()
        grupo = familias.setdefault(padre, {})
        importes = {f"{prefijo}_{d}": _importe_observado(p.get("total" + d)) for d in campos}
        if clave in grupo:
            for k, valor in importes.items():
                if grupo[clave][k] != valor:
                    grupo[clave][k] = None
            continue
        grupo[clave] = dict(k_can=padre, canonica=clave == padre,
                            nombre=p.get("displayName") or p.get("name") or padre,
                            category=p.get("category") or "", **importes)
    for padre, grupo in familias.items():
        res.update(grupo)
        if padre in grupo:
            continue
        total = dict(next(iter(grupo.values())), canonica=True)
        for d in campos:
            k = f"{prefijo}_{d}"
            cifras = [x[k] for x in grupo.values()]
            total[k] = sum(cifras) if None not in cifras else None
        res[padre] = total
    return res


def cargar_defillama(errores):
    prot_idx = {}
    slug_a_padre = {}
    try:
        raw_prots = get_json("https://api.llama.fi/protocols", pausa=0.5)
        # Primera pasada: mapa slug → parentProtocol canónico (para /overview/fees si omite parentProtocol)
        for p in raw_prots:
            parent = (p.get("parentProtocol") or "").strip()
            slug = (p.get("slug") or "").strip().lower()
            if parent and slug:
                slug_a_padre[slug] = parent.split("#", 1)[-1].strip().lower()

        vistos_slug_prot = set()
        for p in raw_prots:
            slug = (p.get("slug") or "").strip().lower()
            k_can = _clave_canonica(p, slug_a_padre)
            if not k_can:
                continue
            if slug and slug in vistos_slug_prot:
                continue
            if slug:
                vistos_slug_prot.add(slug)

            tvl = _a_float(p.get("tvl"))
            mcap = _a_float(p.get("mcap")) if p.get("mcap") else None
            gecko = (p.get("gecko_id") or "").strip().lower()
            sym = (p.get("symbol") or "").strip().upper()
            if sym in ("-", "NONE", "NULL"):
                sym = ""
            cat = p.get("category") or ""
            nombre = p.get("name") or slug or k_can
            es_grupo = bool(p.get("parentProtocol"))

            for k in ({k_can, slug} - {""}):
                if k not in prot_idx:
                    prot_idx[k] = {
                        "key": k,
                        "k_can": k_can,
                        "canonica": (k == k_can),
                        "nombre": k_can.upper() if (k == k_can and es_grupo and nombre.lower().startswith(k_can + " ")) else nombre,
                        "symbol": sym,
                        "gecko_id": gecko,
                        "category": cat,
                        "tvl": 0.0,
                        "mcap_llama": mcap,
                        "max_child_tvl": -1.0,
                    }
                ent = prot_idx[k]
                if k == k_can:
                    ent["canonica"] = True
                    ent["tvl"] += tvl
                else:
                    ent["tvl"] = max(ent["tvl"], tvl)

                # Conservar metadatos del submódulo dominante por TVL (o rellenar vacíos)
                if tvl > ent["max_child_tvl"]:
                    ent["max_child_tvl"] = tvl
                    if sym:
                        ent["symbol"] = sym
                    if gecko:
                        ent["gecko_id"] = gecko
                    if mcap:
                        ent["mcap_llama"] = mcap
                    if cat:
                        ent["category"] = cat
                    if k != k_can:
                        ent["nombre"] = nombre
                else:
                    if not ent["gecko_id"] and gecko:
                        ent["gecko_id"] = gecko
                    if not ent["symbol"] and sym:
                        ent["symbol"] = sym
                    if not ent["mcap_llama"] and mcap:
                        ent["mcap_llama"] = mcap
                    if not ent["category"] and cat:
                        ent["category"] = cat
    except Exception as e:
        errores.append(f"DeFiLlama /protocols: {e}")

    def _cargar_overview(data_type, campo_pref):
        url = (
            "https://api.llama.fi/overview/fees"
            f"?excludeTotalDataChart=true&excludeTotalDataChartBreakdown=true&dataType={data_type}"
        )
        res = {}
        try:
            datos = get_json(url, pausa=0.5)
            res = _indice_flujos(datos.get("protocols", []), slug_a_padre, campo_pref)
        except Exception as e:
            errores.append(f"DeFiLlama {data_type}: {e}")
        return res

    fees = _cargar_overview("dailyFees", "fees")
    rev = _cargar_overview("dailyRevenue", "rev")
    hrev = _cargar_overview("dailyHoldersRevenue", "hrev")
    return prot_idx, fees, rev, hrev


def _elegir_entrada_llama(llama_keys, idx, campo_val):
    primera = None
    for k in llama_keys:
        kl = k.lower()
        if kl in idx:
            ent = idx[kl]
            if primera is None:
                primera = (kl, ent)
            if ent.get(campo_val) is not None:
                return kl, ent
    return primera if primera is not None else (None, None)


def _sumar_entradas_llama_distintas(llama_keys, idx, campos_sum):
    """Suma entradas de DeFiLlama deduplicando por parentProtocol (`k_can`) para evitar doble conteo."""
    elegidas = {}
    for k in llama_keys:
        kl = k.lower()
        if kl not in idx:
            continue
        ent = idx[kl]
        kc = ent.get("k_can") or kl
        # Preferir siempre la entrada canónica del grupo si existe en idx
        if kc in idx:
            ent_use = idx[kc]
        else:
            ent_use = ent
        if kc not in elegidas:
            elegidas[kc] = ent_use
    if not elegidas:
        return [], None
    claves = list(elegidas.keys())
    comb = {c: 0.0 for c in campos_sum}
    mejor_ent = None
    mejor_val = -1.0
    campo_ref = campos_sum[0]
    for ent in elegidas.values():
        for c in campos_sum:
            comb[c] = _sumar_importes(comb[c], ent.get(c))
        v = _a_float(ent.get(campo_ref))
        if v > mejor_val:
            mejor_val = v
            mejor_ent = ent
    if mejor_ent:
        for meta in ("mcap_llama", "gecko_id", "category"):
            if meta in mejor_ent:
                comb[meta] = mejor_ent.get(meta)
    return claves, comb


def claves_seguimiento(ticker, cfg):
    # La serie del DEX no es intercambiable con la del protocolo padre.
    return ["thorchain-dex"] if ticker == "RUNE" else cfg["llama_keys"]


def resolver_llama(llama_keys, prot_idx, fees_idx, rev_idx, hrev_idx, sumar_distintos=False):
    out = {
        "tvl": None,
        "fees_24h": None,
        "fees_30d": None,
        "rev_30d": None,
        "hrev_30d": None,
        "mcap_llama": None,
        "gecko_llama": "",
        "category": "",
        "key_tvl": "",
        "padres_sumados": [],
    }
    if sumar_distintos:
        claves_p, ent_p = _sumar_entradas_llama_distintas(llama_keys, prot_idx, ["tvl"])
        if ent_p:
            out["tvl"] = ent_p["tvl"]
            out["mcap_llama"] = ent_p.get("mcap_llama")
            out["gecko_llama"] = ent_p.get("gecko_id") or ""
            out["category"] = ent_p.get("category") or ""
            out["key_tvl"] = "+".join(claves_p)
            out["padres_sumados"] = claves_p

        claves_f, ent_f = _sumar_entradas_llama_distintas(llama_keys, fees_idx, ["fees_30d", "fees_24h"])
        if ent_f:
            out["fees_24h"] = ent_f["fees_24h"]
            out["fees_30d"] = ent_f["fees_30d"]
            if not out["category"]:
                out["category"] = ent_f.get("category") or ""
            if len(claves_f) > len(out["padres_sumados"]):
                out["padres_sumados"] = claves_f

        _, ent_r = _sumar_entradas_llama_distintas(llama_keys, rev_idx, ["rev_30d"])
        if ent_r:
            out["rev_30d"] = ent_r["rev_30d"]

        _, ent_h = _sumar_entradas_llama_distintas(llama_keys, hrev_idx, ["hrev_30d"])
        if ent_h:
            out["hrev_30d"] = ent_h["hrev_30d"]

        return out

    k_p, ent_p = _elegir_entrada_llama(llama_keys, prot_idx, "tvl")
    if ent_p:
        out["tvl"] = ent_p["tvl"]
        out["mcap_llama"] = ent_p["mcap_llama"]
        out["gecko_llama"] = ent_p.get("gecko_id") or ""
        out["category"] = ent_p["category"]
        out["key_tvl"] = k_p

    _, ent_f = _elegir_entrada_llama(llama_keys, fees_idx, "fees_30d")
    if ent_f:
        out["fees_24h"] = ent_f["fees_24h"]
        out["fees_30d"] = ent_f["fees_30d"]
        if not out["category"]:
            out["category"] = ent_f["category"]

    _, ent_r = _elegir_entrada_llama(llama_keys, rev_idx, "rev_30d")
    if ent_r:
        out["rev_30d"] = ent_r["rev_30d"]

    _, ent_h = _elegir_entrada_llama(llama_keys, hrev_idx, "hrev_30d")
    if ent_h:
        out["hrev_30d"] = ent_h["hrev_30d"]

    return out


# ─── 3. EXCHANGES TIER-1 (COINBASE SPOT / BINANCE SPOT / BINANCE FUTURES) ─────
def cargar_exchanges_tier1(errores):
    cb_spot, bn_spot, bn_fut = set(), set(), set()

    # Coinbase Exchange Spot (público, estable desde EE. UU.)
    try:
        prods = get_json("https://api.exchange.coinbase.com/products", pausa=0.35)
        for p in prods:
            if p.get("status") == "online" and not p.get("trading_disabled"):
                base = (p.get("base_currency") or "").strip().upper()
                if base:
                    cb_spot.add(base)
    except Exception as e:
        errores.append(f"Coinbase Exchange API: {e}")

    # Binance Spot vía data-api.binance.vision (sin geo-bloqueo 451 en GitHub Actions)
    try:
        info = get_json("https://data-api.binance.vision/api/v3/exchangeInfo", pausa=0.35)
        for s in info.get("symbols", []):
            if s.get("status") == "TRADING":
                base = (s.get("baseAsset") or "").strip().upper()
                if base:
                    bn_spot.add(base)
    except Exception as e:
        errores.append(f"Binance Spot Vision API: {e}")

    # Binance Futures (opcional: puede devolver HTTP 451 en runners de EE. UU.)
    try:
        finfo = get_json("https://fapi.binance.com/fapi/v1/exchangeInfo", pausa=0.3, reintentos=1)
        for s in finfo.get("symbols", []):
            if s.get("status") == "TRADING":
                base = (s.get("baseAsset") or "").strip().upper()
                if base:
                    bn_fut.add(base)
                    if base.startswith("1000") and len(base) > 4:
                        bn_fut.add(base[4:])
    except urllib.error.HTTPError as e:
        if e.code == 451:
            errores.append("Binance Futures API: HTTP 451 (geo-bloqueo IP runner EE. UU.; se usa Binance Spot + radar prensa).")
        else:
            errores.append(f"Binance Futures API: HTTP {e.code}")
    except Exception as e:
        errores.append(f"Binance Futures API: {e}")

    return cb_spot, bn_spot, bn_fut


def estado_tier1(sym, cb_spot, bn_spot, bn_fut):
    s = (sym or "").upper()
    en_cb = s in cb_spot
    en_bn = s in bn_spot
    en_fut = s in bn_fut
    partes = []
    if en_bn:
        partes.append("BN Spot")
    elif en_fut:
        partes.append("BN Perps⚡")
    if en_cb:
        partes.append("CB Spot")
    if not bn_spot or not cb_spot:
        partes.append("cobertura parcial")
    if not partes:
        return "Sin BN ni CB en spot"
    return " + ".join(partes)


def faltante_tier1(sym, cb_spot, bn_spot, bn_fut):
    s = (sym or "").upper()
    en_cb = s in cb_spot
    en_bn = s in bn_spot
    en_fut = s in bn_fut
    if not en_bn and not en_cb:
        return "Falta BN + CB" + (" (ya en BN Perps⚡)" if en_fut else "")
    if not en_bn:
        return "Falta Binance" + (" (en BN Perps⚡)" if en_fut else "")
    if not en_cb:
        return "Falta Coinbase"
    return "Completo"


# ─── 4. COINGECKO FREE (2 LOTES × 100 PARA HASTA 180+ SEGUIDOS) ───────────────
def cargar_coingecko_lote(gecko_ids, errores):
    ids_unicos = sorted({g.strip().lower() for g in gecko_ids if g and g.strip()})
    resultado = {}
    if not ids_unicos:
        return resultado
    tam_bloque = 100
    for i in range(0, len(ids_unicos), tam_bloque):
        bloque = ids_unicos[i : i + tam_bloque]
        qs = urllib.parse.urlencode(
            {
                "vs_currency": "usd",
                "ids": ",".join(bloque),
                "order": "market_cap_desc",
                "per_page": 100,
                "page": 1,
                "sparkline": "false",
                "price_change_percentage": "7d,30d",
            }
        )
        url = f"https://api.coingecko.com/api/v3/coins/markets?{qs}"
        try:
            filas = get_json(url, pausa=3.5, reintentos=3)
            for f in filas:
                gid = (f.get("id") or "").lower()
                if gid:
                    resultado[gid] = {
                        "symbol": (f.get("symbol") or "").upper(),
                        "price": f.get("current_price"),
                        "mcap": f.get("market_cap"),
                        "fdv": f.get("fully_diluted_valuation"),
                        "vol_24h": f.get("total_volume"),
                        "chg_7d": f.get("price_change_percentage_7d_in_currency"),
                        "chg_30d": f.get("price_change_percentage_30d_in_currency"),
                    }
        except Exception as e:
            errores.append(f"CoinGecko lote {i // tam_bloque + 1}: {e}")
    return resultado


# ─── 5. GOBERNANZA SNAPSHOT & GITHUB RELEASES ─────────────────────────────────
def cargar_snapshot_recientes(spaces, limite_dt, errores):
    espacios = sorted({s.strip() for s in spaces if s and s.strip()})
    if not espacios:
        return {}
    since_ts = int(limite_dt.timestamp())
    query = """
    query ($spaces: [String!], $since: Int!) {
      proposals(
        first: 60,
        skip: 0,
        where: { space_in: $spaces, created_gte: $since },
        orderBy: "created",
        orderDirection: desc
      ) {
        id
        title
        body
        state
        created
        end
        space { id name }
      }
    }
    """
    por_espacio = {}
    try:
        resp = post_json(
            "https://hub.snapshot.org/graphql",
            {"query": query, "variables": {"spaces": espacios, "since": since_ts}},
            pausa=0.4,
        )
        for p in (resp.get("data") or {}).get("proposals") or []:
            sp = ((p.get("space") or {}).get("id") or "").strip()
            if sp:
                por_espacio.setdefault(sp, []).append(p)
    except Exception as e:
        errores.append(f"Snapshot GraphQL: {e}")
    return por_espacio


def cargar_github_releases(repo, limite_dt):
    if not repo or "/" not in repo:
        return []
    headers = {"Accept": "application/vnd.github+json"}
    gh_tok = os.getenv("GITHUB_TOKEN")
    if gh_tok:
        headers["Authorization"] = f"Bearer {gh_tok}"
    url = f"https://api.github.com/repos/{repo}/releases?per_page=3"
    rels = get_json(url, pausa=0.35, reintentos=2, headers_extra=headers)
    recientes = []
    for r in rels:
        pub = r.get("published_at") or r.get("created_at") or ""
        if not pub:
            continue
        try:
            dt = datetime.fromisoformat(pub.replace("Z", "+00:00"))
        except ValueError:
            continue
        if dt >= limite_dt:
            recientes.append(
                {
                    "tag": r.get("tag_name") or r.get("name") or "release",
                    "name": r.get("name") or r.get("tag_name") or "",
                    "fecha": dt.date().isoformat(),
                    "url": r.get("html_url") or "",
                }
            )
    return recientes


# ─── 6. RADAR PRENSA LISTADOS (COINBASE ROADMAP / BINANCE ALPHA) ──────────────
def noticias_gnews_listados(consulta, limite_dt):
    q = urllib.parse.quote(consulta)
    url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
    xml = descargar(url, pausa=4.0, reintentos=3, accept="application/rss+xml,application/xml,*/*")
    items = []
    for i in ET.fromstring(xml).iter("item"):
        pub = i.findtext("pubDate")
        if not pub:
            continue
        try:
            fecha = parsedate_to_datetime(pub)
            if fecha.tzinfo is None:
                fecha = fecha.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if fecha < limite_dt:
            continue
        titulo = (i.findtext("title") or "").strip()
        link = (i.findtext("link") or "").strip()
        fuente = (i.findtext("source") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", i.findtext("description") or "")
        desc = re.sub(r"\s+", " ", desc).strip()
        if PATRON_RUIDO.search(f"{titulo} {fuente}"):
            continue
        texto_eval = f"{titulo} {desc}"
        if not PATRON_EXCHANGE_TIER1.search(texto_eval):
            continue
        if not PATRON_LISTADO_CLAVE.search(texto_eval):
            continue
        items.append({"fecha": fecha, "titulo": titulo, "link": link, "fuente": fuente})
    items.sort(key=lambda x: x["fecha"], reverse=True)
    return deduplicar_noticias(items)


# ─── 7. PRE-FILTRO DEL RADAR PRE-LISTADO (AGREGADO POR GECKO_ID) ───────────────
def construir_pre_radar(prot_idx, fees_idx, rev_idx, hrev_idx, simbolos_seguidos, cb_spot, bn_spot):
    """Agrega entradas canónicas DeFiLlama por gecko_id y selecciona hasta MAX_PRE_RADAR candidatos."""
    por_gid = {}
    prot_sumados = set()

    for k, f_info in fees_idx.items():
        if not f_info.get("canonica", True):
            continue
        p_info = prot_idx.get(k)
        if not p_info:
            continue
        sym = (p_info.get("symbol") or "").upper()
        gid = (p_info.get("gecko_id") or "").lower()
        cat = p_info.get("category") or f_info.get("category") or ""
        if not sym or not gid or sym in DESCARTADOS_SIMBOLOS or sym in simbolos_seguidos:
            continue
        if cat in CATEGORIAS_EXCLUIDAS_RADAR:
            continue
        # Excluir si ya está en AMBOS exchanges Tier-1 Spot
        if (cb_spot and sym in cb_spot) and (bn_spot and sym in bn_spot):
            continue
        mcap_est = p_info.get("mcap_llama")
        if mcap_est is not None and mcap_est > 0 and (mcap_est < 20e6 or mcap_est > 1_500e6):
            continue

        f30 = f_info.get("fees_30d")
        r30 = (rev_idx.get(k) or {}).get("rev_30d")
        hr30 = (hrev_idx.get(k) or {}).get("hrev_30d")
        tvl = _a_float(p_info.get("tvl")) if k not in prot_sumados else 0.0
        prot_sumados.add(k)

        if gid not in por_gid:
            por_gid[gid] = {
                "key": k,
                "nombre": p_info["nombre"],
                "symbol": sym,
                "gecko_id": gid,
                "category": cat,
                "tvl": 0.0,
                "fees_30d": 0.0,
                "rev_30d": 0.0,
                "hrev_30d": 0.0,
                "max_tvl": -1.0,
            }
        ent = por_gid[gid]
        ent["tvl"] += tvl
        ent["fees_30d"] = _sumar_importes(ent["fees_30d"], f30)
        ent["rev_30d"] = _sumar_importes(ent["rev_30d"], r30)
        ent["hrev_30d"] = _sumar_importes(ent["hrev_30d"], hr30)
        if tvl > ent["max_tvl"]:
            ent["max_tvl"] = tvl
            ent["nombre"] = p_info["nombre"]
            ent["symbol"] = sym
            if cat:
                ent["category"] = cat

    pre_radar = [
        it
        for it in por_gid.values()
        if (it["fees_30d"] or 0) >= RADAR_FEES_30D_MIN or (it["rev_30d"] or 0) >= RADAR_REV_30D_MIN
    ]
    pre_radar.sort(key=lambda x: (x["rev_30d"] or 0, x["fees_30d"] or 0), reverse=True)
    return pre_radar[:MAX_PRE_RADAR]


# ─── 8. NOTIFICACIÓN TELEGRAM ─────────────────────────────────────────────────
def avisar(texto):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        datos = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", datos, timeout=30)


SYNC_FILE = Path("datos/sync_monitores.json")


def sincronizar_desde_json(vertical="CRYPTO_ONCHAIN"):
    """Sincroniza niveles On-Chain desde sync_monitores.json preservando slugs DeFiLlama/CoinGecko."""
    if not SYNC_FILE.exists():
        return None
    try:
        data = json.loads(SYNC_FILE.read_text(encoding="utf-8"))
        v = data.get("verticales", {}).get(vertical)
        if not v:
            return None
    except Exception as e:
        print(f"Aviso sync_monitores.json ({vertical}): {e}")
        return None

    meta = {}
    for grupo in (ANCLAS, CANDIDATAS, VIGILANCIA_ALTA, VIGILANCIA_DEBIL):
        for t, cfg in grupo.items():
            meta[t.upper()] = dict(cfg)

    def _construir_cfg(item):
        t = item["ticker"].upper()
        base = dict(meta.get(t, {}))
        slug = (item.get("cik_o_slug") or "").strip().lower()
        base["nombre"] = item.get("nombre") or base.get("nombre") or t
        if item.get("nota"):
            base["nota"] = item["nota"]
        if not base.get("llama_keys"):
            base["llama_keys"] = [slug] if slug else [t.lower()]
        if not base.get("gecko_id"):
            base["gecko_id"] = slug or t.lower()
        base.setdefault("snapshot", "")
        base.setdefault("github", "")
        return base

    nuevas_anclas = {}
    CANDIDATAS.clear()
    VIGILANCIA_ALTA.clear()
    VIGILANCIA_DEBIL.clear()

    for item in v.get("ANCLAS", []):
        nuevas_anclas[item["ticker"].upper()] = _construir_cfg(item)

    for item in v.get("CANDIDATAS", []):
        CANDIDATAS[item["ticker"].upper()] = _construir_cfg(item)

    for item in v.get("VIGILANCIA_ALTA", []):
        VIGILANCIA_ALTA[item["ticker"].upper()] = _construir_cfg(item)

    for item in v.get("VIGILANCIA_DEBIL", []):
        VIGILANCIA_DEBIL[item["ticker"].upper()] = _construir_cfg(item)

    for item in v.get("PENDIENTE", []):
        t = item["ticker"].upper()
        rol = (item.get("rol") or "").upper()
        if rol == "ANCLA":
            nuevas_anclas[t] = _construir_cfg(item)
        elif rol in ("DIRECTA", "ASOCIADA") or t in meta:
            VIGILANCIA_ALTA[t] = _construir_cfg(item)

    if nuevas_anclas:
        ANCLAS.clear()
        ANCLAS.update(nuevas_anclas)

    for item in v.get("DESCARTADAS", []):
        t = item["ticker"].upper()
        DESCARTADOS_SIMBOLOS.add(t)
        ANCLAS.pop(t, None)
        CANDIDATAS.pop(t, None)
        VIGILANCIA_ALTA.pop(t, None)
        VIGILANCIA_DEBIL.pop(t, None)

    return data.get("generado")


# ─── FLUJO PRINCIPAL ──────────────────────────────────────────────────────────
def main():
    sync_fecha = sincronizar_desde_json("CRYPTO_ONCHAIN")
    estado_raw = json.loads(ESTADO.read_text(encoding="utf-8")) if ESTADO.exists() else {}
    vistos = set(estado_raw.get("vistos", []))
    prev_cb = set(estado_raw.get("coinbase_spot", []))
    prev_bn = set(estado_raw.get("binance_spot", []))
    prev_fut = set(estado_raw.get("binance_futures", []))

    limite = datetime.now(timezone.utc) - timedelta(days=DIAS)
    errores = []

    # 1) Macro stablecoins
    macro = None
    try:
        macro = obtener_macro_stablecoins()
    except Exception as e:
        errores.append(f"Stablecoins macro: {e}")

    # 2) DeFiLlama (TVL, Fees, Revenue, Holders Revenue agregados por parentProtocol)
    prot_idx, fees_idx, rev_idx, hrev_idx = cargar_defillama(errores)

    # 3) Catálogo real de Exchanges Tier-1
    cb_spot, bn_spot, bn_fut = cargar_exchanges_tier1(errores)

    # Detectar altas nuevas respecto a la ejecución anterior (si ya existía línea base)
    nuevos_cb = sorted(cb_spot - prev_cb) if prev_cb and cb_spot else []
    nuevos_bn = sorted(bn_spot - prev_bn) if prev_bn and bn_spot else []
    nuevos_fut = sorted(bn_fut - prev_fut) if prev_fut and bn_fut else []
    primera_corrida_exch = not (prev_cb or prev_bn)

    fuentes_previas = [nombre for nombre, datos in (("Binance Spot", bn_spot), ("Coinbase Spot", cb_spot),
                                                     ("Binance Futures", bn_fut)) if not datos]
    if fuentes_previas:
        errores.append("Catálogos sin actualizar, se conserva la referencia previa si existe · " + ", ".join(fuentes_previas))
    # La caché de futuros solo se usa como referencia para detectar nuevas altas.
    # si un exchange falla hoy, se usa el ultimo listado conocido
    cb_spot, bn_spot = cb_spot or prev_cb, bn_spot or prev_bn

    # 4) Construir lista de seguidos + pre-candidatos automáticos para lote CoinGecko
    seguidos = []
    for t, cfg in ANCLAS.items():
        seguidos.append((t.upper(), cfg, "Ancla On-Chain"))
    for t, cfg in CANDIDATAS.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        seguidos.append((t.upper(), cfg, f"Candidata{nota}"))
    for t, cfg in VIGILANCIA_ALTA.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        seguidos.append((t.upper(), cfg, "⏳ Pendiente" if cfg.get("nota") == "pend. nota" else f"Vig. alta{nota}"))
    for t, cfg in VIGILANCIA_DEBIL.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        seguidos.append((t.upper(), cfg, f"Vig. débil{nota}"))

    simbolos_seguidos = {t for t, _, _ in seguidos}
    gecko_ids_consulta = set()
    llama_por_ticker = {}
    for ticker, cfg, _ in seguidos:
        ll = resolver_llama(
            claves_seguimiento(ticker, cfg),
            prot_idx,
            fees_idx,
            rev_idx,
            hrev_idx,
            sumar_distintos=bool(cfg.get("llama_sumar")),
        )
        llama_por_ticker[ticker] = ll
        if cfg.get("gecko_id"):
            gecko_ids_consulta.add(cfg["gecko_id"].strip().lower())
        for gid_alt in cfg.get("gecko_ids_alt", []):
            if gid_alt:
                gecko_ids_consulta.add(gid_alt.strip().lower())
        if ll.get("gecko_llama"):
            gecko_ids_consulta.add(ll["gecko_llama"].strip().lower())

    # Pre-filtro automático del Radar Pre-Listado Tier-1 (agregado por gecko_id, hasta 180 candidatos)
    sin_spot = any(x in fuentes_previas for x in ("Binance Spot", "Coinbase Spot"))
    pre_radar = [] if sin_spot else construir_pre_radar(
        prot_idx, fees_idx, rev_idx, hrev_idx, simbolos_seguidos, cb_spot, bn_spot)
    for item in pre_radar:
        gecko_ids_consulta.add(item["gecko_id"])

    # 5) CoinGecko en lote (2 lotes × 100 para hasta ~180 candidatos + seguidos)
    cg = cargar_coingecko_lote(gecko_ids_consulta, errores)

    # 6) Gobernanza Snapshot (una sola llamada GraphQL)
    espacios_snap = [cfg.get("snapshot", "") for _, cfg, _ in seguidos if cfg.get("snapshot")]
    props_snap = cargar_snapshot_recientes(espacios_snap, limite, errores)

    # 7) Armar Tabla 1 (Anclas + Cartera/Vigilancia) y Sección 4 (Novedades por protocolo)
    filas_cartera = []
    secciones_prot = []
    conteo_alertas_gob = 0

    for ticker, cfg, rol_eti in seguidos:
        ll = llama_por_ticker[ticker]
        gid_cfg = (cfg.get("gecko_id") or "").strip().lower()
        gid_ll = (ll.get("gecko_llama") or "").strip().lower()
        mkt = cg.get(gid_cfg, {})
        nota_gecko_alt = ""

        # Respaldo dinámico si DeFiLlama o gecko_ids_alt aporta un gecko_id más limpio tras fusión/rebrand
        cands_gid = []
        if gid_ll and gid_ll != gid_cfg:
            cands_gid.append((gid_ll, f"CoinGecko vía DeFiLlama (`{gid_ll}`)"))
        for gid_alt in cfg.get("gecko_ids_alt", []):
            g_clean = gid_alt.strip().lower()
            if g_clean and g_clean != gid_cfg and g_clean != gid_ll:
                cands_gid.append((g_clean, f"CoinGecko alternativo (`{g_clean}`)"))
        for gid_cand, nota_cand in cands_gid:
            if gid_cand not in cg:
                continue
            mkt_cand = cg[gid_cand]
            ov_cur, _ = evaluar_overhang(mkt.get("mcap"), mkt.get("fdv"))
            ov_cand, _ = evaluar_overhang(mkt_cand.get("mcap"), mkt_cand.get("fdv"))
            if not mkt or (
                (ov_cur is not None and ov_cur < OVERHANG_EXTREMO_PCT)
                and (ov_cand is not None and ov_cand > ov_cur)
            ):
                mkt = mkt_cand
                nota_gecko_alt = nota_cand

        px = mkt.get("price")
        mcap = mkt.get("mcap") or ll["mcap_llama"]
        fdv = mkt.get("fdv")
        vol = mkt.get("vol_24h")
        ratio_ov, ov_txt = evaluar_overhang(mcap, fdv)

        f30 = ll["fees_30d"]
        r30 = ll["rev_30d"]
        hr30 = ll["hrev_30d"]
        f_an = (f30 * 12.0) if f30 is not None and f30 >= 0 else None

        p_fees_mcap = f"{mcap / f_an:.1f}×" if (mcap and f_an) else "s/d"
        p_fees_fdv = f"{fdv / f_an:.1f}×" if (fdv and f_an) else "s/d"
        captura_txt = fmt_usd(hr30)
        tier1_txt = estado_tier1(ticker, cb_spot, bn_spot, bn_fut)
        if sin_spot:
            tier1_txt += " (datos parciales o anteriores)"

        filas_cartera.append(
            {
                "rol": rol_eti,
                "ticker": ticker,
                "px": fmt_px(px),
                "mcap": f"{fmt_usd(mcap)} ({clasificar_mcap_token(mcap)})" if mcap else "s/d",
                "fdv": f"{fmt_usd(fdv)} ({ov_txt})" if fdv else "s/d",
                "tvl": fmt_usd(ll["tvl"]),
                "fees": f"{fmt_usd(f30)} ({fmt_usd(f_an)}/a)" if f30 is not None else "s/d",
                "rev": fmt_usd(r30),
                "captura": captura_txt,
                "pfees": f"{p_fees_mcap} / {p_fees_fdv}",
                "tier1": tier1_txt,
            }
        )

        # Bloque de alertas, gobernanza y GitHub para este protocolo
        bloque = []
        alertas_tok = []
        if ratio_ov is not None and ratio_ov < OVERHANG_EXTREMO_PCT:
            alertas_tok.append(
                f"🚨 Overhang extremo / posible migración (MCap/FDV {ratio_ov:.0f}% — verificar circulante real)"
            )
        elif ratio_ov is not None and ratio_ov < 50.0:
            alertas_tok.append(f"⚠️ Overhang alto (MCap/FDV {ratio_ov:.0f}%)")
        if nota_gecko_alt:
            alertas_tok.append(nota_gecko_alt)
        if len(ll.get("padres_sumados", [])) > 1:
            alertas_tok.append("DeFiLlama agregado (" + " + ".join(ll["padres_sumados"]) + ")")
        if (f30 and f30 > 500_000) and hr30 == 0:
            alertas_tok.append("Holders Revenue reportado de cero en 30 días")
        if mcap and vol and (vol / mcap) < 0.01:
            alertas_tok.append("Liquidez baja (Vol/MCap < 1%)")
        if alertas_tok:
            bloque.append("- **Alertas tokenomics:** " + " · ".join(alertas_tok))

        # Propuestas Snapshot nuevas
        sp = cfg.get("snapshot", "")
        if sp and sp in props_snap:
            for p in props_snap[sp]:
                clave = f"snap:{p['id']}"
                if clave in vistos:
                    continue
                url_p = f"https://snapshot.org/#/{sp}/proposal/{p['id']}"
                fin_dt = datetime.fromtimestamp(p["end"], tz=timezone.utc).date().isoformat()
                banderas = escanear_banderas_gob(f"{p.get('title', '')} {(p.get('body') or '')[:1500]}")
                extra_b = (" — " + " | ".join(banderas)) if banderas else ""
                bloque.append(
                    f"- **Snapshot [{p.get('state', '')}]** (cierra {fin_dt}): "
                    f"[{p.get('title', 'Sin título')}]({url_p}){extra_b}"
                )
                vistos.add(clave)
                conteo_alertas_gob += 1

        # Releases GitHub nuevas
        repo = cfg.get("github", "")
        if repo:
            try:
                for rel in cargar_github_releases(repo, limite):
                    clave = f"gh:{repo}:{rel['tag']}"
                    if clave in vistos:
                        continue
                    bloque.append(f"- **GitHub release** ({rel['fecha']}): [{repo} `{rel['tag']}`]({rel['url']})")
                    vistos.add(clave)
            except Exception as e:
                errores.append(f"GitHub {repo}: {e}")

        if bloque:
            secciones_prot.append(f"### {cfg['nombre']} ({ticker} — {rol_eti})\n" + "\n".join(bloque))

    # 8) Refinar Tabla 2: Radar Pre-Listado Tier-1 (50M$ – 500M$ verificado con CoinGecko)
    filas_radar = []
    for item in pre_radar:
        mkt = cg.get(item["gecko_id"])
        if not mkt:
            continue
        mcap = mkt.get("mcap")
        fdv = mkt.get("fdv")
        vol = mkt.get("vol_24h") or 0.0
        if not mcap or vol < RADAR_VOL_24H_MIN:
            continue
        mcap_m = mcap / 1e6
        if not (MCAP_RADAR_MIN <= mcap_m <= MCAP_RADAR_MAX):
            continue
        sym = mkt.get("symbol") or item["symbol"]
        if sym in DESCARTADOS_SIMBOLOS or sym in simbolos_seguidos:
            continue
        faltante = faltante_tier1(sym, cb_spot, bn_spot, bn_fut)
        if faltante == "Completo":
            continue
        ratio_ov, ov_txt = evaluar_overhang(mcap, fdv)
        f30 = item["fees_30d"]
        r30 = item["rev_30d"]
        hr30 = item["hrev_30d"]
        f_an = f30 * 12.0 if f30 and f30 > 0 else None
        p_fees = f"{mcap / f_an:.1f}×" if f_an else "s/d"
        captura = fmt_usd(hr30)
        prioridad_ambos = 1 if faltante.startswith("Falta BN + CB") else 0
        prioridad_ov = 1 if (ratio_ov or 0) >= 50.0 else (0 if (ratio_ov or 0) >= OVERHANG_EXTREMO_PCT else -1)
        filas_radar.append(
            {
                "prio": (prioridad_ambos, prioridad_ov, r30 or 0, f30 or 0),
                "nombre": item["nombre"],
                "sym": sym,
                "cat": item["category"] or "DeFi",
                "mcap": fmt_usd(mcap),
                "ov": ov_txt,
                "vol": fmt_usd(vol),
                "tvl": fmt_usd(item["tvl"]),
                "fees": fmt_usd(f30),
                "rev": fmt_usd(r30),
                "captura": captura,
                "pfees": p_fees,
                "faltante": faltante,
            }
        )
    filas_radar.sort(key=lambda x: x["prio"], reverse=True)
    filas_radar = filas_radar[:MAX_RADAR_PRELISTADO]

    # 9) Noticias filtradas de Coinbase Roadmap / Binance Alpha / Listados
    noticias_listados = []
    for eti, consulta in CONSULTAS_LISTADOS:
        try:
            encontradas = [n for n in noticias_gnews_listados(consulta, limite) if n["link"] not in vistos]
            for n in encontradas[:MAX_NOTICIAS]:
                fuente = f" — *{n['fuente']}*" if n["fuente"] else ""
                noticias_listados.append(f"- **[{eti}]** [{n['titulo']}]({n['link']}){fuente}")
                vistos.add(n["link"])
        except Exception as e:
            errores.append(f"GNews {eti}: {e}")

    # ─── CONSTRUCCIÓN DEL INFORME MARKDOWN ────────────────────────────────────
    lineas = [f"# {datetime.now():%Y-%m-%d} — Monitor On-Chain & Listados Crypto (Div. 2) v1.4.1\n"]
    if sync_fecha:
        lineas.append(f"*Sincronizado con `sync_monitores.json` ({sync_fecha}).*\n")

    lineas.append("## 0. Termómetro Macro On-Chain (Liquidez Stablecoins)\n")
    if macro:
        top_txt = " · ".join(
            f"**{s}** {fmt_usd(v)} ({fmt_pct(c)} 30d)" for s, v, c in macro["top"]
        )
        lineas.append(
            f"- **Capitalización total Stablecoins:** **{fmt_usd(macro['total'])}** "
            f"(7d: **{fmt_pct(macro['chg_7d'])}** · 30d: **{fmt_pct(macro['chg_30d'])}**)"
        )
        lineas.append(f"- **Principales:** {top_txt}\n")
    else:
        lineas.append("Sin datos de stablecoins en esta ejecución.\n")

    lineas.append("## 1. Foto oficial On-Chain — Anclas y Vigilancia (Carril C)\n")
    if "RUNE" in simbolos_seguidos:
        lineas.append("RUNE usa el módulo `thorchain-dex` para TVL, comisiones e ingresos. El precio corresponde al token.\n")
    if filas_cartera:
        lineas.append(
            "| Nivel / Rol | Token | Precio | MCap (Rango) | FDV (MCap/FDV) | TVL | Fees 30d (an.) | Rev. 30d | Holders Revenue 30d | P/Fees (MCap / FDV) | Listados Tier-1 |"
        )
        lineas.append("|---|---|---:|---|---|---|---|---|---|---:|---|")
        for r in filas_cartera:
            lineas.append(
                "| "
                + " | ".join(
                    limpiar_celda(x)
                    for x in [
                        r["rol"], r["ticker"], r["px"], r["mcap"], r["fdv"],
                        r["tvl"], r["fees"], r["rev"], r["captura"], r["pfees"], r["tier1"],
                    ]
                )
                + " |"
            )
        lineas.append(
            "\n*Fuentes: DeFiLlama (`TVL`, `Fees`, `Revenue`, `Holders Revenue` agregados por `parentProtocol`), CoinGecko (`MCap`, `FDV`, `Precio`) y APIs en vivo de Coinbase/Binance. "
            "MCap/FDV: 🟢 ≥75% · 🟡 50–74% · 🔴 15–49% (overhang alto) · 🔴⚠️ <15% (overhang extremo o dato distorsionado por migración).*\n"
        )
    else:
        lineas.append("Sin datos en esta ejecución.\n")

    lineas.append(
        f"## 2. Radar Pre-Listado Tier-1 ({MCAP_RADAR_MIN:.0f}M$ – {MCAP_RADAR_MAX:.0f}M$ MCap con ingresos reales)\n"
    )
    if filas_radar:
        lineas.append(
            "| Protocolo | Token | Categoría | MCap | MCap/FDV | Vol 24h | TVL | Fees 30d | Rev. 30d | Holders Revenue 30d | P/Fees | Estado Tier-1 |"
        )
        lineas.append("|---|---|---|---:|---|---:|---:|---:|---:|---|---:|---|")
        for r in filas_radar:
            lineas.append(
                "| "
                + " | ".join(
                    limpiar_celda(x)
                    for x in [
                        r["nombre"], r["sym"], r["cat"], r["mcap"], r["ov"],
                        r["vol"], r["tvl"], r["fees"], r["rev"], r["captura"], r["pfees"], r["faltante"],
                    ]
                )
                + " |"
            )
        lineas.append(
            f"\n*Filtro anti-humo: Pool pre-filtrado hasta {MAX_PRE_RADAR} protocolos agregados por `gecko_id` "
            f"(Fees 30d ≥ $250k o Rev. ≥ $100k), Volumen 24h ≥ $1M y ausente en Binance Spot y/o Coinbase Spot. "
            "🔴⚠️ <15%: overhang extremo o migración.*\n"
        )
    else:
        lineas.append("Filtro suspendido por falta de un catálogo spot actualizado.\n" if sin_spot else
                      "Sin candidatos nuevos dentro del rango 50M$–500M$ en esta ejecución.\n")

    lineas.append("## 3. Detector de Listados Tier-1 (APIs en vivo + Roadmap / Alpha)\n")
    if fuentes_previas:
        lineas.append("- Cobertura parcial de listados. Fuentes sin actualizar · " + ", ".join(fuentes_previas))
    if primera_corrida_exch and not fuentes_previas:
        lineas.append(
            f"- **Línea base inicializada:** Coinbase Spot ({len(cb_spot)} activos) · "
            f"Binance Spot ({len(bn_spot)} activos) · Binance Futures ({len(bn_fut)} activos). "
            "A partir de la próxima corrida se reportarán automáticamente las altas nuevas."
        )
    else:
        if nuevos_cb:
            lineas.append("- 🚨 **Nuevos en Coinbase Spot:** " + ", ".join(f"`{t}`" for t in nuevos_cb))
        if nuevos_bn:
            lineas.append("- 🚨 **Nuevos en Binance Spot:** " + ", ".join(f"`{t}`" for t in nuevos_bn))
        if nuevos_fut:
            lineas.append("- ⚡ **Nuevos en Binance Futures (posible antesala Spot):** " + ", ".join(f"`{t}`" for t in nuevos_fut))
        if not (nuevos_cb or nuevos_bn or nuevos_fut or fuentes_previas):
            lineas.append("- Sin nuevas altas detectadas hoy en Coinbase Spot ni Binance Spot.")

    if noticias_listados:
        lineas.append("\n### Anuncios Roadmap / Binance Alpha / Listados\n")
        lineas.append("\n".join(noticias_listados))
    else:
        lineas.append("\n- Sin nuevos titulares filtrados de Coinbase Roadmap / Binance Alpha en la ventana.")
    lineas.append("")

    lineas.append("## 4. Novedades por protocolo (Gobernanza Snapshot, Código GitHub y Alertas)\n")
    lineas.append("\n\n".join(secciones_prot) if secciones_prot else "Sin novedades relevantes.")
    lineas.append("")

    if errores:
        lineas.append("## Avisos técnicos\n")
        lineas.append("\n".join(f"- {e}" for e in errores))
        lineas.append("")

    INFORME.write_text("\n".join(lineas).rstrip() + "\n", encoding="utf-8")

    # Guardar estado actualizado (conservando el último catálogo válido si alguna API falló hoy)
    nuevo_estado = {
        "vistos": sorted(vistos),
        "coinbase_spot": sorted(cb_spot or prev_cb),
        "binance_spot": sorted(bn_spot or prev_bn),
        "binance_futures": sorted(bn_fut or prev_fut),
    }
    ESTADO.write_text(json.dumps(nuevo_estado), encoding="utf-8")

    try:
        macro_txt = f"Stablecoins {fmt_usd(macro['total'])} ({fmt_pct(macro['chg_30d'])} 30d)" if macro else "Macro s/d"
        nuevos_tot = len(nuevos_cb) + len(nuevos_bn) + len(nuevos_fut)
        avisar(
            f"Monitor Crypto On-Chain v1.4.1: {macro_txt}, {nuevos_tot} altas nuevas Tier-1, "
            f"{len(filas_radar)} en radar pre-listado (50–500M$, pool {len(pre_radar)}), "
            f"{conteo_alertas_gob} propuestas Snapshot, {len(noticias_listados)} avisos Roadmap/Alpha. "
            "Revisa informes/informe_crypto_onchain.md"
        )
    except Exception as e:
        print("No se pudo avisar por Telegram:", e)


if __name__ == "__main__":
    main()
