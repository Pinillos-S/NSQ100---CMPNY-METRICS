"""Infraestructura de RIOT. Flujos mensuales de Corsicana y contraste con Rockdale."""
from datetime import date
from math import isfinite

from herramientas import caja_proyectos, financiacion_proyectos, iren_horizon
from herramientas.analisis_integrado import sensibilidad
from herramientas.contraste_ejecucion import evidencia
from herramientas.escenarios_empresa import DATOS as PERFILES
from herramientas.expectativas import CAPTURA, RAIZ, fmt, leer, pct

DATOS = RAIZ / "datos/riot_infraestructura.json"
PID = "RIOT-CORSICANA"
AMD = "RIOT-ROCKDALE-AMD"


def entradas():
    p = leer(DATOS)
    g, _ = evidencia(leer(CAPTURA))
    d, r = next((d, r) for pr, _, d, r in g["RIOT"] if pr["id"] == PID)
    fin = leer(financiacion_proyectos.DATOS)[PID]
    costes = financiacion_proyectos.calcular(PID, fin, d, r)
    caja = leer(caja_proyectos.DATOS)
    p.update(mw=[float(d[f"fase{i}"]) for i in range(1, 4)], renta=float(d["usd_kw_mes"]),
             escalada=float(d["escalador_pct"])/100, margen=caja[PID]["margen_pct"]/100,
             obra=costes["obra"], modulos=float(r["tope_m"]), credito=fin["interes_pct"]/100,
             amd_noi=caja[AMD]["noi_medio"], amd_coste=leer(financiacion_proyectos.DATOS)[AMD]["inversion"])
    return p


def cuota(principal, tasa, meses):
    if (type(meses) is not int or meses < 1 or not all(type(x) in (float, int)
            and isfinite(x) and x >= 0 for x in (principal, tasa))):
        raise ValueError("Revisar préstamo")
    i = tasa / 12
    return principal*i/(1-(1+i)**(-meses)) if i else principal/meses


def mes(fecha):
    d = date.fromisoformat(fecha + "-01")
    return (d.year-2027)*12+d.month


