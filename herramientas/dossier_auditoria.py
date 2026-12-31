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

if __package__:
    from .dilucion_sec import informe_dilucion
else:
    from dilucion_sec import informe_dilucion

VERSION = "2.3"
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
        "llama_keys": ["thorchain", "thorchain-dex"],
        "modulo_exacto": "thorchain-dex",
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
TAGS_ACCIONES = ["EntityCommonStockSharesOutstanding", "CommonStockSharesOutstanding"]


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
    """Extrae acciones comunes/ordinarias en circulación solo desde frases inequívocas."""
    if not texto_filing:
        return None, ""

    # La portada está al principio del documento. Nunca se infiere el dato desde
    # cifras de acciones autorizadas, reservas de planes o acciones preferentes.
    portada = " ".join(texto_filing[:14_000].split())
    fecha = rf"({_PAT_MESES_EN}\s+\d{{1,2}},?\s+20\d{{2}})"
    numero = r"(\d{1,3}(?:,\d{3}){2,3})"
    clase = r"(?:(?:the\s+)?(?:registrant|issuer|company)(?:'s|’s)\s+)?(?:common\s+stock|ordinary\s+shares)"

    patrones = [
        # Ordinarias con clase B separada. No sumar automáticamente ambas clases.
        re.compile(rf"\bas of {fecha}, the registrant had {numero} of its ordinary shares"
                   rf"(?: and [\d,]+ B class shares)? outstanding\b", re.I),
        # Pregunta normalizada del formulario 40-F.
        re.compile(rf"\bas of the close of the period covered by the annual report\s*:\s*"
                   rf"(?P<saldo40>{numero}) outstanding as of (?P<fecha40>{fecha})", re.I),
        # Formato literal habitual de la portada SEC:
        # "As of DATE, there were N shares of common stock outstanding."
        re.compile(
            rf"\bas\s+of\s+{fecha},?\s+there\s+(?:were|are)\s+{numero}\s+shares\s+of\s+"
            rf"(?:the\s+)?(?:common\s+stock|ordinary\s+shares)"
            rf"(?![^\n.;]*\b(?:authori[sz]ed|preferred|reserved)\b)[^\n.;]{{0,40}}?\boutstanding",
            re.I,
        ),
        # "The number of shares of common stock outstanding as of DATE was N."
        re.compile(
            rf"\b(?:the\s+)?(?:total\s+)?number\s+of\s+shares\s+of\s+{clase}\s+"
            rf"outstanding\s+as\s+of\s+{fecha}[^\n.;]{{0,35}}?\b(?:was|were|is|are)\s+{numero}",
            re.I,
        ),
        # "The number of shares outstanding of the issuer's common stock as of DATE was N."
        re.compile(
            rf"\b(?:the\s+)?(?:total\s+)?number\s+of\s+shares\s+outstanding\s+of\s+{clase}\s+"
            rf"as\s+of\s+{fecha}[^\n.;]{{0,35}}?\b(?:was|were|is|are)\s+{numero}",
            re.I,
        ),
        # "As of DATE, the registrant had N shares of its common stock ... outstanding."
        # Se excluyen expresamente frases que contengan authorized/preferred/reserved.
        re.compile(
            rf"\bas\s+of\s+{fecha},?\s+(?:the\s+)?(?:registrant|issuer|company)\s+"
            rf"(?:had|has)\s+{numero}\s+shares\s+of\s+(?:its\s+|our\s+|the\s+)?"
            rf"(?:common\s+stock|ordinary\s+shares)"
            rf"(?![^.;\n]*\b(?:authori[sz]ed|preferred|reserved)\b)[^.;\n]{{0,55}}?\boutstanding",
            re.I,
        ),
        # "As of DATE, the total number of Ordinary shares outstanding was N."
        re.compile(
            rf"\bas\s+of\s+{fecha},?\s+(?:the\s+)?total\s+number\s+of\s+"
            rf"(?:ordinary|common)\s+shares\s+outstanding"
            rf"[^\n.;]{{0,35}}?\b(?:was|were|is|are)\s+{numero}",
            re.I,
        ),
    ]

    for patron in patrones:
        m = patron.search(portada)
        if not m:
            continue
        if "saldo40" in m.groupdict():
            fecha_txt, num_str = m["fecha40"], m["saldo40"]
        else:
            fecha_txt, num_str = m.group(1), m.group(2)
        try:
            val = float(num_str.replace(",", ""))
        except (TypeError, ValueError):
            continue
        fecha_iso = _parsear_fecha_en(fecha_txt)
        if val >= 1_000_000 and fecha_iso:
            return val, fecha_iso
    return None, ""


def _validar_acciones_xbrl(acc_xbrl, filing_date_iso, texto_filing):
    """Valida portada frente a XBRL; solo prevalece una cifra explícita y más reciente."""
    acc_port_val, acc_port_fecha = _extraer_acciones_portada(texto_filing)
    aviso = ""
    detalle = ""

    if acc_port_val and filing_date_iso:
        fecha_filing = parsear_fecha_iso(filing_date_iso)
        if fecha_filing and parsear_fecha_iso(acc_port_fecha) > fecha_filing:
            return None, "", "DATO INCONSISTENTE: fecha de portada posterior al filing.", ""

    if acc_port_val and acc_xbrl and _a_float(acc_xbrl.get("val")):
        xbrl_val = float(acc_xbrl["val"])
        if xbrl_val > 0:
            d_port = parsear_fecha_iso(acc_port_fecha)
            d_xbrl = parsear_fecha_iso(acc_xbrl.get("end"))
            diff_pct = (acc_port_val - xbrl_val) / xbrl_val * 100.0
            diferencia_material = abs(diff_pct) >= 1.0

            if not d_port or not d_xbrl:
                if acc_port_val != xbrl_val:
                    aviso = (
                        f"DATO INCONSISTENTE: portada ({acc_port_val / 1e6:,.2f}M) y XBRL "
                        f"({xbrl_val / 1e6:,.2f}M) difieren {diff_pct:+.1f}% y no se pueden "
                        "comparar sus fechas; no usar la cifra de portada para MCap sin revisión manual."
                    )
                    return None, "", aviso, ""
            elif d_port < d_xbrl:
                if diferencia_material:
                    aviso = (
                        f"Portada anterior ({acc_port_val / 1e6:,.2f}M al {acc_port_fecha}) frente "
                        f"a XBRL más reciente ({xbrl_val / 1e6:,.2f}M al {acc_xbrl.get('end')}); "
                        "se mantiene XBRL y no se usa la portada."
                    )
                return None, "", aviso, ""
            elif d_port == d_xbrl and acc_port_val != xbrl_val:
                aviso = (
                    f"DATO INCONSISTENTE: portada ({acc_port_val / 1e6:,.2f}M) y XBRL "
                    f"({xbrl_val / 1e6:,.2f}M) no concuerdan para la misma fecha "
                    f"({acc_port_fecha}); no usar la cifra de portada para MCap sin revisión manual."
                )
                return None, "", aviso, ""
            elif d_port > d_xbrl:
                if abs(diff_pct) > 25.0:
                    aviso = (
                        f"DATO INCONSISTENTE: portada ({acc_port_val / 1e6:,.2f}M al {acc_port_fecha}) "
                        f"frente a XBRL ({xbrl_val / 1e6:,.2f}M al {acc_xbrl.get('end')}); "
                        "la diferencia supera ±25% y exige reconciliación manual."
                    )
                    return None, "", aviso, ""
                if diferencia_material:
                    aviso = (
                        f"Portada explícita más reciente ({acc_port_val / 1e6:,.2f}M al {acc_port_fecha}) "
                        f"frente a XBRL ({xbrl_val / 1e6:,.2f}M al {acc_xbrl.get('end')}); "
                        "se usa la cifra de portada por ser posterior, manteniendo la diferencia documentada."
                    )

    if acc_port_val:
        f_txt = f" al {acc_port_fecha}" if acc_port_fecha else ""
        detalle = f"Portada del último informe: **{acc_port_val / 1e6:,.2f}M acc.**{f_txt}."

    if acc_xbrl and filing_date_iso and not acc_port_val:
        d_x = parsear_fecha_iso(acc_xbrl.get("end"))
        d_f = parsear_fecha_iso(filing_date_iso)
        desfase_dias = (d_f - d_x).days if (d_x and d_f) else 0
        if desfase_dias > 45:
            aviso = (
                f"Acciones XBRL ({acc_xbrl.get('tag', 'tag desconocido')} al {acc_xbrl.get('end')}) "
                f"con desfase de {desfase_dias} días respecto al último filing ({filing_date_iso}); "
                "no se encontró una cifra inequívoca en portada: revisión manual necesaria."
            )
    elif not acc_xbrl and acc_port_val:
        aviso = f"Sin tag XBRL de acciones; recuperado desde frase explícita de portada ({acc_port_val / 1e6:,.2f}M acc.)."

    return acc_port_val, (acc_port_fecha or filing_date_iso or "portada"), aviso, detalle

# Los saldos sustituyen al cálculo anterior. Las emisiones solo se suman
# después del último saldo, nunca por el mero registro de una reventa.
_FECHA_EVENTO = rf"{_PAT_MESES_EN}\s+\d{{1,2}},?\s+20\d{{2}}"
_CANT_EVENTO = r"(?:\d{1,3}(?:,\d{3})+|\d+)"
_SALDO_SEC = re.compile(
    rf"\bbased on ({_CANT_EVENTO}) shares of (?:our |the company's )?common stock "
    rf"outstanding as of ({_FECHA_EVENTO})", re.I)
_ADICION_SEC = re.compile(
    rf",? plus ({_CANT_EVENTO}) shares issued to [^.;]{{1,100}}? "
    rf"on (?:the Closing Date|({_FECHA_EVENTO}))\b", re.I)
_CIERRE_SEC = re.compile(
    rf"\bon ({_FECHA_EVENTO}) \((?:the )?[\"“]Closing Date[\"”]\)", re.I)
_EMISION_SEC = re.compile(
    rf"(?:^|[.;] )On ({_FECHA_EVENTO}), (?:we|the company|the registrant) issued "
    rf"(?:an aggregate of )?({_CANT_EVENTO}) shares of (?:its |our )?common stock\b", re.I)


