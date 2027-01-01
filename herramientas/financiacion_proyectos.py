"""Conciliación de fuentes de capital por proyecto, sin modificar los monitores."""
from math import isfinite

from herramientas.contraste_ejecucion import evidencia
from herramientas.expectativas import CAPTURA, RAIZ, conciliar, fmt, leer, pct
from herramientas.liquidez import emision

DATOS = RAIZ / "datos/financiacion_proyectos.json"
PROYECTOS = ("IREN-HORIZON", "HUT-RIVER-BEND", "WULF-JUSTIFIED",
             "RIOT-CORSICANA", "RIOT-ROCKDALE-AMD")


def calcular(pid, f, d, r):
    for campo, valor in f.items():
        if campo == "fuentes":
            continue
        for x in valor if isinstance(valor, list) else [valor]:
            if type(x) not in (int, float) or not isfinite(x) or x < 0 or (campo.endswith("_pct") and not 0 < x <= 100):
                raise ValueError(f"{pid} · {campo} inválido")
    if pid == "IREN-HORIZON":
        fondos = f["prestamo"] + f["bonos"]
        pendientes = f["prestamo_pendiente"] + f["bonos_pendientes"]
        if (fondos + pendientes != d["financiacion_gpu_m"] or f["retenido"] > f["bonos"]
                or f["liberado_octubre"] > f["retenido"] or f["dispuesto_octubre"] > f["prestamo_pendiente"]):
            raise ValueError("Revisar tramos de Horizon")
        retenido = f["retenido"] - f["liberado_octubre"]
        emitido = fondos + f["dispuesto_octubre"]
        return dict(base=float(d["equipo_m"]), septiembre=fondos, emitido=emitido,
                    liberado=emitido-retenido, retenido=retenido, pendiente=pendientes-f["dispuesto_octubre"])
    if pid == "HUT-RIVER-BEND":
        if f["gastos"] >= f["principal"]:
            raise ValueError("Gastos incompatibles con la emisión")
        return dict(base=f["principal"]*100/f["ltc_pct"], neto=f["principal"]-f["gastos"])
    if pid == "WULF-JUSTIFIED":
        bruto = float(d["principal_m"]) * f["precio_pct"]/100
        return dict(base=f["obra"], bruto=bruto, descuento=float(d["principal_m"])-bruto)
    if pid == "RIOT-CORSICANA":
        tasas = f["ltc_pct"]
        if not tasas or tasas != sorted(set(tasas)):
            raise ValueError("Revisar alternativas de deuda")
        obra = float(d["mw_it"]) * f["obra_mw"]
        coste = obra + float(r["tope_m"])
        return dict(base=coste, obra=obra, alternativas=[(t, coste*t/100, coste*(100-t)/100) for t in tasas])
    if pid == "RIOT-ROCKDALE-AMD":
        return dict(base=f["inversion"])
    raise ValueError("Proyecto desconocido")


