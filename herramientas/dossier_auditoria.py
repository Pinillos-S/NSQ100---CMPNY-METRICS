#!/usr/bin/env python3
"""Generador bajo demanda de Dossier de Auditoría — Carril A (SEC) y Carril C (On-Chain).
100% librería estándar de Python 3.9+ (probado en 3.12). `yfinance` es opcional en SEC
con respaldo automático a Yahoo Finance v8 chart JSON.

Uso CLI (o vía env vars en GitHub Actions `workflow_dispatch`):
  python dossier_auditoria.py --carril SEC --objetivo IREN --dias 90
  python dossier_auditoria.py --carril ONCHAIN --objetivo AAVE --dias 90

Variables de entorno admitidas:
  CARRIL, OBJETIVO, DIAS, INCLUIR_10K, ENVIAR_TELEGRAM,
  SEC_CONTACT, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID, GITHUB_TOKEN,
  GITHUB_OUTPUT, GITHUB_STEP_SUMMARY, REGISTRO_CLASIFICACION_PATH, SYNC_MONITORES_PATH
"""
import argparse
import gzip
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

VERSION = "1.4"
DOSSIERS_DIR = Path("dossiers")
MAX_BYTES_FILING = 14_000_000
MAX_BYTES_YIELD = 28_000_000
MAX_CHARS_DOSSIER = 480_000
TELEGRAM_MAX_BYTES = 48_000_000

# ─── ALIASES ON-CHAIN (SEMILLA CONFIRMADA; AUTO-DESCUBRIMIENTO PARA EL RESTO) ──
ONCHAIN_ALIASES = {
    "SKY": {
        "nombre": "Sky Protocol",
        "llama_keys": ["sky", "sky-lending", "makerdao", "maker"],
        "gecko_id": "sky",
        "gecko_ids_alt": ["maker"],
        "llama_sumar": False,
        "stable_syms": ["USDS", "DAI"],
    },
    "AERO": {
        "nombre": "Aero (fusión Aerodrome + Velodrome)",
        "llama_keys": ["aero", "aero-dex", "aerodrome", "aerodrome-finance", "aerodrome-slipstream", "velodrome", "velodrome-v2", "velodrome-slipstream"],
        "gecko_id": "aerodrome-finance",
        "gecko_ids_alt": ["aero", "aero-finance"],
        "llama_sumar": True,
    },
    "AAVE": {
        "nombre": "Aave",
        "llama_keys": ["aave", "aave-v3", "aave-v2"],
        "gecko_id": "aave",
        "llama_sumar": False,
        "stable_syms": ["GHO"],
        "snapshot": "aave.eth",
    },
    "UNI": {
        "nombre": "Uniswap",
        "llama_keys": ["uniswap", "uniswap-v3", "uniswap-v4", "uniswap-v2"],
        "gecko_id": "uniswap",
        "snapshot": "uniswapgovernance.eth",
        "llama_sumar": False,
    },
    "HYPE": {
        "nombre": "Hyperliquid",
        "llama_keys": ["hyperliquid", "hyperliquid-perps", "hyperliquid-spot"],
        "gecko_id": "hyperliquid",
        "snapshot": "",
        "github": ["hyperliquid-dex/hyperliquid-python-sdk"],
        "llama_sumar": False,
    },
    "PENDLE": {
        "nombre": "Pendle",
        "llama_keys": ["pendle"],
        "gecko_id": "pendle",
        "snapshot": "pendlefinance.eth",
        "llama_sumar": False,
    },
    "ENA": {
        "nombre": "Ethena",
        "llama_keys": ["ethena", "ethena-usde"],
        "gecko_id": "ethena",
        "snapshot": "ethena.eth",
        "llama_sumar": False,
        "stable_syms": ["USDE"],
    },
    "JTO": {
        "nombre": "Jito",
        "llama_keys": ["jito", "jito-liquid-staking", "jito-mev-tips"],
        "gecko_id": "jito-governance-token",
        "snapshot": "jito.eth",
        "llama_sumar": False,
    },
    "MORPHO": {
        "nombre": "Morpho",
        "llama_keys": ["morpho", "morpho-blue", "morpho-aavev3"],
        "gecko_id": "morpho",
        "snapshot": "morpho.eth",
        "llama_sumar": False,
    },
    "RAY": {
        "nombre": "Raydium",
        "llama_keys": ["raydium", "raydium-amm", "raydium-clmm"],
        "gecko_id": "raydium",
        "snapshot": "",
        "llama_sumar": False,
    },
    "RUNE": {
        "nombre": "THORChain",
        "llama_keys": ["thorchain", "thorchain-dex", "thorchain-lending"],
        "gecko_id": "thorchain",
        "llama_sumar": False,
    },
    "CARDS": {
        "nombre": "Collector Crypt",
        "llama_keys": ["collector-crypt"],
        "gecko_id": "collector-crypt",
        "llama_sumar": False,
    },
}

# ─── PATRONES DE BANDERAS Y RUIDO ─────────────────────────────────────────────
PATRON_BANDERAS_SEC = {
    "ATM / emisión continua": re.compile(r"\b(?:at[- ]the[- ]market|atm\s+offering|equity\s+distribution\s+agreement|sales\s+agreement)\b", re.I),
    "Warrant / pre-funded": re.compile(r"\b(?:pre[- ]funded\s+warrants?|warrants?\s+to\s+purchase|exercise\s+price\s+of\s+\$?0\.0\d)\b", re.I),
    "Tope propiedad (4.99/9.99/19.99%)": re.compile(r"\b(?:beneficial\s+ownership\s+limitation|4\.99%|9\.99%|19\.99%)\b", re.I),
    "Convertible / capped call": re.compile(r"\b(?:convertible\s+(?:senior\s+)?notes?|capped\s+call)\b", re.I),
    "Deuda sénior / project finance": re.compile(r"\b(?:senior\s+secured\s+notes?|project\s+finance|non[- ]recourse|completion\s+guarantee)\b", re.I),
    "Backstop / soporte crediticio": re.compile(r"\b(?:credit\s+support|backstop|parent\s+guarantee)\b", re.I),
    "Contrato firme / take-or-pay": re.compile(r"\b(?:take[- ]or[- ]pay|minimum\s+purchase|prepayment|exclusiv(?:e|ity))\b", re.I),
    "Cancelación / put option": re.compile(r"\b(?:termination\s+for\s+convenience|put\s+option|redemption\s+right)\b", re.I),
    "Partes relacionadas": re.compile(r"\brelated[- ]part(?:y|ies)\b|\brelated\s+person\s+transactions?\b", re.I),
    "Control interno (ICFR) / going concern": re.compile(r"\b(?:material\s+weakness(?:es)?|substantial\s+doubt|going\s+concern|ineffective\s+disclosure\s+controls)\b", re.I),
    "Litigio / regulación / delisting": re.compile(r"\b(?:subpoena|sec\s+investigation|class\s+action|delisting|nasdaq\s+deficiency|adverse\s+judgment|restatement)\b", re.I),
    "Lock-up / reg. rights": re.compile(r"\b(?:lock[- ]up\s+agreement|registration\s+rights|waiver\s+of\s+vesting)\b", re.I),
    "Energía / MW / PPA": re.compile(r"\b(?:power\s+purchase\s+agreement|ppa|\d{2,4}\s*mw\b|megawatts?|ercot|substation)\b", re.I),
}

PATRON_BANDERAS_GOB = {
    "Fee switch / Rev share": re.compile(r"\b(?:fee\s+switch|revenue\s+share|rev[- ]?share|real\s+yield|protocol\s+revenue)\b", re.I),
    "Buyback / burn": re.compile(r"\b(?:buy[- ]?back|burn|repurchase|token\s+sink|smart\s+burn)\b", re.I),
    "Unlock / emisión / inflación": re.compile(r"\b(?:unlock|emission|inflation|mint(?:ing)?|vesting|dilution)\b", re.I),
    "Tesorería / grant": re.compile(r"\b(?:treasury|grant|budget|spending|runway|pol)\b", re.I),
    "Migración / fusión / tokenomics": re.compile(r"\b(?:migrat(?:e|ion)|merger|rebrand|tokenomics|upgrade|v[234]\b)\b", re.I),
    "Seguridad / hack / deuda mala": re.compile(r"\b(?:exploit|hack|insolven|bad\s+debt|liquidation|pause|sunset|deprecat)\b", re.I),
    "Listado / alianza inst.": re.compile(r"\b(?:coinbase|binance|roadmap|institutional|rwa|blackrock|etf)\b", re.I),
}

PATRON_RUIDO_NEWS = re.compile(
    r"\b(?:coinpedia|u\.today|ambcrypto|cryptopotato|watcher\.guru|zycrypto|newsbtc|bitcoinist|beincrypto|coingape|"
    r"cryptonews|the crypto basic|finbold|dailycoin|fxstreet|cryptopolitan|coinchapter|coincodex|kalkine|onebullex|"
    r"aktiencheck|biggo|mlq\.ai|scanx\.trade|motley\s+fool|investorplace|analytics insight|blockonomi|nulltx|"
    r"simply\s*wall\s*st|marketbeat|zacks|24/7\s+wall\s+st|price\s+prediction|price\s+target\s+alert|could surge|"
    r"could hit|next 100x|millionaire|to the moon|why .+ is pumping|top \d+ altcoins|best crypto to buy|could be worth|"
    r"worth this much|prediction:|a \$\d[\d,]* investment|why\s+.{1,25}\s+stock\s+(?:is|jumped|dropped)|"
    r"the sun nigeria|electric\s+choice)\b",
    re.I,
)

# ─── UTILIDADES GENERALES ─────────────────────────────────────────────────────
def _a_float(val):
    if val is None or isinstance(val, bool):
        return None
    try:
        v = float(val)
        return v if v == v and abs(v) != float("inf") else None
    except (TypeError, ValueError):
        return None


def fmt_usd(val, dec=1):
    v = _a_float(val)
    if v is None:
        return "s/d"
    signo = "-" if v < 0 else ""
    av = abs(v)
    if av >= 1e9:
        return f"{signo}${av / 1e9:,.{dec + 1}f}B"
    if av >= 1e6:
        return f"{signo}${av / 1e6:,.{dec}f}M"
    if av >= 1e3:
        return f"{signo}${av / 1e3:,.{dec}f}k"
    return f"{signo}${av:,.{dec}f}"


def fmt_m(val_m):
    v = _a_float(val_m)
    if v is None:
        return "s/d"
    signo = "-" if v < 0 else ""
    av = abs(v)
    if av >= 1000:
        return f"{signo}${av:,.0f}M (${av / 1000:.2f}B)"
    return f"{signo}${av:,.1f}M"


def fmt_px(val):
    v = _a_float(val)
    if v is None:
        return "s/d"
    if v >= 100:
        return f"${v:,.2f}"
    if v >= 1:
        return f"${v:,.3f}".rstrip("0").rstrip(".") if "." in f"{v:,.3f}" else f"${v:,.2f}"
    return f"${v:,.6f}".rstrip("0").rstrip(".")


def fmt_pct(val, dec=1, signo=True):
    v = _a_float(val)
    if v is None:
        return "s/d"
    return f"{v:+.{dec}f}%" if signo else f"{v:.{dec}f}%"


def limpiar_celda(txt):
    if txt is None:
        return "s/d"
    s = re.sub(r"\s+", " ", str(txt)).strip()
    return s.replace("|", "\\|")


def slug_seguro(texto):
    s = re.sub(r"[^A-Za-z0-9._-]+", "-", str(texto).strip()).strip("-._")
    return s or "objetivo"


def es_booleano_true(val):
    return str(val or "").strip().lower() in ("1", "true", "si", "sí", "yes", "y", "on")


def sec_user_agent():
    contacto = (os.getenv("SEC_CONTACT") or "").strip().replace("\n", " ")
    if not contacto:
        return "DossierAuditoria/1.0 (contacto-no-configurado@ejemplo.com)"
    if "@" not in contacto:
        return f"DossierAuditoria/1.0 ({contacto})"
    if " " in contacto:
        return contacto
    return f"DossierAuditoria/1.0 {contacto}"


def escribir_github_output(clave, valor):
    ruta = os.getenv("GITHUB_OUTPUT")
    if not ruta:
        return
    try:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(f"{clave}={valor}\n")
    except Exception as e:
        print(f"[AVISO] No se pudo escribir GITHUB_OUTPUT: {e}")


def escribir_step_summary(texto):
    ruta = os.getenv("GITHUB_STEP_SUMMARY")
    if not ruta:
        return
    try:
        with open(ruta, "a", encoding="utf-8") as f:
            f.write(texto.rstrip() + "\n\n")
    except Exception as e:
        print(f"[AVISO] No se pudo escribir GITHUB_STEP_SUMMARY: {e}")


def escanear_banderas(texto, mapa):
    encontradas = []
    if not texto:
        return encontradas
    for etiqueta, pat in mapa.items():
        if pat.search(texto):
            encontradas.append(etiqueta)
    return encontradas


def deduplicar_noticias(items, umbral=0.55):
    resultado = []
    tokens_vistos = []
    for it in items:
        toks = set(re.findall(r"[a-z0-9]{4,}", (it.get("titulo") or "").lower()))
        if not toks:
            continue
        duplicado = False
        for tv in tokens_vistos:
            union = len(toks | tv)
            if union and (len(toks & tv) / union) >= umbral:
                duplicado = True
                break
        if not duplicado:
            resultado.append(it)
            tokens_vistos.append(toks)
    return resultado


def parsear_fecha_iso(txt):
    if not txt:
        return None
    txt = str(txt).strip()
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", txt)
    if m:
        try:
            return date.fromisoformat(m.group(1))
        except ValueError:
            return None
    return None


def dt_utc_desde_ts(ts):
    v = _a_float(ts)
    if v is None:
        return None
    if v > 1e12:
        v /= 1000.0
    try:
        return datetime.fromtimestamp(v, tz=timezone.utc)
    except (OSError, OverflowError, ValueError):
        return None


# ─── CLIENTE HTTP (STDLIB) ────────────────────────────────────────────────────
def descargar_bytes(
    url,
    headers=None,
    data=None,
    pausa=0.25,
    reintentos=3,
    timeout=35,
    max_bytes=None,
):
    req_headers = {
        "User-Agent": "Mozilla/5.0 (compatible; DossierAuditoria/1.0)",
        "Accept": "*/*",
        "Accept-Encoding": "gzip",
    }
    if headers:
        req_headers.update(headers)
    if data is not None and "Content-Type" not in req_headers:
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers)
    ultimo_err = None
    for intento in range(reintentos):
        if pausa and intento == 0:
            time.sleep(pausa)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if max_bytes:
                    crudo = resp.read(max_bytes)
                else:
                    crudo = resp.read()
                enc = (resp.headers.get("Content-Encoding") or "").lower()
                if "gzip" in enc or crudo[:2] == b"\x1f\x8b":
                    try:
                        crudo = gzip.decompress(crudo)
                    except Exception:
                        pass
                return crudo
        except urllib.error.HTTPError as e:
            ultimo_err = e
            if e.code in (429, 500, 502, 503, 504) and intento < reintentos - 1:
                espera = 1.6 * (2 ** intento)
                if e.code == 429:
                    ra = e.headers.get("Retry-After")
                    if ra and ra.isdigit():
                        espera = min(int(ra) + 1, 20)
                time.sleep(espera)
                continue
            raise
        except Exception as e:
            ultimo_err = e
            if intento < reintentos - 1:
                time.sleep(1.2 * (intento + 1))
                continue
            raise
    raise ultimo_err


def sec_bytes(url, pausa=0.2, max_bytes=MAX_BYTES_FILING, accept="*/*"):
    return descargar_bytes(
        url,
        headers={"User-Agent": sec_user_agent(), "Accept": accept},
        pausa=pausa,
        timeout=40,
        max_bytes=max_bytes,
    )


def sec_json(url, pausa=0.2):
    raw = sec_bytes(url, pausa=pausa, max_bytes=None, accept="application/json")
    return json.loads(raw.decode("utf-8", errors="replace"))


def get_json(url, pausa=0.25, headers=None, timeout=35, max_bytes=None):
    hdrs = {"Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    raw = descargar_bytes(url, headers=hdrs, pausa=pausa, timeout=timeout, max_bytes=max_bytes)
    return json.loads(raw.decode("utf-8", errors="replace"))


def post_json(url, payload, pausa=0.25, headers=None, timeout=35):
    hdrs = {"Accept": "application/json", "Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    body = json.dumps(payload).encode("utf-8")
    raw = descargar_bytes(url, headers=hdrs, data=body, pausa=pausa, timeout=timeout)
    return json.loads(raw.decode("utf-8", errors="replace"))


# ─── LIMPIADOR HTML → TEXTO / TABLAS MARKDOWN ─────────────────────────────────
_TAGS_IGNORAR = {
    "script", "style", "head", "title", "svg", "noscript",
    "ix:header", "ix:hidden", "ix:references", "ix:resources",
}
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}
_TAGS_BLOQUE = {
    "p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "br", "hr",
    "section", "article", "header", "footer", "blockquote", "pre",
}


class _SECHtmlParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lineas = []
        self.buf = []
        self.ignorar_pila = []  # lista de tags ignorados abiertos
        self.en_tabla = 0
        self.fila_actual = None  # lista de celdas str
        self.celda_buf = None
        self.pila_oculto = []  # lista de (tag, es_oculto)

    def _oculto(self):
        return bool(self.ignorar_pila) or any(h for _, h in self.pila_oculto)

    def _volcar_buf(self):
        if self.buf:
            txt = re.sub(r"\s+", " ", "".join(self.buf)).strip()
            if txt:
                self.lineas.append(txt)
            self.buf = []

    def _es_tag_ignorar(self, tl):
        return tl in _TAGS_IGNORAR or tl.endswith(":header") or tl.endswith(":hidden")

    def handle_starttag(self, tag, attrs):
        tl = tag.lower()

        # Si ya estamos dentro de un bloque ignorado (ix:header, head, style, script...),
        # NO tocar pila_oculto ni tablas; solo rastrear anidamiento de tags ignorados.
        if self.ignorar_pila:
            if tl == self.ignorar_pila[-1] or self._es_tag_ignorar(tl):
                self.ignorar_pila.append(tl)
            return

        if self._es_tag_ignorar(tl):
            self.ignorar_pila.append(tl)
            return

        attrs_dict = {k.lower(): (v or "") for k, v in attrs}
        style = attrs_dict.get("style", "").lower().replace(" ", "")
        es_display_none = ("display:none" in style or "visibility:hidden" in style)

        if tl not in _VOID_TAGS:
            self.pila_oculto.append((tl, es_display_none))

        if self._oculto():
            return

        if tl == "table":
            self._volcar_buf()
            self.en_tabla += 1
        elif tl == "tr" and self.en_tabla:
            self.fila_actual = []
            self.celda_buf = None
        elif tl in ("td", "th") and self.en_tabla and self.fila_actual is not None:
            self.celda_buf = []
        elif tl in _TAGS_BLOQUE:
            if self.celda_buf is not None:
                if self.celda_buf and not self.celda_buf[-1].endswith(" "):
                    self.celda_buf.append(" ")
            else:
                self._volcar_buf()

    def handle_endtag(self, tag):
        tl = tag.lower()
        if self.ignorar_pila:
            if tl == self.ignorar_pila[-1]:
                self.ignorar_pila.pop()
            elif tl in self.ignorar_pila:
                while self.ignorar_pila and self.ignorar_pila[-1] != tl:
                    self.ignorar_pila.pop()
                if self.ignorar_pila:
                    self.ignorar_pila.pop()
            return

        if tl not in _VOID_TAGS and self.pila_oculto:
            # Desapilar hasta la coincidencia más reciente de `tl` (tolera tags sin cerrar)
            idx_match = None
            limite = max(-1, len(self.pila_oculto) - 26)
            for i in range(len(self.pila_oculto) - 1, limite, -1):
                if self.pila_oculto[i][0] == tl:
                    idx_match = i
                    break
            if idx_match is not None:
                del self.pila_oculto[idx_match:]

        if tl in ("td", "th") and self.celda_buf is not None and self.fila_actual is not None:
            cel = re.sub(r"\s+", " ", "".join(self.celda_buf)).strip()
            self.fila_actual.append(cel)
            self.celda_buf = None
        elif tl == "tr" and self.fila_actual is not None:
            if self.celda_buf is not None:
                cel = re.sub(r"\s+", " ", "".join(self.celda_buf)).strip()
                self.fila_actual.append(cel)
                self.celda_buf = None
            fila_limpia = _compactar_fila_tabla(self.fila_actual)
            if fila_limpia:
                self.lineas.append(fila_limpia)
            self.fila_actual = None
        elif tl == "table" and self.en_tabla:
            self.en_tabla -= 1
            if self.en_tabla == 0:
                self.fila_actual = None
                self.celda_buf = None
        elif tl in _TAGS_BLOQUE and self.celda_buf is None:
            self._volcar_buf()

    def handle_data(self, data):
        if self._oculto():
            return
        if not data:
            return
        if self.celda_buf is not None:
            self.celda_buf.append(data)
        else:
            self.buf.append(data)

    def obtener_texto(self):
        self._volcar_buf()
        salida = []
        for ln in self.lineas:
            ln = ln.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
            ln = re.sub(r"[ \t]+", " ", ln).strip()
            if not ln:
                continue
            if re.fullmatch(r"(?:table of contents|\d{1,3}|[-–—•·|]+)", ln, re.I):
                continue
            if salida and ln == salida[-1]:
                continue
            salida.append(ln)
        return "\n".join(salida)


def _compactar_fila_tabla(celdas):
    # Fusionar símbolos '$' / '(' / ')' / '%' sueltos de tablas contables SEC
    limpias = [c.replace("\xa0", " ").strip() for c in celdas if c and c.replace("\xa0", " ").strip()]
    if not limpias:
        return ""
    fusion = []
    i = 0
    while i < len(limpias):
        c = limpias[i]
        if c in ("$", "€", "£", "(") and i + 1 < len(limpias):
            fusion.append(c + limpias[i + 1])
            i += 2
            continue
        if c in (")", "%", "%)") and fusion:
            fusion[-1] = fusion[-1] + c
            i += 1
            continue
        fusion.append(c)
        i += 1
    if len(fusion) == 1:
        return fusion[0]
    # Evitar filas que son solo separadores
    if all(re.fullmatch(r"[\s\-_=]+", x) for x in fusion):
        return ""
    return "| " + " | ".join(x.replace("|", "/") for x in fusion) + " |"


def _fallback_texto_regex(txt):
    limpio = re.sub(
        r"<(?:script|style|head|ix:header|ix:hidden|ix:resources|ix:references)[^>]*>.*?</(?:script|style|head|ix:header|ix:hidden|ix:resources|ix:references)>",
        " ",
        txt,
        flags=re.I | re.S,
    )
    sin_tags = re.sub(r"<[^>]+>", "\n", limpio)
    lineas = [re.sub(r"\s+", " ", l.replace("\xa0", " ")).strip() for l in sin_tags.splitlines()]
    return "\n".join(l for l in lineas if l)


def html_a_texto_limpio(raw_bytes):
    if not raw_bytes:
        return ""
    txt = raw_bytes.decode("utf-8", errors="replace")
    es_html = (
        "<html" in txt[:4000].lower()
        or "<table" in txt[:12000].lower()
        or "<div" in txt[:12000].lower()
        or "<ix:" in txt[:12000].lower()
        or "<p" in txt[:4000].lower()
    )
    if es_html:
        parser = _SECHtmlParser()
        try:
            parser.feed(txt)
            parser.close()
            res = parser.obtener_texto()
            if len(res) >= 80 or len(txt) < 2000:
                return res
        except Exception:
            pass
    return _fallback_texto_regex(txt)


def recortar_safe_harbor(texto):
    """Recorta secciones legales finales típicas en comunicados EX-99.1 / 8-K."""
    m = re.search(
        r"\n(?:forward[- ]looking\s+statements?|cautionary\s+(?:note|statement)\s+regarding\s+forward|"
        r"safe\s+harbor\s+statement|about\s+[A-Z][\w\s.,&'-]{2,55}\n|signatures\b|exhibit\s+index\b)",
        texto,
        re.I,
    )
    if m and m.start() > 400:
        return texto[: m.start()].rstrip()
    return texto


def recortar_portada_8k(texto):
    """Salta el bloque de casillas de portada de un Form 8-K si existe."""
    m = re.search(r"\bItem\s+[1-9]\.\d{2}\b", texto, re.I)
    if m and m.start() > 150:
        return texto[m.start() :]
    return texto


def extraer_extractos_keyword(texto, keywords, max_snippets=6, radio=650):
    """Extrae fragmentos centrados en palabras clave, sin solapar rangos."""
    rangos = []
    for kw in keywords:
        pat = re.compile(kw, re.I)
        for m in pat.finditer(texto):
            ini = max(0, m.start() - radio)
            fin = min(len(texto), m.end() + radio)
            # Evitar solape fuerte con rangos ya añadidos
            if any(not (fin < r[0] or ini > r[1]) for r in rangos):
                continue
            rangos.append((ini, fin, kw))
            break
        if len(rangos) >= max_snippets:
            break
    rangos.sort()
    trozos = []
    for ini, fin, kw in rangos:
        pref = "…" if ini > 0 else ""
        suf = "…" if fin < len(texto) else ""
        trozos.append(f"{pref}{texto[ini:fin].strip()}{suf}")
    return trozos


def recortar_limpio(texto, max_chars):
    if len(texto) <= max_chars:
        return texto
    corte = texto.rfind("\n", 0, max_chars)
    if corte < max_chars * 0.6:
        corte = max_chars
    return texto[:corte].rstrip() + f"\n\n… [recortado a {corte:,} caracteres de {len(texto):,} totales; ver enlace oficial]"


# ─── EXTRACTOR INTELIGENTE DE SECCIONES 10-Q / 10-K / 20-F ───────────────────
_TEMAS_NOTAS_SEC = [
    ("Deuda, bonos, convertibles y líneas de crédito",
     re.compile(r"\b(?:debt|borrowings?|senior\s+notes?|convertible|credit\s+facilit|term\s+loan|notes?\s+payable|financing\s+obligations?)\b", re.I),
     18_000),
    ("Arrendamientos, compromisos, contingencias y garantías",
     re.compile(r"\b(?:leases?|commitments?\s+and\s+contingencies|guarantees?|legal\s+proceedings?|litigation|collateral)\b", re.I),
     14_000),
    ("Warrants, derivados, patrimonio, ATM y acciones",
     re.compile(r"\b(?:warrants?|derivative\s+liabilit|capped\s+call|stockholders['’]?\s+equity|shareholders['’]?\s+equity|at[- ]the[- ]market|earnings\s+per\s+share|loss\s+per\s+share)\b", re.I),
     16_000),
    ("Compensación en acciones (SBC / RSUs)",
     re.compile(r"\b(?:stock[- ]based\s+compensation|share[- ]based\s+compensation|equity\s+incentive)\b", re.I),
     9_000),
    ("Partes relacionadas",
     re.compile(r"\brelated[- ]part(?:y|ies)\b", re.I),
     12_000),
    ("Ingresos, RPO, concentración y segmentos",
     re.compile(r"\b(?:revenue\s+disaggregation|remaining\s+performance|concentration|major\s+customers?|segment\s+(?:information|reporting)|contract\s+(?:assets|balances))\b", re.I),
     13_000),
    ("Adquisiciones, desinversiones y joint ventures",
     re.compile(r"\b(?:acquisitions?|business\s+combinations?|divestitures?|dispositions?|joint\s+ventures?|held\s+for\s+sale|equity\s+method)\b", re.I),
     10_000),
    ("Eventos posteriores (Subsequent Events)",
     re.compile(r"\bsubsequent\s+events?\b", re.I),
     12_000),
]


def _buscar_fin_seccion(texto, inicio, patron_fin, max_len, min_len=400):
    ventana = texto[inicio + min_len : inicio + max_len]
    m = patron_fin.search(ventana)
    if m:
        return inicio + min_len + m.start()
    return min(len(texto), inicio + max_len)


def extraer_secciones_periodico(texto, es_10k=False):
    """Divide un 10-Q / 10-K / 20-F en bloques de alta señal para auditoría Carril A."""
    secciones = []
    # Saltar índice inicial (~2%–10% si hay duplicado de Item 1)
    offset_cuerpo = min(int(len(texto) * 0.01), 3_000)

    # 1. Estados financieros (Item 1 en 10-Q; Item 8 en 10-K; Item 18/17 en 20-F)
    if not es_10k:
        pat_ef = re.compile(
            r"(?:^|\n)(?:condensed\s+consolidated\s+balance\s+sheets?|consolidated\s+balance\s+sheets?|"
            r"(?:condensed\s+)?consolidated\s+statements?\s+of\s+financial\s+position)\b",
            re.I,
        )
        pat_fin_ef = re.compile(r"(?:^|\n)(?:note\s+1[\s.:–—-]|notes\s+to\s+(?:condensed\s+)?consolidated\s+financial\s+statements)", re.I)
    else:
        pat_ef = re.compile(
            r"(?:^|\n)(?:consolidated\s+balance\s+sheets?|consolidated\s+statements?\s+of\s+financial\s+position|"
            r"item\s+8[.\s]+financial\s+statements)\b",
            re.I,
        )
        pat_fin_ef = re.compile(r"(?:^|\n)(?:note\s+1[\s.:–—-]|notes\s+to\s+consolidated\s+financial\s+statements)", re.I)

    ef_matches = [m for m in pat_ef.finditer(texto, offset_cuerpo) if m.start() < len(texto) * 0.75]
    # En 10-K, saltar la primera coincidencia si está dentro de los primeros 20k chars (TOC)
    ef_m = None
    for m in ef_matches:
        if m.start() > 1_500 and not re.search(r"page\s*\d+|\.{4,}", texto[max(0, m.start() - 20): m.end() + 80], re.I):
            ef_m = m
            break
    if not ef_m and ef_matches:
        ef_m = ef_matches[-1]

    if ef_m:
        fin_ef = _buscar_fin_seccion(texto, ef_m.start(), pat_fin_ef, max_len=48_000, min_len=2_000)
        bloque_ef = recortar_limpio(texto[ef_m.start() : fin_ef], 42_000)
        secciones.append(("Estados financieros (Balance, P&G, Flujo de Caja, Patrimonio)", bloque_ef))

    # 2. Notas clave a los estados financieros
    pat_nota = re.compile(r"(?:^|\n)(?:NOTE|Note)\s+(\d{1,2})(?:\s*[.:–—-]\s*|\s+|\n)([^\n]{3,110})")
    notas_encontradas = list(pat_nota.finditer(texto))
    # Filtrar posibles falsos positivos en TOC (muy próximos entre sí <250 chars)
    notas_reales = []
    for idx, m in enumerate(notas_encontradas):
        sig_ini = notas_encontradas[idx + 1].start() if idx + 1 < len(notas_encontradas) else len(texto)
        if sig_ini - m.start() >= 220:
            notas_reales.append((m.start(), sig_ini, m.group(1), m.group(2).strip()))

    notas_usadas = set()
    budget_notas = 105_000 if not es_10k else 68_000
    usado_notas = 0
    for tema, pat_tema, cap_tema in _TEMAS_NOTAS_SEC:
        if usado_notas >= budget_notas:
            break
        candidatos = []
        for idx, (ini, fin, num, titulo) in enumerate(notas_reales):
            if idx in notas_usadas:
                continue
            if pat_tema.search(titulo):
                # Acotar si la nota termina en Item 2 / Item 7 / Item 9
                sub = texto[ini:fin]
                m_item = re.search(r"\n(?:ITEM|Item)\s+(?:2|3|4|7|9A)[.\s]", sub)
                if m_item and m_item.start() > 300:
                    fin = ini + m_item.start()
                candidatos.append((idx, num, titulo, texto[ini:fin]))
        if not candidatos:
            continue
        trozos_tema = []
        for idx, num, titulo, cuerpo in candidatos[:2]:
            notas_usadas.add(idx)
            trozos_tema.append(f"#### Note {num} — {titulo}\n" + recortar_limpio(cuerpo, min(cap_tema, budget_notas - usado_notas)))
        bloque_t = "\n\n".join(trozos_tema)
        if usado_notas + len(bloque_t) <= budget_notas + 5_000:
            secciones.append((f"Notas — {tema}", bloque_t))
            usado_notas += len(bloque_t)

    # 3. MD&A (Liquidez, Non-GAAP / Adjusted EBITDA, Resultados)
    if not es_10k:
        pat_mda_liq = re.compile(r"(?:^|\n)(?:liquidity\s+and\s+capital\s+resources|cash\s+flows\s+and\s+liquidity)\b", re.I)
        pat_nongaap = re.compile(r"(?:^|\n)(?:non[- ]gaap\s+financial\s+measures?|adjusted\s+ebitda|reconciliation\s+of\s+(?:net\s+(?:loss|income)|gaap))\b", re.I)
        pat_fin_mda = re.compile(r"(?:^|\n)(?:item\s+3[.\s]+quantitative|item\s+4[.\s]+controls|critical\s+accounting|off[- ]balance\s+sheet)\b", re.I)
    else:
        pat_mda_liq = re.compile(r"(?:^|\n)(?:liquidity\s+and\s+capital\s+resources)\b", re.I)
        pat_nongaap = re.compile(r"(?:^|\n)(?:non[- ]gaap\s+financial\s+measures?|adjusted\s+ebitda)\b", re.I)
        pat_fin_mda = re.compile(r"(?:^|\n)(?:item\s+7a[.\s]|item\s+8[.\s]|critical\s+accounting)\b", re.I)

    for etiqueta, pat, cap_b in [
        ("MD&A — Liquidez y recursos de capital", pat_mda_liq, 24_000 if not es_10k else 16_000),
        ("MD&A — Medidas Non-GAAP / Adjusted EBITDA", pat_nongaap, 14_000 if not es_10k else 9_000),
    ]:
        matches = [m for m in pat.finditer(texto, offset_cuerpo) if m.start() > 2_000]
        # Elegir coincidencia real fuera del TOC
        elegido = None
        for m in matches:
            linea_ctx = texto[m.start() : m.start() + 120]
            if not re.search(r"\.{4,}", linea_ctx):
                elegido = m
                break
        if elegido:
            fin_b = _buscar_fin_seccion(texto, elegido.start(), pat_fin_mda, max_len=cap_b + 4_000, min_len=800)
            secciones.append((etiqueta, recortar_limpio(texto[elegido.start() : fin_b], cap_b)))

    # 4. Controles internos (ICFR / Material Weakness)
    pat_icfr = re.compile(r"(?:^|\n)(?:item\s+(?:4|9a)[.\s]+controls\s+and\s+procedures)\b", re.I)
    icfr_m = next((m for m in pat_icfr.finditer(texto, offset_cuerpo) if m.start() > 3_000), None)
    if icfr_m:
        fin_ic = _buscar_fin_seccion(texto, icfr_m.start(), re.compile(r"(?:^|\n)(?:part\s+ii|item\s+(?:9b|10|11|5)[.\s])", re.I), max_len=7_500, min_len=300)
        secciones.append(("Controles internos (ICFR)", recortar_limpio(texto[icfr_m.start() : fin_ic], 6_000)))

    # Respaldo si las regex no encontraron secciones suficientes
    if not secciones:
        secciones.append(("Extracto principal del informe", recortar_limpio(texto, 65_000)))
    return secciones


# ─── XBRL SUMMARY (US-GAAP + IFRS FALLBACK) ───────────────────────────────────
TAGS_ING = [
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "SalesRevenueNet",
    "TotalRevenuesAndOtherIncome",
    "Revenue",
]
TAGS_INT_OP = ["InterestAndDividendIncomeOperating"]
TAGS_GP = ["GrossProfit"]
TAGS_EBIT = ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"]
TAGS_NI = ["NetIncomeLoss", "ProfitLoss"]
TAGS_CFO = ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"]
TAGS_CAPEX = [
    "PaymentsToAcquirePropertyPlantAndEquipment",
    "PaymentsToAcquireProductiveAssets",
    "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
]
TAGS_SBC = ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"]
TAGS_INT_EXP = [
    "InterestExpense",
    "InterestExpenseDebt",
    "InterestAndDebtExpense",
    "InterestExpenseNonoperating",
    "FinanceCosts",
    "InterestExpenseBorrowings",
]
TAGS_CAJA = [
    "CashAndCashEquivalentsAtCarryingValue",
    "CashCashEquivalentsAndShortTermInvestments",
    "CashAndCashEquivalents",
]
TAGS_CAJA_REST = ["RestrictedCashAndCashEquivalents", "RestrictedCashAndCashEquivalentsAtCarryingValue", "RestrictedCash"]
TAGS_DEUDA_LP_TOT = ["LongTermDebtNoncurrent", "LongTermDebt", "LongTermBorrowings", "LongTermDebtAndLeaseObligations"]
TAGS_DEUDA_LP_SENIOR = ["SeniorNotes", "SeniorLongTermNotes", "SecuredDebt", "SecuredLongTermDebt"]
TAGS_DEUDA_LP_CONV = ["ConvertibleDebtNoncurrent", "ConvertibleLongTermNotesPayable", "ConvertibleNotesPayableNoncurrent"]
TAGS_DEUDA_CP_TOT = ["LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings", "CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings"]
TAGS_DEUDA_CP_CONV = ["ConvertibleDebtCurrent", "ConvertibleNotesPayableCurrent"]
TAGS_LEASES_OP = ["OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent"]
TAGS_WARRANT_LIAB = ["WarrantLiability", "DerivativeLiabilitiesNoncurrent", "DerivativeLiabilities"]
TAGS_GOODWILL = ["Goodwill"]
TAGS_INTANG = ["IntangibleAssetsNetExcludingGoodwill"]
TAGS_EQUITY = ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "Equity"]
TAGS_ASSETS = ["Assets"]
TAGS_RPO = ["RevenueRemainingPerformanceObligation"]
TAGS_CONTRACT_ASSET = ["ContractWithCustomerAssetNet", "ContractWithCustomerAssetNetCurrent"]
TAGS_DEF_REV_CUR = ["ContractWithCustomerLiabilityCurrent", "DeferredRevenueCurrent"]
TAGS_DEF_REV_NC = ["ContractWithCustomerLiabilityNoncurrent", "DeferredRevenueNoncurrent"]
TAGS_DEF_REV = ["ContractWithCustomerLiability", "DeferredRevenue", "DeferredRevenueCurrent"]
TAGS_ACCIONES = ["EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"]


