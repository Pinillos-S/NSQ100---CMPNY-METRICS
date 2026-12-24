#!/usr/bin/env python3
"""Radar de Ventanas de Entrada y Salida — Fase 2 (v1.0).

Jerarquía estricta:
  1) Mandan los datos fundamentales, SEC y On-Chain ya generados por
     `registro_clasificacion.json` y los 4 monitores (`informe*.md`).
  2) El precio/volumen y la fuerza relativa frente al benchmark actúan solo como
     semáforo de contexto (evitar dead money, no perseguir verticales y red de
     seguridad en posiciones ya compradas).

Acciones soportadas (`--accion`):
  - RADAR         : Ejecución diaria (genera `RADAR_ENTRADAS.md` y avisa cambios en Telegram).
  - CARTERA       : Marca/desmarca `en_cartera` + precio/fecha de entrada en `estado_radar_entradas.json`.
  - HITO          : Añade o actualiza un hito clave (fecha, tipo, estado, descripción).
  - SEMBRAR_HITOS : Precarga los hitos iniciales del tablero actual sin sobrescribir los existentes.
"""
from __future__ import annotations

import argparse
import csv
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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    import yfinance as yf  # type: ignore
except Exception:
    yf = None

VERSION = "1.0"

def _ruta(env: str, nombre: str, carpeta: str) -> Path:
    """Variable de entorno; si no, carpeta/nombre; si no, nombre en la raíz."""
    if os.getenv(env):
        return Path(os.getenv(env))
    for candidata in (Path(carpeta) / nombre, Path(nombre)):
        if candidata.exists():
            return candidata
    return Path(carpeta) / nombre


REGISTRO_PATH = _ruta("REGISTRO_PATH", "registro_clasificacion.json", "datos")
ESTADO_PATH = _ruta("ESTADO_RADAR_PATH", "estado_radar_entradas.json", "datos")
SALIDA_MD = _ruta("RADAR_MD_PATH", "RADAR_ENTRADAS.md", "informes")

INFORMES_POR_VERTICAL = {
    "NASDAQ100": _ruta("INFORME_NQ100", "informe.md", "informes"),
    "SP500": _ruta("INFORME_SP500", "informe_sp500.md", "informes"),
    "CRYPTO_SEC": _ruta("INFORME_CRYPTO_SEC", "informe_crypto_sec.md", "informes"),
    "CRYPTO_ONCHAIN": _ruta("INFORME_CRYPTO_ONCHAIN", "informe_crypto_onchain.md", "informes"),
}
VISTOS_ONCHAIN_PATH = _ruta("VISTOS_ONCHAIN_PATH", "vistos_crypto_onchain.json", "datos")

BENCHMARK_POR_VERTICAL = {
    "NASDAQ100": "QQQ",
    "SP500": "SPY",
    "CRYPTO_SEC": "BTC-USD",
    "CRYPTO_ONCHAIN": "BTCUSDT",
}

# Mapeo ligero para velas diarias de tokens On-Chain (Binance Market Data + CoinGecko fallback)
ONCHAIN_MARKET_MAP = {
    "SKY":    {"binance": "SKYUSDT",    "gecko": "sky"},
    "AAVE":   {"binance": "AAVEUSDT",   "gecko": "aave"},
    "UNI":    {"binance": "UNIUSDT",    "gecko": "uniswap"},
    "HYPE":   {"binance": "",           "gecko": "hyperliquid"},
    "PENDLE": {"binance": "PENDLEUSDT", "gecko": "pendle"},
    "ENA":    {"binance": "ENAUSDT",    "gecko": "ethena"},
    "JTO":    {"binance": "JTOUSDT",    "gecko": "jito-governance-token"},
    "AERO":   {"binance": "",           "gecko": "aerodrome-finance"},
    "MORPHO": {"binance": "MORPHOUSDT", "gecko": "morpho"},
    "RAY":    {"binance": "RAYUSDT",    "gecko": "raydium"},
    "RUNE":   {"binance": "RUNEUSDT",   "gecko": "thorchain"},
}

# Hitos iniciales alineados con la foto actual del tablero (solo si el ticker no tiene hitos aún)
HITOS_INICIALES = {
    "RIOT": [
        {
            "id": "RIOT-2026-12-31",
            "fecha_estimada": "2026-12-31",
            "tipo": "CLEARING",
            "estado": "PENDIENTE",
            "descripcion": "Vencimiento puente Morgan Stanley (refinanciación sin dilución abusiva)",
        },
        {
            "id": "RIOT-2027-01-05",
            "fecha_estimada": "2027-01-05",
            "tipo": "CLEARING",
            "estado": "PENDIENTE",
            "descripcion": "Inicio juicio GMO (despejar incertidumbre legal)",
        },
    ],
    "KRMN": [
        {
            "id": "KRMN-2027-03-15",
            "fecha_estimada": "2027-03-15",
            "tipo": "RESULTADOS",
            "estado": "PENDIENTE",
            "descripcion": "10-K FY2026: remediación ICFR + confirmar FCF positivo y deuda controlada",
        },
    ],
    "HUT": [
        {
            "id": "HUT-2027-03-31",
            "fecha_estimada": "2027-03-31",
            "tipo": "PERMISOS",
            "estado": "PENDIENTE",
            "descripcion": "Aprobación site plan River Bend fases 2-3 sin escalada de SBC",
        },
    ],
    "SKY": [
        {
            "id": "SKY-2027-03-31",
            "fecha_estimada": "2027-03-31",
            "tipo": "GOBERNANZA",
            "estado": "PENDIENTE",
            "descripcion": "Mejora de cobertura ALM (>80-100%) y expansión sostenida de USDS",
        },
    ],
    "AAVE": [
        {
            "id": "AAVE-2027-02-28",
            "fecha_estimada": "2027-02-28",
            "tipo": "GOBERNANZA",
            "estado": "PENDIENTE",
            "descripcion": "Cierre debate DAO $53M bad debt + reactivación real de holder revenue",
        },
    ],
    "WOLF": [
        {
            "id": "WOLF-2027-03-31",
            "fecha_estimada": "2027-03-31",
            "tipo": "CONTRATO",
            "estado": "PENDIENTE",
            "descripcion": "Condiciones definitivas financiación DoW/OSC y digestión de convertibles ITM",
        },
    ],
    "XE": [
        {
            "id": "XE-2027-03-31",
            "fecha_estimada": "2027-03-31",
            "tipo": "CONTRATO",
            "estado": "PENDIENTE",
            "descripcion": "Renovación ARDP y avance hacia FID con Vistra / Amazon",
        },
    ],
}

