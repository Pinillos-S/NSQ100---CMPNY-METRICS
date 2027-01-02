"""Observaciones diarias de atención pública, prensa y mercado en EE. UU."""
import hashlib
import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from urllib.parse import quote
from urllib.request import Request, urlopen

from herramientas import buscar_proveedores as buscador, calidad_radar, cruce_proveedores, ocho_proveedores
from herramientas.evaluar_hipotesis import NY, descargar
from herramientas.radar_anclas import RAIZ, leer

CONFIG = RAIZ / "datos/temas_mercado.json"
HISTORIAL = RAIZ / "datos/historial_narrativas.json"
INFORME = RAIZ / "informes/NARRATIVAS.md"
FUENTES = {"Trends": "https://trends.google.com/trending/rss?geo=US",
           "Negocios": "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=en-US&gl=US&ceid=US:en",
           "Tecnología": "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=en-US&gl=US&ceid=US:en"}
DIA = timedelta(days=1)
ERRORES = (OSError, HTTPException, ValueError, TypeError, KeyError, IndexError, OverflowError, ET.ParseError)


def normal(texto):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", texto.casefold())))


def seguro(texto):
    limpio = " ".join(texto.split())[:180]
    return re.sub(r"[^\w .,áéíóúÁÉÍÓÚñÑ%+:'’!?–-]", " ", limpio)


def coincide(texto, terminos):
    return any(" " + normal(t) + " " in " " + texto + " " for t in terminos if normal(t))


def proyectos(cfg, relaciones):
    ids = {p["id"]: p["ticker"] for p in relaciones}
    resultado = {}
    for tema, t in cfg["temas"].items():
        if not t["terminos"] or not t["contraste"] or not t["proyectos"]:
            raise ValueError(f"Tema incompleto: {tema}")
        resultado[tema] = sorted({ids[pid] for pid in t["proyectos"]})
        if set(resultado[tema]) - cfg["empresas"].keys():
            raise ValueError("Empresa sin términos de identificación")
    return resultado


def obtener(url):
    with urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 (Radar de narrativas)"}), timeout=15) as f:
        xml = f.read(3000001)
    if len(xml) > 3000000 or b"<!ENTITY" in xml.upper():
        raise ValueError("RSS inválido")
    return xml


def parsear(xml, trends, ahora):
    filas = {}
    for item in ET.fromstring(xml).findall("./channel/item"):
        titulo = (item.findtext("title") or "").strip()
        medio = (item.findtext("source") or "").strip()
        if medio:
            titulo = titulo.removesuffix(" - " + medio)
        try:
            publicado = parsedate_to_datetime(item.findtext("pubDate") or "")
            if not publicado.tzinfo or not timedelta(0) <= ahora-publicado < DIA:
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        clave = normal(titulo)
        if not clave or clave in filas:
            continue
        link = item.findtext("link") or ""
        if trends:
            link = "https://trends.google.com/trends/explore?geo=US&q=" + quote(titulo, safe="")
        elif not re.fullmatch(r"https://news\.google\.com/[-a-zA-Z0-9_./?&=%+]+", link):
            link = ""
        filas[clave] = dict(titulo=titulo, medio=medio, enlace=link,
                            volumen=item.findtext("{*}approx_traffic") or "")
    if not filas:
        raise ValueError("Sin registros recientes")
    return filas


def observar(ahora, proveedor=obtener):
    datos, fallos = {}, {}
    for nombre, url in FUENTES.items():
        try:
            datos[nombre] = parsear(proveedor(url), nombre == "Trends", ahora)
        except ERRORES as exc:
            fallos[nombre] = type(exc).__name__
    return datos, fallos


def mercados(ahora, simbolos, proveedor=descargar):
    fin = ahora.astimezone(NY).date()-DIA
    def serie(tk):
        try:
            return proveedor(tk, fin-45*DIA, fin, "ETF" if tk == "SPY" else "EQUITY")
        except ERRORES:
            return {}
    spy = serie("SPY")
    dias = sorted(d for d in spy if d <= fin)
    if len(dias) < 6 or fin-dias[-1] > 5*DIA:
        return None, {}
    resultados = {}
    for tk in sorted(simbolos):
        precios = serie(tk)
        resultados[tk] = {}
        for n in (5, 20):
            if len(dias) <= n:
                continue
            a, b = dias[-n-1], dias[-1]
            if a in precios and b in precios:
                resultados[tk][n] = 100*(precios[b]/precios[a] - spy[b]/spy[a])
    return dias[-1], resultados