def _combinar_taxonomias(facts):
    combinado = {}
    for tax in ("us-gaap", "ifrs-full", "dei"):
        bloque = (facts.get("facts") or {}).get(tax) or {}
        for k, v in bloque.items():
            combinado.setdefault(k, v)
    return combinado


def _extraer_serie_instante(gaap, tags, unidad="USD", n=3):
    filas = []
    for tag in tags:
        nodo = gaap.get(tag)
        if not nodo:
            continue
        for item in (nodo.get("units") or {}).get(unidad, []):
            end = item.get("end")
            val = _a_float(item.get("val"))
            if not end or val is None:
                continue
            filas.append((end, item.get("filed") or "", item.get("form") or "", val, tag))
        if filas:
            break
    # Quedarse con la última presentación para cada fecha de corte
    por_fecha = {}
    for end, filed, form, val, tag in filas:
        prev = por_fecha.get(end)
        if prev is None or filed >= prev[0]:
            por_fecha[end] = (filed, form, val, tag)
    orden = sorted(por_fecha.items(), key=lambda x: x[0], reverse=True)
    return [{"end": k, "form": v[1], "val": v[2], "tag": v[3]} for k, v in orden[:n]]


def _extraer_serie_flujo(gaap, tags, unidad="USD", n=4):
    filas = []
    for tag in tags:
        nodo = gaap.get(tag)
        if not nodo:
            continue
        for item in (nodo.get("units") or {}).get(unidad, []):
            ini, fin = item.get("start"), item.get("end")
            val = _a_float(item.get("val"))
            if not ini or not fin or val is None:
                continue
            d1, d2 = parsear_fecha_iso(ini), parsear_fecha_iso(fin)
            if not d1 or not d2:
                continue
            dias = (d2 - d1).days
            if dias < 70 or dias > 380:
                continue
            filas.append((fin, dias, item.get("filed") or "", item.get("form") or "", val, tag, ini))
        if filas:
            break
    # Deduplicar por (fin, bucket de duración ~3m/6m/9m/12m)
    def bucket(d):
        if d <= 110:
            return "3m"
        if d <= 200:
            return "6m"
        if d <= 295:
            return "9m"
        return "12m"

    por_clave = {}
    for fin, dias, filed, form, val, tag, ini in filas:
        k = (fin, bucket(dias))
        prev = por_clave.get(k)
        if prev is None or filed >= prev[0]:
            por_clave[k] = (filed, form, val, tag, ini, fin, bucket(dias))
    orden = sorted(por_clave.values(), key=lambda x: (x[5], x[6] == "12m", x[6] == "9m"), reverse=True)
    return [{"start": v[4], "end": v[5], "dur": v[6], "form": v[1], "val": v[2], "tag": v[3]} for v in orden[:n]]


def _extraer_serie_flujo_multi(
    gaap, tags, unidad="USD", n=4, preferir_mayor=False, preferir_no_cero=False
):
    """Recolecta todos los tags candidatos sin detenerse en el primero, elige por (end, dur)
    y permite preferir el mayor valor consolidado (ingresos) o no-cero (gastos financieros)."""
    def bucket(d):
        if d <= 110:
            return "3m"
        if d <= 200:
            return "6m"
        if d <= 295:
            return "9m"
        return "12m"

    por_clave = {}
    for tag in tags:
        nodo = gaap.get(tag)
        if not nodo:
            continue
        for item in (nodo.get("units") or {}).get(unidad, []):
            ini, fin = item.get("start"), item.get("end")
            val = _a_float(item.get("val"))
            if not ini or not fin or val is None:
                continue
            d1, d2 = parsear_fecha_iso(ini), parsear_fecha_iso(fin)
            if not d1 or not d2:
                continue
            dias = (d2 - d1).days
            if dias < 70 or dias > 380:
                continue
            b = bucket(dias)
            k = (fin, b)
            filed = item.get("filed") or ""
            form = item.get("form") or ""
            cand = (filed, form, val, tag, ini, fin, b)
            prev = por_clave.get(k)
            if prev is None:
                por_clave[k] = cand
            elif preferir_mayor and abs(val) > abs(prev[2]) * 1.01:
                por_clave[k] = cand
            elif preferir_no_cero and prev[2] == 0 and val != 0:
                por_clave[k] = cand
            elif filed > prev[0] and not (preferir_no_cero and val == 0 and prev[2] != 0):
                por_clave[k] = cand

    orden = sorted(por_clave.values(), key=lambda x: (x[5], x[6] == "12m", x[6] == "9m"), reverse=True)
    return [{"start": v[4], "end": v[5], "dur": v[6], "form": v[1], "val": v[2], "tag": v[3]} for v in orden[:n]]


# ─── UTILIDADES XBRL v1.2 (CAPEX, DEFERRED REV, PORTADA ACCIONES, REGISTRO) ──
_PAT_MESES_EN = (
    r"(?:January|February|March|April|May|June|July|August|September|October|November|December"
    r"|Jan\.?|Feb\.?|Mar\.?|Apr\.?|Jun\.?|Jul\.?|Aug\.?|Sep\.?|Sept\.?|Oct\.?|Nov\.?|Dec\.?)"
)
_MAP_MESES_EN = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def _parsear_fecha_en(texto_fecha):
    """Convierte 'October 30, 2026' o 'Oct. 30, 2026' a 'YYYY-MM-DD' si es válida."""
    if not texto_fecha:
        return ""
    m = re.search(rf"({_PAT_MESES_EN})\s+(\d{{1,2}}),?\s+(20\d{{2}})", texto_fecha, re.I)
    if not m:
        return ""
    mes = _MAP_MESES_EN.get(m.group(1).rstrip(".").lower())
    if not mes:
        return ""
    try:
        return date(int(m.group(3)), mes, int(m.group(2))).isoformat()
    except ValueError:
        return ""


def _extraer_acciones_portada(texto_filing):
    """Extrae el recuento de acciones en circulación y fecha de la portada del 10-Q/10-K/20-F."""
    if not texto_filing:
        return None, ""
    portada = texto_filing[:14_000]
    patrones = [
        # "As of October 30, 2026, there were 424,357,381 Ordinary Shares outstanding"
        re.compile(
            rf"(?:as\s+of|at)\s+({_PAT_MESES_EN}\s+\d{{1,2}},?\s+20\d{{2}})[^.\n]{{0,120}}?"
            r"(\d{1,3}(?:,\d{3}){2,3})\s+(?:shares\s+of\s+)?(?:[\w\s\-]{0,45}?)?(?:common\s+stock|ordinary\s+shares|class\s+[a-z]\s+common|shares)[^.\n]{0,60}?outstanding",
            re.I | re.S,
        ),
        # "424,357,381 shares of common stock ... outstanding as of October 30, 2026"
        re.compile(
            r"(\d{1,3}(?:,\d{3}){2,3})\s+(?:shares\s+of\s+)?(?:[\w\s\-]{0,45}?)?(?:common\s+stock|ordinary\s+shares|class\s+[a-z]\s+common|shares)[^.\n]{0,90}?"
            rf"outstanding[^.\n]{{0,60}}?(?:as\s+of|at)\s+({_PAT_MESES_EN}\s+\d{{1,2}},?\s+20\d{{2}})",
            re.I | re.S,
        ),
        # "Indicate the number of shares outstanding ... 375,183,965 shares ... as of November 2, 2026"
        re.compile(
            r"number\s+of\s+shares\s+outstanding[^.\n]{0,180}?(\d{1,3}(?:,\d{3}){2,3})",
            re.I | re.S,
        ),
    ]
    for idx, pat in enumerate(patrones):
        m = next((x for x in pat.finditer(portada)
                  if not re.search(r"authori[sz]ed", portada[x.start():x.end() + 40], re.I)), None)
        if not m:
            continue
        if idx == 0:
            fecha_iso = _parsear_fecha_en(m.group(1))
            num_str = m.group(2)
        elif idx == 1:
            num_str = m.group(1)
            fecha_iso = _parsear_fecha_en(m.group(2))
        else:
            num_str = m.group(1)
            ventana = portada[max(0, m.start() - 120):min(len(portada), m.end() + 140)]
            fecha_iso = _parsear_fecha_en(ventana)
        try:
            val = float(num_str.replace(",", ""))
        except ValueError:
            continue
        if val >= 1_000_000:
            return val, fecha_iso
    return None, ""


def _validar_acciones_xbrl(acc_xbrl, filing_date_iso, texto_filing):
    """Contrasta EntityCommonStockSharesOutstanding (XBRL) con la fecha del filing y la portada."""
    acc_port_val, acc_port_fecha = _extraer_acciones_portada(texto_filing)
    aviso = ""
    detalle = ""

    if acc_port_val and acc_xbrl and acc_xbrl["val"] > 0 and not 0.5 <= acc_port_val / acc_xbrl["val"] <= 2:
        aviso = (f"La cifra leída en portada ({acc_port_val / 1e6:,.2f}M) difiere demasiado del XBRL "
                 f"({acc_xbrl['val'] / 1e6:,.2f}M): se mantiene el XBRL; verificar en el documento.")
        return None, "", aviso, ""

    if acc_port_val:
        f_txt = f" al {acc_port_fecha}" if acc_port_fecha else ""
        detalle = f"Portada del último informe: **{acc_port_val / 1e6:,.2f}M acc.**{f_txt}."

    if acc_xbrl and filing_date_iso:
        d_x = parsear_fecha_iso(acc_xbrl.get("end"))
        d_f = parsear_fecha_iso(filing_date_iso)
        desfase_dias = (d_f - d_x).days if (d_x and d_f) else 0
        if acc_port_val and acc_xbrl["val"] > 0:
            diff_pct = (acc_port_val - acc_xbrl["val"]) / acc_xbrl["val"] * 100.0
            if abs(diff_pct) >= 1.0 or desfase_dias > 45:
                aviso = (
                    f"Acciones XBRL desfasadas (`{acc_xbrl['tag']}` = {acc_xbrl['val'] / 1e6:,.2f}M al {acc_xbrl['end']}) "
                    f"vs. portada ({acc_port_val / 1e6:,.2f}M{(' al ' + acc_port_fecha) if acc_port_fecha else ''}, "
                    f"{diff_pct:+.1f}%); usar dato de portada para dilución y MCap."
                )
        elif desfase_dias > 45:
            aviso = (
                f"Acciones XBRL (`{acc_xbrl['tag']}` al {acc_xbrl['end']}) con desfase de {desfase_dias} días "
                f"respecto al último filing ({filing_date_iso}); verificar portada del 10-Q/10-K."
            )
    elif not acc_xbrl and acc_port_val:
        aviso = f"Sin tag XBRL de acciones; recuperado desde portada ({acc_port_val / 1e6:,.2f}M acc.)."

    return acc_port_val, (acc_port_fecha or filing_date_iso or "portada"), aviso, detalle


def _resolver_deferred_revenue(gaap, ref_bal_end=""):
    """Suma ContractWithCustomerLiabilityCurrent + Noncurrent solo si coinciden en fecha `end`.
    Devuelve (total_dict, cur_dict, nc_dict, nota)."""
    s_cur = _extraer_serie_instante(gaap, TAGS_DEF_REV_CUR, n=3)
    s_nc = _extraer_serie_instante(gaap, TAGS_DEF_REV_NC, n=3)
    cur = s_cur[0] if s_cur else None
    nc = s_nc[0] if s_nc else None

    if ref_bal_end:
        cur_ref = next((x for x in s_cur if x["end"] == ref_bal_end), None)
        nc_ref = next((x for x in s_nc if x["end"] == ref_bal_end), None)
        if cur_ref is not None or nc_ref is not None:
            cur, nc = cur_ref, nc_ref

    if cur and nc and cur["end"] == nc["end"]:
        tot = {
            "end": cur["end"],
            "form": cur["form"] or nc["form"],
            "val": cur["val"] + nc["val"],
            "tag": f"{cur['tag']}+{nc['tag']}",
        }
        nota = (
            f"Deferred revenue total sumado al {cur['end']}: c/p {fmt_usd(cur['val'])} + "
            f"l/p {fmt_usd(nc['val'])} = **{fmt_usd(tot['val'])}**."
        )
        return tot, cur, nc, nota

    if cur and nc and cur["end"] != nc["end"]:
        fechas_nc = {x["end"]: x for x in s_nc}
        comun = next((x for x in s_cur if x["end"] in fechas_nc), None)
        if comun:
            nc_m = fechas_nc[comun["end"]]
            tot = {
                "end": comun["end"],
                "form": comun["form"] or nc_m["form"],
                "val": comun["val"] + nc_m["val"],
                "tag": f"{comun['tag']}+{nc_m['tag']}",
            }
            nota = (
                f"Deferred revenue alineado en fecha común {comun['end']}: c/p {fmt_usd(comun['val'])} + "
                f"l/p {fmt_usd(nc_m['val'])} = **{fmt_usd(tot['val'])}**."
            )
            return tot, comun, nc_m, nota
        rec = cur if cur["end"] >= nc["end"] else nc
        nota = (
            f"Deferred revenue c/p ({cur['end']}) y l/p ({nc['end']}) en fechas distintas; "
            "no se suman automáticamente — revisar Balance del 10-Q/10-K."
        )
        return rec, cur, nc, nota

    if cur or nc:
        unico = cur or nc
        lado = "c/p" if cur else "l/p"
        nota = f"Deferred revenue XBRL solo reporta tramo {lado} ({fmt_usd(unico['val'])} al {unico['end']}); verificar si existe pasivo l/p o prepaid lease revenue en balance."
        return unico, cur, nc, nota

    s_tot = _extraer_serie_instante(gaap, TAGS_DEF_REV, n=2)
    if s_tot:
        return s_tot[0], None, None, ""
    return None, None, None, ""


def _resolver_series_capex(gaap, n=4):
    """Combina PaymentsToAcquireProductiveAssets y PaymentsToAcquirePropertyPlantAndEquipment
    sin duplicar: si ambos existen en el mismo periodo (end, dur), toma max() y avisa."""
    s_prod = _extraer_serie_flujo(gaap, ["PaymentsToAcquireProductiveAssets"], n=max(n, 6))
    s_ppe = _extraer_serie_flujo(gaap, ["PaymentsToAcquirePropertyPlantAndEquipment"], n=max(n, 6))
    s_ifrs = _extraer_serie_flujo(gaap, ["PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"], n=max(n, 6))

    avisos = []
    if not s_prod and not s_ppe:
        if s_ifrs:
            return s_ifrs[:n], []
        return [], ["Sin tag XBRL de CapEx estándar; revisar tabla Cash Flow (Investing) del 10-Q/10-K."]

    mapa_prod = {(d["end"], d["dur"]): d for d in s_prod}
    mapa_ppe = {(d["end"], d["dur"]): d for d in s_ppe}
    claves = set(mapa_prod.keys()) | set(mapa_ppe.keys())
    combinados = []
    aviso_coexist = False
    for k in claves:
        dp = mapa_prod.get(k)
        de = mapa_ppe.get(k)
        if dp and de:
            eleg = dp if dp["val"] >= de["val"] else de
            combinados.append(eleg)
            if not aviso_coexist and abs(dp["val"] - de["val"]) > max(1.0, max(abs(dp["val"]), abs(de["val"])) * 0.02):
                avisos.append(
                    f"CapEx {k[0]} ({k[1]}): coexisten `ProductiveAssets` ({fmt_usd(dp['val'])}) y `PP&E` ({fmt_usd(de['val'])}); "
                    "se muestra el mayor sin sumarlos — contrastar tabla Investing para no duplicar ni omitir GPUs/hardware."
                )
                aviso_coexist = True
        else:
            combinados.append(dp or de)

    combinados.sort(key=lambda x: (x["end"], x["dur"] == "12m", x["dur"] == "9m"), reverse=True)
    return combinados[:n], avisos


def _detectar_lineas_hw_investing(texto_filing, max_lineas=4):
    """Escanea el informe periódico en busca de líneas de CapEx de hardware/GPUs/depósitos de equipos."""
    if not texto_filing:
        return []
    pat = re.compile(
        r"(?:payments?\s+for|purchases?\s+of|deposits?\s+(?:for|on)|prepayments?\s+(?:for|on)|additions?\s+to)"
        r"[^.\n]{0,80}?(?:hardware|gpu|gpus|ai\s+cloud|mining\s+hardware|computer\s+equipment|servers?|data\s+center\s+equipment)",
        re.I,
    )
    encontradas = []
    vistos = set()
    for ln in texto_filing.splitlines():
        ln_c = re.sub(r"\s+", " ", ln).strip()
        if len(ln_c) < 18 or len(ln_c) > 260:
            continue
        if pat.search(ln_c):
            clave = ln_c[:70].lower()
            if clave not in vistos:
                vistos.add(clave)
                encontradas.append(ln_c)
                if len(encontradas) >= max_lineas:
                    break
    return encontradas


# ─── CONEXIÓN PASIVA AL REGISTRO CENTRALIZADO (registro_clasificacion.json) ───
_CLAVES_NIVEL = {
    "ANCLA", "ANCLAS", "CANDIDATA", "CANDIDATAS", "VIGILANCIA_ALTA",
    "VIGILANCIA_DEBIL", "DESCARTADA", "DESCARTADAS", "PENDIENTE", "PENDIENTES",
    "ENFOQUE_EXCLUIDO", "RADAR_TACTICO",
}


def _normalizar_entrada_registro(ent, fuente, nivel_ctx=""):
    """Normaliza una entrada de registro_clasificacion.json o sync_monitores.json."""
    nota = ent.get("nota_total")
    if nota is None:
        nota = ent.get("nota_num")
    if nota is None and isinstance(ent.get("nota"), (int, float)):
        nota = ent.get("nota")
    nivel = ent.get("nivel") or ent.get("estado") or nivel_ctx or "s/d"
    return {
        "fuente": fuente,
        "id": ent.get("id") or "",
        "vertical": ent.get("vertical") or "",
        "carril": ent.get("carril") or "",
        "ticker": ent.get("ticker") or ent.get("symbol") or "",
        "nombre": ent.get("nombre") or "",
        "rol": ent.get("rol") or "",
        "nivel": str(nivel).strip().upper(),
        "nota": nota,
        "fecha_auditoria": ent.get("fecha_auditoria") or ent.get("fecha") or "",
        "subnotas": ent.get("subnotas"),
        "resumen": ent.get("resumen") or "",
        "catalizador": ent.get("catalizador") or "",
        "invalidacion": ent.get("invalidacion") or "",
    }


def _buscar_entrada_registro(data, objetivos, fuente, nivel_ctx=""):
    """Busca coincidencia exacta por ticker, cik_o_slug o id en registro_clasificacion.json o sync_monitores.json."""
    objs_up = {str(o).strip().upper() for o in objetivos if o}
    objs_low = {str(o).strip().lower() for o in objetivos if o}
    if not objs_up:
        return None

    # 1. Esquema oficial de registro_clasificacion.json (dict con clave 'activos': list[dict])
    if isinstance(data, dict) and isinstance(data.get("activos"), list):
        for item in data["activos"]:
            if not isinstance(item, dict):
                continue
            cands = (
                item.get("ticker"),
                item.get("cik_o_slug"),
                item.get("id"),
                (str(item.get("id") or "").split(":")[-1] if ":" in str(item.get("id") or "") else ""),
            )
            if any(
                str(c or "").strip().upper() in objs_up or str(c or "").strip().lower() in objs_low
                for c in cands
            ):
                return _normalizar_entrada_registro(item, fuente)

    # 2. Esquema oficial de sync_monitores.json (dict con clave 'verticales': {V: {NIVEL: [dict]}})
    if isinstance(data, dict) and isinstance(data.get("verticales"), dict):
        for vert, grupos in data["verticales"].items():
            if not isinstance(grupos, dict):
                continue
            for niv, lista in grupos.items():
                if not isinstance(lista, list):
                    continue
                for item in lista:
                    if not isinstance(item, dict):
                        continue
                    cands = (item.get("ticker"), item.get("cik_o_slug"))
                    if any(
                        str(c or "").strip().upper() in objs_up or str(c or "").strip().lower() in objs_low
                        for c in cands
                    ):
                        ent = dict(item)
                        ent.setdefault("vertical", vert)
                        return _normalizar_entrada_registro(ent, fuente, nivel_ctx=niv)

    # 3. Respaldo genérico recursivo (por si el usuario usa un JSON personalizado)
    if isinstance(data, dict):
        for k, v in data.items():
            ku = str(k).strip().upper()
            prox_nivel = ku if ku in _CLAVES_NIVEL else nivel_ctx
            if (ku in objs_up or str(k).strip().lower() in objs_low) and isinstance(v, dict):
                return _normalizar_entrada_registro(v, fuente, nivel_ctx=nivel_ctx)
            if isinstance(v, (dict, list)):
                h = _buscar_entrada_registro(v, objetivos, fuente, prox_nivel)
                if h is not None:
                    return h
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                cands = (item.get("ticker"), item.get("symbol"), item.get("id"), item.get("slug"), item.get("cik_o_slug"))
                if any(
                    str(c or "").strip().upper() in objs_up or str(c or "").strip().lower() in objs_low
                    for c in cands
                ):
                    return _normalizar_entrada_registro(item, fuente, nivel_ctx=nivel_ctx)
            elif isinstance(item, str) and item.strip().upper() in objs_up:
                return _normalizar_entrada_registro({"ticker": item.strip().upper()}, fuente, nivel_ctx=nivel_ctx)
    return None


def cargar_clasificacion_local(*objetivos):
    """Lee registro_clasificacion.json (prioritario) o sync_monitores.json si existen en el repo."""
    claves = [o for o in objetivos if o and str(o).strip()]
    if not claves:
        return None
    rutas = [
        Path(os.getenv("REGISTRO_CLASIFICACION_PATH") or "datos/registro_clasificacion.json"),
        Path(os.getenv("SYNC_MONITORES_PATH") or "datos/sync_monitores.json"),
    ]
    for ruta in rutas:
        if not ruta.is_file():
            continue
        try:
            data = json.loads(ruta.read_text(encoding="utf-8"))
        except Exception:
            continue
        ent = _buscar_entrada_registro(data, claves, ruta.name)
        if ent:
            return ent
    return None


def _formatear_clasificacion_linea(clasif):
    """Devuelve (resumen_corto, linea_markdown) para cabecera y caption de Telegram."""
    if not clasif:
        return "", ""
    nivel = clasif.get("nivel") or "s/d"
    nota = clasif.get("nota")
    fecha_aud = clasif.get("fecha_auditoria") or ""
    vert = clasif.get("vertical") or ""
    resumen = f"{nivel}" + (f" ({nota:.1f}/10)" if isinstance(nota, (int, float)) else "")
    partes_extra = []
    if vert:
        partes_extra.append(f"Vertical: {vert}")
    if fecha_aud:
        partes_extra.append(f"Auditoría: {fecha_aud}")
    extra = (" · " + " · ".join(partes_extra)) if partes_extra else ""
    linea = f"- **Clasificación registrada ({clasif['fuente']}):** `{resumen}`{extra}"
    return resumen, linea


def generar_resumen_xbrl(facts, texto_filing="", filing_date_iso="", avisos=None):
    gaap = _combinar_taxonomias(facts)
    if not gaap:
        return "_Sin hechos XBRL disponibles._"

    lineas = []
    # Balance (instantes)
    def _val_inst(tags, unidad="USD"):
        s = _extraer_serie_instante(gaap, tags, unidad=unidad, n=2)
        return s[0] if s else None

    caja = _val_inst(TAGS_CAJA)
    caja_r = _val_inst(TAGS_CAJA_REST)
    d_lp_tot = _val_inst(TAGS_DEUDA_LP_TOT)
    d_lp_sen = _val_inst(TAGS_DEUDA_LP_SENIOR)
    d_lp_conv = _val_inst(TAGS_DEUDA_LP_CONV)
    d_cp_tot = _val_inst(TAGS_DEUDA_CP_TOT)
    d_cp_conv = _val_inst(TAGS_DEUDA_CP_CONV)
    d_assets = _val_inst(TAGS_ASSETS)

    ref_bal_end = caja["end"] if caja else (d_assets["end"] if d_assets else "")
    def_rev_tot, def_rev_c, def_rev_nc, nota_def_rev = _resolver_deferred_revenue(gaap, ref_bal_end)
    acc_xbrl = _val_inst(TAGS_ACCIONES, unidad="shares")
    acc_port_val, acc_port_fecha, aviso_acc, detalle_acc = _validar_acciones_xbrl(
        acc_xbrl, filing_date_iso, texto_filing
    )

    # Suma segura Senior + Convertibles cuando evita sombrear tramos (mismo criterio v3.4)
    d_lp_suma = None
    if d_lp_sen and d_lp_conv and d_lp_sen["end"] == d_lp_conv["end"]:
        d_lp_suma = {"end": d_lp_sen["end"], "form": d_lp_sen["form"], "val": d_lp_sen["val"] + d_lp_conv["val"], "tag": f"{d_lp_sen['tag']}+{d_lp_conv['tag']}"}
    d_lp_eleg = d_lp_tot
    if d_lp_suma and (not d_lp_tot or d_lp_suma["val"] > d_lp_tot["val"] * 1.10):
        d_lp_eleg = d_lp_suma

    d_cp_eleg = d_cp_tot
    if d_cp_conv and (not d_cp_tot or (d_cp_conv["end"] == d_cp_tot["end"] and d_cp_conv["val"] > d_cp_tot["val"] * 1.10)):
        d_cp_eleg = d_cp_conv

    instantes = [
        ("Caja e inv. c/p", caja),
        ("Caja restringida", caja_r),
        ("Deuda l/p (elegida)", d_lp_eleg),
        ("  ↳ Deuda l/p Senior/Secured", d_lp_sen),
        ("  ↳ Deuda l/p Convertible", d_lp_conv),
        ("Deuda c/p (elegida)", d_cp_eleg),
        ("Pasivo por leases operativos", _val_inst(TAGS_LEASES_OP)),
        ("Pasivo por warrants / derivados", _val_inst(TAGS_WARRANT_LIAB)),
        ("Fondo de comercio (Goodwill)", _val_inst(TAGS_GOODWILL)),
        ("Intangibles netos", _val_inst(TAGS_INTANG)),
        ("Activos contractuales", _val_inst(TAGS_CONTRACT_ASSET)),
        ("Ingresos diferidos / pasivo contr. (total)", def_rev_tot),
        ("  ↳ Pasivo contractual c/p", def_rev_c),
        ("  ↳ Pasivo contractual l/p", def_rev_nc),
        ("RPO (obligaciones pendientes)", _val_inst(TAGS_RPO)),
        ("Activos totales", d_assets),
        ("Patrimonio neto", _val_inst(TAGS_EQUITY)),
        (
            "Acciones en portada del filing",
            {"val": acc_port_val, "end": acc_port_fecha, "form": "portada", "tag": "cover_page"}
            if acc_port_val else None,
        ),
        ("Acciones en circulación (XBRL)", acc_xbrl),
    ]
    lineas.append("#### Balance e hitos de instante (XBRL oficial)\n")
    lineas.append("| Concepto | Valor | Fecha corte | Form | Etiqueta XBRL |")
    lineas.append("|---|---:|---|---|---|")
    for nombre, d in instantes:
        if not d:
            continue
        val_txt = f"{d['val'] / 1e6:,.2f}M acc." if "Acciones" in nombre else fmt_usd(d["val"])
        lineas.append(f"| {nombre} | {val_txt} | {d['end']} | {d['form']} | `{d['tag']}` |")

    # Nota de deuda neta rápida (v1.3: no mezclar fechas distintas)
    def _d_ok(d):
        if not d:
            return False
        if not ref_bal_end:
            return True
        d1, d2 = parsear_fecha_iso(d["end"]), parsear_fecha_iso(ref_bal_end)
        return bool(d1 and d2 and abs((d2 - d1).days) <= 45)

    if caja and (d_lp_eleg or d_cp_eleg):
        lp_ok = d_lp_eleg if _d_ok(d_lp_eleg) else None
        cp_ok = d_cp_eleg if _d_ok(d_cp_eleg) else None
        if lp_ok or cp_ok:
            deuda_tot = (lp_ok["val"] if lp_ok else 0.0) + (cp_ok["val"] if cp_ok else 0.0)
            lineas.append(f"\n_Nota rápida XBRL: Deuda bruta (sin leases) = **{fmt_usd(deuda_tot)}** · Caja libre = **{fmt_usd(caja['val'])}** · Deuda neta = **{fmt_usd(deuda_tot - caja['val'])}** (verificar notas de deuda post-cierre)._")
        if (d_lp_eleg and not lp_ok) or (d_cp_eleg and not cp_ok):
            lineas.append(f"\n_Aviso deuda neta: algún tramo de deuda está desfasado >45d respecto a la fecha de balance ({ref_bal_end}); no se ha sumado automáticamente._")

    # Flujos (últimos 4 cortes)
    lineas.append("\n#### Cuenta de resultados y flujos (últimos cortes XBRL)\n")
    lineas.append("| Concepto | Periodo | Dur. | Valor | Form |")
    lineas.append("|---|---|---:|---:|---|")
    avisos_capex = []
    for nombre, tags in [
        ("Ingresos", TAGS_ING),
        ("Ingresos intereses op. (CRCL/fintech)", TAGS_INT_OP),
        ("Beneficio bruto", TAGS_GP),
        ("Resultado operativo (EBIT)", TAGS_EBIT),
        ("Beneficio neto", TAGS_NI),
        ("Flujo operativo (CFO)", TAGS_CFO),
        ("CapEx (PP&E / activos prod.)", None),
        ("Gasto financiero / intereses", TAGS_INT_EXP),
        ("SBC (compensación en acciones)", TAGS_SBC),
    ]:
        if nombre.startswith("CapEx"):
            serie, avisos_capex = _resolver_series_capex(gaap, n=4)
        elif nombre == "Ingresos":
            serie = _extraer_serie_flujo_multi(gaap, tags, n=4, preferir_mayor=True)
        elif nombre.startswith("Gasto financiero"):
            serie = _extraer_serie_flujo_multi(gaap, tags, n=4, preferir_no_cero=True)
        else:
            serie = _extraer_serie_flujo(gaap, tags, n=4)
        for d in serie:
            lineas.append(f"| {nombre} | {d['start']} → {d['end']} | {d['dur']} | {fmt_usd(d['val'])} | {d['form']} |")

    # Notas de verificación v1.2
    notas = []
    if nota_def_rev:
        notas.append(nota_def_rev)
    if detalle_acc:
        notas.append(detalle_acc)
    if aviso_acc:
        notas.append(aviso_acc)
        if avisos is not None:
            avisos.append(aviso_acc)

    for av in avisos_capex:
        notas.append(av)
        if avisos is not None:
            avisos.append(av)

    lineas_hw = _detectar_lineas_hw_investing(texto_filing)
    if lineas_hw:
        av_hw = "CapEx Investing menciona compras de hardware/GPUs; contrastar tabla Cash Flow (Investing) con XBRL."
        notas.append(av_hw)
        if avisos is not None:
            avisos.append(av_hw)

    # Contraste rápido Revenues vs RevenueFromContractWithCustomerExcludingAssessedTax
    s_rev = _extraer_serie_flujo(gaap, ["Revenues"], n=4)
    s_asc = _extraer_serie_flujo(gaap, ["RevenueFromContractWithCustomerExcludingAssessedTax"], n=4)
    if s_rev and s_asc:
        m_rev = {(x["end"], x["dur"]): x for x in s_rev}
        for x in s_asc:
            r = m_rev.get((x["end"], x["dur"]))
            if r and abs(r["val"] - x["val"]) > max(1.0, abs(r["val"]) * 0.01):
                notas.append(
                    f"Ingresos {x['end']} ({x['dur']}): `Revenues`={fmt_usd(r['val'])} vs. "
                    f"`RevenueFromContractWithCustomerExcludingAssessedTax`={fmt_usd(x['val'])}; "
                    "usar el total consolidado del P&G."
                )
                break

    if notas:
        lineas.append("\n**Notas de auditoría XBRL (v1.3):**")
        lineas.extend(f"- {n}" for n in notas)
    if lineas_hw:
        lineas.append("\n**Líneas hardware/GPUs detectadas en el informe:**")
        lineas.extend(f"> {ln}" for ln in lineas_hw)

    return "\n".join(lineas)


