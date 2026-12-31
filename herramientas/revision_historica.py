"""Revisión independiente de la muestra previa al arreglo del límite por emisor."""
import json
import re
import subprocess
from pathlib import Path

from herramientas import compromisos as c

BASE = "f11d4485b836ac16b2bdd5810346b939e2b04460"
# Carril A con CIK en el registro de BASE, sin anclas ni descartadas.
EMISORES = {"ELVA": 1844450, "IREN": 1878848, "WOLF": 895419,
            "HUT": 1964789, "KRMN": 2040127, "ONDS": 1646188,
            "RIOT": 1167419, "WULF": 1083301, "XE": 2088896}
RIOT = "https://www.sec.gov/Archives/edgar/data/1167419/000110465926141708/riot-20261229x8k.htm"


def indice_historico(cik):
    """Incluye los ficheros que la SEC ha retirado del índice reciente."""
    base = "https://data.sec.gov/submissions/"
    datos = json.loads(c.sec(base + f"CIK{cik:010d}.json"))["filings"]
    bloques = [datos["recent"]]
    for archivo in datos.get("files", []):
        if (archivo.get("filingTo") or "9999") < "2025-01-01":
            continue
        bloques.append(json.loads(c.sec(base + archivo["name"])))
    campos = ("filingDate", "form", "accessionNumber", "primaryDocument")
    return sorted((fecha, form, "", acc, doc) for bloque in bloques
                  for fecha, form, acc, doc in zip(*(bloque[k] for k in campos), strict=True))


def evidencia_riot():
    contenido = " ".join(c.texto(RIOT).split())
    fecha = re.search(r"February 28, 2027", contenido, re.I)
    if not fecha:
        raise ValueError("Fecha de la enmienda no localizada")
    contexto = contenido[max(0, fecha.start()-450):fecha.end()+350]
    if not re.search(r"maturity", contexto, re.I):
        raise ValueError("Falta contexto del vencimiento")
    return contexto.replace("<", "&lt;").replace(">", "&gt;")


def muestra():
    contenido = subprocess.check_output(["git", "show", BASE + ":datos/compromisos.json"])
    vistos = set(json.loads(contenido)["vistos"])
    if len(vistos) != 99:
        raise ValueError("La muestra histórica no coincide con los 99 identificadores esperados")
    return vistos


def revisar(vistos, diario, emisores=EMISORES):
    resultados, errores = [], []
    for tk, cik in emisores.items():
        try:
            # La SEC identifica algunos accesos por el agente presentador, no por el CIK del emisor.
            recientes = indice_historico(cik)
        except Exception as exc:
            errores.append(f"{tk} · índice de presentaciones no disponible ({type(exc).__name__})")
            continue
        encontrados = set()
        for fecha, form, _, acc, doc in recientes:
            if acc not in vistos or acc in encontrados:
                continue
            encontrados.add(acc)
            vinculados = [x["id"] for x in diario["compromisos"] if c._es_origen(x, acc)]
            fila = dict(ticker=tk, fecha=fecha, form=form, acc=acc, vinculados=vinculados,
                        candidatos=[], documentos=[], completo=False)
            resultados.append(fila)
            try:
                urls = c.documentos(cik, acc, doc, estricto=True)
                if not urls:
                    raise ValueError("Índice vacío")
                for url in urls:
                    contenido = c.texto(url)
                    if not contenido.strip():
                        raise ValueError("Documento vacío")
                    fila["documentos"].append(url)
                    for fragmento, limite in c.clausulas(contenido):
                        fila["candidatos"].append((url, fragmento, limite))
                fila["completo"] = True
            except Exception as exc:
                errores.append(f"{tk} · {acc} · lectura incompleta ({type(exc).__name__})")
        for x in diario["compromisos"]:
            if x["ticker"] == tk and any(c._es_origen(x, a) for a in vistos - encontrados):
                errores.append(f"{tk} · falta la presentación ya vinculada a {x['id']}")
    localizados = {f["acc"] for f in resultados}
    if len(localizados) != len(resultados):
        errores.append("Acceso presente en varios emisores. Revisar la atribución.")
    for acc in sorted(vistos - localizados):
        errores.append(f"{acc} · sin localizar en los índices consultados")
    return resultados, errores


def informe(vistos, filas, errores):
    candidatas = [f for f in filas if f["completo"] and f["candidatos"] and not f["vinculados"]]
    n = len({f["acc"] for f in filas})
    lineas = ["# Revisión histórica de compromisos", "",
              f"Muestra anterior al PR 11 · {len(vistos)} accesos · versión `{BASE}`.",
              f"Localizados en los índices SEC consultados · {n}. "
              f"Fuera del cruce · {len(vistos)-n}. No se presupone que sean de otros emisores.",
              f"Lecturas completas · {sum(f['completo'] for f in filas)} de {len(filas)}. "
              f"Presentaciones con coincidencias sin vínculo directo · {len(candidatas)}.",
              "", "Las coincidencias requieren auditoría. Pueden estar vencidas, aparecer en otros documentos "
              "o corresponder a entradas manuales. Se conservan las fechas originales y el diario queda intacto.",
              "", "## Incidencias", ""]
    lineas.extend(["- " + e for e in errores] or ["Sin incidencias en los accesos localizados."])
    lineas.extend(["", "## Registro de lecturas", "",
                   "| Empresa | Fecha | Formulario | Acceso SEC | Documentos leídos | Coincidencias | Diario |",
                   "|---|---|---|---|---:|---:|---|"])
    for f in filas:
        enlace = f["acc"]
        if f["documentos"]:
            enlace = f"[{enlace}]({f['documentos'][0]})"
        cuenta = str(len(f["candidatos"])) if f["completo"] else "incompleta"
        lineas.append(f"| {f['ticker']} | {f['fecha']} | {f['form']} | {enlace} | "
                      f"{len(f['documentos'])} | {cuenta} | {', '.join(f['vinculados']) or 'sin vínculo'} |")
    for f in candidatas:
        lineas.extend(["", f"## {f['ticker']} · {f['fecha']} · {f['acc']}", ""])
        for url, frag, limite in f["candidatos"]:
            cita = re.sub(r"\s+", " ", frag).replace("<", "&lt;").replace(">", "&gt;")
            lineas.extend([f"[Documento SEC]({url}) · fecha detectada {limite or 's/d'}", "", "> " + cita, ""])
    return "\n".join(lineas) + "\n"


def main():
    vistos = muestra()
    filas, errores = revisar(vistos, json.loads(c.DATOS.read_text(encoding="utf-8")))
    try:
        evidencia = evidencia_riot()
    except Exception as exc:
        errores.append(f"RIOT · verificar manualmente el vencimiento ({type(exc).__name__})")
        evidencia = "No se pudo extraer el contexto. Consultar el documento original."
    adicional = (f"\n## RIOT · comprobación independiente de la muestra\n\n"
                 f"[8-K del 30 de diciembre]({RIOT})\n\n> {evidencia}\n")
    salida = Path("informes/REVISION_HISTORICA_SEC.md")
    salida.parent.mkdir(exist_ok=True)
    salida.write_text(informe(vistos, filas, errores) + adicional, encoding="utf-8")
    print(f"{len(filas)} presentaciones localizadas y {len(errores)} incidencias")
    if errores:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
