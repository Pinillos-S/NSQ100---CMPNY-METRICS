"""Prueba histórica de cobertura de caja, sin imputar fondos de proyectos."""
from datetime import date
from math import isfinite

from herramientas.expectativas import CAPTURA, RAIZ, conciliar, fmt, leer, pct

DATOS = RAIZ / "datos/liquidez_2026-09.json"


def calcular(f):
    meses = f["meses"]
    if type(meses) is not int or meses not in (3, 6, 9, 12):
        raise ValueError("Periodo de flujo inválido")
    for campo in ("caja", "restringida", "flujo", "equipo", "depositos", "deuda_cp"):
        x = f[campo]
        if x is None and campo == "restringida":
            continue
        if type(x) not in (int, float) or not isfinite(x) or (campo != "flujo" and x < 0):
            raise ValueError(f"Importe inválido en {campo}")
    inversion = f["equipo"] + f["depositos"]
    caja, flujo = f["caja"], f["flujo"]

    def cobertura(gasto):
        return caja * meses / (gasto - flujo) if gasto > flujo else None

    def necesidad(fraccion):
        return max(0, (fraccion * inversion - flujo) * 12 / meses - caja)

    return dict(inversion=inversion, saldo=flujo-inversion, operacion=cobertura(0),
                total=cobertura(inversion), mitad=necesidad(0.5), brecha=necesidad(1))


def emision(brecha, precio, acciones):
    """Prueba puntual al precio de captura. Las acciones se expresan en unidades."""
    if not all(type(x) in (float, int) and isfinite(x) for x in (brecha, precio, acciones)):
        raise ValueError("Cifra de emisión inválida")
    if brecha < 0 or precio <= 0 or acciones <= 0:
        raise ValueError("Base de emisión inválida")
    nuevas = 0.25 * brecha * 1e6 / precio
    return nuevas / 1e6, nuevas / (acciones + nuevas)


def plazo(x):
    if x is None:
        return "sin consumo neto"
    return ">36" if x > 36 else fmt(x)


def informe(datos, captura):
    if set(datos) != set(captura["empresas"]) or captura["fecha"] != "2027-01-01":
        raise ValueError("Revisar cobertura y fecha de precios")
    balance, prueba, capital, notas = [], [], [], []
    for tk, f in sorted(datos.items()):
        fila = captura["empresas"][tk]
        cierre = date.fromisoformat(f["cierre"])
        prefijo = f"https://www.sec.gov/Archives/edgar/data/{fila['cik']}/"
        if (cierre.strftime("%Y-%m") != "2026-09" or not f["fuentes"]
                or not all(url.startswith(prefijo) for url in f["fuentes"])
                or not f["deuda"].strip() or not f["inversion"].strip()):
            raise ValueError(f"Revisar evidencia de {tk}")
        r = calcular(f)
        restringida = "s/d" if f["restringida"] is None else fmt(f["restringida"], 2)
        balance.append(f"| {tk} | {cierre} | {f['meses']} | {fmt(f['caja'],2)} | {restringida} | "
                       f"{fmt(f['flujo'],2)} | {fmt(r['inversion'],2)} | {fmt(r['saldo'],2)} | {fmt(f['deuda_cp'],2)} |")
        prueba.append(f"| {tk} | {plazo(r['operacion'])} | {plazo(r['total'])} | "
                      f"{fmt(r['mitad'],2)} | {fmt(r['brecha'],2)} |")
        if r["brecha"] > 0:
            _, saldo = conciliar(tk, fila, captura["fecha"])
            precio = fila["precio_usd"]
            nuevas, perdida = emision(r["brecha"], precio, saldo["total"])
            capital.append(f"| {tk} | {fmt(r['brecha']/4,2)} | {fmt(precio,2)} | "
                           f"{fmt(nuevas,2)} | {pct(perdida)} |")
        enlaces = " · ".join(f"[SEC {i}]({url})" for i, url in enumerate(f["fuentes"], 1))
        notas += [f"### {tk}", "", f"**Deuda** · {f['deuda']}", "",
                  f"**Inversión y financiación** · {f['inversion']}", "", enlaces, ""]
    return "\n".join([
        "# Cobertura de caja y necesidades de capital · septiembre de 2026", "",
        "Prueba histórica con información revisada al 1 de enero de 2027. Los meses se cuentan desde cada cierre de septiembre. No indican la caja disponible hoy ni una fecha de insolvencia. Importes en millones de USD salvo indicación.", "",
        "## Cuánto cubriría la caja sin nuevas entradas de financiación", "",
        "| Empresa | Meses solo operación | Meses con inversión | Brecha a 12 meses con el 50 % de inversión | Brecha a 12 meses con inversión completa |",
        "|---|---:|---:|---:|---:|", *prueba, "",
        "Meses de cobertura = caja libre × meses observados / (inversión − flujo operativo). Para aislar la operación se omite la inversión. Si el flujo cubre el gasto, no se proyecta una fecha de agotamiento. Por encima de 36 meses se evita dar precisión a extrapolaciones largas.", "",
        "La brecha mide cuánto excedería el consumo de doce meses a la caja inicial si se repitiera el ritmo observado, con el 50 % o el 100 % del gasto en activos y el mismo flujo operativo. Se limita a cero si hay excedente. Reducir la inversión podría impedir entregas o incumplir compromisos.", "",
        "En la prueba se excluyen fondos restringidos, nuevas emisiones, ventas de activos, disposiciones de créditos ni amortizaciones del principal. Cuando las obras cuentan con fondos propios del proyecto, esta prueba puede exagerar mucho la necesidad de financiación externa. También puede infravalorarla si hay pagos extraordinarios. No se agregan los planes de inversión al gasto extrapolado.", "",
        "## Datos de partida", "",
        "| Empresa | Cierre | Meses de flujo | Caja libre | Caja restringida | Flujo operativo | Inversión | Flujo tras inversión | Deuda corriente seleccionada |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|", *balance, "",
        "Caja libre significa efectivo y equivalentes fuera de las partidas restringidas identificadas. No se presupone que todo sea transferible a la matriz. s/d indica que no se ha separado una cifra. La inversión recoge pagos por inmovilizado material y depósitos identificados de equipo. Se excluyen adquisiciones de empresas, intangibles y compras de activos financieros.", "",
        "La deuda corriente seleccionada refleja préstamos y bonos del balance o principal exigible durante el primer año según las notas. Excluye arrendamientos y conversiones opcionales. Se informa aparte porque el valor contable puede diferir del efectivo exigible y el año natural 2027 difiere de los doce meses posteriores al cierre.", "",
        "## Si se emitiesen acciones para cubrir una cuarta parte de la brecha", "",
        "| Empresa | Capital hipotético | USD por acción | Nuevas acciones (millones) | Pérdida relativa de participación |",
        "|---|---:|---:|---:|---:|", *capital, "",
        "Solo se muestran brechas positivas con inversión completa. El 25 % es un supuesto de sensibilidad. Se usan [precios y acciones de la captura conciliada](EXPECTATIVAS.md), posteriores al balance, sin descuento ni costes. La pérdida de participación de quien no suscribe equivale a acciones nuevas / acciones posteriores. Esta simulación es independiente de los warrants y de las [pruebas anteriores](ESCENARIOS_EMPRESA.md).", "",
        "## Vencimientos, compromisos y datos que faltan", "", *notas,
        "[Trayectorias de crecimiento y entregas](VIABILIDAD_CRECIMIENTO.md)"])


if __name__ == "__main__":
    print(informe(leer(DATOS), leer(CAPTURA)))