# ─── VALIDACIÓN DEL SNAPSHOT DE MERCADO ───────────────────────────────────────
def validar_snapshot_mercado(datos, tolerancia_mcap_pct=10.0, tolerancia_ev_pct=15.0):
    """Contrasta MCap=precio×acciones y EV=MCap+deuda−caja; nunca rellena datos ausentes."""
    resultado = dict(datos or {})
    precio = _a_float(resultado.get("precio"))
    acciones = _a_float(resultado.get("acciones"))
    mcap = _a_float(resultado.get("mcap"))
    ev = _a_float(resultado.get("ev"))
    deuda = _a_float(resultado.get("deuda_total"))
    caja = _a_float(resultado.get("caja_total"))

    mcap_calculada = None
    diff_mcap = None
    if precio is not None and acciones is not None and mcap is not None and precio > 0 and acciones > 0 and mcap > 0:
        mcap_calculada = precio * acciones
        diff_mcap = abs(mcap_calculada - mcap) / mcap * 100
        estado_mcap = "OK" if diff_mcap <= tolerancia_mcap_pct else "DATO INCONSISTENTE"
        detalle_mcap = (
            f"{estado_mcap}: precio × acciones = {fmt_usd(mcap_calculada)}; "
            f"proveedor = {fmt_usd(mcap)}; diferencia {diff_mcap:.1f}% "
            f"(tolerancia {tolerancia_mcap_pct:.0f}%)."
        )
    else:
        estado_mcap = "NO VERIFICABLE"
        detalle_mcap = "NO VERIFICABLE: faltan precio, acciones en circulación o capitalización."

    ev_calculado = None
    diff_ev = None
    if estado_mcap != "OK":
        estado_ev = "NO USAR"
        detalle_ev = "NO USAR: la capitalización no ha superado su validación."
    elif ev is None or deuda is None or caja is None:
        estado_ev = "NO VERIFICABLE"
        detalle_ev = "NO VERIFICABLE: faltan EV, deuda total o caja total para reconciliar."
    else:
        ev_calculado = mcap + deuda - caja
        if ev <= 0 or ev_calculado <= 0:
            estado_ev = "NO USAR"
            detalle_ev = (
                f"NO USAR: EV no positivo (proveedor {fmt_usd(ev)}; "
                f"cálculo aproximado {fmt_usd(ev_calculado)})."
            )
        else:
            diff_ev = abs(ev - ev_calculado) / max(abs(ev), abs(ev_calculado)) * 100
            estado_ev = "OK" if diff_ev <= tolerancia_ev_pct else "DATO INCONSISTENTE"
            detalle_ev = (
                f"{estado_ev}: MCap + deuda − caja = {fmt_usd(ev_calculado)}; "
                f"EV proveedor = {fmt_usd(ev)}; diferencia {diff_ev:.1f}% "
                f"(tolerancia {tolerancia_ev_pct:.0f}%)."
            )

    resultado.update({
        "mcap_calculada": mcap_calculada,
        "mcap_diferencia_pct": diff_mcap,
        "estado_mcap": estado_mcap,
        "detalle_mcap": detalle_mcap,
        "ev_calculado": ev_calculado,
        "ev_diferencia_pct": diff_ev,
        "estado_ev": estado_ev,
        "detalle_ev": detalle_ev,
        "multiples_ev_validos": estado_mcap == "OK" and estado_ev == "OK",
    })
    return resultado


# ─── DATOS DE MERCADO (YFINANCE OPCIONAL + YAHOO CHART FALLBACK) ─────────────
def obtener_mercado_sec(ticker):
    datos = {"fuente": "ninguna"}
    if not ticker or ticker.isdigit():
        return datos
    try:
        import yfinance as yf  # type: ignore

        t = yf.Ticker(ticker)
        info = t.info or {}
        if info.get("currentPrice") or info.get("regularMarketPrice"):
            datos = {
                "fuente": "yfinance",
                "precio": info.get("currentPrice") or info.get("regularMarketPrice"),
                "moneda": info.get("currency", "USD"),
                "mcap": info.get("marketCap"),
                "ev": info.get("enterpriseValue"),
                "acciones": info.get("sharesOutstanding"),
                "float_acc": info.get("floatShares"),
                "caja_total": info.get("totalCash"),
                "deuda_total": info.get("totalDebt"),
                "max_52s": info.get("fiftyTwoWeekHigh"),
                "min_52s": info.get("fiftyTwoWeekLow"),
                "ma_50": info.get("fiftyDayAverage"),
                "ma_200": info.get("twoHundredDayAverage"),
                "beta": info.get("beta"),
                "short_shares": info.get("sharesShort"),
                "short_pct_float": (info.get("shortPercentOfFloat") or 0) * 100 if info.get("shortPercentOfFloat") is not None else None,
                "short_ratio": info.get("shortRatio"),
                "target_mean": info.get("targetMeanPrice"),
                "target_high": info.get("targetHighPrice"),
                "target_low": info.get("targetLowPrice"),
                "n_analistas": info.get("numberOfAnalystOpinions"),
                "rating": info.get("recommendationKey"),
                "ev_rev": info.get("enterpriseToRevenue"),
                "ev_ebitda": info.get("enterpriseToEbitda"),
                "pb": info.get("priceToBook"),
                "pe_fwd": info.get("forwardPE"),
                "empleados": info.get("fullTimeEmployees"),
                "sector": info.get("sector"),
                "industria": info.get("industry"),
                "web": info.get("website"),
                "ir_web": info.get("irWebsite"),
            }
            return validar_snapshot_mercado(datos)
    except Exception:
        pass

    # Respaldo Yahoo Finance v8 chart (sin dependencias)
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=1y&interval=1d"
        j = get_json(url, pausa=0.2)
        res = ((j.get("chart") or {}).get("result") or [None])[0]
        if res:
            meta = res.get("meta") or {}
            closes = [c for c in (((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []) if c is not None]
            ma200 = sum(closes[-200:]) / len(closes[-200:]) if len(closes) >= 200 else None
            chg_1y = ((closes[-1] / closes[0]) - 1) * 100 if len(closes) >= 2 and closes[0] else None
            datos = {
                "fuente": "yahoo_chart_v8",
                "precio": meta.get("regularMarketPrice"),
                "moneda": meta.get("currency", "USD"),
                "max_52s": meta.get("fiftyTwoWeekHigh"),
                "min_52s": meta.get("fiftyTwoWeekLow"),
                "ma_200": ma200,
                "chg_1y": chg_1y,
            }
    except Exception as e:
        datos["error"] = str(e)
    return datos


# ─── FORM 4 XML PARSER ────────────────────────────────────────────────────────
_CODIGOS_F4 = {
    "P": "Compra abierta",
    "S": "Venta abierta",
    "M": "Ejercicio opción",
    "A": "Concesión/Award",
    "F": "Retención fiscal",
    "G": "Regalo/Donación",
    "D": "Cesión a emisor",
    "C": "Conversión",
    "J": "Otro",
}


def limpiar_prefijo_xsl(doc_name):
    # SEC `primaryDocument` en XMLs modernos viene como `xslF345X05/doc.xml`
    if "/" in doc_name and doc_name.lower().startswith("xsl"):
        return doc_name.split("/", 1)[1]
    return doc_name


def parsear_form4_xml(xml_bytes, fecha_filing=""):
    res = {"owner": "s/d", "rol": "", "txs": [], "n_deriv": 0, "es_10b51": False}
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return res

    texto_completo = xml_bytes.decode("utf-8", errors="replace")
    aff = (root.findtext(".//aff10b5One") or "").strip().lower()
    if aff in ("1", "true"):
        res["es_10b51"] = True
    elif aff in ("0", "false"):
        res["es_10b51"] = False
    else:
        res["es_10b51"] = bool(
            re.search(
                r"(?<!not\s)(?<!no\s)pursuant\s+to\s+(?:a\s+)?(?:rule\s+)?10b5[- ]1",
                texto_completo,
                re.I,
            )
        )

    owner_n = root.find(".//reportingOwnerId/rptOwnerName")
    if owner_n is not None and owner_n.text:
        res["owner"] = owner_n.text.strip()

    rel = root.find(".//reportingOwnerRelationship")
    if rel is not None:
        roles = []
        if (rel.findtext("isDirector") or "").strip() in ("1", "true"):
            roles.append("Director")
        if (rel.findtext("isOfficer") or "").strip() in ("1", "true"):
            t = (rel.findtext("officerTitle") or "Officer").strip()
            roles.append(t)
        if (rel.findtext("isTenPercentOwner") or "").strip() in ("1", "true"):
            roles.append("10% Owner")
        res["rol"] = ", ".join(roles) or "Insider"

    for tx in root.findall(".//nonDerivativeTransaction"):
        tx_date = (tx.findtext(".//transactionDate/value") or fecha_filing).strip()
        code = (tx.findtext(".//transactionCoding/transactionCode") or "").strip().upper()
        shares = _a_float(tx.findtext(".//transactionAmounts/transactionShares/value"))
        price = _a_float(tx.findtext(".//transactionAmounts/transactionPricePerShare/value"))
        ad = (tx.findtext(".//transactionAmounts/transactionAcquiredDisposedCode/value") or "").strip().upper()
        post = _a_float(tx.findtext(".//postTransactionAmounts/sharesOwnedFollowingTransaction/value"))
        valor = (shares * price) if (shares is not None and price is not None) else None
        res["txs"].append({
            "filing_date": fecha_filing,
            "tx_date": tx_date,
            "owner": res["owner"],
            "rol": res["rol"],
            "code": code,
            "ad": ad,
            "shares": shares,
            "price": price,
            "valor": valor,
            "post": post,
            "es_10b51": res["es_10b51"],
        })

    res["n_deriv"] = len(root.findall(".//derivativeTransaction"))
    return res


# ─── CARGA PAGINADA DE FILINGS DE SUBMISSIONS ─────────────────────────────────
def recolectar_filings_recientes(subs, limite_fecha, max_archivos_extra=3):
    """Combina filings.recent + hasta `max_archivos_extra` archivos históricos si hace falta."""
    bloques = [((subs.get("filings") or {}).get("recent") or {})]
    archivos_extra = ((subs.get("filings") or {}).get("files") or [])
    extra_cargados = 0

    def _oldest(b):
        fechas = b.get("filingDate") or []
        return parsear_fecha_iso(fechas[-1]) if fechas else None

    for info in archivos_extra:
        if extra_cargados >= max_archivos_extra:
            break
        mas_antiguo = _oldest(bloques[-1])
        if mas_antiguo and mas_antiguo < limite_fecha:
            break
        fname = info.get("name")
        if not fname:
            continue
        try:
            bloques.append(sec_json(f"https://data.sec.gov/submissions/{fname}", pausa=0.2))
            extra_cargados += 1
        except Exception:
            break

    registros = []
    for b in bloques:
        forms = b.get("form") or []
        dates = b.get("filingDate") or []
        accs = b.get("accessionNumber") or []
        docs = b.get("primaryDocument") or []
        items_list = b.get("items") or []
        descs = b.get("primaryDocDescription") or []
        n = min(len(forms), len(dates), len(accs), len(docs))
        for i in range(n):
            fdate = parsear_fecha_iso(dates[i])
            if not fdate:
                continue
            it_raw = items_list[i] if i < len(items_list) else ""
            if isinstance(it_raw, list):
                it_txt = ", ".join(str(x) for x in it_raw)
            else:
                it_txt = str(it_raw or "")
            registros.append({
                "form": str(forms[i]).strip().upper(),
                "date": dates[i],
                "date_obj": fdate,
                "acc": accs[i],
                "acc_nodash": accs[i].replace("-", ""),
                "doc": docs[i],
                "items": it_txt,
                "desc": str(descs[i] if i < len(descs) else ""),
            })
    return registros


def parsear_anexos_index_htm(html_bytes, doc_principal=""):
    """Extrae pares `(tipo, filename)` de la tabla oficial `{acc}-index.htm` de EDGAR."""
    if not html_bytes:
        return []
    txt = html_bytes.decode("utf-8", errors="replace")
    doc_low = (doc_principal or "").lower()
    anexos = []
    vistos = set()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", txt, flags=re.I | re.S):
        tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.I | re.S)
        if len(tds) < 4:
            continue
        m_href = re.search(r'href="([^"]+)"', tds[2], flags=re.I)
        if not m_href:
            continue
        href = m_href.group(1).strip()
        # Quitar prefijo `/ix?doc=/Archives/.../` si existe
        if "doc=" in href:
            href = urllib.parse.unquote(href.split("doc=", 1)[1])
        fname = href.rsplit("/", 1)[-1].split("?", 1)[0].strip()
        tipo = re.sub(r"<[^>]+>", "", tds[3]).strip().upper()
        desc = re.sub(r"<[^>]+>", "", tds[1]).strip()
        fl = fname.lower()
        if not fname or fl == doc_low or not fl.endswith((".htm", ".html", ".txt")):
            continue
        if fl in vistos:
            continue
        if tipo.startswith("EX-99") or tipo.startswith("EX-10"):
            vistos.add(fl)
            anexos.append({"tipo": tipo, "name": fname, "desc": desc})
    return anexos


# ─── GENERADOR PRINCIPAL: CARRIL A (SEC) ──────────────────────────────────────
def generar_dossier_sec(objetivo, dias=90, incluir_10k=False):
    hoy = date.today()
    limite_8k = hoy - timedelta(days=dias)
    limite_f4 = hoy - timedelta(days=180)
    limite_13 = hoy - timedelta(days=365)
    errores = []
    stats = {}

    # 1. Resolver CIK y ticker
    raw_tickers = sec_json("https://www.sec.gov/files/company_tickers.json", pausa=0.15)
    ticker_input = objetivo.strip().upper()
    cik = None
    ticker = ticker_input
    nombre_base = ticker_input
    if ticker_input.isdigit():
        cik = int(ticker_input)
        for v in raw_tickers.values():
            if int(v["cik_str"]) == cik:
                ticker = v["ticker"].upper()
                nombre_base = v["title"]
                break
    else:
        for v in raw_tickers.values():
            if v["ticker"].upper() == ticker_input:
                cik = int(v["cik_str"])
                nombre_base = v["title"]
                break
    if cik is None:
        raise RuntimeError(f"Ticker/CIK '{objetivo}' no encontrado en SEC EDGAR company_tickers.json")

    cik10 = f"{cik:010d}"
    print(f"[SEC] {ticker} ({nombre_base}) — CIK {cik10}")

    # 2. Submissions + listado de filings
    subs = sec_json(f"https://data.sec.gov/submissions/CIK{cik10}.json", pausa=0.2)
    nombre = subs.get("name") or nombre_base
    registros = recolectar_filings_recientes(subs, limite_13, max_archivos_extra=3)

    # 3. Datos de mercado
    mkt = obtener_mercado_sec(ticker)

    # 4. XBRL companyfacts
    facts = {}
    try:
        facts = sec_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json", pausa=0.2)
    except Exception as e:
        errores.append(f"XBRL companyfacts: {e}")

    # 5. Último informe periódico (10-Q / 10-K / 20-F / 40-F)
    periodicos = [r for r in registros if r["form"] in ("10-Q", "10-Q/A", "10-K", "10-K/A", "20-F", "40-F")]
    # Priorizar originales sobre /A salvo que /A sea posterior y no haya nada más
    periodicos_orig = [r for r in periodicos if not r["form"].endswith("/A")]
    ultimo_per = (periodicos_orig or periodicos)[0] if (periodicos_orig or periodicos) else None
    ultimo_anual = next((r for r in periodicos_orig if r["form"] in ("10-K", "20-F", "40-F")), None)

    secciones_per = []
    banderas_per = []
    url_per = ""
    txt_p = ""
    if ultimo_per:
        url_per = f"https://www.sec.gov/Archives/edgar/data/{cik}/{ultimo_per['acc_nodash']}/{ultimo_per['doc']}"
        try:
            raw_p = sec_bytes(url_per, pausa=0.25, max_bytes=MAX_BYTES_FILING)
            txt_p = html_a_texto_limpio(raw_p)
            if len(txt_p) < 200:
                errores.append(f"Parser {ultimo_per['form']} ({ultimo_per['date']}) devolvió solo {len(txt_p)} chars de {len(raw_p):,} bytes.")
            es_anual = ultimo_per["form"] in ("10-K", "10-K/A", "20-F", "40-F")
            banderas_per = escanear_banderas(txt_p, PATRON_BANDERAS_SEC)
            secciones_per = extraer_secciones_periodico(txt_p, es_10k=es_anual)
        except Exception as e:
            errores.append(f"Descarga {ultimo_per['form']} ({ultimo_per['date']}): {e}")

    secciones_10k_extra = []
    url_10k_extra = ""
    if incluir_10k and ultimo_anual and (not ultimo_per or ultimo_anual["acc"] != ultimo_per["acc"]):
        url_10k_extra = f"https://www.sec.gov/Archives/edgar/data/{cik}/{ultimo_anual['acc_nodash']}/{ultimo_anual['doc']}"
        try:
            raw_k = sec_bytes(url_10k_extra, pausa=0.25, max_bytes=MAX_BYTES_FILING)
            txt_k = html_a_texto_limpio(raw_k)
            secs_k = extraer_secciones_periodico(txt_k, es_10k=True)
            # Filtrar a notas clave + ICFR para no inflar el dossier
            secciones_10k_extra = [s for s in secs_k if any(k in s[0] for k in ("Deuda", "Arrendamientos", "Partes relacionadas", "Warrants", "ICFR", "Liquidez"))]
        except Exception as e:
            errores.append(f"Descarga anual extra {ultimo_anual['form']}: {e}")

    # 6. 8-K / 8-K/A / 6-K de los últimos `dias` (máx 15)
    ocho_ks = [r for r in registros if r["form"] in ("8-K", "8-K/A", "6-K") and r["date_obj"] >= limite_8k][:15]
    bloques_8k = []
    for r in ocho_ks:
        base_dir = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['acc_nodash']}"
        url_doc = f"{base_dir}/{r['doc']}"
        b_items = [f"### {r['form']} · {r['date']} · Items: `{r['items'] or 's/d'}`", f"- **URL oficial:** {url_doc}"]
        anexos_tipados = []
        try:
            idx_htm = sec_bytes(f"{base_dir}/{r['acc']}-index.htm", pausa=0.15, max_bytes=500_000)
            anexos_tipados = parsear_anexos_index_htm(idx_htm, doc_principal=r["doc"])
        except Exception:
            anexos_tipados = []

        if not anexos_tipados:
            try:
                idx_j = sec_json(f"{base_dir}/index.json", pausa=0.15)
                for ax in ((idx_j.get("directory") or {}).get("item") or []):
                    nm = ax.get("name") or ""
                    nml = nm.lower()
                    if not nml.endswith((".htm", ".html", ".txt")) or nml == r["doc"].lower() or "index" in nml:
                        continue
                    if re.search(r"(?:ex|exhibit)[-_]?99", nml):
                        anexos_tipados.append({"tipo": "EX-99", "name": nm, "desc": ""})
                    elif re.search(r"(?:ex|exhibit)[-_]?10", nml):
                        anexos_tipados.append({"tipo": "EX-10", "name": nm, "desc": ""})
            except Exception:
                pass

        # Cuerpo principal 8-K/6-K
        try:
            raw_8 = sec_bytes(url_doc, pausa=0.15, max_bytes=2_000_000)
            txt_8 = recortar_safe_harbor(recortar_portada_8k(html_a_texto_limpio(raw_8)))
            if len(txt_8) < 40 and len(raw_8) > 1000:
                errores.append(f"Parser {r['form']} ({r['date']}) devolvió solo {len(txt_8)} chars.")
            flags_8 = escanear_banderas(txt_8, PATRON_BANDERAS_SEC)
            if flags_8:
                b_items.append(f"- **Banderas detectadas:** {', '.join(flags_8)}")
            b_items.append("\n" + recortar_limpio(txt_8, 12_000))
        except Exception as e:
            b_items.append(f"- _No se pudo leer cuerpo principal: {e}_")

        # Anexos EX-99 y EX-10 (detectados por tipo oficial en -index.htm o fallback por nombre)
        ex99_visto = 0
        ex10_visto = 0
        for ax in anexos_tipados:
            nm = ax.get("name") or ""
            tipo_ax = (ax.get("tipo") or "").upper()
            if tipo_ax.startswith("EX-99") and ex99_visto < 3:
                ex99_visto += 1
                url_ax = f"{base_dir}/{nm}"
                try:
                    raw_ax = sec_bytes(url_ax, pausa=0.15, max_bytes=2_500_000)
                    txt_ax = recortar_safe_harbor(html_a_texto_limpio(raw_ax))
                    flags_ax = escanear_banderas(txt_ax, PATRON_BANDERAS_SEC)
                    b_items.append(f"\n#### Anexo prensa `{nm}` — {url_ax}")
                    if flags_ax:
                        b_items.append(f"- **Banderas:** {', '.join(flags_ax)}")
                    b_items.append(recortar_limpio(txt_ax, 18_000))
                except Exception as e:
                    b_items.append(f"\n- Anexo `{nm}` error: {e}")
            elif tipo_ax.startswith("EX-10") and ex10_visto < 3:
                ex10_visto += 1
                url_ax = f"{base_dir}/{nm}"
                try:
                    raw_ax = sec_bytes(url_ax, pausa=0.15, max_bytes=3_000_000)
                    txt_ax = html_a_texto_limpio(raw_ax)
                    flags_ax = escanear_banderas(txt_ax, PATRON_BANDERAS_SEC)
                    snippets = extraer_extractos_keyword(
                        txt_ax,
                        [
                            r"take[- ]or[- ]pay|minimum\s+purchase|prepayment",
                            r"completion\s+guarantee|credit\s+support|backstop|guarantee",
                            r"termination\s+for\s+convenience|event\s+of\s+default",
                            r"interest\s+rate|coupon|maturity\s+date|covenant",
                            r"warrant|exercise\s+price|4\.99%|9\.99%|19\.99%|beneficial\s+ownership",
                            r"related\s+part|change\s+of\s+control|exclusiv",
                        ],
                        max_snippets=5,
                        radio=520,
                    )
                    b_items.append(f"\n#### Contrato material `{nm}` — {url_ax}")
                    if flags_ax:
                        b_items.append(f"- **Banderas:** {', '.join(flags_ax)}")
                    if snippets:
                        for sn in snippets:
                            b_items.append(f"> {sn}\n")
                    else:
                        b_items.append(recortar_limpio(txt_ax, 3_500))
                except Exception as e:
                    b_items.append(f"\n- Anexo `{nm}` error: {e}")

        bloques_8k.append("\n".join(b_items))

    # 7. Form 4 (180 días, máx 50)
    f4_list = [r for r in registros if r["form"] in ("4", "4/A") and r["date_obj"] >= limite_f4][:50]
    txs_f4 = []
    n_deriv_total = 0
    for r in f4_list:
        doc_xml = limpiar_prefijo_xsl(r["doc"])
        url_f4 = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['acc_nodash']}/{doc_xml}"
        try:
            xml_b = sec_bytes(url_f4, pausa=0.12, max_bytes=500_000)
            parsed = parsear_form4_xml(xml_b, fecha_filing=r["date"])
            txs_f4.extend(parsed["txs"])
            n_deriv_total += parsed["n_deriv"]
        except Exception:
            continue

    # 8. SC 13D / 13G / DEF 14A (365 días)
    sc_13 = [
        r for r in registros
        if r["date_obj"] >= limite_13 and re.search(r"(?:SC\s*13[DG]|SCHEDULE\s*13[DG])", r["form"])
    ][:8]
    def14a = next((r for r in registros if r["form"] == "DEF 14A" and r["date_obj"] >= limite_13 - timedelta(days=90)), None)

    bloques_13 = []
    for r in sc_13:
        doc_limpio = limpiar_prefijo_xsl(r["doc"])
        url_13 = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['acc_nodash']}/{doc_limpio}"
        try:
            raw_13 = sec_bytes(url_13, pausa=0.15, max_bytes=1_500_000)
            txt_13 = html_a_texto_limpio(raw_13)
            es_13d = "13D" in r["form"]
            extra = extraer_extractos_keyword(
                txt_13,
                [r"item\s*4[.\s]+purpose\s+of\s+transaction", r"percent\s+of\s+class|percentage\s+of\s+class", r"name\s+of\s+reporting\s+person"],
                max_snippets=4 if es_13d else 2,
                radio=500,
            )
            bloques_13.append(f"- **{r['form']} ({r['date']}):** {url_13}")
            for ex in extra[:2]:
                bloques_13.append(f"  > {ex}")
        except Exception:
            bloques_13.append(f"- **{r['form']} ({r['date']}):** {url_13}")

    extractos_proxy = []
    url_proxy = ""
    if def14a:
        url_proxy = f"https://www.sec.gov/Archives/edgar/data/{cik}/{def14a['acc_nodash']}/{def14a['doc']}"
        try:
            raw_pr = sec_bytes(url_proxy, pausa=0.2, max_bytes=6_000_000)
            txt_pr = html_a_texto_limpio(raw_pr)
            extractos_proxy = extraer_extractos_keyword(
                txt_pr,
                [
                    r"security\s+ownership\s+of\s+certain\s+beneficial\s+owners",
                    r"certain\s+relationships\s+and\s+related\s+transactions?|related\s+person\s+transactions?",
                    r"summary\s+compensation\s+table",
                ],
                max_snippets=3,
                radio=1_800,
            )
        except Exception as e:
            errores.append(f"DEF 14A: {e}")

    # ─── ENSAMBLAJE MARKDOWN SEC ──────────────────────────────────────────────
    out = [
        f"# Dossier de Auditoría SEC — {nombre} ({ticker})",
        f"_Generado automáticamente el {hoy.isoformat()} · Carril A (Empresas cotizadas SEC) · CIK `{cik10}` · Ventana 8-K/6-K: {dias} días · v{VERSION}_",
        f"- **Portal EDGAR:** https://www.sec.gov/edgar/browse/index.html?cik={cik10}",
        f"- **SIC / Sector:** {subs.get('sic', 's/d')} — {subs.get('sicDescription', 's/d')} · Estado incorp.: {subs.get('stateOfIncorporation', 's/d')} · Cierre fiscal: {subs.get('fiscalYearEnd', 's/d')}",
    ]
    if ultimo_per:
        out.append(f"- **Último informe periódico incluido:** {ultimo_per['form']} ({ultimo_per['date']}) — {url_per}")
    clasif = cargar_clasificacion_local(ticker, cik10)
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    if clasif_linea:
        out.append(clasif_linea)
    if banderas_per:
        out.append(f"- **Banderas globales en {ultimo_per['form']}:** {', '.join(banderas_per)}")
    out.append("")

    # Sección 1: Mercado
    out.append("## 1. Foto de mercado\n")
    if mkt.get("fuente") == "yfinance":
        out.append("| Métrica | Valor | Métrica | Valor |")
        out.append("|---|---:|---|---:|")
        mcap_txt = fmt_usd(mkt.get("mcap"))
        if mkt.get("estado_mcap") != "OK":
            mcap_txt += f" ({mkt.get('estado_mcap') or 'NO VERIFICABLE'})"
        out.append(f"| Precio | {fmt_px(mkt.get('precio'))} {mkt.get('moneda', '')} | Cap. bursátil | {mcap_txt} |")
        ev_txt = fmt_usd(mkt.get("ev"))
        if mkt.get("estado_ev") != "OK":
            ev_txt += f" ({mkt.get('estado_ev') or 'NO VERIFICABLE'})"
        out.append(f"| EV | {ev_txt} | Acciones / Float | {fmt_usd(mkt.get('acciones')).replace('
        out.append(f"| Rango 52s | {fmt_px(mkt.get('min_52s'))} – {fmt_px(mkt.get('max_52s'))} | Media 50d / 200d | {fmt_px(mkt.get('ma_50'))} / {fmt_px(mkt.get('ma_200'))} |")
        out.append(f"| Short % Float | {fmt_pct(mkt.get('short_pct_float'), signo=False)} | Short Ratio / Beta | {mkt.get('short_ratio') or 's/d'} / {mkt.get('beta') or 's/d'} |")
        out.append(f"| Consenso | {mkt.get('rating') or 's/d'} ({mkt.get('n_analistas') or 0} an.) | Target medio (rango) | {fmt_px(mkt.get('target_mean'))} ({fmt_px(mkt.get('target_low'))}–{fmt_px(mkt.get('target_high'))}) |")
        ev_rev_txt = f"{mkt.get('ev_rev') or 's/d'}×" if mkt.get("multiples_ev_validos") else f"NO USAR ({mkt.get('estado_ev') or 'NO VERIFICABLE'})"
        ev_ebitda_txt = f"{mkt.get('ev_ebitda') or 's/d'}×" if mkt.get("multiples_ev_validos") else f"NO USAR ({mkt.get('estado_ev') or 'NO VERIFICABLE'})"
        out.append(f"| EV/Ventas · EV/EBITDA | {ev_rev_txt} · {ev_ebitda_txt} | P/B · PER fwd | {mkt.get('pb') or 's/d'}× · {mkt.get('pe_fwd') or 's/d'}× |")
        out.append(f"| Empleados | {mkt.get('empleados') or 's/d'} | Web / IR | {mkt.get('web') or 's/d'} · {mkt.get('ir_web') or 's/d'} |")
        out.append(f"- **Control de Market Cap (precio × acciones):** {mkt.get('detalle_mcap', 'NO VERIFICABLE')}")
        out.append(f"- **Control de EV (MCap + deuda − caja):** {mkt.get('detalle_ev', 'NO VERIFICABLE')}")
    elif mkt.get("fuente") == "yahoo_chart_v8":
        out.append(f"- **Precio (respaldo Yahoo v8):** {fmt_px(mkt.get('precio'))} {mkt.get('moneda', '')} · Rango 52s: {fmt_px(mkt.get('min_52s'))}–{fmt_px(mkt.get('max_52s'))} · Media 200d: {fmt_px(mkt.get('ma_200'))} · Var. 1a: {fmt_pct(mkt.get('chg_1y'))}")
    else:
        out.append(f"_Sin datos de mercado ({mkt.get('error', 'sin conexión')})._")
    out.append("")

    # Sección 2: XBRL
    out.append("## 2. Resumen oficial XBRL (verificación rápida)\n")
    out.append(generar_resumen_xbrl(facts, texto_filing=txt_p, filing_date_iso=(ultimo_per["date"] if ultimo_per else ""), avisos=errores))
    out.append("")

    # Sección 3: 8-K / 6-K recientes
    out.append(f"## 3. Eventos materiales recientes — 8-K / 6-K ({len(bloques_8k)} en {dias} días)\n")
    out.append("\n\n---\n\n".join(bloques_8k) if bloques_8k else "_Sin 8-K/6-K en la ventana._")
    out.append("")

    # Sección 4: Último informe periódico (filtrado)
    if ultimo_per and secciones_per:
        out.append(f"## 4. Secciones clave del {ultimo_per['form']} ({ultimo_per['date']})\n")
        for tit, cuerpo in secciones_per:
            out.append(f"### {tit}\n\n{cuerpo}\n")
    if secciones_10k_extra and ultimo_anual:
        out.append(f"## 4b. Notas complementarias del {ultimo_anual['form']} ({ultimo_anual['date']})\n")
        out.append(f"- **URL oficial:** {url_10k_extra}\n")
        for tit, cuerpo in secciones_10k_extra:
            out.append(f"### {tit}\n\n{cuerpo}\n")

    # Sección 5: Form 4 (Insiders)
    out.append("## 5. Insiders — Form 4 (últimos 180 días)\n")
    if txs_f4:
        txs_ventana, txs_tardias = [], []
        for t in txs_f4:
            d_tx = parsear_fecha_iso(t.get("tx_date"))
            if d_tx is None or d_tx >= limite_f4:
                txs_ventana.append(t)
            else:
                txs_tardias.append(t)
        compras = [t for t in txs_ventana if t["code"] == "P"]
        ventas = [t for t in txs_ventana if t["code"] == "S"]
        imp_p = sum(t["valor"] or 0 for t in compras)
        imp_s = sum(t["valor"] or 0 for t in ventas)
        n_f = sum(1 for t in txs_ventana if t["code"] == "F")
        n_g = sum(1 for t in txs_ventana if t["code"] == "G")
        out.append(
            f"- **Resumen:** {len(compras)} compras abiertas (**{fmt_usd(imp_p)}**) · "
            f"{len(ventas)} ventas abiertas (**{fmt_usd(imp_s)}**) · "
            f"Neto mercado abierto: **{fmt_usd(imp_p - imp_s)}** · "
            f"{n_f} retenciones fiscales (`F`) · {n_g} regalos/donaciones (`G`) · {n_deriv_total} tx. derivadas omitidas."
        )
        out.append("\n| Filing | Fecha tx | Insider | Rol | Tipo | Acciones | Precio | Valor | Post-tx | 10b5-1 |")
        out.append("|---|---|---|---|---|---:|---:|---:|---:|---|")
        for t in sorted(txs_ventana, key=lambda x: x["tx_date"], reverse=True)[:45]:
            et_cod = f"{t['code']} ({_CODIGOS_F4.get(t['code'], '')})"
            sh_txt = f"{t['shares']:,.0f}" if t["shares"] is not None else "s/d"
            post_txt = f"{t['post']:,.0f}" if t["post"] is not None else "s/d"
            out.append(
                f"| {t['filing_date']} | {t['tx_date']} | {limpiar_celda(t['owner'])} | {limpiar_celda(t['rol'])} | "
                f"{et_cod} | {sh_txt} | {fmt_px(t['price'])} | {fmt_usd(t['valor'])} | {post_txt} | {'Sí' if t['es_10b51'] else 'No'} |"
            )
        if txs_tardias:
            out.append(
                f"\n_Nota Form 4: {len(txs_tardias)} transacciones reportadas en los últimos 180d "
                "tienen fecha de ejecución (`tx_date`) anterior a la ventana y se excluyen del neto._"
            )
    else:
        out.append(f"_Sin transacciones no derivadas en los {len(f4_list)} Form 4 revisados._")
    out.append("")

    # Sección 6: Propiedad y gobernanza (SC 13D/G y DEF 14A)
    out.append("## 6. Propiedad y gobernanza — SC 13D/13G y DEF 14A (12 meses)\n")
    out.append("\n".join(bloques_13) if bloques_13 else "_Sin SC 13D/13G en los últimos 12 meses._")
    if def14a:
        out.append(f"\n- **Último DEF 14A ({def14a['date']}):** {url_proxy}")
        for idx, ex in enumerate(extractos_proxy, 1):
            out.append(f"\n#### Extracto proxy {idx}\n> {ex}")
    out.append("")

    # Sección 7: Pendientes manuales fuera de EDGAR
    out.append("## 7. Nota de cobertura (qué queda fuera de EDGAR API)\n")
    out.append(
        "- **Presentaciones / decks PDF** de la web de *Investor Relations*"
        + (f" ({mkt.get('ir_web') or mkt.get('web')})" if (mkt.get("ir_web") or mkt.get("web")) else "")
        + " (suelen contener mapas de MW, hojas de ruta y guías visuales no incluidas en EDGAR).\n"
        "- Toda la base oficial de auditoría (10-Q/10-K, 8-K/6-K, EX-99.1, extractos EX-10, Form 4, 13D/G y DEF 14A) ya está incluida arriba."
    )

    if errores:
        out.append("\n## Avisos técnicos\n")
        out.extend(f"- {e}" for e in errores)

    texto_final = recortar_limpio("\n".join(out).rstrip() + "\n", MAX_CHARS_DOSSIER)
    stats = {
        "nombre": f"{nombre} ({ticker})",
        "precio": fmt_px(mkt.get("precio")),
        "mcap": fmt_usd(mkt.get("mcap")),
        "n_8k": len(bloques_8k),
        "n_f4": len(txs_f4),
        "periodico": f"{ultimo_per['form']} {ultimo_per['date']}" if ultimo_per else "ninguno",
        "clasif": clasif_resumen,
        "errores": len(errores),
    }
    return texto_final, f"dossier_SEC_{slug_seguro(ticker)}_{hoy.isoformat()}.md", stats


# ─── CARRIL C (ON-CHAIN: DEFILLAMA + COINGECKO + GITHUB + SNAPSHOT) ──────────
def _agregar_serie_diaria(total_data_chart_lista):
    """Recibe una o varias listas `[[ts, val], ...]` ya filtradas por parentProtocol distinto
    y suma por día UTC. Devuelve dict de ventanas y tabla mensual."""
    por_dia = defaultdict(float)
    for serie in total_data_chart_lista:
        if not serie:
            continue
        for par in serie:
            if not isinstance(par, (list, tuple)) or len(par) < 2:
                continue
            dt = dt_utc_desde_ts(par[0])
            val = _a_float(par[1])
            if dt and val is not None:
                por_dia[dt.date().isoformat()] += val
    if not por_dia:
        return None
    dias_ord = sorted(por_dia.keys())
    hoy_d = date.fromisoformat(dias_ord[-1])

    def _suma_rango(desde_dias, hasta_dias=0):
        ini = (hoy_d - timedelta(days=desde_dias - 1)).isoformat()
        fin = (hoy_d - timedelta(days=hasta_dias)).isoformat()
        return sum(v for k, v in por_dia.items() if ini <= k <= fin)

    d30 = _suma_rango(30, 0)
    d30_prev = _suma_rango(60, 30)
    d90 = _suma_rango(90, 0)
    d365 = _suma_rango(365, 0)
    mom = ((d30 / d30_prev) - 1) * 100 if d30_prev > 0 else None

    mensual = defaultdict(float)
    for k, v in por_dia.items():
        mensual[k[:7]] += v
    meses_ord = sorted(mensual.items(), reverse=True)[:12]
    return {
        "ultimo_dia": dias_ord[-1],
        "d30": d30,
        "d30_prev": d30_prev,
        "mom_pct": mom,
        "d90": d90,
        "d365": d365,
        "anual_30d": d30 * 12,
        "mensual": meses_ord,
    }


def _resolver_slugs_llama(objetivo, protocolos, alias_cfg):
    """Devuelve lista de protocolos coincidentes deduplicando `parentProtocol` según `llama_sumar`."""
    obj_low = objetivo.strip().lower()
    claves = set(k.lower() for k in (alias_cfg.get("llama_keys") or []))
    if not claves:
        claves.add(obj_low)

    por_slug = {(p.get("slug") or "").lower(): p for p in protocolos if p.get("slug")}
    candidatos = []
    # 1. Por alias exactos / slug exacto
    for k in claves:
        if k in por_slug:
            candidatos.append(por_slug[k])
    # 2. Por símbolo o nombre si no hubo alias suficientes
    if not candidatos:
        for p in protocolos:
            sym = (p.get("symbol") or "").lower()
            slg = (p.get("slug") or "").lower()
            nm = (p.get("name") or "").lower()
            gid = (p.get("gecko_id") or "").lower()
            if obj_low in (sym, slg, gid) or (len(obj_low) >= 4 and obj_low == nm):
                candidatos.append(p)
    # 3. Expandir submódulos que compartan parentProtocol
    padres = {p.get("parentProtocol") for p in candidatos if p.get("parentProtocol")}
    if padres:
        for p in protocolos:
            if p.get("parentProtocol") in padres and p not in candidatos:
                candidatos.append(p)

    # Deduplicar por slug y ordenar por TVL descendente
    vistos = set()
    limpios = []
    for p in candidatos:
        sl = (p.get("slug") or "").lower()
        if sl and sl not in vistos:
            vistos.add(sl)
            limpios.append(p)
    limpios.sort(key=lambda x: _a_float(x.get("tvl")) or 0, reverse=True)
    return limpios


def _seleccionar_slugs_sin_doble_conteo(modulos, sumar_distintos=False):
    """Si DeFiLlama ya consolidó submódulos bajo el mismo `parentProtocol`, no duplica."""
    if not modulos:
        return []
    if not sumar_distintos:
        # Priorizar primer submódulo dominante de cada parentProtocol (normalmente 1 solo)
        grupos = {}
        for m in modulos:
            k_can = m.get("parentProtocol") or f"self:{m.get('slug')}"
            if k_can not in grupos:
                grupos[k_can] = m
        return list(grupos.values())[:1]
    # Modo sumar_distintos: 1 entrada representativa por parentProtocol distinto
    grupos = {}
    for m in modulos:
        k_can = m.get("parentProtocol") or f"self:{m.get('slug')}"
        if k_can not in grupos:
            grupos[k_can] = m
    return list(grupos.values())


def _cargar_exchanges_tier1(errores):
    cb_spot, bn_spot = set(), set()
    try:
        prods = get_json("https://api.exchange.coinbase.com/products", pausa=0.2)
        for p in prods:
            if (p.get("status") or "").lower() == "online" and (p.get("base_currency") or ""):
                cb_spot.add(p["base_currency"].upper())
    except Exception as e:
        errores.append(f"Coinbase Exchange API: {e}")
    try:
        info = get_json("https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT", pausa=0.2, max_bytes=12_000_000)
        for s in info.get("symbols") or []:
            if s.get("status") == "TRADING" and s.get("baseAsset"):
                bn_spot.add(s["baseAsset"].upper())
    except Exception as e:
        errores.append(f"Binance Spot API: {e}")
    return cb_spot, bn_spot


def _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low):
    """[(slug de la familia, [submódulos])]. El TVL puede vivir en un slug sin comisiones (p. ej. un puente)."""
    claves = [k.lower() for k in (alias_cfg.get("llama_keys") or [])]
    grupos = []
    for m in (modulos_rep or [{}]):
        padre_id = m.get("parentProtocol") or ""
        padre = padre_id.split("#")[-1] if padre_id else (claves[0] if claves else m.get("slug") or obj_low)
        familia = [x["slug"] for x in modulos if x.get("slug") and padre_id and x.get("parentProtocol") == padre_id]
        if len(modulos_rep) <= 1:
            familia += claves
        familia += [m.get("slug")]
        hijos = [s for s in dict.fromkeys(familia) if s and s != padre]
        if padre not in [g[0] for g in grupos]:
            grupos.append((padre, hijos))
    return grupos


