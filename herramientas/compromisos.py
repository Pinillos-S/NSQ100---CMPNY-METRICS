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
FECHA = re.compile(
    rf"(?:on or before|no later than|not later than|prior to|before|by|"
    rf"(?:payable|due|prepayment|payment|closing(?!\s+prices?\b)|redemption|scheduled)[^.;]{{0,120}}?\bon|"
    rf"expected to (?:close|occur|make|pay|redeem)[^.;]{{0,80}}?\bon|"
    rf"scheduled for)\s+((?:{MESES})\s+\d{{1,2}},\s+20\d\d)",
    re.I,
)
RUIDO = re.compile(
    r"forward-looking|safe harbor|private securities litigation reform act|"
    r"could cause actual results|changes in applicable laws|risk factors|"
    r"indemnif|representations and warranties|customary closing|risks and uncertainties|"
    r"covenant|lock-?up|securities act|no assurance|emerging growth company|extended transition|"
    r"family relationship|item\s*404\(a\)|indicate by check mark|form\s*20-f|form\s*40-f|regulation\s*s-t",
    re.I,
)
BOILERPLATE_CITA = re.compile(
    r"^item\s+\d+\.\d{2}\s+[a-z0-9 ,/&()-]+;?$"
    r"|^section\s+\d+\.?$"
    r"|\b[A-Z]\s+[A-Z]{2,}(?:\s+[A-Z]+)*\s+\d+\s*\([a-z]\)"
    r"|rule\s*101\(b\)\(\d+\)"
    r"|^\(\d+\)\s*changes in applicable laws",
    re.I,
)
TOC_MAYUS = re.compile(r"\b[A-Z]\s+[A-Z]{2,}(?:\s+[A-Z]+)*\s+\d+\s*\([a-z]\)")
AVANCE = re.compile(r"milestone|tranche|closing|achiev|satisf|on track|delay|extend|amend|waiv|terminat|approv|permit", re.I)

ATM_CONV = re.compile(
    r"at[- ]the[- ]market|\batm\s+(?:offering|program|facility|sales)|"
    r"equity distribution agreement|sales agreement.{0,60}at[- ]the[- ]market|"
    r"convertible (?:senior )?notes?",
    re.I,
)
ESTRATEGICA = re.compile(r"private placement|pre[- ]funded warrant|securities purchase agreement", re.I)
PRIMA_ESTRAT = re.compile(r"premium|strategic|vwap", re.I)


def _abrir(url, agente):
    req = urllib.request.Request(url, headers={"User-Agent": agente, "Accept-Encoding": "gzip"})
    time.sleep(0.15)
    with urllib.request.urlopen(req, timeout=30) as r:
        crudo = r.read(16_000_001)
        if len(crudo) > 16_000_000:
            raise ValueError("Descarga demasiado grande para verificarla completa")
    return gzip.decompress(crudo) if crudo[:2] == b"\x1f\x8b" else crudo


def sec(url):
    return _abrir(url, f"compromisos {os.environ['SEC_CONTACT']}")


def texto(url):
    t = sec(url).decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<(script|style|ix:header).*?</\1>", " ", t)
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).split())


def frases(t):
    return re.split(r"(?<=[.;])\s+(?=[A-Z(“\"])", t)


def _items_str(items):
    if isinstance(items, list):
        return ",".join(str(x).strip() for x in items if str(x).strip())
    return str(items or "").strip()


