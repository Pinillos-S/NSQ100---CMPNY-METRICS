#!/usr/bin/env python3
"""Seguimiento de compromisos condicionados (inyección de capital, acuerdos, asociaciones...).

  revisar : busca cláusulas nuevas en los filings, sigue los compromisos abiertos y avisa.
  anotar  : registra tu auditoría (condiciones, probabilidad, decisión). Es tu diario.
No dice cuándo comprar ni vender. El precio solo se anota como contexto.
"""
from __future__ import annotations

import argparse
import gzip
import html
import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta
from pathlib import Path

DATOS = Path("datos/compromisos.json")
AJUSTES = Path("datos/ajustes.json")
REGISTRO = Path("datos/registro_clasificacion.json")
INFORME = Path("informes/COMPROMISOS.md")
ABIERTOS = ("por_auditar", "activo")
UMBRALES = (1, 7, 14, 30)
DIAS_INICIALES, MAX_POR_TICKER = 365, 3
ITEMS_CLAUSULA = {"1.01", "7.01", "8.01", "2.03", "3.02"}

MESES = "January|February|March|April|May|June|July|August|September|October|November|December"
CONDICION = re.compile(r"subject to|upon (?:the )?(?:achievement|satisfaction|completion|receipt)|contingent (?:on|upon)|"
                       r"if .{0,80}?(?:achiev|meet|reach|obtain|complet)|milestone|tranche|second closing", re.I)
COMPROMISO = re.compile(r"will (?:invest|purchase|fund|pay|prepay|provide|acquire)|agreed to (?:invest|purchase|fund|provide)|"
                        r"investment|prepayment|offtake|purchase commitment|partnership|collaboration|supply agreement|lease agreement|"
                        r"award|warrant|tranche", re.I)
DINERO = re.compile(r"\$\s?\d[\d,.]*\s*(?:million|billion)", re.I)
FECHA = re.compile(rf"(?:on or before|no later than|not later than|prior to|before|by)\s+((?:{MESES})\s+\d{{1,2}},\s+20\d\d)", re.I)
RUIDO = re.compile(r"forward-looking|indemnif|representations and warranties|customary closing|risks and uncertainties|"
                   r"covenant|lock-?up|securities act|no assurance|emerging growth company|extended transition|changes in applicable laws|indicate by check mark|form 40-f|404\(a\)|family relationship", re.I)
AVANCE = re.compile(r"milestone|tranche|closing|achiev|satisf|on track|delay|extend|amend|waiv|terminat|approv|permit", re.I)


def _abrir(url, agente):
    req = urllib.request.Request(url, headers={"User-Agent": agente, "Accept-Encoding": "gzip"})
    time.sleep(0.15)
    with urllib.request.urlopen(req, timeout=30) as r:
        crudo = r.read(4_000_000)
    return gzip.decompress(crudo) if crudo[:2] == b"\x1f\x8b" else crudo


def sec(url):
    return _abrir(url, f"compromisos {os.environ['SEC_CONTACT']}")


def texto(url):
    t = sec(url).decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", " ", t)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).split())


def frases(t):
    return re.split(r"(?<=[.;])\s+(?=[A-Z(“\"])", t)


def clausulas(t):
    """[(fragmento, fecha límite o '')]: condición + compromiso + (importe o fecha)."""
    fs, out, i = frases(t), [], 0
    while i < len(fs):
        par = " ".join(fs[i:i + 2])
        fecha = FECHA.search(par)
        if len(par) < 1500 and CONDICION.search(par) and COMPROMISO.search(par) and (DINERO.search(par) or fecha) and not RUIDO.search(par):
            limite = ""
            if fecha:
                try:
                    limite = time.strftime("%Y-%m-%d", time.strptime(" ".join(fecha[1].split()), "%B %d, %Y"))
                except ValueError:
                    pass
            out.append((par, limite))
            i += 2
        else:
            i += 1
    return out


