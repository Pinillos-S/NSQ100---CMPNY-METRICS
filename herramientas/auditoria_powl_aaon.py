"""Compara dos proveedores con periodos homogéneos y sin duplicar operaciones."""
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt

DATOS = RAIZ / "datos/powl_aaon_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_POWL_AAON.md"


def conciliar(d):
    p, a = d["powell"], d["aaon"]
    if d["unidad"] != "miles de USD" or any(v is not None for v in p["pedido_individual"].values()):
        raise ValueError("Revisar unidad o atribución del pedido en un nuevo corte")
    meses = {k: v - p["oct_dic_2025"][k] for k, v in p["ejercicio"].items()}
    n, t, c = a["nueve_meses"], a["t3_basx"], a["credito"]
    if a["semestre_original"] + a["correccion"] + a["ventas_t3"] != n["ventas"]:
        raise ValueError("Revisar las ventas corregidas sin duplicar el ajuste")
    for sufijo in ("", "_2025"):
        if sum(a["marca_basx"+sufijo].values()) != a["total_basx"+sufijo]:
            raise ValueError("Las ventas por segmento no concilian con la marca")
    if c["limite"] - c["dispuesto"] - c["cartas"] != c["disponible"]:
        raise ValueError("Revisar disponibilidad de la línea")
    return dict(meses=meses, sin_contratos=meses["flujo"]-meses["contratos"],
                peso=100*a["total_basx"]/n["ventas"],
                aporte=100*(a["total_basx"]-a["total_basx_2025"])/(n["ventas"]-a["ventas_2025"]),
                margen=100*t["bruto"]/t["ventas"],
                sensibilidad=100*(t["bruto"]-t["memphis_en_oklahoma_aprox"])/t["ventas"],
                incremento_coil=a["marca_basx"]["coil"]-a["marca_basx_2025"]["coil"])


def m(x):
    return fmt(x/1000)


def fila(nombre, x):
    return (f"| {nombre} | {m(x['ventas'])} | {fmt(100*x['bruto']/x['ventas'])} % | "
            f"{fmt(100*x['operativo']/x['ventas'])} % | {m(x['flujo'])} | "
            f"{m(x['inmovilizado'])} | {m(x['flujo']-x['inmovilizado'])} |")


