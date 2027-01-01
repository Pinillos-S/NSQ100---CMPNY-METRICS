"""Eos Energy. Separa el proyecto de MN8, el grupo y los cobros posteriores."""
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt

DATOS = RAIZ / "datos/eose_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_EOSE.md"


def conciliar(d):
    p, n, t = d["mammoth"], d["nueve_meses"], d["trimestre"]
    c, f, a = d["caja"], d["creditos_45x"], d["capital"]
    if any(p[k] is not None for k in ("precio", "ingreso", "cobro")):
        raise ValueError("Revisar la atribución comercial en un corte nuevo")
    if n["ventas"] - n["coste"] != n["bruto"] or n["bruto"] - n["gastos"] != n["operativo"]:
        raise ValueError("Revisar resultados")
    if (sum(c[k] for k in ("inicial_total", "operacion", "inversion", "financiacion"))
            != c["final_total"] or c["libre"] + c["restringida"] != c["final_total"]):
        raise ValueError("Revisar caja consolidada y restricciones")
    if not 0 <= f["recibido_aprox"] <= f["neto_min"] <= f["neto_max"]:
        raise ValueError("Revisar pagos 45X")
    if sum(a["por_emision"].values()) != a["warrants"]:
        raise ValueError("Revisar warrants con la nota de beneficio por acción")
    sem_ventas = n["ventas"] - t["ventas"]
    sem_vinc = n["vinculadas"] - t["vinculadas"]
    if not (0 <= sem_vinc <= sem_ventas and 0 <= t["vinculadas"] <= t["ventas"]):
        raise ValueError("Revisar ventas vinculadas")
    return dict(horas=p["mwh"]/p["mw"], peso=100*n["vinculadas"]/n["ventas"],
                peso_sem=100*sem_vinc/sem_ventas, peso_tri=100*t["vinculadas"]/t["ventas"],
                margen=100*n["bruto"]/n["ventas"], margen_tri=100*(1-t["coste"]/t["ventas"]),
                ajuste=sum(n[k] for k in n if k.startswith("cambio_")),
                pendiente=[f[k]-f["recibido_aprox"] for k in ("neto_min", "neto_max")],
                historica=100*(1-a["dic_2025"]/a["sep_2026"]),
                adicional=100*a["warrants"]/(a["sep_2026"]+a["warrants"]))


def m(x):
    return fmt(x/1000)


def entero(x):
    return f"{x:,}".replace(",", ".")