def nuevas_frases(prensa, temas):
    ignorar = set("the a an how what will after for of and to in on as by or is it this with "
                  "its new says from at are has up not us you why that more than about into over "
                  "first could be his their your here top these now all out can who stock stocks "
                  "market markets news today live update updates report reports shares week year".split())
    medios = defaultdict(set)
    for titulo, dato in prensa.items():
        if not dato["medio"]:
            continue
        tokens = titulo.split()
        for a,b in zip(tokens, tokens[1:]):
            frase = a+" "+b
            if (a in ignorar or b in ignorar or min(len(a),len(b)) < 2 or not (a+b).isalpha()
                    or frase in temas):
                continue
            medios[frase].add(normal(dato["medio"]))
    return {f: len(m) for f,m in medios.items() if len(m) >= 2}


def resumir(datos, cfg):
    prensa = {}
    for nombre, filas in datos.items():
        if nombre != "Trends":
            for k, v in filas.items():
                prensa.setdefault(k, v)
    trends = datos.get("Trends", {})
    temas = {}
    for nombre, t in cfg["temas"].items():
        noticias = [x for x in prensa if coincide(x,t["terminos"])]
        temas[nombre] = dict(consultas=[x for x in trends if coincide(x,t["terminos"])],
                             noticias=noticias, medios=len({normal(prensa[x]["medio"]) for x in noticias
                                                           if prensa[x]["medio"]}))
    terminos = {normal(x) for t in cfg["temas"].values() for x in t["terminos"]}
    return prensa, temas, nuevas_frases(prensa, terminos)


def muestra(ahora, datos, cfg):
    prensa, temas, frases = resumir(datos,cfg)
    return dict(fecha=ahora.date().isoformat(), hora=ahora.isoformat(),
                version=hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:12],
                fuentes=sorted(datos), total=len(prensa), consultas=list(datos.get("Trends", {})),
                temas={k:dict(n=len(v["noticias"]), medios=v["medios"], busquedas=v["consultas"])
                       for k,v in temas.items()}, frases=frases)


def persistencia(hoy, historial, nombre):
    fecha = date.fromisoformat(hoy["fecha"])
    dias = {x["fecha"]: bool(x["temas"][nombre]["busquedas"])
            for x in [*historial, hoy] if "Trends" in x["fuentes"]
            and x["version"] == hoy["version"]
            and 0 <= (fecha-date.fromisoformat(x["fecha"])).days < 7}
    return f"{sum(dias.values())}/{len(dias)}" if dias else "s/d"


def comparar(hoy, historial, nombre):
    # Comparar solo días anteriores y las mismas secciones de prensa.
    fuentes = set(hoy["fuentes"])-{"Trends"}
    if not hoy["total"]:
        return None, 0
    d = date.fromisoformat(hoy["fecha"])
    prev = {x["fecha"]: x for x in historial if 0 < (d-date.fromisoformat(x["fecha"])).days <= 7
            and x["version"] == hoy["version"] and x["total"]
            and set(x["fuentes"])-{"Trends"} == fuentes}
    def peso(x):
        return 100*x["temas"][nombre]["n"]/x["total"]
    if len(prev) < 3:
        return None, len(prev)
    return peso(hoy)-sum(map(peso,prev.values()))/len(prev), len(prev)


def enlace(d):
    t = seguro(d["titulo"])
    return f"[{t}]({d['enlace']})" if d["enlace"] else t