def _consultar_fees(grupos, dtype, pedir):
    """Primero la familia completa; si no existe, suma de submódulos. Sin doble conteo."""
    series, usados, fallos = [], [], []

    def intenta(sl):
        try:
            chart = (pedir(f"https://api.llama.fi/summary/fees/{sl}?dataType={dtype}") or {}).get("totalDataChart") or []
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404):
                fallos.append(f"Fees {sl} ({dtype}): HTTP {e.code}")
            return False
        except Exception as e:
            fallos.append(f"Fees {sl} ({dtype}): {e}")
            return False
        if chart:
            series.append(chart)
            usados.append(sl)
        return bool(chart)

    for padre, hijos in grupos:
        if not intenta(padre):
            for h in hijos:
                intenta(h)
    return series, usados, fallos


def _norm_nombre(s):
    s = re.sub(r"\(.*?\)", "", (s or "").lower())
    s = re.sub(r"\s+v\d+$", "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


def _es_del_protocolo(evento, modulos, alias_cfg, nombre):
    """Coincidencia estricta: id de DeFiLlama o nombre exacto, nunca por subcadenas."""
    ids = {str(x.get(k)) for x in modulos for k in ("id", "parentProtocol") if x.get(k)}
    if any(str(evento.get(k)) in ids for k in ("defillamaId", "parentProtocolId") if evento.get(k)):
        return True
    nombres = [nombre, alias_cfg.get("nombre")] + list(alias_cfg.get("llama_keys") or [])
    nombres += [x.get(k) for x in modulos for k in ("name", "slug")]
    validos = {_norm_nombre(n) for n in nombres if n} - {""}
    return _norm_nombre(evento.get("name")) in validos


def _extraer_repos_github(urls_o_orgs):
    """Normaliza URLs de GitHub u orgs en `(orgs, repos)`."""
    orgs, repos = set(), set()
    for raw in urls_o_orgs:
        if not raw:
            continue
        s = str(raw).strip().rstrip("/")
        if s.startswith("https://github.com/") or s.startswith("http://github.com/"):
            partes = urllib.parse.urlparse(s).path.strip("/").split("/")
            if len(partes) >= 2 and partes[0] and partes[1]:
                repos.add(f"{partes[0]}/{partes[1].removesuffix('.git')}")
                orgs.add(partes[0])
            elif len(partes) == 1 and partes[0]:
                orgs.add(partes[0])
        elif "/" in s and " " not in s:
            repos.add(s)
        elif re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}", s):
            orgs.add(s)
    return sorted(orgs), sorted(repos)


def _anotar_limite_github(e, errores):
    aviso = "GitHub: límite de API alcanzado"
    if errores is not None and getattr(e, "code", None) in (403, 429) and aviso not in errores:
        errores.append(aviso)


def _cargar_actividad_github(orgs, repos_extra, dias=90, errores=None):
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    hdrs = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        hdrs["Authorization"] = f"Bearer {token}"

    limite_dt = datetime.now(timezone.utc) - timedelta(days=dias)
    since_iso = limite_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    repos_meta = {}

    for org in orgs[:3]:
        try:
            data = get_json(f"https://api.github.com/orgs/{org}/repos?sort=pushed&direction=desc&per_page=8", pausa=0.2, headers=hdrs)
            if isinstance(data, list):
                for r in data:
                    if not r.get("archived"):
                        repos_meta[r["full_name"]] = r
        except Exception:
            try:
                data = get_json(f"https://api.github.com/users/{org}/repos?sort=pushed&direction=desc&per_page=8", pausa=0.2, headers=hdrs)
                if isinstance(data, list):
                    for r in data:
                        if not r.get("archived"):
                            repos_meta[r["full_name"]] = r
            except Exception as e:
                _anotar_limite_github(e, errores)
                continue

    for fn in repos_extra[:4]:
        if fn not in repos_meta:
            try:
                r = get_json(f"https://api.github.com/repos/{fn}", pausa=0.2, headers=hdrs)
                if isinstance(r, dict) and r.get("full_name"):
                    repos_meta[r["full_name"]] = r
            except Exception as e:
                _anotar_limite_github(e, errores)
                continue

    ordenados = sorted(repos_meta.values(), key=lambda x: x.get("pushed_at") or "", reverse=True)[:6]
    detalles = []
    for r in ordenados:
        fn = r["full_name"]
        n_commits = "s/d"
        ult_msg = ""
        releases = []
        if len(detalles) < 3:
            try:
                coms = get_json(f"https://api.github.com/repos/{fn}/commits?since={since_iso}&per_page=100", pausa=0.15, headers=hdrs)
                if isinstance(coms, list):
                    n_commits = f"{len(coms)}{'+' if len(coms) >= 100 else ''}"
                    if coms:
                        ult_msg = ((coms[0].get("commit") or {}).get("message") or "").splitlines()[0][:90]
            except Exception:
                pass
            try:
                rels = get_json(f"https://api.github.com/repos/{fn}/releases?per_page=4", pausa=0.15, headers=hdrs)
                if isinstance(rels, list):
                    for rl in rels:
                        releases.append(f"`{rl.get('tag_name')}` ({(rl.get('published_at') or '')[:10]})")
            except Exception:
                pass
        detalles.append({
            "repo": fn,
            "stars": r.get("stargazers_count", 0),
            "lang": r.get("language") or "s/d",
            "pushed": (r.get("pushed_at") or "")[:10],
            "issues": r.get("open_issues_count", 0),
            "commits_win": n_commits,
            "ult_msg": ult_msg,
            "releases": releases,
        })
    return detalles


def _cargar_snapshot(objetivo, nombre_proto, errores, semilla=None):
    if semilla == "":
        return [], [], {}
    url = "https://hub.snapshot.org/graphql"
    if semilla:
        ids = [semilla]
    else:
        bases = [objetivo.lower(), (nombre_proto or "").lower().split()[0] if nombre_proto else ""]
        ids = list(dict.fromkeys(b + s for b in bases if len(b) >= 3 for s in (".eth", "dao.eth", "governance.eth")))
    spaces_encontrados = []
    try:
        res = post_json(
            url,
            {"query": "query($ids: [String]) { spaces(first: 5, where: {id_in: $ids}) { id name followersCount proposalsCount } }",
             "variables": {"ids": ids}},
            pausa=0.25,
        )
        spaces_encontrados = sorted((res.get("data") or {}).get("spaces") or [], key=lambda x: -(x.get("followersCount") or 0))
    except Exception as e:
        errores.append(f"Snapshot: {e}")

    if not spaces_encontrados:
        return [], [], {}

    space_id = spaces_encontrados[0]["id"]
    propuestas = []
    try:
        res_p = post_json(
            url,
            {
                "query": """
                query($sp: String!) {
                  proposals(first: 15, where: {space: $sp}, orderBy: "created", orderDirection: desc) {
                    id title body state start end choices scores scores_total quorum votes link
                  }
                }""",
                "variables": {"sp": space_id},
            },
            pausa=0.25,
        )
        propuestas = ((res_p.get("data") or {}).get("proposals") or [])
    except Exception as e:
        errores.append(f"Snapshot propuestas ({space_id}): {e}")

    # Concentración de voto en la última propuesta cerrada con votos
    conc = {}
    cerrada = next((p for p in propuestas if p.get("state") == "closed" and (_a_float(p.get("scores_total")) or 0) > 0), None)
    if cerrada:
        try:
            res_v = post_json(
                url,
                {
                    "query": """
                    query($pid: String!) {
                      votes(first: 10, where: {proposal: $pid}, orderBy: "vp", orderDirection: desc) {
                        voter vp choice
                      }
                    }""",
                    "variables": {"pid": cerrada["id"]},
                },
                pausa=0.25,
            )
            votos = ((res_v.get("data") or {}).get("votes") or [])
            tot = _a_float(cerrada.get("scores_total")) or 0
            if votos and tot > 0:
                vp_list = [_a_float(v.get("vp")) or 0 for v in votos]
                conc = {
                    "titulo": cerrada.get("title", ""),
                    "total_vp": tot,
                    "n_voters": cerrada.get("votes", 0),
                    "top1_pct": (vp_list[0] / tot) * 100,
                    "top3_pct": (sum(vp_list[:3]) / tot) * 100,
                    "top10_pct": (sum(vp_list[:10]) / tot) * 100,
                    "top_rows": votos[:5],
                }
        except Exception:
            pass
    return spaces_encontrados[:3], propuestas, conc


def _cargar_noticias_gnews(consulta, dias=45, limite=10):
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(consulta + f' when:{dias}d')}&hl=en-US&gl=US&ceid=US:en"
    items = []
    try:
        xml_b = descargar_bytes(url, pausa=0.2, timeout=20, max_bytes=2_000_000)
        root = ET.fromstring(xml_b)
        for it in root.findall(".//item")[: limite * 2]:
            tit = (it.findtext("title") or "").strip()
            lnk = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            src = (it.findtext("source") or "").strip()
            if PATRON_RUIDO_NEWS.search(tit) or PATRON_RUIDO_NEWS.search(src):
                continue
            try:
                f_txt = parsedate_to_datetime(pub).strftime("%Y-%m-%d")
            except Exception:
                f_txt = pub[:16]
            items.append({"titulo": tit, "link": lnk, "fecha": f_txt, "source": src})
    except Exception:
        return []
    return deduplicar_noticias(items)[:limite]


def _evaluar_overhang(mcap, fdv):
    if not mcap or not fdv or fdv <= 0:
        return None, "s/d"
    ratio = (mcap / fdv) * 100
    if ratio < 15:
        return ratio, "🔴⚠️ Overhang extremo / revisar migración (<15%)"
    if ratio < 50:
        return ratio, "🔴 Dilución elevada (<50%)"
    if ratio < 75:
        return ratio, "🟡 Circulante moderado (50–74%)"
    return ratio, "🟢 Limpio (≥75%)"


