"""Comparabilidad de ventanas de prensa general de 24 horas."""
from datetime import datetime, timedelta, timezone
from statistics import mean

from herramientas.materialidad_proveedores import fmt


def instante(x):
    try:
        hora = datetime.fromisoformat(x["hora"])
        if hora.tzinfo is None:
            return None
        utc = hora.astimezone(timezone.utc)
        return utc if utc.date().isoformat() == x["fecha"] else None
    except (ValueError, KeyError, TypeError):
        return None


def cadencia(serie):
    """Serie desde hoy hacia atrás, admitiendo seis horas de desviación."""
    horas = [instante(x) for x in serie]
    return bool(horas) and all(horas) and all(
        timedelta(hours=18) <= a-b <= timedelta(hours=30)
        for a, b in zip(horas, horas[1:]))


def ventana(dias):
    fin = max(dias)
    serie = []
    for i in range(14):
        x = dias.get(fin-timedelta(days=i))
        if x is None:
            return serie, "faltan días consecutivos"
        if not x.get("version") or x["version"] != dias[fin]["version"]:
            return serie, "cambió la configuración"
        if (set(x["fuentes"])-{"Trends"} != {"Negocios", "Tecnología"}
                or type(x["total"]) is not int or x["total"] <= 0):
            return serie, "prensa incompleta"
        if instante(x) is None:
            return serie, "hora ausente o inválida"
        if not cadencia(serie[-1:]+[x]):
            intervalo = (instante(serie[-1])-instante(x)).total_seconds()/3600
            return serie, f"separación de {fmt(intervalo)} horas fuera del intervalo"
        serie.append(x)
    return serie, "ventana completa"


def semanal(serie, tema):
    if len(serie) != 14:
        return None
    cuotas, presente = [], []
    for x in serie:
        fila = x["temas"].get(tema, {})
        n, m = fila.get("n"), fila.get("medios")
        if type(n) is not int or type(m) is not int or not 0 <= m <= n <= x["total"]:
            return None
        cuotas.append(100*n/x["total"])
        presente.append(m >= 2)
    antes, ahora = sum(presente[7:]), sum(presente[:7])
    delta = mean(cuotas[:7])-mean(cuotas[7:])
    if antes >= 4 and ahora >= 4:
        estado = "persistente"
    elif antes < 4 <= ahora and delta > 0:
        estado = "emergente"
    elif ahora < 4 <= antes and delta < 0:
        estado = "en descenso"
    elif max(antes, ahora) < 4:
        estado = "sin continuidad"
    else:
        estado = "señales mixtas"
    return antes, ahora, delta, estado


def panel(dias):
    serie, motivo = ventana(dias)
    out = ["## Continuidad semanal de la prensa general", "",
           f"Días consecutivos comparables al cierre de la muestra: **{len(serie)}/14** ({motivo}). "
           "Se exigen ambas secciones y una separación de 18 a 30 horas entre capturas diarias. "
           "El historial conserva también las observaciones excluidas.", ""]
    if len(serie) == 14:
        out += ["| Tema | Días previos con ≥2 medios | Días recientes con ≥2 medios | Cambio (pp) | Lectura |",
                "|---|---:|---:|---:|---|"]
        for nombre in sorted(serie[0]["temas"]):
            datos = semanal(serie, nombre)
            if datos is None:
                out.append(f"| {nombre} | — | — | — | s/d |")
            else:
                a, b, delta, estado = datos
                out.append(f"| {nombre} | {a} | {b} | {fmt(delta)} | {estado} |")
        out += ["", "Cada semana exige cuatro días con dos medios para considerar sostenida la presencia. "
                "La entrada o salida exige además que el cambio de cuota tenga el mismo sentido. "
                "Una caída de atención no demuestra agotamiento bursátil.", ""]
    else:
        out += ["Se omite la clasificación semanal por falta de una ventana completa.", ""]
    return out
