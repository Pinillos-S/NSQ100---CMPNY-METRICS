"""Monitor oficial SEC EDGAR + descubrimiento EFTS + noticias filtradas.
Solo usa la librería estándar (Python 3.9+, probado en lógica 3.12).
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
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

# ─── CONFIGURACIÓN ────────────────────────────────────────────────────────────
ANCLAS = {
    "NVDA": "Nvidia",
    "MSFT": "Microsoft",
    "AMZN": "Amazon",
    "AVGO": "Broadcom",
    "MU": "Micron",
}

# Añade aquí tus empresas pequeñas/medianas a vigilar (puede ser <1B y ~10B):
# "TICKER": {"nombre": "Nombre Empresa", "anclas": ["NVDA"], "rss": ["https://.../feed"]}
CANDIDATAS = {}

# RSS directos opcionales (GlobeNewswire, Business Wire, IR) para leer cuerpo completo
RSS_EXTRA = []  # ej. [("Infraestructura IA PR", "https://www.globenewswire.com/RssFeed/...")]

MCAP_OBJETIVO_MAX = 10_000   # M$ (referencia orientativa; permite <1B)
MCAP_LIMITE_MAX = 15_000     # M$ (techo blando para marcar fuera de foco)

FORMULARIOS = {"10-K", "10-Q", "8-K", "20-F", "6-K"}
ITEMS_INTERES_EFTS = {"1.01", "1.02", "2.01", "2.03", "3.02", "7.01", "8.01"}
DIAS = 7
MAX_NOTICIAS = 5
MAX_EFTS_POR_ANCLA = 4
INCLUIR_GNEWS_ANCLAS = True
BUSCAR_TERCEROS_EFTS = True

ESTADO = Path("vistos.json")
INFORME = Path("informe.md")

TAGS_INSTANT = {
    "activos": ["Assets"],
    "caja": ["CashAndCashEquivalentsAtCarryingValue", "Cash"],
    "inv_cp": ["ShortTermInvestments", "MarketableSecuritiesCurrent"],
    "deuda_lp": [
        "LongTermDebtNoncurrent",
        "LongTermDebt",
        "LongTermDebtAndCapitalLeaseObligations",
        "LongTermDebtAndFinanceLeaseObligations",
    ],
}

TAGS_FLUJO = {
    "ingresos": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
    ],
    "ebit": ["OperatingIncomeLoss"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    "intereses": [
        "InterestExpense",
        "InterestExpenseDebt",
        "InterestAndDebtExpense",
        "InterestExpenseNonoperating",
    ],
}

ITEMS_8K = {
    "1.01": "Acuerdo material",
    "1.02": "Terminación acuerdo",
    "1.03": "Quiebra/reestructuración",
    "2.01": "Adquisición/venta activos",
    "2.02": "Resultados financieros",
    "2.03": "Nueva deuda/obligación",
    "2.04": "Aceleración deuda",
    "3.01": "Aviso desliste",
    "3.02": "Emisión acciones (dilución)",
    "4.02": "Revisión/error cuentas",
    "5.02": "Cambio directivos",
    "7.01": "Comunicado Reg FD",
    "8.01": "Otros eventos",
    "9.01": "Estados/anexos (EX-99)",
}

PATRON_RUIDO = re.compile(
    r"\b(motley fool|24/7 wall st|investorplace|zacks|tipranks|"
    r"could be worth|price prediction|favorite stocks|top stocks|"
    r"stocks to buy|should you buy|if you invested|millionaire|"
    r"why .+ stock|here's why|better buy|wall street says)\b",
    re.I,
)
PATRON_CATALIZADOR = re.compile(
    r"\b(agreement|contract|deal|supplier|supply|partner|partnership|"
    r"joint venture|mou|letter of intent|acqui|investment|invests|order|"
    r"backlog|booked|capacity|expansion|data center|reactor|"
    r"power purchase|ppa|financing|credit facility|loan|bond|offering|"
    r"dilution|convertible|8-k|sec filing|termination|cancel|delay)\b",
    re.I,
)
PATRON_ESPECULATIVO = re.compile(
    r"\b(non-binding|memorandum of understanding|\bmou\b|letter of intent|"
    r"\bloi\b|preliminary|exploratory|still a study|up to \$|in talks|"
    r"rumor|reportedly|considering|may seek)\b",
    re.I,
)


# ─── RED Y PARSEO HTML ────────────────────────────────────────────────────────
def descargar(url, agente="monitor-personal", pausa=0.3, reintentos=3, accept="*/*"):
    for intento in range(reintentos):
        try:
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": agente,
                    "Accept": accept,
                    "Accept-Encoding": "gzip",
                    "Accept-Language": "en-US,en;q=0.9",
                },
            )
            with urllib.request.urlopen(req, timeout=30) as r:
                datos = r.read()
                enc = (r.headers.get("Content-Encoding") or "").lower()
            if "gzip" in enc or datos[:2] == b"\x1f\x8b":
                datos = gzip.decompress(datos)
            time.sleep(pausa)
            return datos
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and intento < reintentos - 1:
                ra = e.headers.get("Retry-After") if e.headers else None
                espera = int(ra) if ra and ra.isdigit() else min(60, 12 * (2 ** intento))
                time.sleep(espera)
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            if intento < reintentos - 1:
                time.sleep(5 * (intento + 1))
                continue
            raise


def sec_bytes(url, pausa=0.25):
    contacto = os.environ["SEC_CONTACT"]
    return descargar(url, f"monitor-personal {contacto}", pausa=pausa)


def sec(url, pausa=0.25):
    return json.loads(sec_bytes(url, pausa=pausa))


class ExtractorTexto(HTMLParser):
    OMITIR = {"script", "style", "head", "noscript", "svg", "ix:header", "ix:hidden"}
    BLOQUES = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4"}

    def __init__(self, solo_parrafos=False):
        super().__init__(convert_charrefs=True)
        self.solo_parrafos = solo_parrafos
        self.omitir = 0
        self.en_p = 0
        self.partes = []
        self.meta_desc = ""

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in self.OMITIR:
            self.omitir += 1
        elif t == "p":
            self.en_p += 1
        elif t in self.BLOQUES:
            self.partes.append("\n")
        if t == "meta" and not self.meta_desc:
            d = {k.lower(): (v or "") for k, v in attrs}
            if d.get("property", "").lower() in ("og:description",) or d.get("name", "").lower() == "description":
                self.meta_desc = d.get("content", "").strip()

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in self.OMITIR and self.omitir > 0:
            self.omitir -= 1
        elif t == "p" and self.en_p > 0:
            self.en_p -= 1
            self.partes.append("\n")

    def handle_data(self, data):
        if self.omitir > 0:
            return
        if self.solo_parrafos and self.en_p == 0:
            return
        txt = data.strip()
        if txt:
            self.partes.append(txt + " ")

    def texto(self):
        crudo = "".join(self.partes)
        lineas = [re.sub(r"\s+", " ", ln).strip() for ln in crudo.splitlines()]
        return "\n".join(ln for ln in lineas if len(ln) > 2)


def limpiar_celda(txt):
    return re.sub(r"\s+", " ", str(txt or "")).replace("|", "/").strip()


# ─── DATOS OFICIALES SEC EDGAR (XBRL) ─────────────────────────────────────────
def _filas_unidad(gaap, etiquetas):
    salida = []
    for idx, tag in enumerate(etiquetas):
        unidades = gaap.get(tag, {}).get("units", {})
        if not unidades:
            continue
        moneda = "USD" if "USD" in unidades else next(iter(unidades))
        for f in unidades[moneda]:
            salida.append((f, tag, idx, moneda))
    return salida


def _ultimo_instante(gaap, etiquetas):
    candidatos = [x for x in _filas_unidad(gaap, etiquetas) if "start" not in x[0] and "end" in x[0]]
    if not candidatos:
        return None
    f, tag, _, moneda = max(
        candidatos,
        key=lambda x: (x[0]["end"], x[0].get("filed", ""), -x[2]),
    )
    return {"val": f["val"], "end": f["end"], "filed": f.get("filed", ""), "tag": tag, "moneda": moneda}


def _ultimo_flujo(gaap, etiquetas, preferir_no_cero=False):
    candidatos = []
    for f, tag, idx, moneda in _filas_unidad(gaap, etiquetas):
        if "start" in f and "end" in f:
            try:
                dias = (date.fromisoformat(f["end"]) - date.fromisoformat(f["start"])).days + 1
            except ValueError:
                continue
            candidatos.append((f, tag, idx, moneda, dias))
    if not candidatos:
        return None
    # Ignora periodos raros <60 días si existen periodos estándar
    regulares = [x for x in candidatos if x[4] >= 60]
    pool = regulares or candidatos
    max_end = max(x[0]["end"] for x in pool)
    del_cierre = [x for x in pool if x[0]["end"] == max_end]
    min_dias = min(x[4] for x in del_cierre)
    del_periodo = [x for x in del_cierre if x[4] == min_dias]
    f, tag, _, moneda, dias = max(
        del_periodo,
        key=lambda x: (
            (abs(x[0]["val"]) > 0) if preferir_no_cero else True,
            x[0].get("filed", ""),
            -x[2],
        ),
    )
    return {
        "val": f["val"],
        "start": f["start"],
        "end": f["end"],
        "dias": dias,
        "filed": f.get("filed", ""),
        "tag": tag,
        "moneda": moneda,
    }


def _deuda_cp(gaap):
    d = _ultimo_instante(gaap, ["DebtCurrent"])
    if d:
        return d
    stb = _ultimo_instante(gaap, ["ShortTermBorrowings"])
    ltd_c = _ultimo_instante(gaap, ["LongTermDebtCurrent", "CurrentPortionOfLongTermDebt"])
    if stb and ltd_c and stb["end"] == ltd_c["end"] and stb["moneda"] == ltd_c["moneda"]:
        return {
            "val": stb["val"] + ltd_c["val"],
            "end": stb["end"],
            "filed": max(stb["filed"], ltd_c["filed"]),
            "tag": f"{stb['tag']}+{ltd_c['tag']}",
            "moneda": stb["moneda"],
        }
    disponibles = [x for x in (stb, ltd_c) if x]
    return max(disponibles, key=lambda x: x["end"]) if disponibles else None


def _etiqueta_duracion(dias):
    if 80 <= dias <= 105:
        return "~3m"
    if 170 <= dias <= 195:
        return "~6m"
    if 260 <= dias <= 285:
        return "~9m"
    if 350 <= dias <= 380:
        return "~12m"
    return f"{dias}d"


def _es_desfasado(fecha_dato, fecha_ref, max_dias=45):
    if not fecha_dato or not fecha_ref:
        return False
    try:
        return (date.fromisoformat(fecha_ref) - date.fromisoformat(fecha_dato)).days > max_dias
    except ValueError:
        return False


def _obtener_acciones(facts):
    filas = []
    for tax, tag in (
        ("dei", "EntityCommonStockSharesOutstanding"),
        ("us-gaap", "CommonStockSharesOutstanding"),
    ):
        for f in facts.get(tax, {}).get(tag, {}).get("units", {}).get("shares", []):
            if "end" in f and f.get("val", 0) > 0:
                filas.append((f, tag))
    if not filas:
        return None
    actual_f, tag = max(filas, key=lambda x: (x[0]["end"], x[0].get("filed", "")))
    end_act = date.fromisoformat(actual_f["end"])
    previos = []
    for f, _ in filas:
        try:
            diff = (end_act - date.fromisoformat(f["end"])).days
        except ValueError:
            continue
        if 280 <= diff <= 460:
            previos.append((abs(diff - 365), f))
    dilucion = None
    if previos:
        prev_f = min(previos, key=lambda x: x[0])[1]
        if prev_f["val"] > 0:
            dilucion = (actual_f["val"] - prev_f["val"]) / prev_f["val"] * 100.0
    return {"val": actual_f["val"], "end": actual_f["end"], "tag": tag, "dilucion_1a": dilucion}


def _fmt_m(d):
    if not d:
        return "s/d"
    pref = "" if d["moneda"] == "USD" else f"{d['moneda']} "
    return f"{pref}{d['val'] / 1e6:,.0f} M$"


def clasificar_mcap(mcap_m):
    if mcap_m is None:
        return "s/d"
    if mcap_m < 1_000:
        return "Micro/Small (<1B: vigilar liquidez/dilución)"
    if mcap_m <= MCAP_OBJETIVO_MAX:
        return "Núcleo (1–10B)"
    if mcap_m <= MCAP_LIMITE_MAX:
        return "Techo alto (10–15B)"
    return "Grande (>15B)"


def precio_orientativo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=5d&interval=1d"
    datos = json.loads(
        descargar(url, "Mozilla/5.0 (compatible; monitor-personal/1.0)", pausa=0.35, reintentos=2)
    )
    meta = datos["chart"]["result"][0]["meta"]
    return float(meta["regularMarketPrice"]), meta.get("currency", "USD")


def snapshot_oficial(ticker, nombre, rol, cik):
    h = sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    facts = h.get("facts", {})
    gaap = facts.get("us-gaap", {})

    inst = {k: _ultimo_instante(gaap, tags) for k, tags in TAGS_INSTANT.items()}
    inst["deuda_cp"] = _deuda_cp(gaap)
    flujo = {
        k: _ultimo_flujo(gaap, tags, preferir_no_cero=(k == "intereses"))
        for k, tags in TAGS_FLUJO.items()
    }
    acciones = _obtener_acciones(facts)

    fechas_bal = [x["end"] for x in inst.values() if x]
    ref_bal = max(fechas_bal) if fechas_bal else None
    alertas = []

    for clave, eti in (("caja", "Caja"), ("inv_cp", "Inv. c/p"), ("deuda_cp", "Deuda c/p"), ("deuda_lp", "Deuda l/p")):
        if inst[clave] and _es_desfasado(inst[clave]["end"], ref_bal):
            alertas.append(f"{eti} desfasada ({inst[clave]['end']} vs {ref_bal}) [{inst[clave]['tag']}]")

    # Ratios de flujo solo cuando las fechas coinciden exactamente
    ing, ebit, cfo, capex, inter = (
        flujo["ingresos"],
        flujo["ebit"],
        flujo["cfo"],
        flujo["capex"],
        flujo["intereses"],
    )
    margen_ebit = "s/d"
    if ing and ebit and (ing["start"], ing["end"]) == (ebit["start"], ebit["end"]) and ing["val"] > 0:
        margen_ebit = f"{ebit['val'] / ing['val'] * 100:.1f}%"
    elif ing and ebit:
        alertas.append("Ingresos y EBIT con distinto periodo")

    fcf_txt = "s/d"
    if cfo and capex and (cfo["start"], cfo["end"]) == (capex["start"], capex["end"]) and cfo["moneda"] == capex["moneda"]:
        fcf_val = cfo["val"] - abs(capex["val"])
        fcf_txt = f"{fcf_val / 1e6:,.0f} M$ ({_etiqueta_duracion(cfo['dias'])})"
    elif cfo and not capex:
        alertas.append("Sin CapEx XBRL para calcular FCF")
    elif cfo and capex:
        alertas.append("CFO y CapEx con distinto periodo")

    cob_txt = "s/d"
    if ebit and inter and (ebit["start"], ebit["end"]) == (inter["start"], inter["end"]):
        if inter["val"] > 0:
            cob_txt = f"{ebit['val'] / inter['val']:.1f}×"
        else:
            cob_txt = "n/a (0)"

    # Deuda total y neta (sin mezclar fechas desfasadas)
    dcp, dlp, caja, inv_cp = inst["deuda_cp"], inst["deuda_lp"], inst["caja"], inst["inv_cp"]
    dcp_ok = dcp and not _es_desfasado(dcp["end"], ref_bal)
    dlp_ok = dlp and not _es_desfasado(dlp["end"], ref_bal)
    caja_ok = caja and not _es_desfasado(caja["end"], ref_bal)
    inv_ok = inv_cp and not _es_desfasado(inv_cp["end"], ref_bal)

    deuda_tot = None
    deuda_nota = ""
    if dcp_ok and dlp_ok and dcp["moneda"] == dlp["moneda"]:
        deuda_tot = dcp["val"] + dlp["val"]
    elif dlp_ok:
        deuda_tot = dlp["val"]
        deuda_nota = " (solo l/p)"
    elif dcp_ok:
        deuda_tot = dcp["val"]
        deuda_nota = " (solo c/p)"

    liquidez_tot = (caja["val"] if caja_ok else 0) + (inv_cp["val"] if inv_ok else 0)
    if deuda_tot is not None and caja_ok:
        deuda_neta_txt = f"{(deuda_tot - liquidez_tot) / 1e6:,.0f} M${deuda_nota}"
    elif dlp and not dlp_ok:
        deuda_neta_txt = "s/d (deuda desfasada)"
    else:
        deuda_neta_txt = "s/d"

    precio = None
    moneda_px = ""
    mcap_m = None
    try:
        precio, moneda_px = precio_orientativo(ticker)
        if acciones and moneda_px == "USD":
            mcap_m = (precio * acciones["val"]) / 1e6
    except Exception:
        alertas.append("Precio Yahoo no disponible")

    if acciones and acciones["dilucion_1a"] is not None and acciones["dilucion_1a"] >= 5.0:
        alertas.append(f"Dilución 1a alta (+{acciones['dilucion_1a']:.1f}%)")
    if mcap_m is not None and mcap_m < 1_000:
        alertas.append("Small/Micro (<1B)")

    return {
        "rol": rol,
        "ticker": ticker,
        "nombre": nombre,
        "ref_bal": ref_bal or "s/d",
        "precio_txt": f"{precio:,.2f} {moneda_px}" if precio is not None else "s/d",
        "mcap_m": mcap_m,
        "mcap_txt": f"{mcap_m:,.0f} M$" if mcap_m is not None else "s/d",
        "rango": clasificar_mcap(mcap_m),
        "ing_txt": f"{_fmt_m(ing)} ({_etiqueta_duracion(ing['dias'])})" if ing else "s/d",
        "ebit_txt": f"{_fmt_m(ebit)} ({margen_ebit})" if ebit else "s/d",
        "cfo_txt": f"{_fmt_m(cfo)} ({_etiqueta_duracion(cfo['dias'])})" if cfo else "s/d",
        "fcf_txt": fcf_txt,
        "caja_txt": f"{_fmt_m(caja)}" + (f" + {_fmt_m(inv_cp)} inv." if inv_cp else ""),
        "deuda_txt": (
            f"l/p: {_fmt_m(dlp)}"
            + (f" ({dlp['end']})" if dlp and _es_desfasado(dlp["end"], ref_bal) else "")
            + f" / c/p: {_fmt_m(dcp)}"
        ),
        "deuda_neta_txt": deuda_neta_txt,
        "int_txt": f"{_fmt_m(inter)} (cob: {cob_txt})" if inter else "s/d",
        "dil_txt": (
            f"{acciones['dilucion_1a']:+.1f}%"
            if acciones and acciones["dilucion_1a"] is not None
            else "s/d"
        ),
        "alertas": alertas,
        "flujo_tags": {k: v["tag"] for k, v in flujo.items() if v},
        "inst_tags": {k: v["tag"] for k, v in inst.items() if v},
    }


# ─── LECTURA PROFUNDA DE INFORMES SEC (8-K / 6-K / EX-99.1) ──────────────────
def _resumen_html_sec(url, max_chars=900):
    crudo = sec_bytes(url, pausa=0.25)
    if len(crudo) > 1_800_000:
        return ""
    parser = ExtractorTexto(solo_parrafos=False)
    parser.feed(crudo.decode("utf-8", errors="replace"))
    texto = parser.texto()
    # Salta la portada formal para ir al cuerpo sustantivo del 8-K/comunicado
    m = re.search(r"\bItem\s+[1-9]\.\d{2}\b", texto, re.I)
    if m and m.start() < len(texto) - 100:
        texto = texto[m.start():]
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto[:max_chars] + ("…" if len(texto) > max_chars else "")


def extraer_detalle_filing(cik, acc, primary_doc):
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    extracto = ""
    exhibit_url = None
    try:
        idx = sec(base + "index.json", pausa=0.2)
        for it in idx.get("directory", {}).get("item", []):
            nombre = it.get("name", "")
            if nombre.lower() == primary_doc.lower():
                continue
            if re.search(r"(99[-_.]?1|press|release)", nombre, re.I) and nombre.lower().endswith((".htm", ".html", ".txt")):
                size = int(it.get("size") or 0) if str(it.get("size") or "").isdigit() else 0
                if size < 1_500_000:
                    exhibit_url = base + nombre
                    break
    except Exception:
        pass
    try:
        if exhibit_url:
            extracto = _resumen_html_sec(exhibit_url)
        elif primary_doc.lower().endswith((".htm", ".html", ".txt")):
            extracto = _resumen_html_sec(base + primary_doc)
    except Exception:
        pass
    return extracto, exhibit_url


def informes_recientes(cik, limite):
    r = sec(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")["filings"]["recent"]
    items_lista = r.get("items") or [[] for _ in r["accessionNumber"]]
    salida = []
    for acc, form, fecha, doc, items in zip(
        r["accessionNumber"], r["form"], r["filingDate"], r["primaryDocument"], items_lista
    ):
        if form in FORMULARIOS and fecha >= limite.date().isoformat():
            url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"
            salida.append((acc, form, fecha, doc, items or [], url))
    return salida


# ─── DESCUBRIMIENTO EFTS (TERCEROS QUE CITAN A LAS ANCLAS) ────────────────────
def descubrir_efts(nombre, anchor_cik, cik_a_ticker, limite, vistos):
    desde = limite.date().isoformat()
    hasta = datetime.now(timezone.utc).date().isoformat()
    q = urllib.parse.quote(f'"{nombre}"')
    url = (
        f"https://efts.sec.gov/LATEST/search-index?q={q}"
        f"&forms=8-K,6-K&dateRange=custom&startdt={desde}&enddt={hasta}"
    )
    datos = sec(url, pausa=0.35)
    hits = datos.get("hits", {}).get("hits", [])
    resultados = []
    vistos_local = set()

    for h in hits:
        src = h.get("_source", {})
        ciks_hit = [int(c) for c in src.get("ciks", []) if str(c).isdigit()]
        if not ciks_hit or anchor_cik in ciks_hit:
            continue
        adsh = src.get("adsh") or h.get("_id", "").split(":")[0]
        if not adsh:
            continue
        clave = f"efts:{adsh}"
        if clave in vistos or adsh in vistos_local:
            continue
        items = set(str(i) for i in (src.get("items") or []))
        form = src.get("form", "")
        if form == "8-K" and items and not (items & ITEMS_INTERES_EFTS):
            continue
        vistos_local.add(adsh)
        cik_emp = ciks_hit[0]
        ticker = cik_a_ticker.get(cik_emp, "")
        display = (src.get("display_names") or [""])[0]
        doc = h.get("_id", "").split(":", 1)[1] if ":" in h.get("_id", "") else ""
        doc_url = (
            f"https://www.sec.gov/Archives/edgar/data/{cik_emp}/{adsh.replace('-', '')}/{doc}"
            if doc
            else f"https://www.sec.gov/Archives/edgar/data/{cik_emp}/{adsh.replace('-', '')}/"
        )
        resultados.append({
            "clave": clave,
            "cik": cik_emp,
            "ticker": ticker,
            "nombre": display or f"CIK {cik_emp}",
            "fecha": src.get("file_date", ""),
            "form": form,
            "items": sorted(items),
            "adsh": adsh,
            "doc": doc,
            "url": doc_url,
        })
        if len(resultados) >= MAX_EFTS_POR_ANCLA:
            break
    return resultados


# ─── NOTICIAS FILTRADAS + RSS DIRECTO ─────────────────────────────────────────
def _extraer_resumen_web(url, max_chars=700):
    crudo = descargar(
        url,
        "Mozilla/5.0 (compatible; monitor-personal/1.0)",
        pausa=0.6,
        reintentos=2,
        accept="text/html,application/xhtml+xml",
    )
    parser = ExtractorTexto(solo_parrafos=True)
    parser.feed(crudo.decode("utf-8", errors="replace"))
    cuerpo = re.sub(r"\s+", " ", parser.texto()).strip()
    if len(cuerpo) >= 180:
        return cuerpo[:max_chars] + ("…" if len(cuerpo) > max_chars else "")
    if parser.meta_desc:
        return parser.meta_desc[:max_chars]
    return ""


def _parsear_rss(xml_bytes, limite, leer_cuerpo=False):
    items = []
    for i in ET.fromstring(xml_bytes).iter("item"):
        pub = i.findtext("pubDate")
        if not pub:
            continue
        try:
            fecha = parsedate_to_datetime(pub)
            if fecha.tzinfo is None:
                fecha = fecha.replace(tzinfo=timezone.utc)
        except Exception:
            continue
        if fecha < limite:
            continue
        titulo = (i.findtext("title") or "").strip()
        link = (i.findtext("link") or "").strip()
        fuente = (i.findtext("source") or "").strip()
        desc = re.sub(r"<[^>]+>", " ", i.findtext("description") or "")
        desc = re.sub(r"\s+", " ", desc).strip()
        if PATRON_RUIDO.search(f"{titulo} {fuente}"):
            continue
        es_cat = bool(PATRON_CATALIZADOR.search(f"{titulo} {desc}"))
        espec = bool(PATRON_ESPECULATIVO.search(f"{titulo} {desc}"))
        extracto = ""
        if leer_cuerpo and link and "news.google.com" not in link:
            try:
                extracto = _extraer_resumen_web(link)
            except Exception:
                pass
        items.append({
            "fecha": fecha,
            "link": link,
            "titulo": titulo,
            "fuente": fuente,
            "desc": desc[:260] + ("…" if len(desc) > 260 else ""),
            "extracto": extracto,
            "es_cat": es_cat,
            "espec": espec,
        })
    items.sort(key=lambda x: (x["es_cat"], x["fecha"]), reverse=True)
    return items


def noticias_gnews(nombre, limite):
    q = urllib.parse.quote(
        f'"{nombre}" (agreement OR supplier OR contract OR partnership OR investment OR offering OR 8-K)'
    )
    url = f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
    xml = descargar(url, "Mozilla/5.0 (compatible; monitor-personal/1.0)", pausa=5.0, reintentos=3)
    return _parsear_rss(xml, limite, leer_cuerpo=False)


def noticias_rss_directo(url, limite):
    xml = descargar(url, "Mozilla/5.0 (compatible; monitor-personal/1.0)", pausa=1.0, reintentos=2)
    return _parsear_rss(xml, limite, leer_cuerpo=True)


# ─── NOTIFICACIÓN ─────────────────────────────────────────────────────────────
def avisar(texto):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        datos = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", datos, timeout=30)


# ─── FLUJO PRINCIPAL ──────────────────────────────────────────────────────────
def main():
    vistos = set(json.loads(ESTADO.read_text(encoding="utf-8"))) if ESTADO.exists() else set()
    limite = datetime.now(timezone.utc) - timedelta(days=DIAS)

    raw_tickers = sec("https://www.sec.gov/files/company_tickers.json")
    ciks = {x["ticker"].upper(): int(x["cik_str"]) for x in raw_tickers.values()}
    cik_a_ticker = {int(x["cik_str"]): x["ticker"].upper() for x in raw_tickers.values()}

    todas = []
    for t, nom in ANCLAS.items():
        todas.append((t.upper(), nom, "Ancla", []))
    for t, cfg in CANDIDATAS.items():
        todas.append((t.upper(), cfg["nombre"], "Candidata", cfg.get("rss", [])))

    filas_tabla = []
    secciones_emp = []
    hallazgos_efts = []
    errores_globales = []
    conteo_novedades = 0

    for ticker, nombre, rol, rss_lista in todas:
        bloque = []
        cik = ciks.get(ticker)
        if cik is None:
            bloque.append(f"- ERROR: ticker `{ticker}` no encontrado en SEC EDGAR.")
            secciones_emp.append(f"## {nombre} ({ticker})\n" + "\n".join(bloque))
            continue

        # 1) Foto oficial de la empresa
        try:
            snap = snapshot_oficial(ticker, nombre, rol, cik)
            filas_tabla.append(snap)
            if snap["alertas"]:
                bloque.append("- **Alertas oficiales:** " + " · ".join(snap["alertas"]))
        except Exception as e:
            errores_globales.append(f"XBRL {ticker}: {e}")
            bloque.append(f"- ERROR en métricas oficiales SEC: {e}")

        # 2) Informes nuevos SEC + lectura profunda 8-K / 6-K / EX-99.1
        try:
            nuevos = [x for x in informes_recientes(cik, limite) if x[0] not in vistos]
            for acc, form, fecha, doc, items, url in nuevos:
                etiquetas_item = ", ".join(f"{it} ({ITEMS_8K.get(it, 'otro')})" for it in items)
                extra_item = f" — Items: {etiquetas_item}" if etiquetas_item else ""
                bloque.append(f"- **Informe oficial:** {fecha} [{form}]({url}){extra_item}")
                if form in ("8-K", "6-K"):
                    extracto, ex_url = extraer_detalle_filing(cik, acc, doc)
                    if ex_url:
                        bloque.append(f"  - Anexo comunicado: [EX-99.1 / release]({ex_url})")
                    if extracto:
                        bloque.append(f"  - Extracto oficial: {extracto}")
                vistos.add(acc)
        except Exception as e:
            bloque.append(f"- ERROR en informes SEC: {e}")

        # 3) Descubrimiento EFTS de terceras empresas citando a las anclas
        if BUSCAR_TERCEROS_EFTS and rol == "Ancla":
            try:
                hits = descubrir_efts(nombre, cik, cik_a_ticker, limite, vistos)
                for h in hits:
                    etiquetas_item = ", ".join(f"{it} ({ITEMS_8K.get(it, 'otro')})" for it in h["items"])
                    rango_txt = "s/d"
                    if h["ticker"]:
                        try:
                            px, cur = precio_orientativo(h["ticker"])
                            hh = sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{h['cik']:010d}.json")
                            acc_info = _obtener_acciones(hh.get("facts", {}))
                            if acc_info and cur == "USD":
                                mcap_m = px * acc_info["val"] / 1e6
                                rango_txt = f"{mcap_m:,.0f} M$ ({clasificar_mcap(mcap_m)})"
                        except Exception:
                            pass
                    extracto = ""
                    if h["doc"]:
                        try:
                            extracto, _ = extraer_detalle_filing(h["cik"], h["adsh"], h["doc"])
                        except Exception:
                            pass
                    hallazgos_efts.append(
                        f"- **{h['nombre']}**"
                        + (f" (`{h['ticker']}`)" if h["ticker"] else "")
                        + f" cita a **{nombre}** — {h['fecha']} [{h['form']}]({h['url']})"
                        + (f" · Items: {etiquetas_item}" if etiquetas_item else "")
                        + f" · Tamaño est.*: {rango_txt}"
                        + (f"\n  - Extracto oficial: {extracto}" if extracto else "")
                    )
                    vistos.add(h["clave"])
            except Exception as e:
                errores_globales.append(f"EFTS {nombre}: {e}")

        # 4) RSS directos de la empresa (con lectura del artículo)
        for rss_url in rss_lista:
            try:
                items = [n for n in noticias_rss_directo(rss_url, limite) if n["link"] not in vistos]
                for n in items[:MAX_NOTICIAS]:
                    marca = " ⚠️ [posible no vinculante / estudio / preliminar]" if n["espec"] else ""
                    bloque.append(f"- **PR directo:** [{n['titulo']}]({n['link']}){marca}")
                    if n["extracto"]:
                        bloque.append(f"  - Extracto: {n['extracto']}")
                    vistos.add(n["link"])
            except Exception as e:
                bloque.append(f"- ERROR en RSS directo: {e}")

        # 5) Google News RSS filtrado (sin clickbait/opinión)
        if rol == "Candidata" or INCLUIR_GNEWS_ANCLAS:
            try:
                items = [n for n in noticias_gnews(nombre, limite) if n["link"] not in vistos]
                for n in items[:MAX_NOTICIAS]:
                    marca = " ⚠️ [posible no vinculante / estudio / preliminar]" if n["espec"] else ""
                    tag = " [catalizador]" if n["es_cat"] else ""
                    fuente = f" — *{n['fuente']}*" if n["fuente"] else ""
                    bloque.append(f"- Noticia{tag}: [{n['titulo']}]({n['link']}){fuente}{marca}")
                    vistos.add(n["link"])
            except Exception as e:
                bloque.append(f"- ERROR en Google News RSS: {e}")

        if bloque:
            conteo_novedades += 1
            secciones_emp.append(f"## {nombre} ({ticker} — {rol})\n" + "\n".join(bloque))

    # 6) RSS extra sectoriales (ej. notas de prensa completas)
    bloque_extra = []
    for eti, url in RSS_EXTRA:
        try:
            items = [n for n in noticias_rss_directo(url, limite) if n["link"] not in vistos]
            for n in items[:MAX_NOTICIAS]:
                marca = " ⚠️ [posible no vinculante / estudio / preliminar]" if n["espec"] else ""
                bloque_extra.append(f"- **{eti}:** [{n['titulo']}]({n['link']}){marca}")
                if n["extracto"]:
                    bloque_extra.append(f"  - Extracto: {n['extracto']}")
                vistos.add(n["link"])
        except Exception as e:
            errores_globales.append(f"RSS {eti}: {e}")

    # ─── ENSAMBLAJE DEL INFORME MARKDOWN ──────────────────────────────────────
    lineas = [f"# {datetime.now():%Y-%m-%d} — Monitor SEC & Noticias\n"]

    lineas.append("## 1. Foto oficial (SEC EDGAR + precio orientativo*)\n")
    if filas_tabla:
        lineas.append(
            "| Rol | Ticker | Precio* | Cap.* | Ingresos | EBIT (margen) | CFO | FCF | Caja / Inv. | Deuda l/p y c/p | Deuda neta | Intereses | Dilución 1a |"
        )
        lineas.append("|---|---|---:|---:|---|---|---|---|---|---|---|---|---:|")
        for s in filas_tabla:
            lineas.append(
                "| "
                + " | ".join(
                    limpiar_celda(x)
                    for x in [
                        s["rol"],
                        s["ticker"],
                        s["precio_txt"],
                        f"{s['mcap_txt']} ({s['rango']})" if s["mcap_m"] is not None else "s/d",
                        s["ing_txt"],
                        s["ebit_txt"],
                        s["cfo_txt"],
                        s["fcf_txt"],
                        s["caja_txt"],
                        s["deuda_txt"],
                        s["deuda_neta_txt"],
                        s["int_txt"],
                        s["dil_txt"],
                    ]
                )
                + " |"
            )
        lineas.append(
            "\n*\\*Precio orientativo no oficial (Yahoo chart); acciones, balances y flujos son oficiales de SEC EDGAR. "
            "No comparar directamente periodos distintos (`~3m`, `~9m`, `~12m`).*\n"
        )
    else:
        lineas.append("Sin datos oficiales en esta ejecución.\n")

    lineas.append("## 2. Descubrimiento en SEC EDGAR (terceros que citan a las anclas)\n")
    lineas.append("\n".join(hallazgos_efts) if hallazgos_efts else "Sin nuevos `8-K`/`6-K` de terceros en la ventana.")
    lineas.append("")

    lineas.append("## 3. Novedades por empresa\n")
    lineas.append("\n\n".join(secciones_emp) if secciones_emp else "Sin novedades.")
    lineas.append("")

    if bloque_extra:
        lineas.append("## 4. Comunicados y RSS directos\n")
        lineas.append("\n".join(bloque_extra))
        lineas.append("")

    if errores_globales:
        lineas.append("## Avisos técnicos\n")
        lineas.append("\n".join(f"- {e}" for e in errores_globales))
        lineas.append("")

    INFORME.write_text("\n".join(lineas).rstrip() + "\n", encoding="utf-8")
    ESTADO.write_text(json.dumps(sorted(vistos)), encoding="utf-8")

    try:
        avisar(
            f"Monitor: {conteo_novedades} empresas con seguimiento, "
            f"{len(hallazgos_efts)} hallazgos EFTS de terceros. Revisa informe.md"
        )
    except Exception as e:
        print("No se pudo avisar por Telegram:", e)


if __name__ == "__main__":
    main()
