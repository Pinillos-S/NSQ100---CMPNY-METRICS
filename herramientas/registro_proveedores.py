"""Contraste bursátil del orden de #66. La cohorte no se recalcula al evaluar."""
import argparse
import json
from http.client import HTTPException
from datetime import date, datetime, timezone
from functools import lru_cache
from itertools import combinations
from math import isfinite

from herramientas.evaluar_hipotesis import descargar, evaluar
from herramientas.radar_anclas import RAIZ

REVISION = "c64c0d38d96ff11d9f337ea825fd876283153308"
REGISTRO = "2027-01-03T00:00:00Z"
COHORTE = (
    ("TSSI", "XLK"), ("AAON", "XLI"), ("POWL", "XLI"), ("AAOI", "XLK"),
    ("TGEN", "XLI"), ("EOSE", "XLI"), ("SUPX", "XLK"), ("NVTS", "XLK"),
)
HORIZONTES = (1, 5, 20)
SALIDA = RAIZ / "informes/REGISTRO_PROVEEDORES.md"


def contraste(ahora, proveedor=descargar):
    if ahora.tzinfo is None or ahora < datetime.fromisoformat(REGISTRO):
        raise ValueError("Registro todavía no efectivo o fecha sin zona")

    @lru_cache(maxsize=None)
    def consultar(simbolo, inicio, fin):
        tipo = "ETF" if simbolo in {"SPY", "XLI", "XLK"} else "EQUITY"
        try:
            serie = proveedor(simbolo, inicio, fin, tipo)
        except (OSError, HTTPException, ValueError, KeyError, TypeError, IndexError, OverflowError) as error:
            errores[simbolo] = type(error).__name__
            return {}
        return {d: x for d, x in serie.items()
                if type(x) in (float, int) and isfinite(x) and x > 0}

    def calendario(inicio, fin):
        # Solo el intervalo enero-febrero de esta cohorte, con el festivo de MLK.
        return [d for n in range(inicio.toordinal(), fin.toordinal()+1)
                if (d := date.fromordinal(n)).weekday() < 5 and d != date(2027, 1, 18)]

    errores = {}
    detalle = {}
    for ticker, sector in COHORTE:
        ficha = dict(ticker=ticker, mercado="SPY", sector=sector,
                     registro_utc=REGISTRO, horizontes=HORIZONTES)
        detalle[ticker] = evaluar(ficha, ahora, calendario, consultar)

    resumen = []
    for i, h in enumerate(HORIZONTES):
        filas = [x["filas"][i] for x in detalle.values()]
        valores = [f["diferencias_pp"][1] for f in filas if f["estado"] == "calculada"]
        fila = dict(sesiones=h, cobertura=len(valores), estado="pendiente")
        if len(valores) == len(COHORTE):
            pares = list(combinations(valores, 2))
            aciertos = sum(a > b for a, b in pares)
            empates = sum(a == b for a, b in pares)
            fila.update(estado="calculada", concordantes=aciertos, empates=empates,
                        discordantes=len(pares)-aciertos-empates,
                        saldo=2*aciertos+empates-len(pares))
        elif any(f["estado"] == "incompleta" for f in filas):
            fila["estado"] = "incompleta"
        resumen.append(fila)
    return dict(revision=REVISION, registro_utc=REGISTRO, corte_utc=ahora.astimezone(timezone.utc).isoformat(),
                cohorte=COHORTE, resumen=resumen, detalle=detalle, errores=errores)


def informe():
    filas = [f"| {i} | {t} | {s} |" for i, (t, s) in enumerate(COHORTE, 1)]
    return "\n".join([
        "# Primer contraste bursátil del orden central", "",
        f"Registro efectivo previsto para {REGISTRO}. Solo será válido si la versión queda en GitHub "
        "antes de ese instante. Si se incumple, descartar este inicio y registrar otra cohorte. "
        "Conservar el commit del PR y cualquier rectificación por separado.", "",
        f"[Orden de referencia de #66](https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/{REVISION}/informes/COMPARACION_PROVEEDORES.md) "
        "con inversión al ritmo histórico y emisión al 80 % del cierre. Se congela el orden completo, "
        "incluidos los casos con restricciones de capital. El 31/12/2026 solo sirve para la valoración.", "",
        "| Puesto | Empresa | Referencia sectorial |", "|---:|---|---|", *filas, "",
        "## Criterio fijado antes de observar los cierres", "",
        "Hipótesis exploratoria a 20 sesiones. La empresa mejor situada en cada par superará a la otra "
        "en retorno ajustado menos retorno de su propio sector en puntos porcentuales. Se cuentan los 28 pares "
        "sin redondear. Un saldo de concordantes menos discordantes positivo apoya la dirección prevista, "
        "uno negativo la contradice y cero es inconcluso. Los empates aportan cero. Los pares comparten "
        "empresas y no son observaciones independientes.", "",
        "Base prevista el 04/01/2027. Cortes descriptivos el 05/01 y 11/01, principal el 02/02. "
        "Se aplica el [calendario NYSE](https://www.nyse.com/trade/hours-calendars) consultado el 02/01/2027 "
        "con festivo el 18/01. Ante cierre extraordinario, suspender el cálculo y documentar el calendario corregido. "
        "Se espera hasta el día siguiente en Nueva York.", "",
        "Se usan cierres ajustados en USD de Yahoo Finance y la [fórmula del proyecto](../GUIA_OPERATIVA.md#hipótesis-y-resultados). "
        "El exceso frente a [SPY](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy) "
        "se muestra aparte. Restar el mismo mercado a todos conserva el orden.", "",
        "Las fichas de State Street consultadas el 02/01/2027 sustentan el alcance de "
        "[XLK](https://www.ssga.com/us/en/intermediary/etfs/state-street-technology-select-sector-spdr-etf-xlk) "
        "para hardware, comunicaciones y chips y de [XLI](https://www.ssga.com/us/en/intermediary/etfs/state-street-industrial-select-sector-spdr-etf-xli) "
        "para equipos industriales. La asignación por actividad es un supuesto. No implica pertenencia al índice "
        "ni controla tamaño o riesgo de financiación.", "",
        "Si falta una acción o referencia, conservar el caso y omitir el saldo de ese horizonte. "
        "Documentar suspensiones, adquisiciones y exclusiones con fuentes antes de interpretar el resultado. "
        "No sustituir empresas ni imputar ceros. Una ventana corta no valida el precio a 2031, "
        "la ejecución económica ni una alerta.", "",
        "Tras cada corte, ejecutar `python -m herramientas.registro_proveedores --evaluar` y conservar el JSON "
        "fechado con cierres, cobertura y errores. Este documento fija el protocolo y no contiene resultados.", ""])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluar", action="store_true")
    if parser.parse_args().evaluar:
        print(json.dumps(contraste(datetime.now(timezone.utc)), indent=2, allow_nan=False))
    else:
        SALIDA.write_text(informe(), encoding="utf-8")
