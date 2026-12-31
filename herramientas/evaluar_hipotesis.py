"""Seguimiento prospectivo de precios. El contraste económico requiere evidencia aparte."""
import json
import math
from http.client import HTTPException
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from herramientas.cerrar_hipotesis import ESTADOS, consultar
from herramientas.hipotesis_ancla import instante
from herramientas.radar_anclas import RAIZ, leer, referencia

NY = ZoneInfo("America/New_York")
DIA = timedelta(days=1)


def sesiones(inicio, fin):
    import exchange_calendars as xc
    calendario = xc.get_calendar("XNYS")
    return [t.date() for t in calendario.sessions_in_range(inicio.isoformat(), fin.isoformat())]


class TipoInvalido(ValueError):
    pass


def extraer(datos, simbolo, tipo=None):
    r = datos["chart"]["result"][0]
    meta = r["meta"]
    if meta["symbol"].upper() != simbolo or meta["currency"] != "USD":
        raise ValueError("símbolo o moneda incorrectos")
    if tipo and meta.get("instrumentType") != tipo:
        raise TipoInvalido(f"sin identificación como {tipo}")
    precios = {}
    for ts, cierre in zip(r["timestamp"], r["indicators"]["adjclose"][0]["adjclose"], strict=True):
        if cierre is not None and math.isfinite(cierre) and cierre > 0:
            precios[datetime.fromtimestamp(ts, NY).date()] = cierre
    return precios


def descargar(simbolo, inicio, fin, tipo):
    def epoch(d):
        return int(datetime.combine(d, datetime.min.time(), NY).timestamp())

    params = urlencode(dict(period1=epoch(inicio), period2=epoch(fin + DIA),
                            interval="1d", includeAdjustedClose="true"))
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(simbolo, safe="")
    with urlopen(Request(url + "?" + params, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as f:
        return extraer(json.load(f), simbolo, tipo)


def evaluar(ficha, ahora, calendario=sesiones, proveedor=None):
    if ahora.tzinfo is None:
        raise ValueError("Se requiere una hora con zona")
    inicio = instante(ficha["registro_utc"]).astimezone(NY).date() + DIA
    fin = min(ahora.astimezone(NY).date() - DIA, inicio + 60 * DIA)
    dias = calendario(inicio, fin)[:21] if inicio <= fin else []
    simbolos = [ficha["ticker"], ficha["mercado"], ficha["sector"]]
    series = {}
    avisos = []
    if len(dias) >= 2:
        for s, tipo in zip(simbolos, ("EQUITY", "ETF", "ETF"), strict=True):
            try:
                if proveedor is None:
                    series[s] = descargar(s, dias[0], dias[-1], tipo)
                else:
                    series[s] = proveedor(s, dias[0], dias[-1])
            except (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError, OverflowError) as e:
                series[s] = {}
                detalle = str(e) if isinstance(e, TipoInvalido) else type(e).__name__
                avisos.append(f"{s} ({detalle})")
    filas = []
    for h in ficha["horizontes"]:
        fila = dict(sesiones=h, estado="pendiente")
        if dias:
            fila["base"] = dias[0].isoformat()
        if h < len(dias):
            fila["fin"] = dias[h].isoformat()
            faltan = [f"{s} {d}" for s in simbolos for d in (dias[0], dias[h]) if d not in series[s]]
            if faltan:
                fila.update(estado="incompleta", faltan=faltan)
            else:
                pares = {s: [series[s][dias[0]], series[s][dias[h]]] for s in simbolos}
                a, m, b = [100 * (y / x - 1) for x, y in pares.values()]
                fila.update(estado="calculada", cierres=pares, porcentajes=[a, m, b],
                            diferencias_pp=[a - m, a - b])
        filas.append(fila)
    return dict(filas=filas, avisos=avisos)


def informe(carpeta, ahora, **opciones):
    casos = {}
    fuentes = {}
    totales = dict.fromkeys(("abierta", "pendiente", *ESTADOS), 0)
    md = ["# Seguimiento de hipótesis", "", f"Corte UTC {ahora.isoformat()}", "",
          "Cada diferencia se expresa en puntos porcentuales. La cotización por sí sola "
          "no confirma el mecanismo económico ni demuestra causalidad.", ""]
    for ruta in sorted(carpeta.glob("*.json")):
        f = leer(ruta)
        if instante(f["registro_utc"]) > ahora:
            continue
        if f.get("fuente"):
            fuentes.setdefault(referencia(f["fuente"]), []).append(ruta.stem)
        economica = consultar(ruta, f, ahora)
        estado = economica["resultado"]
        totales[estado] += 1
        revision = {"pendiente": "revisión económica pendiente", "abierta": "plazo abierto"}.get(
            estado, estado.replace("_", " "))
        casos[ruta.stem] = dict(ficha=f, economia=economica)
        md.extend([f"## {ruta.stem} · {f['ticker']} · {revision}", ""])
        if f.get("metodo") != "XNYS_siguiente_v1":
            casos[ruta.stem]["estado"] = "sin método compatible"
            md.extend(["Sin método compatible. Se excluye de la comparación.", ""])
            continue
        resultado = evaluar(f, ahora, **opciones)
        casos[ruta.stem].update(resultado)
        if resultado["avisos"]:
            md.extend(["Precios sin validar · " + ", ".join(resultado["avisos"]), ""])
        md.extend([f"| Sesiones | Base | Fin | {f['ticker']} % | SPY % | {f['sector']} % | Δ mercado | Δ sector | Estado |",
                   "|---:|---|---|---:|---:|---:|---:|---:|---|"])
        for fila in resultado["filas"]:
            valores = fila.get("porcentajes", []) + fila.get("diferencias_pp", [])
            celdas = [str(fila["sesiones"]), fila.get("base", "—"), fila.get("fin", "—")]
            celdas += [f"{v:+.2f}" for v in valores] or ["—"] * 5
            celdas.append(" ".join([fila["estado"]] + fila.get("faltan", [])))
            md.append("| " + " | ".join(celdas) + " |")
            if fila["estado"] == "incompleta":
                print(f"::warning::Ficha {ruta.stem}, faltan cierres de " + ", ".join(fila["faltan"]))
        md.append("")
    compartidas = [ids for ids in fuentes.values() if len(ids) > 1]
    if casos:
        md[4:4] = ["## Balance económico", "",
                   f"{len(casos)} fichas y {len(fuentes)} fuentes identificadas. "
                   "Varias fichas pueden depender del mismo hecho.", "",
                   *["Fuente compartida por las fichas " + ", ".join(ids) for ids in compartidas], "",
                   *[
            f"- {k.replace('_', ' ').capitalize()} ({v})" for k, v in totales.items()], ""]
    if not casos:
        md.append("Sin hipótesis registradas. No hay resultados que evaluar.")
    return "\n".join(md), dict(corte=ahora.isoformat(), balance=totales, fuentes_distintas=len(fuentes),
                               fuentes_compartidas=compartidas, casos=casos)


if __name__ == "__main__":
    texto, datos = informe(RAIZ/"datos/hipotesis_ancla", datetime.now(timezone.utc))
    destino = RAIZ/"informes/evaluacion_ancla"
    destino.mkdir(parents=True, exist_ok=True)
    (destino/"seguimiento.md").write_text(texto, encoding="utf-8")
    (destino/"seguimiento.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    print(texto)
