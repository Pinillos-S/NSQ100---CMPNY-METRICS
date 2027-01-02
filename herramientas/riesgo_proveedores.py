"""Rentabilidad de mezclas explícitas y umbrales de equilibrio sin estimar frecuencias."""
from math import isfinite
from herramientas import liquidez_proveedores as l
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

ep = l.ep
SALIDA = RAIZ / "informes/RIESGO_PROVEEDORES.md"


def terminales(casos, acciones_m, nuevas):
    if not isfinite(acciones_m) or not isfinite(nuevas) or acciones_m <= 0 or nuevas < 0:
        raise ValueError("Revisar base de acciones")
    # El escenario original ya contempla emisión acumulada. Solo elevar el mínimo.
    return tuple(0 if c["futuro"] is None else
                 c["futuro"]*c["acciones"]/max(c["acciones"], acciones_m+nuevas) for c in casos)


def mezcla(valores, precio, adverso, favorable):
    if (not all(isfinite(x) and x >= 0 for x in (*valores, precio, adverso, favorable))
            or precio == 0 or adverso+favorable > 1):
        raise ValueError("Valores o pesos inválidos")
    a, c, f = valores
    medio = a*adverso + c*(1-adverso-favorable) + f*favorable
    return medio, 100*((medio/precio)**0.2-1)


def umbral(valores, objetivo, adverso):
    a, c, f = valores
    if not (0 <= adverso <= 1 and 0 <= a <= c < f and objetivo > 0
            and all(isfinite(v) for v in (*valores, objetivo))):
        raise ValueError("Revisar orden de escenarios, objetivo y peso")
    minimo = max(0, (objetivo-a*adverso-c*(1-adverso))/(f-c))
    if minimo > 1-adverso+1e-12:
        return None
    return min(minimo, 1-adverso)


def pesos(p):
    return "inviable" if p is None else fmt(100*p)+" %"