def generar_dossier_onchain(objetivo, dias=90):
    hoy = date.today()
    errores = []
    obj_up = objetivo.strip().upper()
    obj_low = objetivo.strip().lower()
    alias_cfg = ONCHAIN_ALIASES.get(obj_up, {})
    if not alias_cfg:
        # Buscar coincidencia en aliases por gecko_id o llama_keys
        for k, cfg in ONCHAIN_ALIASES.items():
            if obj_low == cfg.get("gecko_id") or obj_low in (cfg.get("llama_keys") or []):
                alias_cfg = cfg
                obj_up = k
                break

    print(f"[ONCHAIN] Resolviendo {objetivo}...")
    # 1. DeFiLlama /protocols
    protocolos = []
    try:
        protocolos = get_json("https://api.llama.fi/protocols", pausa=0.25, max_bytes=25_000_000)
    except Exception as e:
        errores.append(f"DeFiLlama /protocols: {e}")

    modulos = _resolver_slugs_llama(objetivo, protocolos, alias_cfg) if protocolos else []
    mod_dom = modulos[0] if modulos else {}
    sumar_distintos = bool(alias_cfg.get("llama_sumar", False))
    modulos_rep = _seleccionar_slugs_sin_doble_conteo(modulos, sumar_distintos=sumar_distintos)

    # 2. TVL histórico y desglose por cadenas
    tvl_det = {}
    tvl_total_actual = sum(_a_float(m.get("tvl")) or 0 for m in modulos_rep) if sumar_distintos and len(modulos_rep) > 1 else (_a_float(mod_dom.get("tvl")) or 0)
    if mod_dom.get("slug"):
        try:
            pdet = get_json(f"https://api.llama.fi/protocol/{mod_dom['slug']}", pausa=0.25, max_bytes=12_000_000)
            serie_tvl = pdet.get("tvl") or []
            if serie_tvl:
                tvl_vals = [(_a_float(x.get("totalLiquidityUSD")) or 0, x.get("date")) for x in serie_tvl if isinstance(x, dict)]
                peak_val, peak_ts = max(tvl_vals, key=lambda x: x[0]) if tvl_vals else (0, None)
                def _tvl_hace(d_atras):
                    target_ts = time.time() - d_atras * 86400
                    cand = min(tvl_vals, key=lambda x: abs((x[1] or 0) - target_ts))
                    return cand[0]
                tvl_det = {
                    "peak": peak_val,
                    "peak_date": dt_utc_desde_ts(peak_ts).strftime("%Y-%m-%d") if peak_ts else "s/d",
                    "t7": _tvl_hace(7),
                    "t30": _tvl_hace(30),
                    "t90": _tvl_hace(90),
                    "t365": _tvl_hace(365),
                    "chains": pdet.get("currentChainTvls") or {},
                    "audits": pdet.get("audit_links") or [],
                    "url": pdet.get("url") or "",
                    "twitter": pdet.get("twitter") or "",
                    "github": pdet.get("github") or [],
                }
        except Exception as e:
            errores.append(f"DeFiLlama /protocol/{mod_dom['slug']}: {e}")

    # 3. Fees / Revenue / HoldersRevenue / SupplySideRevenue / Bribes
    metricas_llama = {}
    grupos_fees = _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low)
    for dtype in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue", "dailySupplySideRevenue", "dailyBribesRevenue"):
        series_ok, usados, fallos = _consultar_fees(grupos_fees, dtype, lambda u: get_json(u, pausa=0.25, timeout=30))
        if dtype != "dailyBribesRevenue":
            errores.extend(fallos)
        agg = _agregar_serie_diaria(series_ok)
        if agg:
            agg["slugs"] = usados
            metricas_llama[dtype] = agg
    slugs_usados_fees = metricas_llama.get("dailyFees", {}).get("slugs") or []
    if not slugs_usados_fees:
        errores.append(f"Sin serie de comisiones en DeFiLlama (probados: {', '.join(g[0] for g in grupos_fees)})")

    # 4. Tesorería
    treasury_info = []
    if mod_dom.get("slug"):
        try:
            tj = get_json(f"https://api.llama.fi/treasury/{mod_dom['slug']}", pausa=0.25)
            ctvls = tj.get("currentChainTvls") or {}
            for k, v in sorted(ctvls.items(), key=lambda x: -(_a_float(x[1]) or 0)):
                if (_a_float(v) or 0) > 1_000:
                    treasury_info.append((k, _a_float(v)))
        except Exception:
            pass

    # 5. Hacks y Raises en DeFiLlama
    nombre_match = alias_cfg.get("nombre") or mod_dom.get("name") or objetivo
    hacks_match = []
    try:
        hacks = get_json("https://api.llama.fi/hacks", pausa=0.25)
        hacks_match = [h for h in hacks if _es_del_protocolo(h, modulos, alias_cfg, nombre_match)]
    except Exception as e:
        errores.append(f"DeFiLlama /hacks: {e}")

    raises_match, raises_de_pago = [], False
    try:
        rj = get_json("https://api.llama.fi/raises", pausa=0.25)
        raises_match = [rv for rv in (rj.get("raises") or []) if _es_del_protocolo(rv, modulos, alias_cfg, nombre_match)]
    except urllib.error.HTTPError as e:
        if e.code == 402:
            raises_de_pago = True
        else:
            errores.append(f"DeFiLlama /raises: {e}")
    except Exception as e:
        errores.append(f"DeFiLlama /raises: {e}")

    # 6. Stablecoins macro y stable propia
    macro_stables_txt = "s/d"
    stable_propias = []
    try:
        sj = get_json("https://stablecoins.llama.fi/stablecoins?includePrices=true", pausa=0.25, max_bytes=12_000_000)
        pegs = sj.get("peggedAssets") or []
        tot_s = sum(_a_float((p.get("circulating") or {}).get("peggedUSD")) or 0 for p in pegs)
        macro_stables_txt = fmt_usd(tot_s)
        ssyms = {x.upper() for x in (alias_cfg.get("stable_syms") or [])}
        if ssyms:
            for p in pegs:
                if (p.get("symbol") or "").upper() in ssyms:
                    circ = _a_float((p.get("circulating") or {}).get("peggedUSD")) or 0
                    c_m = _a_float((p.get("circulatingPrevMonth") or {}).get("peggedUSD")) or 0
                    chg_m = ((circ / c_m) - 1) * 100 if c_m > 0 else None
                    stable_propias.append(f"{p.get('symbol')}: {fmt_usd(circ)} ({fmt_pct(chg_m)} 30d)")
    except Exception as e:
        errores.append(f"DeFiLlama stablecoins: {e}")

    # 7. Yields (APY base orgánico vs. APY reward subvencionado)
    top_pools = []
    if mod_dom.get("slug"):
        try:
            yj = get_json("https://yields.llama.fi/pools", pausa=0.25, timeout=35, max_bytes=MAX_BYTES_YIELD)
            slugs_match = {m["slug"].lower() for m in modulos_rep} if modulos_rep else {mod_dom["slug"].lower()}
            for pool in (yj.get("data") or []):
                if (pool.get("project") or "").lower() in slugs_match:
                    top_pools.append(pool)
            top_pools.sort(key=lambda x: _a_float(x.get("tvlUsd")) or 0, reverse=True)
            top_pools = top_pools[:10]
        except Exception:
            pass

    # 8. CoinGecko completo
    gecko_id = alias_cfg.get("gecko_id") or mod_dom.get("gecko_id")
    if not gecko_id:
        try:
            sr = get_json(f"https://api.coingecko.com/api/v3/search?query={urllib.parse.quote(objetivo)}", pausa=0.4)
            coins = sr.get("coins") or []
            if coins:
                # Preferir coincidencia exacta en símbolo o id
                exact = next((c for c in coins if (c.get("symbol") or "").lower() == obj_low or (c.get("id") or "").lower() == obj_low), coins[0])
                gecko_id = exact.get("id")
        except Exception as e:
            errores.append(f"CoinGecko search: {e}")

    cg = {}
    if gecko_id:
        try:
            cg = get_json(
                f"https://api.coingecko.com/api/v3/coins/{gecko_id}?localization=false&tickers=true&market_data=true&community_data=true&developer_data=true&sparkline=false",
                pausa=0.5,
            )
        except Exception as e:
            errores.append(f"CoinGecko /coins/{gecko_id}: {e}")

    md = cg.get("market_data") or {}
    sym_cg = (cg.get("symbol") or mod_dom.get("symbol") or obj_up).upper()
    mcap = _a_float((md.get("market_cap") or {}).get("usd"))
    fdv = _a_float((md.get("fully_diluted_valuation") or {}).get("usd"))
    precio = _a_float((md.get("current_price") or {}).get("usd"))
    vol24 = _a_float((md.get("total_volume") or {}).get("usd"))
    circ_sup = _a_float(md.get("circulating_supply"))
    tot_sup = _a_float(md.get("total_supply"))
    max_sup = _a_float(md.get("max_supply"))
    ratio_ov, eti_ov = _evaluar_overhang(mcap, fdv)

    # Exchanges y liquidez Spot Tier-1
    cb_spot, bn_spot = _cargar_exchanges_tier1(errores)
    en_cb = sym_cg in cb_spot if cb_spot else None
    en_bn = sym_cg in bn_spot if bn_spot else None
    ex_vol = defaultdict(float)
    for tk in (cg.get("tickers") or []):
        if tk.get("is_stale") or tk.get("is_anomaly"):
            continue
        mkt_nm = ((tk.get("market") or {}).get("name") or "s/d")
        v_usd = _a_float((tk.get("converted_volume") or {}).get("usd")) or 0
        ex_vol[mkt_nm] += v_usd
    top_ex = sorted(ex_vol.items(), key=lambda x: -x[1])[:12]

    # 9. GitHub (descubre orgs/repos de DeFiLlama + CoinGecko)
    fuentes_gh = list(tvl_det.get("github") or []) + list(mod_dom.get("github") or [])
    fuentes_gh += list(((cg.get("links") or {}).get("repos_url") or {}).get("github") or [])
    orgs_gh, repos_gh = _extraer_repos_github(fuentes_gh)
    repos_semilla = list(alias_cfg.get("github") or [])
    repos_gh = repos_semilla + [r for r in repos_gh if r not in repos_semilla]
    gh_det = _cargar_actividad_github(orgs_gh, repos_gh, dias=dias, errores=errores) if (orgs_gh or repos_gh) else []

    # 10. Snapshot gobernanza
    spaces_sn, props_sn, conc_sn = _cargar_snapshot(objetivo, cg.get("name") or mod_dom.get("name") or "", errores, alias_cfg.get("snapshot"))

    # 11. Noticias crypto filtradas
    nom_news = cg.get("name") or mod_dom.get("name") or objetivo
    noticias = _cargar_noticias_gnews(
        f'"{nom_news}" (crypto OR DeFi OR protocol OR token OR governance OR hack OR unlock OR Binance OR Coinbase OR listing)',
        dias=45,
        limite=8,
    )

    # ─── ENSAMBLAJE MARKDOWN ON-CHAIN ─────────────────────────────────────────
    nombre_final = alias_cfg.get("nombre") or cg.get("name") or mod_dom.get("name") or obj_up
    out = [
        f"# Dossier de Auditoría On-Chain — {nombre_final} ({sym_cg})",
        f"_Generado automáticamente el {hoy.isoformat()} · Carril C (Protocolos On-Chain) · TVL: `{mod_dom.get('slug', 's/d')}` · Comisiones/ingresos: `{', '.join(slugs_usados_fees) or 's/d'}` · CoinGecko: `{gecko_id or 's/d'}` · v{VERSION}_",
        f"- **Macro Stablecoins (DeFiLlama):** {macro_stables_txt}" + (f" · Stable(s) propia(s): {', '.join(stable_propias)}" if stable_propias else ""),
        f"- **Listados Tier-1 Spot en vivo:** Coinbase Spot: **{'SÍ' if en_cb else ('NO' if en_cb is False else 's/d')}** · Binance Spot: **{'SÍ' if en_bn else ('NO' if en_bn is False else 's/d')}**",
    ]
    if len(modulos_rep) > 1:
        out.append(f"- **Agregación DeFiLlama aplicada (parentProtocols distintos):** {', '.join(m['slug'] for m in modulos_rep)}")
    clasif = cargar_clasificacion_local(sym_cg, obj_up, objetivo, gecko_id, mod_dom.get("slug"))
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    if clasif_linea:
        out.append(clasif_linea)
    if tvl_det.get("url") or tvl_det.get("audits"):
        out.append(f"- **Web:** {tvl_det.get('url') or 's/d'} · **Auditorías enlazadas:** {len(tvl_det.get('audits') or [])}")
    out.append("")

    # Sección 1: Tokenomics y Valoración
    out.append("## 1. Tokenomics, liquidez y múltiplos (CoinGecko + DeFiLlama)\n")
    fees_an = metricas_llama.get("dailyFees", {}).get("anual_30d")
    rev_an = metricas_llama.get("dailyRevenue", {}).get("anual_30d")
    hrev_an = metricas_llama.get("dailyHoldersRevenue", {}).get("anual_30d")

    def _mult(num, den):
        if num and den and den > 0:
            return f"{num / den:.1f}×"
        return "s/d"

    out.append("| Métrica | Valor | Métrica | Valor |")
    out.append("|---|---:|---|---:|")
    out.append(f"| Precio | {fmt_px(precio)} | ATH / caída | {fmt_px(_a_float((md.get('ath') or {}).get('usd')))} ({fmt_pct(_a_float((md.get('ath_change_percentage') or {}).get('usd')), signo=False)}) |")
    out.append(f"| MCap | {fmt_usd(mcap)} | FDV | {fmt_usd(fdv)} |")
    out.append(f"| MCap / FDV | {fmt_pct(ratio_ov, signo=False)} | Semáforo | {eti_ov} |")
    out.append(f"| Circ. / Total / Max | {fmt_usd(circ_sup).replace('$', '')} / {fmt_usd(tot_sup).replace('$', '')} / {fmt_usd(max_sup).replace('$', '')} | Vol. 24h (Vol/MCap) | {fmt_usd(vol24)} ({fmt_pct((vol24 / mcap * 100) if (vol24 and mcap) else None, signo=False)}) |")
    out.append(f"| Var. 7d / 30d / 1a | {fmt_pct(_a_float(md.get('price_change_percentage_7d')))} / {fmt_pct(_a_float(md.get('price_change_percentage_30d')))} / {fmt_pct(_a_float(md.get('price_change_percentage_1y')))} | P/Fees (MCap / FDV) | {_mult(mcap, fees_an)} / {_mult(fdv, fees_an)} |")
    out.append(f"| P/Rev (MCap / FDV) | {_mult(mcap, rev_an)} / {_mult(fdv, rev_an)} | P/HoldersRev (MCap / FDV) | {_mult(mcap, hrev_an)} / {_mult(fdv, hrev_an)} |")
    if cg.get("platforms"):
        plats = [f"{k}: `{v[:10]}…`" for k, v in list(cg["platforms"].items())[:5] if v]
        if plats:
            out.append(f"\n- **Contratos principales:** {', '.join(plats)}")
    if top_ex:
        out.append("\n**Profundidad de mercado (top venues por volumen reportado CoinGecko):**")
        out.append(" · ".join(f"{ex} ({fmt_usd(v)})" for ex, v in top_ex))
    out.append("")

    # Sección 2: Tracción On-Chain (TVL, Fees, Revenue, Yields)
    out.append("## 2. Tracción orgánica e ingresos reales on-chain (DeFiLlama)\n")
    if tvl_total_actual > 0 or tvl_det:
        def _chg_tvl(base):
            return fmt_pct(((tvl_total_actual / base) - 1) * 100) if (base and base > 0 and tvl_total_actual > 0) else "s/d"
        out.append(
            f"- **TVL actual:** **{fmt_usd(tvl_total_actual)}** · Pico histórico: {fmt_usd(tvl_det.get('peak'))} ({tvl_det.get('peak_date', 's/d')}) · "
            f"Var.: 7d {_chg_tvl(tvl_det.get('t7'))} · 30d {_chg_tvl(tvl_det.get('t30'))} · 90d {_chg_tvl(tvl_det.get('t90'))} · 1a {_chg_tvl(tvl_det.get('t365'))}"
        )
        chains = [(k, _a_float(v) or 0) for k, v in (tvl_det.get("chains") or {}).items() if (_a_float(v) or 0) > 10_000 and "-" not in k and k.lower() not in ("staking", "borrowed", "pool2", "vesting")]
        if chains:
            chains.sort(key=lambda x: -x[1])
            out.append("- **Cadenas principales:** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in chains[:8]))
    else:
        out.append("- **TVL:** $0 o no aplicable / no indexado en DeFiLlama.")

    if metricas_llama:
        out.append("\n| Métrica | 30d | 30d prev. (MoM) | 90d | 365d | Run-rate (30d×12) | Slugs |")
        out.append("|---|---:|---:|---:|---:|---:|---|")
        for dtype, eti in [
            ("dailyFees", "Fees"),
            ("dailyRevenue", "Revenue (Protocolo)"),
            ("dailyHoldersRevenue", "Holders Revenue (captura)"),
            ("dailySupplySideRevenue", "Supply-Side Revenue"),
            ("dailyBribesRevenue", "Bribes Revenue"),
        ]:
            m = metricas_llama.get(dtype)
            if not m:
                continue
            out.append(
                f"| {eti} | {fmt_usd(m['d30'])} | {fmt_usd(m['d30_prev'])} ({fmt_pct(m['mom_pct'])}) | "
                f"{fmt_usd(m['d90'])} | {fmt_usd(m['d365'])} | {fmt_usd(m['anual_30d'])} | `{','.join(m['slugs'])}` |"
            )
        if fees_an and rev_an:
            out.append(f"\n- **Take Rate (Rev/Fees 30d):** {fmt_pct((rev_an / fees_an) * 100, signo=False)} · **Captura token (HoldersRev/Rev 30d):** {fmt_pct((hrev_an / rev_an) * 100, signo=False) if hrev_an is not None else '0.0% / no indexada'}")

        # Histórico mensual últimos 12 meses (Fees vs Revenue vs HoldersRev)
        meses_set = set()
        for dt in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue"):
            if dt in metricas_llama:
                meses_set.update(k for k, _ in metricas_llama[dt]["mensual"])
        if meses_set:
            out.append("\n**Serie mensual (últimos 12 meses):**\n")
            out.append("| Mes | Fees | Revenue | Holders Rev. |")
            out.append("|---|---:|---:|---:|")
            map_f = dict(metricas_llama.get("dailyFees", {}).get("mensual", []))
            map_r = dict(metricas_llama.get("dailyRevenue", {}).get("mensual", []))
            map_h = dict(metricas_llama.get("dailyHoldersRevenue", {}).get("mensual", []))
            for mes in sorted(meses_set, reverse=True)[:12]:
                out.append(f"| {mes} | {fmt_usd(map_f.get(mes))} | {fmt_usd(map_r.get(mes))} | {fmt_usd(map_h.get(mes))} |")
    else:
        out.append("_Sin series históricas de Fees/Revenue en DeFiLlama._")

    if top_pools:
        out.append("\n**Top pools por TVL (APY base orgánico vs. APY reward subvencionado):**\n")
        out.append("| Cadena | Pool | TVL | APY Base | APY Reward | Total |")
        out.append("|---|---|---:|---:|---:|---:|")
        for pl in top_pools:
            out.append(
                f"| {pl.get('chain', 's/d')} | {limpiar_celda(pl.get('symbol', 's/d'))} | {fmt_usd(pl.get('tvlUsd'))} | "
                f"{fmt_pct(pl.get('apyBase'), signo=False)} | {fmt_pct(pl.get('apyReward'), signo=False)} | {fmt_pct(pl.get('apy'), signo=False)} |"
            )
    out.append("")

    # Sección 3: Tesorería, Hacks y Rondas VC
    out.append("## 3. Solvencia: tesorería, historial de hacks y rondas VC\n")
    if treasury_info:
        out.append("- **Tesorería (DeFiLlama):** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in treasury_info[:8]))
    else:
        out.append("- **Tesorería (DeFiLlama):** no disponible en endpoint gratuito.")

    if hacks_match:
        out.append("\n**Historial de hacks / exploits:**")
        for h in sorted(hacks_match, key=lambda x: x.get("date") or 0, reverse=True)[:10]:
            f_h = dt_utc_desde_ts(h.get("date")).strftime("%Y-%m-%d") if h.get("date") else "s/d"
            out.append(f"- {f_h} · **{h.get('name')}** · Pérdida: **{fmt_usd(h.get('amount'))}** · Técnica: {h.get('technique', 's/d')} · Devuelto: {fmt_usd(h.get('returnedFunds'))}")
    else:
        out.append("- **Hacks en registro DeFiLlama:** ninguno coincidente.")

    if raises_match:
        out.append("\n**Rondas de financiación VC (riesgo de *overhang* / *unlocks*):**")
        for rv in sorted(raises_match, key=lambda x: x.get("date") or 0, reverse=True)[:10]:
            f_r = dt_utc_desde_ts(rv.get("date")).strftime("%Y-%m-%d") if rv.get("date") else "s/d"
            amt = f"${rv.get('amount')}M" if rv.get("amount") is not None else "s/d"
            val = f"${rv.get('valuation')}M" if rv.get("valuation") else "s/d"
            leads = ", ".join(rv.get("leadInvestors") or []) or "s/d"
            out.append(f"- {f_r} · {rv.get('round', 's/d')} · Importe: **{amt}** · Val.: {val} · Lead(s): {leads}")
    else:
        out.append("- **Rondas VC en DeFiLlama:** " + ("no disponible en endpoint gratuito." if raises_de_pago else "ninguna coincidente."))
    out.append("")

    # Sección 4: Código y desarrollo (GitHub)
    out.append(f"## 4. Actividad real de desarrollo — GitHub ({dias} días)\n")
    if gh_det:
        out.append("| Repo | Stars | Lenguaje | Últ. push | Commits | Issues | Releases recientes |")
        out.append("|---|---:|---|---|---:|---:|---|")
        for d in gh_det:
            rels = ", ".join(d["releases"]) if d["releases"] else "—"
            out.append(f"| `{d['repo']}` | {d['stars']} | {d['lang']} | {d['pushed']} | {d['commits_win']} | {d['issues']} | {rels} |")
            if d["ult_msg"]:
                out.append(f"  _Último commit `{d['repo']}`:_ {limpiar_celda(d['ult_msg'])}")
    else:
        if "GitHub: límite de API alcanzado" in errores:
            out.append("_No se pudo consultar GitHub: límite de API alcanzado._")
        elif orgs_gh or repos_gh:
            out.append("_Hay repositorios enlazados, pero GitHub no devolvió datos._")
        else:
            out.append("_El protocolo no tiene repositorios públicos enlazados._")
    out.append("")

    # Sección 5: Gobernanza (Snapshot)
    out.append("## 5. Gobernanza y concentración de voto (Snapshot)\n")
    if spaces_sn:
        out.append("- **Espacio(s) detectado(s):** " + " · ".join(f"`{s['id']}` ({s.get('followersCount', 0)} seg., {s.get('proposalsCount', 0)} prop.)" for s in spaces_sn))
        if conc_sn:
            out.append(
                f"- **Concentración en última propuesta cerrada** (*\"{limpiar_celda(conc_sn['titulo'][:70])}\"* · {conc_sn['n_voters']} votantes): "
                f"Top 1 ballena **{conc_sn['top1_pct']:.1f}%** · Top 3 **{conc_sn['top3_pct']:.1f}%** · Top 10 **{conc_sn['top10_pct']:.1f}%** del VP total."
            )
        if props_sn:
            out.append("\n| Fecha | Estado | Título | Banderas | VP Total | Votantes |")
            out.append("|---|---|---|---|---:|---:|")
            for p in props_sn:
                f_p = dt_utc_desde_ts(p.get("start")).strftime("%Y-%m-%d") if p.get("start") else "s/d"
                b_gob = ", ".join(escanear_banderas((p.get("title") or "") + " " + (p.get("body") or "")[:1200], PATRON_BANDERAS_GOB)) or "—"
                out.append(f"| {f_p} | {p.get('state', 's/d')} | [{limpiar_celda((p.get('title') or '')[:80])}]({p.get('link') or ''}) | {b_gob} | {fmt_usd(p.get('scores_total')).replace('$', '')} | {p.get('votes', 0)} |")
    else:
        out.append("_Sin espacio Snapshot detectado (puede usar gobernanza on-chain propia tipo Tally/Aragon/Forum)._")
    out.append("")

    # Sección 6: Noticias filtradas
    out.append("## 6. Titulares recientes filtrados (45 días)\n")
    if noticias:
        for n in noticias:
            out.append(f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*")
    else:
        out.append("_Sin noticias relevantes tras filtro de ruido._")
    out.append("")

    # Sección 7: Qué queda fuera
    out.append("## 7. Nota de cobertura manual\n")
    out.append("- Calendario exacto de *unlocks* futuros tras muro de pago/Cloudflare (Tokenomist) o discusiones de foros propios (Discourse/Tally) no siempre están en API pública; revisar solo si MCap/FDV < 75% o si hubo rondas VC recientes.")

    if errores:
        out.append("\n## Avisos técnicos\n")
        out.extend(f"- {e}" for e in errores)

    texto_final = recortar_limpio("\n".join(out).rstrip() + "\n", MAX_CHARS_DOSSIER)
    stats = {
        "nombre": f"{nombre_final} ({sym_cg})",
        "precio": fmt_px(precio),
        "mcap": fmt_usd(mcap),
        "fdv_ratio": fmt_pct(ratio_ov, signo=False),
        "fees_an": fmt_usd(fees_an),
        "tier1": f"BN:{'Sí' if en_bn else 'No'} / CB:{'Sí' if en_cb else 'No'}",
        "clasif": clasif_resumen,
        "errores": len(errores),
    }
    return texto_final, f"dossier_ONCHAIN_{slug_seguro(sym_cg or objetivo)}_{hoy.isoformat()}.md", stats


# ─── ENVÍO TELEGRAM (MULTIPART SENDDOCUMENT 100% STDLIB) ─────────────────────
# ─── CARRIL INTERNACIONAL (emisores fuera de SEC EDGAR) ───────────────────────
SUFIJOS_INTL = re.compile(r"\.(NS|BO|T|L|DE|PA|HK|TO|AX|KS|KQ|SS|SZ|MI|MC|SW|ST|OL|CO|HE|SA|MX|TW|SI|AS|BR)$", re.I)
ALIAS_INTL = {"AZAD": "AZAD.NS", "PEPTIDREAM": "4587.T"}


def _es_token_registrado(ticker):
    try:
        datos = json.loads(Path("datos/registro_clasificacion.json").read_text(encoding="utf-8"))
        return any(a.get("carril") == "C" and str(a.get("ticker", "")).upper() == ticker for a in datos.get("activos", []))
    except (OSError, ValueError):
        return False


def resolver_carril(carril, objetivo):
    """(carril, objetivo). Los sufijos de bolsa de Yahoo y los alias conocidos van a INTL."""
    obj = objetivo.strip()
    if carril != "ONCHAIN" and (SUFIJOS_INTL.search(obj) or obj.upper() in ALIAS_INTL):
        return "INTL", ALIAS_INTL.get(obj.upper(), obj.upper())
    if carril == "INTL":
        return "INTL", obj.upper()
    if carril in ("SEC", "AUTO") and _es_token_registrado(obj.upper()):
        print(f"[AVISO] {obj.upper()} es un token en tu registro: se usa el carril ONCHAIN.")
        return "ONCHAIN", obj
    return ("SEC" if carril == "AUTO" else carril), obj


def _foto_yahoo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=1y&interval=1d"
    try:
        meta = get_json(url, pausa=0.3)["chart"]["result"][0]["meta"]
    except Exception:
        return None
    if not meta.get("regularMarketPrice"):
        return None
    info = {}
    try:
        import yfinance as yf  # opcional
        info = yf.Ticker(ticker).info or {}
    except Exception:
        pass
    return {"meta": meta, "info": info}


def generar_dossier_intl(ticker, dias=90):
    hoy = date.today()
    foto = _foto_yahoo(ticker)
    if not foto:
        raise RuntimeError(f"'{ticker}' no está en SEC EDGAR ni se resuelve en Yahoo. "
                           "Pasa el ticker con sufijo de bolsa, p. ej. AZAD.NS o 4587.T.")
    meta, info = foto["meta"], foto["info"]
    nombre = meta.get("longName") or info.get("longName") or meta.get("shortName") or ticker
    moneda = meta.get("currency") or "s/d"

    def num(v):
        return f"{v:,.2f}" if isinstance(v, (int, float)) else "s/d"

    base = ticker.split(".")[0]
    nombre_alias = next((k for k, v in ALIAS_INTL.items() if v == ticker), base)
    clasif = cargar_clasificacion_local(nombre_alias, ticker, base)
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    mcap = info.get("marketCap")
    out = [f"# Dossier Internacional — {nombre} ({ticker})",
           f"_Generado automáticamente el {hoy.isoformat()} · Carril INTL (fuera de SEC EDGAR) · v{VERSION}_", ""]
    if clasif_linea:
        out += [clasif_linea, ""]
    out += ["## 1. Foto de mercado (Yahoo Finance, orientativa)", "",
            "| Dato | Valor |", "|---|---:|",
            f"| Bolsa | {meta.get('fullExchangeName') or meta.get('exchangeName') or 's/d'} |",
            f"| Precio | {num(meta.get('regularMarketPrice'))} {moneda} |",
            f"| Capitalización | {num(mcap / 1e6) + ' M ' + moneda if mcap else 's/d'} |",
            f"| Rango 52 semanas | {num(meta.get('fiftyTwoWeekLow'))} – {num(meta.get('fiftyTwoWeekHigh'))} |",
            f"| Volumen del día | {num(meta.get('regularMarketVolume'))} |",
            f"| PER (últimos 12 meses) | {num(info.get('trailingPE'))} |",
            f"| Precio / ventas | {num(info.get('priceToSalesTrailing12Months'))} |",
            f"| Precio / valor contable | {num(info.get('priceToBook'))} |", ""]
    out += ["## 2. Titulares recientes filtrados (45 días)", ""]
    noticias = _cargar_noticias_gnews(f'"{nombre}" (contract OR agreement OR partnership OR results OR investment)', dias=45, limite=10)
    out += [f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*" for n in noticias] or ["_Sin titulares relevantes._"]
    out += ["", "## 3. Cobertura manual obligatoria", "",
            "Emisor **fuera de SEC EDGAR**: este dossier no incluye estados financieros, deuda, dilución ni contratos.",
            "Revisa las cuentas y comunicados oficiales en su bolsa local (NSE/BSE, TDnet/EDINET) y en su web de inversores."]
    stats = {"nombre": nombre, "clasif": clasif_resumen, "precio": f"{num(meta.get('regularMarketPrice'))} {moneda}"}
    return "\n".join(out) + "\n", f"dossier_INTL_{slug_seguro(ticker)}_{hoy.isoformat()}.md", stats


def construir_multipart_telegram(chat_id, caption, filename, file_bytes, content_type="text/markdown; charset=utf-8"):
    boundary = f"----DossierBoundary{uuid.uuid4().hex}"
    partes = []

    def _campo(nombre, valor):
        partes.append(f"--{boundary}\r\n".encode("utf-8"))
        partes.append(f'Content-Disposition: form-data; name="{nombre}"\r\n\r\n'.encode("utf-8"))
        partes.append(str(valor).encode("utf-8"))
        partes.append(b"\r\n")

    _campo("chat_id", chat_id)
    if caption:
        _campo("caption", caption[:1020])

    partes.append(f"--{boundary}\r\n".encode("utf-8"))
    partes.append(
        f'Content-Disposition: form-data; name="document"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
    )
    partes.append(file_bytes)
    partes.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={boundary}"


def enviar_telegram_documento(ruta_archivo, caption):
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat:
        print("[INFO] TELEGRAM_TOKEN/TELEGRAM_CHAT_ID no definidos; se omite envío a Telegram.")
        return False

    nombre_envio = ruta_archivo.name
    datos_bytes = ruta_archivo.read_bytes()
    ctype = "text/markdown; charset=utf-8"

    if len(datos_bytes) > TELEGRAM_MAX_BYTES:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(ruta_archivo.name, datos_bytes)
        datos_bytes = buf.getvalue()
        nombre_envio = ruta_archivo.stem + ".zip"
        ctype = "application/zip"

    body, content_type = construir_multipart_telegram(chat, caption, nombre_envio, datos_bytes, ctype)
    url = f"https://api.telegram.org/bot{token}/sendDocument"
    try:
        descargar_bytes(url, headers={"Content-Type": content_type}, data=body, pausa=0.0, reintentos=2, timeout=60)
        print(f"[OK] Dossier enviado a Telegram ({nombre_envio}, {len(datos_bytes):,} bytes).")
        return True
    except Exception as e:
        print(f"[AVISO] Error enviando documento a Telegram: {e}")
        # Respaldo mensaje de texto
        try:
            payload = urllib.parse.urlencode({"chat_id": chat, "text": f"{caption}\n(Fallo sendDocument: {e}. Descárgalo desde GitHub Actions Artifacts.)"}).encode("utf-8")
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", payload, timeout=25)
        except Exception:
            pass
        return False


# ─── PUNTO DE ENTRADA ─────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Generador de Dossier de Auditoría (SEC / ONCHAIN)")
    p.add_argument("--carril", default=os.getenv("CARRIL", "SEC"), choices=["SEC", "ONCHAIN", "INTL", "AUTO", "sec", "onchain", "intl", "auto"])
    p.add_argument("--objetivo", default=os.getenv("OBJETIVO", ""), help="Ticker SEC o ticker/slug On-Chain")
    p.add_argument("--dias", type=int, default=int(os.getenv("DIAS") or 90), help="Ventana de días")
    p.add_argument("--incluir-10k", action="store_true", default=es_booleano_true(os.getenv("INCLUIR_10K")))
    p.add_argument("--no-telegram", action="store_true", default=False)
    return p.parse_args()


def main():
    args = parse_args()
    carril = args.carril.strip().upper()
    objetivo = args.objetivo.strip()
    if not objetivo:
        raise SystemExit("ERROR: Falta 'objetivo' (ticker SEC o ticker/slug On-Chain).")
    dias = max(7, min(365, args.dias))
    enviar_tg = (not args.no_telegram) and es_booleano_true(os.getenv("ENVIAR_TELEGRAM", "true"))

    t0 = time.time()
    carril, objetivo = resolver_carril(carril, objetivo)
    if carril == "SEC":
        try:
            contenido, nombre_arch, stats = generar_dossier_sec(objetivo, dias=dias, incluir_10k=args.incluir_10k)
        except RuntimeError as e:
            if "no encontrado en SEC" not in str(e):
                raise
            carril = "INTL"
    if carril == "SEC":
        linea_cl = f"Registro: {stats['clasif']}\n" if stats.get("clasif") else ""
        caption = (
            f"Dossier SEC — {stats['nombre']}\n"
            f"{linea_cl}"
            f"Precio: {stats['precio']} · Cap: {stats['mcap']}\n"
            f"Periódico: {stats['periodico']} · 8-K/6-K: {stats['n_8k']} · Form 4: {stats['n_f4']}\n"
            f"Avisos: {stats['errores']} · Sube este .md para auditar."
        )
    elif carril == "INTL":
        contenido, nombre_arch, stats = generar_dossier_intl(objetivo, dias=dias)
        caption = f"Dossier Internacional — {stats['nombre']}\nPrecio: {stats['precio']}\nSin estados financieros: revisar en su bolsa."
    elif carril == "ONCHAIN":
        contenido, nombre_arch, stats = generar_dossier_onchain(objetivo, dias=dias)
        linea_cl = f"Registro: {stats['clasif']}\n" if stats.get("clasif") else ""
        caption = (
            f"Dossier On-Chain — {stats['nombre']}\n"
            f"{linea_cl}"
            f"Precio: {stats['precio']} · MCap: {stats['mcap']} ({stats['fdv_ratio']} circ.)\n"
            f"Fees an.: {stats['fees_an']} · {stats['tier1']}\n"
            f"Avisos: {stats['errores']} · Sube este .md para auditar."
        )
    else:
        raise SystemExit(f"ERROR: Carril inválido '{carril}' (usa SEC, ONCHAIN, INTL o AUTO).")

    DOSSIERS_DIR.mkdir(parents=True, exist_ok=True)
    ruta_salida = DOSSIERS_DIR / nombre_arch
    ruta_salida.write_text(contenido, encoding="utf-8")
    tam_kb = ruta_salida.stat().st_size / 1024
    dur = time.time() - t0
    print(f"[OK] Generado {ruta_salida} ({tam_kb:,.1f} KB, {len(contenido):,} chars) en {dur:.1f}s.")

    art_name = f"dossier-{carril}-{slug_seguro(objetivo)}-{date.today().isoformat()}"
    escribir_github_output("dossier_path", ruta_salida.as_posix())
    escribir_github_output("artifact_name", art_name)
    escribir_step_summary(
        f"### Dossier generado: `{ruta_salida.name}`\n"
        f"- **Carril:** `{carril}` · **Objetivo:** `{objetivo}` · **Tamaño:** {tam_kb:,.1f} KB ({dur:.1f}s)\n"
        f"- **Resumen:** {caption.replace(chr(10), ' | ')}"
    )

    if enviar_tg:
        enviar_telegram_documento(ruta_salida, caption)


if __name__ == "__main__":
    main()
, '')} / {fmt_usd(mkt.get('float_acc')).replace('
        out.append(f"| Rango 52s | {fmt_px(mkt.get('min_52s'))} – {fmt_px(mkt.get('max_52s'))} | Media 50d / 200d | {fmt_px(mkt.get('ma_50'))} / {fmt_px(mkt.get('ma_200'))} |")
        out.append(f"| Short % Float | {fmt_pct(mkt.get('short_pct_float'), signo=False)} | Short Ratio / Beta | {mkt.get('short_ratio') or 's/d'} / {mkt.get('beta') or 's/d'} |")
        out.append(f"| Consenso | {mkt.get('rating') or 's/d'} ({mkt.get('n_analistas') or 0} an.) | Target medio (rango) | {fmt_px(mkt.get('target_mean'))} ({fmt_px(mkt.get('target_low'))}–{fmt_px(mkt.get('target_high'))}) |")
        ev_rev_txt = f"{mkt.get('ev_rev') or 's/d'}×" if mkt.get("multiples_ev_validos") else "NO USAR"
        ev_ebitda_txt = f"{mkt.get('ev_ebitda') or 's/d'}×" if mkt.get("multiples_ev_validos") else "NO USAR"
        out.append(f"| EV/Ventas · EV/EBITDA | {ev_rev_txt} · {ev_ebitda_txt} | P/B · PER fwd | {mkt.get('pb') or 's/d'}× · {mkt.get('pe_fwd') or 's/d'}× |")
        out.append(f"| Empleados | {mkt.get('empleados') or 's/d'} | Web / IR | {mkt.get('web') or 's/d'} · {mkt.get('ir_web') or 's/d'} |")
        out.append(f"- **Control de Market Cap (precio × acciones):** {mkt.get('detalle_mcap', 'NO VERIFICABLE')}")
        out.append(f"- **Control de EV (MCap + deuda − caja):** {mkt.get('detalle_ev', 'NO VERIFICABLE')}")
    elif mkt.get("fuente") == "yahoo_chart_v8":
        out.append(f"- **Precio (respaldo Yahoo v8):** {fmt_px(mkt.get('precio'))} {mkt.get('moneda', '')} · Rango 52s: {fmt_px(mkt.get('min_52s'))}–{fmt_px(mkt.get('max_52s'))} · Media 200d: {fmt_px(mkt.get('ma_200'))} · Var. 1a: {fmt_pct(mkt.get('chg_1y'))}")
    else:
        out.append(f"_Sin datos de mercado ({mkt.get('error', 'sin conexión')})._")
    out.append("")

    # Sección 2: XBRL
    out.append("## 2. Resumen oficial XBRL (verificación rápida)\n")
    out.append(generar_resumen_xbrl(facts, texto_filing=txt_p, filing_date_iso=(ultimo_per["date"] if ultimo_per else ""), avisos=errores))
    out.append("")

    # Sección 3: 8-K / 6-K recientes
    out.append(f"## 3. Eventos materiales recientes — 8-K / 6-K ({len(bloques_8k)} en {dias} días)\n")
    out.append("\n\n---\n\n".join(bloques_8k) if bloques_8k else "_Sin 8-K/6-K en la ventana._")
    out.append("")

    # Sección 4: Último informe periódico (filtrado)
    if ultimo_per and secciones_per:
        out.append(f"## 4. Secciones clave del {ultimo_per['form']} ({ultimo_per['date']})\n")
        for tit, cuerpo in secciones_per:
            out.append(f"### {tit}\n\n{cuerpo}\n")
    if secciones_10k_extra and ultimo_anual:
        out.append(f"## 4b. Notas complementarias del {ultimo_anual['form']} ({ultimo_anual['date']})\n")
        out.append(f"- **URL oficial:** {url_10k_extra}\n")
        for tit, cuerpo in secciones_10k_extra:
            out.append(f"### {tit}\n\n{cuerpo}\n")

    # Sección 5: Form 4 (Insiders)
    out.append("## 5. Insiders — Form 4 (últimos 180 días)\n")
    if txs_f4:
        txs_ventana, txs_tardias = [], []
        for t in txs_f4:
            d_tx = parsear_fecha_iso(t.get("tx_date"))
            if d_tx is None or d_tx >= limite_f4:
                txs_ventana.append(t)
            else:
                txs_tardias.append(t)
        compras = [t for t in txs_ventana if t["code"] == "P"]
        ventas = [t for t in txs_ventana if t["code"] == "S"]
        imp_p = sum(t["valor"] or 0 for t in compras)
        imp_s = sum(t["valor"] or 0 for t in ventas)
        n_f = sum(1 for t in txs_ventana if t["code"] == "F")
        n_g = sum(1 for t in txs_ventana if t["code"] == "G")
        out.append(
            f"- **Resumen:** {len(compras)} compras abiertas (**{fmt_usd(imp_p)}**) · "
            f"{len(ventas)} ventas abiertas (**{fmt_usd(imp_s)}**) · "
            f"Neto mercado abierto: **{fmt_usd(imp_p - imp_s)}** · "
            f"{n_f} retenciones fiscales (`F`) · {n_g} regalos/donaciones (`G`) · {n_deriv_total} tx. derivadas omitidas."
        )
        out.append("\n| Filing | Fecha tx | Insider | Rol | Tipo | Acciones | Precio | Valor | Post-tx | 10b5-1 |")
        out.append("|---|---|---|---|---|---:|---:|---:|---:|---|")
        for t in sorted(txs_ventana, key=lambda x: x["tx_date"], reverse=True)[:45]:
            et_cod = f"{t['code']} ({_CODIGOS_F4.get(t['code'], '')})"
            sh_txt = f"{t['shares']:,.0f}" if t["shares"] is not None else "s/d"
            post_txt = f"{t['post']:,.0f}" if t["post"] is not None else "s/d"
            out.append(
                f"| {t['filing_date']} | {t['tx_date']} | {limpiar_celda(t['owner'])} | {limpiar_celda(t['rol'])} | "
                f"{et_cod} | {sh_txt} | {fmt_px(t['price'])} | {fmt_usd(t['valor'])} | {post_txt} | {'Sí' if t['es_10b51'] else 'No'} |"
            )
        if txs_tardias:
            out.append(
                f"\n_Nota Form 4: {len(txs_tardias)} transacciones reportadas en los últimos 180d "
                "tienen fecha de ejecución (`tx_date`) anterior a la ventana y se excluyen del neto._"
            )
    else:
        out.append(f"_Sin transacciones no derivadas en los {len(f4_list)} Form 4 revisados._")
    out.append("")

    # Sección 6: Propiedad y gobernanza (SC 13D/G y DEF 14A)
    out.append("## 6. Propiedad y gobernanza — SC 13D/13G y DEF 14A (12 meses)\n")
    out.append("\n".join(bloques_13) if bloques_13 else "_Sin SC 13D/13G en los últimos 12 meses._")
    if def14a:
        out.append(f"\n- **Último DEF 14A ({def14a['date']}):** {url_proxy}")
        for idx, ex in enumerate(extractos_proxy, 1):
            out.append(f"\n#### Extracto proxy {idx}\n> {ex}")
    out.append("")

    # Sección 7: Pendientes manuales fuera de EDGAR
    out.append("## 7. Nota de cobertura (qué queda fuera de EDGAR API)\n")
    out.append(
        "- **Presentaciones / decks PDF** de la web de *Investor Relations*"
        + (f" ({mkt.get('ir_web') or mkt.get('web')})" if (mkt.get("ir_web") or mkt.get("web")) else "")
        + " (suelen contener mapas de MW, hojas de ruta y guías visuales no incluidas en EDGAR).\n"
        "- Toda la base oficial de auditoría (10-Q/10-K, 8-K/6-K, EX-99.1, extractos EX-10, Form 4, 13D/G y DEF 14A) ya está incluida arriba."
    )

    if errores:
        out.append("\n## Avisos técnicos\n")
        out.extend(f"- {e}" for e in errores)

    texto_final = recortar_limpio("\n".join(out).rstrip() + "\n", MAX_CHARS_DOSSIER)
    stats = {
        "nombre": f"{nombre} ({ticker})",
        "precio": fmt_px(mkt.get("precio")),
        "mcap": fmt_usd(mkt.get("mcap")),
        "n_8k": len(bloques_8k),
        "n_f4": len(txs_f4),
        "periodico": f"{ultimo_per['form']} {ultimo_per['date']}" if ultimo_per else "ninguno",
        "clasif": clasif_resumen,
        "errores": len(errores),
    }
    return texto_final, f"dossier_SEC_{slug_seguro(ticker)}_{hoy.isoformat()}.md", stats


# ─── CARRIL C (ON-CHAIN: DEFILLAMA + COINGECKO + GITHUB + SNAPSHOT) ──────────
def _agregar_serie_diaria(total_data_chart_lista):
    """Recibe una o varias listas `[[ts, val], ...]` ya filtradas por parentProtocol distinto
    y suma por día UTC. Devuelve dict de ventanas y tabla mensual."""
    por_dia = defaultdict(float)
    for serie in total_data_chart_lista:
        if not serie:
            continue
        for par in serie:
            if not isinstance(par, (list, tuple)) or len(par) < 2:
                continue
            dt = dt_utc_desde_ts(par[0])
            val = _a_float(par[1])
            if dt and val is not None:
                por_dia[dt.date().isoformat()] += val
    if not por_dia:
        return None
    dias_ord = sorted(por_dia.keys())
    hoy_d = date.fromisoformat(dias_ord[-1])

    def _suma_rango(desde_dias, hasta_dias=0):
        ini = (hoy_d - timedelta(days=desde_dias - 1)).isoformat()
        fin = (hoy_d - timedelta(days=hasta_dias)).isoformat()
        return sum(v for k, v in por_dia.items() if ini <= k <= fin)

    d30 = _suma_rango(30, 0)
    d30_prev = _suma_rango(60, 30)
    d90 = _suma_rango(90, 0)
    d365 = _suma_rango(365, 0)
    mom = ((d30 / d30_prev) - 1) * 100 if d30_prev > 0 else None

    mensual = defaultdict(float)
    for k, v in por_dia.items():
        mensual[k[:7]] += v
    meses_ord = sorted(mensual.items(), reverse=True)[:12]
    return {
        "ultimo_dia": dias_ord[-1],
        "d30": d30,
        "d30_prev": d30_prev,
        "mom_pct": mom,
        "d90": d90,
        "d365": d365,
        "anual_30d": d30 * 12,
        "mensual": meses_ord,
    }


def _resolver_slugs_llama(objetivo, protocolos, alias_cfg):
    """Devuelve lista de protocolos coincidentes deduplicando `parentProtocol` según `llama_sumar`."""
    obj_low = objetivo.strip().lower()
    claves = set(k.lower() for k in (alias_cfg.get("llama_keys") or []))
    if not claves:
        claves.add(obj_low)

    por_slug = {(p.get("slug") or "").lower(): p for p in protocolos if p.get("slug")}
    candidatos = []
    # 1. Por alias exactos / slug exacto
    for k in claves:
        if k in por_slug:
            candidatos.append(por_slug[k])
    # 2. Por símbolo o nombre si no hubo alias suficientes
    if not candidatos:
        for p in protocolos:
            sym = (p.get("symbol") or "").lower()
            slg = (p.get("slug") or "").lower()
            nm = (p.get("name") or "").lower()
            gid = (p.get("gecko_id") or "").lower()
            if obj_low in (sym, slg, gid) or (len(obj_low) >= 4 and obj_low == nm):
                candidatos.append(p)
    # 3. Expandir submódulos que compartan parentProtocol
    padres = {p.get("parentProtocol") for p in candidatos if p.get("parentProtocol")}
    if padres:
        for p in protocolos:
            if p.get("parentProtocol") in padres and p not in candidatos:
                candidatos.append(p)

    # Deduplicar por slug y ordenar por TVL descendente
    vistos = set()
    limpios = []
    for p in candidatos:
        sl = (p.get("slug") or "").lower()
        if sl and sl not in vistos:
            vistos.add(sl)
            limpios.append(p)
    limpios.sort(key=lambda x: _a_float(x.get("tvl")) or 0, reverse=True)
    return limpios


def _seleccionar_slugs_sin_doble_conteo(modulos, sumar_distintos=False):
    """Si DeFiLlama ya consolidó submódulos bajo el mismo `parentProtocol`, no duplica."""
    if not modulos:
        return []
    if not sumar_distintos:
        # Priorizar primer submódulo dominante de cada parentProtocol (normalmente 1 solo)
        grupos = {}
        for m in modulos:
            k_can = m.get("parentProtocol") or f"self:{m.get('slug')}"
            if k_can not in grupos:
                grupos[k_can] = m
        return list(grupos.values())[:1]
    # Modo sumar_distintos: 1 entrada representativa por parentProtocol distinto
    grupos = {}
    for m in modulos:
        k_can = m.get("parentProtocol") or f"self:{m.get('slug')}"
        if k_can not in grupos:
            grupos[k_can] = m
    return list(grupos.values())


def _cargar_exchanges_tier1(errores):
    cb_spot, bn_spot = set(), set()
    try:
        prods = get_json("https://api.exchange.coinbase.com/products", pausa=0.2)
        for p in prods:
            if (p.get("status") or "").lower() == "online" and (p.get("base_currency") or ""):
                cb_spot.add(p["base_currency"].upper())
    except Exception as e:
        errores.append(f"Coinbase Exchange API: {e}")
    try:
        info = get_json("https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT", pausa=0.2, max_bytes=12_000_000)
        for s in info.get("symbols") or []:
            if s.get("status") == "TRADING" and s.get("baseAsset"):
                bn_spot.add(s["baseAsset"].upper())
    except Exception as e:
        errores.append(f"Binance Spot API: {e}")
    return cb_spot, bn_spot


def _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low):
    """[(slug de la familia, [submódulos])]. El TVL puede vivir en un slug sin comisiones (p. ej. un puente)."""
    claves = [k.lower() for k in (alias_cfg.get("llama_keys") or [])]
    grupos = []
    for m in (modulos_rep or [{}]):
        padre_id = m.get("parentProtocol") or ""
        padre = padre_id.split("#")[-1] if padre_id else (claves[0] if claves else m.get("slug") or obj_low)
        familia = [x["slug"] for x in modulos if x.get("slug") and padre_id and x.get("parentProtocol") == padre_id]
        if len(modulos_rep) <= 1:
            familia += claves
        familia += [m.get("slug")]
        hijos = [s for s in dict.fromkeys(familia) if s and s != padre]
        if padre not in [g[0] for g in grupos]:
            grupos.append((padre, hijos))
    return grupos


def _consultar_fees(grupos, dtype, pedir):
    """Primero la familia completa; si no existe, suma de submódulos. Sin doble conteo."""
    series, usados, fallos = [], [], []

    def intenta(sl):
        try:
            chart = (pedir(f"https://api.llama.fi/summary/fees/{sl}?dataType={dtype}") or {}).get("totalDataChart") or []
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404):
                fallos.append(f"Fees {sl} ({dtype}): HTTP {e.code}")
            return False
        except Exception as e:
            fallos.append(f"Fees {sl} ({dtype}): {e}")
            return False
        if chart:
            series.append(chart)
            usados.append(sl)
        return bool(chart)

    for padre, hijos in grupos:
        if not intenta(padre):
            for h in hijos:
                intenta(h)
    return series, usados, fallos


def _norm_nombre(s):
    s = re.sub(r"\(.*?\)", "", (s or "").lower())
    s = re.sub(r"\s+v\d+$", "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


def _es_del_protocolo(evento, modulos, alias_cfg, nombre):
    """Coincidencia estricta: id de DeFiLlama o nombre exacto, nunca por subcadenas."""
    ids = {str(x.get(k)) for x in modulos for k in ("id", "parentProtocol") if x.get(k)}
    if any(str(evento.get(k)) in ids for k in ("defillamaId", "parentProtocolId") if evento.get(k)):
        return True
    nombres = [nombre, alias_cfg.get("nombre")] + list(alias_cfg.get("llama_keys") or [])
    nombres += [x.get(k) for x in modulos for k in ("name", "slug")]
    validos = {_norm_nombre(n) for n in nombres if n} - {""}
    return _norm_nombre(evento.get("name")) in validos


def _extraer_repos_github(urls_o_orgs):
    """Normaliza URLs de GitHub u orgs en `(orgs, repos)`."""
    orgs, repos = set(), set()
    for raw in urls_o_orgs:
        if not raw:
            continue
        s = str(raw).strip().rstrip("/")
        if s.startswith("https://github.com/") or s.startswith("http://github.com/"):
            partes = urllib.parse.urlparse(s).path.strip("/").split("/")
            if len(partes) >= 2 and partes[0] and partes[1]:
                repos.add(f"{partes[0]}/{partes[1].removesuffix('.git')}")
                orgs.add(partes[0])
            elif len(partes) == 1 and partes[0]:
                orgs.add(partes[0])
        elif "/" in s and " " not in s:
            repos.add(s)
        elif re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}", s):
            orgs.add(s)
    return sorted(orgs), sorted(repos)


def _anotar_limite_github(e, errores):
    aviso = "GitHub: límite de API alcanzado"
    if errores is not None and getattr(e, "code", None) in (403, 429) and aviso not in errores:
        errores.append(aviso)


def _cargar_actividad_github(orgs, repos_extra, dias=90, errores=None):
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    hdrs = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        hdrs["Authorization"] = f"Bearer {token}"

    limite_dt = datetime.now(timezone.utc) - timedelta(days=dias)
    since_iso = limite_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    repos_meta = {}

    for org in orgs[:3]:
        try:
            data = get_json(f"https://api.github.com/orgs/{org}/repos?sort=pushed&direction=desc&per_page=8", pausa=0.2, headers=hdrs)
            if isinstance(data, list):
                for r in data:
                    if not r.get("archived"):
                        repos_meta[r["full_name"]] = r
        except Exception:
            try:
                data = get_json(f"https://api.github.com/users/{org}/repos?sort=pushed&direction=desc&per_page=8", pausa=0.2, headers=hdrs)
                if isinstance(data, list):
                    for r in data:
                        if not r.get("archived"):
                            repos_meta[r["full_name"]] = r
            except Exception as e:
                _anotar_limite_github(e, errores)
                continue

    for fn in repos_extra[:4]:
        if fn not in repos_meta:
            try:
                r = get_json(f"https://api.github.com/repos/{fn}", pausa=0.2, headers=hdrs)
                if isinstance(r, dict) and r.get("full_name"):
                    repos_meta[r["full_name"]] = r
            except Exception as e:
                _anotar_limite_github(e, errores)
                continue

    ordenados = sorted(repos_meta.values(), key=lambda x: x.get("pushed_at") or "", reverse=True)[:6]
    detalles = []
    for r in ordenados:
        fn = r["full_name"]
        n_commits = "s/d"
        ult_msg = ""
        releases = []
        if len(detalles) < 3:
            try:
                coms = get_json(f"https://api.github.com/repos/{fn}/commits?since={since_iso}&per_page=100", pausa=0.15, headers=hdrs)
                if isinstance(coms, list):
                    n_commits = f"{len(coms)}{'+' if len(coms) >= 100 else ''}"
                    if coms:
                        ult_msg = ((coms[0].get("commit") or {}).get("message") or "").splitlines()[0][:90]
            except Exception:
                pass
            try:
                rels = get_json(f"https://api.github.com/repos/{fn}/releases?per_page=4", pausa=0.15, headers=hdrs)
                if isinstance(rels, list):
                    for rl in rels:
                        releases.append(f"`{rl.get('tag_name')}` ({(rl.get('published_at') or '')[:10]})")
            except Exception:
                pass
        detalles.append({
            "repo": fn,
            "stars": r.get("stargazers_count", 0),
            "lang": r.get("language") or "s/d",
            "pushed": (r.get("pushed_at") or "")[:10],
            "issues": r.get("open_issues_count", 0),
            "commits_win": n_commits,
            "ult_msg": ult_msg,
            "releases": releases,
        })
    return detalles


def _cargar_snapshot(objetivo, nombre_proto, errores, semilla=None):
    if semilla == "":
        return [], [], {}
    url = "https://hub.snapshot.org/graphql"
    if semilla:
        ids = [semilla]
    else:
        bases = [objetivo.lower(), (nombre_proto or "").lower().split()[0] if nombre_proto else ""]
        ids = list(dict.fromkeys(b + s for b in bases if len(b) >= 3 for s in (".eth", "dao.eth", "governance.eth")))
    spaces_encontrados = []
    try:
        res = post_json(
            url,
            {"query": "query($ids: [String]) { spaces(first: 5, where: {id_in: $ids}) { id name followersCount proposalsCount } }",
             "variables": {"ids": ids}},
            pausa=0.25,
        )
        spaces_encontrados = sorted((res.get("data") or {}).get("spaces") or [], key=lambda x: -(x.get("followersCount") or 0))
    except Exception as e:
        errores.append(f"Snapshot: {e}")

    if not spaces_encontrados:
        return [], [], {}

    space_id = spaces_encontrados[0]["id"]
    propuestas = []
    try:
        res_p = post_json(
            url,
            {
                "query": """
                query($sp: String!) {
                  proposals(first: 15, where: {space: $sp}, orderBy: "created", orderDirection: desc) {
                    id title body state start end choices scores scores_total quorum votes link
                  }
                }""",
                "variables": {"sp": space_id},
            },
            pausa=0.25,
        )
        propuestas = ((res_p.get("data") or {}).get("proposals") or [])
    except Exception as e:
        errores.append(f"Snapshot propuestas ({space_id}): {e}")

    # Concentración de voto en la última propuesta cerrada con votos
    conc = {}
    cerrada = next((p for p in propuestas if p.get("state") == "closed" and (_a_float(p.get("scores_total")) or 0) > 0), None)
    if cerrada:
        try:
            res_v = post_json(
                url,
                {
                    "query": """
                    query($pid: String!) {
                      votes(first: 10, where: {proposal: $pid}, orderBy: "vp", orderDirection: desc) {
                        voter vp choice
                      }
                    }""",
                    "variables": {"pid": cerrada["id"]},
                },
                pausa=0.25,
            )
            votos = ((res_v.get("data") or {}).get("votes") or [])
            tot = _a_float(cerrada.get("scores_total")) or 0
            if votos and tot > 0:
                vp_list = [_a_float(v.get("vp")) or 0 for v in votos]
                conc = {
                    "titulo": cerrada.get("title", ""),
                    "total_vp": tot,
                    "n_voters": cerrada.get("votes", 0),
                    "top1_pct": (vp_list[0] / tot) * 100,
                    "top3_pct": (sum(vp_list[:3]) / tot) * 100,
                    "top10_pct": (sum(vp_list[:10]) / tot) * 100,
                    "top_rows": votos[:5],
                }
        except Exception:
            pass
    return spaces_encontrados[:3], propuestas, conc


def _cargar_noticias_gnews(consulta, dias=45, limite=10):
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(consulta + f' when:{dias}d')}&hl=en-US&gl=US&ceid=US:en"
    items = []
    try:
        xml_b = descargar_bytes(url, pausa=0.2, timeout=20, max_bytes=2_000_000)
        root = ET.fromstring(xml_b)
        for it in root.findall(".//item")[: limite * 2]:
            tit = (it.findtext("title") or "").strip()
            lnk = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            src = (it.findtext("source") or "").strip()
            if PATRON_RUIDO_NEWS.search(tit) or PATRON_RUIDO_NEWS.search(src):
                continue
            try:
                f_txt = parsedate_to_datetime(pub).strftime("%Y-%m-%d")
            except Exception:
                f_txt = pub[:16]
            items.append({"titulo": tit, "link": lnk, "fecha": f_txt, "source": src})
    except Exception:
        return []
    return deduplicar_noticias(items)[:limite]


def _evaluar_overhang(mcap, fdv):
    if not mcap or not fdv or fdv <= 0:
        return None, "s/d"
    ratio = (mcap / fdv) * 100
    if ratio < 15:
        return ratio, "🔴⚠️ Overhang extremo / revisar migración (<15%)"
    if ratio < 50:
        return ratio, "🔴 Dilución elevada (<50%)"
    if ratio < 75:
        return ratio, "🟡 Circulante moderado (50–74%)"
    return ratio, "🟢 Limpio (≥75%)"


def generar_dossier_onchain(objetivo, dias=90):
    hoy = date.today()
    errores = []
    obj_up = objetivo.strip().upper()
    obj_low = objetivo.strip().lower()
    alias_cfg = ONCHAIN_ALIASES.get(obj_up, {})
    if not alias_cfg:
        # Buscar coincidencia en aliases por gecko_id o llama_keys
        for k, cfg in ONCHAIN_ALIASES.items():
            if obj_low == cfg.get("gecko_id") or obj_low in (cfg.get("llama_keys") or []):
                alias_cfg = cfg
                obj_up = k
                break

    print(f"[ONCHAIN] Resolviendo {objetivo}...")
    # 1. DeFiLlama /protocols
    protocolos = []
    try:
        protocolos = get_json("https://api.llama.fi/protocols", pausa=0.25, max_bytes=25_000_000)
    except Exception as e:
        errores.append(f"DeFiLlama /protocols: {e}")

    modulos = _resolver_slugs_llama(objetivo, protocolos, alias_cfg) if protocolos else []
    mod_dom = modulos[0] if modulos else {}
    sumar_distintos = bool(alias_cfg.get("llama_sumar", False))
    modulos_rep = _seleccionar_slugs_sin_doble_conteo(modulos, sumar_distintos=sumar_distintos)

    # 2. TVL histórico y desglose por cadenas
    tvl_det = {}
    tvl_total_actual = sum(_a_float(m.get("tvl")) or 0 for m in modulos_rep) if sumar_distintos and len(modulos_rep) > 1 else (_a_float(mod_dom.get("tvl")) or 0)
    if mod_dom.get("slug"):
        try:
            pdet = get_json(f"https://api.llama.fi/protocol/{mod_dom['slug']}", pausa=0.25, max_bytes=12_000_000)
            serie_tvl = pdet.get("tvl") or []
            if serie_tvl:
                tvl_vals = [(_a_float(x.get("totalLiquidityUSD")) or 0, x.get("date")) for x in serie_tvl if isinstance(x, dict)]
                peak_val, peak_ts = max(tvl_vals, key=lambda x: x[0]) if tvl_vals else (0, None)
                def _tvl_hace(d_atras):
                    target_ts = time.time() - d_atras * 86400
                    cand = min(tvl_vals, key=lambda x: abs((x[1] or 0) - target_ts))
                    return cand[0]
                tvl_det = {
                    "peak": peak_val,
                    "peak_date": dt_utc_desde_ts(peak_ts).strftime("%Y-%m-%d") if peak_ts else "s/d",
                    "t7": _tvl_hace(7),
                    "t30": _tvl_hace(30),
                    "t90": _tvl_hace(90),
                    "t365": _tvl_hace(365),
                    "chains": pdet.get("currentChainTvls") or {},
                    "audits": pdet.get("audit_links") or [],
                    "url": pdet.get("url") or "",
                    "twitter": pdet.get("twitter") or "",
                    "github": pdet.get("github") or [],
                }
        except Exception as e:
            errores.append(f"DeFiLlama /protocol/{mod_dom['slug']}: {e}")

    # 3. Fees / Revenue / HoldersRevenue / SupplySideRevenue / Bribes
    metricas_llama = {}
    grupos_fees = _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low)
    for dtype in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue", "dailySupplySideRevenue", "dailyBribesRevenue"):
        series_ok, usados, fallos = _consultar_fees(grupos_fees, dtype, lambda u: get_json(u, pausa=0.25, timeout=30))
        if dtype != "dailyBribesRevenue":
            errores.extend(fallos)
        agg = _agregar_serie_diaria(series_ok)
        if agg:
            agg["slugs"] = usados
            metricas_llama[dtype] = agg
    slugs_usados_fees = metricas_llama.get("dailyFees", {}).get("slugs") or []
    if not slugs_usados_fees:
        errores.append(f"Sin serie de comisiones en DeFiLlama (probados: {', '.join(g[0] for g in grupos_fees)})")

    # 4. Tesorería
    treasury_info = []
    if mod_dom.get("slug"):
        try:
            tj = get_json(f"https://api.llama.fi/treasury/{mod_dom['slug']}", pausa=0.25)
            ctvls = tj.get("currentChainTvls") or {}
            for k, v in sorted(ctvls.items(), key=lambda x: -(_a_float(x[1]) or 0)):
                if (_a_float(v) or 0) > 1_000:
                    treasury_info.append((k, _a_float(v)))
        except Exception:
            pass

    # 5. Hacks y Raises en DeFiLlama
    nombre_match = alias_cfg.get("nombre") or mod_dom.get("name") or objetivo
    hacks_match = []
    try:
        hacks = get_json("https://api.llama.fi/hacks", pausa=0.25)
        hacks_match = [h for h in hacks if _es_del_protocolo(h, modulos, alias_cfg, nombre_match)]
    except Exception as e:
        errores.append(f"DeFiLlama /hacks: {e}")

    raises_match, raises_de_pago = [], False
    try:
        rj = get_json("https://api.llama.fi/raises", pausa=0.25)
        raises_match = [rv for rv in (rj.get("raises") or []) if _es_del_protocolo(rv, modulos, alias_cfg, nombre_match)]
    except urllib.error.HTTPError as e:
        if e.code == 402:
            raises_de_pago = True
        else:
            errores.append(f"DeFiLlama /raises: {e}")
    except Exception as e:
        errores.append(f"DeFiLlama /raises: {e}")

    # 6. Stablecoins macro y stable propia
    macro_stables_txt = "s/d"
    stable_propias = []
    try:
        sj = get_json("https://stablecoins.llama.fi/stablecoins?includePrices=true", pausa=0.25, max_bytes=12_000_000)
        pegs = sj.get("peggedAssets") or []
        tot_s = sum(_a_float((p.get("circulating") or {}).get("peggedUSD")) or 0 for p in pegs)
        macro_stables_txt = fmt_usd(tot_s)
        ssyms = {x.upper() for x in (alias_cfg.get("stable_syms") or [])}
        if ssyms:
            for p in pegs:
                if (p.get("symbol") or "").upper() in ssyms:
                    circ = _a_float((p.get("circulating") or {}).get("peggedUSD")) or 0
                    c_m = _a_float((p.get("circulatingPrevMonth") or {}).get("peggedUSD")) or 0
                    chg_m = ((circ / c_m) - 1) * 100 if c_m > 0 else None
                    stable_propias.append(f"{p.get('symbol')}: {fmt_usd(circ)} ({fmt_pct(chg_m)} 30d)")
    except Exception as e:
        errores.append(f"DeFiLlama stablecoins: {e}")

    # 7. Yields (APY base orgánico vs. APY reward subvencionado)
    top_pools = []
    if mod_dom.get("slug"):
        try:
            yj = get_json("https://yields.llama.fi/pools", pausa=0.25, timeout=35, max_bytes=MAX_BYTES_YIELD)
            slugs_match = {m["slug"].lower() for m in modulos_rep} if modulos_rep else {mod_dom["slug"].lower()}
            for pool in (yj.get("data") or []):
                if (pool.get("project") or "").lower() in slugs_match:
                    top_pools.append(pool)
            top_pools.sort(key=lambda x: _a_float(x.get("tvlUsd")) or 0, reverse=True)
            top_pools = top_pools[:10]
        except Exception:
            pass

    # 8. CoinGecko completo
    gecko_id = alias_cfg.get("gecko_id") or mod_dom.get("gecko_id")
    if not gecko_id:
        try:
            sr = get_json(f"https://api.coingecko.com/api/v3/search?query={urllib.parse.quote(objetivo)}", pausa=0.4)
            coins = sr.get("coins") or []
            if coins:
                # Preferir coincidencia exacta en símbolo o id
                exact = next((c for c in coins if (c.get("symbol") or "").lower() == obj_low or (c.get("id") or "").lower() == obj_low), coins[0])
                gecko_id = exact.get("id")
        except Exception as e:
            errores.append(f"CoinGecko search: {e}")

    cg = {}
    if gecko_id:
        try:
            cg = get_json(
                f"https://api.coingecko.com/api/v3/coins/{gecko_id}?localization=false&tickers=true&market_data=true&community_data=true&developer_data=true&sparkline=false",
                pausa=0.5,
            )
        except Exception as e:
            errores.append(f"CoinGecko /coins/{gecko_id}: {e}")

    md = cg.get("market_data") or {}
    sym_cg = (cg.get("symbol") or mod_dom.get("symbol") or obj_up).upper()
    mcap = _a_float((md.get("market_cap") or {}).get("usd"))
    fdv = _a_float((md.get("fully_diluted_valuation") or {}).get("usd"))
    precio = _a_float((md.get("current_price") or {}).get("usd"))
    vol24 = _a_float((md.get("total_volume") or {}).get("usd"))
    circ_sup = _a_float(md.get("circulating_supply"))
    tot_sup = _a_float(md.get("total_supply"))
    max_sup = _a_float(md.get("max_supply"))
    ratio_ov, eti_ov = _evaluar_overhang(mcap, fdv)

    # Exchanges y liquidez Spot Tier-1
    cb_spot, bn_spot = _cargar_exchanges_tier1(errores)
    en_cb = sym_cg in cb_spot if cb_spot else None
    en_bn = sym_cg in bn_spot if bn_spot else None
    ex_vol = defaultdict(float)
    for tk in (cg.get("tickers") or []):
        if tk.get("is_stale") or tk.get("is_anomaly"):
            continue
        mkt_nm = ((tk.get("market") or {}).get("name") or "s/d")
        v_usd = _a_float((tk.get("converted_volume") or {}).get("usd")) or 0
        ex_vol[mkt_nm] += v_usd
    top_ex = sorted(ex_vol.items(), key=lambda x: -x[1])[:12]

    # 9. GitHub (descubre orgs/repos de DeFiLlama + CoinGecko)
    fuentes_gh = list(tvl_det.get("github") or []) + list(mod_dom.get("github") or [])
    fuentes_gh += list(((cg.get("links") or {}).get("repos_url") or {}).get("github") or [])
    orgs_gh, repos_gh = _extraer_repos_github(fuentes_gh)
    repos_semilla = list(alias_cfg.get("github") or [])
    repos_gh = repos_semilla + [r for r in repos_gh if r not in repos_semilla]
    gh_det = _cargar_actividad_github(orgs_gh, repos_gh, dias=dias, errores=errores) if (orgs_gh or repos_gh) else []

    # 10. Snapshot gobernanza
    spaces_sn, props_sn, conc_sn = _cargar_snapshot(objetivo, cg.get("name") or mod_dom.get("name") or "", errores, alias_cfg.get("snapshot"))

    # 11. Noticias crypto filtradas
    nom_news = cg.get("name") or mod_dom.get("name") or objetivo
    noticias = _cargar_noticias_gnews(
        f'"{nom_news}" (crypto OR DeFi OR protocol OR token OR governance OR hack OR unlock OR Binance OR Coinbase OR listing)',
        dias=45,
        limite=8,
    )

    # ─── ENSAMBLAJE MARKDOWN ON-CHAIN ─────────────────────────────────────────
    nombre_final = alias_cfg.get("nombre") or cg.get("name") or mod_dom.get("name") or obj_up
    out = [
        f"# Dossier de Auditoría On-Chain — {nombre_final} ({sym_cg})",
        f"_Generado automáticamente el {hoy.isoformat()} · Carril C (Protocolos On-Chain) · TVL: `{mod_dom.get('slug', 's/d')}` · Comisiones/ingresos: `{', '.join(slugs_usados_fees) or 's/d'}` · CoinGecko: `{gecko_id or 's/d'}` · v{VERSION}_",
        f"- **Macro Stablecoins (DeFiLlama):** {macro_stables_txt}" + (f" · Stable(s) propia(s): {', '.join(stable_propias)}" if stable_propias else ""),
        f"- **Listados Tier-1 Spot en vivo:** Coinbase Spot: **{'SÍ' if en_cb else ('NO' if en_cb is False else 's/d')}** · Binance Spot: **{'SÍ' if en_bn else ('NO' if en_bn is False else 's/d')}**",
    ]
    if len(modulos_rep) > 1:
        out.append(f"- **Agregación DeFiLlama aplicada (parentProtocols distintos):** {', '.join(m['slug'] for m in modulos_rep)}")
    clasif = cargar_clasificacion_local(sym_cg, obj_up, objetivo, gecko_id, mod_dom.get("slug"))
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    if clasif_linea:
        out.append(clasif_linea)
    if tvl_det.get("url") or tvl_det.get("audits"):
        out.append(f"- **Web:** {tvl_det.get('url') or 's/d'} · **Auditorías enlazadas:** {len(tvl_det.get('audits') or [])}")
    out.append("")

    # Sección 1: Tokenomics y Valoración
    out.append("## 1. Tokenomics, liquidez y múltiplos (CoinGecko + DeFiLlama)\n")
    fees_an = metricas_llama.get("dailyFees", {}).get("anual_30d")
    rev_an = metricas_llama.get("dailyRevenue", {}).get("anual_30d")
    hrev_an = metricas_llama.get("dailyHoldersRevenue", {}).get("anual_30d")

    def _mult(num, den):
        if num and den and den > 0:
            return f"{num / den:.1f}×"
        return "s/d"

    out.append("| Métrica | Valor | Métrica | Valor |")
    out.append("|---|---:|---|---:|")
    out.append(f"| Precio | {fmt_px(precio)} | ATH / caída | {fmt_px(_a_float((md.get('ath') or {}).get('usd')))} ({fmt_pct(_a_float((md.get('ath_change_percentage') or {}).get('usd')), signo=False)}) |")
    out.append(f"| MCap | {fmt_usd(mcap)} | FDV | {fmt_usd(fdv)} |")
    out.append(f"| MCap / FDV | {fmt_pct(ratio_ov, signo=False)} | Semáforo | {eti_ov} |")
    out.append(f"| Circ. / Total / Max | {fmt_usd(circ_sup).replace('$', '')} / {fmt_usd(tot_sup).replace('$', '')} / {fmt_usd(max_sup).replace('$', '')} | Vol. 24h (Vol/MCap) | {fmt_usd(vol24)} ({fmt_pct((vol24 / mcap * 100) if (vol24 and mcap) else None, signo=False)}) |")
    out.append(f"| Var. 7d / 30d / 1a | {fmt_pct(_a_float(md.get('price_change_percentage_7d')))} / {fmt_pct(_a_float(md.get('price_change_percentage_30d')))} / {fmt_pct(_a_float(md.get('price_change_percentage_1y')))} | P/Fees (MCap / FDV) | {_mult(mcap, fees_an)} / {_mult(fdv, fees_an)} |")
    out.append(f"| P/Rev (MCap / FDV) | {_mult(mcap, rev_an)} / {_mult(fdv, rev_an)} | P/HoldersRev (MCap / FDV) | {_mult(mcap, hrev_an)} / {_mult(fdv, hrev_an)} |")
    if cg.get("platforms"):
        plats = [f"{k}: `{v[:10]}…`" for k, v in list(cg["platforms"].items())[:5] if v]
        if plats:
            out.append(f"\n- **Contratos principales:** {', '.join(plats)}")
    if top_ex:
        out.append("\n**Profundidad de mercado (top venues por volumen reportado CoinGecko):**")
        out.append(" · ".join(f"{ex} ({fmt_usd(v)})" for ex, v in top_ex))
    out.append("")

    # Sección 2: Tracción On-Chain (TVL, Fees, Revenue, Yields)
    out.append("## 2. Tracción orgánica e ingresos reales on-chain (DeFiLlama)\n")
    if tvl_total_actual > 0 or tvl_det:
        def _chg_tvl(base):
            return fmt_pct(((tvl_total_actual / base) - 1) * 100) if (base and base > 0 and tvl_total_actual > 0) else "s/d"
        out.append(
            f"- **TVL actual:** **{fmt_usd(tvl_total_actual)}** · Pico histórico: {fmt_usd(tvl_det.get('peak'))} ({tvl_det.get('peak_date', 's/d')}) · "
            f"Var.: 7d {_chg_tvl(tvl_det.get('t7'))} · 30d {_chg_tvl(tvl_det.get('t30'))} · 90d {_chg_tvl(tvl_det.get('t90'))} · 1a {_chg_tvl(tvl_det.get('t365'))}"
        )
        chains = [(k, _a_float(v) or 0) for k, v in (tvl_det.get("chains") or {}).items() if (_a_float(v) or 0) > 10_000 and "-" not in k and k.lower() not in ("staking", "borrowed", "pool2", "vesting")]
        if chains:
            chains.sort(key=lambda x: -x[1])
            out.append("- **Cadenas principales:** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in chains[:8]))
    else:
        out.append("- **TVL:** $0 o no aplicable / no indexado en DeFiLlama.")

    if metricas_llama:
        out.append("\n| Métrica | 30d | 30d prev. (MoM) | 90d | 365d | Run-rate (30d×12) | Slugs |")
        out.append("|---|---:|---:|---:|---:|---:|---|")
        for dtype, eti in [
            ("dailyFees", "Fees"),
            ("dailyRevenue", "Revenue (Protocolo)"),
            ("dailyHoldersRevenue", "Holders Revenue (captura)"),
            ("dailySupplySideRevenue", "Supply-Side Revenue"),
            ("dailyBribesRevenue", "Bribes Revenue"),
        ]:
            m = metricas_llama.get(dtype)
            if not m:
                continue
            out.append(
                f"| {eti} | {fmt_usd(m['d30'])} | {fmt_usd(m['d30_prev'])} ({fmt_pct(m['mom_pct'])}) | "
                f"{fmt_usd(m['d90'])} | {fmt_usd(m['d365'])} | {fmt_usd(m['anual_30d'])} | `{','.join(m['slugs'])}` |"
            )
        if fees_an and rev_an:
            out.append(f"\n- **Take Rate (Rev/Fees 30d):** {fmt_pct((rev_an / fees_an) * 100, signo=False)} · **Captura token (HoldersRev/Rev 30d):** {fmt_pct((hrev_an / rev_an) * 100, signo=False) if hrev_an is not None else '0.0% / no indexada'}")

        # Histórico mensual últimos 12 meses (Fees vs Revenue vs HoldersRev)
        meses_set = set()
        for dt in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue"):
            if dt in metricas_llama:
                meses_set.update(k for k, _ in metricas_llama[dt]["mensual"])
        if meses_set:
            out.append("\n**Serie mensual (últimos 12 meses):**\n")
            out.append("| Mes | Fees | Revenue | Holders Rev. |")
            out.append("|---|---:|---:|---:|")
            map_f = dict(metricas_llama.get("dailyFees", {}).get("mensual", []))
            map_r = dict(metricas_llama.get("dailyRevenue", {}).get("mensual", []))
            map_h = dict(metricas_llama.get("dailyHoldersRevenue", {}).get("mensual", []))
            for mes in sorted(meses_set, reverse=True)[:12]:
                out.append(f"| {mes} | {fmt_usd(map_f.get(mes))} | {fmt_usd(map_r.get(mes))} | {fmt_usd(map_h.get(mes))} |")
    else:
        out.append("_Sin series históricas de Fees/Revenue en DeFiLlama._")

    if top_pools:
        out.append("\n**Top pools por TVL (APY base orgánico vs. APY reward subvencionado):**\n")
        out.append("| Cadena | Pool | TVL | APY Base | APY Reward | Total |")
        out.append("|---|---|---:|---:|---:|---:|")
        for pl in top_pools:
            out.append(
                f"| {pl.get('chain', 's/d')} | {limpiar_celda(pl.get('symbol', 's/d'))} | {fmt_usd(pl.get('tvlUsd'))} | "
                f"{fmt_pct(pl.get('apyBase'), signo=False)} | {fmt_pct(pl.get('apyReward'), signo=False)} | {fmt_pct(pl.get('apy'), signo=False)} |"
            )
    out.append("")

    # Sección 3: Tesorería, Hacks y Rondas VC
    out.append("## 3. Solvencia: tesorería, historial de hacks y rondas VC\n")
    if treasury_info:
        out.append("- **Tesorería (DeFiLlama):** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in treasury_info[:8]))
    else:
        out.append("- **Tesorería (DeFiLlama):** no disponible en endpoint gratuito.")

    if hacks_match:
        out.append("\n**Historial de hacks / exploits:**")
        for h in sorted(hacks_match, key=lambda x: x.get("date") or 0, reverse=True)[:10]:
            f_h = dt_utc_desde_ts(h.get("date")).strftime("%Y-%m-%d") if h.get("date") else "s/d"
            out.append(f"- {f_h} · **{h.get('name')}** · Pérdida: **{fmt_usd(h.get('amount'))}** · Técnica: {h.get('technique', 's/d')} · Devuelto: {fmt_usd(h.get('returnedFunds'))}")
    else:
        out.append("- **Hacks en registro DeFiLlama:** ninguno coincidente.")

    if raises_match:
        out.append("\n**Rondas de financiación VC (riesgo de *overhang* / *unlocks*):**")
        for rv in sorted(raises_match, key=lambda x: x.get("date") or 0, reverse=True)[:10]:
            f_r = dt_utc_desde_ts(rv.get("date")).strftime("%Y-%m-%d") if rv.get("date") else "s/d"
            amt = f"${rv.get('amount')}M" if rv.get("amount") is not None else "s/d"
            val = f"${rv.get('valuation')}M" if rv.get("valuation") else "s/d"
            leads = ", ".join(rv.get("leadInvestors") or []) or "s/d"
            out.append(f"- {f_r} · {rv.get('round', 's/d')} · Importe: **{amt}** · Val.: {val} · Lead(s): {leads}")
    else:
        out.append("- **Rondas VC en DeFiLlama:** " + ("no disponible en endpoint gratuito." if raises_de_pago else "ninguna coincidente."))
    out.append("")

    # Sección 4: Código y desarrollo (GitHub)
    out.append(f"## 4. Actividad real de desarrollo — GitHub ({dias} días)\n")
    if gh_det:
        out.append("| Repo | Stars | Lenguaje | Últ. push | Commits | Issues | Releases recientes |")
        out.append("|---|---:|---|---|---:|---:|---|")
        for d in gh_det:
            rels = ", ".join(d["releases"]) if d["releases"] else "—"
            out.append(f"| `{d['repo']}` | {d['stars']} | {d['lang']} | {d['pushed']} | {d['commits_win']} | {d['issues']} | {rels} |")
            if d["ult_msg"]:
                out.append(f"  _Último commit `{d['repo']}`:_ {limpiar_celda(d['ult_msg'])}")
    else:
        if "GitHub: límite de API alcanzado" in errores:
            out.append("_No se pudo consultar GitHub: límite de API alcanzado._")
        elif orgs_gh or repos_gh:
            out.append("_Hay repositorios enlazados, pero GitHub no devolvió datos._")
        else:
            out.append("_El protocolo no tiene repositorios públicos enlazados._")
    out.append("")

    # Sección 5: Gobernanza (Snapshot)
    out.append("## 5. Gobernanza y concentración de voto (Snapshot)\n")
    if spaces_sn:
        out.append("- **Espacio(s) detectado(s):** " + " · ".join(f"`{s['id']}` ({s.get('followersCount', 0)} seg., {s.get('proposalsCount', 0)} prop.)" for s in spaces_sn))
        if conc_sn:
            out.append(
                f"- **Concentración en última propuesta cerrada** (*\"{limpiar_celda(conc_sn['titulo'][:70])}\"* · {conc_sn['n_voters']} votantes): "
                f"Top 1 ballena **{conc_sn['top1_pct']:.1f}%** · Top 3 **{conc_sn['top3_pct']:.1f}%** · Top 10 **{conc_sn['top10_pct']:.1f}%** del VP total."
            )
        if props_sn:
            out.append("\n| Fecha | Estado | Título | Banderas | VP Total | Votantes |")
            out.append("|---|---|---|---|---:|---:|")
            for p in props_sn:
                f_p = dt_utc_desde_ts(p.get("start")).strftime("%Y-%m-%d") if p.get("start") else "s/d"
                b_gob = ", ".join(escanear_banderas((p.get("title") or "") + " " + (p.get("body") or "")[:1200], PATRON_BANDERAS_GOB)) or "—"
                out.append(f"| {f_p} | {p.get('state', 's/d')} | [{limpiar_celda((p.get('title') or '')[:80])}]({p.get('link') or ''}) | {b_gob} | {fmt_usd(p.get('scores_total')).replace('$', '')} | {p.get('votes', 0)} |")
    else:
        out.append("_Sin espacio Snapshot detectado (puede usar gobernanza on-chain propia tipo Tally/Aragon/Forum)._")
    out.append("")

    # Sección 6: Noticias filtradas
    out.append("## 6. Titulares recientes filtrados (45 días)\n")
    if noticias:
        for n in noticias:
            out.append(f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*")
    else:
        out.append("_Sin noticias relevantes tras filtro de ruido._")
    out.append("")

    # Sección 7: Qué queda fuera
    out.append("## 7. Nota de cobertura manual\n")
    out.append("- Calendario exacto de *unlocks* futuros tras muro de pago/Cloudflare (Tokenomist) o discusiones de foros propios (Discourse/Tally) no siempre están en API pública; revisar solo si MCap/FDV < 75% o si hubo rondas VC recientes.")

    if errores:
        out.append("\n## Avisos técnicos\n")
        out.extend(f"- {e}" for e in errores)

    texto_final = recortar_limpio("\n".join(out).rstrip() + "\n", MAX_CHARS_DOSSIER)
    stats = {
        "nombre": f"{nombre_final} ({sym_cg})",
        "precio": fmt_px(precio),
        "mcap": fmt_usd(mcap),
        "fdv_ratio": fmt_pct(ratio_ov, signo=False),
        "fees_an": fmt_usd(fees_an),
        "tier1": f"BN:{'Sí' if en_bn else 'No'} / CB:{'Sí' if en_cb else 'No'}",
        "clasif": clasif_resumen,
        "errores": len(errores),
    }
    return texto_final, f"dossier_ONCHAIN_{slug_seguro(sym_cg or objetivo)}_{hoy.isoformat()}.md", stats


# ─── ENVÍO TELEGRAM (MULTIPART SENDDOCUMENT 100% STDLIB) ─────────────────────
# ─── CARRIL INTERNACIONAL (emisores fuera de SEC EDGAR) ───────────────────────
SUFIJOS_INTL = re.compile(r"\.(NS|BO|T|L|DE|PA|HK|TO|AX|KS|KQ|SS|SZ|MI|MC|SW|ST|OL|CO|HE|SA|MX|TW|SI|AS|BR)$", re.I)
ALIAS_INTL = {"AZAD": "AZAD.NS", "PEPTIDREAM": "4587.T"}


def _es_token_registrado(ticker):
    try:
        datos = json.loads(Path("datos/registro_clasificacion.json").read_text(encoding="utf-8"))
        return any(a.get("carril") == "C" and str(a.get("ticker", "")).upper() == ticker for a in datos.get("activos", []))
    except (OSError, ValueError):
        return False


def resolver_carril(carril, objetivo):
    """(carril, objetivo). Los sufijos de bolsa de Yahoo y los alias conocidos van a INTL."""
    obj = objetivo.strip()
    if carril != "ONCHAIN" and (SUFIJOS_INTL.search(obj) or obj.upper() in ALIAS_INTL):
        return "INTL", ALIAS_INTL.get(obj.upper(), obj.upper())
    if carril == "INTL":
        return "INTL", obj.upper()
    if carril in ("SEC", "AUTO") and _es_token_registrado(obj.upper()):
        print(f"[AVISO] {obj.upper()} es un token en tu registro: se usa el carril ONCHAIN.")
        return "ONCHAIN", obj
    return ("SEC" if carril == "AUTO" else carril), obj


def _foto_yahoo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=1y&interval=1d"
    try:
        meta = get_json(url, pausa=0.3)["chart"]["result"][0]["meta"]
    except Exception:
        return None
    if not meta.get("regularMarketPrice"):
        return None
    info = {}
    try:
        import yfinance as yf  # opcional
        info = yf.Ticker(ticker).info or {}
    except Exception:
        pass
    return {"meta": meta, "info": info}


def generar_dossier_intl(ticker, dias=90):
    hoy = date.today()
    foto = _foto_yahoo(ticker)
    if not foto:
        raise RuntimeError(f"'{ticker}' no está en SEC EDGAR ni se resuelve en Yahoo. "
                           "Pasa el ticker con sufijo de bolsa, p. ej. AZAD.NS o 4587.T.")
    meta, info = foto["meta"], foto["info"]
    nombre = meta.get("longName") or info.get("longName") or meta.get("shortName") or ticker
    moneda = meta.get("currency") or "s/d"

    def num(v):
        return f"{v:,.2f}" if isinstance(v, (int, float)) else "s/d"

    base = ticker.split(".")[0]
    nombre_alias = next((k for k, v in ALIAS_INTL.items() if v == ticker), base)
    clasif = cargar_clasificacion_local(nombre_alias, ticker, base)
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    mcap = info.get("marketCap")
    out = [f"# Dossier Internacional — {nombre} ({ticker})",
           f"_Generado automáticamente el {hoy.isoformat()} · Carril INTL (fuera de SEC EDGAR) · v{VERSION}_", ""]
    if clasif_linea:
        out += [clasif_linea, ""]
    out += ["## 1. Foto de mercado (Yahoo Finance, orientativa)", "",
            "| Dato | Valor |", "|---|---:|",
            f"| Bolsa | {meta.get('fullExchangeName') or meta.get('exchangeName') or 's/d'} |",
            f"| Precio | {num(meta.get('regularMarketPrice'))} {moneda} |",
            f"| Capitalización | {num(mcap / 1e6) + ' M ' + moneda if mcap else 's/d'} |",
            f"| Rango 52 semanas | {num(meta.get('fiftyTwoWeekLow'))} – {num(meta.get('fiftyTwoWeekHigh'))} |",
            f"| Volumen del día | {num(meta.get('regularMarketVolume'))} |",
            f"| PER (últimos 12 meses) | {num(info.get('trailingPE'))} |",
            f"| Precio / ventas | {num(info.get('priceToSalesTrailing12Months'))} |",
            f"| Precio / valor contable | {num(info.get('priceToBook'))} |", ""]
    out += ["## 2. Titulares recientes filtrados (45 días)", ""]
    noticias = _cargar_noticias_gnews(f'"{nombre}" (contract OR agreement OR partnership OR results OR investment)', dias=45, limite=10)
    out += [f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*" for n in noticias] or ["_Sin titulares relevantes._"]
    out += ["", "## 3. Cobertura manual obligatoria", "",
            "Emisor **fuera de SEC EDGAR**: este dossier no incluye estados financieros, deuda, dilución ni contratos.",
            "Revisa las cuentas y comunicados oficiales en su bolsa local (NSE/BSE, TDnet/EDINET) y en su web de inversores."]
    stats = {"nombre": nombre, "clasif": clasif_resumen, "precio": f"{num(meta.get('regularMarketPrice'))} {moneda}"}
    return "\n".join(out) + "\n", f"dossier_INTL_{slug_seguro(ticker)}_{hoy.isoformat()}.md", stats


def construir_multipart_telegram(chat_id, caption, filename, file_bytes, content_type="text/markdown; charset=utf-8"):
    boundary = f"----DossierBoundary{uuid.uuid4().hex}"
    partes = []

    def _campo(nombre, valor):
        partes.append(f"--{boundary}\r\n".encode("utf-8"))
        partes.append(f'Content-Disposition: form-data; name="{nombre}"\r\n\r\n'.encode("utf-8"))
        partes.append(str(valor).encode("utf-8"))
        partes.append(b"\r\n")

    _campo("chat_id", chat_id)
    if caption:
        _campo("caption", caption[:1020])

    partes.append(f"--{boundary}\r\n".encode("utf-8"))
    partes.append(
        f'Content-Disposition: form-data; name="document"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
    )
    partes.append(file_bytes)
    partes.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={boundary}"


def enviar_telegram_documento(ruta_archivo, caption):
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat:
        print("[INFO] TELEGRAM_TOKEN/TELEGRAM_CHAT_ID no definidos; se omite envío a Telegram.")
        return False

    nombre_envio = ruta_archivo.name
    datos_bytes = ruta_archivo.read_bytes()
    ctype = "text/markdown; charset=utf-8"

    if len(datos_bytes) > TELEGRAM_MAX_BYTES:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(ruta_archivo.name, datos_bytes)
        datos_bytes = buf.getvalue()
        nombre_envio = ruta_archivo.stem + ".zip"
        ctype = "application/zip"

    body, content_type = construir_multipart_telegram(chat, caption, nombre_envio, datos_bytes, ctype)
    url = f"https://api.telegram.org/bot{token}/sendDocument"
    try:
        descargar_bytes(url, headers={"Content-Type": content_type}, data=body, pausa=0.0, reintentos=2, timeout=60)
        print(f"[OK] Dossier enviado a Telegram ({nombre_envio}, {len(datos_bytes):,} bytes).")
        return True
    except Exception as e:
        print(f"[AVISO] Error enviando documento a Telegram: {e}")
        # Respaldo mensaje de texto
        try:
            payload = urllib.parse.urlencode({"chat_id": chat, "text": f"{caption}\n(Fallo sendDocument: {e}. Descárgalo desde GitHub Actions Artifacts.)"}).encode("utf-8")
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", payload, timeout=25)
        except Exception:
            pass
        return False


# ─── PUNTO DE ENTRADA ─────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Generador de Dossier de Auditoría (SEC / ONCHAIN)")
    p.add_argument("--carril", default=os.getenv("CARRIL", "SEC"), choices=["SEC", "ONCHAIN", "INTL", "AUTO", "sec", "onchain", "intl", "auto"])
    p.add_argument("--objetivo", default=os.getenv("OBJETIVO", ""), help="Ticker SEC o ticker/slug On-Chain")
    p.add_argument("--dias", type=int, default=int(os.getenv("DIAS") or 90), help="Ventana de días")
    p.add_argument("--incluir-10k", action="store_true", default=es_booleano_true(os.getenv("INCLUIR_10K")))
    p.add_argument("--no-telegram", action="store_true", default=False)
    return p.parse_args()


def main():
    args = parse_args()
    carril = args.carril.strip().upper()
    objetivo = args.objetivo.strip()
    if not objetivo:
        raise SystemExit("ERROR: Falta 'objetivo' (ticker SEC o ticker/slug On-Chain).")
    dias = max(7, min(365, args.dias))
    enviar_tg = (not args.no_telegram) and es_booleano_true(os.getenv("ENVIAR_TELEGRAM", "true"))

    t0 = time.time()
    carril, objetivo = resolver_carril(carril, objetivo)
    if carril == "SEC":
        try:
            contenido, nombre_arch, stats = generar_dossier_sec(objetivo, dias=dias, incluir_10k=args.incluir_10k)
        except RuntimeError as e:
            if "no encontrado en SEC" not in str(e):
                raise
            carril = "INTL"
    if carril == "SEC":
        linea_cl = f"Registro: {stats['clasif']}\n" if stats.get("clasif") else ""
        caption = (
            f"Dossier SEC — {stats['nombre']}\n"
            f"{linea_cl}"
            f"Precio: {stats['precio']} · Cap: {stats['mcap']}\n"
            f"Periódico: {stats['periodico']} · 8-K/6-K: {stats['n_8k']} · Form 4: {stats['n_f4']}\n"
            f"Avisos: {stats['errores']} · Sube este .md para auditar."
        )
    elif carril == "INTL":
        contenido, nombre_arch, stats = generar_dossier_intl(objetivo, dias=dias)
        caption = f"Dossier Internacional — {stats['nombre']}\nPrecio: {stats['precio']}\nSin estados financieros: revisar en su bolsa."
    elif carril == "ONCHAIN":
        contenido, nombre_arch, stats = generar_dossier_onchain(objetivo, dias=dias)
        linea_cl = f"Registro: {stats['clasif']}\n" if stats.get("clasif") else ""
        caption = (
            f"Dossier On-Chain — {stats['nombre']}\n"
            f"{linea_cl}"
            f"Precio: {stats['precio']} · MCap: {stats['mcap']} ({stats['fdv_ratio']} circ.)\n"
            f"Fees an.: {stats['fees_an']} · {stats['tier1']}\n"
            f"Avisos: {stats['errores']} · Sube este .md para auditar."
        )
    else:
        raise SystemExit(f"ERROR: Carril inválido '{carril}' (usa SEC, ONCHAIN, INTL o AUTO).")

    DOSSIERS_DIR.mkdir(parents=True, exist_ok=True)
    ruta_salida = DOSSIERS_DIR / nombre_arch
    ruta_salida.write_text(contenido, encoding="utf-8")
    tam_kb = ruta_salida.stat().st_size / 1024
    dur = time.time() - t0
    print(f"[OK] Generado {ruta_salida} ({tam_kb:,.1f} KB, {len(contenido):,} chars) en {dur:.1f}s.")

    art_name = f"dossier-{carril}-{slug_seguro(objetivo)}-{date.today().isoformat()}"
    escribir_github_output("dossier_path", ruta_salida.as_posix())
    escribir_github_output("artifact_name", art_name)
    escribir_step_summary(
        f"### Dossier generado: `{ruta_salida.name}`\n"
        f"- **Carril:** `{carril}` · **Objetivo:** `{objetivo}` · **Tamaño:** {tam_kb:,.1f} KB ({dur:.1f}s)\n"
        f"- **Resumen:** {caption.replace(chr(10), ' | ')}"
    )

    if enviar_tg:
        enviar_telegram_documento(ruta_salida, caption)


if __name__ == "__main__":
    main()
, '')} |")
        out.append(f"| Rango 52s | {fmt_px(mkt.get('min_52s'))} – {fmt_px(mkt.get('max_52s'))} | Media 50d / 200d | {fmt_px(mkt.get('ma_50'))} / {fmt_px(mkt.get('ma_200'))} |")
        out.append(f"| Short % Float | {fmt_pct(mkt.get('short_pct_float'), signo=False)} | Short Ratio / Beta | {mkt.get('short_ratio') or 's/d'} / {mkt.get('beta') or 's/d'} |")
        out.append(f"| Consenso | {mkt.get('rating') or 's/d'} ({mkt.get('n_analistas') or 0} an.) | Target medio (rango) | {fmt_px(mkt.get('target_mean'))} ({fmt_px(mkt.get('target_low'))}–{fmt_px(mkt.get('target_high'))}) |")
        ev_rev_txt = f"{mkt.get('ev_rev') or 's/d'}×" if mkt.get("multiples_ev_validos") else "NO USAR"
        ev_ebitda_txt = f"{mkt.get('ev_ebitda') or 's/d'}×" if mkt.get("multiples_ev_validos") else "NO USAR"
        out.append(f"| EV/Ventas · EV/EBITDA | {ev_rev_txt} · {ev_ebitda_txt} | P/B · PER fwd | {mkt.get('pb') or 's/d'}× · {mkt.get('pe_fwd') or 's/d'}× |")
        out.append(f"| Empleados | {mkt.get('empleados') or 's/d'} | Web / IR | {mkt.get('web') or 's/d'} · {mkt.get('ir_web') or 's/d'} |")
        out.append(f"- **Control de Market Cap (precio × acciones):** {mkt.get('detalle_mcap', 'NO VERIFICABLE')}")
        out.append(f"- **Control de EV (MCap + deuda − caja):** {mkt.get('detalle_ev', 'NO VERIFICABLE')}")
    elif mkt.get("fuente") == "yahoo_chart_v8":
        out.append(f"- **Precio (respaldo Yahoo v8):** {fmt_px(mkt.get('precio'))} {mkt.get('moneda', '')} · Rango 52s: {fmt_px(mkt.get('min_52s'))}–{fmt_px(mkt.get('max_52s'))} · Media 200d: {fmt_px(mkt.get('ma_200'))} · Var. 1a: {fmt_pct(mkt.get('chg_1y'))}")
    else:
        out.append(f"_Sin datos de mercado ({mkt.get('error', 'sin conexión')})._")
    out.append("")

    # Sección 2: XBRL
    out.append("## 2. Resumen oficial XBRL (verificación rápida)\n")
    out.append(generar_resumen_xbrl(facts, texto_filing=txt_p, filing_date_iso=(ultimo_per["date"] if ultimo_per else ""), avisos=errores))
    out.append("")

    # Sección 3: 8-K / 6-K recientes
    out.append(f"## 3. Eventos materiales recientes — 8-K / 6-K ({len(bloques_8k)} en {dias} días)\n")
    out.append("\n\n---\n\n".join(bloques_8k) if bloques_8k else "_Sin 8-K/6-K en la ventana._")
    out.append("")

    # Sección 4: Último informe periódico (filtrado)
    if ultimo_per and secciones_per:
        out.append(f"## 4. Secciones clave del {ultimo_per['form']} ({ultimo_per['date']})\n")
        for tit, cuerpo in secciones_per:
            out.append(f"### {tit}\n\n{cuerpo}\n")
    if secciones_10k_extra and ultimo_anual:
        out.append(f"## 4b. Notas complementarias del {ultimo_anual['form']} ({ultimo_anual['date']})\n")
        out.append(f"- **URL oficial:** {url_10k_extra}\n")
        for tit, cuerpo in secciones_10k_extra:
            out.append(f"### {tit}\n\n{cuerpo}\n")

    # Sección 5: Form 4 (Insiders)
    out.append("## 5. Insiders — Form 4 (últimos 180 días)\n")
    if txs_f4:
        txs_ventana, txs_tardias = [], []
        for t in txs_f4:
            d_tx = parsear_fecha_iso(t.get("tx_date"))
            if d_tx is None or d_tx >= limite_f4:
                txs_ventana.append(t)
            else:
                txs_tardias.append(t)
        compras = [t for t in txs_ventana if t["code"] == "P"]
        ventas = [t for t in txs_ventana if t["code"] == "S"]
        imp_p = sum(t["valor"] or 0 for t in compras)
        imp_s = sum(t["valor"] or 0 for t in ventas)
        n_f = sum(1 for t in txs_ventana if t["code"] == "F")
        n_g = sum(1 for t in txs_ventana if t["code"] == "G")
        out.append(
            f"- **Resumen:** {len(compras)} compras abiertas (**{fmt_usd(imp_p)}**) · "
            f"{len(ventas)} ventas abiertas (**{fmt_usd(imp_s)}**) · "
            f"Neto mercado abierto: **{fmt_usd(imp_p - imp_s)}** · "
            f"{n_f} retenciones fiscales (`F`) · {n_g} regalos/donaciones (`G`) · {n_deriv_total} tx. derivadas omitidas."
        )
        out.append("\n| Filing | Fecha tx | Insider | Rol | Tipo | Acciones | Precio | Valor | Post-tx | 10b5-1 |")
        out.append("|---|---|---|---|---|---:|---:|---:|---:|---|")
        for t in sorted(txs_ventana, key=lambda x: x["tx_date"], reverse=True)[:45]:
            et_cod = f"{t['code']} ({_CODIGOS_F4.get(t['code'], '')})"
            sh_txt = f"{t['shares']:,.0f}" if t["shares"] is not None else "s/d"
            post_txt = f"{t['post']:,.0f}" if t["post"] is not None else "s/d"
            out.append(
                f"| {t['filing_date']} | {t['tx_date']} | {limpiar_celda(t['owner'])} | {limpiar_celda(t['rol'])} | "
                f"{et_cod} | {sh_txt} | {fmt_px(t['price'])} | {fmt_usd(t['valor'])} | {post_txt} | {'Sí' if t['es_10b51'] else 'No'} |"
            )
        if txs_tardias:
            out.append(
                f"\n_Nota Form 4: {len(txs_tardias)} transacciones reportadas en los últimos 180d "
                "tienen fecha de ejecución (`tx_date`) anterior a la ventana y se excluyen del neto._"
            )
    else:
        out.append(f"_Sin transacciones no derivadas en los {len(f4_list)} Form 4 revisados._")
    out.append("")

    # Sección 6: Propiedad y gobernanza (SC 13D/G y DEF 14A)
    out.append("## 6. Propiedad y gobernanza — SC 13D/13G y DEF 14A (12 meses)\n")
    out.append("\n".join(bloques_13) if bloques_13 else "_Sin SC 13D/13G en los últimos 12 meses._")
    if def14a:
        out.append(f"\n- **Último DEF 14A ({def14a['date']}):** {url_proxy}")
        for idx, ex in enumerate(extractos_proxy, 1):
            out.append(f"\n#### Extracto proxy {idx}\n> {ex}")
    out.append("")

    # Sección 7: Pendientes manuales fuera de EDGAR
    out.append("## 7. Nota de cobertura (qué queda fuera de EDGAR API)\n")
    out.append(
        "- **Presentaciones / decks PDF** de la web de *Investor Relations*"
        + (f" ({mkt.get('ir_web') or mkt.get('web')})" if (mkt.get("ir_web") or mkt.get("web")) else "")
        + " (suelen contener mapas de MW, hojas de ruta y guías visuales no incluidas en EDGAR).\n"
        "- Toda la base oficial de auditoría (10-Q/10-K, 8-K/6-K, EX-99.1, extractos EX-10, Form 4, 13D/G y DEF 14A) ya está incluida arriba."
    )

    if errores:
        out.append("\n## Avisos técnicos\n")
        out.extend(f"- {e}" for e in errores)

    texto_final = recortar_limpio("\n".join(out).rstrip() + "\n", MAX_CHARS_DOSSIER)
    stats = {
        "nombre": f"{nombre} ({ticker})",
        "precio": fmt_px(mkt.get("precio")),
        "mcap": fmt_usd(mkt.get("mcap")),
        "n_8k": len(bloques_8k),
        "n_f4": len(txs_f4),
        "periodico": f"{ultimo_per['form']} {ultimo_per['date']}" if ultimo_per else "ninguno",
        "clasif": clasif_resumen,
        "errores": len(errores),
    }
    return texto_final, f"dossier_SEC_{slug_seguro(ticker)}_{hoy.isoformat()}.md", stats


# ─── CARRIL C (ON-CHAIN: DEFILLAMA + COINGECKO + GITHUB + SNAPSHOT) ──────────
def _agregar_serie_diaria(total_data_chart_lista):
    """Recibe una o varias listas `[[ts, val], ...]` ya filtradas por parentProtocol distinto
    y suma por día UTC. Devuelve dict de ventanas y tabla mensual."""
    por_dia = defaultdict(float)
    for serie in total_data_chart_lista:
        if not serie:
            continue
        for par in serie:
            if not isinstance(par, (list, tuple)) or len(par) < 2:
                continue
            dt = dt_utc_desde_ts(par[0])
            val = _a_float(par[1])
            if dt and val is not None:
                por_dia[dt.date().isoformat()] += val
    if not por_dia:
        return None
    dias_ord = sorted(por_dia.keys())
    hoy_d = date.fromisoformat(dias_ord[-1])

    def _suma_rango(desde_dias, hasta_dias=0):
        ini = (hoy_d - timedelta(days=desde_dias - 1)).isoformat()
        fin = (hoy_d - timedelta(days=hasta_dias)).isoformat()
        return sum(v for k, v in por_dia.items() if ini <= k <= fin)

    d30 = _suma_rango(30, 0)
    d30_prev = _suma_rango(60, 30)
    d90 = _suma_rango(90, 0)
    d365 = _suma_rango(365, 0)
    mom = ((d30 / d30_prev) - 1) * 100 if d30_prev > 0 else None

    mensual = defaultdict(float)
    for k, v in por_dia.items():
        mensual[k[:7]] += v
    meses_ord = sorted(mensual.items(), reverse=True)[:12]
    return {
        "ultimo_dia": dias_ord[-1],
        "d30": d30,
        "d30_prev": d30_prev,
        "mom_pct": mom,
        "d90": d90,
        "d365": d365,
        "anual_30d": d30 * 12,
        "mensual": meses_ord,
    }


def _resolver_slugs_llama(objetivo, protocolos, alias_cfg):
    """Devuelve lista de protocolos coincidentes deduplicando `parentProtocol` según `llama_sumar`."""
    obj_low = objetivo.strip().lower()
    claves = set(k.lower() for k in (alias_cfg.get("llama_keys") or []))
    if not claves:
        claves.add(obj_low)

    por_slug = {(p.get("slug") or "").lower(): p for p in protocolos if p.get("slug")}
    candidatos = []
    # 1. Por alias exactos / slug exacto
    for k in claves:
        if k in por_slug:
            candidatos.append(por_slug[k])
    # 2. Por símbolo o nombre si no hubo alias suficientes
    if not candidatos:
        for p in protocolos:
            sym = (p.get("symbol") or "").lower()
            slg = (p.get("slug") or "").lower()
            nm = (p.get("name") or "").lower()
            gid = (p.get("gecko_id") or "").lower()
            if obj_low in (sym, slg, gid) or (len(obj_low) >= 4 and obj_low == nm):
                candidatos.append(p)
    # 3. Expandir submódulos que compartan parentProtocol
    padres = {p.get("parentProtocol") for p in candidatos if p.get("parentProtocol")}
    if padres:
        for p in protocolos:
            if p.get("parentProtocol") in padres and p not in candidatos:
                candidatos.append(p)

    # Deduplicar por slug y ordenar por TVL descendente
    vistos = set()
    limpios = []
    for p in candidatos:
        sl = (p.get("slug") or "").lower()
        if sl and sl not in vistos:
            vistos.add(sl)
            limpios.append(p)
    limpios.sort(key=lambda x: _a_float(x.get("tvl")) or 0, reverse=True)
    return limpios


def _seleccionar_slugs_sin_doble_conteo(modulos, sumar_distintos=False):
    """Si DeFiLlama ya consolidó submódulos bajo el mismo `parentProtocol`, no duplica."""
    if not modulos:
        return []
    if not sumar_distintos:
        # Priorizar primer submódulo dominante de cada parentProtocol (normalmente 1 solo)
        grupos = {}
        for m in modulos:
            k_can = m.get("parentProtocol") or f"self:{m.get('slug')}"
            if k_can not in grupos:
                grupos[k_can] = m
        return list(grupos.values())[:1]
    # Modo sumar_distintos: 1 entrada representativa por parentProtocol distinto
    grupos = {}
    for m in modulos:
        k_can = m.get("parentProtocol") or f"self:{m.get('slug')}"
        if k_can not in grupos:
            grupos[k_can] = m
    return list(grupos.values())


def _cargar_exchanges_tier1(errores):
    cb_spot, bn_spot = set(), set()
    try:
        prods = get_json("https://api.exchange.coinbase.com/products", pausa=0.2)
        for p in prods:
            if (p.get("status") or "").lower() == "online" and (p.get("base_currency") or ""):
                cb_spot.add(p["base_currency"].upper())
    except Exception as e:
        errores.append(f"Coinbase Exchange API: {e}")
    try:
        info = get_json("https://data-api.binance.vision/api/v3/exchangeInfo?permissions=SPOT", pausa=0.2, max_bytes=12_000_000)
        for s in info.get("symbols") or []:
            if s.get("status") == "TRADING" and s.get("baseAsset"):
                bn_spot.add(s["baseAsset"].upper())
    except Exception as e:
        errores.append(f"Binance Spot API: {e}")
    return cb_spot, bn_spot


def _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low):
    """[(slug de la familia, [submódulos])]. El TVL puede vivir en un slug sin comisiones (p. ej. un puente)."""
    claves = [k.lower() for k in (alias_cfg.get("llama_keys") or [])]
    grupos = []
    for m in (modulos_rep or [{}]):
        padre_id = m.get("parentProtocol") or ""
        padre = padre_id.split("#")[-1] if padre_id else (claves[0] if claves else m.get("slug") or obj_low)
        familia = [x["slug"] for x in modulos if x.get("slug") and padre_id and x.get("parentProtocol") == padre_id]
        if len(modulos_rep) <= 1:
            familia += claves
        familia += [m.get("slug")]
        hijos = [s for s in dict.fromkeys(familia) if s and s != padre]
        if padre not in [g[0] for g in grupos]:
            grupos.append((padre, hijos))
    return grupos


def _consultar_fees(grupos, dtype, pedir):
    """Primero la familia completa; si no existe, suma de submódulos. Sin doble conteo."""
    series, usados, fallos = [], [], []

    def intenta(sl):
        try:
            chart = (pedir(f"https://api.llama.fi/summary/fees/{sl}?dataType={dtype}") or {}).get("totalDataChart") or []
        except urllib.error.HTTPError as e:
            if e.code not in (400, 404):
                fallos.append(f"Fees {sl} ({dtype}): HTTP {e.code}")
            return False
        except Exception as e:
            fallos.append(f"Fees {sl} ({dtype}): {e}")
            return False
        if chart:
            series.append(chart)
            usados.append(sl)
        return bool(chart)

    for padre, hijos in grupos:
        if not intenta(padre):
            for h in hijos:
                intenta(h)
    return series, usados, fallos


def _norm_nombre(s):
    s = re.sub(r"\(.*?\)", "", (s or "").lower())
    s = re.sub(r"\s+v\d+$", "", s.strip())
    return re.sub(r"[^a-z0-9]", "", s)


def _es_del_protocolo(evento, modulos, alias_cfg, nombre):
    """Coincidencia estricta: id de DeFiLlama o nombre exacto, nunca por subcadenas."""
    ids = {str(x.get(k)) for x in modulos for k in ("id", "parentProtocol") if x.get(k)}
    if any(str(evento.get(k)) in ids for k in ("defillamaId", "parentProtocolId") if evento.get(k)):
        return True
    nombres = [nombre, alias_cfg.get("nombre")] + list(alias_cfg.get("llama_keys") or [])
    nombres += [x.get(k) for x in modulos for k in ("name", "slug")]
    validos = {_norm_nombre(n) for n in nombres if n} - {""}
    return _norm_nombre(evento.get("name")) in validos


def _extraer_repos_github(urls_o_orgs):
    """Normaliza URLs de GitHub u orgs en `(orgs, repos)`."""
    orgs, repos = set(), set()
    for raw in urls_o_orgs:
        if not raw:
            continue
        s = str(raw).strip().rstrip("/")
        if s.startswith("https://github.com/") or s.startswith("http://github.com/"):
            partes = urllib.parse.urlparse(s).path.strip("/").split("/")
            if len(partes) >= 2 and partes[0] and partes[1]:
                repos.add(f"{partes[0]}/{partes[1].removesuffix('.git')}")
                orgs.add(partes[0])
            elif len(partes) == 1 and partes[0]:
                orgs.add(partes[0])
        elif "/" in s and " " not in s:
            repos.add(s)
        elif re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}", s):
            orgs.add(s)
    return sorted(orgs), sorted(repos)


