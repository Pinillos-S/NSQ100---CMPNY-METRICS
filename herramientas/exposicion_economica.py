"""Ficha por proyecto del piloto. Importes en la moneda de cada ficha. Salida de solo lectura."""
import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

from herramientas.eventos_ancla import cruzar
from herramientas.relaciones_ancla import seleccionar

RAIZ = Path(__file__).resolve().parents[1]


def calcular(proyecto, d):
    if proyecto == "IREN-HORIZON":
        if d["alquiler_q_m"] > d["ventas_q_m"] or d["prepago_pct"] > 100:
            raise ValueError("Desglose incompatible con el total")
        return {
            "media_contrato": d["contrato_m"] / d["anos"],
            "anticipo_incluido": d["contrato_m"] * d["prepago_pct"] / 100,
            "peso_linea_pct": 100 * d["alquiler_q_m"] / d["ventas_q_m"],
            "margen_linea_pct": 100 * (d["alquiler_q_m"] - d["coste_alquiler_q_m"]) / d["alquiler_q_m"],
        }
    if proyecto == "WULF-JUSTIFIED":
        noi = d["renta_total_m"] - d["opex_total_m"]
        diferencia = d["cupon_pct"] - d["tasa_modelo_pct"]
        return {
            "noi_total": noi, "margen_noi_pct": 100 * noi / d["renta_total_m"],
            "cupon_anual": d["principal_m"] * d["cupon_pct"] / 100,
            "delta_pb": diferencia * 100, "delta_anual": d["principal_m"] * diferencia / 100,
        }
    if proyecto == "ELVA-INFINITY":
        if d["restringida_m"] > d["caja_m"] or d["margen_fy_pct"] > 100:
            raise ValueError("Revisar caja o margen")
        return {"caja_libre": d["caja_m"] - d["restringida_m"],
                "escala_umbral": d["umbral_warrants_m"] / d["ventas_fy_m"]}
    if proyecto in ("WOLF-MICRON", "HUT-RIVER-BEND", "RIOT-CORSICANA"):
        r = {}
        if proyecto == "WOLF-MICRON":
            anual = d["ingenieria_m"] / d["anos"]
            if anual != d["anual_m"]:
                raise ValueError("Los anticipos no cuadran")
        elif proyecto == "HUT-RIVER-BEND":
            anual = d["contrato_m"] / d["anos"]
        else:
            if d["fase1"] + d["fase2"] + d["fase3"] != d["mw_it"]:
                raise ValueError("Capacidad de las fases incompatible")
            anual = d["mw_it"] * d["usd_kw_mes"] * 12 / 1000
            r["tope_m"] = d["mw_it"] * d["tope_m_mw"]
            r["fase1_m"] = d["fase1"] * d["usd_kw_mes"] * 12 / 1000
        r.update(anual=anual, escala_ventas_pct=100 * anual / (4 * d["ventas_q_m"]),
                 escala_capital_pct=100 * anual / d["capital_m"])
        return r
    if proyecto == "KRMN-THAAD":
        return {"contratacion_ventas": d["contratacion_q_m"] / d["ventas_q_m"]}
    if proyecto in ("XE-WASHINGTON", "XE-INDIANA", "XE-BEAVER-VALLEY"):
        return {"mwe_unidad": d["mwe"] / d["unidades"]}
    if proyecto == "RIOT-ROCKDALE-AMD":
        if d["reembolsos_q_m"] > d["dc_q_m"]:
            raise ValueError("Reembolsos superiores a los ingresos")
        firme = d["entregados_mw"] + d["ampliacion_mw"]
        return {"firme": firme, "potencial": firme + d["opcion_mw"] + d["derecho_mw"],
                "reembolsos_pct": 100 * d["reembolsos_q_m"] / d["dc_q_m"]}
    if proyecto == "AZAD-GEV":
        return {"escala_fy": d["fase_crore"] / d["ventas_fy_crore"]}
    if proyecto == "PEPTIDREAM-LLY":
        return {"escala_fy_pct": 100 * d["pago_m_jpy"] / d["ventas_fy_m_jpy"]}
    if proyecto == "ONDS-PALANTIR":
        return {}
    raise ValueError("No hay método para este proyecto")


