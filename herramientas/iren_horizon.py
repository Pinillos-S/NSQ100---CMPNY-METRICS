"""Economía de Horizon 1–4 en años equivalentes de servicio."""
from math import isfinite

from herramientas import caja_proyectos, financiacion_proyectos
from herramientas.contraste_ejecucion import evidencia
from herramientas.expectativas import CAPTURA, RAIZ, fmt, leer, pct

DATOS = RAIZ / "datos/iren_horizon.json"
PID = "IREN-HORIZON"


def entradas():
    ficha, d, r = next((f, d, r) for p, f, d, r in evidencia(leer(CAPTURA))[0]["IREN"] if p["id"] == PID)
    fin = leer(financiacion_proyectos.DATOS)[PID]
    financiacion_proyectos.calcular(PID, fin, d, r)
    tipos = leer(caja_proyectos.DATOS)[PID]
    p = leer(DATOS)
    p.update(equipo=float(d["equipo_m"]), mw=float(d["mw_it"]), contrato=float(d["contrato_m"]),
             anos=int(d["anos"]), anticipo=float(r["anticipo_incluido"]),
             prestamo=fin["prestamo"] + fin["prestamo_pendiente"],
             bonos=fin["bonos"] + fin["bonos_pendientes"],
             tipo_bonos=tipos["tipo_bonos_pct"], diferencial=tipos["diferencial_pct"])
    p["fuentes"] += [ficha["fuentes"]["contrato"][2], ficha["fuentes"]["detalle"][2]]
    return p


def modelo(p, *, centro_mw=15, carga=0.85, pue=1.2, tarifa=50, realizacion=1, descuento=0.10):
    valores = [centro_mw, carga, pue, tarifa, realizacion, descuento]
    valores += [v for k, v in p.items() if k not in ("fuentes", "centro_mw_m")]
    if any(type(x) not in (int, float) or not isfinite(x) or x < 0 for x in valores):
        raise ValueError("Importe o tasa inválidos")
    if (p["anos"] != 5 or p["meses_sin_compensar"] != 24 or min(p["vida_gpu"], p["vida_centro"],
            p["mw"], p["equipo"], p["contrato"], centro_mw) <= 0 or p["margen_proyecto_pct"] > 100
            or carga > 1 or pue < 1 or realizacion > 1 or descuento > 1):
        raise ValueError("Revisar el plazo y los supuestos")
    meses = 12*p["anos"]
    centro = centro_mw*p["mw"]
    inversion = p["equipo"] + centro
    deuda = p["prestamo"] + p["bonos"]
    anual = p["contrato"]/p["anos"]
    ingreso = anual*realizacion
    compensacion = p["anticipo"]/(meses-p["meses_sin_compensar"])
    if ingreso/12 < compensacion:
        raise ValueError("El anticipo no se puede compensar con los cobros previstos")
    # Calibrar una sola vez. El margen del promotor ya incluye electricidad.
    mwh = p["mw"]*8760*carga*pue
    energia = mwh*tarifa/1e6
    otros = anual*(1-p["margen_proyecto_pct"]/100) - p["mw"]*8760*0.85*1.2*50/1e6
    if otros < 0:
        raise ValueError("La electricidad de referencia excede los costes directos")
    costes = otros + energia
    ebitda = ingreso - costes
    depreciacion = p["equipo"]/p["vida_gpu"] + centro/p["vida_centro"]
    interes_inicial = (p["bonos"]*p["tipo_bonos"] + p["prestamo"]*(p["swap_pct"]+p["diferencial"]))/100
    van = p["anticipo"] - inversion
    filas = []
    for mes in range(1, meses+1):
        cobro = ingreso/12 - (compensacion if mes > p["meses_sin_compensar"] else 0)
        operativo = cobro - costes/12
        interes = interes_inicial*(meses-mes+1)/meses/12
        cuota = deuda/meses
        van += operativo/(1+descuento)**(mes/12)
        if mes % 12 == 1:
            filas.append(dict(cobro=0, interes=0, principal=0, caja=0))
        f = filas[-1]
        f["cobro"] += cobro
        f["interes"] += interes
        f["principal"] += cuota
        f["caja"] += operativo - cuota - interes
    return dict(inversion=inversion, centro=centro, equipo=p["equipo"], deuda=deuda,
                aporte=inversion-p["anticipo"]-deuda, filas=filas, energia=energia, mwh=mwh,
                otros=otros, ingreso=ingreso, ebitda=ebitda, depreciacion=depreciacion,
                saldo=ebitda*p["anos"]-inversion, van=van, descuento=descuento, residual=-van*(1+descuento)**p["anos"])


