"""Cribado documental por tamaño y cola de descubrimiento sin altas automáticas."""
import argparse
import math
import re
from datetime import date
from herramientas.radar_anclas import RAIZ, leer

DATOS = RAIZ / "datos/proveedores_emergentes.json"
REGISTRO = RAIZ / "datos/registro_clasificacion.json"
VERBO = re.compile(r"^(.{2,65}?)\s+(?:wins|secures|lands|receives|is awarded|selected for|to supply|to deliver)\b", re.I)
OBJETO = re.compile(r"\b(?:contracts?|orders?|deals?|agreements?|equipment|components|turbines?|servers?|chillers?|transformers?|supply)\b", re.I)


def registrados(registro, catalogo):
    ciks = {str(x.get("cik_o_slug") or "").lstrip("0") for x in registro}
    return {x["ticker"] for x in registro} | {
        tk for tk, x in catalogo["empresas"].items() if x["cik"].lstrip("0") in ciks}


def filtrar(datos, activos, limite=None):
    limite = datos["limite_musd"] if limite is None else limite
    if not math.isfinite(limite) or limite <= 0:
        raise ValueError("Límite inválido")
    salida = {}
    for tk, x in datos["empresas"].items():
        cap = x["capital_m"]
        if tk in activos or cap is None or not 0 < cap <= limite:
            continue
        if not x.get("fecha_cap"):
            continue
        if not 0 <= (date.fromisoformat(datos["corte"]) - date.fromisoformat(x["fecha_cap"])).days <= 7:
            continue
        pedido = x["pedido_m"]
        if pedido is not None and (not math.isfinite(pedido) or pedido <= 0):
            raise ValueError("Importe inválido")
        salida[tk] = dict(x, sobre_cap=100*pedido/cap if pedido else None,
                          sobre_ventas=100*pedido/x["ventas_m"] if pedido and x["ventas_m"] and x["ventas_m"] > 0 else None)
    return salida


def terceros(indicios, activos, candidatos):
    conocidos = {str(x.get("cik_o_slug") or "").lstrip("0") for x in activos}
    conocidos.update(x["cik"].lstrip("0") for x in candidatos.values())
    simbolos = {x["ticker"] for x in activos} | set(candidatos)
    unicos = {}
    for x in indicios:
        if x.get("estado") != "por_verificar" or x.get("formulario") not in ("8-K", "6-K"):
            continue
        m = re.fullmatch(r"https://(?:www\.)?sec\.gov/Archives/edgar/data/(\d{1,10})/(\d{18})/[\w./-]+", x["url"])
        if not m or not m[1].lstrip("0") or m[1].lstrip("0") != str(x.get("cik")).lstrip("0"):
            continue
        if m[1].lstrip("0") in conocidos or x.get("ticker") in simbolos:
            continue
        unicos.setdefault((m[2], x["ancla"]), dict(emisor=x["emisor"], cik=x["cik"],
                          ancla=x["ancla"], url=x["url"], fecha=x["fecha_documento"]))
    return list(unicos.values())


def pistas(filas, excluir):
    vistos, salida = set(), []
    for tema, noticias in filas.items():
        for clave, dato in noticias.items():
            m = VERBO.match(dato["titulo"])
            if not m or clave in vistos or not OBJETO.search(dato["titulo"]) or not dato["enlace"]:
                continue
            nombre = m[1].strip()
            if excluir(nombre) or not nombre[0].isupper() or len(nombre.split()) > 7:
                continue
            vistos.add(clave)
            salida.append(dict(tema=tema, posible_emisor=nombre, titulo=dato["titulo"][:200], enlace=dato["enlace"]))
    return salida


def numero(x):
    if x is None:
        return "s/d"
    return (f"{x:.3f}" if 0 < abs(x) < 0.1 else f"{x:.2f}").replace(".", ",")


def informe(datos, activos, limite=None):
    filas = filtrar(datos, activos, limite)
    tope = datos["limite_musd"] if limite is None else limite
    out = [f"# Proveedores fuera del registro · {datos['corte']}", "",
           f"Piloto documental en millones de USD con un máximo configurable de {tope:g} M USD. Incluye microcapitalizaciones. Solo se admiten capitalizaciones positivas de los siete días previos o del corte. Estas fichas se investigaron manualmente. El radar diario recoge nuevas pistas por separado.", "",
           "| Símbolo | Capitalización | Ventas | Periodo | Caja | Cliente destacado (% de ventas) | Pedido aislado | Pedido / ventas (%) | Pedido / capitalización (%) |",
           "|---|---:|---:|---|---:|---:|---:|---:|---:|"]
    for tk, x in filas.items():
        out.append(f"| {tk} | {numero(x['capital_m'])} | {numero(x['ventas_m'])} | {x['periodo']} | {numero(x['caja_m'])} | {numero(x['cliente_pct'])} | {numero(x['pedido_m'])} | {numero(x['sobre_ventas'])} | {numero(x['sobre_cap'])} |")
    out += ["", "La caja corresponde al final del periodo de ventas. Los periodos son distintos. Los ratios comparan el pedido anunciado con bases históricas, sin asumir reconocimiento de ingresos, cobro o beneficio. s/d indica evidencia insuficiente. Los enlaces de mercado son dinámicos.", ""]
    for tk, x in filas.items():
        mercado = f"https://stockanalysis.com/stocks/{tk.lower()}/" + ("statistics/" if tk == "TSSI" else "market-cap/")
        fuentes = (f"[Documento y resultados]({x['documento']})"
                   if x["documento"] == x["resultados"]
                   else f"[Documento]({x['documento']}) · [Resultados]({x['resultados']})")
        out += [f"## {tk} · {x['nombre']} · {x['tema']}", "", x["evidencia"], "", x["riesgo"], "",
                "**Próxima comprobación.** " + x["siguiente"], "",
                f"{fuentes} · [Capitalización del {x['fecha_cap']}]({mercado})", ""]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-musd", type=float)
    args = parser.parse_args()
    datos = leer(DATOS)
    print(informe(datos, registrados(leer(REGISTRO)["activos"], datos), args.max_musd), end="")
