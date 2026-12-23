"""Acciones en circulación desde la portada del último 10-Q/10-K/20-F.

Se usa cuando el dato XBRL falta o tiene más de 90 días. Es conservador: si la
portada da varias cifras distintas (p. ej. Clase A y B) no sustituye nada.
"""
import re
from datetime import date, datetime, timedelta, timezone

MAX_DIAS_XBRL = 90
MESES = ["january", "february", "march", "april", "may", "june", "july",
         "august", "september", "october", "november", "december"]
FECHA = re.compile(r"\b(" + "|".join(MESES) + r")\s+(\d{1,2}),?\s+(20\d{2})", re.I)
NUMERO = re.compile(r"(?<![$\d.,])(\d{1,3}(?:,\d{3}){2,3}|\d{1,3}(?:\.\d+)?\s+billion)(?![\d,])", re.I)


def extraer(texto):
    """Devuelve (acciones, fecha_iso) o None si no hay una cifra clara."""
    inicio = texto.upper().find("SECURITIES AND EXCHANGE COMMISSION")
    zona = " ".join(texto[max(inicio, 0):max(inicio, 0) + 15_000].split())
    hallados = {}
    for m in NUMERO.finditer(zona):
        antes, despues = zona[max(0, m.start() - 160):m.start()], zona[m.end():m.end() + 160]
        cerca = (antes + " " + despues).lower()
        if "outstanding" not in cerca or not re.search(r"shares|common stock", cerca):
            continue
        crudo = m.group(1).lower()
        val = float(crudo.split()[0]) * 1e9 if "billion" in crudo else float(crudo.replace(",", ""))
        fechas = list(FECHA.finditer(antes)) or list(FECHA.finditer(despues))
        if not fechas:
            continue
        mes, dia, anio = (fechas[-1] if FECHA.search(antes) else fechas[0]).groups()
        try:
            hallados[val] = date(int(anio), MESES.index(mes.lower()) + 1, int(dia)).isoformat()
        except ValueError:
            continue
    if len(hallados) != 1:
        return None
    return next(iter(hallados.items()))


def actualizar(acciones, cik, informes_recientes, descargar_texto):
    """Devuelve (acciones, aviso). Ante cualquier duda conserva el dato XBRL."""
    if acciones:
        if acciones.get("es_dual_class"):
            return acciones, None
        edad = (date.today() - date.fromisoformat(acciones["end"])).days
        if edad <= MAX_DIAS_XBRL:
            return acciones, None
    try:
        desde = datetime.now(timezone.utc) - timedelta(days=500)
        informes = informes_recientes(cik, desde, {"10-Q", "10-K", "20-F"})
        if not informes:
            return acciones, None
        dato = extraer(descargar_texto(informes[0][5], max_bytes=14_000_000))
    except Exception as e:
        return acciones, f"No se pudo leer la portada: {e}"
    if not dato:
        return acciones, "Acciones XBRL >90d y portada no concluyente (verificar)" if acciones else None
    val, fecha = dato
    if acciones:
        if fecha <= acciones["end"]:
            return acciones, None
        if not 1 / 3 <= val / acciones["val"] <= 3:
            return acciones, f"Portada ({val / 1e6:,.1f}M acc.) difiere mucho del XBRL (¿split?): verificar"
    nuevo = {"val": val, "end": fecha, "tag": "portada", "dilucion_1a": None, "es_respaldo": False}
    return nuevo, f"Acciones tomadas de portada ({fecha})"