def fichas(exposiciones, cruces, corte, inventario=()):
    proyectos = {p["id"]: (p, []) for p in inventario}
    for evento, proyecto, impacto, _ in cruces:
        p = proyecto["id"]
        proyectos.setdefault(p, (proyecto, []))[1].append((evento["ancla"], impacto["canal"]))
    vistos = set()
    for ficha in exposiciones:
        alta = date.fromisoformat(ficha["registro"])
        p = ficha["proyecto"]
        if alta > corte or p not in proyectos:
            continue
        if p in vistos:
            raise ValueError("Exposición duplicada")
        vistos.add(p)
        if not ficha["fuentes"]:
            raise ValueError("Falta la evidencia documental")
        for fecha, nombre, url in ficha["fuentes"].values():
            u = urlparse(url)
            if date.fromisoformat(fecha) > alta or not nombre or u.scheme != "https" or not u.hostname:
                raise ValueError("Fuente no disponible al registrar la ficha")
        datos = {}
        for clave, (valor, fuente) in ficha["datos"].items():
            if fuente not in ficha["fuentes"] or type(valor) not in (int, float, Decimal):
                raise ValueError(f"{clave} sin cifra o sin fuente")
            v = Decimal(str(valor))
            if not v.is_finite() or v < 0:
                raise ValueError(f"Importe inválido en {clave}")
            datos[clave] = v
        try:
            resultado = calcular(p, datos)
        except (KeyError, ArithmeticError) as exc:
            raise ValueError(f"Faltan datos válidos para {p}") from exc
        yield ficha, proyectos[p], datos, resultado


def fmt(x, dec=1):
    return f"{x:,.{dec}f}".translate(str.maketrans(",.", ".,"))