def _anotar_limite_github(e, errores):
    aviso = "GitHub: límite de API alcanzado"
    if errores is not None and getattr(e, "code", None) in (403, 429) and aviso not in errores:
        errores.append(aviso)


def _cargar_actividad_github(orgs, repos_extra, dias=90, errores=None):
    token = (os.getenv("GITHUB_TOKEN") or "").strip()
    hdrs = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        hdrs["Authorization"] = f"Bearer {token}"

    limite_dt = datetime.now(timezone.utc) - timedelta(days=dias)
    since_iso = limite_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    repos_meta = {}

    for org in orgs[:3]:
        try:
            data = get_json(f"https://api.github.com/orgs/{org}/repos?sort=pushed&direction=desc&per_page=8", pausa=0.2, headers=hdrs)
            if isinstance(data, list):
                for r in data:
                    if not r.get("archived"):
                        repos_meta[r["full_name"]] = r
        except Exception:
            try:
                data = get_json(f"https://api.github.com/users/{org}/repos?sort=pushed&direction=desc&per_page=8", pausa=0.2, headers=hdrs)
                if isinstance(data, list):
                    for r in data:
                        if not r.get("archived"):
                            repos_meta[r["full_name"]] = r
            except Exception as e:
                _anotar_limite_github(e, errores)
                continue

    for fn in repos_extra[:4]:
        if fn not in repos_meta:
            try:
                r = get_json(f"https://api.github.com/repos/{fn}", pausa=0.2, headers=hdrs)
                if isinstance(r, dict) and r.get("full_name"):
                    repos_meta[r["full_name"]] = r
            except Exception as e:
                _anotar_limite_github(e, errores)
                continue

    ordenados = sorted(repos_meta.values(), key=lambda x: x.get("pushed_at") or "", reverse=True)[:6]
    detalles = []
    for r in ordenados:
        fn = r["full_name"]
        n_commits = "s/d"
        ult_msg = ""
        releases = []
        if len(detalles) < 3:
            try:
                coms = get_json(f"https://api.github.com/repos/{fn}/commits?since={since_iso}&per_page=100", pausa=0.15, headers=hdrs)
                if isinstance(coms, list):
                    n_commits = f"{len(coms)}{'+' if len(coms) >= 100 else ''}"
                    if coms:
                        ult_msg = ((coms[0].get("commit") or {}).get("message") or "").splitlines()[0][:90]
            except Exception:
                pass
            try:
                rels = get_json(f"https://api.github.com/repos/{fn}/releases?per_page=4", pausa=0.15, headers=hdrs)
                if isinstance(rels, list):
                    for rl in rels:
                        releases.append(f"`{rl.get('tag_name')}` ({(rl.get('published_at') or '')[:10]})")
            except Exception:
                pass
        detalles.append({
            "repo": fn,
            "stars": r.get("stargazers_count", 0),
            "lang": r.get("language") or "s/d",
            "pushed": (r.get("pushed_at") or "")[:10],
            "issues": r.get("open_issues_count", 0),
            "commits_win": n_commits,
            "ult_msg": ult_msg,
            "releases": releases,
        })
    return detalles


