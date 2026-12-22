"""Monitor de informes SEC y noticias. Solo usa la librería estándar (Python 3.9+)."""
import json, os, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

EMPRESAS = {"NVDA": "Nvidia", "MSFT": "Microsoft", "AMZN": "Amazon",
            "AVGO": "Broadcom", "MU": "Micron"}
FORMULARIOS = {"10-K", "10-Q", "8-K", "20-F", "6-K"}
METRICAS = {
    "Ingresos": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"],
    "EBIT": ["OperatingIncomeLoss"],
    "Flujo de caja operativo": ["NetCashProvidedByUsedInOperatingActivities"],
    "Caja": ["CashAndCashEquivalentsAtCarryingValue"],
    "Deuda a largo plazo": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "Gasto por intereses": ["InterestExpense", "InterestExpenseNonoperating"],
}
DIAS = 7  # ignora lo más antiguo
ESTADO, INFORME = Path("vistos.json"), Path("informe.md")

def descargar(url, agente="monitor-personal"):
    req = urllib.request.Request(url, headers={"User-Agent": agente})
    with urllib.request.urlopen(req, timeout=30) as r:
        datos = r.read()
    time.sleep(0.3)  # respeta los límites de los servidores
    return datos

def sec(url):
    # La SEC exige identificarse con un contacto
    return json.loads(descargar(url, f"monitor-personal {os.environ['SEC_CONTACT']}"))

def ultimo_dato(hechos, etiquetas):
    filas = []
    for e in etiquetas:
        filas += hechos.get(e, {}).get("units", {}).get("USD", [])
    if not filas:
        return "sin dato"
    # fecha final más reciente; a igualdad, el periodo más corto (trimestre)
    f = max(filas, key=lambda x: (x["end"], x.get("start", ""), x["filed"]))
    periodo = f"{f['start']} a {f['end']}" if "start" in f else f"a {f['end']}"
    return f"{f['val'] / 1e6:,.0f} M$ ({periodo})"

def informes(cik, limite):
    r = sec(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")["filings"]["recent"]
    for acc, form, fecha, doc in zip(r["accessionNumber"], r["form"],
                                     r["filingDate"], r["primaryDocument"]):
        if form in FORMULARIOS and fecha >= limite.date().isoformat():
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{doc}"
            yield acc, form, f"{fecha} [{form}]({url})"

def noticias(nombre, limite):
    q = urllib.parse.quote(f'"{nombre}" (agreement OR supplier OR contract OR investment)')
    xml = descargar(f"https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en")
    nuevas = []
    for i in ET.fromstring(xml).iter("item"):
        fecha = parsedate_to_datetime(i.findtext("pubDate"))
        if fecha >= limite:
            nuevas.append((fecha, i.findtext("link"), i.findtext("title")))
    return sorted(nuevas, reverse=True)

def avisar(texto):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if token and chat:
        datos = urllib.parse.urlencode({"chat_id": chat, "text": texto}).encode()
        urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", datos, timeout=30)

def main():
    vistos = set(json.loads(ESTADO.read_text())) if ESTADO.exists() else set()
    limite = datetime.now(timezone.utc) - timedelta(days=DIAS)
    ciks = {x["ticker"]: x["cik_str"] for x in
            sec("https://www.sec.gov/files/company_tickers.json").values()}
    salida = []
    for ticker, nombre in EMPRESAS.items():
        bloque = []
        try:
            cik = ciks[ticker]
            nuevos = [x for x in informes(cik, limite) if x[0] not in vistos]
            bloque += [f"- Informe: {x[2]}" for x in nuevos]
            if any(x[1] != "8-K" for x in nuevos):
                h = sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json")
                gaap = h["facts"].get("us-gaap", {})
                bloque += [f"- {m}: {ultimo_dato(gaap, e)}" for m, e in METRICAS.items()]
            vistos.update(x[0] for x in nuevos)
        except Exception as e:
            bloque.append(f"- ERROR en SEC: {e}")
        try:
            for _, link, titulo in [n for n in noticias(nombre, limite) if n[1] not in vistos][:5]:
                bloque.append(f"- Noticia: [{titulo}]({link})")
                vistos.add(link)
        except Exception as e:
            bloque.append(f"- ERROR en noticias: {e}")
        if bloque:
            salida.append(f"## {nombre} ({ticker})\n" + "\n".join(bloque))
    texto = "\n\n".join(salida) or "Sin novedades."
    INFORME.write_text(f"# {datetime.now():%Y-%m-%d}\n\n{texto}\n", encoding="utf-8")
    ESTADO.write_text(json.dumps(sorted(vistos)))
    try:
        avisar(f"Monitor: {len(salida)} empresas con novedades. Revisa informe.md")
    except Exception as e:
        print("No se pudo avisar por Telegram:", e)

if __name__ == "__main__":
    main()
