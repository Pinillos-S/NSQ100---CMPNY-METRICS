"""Escenarios brutos de emisión a precio constante. No calcula el EPS diluido."""
import re
from dataclasses import dataclass
from datetime import date
from math import isfinite
from typing import Optional


@dataclass(frozen=True)
class Instrumento:
    nombre: str
    cantidad: int
    ejercitable: int = 0
    precio: Optional[float] = 0
    precio_actual: Optional[float] = 0
    plazo: str = "s/d"
    deuda: Optional[float] = 0
    conversion: bool = False
    media: bool = False
    usa_anual: bool = False


def _numero(s):
    s = s.replace("$", "").replace(",", "").strip()
    if s in ("—", "–", "-"):
        return 0
    if re.fullmatch(r"\d{1,15}(?:\.\d+)?", s):
        return float(s)
    return None


def _filas(texto):
    for linea in texto.replace("\u200b", "").splitlines():
        if linea.strip().startswith("|"):
            c = [" ".join(x.lower().split()) for x in linea.split("|") if x.strip()]
            if c:
                yield c


def _fecha(corte):
    d = date.fromisoformat(corte)
    mes = "January February March April May June July August September October November December".split()[d.month-1]
    return f"{mes} {d.day}, {d.year}".lower()


def _base(texto, fecha):
    # Exigir un saldo puntual del emisor. No usar promedios de EPS ni la portada posterior.
    cantidades = set()
    for f in _filas(texto):
        if not re.match(r"^(common stock|ordinary shares)\b", f[0]):
            continue
        m = re.search(r"\b([\d,]+) and [\d,]+ (?:shares )?issued and outstanding (?:as of|at) "
                      + re.escape(fecha) + r"\b", f[0])
        if m and _numero(m[1]):
            cantidades.add(int(_numero(m[1])))
    return cantidades.pop() if len(cantidades) == 1 else None


def _base_canje(texto, fecha):
    """Verificar las columnas de acciones de la tabla de patrimonio contra el balance."""
    aproximados = {}
    encabezado = False
    for f in _filas(texto):
        for clase in ("a", "b"):
            if f[0].startswith(f"class {clase} common stock"):
                m = re.search(r"([0-9.]+) million shares issued and outstanding as of " + re.escape(fecha), f[0])
                if m and _numero(m[1]):
                    aproximados[clase] = _numero(m[1]) * 1e6
        if "class a common stock" in f and "class b common stock" in f:
            encabezado = f.index("class b common stock") == f.index("class a common stock") + 1
        if encabezado and f[0] == "balance, " + fecha and len(aproximados) == 2:
            pares = [(int(a), int(b)) for a, b in zip(map(_numero, f[1:]), map(_numero, f[3:]))
                     if a and b and abs(a- aproximados["a"]) <= 50000 and abs(b- aproximados["b"]) <= 50000]
            if len(pares) == 1:
                return sum(pares[0])
    return None


