"""Comparación anual y valoración inversa de los ocho proveedores del corte."""
from datetime import date
from math import isfinite

from herramientas.expectativas import calcular
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/ocho_proveedores_2027-01-01.json"
CATALOGO = RAIZ / "datos/proveedores_emergentes.json"
SALIDA = RAIZ / "informes/OCHO_PROVEEDORES.md"
ORDEN = ("POWL", "AAON", "TSSI", "AAOI", "TGEN", "EOSE", "NVTS", "SUPX")


def comparar(d, catalogo):
    fecha = date.fromisoformat(d["precio_fecha"])
    if (set(d["empresas"]) != set(ORDEN) or d["corte"] != catalogo["corte"]
            or fecha >= date.fromisoformat(d["corte"])):
        raise ValueError("Revisar el universo y las fechas del corte")
    filas = {}
    for tk in ORDEN:
        x, ficha = d["empresas"][tk], catalogo["empresas"][tk]
        if (x["fin"] != ("2026-06-30" if tk == "SUPX" else "2026-09-30")
                or not date.fromisoformat(x["fin"]) <= date.fromisoformat(x["fecha_acciones"]) <= fecha
                or ficha["fecha_cap"] != d["precio_fecha"]
                or not x["sec"].startswith("https://www.sec.gov/Archives/edgar/data/"+ficha["cik"]+"/")):
            raise ValueError(f"{tk}: revisar fechas o emisor")
        if (not all(isfinite(x[k]) for k in ("precio", "ventas", "operativo", "flujo", "libre"))
                or type(x["acciones"]) is not int or min(x["acciones"], x["precio"], x["ventas"]) <= 0):
            raise ValueError(f"{tk}: base financiera inválida")
        cap = x["precio"] * x["acciones"] / 1e6
        v = x["ventas"]
        filas[tk] = dict(cap=cap, original=ficha["capital_m"], central=calcular(cap, v),
                         catalogo=calcular(ficha["capital_m"], v),
                         exigente=calcular(cap, v, margen=.05, per=15, dilucion=.05),
                         favorable=calcular(cap, v, margen=.15, per=25),
                         dilucion=calcular(cap, v, dilucion=.05),
                         margen_plano=calcular(cap, v)["beneficio"]/v)
    return filas


def pct(tasa):
    return fmt(tasa*100) + " %"


