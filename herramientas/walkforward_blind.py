#!/usr/bin/env python3
"""Walk-Forward Blind Backtester para Swing de Catalizadores + Precio/Volumen (v2.0).

Blindaje estricto anti-lookahead:
  1) Limita las consultas de precios (`end` / `period2` / `d2` / `toTs`) y SEC EDGAR
     (`filingDate`) a `--fecha-corte` y re-filtra en memoria <= fecha_corte.
  2) En cada barra `t`, todos los indicadores (incl. ATR14) y filings SEC usan solo <= t.
  3) Entradas/salidas por señal ejecutadas al Open de `t+1` con slippage (0,15%/lado);
     stops iniciales comprobados intradía contra `low` respetando gaps.
  4) Compara v2.0 (ATR stop, sin efecto pinza, SEC como acelerador) frente a POCKET_V1_REF
     sobre 3 bloques temporales: IS, OOS1_VAL y OOS2_CIEGO (2026 virgen).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import random
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    import yfinance as yf  # type: ignore
except Exception:
    yf = None

VERSION = "2.0"
SLIPPAGE = 0.0015  # 0,15% por lado (entrada y salida)

UNIVERSO_DEFECTO = [
    # Vertical 1: IA / Semis / Infraestructura (Benchmark: QQQ)
    {"ticker": "SMCI", "vertical": "NASDAQ100", "bench": "QQQ", "tipo": "BOOM", "cik": "0001375365"},
    {"ticker": "VRT",  "vertical": "NASDAQ100", "bench": "QQQ", "tipo": "BOOM", "cik": "0001674101"},
    {"ticker": "CLS",  "vertical": "NASDAQ100", "bench": "QQQ", "tipo": "BOOM", "cik": "0001030894"},
    {"ticker": "APP",  "vertical": "NASDAQ100", "bench": "QQQ", "tipo": "BOOM", "cik": "0001751008"},
    {"ticker": "WOLF", "vertical": "NASDAQ100", "bench": "QQQ", "tipo": "TRAMPA", "cik": "0000895419"},
    {"ticker": "AI",   "vertical": "NASDAQ100", "bench": "QQQ", "tipo": "TRAMPA", "cik": "0001577526"},
    # Vertical 2: Defensa / Energía / Aeroespacial (Benchmark: SPY)
    {"ticker": "PLTR", "vertical": "SP500", "bench": "SPY", "tipo": "BOOM", "cik": "0001321655"},
    {"ticker": "CEG",  "vertical": "SP500", "bench": "SPY", "tipo": "BOOM", "cik": "0001868275"},
    {"ticker": "KTOS", "vertical": "SP500", "bench": "SPY", "tipo": "BOOM", "cik": "0001069258"},
    {"ticker": "RKLB", "vertical": "SP500", "bench": "SPY", "tipo": "BOOM", "cik": "0001819994"},
    {"ticker": "PLUG", "vertical": "SP500", "bench": "SPY", "tipo": "TRAMPA", "cik": "0001093691"},
    {"ticker": "ENVX", "vertical": "SP500", "bench": "SPY", "tipo": "TRAMPA", "cik": "0001828318"},
    # Vertical 3: Crypto SEC / Mineras / HPC (Benchmark: BTC-USD)
    {"ticker": "COIN", "vertical": "CRYPTO_SEC", "bench": "BTC-USD", "tipo": "BOOM", "cik": "0001679788"},
    {"ticker": "IREN", "vertical": "CRYPTO_SEC", "bench": "BTC-USD", "tipo": "BOOM", "cik": "0001878848"},
    {"ticker": "WULF", "vertical": "CRYPTO_SEC", "bench": "BTC-USD", "tipo": "BOOM", "cik": "0001083301"},
    {"ticker": "CLSK", "vertical": "CRYPTO_SEC", "bench": "BTC-USD", "tipo": "BOOM", "cik": "0000827876"},
    {"ticker": "MARA", "vertical": "CRYPTO_SEC", "bench": "BTC-USD", "tipo": "TRAMPA", "cik": "0001507605"},
    {"ticker": "BKKT", "vertical": "CRYPTO_SEC", "bench": "BTC-USD", "tipo": "TRAMPA", "cik": "0001820302"},
]

VARIANTES = (
    "POCKET_V2",
    "POCKET_SEC_BOOST",
    "BREAKOUT_V2",
    "POCKET_V1_REF",
)

ITEMS_8K_CATALIZADOR = {"1.01", "1.02", "2.01", "2.02", "7.01", "8.01"}
FORMS_CATALIZADOR = {"10-Q", "10-K", "20-F", "6-K", "8-K", "8-K/A"}


# ─── HTTP & DESCARGAS CON CORTE TEMPORAL ESTRICTO ────────────────────────────
def _http_get_text(url: str, headers: dict[str, str], retries: int = 3, pause: float = 0.6) -> str | None:
    hdrs = dict(headers)
    hdrs.setdefault("Accept-Encoding", "gzip")
    for intento in range(1, retries + 1):
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw = resp.read()
                if (resp.headers.get("Content-Encoding") or "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and intento < retries:
                time.sleep(pause * (2 ** intento))
                continue
            print(f"[WARN] HTTP {e.code} en {url}", file=sys.stderr)
            return None
        except Exception as e:
            if intento < retries:
                time.sleep(pause * intento)
                continue
            print(f"[WARN] Error de red en {url}: {e}", file=sys.stderr)
            return None
    return None


def _http_get_json(url: str, headers: dict[str, str], retries: int = 3, pause: float = 0.6):
    txt = _http_get_text(url, headers, retries=retries, pause=pause)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception as e:
        print(f"[WARN] JSON inválido en {url}: {e}", file=sys.stderr)
        return None


def _descargar_yfinance(ticker: str, fecha_ini: date, fecha_corte: date) -> list[dict]:
    if yf is None:
        return []
    try:
        tk = yf.Ticker(ticker)
        df = tk.history(
            start=fecha_ini.isoformat(),
            end=(fecha_corte + timedelta(days=1)).isoformat(),
            interval="1d",
            auto_adjust=True,
            actions=False,
        )
        if df is None or df.empty:
            return []
        corte_iso = fecha_corte.isoformat()
        ini_iso = fecha_ini.isoformat()
        por_fecha: dict[str, dict] = {}
        for idx, row in df.iterrows():
            d_iso = idx.strftime("%Y-%m-%d")
            if d_iso > corte_iso or d_iso < ini_iso:
                continue  # Candado duro anti-lookahead
            o, h, l, c = row.get("Open"), row.get("High"), row.get("Low"), row.get("Close")
            v = row.get("Volume", 0.0)
            if any(x is None or x != x for x in (o, h, l, c)):
                continue
            o, h, l, c = float(o), float(h), float(l), float(c)
            v = 0.0 if (v is None or v != v) else float(v)
            if min(o, h, l, c) <= 0:
                continue
            por_fecha[d_iso] = {"date": d_iso, "open": o, "high": h, "low": l, "close": c, "volume": v}
        return [por_fecha[k] for k in sorted(por_fecha)]
    except Exception as e:
        print(f"[WARN] yfinance falló para {ticker}: {e}", file=sys.stderr)
        return []


def _descargar_yahoo_chart(ticker: str, fecha_ini: date, fecha_corte: date) -> list[dict]:
    p1 = int(datetime.combine(fecha_ini, datetime.min.time(), tzinfo=timezone.utc).timestamp())
    p2 = int(datetime.combine(fecha_corte + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp())
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    data = None
    for host in ("query2.finance.yahoo.com", "query1.finance.yahoo.com"):
        url = (
            f"https://{host}/v8/finance/chart/{urllib.parse.quote(ticker)}"
            f"?period1={p1}&period2={p2}&interval=1d&includeAdjustedClose=true"
        )
        data = _http_get_json(url, headers, retries=2, pause=0.8)
        time.sleep(0.4)
        if data and ((data.get("chart") or {}).get("result") or []):
            break
    if not data:
        return []
    res = (data.get("chart") or {}).get("result") or []
    if not res:
        return []
    r0 = res[0]
    ts_list = r0.get("timestamp") or []
    quote = ((r0.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    vols = quote.get("volume") or []

    corte_iso = fecha_corte.isoformat()
    ini_iso = fecha_ini.isoformat()
    por_fecha: dict[str, dict] = {}
    for idx, ts in enumerate(ts_list):
        if ts is None:
            continue
        d_iso = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
        if d_iso > corte_iso or d_iso < ini_iso:
            continue
        o = opens[idx] if idx < len(opens) else None
        h = highs[idx] if idx < len(highs) else None
        l = lows[idx] if idx < len(lows) else None
        c = closes[idx] if idx < len(closes) else None
        v = vols[idx] if idx < len(vols) else 0
        if None in (o, h, l, c) or min(o, h, l, c) <= 0:
            continue
        por_fecha[d_iso] = {
            "date": d_iso, "open": float(o), "high": float(h),
            "low": float(l), "close": float(c), "volume": float(v or 0.0),
        }
    return [por_fecha[k] for k in sorted(por_fecha)]


def _descargar_stooq(ticker: str, fecha_ini: date, fecha_corte: date) -> list[dict]:
    sym = "btc.v" if ticker.upper() == "BTC-USD" else f"{ticker.lower().replace('.', '-')}.us"
    d1 = fecha_ini.strftime("%Y%m%d")
    d2 = fecha_corte.strftime("%Y%m%d")
    url = f"https://stooq.com/q/d/l/?s={urllib.parse.quote(sym)}&d1={d1}&d2={d2}&i=d"
    headers = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/128.0 Safari/537.36"}
    txt = _http_get_text(url, headers, retries=2, pause=0.6)
    time.sleep(0.35)
    if not txt or "Date,Open,High,Low,Close" not in txt[:80]:
        return []
    corte_iso = fecha_corte.isoformat()
    ini_iso = fecha_ini.isoformat()
    por_fecha: dict[str, dict] = {}
    reader = csv.DictReader(io.StringIO(txt))
    for row in reader:
        d_iso = (row.get("Date") or "").strip()
        if not d_iso or d_iso > corte_iso or d_iso < ini_iso:
            continue
        try:
            o = float(row["Open"])
            h = float(row["High"])
            l = float(row["Low"])
            c = float(row["Close"])
            v = float(row.get("Volume") or 0.0)
        except Exception:
            continue
        if min(o, h, l, c) <= 0:
            continue
        por_fecha[d_iso] = {"date": d_iso, "open": o, "high": h, "low": l, "close": c, "volume": v}
    return [por_fecha[k] for k in sorted(por_fecha)]


def _descargar_btc_cryptocompare(fecha_ini: date, fecha_corte: date) -> list[dict]:
    to_ts = int(datetime.combine(fecha_corte, datetime.max.time().replace(microsecond=0), tzinfo=timezone.utc).timestamp())
    dias = min(2000, max(100, (fecha_corte - fecha_ini).days + 5))
    url = f"https://min-api.cryptocompare.com/data/v2/histoday?fsym=BTC&tsym=USD&limit={dias}&toTs={to_ts}"
    data = _http_get_json(url, {"User-Agent": "WalkForwardBlind/2.0"}, retries=2, pause=0.6)
    if not data or data.get("Response") != "Success":
        return []
    arr = ((data.get("Data") or {}).get("Data")) or []
    corte_iso = fecha_corte.isoformat()
    ini_iso = fecha_ini.isoformat()
    por_fecha: dict[str, dict] = {}
    for item in arr:
        ts = item.get("time")
        if ts is None:
            continue
        d_iso = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
        if d_iso > corte_iso or d_iso < ini_iso:
            continue
        o, h, l, c = float(item.get("open", 0)), float(item.get("high", 0)), float(item.get("low", 0)), float(item.get("close", 0))
        v = float(item.get("volumefrom", 0))
        if min(o, h, l, c) <= 0:
            continue
        por_fecha[d_iso] = {"date": d_iso, "open": o, "high": h, "low": l, "close": c, "volume": v}
    return [por_fecha[k] for k in sorted(por_fecha)]


def descargar_velas(ticker: str, fecha_ini: date, fecha_corte: date) -> tuple[list[dict], str]:
    bars = _descargar_yfinance(ticker, fecha_ini, fecha_corte)
    if len(bars) >= 80:
        return bars, "yfinance"

    bars_yc = _descargar_yahoo_chart(ticker, fecha_ini, fecha_corte)
    if len(bars_yc) >= 80:
        return bars_yc, "yahoo_chart"

    bars_st = _descargar_stooq(ticker, fecha_ini, fecha_corte)
    if len(bars_st) >= 80:
        return bars_st, "stooq"

    if ticker.upper() == "BTC-USD":
        bars_cc = _descargar_btc_cryptocompare(fecha_ini, fecha_corte)
        if len(bars_cc) >= 80:
            return bars_cc, "cryptocompare"

    mejor = max((bars, bars_yc, bars_st), key=len)
    return mejor, "ninguna"


def cargar_mapa_ciks_sec(sec_contact: str) -> dict[str, str]:
    if not sec_contact:
        return {}
    headers = {"User-Agent": f"WalkForwardBlind/2.0 ({sec_contact})", "Accept": "application/json"}
    data = _http_get_json("https://www.sec.gov/files/company_tickers.json", headers)
    time.sleep(0.25)
    mapa = {}
    if isinstance(data, dict):
        for item in data.values():
            tk = str(item.get("ticker", "")).upper().strip()
            cik = item.get("cik_str")
            if tk and cik is not None:
                mapa[tk] = str(cik).zfill(10)
    return mapa


def _extraer_filings_bloque(bloque: dict, fecha_ini_iso: str, fecha_corte_iso: str) -> list[tuple[str, str]]:
    forms = bloque.get("form") or []
    fdates = bloque.get("filingDate") or []
    items_list = bloque.get("items") or []
    salida = []
    for i, form in enumerate(forms):
        fdate = fdates[i] if i < len(fdates) else ""
        if not fdate or fdate > fecha_corte_iso or fdate < fecha_ini_iso:
            continue  # Candado duro anti-lookahead: solo filingDate <= fecha_corte
        if form not in FORMS_CATALIZADOR:
            continue
        if form in ("8-K", "8-K/A"):
            raw_items = items_list[i] if i < len(items_list) else []
            if isinstance(raw_items, str):
                it_set = {x.strip() for x in raw_items.split(",") if x.strip()}
            elif isinstance(raw_items, list):
                it_set = {str(x).strip() for x in raw_items}
            else:
                it_set = set()
            if it_set and not (it_set & ITEMS_8K_CATALIZADOR):
                continue
        salida.append((fdate, form))
    return salida


def descargar_filings_sec(cik: str, fecha_ini: date, fecha_corte: date, sec_contact: str) -> list[tuple[str, str]]:
    if not sec_contact or not cik:
        return []
    cik10 = str(cik).zfill(10)
    headers = {"User-Agent": f"WalkForwardBlind/2.0 ({sec_contact})", "Accept": "application/json"}
    url = f"https://data.sec.gov/submissions/CIK{cik10}.json"
    data = _http_get_json(url, headers)
    time.sleep(0.20)
    if not data:
        return []
    ini_iso = (fecha_ini - timedelta(days=45)).isoformat()
    corte_iso = fecha_corte.isoformat()
    recent = (data.get("filings") or {}).get("recent") or {}
    filings = _extraer_filings_bloque(recent, ini_iso, corte_iso)

    rec_dates = recent.get("filingDate") or []
    if rec_dates and min(rec_dates) > ini_iso:
        files = (data.get("filings") or {}).get("files") or []
        for fmeta in files[:2]:
            fname = fmeta.get("name")
            if not fname:
                continue
            arch = _http_get_json(f"https://data.sec.gov/submissions/{fname}", headers)
            time.sleep(0.20)
            if arch:
                filings.extend(_extraer_filings_bloque(arch, ini_iso, corte_iso))
                adates = arch.get("filingDate") or []
                if adates and min(adates) <= ini_iso:
                    break
    return sorted(set(filings))


# ─── INDICADORES CAUSALES (SOLO DATOS <= t) ──────────────────────────────────
def calc_sma(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    acc = 0.0
    for i, v in enumerate(vals):
        acc += v
        if i >= n:
            acc -= vals[i - n]
        if i >= n - 1:
            out[i] = acc / n
    return out


def calc_ema(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    if len(vals) < n:
        return out
    k = 2.0 / (n + 1.0)
    ema_val = sum(vals[:n]) / n
    out[n - 1] = ema_val
    for i in range(n, len(vals)):
        ema_val = vals[i] * k + ema_val * (1.0 - k)
        out[i] = ema_val
    return out


def calc_atr(bars: list[dict], n: int = 14) -> list[float | None]:
    """ATR(14) de Wilder estrictamente causal."""
    out: list[float | None] = [None] * len(bars)
    if len(bars) < n:
        return out
    trs: list[float] = []
    for i, b in enumerate(bars):
        if i == 0:
            tr = b["high"] - b["low"]
        else:
            prev_c = bars[i - 1]["close"]
            tr = max(b["high"] - b["low"], abs(b["high"] - prev_c), abs(b["low"] - prev_c))
        trs.append(tr)
    atr_val = sum(trs[:n]) / n
    out[n - 1] = atr_val
    for i in range(n, len(bars)):
        atr_val = (atr_val * (n - 1) + trs[i]) / n
        out[i] = atr_val
    return out


def preparar_indicadores(bars: list[dict], bench_bars: list[dict]) -> dict:
    closes = [b["close"] for b in bars]
    highs = [b["high"] for b in bars]
    lows = [b["low"] for b in bars]
    vols = [b["volume"] for b in bars]

    ema10 = calc_ema(closes, 10)
    ema20 = calc_ema(closes, 20)
    sma50 = calc_sma(closes, 50)
    atr14 = calc_atr(bars, 14)

    b_closes = [b["close"] for b in bench_bars]
    b_sma50 = calc_sma(b_closes, 50)

    rs_line: list[float | None] = [None] * len(bars)
    bench_ok: list[bool] = [False] * len(bars)
    bi = -1
    for i, b in enumerate(bars):
        d = b["date"]
        while bi + 1 < len(bench_bars) and bench_bars[bi + 1]["date"] <= d:
            bi += 1
        if bi >= 0 and b_closes[bi] > 0:
            rs_line[i] = closes[i] / b_closes[bi]
            if b_sma50[bi] is not None:
                bench_ok[i] = b_closes[bi] > b_sma50[bi]

    rs_sma20: list[float | None] = [None] * len(bars)
    ventana: list[float] = []
    for i, rv in enumerate(rs_line):
        if rv is None:
            ventana.clear()
            continue
        ventana.append(rv)
        if len(ventana) > 20:
            ventana.pop(0)
        if len(ventana) == 20:
            rs_sma20[i] = sum(ventana) / 20.0

    return {
        "ema10": ema10, "ema20": ema20, "sma50": sma50, "atr14": atr14,
        "rs_line": rs_line, "rs_sma20": rs_sma20, "bench_ok": bench_ok,
        "closes": closes, "highs": highs, "lows": lows, "vols": vols,
    }


def tiene_filing_reciente(fecha_iso: str, filing_dates: list[str], ventana_dias: int = 30) -> bool:
    if not filing_dates:
        return False
    d_act = date.fromisoformat(fecha_iso)
    d_min = (d_act - timedelta(days=ventana_dias)).isoformat()
    for fd in filing_dates:
        if fd > fecha_iso:
            break
        if fd >= d_min:
            return True
    return False


# ─── MOTOR DE SIMULACIÓN WALK-FORWARD (v2.0 + REFERENCIA v1.1) ───────────────
def evaluar_gatillo(i: int, bars: list[dict], ind: dict, filing_dates: list[str], variante: str) -> tuple[bool, bool]:
    if i < 60 or i + 1 >= len(bars):
        return False, False

    c = ind["closes"][i]
    o = bars[i]["open"]
    v = ind["vols"][i]
    ema20 = ind["ema20"][i]
    ema20_5 = ind["ema20"][i - 5]
    sma50 = ind["sma50"][i]
    sma50_10 = ind["sma50"][i - 10]
    atr14 = ind["atr14"][i]
    rs = ind["rs_line"][i]
    rs_m = ind["rs_sma20"][i]

    if None in (ema20, ema20_5, sma50, sma50_10, atr14, rs, rs_m) or atr14 <= 0:
        return False, False

    prev_high_20 = max(ind["highs"][i - 20 : i])
    prev_high_10 = max(ind["highs"][i - 10 : i])
    avg_vol_20 = sum(ind["vols"][i - 20 : i]) / 20.0
    if avg_vol_20 <= 0:
        return False, False

    sec_ok = tiene_filing_reciente(bars[i]["date"], filing_dates, ventana_dias=30)
    rs_ok = rs > rs_m
    regimen_ok = ind["bench_ok"][i]

    # ── Referencia congelada v1.1 (control A/B interno) ──
    if variante == "POCKET_V1_REF":
        tendencia_v1 = (c > ema20) and (c > sma50) and (sma50 > sma50_10)
        no_ext_v1 = ((c / sma50) - 1.0) <= 0.18
        if not (tendencia_v1 and rs_ok and no_ext_v1 and regimen_ok):
            return False, sec_ok
        dia_alcista = (c > ind["closes"][i - 1]) and (c > o)
        down_vols = [
            ind["vols"][k] for k in range(i - 10, i)
            if k > 0 and ind["closes"][k] < ind["closes"][k - 1]
        ]
        max_down_vol = max(down_vols) if down_vols else avg_vol_20
        cerca_pivote = c >= 0.90 * prev_high_20
        return (dia_alcista and (v > max_down_vol) and (v >= 1.2 * avg_vol_20) and cerca_pivote), sec_ok

    # ── Filtros v2.0: sin efecto pinza + anti-extensión adaptada a ATR ──
    tendencia_v2 = (c > ema20) and (c > sma50) and (ema20 > ema20_5) and (ema20 >= sma50 * 0.98)
    no_ext_v2 = ((c - ema20) <= 3.5 * atr14) and (((c / sma50) - 1.0) <= 0.35)
    if not (tendencia_v2 and rs_ok and no_ext_v2 and regimen_ok):
        return False, sec_ok

    if variante == "BREAKOUT_V2":
        return ((c > prev_high_20) and (v >= 1.4 * avg_vol_20)), sec_ok

    dia_alcista = (c > ind["closes"][i - 1]) and (c > o)
    down_vols = [
        ind["vols"][k] for k in range(i - 10, i)
        if k > 0 and ind["closes"][k] < ind["closes"][k - 1]
    ]
    max_down_vol = max(down_vols) if down_vols else avg_vol_20
    cerca_pivote = c >= 0.90 * prev_high_20
    gatillo_pp = dia_alcista and (v > max_down_vol) and (v >= 1.15 * avg_vol_20) and cerca_pivote

    if variante == "POCKET_V2":
        return gatillo_pp, sec_ok

    # POCKET_SEC_BOOST: SEC nunca veta; acelera entradas tras filing reciente si rompe pivote de 10d
    acelerador_sec = (
        sec_ok
        and dia_alcista
        and (c > prev_high_10)
        and (v >= 1.0 * avg_vol_20)
        and (v > 0.85 * max_down_vol)
    )
    return (gatillo_pp or acelerador_sec), sec_ok


def simular_activo(
    caso_id: str,
    bars: list[dict],
    ind: dict,
    filing_dates: list[str],
    variante: str,
    fecha_ini_iso: str,
    fecha_fin_iso: str,
    bloque: str,
) -> list[dict]:
    idxs = [i for i, b in enumerate(bars) if fecha_ini_iso <= b["date"] <= fecha_fin_iso]
    if len(idxs) < 20:
        return []
    start_i, end_i = idxs[0], idxs[-1]
    es_v1 = (variante == "POCKET_V1_REF")

    trades = []
    pos = None
    pending_exit_reason = None

    def cerrar_trade(exit_px: float, exit_i: int, reason: str):
        ret = (exit_px / pos["entry_px"]) - 1.0
        ret_r = ret / pos["risk_pct"]
        trades.append({
            "caso_id": caso_id, "variante": variante, "bloque": bloque,
            "entry_idx": pos["entry_idx"], "exit_idx": exit_i,
            "entry_date": pos["entry_date"], "exit_date": bars[exit_i]["date"],
            "entry_px": round(pos["entry_px"], 4), "exit_px": round(exit_px, 4),
            "risk_pct": round(pos["risk_pct"] * 100.0, 2),
            "ret_pct": round(ret * 100.0, 2),
            "ret_r": round(ret_r, 2),
            "max_ret_pct": round(pos["max_ret"] * 100.0, 2),
            "hold_days": exit_i - pos["entry_idx"],
            "reason": reason, "sec_30d": pos["sec_30d"],
        })

    for i in range(start_i, end_i + 1):
        b = bars[i]

        if pos is not None and pending_exit_reason is not None:
            cerrar_trade(b["open"] * (1.0 - SLIPPAGE), i, pending_exit_reason)
            pos = None
            pending_exit_reason = None

        if pos is not None:
            if b["low"] <= pos["stop_px"]:
                raw_exit = min(b["open"], pos["stop_px"])
                cerrar_trade(
                    raw_exit * (1.0 - SLIPPAGE),
                    i,
                    "BREAKEVEN_STOP" if pos["be_active"] else "STOP_INICIAL",
                )
                pos = None
                continue

            pos["max_ret"] = max(pos["max_ret"], (b["high"] / pos["entry_px"]) - 1.0)
            days_held = i - pos["entry_idx"]
            cur_ret = (b["close"] / pos["entry_px"]) - 1.0

            # Breakeven: v1 fijo al +15% | v2 dinámico al min(15%, 1.5R)
            be_umbral = 0.15 if es_v1 else min(0.15, max(0.08, 1.5 * pos["risk_pct"]))
            if not pos["be_active"] and cur_ret >= be_umbral:
                pos["stop_px"] = max(pos["stop_px"], pos["entry_px"] * 1.005)
                pos["be_active"] = True

            ema10 = ind["ema10"][i]
            ema20 = ind["ema20"][i]
            sma50 = ind["sma50"][i]
            atr14 = ind["atr14"][i]

            pos["below_ema20"] = (pos["below_ema20"] + 1) if (ema20 is not None and b["close"] < ema20) else 0
            pos["below_sma50"] = (pos["below_sma50"] + 1) if (sma50 is not None and b["close"] < sma50) else 0

            if i == end_i:
                cerrar_trade(b["close"] * (1.0 - SLIPPAGE), i, "FIN_PERIODO")
                pos = None
                continue

            trail_umbral = 0.20 if es_v1 else max(0.18, 2.0 * pos["risk_pct"])
            if days_held >= 15 and cur_ret < 0.05 and pos["max_ret"] < 0.12:
                pending_exit_reason = "TIME_STOP_15D"
            elif pos["max_ret"] >= trail_umbral:
                parabolico = (
                    (sma50 and ema10 and ((b["close"] / sma50) - 1.0) >= 0.35 and b["close"] < ema10)
                    if es_v1
                    else (ema20 and ema10 and atr14 and ((b["close"] - ema20) >= 4.5 * atr14) and b["close"] < ema10)
                )
                if parabolico:
                    pending_exit_reason = "TRAILING_PARABOLICO_EMA10"
                elif pos["below_ema20"] >= 2:
                    pending_exit_reason = "TRAILING_EMA20_2D"
            elif days_held >= 5 and pos["below_sma50"] >= 2:
                pending_exit_reason = "PERDIDA_SMA50_2D"
            continue

        if i >= end_i:
            continue
        entra, sec_ok = evaluar_gatillo(i, bars, ind, filing_dates, variante)
        if entra:
            next_b = bars[i + 1]
            entry_px = next_b["open"] * (1.0 + SLIPPAGE)
            base_low = min(ind["lows"][max(0, i - 10) : i + 1]) * 0.995
            if es_v1:
                stop_px = max(entry_px * 0.92, min(base_low, entry_px * 0.96))
            else:
                atr_i = ind["atr14"][i] or (entry_px * 0.04)
                stop_atr = entry_px - 2.0 * atr_i
                raw_stop = min(base_low, stop_atr)
                # Stop v2: respira según 2x ATR (mín -4%, tope -12%)
                stop_px = max(entry_px * 0.88, min(raw_stop, entry_px * 0.96))
            risk_pct = max(0.01, (entry_px - stop_px) / entry_px)
            pos = {
                "entry_idx": i + 1, "entry_date": next_b["date"], "entry_px": entry_px,
                "stop_px": stop_px, "risk_pct": risk_pct, "max_ret": 0.0, "be_active": False,
                "below_ema20": 0, "below_sma50": 0, "sec_30d": sec_ok,
            }
    return trades


# ─── DETECTOR POST-MORTEM DE BOOMS OPERABLES (SOLO PARA CALIFICAR EL TEST) ───
def detectar_booms_operables(
    bars: list[dict],
    sma50: list[float | None],
    fecha_ini_iso: str,
    fecha_fin_iso: str,
    min_gain: float = 0.50,
    max_sesiones: int = 90,
) -> list[dict]:
    """Identifica tramos alcistas >= +50% en <= 90 sesiones que operan sobre SMA 50."""
    idxs = [i for i, b in enumerate(bars) if fecha_ini_iso <= b["date"] <= fecha_fin_iso]
    if len(idxs) < 15:
        return []
    start_i, end_i = idxs[0], idxs[-1]
    booms = []
    i = start_i
    while i <= end_i - 10:
        ventana_fin = min(end_i, i + max_sesiones)
        base_c = bars[i]["close"]
        best_j = max(range(i + 5, ventana_fin + 1), key=lambda k: bars[k]["high"])
        gain = (bars[best_j]["high"] / base_c) - 1.0
        if gain >= min_gain:
            low_i = min(range(i, max(i + 1, best_j - 2)), key=lambda k: bars[k]["low"])
            # Filtro de operabilidad: excluye rebotes de gato muerto bajo la SMA 50
            sesiones_sobre_50 = [
                k for k in range(low_i, best_j + 1)
                if sma50[k] is not None and bars[k]["close"] > sma50[k]
            ]
            pico_sobre_50 = (sma50[best_j] is not None) and (bars[best_j]["close"] > sma50[best_j])
            if len(sesiones_sobre_50) >= 5 and pico_sobre_50:
                primer_cruce = sesiones_sobre_50[0]
                gain_sobre_50 = (bars[best_j]["high"] / bars[primer_cruce]["close"]) - 1.0
                if gain_sobre_50 >= 0.35:
                    real_gain = (bars[best_j]["high"] / bars[low_i]["low"]) - 1.0
                    booms.append({
                        "start_idx": low_i, "cross_idx": primer_cruce, "peak_idx": best_j,
                        "start_date": bars[low_i]["date"], "peak_date": bars[best_j]["date"],
                        "low_px": bars[low_i]["low"], "peak_px": bars[best_j]["high"],
                        "gain_pct": round(real_gain * 100.0, 1),
                    })
                    i = best_j + 10
                    continue
        i += 1
    return booms


def evaluar_captura_booms(booms: list[dict], trades: list[dict]) -> tuple[int, list[float]]:
    capturados = 0
    retrasos = []
    for bm in booms:
        rango = bm["peak_px"] - bm["low_px"]
        if rango <= 0:
            continue
        elegibles = [t for t in trades if (bm["start_idx"] - 5) <= t["entry_idx"] <= bm["peak_idx"]]
        if not elegibles:
            continue
        primero = min(elegibles, key=lambda x: x["entry_idx"])
        avance_al_entrar = max(0.0, (primero["entry_px"] - bm["low_px"]) / rango)
        if avance_al_entrar <= 0.45 and primero["ret_pct"] > 0:
            capturados += 1
            retrasos.append(avance_al_entrar * 100.0)
    return capturados, retrasos


def resumen_metricas(trades: list[dict]) -> dict:
    if not trades:
        return {
            "n": 0, "win_rate": 0.0, "pf": 0.0, "avg_win": 0.0, "avg_loss": 0.0,
            "expectancy": 0.0, "exp_r": 0.0, "sum_r": 0.0, "med_days": 0.0, "sum_ret": 0.0,
        }
    rets = [t["ret_pct"] for t in trades]
    rs = [t["ret_r"] for t in trades]
    wins = [r for r in rets if r > 0]
    losses = [r for r in rets if r <= 0]
    gross_win = sum(wins)
    gross_loss = abs(sum(losses))
    pf = (gross_win / gross_loss) if gross_loss > 0 else (99.9 if gross_win > 0 else 0.0)
    return {
        "n": len(trades),
        "win_rate": round(len(wins) / len(trades) * 100.0, 1),
        "pf": round(pf, 2),
        "avg_win": round(statistics.mean(wins), 2) if wins else 0.0,
        "avg_loss": round(statistics.mean(losses), 2) if losses else 0.0,
        "expectancy": round(statistics.mean(rets), 2),
        "exp_r": round(statistics.mean(rs), 2),
        "sum_r": round(sum(rs), 1),
        "med_days": round(statistics.median([t["hold_days"] for t in trades]), 1),
        "sum_ret": round(sum(rets), 1),
    }


# ─── EJECUCIÓN PRINCIPAL Y REPORTE CIEGO ─────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="Walk-Forward Blind Backtester v2.0 (anti-lookahead).")
    p.add_argument("--fecha-inicio-is", default="2022-01-01", help="Inicio bloque IS (YYYY-MM-DD)")
    p.add_argument("--fecha-split", default="2024-07-01", help="Inicio bloque OOS1_VAL (YYYY-MM-DD)")
    p.add_argument("--fecha-split-oos2", default="2026-01-01", help="Inicio bloque OOS2_CIEGO virgen (YYYY-MM-DD)")
    p.add_argument("--fecha-corte", default="2026-12-23", help="Límite duro anti-lookahead (YYYY-MM-DD)")
    p.add_argument("--seed", type=int, default=42, help="Semilla para anonimizar CASO_01..CASO_N")
    p.add_argument("--ocultar-fechas", action="store_true", help="Oculta fechas reales en el CSV ciego")
    p.add_argument("--revelar", action="store_true", help="Muestra tickers reales en el reporte Markdown")
    p.add_argument("--sec-contact", default=os.getenv("SEC_CONTACT", ""), help="Email para SEC EDGAR")
    p.add_argument("--universo-json", default="", help="Ruta opcional a JSON con lista personalizada de activos")
    p.add_argument("--out-dir", default=".", help="Carpeta de salida")
    args = p.parse_args()

    d_ini_is = date.fromisoformat(args.fecha_inicio_is)
    d_split = date.fromisoformat(args.fecha_split)
    d_split2 = date.fromisoformat(args.fecha_split_oos2)
    d_corte = date.fromisoformat(args.fecha_corte)
    if d_corte <= d_ini_is:
        raise SystemExit("ERROR: --fecha-corte debe ser posterior a --fecha-inicio-is.")

    bloques: list[tuple[str, str, str]] = []
    if d_corte > d_split2 > d_split > d_ini_is:
        bloques.append(("IS", d_ini_is.isoformat(), (d_split - timedelta(days=1)).isoformat()))
        bloques.append(("OOS1_VAL", d_split.isoformat(), (d_split2 - timedelta(days=1)).isoformat()))
        bloques.append(("OOS2_CIEGO", d_split2.isoformat(), d_corte.isoformat()))
    elif d_corte > d_split > d_ini_is:
        bloques.append(("IS", d_ini_is.isoformat(), (d_split - timedelta(days=1)).isoformat()))
        bloques.append(("OOS", d_split.isoformat(), d_corte.isoformat()))
    else:
        bloques.append(("UNICO", d_ini_is.isoformat(), d_corte.isoformat()))

    universo = json.loads(Path(args.universo_json).read_text(encoding="utf-8")) if args.universo_json else list(UNIVERSO_DEFECTO)

    rng = random.Random(args.seed)
    orden = list(range(len(universo)))
    rng.shuffle(orden)
    casos = []
    for num, idx in enumerate(orden, 1):
        item = dict(universo[idx])
        item["caso_id"] = f"CASO_{num:02d}"
        casos.append(item)

    d_warmup = d_ini_is - timedelta(days=140)
    print(f"[INFO] Walk-Forward Blind v{VERSION} | yfinance={'OK' if yf else 'NO'} | SEC_CONTACT={'OK' if args.sec_contact else 'VACIO'} | Corte: {d_corte.isoformat()}")

    benches_unicos = sorted({c["bench"] for c in casos})
    bench_data: dict[str, list[dict]] = {}
    fuentes_usadas: Counter = Counter()
    max_fecha_vela = ""
    omitidos: list[str] = []

    for bk in benches_unicos:
        b_bars, f_bk = descargar_velas(bk, d_warmup, d_corte)
        bench_data[bk] = b_bars
        fuentes_usadas[f"bench:{f_bk}"] += 1
        print(f"[INFO] Benchmark {bk}: {len(b_bars)} velas vía {f_bk}")
        if b_bars:
            max_fecha_vela = max(max_fecha_vela, b_bars[-1]["date"])

    sec_ciks = cargar_mapa_ciks_sec(args.sec_contact) if args.sec_contact else {}

    all_trades: list[dict] = []
    stats_caso: dict[str, dict] = {}
    max_fecha_sec = ""
    total_filings_sec = 0

    for c in casos:
        tk = c["ticker"]
        cid = c["caso_id"]
        bars, f_tk = descargar_velas(tk, d_warmup, d_corte)
        fuentes_usadas[f_tk] += 1
        if len(bars) < 80:
            omitidos.append(f"{cid} (velas={len(bars)}, fuente={f_tk})")
            print(f"[WARN] Datos insuficientes para {cid} ({len(bars)} velas vía {f_tk}); omitido.", file=sys.stderr)
            continue
        max_fecha_vela = max(max_fecha_vela, bars[-1]["date"])

        cik = sec_ciks.get(tk.upper(), c.get("cik", ""))
        filings = descargar_filings_sec(cik, d_ini_is, d_corte, args.sec_contact)
        filing_dates = [fd for fd, _ in filings]
        total_filings_sec += len(filing_dates)
        if filing_dates:
            max_fecha_sec = max(max_fecha_sec, filing_dates[-1])

        ind = preparar_indicadores(bars, bench_data.get(c["bench"], []))
        stats_caso[cid] = {
            "meta": c, "n_velas": len(bars), "fuente": f_tk,
            "n_filings": len(filing_dates), "booms": {}, "trades": {},
        }

        for b_nom, b_ini, b_fin in bloques:
            bms = detectar_booms_operables(bars, ind["sma50"], b_ini, b_fin)
            stats_caso[cid]["booms"][b_nom] = bms
            for var in VARIANTES:
                trs = simular_activo(cid, bars, ind, filing_dates, var, b_ini, b_fin, b_nom)
                for t in trs:
                    t["tipo_oculto"] = c.get("tipo", "N/A")
                    t["vertical"] = c["vertical"]
                all_trades.extend(trs)
                stats_caso[cid]["trades"][(b_nom, var)] = trs

    if not stats_caso:
        raise SystemExit("ERROR CRÍTICO: No se pudo descargar ningún activo (>=80 velas).")

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    clave = {
        "version": VERSION,
        "fecha_corte": d_corte.isoformat(),
        "seed": args.seed,
        "casos": {
            c["caso_id"]: {
                "ticker": c["ticker"], "vertical": c["vertical"],
                "benchmark": c["bench"], "tipo_esperado": c.get("tipo", "N/A"),
            }
            for c in casos
        },
    }
    (out_dir / "clave_desvelar.json").write_text(json.dumps(clave, indent=2, ensure_ascii=False), encoding="utf-8")

    csv_path = out_dir / "trades_walkforward_blind.csv"
    campos = [
        "caso_id", "vertical", "bloque", "variante", "entry_date", "exit_date",
        "entry_px", "exit_px", "risk_pct", "ret_pct", "ret_r", "max_ret_pct",
        "hold_days", "reason", "sec_30d",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        for t in all_trades:
            fila = {k: t[k] for k in campos}
            if args.ocultar_fechas:
                fila["entry_date"] = f"T+{t['entry_idx']}"
                fila["exit_date"] = f"T+{t['exit_idx']}"
            w.writerow(fila)

    if not args.sec_contact:
        sec_status = "No configurado (falta secret `SEC_CONTACT`)"
    elif max_fecha_sec:
        sec_status = f"`{max_fecha_sec}` ({total_filings_sec} filings cargados; verificado <= corte)"
    else:
        sec_status = "Configurado, pero 0 filings descargados"

    fuentes_txt = ", ".join(f"{k}={v}" for k, v in sorted(fuentes_usadas.items()))
    lineas = [
        f"# Walk-Forward Blind — Veredicto de Timing Swing (v{VERSION})",
        "",
        "## Auditoría de Blindaje Anti-Lookahead",
        f"- **Fecha de corte solicitada (`--fecha-corte`):** `{d_corte.isoformat()}`",
        f"- **Activos cargados:** `{len(stats_caso)}/{len(casos)}` · **Fuentes:** `{fuentes_txt}`",
        f"- **Máxima fecha de vela descargada en memoria:** `{max_fecha_vela}` *(verificado <= corte)*",
        f"- **Máxima fecha `filingDate` SEC en memoria:** {sec_status}",
        f"- **Slippage aplicado:** `{SLIPPAGE*100:.2f}%` por lado · **Ejecución:** Open `t+1` · **Modo:** `{'REVELADO' if args.revelar else 'CIEGO (CASO_01..CASO_N)'}`",
    ]
    if omitidos:
        lineas.append(f"- **Casos omitidos (<80 velas):** {', '.join(omitidos)}")
    lineas.append("")

    for b_nom, b_ini, b_fin in bloques:
        lineas += [
            f"## Bloque `{b_nom}` ({b_ini} → {b_fin})",
            "",
            "| Variante | Trades | Win% | Profit Factor | Gan. Med% | Pérd. Med% | Esperanza% | Exp. R (Sum R) | Días Med. | Booms Operables | Retraso% | Trampas (n / Sum%) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for var in VARIANTES:
            trs_b = [t for t in all_trades if t["bloque"] == b_nom and t["variante"] == var]
            m = resumen_metricas(trs_b)

            tot_booms = 0
            cap_booms = 0
            retrasos = []
            for cid, info in stats_caso.items():
                bms = info["booms"].get(b_nom) or []
                tot_booms += len(bms)
                c_b, r_b = evaluar_captura_booms(bms, info["trades"].get((b_nom, var)) or [])
                cap_booms += c_b
                retrasos.extend(r_b)

            cap_txt = f"{cap_booms}/{tot_booms} ({(cap_booms/tot_booms*100):.0f}%)" if tot_booms else "0/0"
            ret_lag = f"{statistics.mean(retrasos):.1f}%" if retrasos else "—"

            trs_trampa = [t for t in trs_b if t["tipo_oculto"] == "TRAMPA"]
            m_tr = resumen_metricas(trs_trampa)
            lineas.append(
                f"| `{var}` | {m['n']} | {m['win_rate']}% | **{m['pf']}** | +{m['avg_win']}% | {m['avg_loss']}% "
                f"| {m['expectancy']:+.2f}% | **{m['exp_r']:+.2f}R** ({m['sum_r']:+.1f}R) | {m['med_days']}d "
                f"| **{cap_txt}** | {ret_lag} | {m_tr['n']}t · {m_tr['sum_ret']:+.1f}% |"
            )
        lineas.append("")

    b_eval = bloques[-1][0]
    lineas += [
        f"## Desglose por activo — Bloque `{b_eval}` ({'tickers revelados' if args.revelar else 'anonimizado'})",
        "",
        "| ID | Vertical | Filings SEC | Booms operables | `POCKET_V2` (Cap / Sum%) | `POCKET_SEC_BOOST` (Cap / Sum%) | `BREAKOUT_V2` (Cap / Sum%) | `POCKET_V1_REF` (Cap / Sum%) |",
        "|---|---|---:|---:|---|---|---|---|",
    ]
    for cid in sorted(stats_caso):
        info = stats_caso[cid]
        meta = info["meta"]
        etiqueta = f"**{meta['ticker']}** (`{meta['tipo']}`)" if args.revelar else f"**{cid}**"
        bms = info["booms"].get(b_eval) or []
        celdas = []
        for var in VARIANTES:
            trs = info["trades"].get((b_eval, var)) or []
            cb, _ = evaluar_captura_booms(bms, trs)
            sr = sum(t["ret_pct"] for t in trs)
            celdas.append(f"{cb}/{len(bms)} · {sr:+.1f}% ({len(trs)}t)")
        lineas.append(
            f"| {etiqueta} | `{meta['vertical']}` | {info['n_filings']} | {len(bms)} | "
            + " | ".join(celdas)
            + " |"
        )

    lineas += [
        "",
        "> *Nota: `POCKET_V1_REF` reproduce exactamente las reglas de v1.1 para control A/B directo. Abre `clave_desvelar.json` solo tras evaluar los resultados.*",
    ]

    md_text = "\n".join(lineas) + "\n"
    md_path = out_dir / "REPORTE_WALKFORWARD_BLIND.md"
    md_path.write_text(md_text, encoding="utf-8")

    summary_file = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as sf:
            sf.write(md_text)

    print(f"[OK] Cargados {len(stats_caso)}/{len(casos)} activos. Generados {md_path.name}, {csv_path.name} y clave_desvelar.json")


if __name__ == "__main__":
    main()
