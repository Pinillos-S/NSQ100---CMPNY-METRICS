"""Orden condicional de ocho proveedores, sin pesos probabilísticos."""
from math import isfinite

from herramientas import riesgo_proveedores as riesgo
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

liq = riesgo.l
ep = riesgo.ep
SALIDA = RAIZ / "informes/COMPARACION_PROVEEDORES.md"
REF = (1, 20)


def puestos(valores):
    """Empates con el mismo puesto. No asignar cero a datos ausentes."""
    if not valores or not all(isfinite(x) for x in valores.values()):
        raise ValueError("Comparación incompleta")
    return {t: 1+sum(y > x for y in valores.values()) for t, x in valores.items()}


def comparar(d, m, e):
    if e["descuento_pct"] != 10 or e["corte"] != d["corte"] or set(m["empresas"]) != set(ep.ocho.ORDEN):
        raise ValueError("Corte o universo incompatible")
    base = ep.calcular(e, m)
    flujos = liq.calcular(d, m)
    matriz = {}
    for i, factor in enumerate(d["factores"]):
        for descuento in d["descuentos"]:
            filas = {}
            for t, casos in base.items():
                x = m["empresas"][t]
                falta = liq.brecha(flujos[t][i])
                nuevas, dilucion = liq.emision(x, falta, descuento)
                v = riesgo.terminales(casos, x["acciones"]/1e6, nuevas)
                def anual(valor):
                    return 100*((valor/x["precio"])**0.2-1)
                filas[t] = dict(central=anual(v[1]), favorable=anual(v[2]),
                                adverso=anual(v[0]) if casos[0]["futuro"] is not None else None,
                                nuevas=nuevas, dilucion=dilucion, falta=falta,
                                original=casos[1]["anual"])
            for campo in ("central", "favorable", "original"):
                orden = puestos({t: x[campo] for t, x in filas.items()})
                for t in filas:
                    filas[t]["puesto_"+campo] = orden[t]
            matriz[factor, descuento] = filas
    return matriz


