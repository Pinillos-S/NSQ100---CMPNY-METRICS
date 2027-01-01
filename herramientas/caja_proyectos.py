"""Flujo de caja del proyecto y límites de las distribuciones a la matriz."""
from math import isfinite

from herramientas.contraste_ejecucion import evidencia
from herramientas.expectativas import CAPTURA, RAIZ, fmt, leer, pct
from herramientas.financiacion_proyectos import DATOS as FINANCIACION, PROYECTOS, calcular

DATOS = RAIZ / "datos/caja_proyectos.json"


def validar_cifras(fila):
    for campo, x in fila.items():
        if type(x) not in (int, float) or not isfinite(x) or x < 0 or (campo.endswith("_pct") and x > 100):
            raise ValueError(f"Importe o porcentaje inválido en {campo}")


def conciliar_publicado(calculo, publicado):
    # Las partidas anuales de los dos modelos se publican en millones enteros.
    if abs(calculo - publicado) > 1:
        raise ValueError("Descuadre superior al redondeo admitido")


def puente(f, raylan):
    validar_cifras(f)
    if raylan:
        disponible = f["disponible"]
        conciliar_publicado(f["renta"] - f["gastos"] - f["mantenimiento"], disponible)
        oferta = f["oferta"]
        conciliar_publicado(f["inicial"] - f["principal"] - oferta, f["final"])
    else:
        disponible = f["renta"] - f["obra"]
        oferta = 0
    servicio = f["interes"] + f["principal"]
    previo = disponible - servicio
    if raylan:
        conciliar_publicado(previo, f["antes_oferta"])
        previo = f["antes_oferta"]
    conciliar_publicado(previo - oferta, f["saldo"])
    return disponible, disponible / servicio if servicio else None


