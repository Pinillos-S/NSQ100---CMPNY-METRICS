"""Navitas. Separa la demanda de clientes de las compras de capacidad."""
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt

DATOS = RAIZ / "datos/nvts_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_NVTS.md"


def conciliar(d):
    x, c, n = d["xfab"], d["caja"], d["nueve_meses"]
    a, b = d["capital"], d["claros"]
    if any(v is not None for v in d["serie_nvidia"].values()):
        raise ValueError("Abrir otro corte y revisar la atribución comercial")
    if (c["inicial_total"] + c["operacion"] + c["inversion"] + c["financiacion"]
            != c["final_total"] or not 0 <= c["disponible"] <= c["final_total"]):
        raise ValueError("Revisar el flujo y la caja restringida")
    pendiente = x["t2_2027"] + x["t2_2028"]
    if (x["primer_tramo"] + pendiente != x["anticipo_max"]
            or not 0 <= x["credito_previo"] <= x["primer_tramo"]
            or not 0 < x["compensacion_pct"] <= 100):
        raise ValueError("Revisar tramos, crédito y compensación")
    nuevas = b["contingentes_max"]
    return dict(inicial_nuevo=x["primer_tramo"]-x["credito_previo"], pendiente=pendiente,
                base=x["anticipo_max"]*100/x["compensacion_pct"],
                atm=c["atm_bruto"]-c["coste_atm"],
                nueve=100*(n["ventas"]/n["ventas_2025"]-1),
                trimestre=100*(n["ventas_t3"]/n["ventas_t3_2025"]-1),
                otras=a["noviembre"]-a["septiembre"]-b["acciones"],
                dilucion=100*nuevas/(a["noviembre"]+nuevas))


def m(v):
    return fmt(v/1000)


def entero(v):
    return f"{v:,}".replace(",", ".")


