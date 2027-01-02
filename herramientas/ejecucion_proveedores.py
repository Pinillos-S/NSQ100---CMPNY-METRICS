"""Contrasta guías y resultados publicados sin convertirlos en probabilidades."""
from datetime import date
from math import isfinite

from herramientas import escenarios_proveedores as ep
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/ejecucion_proveedores_2027-01-02.json"
SALIDA = RAIZ / "informes/EJECUCION_PROVEEDORES.md"


def contraste(lo, hi, real):
    if not all(isfinite(x) for x in (lo, real)) or hi is not None and (not isfinite(hi) or hi < lo):
        raise ValueError("Intervalo inválido")
    if real < lo:
        return "inferior", real-lo
    if hi is None:
        return "alcanza el mínimo", real-lo
    if real > hi:
        return "superior", real-hi
    return "dentro", 0


def numero(x):
    return f"{x:.3f}".rstrip("0").rstrip(".").replace(".", ",")


def rango(lo, hi):
    return f"≥ {numero(lo)}" if hi is None else f"{numero(lo)}–{numero(hi)}"


def prueba(lo, hi, real):
    estado, delta = contraste(lo, hi, real)
    distancia = f" ({delta:+.3f})".replace(".", ",") if delta else ""
    return f"{rango(lo, hi)} → {numero(real)} · {estado}{distancia}"


def trimestres(d):
    filas = []
    for t in ("AAOI", "NVTS"):
        serie = d["trimestres"][t]
        if [x["periodo"] for x in serie] != [1, 2, 3]:
            raise ValueError("Falta un trimestre o está duplicado")
        for x in serie:
            q = x["periodo"]
            a, b = x["fecha_guia"], x["fecha_real"]
            if not (date.fromisoformat(a) < date(2026, 3*q+1, 1)
                    <= date.fromisoformat(b) <= date.fromisoformat(d["corte"])):
                raise ValueError("Fechas incompatibles con la previsión")
            fuentes = f"[{a}]({d['fuentes'][x['guia']]}) → [{b}]({d['fuentes'][x['fuente']]})"
            filas.append(f"| {t} T{q} | {prueba(*x['ventas'])} | {prueba(*x['margen'])} | {fuentes} |")
    return filas


def exigencia(nueve, ventas, central):
    """Importes en millones. El techo de la base da el menor crecimiento."""
    lo, hi = ventas
    if not all(isfinite(x) and x > 0 for x in (nueve, lo, hi, central)) or lo > hi:
        raise ValueError("Base de ventas inválida")
    anual = (nueve + lo, nueve + hi)
    def cambio(base):
        return tuple(100 * (central / x - 1) for x in reversed(base))
    return anual, cambio(anual), cambio((4 * lo, 4 * hi))


def guias_t4(d, escenarios, casos):
    filas = []
    for t in ("AAOI", "NVTS"):
        g = d["guias_t4_2026"][t]
        serie = d["trimestres"][t]
        if (g["fecha"] != serie[-1]["fecha_real"] or g["fuente"] != serie[-1]["fuente"]
                or not "2026-10-01" <= g["fecha"] <= "2026-12-31"):
            raise ValueError("La guía debe proceder del comunicado de T3")
        ficha = leer(RAIZ / f"datos/{t.lower()}_{escenarios['base']}.json")
        documento, = [v for k, v in ficha["fuentes"].items() if k.startswith("10-Q")]
        nueve = ficha["nueve_meses"]["ventas"]
        diferencia = nueve - sum(round(x["ventas"][2] * 1000) for x in serie)
        central = casos[t][1]["inicio"]
        ventas = g["ventas_m"]
        if t == "NVTS" and sum(ventas) / 2 != escenarios["empresas"][t]["guia_t4_m"]:
            raise ValueError("La guía de NVTS no concuerda con la base del escenario")
        anual, crecimiento, ritmo = exigencia(nueve / 1000, ventas, central)
        minimo, maximo = g["margen_bruto_no_gaap_pct"]
        if not 0 <= minimo <= maximo <= 100:
            raise ValueError("Margen de la guía inválido")
        filas.append(
            f"| {t} | [{numero(nueve / 1000)}]({documento}) | {diferencia} | "
            f"[{rango(*ventas)}]({d['fuentes'][g['fuente']]}) | {rango(minimo, maximo)} | "
            f"{rango(*anual)} | {numero(central)} | {fmt(crecimiento[0])} a {fmt(crecimiento[1])} | "
            f"{fmt(ritmo[0])} a {fmt(ritmo[1])} |")
    return filas


