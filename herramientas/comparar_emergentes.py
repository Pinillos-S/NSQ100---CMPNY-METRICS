"""Compara estados consolidados sin convertir hitos comerciales en ventas."""
from herramientas import auditoria_supx, auditoria_tgen, auditoria_tssi
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/comparativa_emergentes_2027-01-01.json"
SALIDA = RAIZ / "informes/COMPARATIVA_EMERGENTES.md"


def margenes(x):
    if (x["ventas"] <= 0 or x["ventas"] - x["coste"] != x["bruto"]
            or x["bruto"] - x["gastos"] != x["operativo"]):
        raise ValueError("Revisar ventas, costes y resultado operativo")
    return tuple(100 * x[k] / x["ventas"] for k in ("bruto", "operativo", "flujo"))


def comprobar(d, s, t, g):
    if d["unidad"] != "USD" or {x["corte"] for x in (d, s, t, g)} != {"2027-01-01"}:
        raise ValueError("Revisar unidades o cortes")
    e = d["empresas"]
    if set(e) != {"TSSI", "SUPX", "TGEN"}:
        raise ValueError("Revisar el universo de la comparación")
    for tk, x in e.items():
        periodo = ("2025-07-01", "2026-06-30") if tk == "SUPX" else ("2026-01-01", "2026-09-30")
        if (x["inicio"], x["fin"]) != periodo:
            raise ValueError("Periodo incompatible con la auditoría")
        margenes(x)
    if (e["SUPX"]["ventas"] != round(s["fy26"]["ventas_m"] * 1e6)
            or e["SUPX"]["flujo"] != round(s["fy26"]["flujo_operativo_m"] * 1e6)
            or e["TGEN"]["flujo"] != g["caja"]["operacion_9m"]
            or e["TSSI"]["fuente"] != t["informe"]):
        raise ValueError("Discrepancia con los cortes individuales")
    if any(v is not None for k, v in s["woodman"].items()
           if k not in ("pedido_m", "anticipo_pct", "fecha_anticipo_declarado")):
        raise ValueError("Revisar los hitos de WOODMAN")


def millones(x):
    return fmt(x / 1e6)


