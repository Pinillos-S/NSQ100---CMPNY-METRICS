"""Revisión humana al vencimiento, independiente de la evolución de precios."""
import json
import os
import re
from datetime import datetime, timezone
from urllib.parse import urlsplit

from herramientas.hipotesis_ancla import instante
from herramientas.radar_anclas import RAIZ, leer, referencia

ESTADOS = ("confirmada", "refutada", "no_concluyente")


def validar(ficha, datos, ahora):
    if ahora.tzinfo is None or ahora < instante(ficha["vence"]):
        raise ValueError("Solo se revisan hipótesis vencidas")
    d = {k: datos.get(k, "").strip() for k in ("resultado", "justificacion", "fuente", "publicado")}
    if d["resultado"] not in ESTADOS or not d["justificacion"]:
        raise ValueError("Falta un resultado válido o su justificación")
    if d["fuente"] or d["publicado"] or d["resultado"] != "no_concluyente":
        u = urlsplit(d["fuente"])
        if (u.scheme != "https" or not u.hostname or u.username is not None
                or u.hostname == "news.google.com" or any(c.isspace() for c in d["fuente"])):
            raise ValueError("Indica la URL HTTPS directa del documento")
        originales = {referencia(ficha["fuente"])}
        if "relacion" in ficha:
            originales.add(referencia(ficha["relacion"]["fuente"]))
        if referencia(d["fuente"]) in originales:
            raise ValueError("La fuente del anuncio o de la relación no acredita el resultado")
        t = instante(d["publicado"])
        if not instante(ficha["registro_utc"]) < t <= instante(ficha["vence"]):
            raise ValueError("Evidencia fuera del plazo prospectivo")
        d["publicado"] = t.isoformat()
    return d


def cerrar(datos, carpeta, ahora, autor, revision):
    identificador = datos["id"]
    if not re.fullmatch(r"[0-9]+", identificador):
        raise ValueError("Identificador de hipótesis inválido")
    nombre = identificador + ".json"
    ficha = leer(carpeta/"hipotesis_ancla"/nombre)
    resultado = validar(ficha, datos, ahora)
    resultado.update(id=identificador, ficha_original=ficha, autor=autor, revision=revision,
                     cierre_utc=ahora.astimezone(timezone.utc).isoformat())
    destino = carpeta/"resultados_ancla"/nombre
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("x", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)
        f.write("\n")


def consultar(ruta, ficha, ahora):
    destino = ruta.parent.parent/"resultados_ancla"/ruta.name
    if destino.exists():
        r = leer(destino)
        cierre = instante(r["cierre_utc"])
        if cierre <= ahora:
            if r["id"] != ruta.stem or r["ficha_original"] != ficha:
                raise ValueError(f"El cierre no corresponde a la ficha {ruta.stem}")
            validar(ficha, r, cierre)
            return r
    return {"resultado": "pendiente" if instante(ficha["vence"]) <= ahora else "abierta"}


if __name__ == "__main__":
    cerrar(json.loads(os.environ["CIERRE"]), RAIZ/"datos", datetime.now(timezone.utc),
           os.environ["GITHUB_ACTOR"], os.environ["GITHUB_SHA"])