def _eventos_acciones_sec(texto, presentado):
    """Devuelve (fecha efectiva, tipo, cantidad) solo para hechos ya realizados."""
    texto = " ".join(texto.replace("’", "'").split())
    cierres = {_parsear_fecha_en(f) for f in _CIERRE_SEC.findall(texto)}
    cierre = next(iter(cierres)) if len(cierres) == 1 else ""
    saldo, fecha_saldo = _extraer_acciones_portada(texto)
    if saldo and fecha_saldo <= presentado:
        yield fecha_saldo, "saldo", int(saldo)
    for m in _SALDO_SEC.finditer(texto):
        contexto = texto[max(0, m.start() - 150):m.start()].split(". ")[-1]
        if re.search(r"pro forma|assuming|hypothetical|would be|fully diluted", contexto, re.I):
            continue
        fecha = _parsear_fecha_en(m[2])
        if not fecha or fecha > presentado:
            continue
        yield fecha, "saldo", int(m[1].replace(",", ""))
        extra = _ADICION_SEC.match(texto, m.end())
        if extra:
            dia = _parsear_fecha_en(extra[2]) if extra[2] else cierre
            if fecha < dia <= presentado:
                yield dia, "emisión", int(extra[1].replace(",", ""))
            else:
                yield fecha, "revisar", 0
        elif re.match(r",? plus\b", texto[m.end():], re.I):
            yield fecha, "revisar", 0
    for m in _EMISION_SEC.finditer(texto):
        dia = _parsear_fecha_en(m[1])
        if dia and dia <= presentado:
            yield dia, "emisión", int(m[2].replace(",", ""))


def _completar_40f(facts, texto, url, presentado, errores):
    """Contrasta la portada con el XML del mismo informe si Company Facts va retrasado."""
    valor, fecha = _extraer_acciones_portada(texto)
    if not valor or not fecha or fecha > presentado:
        return
    serie = _extraer_serie_instante(_combinar_taxonomias(facts), TAGS_ACCIONES, "shares", 1)
    if serie and serie[0]["end"] >= fecha:
        return
    directorio, nombre = url.rsplit("/", 1)
    xml = directorio + "/" + nombre.replace(".", "_") + ".xml"
    try:
        raiz = ET.fromstring(sec_bytes(xml, pausa=0.2, max_bytes=MAX_BYTES_FILING))
        contextos = {c.get("id") for c in raiz.findall("{*}context")
                     if c.findtext("{*}period/{*}instant") == fecha
                     and c.find(".//{*}segment") is None and c.find(".//{*}scenario") is None}
        unidades = {u.get("id") for u in raiz.findall("{*}unit")
                    if u.findtext("{*}measure", "").split(":")[-1] == "shares"}
        tag = "EntityCommonStockSharesOutstanding"
        valores = {int(n.text) for n in raiz.findall("{*}" + tag)
                   if n.get("contextRef") in contextos and n.get("unitRef") in unidades and n.text}
        if valores != {valor}:
            errores.append(f"Revisar el 40-F. Sin confirmación única de acciones en {xml}")
            return
        dei = facts.setdefault("facts", {}).setdefault("dei", {})
        filas = dei.setdefault(tag, {}).setdefault("units", {}).setdefault("shares", [])
        filas.append(dict(end=fecha, filed=presentado, form="40-F", val=valor))
        errores.append(f"Acciones del 40-F verificadas contra el [XBRL del informe]({xml}). "
                       "El resto de las partidas conserva las fechas de Company Facts.")
    except (OSError, ValueError, ET.ParseError, RuntimeError) as exc:
        errores.append(f"No se pudo contrastar el 40-F con {xml} ({exc}).")


def _clases_acciones(texto, presentado, mercado, resultado=None):
    """Las unidades canjeables sustituyen a la B en el cálculo económico."""
    portada = re.sub(r"\bshar es\b", "shares", texto[:14000], flags=re.I)
    portada = re.sub(r"\bst ock\b", "stock", portada, flags=re.I)
    m = re.search(
        rf"as of ({_FECHA_EVENTO}), the registrant had ({_CANT_EVENTO}) shares of class A "
        rf"common stock, [^;]{{0,65}}?and ({_CANT_EVENTO}) shares of class B common stock,"
        r" [^;]{0,65}? outstanding\b", " ".join(portada.split()), re.I)
    if not m:
        return ""
    fecha = _parsear_fecha_en(m[1])
    if not fecha or fecha > presentado:
        return "Revisar las fechas de las clases A y B."
    a, b = (int(x.replace(",", "")) for x in m.groups()[1:])
    if resultado is not None:
        resultado.update(clases=True, fecha=fecha)
    nota = f"Portada del {fecha} · Clase A {a:,} · Clase B {b:,}."
    limpio = " ".join(texto.lower().split())
    unidades = re.search(r"class b common stock (?:also )?hold(?:s)? an equal number of "
                         r"([a-z0-9]+ common units)\b", limpio)
    if not unidades or not re.search(
            rf"redeem (?:their )?{re.escape(unidades[1])} for shares of class a common stock "
            r"on a one-for-one basis", limpio):
        return nota + " Sin canje 1:1 confirmado. Revisar por separado."
    if resultado is not None:
        resultado.update(canje=True, cantidad=a + b)
    nota += (f"\n\nCon el canje 1:1 de las unidades asociadas a B se obtienen "
             f"**{a + b:,} equivalentes de A**. Se cuenta cada unidad una sola vez.")
    precio = _a_float(mercado.get("precio"))
    mcap = _a_float(mercado.get("mcap"))
    if precio and precio > 0 and mercado.get("moneda") == "USD":
        estimada = (a + b) * precio
        nota += f" Capitalización equivalente indicativa de {fmt_usd(estimada)}."
        if mcap and mcap > 0:
            nota += f" Diferencia de {(estimada / mcap - 1) * 100:+.2f} % frente al proveedor."
    return nota + " Revisar el EV y las participaciones minoritarias antes de usar múltiplos."


def _debut_previsto(textos, ticker, hoy):
    patron = re.compile(r"expected to begin trading .?regular[ -]way.? on [^.;]{1,60}?"
                        rf"under the ticker symbol .?{re.escape(ticker)}.? on ({_FECHA_EVENTO})", re.I)
    for texto in textos:
        m = patron.search(" ".join(texto.split()))
        if m:
            fecha = _parsear_fecha_en(m[1])
            if fecha > hoy.isoformat():
                return f"Inicio previsto de cotización ordinaria de {ticker} el {fecha} según el 8-K."
    return ""


def _conciliar_acciones_sec(cik, registros, ultimo, portada, facts, cache, mercado, hoy, resultado=None):
    titulo = "### Conciliación de acciones tras el informe periódico\n"
    if not ultimo:
        return titulo + "\nSin informe periódico de referencia."
    clases = _clases_acciones(portada, ultimo["date"], mercado, resultado)
    if clases:
        return titulo + "\n" + clases
    serie = _extraer_serie_instante(_combinar_taxonomias(facts), TAGS_ACCIONES, "shares", 1)
    xbrl = serie[0] if serie else None
    base, fecha, aviso, _ = _validar_acciones_xbrl(xbrl, ultimo["date"], portada)
    if "DATO INCONSISTENTE" in aviso:
        return titulo + "\n" + aviso
    fuente = ultimo["form"]
    if not base and xbrl:
        base, fecha, fuente = xbrl["val"], xbrl["end"], xbrl["tag"]
    if not base or base <= 0 or not parsear_fecha_iso(fecha) or fecha > hoy.isoformat():
        return titulo + "\nSin saldo inicial verificable."
    total = int(base)
    filas = [titulo, "| Fecha | Acciones | Variación neta | Fuente |",
             "|---|---:|---:|---|", f"| {fecha} | {total:,} | — | {fuente} |"]
    eventos = defaultdict(lambda: defaultdict(set))
    pendientes = [aviso] if "desfase de" in aviso else []
    vistos = set()
    reventas = []
    prospectos = defaultdict(set)
    for r in registros:
        if r["form"] not in ("8-K", "8-K/A", "424B7") or not fecha < r["date"] <= hoy.isoformat():
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['acc_nodash']}/{r['doc']}"
        if url in vistos:
            continue
        vistos.add(url)
        enlace = f"[{r['form']} del {r['date']}]({url})"
        try:
            texto = cache.get(url)
            if texto is None:
                texto = html_a_texto_limpio(sec_bytes(url, pausa=0.2, max_bytes=MAX_BYTES_FILING))
            if r["form"] != "424B7":
                cache[url] = texto
            if not texto.strip():
                raise ValueError("documento vacío")
        except Exception as exc:
            pendientes.append(f"{enlace} sin leer ({exc})")
            continue
        hechos = list(_eventos_acciones_sec(texto, r["date"]))
        for dia, tipo, cantidad in hechos:
            if dia > fecha:
                eventos[dia][tipo, cantidad].add(enlace)
        if r["form"] == "424B7":
            for m in re.finditer(rf", (?:including (?:the )?|plus )({_CANT_EVENTO}) shares issued\b",
                                 " ".join(texto.split()), re.I):
                if any(tipo == "saldo" and dia > fecha for dia, tipo, _ in hechos):
                    prospectos[r["date"], m[1]].add(enlace)
        if not hechos and r["form"] == "8-K":
            plano = " ".join(texto.split())
            ventas = re.findall(rf"covering the resale [^.;]{{0,100}}?of ({_CANT_EVENTO}) shares\b",
                                plano, re.I)
            if (len(ventas) == 1 and "prospectus supplement" in plano.lower()
                    and not re.search(r"\bissued (?:an aggregate of )?[\d,]+ shares", plano, re.I)):
                reventas.append((r["date"], ventas[0], enlace))
                continue
        if not hechos and (r["form"] == "424B7" or "3.02" in r.get("items", "") or
                           re.search(r"\bissued\b[^.;]{0,80}\bshares\b", texto, re.I)):
            pendientes.append(f"{enlace} sin movimiento inequívoco, excluido del cálculo")

    for dia, datos in sorted(eventos.items()):
        saldos = [n for tipo, n in datos if tipo == "saldo"]
        emisiones = [n for tipo, n in datos if tipo == "emisión"]
        fuentes = ", ".join(sorted(set().union(*datos.values())))
        if ("revisar", 0) in datos:
            pendientes.append(f"Emisión sin fecha inequívoca en {fuentes}")
        if len(saldos) > 1 or (not saldos and len(emisiones) > 1):
            pendientes.append(f"Movimientos ambiguos el {dia} en {fuentes}. Se detiene el cálculo.")
            break
        if not saldos and not emisiones:
            continue
        # Un saldo fechado prevalece sobre cualquier emisión del mismo día.
        nuevo = saldos[0] if saldos else total + emisiones[0]
        if nuevo <= 0:
            pendientes.append(f"Saldo inválido en {fuentes}")
            break
        tipo = "saldo publicado" if saldos else "estimación tras emisión"
        filas.append(f"| {dia} | {nuevo:,} | {nuevo - total:+,} | {tipo} · {fuentes} |")
        total = nuevo
        fecha = dia
    if not eventos:
        filas.append("\nSin actualizaciones verificables en los documentos revisados.")
    for dia, cantidad, enlace in reventas:
        fuentes = prospectos[dia, cantidad]
        if len(fuentes) == 1:
            filas.append(f"\n{enlace} · Reventa de {cantidad} acciones recogida en "
                         f"{next(iter(fuentes))}. Sin suma adicional.")
        else:
            pendientes.append(f"{enlace} sin prospecto inequívoco para la reventa de {cantidad}")
    if resultado is not None:
        resultado.update(cantidad=total, fecha=fecha, pendientes=bool(pendientes))
    proveedor = _a_float(mercado.get("acciones"))
    precio = _a_float(mercado.get("precio"))
    filas.append("\nControl orientativo de saldos fechados y emisiones identificadas. "
                 "Puede haber otros movimientos. Se conservan las métricas del proveedor.")
    if pendientes:
        filas.append("\n**Revisión manual necesaria.**")
        filas.extend(f"- {p}" for p in pendientes)
    if proveedor and proveedor > 0:
        filas.append(f"\nDiferencia respecto al proveedor ({proveedor:,.0f} acciones) "
                     f"de {(total / proveedor - 1) * 100:+.3f} %.")
    if eventos and precio and precio > 0 and mercado.get("moneda") == "USD" and not pendientes:
        filas.append(f"\nCapitalización indicativa al precio mostrado de {fmt_px(precio)} USD "
                     f"con el último saldo de la tabla ≈ {fmt_usd(precio * total)}.")
    return "\n".join(filas)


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