def filings(cik, desde):
    r = json.loads(sec(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json"))["filings"]["recent"]
    filas = zip(r["filingDate"], r["form"], r["items"], r["accessionNumber"], r["primaryDocument"])
    return sorted(x for x in filas if x[0] >= desde)


def documentos(cik, acc, principal):
    """Documento principal y anexos 10 / 99, que es donde suele estar la letra pequeña."""
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    nombres = [principal]
    try:
        indice = json.loads(sec(base + "index.json"))["directory"]["item"]
        nombres += [f["name"] for f in indice if re.search(r"ex-?(10|99).*\.html?$", f["name"], re.I)][:3]
    except Exception as e:
        print(f"[aviso] índice {acc}: {e}")
    return [base + n for n in dict.fromkeys(nombres) if n]


def precio(ticker):
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=5d&interval=1d"
        return float(json.loads(_abrir(url, "Mozilla/5.0"))["chart"]["result"][0]["meta"]["regularMarketPrice"])
    except Exception:
        return None


def cargar():
    d = json.loads(DATOS.read_text(encoding="utf-8")) if DATOS.exists() else {}
    for k, v in (("compromisos", []), ("vistos", []), ("avisados", [])):
        d.setdefault(k, v)
    return d


def aplicar_ajustes(d):
    """Correcciones tras auditar (datos/ajustes.json). Cada tanda se aplica una sola vez y no borra tu diario."""
    if not AJUSTES.exists():
        return
    hechos = d.setdefault("ajustes_aplicados", [])
    por = {c["id"]: c for c in d["compromisos"]}
    for tanda in json.loads(AJUSTES.read_text(encoding="utf-8")):
        if tanda["id"] in hechos:
            continue
        for x in tanda["cambios"]:
            c = por.get(x["compromiso"])
            if not c:
                print(f"[aviso] ajuste sin destino: {x['compromiso']}")
                continue
            c.update(x.get("set", {}))
            ya = {k["texto"] for k in c["condiciones"]}
            c["condiciones"] += [{"texto": s, "estado": "pendiente"} for s in x.get("condiciones", []) if s not in ya]
        hechos.append(tanda["id"])


def empresas(extra):
    """{ticker: cik} de lo que vigilas: registro (sin anclas ni descartadas) y tickers añadidos."""
    mapa = {x["ticker"]: x["cik_str"] for x in json.loads(sec("https://www.sec.gov/files/company_tickers.json")).values()}
    activos = json.loads(REGISTRO.read_text(encoding="utf-8"))["activos"] if REGISTRO.exists() else []
    tks = {a["ticker"].upper() for a in activos
           if a.get("carril") == "A" and a.get("nivel") not in ("ANCLA", "DESCARTADA", "ENFOQUE_EXCLUIDO")}
    tks |= set(extra.upper().split())
    # los tokens (carril C) no presentan en la SEC: su ticker puede ser de otra empresa (p. ej. SKY)
    for a in activos:
        if a.get("carril") == "C":
            mapa.pop(a["ticker"].upper(), None)
    return {t: mapa[t] for t in sorted(tks) if t in mapa}, mapa


def buscar_nuevas(d, emp, hoy):
    nuevas, vistos = [], set(d["vistos"])
    desde = (hoy - timedelta(days=DIAS_INICIALES)).isoformat()
    for tk, cik in emp.items():
        halladas = 0
        try:
            lista = filings(cik, desde)
        except Exception as e:
            print(f"[aviso] {tk}: {e}")
            continue
        for fecha, form, items, acc, doc in reversed(lista):
            if acc in vistos or form not in ("8-K", "6-K") or (form == "8-K" and not set(items.split(",")) & ITEMS_CLAUSULA):
                continue
            vistos.add(acc)
            for url in documentos(cik, acc, doc):
                if halladas >= MAX_POR_TICKER:
                    break
                try:
                    encontradas = clausulas(texto(url))
                except Exception as e:
                    print(f"[aviso] {url}: {e}")
                    vistos.discard(acc)          # se reintenta mañana
                    continue
                if encontradas:
                    frag, limite = encontradas[0]
                    if limite and limite < hoy.isoformat():
                        continue                 # plazo ya vencido
                    c = {"id": f"{tk}-{acc[-6:]}", "ticker": tk, "estado": "por_auditar", "contraparte": "",
                         "que": "", "fecha_limite": limite, "condiciones": [], "fuente": url, "fragmento": frag,
                         "registrado": fecha, "diario": []}
                    if all(x["id"] != c["id"] for x in d["compromisos"]):
                        d["compromisos"].append(c)
                        nuevas.append(c)
                        halladas += 1
                    break
    d["vistos"] = sorted(vistos)
    return nuevas


def seguir(d, mapa, hoy):
    """Filings posteriores de cada compromiso abierto, con las frases que hablan de avances."""
    novedades, cache = [], {}
    for c in d["compromisos"]:
        tk = c["ticker"]
        if c["estado"] not in ABIERTOS or tk not in mapa:
            continue
        desde = c.get("revisado") or (hoy - timedelta(days=30)).isoformat()
        try:
            if (tk, desde) not in cache:
                cache[(tk, desde)] = filings(mapa[tk], desde)
            hechos = c.setdefault("seguimiento", [])
            conocidos = {h["acc"] for h in hechos}
            for fecha, form, items, acc, doc in cache[(tk, desde)]:
                if acc in conocidos or acc[-6:] == c["id"][-6:] or form not in ("8-K", "6-K", "10-Q", "10-K", "424B5"):
                    continue
                url = documentos(mapa[tk], acc, doc)
                marcas = []
                if form == "424B5" or "3.02" in items:
                    marcas.append("emite acciones: ver a quién y a qué precio")
                if "1.02" in items:
                    marcas.append("rescisión de un acuerdo")
                citas = []
                for u in url[:2]:
                    citas += [s[:250] for s in frases(texto(u)) if AVANCE.search(s) and not RUIDO.search(s)][:2]
                h = {"acc": acc, "fecha": fecha, "tipo": f"{form} {items}".strip(), "marcas": marcas, "citas": citas[:3], "url": url[0]}
                hechos.append(h)
                novedades.append((c, h))
            c["revisado"] = hoy.isoformat()
        except Exception as e:
            print(f"[aviso] seguimiento {tk}: {e}")
    return novedades


def cuenta_atras(d, hoy):
    avisos = []
    for c in d["compromisos"]:
        if c["estado"] not in ABIERTOS or not c.get("fecha_limite"):
            continue
        dr = (date.fromisoformat(c["fecha_limite"]) - hoy).days
        if 0 <= dr <= UMBRALES[-1]:
            clave = f"{c['id']}@{next(u for u in UMBRALES if dr <= u)}"
            if clave not in d["avisados"]:
                d["avisados"].append(clave)
                avisos.append((c, dr))
    return avisos


def avance(c):
    n = len(c["condiciones"])
    if not n:
        return "sin desglosar"
    ok = sum(x["estado"] == "cumplida" for x in c["condiciones"])
    ko = sum(x["estado"] == "fallida" for x in c["condiciones"])
    return f"{ok}/{n} cumplidas" + (f", {ko} fallidas" if ko else "")


def escribir_informe(d, hoy):
    L = ["# Compromisos en seguimiento", "", f"Actualizado: {hoy.isoformat()}. No es una señal de compra ni de venta.", ""]
    orden = sorted((c for c in d["compromisos"] if c["estado"] in ABIERTOS), key=lambda c: (c["estado"], c.get("fecha_limite") or "9999"))
    for titulo, estado in (("En seguimiento (auditados)", "activo"), ("Por auditar", "por_auditar")):
        grupo = [c for c in orden if c["estado"] == estado]
        L += [f"## {titulo}: {len(grupo)}", ""]
        for c in grupo:
            plazo = c.get("fecha_limite")
            plazo = f"{plazo} ({(date.fromisoformat(plazo) - hoy).days} días)" if plazo else "sin fecha"
            L += [f"### {c['id']} · {c['ticker']}", "",
                  f"- **Plazo:** {plazo} · **Condiciones:** {avance(c)}"]
            if c.get("que") or c.get("contraparte"):
                L.append(f"- **Qué:** {c.get('que')} {'· con ' + c['contraparte'] if c.get('contraparte') else ''}")
            L += [f"- [{x['estado']}] {i}. {x['texto']} {x.get('prueba', '')}" for i, x in enumerate(c["condiciones"], 1)]
            if c["diario"]:
                u = c["diario"][-1]
                L.append(f"- **Tu último apunte** ({u['fecha']}): probabilidad {u.get('probabilidad') or 's/d'}, "
                         f"decisión {u.get('decision') or 's/d'}, precio {u.get('precio') or 's/d'}. {u.get('nota', '')}")
            if c.get("fragmento"):
                L.append(f"- **Cláusula:** {c['fragmento'][:600]}")
            if c.get("fuente"):
                L.append(f"- [Documento]({c['fuente']})")
            utiles = [{**h, "citas": [s for s in h["citas"] if not RUIDO.search(s)]} for h in c.get("seguimiento", [])]
            for h in [h for h in utiles if h["citas"] or h["marcas"]][-4:]:
                marca = f" ⚠️ {', '.join(h['marcas'])}" if h["marcas"] else ""
                L.append(f"- {h['fecha']} [{h['tipo']}]({h['url']}){marca}: {' / '.join(h['citas'])[:400]}")
            L.append("")
    INFORME.parent.mkdir(exist_ok=True)
    INFORME.write_text("\n".join(L) + "\n", encoding="utf-8")


def telegram(lineas):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (lineas and token and chat):
        return
    cuerpo = ("Compromisos\n\n" + "\n".join(lineas))[:3900]
    datos = urllib.parse.urlencode({"chat_id": chat, "text": cuerpo}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data=datos, timeout=30).close()


def anotar(d, a):
    c = next((x for x in d["compromisos"] if x["id"] == a.id), None)
    if not c:
        raise SystemExit(f"ERROR: no existe el compromiso {a.id!r}")
    if a.nueva_condicion:
        c["condiciones"].append({"texto": a.nueva_condicion, "estado": "pendiente"})
    if a.condicion:
        n, _, est = a.condicion.partition("=")
        if est not in ("pendiente", "cumplida", "fallida") or not n.isdigit() or not 0 < int(n) <= len(c["condiciones"]):
            raise SystemExit("ERROR: usa por ejemplo 1=cumplida")
        c["condiciones"][int(n) - 1].update(estado=est, prueba=a.nota)
    if a.estado:
        c["estado"] = a.estado
    if a.fecha_limite:
        date.fromisoformat(a.fecha_limite)
        c["fecha_limite"] = a.fecha_limite
    if a.probabilidad or a.decision or a.nota:
        c["diario"].append({"fecha": date.today().isoformat(), "probabilidad": a.probabilidad, "decision": a.decision,
                            "precio": precio(c["ticker"]), "nota": a.nota})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["revisar", "anotar"], nargs="?", default="revisar")
    for o in ("tickers", "id", "nueva-condicion", "condicion", "probabilidad", "decision", "fecha-limite", "nota"):
        ap.add_argument(f"--{o}", default="")
    ap.add_argument("--estado", default="", choices=["", "por_auditar", "activo", "cumplido", "fallido", "descartado"])
    a = ap.parse_args()
    d, hoy = cargar(), date.today()
    aplicar_ajustes(d)
    avisos = []
    if a.accion == "anotar":
        anotar(d, a)
    else:
        emp, mapa = empresas(a.tickers)
        novedades = seguir(d, mapa, hoy)
        nuevas = buscar_nuevas(d, emp, hoy)
        avisos = [f"NUEVA cláusula {c['id']}: {c['fragmento'][:200]}" for c in nuevas[:10]]
        if len(nuevas) > 10:
            avisos.append(f"...y {len(nuevas) - 10} más en COMPROMISOS.md")
        avisos += [f"{c['id']}: {h['tipo']} ({h['fecha']}) {', '.join(h['marcas'])}" for c, h in novedades
                   if c["estado"] == "activo" or h["marcas"]]
        avisos += [f"{c['id']}: quedan {dr} días ({c['fecha_limite']}), {avance(c)}" for c, dr in cuenta_atras(d, hoy)]
    DATOS.parent.mkdir(exist_ok=True)
    DATOS.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    escribir_informe(d, hoy)
    telegram(avisos)
    print(f"{len(d['compromisos'])} compromisos · {len(avisos)} avisos")


if __name__ == "__main__":
    main()
