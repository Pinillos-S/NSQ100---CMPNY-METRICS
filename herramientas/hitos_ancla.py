"""Extrae indicios de los informes y recuerda revisiones sin emitir veredictos."""
import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from herramientas.materializacion_ancla import vigentes
from herramientas.radar_anclas import INFORMES, RAIZ, documentos, leer, menciona, referencia

MONITORES = {"NASDAQ100": "nasdaq", "SP500": "sp500", "CRYPTO_SEC": "crypto_sec"}

# Cada grupo requiere una coincidencia. El emisor se comprueba por separado.
PROYECTOS = {
    "IREN-HORIZON": (r"Horizon(?:[ -]?[1-4])?",),
    "WULF-JUSTIFIED": (r"Justified|Raylan",),
    "ELVA-INFINITY": (r"Amazon|AMZN",),
    "WOLF-MICRON": (r"Micron", r"JDA|joint development|engineering|SiC|GaN|300\s*mm|ingeniería"),
    "KRMN-THAAD": (r"THAAD",),
    "HUT-RIVER-BEND": (r"River Bend",),
    "XE-WASHINGTON": (r"Energy Northwest|Cascade Advanced Energy|Washington State",),
    "XE-BEAVER-VALLEY": (r"Beaver Valley|Shippingport",),
    "XE-INDIANA": (r"AEP|American Electric Power|Sullivan County|Indiana",),
    "RIOT-CORSICANA": (r"Corsicana",),
    "RIOT-ROCKDALE-AMD": (r"Rockdale", r"AMD|Advanced Micro Devices"),
    "ONDS-PALANTIR": (r"Palantir", r"World View"),
    "AZAD-GEV": (r"GE Vernova", r"airfoils?|álabes?|gas turbines?|turbinas? de gas"),
    "PEPTIDREAM-LLY": (r"Lilly|LLY", r"PDPS|licen[cs]\w*"),
}

TEMAS = {
    "entrega": r"deliver(?:y|ies|ed|ing|s)?|acceptance|commission(?:ing|ed)|in service|operational|entreg\w*|puesta en servicio|aceptación",
    "financiacion": r"financ(?:ing|ed|iación|iamiento)|funding|loans?|debt|notes offering|préstamos?|deuda",
    "modificacion": r"amend\w*|extension|extends?|extended|renegotiat\w*|modific\w*|prórroga|ampliación",
    "retraso": r"delay\w*|postpon\w*|defer(?:red|ral)|behind schedule|retras\w*|aplaz\w*|demora\w*",
    "posible_incumplimiento": r"default(?:ed|s)?|breach\w*|terminat\w*|cancel\w*|rescisi[oó]n|incumpl\w*",
    "cobro_o_pedido": r"purchase orders?|orders? received|payments?|prepa(?:id|yments?)|rent commencement|royalties|pedidos?|cobros?|pagos?",
    "dilucion": r"warrants?|convertible\w*|share issuance|equity offering|emisión de acciones|diluci[oó]n",
}


def identidad(*campos):
    return hashlib.sha256(json.dumps(campos, ensure_ascii=False).encode()).hexdigest()


def coincide(patron, texto):
    return re.search(r"(?<!\w)(?:" + patron + r")(?!\w)", texto, re.I)


def segmentos(contexto):
    # No combinar el texto de una bandera automática con el de un extracto.
    if "Extracto oficial" in contexto:
        contexto = re.split(r"Extracto oficial(?: \(.*?\))?: ", contexto, maxsplit=1)[-1]
    elif contexto.startswith("- **Informe oficial:**") or " cita a **" in contexto:
        return
    else:
        contexto = contexto.split("] — *", 1)[0]
    yield from re.split(r"(?<=[.!?;])\s+(?!\d)", contexto.replace("Inc. ", "Inc "))


