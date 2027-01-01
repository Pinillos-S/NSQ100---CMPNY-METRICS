"""Applied Optoelectronics. Contratos, crecimiento, caja y capital al corte."""
from herramientas.radar_anclas import RAIZ, leer
from herramientas.materialidad_proveedores import fmt

DATOS = RAIZ / "datos/aaoi_2027-01-01.json"
SALIDA = RAIZ / "informes/AUDITORIA_AAOI.md"


def conciliar(d):
    n, t, c, a = (d[k] for k in ("nueve_meses", "trimestre", "caja", "capital"))
    p = d["acuerdo_noviembre"]
    if d["acuerdo_16t"]["importe"] is not None or any(
            p[k] is not None for k in ("cliente", "ventas_reconocidas", "cobros")):
        raise ValueError("Abrir un nuevo corte y comprobar la atribución")
    if p["minimo_800g_2027"] + p["minimo_laser_2028_29"] != p["total_aprox"]:
        raise ValueError("Revisar compromisos por producto")
    if sum(n[k] for k in ("centros", "catv", "telecom", "otros")) != n["ventas"]:
        raise ValueError("Revisar desglose de ventas")
    if t["operativo"] + t["otros_netos"] - t["impuestos"] != t["neto"]:
        raise ValueError("Revisar resultado trimestral")
    if (sum(c[k] for k in ("inicial", "operacion", "inversion", "financiacion", "cambio"))
            != c["final"] or c["disponible"] + c["restringida"] != c["final"]):
        raise ValueError("Revisar caja y flujos")
    usadas = sum(a[k] for k in ("circulacion", "warrants_convertibles", "incentivos", "planes"))
    if usadas + a["disponibles"] != a["autorizadas"]:
        raise ValueError("Revisar reservas de acciones")
    aumento = n["ventas"] - n["ventas_2025"]
    if aumento <= 0 or t["centros"] <= 0:
        raise ValueError("Se necesita crecimiento y ventas trimestrales positivas")
    trimestre = p["minimo_800g_2027"] / 4
    return dict(aporte=100*(n["centros"]-n["centros_2025"])/aumento,
                peso=100*n["centros"]/n["ventas"], trimestre=trimestre,
                escala=trimestre/t["centros"], digicomm=100*n["digicomm_aprox"]/n["por_cobrar"],
                deficit=c["operacion"]+c["inversion"], usadas=usadas)


def m(v):
    return fmt(v/1000)


def entero(v):
    return f"{v:,}".replace(",", ".")