def informe(datos, mercado, escenarios):
    base = ep.calcular(escenarios, mercado)
    flujos = l.calcular(datos, mercado)
    tasa = escenarios["descuento_pct"]
    tabla, limites, sensibilidad = [], [], []
    for t, casos in base.items():
        x = mercado["empresas"][t]
        precio = x["precio"]
        meta = precio*(1+tasa/100)**5
        acciones = x["acciones"]/1e6
        def ajustar(serie, descuento):
            nuevas, _ = l.emision(x, l.brecha(serie), descuento)
            return terminales(casos, acciones, nuevas)
        v = ajustar(flujos[t][1], 20)
        cifras = " | ".join(fmt(z) for z in v)
        tabla.append(f"| {t} | {fmt(precio)} | {cifras} | {fmt(meta)} | {fmt(mezcla(v, precio, 0, 0)[1])} % |")
        rangos = " | ".join(pesos(umbral(v, meta, a)) for a in (0, .25, .50))
        limites.append(f"| {t} | {rangos} |")
        pruebas = [terminales(casos, acciones, 0), v, ajustar(flujos[t][2], 40)]
        extremos = " | ".join(pesos(umbral(p, meta, .25)) for p in pruebas)
        sensibilidad.append(f"| {t} | {extremos} |")
    return "\n".join([
        "# Riesgo de ejecución y financiación por acción · 02/01/2027", "",
        "**No hay frecuencias calibradas para asignar probabilidades a 2031.** "
        "Este informe calcula qué peso mínimo del caso favorable permitiría alcanzar la exigencia de rentabilidad. "
        "Una cifra baja puede deberse a un escenario extremo muy optimista. No indica que sea probable.", "",
        "## Cuánto quedaría por acción", "",
        f"Importes en USD. Meta de 2031 para obtener un {fmt(tasa)} % anual compuesto desde el 31/12/2026 sin dividendos. "
        "Se aplica la [brecha de financiación de referencia](LIQUIDEZ_PROVEEDORES.md) cubierta con acciones al 80 % del precio. "
        "El total de acciones es el mayor entre el de cada [escenario original](ESCENARIOS_PROVEEDORES.md) "
        "y el inicial más la emisión necesaria. Solo se incorpora el exceso para evitar duplicidades. "
        "Si la emisión original era para otros fines, esta simplificación puede subestimar la dilución.", "",
        "| Empresa | Cierre | Adverso | Central | Favorable | Meta 2031 | Retorno anual central |",
        "|---|---:|---:|---:|---:|---:|---:|", *tabla, "",
        "Cuando el PER no permite valorar pérdidas se fuerza recuperación cero como estrés. "
        "No equivale a una tasación de liquidación. Se mantienen ventas, márgenes y múltiplos al variar la financiación. "
        "La disponibilidad de capital no está garantizada.", "",
        "## Peso favorable mínimo sobre el total", "",
        "Cada columna fija un peso adverso hipotético. El caso central absorbe el resto tras descontar ambos extremos. "
        "Inviable significa que ni asignando al favorable todo el peso restante se iguala la meta. "
        "Los porcentajes se redondean solo para mostrarlos.", "",
        "| Empresa | Adverso 0 % | Adverso 25 % | Adverso 50 % |", "|---|---:|---:|---:|", *limites, "",
        "Si A, C y F son los precios terminales y a es el peso adverso, el mínimo es "
        "máx(0, (meta − a·A − (1−a)·C) / (F−C)), siempre que no exceda 1−a. "
        "La función `mezcla` calcula la media ponderada terminal y la tasa anual equivalente de esa media. "
        "Esta tasa no es la media de los rendimientos anuales de los tres escenarios.", "",
        "## Sensibilidad al acceso a capital", "",
        "Peso adverso fijo del 25 % solo como prueba. Se compara la dilución original con la financiación de referencia "
        "y con inversión al 150 % del ritmo histórico y acciones emitidas al 60 % del cierre.", "",
        "| Empresa | Emisión original | Referencia | Mayor inversión y descuento |", "|---|---:|---:|---:|",
        *sensibilidad, "",
        "**AAOI** presenta la mayor variación entre columnas. El umbral aumenta cuando la inversión exige nuevas acciones. "
        "La [convocatoria de accionistas](AUDITORIA_AAOI.md) muestra que esa capacidad no estaba garantizada. "
        "**TSSI** conserva el caso central por encima de la meta, pero el riesgo de concentración se mantiene. "
        "**SUPX** tiene un umbral bajo por el amplio salto entre sus casos central y favorable. "
        "Su [auditoría](AUDITORIA_SUPX.md) no acredita la conversión completa de los pedidos en efectivo.", "",
        "## Cuándo se podrán asignar probabilidades", "",
        "1. Fijar antes del resultado horizonte, fuente, universo, definición de éxito y regla de clasificación. "
        "Para contrastar el retorno por acción se usarán los puntos medios entre los tres precios terminales de referencia, "
        "con empate asignado al intervalo inferior. Ajustar desdoblamientos y documentar exclusiones de bolsa y adquisiciones.",
        "2. Guardar la previsión original y registrar una sola observación por empresa y horizonte. "
        "Separar cumplimiento comercial y bursátil. No usar previsiones revisadas como ensayos nuevos.",
        "3. Comparar por orden temporal con una referencia de frecuencias históricas disponible en cada fecha. "
        "Medir calibración por intervalos y error de Brier multiclase fuera de muestra, agrupando dependencias por empresa y ciclo.",
        "4. Publicar las ponderaciones solo si la mejora sobre la referencia se sostiene fuera de muestra, con intervalo "
        "del 95 % del diferencial de error por bloques completamente favorable y estabilidad entre periodos. "
        "Si faltan resultados maduros o bloques independientes, mantener la abstención.", "",
        "Los [seis trimestres y dos ejercicios de ejecución](EJECUCION_PROVEEDORES.md) miden otras variables y plazos. "
        "No hay resultados observados de 2031 para este corte. Las noticias no modifican las ponderaciones.", "",
        "Reproducir con `python -m herramientas.riesgo_proveedores`.", ""])


if __name__ == "__main__":
    SALIDA.write_text(informe(leer(l.DATOS), leer(ep.ocho.DATOS), leer(ep.DATOS)), encoding="utf-8")