def buscar_proyectos(ahora, cfg, mapa, proveedor=obtener):
    """Una consulta por tema. No mezclar sus resultados con la muestra general."""
    filas, errores = {}, {}
    for tema, empresas in mapa.items():
        terminos = cfg["temas"][tema]["terminos"]
        alias = [a for tk in empresas for a in cfg["empresas"][tk]]
        consulta = " OR ".join(f'"{t}"' for t in dict.fromkeys(terminos + alias))
        url = ("https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q="
               + quote(f"({consulta}) when:1d", safe=""))
        try:
            filas[tema] = parsear(proveedor(url), False, ahora)
        except ERRORES as exc:
            errores[tema] = type(exc).__name__
    return filas, errores


def ficha_bursatil(titulo):
    return coincide(titulo, ["options chain", "option chain", "seasonal returns chart",
                             "historical prices", "historical stock prices", "stock price history"])


CADENAS = leer(RAIZ / "datos/cadenas_ia.json")


def proyectos_en_titular(clave):
    return [pid for pid, ficha in CADENAS.items()
            if any(regla and all(coincide(clave, [t]) for t in regla) for regla in ficha["reglas"])]


def cadenas_ia(general, filas, activos):
    noticias = general.copy()
    for grupo in filas.values():
        for clave, dato in grupo.items():
            noticias.setdefault(clave, dato)
    salida = []
    for clave, dato in noticias.items():
        if ficha_bursatil(clave):
            continue
        for pid in proyectos_en_titular(clave):
            ficha = CADENAS[pid]
            salida.append(dict(proyecto=pid, titulo=seguro(dato["titulo"]), enlace=dato["enlace"],
                               fuente=ficha["fuente"], proveedores=ficha["proveedores"],
                               pendientes=sorted(set(ficha["proveedores"]) - activos),
                               comprobar=ficha["comprobar"]))
    return salida


def panel_cadenas(cadenas):
    out = ["## Cadenas de suministro de IA", "",
           "El titular orienta la revisión de un proyecto. Los proveedores proceden del documento enlazado y pueden no aparecer en la noticia. Fuera del registro indica solo que falta el símbolo en la clasificación.", "",
           "[Mapa de proyectos y revisión de Kilby](CADENAS_IA.md)", ""]
    if not cadenas:
        return out + ["Sin coincidencias específicas en los titulares disponibles.", ""]
    for h in cadenas[:12]:
        out.append(f"- **{h['proyecto']}** · {enlace(h)} · [Documento del proyecto]({h['fuente']})")
        for tk, rol in h["proveedores"].items():
            marca = " · fuera del registro" if tk in h["pendientes"] else ""
            out.append(f"  - {tk} · {rol}{marca}")
        out.append("  - " + h["comprobar"])
    return out + ["", f"Se muestran hasta doce de {len(cadenas)} cruces. Verificar cada vínculo antes de abrir una hipótesis.", ""]


def exposiciones(general, filas, cfg, relaciones):
    """Solo cruzar términos en un mismo titular. No inferir pedidos entre noticias."""
    proyectos_por_id = {p["id"]: p for p in relaciones}
    noticias = general.copy()
    for grupo in filas.values():
        for clave, dato in grupo.items():
            noticias.setdefault(clave, dato)
    resultados = []
    for clave, dato in noticias.items():
        if ficha_bursatil(clave):
            continue
        temas = [t for t, info in cfg["temas"].items() if coincide(clave, info["terminos"])]
        identificados = proyectos_en_titular(clave) if temas else []
        for tema in temas:
            info = cfg["temas"][tema]
            rutas = []
            for pid in info["proyectos"]:
                if identificados and pid not in identificados:
                    continue
                p = proyectos_por_id[pid]
                if coincide(clave, cfg["empresas"][p["ticker"]]):
                    continue
                for parte in p["partes"]:
                    if coincide(clave, [parte["nombre"]]):
                        rutas.append(dict(proyecto=pid, empresa=p["ticker"], ancla=parte["nombre"],
                                          rol=parte["rol"], fuente=p["fuente"], especifica=pid in identificados))
            cruce = (tema in ("Generación con gas", "Nuclear avanzada") and
                     coincide(clave, ["data center", "data centers", "data centre", "data centres",
                                      "datacenter", "datacenters"]))
            if rutas or cruce:
                resultados.append(dict(tema=tema, rutas=rutas, centros=cruce,
                                        titulo=seguro(dato["titulo"]), enlace=dato["enlace"],
                                        medio=seguro(dato["medio"]),
                                        origen="general" if clave in general else "dirigida"))
    return sorted(resultados, key=lambda x: (not x["rutas"], x["tema"], x["titulo"]))


