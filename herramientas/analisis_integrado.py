"""Lectura por emisor del corte del 1 de enero de 2027, sin señales ni escrituras."""
from herramientas import caja_proyectos, escenarios_empresa, liquidez
from herramientas.expectativas import CAPTURA, RAIZ, base, calcular, conciliar, fmt, leer, pct

DATOS = RAIZ / "datos/analisis_integrado_2027-01-01.json"
ORDEN = ("IREN", "RIOT", "ELVA", "WOLF", "KRMN", "HUT", "WULF")


def sensibilidad(tk, fila, fecha, perfil):
    cap, _ = conciliar(tk, fila, fecha)
    ventas = base(fila)
    _, prueba, filas = escenarios_empresa.escenarios(tk, fila, fecha, perfil)
    casos = {nombre: (margen/100, aumento, resultado)
             for nombre, margen, _, aumento, resultado in filas}
    margen, _, medio = casos["Intermedio"]
    _, aumento, diluido = casos["Más acciones"]
    alto = casos["Margen alto"][0]
    favorable = calcular(cap, ventas, per=25, margen=alto)
    tension = calcular(cap, ventas, per=15, margen=margen, dilucion=(1+aumento)**0.2-1)
    return dict(cap=cap, base=ventas, prueba=prueba, medio=medio, margen=margen,
                aumento=aumento, diluido=diluido, favorable=favorable, alto=alto,
                tension=tension, margen_25=medio["beneficio"]/(ventas*1.25**5))


def iren(s, balance):
    flujo = balance["flujo"]
    gasto = liquidez.calcular(balance)["inversion"]
    out = ["### IREN · ¿Qué tendría que convertirse en beneficio?", "",
           "El objetivo operativo de más de 4.000 M anualizados depende de la puesta en marcha y aceptación de las GPU. La tarifa por hora se anualiza sobre 8.760 horas. Es distinto de facturar y cobrar esa cantidad durante un ejercicio. El programa de 0,3 GW tampoco representa toda la inversión prevista para 2027.", "",
           "En septiembre la nube aportó 200 M de ingresos y tuvo 28 M de costes directos. El 86 % de margen resultante excluye costes del emplazamiento y depreciación. En el conjunto de la empresa, los gastos comerciales, generales y administrativos fueron 217 M y la pérdida operativa alcanzó 186 M. No cabe trasladar ese 86 % al beneficio neto.", "",
           f"El flujo operativo trimestral de {fmt(flujo,0)} M incluyó 645 M de aumento de ingresos diferidos. Al retirar solo esa variación quedarían {fmt(flujo-645,0)} M. Esta resta muestra la sensibilidad a los anticipos y no estima el flujo recurrente. Los pagos por activos físicos y hardware sumaron {fmt(gasto,0)} M.", "",
           "Prueba inversa sobre ventas consolidadas hipotéticas de 2031. Se usa 4.000 M como referencia de escala y se prueba un 25 % menos y más. No se convierte la cifra anualizada de enero o febrero de 2027 en ventas futuras.", "",
           "| Ventas 2031 | Margen neto a PER 20 | Con más acciones a PER 20 | Con más acciones a PER 15 |",
           "|---|---:|---:|---:|"]
    for ventas in (3000, 4000, 5000):
        tasas = [pct(s[k]["beneficio"]/ventas) for k in ("medio", "diluido", "tension")]
        out.append(f"| {fmt(ventas,0)} | " + " | ".join(tasas) + " |")
    diferencia = s["medio"]["beneficio"] - 4000*s["margen"]
    out += ["", f"Con 4.000 M de ventas y el margen intermedio, faltarían {fmt(diferencia)} M de beneficio neto anual para la meta con acciones constantes. El dato decisivo será cuánto ingreso nuevo queda después de costes de operación, depreciación, intereses e impuestos. Para el accionista también importa la reposición de equipos y el número de acciones.", ""]
    return out


