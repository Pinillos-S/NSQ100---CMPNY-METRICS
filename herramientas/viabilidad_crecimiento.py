"""Contrasta la trayectoria intermedia con la evidencia disponible al corte."""
from math import isfinite

from herramientas.contraste_ejecucion import evidencia, referencia
from herramientas.escenarios_empresa import CAPTURA, DATOS, base, escenarios, fmt, leer, pct


def trayectoria(inicio, meta):
    if not all(type(x) in (float, int) and isfinite(x) and x > 0 for x in (inicio, meta)):
        raise ValueError("Ventas no válidas")
    factor = meta / inicio
    return {i: inicio * factor**(i/5) for i in range(1, 5)} | {5: meta}


def comparacion(pid, d, r, camino, diluido):
    ref = referencia(pid, d, r)
    if ref is None:
        return None
    nombre, importe = ref
    # Solo se resta una cifra explícita del mismo año. Nunca se suma la base.
    resto = camino[5] - float(importe) if pid == "WULF-JUSTIFIED" else None
    return nombre, importe, float(importe)/camino[5], float(importe)/diluido, resto


def contraste(tk, v, camino):
    if tk == "ELVA":
        return (f"Jamestown podría triplicar aproximadamente la capacidad tras el arranque previsto para el segundo trimestre de 2027. "
                f"La meta implica multiplicar ventas por {fmt(camino[5]/v, 2)}. Con capacidad exactamente triple, haría falta "
                f"un {pct(camino[5]/(3*v)-1)} más de ventas por unidad de capacidad que en el ejercicio base. "
                "Depende de utilización, precios y mezcla de productos. La producción inicial se orientaría a ElvaPulse.")
    if tk == "KRMN":
        return (f"La dirección planteó crecimiento orgánico a largo plazo del 20–25 %. Aplicar esas tasas cinco años a la base anualizada "
                f"daría entre {fmt(v*1.20**5)} y {fmt(v*1.25**5)} M. Incluso al 25 % faltarían {fmt(camino[5]-v*1.25**5)} M. "
                "Es una extrapolación sin adquisiciones. La base anualizada difiere de la guía de 755–760 M para 2026.")
    if tk == "WOLF":
        return (f"La guía del segundo trimestre fiscal de 2027 era de 155–175 M. La trayectoria uniforme para 2027 exige "
                f"{fmt(camino[1]/4)} M por trimestre en promedio. Un solo trimestre fiscal no determina el año natural. "
                "Además de acelerar las ventas, habría que recuperar el margen bruto y cubrir los costes financieros.")
    return None