# ─── PATRONES DE LECTURA DE LOS 4 MONITORES (SOLO DATOS YA FILTRADOS) ─────────
PATRONES_ROJOS_SEC = [
    ("Nuevo ATM offering / emisión al mercado", r"(?<!sin\s)(?<!no\s)\b(atm\s+offering|at-the-market\s+offering|equity\s+distribution\s+agreement)\b"),
    ("Convertibles dilutivos en aviso SEC", r"(?<!sin\s)\b(convertible\s+(?:senior\s+)?notes?|convertible\s+debt|inducement\s+exchange)\b"),
    ("Venta insider Form 4 sin plan 10b5-1", r"\b(?:form\s*4|code\s*s|venta).{0,60}(?:sin\s+10b5-1|no\s+10b5-1|discrecional)\b"),
    ("Rescisión o cancelación de contrato", r"\b(rescisi[oó]n|termination\s+of\s+a\s+material|cancelaci[oó]n\s+de\s+contrato|item\s*1\.02)\b"),
]

PATRONES_POS_SEC = [
    ("Contrato / acuerdo firme (Item 1.01 / PPA / MW)", r"\b(item\s*1\.01|power\s+purchase\s+agreement|\bppa\b|project\s+finance|non-recourse|credit\s+support|backstop|definitive\s+agreement|contrato\s+firme)\b"),
    ("Compra abierta insider (Form 4 Code P)", r"\b(code\s*p|compra\s+abierta|open\s+market\s+purchase)\b"),
    ("Posición institucional relevante (13D/13G)", r"\b(schedule\s*13d|sc\s*13d|13d/a)\b"),
    ("Mención nueva en EFTS con ancla", r"\b(efts|co-menci[oó]n\s+con\s+ancla)\b"),
]

PATRONES_ROJOS_ONCHAIN = [
    ("Captura mínima o nula para holders (<5% rev)", r"(captura\s+m[ií]nima\s+o\s+nula|m[ií]nima\s*🟠|0\s+holders)"),
    ("P/Fees extremo (>100x)", r"(p/fees\s+extremo|p/f\s*extremo)"),
    ("Overhang severo de oferta (<50% circulante)", r"(overhang|🔴⚠️|<\s*15%\s*circulante)"),
    ("Propuesta negativa en Snapshot (unlock / mint / inflación)", r"(snapshot.{0,80}\b(unlock|mint|inflaci[oó]n|inflation|dilution)\b|\b(unlock|mint\s+mutable)\b)"),
]

PATRONES_POS_ONCHAIN = [
    ("Propuesta positiva en Snapshot (fee switch / buyback / burn)", r"\b(fee\s*switch|buyback|recompra|token\s+burn|revenue\s+share|cobertura\s+alm)\b"),
    ("Señal previa de listado Tier-1 (CB Roadmap / BN Alpha)", r"\b(coinbase\s+(?:listing\s+)?roadmap|binance\s+alpha|launchpool|will\s+list|alta\s+nueva|nuevo\s+listado)\b"),
    ("Captura sólida para holders (>=25% rev)", r"(s[ií]\s*🟢|captura:\s*s[ií]\s*\()"),
]


# ─── UTILIDADES GENERALES ─────────────────────────────────────────────────────
def _parse_float(val) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace("%", "").replace("$", "").replace("×", "").replace("x", "")
    if not s or s.lower() in ("none", "null", "na", "n/a", "s/d", "-"):
        return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _http_get_text(url: str, headers: dict[str, str] | None = None, retries: int = 3, pause: float = 0.6) -> str | None:
    hdrs = {"User-Agent": f"RadarEntradas/{VERSION}", "Accept-Encoding": "gzip"}
    if headers:
        hdrs.update(headers)
    for intento in range(1, retries + 1):
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                raw = resp.read()
                if (resp.headers.get("Content-Encoding") or "").lower() == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                return raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and intento < retries:
                time.sleep(pause * (2 ** intento))
                continue
            return None
        except Exception:
            if intento < retries:
                time.sleep(pause * intento)
                continue
            return None
    return None


def _http_get_json(url: str, headers: dict[str, str] | None = None, retries: int = 3):
    txt = _http_get_text(url, headers=headers, retries=retries)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception:
        return None


