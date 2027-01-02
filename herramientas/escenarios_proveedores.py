"""Escenarios condicionales de beneficio por acción para ocho proveedores."""
from math import isfinite
from herramientas import ocho_proveedores as ocho
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt

DATOS = RAIZ / "datos/escenarios_proveedores_2027-01-02.json"
SALIDA = RAIZ / "informes/ESCENARIOS_PROVEEDORES.md"
CASOS = ("Adverso", "Central", "Favorable")


def bases(d, mercado):
    def ficha(nombre):
        x = leer(RAIZ / f"datos/{nombre}_{d['base']}.json")
        if x["corte"] != d["base"]:
            raise ValueError("Fecha de auditoría incompatible")
        return x
    e = d["empresas"]
    powell = ficha("powl_aaon")["powell"]
    tss = ficha("tssi")["trimestre_2026_09"]
    ao = ficha("aaoi")
    t = ao["trimestre"]
    return {
        "POWL": (powell["previsto_2027_aprox"]/1000, mercado["empresas"]["POWL"]["ventas_sec"]),
        "AAON": (4*e["AAON"]["basx_t3_m"], 4*e["AAON"]["aaon_t3_m"]),
        "TSSI": (4*tss["ventas_segmento"]/1000, 4*(tss["ventas_grupo"]-tss["ventas_segmento"])/1000),
        "AAOI": (ao["acuerdo_noviembre"]["minimo_800g_2027"]/1000, 4*(t["ventas"]-t["centros"])/1000),
        "TGEN": (4*e["TGEN"]["ventas_t3_m"], 0),
        "EOSE": (e["EOSE"]["cartera_m"], 0),
        "NVTS": (4*e["NVTS"]["guia_t4_m"], 0),
        "SUPX": (ficha("apex_ai")["pedidos"]["umbral_exclusivo_usd"]/1e6, 0),
    }


def valorar(x, base, caso, tasa):
    a, b, g, margen, per, emision = caso
    valores = (a, b, g, margen, emision, tasa, *base, x["precio"], x["acciones"])
    if (not all(isfinite(v) for v in valores) or min(a, b, emision, tasa, *base) < 0
            or min(x["precio"], x["acciones"]) <= 0 or g <= -100 or margen > 100
            or (base[1] == 0 and b != 0)):
        raise ValueError("Supuestos inválidos")
    if (margen <= 0 and per is not None) or (margen > 0 and
            (per is None or not isfinite(per) or per <= 0)):
        raise ValueError("PER incompatible con el margen")
    inicio = a*base[0] + b*base[1]
    if inicio <= 0:
        raise ValueError("Ventas no positivas")
    ventas = inicio*(1+g/100)**4
    beneficio = ventas*margen/100
    acciones = x["acciones"]/1e6*(1+emision/100)
    r = dict(inicio=inicio, ventas=ventas, beneficio=beneficio, acciones=acciones,
             futuro=None, valor=None, anual=None, diferencia=None)
    if per is not None:
        futuro = beneficio*per/acciones
        valor = futuro/(1+tasa/100)**5
        r.update(futuro=futuro, valor=valor, diferencia=100*(valor/x["precio"]-1),
                 anual=100*((futuro/x["precio"])**.2-1))
    return r


def calcular(d, mercado):
    if (set(d["empresas"]) != set(ocho.ORDEN) or d["base"] != mercado["corte"]
            or mercado["precio_fecha"] != "2026-12-31"):
        raise ValueError("Revisar cobertura y periodo")
    base = bases(d, mercado)
    resultados = {}
    for tk in ocho.ORDEN:
        casos = d["empresas"][tk]["casos"]
        if len(casos) != 3:
            raise ValueError("Se necesitan tres escenarios")
        if casos[1][3] <= 0:
            raise ValueError("Se necesita un margen central positivo para la sensibilidad por PER")
        resultados[tk] = [valorar(mercado["empresas"][tk], base[tk], c, d["descuento_pct"]) for c in casos]
    return resultados


def num(x, unidad=""):
    return "s/v" if x is None else fmt(x)+unidad


