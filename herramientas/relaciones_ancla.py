"""Informe del piloto de fase 2. Solo lee archivos locales y escribe en stdout."""
import argparse
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

# Documentos concretos revisados de emisores fuera del flujo EDGAR.
FUENTES_LOCALES = {
    "AZAD": "https://azad.in/wp-content/uploads/2025/01/Covering_Signed-3.pdf",
    "PEPTIDREAM": "https://www.peptidream.com/ir/blog/000686.html",
}

ROLES = {"cliente": "cliente", "arrendatario": "arrendatario",
         "respaldo_crediticio": "respaldo crediticio", "acuerdo_marco": "acuerdo marco",
         "socio_desarrollo": "socio de desarrollo", "financiacion_desarrollo": "financiación del desarrollo",
         "socio_tecnologico": "socio tecnológico", "licenciatario": "licenciatario"}


def seleccionar(proyectos, activos, corte, ancla=None):
    emisores = {a["ticker"] for a in activos if a["carril"] == "A"}
    ids, claves, salida = set(), set(), []
    for p in proyectos:
        alta = date.fromisoformat(p["registro"])
        publicado = date.fromisoformat(p["publicacion"])
        if publicado > alta:
            raise ValueError("Documento posterior al registro")
        clave = (p["ticker"], p["proyecto"].strip().casefold())
        if p["id"] in ids or clave in claves:
            raise ValueError("Proyecto duplicado")
        ids.add(p["id"])
        claves.add(clave)
        if p["ticker"] not in emisores:
            raise ValueError("Emisor sin ficha de empresa")
        url = urlparse(p["fuente"])
        local = FUENTES_LOCALES.get(p["ticker"])
        if local:
            if p["fuente"] != local or p.get("solo_documental") is not True:
                raise ValueError("Documento local o alcance sin verificar")
        elif url.netloc != "www.sec.gov" or url.scheme != "https" or not url.path.startswith("/Archives/edgar/data/"):
            raise ValueError("Se requiere una referencia EDGAR para el piloto")
        if not all(p[k].strip() for k in ("id", "proyecto", "seccion", "evidencia", "limite", "confirmacion", "riesgo")):
            raise ValueError("Ficha incompleta")
        nombres = set()
        for parte in p["partes"]:
            nombre = parte["nombre"].strip().casefold()
            if not nombre or nombre in nombres or parte["rol"] not in ROLES:
                raise ValueError("Parte duplicada o sin papel identificado")
            nombres.add(nombre)
        if not nombres:
            raise ValueError("Proyecto sin partes")
        if alta <= corte and (ancla is None or ancla.strip().casefold() in nombres):
            salida.append(p)
    return salida


def informe(proyectos, corte):
    empresas = {p["ticker"] for p in proyectos}
    pares = {(p["ticker"], parte["nombre"].casefold()) for p in proyectos for parte in p["partes"]}
    lineas = [f"# Relaciones comerciales · piloto al {corte}", "",
              "¿Qué hecho de una empresa ancla puede traducirse en pedidos, facturación o cobros para un proveedor, y qué evidencia permitiría descartarlo?", "",
              f"Empresas con proyecto: {len(empresas)}. Proyectos distintos: {len(proyectos)}. "
              f"Relaciones por proyecto: {sum(len(p['partes']) for p in proyectos)}. "
              f"Pares empresa y contraparte: {len(pares)}.",
              "", "Una misma empresa puede trabajar con la misma contraparte en varios proyectos. "
              "El radar agrupa esas menciones por pareja y fuente. Antes de registrar una hipótesis hay que identificar el proyecto afectado.",
              "", "Cada proyecto aparece una sola vez. La consulta por ancla conserva las demás partes para distinguir sus funciones. "
              "La fecha de publicación identifica el documento citado y puede ser posterior al anuncio original. "
              "El corte utiliza la fecha de alta de la ficha en el piloto. Estas fichas retrospectivas no demuestran anticipación ni rentabilidad.", "",
              "Las fichas marcadas como solo documentales carecen de instrumento validado para la comparación en USD. "
              "La presencia de una empresa en esta tabla no implica que se consulte su mercado local.", "",
              "| Empresa | Proyecto | Partes | Alta | Documento |", "|---|---|---|---|---|"]
    for p in proyectos:
        partes = ", ".join(f"{e['nombre']} ({ROLES[e['rol']]})" for e in p["partes"])
        alcance = " (solo documental)" if p.get("solo_documental") else ""
        lineas.append(f"| {p['ticker']}{alcance} | {p['proyecto']} | {partes} | {p['registro']} | [{p['publicacion']}]({p['fuente']}) |")
    for p in proyectos:
        lineas += ["", f"## {p['ticker']} · {p['proyecto']}", "", p["evidencia"], "", p["limite"], "",
                   f"- **Qué comprobar.** {p['confirmacion']}", f"- **Qué puede fallar.** {p['riesgo']}",
                   f"- [Fuente del emisor · {p['seccion']}]({p['fuente']})"]
    return "\n".join(lineas)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corte", type=date.fromisoformat, default=date.today())
    parser.add_argument("--ancla", help="Nombre exacto de una de las partes")
    args = parser.parse_args()
    datos = Path(__file__).resolve().parents[1] / "datos"
    proyectos = json.loads((datos/"relaciones_ancla.json").read_text(encoding="utf-8"))
    activos = json.loads((datos/"registro_clasificacion.json").read_text(encoding="utf-8"))["activos"]
    print(informe(seleccionar(proyectos, activos, args.corte, args.ancla), args.corte))