def detalle(pid, f, d, r, c, precio, acciones):
    if pid == "IREN-HORIZON":
        return [
            f"El pedido de Dell de unos {fmt(c['base'])} M cubre GPU y equipos auxiliares. Falta el coste completo de los centros. El anticipo pactado con Microsoft de {fmt(r['anticipo_incluido'])} M está dentro del contrato y se cobra por tramos. No se trata como efectivo íntegramente recibido.",
            f"Al 30 de septiembre se habían dispuesto o emitido {fmt(c['septiembre'])} M, de los que {fmt(f['retenido'])} M seguían bloqueados. El 1 de octubre se liberaron {fmt(f['liberado_octubre'])} M y se dispusieron otros {fmt(f['dispuesto_octubre'])} M del préstamo. Solo la segunda operación aumenta la financiación captada.",
            f"Reconstrucción al 1 de octubre de 2026 sobre {fmt(d['financiacion_gpu_m'])} M comprometidos. Los {fmt(c['emitido'])} M captados se dividen en {fmt(c['liberado'])} M fuera de la cuenta restringida y {fmt(c['retenido'])} M aún retenidos. Quedan {fmt(c['pendiente'])} M sujetos a disposición o emisión. Son importes acumulados antes de amortizaciones y pagos a proveedores.",
            "La garantía de la matriz es limitada. Si Microsoft rechaza o cancela un tramo, importa lo recuperado al revender o recolocar las GPU. Verificar aceptaciones, anticipos cobrados y liberaciones posteriores. No se atribuye a Horizon la necesidad de financiación de toda IREN."]
    if pid == "HUT-RIVER-BEND":
        return [
            f"El bono de {fmt(f['principal'])} M se emitió a la par. Tras {fmt(f['gastos'])} M de costes de emisión quedan {fmt(c['neto'])} M antes de reservas y reembolsos. El coste implícito de {fmt(c['base'])} M resulta de dividir el nominal por el {fmt(f['ltc_pct'])} % aproximado de financiación sobre coste.",
            f"Hut 8 indicó que el proyecto estaba financiado y preveía recuperar {fmt(f['reintegro_previsto'])} M de capital previo sin aportar más. El bono carece de recurso a la matriz. No se suma el reintegro previsto a la caja ni se interpreta el resto del coste como dinero pendiente. Verificar fondos restringidos de River Bend por separado de Beacon Point."]
    if pid == "WULF-JUSTIFIED":
        return [
            f"Presupuesto de obra de {fmt(c['base'])} M con contingencia, sin intereses, reserva de deuda, pagos por respaldo ni comisiones. El bono de {fmt(d['principal_m'])} M al {fmt(f['precio_pct'])} % del nominal aportó {fmt(c['bruto'],2)} M brutos, con {fmt(c['descuento'],2)} M de descuento.",
            f"El respaldo de Google contempla pagos de hasta {fmt(f['limite_csa'],2)} M. No se descuentan todos al cierre. La diferencia entre fondos brutos y presupuesto de obra no demuestra un excedente.",
            "El 28 de diciembre TeraWulf comunicó que cubrió el capital propio con recursos existentes, incluidas inversiones anteriores. Garantiza la terminación y determinados pagos del respaldo si faltan fondos. Revisar el precio máximo de construcción y las reservas antes de estimar aportaciones adicionales."]
    if pid == "RIOT-CORSICANA":
        lineas = ["| Deuda sobre coste | Deuda ilustrativa | Aporte de RIOT | Pérdida de participación si emite por el 25 % del aporte |",
                  "|---:|---:|---:|---:|"]
        for tasa, deuda, aporte in c["alternativas"]:
            _, perdida = emision(aporte, precio, acciones)
            lineas.append(f"| {fmt(tasa,0)} % | {fmt(deuda)} | {fmt(aporte)} | {pct(perdida)} |")
        return [
            f"Para {fmt(d['mw_it'],0)} MW efectivos, las obras de emplazamiento a {fmt(f['obra_mw'])} M por MW supondrían {fmt(c['obra'])} M. Los módulos añadirían hasta {fmt(r['tope_m'])} M. Se excluyen reservas, descuentos de emisión y comisiones.",
            "Vía A · Si la deuda cubriera las siguientes proporciones del coste directo, el resto sería capital del promotor. Las cifras proceden de una simulación sobre costes sin redondear. No se presupone que los préstamos estén cerrados.",
            "\n".join(lineas),
            f"Vía B · En ausencia de financiación en las condiciones previstas, los reembolsos se compensan con créditos contra rentas al {fmt(f['interes_pct'])} % anual. Los {fmt(c['obra'])} M de emplazamiento seguirían requiriendo caja o deuda. Son vías alternativas. Comprobar qué vía se formaliza y qué MW se aceptan antes de asignar pagos."]
    return [
        f"La presentación de noviembre asocia {fmt(c['base'])} M de inversión al contrato de AMD por {fmt(r['firme'],0)} MW, de los que {fmt(d['entregados_mw'],0)} MW constaban entregados en septiembre. Menciona un préstamo de {fmt(f['prestamo_previsto'])} M y un tramo diferido. Verificar cierre, disposiciones y destino antes de computar efectivo.",
        "Se excluyen opciones, el contrato de otro cliente por 191 MW y la financiación de Corsicana. No se infiere un excedente ni una aportación pendiente de la diferencia entre préstamo previsto y gasto."]