def detalle(p, d, r):
    if p == "WOLF-MICRON":
        return [f"Los {fmt(d['ingenieria_m'],0)} M previstos en {fmt(d['anos'],0)} años se distribuyen en anticipos de {fmt(r['anual'],0)} M por año contractual. Falta conciliar los trabajos acordados y los ingresos devengados.",
                "La inversión en acciones y los subarrendamientos se mantienen fuera del cálculo."]
    if p == "HUT-RIVER-BEND":
        return [f"El plazo inicial de {fmt(d['anos'],0)} años cubre {fmt(d['mw_it'],0)} MW. Los {fmt(d['contrato_m'],0)} M equivalen a {fmt(r['anual'])} M al año en promedio simple.",
                f"Hut 8 estimó por separado {fmt(d['noi_anual_m'],0)} M de ingreso operativo neto anual medio. El respaldo de Google no genera otra renta. Faltan entregas, inversión y servicio de deuda para estimar caja libre."]
    if p == "RIOT-CORSICANA":
        return [f"A {fmt(d['usd_kw_mes'],0)} USD por kW al mes, la primera fase de {fmt(d['fase1'],0)} MW supondría {fmt(r['fase1_m'])} M de renta bruta anual a plena entrega. Con las tres fases ({fmt(d['mw_it'],0)} MW) serían {fmt(r['anual'])} M, sin aplicar la escalada anual del {fmt(d['escalador_pct'],0)} %.",
                f"El reembolso máximo de módulos a plena capacidad sería {fmt(r['tope_m'],0)} M a {fmt(d['tope_m_mw'],0)} M por MW efectivo. Depende de financiación y puede traducirse en créditos contra rentas. Es un tope acumulado, no un coste anual."]
    if p == "KRMN-THAAD":
        return [f"Los pedidos de todos los mercados sumaron cerca de {fmt(d['contratacion_q_m'],0)} M frente a {fmt(d['ventas_q_m'],0)} M de ventas en el tercer trimestre de 2026 ({fmt(r['contratacion_ventas'],2)} veces). La deuda neta del monitor era de {fmt(d['deuda_neta_m'],0)} M.",
                f"No se desglosa el importe de THAAD a {fmt(d['anos'],0)} años. El cociente describe al grupo y no mide la dependencia de Lockheed Martin."]
    if p == "XE-BEAVER-VALLEY":
        return [f"El estudio abarca {fmt(d['unidades'],0)} unidades con {fmt(d['mwe'],0)} MW previstos ({fmt(r['mwe_unidad'],0)} MW por unidad).",
                "Excluir el contrato a 20 años de la central existente. El acuerdo de desarrollo no cuantifica ingresos atribuibles a X-energy."]
    if p in ("XE-WASHINGTON", "XE-INDIANA"):
        return [f"Se estudian {fmt(d['unidades'],0)} unidades con {fmt(d['mwe'],0)} MWe en total ({fmt(r['mwe_unidad'],0)} MWe por unidad). El acuerdo de desarrollo no fija las ventas atribuibles a X-energy.",
                f"El monitor recoge {fmt(d['caja_m'],0)} M de efectivo y un flujo libre de −{fmt(d['consumo_fcf_9m_m'],0)} M en nueve meses. Son cifras de la misma empresa en los proyectos de Washington e Indiana. No se suman ni se asignan entre sedes."]
    if p == "RIOT-ROCKDALE-AMD":
        return [f"Al cierre de septiembre se habían entregado {fmt(d['entregados_mw'],0)} MW y contratado otros {fmt(d['ampliacion_mw'],0)} MW. Los {fmt(r['firme'],0)} MW comprometidos solo alcanzarían {fmt(r['potencial'],0)} MW con el ejercicio completo de derechos y opciones.",
                f"Los reembolsos por acondicionamiento representaron {fmt(d['reembolsos_q_m'],3)} de {fmt(d['dc_q_m'],3)} M de ingresos trimestrales de centros de datos ({fmt(r['reembolsos_pct'])} %). No se extrapolan como renta recurrente de AMD."]
    if p == "AZAD-GEV":
        return [f"Los {fmt(d['fase_crore'],0)} crore de rupias de la fase anunciada equivalen a {fmt(r['escala_fy'],2)} veces los {fmt(d['ventas_fy_crore'],0)} crore de ventas operativas consolidadas de FY2026. Un crore son diez millones de rupias.",
                "Se compara el importe original con un ejercicio de referencia. Se desconoce la parte pendiente de entrega y el margen."]
    if p == "PEPTIDREAM-LLY":
        return [f"El pago inicial previsto de unos {fmt(d['pago_m_jpy'],0)} millones de yenes equivale al {fmt(r['escala_fy_pct'])} % de los {fmt(d['ventas_fy_m_jpy'],0)} millones de ventas consolidadas de 2025.",
                "La referencia es puntual. Quedan fuera las regalías y los hitos futuros. Falta comprobar cobro y reconocimiento contable."]
    if p == "ONDS-PALANTIR":
        return ["El anuncio de colaboración no desglosa ventas ni pagos a Ondas. La exposición queda sin cuantificar hasta que se identifiquen una adjudicación, su importe y el reparto entre participantes."]
    if p == "IREN-HORIZON":
        return [
            f"El acuerdo original abarca unos {fmt(d['mw_it'],0)} MW de carga informática. En noviembre IREN informó de que ya había entregado Horizon 1. La capacidad libre para otros pedidos queda sin cuantificar.",
            f"El importe aproximado de {fmt(d['contrato_m'],0)} M dividido entre {fmt(d['anos'],0)} años da {fmt(r['media_contrato'],0)} M al año como referencia aritmética. El anticipo del {fmt(d['prepago_pct'],0)} % ({fmt(r['anticipo_incluido'],0)} M) ya está incluido. El calendario de facturación depende de cada fase.",
            f"En el trimestre cerrado en septiembre, la línea AI Cloud Lease aportó {fmt(d['alquiler_q_m'],0)} de {fmt(d['ventas_q_m'],0)} M de ventas ({fmt(r['peso_linea_pct'])} %). Restando solo los {fmt(d['coste_alquiler_q_m'],0)} M de coste directo, el margen antes de depreciación y amortización fue del {fmt(r['margen_linea_pct'])} %. No se desglosa aquí la cuota ni el beneficio específico de Microsoft.",
            f"IREN anunció compras de equipos por unos {fmt(d['equipo_m'],0)} M y compromisos de financiación GPU por {fmt(d['financiacion_gpu_m'],0)} M. Los calendarios y conceptos difieren. Para medir el efecto de Azure faltan pedidos adicionales y coste incremental.",
        ]
    if p == "WULF-JUSTIFIED":
        return [
            f"El contrato con Anthropic comprende unos {fmt(d['mw_it'],0)} MW a {fmt(d['anos'],0)} años. La renta empieza por sala entregada. El respaldo de Google se activa con la última sala de cada arrendamiento y no suma ventas.",
            f"Raylan proyectó rentas de {fmt(d['renta_2027_m'],0)} M en 2027 y {fmt(d['renta_2028_m'],0)} M en 2028. Para todo el plazo, {fmt(d['renta_total_m'],0)} M de renta menos {fmt(d['opex_total_m'],0)} M de gastos operativos dan {fmt(r['noi_total'],0)} M de ingreso operativo neto previsto ({fmt(r['margen_noi_pct'])} %). Es una proyección anterior al cierre de la deuda.",
            f"El modelo usaba {fmt(d['tasa_modelo_pct'],4)} % y la emisión cerró al {fmt(d['cupon_pct'],2)} %. Sobre {fmt(d['principal_m'],0)} M constantes, el cupón bruto anual sería {fmt(r['cupon_anual'],3)} M. La diferencia de {fmt(r['delta_pb'],2)} puntos básicos supone {fmt(r['delta_anual'],2)} M anuales frente al supuesto inicial.",
            "La sensibilidad mantiene fijo el principal. No incorpora amortizaciones, intereses de depósitos ni coberturas. No debe restarse directamente del beneficio ni atribuirse a Google.",
        ]
    return [
        f"Amazon conserva su proceso de pedidos. El umbral acumulado de {fmt(d['umbral_warrants_m'],0)} M para consolidar los warrants equivale a {fmt(r['escala_umbral'],2)} veces las ventas anuales de Electrovaya ({fmt(d['ventas_fy_m'])} M). No hay base para usarlo como pedido mínimo.",
        f"El margen bruto corporativo fue {fmt(d['margen_fy_pct'])} % en FY2026. El ajuste no monetario de los warrants redujo los ingresos en unos {fmt(d['ajuste_warrants_m'])} M. La caja excluyendo fondos restringidos era de {fmt(r['caja_libre'])} M al cierre.",
        "Electrovaya prevé dedicar casi toda la producción inicial de Jamestown a ElvaPulse. Faltan volumen comprometido, capacidad disponible y margen de los pedidos de Amazon para valorar el efecto de Proteus.",
    ]


