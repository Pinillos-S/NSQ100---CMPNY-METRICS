"""Valoración inversa y suma de partes de RIOT con flujos sin apalancamiento."""
from math import isfinite

from herramientas import liquidez, riot_infraestructura as infra
from herramientas.expectativas import CAPTURA, RAIZ, conciliar, fmt, leer, pct

DATOS = RAIZ / "datos/riot_sotp.json"


def entradas():
    p = leer(DATOS)
    cap = leer(CAPTURA)
    fila = cap["empresas"]["RIOT"]
    balance = leer(liquidez.DATOS)["RIOT"]
    if p["balance"] != balance["cierre"] or p["corte"] != cap["fecha"]:
        raise ValueError("Revisar fechas de la captura")
    _, saldo = conciliar("RIOT", fila, cap["fecha"])
    p.update(caja=balance["caja"], restringida=balance["restringida"],
             acciones=saldo["total"]/1e6, precio=fila["precio_usd"], proyectos=infra.entradas())
    return p


def anualidad(anual, meses, inicio, tasa, crecimiento=0):
    """Importe del primer año en mensualidades vencidas, desde el mes inicio+1."""
    return sum(anual/12*(1+crecimiento)**((m-1)//12)/(1+tasa)**((inicio+m)/12)
               for m in range(1, meses+1))


def alquiler(medio, anos, inicio, tasa):
    # Repartir el NOI medio preservando el total del contrato.
    primer_ano = medio * anos / sum(1.03**i for i in range(anos))
    return anualidad(primer_ano, 12*anos, inicio, tasa, .03)


def valorar(p, s):
    if any(type(x) not in (int, float) or not isfinite(x) or x < 0
           for x in [*s.values(), *(v for k, v in p.items() if k not in
                                     ("escenarios", "proyectos", "balance", "corte"))]):
        raise ValueError("Importe inválido")
    if (any(s[k] > 1 for k in ("recorte", "pendiente_rd", "pendiente_amd",
                               "retencion_mina", "retencion_ing", "descuento"))
            or p["acciones"] <= 0 or p["convertible_m"]+p["puente_dispuesto_m"] > p["principal_m"]):
        raise ValueError("Revisar saldos o supuestos")
    q, tasa = p["proyectos"], s["descuento"]
    neto = 1-s["recorte"]
    # Sin deuda nueva. El flujo ya recoge obras y reembolso de módulos.
    cors = infra.simular(q, ltc=0, margen=s["margen"], demora=s["demora"],
                          sobrecoste=s["exceso_obra"], descuento=tasa)
    noi = sum(f["noi"]/(1+tasa)**(m/12) for m, f in enumerate(cors["filas"]))
    coste = noi-cors["van"]
    rd = alquiler(s["noi_rd"], q["rockdale"]["plazo"], 18, tasa)
    amd = alquiler(q["amd_noi"], q["amd_plazo"], 5, tasa)
    mina = p["ventas_mineria_t"]-p["coste_mineria_t"]+p["creditos_energia_t"]
    ing = p["ventas_ingenieria_t"]-p["coste_ingenieria_t"]
    partes = {
        "Corsicana": noi*neto-coste,
        "Rockdale · 191 MW": rd*neto-s["coste_rd"]*s["pendiente_rd"],
        "Rockdale · AMD": amd*neto-q["amd_coste"]*s["pendiente_amd"],
        "Minería": anualidad(mina*4*s["retencion_mina"], 24, 0, tasa),
        "Ingeniería": anualidad(ing*4*s["retencion_ing"], 60, 0, tasa),
        "Estructura corporativa": -anualidad(p["gastos_generales_9m"]*12/9, 258, 0, tasa),
        "Caja no restringida": p["caja"],
        "Bitcoin en balance": p["bitcoin_m"]*s["btc"],
        "Principal de deuda": -p["principal_m"],
    }
    patrimonio = sum(partes.values())
    con_conversion = (patrimonio+p["convertible_m"])/(p["acciones"]+p["acciones_conversion"]/1e6)
    mercado = p["precio"]*p["acciones"]
    resto = patrimonio-partes["Corsicana"]
    requerido = mercado-resto
    return dict(partes=partes, patrimonio=patrimonio, accion=patrimonio/p["acciones"],
                convertido=con_conversion, mercado=mercado, requerido=requerido, noi=noi,
                coste=coste, margen_error=(patrimonio-mercado)/(noi*neto) if noi*neto else None,
                recorte_limite=(patrimonio-mercado)/(noi+rd+amd) + s["recorte"])


def continuidad(p, s, ahorro, residual):
    """Prueba separada de menores gastos y reutilización al final de cada contrato."""
    if not all(type(v) in (float, int) and 0 <= v <= 1 for v in (ahorro, residual)):
        raise ValueError("Revisar ahorro o recuperación")
    c = valorar(p, s)
    q = p["proyectos"]
    tasa = s["descuento"]
    base = p["gastos_generales_9m"]*12/9
    menor_gasto = anualidad(base*ahorro, 258-36, 36, tasa)
    # Solo obra propia en Corsicana. Los módulos pertenecen al cliente.
    usos = [(q["obra"], 199), (q["amd_coste"], 125), (s["coste_rd"], 258)]
    terminal = sum(coste*residual/(1+tasa)**(m/12) for coste, m in usos)
    return (c["patrimonio"] + menor_gasto + terminal)/p["acciones"]


def precio(x):
    return fmt(x, 2) if x >= 0 else "sin cobertura"


def informe(p):
    casos = p["escenarios"]
    resultados = {k: valorar(p, s) for k, s in casos.items()}
    c, s = resultados["Central"], casos["Central"]
    out = ["# RIOT · Valoración por suma de partes al 1 de enero de 2027", "",
           f"**El escenario central arroja {fmt(c['accion'],2)} USD por acción frente a {fmt(p['precio'],2)} USD de referencia.** La diferencia es de {fmt(c['patrimonio']-c['mercado'])} M USD. La conclusión depende de la conversión del resultado operativo en efectivo y de la tasa de descuento. Son pruebas de sensibilidad sin probabilidades asignadas.", "",
           "El modelo valora los activos operativos sin financiación nueva, resta la estructura y añade los activos financieros netos del principal exigible. Las cifras negativas indican obligaciones o costes. Importes en millones de USD salvo precios por acción.", "",
           "## De los proyectos al accionista", "",
           "| Componente | Exigente | Central | Favorable |", "|---|---:|---:|---:|"]
    orden = ("Exigente", "Central", "Favorable")
    for nombre in c["partes"]:
        out.append(f"| {nombre} | " + " | ".join(fmt(resultados[k]["partes"][nombre]) for k in orden) + " |")
    for clave, nombre, dec in [("patrimonio","Patrimonio teórico",1), ("accion","USD por acción con deuda",2),
                               ("convertido","USD por acción con conversión completa",2)]:
        out.append(f"| **{nombre}** | " + " | ".join((precio(resultados[k][clave]) if dec==2 else fmt(resultados[k][clave],dec)) for k in orden) + " |")
    out += ["", "Sin cobertura indica que el resultado residual es negativo. No se asigna un precio negativo a una acción ni se infiere insolvencia. En ese escenario tampoco se presupone que los acreedores eligieran convertir.", "", f"El precio de la captura por {fmt(p['acciones'],3)} millones de acciones da {fmt(c['mercado'])} M de capitalización. Las acciones corresponden al 2 de noviembre de 2026. Si se liquidan los convertibles en acciones, se retiran {fmt(p['convertible_m'],3)} M de deuda y se incorporan {fmt(p['acciones_conversion']/1e6,3)} millones de títulos potenciales. Es una alternativa mecánica, sin asumir ejercicio ni sumar de nuevo las acciones restringidas ya emitidas.", "",
            "## Qué exige el precio de referencia", "",
            f"Con el resto de partidas centrales, Corsicana necesita aportar {fmt(c['requerido'])} M de valor actual neto para igualar la capitalización. El modelo central aporta {fmt(c['partes']['Corsicana'])} M. Para cerrar la diferencia solo con Corsicana, el flujo operativo descontado tras el recorte, antes de la inversión, tendría que variar un {pct(-c['margen_error'])}.", "",
            f"Si el ajuste afecta a los tres contratos por igual, el recorte de equilibrio sobre el resultado operativo es del {pct(c['recorte_limite'])}. Un recorte negativo exige superar el resultado operativo de referencia, incluso sin reservas. Se mantienen los costes de obra y la estructura constantes. El recorte representa una reserva conjunta para impuestos en efectivo, mantenimiento extraordinario y otras fugas de caja. No es una tasa fiscal observada.", "",
            "### USD por acción sin convertir los bonos", "",
            "Cada celda cambia únicamente la tasa anual efectiva y el recorte del resultado operativo de centros de datos respecto al escenario central.", "",
            "| Descuento anual | Recorte 10 % | Recorte 20 % | Recorte 30 % | Recorte 40 % |", "|---|---:|---:|---:|---:|"]
    for tasa in (.08, .10, .12, .14):
        out.append(f"| {pct(tasa)} | " + " | ".join(precio(valorar(p, s | dict(descuento=tasa, recorte=x))["accion"])
                                                       for x in (.10,.20,.30,.40)) + " |")
    out += ["", "### Qué podría estar infravalorando el modelo", "",
            "Prueba adicional en USD por acción sin convertir los bonos. Se reduce el gasto corporativo desde 2030 y se reconoce un valor neto de reutilización al finalizar cada contrato. Se aplica al coste de las obras propias de Corsicana y a los presupuestos completos de Rockdale. Se excluyen los módulos del arrendatario.", "",
            "| Escenario | Sin cambios | Mitad de gastos desde 2030 | Recuperar 50 % del coste al final | Ambos cambios |",
            "|---|---:|---:|---:|---:|"]
    for nombre in ("Central", "Favorable"):
        out.append(f"| {nombre} | " + " | ".join(precio(continuidad(p, casos[nombre], a, b))
                   for a,b in [(0,0),(.5,0),(0,.5),(.5,.5)]) + " |")
    out += ["", "Las recuperaciones son hipotéticas, no tasaciones. El calendario de construcción y los gastos de matriz a largo plazo son especialmente inciertos. Eliminar todo el recorte del modelo central llevaría el cálculo a " + precio(valorar(p, s | dict(recorte=0))["accion"]) + " USD por acción.", "",
            "## Supuestos y límites", "",
            "Las tasas, retenciones, fracciones de inversión pendiente y recortes son hipótesis analíticas. Ningún escenario incorpora valor terminal, nuevas emisiones para financiar obras ni opciones de ampliación.", "",
            "| Variable | Exigente | Central | Favorable |", "|---|---:|---:|---:|"]
    for k, nombre in [("descuento","Descuento anual"),("recorte","Recorte sobre resultado operativo"),
                      ("margen","Margen de Corsicana"),("exceso_obra","Sobrecoste del emplazamiento"),
                      ("pendiente_rd","Inversión de 191 MW pendiente"),("pendiente_amd","Inversión AMD pendiente"),
                      ("btc","Valor conservado de bitcoin"),("retencion_mina","Margen minero retenido"),
                      ("retencion_ing","Margen de ingeniería retenido")]:
        out.append(f"| {nombre} | " + " | ".join(pct(casos[t][k]) for t in orden) + " |")
    out += ["", "### Centros de datos", "",
            f"**Corsicana.** Se usa la vía de reembolso íntegro de los módulos del [modelo mensual](RIOT_INFRAESTRUCTURA.md) sin préstamo nuevo. En el caso central, el resultado operativo descontado suma {fmt(c['noi'])} M antes del recorte. El coste descontado de obra y módulos asciende a {fmt(c['coste'])} M. Se adelanta la obra al inicio y se pagan módulos por fase. El escenario exigente retrasa dos meses el comienzo de las rentas. Los créditos alternativos contra rentas y el VAN apalancado del análisis anterior no se suman.", "",
            "**Rockdale.** Para 191 MW se usan 361, 383,5 y 406 M de resultado operativo medio anual con presupuestos de 2.300, 2.200 y 2.100 M. Para AMD, 50 M sobre 169 M. Se modelan veinte y diez años desde julio de 2028 y junio de 2027, respectivamente. Se omiten rentas parciales anteriores y se supone una escalada del 3 % que conserva la media anunciada. El calendario real puede diferir.", "",
            "Solo se resta la parte del presupuesto que se supone pendiente, al inicio del modelo. Los desembolsos históricos ya afectan al balance. No se conoce el desglose completo de lo pagado. No se agregan terrenos, inmovilizado, obra en curso ni depósitos de los mismos proyectos como otros activos.", "",
            "### Negocios existentes y estructura", "",
            f"**Minería.** En el tercer trimestre de 2026, 115,99 M de ingresos menos 88,94 M de costes directos más 24,664 M de créditos eléctricos dejan 51,714 M. Tras 64,728 M de depreciación de mineros, el saldo sería −13,014 M. Se retiene una fracción del margen previo a depreciación para aproximar caja tras reposición, impuestos y pérdida de capacidad. Solo se proyectan dos años por el desplazamiento de la minería. La prueba sin contribución minera reduce el valor central en {fmt(c['partes']['Minería']/p['acciones'],2)} USD por acción. Un cierre con costes podría restar valor.", "",
            "**Ingeniería.** Se usan ventas externas de 47,007 M menos coste consolidado de 39,951 M en el trimestre. Solo se conserva una fracción del margen anualizado durante cinco años. Se excluyen operaciones internas y ganancias por revalorización de bitcoin.", "",
            f"**Estructura.** Se anualizan {fmt(p['gastos_generales_9m'],3)} M de gastos de venta, generales y administrativos de nueve meses y se mantienen nominalmente constantes hasta junio de 2048. Se conserva el coste económico de remunerar con acciones, sin proyectar una segunda dilución por el mismo concepto. El gasto en acciones neto de capitalización del grupo fue {fmt(p['remuneracion_acciones_9m'],3)} M en esos nueve meses. No se reconoce ahorro fiscal por estos gastos.", "",
            "### Balance y próximas comprobaciones", "",
            f"El balance del 30 de septiembre de 2026 deja fuera {fmt(p['restringida'])} M de caja restringida. Se usa el valor contable de bitcoin de esa fecha con el ajuste de la tabla. No se suman ventas posteriores del mismo bitcoin. Se resta principal por {fmt(p['principal_m'],3)} M, incluidos {fmt(p['puente_dispuesto_m'],3)} M de Rockdale. No se resta el límite completo de 573 M ni se descuentan intereses otra vez. Se supone circulante operativo normal y arrendamientos operativos incluidos en los costes.", "",
            "La falta de un balance simultáneo con el precio limita la conclusión. Una variación de 100 M en caja neta o gasto pendiente cambia el resultado sin conversión en " + fmt(100/p["acciones"],2) + " USD por acción. Se omiten derivados, contingencias menores y otras partidas no operativas sin conciliación actualizada.", "",
            "1. Antes del 28 de febrero de 2027, verificar la refinanciación del puente de Rockdale y cualquier garantía de la matriz.",
            "2. Conciliar saldo de bitcoin, caja libre, acciones, conversión y obra realmente pagada con el siguiente balance.",
            "3. Revisar la primera entrega de Corsicana, el préstamo definitivo o los créditos contra rentas y el coste real por MW.", "",
            "## Fuentes", ""]
    nombres = ["10-Q de septiembre · balance y notas 11, 17 y 18", "Presentación · contratos, financiación y costes",
               "Resultados trimestrales · minería y bitcoin", "Prórroga del crédito puente"]
    out += [f"- [{titulo}]({url})" for titulo, url in zip(nombres, p["proyectos"]["fuentes"][:4], strict=True)]
    return "\n".join(out + ["", "[Captura y acciones](EXPECTATIVAS.md) · [Liquidez](LIQUIDEZ.md)"])


if __name__ == "__main__":
    print(informe(entradas()))
