"""Reconciliación del 10-Q de TSS y sensibilidad estática del trimestre."""
from datetime import date

from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/tssi_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_TSSI.md"


def conciliar(d):
    t = d["trimestre_2026_09"]
    if d["unidad"] != "miles de USD" or any(v is not None for v in d["georgetown"].values()):
        raise ValueError("Revisar unidades o abrir otro corte con las condiciones nuevas")
    ventas = t["servicios_integracion"] + t["renta"]
    bruto = ventas - t["coste_servicios"] - t["depreciacion_directa"] - t["coste_renta"]
    grupo = t["ventas_grupo"] - t["coste_grupo"]
    op = grupo - t["gastos_operativos"]
    if (ventas, bruto, grupo, op) != (t["ventas_segmento"], t["bruto_segmento"],
                                     t["bruto_grupo"], t["operativo"]):
        raise ValueError("El detalle no cuadra con la cuenta de resultados o la nota 12")
    g, b = d["grupo_2027_al_30_09"], d["berry_creek"]
    inicio, fin = (date.fromisoformat(b[k]) for k in ("fin_cliente", "fin_alquiler"))
    return dict(peso=100*bruto/grupo, umbral=100*op/bruto,
                pagos=g["principal"] + g["alquileres"],
                meses=12*(fin.year-inicio.year) + fin.month-inicio.month,
                escenarios=[(p, op - bruto*p/100) for p in (0, 10, 20, 30)])


def informe(d):
    r = conciliar(d)
    c, t = d["cliente"], d["trimestre_2026_09"]
    g, b = d["grupo_2027_al_30_09"], d["berry_creek"]
    filas = "\n".join(f"| {p} % | {fmt(valor)} |" for p, valor in r["escenarios"])
    return f"""# TSS (TSSI) · ¿Qué protege el mínimo contractual?

Corte {d['corte']} · [Proveedores emergentes](PROVEEDORES_EMERGENTES.md) · Importes en {d['unidad']}.

**Protección parcial.** Si el cliente cancela por conveniencia, conserva la obligación de pagar la cuota fija y queda liberado del volumen mínimo. TSS estima que los mínimos cubren la mayor parte del coste de la planta de Georgetown y del servicio de la deuda de su adaptación de 2025. El 10-Q no desglosa la cuota ni el coste anual comparable. La cobertura exacta queda sin calcular.

El mismo fabricante estadounidense representó el {c['ventas_pct']} % de las ventas tanto del trimestre como de los nueve meses y el {c['cuentas_comerciales_pct']} % de los saldos comerciales por cobrar a septiembre. Ampliar servicios al mismo comprador mantiene la concentración. El informe no lo identifica por nombre.

## Cómo cambia el derecho a facturar

| Situación | Efecto según TSS |
|---|---|
| Menos pedidos o faltan componentes del cliente | Con el contrato vigente, el cliente paga por mantener personal para un mínimo semanal. TSS debe intentar reducir el coste del personal ocioso. |
| Parada de TSS o falta de personal | Baja la tarifa según lo producido o lo que podía producirse con el personal disponible. También puede bajar el coste laboral. |
| Cancelación por conveniencia del cliente | Subsiste la cuota fija. No se presupone facturación por capacidad mínima. |
| El cliente rescinde por incumplimiento material de TSS, o TSS rescinde sin incumplimiento material del cliente | Se pierde la protección futura. TSS sigue respondiendo del alquiler y de la deuda. |

La modificación de diciembre de 2025 añadió dos años y ajustó precios por potencia e inversión. De los 57,1 millones invertidos hasta septiembre, 13,3 millones entraron en servicio en el tercer trimestre. El emisor condicionaba ingresos adicionales a otra modificación prevista. No se añade esa mejora al cálculo.

## Cuánto margen está en juego

En el tercer trimestre de 2026, servicios ({t['servicios_integracion']}) y renta de Round Rock ({t['renta']}) sumaron {t['ventas_segmento']} en el segmento de integración. Tras costes de servicio ({t['coste_servicios']}), depreciación directa ({t['depreciacion_directa']}) y coste de la renta ({t['coste_renta']}), aportó **{t['bruto_segmento']} de {t['bruto_grupo']} de beneficio bruto consolidado ({fmt(r['peso'])} %)**. El segmento también incluye logística. Atribuirlo entero a los racks sobrestimaría su contribución.

El grupo ganó {t['operativo']} en explotación. Si el resto del negocio y los gastos operativos permanecen constantes, basta perder **{fmt(r['umbral'])} % del beneficio bruto del segmento** para llegar a cero ({t['operativo']} / {t['bruto_segmento']}). Este ejercicio mide sensibilidad al margen. No permite inferir una caída equivalente de pedidos.

| Caída del beneficio bruto del segmento | Resultado operativo del grupo |
|---:|---:|
{filas}

## Pagos de 2027 y plazos

El calendario consolidado a septiembre recoge {g['principal']} de principal y {g['alquileres']} de alquileres, **{r['pagos']} en total** antes de intereses, costes variables y Berry Creek. Las rentas previstas a recibir ({g['rentas_a_recibir']}) se mantienen separadas de la cuota de integración. El total agrupa varias instalaciones y no sirve como denominador para Georgetown.

Berry Creek añade aproximadamente {b['pagos_fijos_aprox']} de pagos fijos durante todo el contrato. El acuerdo con el cliente termina el {b['fin_cliente']} y el alquiler el {b['fin_alquiler']}. Quedan {r['meses']} meses sin cobertura demostrada si no se prorroga. La nota 13 identifica a Neovia, parte vinculada, como operador.

## Qué comprobar en el siguiente informe

1. Buscar la modificación firmada, tarifa fija, duración restante y coste de la planta más intereses y principal del mismo periodo. Solo entonces calcular la cobertura.
2. Contrastar capacidad semanal disponible, descuentos por paradas y cobros del cliente. Una obligación de pago no demuestra cobro.
3. Separar las rentas y costes de Berry Creek del margen de integración. Revisar la cobertura bancaria mínima de 1,25 veces y el apalancamiento máximo de 2 veces. TSS declaró cumplimiento a septiembre.

Fuentes del emisor · [10-Q a septiembre de 2026](<{d['informe']}>), cuenta de resultados, concentración, notas 3, 12 y 13, tablas de arrendamientos y análisis de gestión sobre integración. [Comunicado trimestral](<{d['resultados']}>), contexto de expansión.

Reproducir con `python -m herramientas.auditoria_tssi`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
