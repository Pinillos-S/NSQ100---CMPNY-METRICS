"""Reproduce el corte documental de Horizon y River Bend, sin descargar precios."""
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/materialidad_proveedores_2027-01-01.json"
SALIDA = RAIZ / "informes/MATERIALIDAD_PROVEEDORES.md"


def anual(x):
    return x["fy26"] + x["nueve_meses_fy27"] - x["nueve_meses_fy26"]


def fmt(x):
    return f"{x:,.2f}".translate(str.maketrans(",.", ".,"))


def porcentaje(parte, base):
    if base <= 0:
        raise ValueError("Se necesita una base positiva")
    return fmt(100 * parte / base) + " %"


def fuentes(ficha):
    return " · ".join(f"[{k}]({url})" for k, url in ficha["fuentes"].items())


def informe(datos):
    d, j = datos["DELL"], datos["J"]
    if j["honorarios"] is not None:
        raise ValueError("Revisar el alcance y periodo de los honorarios antes de cambiar el modelo")
    compra = d["compra_original"]
    ventas, beneficio = anual(d["ventas"]), anual(d["beneficio"])
    netas, resultado = j["ventas_netas_ajustadas"], j["beneficio_continuado_atribuible"]
    out = [f"# Materialidad de proveedores · {datos['corte']}", "",
           f"Importes en {datos['unidad']}. Los porcentajes miden escala. No representan rentabilidad bursátil ni ingresos adicionales pendientes.", "",
           "## Dell · Horizon 1–4", "",
           f"La compra inicial de IREN por unos **{fmt(compra)}** equivale al **{porcentaje(compra, ventas)}** de las ventas de Dell en los doce meses hasta el 30/10/2026. El contrato prevé cuatro envíos y pago dentro de los 30 días de cada envío. No se presupone que los tramos valgan lo mismo.", "",
           "| Magnitud de referencia | Base | Compra original / base |",
           "|---|---:|---:|"]
    for nombre, base in [("Ventas de doce meses", ventas), ("Cartera de IA al 30/10/2026", d["cartera_ia"]),
                         ("Capitalización al " + d["fecha_cap"], d["capitalizacion"])]:
        out.append(f"| {nombre} | {fmt(base)} | {porcentaje(compra, base)} |")
    out += ["", "La cartera incluye pedidos pendientes de IA. La compra original puede estar parcialmente entregada, facturada o ya incluida en estas cifras. No se conoce el saldo pendiente de Horizon. El paquete incluye equipos y servicios auxiliares. No sumar otra vez los chips de NVIDIA.", "",
            f"El beneficio neto de Dell en doce meses fue de {fmt(beneficio)}. Para que el pedido completo aportara el 1 % de esa referencia, necesitaría un margen neto de **{porcentaje(beneficio * .01, compra)}**. El margen real del contrato queda por verificar.", "",
            "| Margen neto supuesto sobre la compra completa | Beneficio hipotético | Frente al beneficio anual |",
            "|---:|---:|---:|"]
    for margen in (.01, .03, .05):
        efecto = compra * margen
        out.append(f"| {fmt(100*margen)} % | {fmt(efecto)} | {porcentaje(efecto, beneficio)} |")
    out += ["", "Son sensibilidades sobre el contrato completo, sin asignación a un ejercicio. Para ventas y beneficio se suma al FY26 el acumulado de nueve meses del FY27 y se resta el de nueve meses del FY26.", "",
            fuentes(d), "", "## Jacobs · River Bend", "",
            "Jacobs acredita su encargo de ingeniería, compras y gestión de construcción. Los 7.000 millones del arrendamiento de Hut 8 corresponden a otra operación. Las fuentes revisadas no desglosan los honorarios de Jacobs. La exposición queda sin cuantificar.", "",
            "La referencia de ventas netas ajustadas excluye ciertos costes de terceros refacturados. Para estudiar servicios propios es más informativa que la facturación bruta. Es una medida ajustada de Jacobs.", "",
            "| Referencia de Jacobs | Base | Importe equivalente al 1 % |",
            "|---|---:|---:|"]
    for nombre, base in [("Ventas brutas FY26", j["ventas"]), ("Ventas netas ajustadas FY26", netas),
                         ("Beneficio atribuible de operaciones continuadas FY26", resultado),
                         ("Cartera al 02/10/2026", j["cartera"]),
                         ("Capitalización al " + j["fecha_cap"], j["capitalizacion"])]:
        out.append(f"| {nombre} | {fmt(base)} | {fmt(base*.01)} |")
    out += ["", f"Para aportar un 1 % al beneficio de referencia, el proyecto tendría que generar **{fmt(resultado*.01)}** de beneficio atribuible en un año. Con un margen neto hipotético del 5 % sobre servicios propios, eso exigiría {fmt(resultado*.01/.05)} de ingresos netos en ese año. El 1 % es una referencia de escala elegida para comparar, sin valor predictivo.", "",
            "El FY26 de Jacobs terminó el 02/10/2026. Cada fila usa su propia magnitud. La cartera se compara con pedidos pendientes y el beneficio con beneficios. Un 1 % de capitalización no implica un cambio esperado del precio.", "",
            fuentes(j), "", "## Próxima comprobación", "",
            "- **Dell.** Conciliar los envíos del pedido inicial con cobros y reconocimiento de ventas. Mantener separados los pedidos posteriores y la aceptación del cliente final.",
            "- **Jacobs.** Buscar el importe contratado, el calendario y la parte refacturada a terceros antes de estimar el efecto anual. No asignar a River Bend toda la cartera de centros de datos.",
            "", "Las capitalizaciones son capturas de terceros en fechas distintas. Los enlaces de mercado se actualizan. La [captura fija](../datos/materialidad_proveedores_2027-01-01.json) conserva las cifras usadas. No se asignan puntuaciones ni se alteran proyecciones.", ""]
    return "\n".join(out)


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