def panel_exposiciones(hallazgos, cfg):
    out = ["## Exposición indirecta por verificar", "",
           "El titular debe mencionar el tema y una contraparte registrada sin nombrar al emisor. "
           "Los cruces de centros de datos con gas o nuclear también aparecen como contexto sectorial. "
           "La relación previa no prueba participación, beneficio ni pedidos nuevos.", "",
           f"{len(hallazgos)} cruces. Se muestran hasta doce, primero los que tienen contraparte. "
           "Un titular puede corresponder a varios proyectos.", ""]
    for h in hallazgos[:12]:
        out.append(f"- **{h['tema']}** · {h['origen']} · {h['medio']} · {enlace(h)}")
        for r in h["rutas"]:
            rol = r["rol"].replace("_", " ")
            nivel = "proyecto compatible" if r["especifica"] else "solo contraparte, proyecto sin identificar"
            out.append(f"  - {nivel} · {r['ancla']} ({rol}) → [{r['proyecto']}]({r['fuente']})")
        if h["rutas"]:
            out.append("  - " + cfg["temas"][h["tema"]]["contraste"])
        else:
            out.append("  - Solo contexto sectorial. Verificar emplazamiento, adjudicatario y proveedor antes de atribuir exposición.")
    return out + [""]


def seguimiento_dirigido(filas, cfg, mapa, general):
    resumen, alertas = {}, {}
    for tema, noticias in filas.items():
        terminos = cfg["temas"][tema]["terminos"]
        tematicos = {k for k in noticias if coincide(k, terminos)}
        menciones = {}
        for k, noticia in noticias.items():
            empresas = [tk for tk in mapa[tema] if coincide(k, cfg["empresas"][tk])]
            if not empresas:
                continue
            menciones[k] = empresas
            if k not in general and not ficha_bursatil(k) and coincide(k, cfg["condiciones"]):
                for tk in empresas:
                    alertas[tk, k] = noticia
        juntos = tematicos.intersection(menciones)
        relevantes = tematicos.union(menciones)
        def orden(k):
            return (ficha_bursatil(k), k not in juntos, k not in menciones, k)
        ejemplos = []
        for k in sorted(relevantes, key=orden):
            dato = noticias[k]
            ejemplos.append(dict(titulo=seguro(dato["titulo"]), medio=seguro(dato["medio"]),
                                 enlace=dato["enlace"], empresas=menciones.get(k, []),
                                 tema=k in tematicos, ficha=ficha_bursatil(k)))
        resumen[tema] = dict(tematicos=len(tematicos), directos=len(menciones),
                             juntos=len(juntos), adicionales=len(relevantes.difference(general)),
                             fichas=sum(ficha_bursatil(k) for k in menciones),
                             directas=[d for d in ejemplos if d["empresas"]],
                             ejemplos=ejemplos[:3])
    return resumen, alertas


def trayectoria(hoy, historial, tema):
    """Contrastar dos bloques contiguos de tres días naturales de prensa general."""
    fecha = date.fromisoformat(hoy["fecha"])
    def secciones(x):
        return set(x["fuentes"]) - {"Trends"}
    dias = {date.fromisoformat(x["fecha"]): x for x in [*historial, hoy]
            if x["version"] == hoy["version"] and secciones(x) == secciones(hoy)}
    serie = [dias.get(fecha-i*DIA) for i in range(6)]
    if not hoy["total"]:
        return "s/d"
    if not all(x and x["total"] for x in serie) or not calidad_radar.cadencia(serie):
        return "base incompleta"
    def presencia(bloque):
        return sum(x["temas"][tema]["medios"] >= 2 for x in bloque)
    antes, ahora = presencia(serie[3:]), presencia(serie[:3])
    if ahora >= 2:
        estado = "persistente" if antes >= 2 else "emergente"
    elif antes >= 2:
        estado = "menor presencia"
    else:
        estado = "sin continuidad"
    return f"{estado} ({antes} → {ahora})"


