"""Revisión incremental de enlaces en los tres informes de empresas."""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode

RAIZ = Path(__file__).resolve().parents[1]
INFORMES = {"nasdaq": "informe.md", "sp500": "informe_sp500.md", "crypto_sec": "informe_crypto_sec.md"}


def leer(path):
    return json.loads(path.read_text(encoding="utf-8"))


def referencia(url):
    u = urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("Enlace no válido")
    if u.hostname in ("www.sec.gov", "sec.gov"):
        if u.path.rstrip("/") in ("/ix", "/ixviewer/doc/action"):
            doc = dict(parse_qsl(u.query)).get("doc", "")
            if doc.lower().startswith("/archives/edgar/data/"):
                return referencia("https://www.sec.gov" + doc)
        acc = re.search(r"/edgar/data/\d+/(\d{18})/", u.path, re.I)
        if acc:
            return "sec:" + acc[1]
    params = sorted((k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
                    if not k.lower().startswith("utm_") and k.lower() not in ("gclid", "fbclid"))
    return u.hostname + u.path.rstrip("/") + "?" + urlencode(params)


def pares(activos, proyectos):
    empresas = {a["ticker"]: a for a in activos if a["carril"] == "A"}
    pares = {}
    for p in proyectos:
        for parte in p["partes"]:
            pares[p["ticker"], parte["nombre"]] = "proyecto documentado"
    for tk, a in empresas.items():
        if a["nivel"] in ("ANCLA", "DESCARTADA", "ENFOQUE_EXCLUIDO"):
            continue
        for ref in (a.get("ancla_ref") or "").split("/"):
            if ref in empresas and empresas[ref]["nivel"] == "ANCLA":
                pares.setdefault((tk, empresas[ref]["nombre"]), "referencia del registro")
    for (tk, nombre), origen in pares.items():
        if tk not in empresas:
            continue
        alias = {nombre}
        alias.update(a["ticker"] for a in empresas.values() if a["nombre"] == nombre)
        proveedor = re.sub(r"\s+(Inc\.?|Ltd\.?|Corp\.?)$", "", empresas[tk]["nombre"], flags=re.I)
        yield tk, nombre, origen, alias, {tk, proveedor}


def menciona(texto, alias):
    return any(re.search(r"(?<!\w)" + re.escape(a) + r"(?!\w)", texto,
                         0 if a.isupper() and len(a) <= 4 else re.I) for a in alias if a)


def documentos(texto):
    for bloque in re.split(r"(?m)(?=^(?:- |#))", texto):
        linea = bloque.split("\n", 1)[0]
        if not (linea.startswith(("- Noticia", "- **PR directo:**", "- **Informe oficial:**"))
                or " cita a **" in linea):
            continue
        enlace = re.search(r"\[([^\n]*?)\]\((https?://[^\s]+)\)", linea)
        if not enlace:
            continue
        url = enlace[2]
        limpio = re.sub(r"\]\(https?://[^\s]+\)", "]", bloque)
        yield url, " ".join(limpio.split())


def detectar(texto, relaciones, historial, conocidas, captura):
    nuevos = []
    vistos = {r["id"] for r in historial}
    relaciones = list(relaciones)
    for url, contexto in documentos(texto):
        ref = referencia(url)
        for tk, nombre, origen, anclas, proveedores in relaciones:
            if (tk, nombre, ref) in conocidas:
                continue
            if not (menciona(contexto, anclas) and menciona(contexto, proveedores)):
                continue
            clave = hashlib.sha256(f"{tk}|{nombre}|{ref}".encode()).hexdigest()
            if clave not in vistos:
                nuevos.append(dict(id=clave, ticker=tk, ancla=nombre, origen=origen,
                                   captura_utc=captura, url=url, extracto=contexto[:320]))
                vistos.add(clave)
    return nuevos


def fuentes_conocidas(proyectos, eventos, fichas):
    emisores = {p["id"]: p["ticker"] for p in proyectos}
    fuentes = {(p["ticker"], parte["nombre"], referencia(p["fuente"]))
               for p in proyectos for parte in p["partes"]}
    fuentes.update((emisores[i["proyecto"]], e["ancla"], referencia(e["fuente"]))
                   for e in eventos for i in e["impactos"])
    fuentes.update((f["ticker"], f["ancla"], referencia(f["fuente"])) for f in fichas)
    return fuentes


def ejecutar(raiz, monitor, captura):
    datos = raiz / "datos"
    proyectos = leer(datos/"relaciones_ancla.json")
    eventos = leer(datos/"eventos_ancla.json")
    fichas = (leer(p) for p in (datos/"hipotesis_ancla").glob("*.json"))
    conocidas = fuentes_conocidas(proyectos, eventos, fichas)
    archivo = datos/f"indicios_{monitor}.json"
    historial = leer(archivo) if archivo.exists() else []
    texto = (raiz/"informes"/INFORMES[monitor]).read_text(encoding="utf-8")
    relaciones = list(pares(leer(datos/"registro_clasificacion.json")["activos"], proyectos))
    nuevos = detectar(texto, relaciones, historial, conocidas, captura)
    if nuevos:
        tmp = archivo.with_suffix(".tmp")
        tmp.write_text(json.dumps(historial + nuevos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(archivo)
    total = sum(1 for _ in documentos(texto))
    print(f"{monitor} · {total} entradas procesadas · {len(nuevos)} coincidencias nuevas para revisión. Ninguna hipótesis automática.")
    return nuevos


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("monitor", choices=INFORMES)
    args = parser.parse_args()
    ejecutar(RAIZ, args.monitor, datetime.now(timezone.utc).isoformat(timespec="seconds"))