def informe(d, catalogo):
    filas = comparar(d, catalogo)
    base, escenarios, fuentes = [], [], []
    for tk, r in filas.items():
        x = d["empresas"][tk]
        audit = "POWL_AAON" if tk in ("POWL", "AAON") else tk
        v = x["ventas"]
        base.append(f"| [{tk}](AUDITORIA_{audit}.md) | {fmt(v)} | {pct(x['operativo']/v)} | "
                    f"{fmt(x['flujo'])} | {fmt(x['libre'])} | {fmt(r['cap']/v)}× |")
        tasas = " | ".join(pct(r[k]["crecimiento"]) for k in
                           ("favorable", "central", "dilucion", "exigente"))
        escenarios.append(f"| {tk} | {fmt(r['central']['ventas'])} | {tasas} | {pct(r['margen_plano'])} |")
        url = f"https://stockanalysis.com/stocks/{tk.lower()}/"
        acciones = f"{x['acciones']:,}".replace(",", ".")
        fuentes.append(f"| [{tk}]({url}financials/) | [{fmt(x['precio'])}]({url}statistics/) | "
                       f"[{acciones}]({x['sec']})"
                       + f" | {x['fecha_acciones']} | {fmt(r['original'])} | {fmt(r['cap'])} | "
                       f"{pct(r['catalogo']['crecimiento'])} |")
    p = d["empresas"]["POWL"]
    margen = p["neto_sec"]/p["ventas_sec"]
    alternativo = calcular(filas["POWL"]["cap"], p["ventas_sec"], margen=margen)
    tss = calcular(filas["TSSI"]["cap"], d["empresas"]["TSSI"]["ventas"], margen=.05)
    tabla, sensibilidad, referencias = ("\n".join(x) for x in (base, escenarios, fuentes))
    return f"""# Ocho proveedores de infraestructura de IA · {d['corte']}

**Powell destaca por generación de caja. AAOI concentra el mayor salto contractual de un año. Navitas exige el crecimiento más alto en los tres escenarios.** La prioridad de investigación depende de si se busca rentabilidad actual, ejecución de contratos o exposición a una tecnología emergente.

## Resultados comparables

Millones de USD. Doce meses hasta septiembre de 2026, salvo SuperX, cuyo último ejercicio publicado termina en junio. Se usan cifras anuales de Stock Analysis redondeadas, sin multiplicar un trimestre por cuatro. Cada símbolo enlaza a su auditoría. El flujo libre sigue la definición del proveedor de datos y puede incluir anticipos de equipos. No se descuentan compras de empresas ni pagos futuros.

| Empresa | Ventas | Margen operativo | Flujo operativo | Flujo libre | Capitalización / ventas |
|---|---:|---:|---:|---:|---:|
{tabla}

Powell es la única con flujo libre positivo en esta ventana. Los anticipos de clientes favorecieron el flujo y pueden revertirse. AAON tuvo flujo positivo tras inversión física de enero a septiembre, pero negativo en los doce meses. La diferencia de periodo importa. TSS combina beneficio operativo con concentración del 99 % en un cliente durante los nueve meses a septiembre.

## Qué ventas permitirían una subida anual del 10 % por acción

La prueba sigue el [modelo de expectativas](EXPECTATIVAS.md) del proyecto. Horizonte de cinco años desde el precio de referencia, sin dividendos. Cada porcentaje de crecimiento se calcula desde las ventas anuales publicadas. El desfase entre cierre contable y cotización se conserva. Los márgenes son netos al final del horizonte y el PER es el precio dividido por el beneficio por acción.

- **Favorable** · margen del 15 %, PER 25 y acciones estables.
- **Central** · margen del 10 %, PER 20 y acciones estables.
- **Central con emisión** · mismos supuestos y un 5 % más de acciones cada año, un 27,63 % acumulado.
- **Exigente** · margen del 5 %, PER 15 y aumento de acciones del 5 % anual.

| Empresa | Ventas año 5 central | Crecimiento anual favorable | Central | Central con emisión | Exigente | Margen neto necesario sin crecer, PER 20 |
|---|---:|---:|---:|---:|---:|---:|
{sensibilidad}

Ventas requeridas = capitalización × (1,10 × factor anual de acciones)⁵ / (PER × margen neto). La última columna mantiene las ventas y las acciones constantes. Un margen superior al 100 % evidencia que mantener las ventas no es una vía operativa realista. Una tasa negativa permite una caída de ventas únicamente si se alcanza la rentabilidad supuesta. Si persisten las pérdidas, este modelo de PER deja de ser aplicable.

**Comprobación de Powell.** Con su margen neto fiscal observado del {pct(margen)}, en vez del 10 % común, y PER 20, bastaría un crecimiento anual del {pct(alternativo['crecimiento'])}. Mantener ese margen es una hipótesis. No se extrapolan revalorizaciones de derivados ni otros resultados extraordinarios de las empresas con pérdidas operativas.

**Comprobación de TSS.** Si el margen neto final fuese del 5 % en lugar del 10 %, con el mismo PER 20 y sin ampliar capital, la tasa necesaria pasaría de {pct(filas['TSSI']['central']['crecimiento'])} a {pct(tss['crecimiento'])}. Sus ventas de intermediación tienen márgenes estrechos y no garantizan la rentabilidad supuesta.

## Qué distingue a las ocho empresas

| Empresa | Evidencia y riesgo que más pesa |
|---|---|
| Powell | Más de 900 M adjudicados en centros de datos durante el ejercicio. El pedido de 85 M ya está incluido. La caja depende en parte de cuándo se factura. |
| AAON | La marca BASX explica el 74,60 % del crecimiento de nueve meses. Memphis operaba cerca de un tercio de su capacidad según la dirección. El coste de la planta recae en otro segmento y hubo una corrección contable. |
| TSS | El bajo múltiplo de ventas incluye compras de margen reducido. La cuota fija de integración sobrevive a una cancelación por conveniencia, pero se pierde el mínimo de volumen. |
| AAOI | El mínimo de 800G en 2027 ronda los 1.500 M, frente a {fmt(d['empresas']['AAOI']['ventas'])} M de ventas anuales de todo el grupo. El plazo de entrega, las obras y la posible emisión de acciones condicionan el beneficio por acción. La junta del 29 de enero de 2027 trata autorización de capital. |
| Tecogen | El programa de hasta 150 M con Opus Bloom financiaría un vehículo. El poco crecimiento requerido en el caso central presupone pasar de pérdidas a margen neto del 10 %. |
| Eos | En el tercer trimestre, el 82,73 % de ventas fue a vinculadas. Los cobros fiscales aportan liquidez, pero el suministro para Mammoth Solar tiene prevista la entrada en servicio en 2030. |
| Navitas | El pedido de pruebas de 800 V carece de comprador identificado públicamente en el anuncio. La reserva de capacidad con X-FAB expone al grupo a costes antes de que madure la demanda. |
| SuperX | El ejercicio precede a WOODMAN y al cambio de control de Apex. La base histórica es especialmente frágil para proyectar. No se registran anticipos como ventas ni se duplican pedidos. |

## Capitalización y trazabilidad

Precio de cierre del {d['precio_fecha']} en USD por el número de acciones de la fecha SEC indicada. La capitalización calculada es una aproximación y excluye cambios posteriores al recuento. Se conserva la [captura del catálogo](PROVEEDORES_EMERGENTES.md) para medir el efecto de elegir la otra base. La última columna recalcula el crecimiento central con la capitalización original.

| Estados anuales | Precio y flujos | Acciones SEC | Fecha de acciones | Catálogo | Calculada | Central con catálogo |
|---|---:|---:|---|---:|---:|---:|
{referencias}

En AAOI se utilizaron las acciones en circulación de la convocatoria, sin sumar la ampliación propuesta. En SuperX se tomó la tabla de titularidad del 20-F sin volver a restar autocartera. Ambas bases difieren del proveedor de mercado y no prueban por sí solas una emisión nueva. Los datos de mercado enlazados son dinámicos. El [corte congelado](../datos/ocho_proveedores_2027-01-01.json) conserva los valores empleados.

Estos escenarios comparan exigencias de crecimiento. No asignan probabilidades, precios objetivo ni una prima por popularidad. Los anuncios y contratos no se suman a las ventas históricas.

Reproducir con `python -m herramientas.ocho_proveedores`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS), leer(CATALOGO)), end="")
