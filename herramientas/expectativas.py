"""Escenarios inversos por empresa a partir de una captura inmutable."""
import argparse
import math
import re
from datetime import date
from pathlib import Path

from herramientas.exposicion_economica import fmt
from herramientas.radar_anclas import RAIZ, INFORMES, leer

CAPTURA = RAIZ/"datos/expectativas_2027-01-01.json"


def calcular(capital, ventas, *, anos=5, retorno=0.10, per=20, margen=0.10, dilucion=0):
    """Tasas en tanto por uno. La dilución es el aumento anual de acciones."""
    if type(anos) is not int or not 1 <= anos <= 50:
        raise ValueError("Horizonte inválido")
    if not all(type(x) in (float, int) and math.isfinite(x)
               for x in (capital, ventas, retorno, per, margen, dilucion)):
        raise ValueError("Cifra no válida")
    if min(capital, ventas, per, margen) <= 0 or margen > 1 or retorno <= -1 or dilucion < 0:
        raise ValueError("Escenario fuera de dominio")
    capital_final = capital * (1 + retorno)**anos * (1 + dilucion)**anos
    beneficio = capital_final / per
    objetivo = beneficio / margen
    return dict(beneficio=beneficio, ventas=objetivo, crecimiento=(objetivo/ventas)**(1/anos)-1)


def base(fila):
    if fila["informe"]+".md" not in INFORMES.values():
        raise ValueError("Informe desconocido")
    if ("ventas_fy_m" in fila) == ("ventas_trimestre_m" in fila):
        raise ValueError("Se requiere exactamente un periodo de ventas")
    if "ventas_fy_m" in fila:
        if not fila.get("fuente_fy", "").startswith("https://www.sec.gov/Archives/edgar/data/"):
            raise ValueError("Falta la fuente anual")
        return fila["ventas_fy_m"]
    return 4 * fila["ventas_trimestre_m"]


def validar(datos, proyectos):
    fecha = date.fromisoformat(datos["fecha"])
    universo = {p["ticker"] for p in proyectos if date.fromisoformat(p["registro"]) <= fecha}
    incluidas, excluidas = set(datos["empresas"]), set(datos["excluidas"])
    if incluidas & excluidas or incluidas | excluidas != universo:
        raise ValueError("Revisar cobertura por empresa")
    if not all(x.strip() for x in datos["excluidas"].values()):
        raise ValueError("Exclusión sin justificar")
    if not re.fullmatch("[0-9a-f]{40}", datos["revision"]):
        raise ValueError("Falta la revisión de las fuentes")


def pct(tasa):
    return fmt(tasa * 100) + " %"


def informe(datos, proyectos):
    validar(datos, proyectos)
    ruta = "https://github.com/Pinillos-S/NSQ100---CMPNY-METRICS/blob/" + datos["revision"] + "/informes/"
    out = [f"# Crecimiento requerido bajo distintos supuestos · {datos['fecha']}", "",
           "¿Qué ventas necesitaría cada empresa dentro de cinco años para que el precio por acción creciera un 10 % anual, sin dividendos?", "",
           "El escenario central supone un margen neto final del 10 %, un PER final de 20 veces y un número de acciones estable. Son supuestos comunes para explorar sensibilidad. El precio por sí solo no revela qué espera el mercado.", "",
           "## Escenario central", "",
           "Millones de USD salvo porcentajes. Cada empresa figura una vez, aunque tenga varios proyectos. La capitalización es orientativa y procede de la captura del monitor. La fecha es la de captura, no una garantía de cotización de cierre.", "",
           "| Empresa | Capitalización | Ventas de referencia | Beneficio neto año 5 | Ventas año 5 | Crecimiento anual compuesto |",
           "|---|---:|---:|---:|---:|---:|"]
    sensibilidad = []
    for tk, f in sorted(datos["empresas"].items()):
        v, c = base(f), f["capital_m"]
        r = calcular(c, v)
        periodo = "FY2026" if "ventas_fy_m" in f else "4 × trimestre"
        out.append(f"| [{tk}]({ruta}{f['informe']}.md) | {fmt(c)} | {fmt(v)} ({periodo}) | {fmt(r['beneficio'])} | {fmt(r['ventas'])} | {pct(r['crecimiento'])} |")
        variantes = (dict(margen=.05), {}, dict(margen=.20), dict(per=15), dict(per=25), dict(dilucion=.05))
        tasas = [pct(calcular(c, v, **variante)["crecimiento"]) for variante in variantes]
        sensibilidad.append("| " + " | ".join([tk, *tasas]) + " |")
    out += ["", "## Sensibilidad del crecimiento anual de ventas", "",
            "Cada columna cambia un único supuesto frente al escenario central. Un valor negativo significa que el margen y el múltiplo supuestos permitirían alcanzar el objetivo incluso con menores ventas.", "",
            "| Empresa | Margen 5 % | Central | Margen 20 % | PER 15 | PER 25 | Acciones +5 % anual |",
            "|---|---:|---:|---:|---:|---:|---:|", *sensibilidad,
            "", "## Cómo interpretar las cifras", "",
            "- Capitalización final = capitalización inicial × (1 + crecimiento anual del precio)⁵ × (1 + aumento anual de acciones)⁵.",
            "- Beneficio atribuible al accionista ordinario = capitalización final / PER final. Ventas requeridas = beneficio / margen neto final.",
            "- El crecimiento anual es la raíz quinta de las ventas requeridas divididas por las de referencia, menos uno. Se calcula antes de redondear.",
            "- Multiplicar por cuatro un trimestre aproxima un ritmo anual y puede distorsionar negocios estacionales. No representa ventas de doce meses observadas.",
            "- El PER exige beneficio positivo al final. Para emisores con pérdidas, alcanzar el margen supuesto requiere además un cambio de rentabilidad. El modelo no comprueba si el capital disponible, la capacidad y los costes permiten ese cambio.",
            "- El margen neto incluye el efecto de intereses e impuestos. No se descuentan otra vez las deudas ni se imputan los importes de los contratos como ventas adicionales. La sensibilidad de acciones no modela el destino de los fondos captados.",
            "", "## Empresas sin cálculo", ""]
    out += [f"- **{tk}** · {causa}" for tk, causa in sorted(datos["excluidas"].items())]
    out += ["", "## Trazabilidad", "",
            "Los enlaces de cada empresa apuntan a la versión exacta de su monitor. Los precios, acciones y datos contables pueden corresponder a fechas distintas. Las cifras no son estimaciones independientes de valor razonable."]
    for tk, f in sorted(datos["empresas"].items()):
        if "fuente_fy" in f:
            out.append(f"- [{tk} · ventas netas anuales del emisor]({f['fuente_fy']}).")
    if "WOLF" in datos["excluidas"]:
        out.append(f"- [WOLF · captura]({ruta}informe.md) y [declaración 13G de Micron](https://www.sec.gov/Archives/edgar/data/895419/000110465926140573/xslSCHEDULE_13G_X02/primary_doc.xml). La captura implica unos 53,6 millones de acciones. El 13G parte de 53.581.878 y añade 5.721.299 emitidas en diciembre. Esa suma tampoco acredita el total vigente.")
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--captura", type=Path, default=CAPTURA)
    args = parser.parse_args()
    print(informe(leer(args.captura), leer(RAIZ/"datos/relaciones_ancla.json")))
