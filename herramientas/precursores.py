#!/usr/bin/env python3
"""¿Los grandes movimientos dejan alguna pista pública ANTES de empezar?

Compara dos grupos con una caída similar desde máximos:
  casos     = suelos desde los que arrancó una subida >= 50 %
  controles = momentos con caída parecida de los que no arrancó ninguna
Cada dato usa solo lo presentado a la SEC hasta esa fecha (campo `filed`).
Los umbrales están fijados de antemano. No genera señales de compra ni de venta.

  descubrimiento : 2022-2023, prueba todas las pistas y guarda las candidatas.
  confirmacion   : 2024-2026, prueba SOLO esas candidatas.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
from datetime import date, timedelta
from pathlib import Path

from hitos_blind import filings, grandes_movimientos, sec_json, universo, velas

PERIODOS = {"descubrimiento": ("2022-01-01", "2023-12-31"), "confirmacion": ("2024-01-01", "2026-12-31")}
CANDIDATAS = Path("backtest/precursores_candidatas.json")
ING = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
       "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet"]
PISTAS = {
    "ing20": "Ingresos +20 % interanual o más",
    "acelera": "Ingresos acelerando (+5 puntos o más)",
    "margen": "Margen bruto mejora 2 puntos o más",
    "operativo": "Resultado operativo mejora interanual",
    "cartera": "Cartera de pedidos (RPO) +20 % o más",
    "cfo": "Flujo de caja operativo positivo",
    "sin_dilucion": "Dilución interanual del 5 % o menos",
    "acuerdo": "Acuerdo 8-K 1.01 (no financiación) en 90 días",
    "13d": "Posición 13D en 90 días",
    "sin_oferta": "Sin 424B5 ni 3.02 en 90 días",
}


def hechos(facts, etiquetas, unidad="USD", tax="us-gaap"):
    """Lista de (prioridad, start, end, filed, valor)."""
    out = []
    for p, tag in enumerate(etiquetas):
        for x in facts.get(tax, {}).get(tag, {}).get("units", {}).get(unidad, []):
            out.append((p, x.get("start"), x["end"], x["filed"], x["val"]))
    return out


def dias(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def vistos(filas, corte, trimestral=False, instante=False):
    """{end: valor} tal como se conocía en la fecha de corte."""
    mejor = {}
    for p, ini, fin, filed, val in filas:
        if filed > corte or (trimestral and not (ini and 75 <= dias(ini, fin) <= 105)) or (instante and ini):
            continue
        clave = (-p, filed)
        if fin not in mejor or clave > mejor[fin][0]:
            mejor[fin] = (clave, val)
    return {k: v[1] for k, v in mejor.items()}


def hace_un_ano(serie, fin):
    cerca = [e for e in serie if 345 <= dias(e, fin) <= 385]
    return serie[max(cerca)] if cerca else None


def ultimo(serie, corte, max_dias=200):
    if not serie or dias(max(serie), corte) > max_dias:
        return None
    return max(serie)


def rasgos(d, fs, corte):
    """Cada pista: True, False o None (sin dato)."""
    r = dict.fromkeys(PISTAS)
    ing = vistos(d["ing"], corte, trimestral=True)
    fin = ultimo(ing, corte)

    def crec(e):
        ant = hace_un_ano(ing, e)
        return (ing[e] / ant - 1) * 100 if ant and ant > 0 else None

    if fin and (g := crec(fin)) is not None:
        r["ing20"] = g >= 20
        previos = [e for e in ing if 60 <= dias(e, fin) <= 200]
        if previos and (g0 := crec(max(previos))) is not None:
            r["acelera"] = g - g0 >= 5
    bruto = vistos(d["bruto"], corte, trimestral=True)
    if not bruto:
        coste = vistos(d["coste"], corte, trimestral=True)
        bruto = {e: ing[e] - coste[e] for e in ing if e in coste}
    if fin and fin in bruto and ing[fin] > 0:
        a = [e for e in ing if 345 <= dias(e, fin) <= 385 and e in bruto and ing[e] > 0]
        if a:
            r["margen"] = (bruto[fin] / ing[fin] - bruto[max(a)] / ing[max(a)]) * 100 >= 2
    for clave, serie, regla in (
            ("operativo", vistos(d["op"], corte, trimestral=True), lambda v, a: v > a),
            ("cartera", vistos(d["rpo"], corte, instante=True), lambda v, a: a > 0 and v / a - 1 >= 0.20),
            ("sin_dilucion", vistos(d["acc"], corte), lambda v, a: v / a - 1 <= 0.05 if a > 0 and 1 / 3 < v / a < 3 else None)):
        e = ultimo(serie, corte)
        if e and (ant := hace_un_ano(serie, e)) is not None:
            r[clave] = regla(serie[e], ant)
    cfo = vistos(d["cfo"], corte)
    if e := ultimo(cfo, corte):
        r["cfo"] = cfo[e] > 0
    desde = (date.fromisoformat(corte) - timedelta(days=90)).isoformat()
    rec = [(form, items) for f, form, items in fs if desde <= f <= corte]
    r["acuerdo"] = any(form == "8-K" and "1.01" in i and not i & {"2.03", "3.02"} for form, i in rec)
    r["13d"] = any(form in ("SC 13D", "SCHEDULE 13D") for form, _ in rec)
    r["sin_oferta"] = not any(form == "424B5" or "3.02" in i for form, i in rec)
    return r


def cargar(cik):
    facts = sec_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json").get("facts", {})
    acc = hechos(facts, ["EntityCommonStockSharesOutstanding"], "shares", "dei") or \
        hechos(facts, ["WeightedAverageNumberOfSharesOutstandingBasic"], "shares")
    return {"ing": hechos(facts, ING), "bruto": hechos(facts, ["GrossProfit"]),
            "coste": hechos(facts, ["CostOfRevenue", "CostOfGoodsAndServicesSold"]),
            "op": hechos(facts, ["OperatingIncomeLoss"]), "rpo": hechos(facts, ["RevenueRemainingPerformanceObligation"]),
            "cfo": hechos(facts, ["NetCashProvidedByUsedInOperatingActivities"]), "acc": acc}


def momentos(ticker, bars, ini, fin):
    """(casos, controles) como listas de (ticker, fecha, caída desde máximos de 252 sesiones)."""
    c = [b["close"] for b in bars]
    movs = grandes_movimientos(c)
    caida = lambda i: (c[i] / max(c[max(0, i - 251):i + 1]) - 1) * 100
    dentro = lambda i: ini <= bars[i]["date"] <= fin and i >= 60
    casos = [(ticker, bars[a]["date"], caida(a)) for a, _, _ in movs if dentro(a)]
    zona = {i for a, b, _ in movs for i in range(max(0, a - 60), a + (b - a) // 3 + 1)}
    # los últimos 250 días no sirven de control: aún no se sabe si arrancará algo
    controles = [(ticker, bars[i]["date"], caida(i)) for i in range(60, len(c) - 250, 5) if dentro(i) and i not in zona]
    return casos, controles


def emparejar(casos, controles, k=5, margen=10, semilla=7):
    rnd, pares = random.Random(semilla), []
    for caso in casos:
        parecidos = [x for x in controles if abs(x[2] - caso[2]) <= margen]
        if parecidos:
            pares.append((caso, rnd.sample(parecidos, min(k, len(parecidos)))))
    return pares


def comparar(pares, r, pista, reps=2000, semilla=11):
    """(cobertura, % en casos, % en controles, IC90 de la diferencia) remuestreando empresas."""
    por = {}
    for caso, ctrls in pares:
        v = r[caso[:2]][pista]
        cs = [r[x[:2]][pista] for x in ctrls if r[x[:2]][pista] is not None]
        if v is not None and cs:
            por.setdefault(caso[0], []).append((float(v), st.mean(cs)))
    filas = [f for v in por.values() for f in v]
    if len(por) < 5:
        return None
    rnd, claves, difs = random.Random(semilla), sorted(por), []
    for _ in range(reps):
        m = [f for t in rnd.choices(claves, k=len(claves)) for f in por[t]]
        difs.append(st.mean(a - b for a, b in m) * 100)
    difs.sort()
    return (len(filas) / len(pares), st.mean(a for a, _ in filas) * 100, st.mean(b for _, b in filas) * 100,
            (difs[int(reps * 0.05)], difs[int(reps * 0.95)]))


def informe(fase, pares, r, pistas, n_casos, n_emp, sin_datos):
    L = [f"# Pistas antes de los grandes movimientos · {fase}", "",
         f"Periodo {PERIODOS[fase][0][:4]}-{PERIODOS[fase][1][:4]} · Empresas: {n_emp} · Suelos: {n_casos} "
         f"(con control parecido: {len(pares)}) · Sin datos: {', '.join(sin_datos) or 'ninguna'}", "",
         "**Criterio fijado antes de mirar:** una pista vale si hay dato en el 60 % de los suelos o más, "
         "aparece 10 puntos o más por encima que en los controles y el intervalo del 90 % no incluye el cero.", "",
         "| Pista | Con dato | Antes de subir | En controles | Diferencia (IC 90 %) | ¿Vale? |",
         "|---|---:|---:|---:|---|:---:|"]
    buenas = []
    for p in pistas:
        c = comparar(pares, r, p)
        if not c:
            L.append(f"| {PISTAS[p]} | s/d | | | muestra insuficiente | ❌ |")
            continue
        cob, a, b, (lo, hi) = c
        ok = cob >= 0.60 and a - b >= 10 and lo > 0
        if ok:
            buenas.append(p)
        L.append(f"| {PISTAS[p]} | {cob:.0%} | {a:.0f}% | {b:.0f}% | {a - b:+.0f} ({lo:+.0f} a {hi:+.0f}) | {'✅' if ok else '❌'} |")
    L += ["", f"**Pistas que pasan: {len(buenas)} de {len(pistas)}.**", ""]
    if fase == "descubrimiento":
        L.append("Con 10 pistas puede pasar alguna por pura suerte. No valen nada hasta repetirse en `confirmacion`.")
    L += ["", "## Límites", "",
          "- Empresas elegidas sabiendo cómo les fue. Emisores extranjeros apenas tienen datos.",
          "- El suelo se marca a posteriori: esto busca pistas, no dice que se pueda acertar el día.",
          "- Una pista frecuente antes de subir no garantiza que subir sea lo habitual cuando aparece."]
    return "\n".join(L) + "\n", buenas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fase", choices=list(PERIODOS), default="descubrimiento")
    ap.add_argument("--extra", default="", help="tickers adicionales separados por espacios")
    a = ap.parse_args()
    pistas = list(PISTAS)
    if a.fase == "confirmacion":
        if not CANDIDATAS.exists():
            raise SystemExit("ERROR: ejecuta antes la fase descubrimiento.")
        pistas = json.loads(CANDIDATAS.read_text(encoding="utf-8"))
        if not pistas:
            raise SystemExit("Ninguna pista pasó en descubrimiento: no hay nada que confirmar.")
    ciks = {x["ticker"]: x["cik_str"] for x in sec_json("https://www.sec.gov/files/company_tickers.json").values()}
    tickers = sorted(set(universo(Path("datos/registro_clasificacion.json"))) | set(a.extra.upper().split()))
    ini, fin = PERIODOS[a.fase]
    casos, controles, datos, sin_datos = [], [], {}, []
    for t in tickers:
        try:
            bars = velas(t, date.today().isoformat())
            if len(bars) < 120:
                raise ValueError("historial corto")
            datos[t] = (cargar(ciks[t]), filings(ciks[t], fin))
        except Exception as e:
            print(f"[aviso] {t}: {e}")
            sin_datos.append(t)
            continue
        ca, co = momentos(t, bars, ini, fin)
        casos, controles = casos + ca, controles + co
        print(f"{t}: {len(ca)} suelos")
    pares = emparejar(casos, controles)
    if len(pares) < 20:
        raise SystemExit(f"ERROR: solo {len(pares)} suelos comparables; no se sobrescribe nada.")
    usados = {x[:2] for caso, cs in pares for x in (caso, *cs)}
    r = {(t, f): rasgos(datos[t][0], datos[t][1], f) for t, f in usados}
    texto, buenas = informe(a.fase, pares, r, pistas, len(casos), len(datos), sin_datos)
    CANDIDATAS.parent.mkdir(parents=True, exist_ok=True)
    if a.fase == "descubrimiento":
        CANDIDATAS.write_text(json.dumps(buenas), encoding="utf-8")
    Path(f"backtest/PRECURSORES_{a.fase}.md").write_text(texto, encoding="utf-8")
    print(texto)


if __name__ == "__main__":
    main()