def contraste(tk, s, modelos):
    meta = s["medio"]["ventas"]
    beneficio = s["medio"]["beneficio"]
    if tk == "ELVA":
        return f"Con ventas triples respecto de la base se requeriría un margen neto del {pct(beneficio/(3*s['base']))}. Triplicar capacidad no garantiza ese volumen."
    if tk == "KRMN":
        return f"A un 25 % orgánico anual, sin compras, las ventas alcanzarían {fmt(s['base']*1.25**5)} M. El margen exigido sería del {pct(s['margen_25'])}, frente al {pct(s['margen'])} de la prueba intermedia."
    if tk == "WOLF":
        return f"El primer año de una trayectoria uniforme exigiría {fmt(s['base']*(1+s['medio']['crecimiento'])/4)} M por trimestre en promedio. La guía de 155–175 M cubre solo un trimestre fiscal."
    if tk == "RIOT":
        return f"Los 2.300 M anuales medios equivalen al {pct(2300/meta)} de la meta consolidada. El porcentaje solo compara escalas, pues las duraciones difieren y no fija la renta de 2031."
    if tk == "HUT":
        saldo = sum(f["saldo"] for f in modelos["HUT-RIVER-BEND"]["anual"])
        return f"River Bend proyectaba {fmt(saldo,0)} M acumulados después del servicio ordinario de deuda entre 2027 y 2031. Ese flujo de cinco años no se compara directamente con el beneficio consolidado de un año."
    if tk == "WULF":
        f = modelos["WULF-JUSTIFIED"]["anual"][-1]
        return f"Si Justified reconoce {f['renta']} M de renta en 2031, el resto del grupo necesitaría {fmt(meta-f['renta'])} M de ventas. El modelo dejaba {fmt(f['final'],0)} M de principal al cierre de 2031, pese al vencimiento ese diciembre."
    if tk == "IREN":
        return "Revisar el programa contratado por tramos. La aceptación de equipos permite empezar a facturar, pero la rentabilidad depende de su uso y coste de reposición."
    raise ValueError("Empresa sin contraste")