def panel_dirigido(mapa, resumen, errores):
    out = ["## Búsquedas dirigidas por proyecto", "",
           "Una búsqueda de Google News por tema incluye los alias de las empresas expuestas. "
           "Se vuelve a comprobar el texto del titular. Estas búsquedas quedan fuera de las cuotas y trayectorias generales.", "",
           "| Tema | Titulares del tema | Con empresa | De ellas, fichas bursátiles | Con ambos | Adicionales únicos frente a prensa general |",
           "|---|---:|---:|---:|---:|---:|"]
    ejemplos = []
    for tema in mapa:
        x = resumen.get(tema)
        if x is None:
            out.append(f"| {tema} | s/d | s/d | s/d | s/d | s/d |")
            continue
        out.append(f"| {tema} | {x['tematicos']} | {x['directos']} | {x['fichas']} | {x['juntos']} | {x['adicionales']} |")
        for d in x["ejemplos"]:
            etiqueta = ", ".join(d["empresas"])
            if d["ficha"]:
                etiqueta += " (ficha bursátil)"
            if d["tema"]:
                etiqueta = etiqueta + " + tema" if etiqueta else "solo tema"
            ejemplos.append(f"- **{tema}** · {etiqueta} · {d['medio']} · {enlace(d)}")
    if errores:
        out += ["", "Sin muestra reciente válida · " + ", ".join(sorted(errores))]
    return out + ["", "Hasta tres ejemplos por búsqueda. Los recuentos se solapan. Una mención conjunta requiere verificar la relación en el original.", "",
                  *ejemplos, ""]


def descubrir_proveedores(general, filas, datos, registro, catalogo, indicios):
    candidatas = buscador.filtrar(catalogo, buscador.registrados(registro, catalogo))
    alias = [x["nombre"] for x in registro if x["carril"] == "A"]
    alias += [x["ticker"] for x in registro if x["carril"] == "A" and len(x["ticker"]) >= 3]
    alias += [a for x in catalogo["empresas"].values() for a in x["alias"]]
    claves = {normal(a) for a in alias}
    def excluir(nombre):
        return normal(nombre) in claves or coincide(normal(nombre), alias)
    conteos = {}
    for tk, x in candidatas.items():
        conteos[tk] = {origen: sum(coincide(k, x["alias"]) for k in grupo) if grupo else None
                       for origen, grupo in [("general", general), ("trends", datos.get("Trends"))]}
    return dict(menciones=conteos, pistas=buscador.pistas(filas, excluir),
                sec=buscador.terceros(indicios, registro, catalogo["empresas"]),
                corte=catalogo["corte"], cobertura=len(filas))


def panel_proveedores(x):
    out = ["## Proveedores por investigar", "",
           f"[Fichas y umbrales al {x['corte']}](PROVEEDORES_EMERGENTES.md). "
           "Menciones por alias en prensa general y Trends. Una ausencia solo describe la muestra.", ""]
    for tk, conteo in x["menciones"].items():
        valores = ["s/d" if n is None else str(n) for n in conteo.values()]
        out.append(f"- {tk} · prensa {valores[0]} · Trends {valores[1]}")
    out += ["", f"**Pistas pendientes de verificar.** {x['cobertura']} búsquedas dirigidas disponibles. "
            f"{len(x['pistas'])} titulares y {len(x['sec'])} citas SEC acumuladas sin validar. "
            "Se muestran hasta diez de cada grupo. Pueden incluir compradores y empresas grandes. Verificar identidad, papel contractual y capitalización.", ""]
    for d in x["pistas"][:10]:
        out.append(f"- {seguro(d['posible_emisor'])} · {d['tema']} · {enlace(d)}")
    for d in sorted(x["sec"], key=lambda y: y["fecha"], reverse=True)[:10]:
        out.append(f"- {seguro(d['fecha'])} · [{seguro(d['emisor'])}]({d['url']}) · cita a {seguro(d['ancla'])}")
    return out + [""]


