"""Prueba mensual desde cada balance. Importes en M USD y acciones en millones."""
from datetime import date
from math import isfinite

from herramientas import escenarios_proveedores as ep
from herramientas.materialidad_proveedores import fmt
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/liquidez_proveedores_2027-01-02.json"
SALIDA = RAIZ / "informes/LIQUIDEZ_PROVEEDORES.md"


def mes(fecha):
    x = date.fromisoformat(fecha + "-01")
    return 12*x.year + x.month-1


def trayectoria(x, ficha, fin, factor):
    inicio = mes(x["fin"][:7])
    meses = mes(fin)-inicio
    caja, principal = ficha["caja"], ficha["principal"]
    inversion = x["flujo"]-x["libre"]
    if (meses < 12 or min(caja, principal, factor, inversion) < 0 or
            not all(map(isfinite, (caja, principal, factor, inversion, x["flujo"])))):
        raise ValueError("Revisar saldos, plazo o factor")
    eventos = {}
    for fecha, importe, concepto, fuente in ficha["eventos"]:
        i = mes(fecha)-inicio
        if not 1 <= i <= meses or not isfinite(importe):
            raise ValueError("Evento fuera de horizonte o sin importe válido")
        eventos[i] = eventos.get(i, 0) + importe
    saldos = []
    for i in range(1, meses+1):
        caja += (x["flujo"] - factor*inversion)/12 + eventos.get(i, 0)
        if i <= 12:
            caja -= principal/12
        saldos.append(caja)
    return saldos


def brecha(saldos):
    return max(0, -min(saldos))


def emision(x, necesidad, descuento):
    if (not all(map(isfinite, (x["acciones"], x["precio"], necesidad, descuento))) or
            min(x["acciones"], x["precio"]) <= 0 or necesidad < 0 or not 0 <= descuento < 100):
        raise ValueError("Financiación inválida")
    nuevas = necesidad/(x["precio"]*(1-descuento/100))
    inicial = x["acciones"]/1e6
    return nuevas, 100*nuevas/(inicial+nuevas)


def calcular(d, mercado):
    if (d["corte"] != "2027-01-02" or d["fin"] != "2027-12" or
            mercado["precio_fecha"] != "2026-12-31" or set(d["empresas"]) != set(ep.ocho.ORDEN)
            or d["factores"] != [0.5, 1, 1.5] or d["descuentos"] != [0, 20, 40]):
        raise ValueError("Universo, corte o escenarios incompatibles")
    return {t: [trayectoria(mercado["empresas"][t], d["empresas"][t], d["fin"], k)
                for k in d["factores"]] for t in ep.ocho.ORDEN}