def _recortar(s, limite=260):
    s = " ".join(s.split())
    if len(s) <= limite:
        return s
    corte = s[:limite].rsplit(" ", 1)[0]
    return (corte if len(corte) > limite // 2 else s[:limite]).rstrip(" ,;:-") + "…"


def limpiar_citas(citas):
    """Filtra restos boilerplate, encabezados vacíos e índices rotos."""
    out = []
    for raw in citas or []:
        if not isinstance(raw, str):
            continue
        s = " ".join(raw.split())
        if len(s) < 35:
            continue
        if RUIDO.search(s) or BOILERPLATE_CITA.search(s) or TOC_MAYUS.search(s):
            continue
        out.append(s)
    return out


def clasificar_emision(items_s, form, texto_completo):
    """Diferencia ATM/convertible de una colocación privada estratégica."""
    items_set = {x.strip() for x in items_s.split(",") if x.strip()}
    marcas = []
    if form == "424B5" or "3.02" in items_set:
        if ATM_CONV.search(texto_completo):
            marcas.append("dilución / ATM o convertible")
        elif ESTRATEGICA.search(texto_completo) and PRIMA_ESTRAT.search(texto_completo):
            marcas.append("colocación privada estratégica (comprobar prima y S-3)")
        else:
            marcas.append("posible dilución")
    if "1.02" in items_set:
        marcas.append("rescisión de un acuerdo")
    return marcas


PRORROGA = re.compile(
    r"\bextend(?:s|ed|ing)?\b.{0,80}?\bmaturity date\b.{0,180}?\bto\s+"
    rf"(?:{MESES})\s+\d{{1,2}},\s+20\d\d", re.I)


def citas_avance(textos):
    """Prioriza la nueva fecha sobre el preámbulo, incluso si figura en un anexo."""
    plazos, otras = [], []
    for t in textos:
        candidatas = limpiar_citas([s for s in frases(t) if AVANCE.search(s)])
        normales = []
        for frase in candidatas:
            cambio = PRORROGA.search(frase)
            if cambio:
                inicio = max(0, cambio.end() - 230)
                plazos.append(_recortar(frase[inicio:], 260))
            else:
                normales.append(_recortar(frase, 260))
        otras.extend(normales[:2])
    return list(dict.fromkeys(plazos + otras))[:3]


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


def documentos(cik, acc, principal, estricto=False):
    """Documento principal y anexos 10 / 99; en modo estricto no oculta fallos del índice."""
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    if estricto and not principal:
        raise ValueError("Falta el documento principal")
    nombres = [principal]
    try:
        indice = json.loads(sec(base + "index.json"))["directory"]["item"]
        nombres += [f["name"] for f in indice if re.search(r"ex[-_]?(10|99).*\.html?$", f["name"], re.I)]
    except Exception as e:
        print(f"[aviso] índice {acc}: {e}")
        if estricto:
            raise RuntimeError(f"No se pudo recuperar el índice de anexos SEC para {acc}") from e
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
        elif a.get("carril") == "A":
            ticker = a["ticker"].upper()
            cik = str(a.get("cik_o_slug") or "").strip()
            if ticker in ("AZAD", "PEPTIDREAM"):
                mapa.pop(ticker, None)
            elif cik.isdigit() and int(cik) > 0 and ticker in mapa and int(mapa[ticker]) != int(cik):
                print(f"::warning::{ticker} excluido por discrepancia de CIK con el registro")
                mapa.pop(ticker)
    return {t: mapa[t] for t in sorted(tks) if t in mapa}, mapa


def _es_origen(c, acc):
    if c.get("accession"):
        return c["accession"] == acc
    fuente = c.get("fuente") or ""
    if not fuente:
        return False
    return "/" + acc.replace("-", "") + "/" in fuente


def buscar_nuevas(d, emp, hoy):
    nuevas, vistos = [], set(d["vistos"])
    desde = (hoy - timedelta(days=DIAS_INICIALES)).isoformat()
    corte_vencido = (hoy - timedelta(days=14)).isoformat()
    for tk, cik in emp.items():
        halladas = 0
        try:
            lista = filings(cik, desde)
        except Exception as e:
            print(f"[aviso] {tk}: {e}")
            continue
        for fecha, form, items, acc, doc in reversed(lista):
            items_s = _items_str(items)
            items_set = {x.strip() for x in items_s.split(",") if x.strip()}
            if acc in vistos or form not in ("8-K", "6-K") or (form == "8-K" and not items_set & ITEMS_CLAUSULA):
                continue
            if halladas >= MAX_POR_TICKER:
                break
            try:
                urls = documentos(cik, acc, doc, estricto=True)
                if not urls:
                    raise ValueError("No hay documentos para revisar")
                candidato = None
                for url in urls:
                    contenido = texto(url)
                    if not contenido.strip():
                        raise ValueError(f"Documento sin texto legible en {url}")
                    for frag, limite in clausulas(contenido):
                        if limite and (limite < fecha or limite < corte_vencido):
                            continue
                        if candidato is None:
                            candidato = (url, frag, limite)
            except Exception as e:
                print(f"[aviso] {tk} {acc} pendiente de reintento: {e}")
                continue
            vistos.add(acc)
            if not candidato or any(_es_origen(x, acc) for x in d["compromisos"]):
                continue
            url, frag, limite = candidato
            identificador = f"{tk}-{acc[-6:]}"
            if any(x["id"] == identificador for x in d["compromisos"]):
                identificador = f"{tk}-{acc}"
            c = {"id": identificador, "accession": acc, "ticker": tk, "estado": "por_auditar",
                 "contraparte": "", "que": "", "fecha_limite": limite, "condiciones": [],
                 "fuente": url, "fragmento": frag, "registrado": fecha, "diario": []}
            d["compromisos"].append(c)
            nuevas.append(c)
            halladas += 1
    d["vistos"] = sorted(vistos)
    return nuevas


def _seguimiento_legacy_incompleto(h):
    """Reabre registros heredados si no prueban una lectura completa de documentos."""
    return (
        h.get("revision_completa") is not True
        or not h.get("documentos_leidos")
    )


def seguir(d, mapa, hoy):
    """Filings posteriores; no marca como revisado aquello que no pudo leer por completo."""
    novedades, cache = [], {}
    for c in d["compromisos"]:
        tk = c["ticker"]
        if c["estado"] not in ABIERTOS or tk not in mapa:
            continue

        hechos = c.setdefault("seguimiento", [])
        legacy = {
            h.get("acc"): h for h in hechos
            if h.get("acc") and _seguimiento_legacy_incompleto(h)
        }
        conocidos = {
            h["acc"] for h in hechos
            if h.get("acc") and h["acc"] not in legacy
        }

        desde_base = c.get("revisado") or (hoy - timedelta(days=30)).isoformat()
        # Los registros antiguos sin evidencia de lectura se vuelven a comprobar,
        # aunque su fecha sea anterior al último "revisado".
        fechas_legacy = [
            h.get("fecha") for h in legacy.values()
            if isinstance(h.get("fecha"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", h["fecha"])
        ]
        desde = min([desde_base, *fechas_legacy]) if fechas_legacy else desde_base

        hubo_fallo_descarga = False
        try:
            if (tk, desde) not in cache:
                cache[(tk, desde)] = filings(mapa[tk], desde)

            for fecha, form, items, acc, doc in cache[(tk, desde)]:
                if acc in conocidos or _es_origen(c, acc) or form not in ("8-K", "6-K", "10-Q", "10-K", "40-F", "20-F", "424B5", "8-K/A", "6-K/A"):
                    continue

                items_s = _items_str(items)
                try:
                    urls = documentos(mapa[tk], acc, doc, estricto=True)
                except Exception as e:
                    print(f"[aviso] índice/documentos {tk} {acc}: {e}")
                    hubo_fallo_descarga = True
                    continue

                if not urls:
                    print(f"[aviso] {tk} {acc}: no se obtuvo ninguna URL de documento.")
                    hubo_fallo_descarga = True
                    continue

                textos, fallo_documento = [], False
                for u in urls:
                    try:
                        contenido = texto(u)
                        if not contenido.strip():
                            raise ValueError("el documento descargado no contiene texto legible")
                        textos.append(contenido)
                    except Exception as e:
                        print(f"[aviso] {u}: {e}")
                        fallo_documento = True

                # Si falla cualquiera de los documentos seleccionados, no se registra
                # el accession como conocido: se reintentará en la siguiente ejecución.
                if fallo_documento or len(textos) != len(urls):
                    hubo_fallo_descarga = True
                    continue

                marcas = clasificar_emision(items_s, form, " ".join(textos))
                citas = citas_avance(textos)

                h = {
                    "acc": acc,
                    "fecha": fecha,
                    "tipo": f"{form} {items_s}".strip(),
                    "marcas": marcas,
                    "citas": citas[:3],
                    "url": urls[0],
                    "documentos_leidos": urls,
                    "revision_completa": True,
                }

                # Reemplaza una entrada antigua ambigua en lugar de duplicarla.
                indice_legacy = next(
                    (i for i, anterior in enumerate(hechos) if anterior.get("acc") == acc),
                    None,
                )
                if indice_legacy is None:
                    hechos.append(h)
                else:
                    hechos[indice_legacy] = h
                conocidos.add(acc)
                novedades.append((c, h))

            # No avanzar la fecha de revisión si quedó al menos un filing pendiente
            # por fallo de descarga/parsing. Los accession ya completos se omiten
            # mediante "conocidos" en el siguiente intento.
            if not hubo_fallo_descarga:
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
            umbral = next(u for u in UMBRALES if dr <= u)
            clave = f"{c['id']}@{c['fecha_limite']}@{umbral}"
            if f"{c['id']}@{umbral}" in d["avisados"] and not c.get("plazo_modificado"):
                continue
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
            if plazo:
                dr = (date.fromisoformat(plazo) - hoy).days
                plazo = f"{plazo} (vencido hace {-dr} días)" if dr < 0 else f"{plazo} ({dr} días)"
            else:
                plazo = "sin fecha"
            L += [f"### {c['id']} · {c['ticker']}", "",
                  f"- **Plazo:** {plazo} · **Condiciones:** {avance(c)}"]
            if c.get("que") or c.get("contraparte"):
                L.append(f"- **Qué:** {c.get('que')} {'· con ' + c['contraparte'] if c.get('contraparte') else ''}".strip())
            L += [f"- [{x['estado']}] {i}. {x['texto']}" + (f" — {x['prueba']}" if x.get("prueba") else "")
                  for i, x in enumerate(c["condiciones"], 1)]
            if c["diario"]:
                u = c["diario"][-1]
                L.append(f"- **Tu último apunte** ({u['fecha']}): probabilidad {u.get('probabilidad') or 's/d'}, "
                         f"decisión {u.get('decision') or 's/d'}, precio {u.get('precio') or 's/d'}. {u.get('nota', '')}")
            if c.get("fragmento"):
                L.append(f"- **Cláusula:** {c['fragmento'][:600]}")
            if c.get("fuente"):
                L.append(f"- [Documento]({c['fuente']})")
            validos = [h for h in c.get("seguimiento", []) if limpiar_citas(h.get("citas", [])) or h.get("marcas")]
            for h in validos[-4:]:
                citas_limpias = limpiar_citas(h.get("citas", []))
                marcas = h.get("marcas", [])
                marca = f" ⚠️ {', '.join(marcas)}" if marcas else ""
                resumen = f": {' / '.join(citas_limpias)[:400]}" if citas_limpias else ""
                L.append(f"- {h['fecha']} [{h['tipo']}]({h['url']}){marca}{resumen}")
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
        if c.get("fecha_limite") != a.fecha_limite:
            c["plazo_modificado"] = True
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
        avisos += [
            f"{c['id']}: {h['tipo']} ({h['fecha']}) {', '.join(h['marcas'])}".strip()
            for c, h in novedades
            if (c["estado"] == "activo" and (h["citas"] or h["marcas"])) or h["marcas"]
        ]
        avisos += [f"{c['id']}: quedan {dr} días ({c['fecha_limite']}), {avance(c)}" for c, dr in cuenta_atras(d, hoy)]
    DATOS.parent.mkdir(exist_ok=True)
    DATOS.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    escribir_informe(d, hoy)
    telegram(avisos)
    print(f"{len(d['compromisos'])} compromisos · {len(avisos)} avisos")


if __name__ == "__main__":
    main()