def informe():
    datos, perfiles = leer(CAPTURA), leer(DATOS)
    if datos["fecha"] != "2027-01-01":
        raise ValueError("Revisar el horizonte de 2031 y las referencias fechadas")
    grupos, revisiones = evidencia(datos)
    if set(perfiles) != set(datos["empresas"]):
        raise ValueError("Perfiles y captura incompatibles")
    filas, escala, notas = [], [], []
    for tk, fila in sorted(datos["empresas"].items()):
        v = base(fila)
        perfil = perfiles[tk]
        casos = {nombre: resultado for nombre, *_, resultado in escenarios(tk, fila, datos["fecha"], perfil)[2]}
        meta = casos["Intermedio"]["ventas"]
        diluido = casos["Más acciones"]["ventas"]
        camino = trayectoria(v, meta)
        filas.append(f"| {tk} | {fmt(v)} | {fmt(camino[1])} | {fmt(camino[3])} | {fmt(meta)} | "
                     f"{pct(casos['Intermedio']['crecimiento'])} | {pct((meta/v)**0.25-1)} | {fmt(diluido)} |")
        notas += [f"### {tk}", ""]
        prueba = contraste(tk, v, camino)
        if prueba:
            notas += [f"{prueba} [Resultados del emisor]({perfil['fuente']})", ""]
        for p, f, d, r in grupos[tk]:
            pid = p["id"]
            rev = revisiones[pid]
            comp = comparacion(pid, d, r, camino, diluido)
            if comp:
                nombre, importe, peso, peso_d, resto = comp
                escala.append(f"| {pid} | {fmt(d['mw_it'], 0)} | {nombre} | {fmt(importe)} | "
                              f"{pct(peso)} | {pct(peso_d)} | {fmt(resto) if resto is not None else 'n/d'} |")
            notas += [f"**{pid}** · {p['evidencia']}", ""]
            if pid == "WULF-JUSTIFIED":
                notas += ["Si la renta proyectada se reconoce íntegramente como ventas consolidadas en cada año, el resto del negocio tendría que aportar lo siguiente. El modelo del proyecto precede al cierre de la deuda.", "",
                          "| Año | Meta de ventas | Renta proyectada | Resto necesario |", "|---|---:|---:|---:|"]
                for i in (1, 2, 5):
                    renta = d[f"renta_{2026+i}_m"]
                    notas.append(f"| {2026+i} | {fmt(camino[i])} | {fmt(renta)} | {fmt(camino[i]-float(renta))} |")
                notas.append("")
            if pid == "RIOT-CORSICANA":
                notas += [f"La primera fase de {fmt(d['fase1'],0)} MW supondría {fmt(r['fase1_m'])} M de renta anual a tarifa base una vez completa. "
                          "La tabla superior usa las tres fases, sin escaladas ni créditos contra rentas. No se agrega Rockdale.", ""]
            if pid == "IREN-HORIZON":
                notas += ["Los 200 MW abarcan las cuatro fases. La media del contrato no fija las ventas de 2031 y la primera fase ya puede estar incluida en la base.", ""]
            financiacion = rev["financiacion"]
            fuentes = [(p["publicacion"], p["seccion"], p["fuente"]), *f["fuentes"].values(), *rev.get("fuentes", [])]
            notas += [f"- Financiación · {financiacion[1] if financiacion else 'Sin importe del proyecto contrastado.'}",
                      f"- Calendario · {rev['plazo']}", f"- Comprobación · {p['confirmacion']}",
                      "- Fuentes · " + " · ".join(f"[{titulo}]({url})" for url, titulo in
                                                  {u:t for _,t,u in fuentes}.items()), ""]
    return "\n".join([
        f"# Viabilidad del crecimiento · {datos['fecha']}", "",
        "Ninguna de las siete empresas tiene acreditada aquí la totalidad de las ventas exigidas para 2031. Solo Justified permite contrastar una proyección fechada para ese año. La falta de desglose no equivale a ventas nulas.", "",
        "## Trayectoria de ventas exigida", "",
        "Millones de USD. El [escenario intermedio](ESCENARIOS_EMPRESA.md) fija el margen neto por empresa, PER 20 y una subida anual del precio del 10 %. La base es el ejercicio de ELVA o cuatro veces el trimestre de la captura. El saldo de WOLF es parcial.", "",
        "| Empresa | Base | 2027 | 2029 | 2031 | Tasa anual | Tasa 2028–31 si las ventas de 2027 se estancan | 2031 con más acciones |",
        "|---|---:|---:|---:|---:|---:|---:|---:|", *filas, "",
        "Los hitos intermedios suponen crecimiento compuesto uniforme. Si 2027 repite la base, quedan cuatro años para alcanzar la misma meta. La última columna cambia solo las acciones según la prueba de dilución anterior. Ninguna columna es una previsión.", "",
        "## Qué permiten medir los contratos", "",
        "| Proyecto | MW de TI previstos | Referencia | M USD anuales | Frente a meta 2031 | Con más acciones | Resto 2031 condicionado |",
        "|---|---:|---|---:|---:|---:|---:|", *escala, "",
        "Los porcentajes comparan magnitudes con las ventas totales exigidas, sin sumar la base ni atribuir ingresos incrementales. Las medias y las rentas a plena entrega no permiten restar un importe de 2031. Solo se calcula el resto cuando existe una proyección de ese año. Los MW no acreditan aceptación ni rentas.", "",
        "ELVA, KRMN, WOLF y el contrato de AMD en Rockdale carecen de un importe anual comparable en estas fichas. Se excluyen umbrales de compras, pedidos globales, anticipos y opciones. La financiación de una obra tampoco acredita el margen neto del grupo.", "",
        "## Comprobaciones por empresa", "", *notas,
        "[Detalle económico y exclusiones](CONTRASTE_EJECUCION.md) · [Hitos de ejecución](MATERIALIZACION_ANCLA.md)"])


if __name__ == "__main__":
    print(informe())
