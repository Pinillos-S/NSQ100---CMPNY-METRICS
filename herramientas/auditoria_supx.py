"""Auditoría documental congelada. No modifica fichas ni puntuaciones."""
from math import isclose
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt, porcentaje

DATOS = RAIZ / "datos/supx_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_SUPX.md"


def pagos(x):
    total, pct = x["pedido_m"], x["anticipo_pct"]
    if not total > 0 or not 0 <= pct <= 100:
        raise ValueError("Revisar pedido y anticipo")
    anticipo = total*pct/100
    return anticipo, total-anticipo


def financiacion(x, convertir=False, ejercer=False, dias=365):
    if ejercer and not convertir:
        raise ValueError("Los warrants requieren conversión íntegra")
    if not 0 <= dias <= 365:
        raise ValueError("Periodo fuera del escenario anual")
    principal = x["principal_m"]
    if not isclose(x["acciones_conversion"]*x["conversion_usd"], principal*1e6):
        raise ValueError("El principal no concuerda con las acciones")
    interes = principal*x["tipo_pct"]/100*dias/365
    nuevas = x["acciones_conversion"] if convertir else 0
    warrants = x["warrants_condicionados"] if ejercer else 0
    nuevas += warrants
    return dict(pago=interes if convertir else principal+interes,
                entrada=warrants*x["ejercicio_usd"]/1e6, nuevas=nuevas,
                dilucion=100*nuevas/(x["acciones_tabla_2026_10_29"]+nuevas))


