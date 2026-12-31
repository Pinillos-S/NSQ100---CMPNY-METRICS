"""Auditoría local de solo lectura. Ejecutar python -m herramientas.auditar_fase1."""
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from herramientas import clasificar as cl, compromisos as co
from herramientas.dossier_auditoria import ALIAS_INTL

MONITORES = {"NASDAQ100": "informe", "SP500": "informe_sp500",
             "CRYPTO_SEC": "informe_crypto_sec", "CRYPTO_ONCHAIN": "informe_crypto_onchain"}


def objetivo(a):
    t = a["ticker"]
    if t in ALIAS_INTL:
        return "INTL", ALIAS_INTL[t]
    return ("ONCHAIN" if a["carril"] == "C" else "SEC"), t


def ultimo_dossier(carpeta, tipo, simbolo):
    prefijo = f"dossier_{tipo}_{simbolo}_"
    for archivo in sorted(carpeta.glob("dossier_*.md"), reverse=True):
        if not archivo.name.startswith(prefijo):
            continue
        try:
            date.fromisoformat(archivo.stem[len(prefijo):])
        except ValueError:
            continue
        if archivo.is_file() and archivo.stat().st_size:
            return archivo
    return None


def foto(texto):
    filas = []
    tabla = False
    for linea in texto.splitlines():
        if linea.startswith("| Nivel / Rol |"):
            tabla = True
        elif tabla and not linea.startswith("|"):
            break
        elif tabla and linea.startswith("| "):
            columnas = linea.split("|")
            filas.append(columnas[2].strip())
    return Counter(filas)


def revisar_iren(doc, activo):
    fila = next((l.split("|") for l in doc.splitlines() if "| IREN |" in l), [])
    if len(fila) < 9 or not fila[8].strip().endswith(")"):
        return "IREN · FCF no disponible, revisar el desglose de compras."
    marca = re.search(r"FCF al (\d{4}-\d{2}-\d{2}) incluye PP&E y hardware", doc)
    if not marca:
        return "IREN · el informe no acredita la inclusión de hardware. Regenerar Crypto SEC."
    fuente = activo.get("fuentes_metricas", {}).get("fcf_q_m", {})
    if fuente.get("estado") == "verificado" and marca[1] == fuente.get("fecha_dato") and "(~3m)" in fila[8]:
        esperado = f"{activo['metricas']['fcf_q_m']:,.0f} M$ (~3m)"
        if fila[8].strip() != esperado:
            return "IREN · el FCF trimestral difiere del valor verificado para el mismo cierre."


def revisar_rune(doc, dossier):
    if "RUNE usa el módulo `thorchain-dex`" not in doc:
        return "RUNE · el monitor no identifica el módulo DEX. Regenerar On-Chain."
    if "TVL: `thorchain-dex` · Comisiones/ingresos: `thorchain-dex`" not in dossier:
        return "RUNE · el dossier no confirma el mismo módulo DEX para TVL y comisiones."
    for linea in dossier.splitlines():
        if linea.startswith(("| Fees |", "| Revenue (Protocolo) |", "| Holders Revenue (captura) |")):
            if "`thorchain-dex`" not in linea:
                return "RUNE · revisar los módulos de las series de ingresos del dossier."


def incidencias_rss(doc):
    """Agrupa fallos por proveedor y código sin contar reintentos como noticias."""
    ticker = "sin identificar"
    grupos = {}
    for linea in doc.splitlines():
        if linea.startswith("#"):
            cab = re.search(r"\(([^() ]+) — ", linea)
            ticker = cab[1] if cab else "sin identificar"
        fallo = re.match(r"- ERROR en (Google News RSS|RSS directo): (.*)", linea)
        if fallo:
            codigo = re.search(r"HTTP (?:Error )?([45]\d{2})\b", fallo[2])
            motivo = "HTTP " + codigo[1] if codigo else "consulta fallida"
            grupos.setdefault((fallo[1], motivo), []).append(ticker)
    return [f"{fuente} ({motivo}) · {len(tickers)} consultas sin cobertura "
            f"({', '.join(dict.fromkeys(tickers))}). No inferir ausencia de noticias."
            for (fuente, motivo), tickers in grupos.items()]


