#!/usr/bin/env python3
"""Subidas >= 15 % en 1-5 sesiones: ¿qué documento SEC había en el arranque?

Dos preguntas, siempre comparadas con días cualesquiera:
  1. ¿El documento aparece en los arranques más que en un día normal?
  2. Cuando aparece el documento, ¿cuántas veces viene después +15 % (y cuántas -15 %)?
Muestra: empresas al azar entre las 3.000 primeras de la SEC, con liquidez mínima.
"""
from __future__ import annotations

import argparse
import bisect
import random
import statistics as st
from datetime import date
from pathlib import Path

from hitos_blind import filings, sec_json, velas

DESDE, UMBRAL, VENTANA, PAUSA = "2024-01-01", 0.15, 5, 20
CATEGORIAS = {
    "Resultados (8-K 2.02)": lambda f, i: f == "8-K" and "2.02" in i,
    "Acuerdo sin financiación (1.01)": lambda f, i: f == "8-K" and "1.01" in i and not i & {"2.03", "3.02"},
    "Financiación / emisión (424B5, 2.03, 3.02)": lambda f, i: f == "424B5" or (f == "8-K" and bool(i & {"2.03", "3.02"})),
    "Compra o venta de activos (2.01)": lambda f, i: f == "8-K" and "2.01" in i,
    "Otro anuncio (7.01 / 8.01)": lambda f, i: f == "8-K" and bool(i & {"7.01", "8.01"}),
    "13D": lambda f, i: f in ("SC 13D", "SCHEDULE 13D"),
    "Form 4 (compra o venta)": lambda f, i: f == "4",
}
NADA = "Ninguno de los anteriores"


def impulsos(c):
    """Índices (día del mayor salto) de subidas >= UMBRAL en 1..VENTANA sesiones."""
    out, ultimo = [], -PAUSA - 1
    for i in range(VENTANA, len(c)):
        if i - ultimo < PAUSA:
            continue
        k = max(range(1, VENTANA + 1), key=lambda k: c[i] / c[i - k])
        if c[i] / c[i - k] - 1 >= UMBRAL:
            out.append(max(range(i - k + 1, i + 1), key=lambda j: c[j] / c[j - 1]))
            ultimo = i
    return out


def etiquetas(por_dia, fechas, j):
    """Categorías presentadas entre la sesión anterior y la sesión j."""
    desde, hasta = fechas[j - 1], fechas[j]
    a, b = bisect.bisect_left(por_dia[0], desde), bisect.bisect_right(por_dia[0], hasta)
    hay = {n for n, regla in CATEGORIAS.items() if any(regla(f, i) for _, f, i in por_dia[1][a:b])}
    return hay or {NADA}


def estudiar(bars, fs, rnd):
    """(etiquetas en arranques, etiquetas en días al azar, qué pasó después de cada tipo)."""
    fechas, c = [b["date"] for b in bars], [b["close"] for b in bars]
    idx = ([f for f, _, _ in fs], fs)
    ini = max(VENTANA, bisect.bisect_left(fechas, DESDE))
    subidas = [j for j in impulsos(c) if j >= ini]
    normales = [j for j in range(ini, len(c)) if all(abs(j - s) > VENTANA for s in subidas)]
    en_subida = [etiquetas(idx, fechas, j) for j in subidas]
    azar = [etiquetas(idx, fechas, j) for j in rnd.sample(normales, min(len(normales), 20 * len(subidas)))]
    despues, ult = [], {}
    for j in range(ini, len(c) - VENTANA - 1):
        ent = bars[j + 1]["open"]          # apertura siguiente al documento
        tramo = c[j + 1:j + 1 + VENTANA]
        arriba, abajo = max(tramo) / ent - 1 >= UMBRAL, min(tramo) / ent - 1 <= -UMBRAL
        despues.append(("Cualquier día", arriba, abajo))
        for n in etiquetas(idx, fechas, j) - {NADA}:
            if j - ult.get(n, -PAUSA) >= VENTANA:      # no contar el mismo anuncio dos veces
                despues.append((n, arriba, abajo))
                ult[n] = j
    return en_subida, azar, despues


def informe(n_emp, subidas, azar, despues):
    L = [f"# Subidas de {UMBRAL:.0%} o más · {DESDE} a {date.today().isoformat()}", "",
         f"Empresas: **{n_emp}** (al azar) · Arranques: **{len(subidas)}**", "",
         "## 1. ¿Qué había en el arranque?", "",
         "| Documento | En arranques | En días cualesquiera | Veces más |", "|---|---:|---:|---:|"]
    for n in [*CATEGORIAS, NADA]:
        a = st.mean(n in s for s in subidas) if subidas else 0
        b = st.mean(n in s for s in azar) if azar else 0
        L.append(f"| {n} | {a:.0%} | {b:.0%} | {f'{a / b:.1f}×' if b else 's/d'} |")
    L += ["", "## 2. Si compras al día siguiente del documento, ¿qué pasa en 5 sesiones?", "",
          "| Documento | Casos | Llega a +15 % | Cae a -15 % |", "|---|---:|---:|---:|"]
    for n in ["Cualquier día", *CATEGORIAS]:
        xs = [d for d in despues if d[0] == n]
        if xs:
            L.append(f"| {n} | {len(xs)} | {st.mean(x[1] for x in xs):.1%} | {st.mean(x[2] for x in xs):.1%} |")
    L += ["", "## Cómo leerlo", "",
          "- Un documento solo explica algo si sale claramente más que en días cualesquiera.",
          "- La tabla 2 es la que importa para operar. Mide cierres tras el documento, sin comisiones.",
          "- Muestra de empresas que cotizan hoy: faltan las excluidas, así que las caídas salen infravaloradas.",
          "- Coincidir en fecha no demuestra causa. No se lee el texto de cada documento."]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--empresas", type=int, default=250)
    n = ap.parse_args().empresas
    lista = list(sec_json("https://www.sec.gov/files/company_tickers.json").values())[:3000]
    unicos = list({x["cik_str"]: x for x in reversed(lista) if "-" not in x["ticker"]}.values())
    rnd = random.Random(7)
    rnd.shuffle(unicos)
    hechas, subidas, azar, despues = 0, [], [], []
    for x in unicos:
        if hechas >= n:
            break
        try:
            bars = velas(x["ticker"], date.today().isoformat())
            rec = [b for b in bars if b["date"] >= DESDE]
            if len(rec) < 200 or st.median(b["close"] for b in rec) < 3 or st.median(b["close"] * b["volume"] for b in rec) < 5e6:
                continue
            fs = filings(x["cik_str"], date.today().isoformat())
            if not any(f == "8-K" and d >= DESDE for d, f, _ in fs):
                continue                    # emisores extranjeros: sin 8-K no se pueden clasificar
        except Exception as e:
            print(f"[aviso] {x['ticker']}: {e}")
            continue
        a, b, c = estudiar(bars, fs, rnd)
        subidas, azar, despues, hechas = subidas + a, azar + b, despues + c, hechas + 1
        print(f"{hechas}/{n} {x['ticker']}: {len(a)}")
    if len(subidas) < 50:
        raise SystemExit("ERROR: muestra insuficiente; no se sobrescribe nada.")
    texto = informe(hechas, subidas, azar, despues)
    Path("backtest").mkdir(exist_ok=True)
    Path("backtest/ESTUDIO_CAUSAS_15.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