def informe(d, mercado):
    saldos = calcular(d, mercado)
    tabla, deficit, dilucion, eventos, notas = [], [], [], [], []
    for t, series in saldos.items():
        x, ficha = mercado["empresas"][t], d["empresas"][t]
        ref = series[1]
        falta = brecha(ref)
        primero = next((str(i) for i, v in enumerate(ref, 1) if v < 0), "—")
        efectivo = f"{ficha['caja']:.3f}".replace(".", ",")
        tabla.append(f"| [{t}]({ficha['balance']}) | {x['fin']} | {efectivo} | "
                     f"{fmt(x['libre'])} | {fmt(ficha['principal'])} | {fmt(ref[-1])} | {primero} |")
        deficit.append(f"| {t} | " + " | ".join(fmt(brecha(s)) for s in series) + " |")
        nuevas, _ = emision(x, falta, 20)
        porcentajes = " | ".join(fmt(emision(x, falta, k)[1])+" %" for k in d["descuentos"])
        dilucion.append(f"| {t} | {fmt(x['precio'])} | {fmt(nuevas)} | {porcentajes} |")
        for fecha, importe, concepto, fuente in ficha["eventos"]:
            eventos.append(f"| {t} | {fecha} | {fmt(importe)} | [{concepto}]({d['fuentes'][fuente]}) |")
        nota = ficha["nota"]
        if "linea" in ficha:
            nota += (f" Usando la línea para la brecha de referencia quedarían "
                     f"{fmt(max(0, ficha['linea']-falta))} M sin disponer, antes de intereses y condiciones.")
        notas.append(f"- **{t}**. {nota}")
    return "\n".join([
        "# Liquidez y dilución hasta diciembre de 2027", "",
        "Corte documental del 02/01/2027. Cifras en millones de USD salvo precio y porcentajes. "
        "Cada simulación empieza en el balance enlazado y termina en diciembre de 2027. "
        "Los saldos negativos cuantifican financiación hipotética. No son saldos observados ni fechas de insolvencia.", "",
        "## Si se repitiese el flujo libre histórico", "",
        "El mes 1 es el siguiente al balance. El guion indica que no se cruza cero en el horizonte. "
        "La caja excluye efectivo restringido, inversiones cortas y crédito. Principal recoge pagos seleccionados "
        "de financiación en el balance, repartidos uniformemente en doce meses para la prueba. "
        "Los pagos posteriores singulares se detallan aparte.", "",
        "| Empresa | Balance | Caja | Flujo libre anual | Principal | Saldo simulado final | Primer mes negativo desde balance |",
        "|---|---|---:|---:|---:|---:|---:|", *tabla, "",
        "## Financiación mínima para evitar saldos negativos al cierre de cada mes", "",
        "Se congela el flujo operativo de los [últimos doce meses](OCHO_PROVEEDORES.md). Se multiplica la diferencia "
        "entre flujo operativo y libre por 0,5, 1 o 1,5 y se resta del operativo. Es una aproximación a la inversión "
        "incluida en el flujo libre del proveedor. Puede incluir anticipos. No se vuelve a restar el flujo de inversión total. "
        "No se presupone que una reducción de inversión permita mantener el crecimiento comercial.", "",
        "| Empresa | Inversión al 50 % | Referencia | Inversión al 150 % |", "|---|---:|---:|---:|", *deficit, "",
        "## Si toda la brecha de referencia se cubriera con acciones", "",
        "Emisión teórica única sin comisiones. El precio se reduce respecto al cierre del 31/12/2026. "
        "La dilución mide la reducción de la participación del accionista previo, acciones nuevas divididas por el total posterior. "
        "Se mantienen las [acciones publicadas de partida](../datos/ocho_proveedores_2027-01-01.json). "
        "La capacidad legal y la demanda de mercado pueden impedir la operación.", "",
        "| Empresa | USD | Nuevas a descuento del 20 % (M) | Sin descuento | Descuento 20 % | Descuento 40 % |",
        "|---|---:|---:|---:|---:|---:|", *dilucion, "",
        "## Ajustes posteriores al balance", "",
        "| Empresa | Mes del modelo | Importe | Concepto y fuente |", "|---|---|---:|---|", *eventos, "",
        "El importe de octubre de AAOI es una diferencia aproximada entre el total neto anunciado y el tramo de septiembre. "
        "La liquidación puede diferir del registro contable. Para NVTS el segundo tramo depende de hitos. "
        "Para SUPX el supuesto de reembolso no incluye intereses de demora.", "",
        "## Lectura por empresa", "", *notas, "",
        "## Límites", "",
        "Se usan 15 meses desde septiembre y 18 desde junio para SUPX. No se dispone de una conciliación diaria. "
        "El modelo no incorpora todos los vencimientos posteriores a doce meses, renovación de líneas, pagos intramensuales, "
        "cambios de circulante, costes financieros futuros adicionales ni un colchón de seguridad. Las compras singulares "
        "se superponen a un ritmo histórico que podría no repetirse. Una brecha nula no garantiza solvencia. "
        "La fecha de publicación de las acciones puede ser posterior al balance.", "",
        "[Insumos y fuentes](../datos/liquidez_proveedores_2027-01-02.json) · "
        "Reproducir con `python -m herramientas.liquidez_proveedores`.", ""])


if __name__ == "__main__":
    SALIDA.write_text(informe(leer(DATOS), leer(ep.ocho.DATOS)), encoding="utf-8")