def renovacion(p, r, fraccion):
    """Ventas anuales del segundo ciclo para alcanzar VAN cero en diez años."""
    descuento = r["descuento"]
    if type(fraccion) not in (int, float) or not 0 <= fraccion <= 1:
        raise ValueError("Reposición o descuento inválidos")
    factor = sum((1+descuento)**(-m/12) for m in range(1, 61))/12
    return (r["residual"] + fraccion*p["equipo"])/factor + r["otros"] + r["energia"]


def informe(p):
    r = modelo(p)
    caja = sum(f["caja"] for f in r["filas"])
    out = ["# IREN · Economía de Horizon 1–4 y el contrato con Microsoft", "",
           "Corte del 1 de enero de 2027 · Millones de USD salvo indicación. Se agrupan las cuatro fases de Childress en cinco años equivalentes desde su aceptación. El modelo cubre este contrato, no las demás operaciones de IREN.", "",
           f"**Conclusión.** Con el presupuesto central, al primer contrato le faltan {fmt(-r['saldo'])} M para recuperar el coste inicial antes de intereses, impuestos y gastos corporativos. Para justificar el desembolso importa cuánto se puede reutilizar o vender al terminar el quinto año.", "",
           "## Inversión y recuperación", "",
           "La presentación inicial de IREN estimó 5.800 M en equipos y otros 14–16 M por MW de carga informática en centros de datos. Se tratan como partidas separadas. El presupuesto incluye aceleración y despliegue. Conviene contrastar la factura final y posibles solapamientos. Se usa el margen EBITDA de proyecto del 85 % estimado por IREN, distinto del margen de segmento del grupo.", "",
           "| Centro por MW | Centro | Inversión total | EBITDA de 5 años | Saldo sin descuento | VAN al 10 % sin valor final | Valor final necesario al año 5 |",
           "|---:|---:|---:|---:|---:|---:|---:|"]
    for mw in p["centro_mw_m"]:
        x = modelo(p, centro_mw=mw)
        out.append(f"| {mw} | {fmt(x['centro'])} | {fmt(x['inversion'])} | {fmt(x['ebitda']*5)} | {fmt(x['saldo'])} | {fmt(x['van'])} | {fmt(x['residual'])} |")
    out += ["", "El valor actual neto (VAN) usa una tasa anual efectiva ilustrativa del 10 %, sin deuda. Concentra inversión y anticipo al inicio y descuenta los cobros operativos mensuales. El valor final necesario es el importe neto de venta o el valor de continuidad al año cinco que llevaría el VAN a cero. No se asigna un precio de reventa.", "",
            "## Anticipo y servicio de deuda", "",
            f"El anticipo de {fmt(p['anticipo'])} M forma parte de los {fmt(p['contrato'])} M del contrato. Se compensa en partes iguales desde el mes 25. Con {fmt(r['deuda'])} M de financiación GPU íntegramente dispuesta, harían falta {fmt(r['aporte'])} M de otras fuentes al inicio. Es una reconstrucción del presupuesto original, no capital pendiente hoy ni una emisión de acciones prevista.", "",
            "Se simula amortización mensual uniforme en 60 meses. Los bonos pagan el 5,96 %. Para el préstamo se aproxima el tipo con el 3,80 % medio de la cobertura más 2,25 puntos. Se aplica a todo el préstamo aunque la cobertura real varía. No se modelan las fechas de disposición, las comisiones previas ni las cuentas restringidas.", "",
            "| Año de servicio | Ingresos equivalentes | Cobros sin anticipo | EBITDA | Intereses | Principal | Caja tras deuda |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for i, f in enumerate(r["filas"], 1):
        out.append(f"| {i} | {fmt(r['ingreso'])} | {fmt(f['cobro'])} | {fmt(r['ebitda'])} | {fmt(f['interes'])} | {fmt(f['principal'])} | {fmt(f['caja'])} |")
    out += ["", f"Los cinco años dejan {fmt(caja)} M tras la deuda simulada frente a {fmt(r['aporte'])} M iniciales de otras fuentes. Diferencia de {fmt(caja-r['aporte'])} M antes del valor residual. Los ingresos equivalentes se reparten uniformemente y no reproducen la contabilidad de los arrendamientos. La caja no equivale a dividendos.", "",
            "## Energía y utilización", "",
            "La carga física determina los MWh. El porcentaje de ingresos realizados mide cuánto se factura frente al importe de referencia. Se varían por separado porque el uso físico por el cliente no determina por sí solo la tarifa contractual. Una menor realización simula créditos o pérdida de servicio, sin cambiar el plazo.", "",
            f"Con {fmt(p['mw'],0)} MW × 8.760 horas × 85 % de carga × 1,20 de PUE (consumo total dividido por consumo informático) se obtienen {fmt(r['mwh'],0)} MWh al año. A 50 USD/MWh son {fmt(r['energia'])} M. Los otros costes directos se fijan en {fmt(r['otros'])} M para reproducir el margen del promotor sin restar electricidad dos veces. Carga, PUE y tarifas son supuestos. Las coberturas eléctricas limitan la exposición real.", "",
            "| Prueba | Carga | USD/MWh | Ingresos realizados | Electricidad anual | EBITDA anual | VAN sin valor final |",
            "|---|---:|---:|---:|---:|---:|---:|"]
    for nombre, carga, tarifa, realizado in [("Referencia",.85,50,1), ("Menor carga",.65,50,1),
            ("Energía cara",.85,80,1), ("Menor facturación",.85,50,.9), ("Combinada",.95,80,.9)]:
        x = modelo(p, carga=carga, tarifa=tarifa, realizacion=realizado)
        out.append(f"| {nombre} | {pct(carga)} | {tarifa} | {pct(realizado)} | {fmt(x['energia'])} | {fmt(x['ebitda'])} | {fmt(x['van'])} |")
    out += ["", "## Obsolescencia y segundo contrato", "",
            f"La depreciación lineal ilustrativa a cinco años para equipos y veinte para centros, sin residual contable, suma {fmt(r['depreciacion'])} M al año. Quedarían {fmt(r['ebitda']-r['depreciacion'])} M operativos antes de intereses y costes corporativos. La vida de cinco años se aplica aquí a todo el paquete Dell como aproximación. Si durara solo tres años, el coste anual equivalente de equipos pasaría de {fmt(p['equipo']/5)} a {fmt(p['equipo']/3)} M. No se resta depreciación de la caja.", "",
            "¿Qué facturación anual tendría que conseguir un segundo contrato para recuperar ambos ciclos al 10 %? Se reutiliza el centro sin obra adicional, se renueva equipo al terminar el quinto año y se mantienen los costes directos de referencia. Se cobra mensualmente durante otros cinco años sin nuevo anticipo ni valor residual en el año diez.", "",
            "| Reposición sobre coste inicial del equipo | Inversión al año 5 | Ventas anuales necesarias | Frente al contrato inicial |",
            "|---|---:|---:|---:|"]
    for fraccion in (0, .5, .75, 1):
        ingreso = renovacion(p, r, fraccion)
        out.append(f"| {pct(fraccion)} | {fmt(p['equipo']*fraccion)} | {fmt(ingreso)} | {pct(ingreso/r['ingreso']-1)} |")
    limite = (r["ingreso"] - renovacion(p,r,0)) / (renovacion(p,r,1)-renovacion(p,r,0))
    out += ["", f"Si el segundo contrato mantiene la facturación anual de {fmt(r['ingreso'])} M, el máximo para renovar equipos en este ejercicio sería {fmt(limite*p['equipo'])} M, equivalente al {pct(limite)} del pedido inicial. Cada dólar de obra adicional en esa fecha reduce en un dólar ese presupuesto.", "",
            "El caso sin reposición es un límite teórico. La renovación sustituye al valor final de la primera tabla. No se suman ambos. Una nueva generación puede cambiar potencia, densidad y costes. Los resultados excluyen impuestos, estructura corporativa y capital circulante adicional.", "",
            "## Qué verificar en las siguientes publicaciones", "",
            "- Aceptación y fecha de cobro de cada fase. Conciliar ingresos diferidos y anticipos aplicados desde el mes 25.",
            "- Inversión final por MW, pagos a Dell y costes de adecuación para la siguiente generación.",
            "- Energía medida, cobertura efectiva, servicio de deuda por tramo y condiciones de renovación o reventa.", "",
            "## Fuentes", ""]
    nombres = ["Presentación inicial, páginas 4 y 5", "10-K de 2026, contrato y depreciación", "Financiación de Hardware 3",
               "Resultados del primer trimestre fiscal de 2027", "Contrato original y pedido de equipos", "10-Q archivado, tramos y coberturas"]
    out.extend(f"- [{titulo}]({url})" for titulo, url in zip(nombres, p["fuentes"], strict=True))
    out += ["", "[Análisis consolidado](ANALISIS_INTEGRADO.md) · [Financiación por proyecto](FINANCIACION_PROYECTOS.md)"]
    return "\n".join(out)


if __name__ == "__main__":
    print(informe(entradas()))
