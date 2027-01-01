"""Tecogen. Seguimiento documental de pedidos y liquidez a enero de 2027."""
from datetime import date

from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/tgen_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_TGEN.md"


def conciliar(d):
    c, p = d["caja"], d["programa"]
    if d["unidad"] != "USD" or any(v is not None for v in d["centros_datos"].values()):
        raise ValueError("Revisar unidad o abrir nuevo corte con la evidencia comercial")
    if c["inicial"] + sum(c[k] for k in ("operacion_9m", "inversion_9m", "financiacion_9m")) != c["final"]:
        raise ValueError("La variación de caja no cuadra")
    consumo = -c["operacion_9m"]
    trimestre = consumo + c["operacion_6m"]
    if min(consumo, trimestre) <= 0:
        raise ValueError("El escenario requiere salidas netas de explotación")
    inicio = date.fromisoformat(p["fecha"])
    y, m = divmod(inicio.month - 1 + p["plazo_meses"], 12)
    return dict(revision=inicio.replace(year=inicio.year+y, month=m+1).isoformat(),
                mejora=-c["operacion_9m_anterior"]-consumo, trimestre=trimestre,
                meses_9m=9*c["final"]/consumo, meses_3m=3*c["final"]/trimestre)


def usd(x):
    return f"{x:,}".replace(",", ".")


def informe(d):
    r = conciliar(d)
    p, c = d["programa"], d["caja"]
    fuentes = " · ".join(f"[{k}]({v})" for k, v in d["fuentes"].items())
    return f"""# Tecogen (TGEN) · Del interés comercial al cobro

Corte {d['corte']} · USD · [Proveedores emergentes](PROVEEDORES_EMERGENTES.md)

**Seguimiento comercial.** El programa de Opus Bloom podría facilitar que un operador contrate refrigeración sin comprar los equipos de entrada. En las fuentes revisadas sigue sin poder aislarse un pedido comercial para centros de datos distinto de la demostración. Entrega, potencia instalada, margen, ingresos y cobros específicos quedan sin determinar.

## Qué mide cada cifra

| Fecha de 2026 | Importe en USD | Alcance |
|---|---:|---|
| 6 de julio | {usd(d['pedidos_julio'])} | Pedidos agregados que incluyen una demostración. La capacidad de los visitantes describe a clientes potenciales. |
| 30 de septiembre | {usd(d['obligaciones_septiembre'])} | Obligaciones de desempeño pendientes según la nota 2 del 10-Q. Incluyen instalación y mantenimiento a precio fijo con los criterios de duración y exclusiones de la nota. |
| 11 de noviembre | Más de {usd(d['cartera_noviembre_superior_a'])} | Cartera de varios mercados. El emisor menciona clientes comerciales, sanitarios e industriales. |
| 15 de diciembre | Hasta {usd(p['limite'])} | Objetivo financiero del programa de Opus Bloom. Cada operación requiere aprobación crediticia y documentación definitiva. |

Las cifras tienen alcances y fechas diferentes. Sumarlas podría duplicar pedidos. Restar las obligaciones contables de la cartera tampoco permite estimar ventas de IA.

## Quién paga a quién

Según el 8-K, Opus Bloom buscaría clientes, aportaría capital al vehículo y administraría el programa. El vehículo compraría los equipos a Tecogen y el operador pagaría por capacidad en kW al año. Tecogen prestaría mantenimiento y prevé tener un {p['participacion_prevista_pct']} % del vehículo. Esa participación no da derecho automático a ese porcentaje del límite financiero.

El acuerdo de distribución con Vertiv descrito en el 10-Q abre otro canal comercial. La exclusividad estadounidense para DTx depende de niveles de ventas. No se asigna un pedido por la firma del acuerdo.

**Fecha de revisión del memorando a {p['plazo_meses']} meses — {r['revision']}.** Si faltan los acuerdos definitivos y las partes no pactan una prórroga, el memorando expira. Revisar antes cualquier anuncio de firma, modificación o cancelación.

## Cuánta caja consumió el negocio

| Flujo consolidado | Enero a septiembre de 2026 (USD) |
|---|---:|
| Saldo inicial | {usd(c['inicial'])} |
| Explotación | {usd(c['operacion_9m'])} |
| Inversión | {usd(c['inversion_9m'])} |
| Financiación | {usd(c['financiacion_9m'])} |
| Saldo al 30 de septiembre | {usd(c['final'])} |

La salida operativa bajó en {usd(r['mejora'])} USD frente a nueve meses de 2025. El apartado «Sources of Liquidity» invierte el sentido de la variación. El estado de flujos y el comentario detallado de explotación coinciden en la reducción.

Al restar el consumo del primer semestre ({usd(-c['operacion_6m'])}) al de nueve meses quedan **{usd(r['trimestre'])} USD consumidos en el tercer trimestre**. El saldo de septiembre equivalía a {fmt(r['meses_9m'])} meses al ritmo operativo medio de nueve meses o {fmt(r['meses_3m'])} al del tercer trimestre. Ambos escenarios parten de septiembre, excluyen inversión y financiación futuras y mantienen el ritmo constante. No estiman la caja actual ni una fecha de agotamiento.

La dirección esperaba cubrir doce meses de circulante con recursos y flujos previstos. También advirtió que crecer podría requerir deuda o emisión de acciones. El capital previsto para el vehículo queda fuera de la tesorería de Tecogen.

## Qué cambiaría la evaluación

1. Confirmar acuerdos definitivos y qué parte asume anticipos, garantías y riesgo de impago.
2. Identificar proyecto, comprador, financiación aprobada, potencia y orden firme. Comprobar si ya figuraba en la cartera.
3. Contrastar entrega y aceptación con ingresos, coste de fabricación y cobros. Separar equipos y mantenimiento para calcular sus márgenes.

{fuentes}

Reproducir con `python -m herramientas.auditoria_tgen`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
