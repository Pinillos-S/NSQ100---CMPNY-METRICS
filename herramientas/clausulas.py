#!/usr/bin/env python3
"""Cláusulas condicionadas con fecha límite: ¿qué pasó si, 2 semanas antes, parecía que se cumplían?

  buscar : encuentra cláusulas 2022-2025 y arma un expediente CIEGO (sin precios, sin
           nombre de la empresa y sin nada posterior a 14 días antes de la fecha límite).
  medir  : con tus veredictos (veredictos.csv), mide qué hizo la acción.
No genera señales: comprueba si la idea ha funcionado.
"""
from __future__ import annotations

import argparse
import bisect
import csv
import html
import json
import os
import random
import re
import statistics as st
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from hitos_blind import sec_json, velas

SALIDA = Path("backtest/clausulas")
ANTELACION, DESPUES = 14, 5          # entrar 14 días antes del límite; salir 5 sesiones después
CONSULTAS = ['"second tranche" "upon the achievement"', '"milestone closing"', '"second closing" "milestone"',
             '"additional investment" "milestones"', '"will purchase an additional" "milestone"',
             '"prepayment" "upon the achievement"', '"milestone payment" "on or before"']
MESES = "January|February|March|April|May|June|July|August|September|October|November|December"
LIMITE = re.compile(rf"(?:on or before|no later than|not later than|prior to|before|by)\s+((?:{MESES})\s+\d{{1,2}},\s+20\d\d)", re.I)
DINERO = re.compile(r"\$\s?\d[\d,.]*\s*(?:million|billion)?", re.I)
CONDICION = re.compile(r"milestone|tranche|upon (?:the )?(?:achievement|satisfaction)|subject to (?:the )?(?:achievement|satisfaction)", re.I)
APORTE = re.compile(r"invest|purchase|fund|tranche|second closing|milestone payment|prepayment", re.I)
RUIDO = re.compile(r"outside date|terminat|matur|repay|repaid|indebtedness|covenant|lock-?up|exercise price|interest rate", re.I)
SEGUIMIENTO = re.compile(r"milestone|tranche|second closing|achiev|on track|delay|extend|amend|waive", re.I)


def texto_de(url):
    req = urllib.request.Request(url, headers={"User-Agent": f"clausulas {os.environ['SEC_CONTACT']}"})
    time.sleep(0.15)
    with urllib.request.urlopen(req, timeout=30) as r:
        crudo = r.read(4_000_000).decode("utf-8", errors="replace")
    crudo = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", " ", crudo)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", crudo)).split())


def frases(texto):
    return re.split(r"(?<=[.;])\s+(?=[A-Z(“\"])", texto)


def buscar_clausula(texto, presentado, hoy):
    """(fragmento, fecha límite) o None. Exige dinero, condición y fecha en dos frases seguidas."""
    fs = frases(texto)
    for i in range(len(fs)):
        par = " ".join(fs[i:i + 2])
        m = LIMITE.search(par)
        if not (m and DINERO.search(par) and CONDICION.search(par) and APORTE.search(par)) or RUIDO.search(par) or len(par) > 2500:
            continue
        limite = datetime.strptime(" ".join(m[1].split()), "%B %d, %Y").date()
        if date.fromisoformat(presentado) + timedelta(45) <= limite <= hoy - timedelta(30):
            return " ".join(fs[max(0, i - 1):i + 3])[:1800], limite.isoformat()
    return None


def anonimo(texto, nombre, ticker):
    genericas = {"inc", "corp", "ltd", "the", "holdings", "company", "group", "technologies", "energy", "of", "and"}
    for palabra in [w for w in re.findall(r"[A-Za-z]{3,}", nombre) if w.lower() not in genericas] + [ticker]:
        texto = re.sub(rf"\b{re.escape(palabra)}\b", "[EMPRESA]", texto, flags=re.I)
    return texto