def informe(d):
    r = conciliar(d)
    p, a = d["powell"], d["aaon"]
    t, c, b = a["t3_basx"], a["credito"], a["marca_basx"]
    fuentes = "\n".join(f"- [{k}]({url})" for k, url in d["fuentes"].items())
    return f"""# Powell Industries y AAON · {d['corte']}

**Powell generó más efectivo después de comprar inmovilizado. AAON permite medir mejor el peso de la refrigeración a través de la marca BASX.** En Powell, la facturación de contratos explica buena parte del flujo. En AAON, el reparto de costes de Memphis afecta a la interpretación del margen. La comparación evalúa operaciones y no estima un precio objetivo.

## Enero a septiembre de 2026

Millones de USD salvo porcentajes. Al ejercicio de Powell cerrado en septiembre se resta octubre a diciembre de 2025. En AAON se usan los nueve meses ya corregidos. La última columna resta las compras de inmovilizado al flujo operativo, sin descontar adquisiciones, intangibles ni financiación.

| Empresa | Ventas | Margen bruto | Margen operativo | Flujo operativo | Inmovilizado | Flujo tras inversión física |
|---|---:|---:|---:|---:|---:|---:|
{fila('Powell', r['meses'])}
{fila('AAON', a['nueve_meses'])}

## Powell · qué cubren los pedidos

El 10-K recoge más de {m(p['adjudicaciones_centros_superiores_a'])} M en adjudicaciones anuales para centros de datos. Incluye una superior a 400 M y otras tres por encima de 75 M cada una. El pedido de unos {m(p['pedido_aprox'])} M del cuarto trimestre se mantiene dentro del conjunto. Los 250 M de gas natural licuado pertenecen a otro mercado.

La cartera global al cierre era de unos {m(p['cartera_aprox'])} M. Powell esperaba reconocer unos {m(p['previsto_2027_aprox'])} M en el ejercicio fiscal 2027. El grupo comercial e industrial representaba el 35 % de la cartera según la dirección e incluye otros usos. La cifra anual adjudicada, la cartera pendiente y la facturación cubren etapas distintas y pueden solaparse.

**Resultado de la búsqueda del pedido de 85 M.** El comunicado, el 10-K, la conferencia y la búsqueda por importe y proveedor corroboran el mercado y el trimestre. No encontré identificación pública inequívoca del cliente o emplazamiento, ni anticipo, entrega o margen específicos. No asigno una contraparte por coincidencia de tamaño. Ningún cliente superó el 10 % de las ventas anuales, lo que no implica igual diversificación de pedidos futuros.

**Calidad del flujo.** Powell factura una parte importante al inicio de sus contratos. De enero a septiembre, la variación neta de activos y pasivos contractuales aportó {m(r['meses']['contratos'])} M al flujo operativo consolidado. Si se excluye solo esa partida, quedan {m(r['sin_contratos'])} M antes de inversión. Esta sensibilidad conserva el resto del circulante y no estima el flujo recurrente ni el anticipo del pedido individual.

## AAON · marca, segmento y fábrica

Las ventas de la marca BASX sumaron {m(a['total_basx'])} M, el {fmt(r['peso'])} % de las ventas y el {fmt(r['aporte'])} % del crecimiento interanual. La marca incluye también salas limpias. Su cartera alcanzó {m(a['cartera_basx'])} M de {m(a['cartera'])} M totales. No se convierte toda la marca en ingresos de IA.

| Segmento que registra las ventas externas de marca BASX | M USD |
|---|---:|
| AAON Oklahoma | {m(b['oklahoma'])} |
| AAON Coil Products | {m(b['coil'])} |
| BASX | {m(b['basx'])} |

En Coil Products, la marca BASX creció {m(r['incremento_coil'])} M. El segmento completo aumentó 223,83 M, incluyendo otras ventas. Los movimientos internos de fábrica se eliminan al consolidar.

**Memphis.** En la conferencia de noviembre, la dirección situó la utilización cerca de un tercio. El segmento BASX recoge las ventas y el beneficio bruto de pedidos fabricados allí, mientras Oklahoma soporta los costes generales de la planta. En el tercer trimestre, el margen bruto publicado del segmento BASX fue {fmt(r['margen'])} %. Si se le reasignan íntegramente los aproximadamente {m(t['memphis_en_oklahoma_aprox'])} M de Memphis registrados en Oklahoma, resulta {fmt(r['sensibilidad'])} %. Es una sensibilidad de reparto, no un margen publicado de la marca. El resultado del grupo permanece igual.

**Corrección contable.** Los errores de asignación de costes a proyectos BASX y de suscripciones de software motivaron la reformulación semestral. Las ventas subieron {m(a['correccion'])} M hasta {m(a['semestre_original']+a['correccion'])} M. El 10-Q ya incluye el ajuste y declara controles de divulgación ineficaces a septiembre por una debilidad material.

**Liquidez.** Al 30 de septiembre AAON tenía {a['caja']} mil USD de caja y equivalentes. De la línea de {m(c['limite'])} M había dispuesto {m(c['dispuesto'])} M y comprometido {m(c['cartas'])} M en cartas de crédito. Quedaban {m(c['disponible'])} M de crédito disponible. El 7 de diciembre anunció que completó el programa anterior de 100 M y autorizó recompras por hasta {m(a['recompra_autorizada'])} M sin obligación de ejecución. No se deduce ese máximo del efectivo.

## Qué podría cambiar la lectura

- Powell perdería parte de su ventaja de caja si se revierten los anticipos sin nuevos cobros. El próximo trimestre fiscal aún no estaba publicado al corte.
- En AAON, una mayor utilización de Memphis debería evaluarse junto con el margen consolidado y el gasto de capital. La autorización de recompra por sí sola no determina la deuda posterior.

## Fuentes

{fuentes}

[Catálogo de proveedores](PROVEEDORES_EMERGENTES.md) · Reproducir con `python -m herramientas.auditoria_powl_aaon`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