def _cargar_snapshot(objetivo, nombre_proto, errores, semilla=None):
    if semilla == "":
        return [], [], {}
    url = "https://hub.snapshot.org/graphql"
    if semilla:
        ids = [semilla]
    else:
        bases = [objetivo.lower(), (nombre_proto or "").lower().split()[0] if nombre_proto else ""]
        ids = list(dict.fromkeys(b + s for b in bases if len(b) >= 3 for s in (".eth", "dao.eth", "governance.eth")))
    spaces_encontrados = []
    try:
        res = post_json(
            url,
            {"query": "query($ids: [String]) { spaces(first: 5, where: {id_in: $ids}) { id name followersCount proposalsCount } }",
             "variables": {"ids": ids}},
            pausa=0.25,
        )
        spaces_encontrados = sorted((res.get("data") or {}).get("spaces") or [], key=lambda x: -(x.get("followersCount") or 0))
    except Exception as e:
        errores.append(f"Snapshot: {e}")

    if not spaces_encontrados:
        return [], [], {}

    space_id = spaces_encontrados[0]["id"]
    propuestas = []
    try:
        res_p = post_json(
            url,
            {
                "query": """
                query($sp: String!) {
                  proposals(first: 15, where: {space: $sp}, orderBy: "created", orderDirection: desc) {
                    id title body state start end choices scores scores_total quorum votes link
                  }
                }""",
                "variables": {"sp": space_id},
            },
            pausa=0.25,
        )
        propuestas = ((res_p.get("data") or {}).get("proposals") or [])
    except Exception as e:
        errores.append(f"Snapshot propuestas ({space_id}): {e}")

    # Concentración de voto en la última propuesta cerrada con votos
    conc = {}
    cerrada = next((p for p in propuestas if p.get("state") == "closed" and (_a_float(p.get("scores_total")) or 0) > 0), None)
    if cerrada:
        try:
            res_v = post_json(
                url,
                {
                    "query": """
                    query($pid: String!) {
                      votes(first: 10, where: {proposal: $pid}, orderBy: "vp", orderDirection: desc) {
                        voter vp choice
                      }
                    }""",
                    "variables": {"pid": cerrada["id"]},
                },
                pausa=0.25,
            )
            votos = ((res_v.get("data") or {}).get("votes") or [])
            tot = _a_float(cerrada.get("scores_total")) or 0
            if votos and tot > 0:
                vp_list = [_a_float(v.get("vp")) or 0 for v in votos]
                conc = {
                    "titulo": cerrada.get("title", ""),
                    "total_vp": tot,
                    "n_voters": cerrada.get("votes", 0),
                    "top1_pct": (vp_list[0] / tot) * 100,
                    "top3_pct": (sum(vp_list[:3]) / tot) * 100,
                    "top10_pct": (sum(vp_list[:10]) / tot) * 100,
                    "top_rows": votos[:5],
                }
        except Exception:
            pass
    return spaces_encontrados[:3], propuestas, conc


def _cargar_noticias_gnews(consulta, dias=45, limite=10):
    url = f"https://news.google.com/rss/search?q={urllib.parse.quote(consulta + f' when:{dias}d')}&hl=en-US&gl=US&ceid=US:en"
    items = []
    try:
        xml_b = descargar_bytes(url, pausa=0.2, timeout=20, max_bytes=2_000_000)
        root = ET.fromstring(xml_b)
        for it in root.findall(".//item")[: limite * 2]:
            tit = (it.findtext("title") or "").strip()
            lnk = (it.findtext("link") or "").strip()
            pub = (it.findtext("pubDate") or "").strip()
            src = (it.findtext("source") or "").strip()
            if PATRON_RUIDO_NEWS.search(tit) or PATRON_RUIDO_NEWS.search(src):
                continue
            try:
                f_txt = parsedate_to_datetime(pub).strftime("%Y-%m-%d")
            except Exception:
                f_txt = pub[:16]
            items.append({"titulo": tit, "link": lnk, "fecha": f_txt, "source": src})
    except Exception:
        return []
    return deduplicar_noticias(items)[:limite]


def _evaluar_overhang(mcap, fdv):
    if not mcap or not fdv or fdv <= 0:
        return None, "s/d"
    ratio = (mcap / fdv) * 100
    if ratio < 15:
        return ratio, "🔴⚠️ Overhang extremo / revisar migración (<15%)"
    if ratio < 50:
        return ratio, "🔴 Dilución elevada (<50%)"
    if ratio < 75:
        return ratio, "🟡 Circulante moderado (50–74%)"
    return ratio, "🟢 Limpio (≥75%)"