def _premios(texto, fecha, avisos):
    """Identifica saldos de tablas de actividad y el subconjunto ya ejercitable."""
    grupos = {}
    contexto = []
    actual = None
    for linea in texto.lower().replace("\u200b", "").splitlines():
        linea = " ".join(linea.split())
        if not linea:
            continue
        f = next(_filas(linea), None)
        if f and len(f) >= 2 and f[0] == "vested and exercisable as of " + fecha and actual:
            q = _numero(f[1])
            if q is not None and q <= actual["cantidad"]:
                actual["ejercitable"] = int(q)
                if actual["media"]:
                    actual["precio_actual"] = _numero(f[2]) if len(f) > 2 else None
            actual = None
        elif f and len(f) >= 2 and re.fullmatch(
                r"(?:balance as of|outstanding as of|unvested balance at|unvested as of|vested and outstanding as of) "
                + re.escape(fecha) + r"(?:[¹²³1-3]|\(\d\))?", f[0]):
            actual = None
            q = _numero(f[1])
            if not q or not q.is_integer():
                continue
            previo = " ".join(contexto[-14:])[-1200:]
            # Usar el último encabezado, no arrastrar condiciones de un plan anterior.
            previo = re.split(r"(?:a summary of|the following table presents|summary of activity)", previo)[-1]
            previo = previo.split("the following table summarizes")[-1]
            if re.search(r"subsidiary|american bitcoin|\babtc\b|ondas networks|cash.settled|\brsas?\b", previo):
                continue
            nombre = None
            media = "exercise price" in previo
            if media and "number of shares under warrant" in previo:
                nombre = "Warrants"
            elif media and re.search(r"\boptions?\b", previo) and "warrant" not in previo:
                nombre = "Opciones"
            elif "performance stock units" in previo or re.search(r"\bpsus\b", previo):
                nombre = "PSU"
            elif "deferred stock units" in previo:
                nombre = "Unidades diferidas"
            elif re.search(r"\brsus\b|restricted stock units", previo):
                if "performance-based" in previo or "market conditions" in previo:
                    nombre = "RSU de rendimiento"
                elif "service-based" in previo or "service conditions" in previo:
                    nombre = "RSU de servicio"
                else:
                    nombre = "RSU"
            if not nombre:
                continue
            plazo = "s/d"
            if "remaining contractual life" in previo and len(f) >= 4 and _numero(f[-1]) is not None:
                plazo = f"{f[-1]} años de vida media"
            actual = dict(nombre=nombre, cantidad=int(q), media=media, plazo=plazo,
                          precio=(_numero(f[2]) if len(f) > 2 else None) if media else 0)
            grupos.setdefault(nombre, []).append(actual)
        elif not f or "weighted average" in linea:
            actual = None
        contexto.append(linea)
    if "RSU" in grupos and any(k.startswith("RSU ") for k in grupos):
        grupos = {k: v for k, v in grupos.items() if not k.startswith("RSU ")}
        avisos.append("Se conserva solo la tabla agregada de RSU para evitar duplicidades.")
    resultado = []
    for nombre, filas in grupos.items():
        unicos = set(Instrumento(**f) for f in filas)
        if len(unicos) == 1:
            resultado.append(unicos.pop())
        else:
            avisos.append(nombre + " con varios saldos incompatibles. Se excluyen del cálculo.")
    return resultado


def _opciones_anexo(texto, fecha, avisos):
    """Tramos USD. Solo se aceptan si cuadran ambos recuentos con la fila total."""
    # EDGAR puede ocultar el título XBRL. Anclar la tabla al corte y a sus columnas visibles.
    limpio = " ".join(texto.lower().replace("\u200b", "").split())
    if not re.search(r"options?\s+outstanding and exercisable|stock options?", limpio):
        return []
    candidatos = []
    lineas = texto.lower().replace("\u200b", "").splitlines()
    for pos, linea in enumerate(lineas):
        if " ".join(linea.strip(" |\t").split()) != fecha:
            continue
        cab = " ".join(lineas[pos+1:pos+7]).replace("|", " ")
        if re.search(r"exercise\s+price\s+outstanding\s+\(years\)\s+exercisable\s+\(us\s*\$\)", cab):
            candidatos.append(pos)
    if len(candidatos) != 1:
        avisos.append("Revisar fecha, columnas y divisa de las opciones del anexo.")
        return []
    filas = []
    for linea in lineas[candidatos[0]+1:candidatos[0]+120]:
        if re.fullmatch(r"[a-z]+ \d{1,2}, 20\d{2}", linea.strip(" |\t")):
            break
        filas.append(linea)
    bloque = "\n".join(filas)
    tramos = []
    for f in _filas(bloque):
        if len(f) == 3 and tramos and _numero(f[0]) is not None:
            if (sum(i.cantidad for i in tramos) == _numero(f[0]) and
                    sum(i.ejercitable for i in tramos) == _numero(f[1])):
                avisos.append("Opciones por tramo al cierre en USD. Verificar vencimientos posteriores y tipo de cambio.")
                return tramos
            break
        if len(f) < 5 or not f[0].startswith("$"):
            continue
        precio = _numero(f[0])
        q, vida, libres, control = map(_numero, f[-4:])
        if (not precio or precio != control or not q or not q.is_integer() or not vida
                or libres is None or not float(libres).is_integer() or libres > q):
            break
        tramos.append(Instrumento(f"Opciones · tramo {len(tramos)+1}", int(q), int(libres), precio,
                                   precio, f"{vida:g} años de vida media"))
    avisos.append("Tramos de opciones no conciliados. Se excluyen del cálculo.")
    return []


