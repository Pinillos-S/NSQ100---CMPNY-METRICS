"""Cruce descriptivo del radar diario con los escenarios congelados."""
from datetime import date, timedelta
from statistics import mean

from herramientas import escenarios_proveedores as ep
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/cruce_proveedores_2027-01-02.json"
HISTORIAL = RAIZ / "datos/historial_narrativas.json"


def relativo(hoy, cfg, tk, n):
    cierre = hoy.get("cierre")
    if not cierre or cierre > hoy["fecha"]:
        return None
    serie = hoy.get("diferencias_pp", {}).get(tk, {})
    valor = serie.get(str(n), serie.get(n))
    if valor is not None or cierre != cfg["fechas"][-1]:
        return valor
    i = {5: 1, 20: 0}[n]
    def factor(t):
        precios = cfg["precios"][t]["ajustados"]
        return precios[-1] / precios[i]
    return 100 * (factor(tk) - factor("SPY"))


def menciones(x, tk):
    return x.get("proveedores", {}).get("menciones", {}).get(tk, {})


def cambio(dias, clave, empresa=False):
    """Cambio en puntos de cuota media diaria, con el último día incluido."""
    cuotas = []
    fin = max(dias)
    for i in range(14):
        x = dias.get(fin - timedelta(days=i))
        if not x or not x["total"] or x["version"] != dias[fin]["version"]:
            return None
        if not {"Negocios", "Tecnología"} <= set(x["fuentes"]):
            return None
        if empresa:
            if x.get("proveedores", {}).get("corte") != dias[fin].get("proveedores", {}).get("corte"):
                return None
            n = menciones(x, clave).get("general")
        else:
            n = x["temas"].get(clave, {}).get("n")
        if n is None:
            return None
        cuotas.append(100 * n / x["total"])
    return mean(cuotas[:7]) - mean(cuotas[7:])


def pp(x):
    return fmt(x) if x is not None else "s/d"


def cuenta(x):
    return str(x) if x is not None else "s/d"


def informe(hist, cfg):
    dias = {date.fromisoformat(x["fecha"]): x for x in hist}
    hoy = dias[max(dias)]
    mercado = leer(ep.ocho.DATOS)
    r = ep.calcular(leer(ep.DATOS), mercado)
    if mercado["precio_fecha"] != cfg["fechas"][-1] or any(
        mercado["empresas"][t]["precio"] != cfg["precios"][t]["ajustados"][-1]
        for t in ep.ocho.ORDEN
    ):
        raise ValueError("El corte bursátil difiere del usado para valorar")
    prensa = hoy["total"]
    trends = len(hoy.get("consultas", [])) if "Trends" in hoy["fuentes"] else None
    out = ["# Ocho proveedores · valoración, mercado y atención", "",
           f"Radar del {hoy['fecha']} UTC · {prensa} titulares generales · {cuenta(trends)} consultas en Trends. "
           f"Cierre para rentabilidades relativas del {hoy.get('cierre') or 's/d'}.", "",
           "La brecha mide cuánto supera el valor central descontado al 10 % al cierre del 31/12/2026. "
           "Se mantiene fija para poder contrastar los [escenarios originales](ESCENARIOS_PROVEEDORES.md). "
           "Las dos columnas frente a SPY restan su rentabilidad ajustada a la de cada acción, en puntos porcentuales (pp).", "",
           "| Empresa | Brecha central | 5 sesiones vs. SPY (pp) | 20 sesiones vs. SPY (pp) | Titulares directos | Consultas directas | Cambio de cuota (pp) |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for t in ep.ocho.ORDEN:
        m = menciones(hoy, t)
        out.append(f"| {t} | {fmt(r[t][1]['diferencia'])} % | {pp(relativo(hoy, cfg, t, 5))} | "
                   f"{pp(relativo(hoy, cfg, t, 20))} | {cuenta(m.get('general') if prensa else None)} | "
                   f"{cuenta(m.get('trends') if trends else None)} | {pp(cambio(dias, t, True))} |")
    out += ["", "## Atención por tema", "",
            "| Tema | Prensa general | Consultas en Trends | Titulares temáticos en búsqueda dirigida | Cambio de cuota (pp) |",
            "|---|---:|---:|---:|---:|"]
    for tema in sorted({v["tema"] for v in cfg["empresas"].values()}):
        x = hoy["temas"].get(tema, {})
        dirigidas = hoy.get("dirigidas", {}).get(tema, {})
        consultas = len(x["busquedas"]) if trends and "busquedas" in x else None
        out.append(f"| {tema} | {cuenta(x.get('n') if prensa else None)} | {cuenta(consultas)} | "
                   f"{cuenta(dirigidas.get('tematicos'))} | {pp(cambio(dias, tema))} |")
    out += ["", "El cambio compara la cuota media diaria de titulares de los últimos siete días con la de los siete anteriores. "
            "Exige 14 días consecutivos con ambas secciones, misma configuración y, para empresas, mismo corte del catálogo. "
            "s/d indica cobertura insuficiente. Cero indica que el radar no detectó coincidencias en la muestra.", "",
            "Las menciones directas se basan en alias. Trends recoge consultas destacadas, sin medir volumen total. "
            "Los titulares dirigidos pueden solaparse con la prensa general. La atención sectorial no se atribuye a cada empresa y "
            "el rendimiento relativo no demuestra que una narrativa haya causado el movimiento.", "",
            "## Hitos de las auditorías al 02/01/2027", "",
            "| Empresa | Tema de seguimiento | Evidencia que cambiaría la lectura |", "|---|---|---|"]
    for t in ep.ocho.ORDEN:
        ficha = cfg["empresas"][t]
        doc = "POWL_AAON" if t in ("POWL", "AAON") else t
        out.append(f"| [{t}](AUDITORIA_{doc}.md) | {ficha['tema']} | {ficha['hito']} |")
    out += ["", "## Fuentes", "",
            "[Radar e historial de la muestra](NARRATIVAS.md) · [Datos del corte inicial](../datos/cruce_proveedores_2027-01-02.json). "
            "El radar usa Yahoo Finance. Solo para huecos del cierre del 31/12/2026 se usan los cierres ajustados de "
            "Stock Analysis del 2, 23 y 31 de diciembre de 2026.", "",
            " · ".join(f"[{t}]({v['url']})" for t, v in cfg["precios"].items())]
    return "\n".join(out)


if __name__ == "__main__":
    print(informe(leer(HISTORIAL), leer(DATOS)))