def informe(fichas, captura, perfiles, balances, modelos):
    if captura["fecha"] != "2027-01-01" or any(set(x) != set(ORDEN) for x in
            (fichas, captura["empresas"], perfiles, balances)):
        raise ValueError("El corte o la cobertura han cambiado")
    for pid in ("HUT-RIVER-BEND", "WULF-JUSTIFIED"):
        caja_proyectos.tabla(modelos[pid], pid == "WULF-JUSTIFIED")
    filas, notas = [], []
    for tk in ORDEN:
        ficha, fila, b = fichas[tk], captura["empresas"][tk], balances[tk]
        fuentes = ficha["fuentes"]
        prefijo = f"https://www.sec.gov/Archives/edgar/data/{fila['cik']}/"
        alterna = {"WULF": "https://investors.terawulf.com/", "RIOT": "https://www.riotplatforms.com/"}
        if (not fuentes or not any(u.startswith(prefijo) for u in fuentes)
                or not all(u.startswith((prefijo, alterna.get(tk, prefijo))) for u in fuentes)
                or not all(ficha[k].strip() for k in ("foco", "evidencia", "lectura", "verificar", "riesgo"))):
            raise ValueError(f"Revisar ficha y fuentes de {tk}")
        s = sensibilidad(tk, fila, captura["fecha"], perfiles[tk])
        l = liquidez.calcular(b)
        m = s["medio"]
        filas.append(f"| {tk} | {pct(s['margen'])} | {fmt(m['ventas'])} | {fmt(m['beneficio'])} | "
                     f"{pct(s['favorable']['crecimiento'])} | {pct(m['crecimiento'])} | "
                     f"{pct(s['tension']['crecimiento'])} | {pct(s['margen_25'])} |")
        notas += [f"## {tk} · {ficha['foco']}", "", ficha["evidencia"], "",
                  f"**Exigencia por acción** · Desde {fmt(s['base'])} M de ventas se exige multiplicar la base por {fmt(m['ventas']/s['base'],2)} a margen intermedio. El caso favorable usa un margen neto del {pct(s['alto'])}. El supuesto «{s['prueba']}» implica un {pct(s['aumento'])} más de acciones en la prueba de tensión.", "",
                  f"**Liquidez a {b['cierre']}** · Caja libre de {fmt(b['caja'])} M. En {b['meses']} meses, flujo operativo de {fmt(b['flujo'])} M y saldo de {fmt(l['saldo'])} M tras inversión física y depósitos de equipo identificados.", "",
                  ficha["lectura"], "", contraste(tk, s, modelos), ""]
        if tk == "IREN":
            notas += iren(s, b)
        notas += [f"**Próxima comprobación** · {ficha['verificar']}", "",
                  f"**Qué debilitaría la tesis** · {ficha['riesgo']}", "",
                  " · ".join(f"[Fuente {i}]({u})" for i, u in enumerate(fuentes, 1)), ""]
    return "\n".join([
        "# Análisis integrado · 1 de enero de 2027", "",
        "## Dónde investigar primero", "",
        "1. **IREN y RIOT** tienen comprobaciones próximas que pueden cambiar el análisis. En IREN importa la aceptación de equipos y la conversión a ventas y caja. En RIOT, el cierre de financiación antes del vencimiento de febrero.",
        "2. **ELVA y WOLF** requieren comprobar liquidez y recuperación industrial. Una exigencia de ventas menor que la de otras empresas no elimina el riesgo de financiación.",
        "3. **KRMN, HUT y WULF** requieren explicar cómo se alcanza la escala necesaria. En KRMN hay que separar adquisiciones. En HUT y WULF, seguir la caja de las filiales hasta la matriz.", "",
        "El orden refleja urgencia de investigación y capacidad de comprobar los hitos. Se mantienen los carriles originales. No se generan señales de compraventa ni se registran hipótesis.", "",
        "## Qué exige la captura de precios", "",
        "Objetivo hipotético de subida del 10 % anual por acción durante cinco años, sin dividendos. Importes en millones de USD. Ventas y beneficio neto de 2031 corresponden al caso intermedio. Las tres tasas de crecimiento son anuales y compuestas.", "",
        "| Empresa | Margen intermedio | Ventas 2031 | Beneficio 2031 | Crecimiento favorable | Intermedio | Tensión | Margen necesario creciendo al 25 % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|", *filas, "",
        "El caso favorable combina margen alto y PER 25 con acciones constantes. El intermedio usa PER 20 y acciones constantes. La tensión combina margen intermedio, PER 15 y el aumento acumulado de acciones de cada ficha. En ELVA y WOLF se simula el ejercicio de los warrants identificados. En las demás se simula emitir por el 10 % del importe de referencia de cada ficha de escenarios. No es una estimación de financiación pendiente. Los supuestos no tienen probabilidades asignadas. El último cálculo mantiene PER 20 y acciones constantes para despejar el margen si todas las empresas crecieran al 25 % anual.", "",
        "La base de ELVA es anual. Las demás bases multiplican el último trimestre por cuatro. Las ventas de negocios en transición pueden cambiar bruscamente al empezar los arrendamientos. Los flujos tienen duraciones distintas, excluyen adquisiciones y no representan caja actual ni financiación necesaria.", "",
        *notas, "## Alcance y reproducción", "",
        "Se excluyen XE, ONDS, AZAD y PEPTIDREAM por las limitaciones de datos de mercado indicadas en la captura. No se suman porcentajes de dilución de escenarios independientes. Los anticipos de clientes y los fondos restringidos pueden distorsionar la lectura de la caja.", "",
        "[Captura y acciones](EXPECTATIVAS.md) · [Escenarios](ESCENARIOS_EMPRESA.md) · [Viabilidad](VIABILIDAD_CRECIMIENTO.md) · [Liquidez](LIQUIDEZ.md) · [Financiación](FINANCIACION_PROYECTOS.md) · [Caja de proyectos](CAJA_PROYECTOS.md)"])


if __name__ == "__main__":
    print(informe(leer(DATOS), leer(CAPTURA), leer(escenarios_empresa.DATOS),
                  leer(liquidez.DATOS), leer(caja_proyectos.DATOS)))