def _guardar_json_atomico(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _cargar_estado() -> dict:
    if ESTADO_PATH.exists():
        try:
            data = json.loads(ESTADO_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data.setdefault("version", VERSION)
                data.setdefault("cartera", {})
                data.setdefault("hitos", {})
                data.setdefault("ultimo_estado", {})
                data.setdefault("hitos_notificados_7d", [])
                return data
        except Exception as e:
            print(f"[WARN] No se pudo leer {ESTADO_PATH}: {e}", file=sys.stderr)
    return {
        "version": VERSION,
        "actualizado": "",
        "cartera": {},
        "hitos": {},
        "ultimo_estado": {},
        "hitos_notificados_7d": [],
    }


def _cargar_registro() -> dict:
    if not REGISTRO_PATH.exists():
        raise SystemExit(f"ERROR: No existe {REGISTRO_PATH}. Ejecuta primero clasificar.py o sube el registro.")
    return json.loads(REGISTRO_PATH.read_text(encoding="utf-8"))


# ─── LECTURA DE LOS 4 MONITORES Y MACRO STABLECOINS ───────────────────────────
def _cargar_informes() -> dict[str, str]:
    out = {}
    for vert, ruta in INFORMES_POR_VERTICAL.items():
        if ruta.exists():
            out[vert] = ruta.read_text(encoding="utf-8", errors="replace")
        else:
            out[vert] = ""
    return out


def _extraer_bloque_activo(md_text: str, ticker: str, nombre: str) -> str:
    """Extrae únicamente las filas de tabla y la sección propia del activo para evitar cruces."""
    if not md_text:
        return ""
    tk = ticker.upper()
    tk_re = re.compile(rf"(?:\*\*{re.escape(tk)}\*\*|\|\s*`?{re.escape(tk)}`?\s*\||\b{re.escape(tk)}\b)", re.I)
    nom_corto = (nombre or "").split("(")[0].strip()

    fragmentos: list[str] = []
    lineas = md_text.splitlines()

    # 1) Filas de tablas resumen del activo
    for ln in lineas:
        if ln.lstrip().startswith("|") and tk_re.search(ln):
            fragmentos.append(ln)

    # 2) Secciones encabezadas por ## o ### con el ticker o nombre
    cabecera_re = re.compile(r"^(#{2,4})\s+(.+)$")
    capturando = False
    nivel_cap = 99
    for ln in lineas:
        m = cabecera_re.match(ln)
        if m:
            nivel = len(m.group(1))
            titulo = m.group(2)
            if capturando and nivel <= nivel_cap:
                capturando = False
            coincide_tk = bool(re.search(rf"\b{re.escape(tk)}\b", titulo, re.I))
            coincide_nom = bool(nom_corto and len(nom_corto) >= 4 and nom_corto.lower() in titulo.lower())
            if coincide_tk or coincide_nom:
                capturando = True
                nivel_cap = nivel
                fragmentos.append(ln)
                continue
        if capturando:
            fragmentos.append(ln)

    return "\n".join(fragmentos)


def _obtener_stablecoins_30d(md_onchain: str) -> tuple[float | None, str]:
    """Lee flujo 30d de stablecoins desde informe_crypto_onchain.md o consulta DeFiLlama."""
    if md_onchain:
        m = re.search(r"Total Stablecoins[^\n]*?30d:[\s*]*([+-]?\d+(?:[.,]\d+)?)\s*%", md_onchain, re.I)
        if m:
            val = _parse_float(m.group(1))
            if val is not None:
                return val, "informe_crypto_onchain.md"
    data = _http_get_json("https://stablecoins.llama.fi/stablecoincharts/all")
    if isinstance(data, list) and len(data) >= 32:
        try:
            def _tot(entry):
                circ = entry.get("totalCirculatingUSD") or entry.get("totalCirculating") or {}
                return sum(float(v) for v in circ.values() if isinstance(v, (int, float)))
            act = _tot(data[-1])
            ant = _tot(data[-31])
            if ant > 0:
                return round((act / ant - 1.0) * 100.0, 2), "DeFiLlama live"
        except Exception:
            pass
    return None, "s/d"


def _detectar_altas_tier1_onchain(ticker: str) -> list[str]:
    """Comprueba si el ticker aparece en las altas recientes registradas por monitor_crypto_onchain.py."""
    if not VISTOS_ONCHAIN_PATH.exists():
        return []
    try:
        v = json.loads(VISTOS_ONCHAIN_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []
    tk = ticker.upper()
    hallazgos = []
    for clave, etiqueta in (
        ("nuevos_cb_spot", "Alta reciente en Coinbase Spot"),
        ("nuevos_bn_spot", "Alta reciente en Binance Spot"),
        ("altas_recientes", "Alta reciente Tier-1"),
    ):
        arr = v.get(clave) or []
        if isinstance(arr, list) and any(str(x).upper() == tk for x in arr):
            hallazgos.append(etiqueta)
    return hallazgos


def _extraer_mcap_monitor(bloque_md: str, ticker: str) -> float | None:
    """MCap en M$ leído de la columna Cap de la fila del activo."""
    for ln in bloque_md.splitlines():
        celdas = [c.strip() for c in ln.strip().strip("|").split("|")]
        if len(celdas) > 3 and celdas[1].strip("*`").upper() == ticker:
            m = re.match(r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(B|M)", celdas[3])
            if m:
                valor = float(m.group(1).replace(",", ""))
                return valor * 1000.0 if m.group(2) == "B" else valor
    return None


def _buscar_patron(regex: str, bloque_md: str) -> bool:
    """Ignora titulares de noticias, encabezados y menciones negadas."""
    for linea in bloque_md.splitlines():
        if linea.lstrip().startswith(("- Noticia", "#")):
            continue
        for m in re.finditer(regex, linea, re.I):
            antes = linea[max(0, m.start() - 40):m.start()]
            if not re.search(r"\b(sin|no|ning[uú]n[oa]?|without|descarta\w*)\b[^.;|]*$", antes, re.I):
                return True
    return False


def analizar_datos_activo(
    activo: dict,
    informes: dict[str, str],
    stablecoins_30d: float | None,
    hitos_activo: list[dict],
    en_cartera: bool,
) -> dict:
    """Evalúa Capa 1 (tus auditorías + monitores + hitos) antes de mirar el precio."""
    tk = activo["ticker"].upper()
    vert = activo.get("vertical", "")
    carril = activo.get("carril", "A")
    nivel = activo.get("nivel", "PENDIENTE")
    nota = _parse_float(activo.get("nota_total"))
    es_candidata = (nivel == "CANDIDATA") or (nota is not None and nota >= 7.0)
    metricas = activo.get("metricas") or {}

    md_vert = informes.get(vert, "")
    bloque_md = _extraer_bloque_activo(md_vert, tk, activo.get("nombre", ""))

    bloqueos: list[str] = []
    avisos_metrica: list[str] = []
    senales_pos: list[str] = []
    salidas_dato: list[str] = []
    freno_macro = ""

    # 1) Estado de nota / nivel (si está en cartera y bajó de nivel, salida prioritaria por dato)
    if en_cartera and nivel in ("VIGILANCIA_DEBIL", "DESCARTADA", "ENFOQUE_EXCLUIDO"):
        salidas_dato.append(f"Rebaja de clasificación en tablero a `{nivel}` ({nota if nota is not None else 's/n'}/10)")

    # 2) Capitalización (techo de asociada mediana >15B$; mínimo 500M$ en Crypto SEC)
    mcap_m = _extraer_mcap_monitor(bloque_md, tk) or _parse_float(activo.get("mcap_m"))
    if carril == "A" and mcap_m is not None:
        if mcap_m > 15_000.0:
            msg = f"Capitalización sobre techo ({mcap_m/1000:.2f}B$ > 15B$ — perfil ya maduro)"
            bloqueos.append(msg)
            salidas_dato.append(msg)
        elif mcap_m >= 10_000.0:
            avisos_metrica.append(f"En franja de techo blando ({mcap_m/1000:.2f}B$, 10–15B$)")
        elif vert == "CRYPTO_SEC" and mcap_m < 500.0:
            bloqueos.append(f"Microcap bajo filtro Crypto SEC ({mcap_m:.0f}M$ < 500M$)")

    # 3) Métricas auditadas de `registro_clasificacion.json`
    if carril == "A":
        dil = _parse_float(metricas.get("dilucion_1a_pct") or metricas.get("dilucion_pct"))
        dn_eb = _parse_float(metricas.get("dn_ebitda") or metricas.get("deuda_neta_ebitda"))
        sbc = _parse_float(metricas.get("sbc_ventas_pct") or metricas.get("sbc_pct") or metricas.get("sbc_pct_ingresos"))
        fcf = _parse_float(metricas.get("fcf_m") or metricas.get("fcf_9m_m"))

        def _registrar_riesgo_a(cond: bool, texto: str):
            if not cond:
                return
            if es_candidata:
                avisos_metrica.append(texto)
            else:
                bloqueos.append(texto)

        if dil is not None:
            _registrar_riesgo_a(dil > 15.0, f"Dilución 1a elevada ({dil:.1f}% > 15%)")
        if dn_eb is not None:
            _registrar_riesgo_a(dn_eb > 4.0, f"Apalancamiento alto (DN/EBITDA {dn_eb:.1f}× > 4,0×)")
        if sbc is not None:
            _registrar_riesgo_a(sbc > 20.0, f"SBC elevada ({sbc:.1f}% ventas > 20%)")
        if fcf is not None:
            _registrar_riesgo_a(fcf < -500.0, f"Quema severa de caja (FCF {fcf:.0f}M$ < -500M$)")
    else:
        circ_pct = _parse_float(metricas.get("mcap_fdv_pct") or metricas.get("circulante_pct"))
        em_rev = _parse_float(metricas.get("emisiones_rev") or metricas.get("emisiones_vs_rev"))
        alm = _parse_float(metricas.get("cobertura_alm_pct") or metricas.get("alm_pct") or metricas.get("capital_coverage_pct"))
        mint_mut = bool(metricas.get("mint_mutable"))
        captura_pct = _parse_float(metricas.get("captura_holders_pct"))

        if circ_pct is not None and circ_pct < 50.0:
            msg = f"Overhang de oferta (MCap/FDV {circ_pct:.0f}% < 50%)"
            bloqueos.append(msg)
            if circ_pct < 15.0:
                salidas_dato.append(f"Overhang extremo ({circ_pct:.0f}% < 15%)")
        if mint_mut:
            bloqueos.append("Contrato con mint mutable")
            salidas_dato.append("Mint mutable activo")
        if em_rev is not None and em_rev > 1.0:
            bloqueos.append(f"Emisiones superan ingresos ({em_rev:.2f}× > 1,0×)")
            salidas_dato.append(f"Emisiones/Rev > 1,0× ({em_rev:.2f}×)")
        if captura_pct is not None and captura_pct < 5.0:
            bloqueos.append(f"Captura para holders mínima/nula ({captura_pct:.1f}% < 5%)")
        if alm is not None and alm < 80.0:
            if es_candidata:
                avisos_metrica.append(f"Cobertura ALM bajo 80% ({alm:.0f}%) — vigilar mejora")
            else:
                bloqueos.append(f"Cobertura ALM insuficiente ({alm:.0f}% < 80%)")
        if stablecoins_30d is not None and stablecoins_30d < 0.0:
            freno_macro = f"Stablecoins en contracción 30d ({stablecoins_30d:+.2f}%): sin ventana de entrada"
            avisos_metrica.append(freno_macro)
        elif stablecoins_30d is not None and stablecoins_30d > 1.0:
            senales_pos.append(f"Flujo macro stablecoins en expansión ({stablecoins_30d:+.2f}% 30d)")

    # 4) Banderas leídas directamente del último informe del monitor correspondiente
    patrones_rojos = PATRONES_ROJOS_SEC if carril == "A" else PATRONES_ROJOS_ONCHAIN
    patrones_pos = PATRONES_POS_SEC if carril == "A" else PATRONES_POS_ONCHAIN
    if bloque_md:
        for etiqueta, regex in patrones_rojos:
            if _buscar_patron(regex, bloque_md):
                # En CANDIDATA aprobada, ATM/convertibles solo si salen como alerta nueva; se reportan siempre en salida/bloqueo
                if etiqueta not in bloqueos:
                    bloqueos.append(f"Monitor: {etiqueta}")
                if etiqueta not in salidas_dato:
                    salidas_dato.append(f"Monitor: {etiqueta}")
        for etiqueta, regex in patrones_pos:
            if _buscar_patron(regex, bloque_md):
                if etiqueta not in senales_pos:
                    senales_pos.append(f"Monitor: {etiqueta}")

    if carril == "C":
        for alta in _detectar_altas_tier1_onchain(tk):
            senales_pos.append(f"Monitor On-Chain: {alta}")

    # 5) Lectura del calendario de `hitos_clave`
    hoy = date.today()
    hitos_proximos: list[dict] = []
    tiene_hito_desbloqueado = False
    todos_cumplidos = bool(hitos_activo) and all((h.get("estado") or "").upper() == "CUMPLIDO" for h in hitos_activo)

    for h in hitos_activo:
        est_h = (h.get("estado") or "PENDIENTE").upper()
        f_txt = (h.get("fecha_estimada") or "").strip()
        dias_rest = None
        if f_txt:
            try:
                dias_rest = (date.fromisoformat(f_txt) - hoy).days
            except ValueError:
                dias_rest = None
        info_h = dict(h)
        info_h["dias_restantes"] = dias_rest
        if est_h == "DESBLOQUEADO":
            tiene_hito_desbloqueado = True
            senales_pos.append(f"Hito DESBLOQUEADO: {h.get('descripcion', '')}")
        elif est_h == "PENDIENTE" and dias_rest is not None and -7 <= dias_rest <= 45:
            hitos_proximos.append(info_h)

    if en_cartera and todos_cumplidos:
        avisos_metrica.append("Todos los hitos anotados ya figuran como CUMPLIDOS (revisar si la tesis ya fue descontada)")

    return {
        "es_candidata": es_candidata,
        "freno_macro": freno_macro,
        "mcap_m": mcap_m,
        "bloqueos": bloqueos,
        "avisos_metrica": avisos_metrica,
        "senales_pos": senales_pos,
        "salidas_dato": salidas_dato,
        "hitos_proximos": hitos_proximos,
        "tiene_hito_desbloqueado": tiene_hito_desbloqueado,
        "todos_cumplidos": todos_cumplidos,
        "monitor_leido": bool(bloque_md),
    }


# ─── CAPA 2: SEMÁFORO SECUNDARIO DE PRECIO / VOLUMEN / FUERZA RELATIVA ────────
def _descargar_velas_accion(ticker: str, dias: int = 240) -> tuple[list[dict], str]:
    hoy = date.today()
    ini = hoy - timedelta(days=dias)
    if yf is not None:
        try:
            df = yf.Ticker(ticker).history(
                start=ini.isoformat(),
                end=(hoy + timedelta(days=1)).isoformat(),
                interval="1d",
                auto_adjust=True,
                actions=False,
            )
            if df is not None and not df.empty:
                bars = []
                for idx, row in df.iterrows():
                    o, h, l, c = row.get("Open"), row.get("High"), row.get("Low"), row.get("Close")
                    v = row.get("Volume", 0.0)
                    if any(x is None or x != x for x in (o, h, l, c)):
                        continue
                    if min(float(o), float(h), float(l), float(c)) <= 0:
                        continue
                    bars.append({
                        "date": idx.strftime("%Y-%m-%d"),
                        "open": float(o), "high": float(h), "low": float(l), "close": float(c),
                        "volume": 0.0 if (v is None or v != v) else float(v),
                    })
                if len(bars) >= 55:
                    return bars, "yfinance"
        except Exception:
            pass

    # Fallback Stooq
    sym = "btc.v" if ticker.upper() == "BTC-USD" else f"{ticker.lower().replace('.', '-')}.us"
    url = f"https://stooq.com/q/d/l/?s={urllib.parse.quote(sym)}&d1={ini.strftime('%Y%m%d')}&d2={hoy.strftime('%Y%m%d')}&i=d"
    txt = _http_get_text(url)
    if txt and "Date,Open,High,Low,Close" in txt[:80]:
        bars = []
        for row in csv.DictReader(io.StringIO(txt)):
            try:
                o, h, l, c = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"])
                v = float(row.get("Volume") or 0.0)
                if min(o, h, l, c) > 0:
                    bars.append({"date": row["Date"].strip(), "open": o, "high": h, "low": l, "close": c, "volume": v})
            except Exception:
                continue
        if len(bars) >= 55:
            return bars, "stooq"
    return [], "sin_datos"


def _descargar_velas_crypto(ticker: str, cik_o_slug: str = "") -> tuple[list[dict], str]:
    tk = ticker.upper()
    cfg = ONCHAIN_MARKET_MAP.get(tk, {})
    par = cfg.get("binance")
    if par is None:
        par = f"{tk}USDT" if not tk.endswith("USDT") else tk

    # 1) Binance Market Data (endpoint oficial sin bloqueo geográfico en GitHub Actions)
    if par:
        url = f"https://data-api.binance.vision/api/v3/klines?symbol={urllib.parse.quote(par)}&interval=1d&limit=180"
        data = _http_get_json(url)
        if isinstance(data, list) and len(data) >= 55:
            bars = []
            for k in data:
                try:
                    d_iso = datetime.fromtimestamp(k[0] / 1000.0, tz=timezone.utc).date().isoformat()
                    o, h, l, c, v = float(k[1]), float(k[2]), float(k[3]), float(k[4]), float(k[5])
                    if min(o, h, l, c) > 0:
                        bars.append({"date": d_iso, "open": o, "high": h, "low": l, "close": c, "volume": v})
                except Exception:
                    continue
            if len(bars) >= 55:
                return bars, "binance"

    # 2) Fallback CoinGecko (útil para tokens pre-listado como AERO o HYPE)
    gecko_id = cfg.get("gecko") or (cik_o_slug or "").strip().lower() or tk.lower()
    url_cg = f"https://api.coingecko.com/api/v3/coins/{urllib.parse.quote(gecko_id)}/market_chart?vs_currency=usd&days=180&interval=daily"
    cg = _http_get_json(url_cg)
    time.sleep(0.6)
    if isinstance(cg, dict) and isinstance(cg.get("prices"), list):
        vols_by_day = {}
        for ts, vv in (cg.get("total_volumes") or []):
            d_iso = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc).date().isoformat()
            vols_by_day[d_iso] = float(vv or 0.0)
        por_dia = {}
        for ts, px in cg["prices"]:
            d_iso = datetime.fromtimestamp(ts / 1000.0, tz=timezone.utc).date().isoformat()
            p = float(px or 0.0)
            if p > 0:
                por_dia[d_iso] = {"date": d_iso, "open": p, "high": p, "low": p, "close": p, "volume": vols_by_day.get(d_iso, 0.0)}
        bars = [por_dia[d] for d in sorted(por_dia)]
        if len(bars) >= 55:
            return bars, "coingecko"
    return [], "sin_datos"


def _calc_sma(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    acc = 0.0
    for i, v in enumerate(vals):
        acc += v
        if i >= n:
            acc -= vals[i - n]
        if i >= n - 1:
            out[i] = acc / n
    return out


def _calc_ema(vals: list[float], n: int) -> list[float | None]:
    out: list[float | None] = [None] * len(vals)
    if len(vals) < n:
        return out
    k = 2.0 / (n + 1.0)
    e = sum(vals[:n]) / n
    out[n - 1] = e
    for i in range(n, len(vals)):
        e = vals[i] * k + e * (1.0 - k)
        out[i] = e
    return out


def evaluar_contexto_precio(bars: list[dict], bench_bars: list[dict], fuente: str) -> dict:
    """Calcula un semáforo simple y transparente de momento (sin optimizar parámetros)."""
    if len(bars) < 55:
        return {
            "disponible": False, "fuente": fuente, "etiqueta": "Sin datos de precio",
            "despertando": False, "en_base": False, "extendida": False,
            "red_seguridad": False, "rs_pos": None,
        }

    closes = [b["close"] for b in bars]
    highs = [b["high"] for b in bars]
    vols = [b["volume"] for b in bars]
    ema20 = _calc_ema(closes, 20)
    sma50 = _calc_sma(closes, 50)

    c = closes[-1]
    c_prev = closes[-2]
    e20 = ema20[-1]
    s50 = sma50[-1]
    if e20 is None or s50 is None or s50 <= 0 or e20 <= 0:
        return {"disponible": False, "fuente": fuente, "etiqueta": "Historial corto", "despertando": False, "en_base": False, "extendida": False, "red_seguridad": False, "rs_pos": None}

    dist_sma50 = (c / s50 - 1.0) * 100.0
    dist_ema20 = (c / e20 - 1.0) * 100.0
    max_20d_prev = max(highs[-21:-1])
    max_20d_inc = max(highs[-20:])
    avg_vol_20 = sum(vols[-21:-1]) / 20.0
    vol_ratio = (vols[-1] / avg_vol_20) if avg_vol_20 > 0 else 1.0

    dias_bajo_sma50 = 0
    for idx in range(len(bars) - 1, -1, -1):
        if sma50[idx] is not None and closes[idx] < sma50[idx]:
            dias_bajo_sma50 += 1
        else:
            break

    # Fuerza relativa frente al benchmark de su vertical
    rs_pos = None
    if len(bench_bars) >= 30:
        b_map = {b["date"]: b["close"] for b in bench_bars}
        b_dates = sorted(b_map)
        rs_serie = []
        bi = -1
        for b in bars[-45:]:
            while bi + 1 < len(b_dates) and b_dates[bi + 1] <= b["date"]:
                bi += 1
            if bi >= 0 and b_map[b_dates[bi]] > 0:
                rs_serie.append(b["close"] / b_map[b_dates[bi]])
        if len(rs_serie) >= 20:
            rs_sma20 = sum(rs_serie[-20:]) / 20.0
            rs_pos = rs_serie[-1] > rs_sma20

    sobre_sma50 = c > s50
    sobre_ema20 = c > e20
    ruptura_20d = c > max_20d_prev
    cerca_max_20d = c >= 0.95 * max_20d_prev
    flujo_activo = ruptura_20d or (cerca_max_20d and vol_ratio >= 1.3 and c > c_prev)
    extendida = (dist_sma50 > 22.0) or (dist_ema20 > 14.0)
    despertando = sobre_sma50 and sobre_ema20 and flujo_activo and (rs_pos is not False)
    en_base = (c >= s50 * 0.95) and (not extendida)
    caida_desde_max20 = (c / max_20d_inc - 1.0) * 100.0 if max_20d_inc > 0 else 0.0
    red_seguridad = (dias_bajo_sma50 >= 3) or ((not sobre_ema20) and (rs_pos is False) and caida_desde_max20 <= -12.0)

    if despertando and extendida:
        etiqueta = "Extendida en vertical (esperar pausa)"
    elif despertando:
        etiqueta = "Despertando con volumen sobre tendencia"
    elif sobre_sma50 and extendida:
        etiqueta = "Tendencia alcista extendida"
    elif en_base:
        etiqueta = "En base cerca de SMA50 (esperando flujo)"
    else:
        etiqueta = f"Dormida bajo SMA50 ({dist_sma50:+.1f}%)"

    return {
        "disponible": True,
        "fuente": fuente,
        "fecha": bars[-1]["date"],
        "precio": round(c, 4),
        "chg_1d_pct": round((c / c_prev - 1.0) * 100.0, 2),
        "sma50": round(s50, 4),
        "ema20": round(e20, 4),
        "dist_sma50_pct": round(dist_sma50, 1),
        "dist_ema20_pct": round(dist_ema20, 1),
        "vol_ratio": round(vol_ratio, 2),
        "ruptura_20d": ruptura_20d,
        "dias_bajo_sma50": dias_bajo_sma50,
        "rs_pos": rs_pos,
        "despertando": despertando,
        "en_base": en_base,
        "extendida": extendida,
        "red_seguridad": red_seguridad,
        "etiqueta": etiqueta,
    }


# ─── MOTOR DE DECISIÓN (5 ESTADOS) ────────────────────────────────────────────
def resolver_estado(activo: dict, datos: dict, precio: dict, en_cartera: bool) -> tuple[str, str, list[str]]:
    """Combina Capa 1 (mandan tus datos) + Capa 2 (semáforo de precio)."""
    motivos: list[str] = []

    if en_cartera:
        if datos["salidas_dato"]:
            motivos.extend(datos["salidas_dato"])
            return "🔴 REVISAR SALIDA (DATO)", "SALIDA_DATO", motivos
        if datos["todos_cumplidos"] and precio.get("extendida"):
            motivos.append("Hitos anotados ya cumplidos + precio extendido (revisar toma de beneficios)")
            return "🔴 REVISAR SALIDA (DATO)", "SALIDA_DATO", motivos
        if precio.get("red_seguridad"):
            motivos.append(
                f"Red de seguridad (solo precio): {precio.get('dias_bajo_sma50', 0)}d bajo SMA50 "
                f"({precio.get('dist_sma50_pct', 0):+.1f}%) — revisar si el mercado descuenta algo antes del próximo reporte"
            )
            return "🟠 REVISAR SALIDA (PRECIO)", "SALIDA_PRECIO", motivos
        motivos.append("Sin alertas documentales nuevas y estructura de precio sana")
        motivos.extend(datos["avisos_metrica"])
        return "🟢 TESIS VIGENTE", "TESIS_VIGENTE", motivos

    # Modo vigilancia (no está en cartera todavía)
    if datos["bloqueos"]:
        motivos.extend(datos["bloqueos"])
        return "⛔ BLOQUEADA", "BLOQUEADA", motivos

    desbloqueada = datos["es_candidata"] or datos["tiene_hito_desbloqueado"] or any(
        "Contrato / acuerdo firme" in s or "Alta reciente" in s or "Propuesta positiva" in s
        for s in datos["senales_pos"]
    )

    if desbloqueada:
        if datos["es_candidata"]:
            motivos.append(f"Candidata aprobada ({activo.get('nota_total')}/10)")
        motivos.extend(datos["senales_pos"])
        motivos.extend(datos["avisos_metrica"])
        if datos.get("freno_macro"):
            # el aviso va primero para que se vea en la tabla
            motivos.remove(datos["freno_macro"])
            motivos.insert(0, datos["freno_macro"])
            return "🟡 PRE-VENTANA", "PRE_VENTANA", motivos
        if precio.get("despertando") and precio.get("extendida"):
            motivos.append(f"Precio extendido ({precio.get('dist_sma50_pct'):+.1f}% vs SMA50): no perseguir vertical")
            return "🟠 VENTANA (EXTENDIDA)", "VENTANA_EXTENDIDA", motivos
        if precio.get("despertando"):
            motivos.append(f"Confirmación de flujo: {precio['etiqueta']} (Vol {precio.get('vol_ratio')}×)")
            return "🟢 VENTANA DE ENTRADA", "VENTANA_ENTRADA", motivos
        if precio.get("en_base") or datos["hitos_proximos"]:
            motivos.append(f"Esperando confirmación de flujo ({precio.get('etiqueta', 'sin precio')})")
            return "🟡 PRE-VENTANA", "PRE_VENTANA", motivos
        motivos.append(f"Tesis lista pero mercado dormido ({precio.get('etiqueta', 'sin precio')}) — evitar dead money")
        return "⚪ ESPERAR", "ESPERAR", motivos

    # Vigilancia alta / débil con hito aún sin desbloquear
    if datos["hitos_proximos"] or datos["senales_pos"]:
        for h in datos["hitos_proximos"]:
            motivos.append(f"Hito en {h['dias_restantes']}d ({h['fecha_estimada']}): {h.get('descripcion', '')}")
        motivos.extend(datos["senales_pos"])
        return "🟡 PRE-VENTANA", "PRE_VENTANA", motivos

    motivos.append("Sin desbloqueo documental ni hito en ventana (<=45d)")
    return "⚪ ESPERAR", "ESPERAR", motivos


# ─── TELEGRAM ─────────────────────────────────────────────────────────────────
def enviar_telegram(texto: str):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("[INFO] Telegram no configurado (falta TELEGRAM_TOKEN o TELEGRAM_CHAT_ID); omitido.")
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": texto[:3900],
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            resp.read()
        print("[OK] Notificación enviada a Telegram.")
    except Exception as e:
        print(f"[WARN] Error enviando Telegram: {e}", file=sys.stderr)


# ─── ACCIONES DE GESTIÓN (CARTERA / HITOS / SEMILLA) ──────────────────────────
def gestionar_cartera(estado: dict, ticker: str, en_cartera: bool, precio_entrada: str, fecha_entrada: str, notas: str):
    tk = ticker.upper().strip()
    if not tk:
        raise SystemExit("ERROR: Debes indicar --ticker para la acción CARTERA.")
    if en_cartera:
        prev = estado["cartera"].get(tk) or {}
        px = _parse_float(precio_entrada)
        estado["cartera"][tk] = {
            "en_cartera": True,
            "precio_entrada": px if px is not None else prev.get("precio_entrada"),
            "fecha_entrada": fecha_entrada.strip() or prev.get("fecha_entrada") or date.today().isoformat(),
            "notas": notas.strip() or prev.get("notas", ""),
        }
        print(f"[OK] {tk} marcado EN CARTERA (entrada={estado['cartera'][tk]['precio_entrada']}, fecha={estado['cartera'][tk]['fecha_entrada']}).")
    else:
        estado["cartera"].pop(tk, None)
        print(f"[OK] {tk} retirado de EN CARTERA (vuelve a seguimiento de entrada).")
    estado["actualizado"] = date.today().isoformat()
    _guardar_json_atomico(ESTADO_PATH, estado)


def gestionar_hito(estado: dict, ticker: str, fecha_est: str, tipo: str, est_hito: str, desc: str):
    tk = ticker.upper().strip()
    if not tk or not desc.strip():
        raise SystemExit("ERROR: Debes indicar --ticker y --hito-desc para la acción HITO.")
    f_clean = fecha_est.strip()
    if f_clean:
        date.fromisoformat(f_clean)  # Valida formato YYYY-MM-DD
    lista = estado["hitos"].setdefault(tk, [])
    h_id = f"{tk}-{f_clean or 'SIN_FECHA'}-{len(lista)+1}"
    # Si coincide misma fecha y tipo, actualiza estado/descripción en vez de duplicar
    actualizado = False
    for h in lista:
        if h.get("fecha_estimada") == f_clean and (h.get("tipo") or "").upper() == tipo.upper():
            h["estado"] = est_hito.upper()
            h["descripcion"] = desc.strip()
            actualizado = True
            break
    if not actualizado:
        lista.append({
            "id": h_id,
            "fecha_estimada": f_clean,
            "tipo": tipo.upper(),
            "estado": est_hito.upper(),
            "descripcion": desc.strip(),
        })
    estado["actualizado"] = date.today().isoformat()
    _guardar_json_atomico(ESTADO_PATH, estado)
    print(f"[OK] Hito guardado para {tk}: [{est_hito.upper()}] {f_clean or 's/f'} — {desc.strip()}")


def sembrar_hitos_iniciales(estado: dict):
    creados = 0
    for tk, hitos in HITOS_INICIALES.items():
        if not estado["hitos"].get(tk):
            estado["hitos"][tk] = list(hitos)
            creados += 1
    estado["actualizado"] = date.today().isoformat()
    _guardar_json_atomico(ESTADO_PATH, estado)
    print(f"[OK] Hitos iniciales sembrados en {creados} activos sin sobrescribir datos existentes.")


# ─── EJECUCIÓN PRINCIPAL DEL RADAR ────────────────────────────────────────────
def ejecutar_radar(forzar_telegram: bool = False):
    reg = _cargar_registro()
    estado = _cargar_estado()
    informes = _cargar_informes()
    stable_30d, stable_src = _obtener_stablecoins_30d(informes.get("CRYPTO_ONCHAIN", ""))

    # Seleccionar universo estrictamente desde tu filtro de Fase 1 + cartera + hitos manuales
    objetivos: list[dict] = []
    for a in reg.get("activos") or []:
        tk = (a.get("ticker") or "").upper().strip()
        if not tk:
            continue
        nivel = (a.get("nivel") or "").upper()
        cartera_info = estado["cartera"].get(tk) or {}
        en_cartera = bool(a.get("en_cartera")) or bool(cartera_info.get("en_cartera"))
        hitos_tk = list(a.get("hitos_clave") or []) + list(estado["hitos"].get(tk) or [])

        if en_cartera or nivel in ("CANDIDATA", "VIGILANCIA_ALTA") or (nivel == "VIGILANCIA_DEBIL" and hitos_tk) or (nivel == "PENDIENTE" and hitos_tk):
            objetivos.append({
                "activo": a,
                "en_cartera": en_cartera,
                "cartera_info": cartera_info,
                "hitos": hitos_tk,
            })

    # Descargar benchmarks una sola vez
    benches_cache: dict[str, list[dict]] = {}
    for vert in sorted({o["activo"].get("vertical", "") for o in objetivos}):
        bk = BENCHMARK_POR_VERTICAL.get(vert)
        if not bk or bk in benches_cache:
            continue
        if vert == "CRYPTO_ONCHAIN":
            b_bars, _ = _descargar_velas_crypto("BTC", "bitcoin")
        else:
            b_bars, _ = _descargar_velas_accion(bk)
        benches_cache[bk] = b_bars

    resultados = []
    alertas_telegram: list[str] = []
    hoy_iso = date.today().isoformat()

    for obj in objetivos:
        a = obj["activo"]
        tk = a["ticker"].upper()
        vert = a.get("vertical", "")
        carril = a.get("carril", "A")
        en_cartera = obj["en_cartera"]

        datos = analizar_datos_activo(a, informes, stable_30d, obj["hitos"], en_cartera)

        if carril == "C":
            bars, fuente = _descargar_velas_crypto(tk, a.get("cik_o_slug", ""))
        else:
            bars, fuente = _descargar_velas_accion(tk)

        bk = BENCHMARK_POR_VERTICAL.get(vert, "")
        precio = evaluar_contexto_precio(bars, benches_cache.get(bk, []), fuente)
        etiqueta_est, cod_est, motivos = resolver_estado(a, datos, precio, en_cartera)

        prev_est = estado["ultimo_estado"].get(tk)
        if prev_est is not None and prev_est != cod_est:
            alertas_telegram.append(
                f"<b>{tk}</b> ({a.get('nivel')} · {a.get('nota_total') or 'pend.'}/10): "
                f"{prev_est} → <b>{etiqueta_est}</b>\n  • " + "\n  • ".join(motivos[:3])
            )
        elif prev_est is None and cod_est in ("VENTANA_ENTRADA", "SALIDA_DATO", "SALIDA_PRECIO"):
            alertas_telegram.append(
                f"<b>{tk}</b> ({a.get('nivel')}): <b>{etiqueta_est}</b>\n  • " + "\n  • ".join(motivos[:3])
            )

        # Cuenta atrás de hitos <= 7 días (avisa una sola vez por hito)
        for h in datos["hitos_proximos"]:
            dr = h.get("dias_restantes")
            hid = h.get("id") or f"{tk}-{h.get('fecha_estimada')}"
            if dr is not None and 0 <= dr <= 7 and hid not in estado["hitos_notificados_7d"]:
                alertas_telegram.append(
                    f"📅 <b>Hito en {dr}d — {tk}</b> ({h.get('fecha_estimada')}): {h.get('descripcion')}"
                )
                estado["hitos_notificados_7d"].append(hid)

        estado["ultimo_estado"][tk] = cod_est
        resultados.append({
            "activo": a,
            "en_cartera": en_cartera,
            "cartera_info": obj["cartera_info"],
            "hitos": obj["hitos"],
            "datos": datos,
            "precio": precio,
            "etiqueta": etiqueta_est,
            "codigo": cod_est,
            "motivos": motivos,
        })

    # Ordenar por prioridad operativa
    prioridad = {
        "SALIDA_DATO": 0, "SALIDA_PRECIO": 1, "VENTANA_ENTRADA": 2,
        "VENTANA_EXTENDIDA": 3, "PRE_VENTANA": 4, "TESIS_VIGENTE": 5,
        "ESPERAR": 6, "BLOQUEADA": 7,
    }
    resultados.sort(key=lambda r: (prioridad.get(r["codigo"], 9), -(r["activo"].get("nota_total") or 0), r["activo"]["ticker"]))

    # Generar Markdown ejecutivo
    lineas = [
        f"# Radar de Ventanas de Entrada y Salida (Fase 2 · v{VERSION})",
        "",
        f"- **Fecha:** `{hoy_iso}` · **Activos vigilados:** `{len(resultados)}` *(solo Candidatas, Vigilancia Alta, Cartera y activos con hito manual)*",
        f"- **Macro Stablecoins (30d):** `{f'{stable_30d:+.2f}%' if stable_30d is not None else 's/d'}` *(fuente: {stable_src})*",
        "- **Principio de decisión:** Mandan los datos de auditoría, SEC y On-Chain; el precio solo confirma momento o activa la red de seguridad.",
        "",
    ]

    en_cart = [r for r in resultados if r["en_cartera"]]
    en_vig = [r for r in resultados if not r["en_cartera"]]

    lineas += ["## 1. Posiciones en Cartera (Vigilancia de Salida)", ""]
    if not en_cart:
        lineas += ["_No hay posiciones marcadas en cartera todavía. Usa la acción `CARTERA` en GitHub Actions cuando compres un activo._", ""]
    else:
        lineas += [
            "| Ticker | Nivel | Entrada | Precio hoy (PnL%) | Contexto Precio (vs SMA50 / RS) | Estado | Motivo principal |",
            "|---|---|---:|---:|---|---|---|",
        ]
        for r in en_cart:
            a, p, ci = r["activo"], r["precio"], r["cartera_info"]
            px_in = _parse_float(ci.get("precio_entrada"))
            px_now = p.get("precio")
            pnl = f"{(px_now / px_in - 1.0) * 100.0:+.1f}%" if (px_in and px_now) else "s/d"
            rs_txt = "RS+" if p.get("rs_pos") is True else ("RS-" if p.get("rs_pos") is False else "RS s/d")
            ctx_p = f"{p.get('dist_sma50_pct', 0):+.1f}% · {rs_txt}" if p.get("disponible") else "sin datos"
            lineas.append(
                f"| **{a['ticker']}** | `{a.get('nivel')}` ({a.get('nota_total') or '—'}) | "
                f"{f'${px_in:.2f}' if px_in else '—'} | {f'${px_now:.2f} ({pnl})' if px_now else '—'} | "
                f"{ctx_p} | **{r['etiqueta']}** | {'; '.join(r['motivos'][:2]).replace('|', '/')} |"
            )
        lineas.append("")

    lineas += ["## 2. Candidatas y Vigilancia Alta (Ventanas de Entrada)", ""]
    lineas += [
        "| Ticker | Vertical | Nivel (Nota) | MCap | Contexto Precio (SMA50 / Vol / RS) | Estado | Motivo principal (Datos → Precio) |",
        "|---|---|---|---:|---|---|---|",
    ]
    for r in en_vig:
        a, p, d = r["activo"], r["precio"], r["datos"]
        mcap_txt = f"${d['mcap_m']/1000:.2f}B" if d["mcap_m"] and d["mcap_m"] >= 1000 else (f"${d['mcap_m']:.0f}M" if d["mcap_m"] else "s/d")
        if p.get("disponible"):
            rs_txt = "RS+" if p.get("rs_pos") is True else ("RS-" if p.get("rs_pos") is False else "—")
            ctx_p = f"${p['precio']:.2f} ({p['dist_sma50_pct']:+.1f}% SMA50 · {p['vol_ratio']:.1f}× vol · {rs_txt})"
        else:
            ctx_p = "sin datos"
        nota_txt = f"{a['nota_total']:.1f}" if isinstance(a.get("nota_total"), (int, float)) else "pend."
        lineas.append(
            f"| **{a['ticker']}** | `{a.get('vertical')}` | `{a.get('nivel')}` ({nota_txt}) | {mcap_txt} | "
            f"{ctx_p} | **{r['etiqueta']}** | {'; '.join(r['motivos'][:2]).replace('|', '/')} |"
        )
    lineas.append("")

    # Sección 3: Calendario de Hitos
    lineas += ["## 3. Calendario de Hitos Clave y Desbloqueos", ""]
    filas_hitos = []
    for r in resultados:
        tk = r["activo"]["ticker"]
        for h in r["hitos"]:
            f_txt = h.get("fecha_estimada") or "9999-12-31"
            dr_txt = "—"
            if h.get("fecha_estimada"):
                try:
                    dr = (date.fromisoformat(h["fecha_estimada"]) - date.today()).days
                    dr_txt = f"{dr:+d}d"
                except ValueError:
                    pass
            filas_hitos.append((f_txt, tk, h.get("tipo", ""), h.get("estado", "PENDIENTE"), dr_txt, h.get("descripcion", "")))
    if not filas_hitos:
        lineas += ["_Sin hitos cargados. Lanza `SEMBRAR_HITOS` o `HITO` desde GitHub Actions para poblar el calendario._", ""]
    else:
        lineas += [
            "| Fecha est. | Cuenta atrás | Ticker | Tipo | Estado | Condición / Hito |",
            "|---|---:|---|---|---|---|",
        ]
        for f_txt, tk, tipo, est_h, dr_txt, desc in sorted(filas_hitos):
            f_show = "s/f" if f_txt == "9999-12-31" else f_txt
            lineas.append(f"| `{f_show}` | {dr_txt} | **{tk}** | `{tipo}` | `{est_h}` | {desc.replace('|', '/')} |")
        lineas.append("")

    md_text = "\n".join(lineas) + "\n"
    SALIDA_MD.parent.mkdir(parents=True, exist_ok=True)
    SALIDA_MD.write_text(md_text, encoding="utf-8")

    estado["actualizado"] = hoy_iso
    _guardar_json_atomico(ESTADO_PATH, estado)

    summary_file = os.getenv("GITHUB_STEP_SUMMARY")
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as sf:
            sf.write(md_text)

    if alertas_telegram:
        cuerpo = f"🧭 <b>Radar Fase 2 ({hoy_iso}) — Cambios de ventana</b>\n\n" + "\n\n".join(alertas_telegram)
        enviar_telegram(cuerpo)
    elif forzar_telegram:
        resumen_lineas = [f"• <b>{r['activo']['ticker']}</b>: {r['etiqueta']}" for r in resultados]
        enviar_telegram(f"🧭 <b>Radar Fase 2 ({hoy_iso}) — Resumen manual</b>\n\n" + "\n".join(resumen_lineas))
    else:
        print("[INFO] Sin cambios de estado hoy; no se envía Telegram para evitar ruido.")

    print(f"[OK] {SALIDA_MD.name} y {ESTADO_PATH.name} actualizados ({len(resultados)} activos evaluados).")


def main():
    p = argparse.ArgumentParser(description="Radar de Ventanas de Entrada y Salida (Fase 2 v1.0).")
    p.add_argument("--accion", default="RADAR", choices=["RADAR", "CARTERA", "HITO", "SEMBRAR_HITOS"])
    p.add_argument("--ticker", default="")
    p.add_argument("--en-cartera", default="true")
    p.add_argument("--precio-entrada", default="")
    p.add_argument("--fecha-entrada", default="")
    p.add_argument("--notas", default="")
    p.add_argument("--hito-fecha", default="")
    p.add_argument("--hito-tipo", default="CLEARING")
    p.add_argument("--hito-estado", default="PENDIENTE")
    p.add_argument("--hito-desc", default="")
    p.add_argument("--forzar-telegram", action="store_true")
    args = p.parse_args()

    if args.accion == "RADAR":
        ejecutar_radar(forzar_telegram=args.forzar_telegram)
        return

    estado = _cargar_estado()
    if args.accion == "CARTERA":
        en_c = str(args.en_cartera).strip().lower() in ("true", "1", "si", "sí", "yes")
        gestionar_cartera(estado, args.ticker, en_c, args.precio_entrada, args.fecha_entrada, args.notas)
        ejecutar_radar(forzar_telegram=args.forzar_telegram)
    elif args.accion == "HITO":
        gestionar_hito(estado, args.ticker, args.hito_fecha, args.hito_tipo, args.hito_estado, args.hito_desc)
        ejecutar_radar(forzar_telegram=args.forzar_telegram)
    elif args.accion == "SEMBRAR_HITOS":
        sembrar_hitos_iniciales(estado)
        ejecutar_radar(forzar_telegram=args.forzar_telegram)


if __name__ == "__main__":
    main()
