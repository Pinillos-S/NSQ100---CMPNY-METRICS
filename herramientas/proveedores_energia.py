"""Escala económica de proveedores. Los escenarios no cambian el registro."""
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt, porcentaje

DATOS = RAIZ / "datos/proveedores_energia_2027-01-01.json"
SALIDA = RAIZ / "informes/PROVEEDORES_ENERGIA.md"


def doce_meses(serie):
    anual, actual, previo = serie
    return anual + actual - previo


def escala_azad(ficha, proyectos):
    proyecto, = [p for p in proyectos if p["proyecto"] == ficha["proyecto"]]
    importe, ref = proyecto["datos"]["fase_crore"]
    return (importe * 10, doce_meses(ficha["ventas"]), doce_meses(ficha["beneficio"]),
            proyecto["fuentes"][ref][2])


def informe(datos, cadenas, proyectos):
    out = [f"# Energía e infraestructura de IA · {datos['corte']}", "",
           "**La primera comprobación pendiente es AZAD.** Existe una fase de suministro cuantificada con GE Vernova. Falta conciliar cuánto se ha entregado, cuánto queda y qué margen genera. Los documentos revisados no identifican una orden de AZAD para Kilby.", "",
           "## River Bend y Kilby", "",
           "Millones de USD. Ventas y beneficio consolidado de enero a septiembre de 2026, atribuible a la matriz cuando se desglosa. Los dos umbrales indican cuánto tendría que aportar un proyecto durante esos mismos nueve meses para equivaler al 1 % de cada magnitud. Se ha elegido el 1 % como referencia de escala. No es un pronóstico.", "",
           "| Emisor | Ventas | Beneficio | 1 % de ventas | 1 % de beneficio | Capitalización | Fecha |",
           "|---|---:|---:|---:|---:|---:|---|"]
    notas = []
    for tk, x in datos["eeuu"].items():
        proyecto = cadenas[x["proyecto"]]
        if tk not in proyecto["proveedores"]:
            raise ValueError(f"{tk} sin relación documentada en el proyecto")
        v, b = x["ventas"], x["beneficio"]
        cap = f"https://stockanalysis.com/stocks/{tk.lower()}/market-cap/"
        out.append(f"| [{tk}]({x['fuente']}) | {fmt(v)} | {fmt(b)} | {fmt(v/100)} | {fmt(b/100)} | [{fmt(x['capitalizacion'])}]({cap}) | {x['fecha_cap']} |")
        cartera = (f"Cartera de grupo de {fmt(x['cartera'])} M USD al cierre de septiembre."
                   if x["cartera"] is not None else "Sin cifra de cartera comparable en esta captura.")
        notas.append(f"- **{tk}** · [{x['proyecto']}]({proyecto['fuente']}) · {x['contraste']} {cartera}")
    out += ["", "Los importes individuales del proyecto quedan abiertos para las cuatro empresas. La potencia instalada no determina ingresos ni beneficios. Los enlaces de los símbolos llevan a los estados financieros. Los de capitalización son páginas dinámicas y las capturas pueden ser intradía.", "", *notas, "",
            " · ".join(f"[{k}]({url})" for k, url in datos["adicionales"].items()), ""]
    a = datos["AZAD"]
    fase, v, b, fuente = escala_azad(a, proyectos)
    referencia = a["referencia_cartera_crore"] * 10
    out += ["## AZAD · Suministro global a GE Vernova", "",
            f"La [fase anunciada en enero de 2025]({fuente}) ronda los **{fmt(fase)} millones de INR**. Cada crore equivale a diez millones de rupias. Los [resultados consolidados]({a['fuente']}) arrojan {fmt(v)} millones de ventas y {fmt(b)} de beneficio en los doce meses hasta el 30/09/2026. Se suma al ejercicio terminado en marzo el semestre actual y se resta el semestre comparable anterior.", "",
            f"El importe original equivale al **{porcentaje(fase,v)}** de esas ventas y al {porcentaje(fase,a['capitalizacion'])} de la [capitalización](https://stockanalysis.com/quote/nse/AZAD/market-cap/) de {fmt(a['capitalizacion'])} millones de INR del {a['fecha_cap']}. Son comparaciones de tamaño entre una fase plurianual y dos bases distintas. No se conoce el saldo pendiente.", "",
            f"En [noviembre de 2026]({a['cartera_fuente']}) la dirección situó la cartera móvil en torno a {fmt(referencia)} millones de INR o algo por encima. La fase original equivale al {porcentaje(fase,referencia)} de esa referencia redondeada. No se puede deducir qué parte seguía en cartera ni sumar el pedido a esa cifra.", "",
            "### Sensibilidad de un año", "",
            "Cada fila supone que durante un año se reconocen ventas equivalentes a una fracción del importe inicial. Se aplica un margen neto ilustrativo del 10 %. Los escenarios son alternativos y no presuponen que quede ese volumen por entregar. Importes en millones de INR.", "",
            "| Fracción | Ventas | Frente a ventas de doce meses | Beneficio supuesto | Frente al beneficio de doce meses |",
            "|---:|---:|---:|---:|---:|"]
    for pct in (5, 10, 20):
        ventas = fase*pct/100
        out.append(f"| {pct} % | {fmt(ventas)} | {porcentaje(ventas,v)} | {fmt(ventas/10)} | {porcentaje(ventas/10,b)} |")
    out += ["", "Antes de actualizar el modelo, buscar órdenes de entrega, ventas por cliente y cobros. Para vincular el pedido a Kilby habría que identificar también el destino de las piezas. Mantener separadas las cifras en INR y USD y los periodos de nueve y doce meses.", "",
            "[Datos del corte](../datos/proveedores_energia_2027-01-01.json) · [Mapa de proveedores](CADENAS_IA.md) · [Dell y Jacobs](MATERIALIDAD_PROVEEDORES.md)", ""]
    return "\n".join(out)


def generar():
    return informe(leer(DATOS), leer(RAIZ/"datos/cadenas_ia.json"), leer(RAIZ/"datos/exposicion_economica.json"))


if __name__ == "__main__":
    print(generar(), end="")
