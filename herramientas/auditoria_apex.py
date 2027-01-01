"""Corte histórico de Apex AI. No asigna a una filial pedidos agregados del grupo."""
from datetime import date
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt, porcentaje

DATOS = RAIZ / "datos/apex_ai_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_APEX_AI.md"


def estructura(e):
    matriz = e["supx_en_tecnologica_pct"] / 100
    filial = e["tecnologica_en_fabricante_pct"] / 100
    socio = e["socio_pacto_pct"] / 100
    if not (0 < matriz <= 1 and 0 < filial <= 1 and 0 < socio <= 1-filial):
        raise ValueError("Revisar participaciones y pacto")
    return dict(indirecta=matriz*filial, minoritarios_intermedia=(1-matriz)*filial,
                otros_directos=1-filial, votos=filial+socio)


def conciliar(d):
    p, e, j = d["pedidos"], d["estructura"], d["junio"]
    if any(p[k] is not None for k in ("total_grupo_usd", "parte_apex_usd",
            "cartera_pendiente_apex_usd", "ventas_externas_apex_usd", "cobros_clientes_apex_usd")):
        raise ValueError("Nueva evidencia comercial. Crear otro corte y revisar la atribución")
    fechas = [date.fromisoformat(x) for x in
              (p["inicio"], e["control"], e["sustitucion_socio"], p["fin"], d["corte"])]
    if not all(a < b for a,b in zip(fechas, fechas[1:])):
        raise ValueError("Cronología incompatible con el corte")
    if (j["aportado_usd"] + j["pendiente_usd"] != j["compromiso_usd"]
            or j["compromiso_cny"]*100 != j["capital_registrado_cny"]*e["tecnologica_en_fabricante_pct"]
            or not 0 <= j["aportado_cny"] <= j["compromiso_cny"]
            or not 0 < j["anticipo_apex_usd"] <= j["total_deudores_vinculados_usd"]):
        raise ValueError("Diferencias en aportaciones o saldos")
    return estructura(e), (fechas[1]-fechas[0]).days


def reparto(resultado, estructura_grupo):
    return {k: resultado*estructura_grupo[k] for k in
            ("indirecta", "minoritarios_intermedia", "otros_directos")}


def entero(x):
    return f"{x:,}".replace(",", ".")


