"""Acciones en circulación desde la portada del último 10-Q/10-K/20-F.

Se usa cuando el dato XBRL falta o tiene más de 90 días. Es conservador: si la
portada da varias cifras distintas (p. ej. Clase A y B) no sustituye nada.
"""
import re
import json
from pathlib import Path
from datetime import date, datetime, timedelta, timezone

MAX_DIAS_XBRL = 90
MESES = ["january", "february", "march", "april", "may", "june", "july",
         "august", "september", "october", "november", "december"]
FECHA = re.compile(r"\b(" + "|".join(MESES) + r")\s+(\d{1,2}),?\s+(20\d{2})", re.I)
NUMERO = re.compile(r"(?<![$\d.,])(\d{1,3}(?:,\d{3}){2,3}|\d{1,3}(?:\.\d+)?\s+billion)(?![\d,])", re.I)


def fecha_de_la_cifra(antes, despues):
    """Manda la fecha introducida por "as of"; si no hay, la más cercana a la cifra."""
    previas, posteriores = list(FECHA.finditer(antes)), list(FECHA.finditer(despues))
    cercanas = []
    if previas:
        m = previas[-1]
        cercanas.append((not antes[:m.start()].rstrip().lower().endswith("as of"), len(antes) - m.end(), m))
    if posteriores:
        m = posteriores[0]
        cercanas.append((not despues[:m.start()].rstrip().lower().endswith("as of"), m.start(), m))
    return min(cercanas, key=lambda x: x[:2])[2] if cercanas else None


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
        elegida = fecha_de_la_cifra(antes, despues)
        if not elegida:
            continue
        mes, dia, anio = elegida.groups()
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


def referencia_sec(ticker, cik, corte, registros=None):
    """Último saldo revisado que ya era público en el corte, sin acumular saldos."""
    if registros is None:
        registros = json.loads((Path(__file__).resolve().parents[1]/"datos/acciones_contrastadas.json")
                               .read_text(encoding="utf-8"))
    disponibles = []
    for r in registros:
        if r["ticker"] != ticker or r["cik"] != int(cik):
            continue
        fecha, publicado = map(date.fromisoformat, (r["fecha"], r["publicado"]))
        if publicado > corte:
            continue
        emitidas = r.get("emitidas", 0)
        if (fecha > publicado or type(r["saldo"]) is not int or r["saldo"] <= 0
                or type(emitidas) is not int or emitidas < 0
                or (emitidas and date.fromisoformat(r["fecha_saldo"]) >= fecha)
                or not r["fuente"].startswith("https://www.sec.gov/Archives/edgar/data/")):
            raise ValueError(f"Referencia SEC no válida para {ticker}")
        disponibles.append(r)
    if not disponibles:
        return None
    ultima = max(disponibles, key=lambda x: (x["fecha"], x["publicado"]))
    if sum(r["fecha"] == ultima["fecha"] and r["publicado"] == ultima["publicado"]
           for r in disponibles) != 1:
        raise ValueError("Referencias simultáneas sin conciliar")
    return dict(ultima, total=ultima["saldo"]+ultima.get("emitidas", 0))


def conciliar(acciones, ticker, cik, corte=None):
    """Aplica referencias fechadas. Una emisión ya incluida nunca se vuelve a sumar."""
    corte = corte or datetime.now(timezone.utc).date()
    r = referencia_sec(ticker, cik, corte)
    if not r or (acciones and acciones.get("es_dual_class")):
        return acciones, None
    if acciones and not acciones.get("es_respaldo"):
        if acciones["end"] > r["fecha"]:
            return acciones, None
        if acciones["end"] == r["fecha"] and acciones["val"] == r["total"]:
            return acciones, None
        if r.get("emitidas") and acciones["end"] >= r["fecha_saldo"]:
            if acciones["val"] == r["total"]:
                return acciones, None
            if acciones["end"] > r["fecha_saldo"] or acciones["val"] != r["saldo"]:
                return None, "Capitalización omitida por saldo intermedio sin conciliar"
        elif acciones["end"] == r["fecha"] and acciones["tag"] in ("portada", "EntityCommonStockSharesOutstanding"):
            return None, "Capitalización omitida por conflicto de saldos SEC del mismo día"
    etiqueta = "estimación tras emisión" if r.get("emitidas") else "saldo SEC"
    nuevo = dict(val=r["total"], end=r["fecha"], tag=etiqueta, es_respaldo=False, dilucion_1a=None)
    aviso = f"Acciones · [{etiqueta} al {r['fecha']}]({r['fuente']}) · {r['total']:,}. {r['nota']}"
    if (corte-date.fromisoformat(r["fecha"])).days > MAX_DIAS_XBRL:
        aviso += " Saldo de más de 90 días."
    return nuevo, aviso