def generar_dossier_onchain(objetivo, dias=90):
    hoy = date.today()
    errores = []
    obj_up = objetivo.strip().upper()
    obj_low = objetivo.strip().lower()
    alias_cfg = ONCHAIN_ALIASES.get(obj_up, {})
    if not alias_cfg:
        # Buscar coincidencia en aliases por gecko_id o llama_keys
        for k, cfg in ONCHAIN_ALIASES.items():
            if obj_low == cfg.get("gecko_id") or obj_low in (cfg.get("llama_keys") or []):
                alias_cfg = cfg
                obj_up = k
                break

    print(f"[ONCHAIN] Resolviendo {objetivo}...")
    # 1. DeFiLlama /protocols
    protocolos = []
    try:
        protocolos = get_json("https://api.llama.fi/protocols", pausa=0.25, max_bytes=25_000_000)
    except Exception as e:
        errores.append(f"DeFiLlama /protocols: {e}")

    modulos = _resolver_slugs_llama(objetivo, protocolos, alias_cfg) if protocolos else []
    mod_dom = modulos[0] if modulos else {}
    sumar_distintos = bool(alias_cfg.get("llama_sumar", False))
    modulos_rep = _seleccionar_slugs_sin_doble_conteo(modulos, sumar_distintos=sumar_distintos)

    # 2. TVL histórico y desglose por cadenas
    tvl_det = {}
    tvl_total_actual = sum(_a_float(m.get("tvl")) or 0 for m in modulos_rep) if sumar_distintos and len(modulos_rep) > 1 else (_a_float(mod_dom.get("tvl")) or 0)
    if mod_dom.get("slug"):
        try:
            pdet = get_json(f"https://api.llama.fi/protocol/{mod_dom['slug']}", pausa=0.25, max_bytes=12_000_000)
            serie_tvl = pdet.get("tvl") or []
            if serie_tvl:
                tvl_vals = [(_a_float(x.get("totalLiquidityUSD")) or 0, x.get("date")) for x in serie_tvl if isinstance(x, dict)]
                peak_val, peak_ts = max(tvl_vals, key=lambda x: x[0]) if tvl_vals else (0, None)
                def _tvl_hace(d_atras):
                    target_ts = time.time() - d_atras * 86400
                    cand = min(tvl_vals, key=lambda x: abs((x[1] or 0) - target_ts))
                    return cand[0]
                tvl_det = {
                    "peak": peak_val,
                    "peak_date": dt_utc_desde_ts(peak_ts).strftime("%Y-%m-%d") if peak_ts else "s/d",
                    "t7": _tvl_hace(7),
                    "t30": _tvl_hace(30),
                    "t90": _tvl_hace(90),
                    "t365": _tvl_hace(365),
                    "chains": pdet.get("currentChainTvls") or {},
                    "audits": pdet.get("audit_links") or [],
                    "url": pdet.get("url") or "",
                    "twitter": pdet.get("twitter") or "",
                    "github": pdet.get("github") or [],
                }
        except Exception as e:
            errores.append(f"DeFiLlama /protocol/{mod_dom['slug']}: {e}")

    # 3. Fees / Revenue / HoldersRevenue / SupplySideRevenue / Bribes
    metricas_llama = {}
    grupos_fees = _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low)
    for dtype in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue", "dailySupplySideRevenue", "dailyBribesRevenue"):
        series_ok, usados, fallos = _consultar_fees(grupos_fees, dtype, lambda u: get_json(u, pausa=0.25, timeout=30))
        if dtype != "dailyBribesRevenue":
            errores.extend(fallos)
        agg = _agregar_serie_diaria(series_ok)
        if agg:
            agg["slugs"] = usados
            metricas_llama[dtype] = agg
    slugs_usados_fees = metricas_llama.get("dailyFees", {}).get("slugs") or []
    if not slugs_usados_fees:
        errores.append(f"Sin serie de comisiones en DeFiLlama (probados: {', '.join(g[0] for g in grupos_fees)})")

    # 4. Tesorería
    treasury_info = []
    if mod_dom.get("slug"):
        try:
            tj = get_json(f"https://api.llama.fi/treasury/{mod_dom['slug']}", pausa=0.25)
            ctvls = tj.get("currentChainTvls") or {}
            for k, v in sorted(ctvls.items(), key=lambda x: -(_a_float(x[1]) or 0)):
                if (_a_float(v) or 0) > 1_000:
                    treasury_info.append((k, _a_float(v)))
        except Exception:
            pass

    # 5. Hacks y Raises en DeFiLlama
    nombre_match = alias_cfg.get("nombre") or mod_dom.get("name") or objetivo
    hacks_match = []
    try:
        hacks = get_json("https://api.llama.fi/hacks", pausa=0.25)
        hacks_match = [h for h in hacks if _es_del_protocolo(h, modulos, alias_cfg, nombre_match)]
    except Exception as e:
        errores.append(f"DeFiLlama /hacks: {e}")

    raises_match, raises_de_pago = [], False
    try:
        rj = get_json("https://api.llama.fi/raises", pausa=0.25)
        raises_match = [rv for rv in (rj.get("raises") or []) if _es_del_protocolo(rv, modulos, alias_cfg, nombre_match)]
    except urllib.error.HTTPError as e:
        if e.code == 402:
            raises_de_pago = True
        else:
            errores.append(f"DeFiLlama /raises: {e}")
    except Exception as e:
        errores.append(f"DeFiLlama /raises: {e}")

    # 6. Stablecoins macro y stable propia
    macro_stables_txt = "s/d"
    stable_propias = []
    try:
        sj = get_json("https://stablecoins.llama.fi/stablecoins?includePrices=true", pausa=0.25, max_bytes=12_000_000)
        pegs = sj.get("peggedAssets") or []
        tot_s = sum(_a_float((p.get("circulating") or {}).get("peggedUSD")) or 0 for p in pegs)
        macro_stables_txt = fmt_usd(tot_s)
        ssyms = {x.upper() for x in (alias_cfg.get("stable_syms") or [])}
        if ssyms:
            for p in pegs:
                if (p.get("symbol") or "").upper() in ssyms:
                    circ = _a_float((p.get("circulating") or {}).get("peggedUSD")) or 0
                    c_m = _a_float((p.get("circulatingPrevMonth") or {}).get("peggedUSD")) or 0
                    chg_m = ((circ / c_m) - 1) * 100 if c_m > 0 else None
                    stable_propias.append(f"{p.get('symbol')}: {fmt_usd(circ)} ({fmt_pct(chg_m)} 30d)")
    except Exception as e:
        errores.append(f"DeFiLlama stablecoins: {e}")

    # 7. Yields (APY base orgánico vs. APY reward subvencionado)
    top_pools = []
    if mod_dom.get("slug"):
        try:
            yj = get_json("https://yields.llama.fi/pools", pausa=0.25, timeout=35, max_bytes=MAX_BYTES_YIELD)
            slugs_match = {m["slug"].lower() for m in modulos_rep} if modulos_rep else {mod_dom["slug"].lower()}
            for pool in (yj.get("data") or []):
                if (pool.get("project") or "").lower() in slugs_match:
                    top_pools.append(pool)
            top_pools.sort(key=lambda x: _a_float(x.get("tvlUsd")) or 0, reverse=True)
            top_pools = top_pools[:10]
        except Exception:
            pass

    # 8. CoinGecko completo
    gecko_id = alias_cfg.get("gecko_id") or mod_dom.get("gecko_id")
    if not gecko_id:
        try:
            sr = get_json(f"https://api.coingecko.com/api/v3/search?query={urllib.parse.quote(objetivo)}", pausa=0.4)
            coins = sr.get("coins") or []
            if coins:
                # Preferir coincidencia exacta en símbolo o id
                exact = next((c for c in coins if (c.get("symbol") or "").lower() == obj_low or (c.get("id") or "").lower() == obj_low), coins[0])
                gecko_id = exact.get("id")
        except Exception as e:
            errores.append(f"CoinGecko search: {e}")

    cg = {}
    if gecko_id:
        try:
            cg = get_json(
                f"https://api.coingecko.com/api/v3/coins/{gecko_id}?localization=false&tickers=true&market_data=true&community_data=true&developer_data=true&sparkline=false",
                pausa=0.5,
            )
        except Exception as e:
            errores.append(f"CoinGecko /coins/{gecko_id}: {e}")

    md = cg.get("market_data") or {}
    sym_cg = (cg.get("symbol") or mod_dom.get("symbol") or obj_up).upper()
    mcap = _a_float((md.get("market_cap") or {}).get("usd"))
    fdv = _a_float((md.get("fully_diluted_valuation") or {}).get("usd"))
    precio = _a_float((md.get("current_price") or {}).get("usd"))
    vol24 = _a_float((md.get("total_volume") or {}).get("usd"))
    circ_sup = _a_float(md.get("circulating_supply"))
    tot_sup = _a_float(md.get("total_supply"))
    max_sup = _a_float(md.get("max_supply"))
    ratio_ov, eti_ov = _evaluar_overhang(mcap, fdv)

    # Exchanges y liquidez Spot Tier-1
    cb_spot, bn_spot = _cargar_exchanges_tier1(errores)
    en_cb = sym_cg in cb_spot if cb_spot else None
    en_bn = sym_cg in bn_spot if bn_spot else None
    ex_vol = defaultdict(float)
    for tk in (cg.get("tickers") or []):
        if tk.get("is_stale") or tk.get("is_anomaly"):
            continue
        mkt_nm = ((tk.get("market") or {}).get("name") or "s/d")
        v_usd = _a_float((tk.get("converted_volume") or {}).get("usd")) or 0
        ex_vol[mkt_nm] += v_usd
    top_ex = sorted(ex_vol.items(), key=lambda x: -x[1])[:12]

    # 9. GitHub (descubre orgs/repos de DeFiLlama + CoinGecko)
    fuentes_gh = list(tvl_det.get("github") or []) + list(mod_dom.get("github") or [])
    fuentes_gh += list(((cg.get("links") or {}).get("repos_url") or {}).get("github") or [])
    orgs_gh, repos_gh = _extraer_repos_github(fuentes_gh)
    repos_semilla = list(alias_cfg.get("github") or [])
    repos_gh = repos_semilla + [r for r in repos_gh if r not in repos_semilla]
    gh_det = _cargar_actividad_github(orgs_gh, repos_gh, dias=dias, errores=errores) if (orgs_gh or repos_gh) else []

    # 10. Snapshot gobernanza
    spaces_sn, props_sn, conc_sn = _cargar_snapshot(objetivo, cg.get("name") or mod_dom.get("name") or "", errores, alias_cfg.get("snapshot"))

    # 11. Noticias crypto filtradas
    nom_news = cg.get("name") or mod_dom.get("name") or objetivo
    noticias = _cargar_noticias_gnews(
        f'"{nom_news}" (crypto OR DeFi OR protocol OR token OR governance OR hack OR unlock OR Binance OR Coinbase OR listing)',
        dias=45,
        limite=8,
    )

    # ─── ENSAMBLAJE MARKDOWN ON-CHAIN ─────────────────────────────────────────
    nombre_final = alias_cfg.get("nombre") or cg.get("name") or mod_dom.get("name") or obj_up
    out = [
        f"# Dossier de Auditoría On-Chain — {nombre_final} ({sym_cg})",
        f"_Generado automáticamente el {hoy.isoformat()} · Carril C (Protocolos On-Chain) · TVL: `{mod_dom.get('slug', 's/d')}` · Comisiones/ingresos: `{', '.join(slugs_usados_fees) or 's/d'}` · CoinGecko: `{gecko_id or 's/d'}` · v{VERSION}_",
        f"- **Macro Stablecoins (DeFiLlama):** {macro_stables_txt}" + (f" · Stable(s) propia(s): {', '.join(stable_propias)}" if stable_propias else ""),
        f"- **Listados Tier-1 Spot en vivo:** Coinbase Spot: **{'SÍ' if en_cb else ('NO' if en_cb is False else 's/d')}** · Binance Spot: **{'SÍ' if en_bn else ('NO' if en_bn is False else 's/d')}**",
    ]
    if len(modulos_rep) > 1:
        out.append(f"- **Agregación DeFiLlama aplicada (parentProtocols distintos):** {', '.join(m['slug'] for m in modulos_rep)}")
    clasif = cargar_clasificacion_local(sym_cg, obj_up, objetivo, gecko_id, mod_dom.get("slug"))
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    if clasif_linea:
        out.append(clasif_linea)
    if tvl_det.get("url") or tvl_det.get("audits"):
        out.append(f"- **Web:** {tvl_det.get('url') or 's/d'} · **Auditorías enlazadas:** {len(tvl_det.get('audits') or [])}")
    out.append("")

    # Sección 1: Tokenomics y Valoración
    out.append("## 1. Tokenomics, liquidez y múltiplos (CoinGecko + DeFiLlama)\n")
    fees_an = metricas_llama.get("dailyFees", {}).get("anual_30d")
    rev_an = metricas_llama.get("dailyRevenue", {}).get("anual_30d")
    hrev_an = metricas_llama.get("dailyHoldersRevenue", {}).get("anual_30d")

    def _mult(num, den):
        if num and den and den > 0:
            return f"{num / den:.1f}×"
        return "s/d"

    out.append("| Métrica | Valor | Métrica | Valor |")
    out.append("|---|---:|---|---:|")
    out.append(f"| Precio | {fmt_px(precio)} | ATH / caída | {fmt_px(_a_float((md.get('ath') or {}).get('usd')))} ({fmt_pct(_a_float((md.get('ath_change_percentage') or {}).get('usd')), signo=False)}) |")
    out.append(f"| MCap | {fmt_usd(mcap)} | FDV | {fmt_usd(fdv)} |")
    out.append(f"| MCap / FDV | {fmt_pct(ratio_ov, signo=False)} | Semáforo | {eti_ov} |")
    out.append(f"| Circ. / Total / Max | {fmt_usd(circ_sup).replace('$', '')} / {fmt_usd(tot_sup).replace('$', '')} / {fmt_usd(max_sup).replace('$', '')} | Vol. 24h (Vol/MCap) | {fmt_usd(vol24)} ({fmt_pct((vol24 / mcap * 100) if (vol24 and mcap) else None, signo=False)}) |")
    out.append(f"| Var. 7d / 30d / 1a | {fmt_pct(_a_float(md.get('price_change_percentage_7d')))} / {fmt_pct(_a_float(md.get('price_change_percentage_30d')))} / {fmt_pct(_a_float(md.get('price_change_percentage_1y')))} | P/Fees (MCap / FDV) | {_mult(mcap, fees_an)} / {_mult(fdv, fees_an)} |")
    out.append(f"| P/Rev (MCap / FDV) | {_mult(mcap, rev_an)} / {_mult(fdv, rev_an)} | P/HoldersRev (MCap / FDV) | {_mult(mcap, hrev_an)} / {_mult(fdv, hrev_an)} |")
    if cg.get("platforms"):
        plats = [f"{k}: `{v[:10]}…`" for k, v in list(cg["platforms"].items())[:5] if v]
        if plats:
            out.append(f"\n- **Contratos principales:** {', '.join(plats)}")
    if top_ex:
        out.append("\n**Profundidad de mercado (top venues por volumen reportado CoinGecko):**")
        out.append(" · ".join(f"{ex} ({fmt_usd(v)})" for ex, v in top_ex))
    out.append("")

    # Sección 2: Tracción On-Chain (TVL, Fees, Revenue, Yields)
    out.append("## 2. Tracción orgánica e ingresos reales on-chain (DeFiLlama)\n")
    if tvl_total_actual > 0 or tvl_det:
        def _chg_tvl(base):
            return fmt_pct(((tvl_total_actual / base) - 1) * 100) if (base and base > 0 and tvl_total_actual > 0) else "s/d"
        out.append(
            f"- **TVL actual:** **{fmt_usd(tvl_total_actual)}** · Pico histórico: {fmt_usd(tvl_det.get('peak'))} ({tvl_det.get('peak_date', 's/d')}) · "
            f"Var.: 7d {_chg_tvl(tvl_det.get('t7'))} · 30d {_chg_tvl(tvl_det.get('t30'))} · 90d {_chg_tvl(tvl_det.get('t90'))} · 1a {_chg_tvl(tvl_det.get('t365'))}"
        )
        chains = [(k, _a_float(v) or 0) for k, v in (tvl_det.get("chains") or {}).items() if (_a_float(v) or 0) > 10_000 and "-" not in k and k.lower() not in ("staking", "borrowed", "pool2", "vesting")]
        if chains:
            chains.sort(key=lambda x: -x[1])
            out.append("- **Cadenas principales:** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in chains[:8]))
    else:
        out.append("- **TVL:** $0 o no aplicable / no indexado en DeFiLlama.")

    if metricas_llama:
        out.append("\n| Métrica | 30d | 30d prev. (MoM) | 90d | 365d | Run-rate (30d×12) | Slugs |")
        out.append("|---|---:|---:|---:|---:|---:|---|")
        for dtype, eti in [
            ("dailyFees", "Fees"),
            ("dailyRevenue", "Revenue (Protocolo)"),
            ("dailyHoldersRevenue", "Holders Revenue (captura)"),
            ("dailySupplySideRevenue", "Supply-Side Revenue"),
            ("dailyBribesRevenue", "Bribes Revenue"),
        ]:
            m = metricas_llama.get(dtype)
            if not m:
                continue
            out.append(
                f"| {eti} | {fmt_usd(m['d30'])} | {fmt_usd(m['d30_prev'])} ({fmt_pct(m['mom_pct'])}) | "
                f"{fmt_usd(m['d90'])} | {fmt_usd(m['d365'])} | {fmt_usd(m['anual_30d'])} | `{','.join(m['slugs'])}` |"
            )
        if fees_an and rev_an:
            out.append(f"\n- **Take Rate (Rev/Fees 30d):** {fmt_pct((rev_an / fees_an) * 100, signo=False)} · **Captura token (HoldersRev/Rev 30d):** {fmt_pct((hrev_an / rev_an) * 100, signo=False) if hrev_an is not None else '0.0% / no indexada'}")

        # Histórico mensual últimos 12 meses (Fees vs Revenue vs HoldersRev)
        meses_set = set()
        for dt in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue"):
            if dt in metricas_llama:
                meses_set.update(k for k, _ in metricas_llama[dt]["mensual"])
        if meses_set:
            out.append("\n**Serie mensual (últimos 12 meses):**\n")
            out.append("| Mes | Fees | Revenue | Holders Rev. |")
            out.append("|---|---:|---:|---:|")
            map_f = dict(metricas_llama.get("dailyFees", {}).get("mensual", []))
            map_r = dict(metricas_llama.get("dailyRevenue", {}).get("mensual", []))
            map_h = dict(metricas_llama.get("dailyHoldersRevenue", {}).get("mensual", []))
            for mes in sorted(meses_set, reverse=True)[:12]:
                out.append(f"| {mes} | {fmt_usd(map_f.get(mes))} | {fmt_usd(map_r.get(mes))} | {fmt_usd(map_h.get(mes))} |")
    else:
        out.append("_Sin series históricas de Fees/Revenue en DeFiLlama._")

    if top_pools:
        out.append("\n**Top pools por TVL (APY base orgánico vs. APY reward subvencionado):**\n")
        out.append("| Cadena | Pool | TVL | APY Base | APY Reward | Total |")
        out.append("|---|---|---:|---:|---:|---:|")
        for pl in top_pools:
            out.append(
                f"| {pl.get('chain', 's/d')} | {limpiar_celda(pl.get('symbol', 's/d'))} | {fmt_usd(pl.get('tvlUsd'))} | "
                f"{fmt_pct(pl.get('apyBase'), signo=False)} | {fmt_pct(pl.get('apyReward'), signo=False)} | {fmt_pct(pl.get('apy'), signo=False)} |"
            )
    out.append("")

    # Sección 3: Tesorería, Hacks y Rondas VC
    out.append("## 3. Solvencia: tesorería, historial de hacks y rondas VC\n")
    if treasury_info:
        out.append("- **Tesorería (DeFiLlama):** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in treasury_info[:8]))
    else:
        out.append("- **Tesorería (DeFiLlama):** no disponible en endpoint gratuito.")

    if hacks_match:
        out.append("\n**Historial de hacks / exploits:**")
        for h in sorted(hacks_match, key=lambda x: x.get("date") or 0, reverse=True)[:10]:
            f_h = dt_utc_desde_ts(h.get("date")).strftime("%Y-%m-%d") if h.get("date") else "s/d"
            out.append(f"- {f_h} · **{h.get('name')}** · Pérdida: **{fmt_usd(h.get('amount'))}** · Técnica: {h.get('technique', 's/d')} · Devuelto: {fmt_usd(h.get('returnedFunds'))}")
    else:
        out.append("- **Hacks en registro DeFiLlama:** ninguno coincidente.")

    if raises_match:
        out.append("\n**Rondas de financiación VC (riesgo de *overhang* / *unlocks*):**")
        for rv in sorted(raises_match, key=lambda x: x.get("date") or 0, reverse=True)[:10]:
            f_r = dt_utc_desde_ts(rv.get("date")).strftime("%Y-%m-%d") if rv.get("date") else "s/d"
            amt = f"${rv.get('amount')}M" if rv.get("amount") is not None else "s/d"
            val = f"${rv.get('valuation')}M" if rv.get("valuation") else "s/d"
            leads = ", ".join(rv.get("leadInvestors") or []) or "s/d"
            out.append(f"- {f_r} · {rv.get('round', 's/d')} · Importe: **{amt}** · Val.: {val} · Lead(s): {leads}")
    else:
        out.append("- **Rondas VC en DeFiLlama:** " + ("no disponible en endpoint gratuito." if raises_de_pago else "ninguna coincidente."))
    out.append("")

    # Sección 4: Código y desarrollo (GitHub)
    out.append(f"## 4. Actividad real de desarrollo — GitHub ({dias} días)\n")
    if gh_det:
        out.append("| Repo | Stars | Lenguaje | Últ. push | Commits | Issues | Releases recientes |")
        out.append("|---|---:|---|---|---:|---:|---|")
        for d in gh_det:
            rels = ", ".join(d["releases"]) if d["releases"] else "—"
            out.append(f"| `{d['repo']}` | {d['stars']} | {d['lang']} | {d['pushed']} | {d['commits_win']} | {d['issues']} | {rels} |")
            if d["ult_msg"]:
                out.append(f"  _Último commit `{d['repo']}`:_ {limpiar_celda(d['ult_msg'])}")
    else:
        if "GitHub: límite de API alcanzado" in errores:
            out.append("_No se pudo consultar GitHub: límite de API alcanzado._")
        elif orgs_gh or repos_gh:
            out.append("_Hay repositorios enlazados, pero GitHub no devolvió datos._")
        else:
            out.append("_El protocolo no tiene repositorios públicos enlazados._")
    out.append("")

    # Sección 5: Gobernanza (Snapshot)
    out.append("## 5. Gobernanza y concentración de voto (Snapshot)\n")
    if spaces_sn:
        out.append("- **Espacio(s) detectado(s):** " + " · ".join(f"`{s['id']}` ({s.get('followersCount', 0)} seg., {s.get('proposalsCount', 0)} prop.)" for s in spaces_sn))
        if conc_sn:
            out.append(
                f"- **Concentración en última propuesta cerrada** (*\"{limpiar_celda(conc_sn['titulo'][:70])}\"* · {conc_sn['n_voters']} votantes): "
                f"Top 1 ballena **{conc_sn['top1_pct']:.1f}%** · Top 3 **{conc_sn['top3_pct']:.1f}%** · Top 10 **{conc_sn['top10_pct']:.1f}%** del VP total."
            )
        if props_sn:
            out.append("\n| Fecha | Estado | Título | Banderas | VP Total | Votantes |")
            out.append("|---|---|---|---|---:|---:|")
            for p in props_sn:
                f_p = dt_utc_desde_ts(p.get("start")).strftime("%Y-%m-%d") if p.get("start") else "s/d"
                b_gob = ", ".join(escanear_banderas((p.get("title") or "") + " " + (p.get("body") or "")[:1200], PATRON_BANDERAS_GOB)) or "—"
                out.append(f"| {f_p} | {p.get('state', 's/d')} | [{limpiar_celda((p.get('title') or '')[:80])}]({p.get('link') or ''}) | {b_gob} | {fmt_usd(p.get('scores_total')).replace('$', '')} | {p.get('votes', 0)} |")
    else:
        out.append("_Sin espacio Snapshot detectado (puede usar gobernanza on-chain propia tipo Tally/Aragon/Forum)._")
    out.append("")

    # Sección 6: Noticias filtradas
    out.append("## 6. Titulares recientes filtrados (45 días)\n")
    if noticias:
        for n in noticias:
            out.append(f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*")
    else:
        out.append("_Sin noticias relevantes tras filtro de ruido._")
    out.append("")

    # Sección 7: Qué queda fuera
    out.append("## 7. Nota de cobertura manual\n")
    out.append("- Calendario exacto de *unlocks* futuros tras muro de pago/Cloudflare (Tokenomist) o discusiones de foros propios (Discourse/Tally) no siempre están en API pública; revisar solo si MCap/FDV < 75% o si hubo rondas VC recientes.")

    if errores:
        out.append("\n## Avisos técnicos\n")
        out.extend(f"- {e}" for e in errores)

    texto_final = recortar_limpio("\n".join(out).rstrip() + "\n", MAX_CHARS_DOSSIER)
    stats = {
        "nombre": f"{nombre_final} ({sym_cg})",
        "precio": fmt_px(precio),
        "mcap": fmt_usd(mcap),
        "fdv_ratio": fmt_pct(ratio_ov, signo=False),
        "fees_an": fmt_usd(fees_an),
        "tier1": f"BN:{'Sí' if en_bn else 'No'} / CB:{'Sí' if en_cb else 'No'}",
        "clasif": clasif_resumen,
        "errores": len(errores),
    }
    return texto_final, f"dossier_ONCHAIN_{slug_seguro(sym_cg or objetivo)}_{hoy.isoformat()}.md", stats


# ─── ENVÍO TELEGRAM (MULTIPART SENDDOCUMENT 100% STDLIB) ─────────────────────
# ─── CARRIL INTERNACIONAL (emisores fuera de SEC EDGAR) ───────────────────────
SUFIJOS_INTL = re.compile(r"\.(NS|BO|T|L|DE|PA|HK|TO|AX|KS|KQ|SS|SZ|MI|MC|SW|ST|OL|CO|HE|SA|MX|TW|SI|AS|BR)$", re.I)
ALIAS_INTL = {"AZAD": "AZAD.NS", "PEPTIDREAM": "4587.T"}


def _es_token_registrado(ticker):
    try:
        datos = json.loads(Path("datos/registro_clasificacion.json").read_text(encoding="utf-8"))
        return any(a.get("carril") == "C" and str(a.get("ticker", "")).upper() == ticker for a in datos.get("activos", []))
    except (OSError, ValueError):
        return False


def resolver_carril(carril, objetivo):
    """(carril, objetivo). Los sufijos de bolsa de Yahoo y los alias conocidos van a INTL."""
    obj = objetivo.strip()
    if carril != "ONCHAIN" and (SUFIJOS_INTL.search(obj) or obj.upper() in ALIAS_INTL):
        return "INTL", ALIAS_INTL.get(obj.upper(), obj.upper())
    if carril == "INTL":
        return "INTL", obj.upper()
    if carril in ("SEC", "AUTO") and _es_token_registrado(obj.upper()):
        print(f"[AVISO] {obj.upper()} es un token en tu registro: se usa el carril ONCHAIN.")
        return "ONCHAIN", obj
    return ("SEC" if carril == "AUTO" else carril), obj


def _foto_yahoo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=1y&interval=1d"
    try:
        meta = get_json(url, pausa=0.3)["chart"]["result"][0]["meta"]
    except Exception:
        return None
    if not meta.get("regularMarketPrice"):
        return None
    info = {}
    try:
        import yfinance as yf  # opcional
        info = yf.Ticker(ticker).info or {}
    except Exception:
        pass
    return {"meta": meta, "info": info}


def generar_dossier_intl(ticker, dias=90):
    hoy = date.today()
    foto = _foto_yahoo(ticker)
    if not foto:
        raise RuntimeError(f"'{ticker}' no está en SEC EDGAR ni se resuelve en Yahoo. "
                           "Pasa el ticker con sufijo de bolsa, p. ej. AZAD.NS o 4587.T.")
    meta, info = foto["meta"], foto["info"]
    nombre = meta.get("longName") or info.get("longName") or meta.get("shortName") or ticker
    moneda = meta.get("currency") or "s/d"

    def num(v):
        return f"{v:,.2f}" if isinstance(v, (int, float)) else "s/d"

    base = ticker.split(".")[0]
    nombre_alias = next((k for k, v in ALIAS_INTL.items() if v == ticker), base)
    clasif = cargar_clasificacion_local(nombre_alias, ticker, base)
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    mcap = info.get("marketCap")
    out = [f"# Dossier Internacional — {nombre} ({ticker})",
           f"_Generado automáticamente el {hoy.isoformat()} · Carril INTL (fuera de SEC EDGAR) · v{VERSION}_", ""]
    if clasif_linea:
        out += [clasif_linea, ""]
    out += ["## 1. Foto de mercado (Yahoo Finance, orientativa)", "",
            "| Dato | Valor |", "|---|---:|",
            f"| Bolsa | {meta.get('fullExchangeName') or meta.get('exchangeName') or 's/d'} |",
            f"| Precio | {num(meta.get('regularMarketPrice'))} {moneda} |",
            f"| Capitalización | {num(mcap / 1e6) + ' M ' + moneda if mcap else 's/d'} |",
            f"| Rango 52 semanas | {num(meta.get('fiftyTwoWeekLow'))} – {num(meta.get('fiftyTwoWeekHigh'))} |",
            f"| Volumen del día | {num(meta.get('regularMarketVolume'))} |",
            f"| PER (últimos 12 meses) | {num(info.get('trailingPE'))} |",
            f"| Precio / ventas | {num(info.get('priceToSalesTrailing12Months'))} |",
            f"| Precio / valor contable | {num(info.get('priceToBook'))} |", ""]
    out += ["## 2. Titulares recientes filtrados (45 días)", ""]
    noticias = _cargar_noticias_gnews(f'"{nombre}" (contract OR agreement OR partnership OR results OR investment)', dias=45, limite=10)
    out += [f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*" for n in noticias] or ["_Sin titulares relevantes._"]
    out += ["", "## 3. Cobertura manual obligatoria", "",
            "Emisor **fuera de SEC EDGAR**: este dossier no incluye estados financieros, deuda, dilución ni contratos.",
            "Revisa las cuentas y comunicados oficiales en su bolsa local (NSE/BSE, TDnet/EDINET) y en su web de inversores."]
    stats = {"nombre": nombre, "clasif": clasif_resumen, "precio": f"{num(meta.get('regularMarketPrice'))} {moneda}"}
    return "\n".join(out) + "\n", f"dossier_INTL_{slug_seguro(ticker)}_{hoy.isoformat()}.md", stats


def construir_multipart_telegram(chat_id, caption, filename, file_bytes, content_type="text/markdown; charset=utf-8"):
    boundary = f"----DossierBoundary{uuid.uuid4().hex}"
    partes = []

    def _campo(nombre, valor):
        partes.append(f"--{boundary}\r\n".encode("utf-8"))
        partes.append(f'Content-Disposition: form-data; name="{nombre}"\r\n\r\n'.encode("utf-8"))
        partes.append(str(valor).encode("utf-8"))
        partes.append(b"\r\n")

    _campo("chat_id", chat_id)
    if caption:
        _campo("caption", caption[:1020])

    partes.append(f"--{boundary}\r\n".encode("utf-8"))
    partes.append(
        f'Content-Disposition: form-data; name="document"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n".encode("utf-8")
    )
    partes.append(file_bytes)
    partes.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
    return b"".join(partes), f"multipart/form-data; boundary={boundary}"


def enviar_telegram_documento(ruta_archivo, caption):
    token = (os.getenv("TELEGRAM_TOKEN") or "").strip()
    chat = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat:
        print("[INFO] TELEGRAM_TOKEN/TELEGRAM_CHAT_ID no definidos; se omite envío a Telegram.")
        return False

    nombre_envio = ruta_archivo.name
    datos_bytes = ruta_archivo.read_bytes()
    ctype = "text/markdown; charset=utf-8"

    if len(datos_bytes) > TELEGRAM_MAX_BYTES:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(ruta_archivo.name, datos_bytes)
        datos_bytes = buf.getvalue()
        nombre_envio = ruta_archivo.stem + ".zip"
        ctype = "application/zip"

    body, content_type = construir_multipart_telegram(chat, caption, nombre_envio, datos_bytes, ctype)
    url = f"https://api.telegram.org/bot{token}/sendDocument"
    try:
        descargar_bytes(url, headers={"Content-Type": content_type}, data=body, pausa=0.0, reintentos=2, timeout=60)
        print(f"[OK] Dossier enviado a Telegram ({nombre_envio}, {len(datos_bytes):,} bytes).")
        return True
    except Exception as e:
        print(f"[AVISO] Error enviando documento a Telegram: {e}")
        # Respaldo mensaje de texto
        try:
            payload = urllib.parse.urlencode({"chat_id": chat, "text": f"{caption}\n(Fallo sendDocument: {e}. Descárgalo desde GitHub Actions Artifacts.)"}).encode("utf-8")
            urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", payload, timeout=25)
        except Exception:
            pass
        return False


# ─── PUNTO DE ENTRADA ─────────────────────────────────────────────────────────
def parse_args():
    p = argparse.ArgumentParser(description="Generador de Dossier de Auditoría (SEC / ONCHAIN)")
    p.add_argument("--carril", default=os.getenv("CARRIL", "SEC"), choices=["SEC", "ONCHAIN", "INTL", "AUTO", "sec", "onchain", "intl", "auto"])
    p.add_argument("--objetivo", default=os.getenv("OBJETIVO", ""), help="Ticker SEC o ticker/slug On-Chain")
    p.add_argument("--dias", type=int, default=int(os.getenv("DIAS") or 90), help="Ventana de días")
    p.add_argument("--incluir-10k", action="store_true", default=es_booleano_true(os.getenv("INCLUIR_10K")))
    p.add_argument("--no-telegram", action="store_true", default=False)
    return p.parse_args()


def main():
    args = parse_args()
    carril = args.carril.strip().upper()
    objetivo = args.objetivo.strip()
    if not objetivo:
        raise SystemExit("ERROR: Falta 'objetivo' (ticker SEC o ticker/slug On-Chain).")
    dias = max(7, min(365, args.dias))
    enviar_tg = (not args.no_telegram) and es_booleano_true(os.getenv("ENVIAR_TELEGRAM", "true"))

    t0 = time.time()
    carril, objetivo = resolver_carril(carril, objetivo)
    if carril == "SEC":
        try:
            contenido, nombre_arch, stats = generar_dossier_sec(objetivo, dias=dias, incluir_10k=args.incluir_10k)
        except RuntimeError as e:
            if "no encontrado en SEC" not in str(e):
                raise
            carril = "INTL"
    if carril == "SEC":
        linea_cl = f"Registro: {stats['clasif']}\n" if stats.get("clasif") else ""
        caption = (
            f"Dossier SEC — {stats['nombre']}\n"
            f"{linea_cl}"
            f"Precio: {stats['precio']} · Cap: {stats['mcap']}\n"
            f"Periódico: {stats['periodico']} · 8-K/6-K: {stats['n_8k']} · Form 4: {stats['n_f4']}\n"
            f"Avisos: {stats['errores']} · Sube este .md para auditar."
        )
    elif carril == "INTL":
        contenido, nombre_arch, stats = generar_dossier_intl(objetivo, dias=dias)
        caption = f"Dossier Internacional — {stats['nombre']}\nPrecio: {stats['precio']}\nSin estados financieros: revisar en su bolsa."
    elif carril == "ONCHAIN":
        contenido, nombre_arch, stats = generar_dossier_onchain(objetivo, dias=dias)
        linea_cl = f"Registro: {stats['clasif']}\n" if stats.get("clasif") else ""
        caption = (
            f"Dossier On-Chain — {stats['nombre']}\n"
            f"{linea_cl}"
            f"Precio: {stats['precio']} · MCap: {stats['mcap']} ({stats['fdv_ratio']} circ.)\n"
            f"Fees an.: {stats['fees_an']} · {stats['tier1']}\n"
            f"Avisos: {stats['errores']} · Sube este .md para auditar."
        )
    else:
        raise SystemExit(f"ERROR: Carril inválido '{carril}' (usa SEC, ONCHAIN, INTL o AUTO).")

    DOSSIERS_DIR.mkdir(parents=True, exist_ok=True)
    ruta_salida = DOSSIERS_DIR / nombre_arch
    ruta_salida.write_text(contenido, encoding="utf-8")
    tam_kb = ruta_salida.stat().st_size / 1024
    dur = time.time() - t0
    print(f"[OK] Generado {ruta_salida} ({tam_kb:,.1f} KB, {len(contenido):,} chars) en {dur:.1f}s.")

    art_name = f"dossier-{carril}-{slug_seguro(objetivo)}-{date.today().isoformat()}"
    escribir_github_output("dossier_path", ruta_salida.as_posix())
    escribir_github_output("artifact_name", art_name)
    escribir_step_summary(
        f"### Dossier generado: `{ruta_salida.name}`\n"
        f"- **Carril:** `{carril}` · **Objetivo:** `{objetivo}` · **Tamaño:** {tam_kb:,.1f} KB ({dur:.1f}s)\n"
        f"- **Resumen:** {caption.replace(chr(10), ' | ')}"
    )

    if enviar_tg:
        enviar_telegram_documento(ruta_salida, caption)


if __name__ == "__main__":
    main()