def informe(ahora, datos, fallos, cfg, mapa, historial, corte, precios, dirigidas=None, indirectas=None, cadenas=None, proveedores=None):
    hoy = muestra(ahora, datos, cfg)
    prensa, temas, frases = resumir(datos,cfg)
    trends = datos.get("Trends", {})
    out = [f"# Radar de narrativas · EE. UU. · {ahora:%Y-%m-%d %H:%M} UTC", "",
           "Una consulta al alza, un titular y una subida bursátil son observaciones distintas. El radar ordena la revisión de evidencias. No modifica notas, contratos ni hipótesis.", "",
           "## Cobertura de las últimas 24 horas", ""]
    for nombre, url in FUENTES.items():
        estado = (f"{len(datos[nombre])} entradas" if nombre in datos else
                  f"sin cobertura ({fallos.get(nombre, 'sin muestra')})")
        out.append(f"- [{nombre}]({url}) · {estado}")
    out += ["", "## Temas vinculados a proyectos", "",
            "| Tema | Consultas en tendencia | Días en Trends / observados (7 d) | Titulares / total | Medios | Cambio de cuota | Trayectoria | Empresas expuestas |",
            "|---|---:|---:|---:|---:|---:|---|---|"]
    detalles = []
    for nombre, t in sorted(temas.items(), key=lambda x: (-len(x[1]["consultas"]),-x[1]["medios"],x[0])):
        cambio, n = comparar(hoy, historial, nombre)
        diff = f"{cambio:+.1f} pp" if cambio is not None else f"base {n}/3" if prensa else "s/d"
        noticias = f"{len(t['noticias'])}/{len(prensa)}" if prensa else "s/d"
        out.append(f"| {nombre} | {len(t['consultas']) if trends else 's/d'} | {persistencia(hoy, historial, nombre)} | {noticias} | "
                   f"{t['medios'] if prensa else 's/d'} | {diff} | {trayectoria(hoy, historial, nombre)} | {', '.join(mapa[nombre])} |")
        if t["consultas"] or t["noticias"]:
            detalles += [f"### {nombre}", "", cfg["temas"][nombre]["contraste"], ""]
            for k in t["consultas"][:3]:
                detalles.append(f"- Búsqueda · {enlace(trends[k])}")
            for k in t["noticias"][:3]:
                detalles.append(f"- {seguro(prensa[k]['medio'])} · {enlace(prensa[k])}")
            detalles += ["- Proyectos · " + ", ".join(cfg["temas"][nombre]["proyectos"]), ""]
    out += ["", "Los días en Trends cuentan apariciones del tema en las capturas disponibles, incluida la de hoy. El cambio compara el porcentaje de titulares del tema con su media diaria en los siete días anteriores. Exige tres días con las mismas secciones y configuración. Las categorías pueden solaparse. Los medios distintos pueden repetir la misma noticia.", "",
            "Trayectoria experimental de prensa general · días con dos o más medios en cada bloque de tres días (anterior → reciente). Se exigen seis días consecutivos comparables con intervalos de 18 a 30 horas. Dos días de presencia por bloque marcan continuidad. No mide sentimiento ni rentabilidad.", ""]
    if dirigidas is not None:
        resumen, alertas_extra, errores = dirigidas
        out += panel_dirigido(mapa, resumen, errores)
    if cadenas is not None:
        out += panel_cadenas(cadenas)
    if proveedores is not None:
        out += panel_proveedores(proveedores)
    if indirectas is not None:
        out += panel_exposiciones(indirectas, cfg)
    out += ["## Descubrimiento fuera del catálogo", "",
            "Consultas del RSS sin coincidencia temática, en el orden de la fuente. El volumen aproximado corresponde al pico registrado por Google. No representa las búsquedas totales del mercado.", ""]
    usados = {x for t in temas.values() for x in t["consultas"]}
    candidatos = [d for k,d in trends.items() if k not in usados]
    out.extend([f"- {enlace(d)} · {seguro(d['volumen']) or 'volumen s/d'}" for d in candidatos[:15]]
               or ["Sin consultas adicionales." if trends else "Google Trends sin cobertura."])
    out += ["", "Expresiones de dos palabras en al menos dos medios, pendientes de interpretación. Pueden incluir nombres o ruido.", ""]
    for frase, cantidad in sorted(frases.items(), key=lambda x:(-x[1],x[0]))[:12]:
        dias = len({x["fecha"] for x in historial if 0 < (ahora.date()-date.fromisoformat(x["fecha"])).days <= 7
                    and frase in x["frases"] and x["version"] == hoy["version"]})
        ejemplo = next(d for k,d in prensa.items() if " "+frase+" " in " "+k+" ")
        out.append(f"- **{frase}** · {cantidad} medios · {dias} días detectada en los siete anteriores · {enlace(ejemplo)}")
    if not frases:
        out.append("Sin expresiones repetidas." if prensa else "Prensa sin cobertura.")
    out += ["", "## Mercado y menciones directas", "",
            f"Último cierre de SPY utilizado · {corte or 's/d'}. Diferencia en puntos porcentuales entre la rentabilidad ajustada de cada acción y SPY en las mismas fechas. Se usa el último día completo disponible antes de la fecha de Nueva York.", "",
            "| Empresa | 5 sesiones de SPY | 20 sesiones de SPY | Búsquedas directas | Titulares directos en prensa general |",
            "|---|---:|---:|---:|---:|"]
    alertas = []
    if dirigidas is not None:
        alertas.extend(f"- **{tk}** · búsqueda dirigida · {enlace(d)}"
                       for (tk, _), d in alertas_extra.items())
    for tk, alias in sorted(cfg["empresas"].items()):
        directo = [k for k in prensa if coincide(k,alias)]
        consultas = sum(coincide(k,alias) for k in trends)
        rend = precios.get(tk,{})
        valores = [f"{rend[n]:+.2f}" if n in rend else "s/d" for n in (5,20)]
        out.append(f"| {tk} | {valores[0]} | {valores[1]} | {consultas if trends else 's/d'} | "
                   f"{len(directo) if prensa else 's/d'} |")
        alertas.extend(f"- **{tk}** · {enlace(prensa[k])}" for k in directo if not ficha_bursatil(k) and coincide(k,cfg["condiciones"]))
    out += ["", "Se consultan también los [ocho proveedores](CRUCE_PROVEEDORES.md). Una asociación por proyecto es indirecta. Las menciones directas requieren un alias en la consulta o el titular y pueden ser ambiguas.", "",
            "## Posibles cambios de condiciones", "",
            *(alertas or ["Sin coincidencias directas en esta muestra." if prensa else "Prensa sin cobertura."]), "",
            "Contrastar documento anterior y nuevo, fechas, cliente, importe, plazo, anticipo, garantías y penalizaciones. Identificar quién se beneficia y qué contraprestación aporta. Una coincidencia temporal con la atención pública no demuestra que haya causado la modificación.", "",
            *detalles, "[Relaciones del piloto](RELACIONES_ANCLA.md) · [Seguimiento económico](MATERIALIZACION_ANCLA.md)"]
    return "\n".join(out)+"\n"


