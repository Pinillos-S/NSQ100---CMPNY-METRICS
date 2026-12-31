#!/usr/bin/env python3
"""Registro y clasificador centralizado de mercados, acciones y tokens (v1.1).

Sustituye las notas dispersas entre chats y los diccionarios fijos por una única
fuente de verdad (`registro_clasificacion.json`) en el repositorio, compatible con
los 4 monitores actuales (`monitor.py`, `monitor_sp500.py`, `monitor_crypto_sec.py`,
`monitor_crypto_onchain.py`) y con GitHub Actions (`workflow_dispatch`).

Solo usa la librería estándar de Python (coste 0, sin dependencias externas).

Modos (`ACCION` o `--accion`):
  - TABLERO:           Recalcula niveles/alertas desde el JSON y genera
                       `TABLERO_CLASIFICACION.md` + `registro_clasificacion.csv`.
  - REGISTRAR:         Crea o actualiza un activo, valida subnotas de la rúbrica
                       (Carril A o C), calcula nota total y nivel automático,
                       anota el cambio en `historial` y regenera el tablero.
  - ARCHIVAR:          Marca un activo como DESCARTADA con motivo (conserva historial).
  - EXPORTAR_MONITORES: Genera `sync_monitores.json` y un bloque Python listo para
                       copiar o consumir desde los 4 scripts de monitorización.
"""
import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

VERSION = "1.2"

REGISTRO_PATH = Path(os.getenv("REGISTRO_PATH", "datos/registro_clasificacion.json"))
TABLERO_PATH = Path(os.getenv("TABLERO_PATH", "informes/TABLERO_CLASIFICACION.md"))
CSV_PATH = Path(os.getenv("CSV_PATH", "datos/registro_clasificacion.csv"))
SYNC_PATH = Path(os.getenv("SYNC_PATH", "datos/sync_monitores.json"))

VERTICAL_CARRIL = {
    "NASDAQ100": "A",
    "SP500": "A",
    "CRYPTO_SEC": "A",
    "CRYPTO_ONCHAIN": "C",
}

ORDEN_VERTICALES = ["SP500", "NASDAQ100", "CRYPTO_SEC", "CRYPTO_ONCHAIN"]

ETIQUETA_VERTICAL = {
    "NASDAQ100": "Nasdaq-100 Asociadas (Carril A)",
    "SP500": "S&P 500 Asociadas (Carril A)",
    "CRYPTO_SEC": "Crypto SEC (Carril A)",
    "CRYPTO_ONCHAIN": "Crypto On-Chain & Tier-1 (Carril C)",
}

ORDEN_NIVELES = ["CANDIDATA", "VIGILANCIA_ALTA", "VIGILANCIA_DEBIL", "PENDIENTE", "ANCLA", "DESCARTADA"]

EMOJI_NIVEL = {
    "CANDIDATA": "🟢",
    "VIGILANCIA_ALTA": "🟡",
    "VIGILANCIA_DEBIL": "🟠",
    "DESCARTADA": "🔴",
    "PENDIENTE": "⏳",
    "ANCLA": "⚓",
}

OVERRIDES_VALIDOS = {"", "AUTO", "ANCLA", "PENDIENTE", "ENFOQUE_EXCLUIDO", "DESCARTADA"}


