"""Registro prospectivo manual. El reloj UTC se fija al guardar, nunca desde el formulario."""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from herramientas.radar_anclas import RAIZ, leer, referencia


def instante(texto):
    t = datetime.fromisoformat(texto)
    if t.tzinfo is None:
        raise ValueError("Indica hora y zona, por ejemplo 2027-01-08T17:00:00Z")
    return t.astimezone(timezone.utc)


def preparar(datos, proyectos, ahora, revision, eventos=()):
    if ahora.tzinfo is None:
        raise ValueError("El reloj requiere zona horaria")
    ahora = ahora.astimezone(timezone.utc)
    campos = ("proyecto", "ancla", "fuente", "publicado", "hecho", "hipotesis",
              "confirmacion", "refutacion", "vence", "sector")
    d = {k: datos.get(k, "").strip() for k in campos}
    if not all(d.values()) or d["confirmacion"].casefold() == d["refutacion"].casefold():
        raise ValueError("Completa la ficha con criterios distintos")
    p = next((p for p in proyectos if p["id"] == d["proyecto"]), None)
    if not p:
        raise ValueError("Proyecto sin documentar")
    if p.get("solo_documental"):
        raise ValueError("Proyecto solo documental, instrumento pendiente de validación")
    d["sector"] = d["sector"].upper()
    if not re.fullmatch(r"[A-Z]{1,5}", d["sector"]) or d["sector"] in ("SPY", p["ticker"]):
        raise ValueError("Selecciona un ETF sectorial distinto de SPY y de la empresa")
    d.update(mercado="SPY", horizontes=[1, 5, 20], metodo="XNYS_siguiente_v1")
    parte = next((x for x in p["partes"] if x["nombre"].casefold() == d["ancla"].casefold()), None)
    if not parte:
        raise ValueError("El ancla no participa en el proyecto")
    publicado, vence = instante(d["publicado"]), instante(d["vence"])
    if not publicado <= ahora < vence:
        raise ValueError("La fuente debe ser pública y el plazo debe seguir abierto")
    if max(p["registro"], p["publicacion"]) >= publicado.date().isoformat():
        raise ValueError("La relación debe constar antes del día UTC del anuncio")
    u = urlsplit(d["fuente"])
    if u.scheme != "https" or not u.hostname or u.username is not None or u.hostname == "news.google.com" or any(c.isspace() for c in d["fuente"]):
        raise ValueError("Se necesita el enlace HTTPS directo a la fuente contrastada")
    previas = {referencia(e["fuente"]) for e in [*proyectos, *eventos]}
    if referencia(d["fuente"]) in previas:
        raise ValueError("Una fuente del piloto retrospectivo no constituye un anuncio nuevo")
    d.update(registro_utc=ahora.isoformat(), publicado=publicado.isoformat(), vence=vence.isoformat(),
             ancla=parte["nombre"], rol=parte["rol"], ticker=p["ticker"],
             revision=revision, relacion=p, estado="pendiente_de_evaluacion")
    return d


def guardar(carpeta, ficha, identificador):
    if not re.fullmatch(r"[0-9]+", identificador):
        raise ValueError("Identificador de ejecución no válido")
    carpeta.mkdir(parents=True, exist_ok=True)
    for path in carpeta.glob("*.json"):
        previa = leer(path)
        if (previa["proyecto"] == ficha["proyecto"] and previa["ancla"] == ficha["ancla"]
                and referencia(previa["fuente"]) == referencia(ficha["fuente"])):
            raise ValueError("Ya existe una hipótesis para esta fuente, proyecto y ancla")
    ruta = carpeta / f"{identificador}.json"
    with ruta.open("x", encoding="utf-8") as f:
        json.dump(ficha, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    ficha = preparar(json.loads(os.environ["FICHA"]), leer(RAIZ/"datos/relaciones_ancla.json"),
                     datetime.now(timezone.utc), os.environ["GITHUB_SHA"], leer(RAIZ/"datos/eventos_ancla.json"))
    guardar(RAIZ/"datos/hipotesis_ancla", ficha, os.environ["GITHUB_RUN_ID"])