def main(vista_previa=False):
    ahora = datetime.now(timezone.utc)
    cfg = leer(CONFIG)
    relaciones = leer(RAIZ/"datos/relaciones_ancla.json")
    mapa = proyectos(cfg, relaciones)
    hist = leer(HISTORIAL) if HISTORIAL.exists() else []
    datos, fallos = observar(ahora)
    if not datos:
        sys.exit(f"Sin cobertura. Se conserva el último informe. {fallos}")
    simbolos = leer(RAIZ/"datos/expectativas_2027-01-01_conciliadas.json")["empresas"]
    corte, precios = mercados(ahora, set(simbolos).union(ocho_proveedores.ORDEN))
    filas, errores = buscar_proyectos(ahora, cfg, mapa)
    general = resumir(datos, cfg)[0]
    resumen, extra = seguimiento_dirigido(filas, cfg, mapa, general)
    print("Búsquedas dirigidas válidas:", len(resumen), "Sin muestra:", errores,
          "Menciones por tema:", {t: x["directos"] for t, x in resumen.items()})
    registro = leer(buscador.REGISTRO)["activos"]
    activos = {x["ticker"] for x in registro}
    indicios = [x for path in sorted((RAIZ/"datos").glob("indicios_*.json")) for x in leer(path)]
    proveedores = descubrir_proveedores(general, filas, datos, registro, leer(buscador.DATOS), indicios)
    print("Proveedores en seguimiento:", len(proveedores["menciones"]),
          "Pistas de prensa:", len(proveedores["pistas"]), "SEC:", len(proveedores["sec"]))
    cadenas = cadenas_ia(general, filas, activos)
    print("Cadenas IA:", sorted({h["proyecto"] for h in cadenas}))
    indirectas = exposiciones(general, filas, cfg, relaciones)
    print("Cruces indirectos:", len(indirectas), "Con contraparte:", sum(bool(h["rutas"]) for h in indirectas),
          "Fichas bursátiles dirigidas:", sum(x["fichas"] for x in resumen.values()))
    salida = informe(ahora, datos, fallos, cfg, mapa, hist, corte, precios, (resumen, extra, errores), indirectas, cadenas, proveedores)
    hoy = muestra(ahora, datos, cfg)
    hoy["dirigidas"] = resumen
    hoy["indirectas"] = indirectas
    hoy["cadenas_ia"] = cadenas
    hoy["proveedores"] = proveedores
    hoy.update(cierre=str(corte) if corte else None, diferencias_pp=precios)
    print("Fuentes disponibles:", sorted(datos), "Sin cobertura:", fallos, "Cierre:", corte,
          "Empresas con precios:", sum(bool(x) for x in precios.values()))
    if vista_previa:
        if not resumen:
            sys.exit("Sin búsquedas dirigidas válidas para la vista previa.")
        print("Proyectos para revisar:", sorted({r["proyecto"] for h in indirectas for r in h["rutas"]}))
        return salida
    anterior = next((x for x in hist if x["fecha"] == hoy["fecha"]), None)
    if anterior and (not set(anterior["fuentes"]).issubset(datos)
                     or not set(anterior.get("dirigidas", {})).issubset(resumen)):
        sys.exit("La repetición pierde fuentes del mismo día. Se conserva la muestra previa.")
    hist = [x for x in hist if 0 < (ahora.date()-date.fromisoformat(x["fecha"])).days < 90]
    publicar(hist + [hoy], salida)


