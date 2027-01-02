"""Umbrales inversos y combinaciones de ejecución con PER de salida fijo."""
from itertools import combinations

from herramientas import escenarios_proveedores as ep
from herramientas import cruce_proveedores as cruce
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

SALIDA = RAIZ / "informes/SENSIBILIDAD_PROVEEDORES.md"
GRUPOS = {"V": (0, 1), "G": (2,), "M": (3,), "D": (5,)}
MULTIPLOS = (15, 20, 25)


def minimos(valores, precio):
    validos = [k for k, v in valores.items() if v >= precio]
    return [k for k in validos if not any(set(j) < set(k) for j in validos)]


def analizar(x, base, casos, tasa):
    central, favorable = casos[1:]
    if central[4] != 20:
        raise ValueError("Revisar el PER de referencia")
    c = ep.valorar(x, base, central, tasa)
    ratio = x["precio"] / c["valor"]
    umbrales = dict(per=central[4]*ratio, margen=central[3]*ratio,
                    ventas=c["inicio"]*ratio,
                    crecimiento=100*((1+central[2]/100)*ratio**0.25-1))
    tablas = {}
    for per in MULTIPLOS:
        valores = {}
        for n in range(len(GRUPOS)+1):
            for grupo in combinations(GRUPOS, n):
                caso = list(central)
                caso[4] = per
                for letra in grupo:
                    for i in GRUPOS[letra]:
                        caso[i] = favorable[i]
                valores["".join(grupo)] = ep.valorar(x, base, caso, tasa)["valor"]
        tablas[per] = valores
    return umbrales, tablas


def informe(d, mercado, fichas):
    originales = ep.calcular(d, mercado)
    bases = ep.bases(d, mercado)
    tasa = d["descuento_pct"]
    precios, umbrales, grupos, detalles = [], [], [], []
    for t, filas in originales.items():
        x = mercado["empresas"][t]
        p = x["precio"]
        casos = d["empresas"][t]["casos"]
        u, tablas = analizar(x, bases[t], casos, tasa)
        valores = " | ".join(fmt(tablas[k][""]) for k in MULTIPLOS)
        precios.append(f"| {t} | {fmt(p)} | {valores} | {fmt(u['per'])} |")
        umbrales.append(f"| {t} | {fmt(filas[1]['inicio'])} → {fmt(u['ventas'])} | "
                        f"{fmt(casos[1][2])} → {fmt(u['crecimiento'])} | "
                        f"{fmt(casos[1][3])} → {fmt(u['margen'])} |")
        rutas = []
        for k in MULTIPLOS:
            opciones = minimos(tablas[k], p)
            rutas.append(" o ".join(a or "Central" for a in opciones) or "Ninguna")
        grupos.append(f"| {t} | " + " | ".join(rutas) + " |")
        doc = "POWL_AAON" if t in ("POWL", "AAON") else t
        detalles.append(f"| [{t}](AUDITORIA_{doc}.md) | {fichas[t]['hito']} |")
    return "\n".join([
        "# Qué tendría que cambiar para justificar el cierre del 31/12/2026", "",
        f"Análisis del 02/01/2027 · Rentabilidad exigida del {fmt(tasa)} % anual durante cinco años, sin dividendos. "
        "Cada prueba conserva la fecha y las acciones de partida de los [24 escenarios](ESCENARIOS_PROVEEDORES.md). "
        "Las cifras son condiciones del modelo y no predicciones.", "",
        "## Cómo interpretar las diferencias", "",
        "- **TSSI** es la única que cubre el cierre con las hipótesis centrales y PER 20. "
        "Con PER 15 necesita mejorar el crecimiento o el margen. Un cliente representó el 99 % de los ingresos del tercer trimestre de 2026. "
        "La pérdida de volumen de ese cliente podría afectar a ambas variables a la vez.",
        "- **AAOI** cubre el cierre con PER 25 sin mejorar la ejecución central. En el tercer trimestre tuvo beneficio neto "
        "y pérdida operativa. Para sostener la tesis con PER 20 interesa la rentabilidad de las entregas, además de su volumen.",
        "- **AAON y POWL** quedan por debajo incluso con PER 25 central. En AAON, el margen favorable basta con PER 20. "
        "En POWL se necesita combinar mayor crecimiento con más ventas iniciales o margen superior.",
        "- **TGEN y EOSE** cubren el cierre con el margen favorable y PER 20. En EOSE, el margen bruto del trimestre fue negativo. "
        "Conviene separar las ganancias por derivados de las mejoras de producción antes de atribuir un margen neto sostenible.",
        "- **NVTS y SUPX** necesitan combinar al menos tres y dos cambios, respectivamente, con PER 20. "
        "La homologación de un componente o el cobro de un pedido aislado aportan información sobre la ejecución, "
        "pero por sí solos no establecen el crecimiento y la rentabilidad de varios años.", "",
        "Los hechos operativos proceden de las auditorías enlazadas al final. Las combinaciones se limitan a los supuestos ensayados.", "",
        "## Cuánto depende la valoración del PER de 2031", "",
        "Valor descontado por acción en USD con el negocio y la emisión del caso central. "
        "El último dato es el PER de salida que igualaría el valor descontado al cierre.", "",
        "| Empresa | Cierre | PER 15 | PER 20 | PER 25 | PER necesario |",
        "|---|---:|---:|---:|---:|---:|", *precios, "",
        "## Qué tendría que conseguir el negocio con PER 20", "",
        "Cada flecha va del supuesto central al umbral de equilibrio. Se cambia una sola variable por columna. "
        "El crecimiento se aplica cuatro veces entre 2027 y 2031. El margen es neto sobre ventas de 2031.", "",
        "| Empresa | Ventas 2027 (M USD) | Crecimiento anual (%) | Margen neto (%) |",
        "|---|---:|---:|---:|", *umbrales, "",
        "## Qué combinaciones bastarían", "",
        "Se prueban 16 combinaciones por PER y empresa. Cada letra sustituye una hipótesis central por la favorable. "
        "**V** cambia las ventas iniciales de 2027, **G** el crecimiento posterior, **M** el margen neto final "
        "y **D** reduce la emisión acumulada de acciones. Por ejemplo, **VM** exige a la vez ventas y margen favorables.", "",
        "| Empresa | PER 15 | PER 20 | PER 25 |", "|---|---|---|---|", *grupos, "",
        "Cada alternativa alcanza el cierre sin que un subconjunto de sus cambios lo consiga. "
        "Central ya lo alcanza sin cambios. Ninguna indica que ni una combinación de las ensayadas basta. "
        "Los cálculos usan valores sin redondear. No se asignan probabilidades. Una expansión rápida puede requerir "
        "más capital, de modo que algunas combinaciones podrían ser difíciles de sostener simultáneamente.", "",
        "## Qué comprobar en los resultados", "",
        "Los hitos se toman de las auditorías del corte. Una autorización de acciones no determina las emisiones "
        "y un pedido anunciado no equivale a ventas reconocidas. El [radar](CRUCE_PROVEEDORES.md) se actualiza por separado.", "",
        "| Empresa | Evidencia para revisar los supuestos |", "|---|---|", *detalles, "",
        "Reproducción con `python -m herramientas.sensibilidad_proveedores`. "
        "[Supuestos](../datos/escenarios_proveedores_2027-01-02.json) · [Precios y acciones](../datos/ocho_proveedores_2027-01-01.json).", ""])


if __name__ == "__main__":
    SALIDA.write_text(informe(leer(ep.DATOS), leer(ep.ocho.DATOS), leer(cruce.DATOS)["empresas"]), encoding="utf-8")