def informe(d, m, e, aaoi, tssi):
    matriz = comparar(d, m, e)
    ref = matriz[REF]
    orden = sorted(ref, key=lambda t: (ref[t]["puesto_central"], t))
    capital = aaoi["capital"]
    if (capital["circulacion"] != m["empresas"]["AAOI"]["acciones"] or
            capital["fecha_base"] != m["empresas"]["AAOI"]["fecha_acciones"] or
            aaoi["corte"] != e["base"] or tssi["corte"] != e["base"]):
        raise ValueError("Revisar fechas y base accionarial")
    disponible = capital["disponibles"]/1e6
    capacidad = disponible*m["empresas"]["AAOI"]["precio"]*(1-REF[1]/100)
    restante = max(0, ref["AAOI"]["falta"]-capacidad)
    supera = sum(f["AAOI"]["nuevas"] > disponible for f in matriz.values())
    tabla, cambios = [], []
    for t in orden:
        x = ref[t]
        doc = "POWL_AAON" if t in ("POWL", "AAON") else t
        anual = [f[t]["central"] for f in matriz.values()]
        rango = [f[t]["puesto_central"] for f in matriz.values()]
        adverso = "s/v" if x["adverso"] is None else fmt(x["adverso"])
        tabla.append(f"| {x['puesto_central']} | [{t}](AUDITORIA_{doc}.md) | {fmt(x['central'])} | "
                     f"{adverso} | {fmt(x['favorable'])} | {x['puesto_favorable']} |")
        cambios.append(f"| {t} | {x['puesto_original']} | {min(rango)}–{max(rango)} | "
                       f"{fmt(min(anual))} a {fmt(max(anual))} | {fmt(x['falta'])} | {fmt(x['dilucion'])} |")
    proxy = aaoi["fuentes"]["Convocatoria de junta · propuesta 1"]
    cumplen = [t for t in orden if all(f[t]["central"] >= e["descuento_pct"] for f in matriz.values())]
    return "\n".join([
        "# Comparación de ocho proveedores · 02/01/2027", "",
        "**Empresas que alcanzan el 10 % anual en el caso central con las nueve variantes de financiación** "
        "· " + (", ".join(cumplen) or "ninguna") + ".", "",
        "Se ordena por variación anual compuesta del precio en USD desde el cierre del 31/12/2026 "
        "hasta 2031, sin dividendos. Las hipótesis de ventas, margen y PER proceden de los "
        "[escenarios](ESCENARIOS_PROVEEDORES.md). El orden describe esas condiciones. "
        "No estima probabilidades, solvencia ni idoneidad de compra.", "",
        "## Cuánto cambia el orden si mejora el negocio", "",
        "Financiación de referencia con inversión al ritmo histórico y acciones emitidas al 80 % del cierre. "
        "El total de acciones recoge la mayor emisión entre la ya prevista y la necesaria para cubrir la brecha, "
        "como en el [análisis de riesgo](RIESGO_PROVEEDORES.md). Tasas anuales en porcentaje.", "",
        "| Puesto central | Empresa | Central | Adverso | Favorable | Puesto favorable |",
        "|---:|---|---:|---:|---:|---:|", *tabla, "",
        "s/v indica pérdidas que impiden aplicar un PER. Se omite el orden adverso por falta de cobertura. "
        "La recuperación cero del ejercicio de estrés no se presenta como cotización prevista.", "",
        "## Cuánto depende el orden de la financiación", "",
        "Se cruzan inversión al 50 %, 100 % y 150 % del ritmo histórico con descuentos de emisión del 0 %, 20 % y 40 %. "
        "En cada variante todas las empresas usan el mismo par de supuestos. El puesto original usa las emisiones "
        "del caso central antes del ajuste. Los extremos de cada fila no tienen por qué coincidir en la misma variante. "
        "Brecha y dilución corresponden a la referencia, suponiendo financiación íntegra con capital.", "",
        "| Empresa | Puesto original | Puestos centrales | Retorno anual central (%) | Brecha (M USD) | Dilución de la emisión (%) |",
        "|---|---:|---:|---:|---:|---:|", *cambios, "",
        "La brecha se simula desde septiembre de 2026 hasta diciembre de 2027, desde junio para SUPX. "
        "La dilución de la tabla es la de la emisión aislada, no un porcentaje adicional a sumar al escenario. "
        "Una línea de crédito, como la de AAON, podría evitar una emisión. Véanse [balances y ajustes](LIQUIDEZ_PROVEEDORES.md).", "",
        "## Límites que cambian la interpretación", "",
        f"- **TSSI**. El [10-Q del 05/11/2026]({tssi['informe']}) atribuye el {tssi['cliente']['ventas_pct']} % de las ventas "
        "del trimestre y de los nueve meses a septiembre a un solo cliente. Variar la financiación no simula su pérdida.",
        f"- **AAOI**. La [convocatoria del 21/12/2026]({proxy}) identifica {fmt(disponible)} M de acciones disponibles "
        f"al {capital['fecha_base']}, excluyendo posibles ventas del programa de noviembre. "
        f"La emisión simulada de referencia requiere {fmt(ref['AAOI']['nuevas'])} M. "
        f"Con el descuento del 20 % las disponibles aportarían unos {fmt(capacidad)} M USD antes de gastos y quedarían "
        f"{fmt(restante)} M USD por cubrir. La emisión simulada supera esa disponibilidad en {supera} de "
        f"{len(matriz)} variantes. El puesto presupone financiación suficiente. La ampliación propuesta para "
        f"la junta del {capital['junta']} no se da por aprobada.",
        "- **SUPX**. El caso favorable depende de convertir pedidos en ventas con margen. "
        "El [anticipo documentado](AUDITORIA_SUPX.md) no acredita el pago final ni la aceptación.", "",
        "## Qué se deja fuera del orden", "",
        "La brecha de valoración y la tasa anual del mismo escenario son transformaciones crecientes del mismo cociente "
        "entre precio terminal y cierre. Sumarlas contaría dos veces esa información. Tampoco se penaliza de nuevo "
        "la dilución ya incorporada al precio por acción. Los empates exactos comparten puesto y se calcula antes de redondear.", "",
        "Se excluyen la [atención](CRUCE_PROVEEDORES.md) y el [historial de ejecución](EJECUCION_PROVEEDORES.md) "
        "por cobertura desigual. El intervalo de puestos no mide toda la incertidumbre del negocio. "
        "Falta validación fuera de muestra antes de usar el orden en alertas.", ""])


if __name__ == "__main__":
    SALIDA.write_text(informe(leer(liq.DATOS), leer(ep.ocho.DATOS), leer(ep.DATOS),
                               leer(RAIZ/"datos/aaoi_2027-01-01.json"),
                               leer(RAIZ/"datos/tssi_2027-01-01.json")), encoding="utf-8")