def publicar(historial, radar):
    """Genera todo antes de reemplazar archivos. Git publica el conjunto en un commit."""
    datos = json.dumps(historial, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    # Usar las mismas claves JSON que leerá la reproducción independiente.
    cruce = cruce_proveedores.informe(json.loads(datos), leer(cruce_proveedores.DATOS))
    if not radar.strip() or not cruce.strip():
        raise ValueError("Informe vacío en el corte del radar")
    archivos = [(HISTORIAL, datos), (INFORME, radar),
                (INFORME.with_name("CRUCE_PROVEEDORES.md"), cruce + "\n")]
    with ExitStack() as temporales, ExitStack() as restaurar:
        preparados = []
        for destino, contenido in archivos:
            carpeta = Path(temporales.enter_context(TemporaryDirectory(dir=destino.parent)))
            nuevo = carpeta / "nuevo"
            nuevo.write_text(contenido, encoding="utf-8")
            previo = carpeta / "previo"
            if destino.exists():
                copy2(destino, previo)
            preparados.append((destino, nuevo, previo))
        for destino, nuevo, previo in preparados:
            nuevo.replace(destino)
            if previo.exists():
                restaurar.callback(previo.replace, destino)
            else:
                restaurar.callback(destino.unlink, missing_ok=True)
        restaurar.pop_all()


if __name__ == "__main__":
    if sys.argv[1:] == ["--vista-previa"]:
        import os
        informe_previo = main(vista_previa=True)
        if os.getenv("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as resumen:
                resumen.write(informe_previo)
        else:
            print(informe_previo)
    elif sys.argv[1:]:
        sys.exit("Uso: python -m herramientas.narrativas [--vista-previa]")
    else:
        main()