def auditar(raiz):
    def leer(nombre):
        return (raiz / nombre).read_text(encoding="utf-8-sig")

    reg = json.loads(leer("datos/registro_clasificacion.json"))
    activos = reg["activos"]
    sync = json.loads(leer("datos/sync_monitores.json"))
    diario = json.loads(leer("datos/compromisos.json"))
    fichas = diario["compromisos"]
    errores, avisos = [], []
    for grupo, clave in ((activos, "activo"), (fichas, "compromiso")):
        for ident, n in Counter(x["id"] for x in grupo).items():
            if n > 1:
                errores.append(f"{clave} duplicado {ident}")
    for a in activos:
        if cl.calcular_nivel(a.get("nota_total"), a.get("estado_override"), reg["umbrales"]) != a["nivel"]:
            errores.append(f"Nivel incoherente en {a['id']}")
    for x in fichas:
        if x["estado"] in co.ABIERTOS and x["ticker"] not in {a["ticker"] for a in activos}:
            errores.append(f"Ficha sin activo {x['id']}")
    # Reproducir exportaciones sin sobrescribir los documentos ni depender del día de ejecución.
    with TemporaryDirectory() as tmp, patch.object(cl, "CSV_PATH", Path(tmp)/"r.csv"), \
            patch.object(cl, "SYNC_PATH", Path(tmp)/"s.json"), patch.object(co, "INFORME", Path(tmp)/"c.md"):
        cl.generar_csv(reg)
        if cl.CSV_PATH.read_text(encoding="utf-8") != leer("datos/registro_clasificacion.csv"):
            errores.append("El CSV difiere del registro")
        if cl.generar_sync_monitores(reg)["verticales"] != sync["verticales"]:
            errores.append("La sincronización difiere del registro")
        tablero = leer("informes/TABLERO_CLASIFICACION.md")
        if cl.generar_tablero_md(reg).splitlines()[1:] != tablero.splitlines()[1:]:
            errores.append("El tablero difiere del registro")
        informe = leer("informes/COMPROMISOS.md")
        fecha = date.fromisoformat(re.search(r"Actualizado: (\d{4}-\d\d-\d\d)", informe)[1])
        co.escribir_informe(diario, fecha)
        if co.INFORME.read_text(encoding="utf-8") != informe:
            errores.append("El informe de compromisos difiere del diario")

    lineas = [f"# Auditoría de la fase 1 · sincronización del {sync['generado']}", "",
              f"{len(activos)} activos y {len(fichas)} fichas de compromiso. "
              f"El diario contiene {len(set(diario['vistos']))} accesos únicos vistos.", "",
              "## Monitores", "", "| Vertical | Informe | Sincronización | Filas |",
              "|---|---|---|---:|"]
    for v, nombre in MONITORES.items():
        doc = leer(f"informes/{nombre}.md")
        datos = foto(doc)
        avisos.extend(f"{v} · {mensaje}" for mensaje in incidencias_rss(doc))
        esperados = Counter(a["ticker"] for a in activos if a["vertical"] == v
                            and a["nivel"] != "DESCARTADA" and a["rol"] != "COLA")
        if v == "CRYPTO_SEC" and "IREN" in esperados:
            activo = next(a for a in activos if a["ticker"] == "IREN" and a["vertical"] == v)
            aviso = revisar_iren(doc, activo)
            if aviso:
                avisos.append(aviso)
        if v == "CRYPTO_ONCHAIN" and "RUNE" in esperados:
            ruta = ultimo_dossier(raiz/"dossiers", "ONCHAIN", "RUNE")
            aviso = revisar_rune(doc, ruta.read_text(encoding="utf-8") if ruta else "")
            if aviso:
                avisos.append(aviso)
        if datos != esperados:
            errores.append(f"{v} · faltan {dict(esperados-datos)}, sobran {dict(datos-esperados)}")
        marca = re.search(r"sync_monitores.json. \(([\d-]+)\)", doc)
        sello = marca[1] if marca else "sin fecha"
        if sello != sync["generado"]:
            avisos.append(f"{v} · actualizar el informe con la sincronización vigente")
        if "HTTP 451" in doc:
            avisos.append(f"{v} · revisar la fuente con HTTP 451. Su ausencia no equivale a cero")
        lineas.append(f"| {v} | {doc[2:12]} | {sello} | {sum(datos.values())} |")
    lineas.extend(["", "## Dossiers y métricas", "",
                   "Se busca el último dossier por símbolo y carril para cada activo en seguimiento o en cola. "
                   "Las anclas clasificadas como ANCLA y los descartados solo se incluyen si tienen métricas. "
                   "La presencia de un fichero no certifica el contenido.", "",
                   "| Activo | Carril | Último dossier | Métricas del registro |", "|---|---|---|---|"])
    total = verificadas = con = universo = en_seguimiento = 0
    for a in activos:
        n = len(a.get("metricas") or {})
        total += n
        resumen = cl.resumen_trazabilidad_metricas(a)
        if n:
            verificadas += int(resumen.split("/")[0])
        tipo, simbolo = objetivo(a)
        ultimo = "fuera de alcance"
        if a["nivel"] not in ("ANCLA", "DESCARTADA"):
            universo += 1
            en_seguimiento += n
            archivo = ultimo_dossier(raiz/"dossiers", tipo, simbolo)
            ultimo = "falta"
            if archivo:
                con += 1
                ultimo = f"[{archivo.stem[-10:]}](../dossiers/{archivo.name})"
            else:
                avisos.append(f"Generar dossier {tipo} de {simbolo}")
        elif not n:
            continue
        lineas.append(f"| {a['ticker']} | {tipo} | {ultimo} | {resumen} |")
    lineas.extend(["", f"Dossiers disponibles para {con} de {universo} activos. "
                   f"Estos activos reúnen {en_seguimiento} métricas. De las {total} métricas del registro completo, {verificadas} figuran como verificadas con evidencia estructurada. "
                   "Una métrica sin evidencia completa requiere contraste con la fuente original.", "",
                   "## Diferencias de integridad", ""])
    lineas += [f"- {e}" for e in errores] or ["Sin diferencias en identificadores, niveles, exportaciones, composición de monitores e informe del diario."]
    if total > verificadas:
        avisos.append("Revisar las métricas por activo y periodo antes de usarlas para comparar empresas. "
                      "Registrar fuente, URL, fecha del dato, fecha de consulta, tipo y estado sin reemplazar valores históricos con cifras actuales.")
    lineas += ["", "## Seguimiento", ""] + [f"- {a}" for a in avisos]
    lineas += ["", "Para repetir la comprobación desde la raíz, ejecutar `python -m herramientas.auditar_fase1`. "
               "El comando escribe en la salida estándar y devuelve un código de error si hay diferencias de integridad."]
    return "\n".join(lineas), errores


if __name__ == "__main__":
    informe, errores = auditar(Path("."))
    print(informe)
    raise SystemExit(int(bool(errores)))
