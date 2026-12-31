"""Ficha por proyecto del piloto. Importes en millones de USD. Salida de solo lectura."""
import argparse
import json
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

from herramientas.eventos_ancla import cruzar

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
    raise ValueError("No hay método para este proyecto")


def fichas(exposiciones, cruces, corte):
    proyectos = {}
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
    cruces = cruzar(leer("eventos_ancla.json"), leer("relaciones_ancla.json"),
                    leer("registro_clasificacion.json")["activos"], corte, ancla)
    filas = list(fichas(leer("exposicion_economica.json"), cruces, corte))
    out = [f"# Exposición económica · {corte}", "",
           f"{len(filas)} proyectos. Cifras en millones de USD. El corte indica cuándo se incorporaron las fichas al piloto. "
           "Los importes reflejan horizontes distintos y no se suman entre proyectos.",
           "", "La exposición contractual y el efecto adicional de una noticia se evalúan por separado. "
           "Un importe desconocido queda sin cuantificar. No se asigna un valor cero ni se estima una variación bursátil."]
    faltantes = {p["id"] for _, p, _, _ in cruces} - {fila[0]["proyecto"] for fila in filas}
    if faltantes:
        out += ["", "Proyectos sin ficha económica disponible al corte: " + ", ".join(sorted(faltantes)) + "."]
    for ficha, (proyecto, eventos), d, r in filas:
        out += ["", f"## {proyecto['ticker']} · {proyecto['proyecto']}", "",
                "Se incluyen acontecimientos de " + " y ".join(dict.fromkeys(a for a, _ in eventos)) + ".", ""]
        out.extend("- " + frase for frase in detalle(ficha["proyecto"], d, r))
        out += ["", " · ".join(f"[{titulo} ({fecha})]({url})" for fecha, titulo, url in ficha["fuentes"].values())]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corte", type=date.fromisoformat, default=date.today())
    parser.add_argument("--ancla")
    args = parser.parse_args()
    print(informe(args.corte, args.ancla))