def tabla(perfil, raylan):
    filas = perfil["anual"]
    if [f["ano"] for f in filas] != list(range(2027, 2032)):
        raise ValueError("Revisar años de las proyecciones")
    out = ["| Año | Renta | Gastos y mantenimiento u obra | Caja antes de deuda | Interés neto | Principal | Antes de recompra | Recompra | Cobertura simple | Saldo publicado |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for i, f in enumerate(filas):
        disponible, ratio = puente(f, raylan)
        if raylan and i and f["inicial"] != filas[i-1]["final"]:
            raise ValueError("La deuda inicial no coincide con el cierre anterior")
        gasto = f["gastos"] + f["mantenimiento"] if raylan else f["obra"]
        cobertura = fmt(ratio, 2) + "×" if ratio is not None else "n/a"
        out.append(f"| {f['ano']} | {f['renta']} | {gasto} | {disponible} | {f['interes']} | "
                   f"{f['principal']} | {f.get('antes_oferta', '—')} | {f.get('oferta', '—')} | {cobertura} | {f['saldo']} |")
    return out


def detalle(pid, perfil, fin, d, r):
    validar_cifras({k: v for k, v in perfil.items() if k not in ('fuentes', 'anual', 'totales')})
    coste = calcular(pid, fin, d, r)["base"]
    if pid == "HUT-RIVER-BEND":
        t = perfil["totales"]
        puente(t, False)
        if t["principal"] != perfil["nominal_modelo"]:
            raise ValueError("Principal del modelo sin conciliar")
        return [
            "El modelo indicativo de abril (pág. 34) lleva la renta íntegra a resultado operativo y carga obra en 2027. Excluye intereses de construcción. La cobertura se calcula aquí por año y difiere de la métrica trimestral del emisor.", "",
            *tabla(perfil, False), "",
            f"En todo el modelo hasta 2042 se proyectan {fmt(t['renta'],0)} M de ingresos, menos {t['obra']} M de obra, {fmt(t['interes'],0)} M de intereses y {fmt(t['principal'],0)} M de principal. El saldo publicado es {fmt(t['saldo'],0)} M sin descontar. En 2027–2031 suma {sum(f['saldo'] for f in perfil['anual'])} M.",
            "", f"El bono definitivo fue de {fmt(fin['principal'],0)} M al {fmt(perfil['cupon_final_pct'],3)} %, frente a {fmt(perfil['nominal_modelo'],0)} M en el modelo. El principal comienza a pagarse en mayo de 2028. Verificar reservas y requisitos de distribución antes de atribuir efectivo a Hut 8."]
    if pid == "WULF-JUSTIFIED":
        filas = perfil["anual"]
        if filas[0]["inicial"] != d["principal_m"] or any(
                f["renta"] != d[f"renta_{f['ano']}_m"] for f in filas if f["ano"] in (2027, 2028, 2031)):
            raise ValueError("Raylan no cuadra con la ficha económica")
        ultimo = filas[-1]
        delta = ultimo["inicial"] * float(d["cupon_pct"] - d["tasa_modelo_pct"]) / 100
        previo = ultimo["antes_oferta"]
        return [
            "Modelo del 14 de diciembre anterior al cierre. Incluye mantenimiento y supone que los bonistas aceptan toda la oferta de recompra. El interés es neto de rendimientos y coberturas. El cero de 2027 no significa que el bono carezca de cupón.", "",
            *tabla(perfil, True), "",
            f"El documento proyectaba {ultimo['saldo']} M tras recompras en 2031, pero dejaba {fmt(ultimo['final'],0)} M de principal al cierre del año. El bono definitivo vence el 15 de diciembre de 2031. El modelo no demuestra cómo se pagaría o refinanciaría ese saldo.",
            "", f"**Prueba aislada del cupón.** El tipo pasó del {fmt(d['tasa_modelo_pct'],4)} % al {fmt(d['cupon_pct'],2)} %. Aplicar la diferencia durante un año al principal inicial de 2031 del modelo añade {fmt(delta)} M. Los {previo} M previos a recompras quedarían en {fmt(previo-delta)} M antes de recompras y del pago final. Se mantienen los demás supuestos para aislar el tipo. No es un calendario revisado.",
            "", "El contrato ajusta la amortización semestral por edificio y fija una cobertura objetivo de 1,35×, o 1,15× si Google o una filial pasa a ser arrendataria del proyecto correspondiente. La oferta parte del 50 % del excedente contractual, sujeta a reservas. Las distribuciones tienen restricciones."]
    if pid == "IREN-HORIZON":
        bonos = fin["bonos"] + fin["bonos_pendientes"]
        prestamo = fin["prestamo"] + fin["prestamo_pendiente"]
        return [
            f"El contrato equivale a {fmt(r['media_contrato'],0)} M anuales de media. El anticipo está incluido. En el trimestre de septiembre de 2026 la línea de alquiler de nube registró {d['alquiler_q_m']} M de ingresos y {d['coste_alquiler_q_m']} M de coste directo. La diferencia de {d['alquiler_q_m']-d['coste_alquiler_q_m']} M corresponde a la línea completa y no se atribuye a Horizon.",
            "", f"Con toda la financiación dispuesta y sin amortizar, los bonos de {fmt(bonos,0)} M al {fmt(perfil['tipo_bonos_pct'],2)} % costarían {fmt(bonos*perfil['tipo_bonos_pct']/100,2)} M anuales. El préstamo de {fmt(prestamo,0)} M paga SOFR más {fmt(perfil['diferencial_pct'],2)} puntos. Cada punto adicional sobre el saldo completo equivale a {fmt(prestamo/100,2)} M al año antes de coberturas.",
            "", f"Durante el periodo de disponibilidad se cobra un {fmt(perfil['comision_pct'],2)} % anual sobre el préstamo no dispuesto. Faltan costes exclusivos de energía, reposición de GPU, liquidación de coberturas y principal por tramo. No se calcula caja distribuible."]
    if pid == "RIOT-CORSICANA":
        noi = perfil["renta_media"] * perfil["margen_pct"]/100
        return [
            f"Sobre {fmt(perfil['renta_media'],0)} M de renta media anual a plena entrega con escaladas, un margen operativo del {perfil['margen_pct']} % implica unos {fmt(noi,0)} M antes de créditos al cliente. El cociente sobre {fmt(coste,0)} M de coste directo es {pct(noi/coste)}. Es una relación bruta entre resultado operativo y coste, sin ajuste temporal.",
            "", f"Con deuda faltaría restar intereses y principal. Por la vía alternativa, se reducirían las rentas para devolver hasta {fmt(r['tope_m'],0)} M de módulos más intereses al {fin['interes_pct']} % anual según entregas. No se cargan ambas vías sobre los mismos módulos. Faltan calendario definitivo y mantenimiento a cargo del propietario."]
    return [
        f"Para {fmt(r['firme'],0)} MW, RIOT estima medias anuales de {perfil['renta_media']} M de renta y {perfil['noi_medio']} M de resultado operativo en el plazo inicial. Sobre {fmt(coste,0)} M de inversión, el resultado operativo medio representa un {pct(perfil['noi_medio']/coste)} antes de financiación.",
        "", "La renta contable se distribuye linealmente. Faltan cobros efectivos, mantenimiento extraordinario y servicio del préstamo. Se excluyen opciones, reembolsos de acondicionamiento y contratos de otros clientes."]


def informe(perfiles, captura, financiacion):
    if set(perfiles) != set(PROYECTOS) or captura["fecha"] != "2027-01-01":
        raise ValueError("Revisar cobertura y fecha")
    grupos, _ = evidencia(captura)
    fichas = {p["id"]: (f, d, r) for grupo in grupos.values() for p, f, d, r in grupo}
    out = ["# Caja tras el servicio de la deuda · 1 de enero de 2027", "",
           "Solo River Bend y Justified publicaron en las fuentes revisadas un modelo anual que llega al saldo tras amortizaciones. Ninguna de las cinco fichas acredita una distribución a los accionistas. Todas las cifras monetarias están en millones de USD.", "",
           "La cobertura simple divide la caja antes de deuda entre intereses netos y principal ordinario del año. No mide el cumplimiento de los contratos ni incorpora la refinanciación al vencimiento. Se conservan las cifras publicadas con diferencias de redondeo de hasta un millón por conciliación. Los saldos son proyecciones del proyecto, previas a posibles reservas, impuestos y gastos de la matriz.", ""]
    for pid, perfil in perfiles.items():
        tk = pid.split("-")[0]
        prefijo = f"https://www.sec.gov/Archives/edgar/data/{captura['empresas'][tk]['cik']}/"
        if not perfil["fuentes"] or not all(url.startswith(prefijo) for url in perfil["fuentes"]):
            raise ValueError(f"Revisar fuentes de {pid}")
        ficha, d, r = fichas[pid]
        out += [f"## {pid}", "", *detalle(pid, perfil, financiacion[pid], d, r), ""]
        fuentes = [f"[SEC {i}]({url})" for i, url in enumerate(perfil["fuentes"], 1)]
        if pid == "IREN-HORIZON":
            fuentes.append(f"[10-Q archivado]({ficha['fuentes']['detalle'][2]})")
        out += [" · ".join(fuentes), ""]
    out.append("[Costes y financiación](FINANCIACION_PROYECTOS.md) · [Exposición económica](EXPOSICION_ECONOMICA.md)")
    return "\n".join(out)


if __name__ == "__main__":
    print(informe(leer(DATOS), leer(CAPTURA), leer(FINANCIACION)))