def _warrants_cliente(plano, avisos):
    # La concesión y su valoración inicial no demuestran el saldo pendiente al cierre.
    if "transaction and warrant agreement with amazon" not in plano:
        return
    m = re.search(r"transaction and warrant agreement with amazon.{0,220}?acquire up to ([\d,]+) common stocks?"
                  r" of the company at an exercise price of \$([\d.]+) per stock.{0,120}?expire on "
                  r"([a-z]+ \d+, \d{4})\..{0,80}?([\d,]+) warrants vested immediately.{0,100}?"
                  r"remaining ([\d,]+) warrants are subject to performance-based vesting", plano)
    if m:
        total, precio, inicial, condicionado = map(_numero, (m[1], m[2], m[4], m[5]))
        if (all((total, precio, inicial, condicionado)) and inicial + condicionado == total
                and "qualifying purchases" in plano[m.end():m.end()+110]):
            avisos.append(f"Amazon · Concesión original de {total:,.0f} warrants a {_precio(precio)} USD, "
                          f"vencimiento {m[3]}. {inicial:,.0f} adquiridos al firmar y {condicionado:,.0f} "
                          "sujetos a compras. Excluidos de los escenarios por falta de saldo conciliado al cierre.")
            return
    avisos.append("Warrants de Amazon sin desglose verificable. Revisar la nota del anexo.")


