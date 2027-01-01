"""Cruce del escenario de valoración con la evidencia de proyectos a la fecha de captura."""
from datetime import date

from herramientas.expectativas import CAPTURA, RAIZ, base, calcular, conciliar, pct, validar
from herramientas.exposicion_economica import fichas, fmt
from herramientas.materializacion_ancla import vigentes
from herramientas.radar_anclas import leer
from herramientas.relaciones_ancla import seleccionar


def referencia(pid, d, r):
    # Magnitudes anuales, nunca acumulados, anticipos ni el umbral de warrants.
    if pid == "WULF-JUSTIFIED":
        return "Renta proyectada 2031", d["renta_2031_m"]
    if pid == "HUT-RIVER-BEND":
        return "Media simple a 15 años", r["anual"]
    if pid == "RIOT-CORSICANA":
        return "Renta base a plena entrega", r["anual"]
    if pid == "IREN-HORIZON":
        return "Media simple a 5 años", r["media_contrato"]
    return None


def evidencia(captura):
    corte = date.fromisoformat(captura["fecha"])
    proyectos = leer(RAIZ/"datos/relaciones_ancla.json")
    validar(captura, proyectos)
    activos = leer(RAIZ/"datos/registro_clasificacion.json")["activos"]
    universo = seleccionar(proyectos, activos, corte)
    revisiones = vigentes(leer(RAIZ/"datos/materializacion_ancla.json"), proyectos, corte)
    exposiciones = leer(RAIZ/"datos/exposicion_economica.json")
    grupos = {}
    for f, (p, _), d, r in fichas(exposiciones, [], corte, universo):
        grupos.setdefault(p["ticker"], []).append((p, f, d, r))
    if sum(map(len, grupos.values())) != len(universo):
        raise ValueError("Hay proyectos sin ficha económica")
    return grupos, revisiones


def informe():
    captura = leer(CAPTURA)
    corte = date.fromisoformat(captura["fecha"])
    grupos, revisiones = evidencia(captura)
    out = [f"# Ventas requeridas y ejecución de proyectos · {corte}", "",
           "El escenario central requiere que el precio por acción crezca un 10 % anual en cinco años con PER final de 20 y margen neto del 10 %. Las ventas se expresan en millones de USD. El segundo escenario aumenta las acciones un 5 % cada año.", "",
           "## Exigencia por empresa", "",
           "| Empresa | Ventas de referencia | Ventas año 5 | Aumento necesario | Crecimiento anual | Ventas año 5 con dilución |",
           "|---|---:|---:|---:|---:|---:|"]
    escalas, notas = [], []
    for tk, fila in sorted(captura["empresas"].items()):
        v = base(fila)
        c, _ = conciliar(tk, fila, captura["fecha"])
        central = calcular(c, v)
        objetivo = central["ventas"]
        diluido = calcular(c, v, dilucion=.05)["ventas"]
        out.append(f"| {tk} | {fmt(v)} | {fmt(objetivo)} | {fmt(objetivo-v)} | {pct(central['crecimiento'])} | {fmt(diluido)} |")
        notas += ["", f"### {tk}", ""]
        for p, f, d, r in grupos[tk]:
            pid = p["id"]
            rev = revisiones[pid]
            ref = referencia(pid, d, r)
            if ref:
                etiqueta, importe = ref
                escalas.append(f"| {pid} | {etiqueta} | {fmt(importe)} | {pct(float(importe)/objetivo)} |")
            notas.append(f"- **{pid}** · {p['limite']}")
            for campo, titulo in [("financiacion", "Financiación"), ("ejecucion", "Avance"), ("dilucion", "Dilución")]:
                if rev[campo]:
                    notas.append(f"  - {titulo}. {rev[campo][1]}")
            if not rev["financiacion"]:
                notas.append("  - Financiación del proyecto sin cuantificar.")
            if pid == "RIOT-CORSICANA":
                notas.append(f"  - Solo la fase 1 supondría {fmt(r['fase1_m'])} M al año a tarifa base. El tope acumulado de reembolsos por módulos es de {fmt(r['tope_m'])} M.")
            if pid == "WULF-JUSTIFIED":
                notas.append(f"  - El modelo de Raylan precede al cierre de la emisión. El cupón sobre el principal inicial supone {fmt(r['cupon_anual'])} M anuales antes de amortizaciones.")
            notas.append(f"  - Pendiente. {p['confirmacion']}")
            fuentes = [(p["publicacion"], p["seccion"], p["fuente"]), *f["fuentes"].values(), *rev.get("fuentes", [])]
            notas.append("  - " + " · ".join(f"[{titulo}]({url})" for url, titulo in
                         {u:t for _,t,u in fuentes}.items()))
    out += ["", "## Escala de los proyectos con referencia anual", "",
            "| Proyecto | Referencia | Importe anual | Respecto a las ventas del año 5 |",
            "|---|---|---:|---:|", *escalas, "",
            "El denominador es el objetivo de ventas de toda la empresa. No es el aumento necesario. Las referencias pueden solaparse con las ventas iniciales y vencen en fechas distintas. No se suman a la base ni se interpretan como ventas aseguradas del quinto año.", "",
            "Solo Justified aporta aquí una proyección específica para 2031. En Horizon y River Bend se compara el contrato original repartido por años. En Corsicana se supone la entrega completa sin escaladas ni créditos contra rentas.", "",
            "ELVA, WOLF y KRMN carecen de ventas anuales atribuibles suficientes para este cociente. El umbral de compras de Amazon, los anticipos de ingeniería de Micron y los pedidos totales de Karman no pueden sustituirlas.", "",
            "## Qué falta por demostrar", "",
            "Estas fichas no bastan para afirmar que se alcanzarán las ventas y el margen exigidos. Faltan, según el caso, ventas del resto del negocio, calendario de reconocimiento, financiación o costes por fase. Un dato ausente no equivale a cero.", *notas,
            "", "## Sin comparación bursátil", ""]
    out.extend(f"- **{tk}** · {motivo}" for tk, motivo in sorted(captura["excluidas"].items()))
    out += ["", "[Precios y acciones](EXPECTATIVAS.md) · [Cálculos económicos](EXPOSICION_ECONOMICA.md) · [Hitos pendientes](MATERIALIZACION_ANCLA.md)",
            "", "La base de ELVA es el ejercicio fiscal 2026. Para las demás empresas se multiplica el trimestre por cuatro. La capitalización de WOLF es una estimación parcial posterior a la emisión a Micron."]
    return "\n".join(out)


if __name__ == "__main__":
    print(informe())