def _compras_inversion(texto, corte):
    """Solo pagos brutos de tablas comparativas con escala USD y periodo explícitos."""
    if not texto or not corte:
        return None
    cab = re.compile(
        r"^condensed consolidated statements of cash flows\s+"
        r"\(unaudited, in usd (thousands|millions)\)\s+"
        r"(three|six|nine|twelve) months ended\s+([a-z]+ \d{1,2},)\s+"
        r"\|\s*(20\d\d)\s*\|\s*(20\d\d)\s*\|\s+operating activities\s*$", re.M | re.I)
    hallados = []
    for m in cab.finditer(texto):
        escala, meses, dia, actual, anterior = m.groups()
        if _parsear_fecha_en(dia + " " + actual) != corte or int(actual) != int(anterior) + 1:
            continue
        bloque = texto[m.end():m.end()+14000].lower()
        tramo = re.search(r"^investing activities\s*\n(.*?)^\| net cash [^|\n]*investing activities \|", bloque, re.M | re.S)
        if not tramo or "financing activities" in tramo[1]:
            continue
        factor = 1000 if escala.lower() == "thousands" else 1000000
        dur = {"three": "3m", "six": "6m", "nine": "9m", "twelve": "12m"}[meses.lower()]

        def pago(etiqueta):
            filas = [l.split("|") for l in tramo[1].splitlines() if l.startswith("| " + etiqueta + " |")]
            if len(filas) != 1 or len(filas[0]) != 5 or not filas[0][3].strip() or filas[0][4].strip():
                return None
            importe = re.fullmatch(r"\$?\((\d{1,3}(?:,\d{3})+|\d+)\)", filas[0][2].strip())
            return int(importe[1].replace(",", "")) * factor if importe else None

        simple = pago("purchases of property and equipment")
        neto = pago("payments for property, plant and equipment, net of computer hardware")
        hardware = pago("payments for computer hardware")
        if simple is not None and "computer hardware" not in tramo[1]:
            hallados.append((dur, simple, None))
        elif neto is not None and hardware is not None and simple is None:
            hallados.append((dur, neto, hardware))
    return hallados[0] if len(hallados) == 1 else None


def _nota_compras(compras, corte, serie):
    dur, ppe, hardware = compras
    importe = lambda x: f"{x / 1e6:,.3f} M USD"
    nota = f"Pagos de inversión del estado de flujos ({dur} al {corte}). "
    if hardware is None:
        nota += f"Compras de propiedades y equipos por {importe(ppe)}."
    else:
        nota += (f"PP&E sin hardware por {importe(ppe)} y hardware por {importe(hardware)}. "
                 f"Compras conjuntas de {importe(ppe + hardware)}.")
    datos = [d["val"] for d in serie if d["end"] == corte and d["dur"] == dur]
    if not datos:
        return nota + " Sin CapEx XBRL comparable. Se conserva la fuente del estado de flujos."
    if datos == [ppe] and hardware is not None:
        return nota + " El CapEx XBRL mostrado solo recoge la primera partida."
    if datos != [ppe + (hardware or 0)]:
        return nota + " Revisar la diferencia de alcance con XBRL."
    return nota + " Coincide con el importe XBRL del periodo."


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