def simular(p, *, via="deuda", tasa=.08, ltc=.85, demora=0, sobrecoste=0, margen=None, descuento=.10):
    margen = p["margen"] if margen is None else margen
    if (via not in ("deuda", "creditos") or type(demora) is not int or demora not in (0, 1, 2)
            or not all(type(x) in (float, int) and isfinite(x) and 0 <= x <= 1
                       for x in (tasa, ltc, sobrecoste, margen, descuento, p["escalada"], p["credito"]))):
        raise ValueError("Escenario fuera de dominio")
    entregas = list(map(mes, p["entregas"]))
    if (len(entregas) != 3 or entregas != sorted(set(entregas)) or entregas[0] <= 0
            or len(p["mw"]) != 3 or p["plazo"] != 15
            or not all(type(x) in (float, int) and isfinite(x) and x > 0
                       for x in [*p["mw"], p["obra"], p["modulos"], p["renta"]])):
        raise ValueError("Revisar fases y costes")
    fin = entregas[-1] + p["plazo"]*12
    obra = p["obra"]*(1+sobrecoste)
    filas = [dict(renta=0., pago=0., credito=0., disposicion=0., modulos=0.) for _ in range(fin+1)]
    for mw, entrega in zip(p["mw"], entregas, strict=True):
        inicio = entrega + demora
        peso = mw/sum(p["mw"])
        modulos = peso*p["modulos"]
        # La deuda financia coste presupuestado. Los sobrecostes quedan en la matriz.
        deuda = peso*ltc*(p["obra"]+p["modulos"]) if via == "deuda" else 0
        filas[inicio]["disposicion"] += deuda
        if via == "deuda":
            filas[inicio]["modulos"] += modulos
        servicio = cuota(deuda, tasa, fin-inicio)
        credito = cuota(modulos, p["credito"], fin-inicio) if via == "creditos" else 0
        for t in range(inicio+1, fin+1):
            filas[t]["renta"] += mw*p["renta"]/1000*(1+p["escalada"])**((t-inicio-1)//12)
            filas[t]["pago"] += servicio
            filas[t]["credito"] += credito
    acumulado = minimo = van = 0
    for t, f in enumerate(filas):
        f["noi"] = f["renta"]*margen
        f["neto"] = f["noi"] - f["pago"] - f["credito"]
        f["caja"] = f["neto"] + f["disposicion"] - f["modulos"] - (obra if t == 0 else 0)
        acumulado += f["caja"]
        minimo = min(minimo, acumulado)
        van += f["caja"]/(1+descuento)**(t/12)
    total = {k: sum(f[k] for f in filas) for k in filas[0]}
    return dict(filas=filas, total=total, van=van, pico=-minimo,
                aporte=obra+total["modulos"]-total["disposicion"])


def anual(r, ano, campo):
    t = (ano-2027)*12+1
    return sum(f[campo] for f in r["filas"][t:t+12])


def tasa_indiferencia(p, ltc=.85, descuento=.10):
    objetivo = simular(p, via="creditos", descuento=descuento)["van"]
    def diferencia(tasa):
        return simular(p, tasa=tasa, ltc=ltc, descuento=descuento)["van"] - objetivo
    bajo, alto = 0, 1
    if not diferencia(bajo) > 0 > diferencia(alto):
        raise ValueError("No hay cruce único en el intervalo")
    for _ in range(40):
        medio = (bajo+alto)/2
        if diferencia(medio) > 0:
            bajo = medio
        else:
            alto = medio
    return (bajo+alto)/2


def informe(p):
    a = simular(p)
    b = simular(p, via="creditos")
    libre = simular(p, ltc=0)
    iren = iren_horizon.modelo(iren_horizon.entradas())
    cap = leer(CAPTURA)
    meta = sensibilidad("RIOT", cap["empresas"]["RIOT"], cap["fecha"], leer(PERFILES)["RIOT"])["medio"]["ventas"]
    out = ["# RIOT · ¿Cuánto efectivo dejan los alquileres de centros de datos?", "",
           "1 de enero de 2027 · Millones de USD. Importes por proyecto antes de impuestos, estructura corporativa, reservas y distribuciones. Se excluyen minería, ventas de bitcoin, opciones de renovación y valor de reventa.", "",
           "## Quién asume el riesgo de obsolescencia", "",
           "En Corsicana el cliente instala, posee y opera los módulos y el cómputo. Asume el consumo eléctrico y paga la renta de la capacidad entregada aunque no la utilice. RIOT construye las plataformas, conserva y mantiene la infraestructura eléctrica y reembolsa hasta 4 M por MW efectivo de módulos. No se le imputa una segunda compra de GPU.", "",
           "En Horizon, IREN compra el equipo y conserva el riesgo de reposición. En Corsicana importan más la aceptación de cada bloque, la solvencia del arrendatario, los costes eléctricos de infraestructura y el precio de la financiación. La potencia contratada no acredita cobros.", "",
           "## Corsicana · dos formas de pagar los módulos", "",
           f"Los 910 MW implican {fmt(p['obra'])} M de obras y un máximo de {fmt(p['modulos'])} M de reembolsos. A 130 USD/kW al mes son {fmt(12*p['renta']*sum(p['mw'])/1000)} M anuales de renta inicial a plena entrega. El margen operativo estimado por RIOT es del 99 % antes de los créditos.", "",
           "- **A · Deuda de proyecto.** Se simula financiar el 85 % de los costes directos al 8 % nominal anual, con desembolsos por fase. RIOT abona los módulos al activarse cada fase. No hay un préstamo definitivo acreditado en esta prueba.",
           "- **B · Créditos contra rentas.** Si no se logra la financiación en las condiciones pactadas, el cliente anticipa los módulos y recupera su importe más un 12 % anual mediante menores rentas. Se supone que RIOT paga las obras con recursos propios.", "",
           "| Magnitud | A · Deuda | B · Créditos |", "|---|---:|---:|"]
    for nombre, x, y in (
            ("Deuda desembolsada", a["total"]["disposicion"], 0),
            ("Obra y módulos pagados por RIOT menos deuda", a["aporte"], b["aporte"]),
            ("Máximo desembolso acumulado antes de recuperar caja", a["pico"], b["pico"]),
            ("Rentas brutas de todo el plazo", a["total"]["renta"], b["total"]["renta"]),
            ("Cuotas o créditos acumulados, incluido principal", a["total"]["pago"], b["total"]["credito"]),
            ("Caja operativa 2029 tras cuotas o créditos", anual(a,2029,"neto"), anual(b,2029,"neto")),
            ("VAN de los flujos de RIOT al 10 %", a["van"], b["van"])):
        out.append(f"| {nombre} | {fmt(x)} | {fmt(y)} |")
    out += ["", f"**Punto de indiferencia.** Con el 85 % de financiación y descuento efectivo anual del 10 %, el VAN de ambas vías se iguala con deuda al {fmt(tasa_indiferencia(p)*100,2)} % nominal anual. Por debajo de ese tipo, la vía A tiene mayor VAN en este modelo. Al 8 % la diferencia es de {fmt(a['van']-b['van'])} M. No se incluyen comisiones ni reservas. La vía B depende de las condiciones del contrato y no es una opción de libre elección.", "",
            "La vía B puede dejar más efectivo anual porque la matriz aporta más capital propio. Para comparar, el valor actual neto (VAN) incorpora tanto el desembolso de obra como los flujos de financiación. Se usa el mismo descuento ilustrativo para aislar las diferencias de calendario. No representa el coste de capital específico de cada alternativa.", "",
            "## Desde la entrega hasta el cobro", "",
            "| Año | Renta bruta | Cuotas A | Caja A | Créditos B | Caja B |", "|---|---:|---:|---:|---:|---:|"]
    for ano in (2027, 2028, 2029, 2030, 2031, 2043):
        cifras = [anual(r,ano,k) for r,k in [(a,"renta"),(a,"pago"),(a,"neto"),(b,"credito"),(b,"neto")]]
        out.append(f"| {ano} | " + " | ".join(map(fmt,cifras)) + " |")
    renta = anual(a,2031,"renta")
    out += ["", "Caja anual = renta × margen operativo menos cuotas o créditos. Excluye movimientos de inversión y disposiciones. El año 2043 solo incluye siete meses.",
            "", f"En 2031 la renta bruta simulada de Corsicana supone el {pct(renta/meta)} de los {fmt(meta)} M de ventas exigidos en el [escenario intermedio de RIOT](ANALISIS_INTEGRADO.md). Es una comparación de escala. El tratamiento contable y los créditos pueden alterar los ingresos reconocidos.", "",
            "## Pruebas de resistencia", "",
            "| Supuesto | Aporte propio antes de rentas | Caja operativa 2029 tras financiación | VAN al 10 % |", "|---|---:|---:|---:|"]
    for etiqueta, cambios in [("Deuda al 6 %",dict(tasa=.06)), ("Deuda al 8 %",{}),
            ("Deuda al 10 %",dict(tasa=.10)), ("Deuda al 12 %",dict(tasa=.12)),
            ("Solo 80 % financiado",dict(ltc=.80)), ("90 % financiado",dict(ltc=.90)),
            ("Dos meses más hasta cobrar",dict(demora=2)),
            ("Obra +20 % y margen del 90 %",dict(sobrecoste=.20,margen=.90)),
            ("Créditos y dos meses más",dict(via="creditos",demora=2))]:
        r = simular(p, **cambios)
        out.append(f"| {etiqueta} | {fmt(r['aporte'])} | {fmt(anual(r,2029,'neto'))} | {fmt(r['van'])} |")
    out += ["", f"El total de rentas brutas del modelo difiere en {pct(a['total']['renta']/28000-1)} del valor aproximado de 28.000 M anunciado por RIOT. La agrupación por fases omite cobros tempranos por bloques y el anuncio usa cifras redondeadas. Se conserva la diferencia.", "",
            "El sobrecoste se aplica solo al emplazamiento, sin aumentar la deuda. La demora aproxima la posible extensión de hasta 60 días si faltan módulos. No se presupone que los acreedores absorban los sobrecostes.", "",
            "## Rockdale · separar contratos", "",
            "En el tercer trimestre de 2026 los 18,4 M de ingresos de centros de datos incluían 7,7 M de renta base, 0,5 M variables y 10,2 M de reembolsos por acondicionamiento. Anualizar los 18,4 M como renta recurrente inflaría la base.", "",
            "Prueba de deuda al 8 % sobre el 85 % del coste con cuotas mensuales constantes durante el plazo inicial. Se aplica al resultado operativo medio publicado. Los cobros reales pueden diferir de las rentas lineales y escalonadas.", "",
            "| Contrato | Inversión | Resultado operativo anual medio | Cuota anual simulada | Diferencia anual |", "|---|---:|---:|---:|---:|"]
    rd = p["rockdale"]
    for nombre, coste, noi, anos in [("AMD · 50 MW",p["amd_coste"],p["amd_noi"],p["amd_plazo"]),
            ("191 MW · mayor coste",max(rd["coste"]),min(rd["noi"]),rd["plazo"]),
            ("191 MW · menor coste",min(rd["coste"]),max(rd["noi"]),rd["plazo"])]:
        anualidad = 12*cuota(coste*.85,.08,12*anos)
        out.append(f"| {nombre} | {fmt(coste)} | {fmt(noi)} | {fmt(anualidad)} | {fmt(noi-anualidad)} |")
    out += ["", f"El crédito puente de hasta {rd['puente']} M del contrato de {rd['mw']} MW vence el {rd['vence']} tras la prórroga comunicada el 30 de diciembre. En septiembre se habían utilizado 20,8 M de principal. El límite no equivale al saldo actual. La financiación definitiva prevista para el primer trimestre debe verificarse antes de dar por cubierta la obra. No se suma el puente al préstamo simulado.",
            "", "AMD paga la energía repercutida y reembolsa el acondicionamiento más margen. Los 50 MW incluyen la ampliación contratada y excluyen opciones. Comprobar entregas y cobros por separado. El contrato de 191 MW incluye operación y mantenimiento y prevé 96 MW iniciales en diciembre de 2027.", "",
            "## Comparación con IREN", "",
            f"Sin deuda y al 10 % anual, Corsicana arroja un VAN de {fmt(libre['van'])} M sobre sus flujos iniciales contratados, frente a {fmt(iren['van'])} M en [Horizon](IREN_HORIZON.md). Ambos excluyen valor residual. Corsicana dispone de quince años tras la última fase para recuperar la inversión y Horizon se modela con cinco años equivalentes. El segundo contrato o la reutilización del centro son especialmente relevantes para IREN.",
            "", "El resultado no ordena las acciones. Excluir el valor final penaliza al contrato más corto. En RIOT se omiten el coste de oportunidad del suelo y de la minería desplazada, las comisiones de financiación, reservas, mantenimiento extraordinario y posibles impagos. El proyecto tampoco es toda la empresa.", "",
            "## Supuestos y comprobaciones pendientes", "",
            "El modelo mensual parte de enero de 2027. Para probar la necesidad de caja, adelanta toda la obra al inicio y permite disponer de deuda al activar cada fase. El máximo desembolso depende de ese supuesto. Los importes se expresan al final de cada mes salvo la obra inicial.",
            "", "Se agrupan 40 bloques en fases de 400, 200 y 310 MW con entrega completa en septiembre de 2027, enero y julio de 2028. El primer cobro se registra al final del mes siguiente. Se omiten rentas parciales anteriores. El alquiler aumenta un 3 % cada doce meses de cada fase. El plazo termina en julio de 2043 sin prórrogas. Cuotas y créditos se amortizan mensualmente hasta esa fecha. Es una aproximación al calendario, no la contabilidad del contrato.",
            "", "Verificar primero el cierre de Rockdale y sus garantías. Después, comprobar financiación y aceptación de las plataformas de Corsicana, reembolsos efectivos por MW y primera factura. Contrastar la caja disponible para la matriz tras reservas y restricciones.", "",
            "## Fuentes", ""]
    nombres = ["10-Q de RIOT · notas 3 y 11", "RIOT · presentación, páginas 9–12 y 18", "RIOT · resultados del tercer trimestre",
               "RIOT · prórroga del crédito de Rockdale", "IREN · presentación de Horizon"]
    out.extend(f"- [{titulo}]({url})" for titulo, url in zip(nombres, p["fuentes"], strict=True))
    return "\n".join(out)


if __name__ == "__main__":
    print(informe(entradas()))
