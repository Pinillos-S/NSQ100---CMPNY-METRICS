"""Evidencia por proyecto. No estima probabilidades ni modifica el diario."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from herramientas.relaciones_ancla import seleccionar

RAIZ = Path(__file__).resolve().parents[1]
CAMPOS = {
    "contrato": ("Firmeza contractual", {"firmado": "Firmado", "marco": "Acuerdo marco",
                                        "preliminar": "Preliminar", "colaboracion": "Colaboración"}),
    "financiacion": ("Financiación", {"deuda_emitida": "Deuda emitida", "parcial": "Parcial",
                                     "anticipos": "Anticipos previstos", "condicionada": "Condicionada"}),
    "ejecucion": ("Ejecución", {"parcial": "Entrega parcial", "en_curso": "En curso", "estudio": "Estudio"}),
    "dilucion": ("Dilución vinculada", {"acciones_y_derechos": "Acciones y derechos", "derechos": "Derechos"}),
}


def validar(f, proyecto):
    alta = date.fromisoformat(f["registro"])
    if alta < date.fromisoformat(proyecto["registro"]) or not f["plazo"].strip():
        raise ValueError("Revisar el alta o el plazo")
    for campo, (_, estados) in CAMPOS.items():
        if campo not in f:
            raise ValueError(f"Falta {campo}")
        valor = f[campo]
        if valor is None:
            continue
        if not isinstance(valor, list) or len(valor) != 2 or valor[0] not in estados or not valor[1].strip():
            raise ValueError(f"Evidencia inválida en {campo}")
    for fecha, titulo, url in f.get("fuentes", []):
        u = urlsplit(url)
        if (date.fromisoformat(fecha) > alta or not titulo.strip() or u.scheme != "https"
                or u.netloc != "www.sec.gov" or not u.path.startswith("/Archives/edgar/data/")):
            raise ValueError("Fuente complementaria inválida o posterior al alta")
    if "revisar_desde" in f:
        date.fromisoformat(f["revisar_desde"])


def vigentes(fichas, proyectos, corte):
    por_id = {p["id"]: p for p in proyectos}
    salida, vistos = {}, set()
    for f in fichas:
        clave = f["proyecto"]
        alta = date.fromisoformat(f["registro"])
        if alta > corte:
            continue
        if clave not in por_id or (clave, alta) in vistos:
            raise ValueError("Proyecto desconocido o revisión duplicada")
        vistos.add((clave, alta))
        validar(f, por_id[clave])
        if clave not in salida or alta > date.fromisoformat(salida[clave]["registro"]):
            salida[clave] = f
    return salida


def informe(corte, ancla=None):
    def leer(nombre):
        return json.loads((RAIZ/"datos"/nombre).read_text(encoding="utf-8"))

    proyectos = leer("relaciones_ancla.json")
    activos = leer("registro_clasificacion.json")["activos"]
    universo = seleccionar(proyectos, activos, corte, ancla)
    fichas = vigentes(leer("materializacion_ancla.json"), proyectos, corte)
    filas = [(p, fichas.get(p["id"])) for p in universo]
    revisiones = sorted((f["revisar_desde"], p["id"]) for p, f in filas if f and "revisar_desde" in f)
    out = [f"# Seguimiento de proyectos al {corte}", "",
           f"{sum(bool(f) for _, f in filas)} de {len(filas)} proyectos con revisión documental. "
           "El corte selecciona la última revisión registrada de cada proyecto. Las fuentes pueden ser anteriores.", "",
           "Una firma acredita un acuerdo. La entrega, el cobro y el efecto por acción requieren comprobaciones independientes. "
           "Sin dato significa que las fuentes de la ficha no bastan para evaluar esa dimensión. "
           "La dilución se limita a instrumentos vinculados a la operación. No se asignan probabilidades ni puntuaciones.", "",
           "## Calendario de comprobación", "",
           "Las fechas indican cuándo buscar evidencia. El paso de la fecha no implica incumplimiento. "
           "Los proyectos sin fecha concreta requieren seguimiento por publicación.", ""]
    for fecha, clave in revisiones:
        estado = "Revisar" if date.fromisoformat(fecha) <= corte else "Programado"
        out.append(f"- {fecha} · {clave} · {estado}")
    if not revisiones:
        out.append("Sin fechas de revisión registradas para esta consulta.")
    out += ["", "## Evidencia disponible", "",
            "| Proyecto | Contrato | Financiación | Ejecución | Dilución vinculada | Revisar desde |",
            "|---|---|---|---|---|---|"]
    for p, f in filas:
        valores = [etiquetas[f[k][0]] if f and f[k] else "Sin dato" for k, (_, etiquetas) in CAMPOS.items()]
        plazo = f.get("revisar_desde", "Por publicación") if f else "Sin revisión"
        out.append("| " + " | ".join([p["id"], *valores, plazo]) + " |")
    for p, f in filas:
        if not f:
            continue
        out += ["", f"## {p['id']} · {p['proyecto']}", "", f"Revisión del {f['registro']}.", ""]
        for k, (nombre, _) in CAMPOS.items():
            if f[k]:
                out.append(f"- **{nombre}.** {f[k][1]}")
        out += [f"- **Plazos y condiciones.** {f['plazo']}", f"- **Próxima evidencia.** {p['confirmacion']}", ""]
        fuentes = [(p["publicacion"], p["seccion"], p["fuente"]), *f.get("fuentes", [])]
        out.append(" · ".join(f"[{titulo} ({fecha})]({url})" for fecha, titulo, url in fuentes))
    return "\n".join(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corte", type=date.fromisoformat, default=date.today())
    parser.add_argument("--ancla")
    args = parser.parse_args()
    print(informe(args.corte, args.ancla))