def informe(datos):
    w, f, m = datos["woodman"], datos["fy26"], datos["mercuria"]
    if any(w[k] is not None for k in ("saldo_cobrado_m","envio","entrega","aceptacion",
                                      "ventas_reconocidas_m","margen_bruto_pct")):
        raise ValueError("Nueva evidencia. Crear otro corte y revisar la conclusión")
    anticipo, saldo = pagos(w)
    total = w["pedido_m"]
    out = [f"# SuperX AI Technology · SUPX · {datos['corte']}", "",
           "**Mantener en investigación.** El anticipo declarado respalda la existencia de actividad comercial. Faltan pruebas del pago final, la transferencia de control y el margen. No se da por incumplido el pedido ni se modifica la puntuación.", "",
           "## WOODMAN · Servidores B300 para Yokohama", "",
           "Cifras aproximadas en millones de USD. En la nota de hechos posteriores del 20-F figura una orden japonesa del 14 de agosto de 2026 con el mismo importe. El comunicado del 25 de agosto identifica a WOODMAN. Se cuenta una sola vez.", "",
           "| Hito | Evidencia al corte |",
           "|---|---|",
           f"| Pedido de SuperX Japan | {fmt(total)} M USD, equivalente al {porcentaje(total,f['ventas_m'])} de las ventas del ejercicio anterior |",
           f"| Anticipo | Al {w['fecha_anticipo_declarado']} el emisor declaró cerca del {fmt(w['anticipo_pct'])} %, unos {fmt(anticipo)} M USD calculados |",
           f"| Resto pactado | {fmt(saldo)} M USD calculados, pagaderos antes del envío. No se conoce el saldo real a la fecha de corte |",
           "| Envío, entrega y aceptación | Objetivo de entrega a mediados de noviembre de 2026. Sin confirmación específica en los documentos revisados |",
           "| Ingresos y margen | Sin desglose atribuible. Para equipos, SuperX suele reconocer la venta cuando el cliente obtiene el control en el lugar de entrega acordado |", "",
           "### Contraste desde Japón", "",
           "Eole documentó en octubre un memorando de colaboración del 30 de enero con WOODMAN, Digital Dynamic y SuperX AI Industries. Es un antecedente comercial. No acredita la ejecución del pedido de agosto de SuperX Industries. El 30 de noviembre, después del objetivo de entrega, Eole comunicó la adquisición íntegra de WOODMAN por intercambio de acciones. No se ha identificado una garantía de Eole para el pedido.", "",
           "La presentación de Eole menciona 96 equipos B300 en Futaba, Fukushima. El pedido de WOODMAN se refiere a Yokohama. Se descarta la coincidencia del modelo como prueba de entrega. Buscar en los próximos informes de Eole una referencia conjunta al proveedor, Yokohama, recepción y pagos. Una cifra agregada de compras o un anticipo recibido por Eole no confirma un cobro de SuperX.", "",
           "## Calidad de ingresos y caja", "",
           f"En el ejercicio cerrado el 30/06/2026, las ventas fueron {fmt(f['ventas_m'])} M USD y la pérdida neta {fmt(f['perdida_neta_m'])} M. Un cliente concentró el {fmt(f['cliente_pct'])} % de los ingresos. El ejercicio terminó antes de la orden y no identifica a WOODMAN como ese cliente.", "",
           "SuperX agregó más de 1.000 M USD de pedidos y contratos entre el 1 de julio y el 20 de octubre, incluyendo Apex AI y entregas realizadas y futuras. Evitar sumar de nuevo WOODMAN. Esa cifra no permite calcular la cartera pendiente ni las ventas devengadas.", "",
           f"El margen bruto del grupo fue {fmt(f['margen_grupo_pct'])} %. El de servidores y equipos fue {fmt(f['margen_servidores_pct'])} %. Si se reconociera el pedido completo, cada punto de margen supondría {fmt(total*10)} miles de USD de resultado bruto. Prueba de sensibilidad antes de costes corporativos, intereses e impuestos.", "",
           "| Margen bruto supuesto | Resultado bruto (M USD) |",
           "|---:|---:|"]
    for pct in (f["margen_servidores_pct"], 0, 5, 10):
        out.append(f"| {fmt(pct)} % | {fmt(total*pct/100)} |")
    out += ["", f"Caja a junio de {fmt(f['caja_m'])} M USD. Los flujos operativos fueron {fmt(f['flujo_operativo_m'])} M, los de inversión {fmt(f['flujo_inversion_m'])} M y los de financiación +{fmt(f['flujo_financiacion_m'])} M. El aumento de inventarios absorbió unos 31,06 M. La caja histórica precede al convertible y al anticipo. No equivale al efectivo disponible hoy.", "",
            "## Capital y financiación", "",
            "La tabla de titularidad del 29/10/2026 usa 46.238.011 acciones y muestra a Alpha Bridge, Mirae y Mercuria con un 7,14 % cada una y a Anatole con un 5,19 %. La tabla incluye derechos de adquisición y declaraciones de distintas fechas. La posición declarada por Mercuria no demuestra conversión. No se suma una segunda posición al 13G.", "",
            "En julio se emitieron notas por 26,895 M USD a doce meses al 6,22163 % simple, con interés en efectivo. Sensibilidad a 365 días, sin ajustes contractuales. La conversión a 8,15 USD solo puede ser íntegra. Abre warrants a 8,15 USD por dos años. Su ejercicio es opcional y posterior. Las entradas no compensan automáticamente los pagos.", "",
            "| Escenario Mercuria | Pago (M USD) | Entrada por ejercicio (M USD) | Acciones nuevas (millones) | Reducción relativa de participación previa |",
            "|---|---:|---:|---:|---:|"]
    for nombre, convertir, ejercer in [("Reembolso",False,False), ("Conversión",True,False),
                                     ("Conversión y ejercicio completo",True,True)]:
        r = financiacion(m, convertir, ejercer)
        entrada = format(r['entrada'], '.3f').replace('.', ',')
        out.append(f"| {nombre} | {fmt(r['pago'])} | {entrada} | {fmt(r['nuevas']/1e6)} | {fmt(r['dilucion'])} % |")
    out += ["", "La reducción se calcula como nuevas acciones divididas por el total posterior. Se usa la base de la tabla de octubre, sin restar recompras de nuevo. Es un escenario incremental para Mercuria, excluye otras opciones, warrants y futuras emisiones. Antes de actualizar la capitalización, conciliar el saldo con autocartera y conversiones efectivas.", "",
            "## Gobierno y próximos controles", "",
            "El 20-F identifica controles financieros internos ineficaces a junio, con deficiencias de personal contable, auditoría interna, segregación de funciones y sistemas. El 6-K de diciembre informa de la dimisión de Guili Miao, presentada el 14 y aceptada el 18, con apoyo al traspaso hasta el 24. La compañía comunicó una revisión interna preliminar de determinadas operaciones vinculadas posteriores al 1 de julio. El documento no atribuye la dimisión a la revisión ni vincula esta con WOODMAN.", "",
            "1. Verificar por separado el cobro final, el documento de entrega y el reconocimiento de la venta. Una modificación o cancelación requiere documento específico.",
            "2. Contrastar el coste de los equipos y el margen por segmento. Un aumento de ventas con margen negativo dejaría abierta la viabilidad.",
            "3. Revisar el siguiente 6-K, el nombramiento financiero, las conclusiones de la revisión y las medidas correctoras. Antes de julio de 2027, comprobar reembolso o conversión y efectivo disponible.", "",
            "## Documentos", ""]
    out.extend(f"- [{k}]({url})" for k, url in datos["fuentes"].items())
    return "\n".join(out)+"\n"


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