def generar_resumen_xbrl(facts, texto_filing="", filing_date_iso="", avisos=None, corte=None):
    compras = _compras_inversion(texto_filing, corte)
    gaap = _combinar_taxonomias(facts)
    if not gaap:
        return "_Sin hechos XBRL disponibles._" + ("\n\n" + _nota_compras(compras, corte, []) if compras else "")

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
    fecha_balance, presentado = parsear_fecha_iso(ref_bal_end), parsear_fecha_iso(filing_date_iso)
    if fecha_balance and presentado and (presentado - fecha_balance).days > 365:
        lineas.append(f"**Balance XBRL desactualizado** · Último corte de referencia {fecha_balance}. "
                      "Verificar el balance del informe antes de usar deuda o caja.\n")
    def_rev_tot, def_rev_c, def_rev_nc, nota_def_rev = _resolver_deferred_revenue(gaap, ref_bal_end)
    acc_xbrl = _val_inst(TAGS_ACCIONES, unidad="shares")
    acc_port_val, acc_port_fecha, aviso_acc, detalle_acc = _validar_acciones_xbrl(
        acc_xbrl, filing_date_iso, texto_filing
    )

    instantes = [
        ("Caja e inv. c/p", caja),
        ("Caja restringida", caja_r),
        ("Deuda l/p según etiqueta", d_lp_tot),
        ("  ↳ Deuda l/p Senior/Secured", d_lp_sen),
        ("  ↳ Deuda l/p Convertible", d_lp_conv),
        ("Deuda c/p según etiqueta", d_cp_tot),
        ("  ↳ Convertible c/p", d_cp_conv),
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
        if corte and d["end"] < corte and nombre.startswith(("Deuda ", "  ↳ Deuda", "  ↳ Convertible")):
            nombre += " (histórico, no usar como saldo actual)"
        lineas.append(f"| {nombre} | {val_txt} | {d['end']} | {d['form']} | `{d['tag']}` |")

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
            if compras:
                if not serie:
                    avisos_capex = []
                avisos_capex.append(_nota_compras(compras, corte, serie))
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
# Contraste del EV. Las cifras del proveedor se conservan como referencia.
def _balance_anexo(texto, corte):
    """Balance comparativo en USD. Exige dos columnas, fecha y cuadre contable."""
    for inicio in re.finditer(r"consolidated balance sheets?\b", texto, re.I):
        bloque = texto[inicio.end():inicio.end() + 12000].lower().replace("’", "'")
        cab = bloque[:800].split("current assets")[0]
        escala = re.search(r"in (thousands|millions) of (?:u\.s\.|us) dollars", cab)
        fechas = re.findall(_FECHA_EVENTO, cab, re.I)
        if not escala or len(set(fechas)) != 2 or _parsear_fecha_en(fechas[0]) != corte:
            continue
        factor = 1000 if escala[1] == "thousands" else 1000000
        filas = {}
        for linea in bloque.splitlines():
            campos = [" ".join(c.split()) for c in linea.strip(" |").split("|") if c.strip()]
            if len(campos) not in (3, 4):
                continue
            if len(campos) == 4 and not re.fullmatch(r"[\d, ]+", campos[1]):
                continue
            valor = campos[-2].replace("$", "").replace(",", "").strip()
            if valor in ("—", "–", "-"):
                valor = "0"
            if re.fullmatch(r"\d+(?:\.\d+)?", valor):
                filas[campos[0]] = float(valor) * factor
            if campos[0].startswith("total liabilities and "):
                break
        activos = filas.get("total assets")
        patrimonio = filas.get("total stockholders' equity")
        cp, lp = filas.get("total current liabilities"), filas.get("total non-current liabilities")
        if (not activos or None in (patrimonio, cp, lp) or
                filas.get("total liabilities and stockholders' equity") != activos or
                abs(activos - patrimonio - cp - lp) > factor):
            continue
        caja = filas.get("cash", filas.get("cash and cash equivalents"))
        if caja is None:
            continue
        # Solo inferir ausencia de otros préstamos si los pasivos desglosados cuadran.
        partidas = ("accounts payable and accrued liabilities", "derivative liability",
                    "current portion of lease liabilities", "current portion of government assistance payable",
                    "short-term debt", "current portion of long-term debt", "lease liabilities",
                    "long-term debt", "government assistance payable", "deferred tax liability")
        faltan = [] if abs(sum(filas.get(k, 0) for k in partidas) - cp - lp) <= factor else ["pasivos sin desglosar"]
        if any("preferred" in k or "noncontrolling" in k or "non-controlling" in k for k in filas):
            faltan.append("revisar preferentes y minoritarios del anexo")
        leases = filas.get("lease liabilities", 0) + filas.get("current portion of lease liabilities", 0)
        operativos = any(k.startswith("right of use assets related to operating leases") for k in filas)
        if leases and (not operativos or any("finance lease" in k for k in filas)):
            faltan.append("clasificación de arrendamientos pendiente")
        deuda = sum(filas.get(k, 0) for k in ("short-term debt", "current portion of long-term debt",
                                             "long-term debt"))
        return dict(corte=corte, caja=caja, restringida=filas.get("restricted cash"),
                    activos=activos, patrimonio=patrimonio, deuda=deuda,
                    leases=leases,
                    minoritarios=None, preferentes=None, faltan=faltan, anexo=True)


def _buscar_balance_40f(informe, url, corte, avisos):
    base = url.rsplit("/", 1)[0]
    try:
        indice = sec_bytes(f"{base}/{informe['acc']}-index.htm", pausa=0.2, max_bytes=800000)
        anexos = [a for a in parsear_anexos_index_htm(indice) if a["tipo"].startswith("EX-99")]
        anexos.sort(key=lambda a: "financial statements" not in a["desc"].lower())
    except Exception as exc:
        avisos.append(f"Índice del 40-F no disponible ({exc}).")
        return
    for anexo in anexos:
        fuente = base + "/" + anexo["name"]
        try:
            texto_anexo = html_a_texto_limpio(sec_bytes(fuente, pausa=0.2))
            balance = _balance_anexo(texto_anexo, corte)
        except Exception as exc:
            avisos.append(f"No se pudo leer {fuente} ({exc}).")
            continue
        if balance:
            balance["fuente"] = fuente
            balance["texto_anexo"] = texto_anexo
            return balance
    avisos.append("No se pudo verificar un balance en USD en los anexos del 40-F.")


def _importe_tabla(celda, factor):
    valor = celda.replace("$", "").replace(",", "").strip()
    if valor in ("-", "—", "–"):
        return 0
    return round(float(valor) * factor, 2) if re.fullmatch(r"\d+(?:\.\d+)?", valor) else None


def _filas_sec(texto):
    for linea in texto.replace("\u200b", "").splitlines():
        if linea.strip().startswith("|"):
            celdas = [" ".join(c.split()).lower() for c in linea.split("|") if c.strip()]
            if celdas:
                yield celdas


def _balance_periodico(texto, corte, activos):
    """Solo acepta la primera columna si concuerda con la fecha y los activos XBRL."""
    if not texto or not activos:
        return {}, None
    for m in re.finditer(r"consolidated balance sheets?\b", texto, re.I):
        bloque = texto[m.end():m.end() + 12000]
        cab = re.split("current assets", bloque[:600], flags=re.I)[0]
        escala = re.search(r"in (?:USD )?(thousands|millions)\b", cab, re.I)
        if not escala:
            continue
        factor = 1000 if escala[1].lower() == "thousands" else 1000000
        filas = list(_filas_sec(cab))
        if not filas:
            continue
        fecha = next((f for f in filas[0] if re.match(_PAT_MESES_EN, f, re.I)), "")
        if fecha.endswith(",") and len(filas) > 1:
            fecha += " " + filas[1][0]
        if _parsear_fecha_en(fecha) != corte:
            continue
        valores = {}
        for fila in _filas_sec(bloque):
            if len(fila) not in (3, 4) or (len(fila) == 4 and not re.fullmatch(r"[\d, ]+", fila[1])):
                continue
            clave = fila[0]
            if clave in valores:
                if re.search(r"debt|notes payable|loans|short-term investments|total assets", clave):
                    break
                continue
            valor = _importe_tabla(fila[-2], factor)
            if valor is None:
                if re.search(r"debt|notes payable|loans|short-term investments|total assets", clave):
                    break
                continue
            valores[clave] = valor
            if clave.startswith("total liabilities") and "equity" in clave:
                if valor == valores.get("total assets") == activos:
                    return valores, factor
                break
    return {}, None


def _tramos_tabla(filas, texto, corte, factor):
    if not filas:
        return None
    grupo = "loans, notes payable, and other financial liabilities, "
    if grupo + "current portion" in filas and grupo + "less current portion" in filas:
        cp, lp = filas[grupo + "current portion"], filas[grupo + "less current portion"]
        if any(f[0] == "total carrying amount" and len(f) == 3 and
               _importe_tabla(f[1], factor) == cp + lp for f in _filas_sec(texto)):
            return cp, lp, "Préstamos y otros pasivos financieros contrastados con la nota de deuda"
    notas = ("notes payable", "convertible notes payable")
    sufijo = ", net of current portion"
    claves = {k + s for k in notas for s in ("", sufijo, ", related party")}
    if all(k in filas and k + sufijo in filas for k in notas):
        if any(re.search(r"\b(debt|loans?|borrowings|notes payable|credit facility)\b", k)
               and k not in claves for k in filas):
            return None
        cp = sum(filas[k] + filas.get(k + ", related party", 0) for k in notas)
        return cp, sum(filas[k + sufijo] for k in notas), "Pagarés ordinarios y convertibles del balance"
    if all(filas.get(k) is not None for k in ("current portion of debt", "debt, less current portion")):
        return filas["current portion of debt"], filas["debt, less current portion"], "Deuda del balance"
    for fecha in re.findall(rf"\b(?:the company|we) (?:has|had|have) no debt outstanding as of ({_FECHA_EVENTO})", texto, re.I):
        if _parsear_fecha_en(fecha) == corte and not any(
                v and re.search(r"\b(debt|loans?|borrowings|notes payable)\b", k) for k, v in filas.items()):
            return 0, 0, "Ausencia de deuda declarada expresamente al cierre"
    return None


def _cartera_cp(texto, corte, factor, total):
    """Acepta solo un desglose fechado que cuadre con las inversiones del balance."""
    if not total:
        return {}
    clases = {"u.s. treasury securities": "Tesoro de EE. UU.",
              "certificates of deposit": "Depósitos a plazo",
              "fixed income (corporate fixed income and bonds, agency securities)": "Otra renta fija",
              "publicly traded stock": "Acciones cotizadas",
              "warrants in publicly traded companies": "Warrants"}
    cartera = {}
    vigente = False
    for fila in _filas_sec(texto):
        fecha = next((_parsear_fecha_en(c) for c in fila if re.fullmatch(_FECHA_EVENTO, c, re.I)), "")
        if fecha:
            vigente = fecha == corte
            cartera = {}
        if not vigente or len(fila) < 3:
            continue
        valor = _importe_tabla(fila[-1], factor)
        if fila[0] in clases and valor is not None:
            if clases[fila[0]] in cartera:
                return {}
            cartera[clases[fila[0]]] = valor
        if fila[0] == "total short-term investments" and valor == total == sum(cartera.values()):
            return cartera
    return {}


def _principal_convertible(texto, corte, factor):
    """Nominal informativo de las notas, sin sumarlo al valor contable de la deuda."""
    if not factor:
        return None
    alias = set(re.findall(r"convertible senior notes due \d{4} \(the [“\"](\d{4} notes)[”\"]\)", texto.lower()))
    valores = {}
    vigente = False
    anterior = []
    for f in _filas_sec(texto):
        if len(f) >= 2 and re.fullmatch(_FECHA_EVENTO, f[-2], re.I):
            vigente = _parsear_fecha_en(f[-2]) == corte
            valores = {}
        elif len(f) == 2 and re.fullmatch(r"20\d\d", f[0]) and len(anterior) >= 2:
            vigente = _parsear_fecha_en(anterior[-2] + " " + f[0]) == corte
            valores = {}
        anterior = f
        if not vigente:
            continue
        if f[0] in ("total outstanding principal", "total debt, net of unamortized issuance costs"):
            if valores and len(f) >= 3:
                return sum(valores.values())
            vigente = False
        elif len(f) >= 3 and (f[0] in alias or re.fullmatch(r"20\d\d(?: \(\w+\))? convertible notes", f[0])):
            importe = _importe_tabla(f[-2], factor)
            if importe is None or f[0] in valores:
                return None
            valores[f[0]] = importe
    return None


def _eventos_financieros(cik, registros, cache, corte, hoy):
    eventos = []
    for r in registros:
        if r["form"] not in ("8-K", "8-K/A", "6-K") or not corte < r["date"] <= hoy.isoformat():
            continue
        url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{r['acc_nodash']}/{r['doc']}"
        texto = " ".join(cache.get(url, "").lower().split())
        items = r.get("items", "")
        # La fecha del 8-K puede ser posterior a la transacción (p. ej., resultados).
        efectiva = r.get("reportDate") or ""
        if efectiva and efectiva <= corte:
            continue
        if "2.02" in items and not any(i in items for i in ("1.01", "2.01", "2.03")):
            continue
        if not texto and "1.01" in items and "2.03" not in items:
            try:
                texto = " ".join(html_a_texto_limpio(sec_bytes(url, pausa=0.2)).lower().split())
            except Exception:
                texto = ""
            if not texto:
                eventos.append(("Posible financiación sin verificar", f"[{r['form']} del {r['date']}]({url})"))
                continue
        if re.search(r"\b(?:drew|borrowed|repaid|redeemed|issued) (?:an aggregate (?:principal )?amount of )?\$[\d,.]+ (?:million|billion)[^.;]{0,110}(?:notes|loan|facility|debt|credit)", texto):
            tipo = "Posible disposición, emisión o amortización"
        elif "2.03" in items or re.search(r"entered into [^.]{0,120}(?:credit agreement|loan agreement)", texto):
            tipo = "Modificación de financiación" if "amendment" in texto else "Acuerdo de financiación"
        elif "2.01" in items or re.search(r"completed (?:the previously announced |the )?acquisition of", texto):
            tipo = "Operación corporativa con posible impacto en caja"
        else:
            continue
        eventos.append((tipo, f"[{r['form']} del {r['date']}]({url})"))
    return eventos


def _balance_ev(facts, informe, url, avisos, texto=""):
    corte = (informe or {}).get("reportDate")
    if not parsear_fecha_iso(corte):
        return None
    gaap = _combinar_taxonomias(facts)
    faltan = []
    usados = []

    def dato(*tags):
        for tag in tags:
            filas = gaap.get(tag, {}).get("units", {}).get("USD", [])
            valores = {_a_float(x.get("val")) for x in filas if x.get("end") == corte
                       and not x.get("start") and x.get("accn") == informe["acc"]}
            valores.discard(None)
            if len(valores) > 1:
                faltan.append(f"valores incompatibles de {tag}")
                return None
            if valores:
                usados.append(tag)
                return valores.pop()

    caja = dato("CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents")
    activos = dato("Assets")
    cp = dato("DebtCurrent", "CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings")
    vencen = dato("LongTermDebtCurrent")
    corto = dato("ShortTermBorrowings")
    lp = dato("LongTermDebtNoncurrent", "LongTermBorrowings")
    total = dato("LongTermDebt")
    conv_cp = dato(*TAGS_DEUDA_CP_CONV)
    conv_lp = dato(*TAGS_DEUDA_LP_CONV)
    if informe["form"] == "40-F" and (caja is None or activos is None or
            (lp is None and total is None) or (cp is None and vencen is None and corto is None)):
        anexo = _buscar_balance_40f(informe, url, corte, avisos)
        if anexo:
            return anexo
    if caja is None or activos is None:
        faltan.append("caja libre o activos del cierre")
    filas, factor = _balance_periodico(texto, corte, activos)
    tramos = _tramos_tabla(filas, texto, corte, factor)
    origen = ""
    if tramos:
        cp_tab, lp_tab, origen = tramos
        if ((cp is not None and cp != cp_tab) or (lp is not None and lp != lp_tab)
                or (total is not None and total > cp_tab + lp_tab)):
            faltan.append("conflicto entre balance y deuda XBRL")
        else:
            cp, lp = cp_tab, lp_tab
        if "convertible notes payable" in filas:
            for valor, clave in ((conv_cp, "convertible notes payable"),
                                 (conv_lp, "convertible notes payable, net of current portion")):
                if valor is not None and valor != filas.get(clave):
                    faltan.append("convertibles incompatibles con el balance")
            conv_cp = filas["convertible notes payable"] + filas.get("convertible notes payable, related party", 0)
            conv_lp = filas.get("convertible notes payable, net of current portion")
    inversiones = filas.get("short-term investments")
    cartera = _cartera_cp(texto, corte, factor, inversiones)
    nominal = _principal_convertible(texto, corte, factor)
    if total is not None and lp is not None and vencen is None:
        vencen = total - lp
        if vencen < 0:
            faltan.append("deuda no corriente mayor que el total")
    if total is not None and lp is None:
        # LongTermDebt incluye vencimientos corrientes. No añadirlos otra vez.
        if vencen is not None:
            lp = total - vencen
        elif cp is None and corto is not None:
            lp = total
            vencen = 0
    if cp is None and (vencen is not None or corto is not None):
        cp = (vencen or 0) + (corto or 0)
    if lp is None or cp is None:
        faltan.append("tramos de deuda sin confirmar")
    if ((lp is not None and (lp < 0 or (conv_lp or 0) > lp)) or
            (cp is not None and max((conv_cp or 0), (vencen or 0) + (corto or 0)) > cp)):
        faltan.append("desglose de deuda incompatible con los totales")
    if None not in (total, lp, vencen) and abs(total - lp - vencen) > 1:
        faltan.append("total de deuda a largo plazo incompatible")
    fin = dato("FinanceLeaseLiability")
    fin_cp, fin_lp = dato("FinanceLeaseLiabilityCurrent"), dato("FinanceLeaseLiabilityNoncurrent")
    if fin is None and (fin_cp is not None or fin_lp is not None):
        if None in (fin_cp, fin_lp):
            faltan.append("arrendamientos financieros incompletos")
        fin = (fin_cp or 0) + (fin_lp or 0)
    if None not in (fin, fin_cp, fin_lp) and abs(fin - fin_cp - fin_lp) > 1:
        faltan.append("total de arrendamientos financieros incompatible")
    deuda = None if None in (cp, lp) else cp + lp + (fin or 0)
    combinado = dato("LongTermDebtAndFinanceLeaseObligations", "LongTermDebtAndCapitalLeaseObligations")
    if combinado is not None and (lp is None or vencen is None or
                                  abs(combinado - lp - vencen - (fin or 0)) > 1):
        faltan.append("deuda y arrendamientos sin conciliar")
    op = dato("OperatingLeaseLiability")
    if op is None:
        oc, ol = dato("OperatingLeaseLiabilityCurrent"), dato("OperatingLeaseLiabilityNoncurrent")
        if None not in (oc, ol):
            op = oc + ol
    minor = dato("MinorityInterest", "NoncontrollingInterestInNonredeemableNoncontrollingInterest")
    matriz = dato("StockholdersEquity")
    grupo = dato("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
    if None not in (matriz, grupo):
        if minor is None:
            minor = grupo - matriz
        elif abs(grupo - matriz - minor) > 1:
            faltan.append("participaciones minoritarias incompatibles")
    rescate = dato("PreferredStockRedemptionValue")
    pref = rescate if rescate is not None else dato("PreferredStockValue")
    if (dato("RedeemableNoncontrollingInterestEquityCarryingAmount") or dato("TemporaryEquityCarryingAmount")
            or (pref and rescate is None)):
        faltan.append("revisar valor económico de preferentes o capital rescatable")
    return dict(corte=corte, fuente=url, caja=caja, activos=activos, patrimonio=dato(*TAGS_EQUITY),
                restringida=dato(*TAGS_CAJA_REST), deuda=deuda, leases=op, financieros=fin,
                convertibles=(conv_cp or 0) + (conv_lp or 0) if conv_cp is not None or conv_lp is not None else None,
                inversiones=inversiones, cartera=cartera, origen=origen, nominal=nominal,
                minoritarios=minor, preferentes=pref, faltan=faltan, etiquetas=list(dict.fromkeys(usados)))


def _auditar_ev(mercado, acciones, balance, hoy):
    """Devuelve una copia del snapshot y el detalle del contraste independiente."""
    m = dict(mercado)
    m["multiples_ev_validos"] = False
    motivos = []
    precio, cap, proveedor = (_a_float(m.get(k)) for k in ("precio", "mcap", "ev"))
    capital = None
    if precio and precio > 0 and acciones.get("cantidad") and m.get("moneda") == "USD":
        capital = precio * acciones["cantidad"]
    if not capital or not cap or cap <= 0 or abs(capital - cap) > 0.10 * cap:
        motivos.append("capitalización sin confirmar")
    elif acciones.get("canje"):
        m["estado_mcap"] = "RECONCILIADO POR ESTRUCTURA ACCIONARIAL"
        m["detalle_ev"] = "NO USAR · Revisar el solapamiento entre minoritarios y unidades canjeables."
        m["detalle_mcap"] = (f"{m['estado_mcap']} · {fmt_usd(capital)} con unidades canjeables. "
                             "El recuento del proveedor tiene otra base.")
    multiclase = acciones.get("clases")
    fecha_acc = parsear_fecha_iso(acciones.get("fecha"))
    if not fecha_acc or not 0 <= (hoy - fecha_acc).days <= 180:
        motivos.append("fecha de acciones ausente o fuera de ventana")
    if acciones.get("pendientes"):
        motivos.append("movimientos de acciones pendientes")
    lineas = ["### Contraste del EV con la SEC"]
    if not balance:
        motivos.append("sin balance fechado")
    else:
        b = balance
        motivos.extend(b["faltan"])
        if not 0 <= (hoy - parsear_fecha_iso(b["corte"])).days <= 180:
            motivos.append("balance futuro o de más de 180 días")
        lineas.extend([f"\n[Balance del {b['corte']}]({b['fuente']}) · USD · Acciones al {acciones.get('fecha') or 's/d'}",
                       "\n| Partida | Valor |", "|---|---:|"])
        for campo, nombre in (("activos", "Activos"), ("patrimonio", "Patrimonio"),
                              ("caja", "Caja disponible"), ("restringida", "Caja restringida excluida"),
                              ("inversiones", "Inversiones a corto plazo"),
                              ("nominal", "Nominal convertible informativo, sin suma adicional"),
                              ("deuda", "Deuda financiera"), ("convertibles", "Convertibles dentro de la deuda"),
                              ("financieros", "Arrendamientos financieros incluidos"),
                              ("leases", "Arrendamientos separados del EV"), ("minoritarios", "Minoritarios"),
                              ("preferentes", "Preferentes")):
            lineas.append(f"| {nombre} | {fmt_usd(b.get(campo), dec=3)} |")
        if b.get("origen"):
            lineas.append("\n" + b["origen"] + ".")
        if b.get("etiquetas"):
            lineas.append("\nEtiquetas del cierre · " + ", ".join(b["etiquetas"]))
        escenario = None
        if multiclase:
            if (not motivos and acciones.get("canje") and None not in (b["deuda"], b["caja"])
                    and b.get("origen")):
                escenario = capital + b["deuda"] + (b["preferentes"] or 0) - b["caja"]
                m["ev_canje"] = escenario
                lineas.append(f"\nEscenario Up-C de canje total · **{fmt_usd(escenario, 2)}**. "
                              "Supone que todos los minoritarios corresponden a las unidades ya incluidas. "
                              "Verificar si existen otros socios externos antes de usarlo.")
            motivos.append("posible solapamiento entre unidades canjeables y minoritarios")
        if not motivos and capital and None not in (b["deuda"], b["caja"]):
            ev = capital + b["deuda"] + (b["minoritarios"] or 0) + (b["preferentes"] or 0) - b["caja"]
            m["ev_sec"] = ev
            lineas.append(f"\nEV indicativo de **{fmt_usd(ev, dec=2)}** con capitalización de {fmt_usd(capital, dec=2)} "
                          "más deuda, minoritarios y preferentes menos caja disponible. "
                          "Las partidas opcionales sin dato no se suman.")
            if proveedor and proveedor > 0 and ev > 0:
                diferencia = (ev - proveedor) / proveedor * 100
                lineas.append(f" Diferencia frente al EV del proveedor de {diferencia:+.2f} %.")
                if abs(diferencia) > 15:
                    motivos.append("diferencia de EV superior al 15 %")
            else:
                motivos.append("EV sin referencia positiva")
        else:
            motivos.append("EV independiente sin verificar")
        referencia = m.get("ev_sec", escenario)
        if b.get("inversiones") and referencia is not None:
            lineas.append("\n#### Sensibilidad a inversiones a corto plazo")
            cartera = b.get("cartera", {})
            if cartera:
                for clase, importe in cartera.items():
                    lineas.append(f"- {clase} · {fmt_usd(importe, 3)}")
                defensivos = sum(cartera.get(k, 0) for k in ("Tesoro de EE. UU.", "Depósitos a plazo"))
                renta_fija = defensivos + cartera.get("Otra renta fija", 0)
                for nombre, monto in (("Tesoro y depósitos", defensivos), ("Incluyendo otra renta fija", renta_fija)):
                    if monto:
                        lineas.append(f"- {nombre} · EV de {fmt_usd(referencia - monto, 3)}")
            else:
                lineas.append("Desglose de liquidez sin confirmar.")
            m["ev_ajustado_cp"] = referencia - b["inversiones"]
            lineas.append(f"- EV descontando toda la cartera · {fmt_usd(m['ev_ajustado_cp'], 3)}")
            lineas.append("Los escenarios suponen disponibilidad al valor contable. No sustituyen al EV base "
                          "ni habilitan múltiplos. Se excluyen inversiones restringidas.")
        if b.get("eventos"):
            lineas.append("\n#### Financiación y operaciones comunicadas después del cierre")
            for tipo, fuente in b["eventos"]:
                lineas.append(f"- {tipo} · {fuente}")
                if tipo.startswith(("Posible", "Operación", "Acuerdo")) and "revisar movimientos posteriores al cierre" not in motivos:
                    motivos.append("revisar movimientos posteriores al cierre")
            lineas.append("Sin ajuste automático. El límite de una línea de crédito no equivale al saldo dispuesto.")
    if not mercado.get("multiples_ev_validos"):
        motivos.append("control del proveedor pendiente")
    if motivos:
        m["estado_ev"] = "NO USAR"
        lineas.append("\n**Múltiplos de EV bloqueados** · " + ", ".join(motivos) + ".")
    else:
        m["multiples_ev_validos"] = True
        lineas.append("\nEV dentro de tolerancia. Los denominadores de los múltiplos proceden del proveedor.")
    for clave, etiqueta in (("ev_rev", "EV/Ventas"), ("ev_ebitda", "EV/EBITDA")):
        valor = _a_float(m.get(clave))
        if motivos:
            causa = "EV pendiente de verificación"
        elif valor is None:
            causa = "proveedor sin dato"
        elif valor <= 0:
            causa = f"ratio del proveedor no positivo ({valor:g}×)"
        else:
            continue
        lineas.append(f"- {etiqueta} bloqueado · {causa}.")
    return m, "\n".join(lineas)


def validar_snapshot_mercado(datos, tolerancia_mcap_pct=10.0, tolerancia_ev_pct=15.0):
    """Contrasta las métricas del proveedor; es un control orientativo, no una valoración contable."""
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
        estado_mcap = "COHERENTE (APROX.)" if diff_mcap <= tolerancia_mcap_pct else "DATO INCONSISTENTE"
        detalle_mcap = (
            f"{estado_mcap}: precio × acciones = {fmt_usd(mcap_calculada)}; "
            f"capitalización del proveedor = {fmt_usd(mcap)}; diferencia {diff_mcap:.1f}% "
            f"(tolerancia orientativa {tolerancia_mcap_pct:.0f}%)."
        )
    else:
        estado_mcap = "NO VERIFICABLE"
        detalle_mcap = "NO VERIFICABLE: faltan precio, acciones en circulación o capitalización."

    ev_calculado = None
    diff_ev = None
    if estado_mcap != "COHERENTE (APROX.)":
        estado_ev = "NO USAR"
        detalle_ev = "NO USAR: la capitalización no ha superado el control de coherencia."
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
            estado_ev = "COHERENTE (APROX.)" if diff_ev <= tolerancia_ev_pct else "DATO INCONSISTENTE"
            detalle_ev = (
                f"{estado_ev}: MCap + deuda total − caja total = {fmt_usd(ev_calculado)}; "
                f"EV del proveedor = {fmt_usd(ev)}; diferencia {diff_ev:.1f}% "
                f"(tolerancia orientativa {tolerancia_ev_pct:.0f}%)."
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
        "multiples_ev_validos": (
            estado_mcap == "COHERENTE (APROX.)"
            and estado_ev == "COHERENTE (APROX.)"
        ),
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
    return validar_snapshot_mercado(datos)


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
        cierres = b.get("reportDate") or []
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
                "reportDate": cierres[i] if i < len(cierres) else "",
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

    if ultimo_per and ultimo_per["form"] == "40-F":
        _completar_40f(facts, txt_p, url_per, ultimo_per["date"], errores)

    txt_k = ""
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
    cache_acciones = {}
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
            cuerpo = html_a_texto_limpio(raw_8)
            cache_acciones[url_doc] = cuerpo
            txt_8 = recortar_safe_harbor(recortar_portada_8k(cuerpo))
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

    acciones = {}
    conciliacion = _conciliar_acciones_sec(
        cik, registros, ultimo_per, txt_p, facts, cache_acciones, mkt, hoy, acciones
    )
    balance = _balance_ev(facts, ultimo_per, url_per, errores, txt_p)
    if balance:
        balance["eventos"] = _eventos_financieros(cik, registros, cache_acciones, balance["corte"], hoy)
    mkt, detalle_sec = _auditar_ev(mkt, acciones, balance, hoy)

    def multiplo_ev(clave):
        valor = _a_float(mkt.get(clave))
        if not mkt.get("multiples_ev_validos") or valor is None or valor <= 0:
            return "NO USAR"
        return f"{valor}×"

    # Sección 1: Mercado
    out.append("## 1. Foto de mercado\n")
    if mkt.get("fuente") == "yfinance":
        out.append("| Métrica | Valor | Métrica | Valor |")
        out.append("|---|---:|---|---:|")
        mcap_txt = fmt_usd(mkt.get("mcap"))
        if mkt.get("estado_mcap") != "COHERENTE (APROX.)":
            mcap_txt += f" ({mkt.get('estado_mcap') or 'NO VERIFICABLE'})"
        out.append(f"| Precio | {fmt_px(mkt.get('precio'))} {mkt.get('moneda', '')} | Cap. bursátil | {mcap_txt} |")
        ev_txt = fmt_usd(mkt.get("ev"))
        if mkt.get("estado_ev") != "COHERENTE (APROX.)":
            ev_txt += f" ({mkt.get('estado_ev') or 'NO VERIFICABLE'})"
        out.append(f"| EV | {ev_txt} | Acciones / Float | {fmt_usd(mkt.get('acciones')).replace('$', '')} / {fmt_usd(mkt.get('float_acc')).replace('$', '')} |")
        out.append(f"| Rango 52s | {fmt_px(mkt.get('min_52s'))} – {fmt_px(mkt.get('max_52s'))} | Media 50d / 200d | {fmt_px(mkt.get('ma_50'))} / {fmt_px(mkt.get('ma_200'))} |")
        out.append(f"| Short % Float | {fmt_pct(mkt.get('short_pct_float'), signo=False)} | Short Ratio / Beta | {mkt.get('short_ratio') or 's/d'} / {mkt.get('beta') or 's/d'} |")
        out.append(f"| Consenso | {mkt.get('rating') or 's/d'} ({mkt.get('n_analistas') or 0} an.) | Target medio (rango) | {fmt_px(mkt.get('target_mean'))} ({fmt_px(mkt.get('target_low'))}–{fmt_px(mkt.get('target_high'))}) |")
        ev_rev_txt = multiplo_ev("ev_rev")
        ev_ebitda_txt = multiplo_ev("ev_ebitda")
        out.append(f"| EV/Ventas · EV/EBITDA | {ev_rev_txt} · {ev_ebitda_txt} | P/B · PER fwd | {mkt.get('pb') or 's/d'}× · {mkt.get('pe_fwd') or 's/d'}× |")
        out.append(f"| Empleados | {mkt.get('empleados') or 's/d'} | Web / IR | {mkt.get('web') or 's/d'} · {mkt.get('ir_web') or 's/d'} |")
        out.append(f"- **Control de Market Cap (snapshot del proveedor):** {mkt.get('detalle_mcap', 'NO VERIFICABLE')}")
        out.append(f"- **Control de EV (snapshot del proveedor):** {mkt.get('detalle_ev', 'NO VERIFICABLE')}")
        out.append("- _Control orientativo: caja/deuda, leases, acciones y marcas temporales pueden diferir de XBRL; contrastar balance y clases de acciones antes de usar múltiplos como dato definitivo._")
    elif mkt.get("fuente") == "yahoo_chart_v8":
        out.append(f"- **Precio (respaldo Yahoo v8):** {fmt_px(mkt.get('precio'))} {mkt.get('moneda', '')} · Rango 52s: {fmt_px(mkt.get('min_52s'))}–{fmt_px(mkt.get('max_52s'))} · Media 200d: {fmt_px(mkt.get('ma_200'))} · Var. 1a: {fmt_pct(mkt.get('chg_1y'))}")
    else:
        out.append(f"_Sin datos de mercado ({mkt.get('error', 'sin conexión')})._")
    out.append("")

    if not ultimo_per and not mkt.get("precio"):
        debut = _debut_previsto(bloques_8k, ticker, hoy)
        if debut:
            out.append(debut + "\n")
    out.extend([conciliacion, "", detalle_sec, ""])
    if balance and balance.get("anexo"):
        out.append("El balance del anexo anterior prevalece sobre las partidas históricas de Company Facts.\n")

    anexo_financiero = (balance or {}).get("texto_anexo")
    out.append(informe_dilucion(anexo_financiero or txt_p, (ultimo_per or {}).get("reportDate"), mkt, balance,
                                 acciones, txt_k, balance["fuente"] if anexo_financiero else url_per, url_10k_extra, hoy))
    out.append("")

    # Sección 2: XBRL
    out.append("## 2. Resumen oficial XBRL (verificación rápida)\n")
    out.append(generar_resumen_xbrl(facts, texto_filing=txt_p, filing_date_iso=(ultimo_per["date"] if ultimo_per else ""), avisos=errores,
                                     corte=(ultimo_per or {}).get("reportDate")))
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
def _agregar_serie_diaria(total_data_chart_lista, corte=None):
    """Ventanas de días UTC cerrados. Un hueco no equivale a cero."""
    corte = corte or (datetime.now(timezone.utc).date() - timedelta(days=1))
    series = []
    conflictos = 0
    for serie in total_data_chart_lista:
        datos = {}
        for par in serie or []:
            if not isinstance(par, (list, tuple)) or len(par) < 2:
                continue
            dt = dt_utc_desde_ts(par[0])
            val = _a_float(par[1])
            if not dt or dt.date() > corte or val is None:
                continue
            dia = dt.date()
            if dia in datos and datos[dia] != val:
                datos[dia] = None
                conflictos += 1
            else:
                datos[dia] = val
        if not datos:
            return None
        series.append(datos)
    if not series:
        return None
    comunes = set.intersection(*(set(s) for s in series))
    valores = {d: sum(s[d] for s in series) for d in comunes if all(s[d] is not None for s in series)}
    if not valores:
        return None

    def suma(n, inicio=0):
        tramo = [valores.get(corte - timedelta(days=i)) for i in range(inicio, inicio+n)]
        return sum(tramo) if None not in tramo else None

    d30, prev = suma(30), suma(30, 30)
    mensual = []
    fin = corte
    for _ in range(12):
        ini = fin.replace(day=1)
        mensual.append((ini.isoformat()[:7], suma(fin.day, (corte-fin).days)))
        fin = ini - timedelta(days=1)
    return dict(ultimo_dia=max(valores).isoformat(), corte=corte.isoformat(),
                dias30=sum(corte-timedelta(days=i) in valores for i in range(30)),
                conflictos=conflictos, d30=d30, d30_prev=prev, d90=suma(90), d365=suma(365),
                mom_pct=(d30/prev-1)*100 if d30 is not None and prev and prev > 0 else None,
                anual_30d=d30*12 if d30 is not None else None, mensual=mensual)


def _ratio_series(numerador, denominador):
    if not numerador or not denominador or numerador["corte"] != denominador["corte"]:
        return None
    if set(numerador["slugs"]) != set(denominador["slugs"]):
        return None
    n, d = numerador["d30"], denominador["d30"]
    return n / d * 100 if n is not None and d and d > 0 else None


def _historico_tvl(valores, corte, dias):
    objetivo = corte - timedelta(days=dias)
    puntos = {v for v, ts in valores if v is not None and (dt := dt_utc_desde_ts(ts))
              and dt.date() == objetivo}
    return puntos.pop() if len(puntos) == 1 else None


def _resolver_slugs_llama(objetivo, protocolos, alias_cfg):
    """Devuelve lista de protocolos coincidentes deduplicando `parentProtocol` según `llama_sumar`."""
    obj_low = objetivo.strip().lower()
    claves = set(k.lower() for k in (alias_cfg.get("llama_keys") or []))
    if not claves:
        claves.add(obj_low)

    por_slug = {(p.get("slug") or "").lower(): p for p in protocolos if p.get("slug")}
    if alias_cfg.get("modulo_exacto"):
        clave = alias_cfg["modulo_exacto"]
        return [por_slug[clave]] if clave in por_slug else []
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
    if alias_cfg.get("modulo_exacto"):
        return [(alias_cfg["modulo_exacto"], [])]
    if alias_cfg.get("gecko_id") == "sky":
        return [("sky", ["sky-lending", "sky-money", "makerdao"])]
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
    """Una serie por familia. Los alias alternativos pueden representar la misma actividad."""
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
        if chart and isinstance(chart, list):
            series.append(chart)
            usados.append(sl)
        return isinstance(chart, list) and bool(chart)

    for padre, hijos in grupos:
        for slug in dict.fromkeys([padre] + hijos):
            if slug in usados:
                break
            if intenta(slug):
                if slug != padre:
                    fallos.append(f"{dtype} · Cobertura parcial de {padre} con {slug}. Sin sumar alias.")
                break
        else:
            if len(grupos) > 1:
                return [], [], fallos + [f"{dtype} · Familia sin datos ({padre}). Total suspendido."]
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
    if not mcap or not fdv or mcap <= 0 or fdv <= 0 or mcap > fdv:
        return None, "s/d"
    ratio = (mcap / fdv) * 100
    if ratio < 15:
        return ratio, "🔴⚠️ Overhang extremo / revisar migración (<15%)"
    if ratio < 50:
        return ratio, "🔴 Dilución elevada (<50%)"
    if ratio < 75:
        return ratio, "🟡 Circulante moderado (50–74%)"
    return ratio, "🟢 MCap/FDV ≥75%"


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
                tvl_vals = [(_a_float(x.get("totalLiquidityUSD")), x.get("date")) for x in serie_tvl if isinstance(x, dict) and _a_float(x.get("totalLiquidityUSD")) is not None and dt_utc_desde_ts(x.get("date"))]
                peak_val, peak_ts = max(tvl_vals, key=lambda x: x[0]) if tvl_vals else (None, None)
                def _tvl_hace(d_atras):
                    if len(modulos_rep) > 1:
                        return None
                    return _historico_tvl(tvl_vals, datetime.now(timezone.utc).date(), d_atras)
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
    corte_utc = datetime.now(timezone.utc).date() - timedelta(days=1)
    metricas_llama = {}
    grupos_fees = _grupos_fees(alias_cfg, modulos, modulos_rep, obj_low)
    for dtype in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue", "dailySupplySideRevenue", "dailyBribesRevenue"):
        series_ok, usados, fallos = _consultar_fees(grupos_fees, dtype, lambda u: get_json(u, pausa=0.25, timeout=30))
        if dtype != "dailyBribesRevenue":
            errores.extend(fallos)
        agg = _agregar_serie_diaria(series_ok, corte_utc)
        if agg:
            if agg["conflictos"]:
                errores.append(f"{dtype} · Hay valores diarios contradictorios. Se excluyen esos días.")
            if agg["dias30"] < 30:
                errores.append(f"{dtype} · {agg['dias30']}/30 días. Último dato común {agg['ultimo_dia']}.")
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
        importes = [_a_float((p.get("circulating") or {}).get("peggedUSD")) for p in pegs]
        validos = [valor for valor in importes if valor is not None]
        macro_stables_txt = fmt_usd(sum(validos) if validos else None)
        ssyms = {x.upper() for x in (alias_cfg.get("stable_syms") or [])}
        if ssyms:
            for p in pegs:
                if (p.get("symbol") or "").upper() in ssyms:
                    circ = _a_float((p.get("circulating") or {}).get("peggedUSD"))
                    c_m = _a_float((p.get("circulatingPrevMonth") or {}).get("peggedUSD")) or 0
                    chg_m = ((circ / c_m) - 1) * 100 if circ is not None and c_m > 0 else None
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
                matches = [c for c in coins if (c.get("id") or "").lower() == obj_low]
                matches = matches or [c for c in coins if (c.get("symbol") or "").lower() == obj_low]
                if len(matches) == 1:
                    gecko_id = matches[0].get("id")
                else:
                    errores.append("CoinGecko sin identidad inequívoca. Cotización omitida.")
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
        dias=dias,
        limite=8,
    )

    noticias = [n for n in noticias if parsear_fecha_iso(n["fecha"])
                and hoy - timedelta(days=dias) <= parsear_fecha_iso(n["fecha"]) <= hoy]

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
        if num and num > 0 and den and den > 0:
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
        out.append("\n**Volumen por mercado según CoinGecko (sin medir profundidad del libro)**")
        out.append(" · ".join(f"{ex} ({fmt_usd(v)})" for ex, v in top_ex))
        if vol24 is not None and any(v > vol24 for _, v in top_ex):
            out.append("**Volumen sin conciliar.** Un mercado supera el volumen global de 24 h. Verificar cobertura y filtros.")
    out.append("")

    # Sección 2: Tracción On-Chain (TVL, Fees, Revenue, Yields)
    out.append("## 2. TVL e ingresos reportados (DeFiLlama)\n")
    if tvl_total_actual > 0:
        def _chg_tvl(base):
            return fmt_pct(((tvl_total_actual / base) - 1) * 100) if (base and base > 0 and tvl_total_actual > 0) else "s/d"
        out.append(
            f"- **TVL del módulo seleccionado:** **{fmt_usd(tvl_total_actual)}** · Pico histórico: {fmt_usd(tvl_det.get('peak'))} ({tvl_det.get('peak_date', 's/d')}) · "
            f"Var.: 7d {_chg_tvl(tvl_det.get('t7'))} · 30d {_chg_tvl(tvl_det.get('t30'))} · 90d {_chg_tvl(tvl_det.get('t90'))} · 1a {_chg_tvl(tvl_det.get('t365'))}"
        )
        chains = [(k, _a_float(v) or 0) for k, v in (tvl_det.get("chains") or {}).items() if (_a_float(v) or 0) > 10_000 and "-" not in k and k.lower() not in ("staking", "borrowed", "pool2", "vesting")]
        if chains:
            chains.sort(key=lambda x: -x[1])
            out.append("- **Cadenas principales:** " + " · ".join(f"{k}: {fmt_usd(v)}" for k, v in chains[:8]))
    else:
        out.append("- **TVL:** s/d o no aplicable.")

    if mod_dom.get("slug") == "hyperliquid-bridge":
        out.append("El TVL corresponde al puente. Las comisiones pueden cubrir todo el protocolo.")
    if metricas_llama:
        out.append(f"\nCorte UTC del {corte_utc}. Ventanas completas hasta ese día. Un hueco se muestra como s/d. "
                   "Los múltiplos usan 30 días × 12, una estimación distinta del acumulado de 365 días.")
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
        rev = metricas_llama.get("dailyRevenue")
        tasa = _ratio_series(rev, metricas_llama.get("dailyFees"))
        captura = _ratio_series(metricas_llama.get("dailyHoldersRevenue"), rev)
        out.append(f"\n- **Rev/Fees 30d** {fmt_pct(tasa, signo=False)} · "
                   f"**HoldersRev/Rev 30d** {fmt_pct(captura, signo=False)}")
        out.append("Solo se comparan las mismas fuentes con denominador positivo. "
                   "Holders Revenue puede incluir recompras. No implica distribución directa.")

        # Histórico mensual últimos 12 meses (Fees vs Revenue vs HoldersRev)
        meses_set = set()
        for dt in ("dailyFees", "dailyRevenue", "dailyHoldersRevenue"):
            if dt in metricas_llama:
                meses_set.update(k for k, _ in metricas_llama[dt]["mensual"])
        if meses_set:
            out.append("\n**Serie mensual (el último mes llega hasta el corte UTC)**\n")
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
    out.append(f"## 6. Titulares recientes filtrados ({dias} días)\n")
    if noticias:
        for n in noticias:
            out.append(f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*")
    else:
        out.append("_Sin noticias relevantes tras filtro de ruido._")
    out.append("")

    # Sección 7: Qué queda fuera
    out.append("## 7. Nota de cobertura manual\n")
    out.append("- Calendario exacto de *unlocks* futuros tras muro de pago/Cloudflare (Tokenomist) o discusiones de foros propios (Discourse/Tally) no siempre están en API pública; verificar el calendario por separado. MCap/FDV no mide el calendario de emisiones.")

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
        "tier1": f"BN:{'Sí' if en_bn else ('No' if en_bn is False else 's/d')} / CB:{'Sí' if en_cb else ('No' if en_cb is False else 's/d')}",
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
    if carril == "ONCHAIN":
        try:
            registro = json.loads(Path("datos/registro_clasificacion.json").read_text(encoding="utf-8"))
            if any(a.get("carril") == "A" and str(a.get("ticker", "")).upper() == obj.upper()
                   for a in registro.get("activos", [])):
                print(f"::warning::{obj.upper()} está registrado como empresa SEC. Se respeta ONCHAIN.")
        except (OSError, ValueError):
            pass
    if carril != "ONCHAIN" and (SUFIJOS_INTL.search(obj) or obj.upper() in ALIAS_INTL):
        return "INTL", ALIAS_INTL.get(obj.upper(), obj.upper())
    if carril == "INTL":
        return "INTL", obj.upper()
    if carril in ("SEC", "AUTO") and _es_token_registrado(obj.upper()):
        print(f"[AVISO] {obj.upper()} es un token en tu registro: se usa el carril ONCHAIN.")
        return "ONCHAIN", obj
    return ("SEC" if carril == "AUTO" else carril), obj


def _anuales_intl(emisor):
    """No combinar ejercicios distintos ni inferir la moneda contable de la cotización."""
    series = {}
    for tabla, campos in (
        ("income_stmt", ("Total Revenue", "Operating Revenue", "Operating Income", "Net Income")),
        ("balance_sheet", ("Cash And Cash Equivalents", "Total Debt")),
        ("cashflow", ("Operating Cash Flow", "Capital Expenditure")),
    ):
        try:
            df = getattr(emisor, tabla)
            for col in df.columns:
                fecha = col.date().isoformat()
                if fecha > date.today().isoformat():
                    continue
                fila = series.setdefault(fecha, {})
                for campo in campos:
                    if campo in df.index:
                        fila[campo] = _a_float(df.at[campo, col])
        except Exception:
            continue
    return {f: v for f, v in series.items() if any(x is not None for x in v.values())}


def _resumen_intl(series, divisa):
    if not series or not divisa:
        return ["_Cuentas anuales sin datos o sin moneda contable confirmada._"]
    corte = max(series)
    datos = series[corte]
    lineas = [f"Ejercicio cerrado el {corte}. Millones de {divisa}. Fuente orientativa de Yahoo Finance.",
              "", "| Concepto | Importe |", "|---|---:|"]
    for nombre, campo in (("Ingresos", "Total Revenue"), ("Resultado operativo", "Operating Income"),
                          ("Resultado neto", "Net Income"), ("Caja y equivalentes", "Cash And Cash Equivalents"),
                          ("Deuda total", "Total Debt"), ("Flujo operativo", "Operating Cash Flow"),
                          ("CapEx con signo del proveedor", "Capital Expenditure")):
        v = datos.get(campo)
        if campo == "Total Revenue" and v is None and datos.get("Operating Revenue") is not None:
            lineas.append("| Ingresos totales | s/d |")
            nombre, v = "Ingresos de explotación (Operating Revenue)", datos["Operating Revenue"]
        valor = "s/d" if v is None else f"{v/1e6:,.3f}"
        lineas.append(f"| {nombre} | {valor} |")
    return lineas


def _foto_yahoo(ticker):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range=1y&interval=1d"
    try:
        meta = get_json(url, pausa=0.3)["chart"]["result"][0]["meta"]
    except Exception:
        return None
    if (meta.get("symbol", "").upper() != ticker.upper()
            or (_a_float(meta.get("regularMarketPrice")) or 0) <= 0):
        return None
    info, anuales = {}, {}
    try:
        import yfinance as yf
        emisor = yf.Ticker(ticker)
        candidato = emisor.info or {}
        if candidato.get("symbol", "").upper() == ticker.upper():
            info = candidato
            anuales = _anuales_intl(emisor)
    except Exception:
        pass
    return {"meta": meta, "info": info, "anuales": anuales}


def generar_dossier_intl(ticker, dias=90):
    hoy = date.today()
    foto = _foto_yahoo(ticker)
    if not foto:
        raise RuntimeError(f"'{ticker}' no devolvió una cotización verificable en Yahoo. "
                           "Pasa el ticker con sufijo de bolsa, p. ej. AZAD.NS o 4587.T.")
    meta, info = foto["meta"], foto["info"]
    nombre = meta.get("longName") or info.get("longName") or meta.get("shortName") or ticker
    moneda = meta.get("currency") or "s/d"

    def num(v):
        valor = _a_float(v)
        return f"{valor:,.2f}" if valor is not None else "s/d"

    try:
        instante = datetime.fromtimestamp(meta["regularMarketTime"], timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    except (KeyError, TypeError, ValueError, OSError, OverflowError):
        instante = "s/d"
    divisa = info.get("financialCurrency")
    misma = moneda != "s/d" and info.get("currency") == moneda
    comparables = misma and moneda == divisa
    def multiplo(campo):
        v = _a_float(info.get(campo))
        return num(v) if comparables and v and v > 0 else "s/d"

    base = ticker.split(".")[0]
    nombre_alias = next((k for k, v in ALIAS_INTL.items() if v == ticker), base)
    clasif = cargar_clasificacion_local(nombre_alias, ticker, base)
    clasif_resumen, clasif_linea = _formatear_clasificacion_linea(clasif)
    mcap = _a_float(info.get("marketCap")) if misma else None
    acciones = _a_float(info.get("sharesOutstanding"))
    px = _a_float(meta.get("regularMarketPrice"))
    control = "Sin datos comparables para verificar la capitalización."
    if mcap and mcap > 0 and acciones and acciones > 0 and px and px > 0:
        diferencia = (px * acciones - mcap) / mcap
        control = f"Precio × acciones frente a capitalización del proveedor · diferencia de {diferencia:+.2%}."
        if abs(diferencia) > 0.10:
            comparables = False
            control += " Revisar capitalización. Múltiplos suspendidos."
    if not misma or moneda != divisa:
        control += " Múltiplos suspendidos por divisas distintas o sin confirmar."
    out = [f"# Dossier Internacional — {nombre} ({ticker})",
           f"_Generado automáticamente el {hoy.isoformat()} · Carril INTL · v{VERSION}_", ""]
    if clasif_linea:
        out += [clasif_linea, "La vertical del registro es una cola interna. No acredita pertenencia a un índice.", ""]
    out += [f"## 1. Foto de mercado ([Yahoo Finance](https://finance.yahoo.com/quote/{urllib.parse.quote(ticker)}/))", "",
            "| Dato | Valor |", "|---|---:|",
            f"| Bolsa | {meta.get('fullExchangeName') or meta.get('exchangeName') or 's/d'} |",
            f"| Fecha de cotización | {instante} |",
            f"| Precio | {num(px)} {moneda} |",
            f"| Acciones según proveedor | {num(acciones) if acciones and acciones > 0 else 's/d'} |",
            f"| Capitalización | {num(mcap / 1e6) + ' M ' + moneda if mcap and mcap > 0 else 's/d'} |",
            f"| Rango 52 semanas | {num(meta.get('fiftyTwoWeekLow'))} – {num(meta.get('fiftyTwoWeekHigh'))} {moneda} |",
            f"| Volumen de la sesión | {num(meta.get('regularMarketVolume'))} |",
            f"| PER (últimos 12 meses) | {multiplo('trailingPE')} |",
            f"| Precio / ventas (últimos 12 meses) | {multiplo('priceToSalesTrailing12Months')} |",
            f"| Precio / valor contable | {multiplo('priceToBook')} |", "", control, "",
            "## 2. Cuentas anuales orientativas", ""]
    out += _resumen_intl(foto.get("anuales"), divisa)
    out += ["", f"## 3. Titulares recientes filtrados ({dias} días)", ""]
    noticias = _cargar_noticias_gnews(f'"{nombre}" (contract OR agreement OR partnership OR results OR investment)', dias=dias, limite=10)
    inicio = (hoy - timedelta(days=dias)).isoformat()
    out += [f"- {n['fecha']} · [{n['titulo']}]({n['link']}) *({n['source']})*" for n in noticias
            if parsear_fecha_iso(n["fecha"]) and inicio <= n["fecha"] <= hoy.isoformat()] or ["_Sin titulares verificables en la consulta._"]
    out += ["", "## 4. Cobertura manual obligatoria", "",
            "Validar las cuentas, deuda, dilución y contratos en la bolsa local y en la web del emisor. "
            "Este carril no verifica la cobertura de EDGAR ni realiza conversiones de divisa."]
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