def informe(d, mercado):
    resultados = calcular(d, mercado)
    base = bases(d, mercado)
    tasa = d["descuento_pct"]
    resumen, detalles, sensibilidad = [], [], []
    for tk, filas in resultados.items():
        e, x = d["empresas"][tk], mercado["empresas"][tk]
        central = filas[1]
        valores = " | ".join(num(f["valor"]) for f in filas)
        resumen.append(f"| {tk} | {fmt(x['precio'])} | {valores} | {num(central['diferencia'], ' %')} | "
                       f"{num(central['futuro'])} | {num(central['anual'], ' %')} |")
        caso = e["casos"][1]
        sin = valorar(x, base[tk], caso[:5]+[0], tasa)
        umbral = 100*x["precio"]*(1+tasa/100)**5*central["acciones"]/(central["ventas"]*caso[4])
        sensibilidad.append(f"| {tk} | {fmt(caso[3])} % | {fmt(umbral)} % | {fmt(caso[5])} % | "
                            f"{fmt(sin['valor'])} | {fmt(central['valor'])} |")
        audit = "POWL_AAON" if tk in ("POWL", "AAON") else tk
        enlace = f"[Auditoría](AUDITORIA_{audit}.md)"
        if "fuente" in e:
            enlace += f" · [Base adicional]({e['fuente']})"
        descripcion = f"A = {fmt(base[tk][0])} M. {e['base_a']}."
        if e["base_b"]:
            descripcion += f" B = {fmt(base[tk][1])} M. {e['base_b']}."
        detalles.extend([f"### {tk}", "", enlace, "", descripcion, "",
                         "| Caso | A × | B × | Ventas 2027 | Crec. anual posterior | Ventas 2031 | Margen neto | PER | Acciones extra | Beneficio 2031 |",
                         "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for nombre, c, f in zip(CASOS, e["casos"], filas):
            a, b, g, margen, per, emision = c
            detalles.append(f"| {nombre} | {fmt(a)} | {fmt(b) if e['base_b'] else '—'} | {fmt(f['inicio'])} | "
                            f"{g} % | {fmt(f['ventas'])} | {margen} % | {per or '—'} | {emision} % | {fmt(f['beneficio'])} |")
        detalles.extend(["", e["lectura"], ""])
    tss = resultados["TSSI"][1]
    per_min = mercado["empresas"]["TSSI"]["precio"]*(1+tasa/100)**5*tss["acciones"]/tss["beneficio"]
    tss15 = tss["valor"]*15/d["empresas"]["TSSI"]["casos"][1][4]
    tabla, riesgo, fichas = ("\n".join(x) for x in (resumen, sensibilidad, detalles))
    return f"""# Ocho proveedores · valoración por escenarios · {d['corte']}

**Cómo leer la tabla.** El valor descontado es el precio de entrada compatible con exigir un {tasa} % anual durante cinco años bajo cada conjunto de supuestos. La diferencia central compara ese valor con el cierre del 31 de diciembre de 2026. La última columna mide la variación anual compuesta del precio hasta 2031 desde ese cierre, sin dividendos. Importes por acción en USD.

| Empresa | Cierre | Adverso descontado | Central descontado | Favorable descontado | Diferencia central | Precio central 2031 | Variación anual central |
|---|---:|---:|---:|---:|---:|---:|---:|
{tabla}

**s/v** indica que el negocio seguiría en pérdidas y el PER carece de interpretación. El accionista podría perder todo el capital. Los extremos ilustran hipótesis y no delimitan la pérdida máxima ni forman un intervalo de confianza.

## Cuánto depende el resultado del margen y de la financiación

El margen mínimo iguala el valor descontado central al cierre, manteniendo ventas, acciones y PER finales. Las dos últimas columnas aíslan el efecto aritmético de las nuevas acciones sin modificar la producción. Sin financiación adicional algunas empresas podrían no alcanzar esas ventas.

| Empresa | Margen central | Margen mínimo | Aumento acumulado de acciones | Valor sin emisión | Con emisión |
|---|---:|---:|---:|---:|---:|
{riesgo}

**Prueba de sensibilidad de TSS.** Con las ventas, el margen y las acciones centrales, el PER final necesario para alcanzar el rendimiento exigido sería {fmt(per_min)}. Un PER de 15 reduciría el valor descontado a {fmt(tss15)} USD. El riesgo de concentración hace que la elección del múltiplo sea decisiva.

## Método y límites

- Se mantienen los [precios, recuentos SEC y periodos del estudio inverso](OCHO_PROVEEDORES.md). El tramo 2027 aproxima el primer año de negocio. Powell cierra en septiembre y SuperX en junio. El descuento se aplica al precio al final de 2031.
- Las ventas del primer año son A × factor A + B × factor B, en millones de USD. Luego crecen durante cuatro años. Anualizar un trimestre solo fija una escala y puede exagerar un pico de demanda.
- El beneficio de 2031 se calcula con el margen neto atribuible a los accionistas ordinarios. Multiplicarlo por el PER y dividirlo entre las acciones finales da el precio terminal. Se descuenta cinco años. La caja y la deuda no se suman por separado a un múltiplo de beneficio neto.
- Los factores, tasas, márgenes y emisiones son hipótesis del análisis. Los PER 15, 20 y 25 mantienen la escala de la comparativa anterior. Un PER común y una misma rentabilidad exigida facilitan la comparación, pero no compensan por igual el riesgo de empresas maduras y deficitarias.
- No se asignan probabilidades ni se asume que los contratos sean cobros. La nueva emisión es acumulada, incluye posibles conversiones y evita contar dos veces instrumentos potenciales. No se modelan las fechas de financiación ni la solvencia intermedia.

## Hipótesis por empresa

{fichas}
[Supuestos editables](../datos/escenarios_proveedores_2027-01-02.json) · [Base financiera](../datos/ocho_proveedores_2027-01-01.json) · Reproducir con `python -m herramientas.escenarios_proveedores`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS), leer(ocho.DATOS)), end="")