def informe(d):
    s, dias = conciliar(d)
    p, e, j = d["pedidos"], d["estructura"], d["junio"]
    anticipo = j["anticipo_apex_usd"]
    out = [f"# SuperX y Apex AI · {d['corte']}", "",
           f"**La parte de Apex AI en los más de {entero(p['umbral_exclusivo_usd']//1000000)} M USD sigue sin cuantificar.** El 20-F agrupa contratos y pedidos de varias entidades entre el 1 de julio y el 20 de octubre de 2026. Mezcla entregas ejecutadas y futuras. No desglosa para Apex los clientes, los importes individuales, la cartera pendiente, la facturación ni los cobros.", "",
           f"Los primeros {dias} días del intervalo preceden a la toma de control. Para reconstruir el resultado consolidado se necesita identificar tanto la entidad vendedora como la fecha de transferencia de control al cliente. La fecha del pedido por sí sola no determina el ejercicio de reconocimiento.", "",
           "El emisor condiciona la ejecución a disponibilidad de componentes, cumplimiento regulatorio y preparación de los centros. La condición de socio OEM de NVIDIA declarada por SuperX no acredita pedidos de NVIDIA. No se asigna a Apex la orden japonesa de WOODMAN ni se suma al agregado.", "",
           "## Quién controla y quién participa en el resultado", "",
           "| Relación | Peso | Interpretación |", "|---|---:|---|",
           f"| SuperX → Apex AI (Beijing) Technology | {e['supx_en_tecnologica_pct']} % | Participación en la intermediaria |",
           f"| Intermediaria → Apex AI Computing (Beijing) Electronic Manufacturing | {e['tecnologica_en_fabricante_pct']} % | Participación directa de la intermediaria |",
           f"| SuperX → fabricante | **{fmt(100*s['indirecta'])} %** | Participación indirecta simple, producto de las dos anteriores |",
           f"| Pacto en junta | {fmt(100*s['votos'])} % | Votos coordinados en materias pactadas |",
           f"| Pacto en consejo | {fmt(e['voto_consejo_combinado_pct'])} % | Peso combinado de los votos del consejo |", "",
           "Hasta junio se aplicó la puesta en equivalencia por control conjunto. El 10 de julio se pactó el voto con Beijing Huasheng Xintai Data Technology. Tras la transmisión del 35 %, el 11 de septiembre se formalizó el pacto con Beijing Tiancheng Changsheng Information Technology. Son socios de voto. No se han acreditado como clientes.", "",
           "En caso de desacuerdo prevalece la posición de la parte A sobre los asuntos cubiertos, incluidos presupuestos, decisiones relevantes, distribución de beneficios y presidencia. SuperX declara consolidación desde el 10 de julio. El pacto de septiembre prevé tres años y negociación de renovación. Revisar su continuidad en septiembre de 2029 o antes si cambia el socio.", "",
           "**Identidad pendiente de conciliar.** La nota 27 y el anexo 8.1 atribuyen la posición a Apex Technology. Las traducciones de ambos pactos llaman a la parte A SuperX (Beijing) Technology Co., Ltd. y muestran el mismo código 91110108MAK6E3DG7H. Se sigue el perímetro declarado por el emisor. Para unificar los nombres en el registro falta contrastar el código con la denominación local de la intermediaria.", "",
           "## Financiación a 30 de junio de 2026", "",
           "| Concepto | Importe |", "|---|---:|",
           f"| Capital registrado del fabricante | {entero(j['capital_registrado_cny'])} CNY |",
           f"| Compromiso de la intermediaria | {entero(j['compromiso_cny'])} CNY · {entero(j['compromiso_usd'])} USD |",
           f"| Capital aportado | {entero(j['aportado_cny'])} CNY · {entero(j['aportado_usd'])} USD |",
           f"| Capital pendiente a esa fecha | {entero(j['compromiso_cny']-j['aportado_cny'])} CNY · {entero(j['pendiente_usd'])} USD |",
           f"| Valor contable de la inversión | {entero(j['inversion_contable_usd'])} USD |",
           f"| Saldo a cobrar de Apex por anticipos | **{entero(anticipo)} USD** |", "",
           f"Los anticipos equivalían al {porcentaje(anticipo,j['total_deudores_vinculados_usd'])} de los saldos a cobrar de partes vinculadas y a {fmt(anticipo/j['aportado_usd'])} veces el capital aportado por la intermediaria en USD. Se usaron principalmente para pagar inventario por cuenta de Apex. Eran exigibles a demanda, sin interés ni garantía. Los valores en ambas monedas proceden del informe, sin imponer un tipo de cambio común.", "",
           "Al consolidar, el saldo interno se elimina contablemente. Esa eliminación no genera caja. Los 13,135 M USD cobrados en septiembre que menciona la nota 27 se refieren a otros préstamos de la nota 6. No se imputan a estos anticipos. El 6-K de diciembre no identifica a Apex como objeto de la revisión interna.", "",
           "## Sensibilidad por cada 10 M USD de resultado neto", "",
           "Ejemplo proporcional tras ajustes intragrupo, sin preferencias especiales ni costes de la intermediaria. Se separan las dos capas de minoritarios. No se calcula una cuota de pedidos, ingresos o dividendos.", "",
           "| Resultado hipotético de Apex | SuperX | Otros socios de la intermediaria | Otros socios directos de Apex |",
           "|---:|---:|---:|---:|"]
    for resultado in (-10, 10):
        r = reparto(resultado, s)
        out.append("| " + " | ".join(f"{v:.3f}".replace(".", ",") for v in (resultado,*r.values())) + " |")
    out += ["", "## Próximas comprobaciones", "",
            "1. Obtener pedidos individualizados con cliente externo, vendedor legal, fecha e importe. Descontar operaciones intragrupo y duplicados antes de calcular cartera.",
            "2. Conciliar compras financiadas con inventario recibido, coste de ventas, aceptación externa y cobros. Revisar las eliminaciones al incorporar Apex.",
            "3. Buscar en los próximos estados consolidados el resultado atribuible a minoritarios y las restricciones para transferir caja. Mantener sin estimación la contribución si sigue faltando desglose.", "",
            "[Auditoría de SuperX](AUDITORIA_SUPX.md) · [Datos del corte](../datos/apex_ai_2027-01-01.json)", "",
            "## Documentos", ""]
    out.extend(f"- [{k}]({url})" for k,url in d["fuentes"].items())
    return "\n".join(out)+"\n"


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