def presentaciones(cik):
    raiz = sec_json(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json")["filings"]
    bloques = [raiz["recent"]] + [sec_json("https://data.sec.gov/submissions/" + f["name"])
                                  for f in raiz.get("files", []) if f.get("filingTo", "9999") >= "2022"]
    return sorted((x for b in bloques for x in zip(b["filingDate"], b["form"], b["items"], b["accessionNumber"])), key=lambda x: x[0])


def seguimiento(cik, desde, hasta):
    """Lo que se sabía entre la firma y 14 días antes del límite."""
    todo = [x for x in presentaciones(cik) if desde < x[0] <= hasta]
    ventas = sum(x[1] == "424B5" or "3.02" in x[2] for x in todo)
    lineas = [f"Emisiones o ventas de acciones en el tramo (424B5 / 3.02): {ventas}"]
    for fecha, form, items, acc in [x for x in todo if x[1] == "8-K"][-6:]:
        base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
        hallado = []
        try:
            docs = [f["name"] for f in sec_json(base + "index.json")["directory"]["item"]
                    if re.search(r"(ex-?99|ex-?10).*\.html?$", f["name"], re.I)]
            for d in docs[:2]:
                t = texto_de(base + d)
                hallado += [s[:300] for s in frases(t) if SEGUIMIENTO.search(s)][:3] or [t[:250]]
        except Exception as e:
            hallado = [f"(no se pudo leer: {e})"]
        lineas.append(f"- {fecha} · items {items}: " + " / ".join(hallado[:4]))
    return "\n".join(lineas)


def candidatos(semilla=7):
    vistos = []
    for q in CONSULTAS:
        for anio in (2022, 2023, 2024, 2025):
            for desde in (0, 100):
                url = ("https://efts.sec.gov/LATEST/search-index?q=" + urllib.parse.quote(q) +
                       f"&forms=8-K&dateRange=custom&startdt={anio}-01-01&enddt={anio}-12-31&from={desde}")
                try:
                    hits = sec_json(url)["hits"]["hits"]
                except Exception as e:
                    print(f"[aviso] búsqueda {anio}: {e}")
                    break
                vistos += [(h["_id"], h["_source"]["ciks"][0], h["_source"]["file_date"]) for h in hits]
                if len(hits) < 100:
                    break
    unicos = sorted(set(vistos))
    random.Random(semilla).shuffle(unicos)
    return unicos


def buscar(maximo):
    if (SALIDA / "veredictos.csv").exists() and any(f["veredicto"] for f in csv.DictReader((SALIDA / "veredictos.csv").open(encoding="utf-8"))):
        raise SystemExit("ERROR: ya hay veredictos rellenados; no se sobrescriben.")
    empresas = {x["cik_str"]: x for x in sec_json("https://www.sec.gov/files/company_tickers.json").values()}
    casos, expediente, usados = [], [], {}
    for ident, cik, presentado in candidatos():
        if len(casos) >= maximo:
            break
        emp = empresas.get(int(cik))
        if not emp or usados.get(cik, 0) >= 2:
            continue
        acc, doc = ident.split(":", 1)
        url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"
        try:
            hallado = buscar_clausula(texto_de(url), presentado, date.today())
            if not hallado or any(c["cik"] == cik and c["limite"] == hallado[1] for c in casos):
                continue
            fragmento, limite = hallado
            prev = [b for b in velas(emp["ticker"], date.today().isoformat()) if b["date"] < presentado][-60:]
            if len(prev) < 40 or prev[-1]["close"] < 1 or st.median(b["close"] * b["volume"] for b in prev) < 5e5:
                continue
            corte = (date.fromisoformat(limite) - timedelta(ANTELACION)).isoformat()
            despues = seguimiento(cik, presentado, corte)
        except Exception as e:
            print(f"[aviso] {ident}: {e}")
            continue
        n = f"C{len(casos) + 1:03d}"
        usados[cik] = usados.get(cik, 0) + 1
        casos.append({"id": n, "ticker": emp["ticker"], "cik": cik, "presentado": presentado, "limite": limite, "url": url})
        expediente.append(anonimo(f"## {n}\nFirmado: {presentado} · Fecha límite: {limite} · Información hasta: {corte}\n\n"
                                  f"**Cláusula:** {fragmento}\n\n**Después:**\n{despues}\n", emp["title"], emp["ticker"]))
        print(f"{n}: listo")
    if not casos:
        raise SystemExit("ERROR: ninguna cláusula encontrada; no se sobrescribe nada.")
    SALIDA.mkdir(parents=True, exist_ok=True)
    cabecera = (f"# Auditoría ciega · {len(casos)} casos\n\nPara cada caso, veredicto: `si` (parece que se cumplirá), `no`, `duda`, "
                "`cumplida` (ya cumplida antes del corte) o `no_es_clausula`.\n\n")
    (SALIDA / "AUDITORIA_CIEGA.md").write_text(cabecera + "\n".join(expediente), encoding="utf-8")
    (SALIDA / "casos.json").write_text(json.dumps(casos, indent=1), encoding="utf-8")
    (SALIDA / "veredictos.csv").write_text("id,veredicto\n" + "".join(f"{c['id']},\n" for c in casos), encoding="utf-8")


def tramo(bars, bench, fb, i, fin):
    """(rendimiento %, exceso sobre el índice) comprando en apertura i y vendiendo al cierre fin."""
    a, b = bisect.bisect_left(fb, bars[i]["date"]), bisect.bisect_right(fb, bars[fin]["date"]) - 1
    r = (bars[fin]["close"] / bars[i]["open"] - 1) * 100
    return r, r - (bench[b]["close"] / bench[a]["open"] - 1) * 100


def medir(reps=1000):
    casos = {c["id"]: c for c in json.loads((SALIDA / "casos.json").read_text(encoding="utf-8"))}
    ver = {f["id"]: f["veredicto"].strip().lower() for f in csv.DictReader((SALIDA / "veredictos.csv").open(encoding="utf-8"))}
    if not any(ver.values()):
        raise SystemExit("ERROR: rellena antes backtest/clausulas/veredictos.csv")
    hoy = date.today().isoformat()
    bench = velas("IWM", hoy)
    fb, grupos, filas = [b["date"] for b in bench], {}, []
    for n, v in ver.items():
        c = casos.get(n)
        if not c or v in ("", "no_es_clausula"):
            continue
        bars = velas(c["ticker"], hoy)
        f = [b["date"] for b in bars]
        lim = date.fromisoformat(c["limite"])
        i = bisect.bisect_left(f, (lim - timedelta(ANTELACION)).isoformat())
        fin = bisect.bisect_left(f, lim.isoformat()) + DESPUES
        if i >= len(bars) or fin >= len(bars):
            continue
        r, ex = tramo(bars, bench, fb, i, fin)
        grupos.setdefault(v, []).append((r, ex, (bars, fin - i)))
        filas.append(f"| {n} | {c['ticker']} | {v} | {c['limite']} | {r:+.1f} % | {ex:+.1f} |")
    L = [f"# Resultado de las cláusulas · {hoy}", "",
         "**Criterio fijado antes de mirar:** con 20 casos `si` o más, su exceso medio debe ser positivo, "
         "superar al 95 % de fechas al azar y ser mayor que el de los casos `no`.", "",
         "| Veredicto | Casos | Media | Mediana | ≥ +15 % | ≤ -15 % | Exceso medio | Azar 95 % |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    res = {}
    for v, g in sorted(grupos.items()):
        rnd, medias = random.Random(7), []
        for _ in range(reps):
            xs = []
            for _r, _e, (bars, dur) in g:
                i = rnd.randrange(0, len(bars) - dur)
                if bars[i]["date"] >= bench[0]["date"] and bars[i + dur]["date"] <= fb[-1]:
                    xs.append(tramo(bars, bench, fb, i, i + dur)[1])
            medias.append(st.mean(xs) if xs else 0)
        rs, media_ex, p95 = [x[0] for x in g], st.mean(x[1] for x in g), sorted(medias)[int(reps * 0.95)]
        res[v] = (len(g), media_ex, p95)
        L.append(f"| {v} | {len(g)} | {st.mean(rs):+.1f} % | {st.median(rs):+.1f} % | {sum(x >= 15 for x in rs) / len(rs):.0%} "
                 f"| {sum(x <= -15 for x in rs) / len(rs):.0%} | {media_ex:+.1f} | {p95:+.1f} |")
    si, no = res.get("si"), res.get("no")
    if not si or si[0] < 20 or not no:
        veredicto = "NO CONCLUYENTE: faltan casos (20 `si` y algún `no`)."
    elif si[1] > 0 and si[1] > si[2] and si[1] > no[1]:
        veredicto = "Cumple el criterio."
    else:
        veredicto = "NO cumple el criterio."
    L += ["", f"## {veredicto}", "", "| Caso | Ticker | Veredicto | Límite | Rend. | Exceso |", "|---|---|---|---|---:|---:|", *filas]
    (SALIDA / "RESULTADO.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(veredicto)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fase", choices=["buscar", "medir"], default="buscar")
    ap.add_argument("--casos", type=int, default=60)
    a = ap.parse_args()
    buscar(a.casos) if a.fase == "buscar" else medir()


if __name__ == "__main__":
    main()