def informe(perfiles, captura):
    if set(perfiles) != set(PROYECTOS) or captura["fecha"] != "2027-01-01":
        raise ValueError("Revisar cobertura o captura")
    grupos, _ = evidencia(captura)
    fichas = {p["id"]: (f, d, r) for grupo in grupos.values() for p, f, d, r in grupo}
    filas, notas = [], []
    for pid in PROYECTOS:
        tk = pid.split("-")[0]
        fila, perfil = captura["empresas"][tk], perfiles[pid]
        prefijo = f"https://www.sec.gov/Archives/edgar/data/{fila['cik']}/"
        if not perfil["fuentes"] or not all(url.startswith(prefijo) for url in perfil["fuentes"]):
            raise ValueError(f"Revisar fuentes de {pid}")
        ficha, d, r = fichas[pid]
        c = calcular(pid, perfil, d, r)
        _, saldo = conciliar(tk, fila, captura["fecha"])
        precio, acciones = fila["precio_usd"], saldo["total"]
        extra = c["base"] * 0.10
        nuevas, perdida = emision(extra, precio, acciones)
        filas.append(f"| {pid} | {fmt(c['base'])} | {fmt(extra)} | {fmt(extra/4,2)} | {fmt(nuevas,2)} | {fmt(perdida*100,2)} % |")
        notas += [f"## {pid}", ""]
        for parrafo in detalle(pid, perfil, d, r, c, precio, acciones):
            notas.extend([parrafo, ""])
        urls = dict.fromkeys(perfil["fuentes"] + [url for _, _, url in ficha["fuentes"].values() if url.startswith(prefijo)])
        if pid == "IREN-HORIZON":
            urls[ficha["fuentes"]["detalle"][2]] = "10-Q archivado · GPU Financing 1.0"
        notas += [" · ".join(f"[{titulo or 'SEC ' + str(i)}]({url})" for i, (url, titulo) in enumerate(urls.items(), 1)), ""]
    return "\n".join([
        "# Financiación por proyecto · 1 de enero de 2027", "",
        "River Bend y Justified comunicaron cobertura de capital al cierre, con garantías diferentes. Horizon permite seguir los desembolsos por tramo. En RIOT se separan dos contratos y las opciones de financiación de Corsicana. Importes en millones de USD.", "",
        "Se usan las últimas fechas verificadas que se indican en cada ficha. Los importes corresponden al proyecto completo o a la partida descrita. Sin pagos acumulados y saldos por obra no se puede calcular cuánto falta por gastar. Los fondos emitidos no equivalen a caja libre.", "",
        *notas, "## Sensibilidad a un sobrecoste", "",
        "Ejercicio independiente por proyecto. Si la matriz absorbiera un sobrecoste del 10 % sobre la base indicada y emitiera acciones por una cuarta parte de ese aumento, ¿cuánto se reduciría la participación de quien no suscribiera?", "",
        "| Proyecto | Base de coste | Sobrecoste | Emisión | Acciones nuevas (millones) | Pérdida relativa |",
        "|---|---:|---:|---:|---:|---:|", *filas, "",
        "Bases distintas según la ficha. No sumar ni ordenar por riesgo. La prueba de sobrecoste es independiente de las alternativas de Corsicana y de la [cobertura de caja](LIQUIDEZ.md). No implica una obligación jurídica ni una emisión prevista.", "",
        "Ambas pruebas usan los [precios y saldos conciliados](EXPECTATIVAS.md) sin descuentos ni comisiones. Pérdida relativa = acciones nuevas / acciones tras la emisión. No se presupone cómo se financiaría el resto."])


if __name__ == "__main__":
    print(informe(leer(DATOS), leer(CAPTURA)))