def informe(d):
    r = conciliar(d)
    n, t, c, a = (d[k] for k in ("nueve_meses", "trimestre", "caja", "capital"))
    p = d["acuerdo_noviembre"]
    fuentes = "\n".join(f"- [{k}]({url})" for k, url in d["fuentes"].items())
    return f"""# Applied Optoelectronics · AAOI · {d['corte']}

**La principal incógnita es la capacidad de entrega.** El mínimo anunciado para 800G en 2027 equivale, como promedio aritmético por trimestre, a {fmt(r['escala'])} veces las ventas de toda la categoría de centros de datos del tercer trimestre de 2026. Conviene verificar primero las entregas estadounidenses y la financiación de la fábrica.

## Compromisos con dos clientes distintos

| Producto | Cobertura anunciada | Qué queda por comprobar |
|---|---|---|
| Transceptores de 1,6 Tb | De junio de 2026 a mayo de 2029, cuota condicionada del {d['acuerdo_16t']['cuota_pct']} % de las compras de determinados productos del cliente | Demanda cubierta, precios máximos y capacidad que AAOI debe aportar. Sin valor fijo divulgado. |
| Transceptores 800G | Segundo cliente, mínimo aproximado de {m(p['minimo_800g_2027'])} M USD durante 2027 | Cantidades fabricadas en EE. UU. desde el primer trimestre, homologación y aceptación. |
| Diodos láser | Mismo segundo cliente, unos {m(p['minimo_laser_2028_29'])} M USD en total entre 2028 y 2029 | Calendario y mezcla de productos. No se repite el importe en cada ejercicio. |

El anuncio del 24 de noviembre cubre diciembre de 2026 a diciembre de 2030. Los dos mínimos suman **{m(p['total_aprox'])} M USD**. La demanda indicativa superior a {m(p['demanda_indicativa_superior_a'])} M USD para el periodo incluye el mercado potencial del acuerdo y no se suma. AAOI asumió un gasto puntual de 2 M USD para acelerar la homologación. El cliente no comprometió capital.

El 10-Q describe por separado un warrant de una filial de Amazon ligado en parte a un umbral de compras acumuladas de 4.000 M USD. Es un incentivo comercial. No identifica al comprador del acuerdo de noviembre. El [catálogo](PROVEEDORES_EMERGENTES.md) conserva vacío el pedido aislado para evitar mezclar compromisos plurianuales con órdenes individuales.

## Prueba de escala

Dividir el mínimo de 800G entre cuatro da {m(r['trimestre'])} M USD frente a {m(t['centros'])} M de ventas trimestrales de centros de datos. No presupone entregas uniformes ni permite convertir dólares en unidades sin precio y mezcla. El segundo acuerdo se anunció después del trimestre.

El 5 de noviembre AAOI comunicó una capacidad de equipos próxima a 330.000 unidades al mes y objetivos superiores a 500.000 al cierre de 2026 y a un millón al cierre de 2027 para 800G y 1,6 Tb conjuntamente. La conexión eléctrica y las obras en EE. UU. sufrían retrasos. Comprobar capacidad homologada, rendimiento de fabricación y unidades expedidas por separado.

## Crecimiento y cobros

De enero a septiembre de 2026, los centros de datos aportaron {m(n['centros'])} M USD de {m(n['ventas'])} M de ventas ({fmt(r['peso'])} %) y explicaron el **{fmt(r['aporte'])} % del incremento interanual** del grupo. La categoría incluye usos distintos de la IA.

En el tercer trimestre, el resultado operativo de {m(t['operativo'])} M más {m(t['otros_netos'])} M de otros ingresos netos y menos {m(t['impuestos'])} M de impuestos dejó {m(t['neto'])} M de beneficio neto. En nueve meses las pérdidas operativa y neta fueron {m(-n['operativo'])} y {m(-n['neto'])} M.

Digicomm, principalmente televisión por cable, representó el {fmt(n['digicomm_ventas_pct'])} % de las ventas acumuladas y aproximadamente el {fmt(r['digicomm'])} % de las cuentas a cobrar a septiembre. AAOI concedió plazos más largos y declaró buen historial de cobro. La concentración justifica revisar vencimientos sin inferir impago.

## Financiación de la expansión

| Caja consolidada, incluida la restringida | M USD |
|---|---:|
| Inicio de 2026 | {m(c['inicial'])} |
| Explotación | {m(c['operacion'])} |
| Inversión | {m(c['inversion'])} |
| Financiación | {m(c['financiacion'])} |
| Cambio de divisa | {m(c['cambio'])} |
| 30 de septiembre | {m(c['final'])} |
| De la cual, disponible | {m(c['disponible'])} |

Explotación e inversión absorbieron {m(-r['deficit'])} M. En explotación, clientes y existencias consumieron {m(-c['clientes']-c['existencias'])} M y el aumento de cuentas por pagar aportó {m(c['proveedores'])} M. La inversión incluye {m(-c['equipos'])} M en inmovilizado y {m(-c['anticipos_equipos_y_otros'])} M en anticipos de equipos y otros conceptos. La financiación ya incluye {m(c['emisiones_netas'])} M netos de emisiones de acciones.

Tras septiembre, AAOI formalizó una línea renovable de 30 M y préstamos a plazo comprometidos de 170 M para equipos. También compró instalaciones por 102,25 M antes de ajustes. Los límites de crédito no acreditan desembolsos. Estos datos no permiten reconstruir la caja actual.

## Junta del {a['junta']}

Al {a['fecha_base']} había {entero(a['circulacion'])} acciones ordinarias en circulación. Con reservas e incentivos se utilizaban {entero(r['usadas'])} de {entero(a['autorizadas'])} autorizadas. Quedaban {entero(a['disponibles'])} disponibles según la convocatoria, que excluye las posibles emisiones del programa de noviembre de hasta {m(a['atm_max'])} M USD.

Se propone elevar la autorización a {entero(a['propuesta'])} acciones ordinarias. La aprobación por sí sola no diluye al accionista. Comprobar el resultado, las acciones efectivamente vendidas, su precio y el uso de los fondos.

**Siguiente control.** Contrastar la junta con el siguiente 10-K y los resultados del primer trimestre de 2027. Revisar envíos, margen operativo, cobros y anticipos. Un retraso de homologación o un aumento de inventario sin ventas equivalentes debilitaría la tesis.

{fuentes}

Reproducir con `python -m herramientas.auditoria_aaoi`.
"""


if __name__ == "__main__":
    print(informe(leer(DATOS)), end="")