RUBRICAS_BASE = {
    "A": {
        "nombre": "Carril A — Empresas cotizadas SEC (Nasdaq-100, S&P 500 y Crypto SEC)",
        "regla_puntuacion": "Usa las anclas 0, 1, 2 y 3 (o 0, 1 y 2 según el máximo). Se permiten decimales intermedios solo con justificación escrita. No sustituir evidencia contractual por previsiones.",
        "criterios": [
            {
                "id": "c1", "nombre": "Compromiso de caja / contrato firme", "max": 3.0,
                "escala": {
                    "0": "Sin compromiso verificable: previsión interna, pipeline, interés comercial o anuncio sin contraparte/obligación.",
                    "1": "LOI/MOU o acuerdo marco no vinculante; sin importe mínimo exigible o con condiciones esenciales aún abiertas.",
                    "2": "Contrato, adjudicación o PO firmado y cuantificado, pero con condiciones materiales, cancelabilidad, volumen variable o financiación/regulación pendiente.",
                    "3": "Contrato/PO vinculante con contraparte identificada y mínimo económico/volumen exigible; condiciones críticas resueltas o respaldadas."
                }
            },
            {
                "id": "c2", "nombre": "Criticidad operativa / coste de cambio", "max": 3.0,
                "escala": {
                    "0": "Producto/servicio fácilmente sustituible, sin integración profunda ni coste de cambio relevante.",
                    "1": "Piloto o uso acotado; hay alternativas razonables y la sustitución tendría fricción baja.",
                    "2": "Integración en procesos productivos, cualificación o costes de cambio apreciables; sustituir requiere tiempo y validación.",
                    "3": "Uso misión-crítico o dependencia operativa; sustitución implica riesgo, coste o interrupción material para el cliente."
                }
            },
            {
                "id": "c3", "nombre": "Alineación con el minoritario", "max": 2.0,
                "escala": {
                    "0": "Conflictos de interés o dilución muy perjudiciales; incentivos asimétricos, operaciones vinculadas opacas o protección débil.",
                    "1": "Alineación mixta: incentivos razonables junto con SBC/dilución, conflictos o derechos de minoritarios que requieren vigilancia.",
                    "2": "Intereses e incentivos alineados, dilución razonable, trato transparente y protecciones efectivas para el accionista minoritario."
                }
            },
            {
                "id": "c4", "nombre": "Concentración y gobernanza", "max": 2.0,
                "escala": {
                    "0": "Concentración extrema de clientes/contrapartes/control y/o deficiencias graves de supervisión, controles o derechos.",
                    "1": "Concentración o debilidades de gobernanza relevantes, con mitigantes parciales pero aún no suficientes.",
                    "2": "Concentración controlada o diversificada, supervisión efectiva, controles fiables y derechos/gobernanza transparentes."
                }
            }
        ]
    },
    "C": {
        "nombre": "Carril C — Protocolos y tokens On-Chain",
        "regla_puntuacion": "Usa las anclas 0, 1, 2 y 3 (o 0, 1 y 2 según el máximo). Se permiten decimales intermedios solo con justificación escrita. Evaluar captura de valor del token, no solo éxito del protocolo.",
        "criterios": [
            {
                "id": "c1", "nombre": "Ingresos reales vs. emisiones / tracción on-chain", "max": 3.0,
                "escala": {
                    "0": "Actividad inexistente o dominada por incentivos/emisiones; ingresos orgánicos no demostrados.",
                    "1": "Hay usuarios/fees reales, pero son pequeños, concentrados, volátiles o todavía dependen mucho de incentivos.",
                    "2": "Ingresos recurrentes y uso orgánico apreciable; la sostenibilidad está razonablemente respaldada, aunque no probada en todo el ciclo.",
                    "3": "Ingresos de calidad, diversificados y recurrentes; uso orgánico sólido y baja dependencia de emisiones o subsidios."
                }
            },
            {
                "id": "c2", "nombre": "Captura de valor para el token", "max": 3.0,
                "escala": {
                    "0": "El uso del protocolo no genera derechos ni captura económica material para el token.",
                    "1": "Captura indirecta, discrecional o fácilmente modificable; el valor depende principalmente de expectativas o gobernanza.",
                    "2": "Mecanismo explícito de captura (fees, buyback, burn o distribución), pero con riesgos de gobernanza, mutabilidad o sostenibilidad.",
                    "3": "Captura económica directa, transparente y durable, con reglas verificables y baja capacidad de diluir/eludir el beneficio del token."
                }
            },
            {
                "id": "c3", "nombre": "Higiene de oferta / dilución y solvencia", "max": 2.0,
                "escala": {
                    "0": "Overhang/emisiones/unlocks opacos o extremos, mint mutable sin controles o solvencia/tesorería comprometida.",
                    "1": "Dilución o desbloqueos relevantes pero identificables; solvencia viable con riesgos de runway, concentración o cambios de oferta.",
                    "2": "Oferta y desbloqueos transparentes y controlados, dilución asumible, tesorería solvente y permisos de emisión acotados."
                }
            },
            {
                "id": "c4", "nombre": "Tracción orgánica, foso, código y gobernanza", "max": 2.0,
                "escala": {
                    "0": "Tracción artificial o débil, código inactivo/vulnerable, dependencia de pocos actores o gobernanza capturada.",
                    "1": "Adopción y desarrollo reales pero aún incipientes; foso limitado o riesgos relevantes de seguridad/gobernanza.",
                    "2": "Uso orgánico y diversificado, desarrollo activo y seguro, ventaja defendible y gobernanza transparente/resiliente."
                }
            }
        ]
    }
};

def _parse_float(val):
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("none", "null", "na", "n/a", "-"):
        return None
    # Acepta tanto coma decimal española ("5,5") como punto ("5.5")
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    elif "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    return float(s)


def _fmt_num(val, dec=1):
    if val is None:
        return "—"
    return f"{val:.{dec}f}".replace(".", ",")


def _cargar_registro():
    if not REGISTRO_PATH.exists():
        return {
            "schema_version": VERSION,
            "actualizado": date.today().isoformat(),
            "umbrales": {"CANDIDATA": 7.0, "VIGILANCIA_ALTA": 6.0, "VIGILANCIA_DEBIL": 4.0, "DESCARTADA": 0.0},
            "rubricas": json.loads(json.dumps(RUBRICAS_BASE)),
            "activos": [],
        }
    return json.loads(REGISTRO_PATH.read_text(encoding="utf-8"))