def informe(corte, ancla=None):
    def leer(nombre):
        return json.loads((RAIZ / "datos" / nombre).read_text(encoding="utf-8"), parse_float=Decimal)
    proyectos = leer("relaciones_ancla.json")
    activos = leer("registro_clasificacion.json")["activos"]
    inventario = seleccionar(proyectos, activos, corte, ancla)
    cruces = cruzar(leer("eventos_ancla.json"), proyectos, activos, corte, ancla)
    filas = list(fichas(leer("exposicion_economica.json"), cruces, corte, inventario))
    out = [f"# Exposición económica · {corte}", "",
           f"{len(filas)} proyectos con ficha. M indica millones de USD salvo que se especifique otra moneda. El corte indica cuándo se incorporaron las fichas al piloto. "
           "Los importes reflejan horizontes distintos y no se suman entre proyectos.",
           "", "La exposición contractual y el efecto adicional de una noticia se evalúan por separado. "
           "Un importe desconocido queda sin cuantificar. No se asigna un valor cero ni se estima una variación bursátil."]
    escalas = [(proy["ticker"], d, r) for _, (proy, _), d, r in filas if "escala_capital_pct" in r]
    if escalas:
        out += ["", "## Escala de los importes anuales", "",
                "La tabla distingue anticipos, medias contractuales y rentas brutas a plena capacidad. Cada base tiene un significado distinto y no permite ordenar inversiones.", "",
                "| Empresa | Concepto | Base anual (M) | Ventas trimestrales (M) | Base / (4 × ventas)¹ | Capitalización (M) | Base / capitalización | Efectivo (M) |",
                "|---|---|---:|---:|---:|---:|---:|---:|"]
        for tk, d, r in escalas:
            concepto = {"WOLF": "Anticipo", "HUT": "Media contractual", "RIOT": "Renta bruta a plena entrega"}[tk]
            capital = fmt(d['capital_m']) if tk != "WOLF" else "Sin ajustar"
            ratio = fmt(r['escala_capital_pct']) + " %" if tk != "WOLF" else "—"
            out.append(f"| {tk} | {concepto} | {fmt(r['anual'])} | {fmt(d['ventas_q_m'],0)} | {fmt(r['escala_ventas_pct'])} % | {capital} | {ratio} | {fmt(d['caja_m'],0)} |")
        out += ["", "¹ Se divide la base anual entre cuatro veces las ventas del trimestre recogido por el monitor. Esta aproximación ignora la estacionalidad. La capitalización es orientativa y procede de la captura del 31/12/2026. Estos porcentajes no miden margen, rentabilidad ni peso real del cliente."]
    if any(tk == "WOLF" for tk, _, _ in escalas):
        out += ["", "La captura del 31/12 de WOLF no incluye la emisión a Micron. Se omite su cociente histórico. La [captura conciliada del 01/01](EXPECTATIVAS.md) incorpora una estimación parcial."]
    faltantes = {p["id"] for p in inventario} - {fila[0]["proyecto"] for fila in filas}
    if faltantes:
        out += ["", "Proyectos sin ficha económica disponible al corte: " + ", ".join(sorted(faltantes)) + "."]
    for ficha, (proyecto, eventos), d, r in filas:
        out += ["", f"## {proyecto['ticker']} · {proyecto['proyecto']}", ""]
        if eventos:
            out.extend(["Se incluyen acontecimientos de " + " y ".join(dict.fromkeys(a for a, _ in eventos)) + ".", ""])
        else:
            out.extend(["Base documental del proyecto sin acontecimiento asociado en esta consulta.", ""])
        out.extend("- " + frase for frase in detalle(ficha["proyecto"], d, r))
        out += ["- Próxima comprobación. " + proyecto["confirmacion"]]
        out += ["", " · ".join(f"[{titulo} ({fecha})]({url})" for fecha, titulo, url in ficha["fuentes"].values())]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corte", type=date.fromisoformat, default=date.today())
    parser.add_argument("--ancla")
    args = parser.parse_args()
    print(informe(args.corte, args.ancla))
