"""Sensibilidad inversa por emisor. No escribe en el registro de hipótesis."""
import math

from herramientas.expectativas import CAPTURA, RAIZ, base, calcular, conciliar, fmt, leer, pct

DATOS = RAIZ / "datos/escenarios_empresa.json"


def positivo(x):
    return type(x) in (float, int) and math.isfinite(x) and x > 0


def escenarios(tk, fila, fecha, perfil):
    capital, saldo = conciliar(tk, fila, fecha)
    ventas = base(fila)
    margenes = perfil["margenes_pct"]
    if (not saldo or len(margenes) != 3 or not all(positivo(x) for x in margenes)
            or not 0 < margenes[0] < margenes[1] < margenes[2] <= 100
            or not perfil["fuente"].startswith(f"https://www.sec.gov/Archives/edgar/data/{fila['cik']}/")
            or not all(perfil[k].strip() for k in ("hecho", "tesis"))):
        raise ValueError(f"Perfil inválido de {tk}")
    if ("warrants" in perfil) == ("referencia_m" in perfil):
        raise ValueError("Se requiere una sola vía de aumento de acciones")
    if "warrants" in perfil:
        nuevas = perfil["warrants"]
        if type(nuevas) is not int or nuevas <= 0:
            raise ValueError("Cantidad de warrants inválida")
        prueba = f"Ejercicio de {fmt(nuevas, 0)} warrants"
    else:
        referencia = perfil["referencia_m"]
        if not positivo(referencia):
            raise ValueError("Referencia de financiación inválida")
        importe = referencia * 0.10
        nuevas = importe * 1e6 / fila["precio_usd"]
        prueba = f"Emisión de {fmt(importe)} M a {fmt(fila['precio_usd'], 2)} USD"
    aumento = nuevas / saldo["total"]
    anual = (1 + aumento)**0.2 - 1
    filas = []
    for nombre, margen, per, tasa in (
        ("Común", 10, 20, 0),
        ("Margen bajo", margenes[0], 20, 0),
        ("Intermedio", margenes[1], 20, 0),
        ("Margen alto", margenes[2], 20, 0),
        ("Más acciones", margenes[1], 20, anual),
        ("PER menor", margenes[1], 15, 0),
        ("PER mayor", margenes[1], 25, 0),
    ):
        r = calcular(capital, ventas, margen=margen/100, per=per, dilucion=tasa)
        filas.append((nombre, margen, per, aumento if tasa else 0, r))
    return saldo, prueba, filas


def informe(datos, perfiles):
    if set(datos["empresas"]) != set(perfiles):
        raise ValueError("Cobertura distinta de la captura")
    out = [f"# Escenarios por empresa · {datos['fecha']}", "",
           "¿Cuánto tendrían que crecer las ventas para que el precio por acción subiera un 10 % anual durante cinco años, sin dividendos?", "",
           "Crecimiento anual compuesto de ventas. La primera columna reproduce el [caso común](EXPECTATIVAS.md) con margen neto del 10 % y PER 20. Las tres siguientes solo cambian el margen. La última añade acciones al caso intermedio.", "",
           "| Empresa | Común | Margen bajo | Intermedio | Margen alto | Intermedio con más acciones |",
           "|---|---:|---:|---:|---:|---:|"]
    detalle = []
    for tk, fila in sorted(datos["empresas"].items()):
        p = perfiles[tk]
        saldo, prueba, filas = escenarios(tk, fila, datos["fecha"], p)
        out.append(f"| {tk} | " + " | ".join(pct(r["crecimiento"]) for *_, r in filas[:5]) + " |")
        detalle += [f"## {tk}", "", f"**Datos publicados** · {p['hecho']} [Documento SEC]({p['fuente']})", "",
                    f"**Supuestos** · {p['tesis']}", "",
                    f"**Prueba de dilución** · {prueba} sobre [un saldo de {fmt(saldo['total'], 0)} acciones]({saldo['fuente']}). Ventas iniciales de {fmt(base(fila))} M.", "",
                    "| Caso | Margen neto | PER | Aumento acumulado de acciones | Beneficio año 5 | Ventas año 5 | Crecimiento anual |",
                    "|---|---:|---:|---:|---:|---:|---:|"]
        for nombre, margen, per, aumento, r in filas:
            detalle.append(f"| {nombre} | {pct(margen/100)} | {per} | {pct(aumento)} | "
                           f"{fmt(r['beneficio'])} | {fmt(r['ventas'])} | {pct(r['crecimiento'])} |")
        detalle.append("")
    out += ["", "## Cómo interpretar las pruebas", "",
            "Importes en millones de USD. Ventas iniciales del ejercicio de ELVA o del último trimestre de la captura multiplicado por cuatro. La mezcla de negocios puede cambiar. Consulta el [contraste de proyectos](CONTRASTE_EJECUCION.md) para evaluar la escala sin sumar rentas a las ventas iniciales.", "",
            "Ventas necesarias = capitalización conciliada × 1,10⁵ × (1 + aumento acumulado de acciones) / (PER × margen neto en tanto por uno). Las filas de PER varían solo el múltiplo del caso intermedio en ±25 %. Los márgenes son pruebas de sensibilidad sin probabilidades asignadas. Si el beneficio final es nulo o negativo, el PER deja de ser aplicable.", "",
            "Para WOLF y ELVA se prueba el ejercicio máximo de los warrants indicados sin atribuirles ingresos de caja ni dar por cumplidas las condiciones. Para los demás se simula una ampliación puntual al precio de la captura por el 10 % del importe de referencia indicado en cada ficha. Esa fracción es arbitraria y permite comparar el efecto mecánico de emitir acciones. No mide un déficit de financiación ni presupone que haya que financiar dos veces deuda ya colocada. Se mantiene el margen constante, sin modelar el uso de los fondos.", "",
            "Los saldos son históricos y el de WOLF es parcial. Los escenarios no constituyen previsiones ni precios objetivo.", "", *detalle,
            "## Sin cálculo", ""]
    out.extend(f"- {tk} · {causa}" for tk, causa in sorted(datos["excluidas"].items()))
    return "\n".join(out)


if __name__ == "__main__":
    print(informe(leer(CAPTURA), leer(DATOS)))