def _bonos(texto, anual, fecha, avisos, hoy):
    """Vincula condiciones por serie y vencimiento, nunca por posición entre informes."""
    filas = list(_filas(texto))
    condiciones = {}
    for es_anual, fuente in ((True, anual), (False, texto)):
        emisiones, plazos = [], []
        for f in _filas(fuente):
            if all(re.fullmatch(r"20\d\d(?: \(\w+\))? notes", x) for x in f):
                emisiones, plazos = f, []
            elif f[0] == "maturity date":
                plazos = f[1:]
            elif f[0] == "initial conversion price" and len(plazos) == len(emisiones) == len(f)-1:
                for serie, plazo, precio in zip(emisiones, plazos, f[1:]):
                    condiciones[serie, plazo] = (_numero(precio), es_anual)
    bonos = {}
    factor = None
    for f in filas:
        if "maturities" in f and len(f) >= 4:
            factor = None
            if f[-2] == fecha:
                if "usd millions" in f[0]:
                    factor = 1e6
                elif "usd thousands" in f[0]:
                    factor = 1e3
        if f[0].startswith("total debt"):
            factor = None
        if factor and len(f) == 5 and re.fullmatch(r"20\d\d(?: \(\w+\))? convertible notes", f[0]):
            serie = f[0].replace("convertible ", "")
            strike, usa_anual = condiciones.get((serie, f[1]), (None, False))
            nominal = _numero(f[-2])
            if strike and nominal:
                bonos[serie] = Instrumento("Bono " + serie, round(nominal * factor / strike),
                                            precio=strike, plazo=f[1], deuda=None, conversion=True, usa_anual=usa_anual)
            elif nominal:
                avisos.append(f"{serie} sin precio de conversión vinculado. Excluido.")
    plano = " ".join(texto.lower().split())
    # Contrastar las acciones potenciales de la nota de EPS con una serie identificada.
    for m in re.finditer(r'convertible senior notes due (20\d\d) \(the [“"](\d{4} notes)[”"]\)', plano):
        serie = m[2]
        if serie in bonos or serie[:4] != m[1]:
            continue
        saldo = re.search(r"as of " + re.escape(fecha) +
                          r", the amount recognized was \$([\d,.]+) million, consisting of \$([\d,.]+) million principal",
                          plano[m.end():m.end()+550])
        if not saldo:
            continue
        partes = plano.split("potentially dilutive securities that were not included", 1)
        if len(partes) != 2 or fecha.split(",")[0] not in partes[1][:350]:
            continue
        tabla = partes[1][:950]
        anios = re.findall(r"\|\s*(20\d\d)\s*(?=\|)", tabla)
        if anios[::2][:2] != [fecha[-4:]] * 2:
            continue
        acciones = re.search(r"\|\s*" + serie + r"\s*\|\s*([\d,]+)\s*\|[^|]*\|\s*\1\s*\|", tabla)
        if not acciones or not _numero(acciones[1]) or not _numero(saldo[1]) or not _numero(saldo[2]):
            continue
        q = int(_numero(acciones[1]))
        strike = _numero(saldo[2]) * 1e6 / q
        trimestre = ("first", "second", "third", "fourth")[(hoy.month - 1) // 3]
        ventana = (f"the {serie} are convertible at the option of the holders during the "
                   f"{trimestre} quarter of {hoy.year}")
        inicio = plano.find(ventana)
        habilitado = inicio >= 0 and bool(re.search(
            r"intent to settle potential conversions in the company[’']s common stock", plano[inicio:inicio+600]))
        bonos[serie] = Instrumento("Bono " + serie, q, q if habilitado else 0, strike, strike, plazo=m[1],
                                    deuda=_numero(saldo[1])*1e6, conversion=True)
        avisos.append(f"{serie} usa las acciones potenciales de la nota de EPS como aproximación.")
    if bonos:
        avisos.append("Bonos en el máximo bajo conversión íntegra en acciones. Precios iniciales o implícitos. "
                      "Al precio actual se exige una ventana de conversión vigente e intención de entrega en acciones. No se descuentan coberturas capped call.")
    return list(bonos.values())


def _importe_usd(numero, unidad):
    return (_numero(numero) or 0) * {"million": 1e6, "billion": 1e9, None: 1}.get(unidad, 1)


def _atm(plano, fecha):
    monto = r"\$([\d,.]+)(?: (million|billion))?"
    prefijo = "as of " + re.escape(fecha)
    directo = re.search(prefijo + r", [^.;]{0,100}?all " + monto +
                        r" [^.;]{0,80}?(?:remained|were) available [^.;]{0,55}?atm program", plano)
    if directo:
        return _importe_usd(*directo.groups())
    for m in re.finditer(r"established our " + monto + r" (20\d\d atm)\b", plano):
        vendido = re.search(prefijo + r", we issued and sold [\d,]+ shares under the " + m[3] +
                            r" for gross proceeds of " + monto, plano[m.end():m.end()+900])
        if vendido:
            return max(0, _importe_usd(m[1], m[2]) - _importe_usd(*vendido.groups()))
    ventas = re.search(r"sale of up to " + monto + r" of its ordinary shares under the at market sales agreement"
                       r".{0,100}?" + prefijo + r", the company had issued [\d,]+ ordinary shares under the new "
                       r"prospectus supplement generating an aggregate of approximately " + monto, plano)
    if ventas:
        return max(0, _importe_usd(ventas[1], ventas[2]) - _importe_usd(ventas[3], ventas[4]))
    return None


def _otros(plano, fecha, instrumentos, avisos):
    prefijo = "as of " + re.escape(fecha) + ", "
    for m in re.finditer(prefijo + r"there were ([\d,]+) restricted stock units that were vested but not yet released", plano):
        if (any(x.nombre == "RSU" for x in instrumentos) and _numero(m[1])
                and "unvested balance at " + fecha in plano):
            instrumentos.append(Instrumento("RSU adquiridas sin entregar", int(_numero(m[1]))))
            break
    if "pre-funded warrant" in plano:
        if re.search(prefijo + r"the [\w -]*pre-funded warrants (?:have been|were) fully exercised", plano):
            avisos.append("Se excluye la serie prefinanciada declarada íntegramente ejercida.")
        elif any(x.nombre == "Warrants" for x in instrumentos):
            avisos.append("No se añaden warrants prefinanciados por separado sin confirmar si están en el total.")
        else:
            m = re.search(prefijo + r"(?:there were |the company had )([\d,]+) pre-funded warrants outstanding"
                          r" with an exercise price of \$([\d.]+) per share", plano)
            if m and _numero(m[1]) and _numero(m[2]) is not None:
                q = int(_numero(m[1]))
                precio = _numero(m[2])
                libres = "immediately exercisable" in plano[m.end():m.end()+65]
                instrumentos.append(Instrumento("Warrants prefinanciados", q, q if libres else 0, precio, precio))
            else:
                avisos.append("Warrants prefinanciados sin saldo y precio residual verificables.")
    m = re.search(prefijo + r"the company (?:was |is )?obligated to issue ([\d,]+) additional "
                  r"shares of (?:its )?common stock (?:to the sellers|as (?:merger|acquisition) consideration)", plano)
    if m and _numero(m[1]):
        instrumentos.append(Instrumento("Emisión comprometida por adquisición", int(_numero(m[1]))))
        avisos.append("Revisar el pasivo de la contraprestación antes de calcular el EV tras la emisión.")
    elif re.search(r"contingent consideration|obligation to issue|commitment to issue", plano):
        avisos.append("Revisar posibles compromisos de emisión sin cantidad fija confirmada.")
    if "unvested restricted stock awards are included" in plano:
        avisos.append("Las RSA ya emitidas están incluidas en la base y se excluyen del incremento.")


def escenario(base, precio, instrumentos, modo, puente=None):
    """Puente = deuda + minoritarios + preferentes − caja del mismo corte."""
    nuevas = 0
    caja = deuda = 0
    for i in instrumentos:
        if modo == "básico":
            break
        if modo == "precio":
            if not i.ejercitable or i.precio_actual is None or i.precio_actual >= precio:
                continue
            q, coste = i.ejercitable, i.precio_actual
        elif modo == "máximo":
            q, coste = i.cantidad, i.precio
        else:
            raise ValueError(modo)
        nuevas += q
        if i.conversion:
            deuda = None if deuda is None or i.deuda is None else deuda + i.deuda
        else:
            caja = None if caja is None or coste is None else caja + q * coste
    total = base + nuevas
    cap = total * precio
    ev = None if None in (puente, caja, deuda) else cap + puente - caja - deuda
    return dict(total=total, nuevas=nuevas, aumento=nuevas/base, dilucion=nuevas/total,
                caja=caja, deuda=deuda, cap=cap, ev=ev)


def _millones(valor):
    return "s/d" if valor is None else f"{valor/1e6:,.3f}"


def _precio(valor):
    return "s/d" if valor is None else f"{valor:.6f}".rstrip("0").rstrip(".")


def informe_dilucion(texto, corte, mercado, balance, acciones, anual="", fuente="", fuente_anual="", hoy=None):
    titulo = "### Dilución potencial al cierre"
    if not corte or not texto:
        return titulo + "\n\nSin informe fechado para verificar instrumentos."
    try:
        fecha = _fecha(corte)
    except ValueError:
        return titulo + "\n\nFecha de corte inválida."
    precio = mercado.get("precio")
    base = _base_canje(texto, fecha) if acciones.get("canje") else _base(texto, fecha)
    if not base and not acciones.get("canje") and acciones.get("fecha") == corte and not acciones.get("clases"):
        base = acciones.get("cantidad")
    avisos = []
    plano = " ".join(texto.lower().split())
    instrumentos = _premios(texto, fecha, avisos)
    if balance and balance.get("anexo"):
        tramos = _opciones_anexo(texto, fecha, avisos)
        if tramos:
            instrumentos = [i for i in instrumentos if i.nombre != "Opciones"] + tramos
        _warrants_cliente(plano, avisos)
    bonos = _bonos(texto, anual, fecha, avisos, hoy or date.today())
    instrumentos.extend(bonos)
    _otros(plano, fecha, instrumentos, avisos)
    atm = _atm(plano, fecha)
    valido = isinstance(precio, (float, int)) and isfinite(precio) and precio > 0 and mercado.get("moneda") == "USD"
    lineas = [titulo, "", f"[Corte del {corte}]({fuente}). Solo saldos pendientes identificados en el informe. "
              "Se excluyen ejercicios ya realizados y se separan las ventas ATM opcionales."]
    if fuente_anual and anual and any(i.usa_anual for i in bonos):
        lineas.append(f"Condiciones complementarias del [informe anual]({fuente_anual}).")
    if acciones.get("fecha") and acciones["fecha"] != corte:
        lineas.append(f"El saldo del {acciones['fecha']} de la sección de mercado es posterior o de otra fecha. "
                      "No se combina con los instrumentos del cierre.")
    if instrumentos:
        lineas += ["", "| Instrumento | Pendientes | Ejercitables identificados | Precio USD (total / ejercitable) | Plazo |",
                   "|---|---:|---:|---:|---|"]
        for i in instrumentos:
            coste = _precio(i.precio)
            if i.ejercitable and i.precio_actual != i.precio:
                coste += " / " + _precio(i.precio_actual)
            disponibles = f"{i.ejercitable:,}" if i.ejercitable else "—"
            lineas.append(f"| {i.nombre} | {i.cantidad:,} | {disponibles} | {coste} | {i.plazo} |")
    if acciones.get("canje") and base:
        avisos.append("Base económica con canje 1:1 de la clase B. EV suspendido hasta verificar minoritarios.")
    if not base or (acciones.get("clases") and not acciones.get("canje")):
        avisos.append("Sin base común inequívoca al cierre. No sumar unidades canjeables a las clases existentes.")
    elif not valido:
        avisos.append("Sin precio positivo en USD. Valoración suspendida.")
    elif not instrumentos:
        avisos.append("Cobertura insuficiente para cuantificar dilución. No equivale a dilución cero.")
    else:
        puente = None
        if (balance and not acciones.get("canje") and not acciones.get("clases") and balance.get("corte") == corte and mercado.get("multiples_ev_validos")
                and not balance.get("faltan") and None not in (balance.get("deuda"), balance.get("caja"))):
            puente = balance["deuda"] + (balance.get("minoritarios") or 0) + (balance.get("preferentes") or 0) - balance["caja"]
        lineas += ["", f"Precio constante de {_precio(precio)} USD. Importes en millones de USD.",
                   "", "| Escenario | Acciones totales | Aumento | Dilución | Caja nueva | Deuda cancelada | Capitalización | EV |",
                   "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for modo, nombre in (("básico", "Básico"), ("precio", "Al precio actual"), ("máximo", "Máximo identificado")):
            r = escenario(base, precio, instrumentos, modo, puente)
            if modo == "precio" and not any(i.ejercitable and i.precio_actual is not None for i in instrumentos):
                lineas.append("| Al precio actual | s/d | — | — | — | — | — | — |")
                avisos.append("Sin volumen ejercitable confirmado al precio actual.")
                continue
            if ((modo == "máximo" and any(i.nombre.startswith("Emisión comprometida") for i in instrumentos))
                    or (r["deuda"] and balance and r["deuda"] > (balance.get("deuda") or 0))):
                r["ev"] = None
            lineas.append(f"| {nombre} | {r['total']:,} | {r['aumento']:.2%} | {r['dilucion']:.2%} | "
                          + " | ".join(_millones(r[k]) for k in ("caja", "deuda", "cap", "ev")) + " |")
        lineas.append(f"\n**Riesgo de dilución** · {r['nuevas']:,} acciones adicionales bajo los supuestos máximos "
                      f"reducirían la participación relativa de un accionista en {r['dilucion']:.2%}.")
        lineas.append("Aumento = nuevas / básicas. Dilución = nuevas / total final. El máximo supone entrega íntegra "
                      "y ejercicio incluso fuera de dinero. No es un límite contractual ni una previsión de EPS.")
        if any(i.media for i in instrumentos):
            avisos.append("Opciones y warrants agrupados por precio medio. El escenario a precio actual aproxima "
                          "el ejercicio de bloques habilitados por debajo de la cotización. Puede omitir tramos o incluir otros fuera de dinero.")
        if puente is None:
            avisos.append("EV sin publicar porque el control financiero está pendiente.")
        elif r["ev"] is None:
            avisos.append("EV máximo sin confirmar por falta de un ajuste fiable de caja o pasivos.")
    if atm is not None:
        equiv = f" A precio constante equivaldría a {int(atm/precio):,} acciones antes de gastos." if valido else ""
        lineas.append(f"\n**ATM opcional** · Capacidad bruta estimada al cierre de {_millones(atm)} M USD.{equiv} "
                      "Verificar ventas posteriores antes de usar este saldo.")
    elif re.search(r"\batm program\b|at-the-market (?:offering|facility)", plano):
        avisos.append("Se menciona un ATM sin capacidad residual verificada.")
    if "warrant outstanding" in plano and "contingent upon future events" in plano:
        avisos.append("Warrant sujeto a hitos. Se excluye si no se puede conciliar con el saldo pendiente.")
    if balance and (balance.get("nominal") or balance.get("convertibles")) and not bonos:
        avisos.append("Deuda convertible sin cantidad fiable de acciones del emisor. Se excluye del incremento.")
    lineas.extend([""] + ["- " + x for x in dict.fromkeys(avisos)])
    return "\n".join(lineas)