def informe(d, mercado, escenarios):
    f = d["fuentes"]
    anuales = []
    for t, x in d["anuales"].items():
        guias = " → ".join(f"[{rango(a, b)}]({f[k]})" for a, b, k in x["guias"])
        lo, hi, _ = x["guias"][-1]
        anuales.append(f"| {t} | {x['metrica']} | {guias} | [{numero(x['real'])}]({f[x['fuente']]}) "
                       f"· {contraste(lo, hi, x['real'])[0]} |")
    aa, ts = (d["parciales"][k] for k in ("AAON", "TSSI"))
    tope = aa["ventas_2025"]*(1+aa["crecimiento_max"]/100)
    margen = 100*(1-aa["coste_9m"]/aa["ventas_9m"])
    bajo, alto = [v-ts["ebitda_9m"] for v in ts["guia"]]
    filas = []
    calculados = ep.calcular(escenarios, mercado)
    for t, casos in calculados.items():
        x = mercado["empresas"][t]
        cambio = 100*(casos[1]["inicio"]/x["ventas"]-1)
        doc = "POWL_AAON" if t in ("POWL", "AAON") else t
        filas.append(f"| [{t}](AUDITORIA_{doc}.md) | {fmt(x['ventas'])} | {fmt(casos[1]['inicio'])} | "
                     f"{fmt(cambio)} % | {fmt(x['flujo'])} | {fmt(x['libre'])} |")
    return "\n".join([
        "# Ejecución de los ocho proveedores · 02/01/2027", "",
        "**La evidencia más comparable es trimestral.** AAOI y Navitas alcanzaron o superaron el mínimo de ventas "
        "en los tres trimestres observados. AAOI quedó corta en margen en T3. Eos incumplió incluso su rango anual revisado. "
        "Las diferencias de horizonte y métrica impiden convertir estos resultados en una probabilidad de éxito en 2031.", "",
        "## Previsiones trimestrales de 2026", "",
        "Rango publicado → resultado. Entre paréntesis se indica la distancia al extremo incumplido o superado, "
        "en M USD o puntos porcentuales. Se usan las ventas contables en miles de dólares convertidas a millones "
        "y el margen bruto ajustado de cada emisor con su precisión publicada.", "",
        "| Empresa | Ventas (M USD) | Margen bruto no GAAP (%) | Previsión → resultado |",
        "|---|---|---|---|", *trimestres(d), "",
        "AAOI situó el margen del T3 a 0,30 puntos del mínimo. En NVTS el margen ajustado del T3 fue del 40 % "
        f"frente al [21,5 % contable]({f['n1']}). La diferencia del primer trimestre de 0,05 puntos sobre el techo "
        "ajustado está dentro de la precisión de redondeo del resultado. Ninguna de estas medidas equivale al margen neto terminal.", "",
        "## Qué exigen las ventas centrales de 2027 si se cumple la guía del T4", "",
        "Los 10-Q y comunicados del 5 de noviembre de 2026 (AAOI) y del 3 de noviembre (NVTS) "
        "permiten comparar dos bases. La primera suma la guía del T4 a las ventas acumuladas a septiembre. "
        "La segunda multiplica por cuatro la guía trimestral para medir el ritmo de salida, sin ajustar por estacionalidad. "
        "En ambas, el cambio es 100 × (ventas centrales de 2027 / base − 1). Importes en M USD salvo indicación.", "",
        "| Empresa | 9 meses | Diferencia (miles USD) | Guía ventas T4 | Margen bruto no GAAP T4 (%) | "
        "2026 condicional | Central 2027 | Cambio vs. 2026 (%) | Cambio vs. 4 × T4 (%) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|", *guias_t4(d, escenarios, calculados), "",
        "La diferencia resta al acumulado del 10-Q la suma de los tres trimestres publicados. "
        "Se conserva el acumulado de AAOI sin atribuir una causa a los 1.000 USD de diferencia. "
        "NVTS expresó los rangos como 16 ± 0,5 M USD y 40,5 % ± 100 puntos básicos.", "",
        "El central de AAOI cabe dentro del ritmo anualizado de la guía, aunque depende de la mezcla de productos "
        "y la aceptación de entregas. NVTS tendría que superar incluso el extremo alto de su ritmo anualizado. "
        "Su escenario ya usa el punto medio de esa guía, por lo que la comparación no aporta evidencia independiente. "
        "La guía queda fuera del recuento de resultados. Al publicarse el T4, contrastar por separado ventas y margen "
        "con los rangos originales, conservando también los incumplimientos y cualquier revisión.", "",
        "## Previsiones anuales de 2025", "",
        "Cada fila cuenta como un ejercicio. Las revisiones se leen de izquierda a derecha. La clasificación usa el último rango mostrado.", "",
        "| Empresa | Métrica | Previsiones publicadas | Resultado |", "|---|---|---|---|", *anuales, "",
        "TSSI superó en ocho puntos el extremo alto de su última previsión tras flexibilizar el mínimo en noviembre. "
        "Eos recortó el techo y aun así quedó 35,8 M USD por debajo del suelo común, un 23,87 % menos.", "",
        "## Objetivos anuales de 2026 con información parcial", "",
        f"- **TSSI** publicó [14,503 M USD de EBITDA ajustado en nueve meses y un objetivo de 21–23 M]({f['D1']}). "
        f"El cuarto trimestre requería entre {numero(bajo)} y {numero(alto)} M USD. "
        "El dato anual queda fuera del recuento hasta disponer del resultado.",
        f"- **AAON** partía de [1.442,076 M USD en 2025]({f['C2']}). El [rango inicial de crecimiento del 18–20 %]({f['b1']}) "
        f"implicaba un máximo de {fmt(tope)} M. Los [nueve meses corregidos]({f['b0']}) ya sumaban {fmt(aa['ventas_9m'])} M, "
        f"pero su margen bruto del {fmt(margen)} % quedaba por debajo del mínimo anual previsto del {aa['margen_min']} %. "
        "Se compara el avance con la previsión inicial sin clasificar el ejercicio completo.", "",
        "## Hitos con alcance limitado", "",
        f"- **POWL** esperaba ampliar la fábrica de productos eléctricos de Houston a [mediados del ejercicio 2025]({f['F1']}). "
        f"En [T2 aún se acercaba al final]({f['K1']}). El [10-K]({f['F0']}) confirma capacidad en servicio en ese ejercicio. "
        "La fecha exacta de puesta en marcha queda sin determinar.",
        f"- **TGEN** esperaba [superar 8 M USD de cartera de producto]({f['g1']}). "
        f"Al [30 de septiembre]({f['H1']}) había 6,98 M, incluidos solo 3,96 M con órdenes recibidas. "
        f"El [11 de noviembre]({f['H0']}) comunicó más de 8 M de cartera total. Los distintos cortes y perímetros impiden "
        "fechar el cruce del umbral o imputarlo a centros de datos.",
        f"- **SUPX** preveía [iniciar operaciones en Mie en 2025]({f['s1']}). El [anuncio de enero]({f['s0']}) "
        f"y el [20-F]({f['S0']}) sitúan el inicio de producción en enero de 2026. Esto permite fechar la producción, "
        "sin descartar operaciones previas ni demostrar entrega o cobro de WOODMAN.", "",
        "## Esfuerzo comercial y capacidad de financiación", "",
        "Millones de USD. El salto compara el escenario central de 2027 con ventas de doce meses a septiembre de 2026 "
        "o junio para SUPX. Las fechas difieren y el salto no es una tasa anualizada. Los flujos cubren la misma ventana histórica.", "",
        "| Empresa | Ventas históricas | Ventas centrales 2027 | Salto | Flujo operativo | Flujo libre |",
        "|---|---:|---:|---:|---:|---:|", *filas, "",
        "Solo Powell muestra flujo libre positivo, favorecido por anticipos. En TSSI el salto de ventas es moderado, "
        "pero su concentración comercial y la inversión limitan la extrapolación del EBITDA. En AAOI y NVTS la precisión "
        "trimestral convive con necesidades de financiación. En SUPX la distancia entre ventas históricas y escenario central "
        "hace especialmente relevante la evidencia de aceptación y cobro. El flujo libre aislado no mide la liquidez disponible.", "",
        "## Alcance", "",
        "Selección retrospectiva de guías públicas comparables y de hitos documentados. No representa todo el historial "
        "de cada dirección. Ventas y margen del mismo trimestre están relacionados. Las revisiones no generan observaciones "
        "independientes. Se mantienen los escenarios originales, sin ponderaciones nuevas.", "",
        "[Base financiera](OCHO_PROVEEDORES.md) · [Escenarios](ESCENARIOS_PROVEEDORES.md) · "
        "[Sensibilidad](SENSIBILIDAD_PROVEEDORES.md) · [Registro de fuentes](../datos/ejecucion_proveedores_2027-01-02.json).", ""])


if __name__ == "__main__":
    SALIDA.write_text(informe(leer(DATOS), leer(ep.ocho.DATOS), leer(ep.DATOS)), encoding="utf-8")