def buscar(texto, activos, proyectos, revisiones, conocidas, captura):
    for url, contexto in documentos(texto):
        u = urlsplit(url)
        if not u.hostname or u.username is not None:
            continue
        ref = referencia(url)
        sec = re.match(r"/Archives/edgar/data/(\d+)/", u.path, re.I) if ref.startswith("sec:") else None
        for pid, f in revisiones.items():
            if ref in conocidas[pid]:
                continue
            p = proyectos[pid]
            tk = p["ticker"]
            a = activos[tk]
            nombre = re.sub(r"\s+(?:Inc\.?|Corp\.?|Ltd\.?)$", "", a["nombre"].split(" (cola")[0])
            mismo_cik = sec and sec[1].lstrip("0") == str(a.get("cik_o_slug") or "").lstrip("0")
            for frase in segmentos(contexto):
                if not mismo_cik and not menciona(frase, {tk, nombre}):
                    continue
                if not all(coincide(patron, frase) for patron in PROYECTOS[pid]):
                    continue
                for tema, patron in TEMAS.items():
                    m = coincide(patron, frase)
                    if m:
                        yield dict(id=identidad(pid, ref, tema), proyecto=pid, ticker=tk,
                                   tipo="documento", tema=tema, revision=f["registro"],
                                   estado="por_verificar", captura_utc=captura, url=url,
                                   coincidencia=m[0], extracto=frase[max(0, m.start()-280):m.end()+280])


def ejecutar(raiz, monitor, ahora):
    if ahora.tzinfo is None:
        raise ValueError("El reloj requiere zona horaria")
    ahora = ahora.astimezone(timezone.utc)
    corte = ahora.date()
    datos = raiz/"datos"
    proyectos = leer(datos/"relaciones_ancla.json")
    activos = {a["ticker"]: a for a in leer(datos/"registro_clasificacion.json")["activos"] if a["carril"] == "A"}
    fichas = vigentes(leer(datos/"materializacion_ancla.json"), proyectos, corte)
    por_id = {p["id"]: p for p in proyectos}
    captura = ahora.isoformat(timespec="seconds")
    conocidas, vencidas, candidatas = {}, [], []
    for pid, f in fichas.items():
        p = por_id[pid]
        if pid not in PROYECTOS:
            raise ValueError(f"Faltan patrones de seguimiento para {pid}")
        conocidas[pid] = {referencia(p["fuente"]), *(referencia(s[2]) for s in f.get("fuentes", []))}
        fecha = f.get("revisar_desde")
        if fecha and fecha <= corte.isoformat() and MONITORES[activos[p["ticker"]]["vertical"]] == monitor:
            vencidas.append(pid)
            candidatas.append(dict(id=identidad(pid, "calendario", fecha, f["registro"]),
                                   proyecto=pid, ticker=p["ticker"], tipo="calendario",
                                   revision=f["registro"], revisar_desde=fecha, estado="por_verificar",
                                   captura_utc=captura, url=p["fuente"], extracto=f["plazo"]))
    for e in leer(datos/"exposicion_economica.json"):
        if e["proyecto"] in conocidas and e["registro"] <= corte.isoformat():
            conocidas[e["proyecto"]].update(referencia(s[2]) for s in e["fuentes"].values())
    for e in leer(datos/"eventos_ancla.json"):
        if e["registro"] <= corte.isoformat():
            for i in e["impactos"]:
                if i["proyecto"] in conocidas:
                    conocidas[i["proyecto"]].add(referencia(e["fuente"]))
    texto = (raiz/"informes"/INFORMES[monitor]).read_text(encoding="utf-8")
    candidatas.extend(buscar(texto, activos, por_id, fichas, conocidas, captura))
    ruta = datos/f"hitos_{monitor}.json"
    historial = leer(ruta) if ruta.exists() else []
    vistos = {r["id"] for r in historial}
    nuevas = []
    for r in candidatas:
        if r["id"] not in vistos:
            vistos.add(r["id"])
            nuevas.append(r)
    if nuevas:
        tmp = ruta.with_suffix(".tmp")
        tmp.write_text(json.dumps(historial+nuevas, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
        tmp.replace(ruta)
    return nuevas, vencidas


def resumen(monitor, nuevas, vencidas):
    lineas = [f"### Hitos de proyectos · {monitor}", "",
              f"Avisos nuevos · {len(nuevas)}. Cada aviso requiere revisión documental.", ""]
    for r in nuevas:
        lineas.append(f"- {r['proyecto']} · {r.get('tema', 'calendario')} · {r['id'][:12]}")
    if vencidas:
        lineas.extend(["", "Fechas alcanzadas pendientes de revisión · " + ", ".join(sorted(vencidas))])
    if nuevas or vencidas:
        lineas.extend(["", f"Evidencia en `datos/hitos_{monitor}.json`."])
    return "\n".join(lineas)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("monitor", choices=INFORMES)
    monitor = parser.parse_args().monitor
    salida = resumen(monitor, *ejecutar(RAIZ, monitor, datetime.now(timezone.utc)))
    print(salida)
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf-8") as f:
            print(salida, file=f)