def informe(d):
    r = conciliar(d)
    x, c, n = d["xfab"], d["caja"], d["nueve_meses"]
    a, b = d["capital"], d["claros"]
    fuentes = "\n".join(f"- [{k}]({url})" for k, url in d["fuentes"].items())
    return f"""# Navitas Semiconductor · NVTS · {d['corte']}

**Prioridad de seguimiento — comprobar si los pedidos de prueba pasan a producción.** NVIDIA incluye a Navitas entre varios proveedores de silicio de su ecosistema de 800 V. Navitas ha comprometido capital para fabricar componentes. La demanda de un comprador concreto sigue sin cuantificarse.

## Qué se puede atribuir a NVIDIA

| Evidencia | Interpretación |
|---|---|
| NVIDIA identifica a Navitas junto con otros fabricantes | Participación técnica corroborada. Cuota de mercado y exclusividad desconocidas. |
| Navitas describe una placa de 800 V a 12 V con NVIDIA y un diseño con Microchip | Son colaboraciones distintas. Ninguna permite calcular unidades vendidas. |
| En noviembre la dirección comunicó pedidos para sistemas de transición de ±400 V o 800 V | Esperaba aumentar los suministros en el primer semestre de 2027. Falta conocer comprador, importe y entregas de cada programa. |
| Para sistemas nativos de 800 V, un cliente que atiende a grandes operadores encargó pruebas | No se identificó al cliente como NVIDIA. La dirección esperaba producción antes de terminar 2027 y una contribución relevante en 2028. |

Los pedidos mencionados en la conferencia pueden solaparse con la cartera. Se mantienen sin importe en el [catálogo](PROVEEDORES_EMERGENTES.md). Navitas incluye también redes y energía en su categoría de infraestructura de IA.

## X-FAB · Navitas es quien compra

El contrato del 11 de diciembre de 2026 reserva capacidad de fabricación de carburo de silicio en Texas hasta el 31 de diciembre de 2035. No se asigna esa capacidad a una placa o cliente específico. Importes en millones de USD.

| Tramo | M USD | Condición |
|---|---:|---|
| Primero | {m(x['primer_tramo'])} | Incluye {m(x['credito_previo'])} previos. El efectivo nuevo implícito es {m(r['inicial_nuevo'])} según el 8-K. |
| Segundo trimestre de 2027 | {m(x['t2_2027'])} | Fecha prevista, sujeta a hitos de producción. |
| Segundo trimestre de 2028 | {m(x['t2_2028'])} | Fecha prevista, sujeta a hitos de producción. |

**Exposición por capacidad ociosa.** Quedan {m(r['pendiente'])} M sujetos a hitos. Además, Navitas asume costes fijos de capacidad comprometida sin utilizar hasta {m(x['tope_ocioso_anual'])} M por año natural. Se descuentan los mismos costes que X-FAB recupere de otro cliente. El tope no representa un gasto previsto.

**Recuperación del anticipo.** Desde el primer trimestre de 2029, la compensación ordinaria trimestral equivale al {x['compensacion_pct']} % del procesamiento elegible de obleas facturado y pagado. Para compensar {m(x['anticipo_max'])} M solo por esta vía harían falta **{m(r['base'])} M** de procesamiento acumulado. Los cargos por capacidad ociosa quedan excluidos. El cálculo omite posibles créditos por reventa de capacidad, ayudas públicas y liquidación anticipada. La garantía de la matriz de X-FAB cubre obligaciones de devolución específicas. La recuperación íntegra depende de la causa de terminación.

## Ventas, caja y acciones

En nueve meses hasta septiembre, las ventas sumaron {m(n['ventas'])} M ({fmt(r['nueve'])} % interanual). El tercer trimestre creció un {fmt(r['trimestre'])} %. El distribuidor A concentró el {n['distribuidor_a_pct']} % de las ventas acumuladas. No se identifica al usuario final a partir del distribuidor.

La pérdida operativa fue de {m(-n['operativo'])} M y la neta de {m(-n['neto'])} M. Esta última incluye {m(n['ajuste_earnout'])} M de pérdida por revaloración de obligaciones de pago contingente, ajustada en el estado de flujos.

| Caja consolidada, incluida la restringida | M USD |
|---|---:|
| Inicio de 2026 | {m(c['inicial_total'])} |
| Explotación | {m(c['operacion'])} |
| Inversión | {m(c['inversion'])} |
| Financiación | {m(c['financiacion'])} |
| Cierre de septiembre | {m(c['final_total'])} |

La colocación de acciones en mercado aportó {m(r['atm'])} M después de costes de emisión, ya incluidos en financiación. Los {m(c['disponible'])} M de caja y equivalentes a septiembre preceden a la adquisición de Claros y al contrato definitivo con X-FAB. No representan la caja actual.

El 6 de octubre, Claros supuso unos {m(b['efectivo_neto_aprox'])} M de efectivo neto y {entero(b['acciones'])} acciones. De septiembre al 2 de noviembre, las acciones pasaron de {entero(a['septiembre'])} a {entero(a['noviembre'])}. Tras identificar las de Claros, queda una variación neta de {entero(r['otras'])} acciones sin atribuir aquí. Si se emiten las {entero(b['contingentes_max'])} adicionales por hitos, una posición fija perdería otro {fmt(r['dilucion'])} % de peso relativo sobre la base de noviembre, manteniendo lo demás constante.

## Próximas comprobaciones

1. Cierre de 2026 · separar ingresos de centros de datos, redes y adquisición de Claros. Contrastar caja y anticipos con los pagos comunicados.
2. Primer semestre de 2027 · buscar entregas, aceptación y cobros de los sistemas de transición. Verificar por separado el segundo tramo de X-FAB.
3. Cierre de 2027 · contrastar fabricación en serie de 800 V nativos con los pedidos de prueba. Si se retrasa, revisar capacidad ociosa y plazos de recuperación.

{fuentes}

Reproducir con `python -m herramientas.auditoria_nvts`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