def _guardar_registro(reg):
    reg["actualizado"] = date.today().isoformat()
    REGISTRO_PATH.write_text(json.dumps(reg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def validar_subnotas(carril, subnotas, reg):
    if subnotas is None:
        return None, None
    criterios = reg["rubricas"][carril]["criterios"]
    limpio = {}
    total = 0.0
    for crit in criterios:
        cid = crit["id"]
        cmax = float(crit["max"])
        raw = subnotas.get(cid)
        if raw is None:
            raise ValueError(f"Falta subnota '{cid}' ({crit['nombre']}, máx {cmax}) para Carril {carril}.")
        v = _parse_float(raw)
        if v is None or v < 0.0 or v > cmax:
            raise ValueError(f"Subnota '{cid}'={raw} fuera de rango [0, {cmax}] en Carril {carril}.")
        limpio[cid] = round(v, 2)
        total += v
    return limpio, round(total, 2)


def validar_fuentes_metricas(metricas, fuentes):
    """Valida procedencia y fechas de las métricas; las fuentes omitidas quedan pendientes."""
    if fuentes in (None, ""):
        return {}
    if not isinstance(fuentes, dict):
        raise ValueError("FUENTES_METRICAS_JSON debe ser un objeto JSON (métrica: evidencia).")

    salida = {}
    tipos_validos = {"reportado", "estimado", "calculado", "onchain"}
    estados_validos = {"verificado", "pendiente", "inconsistente"}
    for clave, evidencia in fuentes.items():
        if clave not in metricas:
            raise ValueError(f"La evidencia de '{clave}' no corresponde a una métrica registrada.")
        if not isinstance(evidencia, dict):
            raise ValueError(f"La evidencia de '{clave}' debe ser un objeto JSON.")

        estado = str(evidencia.get("estado") or "pendiente").strip().lower()
        if estado not in estados_validos:
            raise ValueError(f"Estado de evidencia inválido para '{clave}': {estado}.")

        normalizada = {
            "fuente": str(evidencia.get("fuente") or "").strip(),
            "url": str(evidencia.get("url") or "").strip(),
            "fecha_dato": str(evidencia.get("fecha_dato") or "").strip(),
            "fecha_consulta": str(evidencia.get("fecha_consulta") or "").strip(),
            "tipo": str(evidencia.get("tipo") or "").strip().lower(),
            "estado": estado,
            "observacion": str(evidencia.get("observacion") or "").strip(),
        }
        if estado == "pendiente":
            salida[clave] = normalizada
            continue

        for campo in ("fuente", "fecha_dato", "fecha_consulta", "tipo"):
            if not normalizada[campo]:
                raise ValueError(f"Falta '{campo}' en la evidencia verificada/inconsistente de '{clave}'.")
        if normalizada["tipo"] not in tipos_validos:
            raise ValueError(f"Tipo de dato inválido en '{clave}': {normalizada['tipo']}.")
        for campo in ("fecha_dato", "fecha_consulta"):
            try:
                fecha = date.fromisoformat(normalizada[campo])
            except ValueError as exc:
                raise ValueError(f"'{campo}' de '{clave}' debe usar formato AAAA-MM-DD.") from exc
            if fecha.isoformat() != normalizada[campo]:
                raise ValueError(f"'{campo}' de '{clave}' debe usar formato AAAA-MM-DD.")
        if estado == "verificado":
            u = urllib.parse.urlparse(normalizada["url"])
            if u.scheme not in ("http", "https") or not u.netloc:
                raise ValueError(f"La evidencia verificada de '{clave}' necesita una URL HTTP/HTTPS.")
        if estado == "inconsistente" and not normalizada["observacion"]:
            raise ValueError(f"La métrica '{clave}' es inconsistente: añade una observación que explique la discrepancia.")
        salida[clave] = normalizada
    return salida


def resumen_trazabilidad_metricas(activo):
    metricas = activo.get("metricas") or {}
    if not metricas:
        return "—"
    fuentes = activo.get("fuentes_metricas") or {}
    verificadas = inconsistentes = 0
    for clave in metricas:
        evidencia = fuentes.get(clave) or {}
        if evidencia.get("estado") == "inconsistente":
            inconsistentes += 1
        elif (
            evidencia.get("estado") == "verificado"
            and evidencia.get("fuente")
            and evidencia.get("url")
            and evidencia.get("fecha_dato")
            and evidencia.get("fecha_consulta")
            and evidencia.get("tipo")
        ):
            verificadas += 1
    pendientes = len(metricas) - verificadas - inconsistentes
    return f"{verificadas}/{len(metricas)} verificadas · {pendientes} pendientes · {inconsistentes} inconsistentes"


def calcular_nivel(nota_total, estado_override, umbrales):
    ov = (estado_override or "").strip().upper()
    if ov == "ENFOQUE_EXCLUIDO" or ov == "DESCARTADA":
        return "DESCARTADA"
    if ov == "ANCLA" and nota_total is None:
        return "ANCLA"
    if ov == "PENDIENTE" and nota_total is None:
        return "PENDIENTE"
    if nota_total is None:
        return ov if ov in ("ANCLA", "PENDIENTE") else "PENDIENTE"
    if nota_total >= float(umbrales["CANDIDATA"]):
        return "CANDIDATA"
    if nota_total >= float(umbrales["VIGILANCIA_ALTA"]):
        return "VIGILANCIA_ALTA"
    if nota_total >= float(umbrales["VIGILANCIA_DEBIL"]):
        return "VIGILANCIA_DEBIL"
    return "DESCARTADA"


def alertas_metricas(activo):
    """Genera banderas automáticas de coherencia según las métricas registradas."""
    m = activo.get("metricas") or {}
    v = activo.get("vertical")
    carril = activo.get("carril")
    flags = []

    mcap = _parse_float(activo.get("mcap_m"))
    if mcap is not None and activo.get("nivel") not in ("ANCLA", "DESCARTADA"):
        if v == "CRYPTO_SEC" and mcap < 500:
            flags.append(f"microcap <500M$ ({mcap:.0f})")
        if mcap > 15000:
            flags.append(f"sobre techo >15B$ ({mcap/1000:.1f}B)")

    if carril == "A":
        dil = _parse_float(m.get("dilucion_1a_pct"))
        if dil is not None and dil > 15:
            flags.append(f"dilución +{dil:.1f}%")
        sf = _parse_float(m.get("short_float_pct"))
        if sf is not None and sf > 25:
            flags.append(f"short {sf:.1f}%")
        dn_eb = _parse_float(m.get("deuda_neta_ebitda"))
        if dn_eb is not None and dn_eb > 4.0:
            flags.append(f"DN/EBITDA {dn_eb:.1f}×")
        sbc_pct = _parse_float(m.get("sbc_pct_ingresos"))
        if sbc_pct is not None and sbc_pct > 20:
            flags.append(f"SBC {sbc_pct:.1f}% ventas")
        fcf = _parse_float(m.get("fcf_q_m"))
        if fcf is None:
            fcf = _parse_float(m.get("fcf_9m_m"))
        if fcf is not None and fcf < -500:
            flags.append(f"FCF {fcf:.0f}M$")
        if activo.get("nota_total") is not None and activo["nota_total"] >= 7.0:
            if (dil is not None and dil > 15) or (sbc_pct is not None and sbc_pct > 25):
                flags.append("⚠️ revisar alineación (Candidata con dilución/SBC alto)")
    elif carril == "C":
        circ = _parse_float(m.get("mcap_fdv_pct"))
        if circ is not None:
            if circ < 15:
                flags.append(f"overhang extremo {circ:.1f}%")
            elif circ < 50:
                flags.append(f"overhang {circ:.1f}% (<50%)")
        em_rev = _parse_float(m.get("emisiones_vs_rev"))
        if em_rev is not None and em_rev > 1.0:
            flags.append(f"emisiones/rev {em_rev:.2f}×")
        if m.get("mint_mutable") is True:
            flags.append("mint mutable")
        if m.get("coinbase_spot") is False and m.get("binance_spot") is False:
            flags.append("pre-Tier-1 (0/2)")
        elif m.get("coinbase_spot") is False or m.get("binance_spot") is False:
            falta = "CB" if m.get("coinbase_spot") is False else "BN"
            flags.append(f"falta {falta} Spot")
        alm = _parse_float(m.get("capital_coverage_pct"))
        if alm is not None and alm < 80:
            flags.append(f"ALM {alm:.1f}%")

    return flags


def _buscar_indice(reg, vertical, ticker):
    aid = f"{vertical}:{ticker}".upper()
    for i, a in enumerate(reg["activos"]):
        if (a.get("id") or "").upper() == aid:
            return i
    return None


def registrar_activo(reg, datos):
    vertical = (datos.get("vertical") or "").strip().upper()
    if vertical not in VERTICAL_CARRIL:
        raise ValueError(f"Vertical inválido '{vertical}'. Usa: {', '.join(VERTICAL_CARRIL)}.")
    ticker = (datos.get("ticker") or "").strip().upper()
    if not ticker:
        raise ValueError("El campo 'ticker' es obligatorio.")
    carril = VERTICAL_CARRIL[vertical]
    override_raw = (datos.get("estado_override") or "").strip().upper()
    if override_raw not in OVERRIDES_VALIDOS:
        raise ValueError(f"estado_override inválido '{override_raw}'. Usa: {', '.join(sorted(OVERRIDES_VALIDOS - {''}))}.")

    idx = _buscar_indice(reg, vertical, ticker)
    prev = dict(reg["activos"][idx]) if idx is not None else None
    hoy = date.today().isoformat()

    # Subnotas o nota manual
    subnotas_in = datos.get("subnotas")
    nota_manual = _parse_float(datos.get("nota_manual"))
    justificacion_in = str(datos.get("justificacion_nota") or "").strip()
    tiene_nota_nueva = (
        (subnotas_in is not None and any(subnotas_in.get(k) not in (None, "") for k in ("c1", "c2", "c3", "c4")))
        or nota_manual is not None
    )
    if override_raw == "AUTO":
        override = ""
    elif override_raw == "":
        prev_ov = (prev or {}).get("estado_override") or ""
        override = "" if (tiene_nota_nueva and prev_ov in ("PENDIENTE", "ANCLA")) else prev_ov
    else:
        override = override_raw
    if subnotas_in is not None and any(subnotas_in.get(k) not in (None, "") for k in ("c1", "c2", "c3", "c4")):
        subnotas, nota_total = validar_subnotas(carril, subnotas_in, reg)
        hay_decimales = any(abs(float(v) - round(float(v))) > 1e-9 for v in subnotas.values())
        if hay_decimales and not justificacion_in:
            raise ValueError("Las subnotas intermedias requieren justificacion_nota (explica por qué no se usa un ancla entera).")
        metodo_nota = "rubrica"
        justificacion_nota = justificacion_in
    elif nota_manual is not None:
        if nota_manual < 0.0 or nota_manual > 10.0:
            raise ValueError(f"nota_manual={nota_manual} fuera de [0, 10].")
        if not justificacion_in:
            raise ValueError("Una nota_manual exige justificacion_nota; usa subnotas c1-c4 para una evaluación desglosada.")
        subnotas = None
        nota_total = round(nota_manual, 2)
        metodo_nota = "manual"
        justificacion_nota = justificacion_in
    elif prev is not None and override not in ("PENDIENTE", "ANCLA"):
        subnotas = prev.get("subnotas")
        nota_total = prev.get("nota_total")
        metodo_nota = prev.get("metodo_nota") or ("rubrica" if subnotas else ("manual_legacy" if nota_total is not None else ""))
        justificacion_nota = justificacion_in or prev.get("justificacion_nota") or ""
    else:
        subnotas = None
        nota_total = None
        metodo_nota = ""
        justificacion_nota = justificacion_in


    nivel_nuevo = calcular_nivel(nota_total, override, reg["umbrales"])

    # Fusionar métricas y mantener evidencia por clave sin atribuir fuentes que no se han aportado.
    metricas_prev = dict((prev or {}).get("metricas") or {})
    metricas = dict(metricas_prev)
    metricas_in = datos.get("metricas") or {}
    if not isinstance(metricas_in, dict):
        raise ValueError("METRICAS_JSON debe ser un objeto JSON (clave: valor).")
    metricas.update(metricas_in)

    fuentes_metricas = dict((prev or {}).get("fuentes_metricas") or {})
    fuentes_in = validar_fuentes_metricas(metricas, datos.get("fuentes_metricas"))
    for clave, valor in metricas_in.items():
        if clave not in fuentes_in and (clave not in metricas_prev or metricas_prev.get(clave) != valor):
            fuentes_metricas[clave] = {
                "fuente": "",
                "url": "",
                "fecha_dato": "",
                "fecha_consulta": hoy,
                "tipo": "",
                "estado": "pendiente",
                "observacion": "Métrica nueva o modificada sin evidencia nueva asociada.",
            }
    fuentes_metricas.update(fuentes_in)
    for clave in metricas:
        fuentes_metricas.setdefault(clave, {"estado": "pendiente"})

    nuevo = {
        "id": f"{vertical}:{ticker}",
        "vertical": vertical,
        "carril": carril,
        "ticker": ticker,
        "nombre": datos.get("nombre") or (prev or {}).get("nombre") or ticker,
        "cik_o_slug": datos.get("cik_o_slug") or (prev or {}).get("cik_o_slug") or "",
        "rol": (datos.get("rol") or (prev or {}).get("rol") or "ASOCIADA").upper(),
        "ancla_ref": datos.get("ancla_ref") if datos.get("ancla_ref") is not None else (prev or {}).get("ancla_ref", ""),
        "estado_override": override,
        "subnotas": subnotas,
        "nota_total": nota_total,
        "metodo_nota": metodo_nota,
        "justificacion_nota": justificacion_nota,
        "version_rubrica": (
            reg.get("schema_version", VERSION)
            if tiene_nota_nueva
            else (prev or {}).get("version_rubrica", "")
        ),
        "nivel": nivel_nuevo,
        "fecha_auditoria": hoy if (nota_total is not None or override in ("DESCARTADA", "ENFOQUE_EXCLUIDO")) else (prev or {}).get("fecha_auditoria", ""),
        "precio_ref": _parse_float(datos.get("precio_ref")) if datos.get("precio_ref") not in (None, "") else (prev or {}).get("precio_ref"),
        "mcap_m": _parse_float(datos.get("mcap_m")) if datos.get("mcap_m") not in (None, "") else (prev or {}).get("mcap_m"),
        "metricas": metricas,
        "fuentes_metricas": fuentes_metricas,
        "resumen": datos.get("resumen") or (prev or {}).get("resumen") or "",
        "catalizador": datos.get("catalizador") or (prev or {}).get("catalizador") or "",
        "invalidacion": datos.get("invalidacion") or (prev or {}).get("invalidacion") or "",
        "fuente_cuaderno": datos.get("fuente_cuaderno") or (prev or {}).get("fuente_cuaderno") or "Registro GitHub",
        "historial": list((prev or {}).get("historial") or []),
    }

    motivo = datos.get("motivo") or ("Alta inicial" if prev is None else "Actualización desde workflow")
    cambio_nivel = prev is not None and prev.get("nivel") != nuevo["nivel"]
    cambio_nota = prev is not None and prev.get("nota_total") != nuevo["nota_total"]
    cambio_justificacion = prev is not None and prev.get("justificacion_nota") != nuevo["justificacion_nota"]
    if prev is None or cambio_nivel or cambio_nota or cambio_justificacion:
        nuevo["historial"].append({
            "fecha": hoy,
            "de_nivel": prev.get("nivel") if prev else "NUEVO",
            "a_nivel": nuevo["nivel"],
            "de_nota": prev.get("nota_total") if prev else None,
            "a_nota": nuevo["nota_total"],
            "metodo_nota": nuevo["metodo_nota"],
            "justificacion_nota": nuevo["justificacion_nota"],
            "version_rubrica": nuevo["version_rubrica"],
            "motivo": motivo,
        })

    if idx is None:
        reg["activos"].append(nuevo)
    else:
        reg["activos"][idx] = nuevo
    return nuevo, prev


def _fmt_subnotas(activo):
    sn = activo.get("subnotas")
    if not sn:
        return "—"
    return " / ".join(_fmt_num(sn.get(k), 1) for k in ("c1", "c2", "c3", "c4"))


def _fmt_mcap(mcap_m):
    if mcap_m is None:
        return "—"
    if mcap_m >= 1000:
        return f"${mcap_m/1000:.2f}B".replace(".", ",")
    return f"${mcap_m:.0f}M"


def generar_tablero_md(reg):
    hoy = date.today().isoformat()
    activos = reg.get("activos") or []
    conteo = {n: 0 for n in ORDEN_NIVELES}
    for a in activos:
        conteo[a.get("nivel", "PENDIENTE")] = conteo.get(a.get("nivel", "PENDIENTE"), 0) + 1

    # Recalcular coherencia sin mutar overrides
    desajustes = []
    for a in activos:
        calc = calcular_nivel(a.get("nota_total"), a.get("estado_override"), reg["umbrales"])
        if calc != a.get("nivel"):
            desajustes.append(f"{a['id']}: guardado `{a.get('nivel')}` vs. calculado `{calc}`")

    lineas = [
        f"# Tablero Central de Clasificación — Actualizado {hoy}",
        "",
        f"> Fuente única de verdad: `{REGISTRO_PATH.name}` (v{reg.get('schema_version', VERSION)}). "
        "Niveles automáticos por rúbrica (0–10): **≥7,0** Candidata · **6,0–<7,0** Vigilancia alta · "
        "**4,0–<6,0** Vigilancia débil · **<4,0** Descartada.",
        "",
        "**Trazabilidad:** cada métrica debe incluir fuente, URL, fecha del dato, fecha de consulta, tipo y estado. El indicador v/n muestra cuántas métricas están verificadas.",
        "",
        f"**Resumen global ({len(activos)} activos):** "
        + " · ".join(f"{EMOJI_NIVEL[n]} {n}: **{conteo[n]}**" for n in ORDEN_NIVELES),
        "",
    ]

    if desajustes:
        lineas += ["## ⚠️ Desajustes detectados", *[f"- {d}" for d in desajustes], ""]

    # Cola prioritaria de auditoría
    pendientes = [a for a in activos if a.get("nivel") == "PENDIENTE"]
    if pendientes:
        lineas += ["## Cola pendiente de auditoría formal", "| Vertical | Ticker | Nombre | MCap | Nota / Próximo paso |", "| --- | --- | --- | --- | --- |"]
        for a in sorted(pendientes, key=lambda x: (ORDEN_VERTICALES.index(x["vertical"]) if x["vertical"] in ORDEN_VERTICALES else 99, x["ticker"])):
            lineas.append(f"| `{a['vertical']}` | **{a['ticker']}** | {a['nombre']} | {_fmt_mcap(a.get('mcap_m'))} | {a.get('resumen', '').replace('|', '/')} |")
        lineas.append("")

    # Tablas por vertical
    for v in ORDEN_VERTICALES:
        sub = [a for a in activos if a.get("vertical") == v]
        if not sub:
            continue
        sub.sort(key=lambda x: (
            ORDEN_NIVELES.index(x.get("nivel", "PENDIENTE")) if x.get("nivel") in ORDEN_NIVELES else 99,
            -(x.get("nota_total") if x.get("nota_total") is not None else -1),
            x["ticker"],
        ))
        lineas += [
            f"## {ETIQUETA_VERTICAL.get(v, v)}",
            "",
            "| Nivel | Ticker | Nombre | Nota | Desglose (c1/c2/c3/c4) | MCap | Alertas | Trazabilidad métricas | Fecha aud. | Resumen |",
            "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for a in sub:
            nv = a.get("nivel", "PENDIENTE")
            nota_txt = f"**{_fmt_num(a['nota_total'], 1)}/10**" if a.get("nota_total") is not None else "—"
            fl = ", ".join(alertas_metricas(a)) or "—"
            res = (a.get("resumen") or "").replace("|", "/").replace("\n", " ")
            if len(res) > 130:
                res = res[:127] + "…"
            lineas.append(
                f"| {EMOJI_NIVEL.get(nv, '')} {nv} | **{a['ticker']}** | {a['nombre']} | {nota_txt} | "
                f"{_fmt_subnotas(a)} | {_fmt_mcap(a.get('mcap_m'))} | {fl} | {resumen_trazabilidad_metricas(a)} | {a.get('fecha_auditoria') or '—'} | {res} |"
            )
        lineas.append("")

    # Últimos cambios registrados
    eventos = []
    for a in activos:
        for h in a.get("historial") or []:
            eventos.append((h.get("fecha", ""), a["vertical"], a["ticker"], h))
    if eventos:
        eventos.sort(key=lambda x: x[0], reverse=True)
        lineas += ["## Últimos cambios de clasificación", "| Fecha | Vertical | Ticker | Cambio | Motivo |", "| --- | --- | --- | --- | --- |"]
        for f, v, tk, h in eventos[:20]:
            dn = _fmt_num(h.get("de_nota"), 1) if h.get("de_nota") is not None else "—"
            an = _fmt_num(h.get("a_nota"), 1) if h.get("a_nota") is not None else "—"
            mot = (h.get("motivo") or "").replace("|", "/").replace("\n", " ")
            lineas.append(f"| {f} | `{v}` | **{tk}** | `{h.get('de_nivel')}` ({dn}) → `{h.get('a_nivel')}` ({an}) | {mot} |")
        lineas.append("")

    return "\n".join(lineas).strip() + "\n"


def generar_csv(reg):
    campos = [
        "id", "vertical", "carril", "ticker", "nombre", "cik_o_slug", "rol",
        "nivel", "nota_total", "c1", "c2", "c3", "c4", "estado_override",
        "fecha_auditoria", "precio_ref", "mcap_m", "alertas_metricas",
        "trazabilidad_metricas", "fuentes_metricas_json",
        "metodo_nota", "justificacion_nota", "version_rubrica",
        "catalizador", "invalidacion", "resumen", "fuente_cuaderno",
    ]
    with CSV_PATH.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=campos)
        w.writeheader()
        for a in reg.get("activos") or []:
            sn = a.get("subnotas") or {}
            w.writerow({
                "id": a.get("id"), "vertical": a.get("vertical"), "carril": a.get("carril"),
                "ticker": a.get("ticker"), "nombre": a.get("nombre"), "cik_o_slug": a.get("cik_o_slug"),
                "rol": a.get("rol"), "nivel": a.get("nivel"), "nota_total": a.get("nota_total"),
                "c1": sn.get("c1"), "c2": sn.get("c2"), "c3": sn.get("c3"), "c4": sn.get("c4"),
                "estado_override": a.get("estado_override"), "fecha_auditoria": a.get("fecha_auditoria"),
                "precio_ref": a.get("precio_ref"), "mcap_m": a.get("mcap_m"),
                "alertas_metricas": "; ".join(alertas_metricas(a)),
                "trazabilidad_metricas": resumen_trazabilidad_metricas(a),
                "fuentes_metricas_json": json.dumps(a.get("fuentes_metricas") or {}, ensure_ascii=False),
                "metodo_nota": a.get("metodo_nota"), "justificacion_nota": a.get("justificacion_nota"),
                "version_rubrica": a.get("version_rubrica"),
                "catalizador": a.get("catalizador"), "invalidacion": a.get("invalidacion"),
                "resumen": a.get("resumen"), "fuente_cuaderno": a.get("fuente_cuaderno"),
            })


def generar_sync_monitores(reg):
    """Exporta la vista agrupada por vertical/nivel lista para consumir desde los 4 monitores."""
    salida = {"generado": date.today().isoformat(), "verticales": {}}
    for v in ORDEN_VERTICALES:
        bloques = {"ANCLAS": [], "CANDIDATAS": [], "VIGILANCIA_ALTA": [], "VIGILANCIA_DEBIL": [], "PENDIENTE": [], "DESCARTADAS": []}
        for a in reg.get("activos") or []:
            if a.get("vertical") != v:
                continue
            nv = a.get("nivel", "PENDIENTE")
            item = {
                "ticker": a["ticker"], "nombre": a["nombre"],
                "cik_o_slug": a.get("cik_o_slug", ""),
                "nota": f"{_fmt_num(a['nota_total'], 1)}/10" if a.get("nota_total") is not None else "pend. nota",
                "nota_num": a.get("nota_total"),
                "rol": a.get("rol", ""),
            }
            if nv == "ANCLA":
                bloques["ANCLAS"].append(item)
            elif nv == "CANDIDATA":
                bloques["CANDIDATAS"].append(item)
            elif nv == "VIGILANCIA_ALTA":
                bloques["VIGILANCIA_ALTA"].append(item)
            elif nv == "VIGILANCIA_DEBIL":
                bloques["VIGILANCIA_DEBIL"].append(item)
            elif nv == "DESCARTADA":
                bloques["DESCARTADAS"].append(item)
            else:
                bloques["PENDIENTE"].append(item)
        salida["verticales"][v] = bloques
    SYNC_PATH.write_text(json.dumps(salida, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return salida


def enviar_telegram(texto):
    token = os.getenv("TELEGRAM_TOKEN", "").strip()
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode({"chat_id": chat_id, "text": texto[:3900], "disable_web_page_preview": "true"}).encode()
    try:
        req = urllib.request.Request(url, data=data, method="POST")
        with urllib.request.urlopen(req, timeout=20):
            pass
    except Exception as e:
        print(f"Aviso Telegram omitido: {e}", file=sys.stderr)


def escribir_step_summary(texto):
    p = os.getenv("GITHUB_STEP_SUMMARY", "").strip()
    if p:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write(texto + "\n")


def main():
    ap = argparse.ArgumentParser(description="Registro y clasificador centralizado (Carril A / Carril C).")
    ap.add_argument("--accion", default=os.getenv("ACCION", "TABLERO"), choices=["TABLERO", "REGISTRAR", "ARCHIVAR", "EXPORTAR_MONITORES"])
    ap.add_argument("--vertical", default=os.getenv("VERTICAL", ""))
    ap.add_argument("--ticker", default=os.getenv("TICKER", ""))
    ap.add_argument("--nombre", default=os.getenv("NOMBRE", ""))
    ap.add_argument("--cik-o-slug", dest="cik_o_slug", default=os.getenv("CIK_O_SLUG", ""))
    ap.add_argument("--rol", default=os.getenv("ROL", ""))
    ap.add_argument("--ancla-ref", dest="ancla_ref", default=os.getenv("ANCLA_REF", None))
    ap.add_argument("--estado-override", dest="estado_override", default=os.getenv("ESTADO_OVERRIDE", ""))
    ap.add_argument("--c1", default=os.getenv("C1", ""))
    ap.add_argument("--c2", default=os.getenv("C2", ""))
    ap.add_argument("--c3", default=os.getenv("C3", ""))
    ap.add_argument("--c4", default=os.getenv("C4", ""))
    ap.add_argument("--nota-manual", dest="nota_manual", default=os.getenv("NOTA_MANUAL", ""))
    ap.add_argument("--precio-ref", dest="precio_ref", default=os.getenv("PRECIO_REF", ""))
    ap.add_argument("--mcap-m", dest="mcap_m", default=os.getenv("MCAP_M", ""))
    ap.add_argument("--metricas-json", dest="metricas_json", default=os.getenv("METRICAS_JSON", ""))
    ap.add_argument("--fuentes-metricas-json", dest="fuentes_metricas_json", default=os.getenv("FUENTES_METRICAS_JSON", ""))
    ap.add_argument("--justificacion-nota", dest="justificacion_nota", default=os.getenv("JUSTIFICACION_NOTA", ""))
    ap.add_argument("--resumen", default=os.getenv("RESUMEN", ""))
    ap.add_argument("--catalizador", default=os.getenv("CATALIZADOR", ""))
    ap.add_argument("--invalidacion", default=os.getenv("INVALIDACION", ""))
    ap.add_argument("--motivo", default=os.getenv("MOTIVO", ""))
    ap.add_argument("--telegram", default=os.getenv("ENVIAR_TELEGRAM", "false"))
    args = ap.parse_args()

    reg = _cargar_registro()
    accion = args.accion.upper()
    msg_tg = ""

    if accion == "REGISTRAR":
        sub = {"c1": args.c1, "c2": args.c2, "c3": args.c3, "c4": args.c4}
        has_sub = any(str(v).strip() for v in sub.values())
        met = json.loads(args.metricas_json) if (args.metricas_json or "").strip() else {}
        if not isinstance(met, dict):
            raise ValueError("METRICAS_JSON debe ser un objeto JSON (clave: valor).")
        fuentes_met = json.loads(args.fuentes_metricas_json) if (args.fuentes_metricas_json or "").strip() else {}
        if not isinstance(fuentes_met, dict):
            raise ValueError("FUENTES_METRICAS_JSON debe ser un objeto JSON (métrica: evidencia).")
        nuevo, prev = registrar_activo(reg, {
            "vertical": args.vertical,
            "ticker": args.ticker,
            "nombre": args.nombre,
            "cik_o_slug": args.cik_o_slug,
            "rol": args.rol,
            "ancla_ref": args.ancla_ref,
            "estado_override": args.estado_override,
            "subnotas": sub if has_sub else None,
            "nota_manual": args.nota_manual,
            "precio_ref": args.precio_ref,
            "mcap_m": args.mcap_m,
            "metricas": met,
            "fuentes_metricas": fuentes_met,
            "justificacion_nota": args.justificacion_nota,
            "resumen": args.resumen,
            "catalizador": args.catalizador,
            "invalidacion": args.invalidacion,
            "motivo": args.motivo,
        })
        _guardar_registro(reg)
        flags = alertas_metricas(nuevo)
        nota_s = f"{_fmt_num(nuevo['nota_total'], 1)}/10" if nuevo.get("nota_total") is not None else "sin nota"
        op = "Actualizado" if prev else "Creado"
        msg_tg = (
            f"📌 {op}: {nuevo['id']} → {EMOJI_NIVEL.get(nuevo['nivel'], '')} {nuevo['nivel']} ({nota_s})\n"
            f"Desglose: {_fmt_subnotas(nuevo)}\n"
            f"Alertas: {', '.join(flags) if flags else 'ninguna'}\n"
            f"Resumen: {nuevo.get('resumen', '')[:250]}"
        )
        print(msg_tg)

    elif accion == "ARCHIVAR":
        vertical = args.vertical.strip().upper()
        ticker = args.ticker.strip().upper()
        idx = _buscar_indice(reg, vertical, ticker)
        if idx is None:
            raise ValueError(f"No existe {vertical}:{ticker} en {REGISTRO_PATH}.")
        nuevo, prev = registrar_activo(reg, {
            "vertical": vertical, "ticker": ticker,
            "estado_override": "DESCARTADA",
            "motivo": args.motivo or "Archivado / descartado",
        })
        _guardar_registro(reg)
        msg_tg = f"🔴 Archivado: {nuevo['id']} ({prev['nivel']} → DESCARTADA) · {args.motivo or 'sin motivo'}"
        print(msg_tg)

    elif accion == "EXPORTAR_MONITORES":
        sync = generar_sync_monitores(reg)
        msg_tg = f"🔁 Exportado {SYNC_PATH.name} con {len(sync['verticales'])} verticales."
        print(msg_tg)

    if accion in ("REGISTRAR", "ARCHIVAR"):
        generar_sync_monitores(reg)
    # Siempre regenerar TABLERO y CSV
    md = generar_tablero_md(reg)
    TABLERO_PATH.write_text(md, encoding="utf-8")
    generar_csv(reg)
    escribir_step_summary(md)

    if not msg_tg:
        msg_tg = f"📊 Tablero regenerado ({len(reg['activos'])} activos) → {TABLERO_PATH.name}"
        print(msg_tg)

    if str(args.telegram).strip().lower() in ("true", "1", "yes", "si", "sí"):
        enviar_telegram(msg_tg)


if __name__ == "__main__":
    main()