def informe(d):
    s, t, g = (leer(m.DATOS) for m in (auditoria_supx, auditoria_tssi, auditoria_tgen))
    comprobar(d, s, t, g)
    anticipo, resto = auditoria_supx.pagos(s["woodman"])
    ts, tg = auditoria_tssi.conciliar(t), auditoria_tgen.conciliar(g)
    e = d["empresas"]
    a, b, c = e["TSSI"], e["SUPX"], e["TGEN"]
    filas = []
    for tk in ("TSSI", "TGEN", "SUPX"):
        x = e[tk]
        mb, mo, fc = margenes(x)
        filas.append(f"| [{tk}]({x['fuente']}) | {x['inicio']} a {x['fin']} | {millones(x['ventas'])} | "
                     f"{fmt(mb)} % | {fmt(mo)} % | {millones(x['flujo'])} | {fmt(fc)} % |")
    tabla = "\n".join(filas)
    return f"""# SuperX, TSS y Tecogen · Comparativa al {d['corte']}

**TSS ofrece la evidencia más sólida de actividad rentable en integración. SuperX tiene la comprobación más urgente. Tecogen depende de que la financiación se traduzca en instalaciones.** La prioridad de investigación responde a qué documento podría cambiar antes la conclusión. No estima rentabilidad bursátil.

## Qué respalda la exposición a la IA

| Empresa | Evidencia y oportunidad | Qué limita la conclusión |
|---|---|---|
| [TSS](AUDITORIA_TSSI.md) | Integra racks y cobra por capacidad. El segmento aportó el {fmt(ts['peso'])} % del beneficio bruto del tercer trimestre. | Incluye logística y alquiler. Un fabricante representa el {t['cliente']['ventas_pct']} % de las ventas. Si cancela por conveniencia, subsiste la cuota fija y desaparece el volumen mínimo. Se desconoce la cobertura exacta. |
| [SuperX](AUDITORIA_SUPX.md) | Pedido de WOODMAN por {fmt(s['woodman']['pedido_m'])} M USD. Anticipo aproximado de {fmt(anticipo)} M según el emisor. | Los {fmt(resto)} M restantes según el pacto inicial no son un saldo actual verificado. Faltan aceptación y margen. El pedido no se suma al agregado que incluye [Apex AI](AUDITORIA_APEX_AI.md). |
| [Tecogen](AUDITORIA_TGEN.md) | La refrigeración híbrida podría liberar capacidad eléctrica. Opus Bloom plantea financiar hasta {millones(g['programa']['limite'])} M USD mediante un vehículo condicionado a aprobaciones y acuerdos. | Sin pedido comercial aislado de la demostración para centros de datos. No se asignan al sector la cartera global, el límite financiero ni el margen del grupo. |

## Resultado y efectivo del grupo

Millones de USD salvo porcentajes. Cada símbolo enlaza al estado financiero. Los márgenes y el flujo relativo usan ventas del mismo periodo. Solo TSS y Tecogen comparten fechas. Se conservan las cifras publicadas sin anualizar.

| Empresa | Periodo | Ventas | Margen bruto | Margen operativo | Flujo operativo | Flujo / ventas |
|---|---|---:|---:|---:|---:|---:|
{tabla}

- **TSS.** Obtuvo {millones(a['operativo'])} M de beneficio operativo. Los cambios en cuentas por pagar y gastos devengados ({millones(a['variacion_proveedores_y_devengos'])} M) e ingresos diferidos ({millones(a['variacion_ingresos_diferidos'])} M) presionaron la caja. Revisar si se revierten. Las compras por cuenta de clientes también afectan a la comparación de márgenes.
- **Tecogen.** Los {millones(c['bruto'])} M de beneficio bruto cubrieron el {fmt(100*c['bruto']/c['gastos'])} % de sus gastos operativos. La mejora comercial tendrá que absorber el resto. El vehículo de Opus Bloom no incrementa la caja histórica.
- **SuperX.** El ejercicio precede a WOODMAN. El flujo total incluye 0,24 M positivos de actividades discontinuadas y −74,03 M de actividades continuadas, redondeados por separado. Los gastos operativos alcanzaron {millones(b['gastos'])} M. El estado de flujos recoge {millones(b['remuneracion_acciones'])} M de remuneración en acciones como ajuste sin salida directa de efectivo. Incluso antes de gastos operativos el grupo perdió {millones(-b['bruto'])} M.

## Orden de comprobación

| Prioridad | Próxima evidencia favorable | Qué debilitaría la tesis |
|---|---|---|
| 1 · SuperX | El objetivo de entrega de noviembre de 2026 ya pasó. Buscar en SuperX y Eole cobro, aceptación en Yokohama y coste del equipo. | Cancelación documentada o venta con margen negativo. El silencio mantiene la pregunta abierta. Revisar el convertible antes de julio de 2027. |
| 2 · TSS | En el siguiente informe contrastar cuota fija y deuda de Georgetown, evolución de cobros y margen sin confundir logística con racks. | Menor capacidad facturable o pérdida de protección. Con el resto constante, perder el {fmt(ts['umbral'])} % del beneficio bruto del segmento habría eliminado el beneficio operativo del tercer trimestre. |
| 3 · Tecogen | Buscar firma definitiva, primer proyecto financiado, kW entregados y cobro. Revisar el memorando el {tg['revision']} si no hay novedades antes. | Caducidad sin prórroga o necesidad de emitir capital antes de lograr entregas. |

La relación con la IA describe la actividad económica. Para estimar el efecto del entusiasmo del mercado faltan observaciones comparables de búsquedas, prensa y retornos alrededor de cada hito. Esta comparación no modifica las puntuaciones del radar.

[Pedido de WOODMAN]({s['fuentes']['Pedido y anticipo · 25/08']}) · [Memorando de Tecogen]({g['fuentes']['8-K diciembre']}) · [Condiciones financieras]({g['fuentes']['Condiciones de Opus Bloom']})

Reproducir con `python -m herramientas.comparar_emergentes`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
