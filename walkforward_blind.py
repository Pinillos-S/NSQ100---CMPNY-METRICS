#!/usr/bin/env python3
"""Walk-Forward Blind Backtester para Swing de Catalizadores + Precio/Volumen (v1.0).

Solo librería estándar de Python (coste 0, sin dependencias externas).
Blindaje estricto anti-lookahead:
  1) Limita la consulta de Yahoo Finance (`period2`) y SEC EDGAR (`filingDate`)
     a `--fecha-corte` (ningún dato posterior entra en memoria).
  2) En cada barra `t`, todos los indicadores y filings SEC usan únicamente <= t.
  3) Entradas/salidas por señal ejecutadas al Open de `t+1` con slippage (0,15%/lado);
     stops iniciales comprobados intradía contra `low` respetando gaps.
  4) Salida anonimizada (`CASO_01`..`CASO_18`) + archivo separado `clave_desvelar.json`.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import random
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

VERSION = "1.0"
SLIPPAGE = 0.0015  # 0,15% por lado (entrada y salida)

# Cesta mixta (12 booms + 6 trampas/dead money) en tus 3 verticales.
# Nota: el campo "tipo" solo se usa en la evaluación post-mortem (nunca en la señal)
# y permanece oculto en el informe ciego salvo con --revelar.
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
    "BREAKOUT_20D",
    "POCKET_PIVOT",
    "BREAKOUT_CON_SEC",
    "POCKET_CON_SEC",
)

ITEMS_8K_CATALIZADOR = {"1.01", "1.02", "2.01", "2.02", "7.01", "8.01"}
FORMS_CATALIZADOR = {"10-Q", "10-K", "20-F", "6-K", "8-K", "8-K/A"}


# ─── HTTP & DESCARGAS CON CORTE TEMPORAL ESTRICTO ────────────────────────────
def _http_get_json(url: str, headers: dict[str, str], retries: int = 3, pause: float = 0.5):
    for intento in range(1, retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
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


def descargar_velas_yahoo(ticker: str, fecha_ini: date, fecha_corte: date) -> list[dict]:
    """Descarga velas diarias de Yahoo Finance estrictamente <= fecha_corte."""
    p1 = int(datetime.combine(fecha_ini, datetime.min.time(), tzinfo=timezone.utc).timestamp())
    # +1 día en period2 para incluir el cierre completo de fecha_corte, luego filtramos <= fecha_corte
    p2 = int(datetime.combine(fecha_corte + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc).timestamp())
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}"
        f"?period1={p1}&period2={p2}&interval=1d&includeAdjustedClose=true"
    )
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
        "Accept": "application/json",
    }
    data = _http_get_json(url, headers)
    time.sleep(0.35)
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
    por_fecha: dict[str, dict] = {}
    for idx, ts in enumerate(ts_list):
        if ts is None:
            continue
        d_iso = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
        if d_iso > corte_iso:
            continue  # Candado duro anti-lookahead
        o = opens[idx] if idx < len(opens) else None
        h = highs[idx] if idx < len(highs) else None
        l = lows[idx] if idx < len(lows) else None
        c = closes[idx] if idx < len(closes) else None
        v = vols[idx] if idx < len(vols) else 0
        if None in (o, h, l, c) or min(o, h, l, c) <= 0:
            continue
        por_fecha[d_iso] = {
            "date": d_iso,
            "open": float(o),
            "high": float(h),
            "low": float(l),
            "close": float(c),
            "volume": float(v or 0.0),
        }
    return [por_fecha[k] for k in sorted(por_fecha)]


def cargar_mapa_ciks_sec(sec_contact: str) -> dict[str, str]:
    if not sec_contact:
        return {}
    headers = {"User-Agent": f"WalkForwardBlind/1.0 ({sec_contact})", "Accept": "application/json"}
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
    """Descarga fechas oficiales de publicación SEC (filingDate) estrictamente <= fecha_corte."""
    if not sec_contact or not cik:
        return []
    cik10 = str(cik).zfill(10)
    headers = {"User-Agent": f"WalkForwardBlind/1.0 ({sec_contact})", "Accept": "application/json"}
    url = f"https://data.sec.gov/submissions/CIK{cik10}.json"
    data = _http_get_json(url, headers)
    time.sleep(0.20)
    if not data:
        return []
    ini_iso = (fecha_ini - timedelta(days=45)).isoformat()
    corte_iso = fecha_corte.isoformat()
    recent = (data.get("filings") or {}).get("recent") or {}
    filings = _extraer_filings_bloque(recent, ini_iso, corte_iso)

    # Si recent no llega hasta fecha_ini, consultar el primer archivo histórico de submissions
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


def preparar_indicadores(bars: list[dict], bench_bars: list[dict]) -> dict:
    closes = [b["close"] for b in bars]
    highs = [b["high"] for b in bars]
    lows = [b["low"] for b in bars]
    vols = [b["volume"] for b in bars]

    ema10 = calc_ema(closes, 10)
    ema20 = calc_ema(closes, 20)
    sma50 = calc_sma(closes, 50)

    b_closes = [b["close"] for b in bench_bars]
    b_sma50 = calc_sma(b_closes, 50)

    # Alineación estrictamente causal con el benchmark (última fecha bench <= fecha activo)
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

    # SMA20 de Fuerza Relativa (causal)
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
        "ema10": ema10,
        "ema20": ema20,
        "sma50": sma50,
        "rs_line": rs_line,
        "rs_sma20": rs_sma20,
        "bench_ok": bench_ok,
        "closes": closes,
        "highs": highs,
        "lows": lows,
        "vols": vols,
    }


def tiene_filing_reciente(fecha_iso: str, filing_dates: list[str], ventana_dias: int = 30) -> bool:
    """True si existe al menos un filingDate oficial en [fecha_iso - ventana_dias, fecha_iso]."""
    if not filing_dates:
        return False
    d_act = date.fromisoformat(fecha_iso)
    d_min = (d_act - timedelta(days=ventana_dias)).isoformat()
    # Búsqueda lineal corta (lista pequeña y ordenada); estrictamente <= fecha_iso
    for fd in filing_dates:
        if fd > fecha_iso:
            break
        if fd >= d_min:
            return True
    return False


# ─── MOTOR DE SIMULACIÓN WALK-FORWARD (CONGELADO v1.0) ───────────────────────
def evaluar_gatillo(i: int, bars: list[dict], ind: dict, filing_dates: list[str], variante: str) -> tuple[bool, bool]:
    """Devuelve (entra, hubo_sec_30d) usando exclusivamente información <= barra i."""
    if i < 60 or i + 1 >= len(bars):
        return False, False

    c = ind["closes"][i]
    o = bars[i]["open"]
    v = ind["vols"][i]
    ema20 = ind["ema20"][i]
    sma50 = ind["sma50"][i]
    sma50_10 = ind["sma50"][i - 10]
    rs = ind["rs_line"][i]
    rs_m = ind["rs_sma20"][i]

    if None in (ema20, sma50, sma50_10, rs, rs_m):
        return False, False

    # Filtros comunes de tendencia, fuerza relativa, anti-extensión y régimen
    tendencia = (c > ema20) and (c > sma50) and (sma50 > sma50_10)
    rs_ok = rs > rs_m
    no_extendida = ((c / sma50) - 1.0) <= 0.18
    regimen_ok = ind["bench_ok"][i]
    if not (tendencia and rs_ok and no_extendida and regimen_ok):
        return False, False

    prev_high_20 = max(ind["highs"][i - 20 : i])
    avg_vol_20 = sum(ind["vols"][i - 20 : i]) / 20.0
    if avg_vol_20 <= 0:
        return False, False

    sec_ok = tiene_filing_reciente(bars[i]["date"], filing_dates, ventana_dias=30)

    if variante in ("BREAKOUT_20D", "BREAKOUT_CON_SEC"):
        gatillo_precio = (c > prev_high_20) and (v >= 1.5 * avg_vol_20)
        if variante == "BREAKOUT_CON_SEC":
            return (gatillo_precio and sec_ok), sec_ok
        return gatillo_precio, sec_ok

    # POCKET_PIVOT / POCKET_CON_SEC
    dia_alcista = (c > ind["closes"][i - 1]) and (c > o)
    down_vols = [
        ind["vols"][k]
        for k in range(i - 10, i)
        if k > 0 and ind["closes"][k] < ind["closes"][k - 1]
    ]
    max_down_vol = max(down_vols) if down_vols else avg_vol_20
    cerca_pivote = c >= 0.90 * prev_high_20
    gatillo_pp = dia_alcista and (v > max_down_vol) and (v >= 1.2 * avg_vol_20) and cerca_pivote
    if variante == "POCKET_CON_SEC":
        return (gatillo_pp and sec_ok), sec_ok
    return gatillo_pp, sec_ok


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
    """Simula swing trades en [fecha_ini_iso, fecha_fin_iso] sin mirar al futuro."""
    idxs = [i for i, b in enumerate(bars) if fecha_ini_iso <= b["date"] <= fecha_fin_iso]
    if len(idxs) < 20:
        return []
    start_i, end_i = idxs[0], idxs[-1]

    trades = []
    pos = None
    pending_exit_reason = None

    for i in range(start_i, end_i + 1):
        b = bars[i]

        # 1) Ejecutar salida pendiente al Open de hoy
        if pos is not None and pending_exit_reason is not None:
            exit_px = b["open"] * (1.0 - SLIPPAGE)
            ret = (exit_px / pos["entry_px"]) - 1.0
            trades.append({
                "caso_id": caso_id,
                "variante": variante,
                "bloque": bloque,
                "entry_idx": pos["entry_idx"],
                "exit_idx": i,
                "entry_date": pos["entry_date"],
                "exit_date": b["date"],
                "entry_px": round(pos["entry_px"], 4),
                "exit_px": round(exit_px, 4),
                "ret_pct": round(ret * 100.0, 2),
                "max_ret_pct": round(pos["max_ret"] * 100.0, 2),
                "hold_days": i - pos["entry_idx"],
                "reason": pending_exit_reason,
                "sec_30d": pos["sec_30d"],
            })
            pos = None
            pending_exit_reason = None

        # 2) Gestionar posición abierta
        if pos is not None:
            # Stop duro intradía (respeta huecos bajistas)
            if b["low"] <= pos["stop_px"]:
                raw_exit = min(b["open"], pos["stop_px"])
                exit_px = raw_exit * (1.0 - SLIPPAGE)
                ret = (exit_px / pos["entry_px"]) - 1.0
                trades.append({
                    "caso_id": caso_id,
                    "variante": variante,
                    "bloque": bloque,
                    "entry_idx": pos["entry_idx"],
                    "exit_idx": i,
                    "entry_date": pos["entry_date"],
                    "exit_date": b["date"],
                    "entry_px": round(pos["entry_px"], 4),
                    "exit_px": round(exit_px, 4),
                    "ret_pct": round(ret * 100.0, 2),
                    "max_ret_pct": round(pos["max_ret"] * 100.0, 2),
                    "hold_days": i - pos["entry_idx"],
                    "reason": "BREAKEVEN_STOP" if pos["be_active"] else "STOP_INICIAL",
                    "sec_30d": pos["sec_30d"],
                })
                pos = None
                continue

            pos["max_ret"] = max(pos["max_ret"], (b["high"] / pos["entry_px"]) - 1.0)
            days_held = i - pos["entry_idx"]
            cur_ret = (b["close"] / pos["entry_px"]) - 1.0

            # Mover stop a breakeven (+0,5%) si alcanza +15%
            if not pos["be_active"] and cur_ret >= 0.15:
                pos["stop_px"] = max(pos["stop_px"], pos["entry_px"] * 1.005)
                pos["be_active"] = True

            ema10 = ind["ema10"][i]
            ema20 = ind["ema20"][i]
            sma50 = ind["sma50"][i]

            if ema20 is not None and b["close"] < ema20:
                pos["below_ema20"] += 1
            else:
                pos["below_ema20"] = 0

            if sma50 is not None and b["close"] < sma50:
                pos["below_sma50"] += 1
            else:
                pos["below_sma50"] = 0

            # Decidir salida al cierre (ejecuta al Open de i+1)
            if i == end_i:
                exit_px = b["close"] * (1.0 - SLIPPAGE)
                ret = (exit_px / pos["entry_px"]) - 1.0
                trades.append({
                    "caso_id": caso_id,
                    "variante": variante,
                    "bloque": bloque,
                    "entry_idx": pos["entry_idx"],
                    "exit_idx": i,
                    "entry_date": pos["entry_date"],
                    "exit_date": b["date"],
                    "entry_px": round(pos["entry_px"], 4),
                    "exit_px": round(exit_px, 4),
                    "ret_pct": round(ret * 100.0, 2),
                    "max_ret_pct": round(pos["max_ret"] * 100.0, 2),
                    "hold_days": days_held,
                    "reason": "FIN_PERIODO",
                    "sec_30d": pos["sec_30d"],
                })
                pos = None
                continue

            if days_held >= 15 and cur_ret < 0.05 and pos["max_ret"] < 0.12:
                pending_exit_reason = "TIME_STOP_15D"
            elif pos["max_ret"] >= 0.20:
                if sma50 and ema10 and ((b["close"] / sma50) - 1.0) >= 0.35 and b["close"] < ema10:
                    pending_exit_reason = "TRAILING_PARABOLICO_EMA10"
                elif pos["below_ema20"] >= 2:
                    pending_exit_reason = "TRAILING_EMA20_2D"
            elif days_held >= 5 and pos["below_sma50"] >= 2:
                pending_exit_reason = "PERDIDA_SMA50_2D"
            continue

        # 3) Sin posición: evaluar señal al cierre de i -> entrar al Open de i+1
        if i >= end_i:
            continue
        entra, sec_ok = evaluar_gatillo(i, bars, ind, filing_dates, variante)
        if entra:
            next_b = bars[i + 1]
            entry_px = next_b["open"] * (1.0 + SLIPPAGE)
            base_low = min(ind["lows"][max(0, i - 10) : i + 1]) * 0.995
            # Stop acotado entre -4% (evita ruido) y -8% (tope de pérdida)
            stop_px = max(entry_px * 0.92, min(base_low, entry_px * 0.96))
            pos = {
                "entry_idx": i + 1,
                "entry_date": next_b["date"],
                "entry_px": entry_px,
                "stop_px": stop_px,
                "max_ret": 0.0,
                "be_active": False,
                "below_ema20": 0,
                "below_sma50": 0,
                "sec_30d": sec_ok,
            }
    return trades


# ─── DETECTOR POST-MORTEM DE BOOMS REALES (SOLO PARA CALIFICAR EL TEST) ──────
def detectar_booms_reales(
    bars: list[dict], fecha_ini_iso: str, fecha_fin_iso: str, min_gain: float = 0.50, max_sesiones: int = 90
) -> list[dict]:
    """Identifica tramos alcistas reales >= +50% en <= 90 sesiones dentro del bloque."""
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
            # Afinar inicio real al mínimo previo dentro de [i, best_j - 3]
            low_i = min(range(i, max(i + 1, best_j - 2)), key=lambda k: bars[k]["low"])
            real_gain = (bars[best_j]["high"] / bars[low_i]["low"]) - 1.0
            booms.append({
                "start_idx": low_i,
                "peak_idx": best_j,
                "start_date": bars[low_i]["date"],
                "peak_date": bars[best_j]["date"],
                "low_px": bars[low_i]["low"],
                "peak_px": bars[best_j]["high"],
                "gain_pct": round(real_gain * 100.0, 1),
            })
            i = best_j + 10  # Saltar tras el pico para no duplicar el mismo tramo
        else:
            i += 1
    return booms


def evaluar_captura_booms(booms: list[dict], trades: list[dict]) -> tuple[int, list[float]]:
    """Cuenta cuántos booms fueron capturados antes de recorrer el 45% del tramo."""
    capturados = 0
    retrasos = []
    for bm in booms:
        rango = bm["peak_px"] - bm["low_px"]
        if rango <= 0:
            continue
        elegibles = [
            t for t in trades
            if (bm["start_idx"] - 5) <= t["entry_idx"] <= bm["peak_idx"]
        ]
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
            "expectancy": 0.0, "med_days": 0.0, "sum_ret": 0.0,
        }
    rets = [t["ret_pct"] for t in trades]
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
        "med_days": round(statistics.median([t["hold_days"] for t in trades]), 1),
        "sum_ret": round(sum(rets), 1),
    }


# ─── EJECUCIÓN PRINCIPAL Y REPORTE CIEGO ─────────────────────────────────────
def main():
    p = argparse.ArgumentParser(description="Walk-Forward Blind Backtester (anti-lookahead).")
    p.add_argument("--fecha-inicio-is", default="2022-01-01", help="Inicio bloque calibración IS (YYYY-MM-DD)")
    p.add_argument("--fecha-split", default="2024-07-01", help="Inicio bloque ciego OOS (YYYY-MM-DD)")
    p.add_argument("--fecha-corte", default="2026-06-30", help="Límite duro anti-lookahead (YYYY-MM-DD)")
    p.add_argument("--seed", type=int, default=42, help="Semilla para anonimizar CASO_01..CASO_N")
    p.add_argument("--ocultar-fechas", action="store_true", help="Oculta fechas reales en el CSV ciego")
    p.add_argument("--revelar", action="store_true", help="Muestra tickers reales en el reporte Markdown")
    p.add_argument("--sec-contact", default=os.getenv("SEC_CONTACT", ""), help="Email para SEC EDGAR")
    p.add_argument("--universo-json", default="", help="Ruta opcional a JSON con lista personalizada de activos")
    p.add_argument("--out-dir", default=".", help="Carpeta de salida")
    args = p.parse_args()

    d_ini_is = date.fromisoformat(args.fecha_inicio_is)
    d_split = date.fromisoformat(args.fecha_split)
    d_corte = date.fromisoformat(args.fecha_corte)
    if d_corte <= d_ini_is:
        raise SystemExit("ERROR: --fecha-corte debe ser posterior a --fecha-inicio-is.")

    bloques = []
    if d_corte > d_split:
        bloques.append(("IS", d_ini_is.isoformat(), (d_split - timedelta(days=1)).isoformat()))
        bloques.append(("OOS", d_split.isoformat(), d_corte.isoformat()))
    else:
        bloques.append(("UNICO", d_ini_is.isoformat(), d_corte.isoformat()))

    universo = json.loads(Path(args.universo_json).read_text(encoding="utf-8")) if args.universo_json else list(UNIVERSO_DEFECTO)

    # Barajar y asignar IDs ciegos reproducibles
    rng = random.Random(args.seed)
    orden = list(range(len(universo)))
    rng.shuffle(orden)
    casos = []
    for num, idx in enumerate(orden, 1):
        item = dict(universo[idx])
        item["caso_id"] = f"CASO_{num:02d}"
        casos.append(item)

    d_warmup = d_ini_is - timedelta(days=140)
    print(f"[INFO] Walk-Forward Blind v{VERSION} | Corte anti-lookahead: {d_corte.isoformat()} | Activos: {len(casos)}")

    # 1) Descargar benchmarks
    benches_unicos = sorted({c["bench"] for c in casos})
    bench_data: dict[str, list[dict]] = {}
    max_fecha_vela = ""
    for bk in benches_unicos:
        print(f"[INFO] Descargando benchmark {bk} (<= {d_corte.isoformat()})...")
        b_bars = descargar_velas_yahoo(bk, d_warmup, d_corte)
        bench_data[bk] = b_bars
        if b_bars:
            max_fecha_vela = max(max_fecha_vela, b_bars[-1]["date"])

    # 2) Mapa CIK oficial SEC
    sec_ciks = cargar_mapa_ciks_sec(args.sec_contact) if args.sec_contact else {}
    if not args.sec_contact:
        print("[WARN] SEC_CONTACT no definido: las variantes *_CON_SEC quedarán sin filings.", file=sys.stderr)

    # 3) Descargar activos y simular
    all_trades: list[dict] = []
    booms_por_caso_bloque: dict[tuple[str, str], list[dict]] = {}
    stats_caso: dict[str, dict] = {}
    max_fecha_sec = ""

    for c in casos:
        tk = c["ticker"]
        cid = c["caso_id"]
        bars = descargar_velas_yahoo(tk, d_warmup, d_corte)
        if len(bars) < 80:
            print(f"[WARN] Datos insuficientes para {cid} (velas={len(bars)}); omitido.", file=sys.stderr)
            continue
        max_fecha_vela = max(max_fecha_vela, bars[-1]["date"])

        cik = sec_ciks.get(tk.upper(), c.get("cik", ""))
        filings = descargar_filings_sec(cik, d_ini_is, d_corte, args.sec_contact)
        filing_dates = [fd for fd, _ in filings]
        if filing_dates:
            max_fecha_sec = max(max_fecha_sec, filing_dates[-1])

        ind = preparar_indicadores(bars, bench_data.get(c["bench"], []))
        stats_caso[cid] = {
            "meta": c,
            "n_velas": len(bars),
            "n_filings": len(filing_dates),
            "booms": {},
            "trades": {},
        }

        for b_nom, b_ini, b_fin in bloques:
            bms = detectar_booms_reales(bars, b_ini, b_fin)
            booms_por_caso_bloque[(cid, b_nom)] = bms
            stats_caso[cid]["booms"][b_nom] = bms
            for var in VARIANTES:
                trs = simular_activo(cid, bars, ind, filing_dates, var, b_ini, b_fin, b_nom)
                for t in trs:
                    t["tipo_oculto"] = c.get("tipo", "N/A")
                    t["vertical"] = c["vertical"]
                all_trades.extend(trs)
                stats_caso[cid]["trades"][(b_nom, var)] = trs

    # 4) Guardar archivos de salida
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 4a) Clave separada para desvelar solo al final
    clave = {
        "fecha_corte": d_corte.isoformat(),
        "seed": args.seed,
        "casos": {
            c["caso_id"]: {
                "ticker": c["ticker"],
                "vertical": c["vertical"],
                "benchmark": c["bench"],
                "tipo_esperado": c.get("tipo", "N/A"),
            }
            for c in casos
        },
    }
    (out_dir / "clave_desvelar.json").write_text(json.dumps(clave, indent=2, ensure_ascii=False), encoding="utf-8")

    # 4b) CSV de operaciones (ciego)
    csv_path = out_dir / "trades_walkforward_blind.csv"
    campos = [
        "caso_id", "vertical", "bloque", "variante", "entry_date", "exit_date",
        "entry_px", "exit_px", "ret_pct", "max_ret_pct", "hold_days", "reason", "sec_30d",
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

    # 4c) Reporte Markdown ciego
    lineas = [
        f"# Walk-Forward Blind — Veredicto de Timing Swing (v{VERSION})",
        "",
        "## Auditoría de Blindaje Anti-Lookahead",
        f"- **Fecha de corte solicitada (`--fecha-corte`):** `{d_corte.isoformat()}`",
        f"- **Máxima fecha de vela descargada en memoria:** `{max_fecha_vela or 'N/A'}` *(verificado <= corte)*",
        f"- **Máxima fecha `filingDate` SEC en memoria:** `{max_fecha_sec or 'Sin SEC_CONTACT'}` *(verificado <= corte)*",
        f"- **Slippage aplicado:** `{SLIPPAGE*100:.2f}%` por lado · **Ejecución:** Open `t+1` · **Modo:** `{'REVELADO' if args.revelar else 'CIEGO (CASO_01..CASO_N)'}`",
        "",
    ]

    for b_nom, b_ini, b_fin in bloques:
        lineas += [
            f"## Bloque `{b_nom}` ({b_ini} → {b_fin})",
            "",
            "| Variante | Trades | Win% | Profit Factor | Gan. Med% | Pérd. Med% | Esperanza% | Días Med. | Booms Capturados | Retraso Entrada% | Trades en Trampas | Ret. en Trampas% |",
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
                f"| {m['expectancy']:+.2f}% | {m['med_days']}d | **{cap_txt}** | {ret_lag} | {m_tr['n']} | {m_tr['sum_ret']:+.1f}% |"
            )
        lineas.append("")

    # Desglose por caso (bloque OOS o UNICO)
    b_eval = bloques[-1][0]
    lineas += [
        f"## Desglose por activo — Bloque `{b_eval}` ({' tickers revelados' if args.revelar else 'anonimizado'})",
        "",
        "| ID | Vertical | Filings SEC | Booms reales (≥50%) | `BREAKOUT_20D` (Cap / Sum%) | `POCKET_PIVOT` (Cap / Sum%) | `BREAKOUT_CON_SEC` (Cap / Sum%) | `POCKET_CON_SEC` (Cap / Sum%) |",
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
        "> *Nota: para desvelar qué empresa corresponde a cada `CASO_XX` tras evaluar las métricas, abre `clave_desvelar.json` o relanza con `--revelar`.*",
    ]

    md_text = "\n".join(lineas) + "\n"
    md_path = out_dir / "REPORTE_WALKFORWARD_BLIND.md"
    md_path.write_text(md_text, encoding="utf-8")

    # Escribir en GitHub Actions Step Summary si aplica
    summary_file = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as sf:
            sf.write(md_text)

    print(f"[OK] Generados: {md_path.name}, {csv_path.name} y clave_desvelar.json")


if __name__ == "__main__":
    main()
