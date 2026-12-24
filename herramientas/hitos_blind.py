#!/usr/bin/env python3
"""Walk-forward ciego: ¿el radar avisa al principio de los grandes movimientos y sale por la zona?

NO es un bot de trading: no optimiza nada ni busca el momento exacto.
- 🟡 aviso: 8-K Item 1.01 que no sea financiación (sin 2.03 ni 3.02).
- 🟢 entrada: el radar confirma en los 45 días siguientes (despierta, no extendida, sin freno).
- salida: primer día con red de seguridad del radar o filing rojo (424B5, 3.02, 1.02).
- Las señales del día t solo usan datos <= t; se ejecutan en la apertura de t+1.
- Los "grandes movimientos" se marcan a posteriori y SOLO sirven para puntuar.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import json
import os
import random
import statistics as st
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from radar_entradas import evaluar_contexto_precio

ANTES = 60                           # sesiones antes del suelo en que un aviso aún cuenta
A_TIEMPO = 1 / 3                     # "al principio": como mucho un tercio del movimiento hecho
VENTANA_RADAR = 45                   # días naturales para que el radar confirme
BLOQUES = (("2022-2023", "2022-01-01", "2023-12-31"),
           ("2024-2026", "2024-01-01", "2026-12-31"))
BENCH = {"NASDAQ100": "QQQ", "SP500": "SPY", "CRYPTO_SEC": "BTC-USD"}
LISTA_WF = {"NASDAQ100": "SMCI VRT CLS APP WOLF AI", "SP500": "PLTR CEG KTOS RKLB PLUG ENVX",
            "CRYPTO_SEC": "COIN IREN WULF CLSK MARA BKKT"}


def sec_json(url):
    contacto = os.environ["SEC_CONTACT"]
    req = urllib.request.Request(url, headers={"User-Agent": f"hitos-blind {contacto}"})
    time.sleep(0.15)
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def filings(cik, corte):
    """Lista de (fecha, formulario, items) hasta la fecha de corte."""
    base = "https://data.sec.gov/submissions/"
    raiz = sec_json(f"{base}CIK{int(cik):010d}.json")["filings"]
    bloques = [raiz["recent"]] + [sec_json(base + f["name"]) for f in raiz.get("files", [])
                                  if f.get("filingTo", "9999") >= "2021-10-01"]
    out = []
    for b in bloques:
        for fecha, form, items in zip(b["filingDate"], b["form"], b.get("items") or [""] * len(b["form"])):
            if "2021-10-01" <= fecha <= corte:
                out.append((fecha, form, set(filter(None, (items or "").split(",")))))
    return sorted(out, key=lambda x: x[0])


def velas(ticker, corte):
    import yfinance as yf
    fin = date.fromisoformat(corte) + timedelta(days=1)
    df = yf.Ticker(ticker).history(start="2021-01-01", end=fin.isoformat(), auto_adjust=True)
    return [{"date": i.date().isoformat(), "open": float(r.Open), "high": float(r.High),
             "low": float(r.Low), "close": float(r.Close), "volume": float(r.Volume)}
            for i, r in df.iterrows() if r.Open > 0 and i.date().isoformat() <= corte]


def universo(registro):
    """Activos de tu tablero (carril A) y la lista del walkforward anterior."""
    u = {}
    for vert, texto in LISTA_WF.items():
        for t in texto.split():
            u[t] = (vert, "lista")
    if registro.exists():
        for a in json.loads(registro.read_text(encoding="utf-8")).get("activos", []):
            if a.get("carril") == "A" and a.get("vertical") in BENCH:
                u[a["ticker"].upper()] = (a["vertical"], "tablero")
    return u


def freno(fs, dia):
    desde = (date.fromisoformat(dia) - timedelta(days=30)).isoformat()
    return any(desde <= f <= dia and (form == "424B5" or items & {"3.02", "1.02"}) for f, form, items in fs)


def hitos(fs):
    """Hitos separados al menos 60 días para no contar dos veces la misma historia."""
    ultimo = None
    for f, form, items in fs:
        if form == "8-K" and "1.01" in items and not items & {"2.03", "3.02"}:
            if ultimo is None or (date.fromisoformat(f) - date.fromisoformat(ultimo)).days >= 60:
                ultimo = f
                yield f


def entrada_radar(bars, precio, fs, i_hito, limite):
    """Primera apertura tras un 🟢 del radar (despierta, no extendida, sin freno)."""
    for t in range(i_hito, len(bars) - 1):
        dia = bars[t]["date"]
        if dia > limite:
            break
        p = precio(t)
        if p["despertando"] and not p["extendida"] and not freno(fs, dia):
            return t + 1
    return None


def grandes_movimientos(cierres, giro=0.30, minimo=0.50):
    """Subidas de al menos +50 %, terminadas por una caída del 30 %. Devuelve (suelo, techo, abierto)."""
    movs, sube, lo, hi = [], False, 0, 0
    for i in range(1, len(cierres)):
        if not sube:
            if cierres[i] < cierres[lo]:
                lo = i
            elif cierres[i] >= cierres[lo] * (1 + giro):
                sube, hi = True, i
        elif cierres[i] > cierres[hi]:
            hi = i
        elif cierres[i] <= cierres[hi] * (1 - giro):
            movs.append((lo, hi, False))
            sube, lo = False, i
    if sube:
        movs.append((lo, hi, True))
    return [m for m in movs if cierres[m[1]] / cierres[m[0]] - 1 >= minimo]


def progreso(cierres, mov, j):
    a, b, _ = mov
    return (cierres[j] - cierres[a]) / (cierres[b] - cierres[a])


def a_tiempo(cierres, mov, j):
    a, b, _ = mov
    return a - ANTES <= j <= b and progreso(cierres, mov, j) <= A_TIEMPO


def salida(bars, precio, fs, j):
    """(índice de venta, motivo). None si la posición sigue abierta."""
    dia_entrada = bars[j]["date"]
    for t in range(j, len(bars) - 1):
        dia = bars[t]["date"]
        if any(dia_entrada <= f <= dia and (form == "424B5" or items & {"3.02", "1.02"}) for f, form, items in fs):
            return t + 1, "dato"
        if precio(t)["red_seguridad"]:
            return t + 1, "precio"
    return None, "abierta"


def evaluar(ticker, grupo, bars, bench, fs, fechas_hitos=None, cache=None):
    fechas, fb = [b["date"] for b in bars], [b["date"] for b in bench]
    cierres = [b["close"] for b in bars]
    cache = {} if cache is None else cache

    def precio(t):
        if t not in cache:
            nb = bisect.bisect_right(fb, fechas[t])
            cache[t] = evaluar_contexto_precio(bars[max(0, t - 169):t + 1], bench[max(0, nb - 170):nb], "blind")
        return cache[t]

    avisos, entradas = [], set()
    for f in (hitos(fs) if fechas_hitos is None else fechas_hitos):
        i = bisect.bisect_right(fechas, f)
        if i >= len(bars) or i < 55:
            continue
        if not freno(fs, f):
            avisos.append(i)
        j = entrada_radar(bars, precio, fs, i - 1, (date.fromisoformat(f) + timedelta(days=VENTANA_RADAR)).isoformat())
        if j is not None:
            entradas.add(j)
    entradas = sorted(entradas)
    movs = [m for m in grandes_movimientos(cierres) if fechas[m[0]] >= "2022-01-01"]

    fm, fsn = [], []
    for m in movs:
        a, b, abierto = m
        fila = {"ticker": ticker, "grupo": grupo, "suelo": fechas[a], "techo": fechas[b], "abierto": abierto,
                "subida_pct": round((cierres[b] / cierres[a] - 1) * 100)}
        for nombre, senales in (("aviso", avisos), ("entrada", entradas)):
            buenas = [j for j in senales if a_tiempo(cierres, m, j)]
            tarde = [j for j in senales if a <= j <= b]
            fila[nombre] = "a tiempo" if buenas else "tarde" if tarde else "no avisó"
        fm.append(fila)

    for j in entradas:
        x, motivo = salida(bars, precio, fs, j)
        mov = next((m for m in movs if a_tiempo(cierres, m, j)), None)
        venta = bars[x]["open"] if x is not None else cierres[-1]
        fila = {"ticker": ticker, "entrada": fechas[j], "salida": fechas[x] if x is not None else "",
                "motivo": motivo, "rend": round((venta / bars[j]["open"] - 1) * 100, 1),
                "en_gran_mov": mov is not None, "zona": "", "capturado": ""}
        if mov and x is not None and not mov[2]:
            a, b, _ = mov
            fila["capturado"] = round((venta - bars[j]["open"]) / (cierres[b] - cierres[a]) * 100)
            if venta >= 0.8 * cierres[b]:
                fila["zona"] = "en zona"
            elif x > b:
                fila["zona"] = "tarde"
            elif progreso(cierres, mov, x) < 0.5:
                fila["zona"] = "muy pronto"
            else:
                fila["zona"] = "intermedia"
        fsn.append(fila)
    azar = (cierres, movs, len(entradas), [i for i in range(55, len(bars)) if fechas[i] >= "2022-01-01"], fechas)
    return fm, fsn, azar


def por_azar(datos, ini, fin, reps=1000, semilla=7):
    """% de movimientos que se cazarían a tiempo poniendo las mismas entradas en días al azar."""
    rnd, res = random.Random(semilla), []
    for _ in range(reps):
        total = ok = 0
        for cierres, movs, k, dias, fechas in datos:
            js = rnd.sample(dias, min(k, len(dias)))
            for m in movs:
                if ini <= fechas[m[0]] <= fin:
                    total += 1
                    ok += any(a_tiempo(cierres, m, j) for j in js)
        res.append(ok / total if total else 0)
    res.sort()
    return st.mean(res), res[int(reps * 0.95)]


def resumen(movs, senales):
    """(% de grandes movimientos cazados a tiempo, rendimiento medio de las entradas 🟢)."""
    return (sum(m["entrada"] == "a tiempo" for m in movs) / len(movs) if movs else 0,
            st.mean(s["rend"] for s in senales) if senales else 0)


def placebo(casos, reps=100, semilla=11):
    """Repite todo con el mismo número de hitos, pero en fechas inventadas. Devuelve el percentil 95."""
    rnd, res = random.Random(semilla), []
    for _ in range(reps):
        movs, senales = [], []
        for ticker, grupo, bars, bench, fs, cache in casos:
            posibles = [b["date"] for b in bars[55:] if b["date"] >= "2022-01-01"]
            n = sum(x >= "2022-01-01" for x in hitos(fs))
            falsos = sorted(rnd.sample(posibles, min(n, len(posibles))))
            fm, fsn, _ = evaluar(ticker, grupo, bars, bench, fs, falsos, cache)
            movs, senales = movs + fm, senales + fsn
        res.append(resumen(movs, senales))
    return tuple(sorted(r[k] for r in res)[int(reps * 0.95)] for k in (0, 1))


def informe(movs, senales, azar, corte, sin_datos, n_activos, control):
    L = [f"# ¿Sirve el radar para su propósito? (corte {corte})", "",
         f"Activos con datos: **{n_activos}** · Sin datos: {', '.join(sin_datos) or 'ninguno'}", "",
         "**Criterio fijado antes de mirar.** Sirve solo si se cumplen las cuatro:",
         "1. 🟢 caza a tiempo más grandes movimientos que el 95 % de las pruebas al azar, en los dos periodos.",
         "2. Con entradas a tiempo, se captura de forma mediana al menos un tercio del movimiento.",
         "3. El rendimiento medio de TODAS las entradas 🟢, falsas incluidas, es positivo.",
         "4. Con los hitos reales gana a los hitos inventados (percentil 95) en caza a tiempo o en rendimiento medio.", "",
         "## 1. ¿Avisa al principio?", "",
         "| Periodo | Grandes movs. | 🟡 a tiempo | 🟢 a tiempo | 🟢 tarde | 🟢 no avisó | Azar (media / 95 %) |",
         "|---|---:|---:|---:|---:|---:|---|"]
    pasa1 = []
    for bloque, ini, fin in BLOQUES:
        s = [m for m in movs if ini <= m["suelo"] <= fin]
        if not s:
            pasa1.append(False)
            continue
        pct = lambda k, v: sum(m[k] == v for m in s) / len(s)
        media, p95 = por_azar(azar, ini, fin)
        pasa1.append(pct("entrada", "a tiempo") > p95)
        L.append(f"| {bloque} | {len(s)} | {pct('aviso', 'a tiempo'):.0%} | {pct('entrada', 'a tiempo'):.0%} "
                 f"| {pct('entrada', 'tarde'):.0%} | {pct('entrada', 'no avisó'):.0%} | {media:.0%} / {p95:.0%} |")
    cap = [s["capturado"] for s in senales if s["capturado"] != ""]
    L += ["", "## 2. ¿La salida cae por la zona?", "",
          f"Entradas a tiempo con movimiento ya terminado: **{len(cap)}**", ""]
    if cap:
        for z, texto in (("en zona", "vende a 80 % o más del precio del techo"), ("muy pronto", "vende antes de la mitad"),
                         ("intermedia", "entre la mitad y la zona"), ("tarde", "pasado el techo y ya lejos")):
            L.append(f"- **{z}** ({texto}): {sum(s['zona'] == z for s in senales) / len(cap):.0%}")
        L.append(f"- Parte del movimiento capturada (mediana): **{st.median(cap):.0f} %**")
    falsas = [s for s in senales if not s["en_gran_mov"]]
    todas = [s["rend"] for s in senales]
    L += ["", "## 3. ¿Cuánto cuestan las falsas alarmas?", ""]
    if todas:
        L += [f"- Entradas 🟢: **{len(todas)}**, de ellas sin gran movimiento: **{len(falsas) / len(todas):.0%}**",
              f"- Rendimiento de las falsas (mediana): {st.median(s['rend'] for s in falsas):+.1f} %" if falsas else "- Sin falsas alarmas",
              f"- Todas las entradas: media {st.mean(todas):+.1f} %, mediana {st.median(todas):+.1f} %, en positivo {sum(r > 0 for r in todas) / len(todas):.0%}"]
    c1, c2, c3 = all(pasa1), bool(cap) and st.median(cap) >= 33, bool(todas) and st.mean(todas) > 0
    cazado, medio = resumen(movs, senales)
    c4 = cazado > control[0] or medio > control[1]
    marca = lambda ok: "✅" if ok else "❌"
    L += ["", "## 4. ¿Aportan algo los hitos?", "",
          "| | Caza a tiempo | Rendimiento medio 🟢 |", "|---|---:|---:|",
          f"| Hitos reales | {cazado:.0%} | {medio:+.1f} % |",
          f"| Hitos inventados (percentil 95) | {control[0]:.0%} | {control[1]:+.1f} % |"]
    L += ["", "## Veredicto", "", f"{marca(c1)} Avisa mejor que el azar · {marca(c2)} Captura el movimiento · {marca(c3)} Compensa las falsas alarmas · {marca(c4)} Los hitos aportan", "",
          f"**{'Cumple el propósito según este criterio.' if c1 and c2 and c3 and c4 else 'NO demuestra cumplir su propósito.'}**",
          "" if len(cap) >= 30 else f"\n⚠️ Solo {len(cap)} salidas medibles: muestra pequeña, no saques conclusiones firmes.",
          "", "## Límites", "",
          "- Los activos se eligieron sabiendo cómo les fue: los porcentajes salen optimistas.",
          "- No reconstruye tus notas de auditoría ni tus hitos manuales; usa acuerdos 8-K 1.01 como sustituto.",
          "- No prueba tokens on-chain. Sin comisiones ni impuestos."]
    return "\n".join(L) + "\n"


def escribir(ruta, filas):
    with ruta.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0]))
        w.writeheader()
        w.writerows(filas)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--corte", default=date.today().isoformat())
    p.add_argument("--salida", default="backtest")
    a = p.parse_args()
    u = universo(Path("datos/registro_clasificacion.json"))
    ciks = {x["ticker"]: x["cik_str"] for x in sec_json("https://www.sec.gov/files/company_tickers.json").values()}
    benches = {b: velas(b, a.corte) for b in set(BENCH.values())}
    movs, senales, azar, sin_datos, n, casos = [], [], [], [], 0, []
    for ticker, (vert, grupo) in sorted(u.items()):
        try:
            bars, fs = velas(ticker, a.corte), filings(ciks[ticker], a.corte)
            if len(bars) < 120:
                raise ValueError("historial corto")
        except Exception as e:
            print(f"[aviso] {ticker}: {e}")
            sin_datos.append(ticker)
            continue
        n += 1
        casos.append((ticker, grupo, bars, benches[BENCH[vert]], fs, {}))
        fm, fsn, az = evaluar(*casos[-1][:5], cache=casos[-1][5])
        movs, senales = movs + fm, senales + fsn
        azar.append(az)
        print(f"{ticker}: listo")
    if not movs or not senales:
        raise SystemExit("ERROR: sin movimientos o sin señales; no se sobrescribe nada.")
    out = Path(a.salida)
    out.mkdir(parents=True, exist_ok=True)
    escribir(out / "hitos_movimientos.csv", movs)
    escribir(out / "hitos_senales.csv", senales)
    texto = informe(movs, senales, azar, a.corte, sin_datos, n, placebo(casos))
    (out / "HITOS_BLIND.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
