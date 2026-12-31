"""Cruce documental de acontecimientos y proyectos. No descarga precios ni asigna notas."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from herramientas.relaciones_ancla import seleccionar

CANALES = {
    "contexto": ("Contexto general", None),
    "renta_condicionada": ("Renta condicionada", "arrendatario"),
    "riesgo_crediticio": ("Riesgo crediticio", "respaldo_crediticio"),
    "pedido": ("Pedido", "cliente"),
}


def cruzar(eventos, proyectos, activos, corte, ancla=None):
    fichas = {p["id"]: p for p in seleccionar(proyectos, activos, corte)}
    ids, filas = set(), []
    for e in eventos:
        alta = date.fromisoformat(e["registro"])
        if alta > corte:
            continue
        fecha = date.fromisoformat(e["publicacion"])
        if fecha > alta:
            raise ValueError("Publicación posterior al registro del evento")
        if not e["id"].strip() or e["id"] in ids:
            raise ValueError("Identificador de evento vacío o duplicado")
        ids.add(e["id"])
        url = urlparse(e["fuente"])
        if url.scheme != "https" or not url.hostname or not e["hecho"].strip() or not e["impactos"]:
            raise ValueError("Evento sin fuente HTTPS, hecho o impactos")
        nombre = e["ancla"].strip().casefold()
        usados = set()
        for impacto in e["impactos"]:
            clave = impacto["proyecto"]
            if clave not in fichas or clave in usados:
                raise ValueError(f"{clave} ausente en el corte o repetido en el evento")
            usados.add(clave)
            p = fichas[clave]
            partes = {x["nombre"].strip().casefold(): x["rol"] for x in p["partes"]}
            if nombre not in partes or impacto["canal"] not in CANALES:
                raise ValueError("Ancla ajena al proyecto o canal desconocido")
            _, requerido = CANALES[impacto["canal"]]
            if requerido and partes[nombre] != requerido:
                raise ValueError("El canal no corresponde al papel de la contraparte")
            if not all(impacto[k].strip() for k in ("hipotesis", "confirmacion", "refutacion")):
                raise ValueError("Hipótesis sin criterios de contraste")
            if ancla is not None and nombre != ancla.strip().casefold():
                continue
            # Con resolución diaria no se puede ordenar dos altas del mismo día.
            previa = date.fromisoformat(p["registro"]) < fecha
            if not previa:
                estado = "Retrospectivo"
            elif alta > fecha:
                estado = "Registro tardío"
            else:
                estado = "Relación previa, sin hora de captura"
            filas.append((e, p, impacto, estado))
    return sorted(filas, key=lambda x: (x[0]["publicacion"], x[0]["id"], x[1]["id"]))


def informe(filas, corte):
    n = len({e["id"] for e, _, _, _ in filas})
    proyectos = len({p["id"] for _, p, _, _ in filas})
    retro = sum(estado == "Retrospectivo" for _, _, _, estado in filas)
    out = [f"# Acontecimientos de las anclas · corte {corte}", "",
           f"{n} acontecimientos, {proyectos} proyectos distintos y {retro} cruces retrospectivos.",
           "", "La fecha de publicación identifica el documento citado. La fecha de registro indica cuándo se incorporó al piloto. "
           "Una relación debe estar registrada antes del día de publicación para considerarse previa. "
           "Sin hora de captura y sin hipótesis congelada antes del resultado no se calcula rentabilidad.",
           "", "| Publicación | Alta | Ancla | Empresa | Canal | Uso temporal |", "|---|---|---|---|---|---|"]
    for e, p, i, estado in filas:
        out.append(f"| [{e['publicacion']}]({e['fuente']}) | {e['registro']} | {e['ancla']} | {p['ticker']} | {CANALES[i['canal']][0]} | {estado} |")
    for e, p, i, _ in filas:
        out += ["", f"## {e['ancla']} · {p['proyecto']}", "", e["hecho"], "", i["hipotesis"], "",
                f"- **Qué comprobar.** {i['confirmacion']}", f"- **Qué lo refutaría.** {i['refutacion']}",
                f"- [Documento del acontecimiento]({e['fuente']}) · [Relación registrada el {p['registro']}]({p['fuente']})"]
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corte", type=date.fromisoformat, default=date.today())
    parser.add_argument("--ancla")
    args = parser.parse_args()
    datos = Path(__file__).resolve().parents[1] / "datos"

    def leer(nombre):
        return json.loads((datos / nombre).read_text(encoding="utf-8"))

    filas = cruzar(leer("eventos_ancla.json"), leer("relaciones_ancla.json"),
                   leer("registro_clasificacion.json")["activos"], args.corte, args.ancla)
    print(informe(filas, args.corte))