def informe(d):
    r = conciliar(d)
    p, n, c, f, a = (d[k] for k in ("mammoth", "nueve_meses", "caja", "creditos_45x", "capital"))
    fuentes = "\n".join(f"- [{k}]({url})" for k, url in d["fuentes"].items())
    return f"""# Eos Energy · EOSE · {d['corte']}

**Prioridad de seguimiento — margen industrial y ventas a terceros.** El proyecto con MN8 demuestra una aplicación concreta para centros de datos. El calendario de la batería se extiende hasta {p['operacion_prevista']}. El grupo sigue consumiendo caja y su dependencia de partes vinculadas aumentó durante el tercer trimestre.

## Qué compra Google

MN8 será propietaria y operadora de Mammoth Solar, en Virginia Occidental. Google comprará energía, capacidad y atributos de energía limpia del proyecto. Eos aportará baterías de zinc Z3 de {p['mw']} MW y {p['mwh']} MWh, equivalentes a {r['horas']:g} horas a potencia nominal. Los 280 MWh de litio corresponden a otra tecnología.

El anuncio prevé operación solar en 2028, almacenamiento de litio en 2029 y zinc en {p['operacion_prevista']}. La puesta en servicio puede ser posterior a la facturación de equipos. El acuerdo de suministro con MN8 de 2025 contemplaba hasta 750 MWh. El posible solapamiento impide sumar ambos anuncios. Falta identificar la entidad que firma la orden específica, el precio, los anticipos y la aceptación. No hay base para atribuir una compra directa de baterías a Google.

## Calidad de las ventas

Cifras consolidadas en millones de USD. Los periodos terminan en septiembre de 2026 salvo el primer semestre.

| Métrica | Primer semestre | Tercer trimestre | Nueve meses |
|---|---:|---:|---:|
| Ventas vinculadas / ventas | {fmt(r['peso_sem'])} % | {fmt(r['peso_tri'])} % | {fmt(r['peso'])} % |

Eos posee un 36 % de Frontier Power USA (FPUSA) y aplica el método de la participación. Declaró {m(n['vinculadas'])} M de ventas vinculadas por contratos con FPUSA y afiliadas sobre {m(n['ventas'])} M totales. No se asignan esas ventas a Mammoth. Revisar la nota sobre partes vinculadas y los cobros por separado.

El margen bruto fue del {fmt(r['margen'])} % en nueve meses y del {fmt(r['margen_tri'])} % en el trimestre. La pérdida operativa de {m(-n['operativo'])} M coexistió con un beneficio neto de {m(n['neto'])} M antes del ajuste de preferentes. Tres ganancias por valoración de warrants y derivados sumaron {m(r['ajuste'])} M. Son ajustes contables y no acreditan rentabilidad industrial.

## Caja y financiación

| Conciliación de enero a septiembre | M USD |
|---|---:|
| Inicial, incluida caja restringida | {m(c['inicial_total'])} |
| Explotación | {m(c['operacion'])} |
| Inversión | {m(c['inversion'])} |
| Financiación | {m(c['financiacion'])} |
| Final, incluida caja restringida | {m(c['final_total'])} |
| De la cual estaba restringida | {m(c['restringida'])} |
| Disponible al 30 de septiembre | {m(c['libre'])} |

La inversión ya incluye {m(-c['fpusa'])} M aportados en efectivo a FPUSA. Las emisiones de julio y agosto financiaron esa inversión. La línea del Departamento de Energía tenía unos 99,5 M disponibles bajo condiciones para costes elegibles. No se suman a la caja.

**Actualización del 22 de diciembre.** Eos declaró haber recibido unos {m(f['recibido_aprox'])} M por créditos fiscales 45X. El rango neto de {m(f['neto_min'])} a {m(f['neto_max'])} M incluye ese primer pago. Restarían aproximadamente {m(r['pendiente'][0])} a {m(r['pendiente'][1])} M en cuotas trimestrales hasta mayo de 2028, sujetos a créditos elegibles. Es una fuente de liquidez sin emisión de acciones. No permite reconstruir la caja actual ni proyectar ventas.

## Participación del accionista

Con una posición fija, el paso de {entero(a['dic_2025'])} a {entero(a['sep_2026'])} acciones en circulación entre diciembre y septiembre redujo el peso relativo del titular un {fmt(r['historica'])} %. Se calcula como uno menos el cociente entre las acciones iniciales y las finales.

El ejercicio íntegro uno por uno de los {entero(a['warrants'])} warrants de las cuatro emisiones identificadas a 5,481 USD supondría una reducción adicional del {fmt(r['adicional'])} % sobre la base de septiembre. Se dividen las nuevas acciones entre el total posterior. Es una sensibilidad parcial. Excluye convertibles, preferentes y otros instrumentos. El ejercicio puede ser sin efectivo en algunos casos.

## Próxima revisión

1. Contrastar en el cierre anual el margen bruto, las ventas fuera de FPUSA y los cobros. Una mejora de valoración de derivados por sí sola deja abierta la tesis.
2. Conciliar las cuotas 45X con movimientos de caja reales, financiación del DOE y acciones en circulación.
3. Buscar en Eos y MN8 una orden valorada y calendario de fabricación. Revisar retrasos o cambios de alcance antes de asignar ingresos.

{fuentes}

[Catálogo de proveedores](PROVEEDORES_EMERGENTES.md) · Reproducir con `python -m herramientas.auditoria_eose`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
