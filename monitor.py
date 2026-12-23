"""Monitor oficial SEC EDGAR v3.3 + descubrimiento EFTS + Carril B grandes (G) + niveles + IFRS.
Solo usa la librería estándar (Python 3.9+, probado en 3.12).
Compatible con monitor.yml sin cambios.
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
# nombre: nombre corto para informes/GNews; efts: frase exacta en SEC EFTS
ANCLAS = {
    "NVDA": {"nombre": "Nvidia", "efts": "NVIDIA Corporation"},
    "MSFT": {"nombre": "Microsoft", "efts": "Microsoft Corporation"},
    "AMZN": {"nombre": "Amazon", "efts": "Amazon.com"},
    "AVGO": {"nombre": "Broadcom", "efts": "Broadcom Inc."},
    "MU": {"nombre": "Micron", "efts": "Micron Technology"},
}

# Nivel 1 — CANDIDATAS (≥ 7,0): seguimiento completo (fundamentales, 8-K/6-K, 13D/G, DEF 14A, Form 4, GNews)
CANDIDATAS = {}

# Nivel 2 — VIGILANCIA ALTA (6,0 – 6,5): seguimiento activo de catalizadores + Form 4 / 13D
VIGILANCIA_ALTA = {
    "XE": {"nombre": "X-Energy", "anclas": ["AMZN"], "nota": "6,5/10", "rss": []},
    "WOLF": {"nombre": "Wolfspeed", "anclas": ["MU"], "nota": "6,0/10", "rss": []},
}

# Nivel 3 — VIGILANCIA DÉBIL (4,0 – 5,5): seguimiento ligero (solo 8-K/6-K con banderas materiales o 13D; sin Form 4 ni GNews)
VIGILANCIA_DEBIL = {
    "ELVA": {"nombre": "Electrovaya", "anclas": ["AMZN"], "nota": "4,0/10", "rss": []},
}

# Carril B — GRANDES (> 15.000 M$, clasificación 0–10G): seguimiento de eventos puntuales
# Niveles G: ≥ 7,0G accionable · 5,0G–6,5G radar táctico · < 5,0G archivo
# Solo filings SEC (10-K/Q, 8-K/6-K, 20-F, SC 13D/G, DEF 14A, Form 4), sin GNews por defecto
EVENTOS_GRANDES = {
    # Ej.: "VST": {"nombre": "Vistra", "nota": "ej. 5,5G", "rss": []},
    # Ej.: "STMEF": {"nombre": "STMicroelectronics", "nota": "ej. 6,0G", "rss": []},
}

# Nivel 4 — DESCARTADAS (< 4,0 o fuera de enfoque): silenciadas salvo ítem material nuevo
# - CLNE (1,0/10, CIK 0001368265): waiver de warrants de Amazon de 2021
# - TZIC (0,0/10, CIK 0002101664): spin-off de defensa de KBR sin tesis con MSFT
# - BXDC (6,5/10, CIK 0002100161): excluida por ser REIT inmobiliario apalancado (sale-leaseback con AMZN)
DESCARTADAS_TICKERS = {"TZIC", "CLNE", "BXDC"}
DESCARTADAS_CIKS = {2101664, 1368265, 2100161}
ITEMS_REAPARICION = {"1.01", "1.02", "1.03", "2.01", "2.03", "2.04", "3.02", "4.02"}
ITEMS_GRANDE_CLAVE = {"1.01", "1.02", "1.03", "2.01", "2.03", "2.04", "3.02", "4.02"}

# RSS directos opcionales (GlobeNewswire, Business Wire, IR) para leer cuerpo completo
RSS_EXTRA = []  # ej. [("Infraestructura IA PR", "https://www.globenewswire.com/RssFeed/...")]

MCAP_OBJETIVO_MAX = 10_000   # M$ (referencia orientativa; permite <1B)
MCAP_LIMITE_MAX = 15_000     # M$ (techo blando para marcar fuera de foco)

FORMULARIOS_ANCLA = {"10-K", "10-Q", "8-K", "20-F", "6-K"}
FORMULARIOS_COMPLETO = {
    "10-K", "10-Q", "8-K", "20-F", "6-K",
    "SC 13D", "SC 13D/A", "SC 13G", "SC 13G/A",
    "DEF 14A", "4",
}
FORMULARIOS_DEBIL = {"8-K", "6-K", "SC 13D", "SC 13D/A"}

ITEMS_INTERES_EFTS = {"1.01", "1.02", "1.03", "2.01", "2.03", "2.04", "3.02", "4.02", "7.01", "8.01"}
DIAS = 7
MAX_NOTICIAS = 5
MAX_EFTS_POR_ANCLA = 5
INCLUIR_GNEWS_ANCLAS = True
BUSCAR_TERCEROS_EFTS = True

ESTADO = Path("vistos.json")
INFORME = Path("informe.md")

# Etiquetas US-GAAP (prioritarias) y respaldo IFRS (emisores extranjeros como ELVA)
TAGS_INSTANT = {
    "activos": ["Assets"],
    "caja": ["CashAndCashEquivalentsAtCarryingValue", "Cash", "CashAndCashEquivalents"],
    "inv_cp": [
        "ShortTermInvestments",
        "MarketableSecuritiesCurrent",
        "AvailableForSaleSecuritiesDebtSecuritiesCurrent",
        "AvailableForSaleSecuritiesCurrent",
        "DebtSecuritiesAvailableForSaleCurrent",
        "OtherShortTermInvestments",
        "MarketableSecurities",
        "CurrentFinancialAssets",
        "ShortTermDepositsNotClassifiedAsCashEquivalents",
    ],
    "caja_y_inv_cp": [
        "CashCashEquivalentsAndShortTermInvestments",
        "CashAndShortTermInvestments",
        "CashAndMarketableSecurities",
        "CashEquivalentsAndShortTermInvestments",
    ],
    "caja_restringida": [
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
        "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsIncludingDisposalGroupAndDiscontinuedOperations",
    ],
    "deuda_lp": [
        "LongTermDebtNoncurrent",
        "LongTermDebt",
        "LongTermDebtAndCapitalLeaseObligations",
        "LongTermDebtAndFinanceLeaseObligations",
        "NoncurrentBorrowings",
        "LongtermBorrowings",
    ],
}

TAGS_FLUJO = {
    "ingresos": [
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
        "RevenueFromContractWithCustomerIncludingAssessedTax",
        "Revenue",
        "RevenueFromContractsWithCustomers",
    ],
    "ebit": ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"],
    "cfo": [
        "NetCashProvidedByUsedInOperatingActivities",
        "CashFlowsFromUsedInOperatingActivities",
    ],
    "capex": [
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    ],
    "intereses": [
        "InterestExpense",
        "InterestExpenseDebt",
        "InterestAndDebtExpense",
        "InterestExpenseNonoperating",
        "FinanceCosts",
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

# ─── PATRONES DE FILTRADO Y BANDERAS v3.3 ────────────────────────────────────
PATRON_SUFIJO_EXCLUIDO = re.compile(r"-(WT|WS|U|UN|R)$", re.I)

PATRON_RUIDO = re.compile(
    r"\b(motley fool|24/7 wall st|investorplace|zacks|tipranks|simply wall st|"
    r"marketbeat|insider monkey|gurufocus|defense world|americanbankingnews|"
    r"newsbreak|traders union|overclocking|"
    r"could be worth|price prediction|favorite stocks|top stocks|"
    r"stocks to buy|should you buy|if you invested|millionaire|"
    r"why .+ stock|here's why|better buy|wall street says)\b",
    re.I,
)
PATRON_ADMIN_EFTS = re.compile(
    r"\b(scheme booklet|redomiciliation|redomicile|change of domicile)\b",
    re.I,
)
PATRON_EVENTO_GRANDE = re.compile(
    r"\b(spin-?off|spinoff|separation|divestiture|tender offer|"
    r"accelerated share repurchase|share repurchase|special dividend|"
    r"final investment decision|\bfid\b|joint venture|merger|acquisition|"
    r"bankruptcy|restructuring|termination|"
    r"multi-?billion|commercial agreement|supply agreement|warrant agreement|"
    r"strategic (?:agreement|collaboration|engagement))\b",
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

PATRON_SOCIO_TICKER = re.compile(
    r"\((?:Nasdaq|NYSE|NYSE American|NYSE Arca|ASX|TSX|LSE|OTCQX)\s*:\s*([A-Z0-9.\-]{1,6})\)",
    re.I,
)

BANDERAS_FUERTES = [
    ("premium", r"\bpremium\b"),
    ("above VWAP", r"\babove\s+(?:the\s+)?vwap\b"),
    ("non-refundable", r"\b(non-refundable|not\s+be\s+entitled\s+to\s+a\s+refund)\b"),
    ("OSC / DoW", r"\b(office\s+of\s+strategic\s+capital|department\s+of\s+war)\b"),
    ("delayed draw", r"\bdelayed\s+draw\b"),
    ("redeem notes", r"\b(redeem|redemption).{0,40}senior\s+secured\s+notes\b"),
    ("take-or-pay", r"\btake-or-pay\b"),
    ("prepayment", r"\bprepayment\b"),
    ("minimum purchase", r"\bminimum\s+purchase\b"),
    ("exclusivity", r"\bexclusiv(e|ity)\b"),
]

BANDERAS_CAUTELA = [
    ("pre-funded warrant", r"\bpre-funded\s+warrant"),
    ("waiver/vesting", r"\b(waiver|vesting\s+events?)\b"),
    ("feasibility", r"\bfeasibility\s+determination\b"),
    ("FID", r"\bfinal\s+investment\s+decision\b"),
    ("binding PO", r"\bbinding\s+purchase\s+order\b"),
    ("ownership cap", r"\b(beneficial\s+ownership.{0,30}(4\.99|9\.99|19\.99)%|(4\.99|9\.99|19\.99)%\s+(?:cap|blocker))\b"),
    ("lock-up", r"\block-?up\b"),
    ("board/observer", r"\b(board\s+seat|board\s+observer)\b"),
    ("registration rights", r"\bregistration\s+rights\b"),
    ("termination for convenience", r"\btermination\s+for\s+convenience\b"),
    ("warrant", r"\bwarrants?\b"),
    ("related party", r"\brelated\s+part(y|ies)\b"),
    ("non-cash charge", r"\bnon-cash\s+charge\b"),
    ("SBC", r"\bstock-based\s+compensation\b"),
    ("restricted cash", r"\brestricted\s+cash\b"),
]

BANDERAS_CONTROL = [
    ("Fundamental Transaction", r"\bfundamental\s+transaction\b"),
    ("voting power >50%", r"\b(voting\s+power|more\s+than\s+(?:fifty\s+percent|50%))\b"),
    ("CFIUS / foreign person", r"\b(cfius|foreign\s+person)\b"),
]

STOPWORDS_TITULO = {
    "the", "and", "for", "with", "that", "from", "this", "into", "over",
    "after", "about", "amid", "says", "said", "will", "stock", "shares",
    "inc", "corp", "ltd", "new", "deal", "report", "news",
}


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


def sec_bytes(url, pausa=0.25, accept="*/*"):
    contacto = os.environ["SEC_CONTACT"]
    return descargar(url, f"monitor-personal {contacto}", pausa=pausa, accept=accept)


def sec(url, pausa=0.25):
    return json.loads(sec_bytes(url, pausa=pausa, accept="application/json"))


def _normalizar_items(items):
    """Normaliza el campo items de SEC submissions/EFTS (puede venir como str o lista)."""
    if not items:
        return []
    if isinstance(items, str):
        return [x.strip() for x in re.split(r"[,;\s]+", items) if x.strip()]
    salida = []
    for it in items:
        if isinstance(it, str):
            salida.extend(x.strip() for x in re.split(r"[,;\s]+", it) if x.strip())
        elif it is not None:
            salida.append(str(it).strip())
    return salida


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


# ─── ESCÁNER DE BANDERAS Y SOCIOS OCULTOS ─────────────────────────────────────
def escanear_banderas(texto):
    if not texto:
        return []
    salida = []
    for icono, lista in (("🟢", BANDERAS_FUERTES), ("🟡", BANDERAS_CAUTELA), ("🔴", BANDERAS_CONTROL)):
        encontradas = [eti for eti, pat in lista if re.search(pat, texto, re.I)]
        if encontradas:
            salida.append(f"{icono} " + ", ".join(encontradas))
    return salida


def detectar_socios_cotizados(texto, excluir_tickers=None):
    if not texto:
        return []
    excluir = {t.upper() for t in (excluir_tickers or set()) if t}
    vistos = set()
    socios = []
    for m in PATRON_SOCIO_TICKER.finditer(texto):
        t = m.group(1).upper().strip(".")
        if t and t not in excluir and t not in vistos and not PATRON_SUFIJO_EXCLUIDO.search(t):
            vistos.add(t)
            socios.append(t)
    return socios


def deduplicar_noticias(items, umbral=0.55):
    def tokens(titulo):
        palabras = re.findall(r"[a-z0-9]{3,}", titulo.lower())
        return {w for w in palabras if w not in STOPWORDS_TITULO}

    unicas = []
    vistas_tok = []
    for it in items:
        tok = tokens(it["titulo"])
        duplicado = False
        if tok:
            for prev in vistas_tok:
                union = tok | prev
                if union and (len(tok & prev) / len(union)) >= umbral:
                    duplicado = True
                    break
        if not duplicado:
            unicas.append(it)
            if tok:
                vistas_tok.append(tok)
    return unicas


# ─── DATOS OFICIALES SEC EDGAR (XBRL: US-GAAP + RESCATE IFRS) ─────────────────
def _combinar_taxonomias(facts):
    """Combina us-gaap (prioridad) con ifrs-full como respaldo para emisores extranjeros."""
    combinado = {}
    for tax in ("ifrs-full", "us-gaap"):
        for tag, val in facts.get(tax, {}).items():
            combinado[tag] = val
    return combinado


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


def _flujo_en_periodo(gaap, etiquetas, start, end, preferir_no_cero=False):
    """Busca el dato de flujo exactamente alineado con (start, end) para evitar mezclas de periodo."""
    cands = [
        (f, tag, idx, moneda)
        for idx, tag in enumerate(etiquetas)
        for f, _, _, moneda in _filas_unidad(gaap, [tag])
        if f.get("start") == start and f.get("end") == end
    ]
    if not cands:
        return None
    f, tag, _, moneda = max(
        cands,
        key=lambda x: (
            (abs(x[0]["val"]) > 0) if preferir_no_cero else True,
            x[0].get("filed", ""),
            -x[2],
        ),
    )
    dias = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
    return {
        "val": f["val"],
        "start": start,
        "end": end,
        "dias": dias,
        "filed": f.get("filed", ""),
        "tag": tag,
        "moneda": moneda,
    }


def _deuda_cp(gaap):
    """Evalúa todos los tags de deuda c/p y devuelve el corte más reciente sin atascarse en DebtCurrent viejo."""
    d_std = _ultimo_instante(gaap, ["DebtCurrent", "CurrentBorrowings", "ShortTermDebt"])
    stb = _ultimo_instante(
        gaap,
        ["ShortTermBorrowings", "ShorttermBorrowings", "NotesPayableCurrent", "CommercialPaper"],
    )
    ltd_c = _ultimo_instante(
        gaap,
        ["LongTermDebtCurrent", "CurrentPortionOfLongTermDebt", "CurrentPortionOfLongtermBorrowings"],
    )
    comp = None
    if stb and ltd_c and stb["end"] == ltd_c["end"] and stb["moneda"] == ltd_c["moneda"]:
        comp = {
            "val": stb["val"] + ltd_c["val"],
            "end": stb["end"],
            "filed": max(stb["filed"], ltd_c["filed"]),
            "tag": f"{stb['tag']}+{ltd_c['tag']}",
            "moneda": stb["moneda"],
        }
    else:
        disponibles = [x for x in (stb, ltd_c) if x]
        comp = max(disponibles, key=lambda x: (x["end"], x["filed"])) if disponibles else None
    cands = [x for x in (d_std, comp) if x]
    return max(cands, key=lambda x: (x["end"], x["filed"])) if cands else None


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
    """Obtiene acciones en circulación con respaldo de acciones medias ponderadas e IFRS."""
    fuentes_primarias = [
        ("dei", "EntityCommonStockSharesOutstanding"),
        ("us-gaap", "CommonStockSharesOutstanding"),
        ("us-gaap", "SharesOutstanding"),
        ("ifrs-full", "NumberOfSharesIssued"),
    ]
    fuentes_respaldo = [
        ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic"),
        ("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding"),
        ("ifrs-full", "WeightedAverageShares"),
    ]

    def _recoger(lista_fuentes):
        filas = []
        for idx, (tax, tag) in enumerate(lista_fuentes):
            for f in facts.get(tax, {}).get(tag, {}).get("units", {}).get("shares", []):
                if "end" in f and f.get("val", 0) > 0:
                    filas.append((f, tag, idx))
        return filas

    filas = _recoger(fuentes_primarias)
    es_respaldo = False
    if not filas:
        filas = _recoger(fuentes_respaldo)
        es_respaldo = True
    if not filas:
        return None

    actual_f, tag, _ = max(filas, key=lambda x: (x[0]["end"], x[0].get("filed", ""), -x[2]))
    end_act = date.fromisoformat(actual_f["end"])
    previos = []
    for f, _, _ in filas:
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
    return {
        "val": actual_f["val"],
        "end": actual_f["end"],
        "tag": tag,
        "dilucion_1a": dilucion,
        "es_respaldo": es_respaldo,
    }


def _fmt_m(d):
    if not d:
        return "s/d"
    pref = "" if d["moneda"] == "USD" else f"{d['moneda']} "
    vm = d["val"] / 1e6
    if 0 < abs(vm) < 1.0:
        return f"{pref}{vm:,.2f} M$"
    return f"{pref}{vm:,.0f} M$"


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


def estimar_mcap_rapida(ticker, cik):
    try:
        px, cur = precio_orientativo(ticker)
        hh = sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
        acc_info = _obtener_acciones(hh.get("facts", {}))
        if acc_info and cur == "USD":
            mcap_m = px * acc_info["val"] / 1e6
            return mcap_m, f"{mcap_m:,.0f} M$ ({clasificar_mcap(mcap_m)})"
    except Exception:
        pass
    return None, "s/d"


def _calcular_liquidez(inst, ref_bal):
    """Calcula liquidez total rescatando combo caja+inv. c/p y, como último recurso, caja con restringida."""
    caja = inst["caja"]
    inv_cp = inst["inv_cp"]
    caja_y_inv = inst["caja_y_inv_cp"]
    caja_restr = inst.get("caja_restringida")

    caja_ok = bool(caja and not _es_desfasado(caja["end"], ref_bal))
    inv_ok = bool(inv_cp and not _es_desfasado(inv_cp["end"], ref_bal))
    combo_ok = bool(caja_y_inv and not _es_desfasado(caja_y_inv["end"], ref_bal))
    restr_ok = bool(caja_restr and not _es_desfasado(caja_restr["end"], ref_bal))

    if combo_ok and (not inv_ok):
        liquidez_tot = caja_y_inv["val"]
        if caja_ok and caja_y_inv["moneda"] == caja["moneda"] and caja_y_inv["val"] >= caja["val"]:
            inv_derivada = {
                "val": caja_y_inv["val"] - caja["val"],
                "end": caja_y_inv["end"],
                "moneda": caja_y_inv["moneda"],
            }
            caja_txt = f"{_fmt_m(caja)} + {_fmt_m(inv_derivada)} inv. (combo)"
        else:
            caja_txt = f"{_fmt_m(caja_y_inv)} (caja+inv. c/p)"
        return liquidez_tot, caja_txt, True, caja_ok, False

    if (not caja_ok) and (not combo_ok) and restr_ok:
        liquidez_tot = caja_restr["val"] + (inv_cp["val"] if inv_ok else 0)
        caja_txt = f"{_fmt_m(caja_restr)} (incl. restr.)" + (f" + {_fmt_m(inv_cp)} inv." if inv_ok else "")
        return liquidez_tot, caja_txt, False, True, True

    liquidez_tot = (caja["val"] if caja_ok else 0) + (inv_cp["val"] if inv_ok else 0)
    if inv_ok:
        caja_txt = f"{_fmt_m(caja)} + {_fmt_m(inv_cp)} inv."
    elif inv_cp:
        caja_txt = f"{_fmt_m(caja)} (+ {_fmt_m(inv_cp)} inv. {inv_cp['end']})"
    else:
        caja_txt = _fmt_m(caja)
    return liquidez_tot, caja_txt, False, caja_ok, False


def snapshot_oficial(ticker, nombre, rol, cik):
    h = sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
    facts = h.get("facts", {})
    gaap = _combinar_taxonomias(facts)

    inst = {k: _ultimo_instante(gaap, tags) for k, tags in TAGS_INSTANT.items()}
    inst["deuda_cp"] = _deuda_cp(gaap)

    ing = _ultimo_flujo(gaap, TAGS_FLUJO["ingresos"])
    ebit = (
        _flujo_en_periodo(gaap, TAGS_FLUJO["ebit"], ing["start"], ing["end"])
        if ing
        else None
    ) or _ultimo_flujo(gaap, TAGS_FLUJO["ebit"])
    cfo = _ultimo_flujo(gaap, TAGS_FLUJO["cfo"])
    capex = (
        _flujo_en_periodo(gaap, TAGS_FLUJO["capex"], cfo["start"], cfo["end"])
        if cfo
        else None
    ) or _ultimo_flujo(gaap, TAGS_FLUJO["capex"])
    inter = (
        _flujo_en_periodo(gaap, TAGS_FLUJO["intereses"], ebit["start"], ebit["end"], preferir_no_cero=True)
        if ebit
        else None
    ) or _ultimo_flujo(gaap, TAGS_FLUJO["intereses"], preferir_no_cero=True)

    acciones = _obtener_acciones(facts)

    fechas_bal = [x["end"] for x in inst.values() if x]
    ref_bal = max(fechas_bal) if fechas_bal else None
    alertas = []
    if not facts.get("us-gaap") and facts.get("ifrs-full"):
        alertas.append("XBRL IFRS (emisor extranjero)")

    liquidez_tot, caja_txt, uso_combo_liquidez, caja_ok, uso_restringida = _calcular_liquidez(inst, ref_bal)
    if uso_restringida:
        alertas.append("Caja incluye restringida (respaldo XBRL)")

    for clave, eti in (("caja", "Caja"), ("inv_cp", "Inv. c/p"), ("deuda_cp", "Deuda c/p"), ("deuda_lp", "Deuda l/p")):
        if clave == "inv_cp" and uso_combo_liquidez:
            continue
        if clave == "caja" and uso_restringida:
            continue
        if inst[clave] and _es_desfasado(inst[clave]["end"], ref_bal):
            alertas.append(f"{eti} desfasada ({inst[clave]['end']} vs {ref_bal}) [{inst[clave]['tag']}]")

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
        if inter["val"] <= 0:
            cob_txt = "n/a (0)"
        elif inter["val"] < 500_000 and inter["moneda"] == "USD":
            cob_txt = "n/a (<0.5M$)"
        else:
            ratio = ebit["val"] / inter["val"]
            cob_txt = ">500×" if ratio > 500 else f"{ratio:.1f}×"

    dcp, dlp = inst["deuda_cp"], inst["deuda_lp"]
    dcp_ok = dcp and not _es_desfasado(dcp["end"], ref_bal)
    dlp_ok = dlp and not _es_desfasado(dlp["end"], ref_bal)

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

    if deuda_tot is not None and (caja_ok or uso_combo_liquidez):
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

    if acciones and acciones.get("es_respaldo"):
        alertas.append(f"Acciones estimadas vía {acciones['tag']}")
    if acciones and acciones["dilucion_1a"] is not None and acciones["dilucion_1a"] >= 5.0:
        alertas.append(f"Dilución 1a alta (+{acciones['dilucion_1a']:.1f}%)")
    if mcap_m is not None and mcap_m < 1_000:
        alertas.append("Small/Micro (<1B)")

    return {
        "rol": rol,
        "ticker": ticker,
        "nombre": nombre,
        "ref_bal": ref_bal or "s/d",
        "precio": precio,
        "precio_txt": f"{precio:,.2f} {moneda_px}" if precio is not None else "s/d",
        "mcap_m": mcap_m,
        "mcap_txt": f"{mcap_m:,.0f} M$" if mcap_m is not None else "s/d",
        "rango": clasificar_mcap(mcap_m),
        "ing_txt": f"{_fmt_m(ing)} ({_etiqueta_duracion(ing['dias'])})" if ing else "s/d",
        "ebit_txt": f"{_fmt_m(ebit)} ({margen_ebit})" if ebit else "s/d",
        "cfo_txt": f"{_fmt_m(cfo)} ({_etiqueta_duracion(cfo['dias'])})" if cfo else "s/d",
        "fcf_txt": fcf_txt,
        "caja_txt": caja_txt,
        "deuda_txt": (
            f"l/p: {_fmt_m(dlp)}"
            + (f" ({dlp['end']})" if dlp and _es_desfasado(dlp["end"], ref_bal) else "")
            + f" / c/p: {_fmt_m(dcp)}"
            + (f" ({dcp['end']})" if dcp and _es_desfasado(dcp["end"], ref_bal) else "")
        ),
        "deuda_neta_txt": deuda_neta_txt,
        "int_txt": f"{_fmt_m(inter)} (cob: {cob_txt})" if inter else "s/d",
        "dil_txt": (
            f"{acciones['dilucion_1a']:+.1f}%"
            if acciones and acciones["dilucion_1a"] is not None
            else "s/d"
        ),
        "alertas": alertas,
    }


# ─── LECTURA PROFUNDA DE INFORMES SEC (8-K / 6-K / SC 13D / FORM 4) ──────────
def _descargar_texto_sec(url, max_bytes=1_800_000):
    crudo = sec_bytes(url, pausa=0.25)
    if len(crudo) > max_bytes:
        return ""
    parser = ExtractorTexto(solo_parrafos=False)
    parser.feed(crudo.decode("utf-8", errors="replace"))
    return parser.texto()


def _recortar_texto(texto, max_chars=2000, keyword=None, patron_inicio=None):
    if not texto:
        return ""
    plano = re.sub(r"\s+", " ", texto).strip()
    if keyword:
        m_kw = re.search(re.escape(keyword), plano, re.I)
        if m_kw:
            ini = max(0, m_kw.start() - min(350, max_chars // 4))
            fin = min(len(plano), ini + max_chars)
            pref = "…" if ini > 0 else ""
            suf = "…" if fin < len(plano) else ""
            return f"{pref}{plano[ini:fin].strip()}{suf}"
    if patron_inicio:
        m = re.search(patron_inicio, plano, re.I)
        if m and m.start() < len(plano) - 100:
            plano = plano[m.start():]
    return plano[:max_chars] + ("…" if len(plano) > max_chars else "")


def extraer_detalle_filing(cik, acc, primary_doc, keyword=None, es_13d=False, excluir_tickers=None):
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
    exhibit_99 = None
    anexos_contrato = []
    try:
        idx = sec(base + "index.json", pausa=0.2)
        for it in idx.get("directory", {}).get("item", []):
            nombre = it.get("name", "")
            low = nombre.lower()
            if low == primary_doc.lower() or not low.endswith((".htm", ".html", ".txt")):
                continue
            size = int(it.get("size") or 0) if str(it.get("size") or "").isdigit() else 0
            if size >= 1_500_000:
                continue
            if not exhibit_99 and re.search(r"(99[-_.]?1|press|release)", low):
                exhibit_99 = base + nombre
            elif len(anexos_contrato) < 2 and re.search(r"(ex[-_.]?(10|4)[-_.]?\d|ex10|ex4)", low):
                anexos_contrato.append((nombre, base + nombre))
    except Exception:
        pass

    textos_escaneo = []
    extracto = ""
    try:
        url_obj = exhibit_99 or (base + primary_doc if primary_doc.lower().endswith((".htm", ".html", ".txt")) else None)
        if url_obj:
            txt_princ = _descargar_texto_sec(url_obj)
            if txt_princ:
                textos_escaneo.append(txt_princ)
                if es_13d:
                    extracto = _recortar_texto(
                        txt_princ,
                        max_chars=1500,
                        patron_inicio=r"\bItem\s+4\.?\s+Purpose\s+of\s+Transaction\b",
                    )
                else:
                    extracto = _recortar_texto(
                        txt_princ,
                        max_chars=2000,
                        keyword=keyword,
                        patron_inicio=r"\bItem\s+[1-9]\.\d{2}\b",
                    )
        if exhibit_99 and primary_doc.lower().endswith((".htm", ".html", ".txt")):
            txt_8k = _descargar_texto_sec(base + primary_doc, max_bytes=600_000)
            if txt_8k:
                textos_escaneo.append(txt_8k)
                if keyword and keyword.lower() not in extracto.lower() and keyword.lower() in txt_8k.lower():
                    extracto = _recortar_texto(txt_8k, max_chars=2000, keyword=keyword)
        for _, u_anexo in anexos_contrato:
            txt_ax = _descargar_texto_sec(u_anexo, max_bytes=1_000_000)
            if txt_ax:
                textos_escaneo.append(txt_ax)
    except Exception:
        pass

    combinado = "\n".join(textos_escaneo)
    banderas = escanear_banderas(combinado)
    socios = detectar_socios_cotizados(combinado, excluir_tickers=excluir_tickers)
    return {
        "extracto": extracto,
        "exhibit_url": exhibit_99,
        "anexos": anexos_contrato,
        "banderas": banderas,
        "socios": socios,
    }


def analizar_form4_xml(xml_bytes, precio_actual=None):
    root = ET.fromstring(xml_bytes)

    def _txt(elem, path):
        el = elem.find(path)
        return (el.text or "").strip() if el is not None else ""

    nombre = _txt(root, ".//reportingOwner/reportingOwnerId/rptOwnerName") or "Insider"
    titulo = _txt(root, ".//reportingOwner/reportingOwnerRelationship/officerTitle")
    es_directivo = _txt(root, ".//reportingOwner/reportingOwnerRelationship/isOfficer") in ("1", "true", "True")
    es_ceo_cfo = bool(re.search(r"\b(ceo|cfo|chief executive|chief financial|president)\b", titulo, re.I))
    plan_10b5 = _txt(root, ".//aff10b5One") in ("1", "true", "True")

    ventas_acc, ventas_val = 0.0, 0.0
    compras_acc, compras_val = 0.0, 0.0
    for tx in root.findall(".//nonDerivativeTable/nonDerivativeTransaction"):
        code = _txt(tx, ".//transactionCoding/transactionCode").upper()
        try:
            acc = float(_txt(tx, ".//transactionAmounts/transactionShares/value") or 0)
            px = float(_txt(tx, ".//transactionAmounts/transactionPricePerShare/value") or 0)
        except ValueError:
            continue
        if code == "S":
            ventas_acc += acc
            ventas_val += acc * px
        elif code == "P":
            compras_acc += acc
            compras_val += acc * px

    strikes = []
    for tx in root.findall(".//derivativeTable/derivativeTransaction"):
        try:
            st = float(_txt(tx, ".//conversionOrExercisePrice/value") or 0)
            if st > 0:
                strikes.append(st)
        except ValueError:
            continue
    strike_medio = (sum(strikes) / len(strikes)) if strikes else None

    partes = []
    alerta_venta = False
    if ventas_acc > 0:
        px_med = ventas_val / ventas_acc if ventas_val > 0 else 0
        etiqueta_plan = "con 10b5-1" if plan_10b5 else "⚠️ SIN 10b5-1"
        if es_ceo_cfo and not plan_10b5:
            alerta_venta = True
        partes.append(f"Venta (Code S) {ventas_acc:,.0f} acc. @ ${px_med:,.2f} ({etiqueta_plan})")
    if compras_acc > 0:
        px_med = compras_val / compras_acc if compras_val > 0 else 0
        partes.append(f"Compra (Code P) {compras_acc:,.0f} acc. @ ${px_med:,.2f}")
    if strike_medio is not None:
        comp = f" vs precio ${precio_actual:,.2f}" if precio_actual else ""
        partes.append(f"Strike medio opciones: ${strike_medio:,.2f}{comp}")

    if not partes:
        return None
    rol_txt = titulo if titulo else ("Officer" if es_directivo else "Insider/Director")
    prefijo = "🚨 **ALERTA INSIDER (CEO/CFO sin 10b5-1):** " if alerta_venta else "Form 4: "
    return f"{prefijo}{nombre} ({rol_txt}) — " + " · ".join(partes)


def resumen_form4(cik, acc, primary_doc, precio_actual=None):
    xml_doc = primary_doc.split("/")[-1]
    if not xml_doc.lower().endswith(".xml"):
        return None
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{xml_doc}"
    try:
        return analizar_form4_xml(sec_bytes(url, pausa=0.2), precio_actual=precio_actual)
    except Exception:
        return None


def informes_recientes(cik, limite, formularios):
    r = sec(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")["filings"]["recent"]
    items_lista = r.get("items") or [[] for _ in r["accessionNumber"]]
    salida = []
    for acc, form, fecha, doc, items in zip(
        r["accessionNumber"], r["form"], r["filingDate"], r["primaryDocument"], items_lista
    ):
        if form in formularios and fecha >= limite.date().isoformat():
            url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/{doc}"
            salida.append((acc, form, fecha, doc, _normalizar_items(items), url))
    return salida


# ─── DESCUBRIMIENTO EFTS (TERCEROS QUE CITAN A LAS ANCLAS) ────────────────────
def _consultar_efts_bloque(frase_exacta, forms, desde, hasta):
    q = urllib.parse.quote(f'"{frase_exacta}"')
    url = (
        f"https://efts.sec.gov/LATEST/search-index?q={q}"
        f"&forms={forms}&dateRange=custom&startdt={desde}&enddt={hasta}"
    )
    return sec(url, pausa=0.8)


def descubrir_efts(frase_exacta, anchor_cik, cik_a_ticker, limite, vistos):
    desde = limite.date().isoformat()
    hasta = datetime.now(timezone.utc).date().isoformat()
    hits = []
    try:
        hits = _consultar_efts_bloque(frase_exacta, "8-K,6-K", desde, hasta).get("hits", {}).get("hits", [])
    except urllib.error.HTTPError as e:
        if e.code == 500:
            for f_ind in ("8-K", "6-K"):
                try:
                    time.sleep(2.0)
                    hits.extend(
                        _consultar_efts_bloque(frase_exacta, f_ind, desde, hasta).get("hits", {}).get("hits", [])
                    )
                except Exception:
                    pass
        else:
            raise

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
        items = set(_normalizar_items(src.get("items")))
        form = src.get("form", "")
        if form == "8-K" and items and not (items & ITEMS_INTERES_EFTS):
            continue
        cik_emp = ciks_hit[0]
        ticker = cik_a_ticker.get(cik_emp, "")
        if ticker and PATRON_SUFIJO_EXCLUIDO.search(ticker):
            continue
        vistos_local.add(adsh)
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
    return deduplicar_noticias(items)


def noticias_gnews(consulta, limite, ya_formateada=False):
    raw_q = (
        consulta
        if ya_formateada
        else f'"{consulta}" (agreement OR supplier OR contract OR partnership OR investment OR offering OR 8-K)'
    )
    q = urllib.parse.quote(raw_q)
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


SYNC_FILE = Path("sync_monitores.json")


def sincronizar_desde_json(vertical):
    """Sincroniza niveles y descartadas desde sync_monitores.json preservando metadatos locales."""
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
    for grupo in (ANCLAS, CANDIDATAS, VIGILANCIA_ALTA, VIGILANCIA_DEBIL, EVENTOS_GRANDES):
        for t, cfg in grupo.items():
            meta[t.upper()] = dict(cfg)

    def _construir_cfg(item):
        t = item["ticker"].upper()
        base = dict(meta.get(t, {}))
        base["nombre"] = item.get("nombre") or base.get("nombre") or t
        if item.get("nota"):
            base["nota"] = item["nota"]
        base.setdefault("rss", [])
        return base

    for item in v.get("ANCLAS", []):
        t = item["ticker"].upper()
        if t not in ANCLAS:
            base = dict(meta.get(t, {}))
            base["nombre"] = item.get("nombre") or base.get("nombre") or t
            base.setdefault("efts", base["nombre"])
            ANCLAS[t] = base

    CANDIDATAS.clear()
    VIGILANCIA_ALTA.clear()
    VIGILANCIA_DEBIL.clear()

    for item in v.get("CANDIDATAS", []):
        t = item["ticker"].upper()
        if t not in ANCLAS:
            CANDIDATAS[t] = _construir_cfg(item)

    for item in v.get("VIGILANCIA_ALTA", []):
        t = item["ticker"].upper()
        if t not in ANCLAS:
            VIGILANCIA_ALTA[t] = _construir_cfg(item)

    for item in v.get("VIGILANCIA_DEBIL", []):
        t = item["ticker"].upper()
        if t not in ANCLAS:
            VIGILANCIA_DEBIL[t] = _construir_cfg(item)

    for item in v.get("PENDIENTE", []):
        t = item["ticker"].upper()
        rol = (item.get("rol") or "").upper()
        if rol == "COLA" or t in ANCLAS:
            continue
        if rol in ("DIRECTA", "ASOCIADA") or t in meta:
            VIGILANCIA_ALTA[t] = _construir_cfg(item)

    for item in v.get("DESCARTADAS", []):
        t = item["ticker"].upper()
        DESCARTADAS_TICKERS.add(t)
        cik_txt = str(item.get("cik_o_slug") or "").strip()
        if cik_txt.isdigit():
            DESCARTADAS_CIKS.add(int(cik_txt))
        CANDIDATAS.pop(t, None)
        VIGILANCIA_ALTA.pop(t, None)
        VIGILANCIA_DEBIL.pop(t, None)

    return data.get("generado")


# ─── FLUJO PRINCIPAL ──────────────────────────────────────────────────────────
def main():
    sync_fecha = sincronizar_desde_json("NASDAQ100")
    vistos = set(json.loads(ESTADO.read_text(encoding="utf-8"))) if ESTADO.exists() else set()
    limite = datetime.now(timezone.utc) - timedelta(days=DIAS)

    raw_tickers = sec("https://www.sec.gov/files/company_tickers.json")
    ciks = {x["ticker"].upper(): int(x["cik_str"]) for x in raw_tickers.values()}
    cik_a_ticker = {int(x["cik_str"]): x["ticker"].upper() for x in raw_tickers.values()}
    tickers_conocidos = (
        set(ANCLAS.keys())
        | set(CANDIDATAS.keys())
        | set(VIGILANCIA_ALTA.keys())
        | set(VIGILANCIA_DEBIL.keys())
        | set(EVENTOS_GRANDES.keys())
    )
    gnews_por_ticker = {t.upper(): cfg.get("gnews") for t, cfg in ANCLAS.items()}

    todas = []
    for t, cfg in ANCLAS.items():
        todas.append((t.upper(), cfg["nombre"], cfg["efts"], "Ancla", "ancla", []))
    for t, cfg in CANDIDATAS.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        todas.append((t.upper(), cfg["nombre"], cfg["nombre"], f"Candidata{nota}", "candidata", cfg.get("rss", [])))
    for t, cfg in VIGILANCIA_ALTA.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        todas.append((t.upper(), cfg["nombre"], cfg["nombre"], f"Vig. alta{nota}", "vig_alta", cfg.get("rss", [])))
    for t, cfg in VIGILANCIA_DEBIL.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        todas.append((t.upper(), cfg["nombre"], cfg["nombre"], f"Vig. débil{nota}", "vig_debil", cfg.get("rss", [])))
    for t, cfg in EVENTOS_GRANDES.items():
        nota = f" {cfg['nota']}" if cfg.get("nota") else ""
        todas.append((t.upper(), cfg["nombre"], cfg["nombre"], f"Grande{nota}", "grande", cfg.get("rss", [])))

    filas_tabla = []
    secciones_emp = []
    hallazgos_efts = []
    hallazgos_grandes = []
    socios_detectados_global = {}  # ticker -> (origen, rango_txt)
    errores_globales = []
    conteo_novedades = 0

    def registrar_socios(lista_socios, origen):
        etiquetas = []
        for s_t in lista_socios:
            if s_t not in socios_detectados_global:
                s_cik = ciks.get(s_t)
                rango = estimar_mcap_rapida(s_t, s_cik)[1] if s_cik else "fuera de SEC / no USD"
                socios_detectados_global[s_t] = (origen, rango)
            etiquetas.append(f"`{s_t}` ({socios_detectados_global[s_t][1]})")
        return etiquetas

    for ticker, nombre, efts_frase, rol_eti, nivel, rss_lista in todas:
        bloque = []
        cik = ciks.get(ticker)
        if cik is None:
            bloque.append(f"- ERROR: ticker `{ticker}` no encontrado en SEC EDGAR.")
            secciones_emp.append(f"## {nombre} ({ticker} — {rol_eti})\n" + "\n".join(bloque))
            continue

        # 1) Foto oficial de la empresa
        precio_actual = None
        try:
            snap = snapshot_oficial(ticker, nombre, rol_eti, cik)
            precio_actual = snap.get("precio")
            filas_tabla.append(snap)
            if snap["alertas"]:
                bloque.append("- **Alertas oficiales:** " + " · ".join(snap["alertas"]))
        except Exception as e:
            errores_globales.append(f"XBRL {ticker}: {e}")
            bloque.append(f"- ERROR en métricas oficiales SEC: {e}")

        # 2) Informes nuevos SEC + lectura profunda + SC 13D/13G + Form 4 según nivel
        if nivel == "ancla":
            forms_obj = FORMULARIOS_ANCLA
        elif nivel == "vig_debil":
            forms_obj = FORMULARIOS_DEBIL
        else:
            forms_obj = FORMULARIOS_COMPLETO

        try:
            nuevos = [x for x in informes_recientes(cik, limite, forms_obj) if x[0] not in vistos]
            for acc, form, fecha, doc, items, url in nuevos:
                if form == "4":
                    info_f4 = resumen_form4(cik, acc, doc, precio_actual=precio_actual)
                    if info_f4:
                        bloque.append(f"- {fecha} [{form}]({url}) — {info_f4}")
                    vistos.add(acc)
                    continue

                det = None
                if form in ("8-K", "6-K") or form.startswith("SC 13D"):
                    det = extraer_detalle_filing(
                        cik,
                        acc,
                        doc,
                        keyword=None,
                        es_13d=form.startswith("SC 13D"),
                        excluir_tickers=tickers_conocidos | {ticker},
                    )

                # En vigilancia débil solo se reportan 8-K/6-K con banderas materiales, ítems clave o SC 13D
                if nivel == "vig_debil" and not form.startswith("SC 13D"):
                    tiene_banderas = bool(det and det["banderas"])
                    tiene_item_clave = bool(set(items) & ITEMS_INTERES_EFTS)
                    if not (tiene_banderas or tiene_item_clave):
                        vistos.add(acc)
                        continue

                etiquetas_item = ", ".join(f"{it} ({ITEMS_8K.get(it, 'otro')})" for it in items)
                extra_item = f" — Items: {etiquetas_item}" if etiquetas_item else ""
                tag_13 = (
                    " [ESTRATEGIA / 13D]"
                    if form.startswith("SC 13D")
                    else (" [pasivo / 13G]" if form.startswith("SC 13G") else "")
                )
                bloque.append(f"- **Informe oficial:** {fecha} [{form}]({url}){tag_13}{extra_item}")

                if det:
                    if det["exhibit_url"]:
                        bloque.append(f"  - Anexo comunicado: [EX-99.1 / release]({det['exhibit_url']})")
                    if det["banderas"]:
                        bloque.append("  - **Banderas:** " + " | ".join(det["banderas"]))
                    if det["socios"]:
                        soc_txt = registrar_socios(det["socios"], f"{ticker} {form} ({fecha})")
                        bloque.append("  - **Socios cotizados citados:** " + ", ".join(soc_txt))
                    if det["extracto"]:
                        bloque.append(f"  - Extracto oficial: {det['extracto']}")
                vistos.add(acc)
        except Exception as e:
            bloque.append(f"- ERROR en informes SEC: {e}")

        # 3) Descubrimiento EFTS de terceras empresas citando a las anclas
        if BUSCAR_TERCEROS_EFTS and nivel == "ancla":
            try:
                hits = descubrir_efts(efts_frase, cik, cik_a_ticker, limite, vistos)
                for h in hits:
                    items_hit = set(h["items"])
                    es_descartada = (h["ticker"] in DESCARTADAS_TICKERS) or (h["cik"] in DESCARTADAS_CIKS)
                    if es_descartada and h["form"] == "8-K" and not (items_hit & ITEMS_REAPARICION):
                        vistos.add(h["clave"])
                        continue

                    etiquetas_item = ", ".join(f"{it} ({ITEMS_8K.get(it, 'otro')})" for it in h["items"])
                    mcap_m, rango_txt = None, "s/d"
                    if h["ticker"]:
                        mcap_m, rango_txt = estimar_mcap_rapida(h["ticker"], h["cik"])
                    det = {"extracto": "", "banderas": [], "socios": []}
                    if h["doc"]:
                        try:
                            det = extraer_detalle_filing(
                                h["cik"],
                                h["adsh"],
                                h["doc"],
                                keyword=nombre,
                                excluir_tickers=tickers_conocidos | {h["ticker"]},
                            )
                        except Exception:
                            pass

                    es_grande = (mcap_m is not None and mcap_m > MCAP_LIMITE_MAX) or (h["ticker"] in EVENTOS_GRANDES)
                    es_admin = bool(PATRON_ADMIN_EFTS.search(det["extracto"] or ""))
                    tiene_bandera_critica = any(b.startswith(("🟢", "🔴")) for b in det["banderas"])
                    es_evento_grande = bool(
                        (items_hit & ITEMS_GRANDE_CLAVE)
                        or PATRON_EVENTO_GRANDE.search(det["extracto"] or "")
                        or tiene_bandera_critica
                        or (h["ticker"] in EVENTOS_GRANDES)
                    )
                    if es_grande and not es_evento_grande:
                        vistos.add(h["clave"])
                        continue

                    aviso_reap = " 🔄 [reaparición material]" if es_descartada else ""
                    aviso_admin = " ⚠️ [evento admin/redomiciliación]" if es_admin else ""
                    linea_hit = (
                        f"- **{h['nombre']}**"
                        + (f" (`{h['ticker']}`)" if h["ticker"] else "")
                        + f" cita a **{nombre}** — {h['fecha']} [{h['form']}]({h['url']})"
                        + (f" · Items: {etiquetas_item}" if etiquetas_item else "")
                        + f" · Tamaño est.*: {rango_txt}{aviso_reap}{aviso_admin}"
                    )
                    if det["banderas"]:
                        linea_hit += "\n  - **Banderas:** " + " | ".join(det["banderas"])
                    if det["socios"]:
                        soc_txt = registrar_socios(det["socios"], f"{h['ticker'] or h['nombre']} ({h['fecha']})")
                        linea_hit += "\n  - **Socios cotizados citados:** " + ", ".join(soc_txt)
                    if det["extracto"]:
                        linea_hit += f"\n  - Extracto oficial (centrado en {nombre}): {det['extracto']}"

                    if es_grande:
                        hallazgos_grandes.append(linea_hit)
                    else:
                        hallazgos_efts.append(linea_hit)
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

        # 5) Google News RSS filtrado y deduplicado (excluido en vigilancia débil para evitar ruido)
        if nivel in ("candidata", "vig_alta") or (nivel == "ancla" and INCLUIR_GNEWS_ANCLAS):
            try:
                q_custom = gnews_por_ticker.get(ticker) if nivel == "ancla" else None
                items = [n for n in noticias_gnews(q_custom or nombre, limite, ya_formateada=bool(q_custom)) if n["link"] not in vistos]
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
            secciones_emp.append(f"## {nombre} ({ticker} — {rol_eti})\n" + "\n".join(bloque))

    # 6) RSS extra sectoriales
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
    lineas = [f"# {datetime.now():%Y-%m-%d} — Monitor SEC & Noticias v3.3\n"]
    if sync_fecha:
        lineas.append(f"*Sincronizado con `sync_monitores.json` ({sync_fecha}).*\n")

    lineas.append("## 1. Foto oficial (SEC EDGAR + precio orientativo*)\n")
    if filas_tabla:
        lineas.append(
            "| Nivel / Rol | Ticker | Precio* | Cap.* | Ingresos | EBIT (margen) | CFO | FCF | Caja / Inv. | Deuda l/p y c/p | Deuda neta | Intereses | Dilución 1a |"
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
            "\n*\\*Precio orientativo no oficial (Yahoo chart); acciones, balances y flujos son oficiales de SEC EDGAR "
            "(US-GAAP con respaldo IFRS). No comparar directamente periodos distintos (`~3m`, `~9m`, `~12m`).*\n"
        )
    else:
        lineas.append("Sin datos oficiales en esta ejecución.\n")

    lineas.append("## 2. Descubrimiento en SEC EDGAR (terceros que citan a las anclas)\n")
    lineas.append("\n".join(hallazgos_efts) if hallazgos_efts else "Sin nuevos `8-K`/`6-K` de terceros en la ventana.")
    lineas.append("")

    if socios_detectados_global:
        lineas.append("## 2b. Socios cotizados detectados dentro de comunicados\n")
        for s_t, (origen, rango) in sorted(socios_detectados_global.items()):
            lineas.append(f"- **`{s_t}`** — Tamaño est.*: {rango} · Citado en: {origen}")
        lineas.append("")

    if hallazgos_grandes:
        lineas.append("## 2c. Radar táctico grandes (>15B — clasificación G)\n")
        lineas.append("\n".join(hallazgos_grandes))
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
            f"Monitor v3.3: {conteo_novedades} empresas con seguimiento, "
            f"{len(hallazgos_efts)} hallazgos EFTS, {len(hallazgos_grandes)} eventos grandes (>15B), "
            f"{len(socios_detectados_global)} socios citados. Revisa informe.md"
        )
    except Exception as e:
        print("No se pudo avisar por Telegram:", e)


if __name__ == "__main__":
    main()
