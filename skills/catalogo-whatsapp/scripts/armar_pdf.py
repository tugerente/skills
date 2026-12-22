# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Arma el PDF del «Catálogo para WhatsApp»: un catálogo DEL DUEÑO (su nombre, sus productos, sus precios, cómo pedirle)
con un pie discreto de tuGerente.

Qué escribe el dueño y qué escribe este script (references/reglas.md):
- El dueño (por la IA, con su dictado) aporta: nombre del negocio, productos con categoría, precio y unidad, si muestra
  precios, su WhatsApp, horario y delivery. Todo estructurado y validado: cada palabra de un nombre y cada cifra tiene que
  estar en lo que el dueño dictó (campo `dictado`), y el dueño tiene que haber confirmado la lista (`confirmado`).
- Este script escribe TODO lo demás desde las plantillas de references/reglas.md: títulos, «Cómo hacer tu pedido», el
  formato de los precios, los avisos, el pie y el mensaje del chat con la oferta. La IA no escribe texto libre.
- Sin precio claro de un producto: «Consulta el precio». Con `muestra_precios` en false: ningún precio, aunque el JSON lo traiga.

Uso:
    uv run scripts/armar_pdf.py catalogo.json --listar               # valida y devuelve la lista para leérsela al dueño
    uv run scripts/armar_pdf.py catalogo.json catalogo.pdf           # PDF (+ catalogo.mensaje.txt con el mensaje del chat)
    uv run scripts/armar_pdf.py catalogo.json --solo-texto           # el catálogo en texto (sin poder armar el PDF)
    uv run scripts/armar_pdf.py catalogo.json --mensaje              # solo el mensaje del chat (aviso y oferta)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import importlib.util
import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlencode
from xml.sax.saxutils import escape

SKILL = "catalogo-whatsapp"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
CANALES = ("claude", "chatgpt", "whatsapp")
CLAVES_E = {"canal", "ya_es_cliente", "negocio", "nombre_confirmado", "lista_huella", "dictado", "confirmado", "muestra_precios", "productos", "pedidos"}
CLAVES_P = {"nombre", "categoria", "precio", "texto", "unidad", "frase"}
CLAVES_PEDIDOS = {"whatsapp", "horario", "delivery"}
CLAVES_HORARIO = {"desde", "hasta", "abre", "cierra", "frase"}
CLAVES_DELIVERY = {"hace", "zona", "costo_bs", "texto", "frase"}
# Campos de texto libre de otros diseños: aquí no existen, el script los escribe.
LEGADO = {"descripcion", "oferta", "veredicto", "resumen", "texto", "nota", "primer_paso", "cierre", "portada", "pie",
          "slogan", "eslogan", "promocion", "promociones", "descuento", "mensaje"}
CONECTORES = {"de", "del", "la", "el", "los", "las", "con", "y", "para", "en", "a", "al", "por", "un", "una", "o", "e"}
EQUIV = [{"kg", "kilo", "kilos", "kilogramo", "kilogramos"}, {"g", "gr", "gramo", "gramos"},
         {"l", "lt", "lts", "litro", "litros"}, {"ml", "mililitro", "mililitros"},
         {"cm", "centimetro", "centimetros"}, {"mm", "milimetro", "milimetros"},
         {"m", "mt", "mts", "metro", "metros"}, {"pulg", "pulgada", "pulgadas"}]


# --- Reglas ---------------------------------------------------------------------------------------------------------
def _json_de(n: int, ruta: Path | None = None) -> dict:
    ruta = ruta or RAIZ_SKILL / "references" / "reglas.md"
    return json.loads(re.findall(r"```json\s*(\{.*?\})\s*```", ruta.read_text(encoding="utf-8"), re.DOTALL)[n])


def leer_reglas() -> dict:
    return _json_de(0)


def leer_plantillas() -> dict:
    return _json_de(1)


def leer_pie() -> dict:
    return _json_de(2)


def leer_oferta(ruta: Path = RAIZ_SKILL / "references" / "ofertas.md") -> dict:
    o, tema = {}, None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\w+)\s*$", linea)
        if m:
            tema = m.group(1)
            o[tema] = {}
        elif tema and linea.startswith("Título: "):
            o[tema]["titulo"] = linea[len("Título: "):].strip()
        elif tema and linea.startswith("Texto: "):
            o[tema]["texto"] = linea[len("Texto: "):].strip()
    return o


def cargar_molde():
    """Busca molde_pdf.py: primero junto al skill (copia para instalar), después en pdf/ del repo. Se usa solo para las
    fuentes, los colores neutros, el nombre de la marca y el enlace de agenda del chat; el PDF del catálogo se arma aquí."""
    for c in [AQUI / "molde" / "molde_pdf.py"] + [p / "pdf" / "molde_pdf.py" for p in RAIZ_SKILL.parents]:
        if c.exists():
            spec = importlib.util.spec_from_file_location("molde_pdf", c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["molde_pdf"] = mod
            spec.loader.exec_module(mod)
            return mod
    sys.exit("No encuentro el molde del PDF (molde_pdf.py). Entrega el catálogo en texto con --solo-texto.")


def cargar_cifras():
    """El lector único de cifras: junto al molde en el paquete instalado, o en comun/ del repo (docs/lector-unico.md)."""
    sys.dont_write_bytecode = True
    for c in [AQUI / "molde" / "cifras.py"] + [p / "comun" / "cifras.py" for p in AQUI.parents]:
        if c.exists():
            spec = importlib.util.spec_from_file_location("cifras", c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["cifras"] = mod
            spec.loader.exec_module(mod)
            return mod
    sys.exit("No encuentro el lector de cifras (cifras.py).")


C = cargar_cifras()


# --- Texto y cifras del dueño ---------------------------------------------------------------------------------------
def _norm(t) -> str:
    t = unicodedata.normalize("NFKC", str(t))
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


# Las palabras que forman una cifra dicha en palabras (para ubicar dónde empieza y termina; el VALOR lo lee comun/cifras.py).
_PALABRAS_NUM = {"cero", "un", "uno", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once",
                 "doce", "trece", "catorce", "quince", "dieciseis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiun",
                 "veintiuno", "veintiuna", "veintidos", "veintitres", "veinticuatro", "veinticinco", "veintiseis", "veintisiete",
                 "veintiocho", "veintinueve", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa", "cien",
                 "ciento", "doscientos", "doscientas", "trescientos", "trescientas", "cuatrocientos", "cuatrocientas", "quinientos",
                 "quinientas", "seiscientos", "seiscientas", "setecientos", "setecientas", "ochocientos", "ochocientas",
                 "novecientos", "novecientas"}
# Una cifra es un PRECIO solo si lo dice su contexto; una cantidad («50 kilos») o una hora («de 8 a 18») no lo es.
CUES_PRECIO = {"a", "en", "cuesta", "cuestan", "vale", "valen", "precio", "por", "bs", "bob", "cobro", "cobramos", "sale", "salen"}
SIGUE_PRECIO = {"bolivianos", "boliviano", "bs", "bob", "el", "la", "cada", "c", "x"}
VAGO = {"como", "unos", "unas", "aproximadamente", "aprox", "cerca", "depende", "quiza", "quizas", "creo", "alrededor",
        "casi", "entre", "supongo"}
DELIVERY = {"delivery", "domicilio", "envio", "envios", "enviamos", "entrega", "entregas", "entregamos", "reparto",
            "repartimos"}
NEGACION = {"no", "sin", "tampoco", "nunca", "ni"}
DIAS_TOK = {"lunes": "lunes", "martes": "martes", "miercoles": "miercoles", "jueves": "jueves", "viernes": "viernes",
            "sabado": "sabado", "domingo": "domingo"}
TODOS_LOS_DIAS = {"dia", "diario", "diariamente", "siempre"}
UNIDAD_PALABRAS = {"unidad": {"cada", "unidad", "c", "u", "pieza"}, "kilo": {"kilo", "kg", "kilogramo"}, "libra": {"libra", "lb"},
                   "litro": {"litro", "l", "lt", "lts"}, "docena": {"docena"}, "caja": {"caja"}, "bolsa": {"bolsa"},
                   "paquete": {"paquete"}, "metro": {"metro", "m", "mt", "mts"}, "par": {"par"}, "porcion": {"porcion"},
                   "plato": {"plato"}, "vaso": {"vaso"}, "botella": {"botella"}, "lata": {"lata"}, "bandeja": {"bandeja"},
                   "quintal": {"quintal"}, "arroba": {"arroba"}, "saco": {"saco"}, "tira": {"tira"}, "maple": {"maple"}, "atado": {"atado"},
                   "rollo": {"rollo"}, "racion": {"racion"}, "galon": {"galon"}, "frasco": {"frasco"}, "balde": {"balde"}, "bulto": {"bulto"},
                   "barra": {"barra"}, "sobre": {"sobre"}, "tarro": {"tarro"},
                   "sachet": {"sachet"}, "cuartilla": {"cuartilla"}, "cuarto": {"cuarto"}, "cajon": {"cajon"}, "plancha": {"plancha"},
                   "hoja": {"hoja"}, "mazo": {"mazo"}, "ristra": {"ristra"}}
MEDIDAS = {"kilo", "kg", "kilogramo", "gramo", "g", "gr", "litro", "l", "lt", "lts", "ml", "mililitro", "metro", "m", "mt",
           "mts", "cm", "mm", "centimetro", "milimetro", "pulgada", "pulg", "unidad", "docena", "pieza", "par", "hueco",
           "caja", "bolsa", "paquete", "libra", "lb"}


def _singular(w: str) -> str:
    return w[:-1] if w.endswith("s") and len(w) > 3 else w


_GRUPO = {}
for _g in EQUIV:
    _can = min(_singular(x) for x in _g)
    for _x in _g:
        _GRUPO[_singular(_x)] = _can


def _canon(t: str) -> str:
    if t[:1].isdigit():
        return t
    s = _singular(t)
    return _GRUPO.get(s, s)


_MEDIDAS_C = {_canon(x) for x in MEDIDAS}
_UNIDAD_C = {k: {_canon(x) for x in v} for k, v in UNIDAD_PALABRAS.items()}
_DELIVERY_C = {_canon(x) for x in DELIVERY}


_PAL_NUM = "|".join(sorted([*_PALABRAS_NUM, "mil", "millon", "millones"], key=len, reverse=True))
BS_PUNTO = r"\bbs\s*\.(?=\s*(?:\d|(?:" + _PAL_NUM + r")\b))"  # «Bs. 12», «Bs. dieciocho mil»: el punto es de la abreviatura


def _bs(texto: str) -> str:
    return re.sub(BS_PUNTO, "bs", _norm(texto))


def _toks(texto: str) -> list[str]:
    """Palabras, cifras completas («12,50» es una) y fin de frase (. ; ! ? y salto de línea). Lo demás se ignora. «medio boliviano» es 0,50."""
    t = re.findall(r"\d{1,2}:\d{2}|\d+(?:[.,]\d+)*|[a-z]+|[;!?\n,]|\.(?!\d)", _bs(texto))
    out, i = [], 0
    while i < len(t):
        if t[i] == "medio" and t[i + 1:i + 2] in (["boliviano"], ["bolivianos"]):
            out += ["0,50", "boliviano"]
            i += 2
        else:
            out.append(t[i])
            i += 1
    return out


_LEIDAS: dict[str, float | None] = {}


def _leer(texto: str) -> float | None:
    """El valor de un trozo de cifra dicha, leído por comun/cifras.py (el lector único), o None si no se lee con certeza: ambiguo
    («12,500», «doce cincuenta», «dos mil cinco», «1,234,567», «Ciento»), ilegible, o dicho como aproximado («unos 18»: un precio
    aproximado nunca se lee aquí; el Catálogo lo repregunta). El cero SÍ se lee (0.0); nunca se imprime como precio."""
    if texto not in _LEIDAS:
        L = C.leer_monto(texto, "bs")
        _LEIDAS[texto] = float(L.valor) if L.se_lee and not L.aproximado else None
    return _LEIDAS[texto]


def _valor_digitos(tok: str) -> float | None:
    """Una cifra en dígitos con la convención boliviana (punto de miles, coma decimal), leída por el lector único."""
    return None if ":" in tok else _leer(tok)


def ambiguas(toks: list[str]) -> list[str]:
    """Cifras que se pueden leer de dos formas: «12,500», «0,500», «doce cincuenta», «12 50». Nunca se propone una."""
    out = [t for t in toks if t[:1].isdigit() and ":" not in t and _valor_digitos(t) is None]
    out += [" ".join(toks[i:j]) for i, j, v in cifras(toks) if v is None and not toks[i][:1].isdigit()]
    return out


def _valor_palabras(toks: list[str]) -> float | None:
    return _leer(" ".join(toks))


def _corrida_palabras(toks: list[str], i: int) -> int:
    j = i
    while j < len(toks) and (toks[j] in _PALABRAS_NUM or toks[j] == "mil" or
                             (toks[j] == "y" and j > i and j + 1 < len(toks) and toks[j + 1] in _PALABRAS_NUM)):
        j += 1
    return j


def cifras(toks: list[str]) -> list[tuple[int, int, float]]:
    """Cada cifra COMPLETA de las palabras: (desde, hasta, valor). Aquí solo se UBICA dónde empieza y termina cada cifra (eso es
    el dictado: «12,50» es una cifra, nunca 12 y 50); el valor lo lee comun/cifras.py y es None si no se lee con certeza."""
    out, i = [], 0
    while i < len(toks):
        t = toks[i]
        if t[:1].isdigit() and ":" in t:
            i += 1
        elif t[:1].isdigit():
            j = i + 1
            if j < len(toks) and toks[j] in ("mil", "millon", "millones"):  # «18 mil», «2 millones»
                j += 1
            elif _valor_digitos(t) is not None and j + 1 < len(toks) and toks[j] == "con" and re.fullmatch(r"\d{1,2}", toks[j + 1]):
                j += 2  # «12 con 50»
            out.append((i, j, _leer(" ".join(toks[i:j]))))
            i = j
        elif t in _PALABRAS_NUM or t == "mil":
            j = _corrida_palabras(toks, i)
            if j < len(toks) and toks[j] in ("millon", "millones") and j > i:  # «un millón», «dos millones»
                j += 1
            if j + 1 < len(toks) and toks[j] == "con" and toks[j + 1] in _PALABRAS_NUM:
                k = _corrida_palabras(toks, j + 1)
                b = _valor_palabras(toks[j + 1:k])
                if b is not None and 0 < b < 100:
                    j = k  # «doce con cincuenta»: lo lee el lector («doce con cinco» le sale ambiguo)
            out.append((i, j, _leer(" ".join(toks[i:j]))))
            i = max(j, i + 1)
        else:
            i += 1
    for k in range(1, len(out)):  # dos cifras pegadas («12 50»): no se sabe cuál es cuál
        if out[k][0] == out[k - 1][1]:
            out[k - 1] = (out[k - 1][0], out[k - 1][1], None)
            out[k] = (out[k][0], out[k][1], None)
    return out


def es_precio(toks: list[str], s: int, e: int) -> bool:
    """¿La cifra toks[s:e] es un precio? No si es una cantidad («50 kilos»); sí si dice «bolivianos», «Bs», «a 12», «12 el kilo»."""
    prev = toks[s - 1] if s > 0 else ""
    nxt = toks[e] if e < len(toks) else ""
    if _canon(nxt) in _MEDIDAS_C:
        return False
    return nxt in SIGUE_PRECIO or prev in CUES_PRECIO


def numeros_dictados(dictado: str) -> set[float]:
    """Las cifras completas que dijo el dueño (para el revisor de casos). Ningún tramo suelto."""
    return {v for _, _, v in cifras(_toks(dictado)) if v is not None}


def _palabras(t) -> list[str]:
    return re.findall(r"\w+", _norm(t))


def _fmt_bs(x: float) -> str:
    """Formato de Bolivia («Bs 12,50», «Bs 18.000»): lo da el lector único."""
    return C.fmt_bs(C.Fraction(str(round(x, 2))))  # el decimal tal como se escribe (0,10), no el binario de 0.1


def _hora(h: str) -> str:
    hh, mm = h.split(":")
    return f"{int(hh)}:{mm}"


def _buscar(frase_toks: list[str], toks: list[str]) -> int:
    """Primer lugar de `toks` donde está la frase (palabras en el mismo orden, seguidas), tolerando mayúsculas, tildes,
    plural y kg/kilos. Una cifra del nombre no puede ser el precio. -1 si no está."""
    nc = [_canon(t) for t in frase_toks if t not in ";!?\n.,"]
    cc = [_canon(t) for t in toks]
    n = len(nc)
    if not n:
        return -1
    for i in range(len(cc) - n + 1):
        if cc[i:i + n] == nc and not any(nc[k][:1].isdigit() and es_precio(toks, i + k, i + k + 1) for k in range(n)):
            return i
    return -1


# --- La compuerta: la única función que valida lo que llena la IA ---------------------------------------------------
class Dic:
    """Lo que dijo el dueño, listo para comprobar."""

    def __init__(self, mensajes: list[str]):
        txt = "\n".join(mensajes)
        self.msgs = list(mensajes)
        self.norm = re.sub(r"[ \t]+", " ", _bs(txt))
        self.toks = _toks(txt)
        self.digitos = re.sub(r"\D", "", txt)
        self.txt = txt


def _alfabeto_es(t: str) -> bool:
    """Solo letras del español: a-z, ñ, ü y vocales con tilde. Una «ʙ» de versalita o una «Ō» con raya no pasan."""
    for c in unicodedata.normalize("NFD", t):
        if c.isalpha() and not ("a" <= c.lower() <= "z"):
            return False
        if unicodedata.category(c) == "Mn" and c not in "\u0301\u0308\u0303":
            return False
    return True


def _texto_valido(v, que: str, max_pal: int, R: dict, D: Dic, errores: list[str], toks_en: list[str] | None = None,
                  donde: str = "lo que dictó el dueño") -> str | None:
    if not isinstance(v, str) or not v.strip():
        errores.append(f"{que}: tiene que ser texto del dueño, no vacío.")
        return None
    t = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", v).strip())
    if any(unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs") for c in t) or not _alfabeto_es(t):
        errores.append(f"{que} «{t}»: trae letras o símbolos que no son del español.")
        return None
    ok = True
    if not re.fullmatch(r"[\w .,'’\-/()&+\"“”#°ºª:]+", t):
        errores.append(f"{que} «{t}»: trae símbolos que no van en un catálogo.")
        ok = False
    if re.search(R["prohibido_en_nombres"], t, re.IGNORECASE) or re.search(R["prohibido_en_nombres"], _bs(t), re.IGNORECASE):
        errores.append(f"{que} «{t}»: trae un precio, una promoción, un enlace o la marca. El precio va en su campo, y una "
                       "promoción se resuelve poniendo el precio final.")
        ok = False
    if len(_palabras(t)) > max_pal or len(t) > R["max_largo_nombre"]:
        errores.append(f"{que} «{t}»: es demasiado largo (hasta {max_pal} palabras y {R['max_largo_nombre']} letras).")
        ok = False
    if ok and _buscar(_toks(t), toks_en if toks_en is not None else D.toks) < 0:
        errores.append(f"{que} «{t}»: no está, con esas palabras y en ese orden, en {donde}. Usa sus palabras exactas.")
        ok = False
    return t if ok else None


def _nombre_negocio(v, R: dict, errores: list[str]) -> str | None:
    """El nombre del negocio es del dueño y lo confirma él al oírlo: aquí solo se revisa la forma (1 a N palabras, una línea,
    sin caracteres de control ni de otro alfabeto). No se filtra por palabras: el nombre es del dueño y lo confirma al oírlo."""
    if not isinstance(v, str) or not v.strip():
        errores.append("negocio: tiene que ser el nombre del negocio, no vacío.")
        return None
    if any(unicodedata.category(c) in ("Cc", "Cf", "Co", "Cs", "Zl", "Zp") for c in v):
        errores.append("negocio: trae saltos de línea o caracteres de control; es solo el nombre, en una línea.")
        return None
    t = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", v).strip())
    if not _alfabeto_es(t):
        errores.append(f"negocio «{t}»: trae letras que no son del español.")
        return None
    if not re.fullmatch(r"[\w .,'’\-/()&+\"“”#°ºª:]+", t) or "://" in t:
        errores.append(f"negocio «{t}»: trae símbolos que no van en un nombre; es solo el nombre del negocio.")
        return None
    if not 1 <= len(_palabras(t)) <= R["max_palabras_negocio"] or len(t) > R["max_largo_nombre"]:
        errores.append(f"negocio «{t}»: de 1 a {R['max_palabras_negocio']} palabras y hasta {R['max_largo_nombre']} letras.")
        return None
    return t


def cargar_json(texto: str):
    return json.loads(texto)


def texto_monto(t, D: "Dic | None" = None, numero=None):
    """Lee el `texto` de un monto (lo que dijo el dueño: «18.000», «12,50», «doce») con el lector único (comun/cifras.py).
    Devuelve ("ok", valor); ("amb", None) si es ambiguo o es cero (no hay precio que imprimir: se repregunta); o ("mal", None)
    si no es un monto solo, es aproximado («unos 18 mil»: el Catálogo lo repregunta), no es lo que dijo el dueño o, con `numero`,
    no coincide con el número del JSON (cotejar)."""
    if not isinstance(t, str) or not t.strip() or len(t) > 30:
        return "mal", None
    if D is not None and re.sub(r"\s+", " ", _bs(t)).strip(" .") not in D.norm:
        return "mal", None
    L = C.cotejar(numero, t) if numero is not None else C.leer_monto(t, "bs")
    if L.estado == "ambiguo" and not (L.aproximado or L.cota or L.rango or L.multiplicador):
        return _monto_ambiguo(t, numero)
    if L.estado != "ok" or L.valor is None or L.aproximado:
        return "mal", None
    return ("amb", None) if L.valor == 0 else ("ok", float(L.valor))


def _monto_ambiguo(t: str, numero) -> tuple[str, None]:
    """El lector dice «ambiguo». `cotejar` no mira el número del JSON en ese caso, y aquí no puede pasar que un precio que no
    coincide con lo dictado se vuelva «sin precio»: el dueño SÍ lo dictó. Como antes de migrar: es ("amb", None) —sin precio y se
    repregunta— solo si el texto es UNA cifra que no se lee con certeza («12,500», «doce cincuenta»), y si la IA puso un número
    que no es esa cifra, se detiene ("mal"). Dos cifras («25-30», «18 20 mil», «Bs 25 y 3 dólares») o un número distinto del de
    «dos mil cinco» (2.005; el lector lo deja ambiguo con 2.500) también se detienen."""
    tk = [x for x in _toks(t) if x not in ("bs", "bolivianos", "boliviano", "bob", ".")]
    if len(tk) >= 2 and tk[-1] in CENT:
        tk = tk[:-1]
    cs = cifras(tk)
    if len(cs) != 1 or cs[0][0] != 0 or cs[0][1] != len(tk):
        return "mal", None
    x = _num_json(numero)
    if x is not None and "mil" in tk and not tk[0][:1].isdigit():  # «dos mil cinco» = «dos mil» + «cinco»
        k = tk.index("mil")
        izq, der = _leer(" ".join(tk[:k + 1])), (_leer(" ".join(tk[k + 1:])) if tk[k + 1:] else 0.0)
        if izq is not None and der is not None and abs(izq + der - x) > 1e-9:
            return "mal", None
    return "amb", None


def _num_json(v) -> float | None:
    if isinstance(v, bool):
        return None
    if not isinstance(v, (int, float)):
        return None
    try:
        x = float(v)
    except OverflowError:
        return None
    return round(x, 6) if math.isfinite(x) else None


RELLENO_INICIO = CONECTORES | {"vendo", "tengo", "hay", "tambien", "ademas", "tenemos", "ofrezco", "ofrecemos", "vendemos", "mas", "luego", "despues", "pues"}


def _empieza_limpio(norm: str, pos: int) -> bool:
    """La frase empieza donde empieza una oración, una enumeración o tras un verbo de venta; no a mitad de «50 kilos»."""
    antes = norm[:pos].rstrip()
    if not antes or antes[-1] in ".;:!?\n,":
        return True
    ult = re.findall(r"[a-z]+|\d+(?:[.,]\d+)*", antes)
    return bool(ult) and ult[-1] in RELLENO_INICIO


_COLA = re.compile(r"\b(mas o menos|y pico|tipo|por ahi|o algo asi|aproximad\w*|segun|desde|hasta|perdon\w*|no|antes|ahora|"
                   r"menos|excepto|salvo|pero|aunque|mejor|bueno|casi|depende|como|tampoco|o|mas|digo|subio|bajo|rectifico|equivoque|"
                   r"minimo|maximo|solo)\b")
_COLA_SIG = re.compile(r"^(mas o menos|y pico|tipo|por ahi|aproximad\w*|segun|depende|perdon\w*|digo|mejor|ahora|antes|solo|solamente|"
                       r"bueno|casi|minimo|maximo|desde|subio|bajo|rectifico|me equivoque|pero|excepto|menos|salvo|o|u|ni|aunque|sino|aprox|creo|quiza\w*|"
                       r"tal vez|como|mentira|error|corrijo|espera|mejor dicho|o sea|\d[\d.,]*\s+(bs|bolivianos?|dolares?|usd|pesos|centavos|ctvs|cts|mil)\b)\b")


def _termina_limpio(norm: str, fin: int) -> bool:
    """La frase termina donde termina la oración, y la oración siguiente no la corrige («Más o menos.», «Perdón, a 13.»)."""
    cola = norm[fin:].lstrip(" ")
    if not cola or cola[0] in ".;!?\n":
        sig = re.sub(r"^[.;!?\n ]+", "", cola)
        return not _COLA_SIG.match(sig)
    c1 = re.split(r"[,.;!?\n]", cola, maxsplit=1)[0]
    if cola[0] != "," and _COLA.search(c1):
        return False
    if re.match(r"(y|e|o|ni)\b", cola) and (re.search(r"\d", c1) or cifras(_toks(c1))):
        return False  # «…a 15 la bolsa y pan de hamburguesa a 12»: dos precios en una oración; no se recorta por «y»
    resto = cola[1:] if cola[0] == "," else (cola.split(",", 1)[1] if "," in cola else "")
    c2 = re.split(r"[.;!?\n]", resto, maxsplit=1)[0].lstrip(" ")
    return not _COLA.search(" ".join(c2.split()[:4]))


def _frase(v, que: str, D: Dic, errores: list[str], final: bool = True) -> list[str] | None:
    """La frase del dueño que respalda un dato: un trozo EXACTO del dictado, de una sola oración, que empieza donde empieza
    algo y termina donde termina la oración. Devuelve sus palabras."""
    if not isinstance(v, str) or not v.strip():
        errores.append(f"{que}: falta `frase`, el trozo exacto del dictado donde el dueño lo dice.")
        return None
    f = re.sub(r"[ \t]+", " ", _bs(v)).strip()
    if len(f) > 220:
        errores.append(f"{que}: la frase es muy larga (hasta 220 letras): cita solo la oración que lo dice.")
        return None
    if f not in D.norm:
        errores.append(f"{que}: la frase «{v[:60]}» no es un trozo exacto de lo que dictó el dueño. Cópiala tal cual, con su puntuación.")
        return None
    if re.search(r"[;!?\n]|\.(?!\d)", f.strip(" .;!?")):
        errores.append(f"{que}: la frase abarca más de una oración; cita solo la que lo dice.")
        return None
    pos = [m for m in re.finditer(re.escape(f.strip(" .;!?")), D.norm)]
    f2 = f.strip(" .;!?")
    if not any(_empieza_limpio(D.norm, m.start()) for m in pos):
        errores.append(f"{que}: la frase empieza a mitad de una oración o de un nombre. Cópiala desde el nombre del producto o de la frase.")
        return None
    if final and not any(_empieza_limpio(D.norm, m.start()) and _termina_limpio(D.norm, m.end()) for m in pos):
        errores.append(f"{que}: la frase está cortada antes de que termine la oración (lo que sigue cambia lo que dijo el dueño: «más o "
                       "menos», «pero ahora no», «perdón»…). Cita la oración completa; si dice más de un precio, ese producto sale sin precio.")
        return None
    return _toks(f.strip(" .;!?"))


AUSENTE_PROD = {"no", "ya", "nunca", "tampoco", "vecino", "vecina", "vende", "vendia", "vendian", "venden", "antes", "ahora",
                "deje", "dejo", "acabo", "agoto", "agotado", "agote"}
CORRECCION = {"perdon", "antes", "ahora", "menos", "excepto", "salvo", "mejor", "bueno", "pero", "aunque", "no", "tampoco", "digo",
              "subio", "bajo", "sube", "baja", "rectifico", "equivoque", "equivoco", "corrijo", "cambio", "cambie", "nuevo"}
VAGO_RE = re.compile(r"\b(como|unos|unas|aproximadamente|aprox\w*|cerca|depende|quiza\w*|creo|alrededor|casi|entre|supongo|"
                     r"tipo|segun|desde|hasta|pico|ahi|asi|rondando|mas|menos|minimo|maximo|mayor|menor|mayorista|minorista)\b")
MONEDA_RE = re.compile(r"\$|\b(dolar\w*|usd|us|sus|verdes?|euros?|reales|soles|pesos?|pesitos?|yuanes)\b")
GLUE = {"bolivianos", "boliviano", "bs", "bob", "pesos", "peso", "con", "coma", "centavo", "centavos"}
MARCADORES_DIA = {"noche", "noches", "tarde", "tardes", "manana", "mananas", "mediodia", "medianoche", "madrugada", "am", "pm"}
EXC_SIG = {"solo", "solamente", "bueno", "si", "pero", "menos", "excepto", "salvo", "no", "tampoco", "aunque", "depende", "ahora",
           "antes", "mejor", "perdon"}
KW_HORARIO = {"atiendo", "atendemos", "abro", "abrimos", "cierro", "cerramos", "horario", "horarios", "abierto", "abiertos",
              "cerrado", "cerrados", "abre", "cierra", "atiende"}
KW_DELIVERY = {"delivery", "domicilio", "envio", "envios", "enviamos", "entrega", "entregas", "entregamos", "reparto", "repartimos"}
AMBIGUAS_PAL = {"centavo", "centavos", "ctv", "ctvs", "cts", "medio", "media", "mitad"}
CENT = {"centavo", "centavos", "ctv", "ctvs", "cts"}  # «50 centavos» = 0,50 solo como «<entero 1 a 99> centavos» pegado al precio
DET = {"el", "la", "los", "las", "un", "una", "por", "x", "c"}
PRECIO_CUES = {"a", "cuesta", "cuestan", "vale", "valen", "por", "sale", "salen", "cobro", "cobramos", "bs", "bob", "precio", "es"}
PRECIO_SIGUE = {"bolivianos", "boliviano", "bs", "bob"}
ENTRE_NOMBRE_Y_PRECIO = CONECTORES | PRECIO_CUES | PRECIO_SIGUE | {"cuesta", "vale", "cuestan", "valen", "sale", "salen", "cada", "precio", "es"}
VERBOS_ATENCION = {"atiendo", "atendemos", "abro", "abrimos", "horario"}
VERBOS_DELIVERY = {"hago", "hacemos", "realizo", "realizamos", "tengo", "tenemos", "damos", "doy", "ofrezco", "ofrecemos"}
CORR_PEDIDO = {"menos", "excepto", "salvo", "pero", "aunque", "perdon", "antes", "ahora", "si", "tambien", "solo", "solamente", "bueno"}
DIAS_MAP = {"lunes": "lunes", "martes": "martes", "miercoles": "miercoles", "jueves": "jueves", "viernes": "viernes",
            "sabado": "sabado", "sabados": "sabado", "domingo": "domingo", "domingos": "domingo"}
COSTO_PAL = {"cuesta", "cobro", "cobramos", "vale", "cobra", "cuestan", "por"}
NO_NOMBRE = {"perdon", "error", "mentira", "quise", "decir", "era", "uy", "ah", "disculpa", "corrijo", "equivoque", "realidad", "espera", "mejor"}
PIDE_COMPRA = {"minima", "minimo", "compra", "compras", "desde", "hasta", "mas"}


def _nombre_toks(nom: str) -> list[str]:
    return [t for t in _toks(nom) if t not in ";!?\n.,"]


def _precio_candidato(ft: list[str], fin: int):
    """El precio de un producto dentro de su frase. Devuelve (estado, cifra, error): estado «ok»; «vago» o «varios» (queda sin
    precio por decisión del script: aproximado, otra moneda, o más de un precio, una corrección, una promoción); o «error» (hay que
    preguntarle al dueño). En la duda: sin precio."""
    resto = ft[fin:]
    cs = cifras(ft)
    amb = [c for c in cs if c[0] >= fin and c[2] is None] + [("x",)] * len(ambiguas([t for t in resto if t[:1].isdigit()]))
    cent_ok = {ft[c[1]] for c in cs if c[0] >= fin and c[1] < len(ft) and ft[c[1]] in CENT and c[2] is not None and
               float(c[2]).is_integer() and 1 <= c[2] <= 99 and re.fullmatch(r"\d+|[a-z]+", ft[c[0]])}
    if amb or (set(resto) & AMBIGUAS_PAL) - cent_ok:
        return "error", None, ("una cifra se puede leer de dos formas («12,500», «0,500», «doce cincuenta», «12 50», «centavos», "
                               "«un boliviano cincuenta», «2 y medio»). Pregúntale al dueño cuánto es, sin proponerle ninguna cifra.")
    texto = " ".join(resto)
    if MONEDA_RE.search(texto):
        return "vago", None, None
    if VAGO_RE.search(texto) or re.search(r"\bdel? \d+ (a|y) \d+\b", texto):
        return "vago", None, None
    if CORRECCION & set(resto):
        return "varios", None, None
    calif = []
    for c in cs:
        if c[0] < fin or c[2] is None:
            continue
        prev = ft[c[0] - 1] if c[0] > 0 else ""
        nxt = ft[c[1]] if c[1] < len(ft) else ""
        pegado = c[0] == fin and (nxt == "" or nxt in ";!?\n.," or nxt in DET or nxt in PRECIO_SIGUE or nxt in CENT or nxt == "cada")
        if _canon(nxt) in _MEDIDAS_C and nxt not in PRECIO_SIGUE:
            continue
        if prev in PRECIO_CUES or nxt in PRECIO_SIGUE or nxt in CENT or pegado:
            calif.append(c)
    if not calif:
        return "error", None, "en su frase no hay un precio claro después del nombre. Si el dueño no lo dijo, pon precio null."
    extra = [c for c in cs if c[0] >= fin and c[2] is not None and c not in calif and c[0] >= 2 and ft[c[0] - 1] in ("y", "o", "e") and
             any(k[1] == c[0] - 1 for k in cs) and _canon(ft[c[1]] if c[1] < len(ft) else "") not in _MEDIDAS_C]
    if len(calif) + len(extra) > 1 or re.search(r"\d+ (por|los|las) (\d+|dos|tres)", texto) or re.search(r"\d\s*x\s*\d", texto):
        return "varios", None, None
    c = calif[0]
    for k in cs:  # «2 bolivianos 50», «2 con 50»: otra cifra después del precio, se lee de dos formas
        if k is not c and 0 <= k[0] - c[1] <= 3:
            entre = ft[c[1]:k[0]]
            if entre and all(t in GLUE or t == "y" for t in entre) and any(t in GLUE for t in entre):
                return "error", None, ("después del precio viene otra cifra («2 bolivianos 50», «2 con 50»): se puede leer de dos "
                                       "formas. Pregúntale al dueño cuánto es, sin proponerle ninguna cifra.")
    tramo = ft[fin:c[0]]
    intermedio = [t for k, t in enumerate(tramo) if not t[:1].isdigit() and _canon(t) not in _MEDIDAS_C and
                  not (k > 0 and tramo[k - 1][:1].isdigit())]  # «100 hojas», «12 rollos»: la cantidad y su sustantivo
    if any(t not in ENTRE_NOMBRE_Y_PRECIO for t in intermedio):
        return "error", None, ("antes del precio hay otra palabra («" + next(t for t in intermedio if t not in ENTRE_NOMBRE_Y_PRECIO) +
                               "»): el precio puede ser de otro producto. Cita solo la frase de este producto.")
    if c[1] < len(ft) and ft[c[1]] in CENT:  # «50 centavos» = 0,50; la palabra queda dentro del precio
        if not (c[2] is not None and float(c[2]).is_integer() and 1 <= c[2] <= 99):
            return "vago", None, None
        c = (c[0], c[1] + 1, c[2] / 100)
    if not _ventana_ok(ft, c):
        return "vago", None, None
    return "ok", c, None


UNIDADES_C = set().union(*_UNIDAD_C.values()) | _MEDIDAS_C | {_canon(x) for x in (
    "docena", "unidad", "pieza", "porcion", "plato", "vaso", "botella", "lata", "bandeja", "paquete", "caja", "bolsa", "par", "metro",
    "litro", "libra", "kilo", "maple", "atado", "rollo")}


def _ventana_ok(ft: list[str], c) -> bool:
    """Lo que sigue al precio es una unidad conocida («el kilo», «la bolsa», «cada uno») o nada. Cualquier otra cosa («las cinco», «el
    cuarto», «por mayor», «y es rico») deja el producto sin precio."""
    w = []
    for t in ft[c[1]:]:
        if t in ";!?\n.,":
            break
        w.append(t)
    while w and w[0] in PRECIO_SIGUE:
        w = w[1:]
    if not w:
        return True
    if w[0] == "cada":
        return len(w) <= 2
    if w[0] == "c" and w[1:2] == ["u"]:
        return True
    if w[0] in {"el", "la", "un", "una", "por", "x"} and len(w) > 1:
        if _canon(w[1]) not in UNIDADES_C:
            return False
        rest = w[2:]  # «la maple y 1 la unidad»: otra cifra que entra con «y», «o», «a» es otro precio
        return not any(r[:1].isdigit() and k > 0 and rest[k - 1] in ("y", "o", "e", "a") for k, r in enumerate(rest)) and \
            not any(_valor_palabras([r]) is not None and k > 0 and rest[k - 1] in ("y", "o", "e", "a") for k, r in enumerate(rest))
    return False


def _otros_precios(nt: list[str], D: Dic, frase: str) -> bool:
    """¿El dueño dio, en otro lugar del dictado, otro precio para este mismo producto? Sí, y no se aclaró ⇒ True (sin precio).
    Se aclara si la frase está en el último mensaje que menciona el producto, y ahí lo menciona una sola vez (la respuesta a la
    repregunta)."""
    vals, n_msg = [], {}
    fnorm = _bs(frase).strip(" .;!?")
    idx_frase = None
    nc = [_canon(t) for t in nt]
    n = len(nc)
    for k, m in enumerate(D.msgs):
        mt = _toks(m)
        cc = [_canon(t) for t in mt]
        for i in range(len(cc) - n + 1):
            if cc[i:i + n] != nc:
                continue
            fin = i + n
            while fin < len(mt) and mt[fin] not in ";!?\n.,":
                fin += 1
            est, c, _e = _precio_candidato(mt[i:fin], n)
            n_msg[k] = n_msg.get(k, 0) + 1
            if est == "ok":
                vals.append(c[2])
        if fnorm and fnorm in _bs(m):
            idx_frase = k
    return len(set(vals)) > 1


def _unidad_junto_al_precio(ft: list[str], c) -> str | None:
    """La palabra de unidad pegada al precio («a 12 el kilo», «Bs 12 la bolsa», «cada uno»), o None."""
    t = [x for x in ft[c[1]:c[1] + 4] if x not in PRECIO_SIGUE]
    if not t:
        return None
    if t[0] == "cada":
        return "cada"
    if t[0] in DET and len(t) > 1:
        return t[1]
    return t[0]


# --- Lista blanca ---------------------------------------------------------------------------------------------------
# Un dato (precio, horario, delivery) solo se acepta si la oración COMPLETA del dueño, de punto a punto, tiene una forma estricta
# y nada más. Cualquier palabra, cifra o signo de más ⇒ sin dato y se repregunta con una frase limpia. No hay lista de palabras
# prohibidas: lo que no está en la forma, no entra.
LEAD_OK = {"vendo", "vendemos", "tengo", "tenemos", "hay", "tambien", "ademas", "ofrezco", "ofrecemos", "y", "el", "la", "los", "las",
           "un", "una"}
DET_UNIDAD = {"el", "la", "los", "las", "un", "una", "por", "x", "al"}
DIAS_PAL = set(DIAS_MAP)
PUNTO = ";!?\n.,"


def _oraciones_p(norm: str) -> list[str]:
    """Oraciones del dictado normalizado: parte en . ; ! ? salto de línea y «:» (menos en una hora)."""
    return [re.sub(r"^[\s\-•*·–]+", "", x).strip() for x in re.split(r"[;!?\n]+|\.(?!\d)|:(?!\d)", norm) if x.strip()]


def _es_oracion_completa(frase, D: Dic) -> bool:
    f = re.sub(r"\s+", " ", _bs(str(frase))).strip(" .;!?")
    return bool(f) and f in {re.sub(r"\s+", " ", x) for x in _oraciones_p(D.norm)}


def _unidades_validas(R: dict) -> dict[str, str]:
    """palabra canónica -> unidad, solo las unidades que el catálogo sabe escribir."""
    return {_canon(w): k for k, v in UNIDAD_PALABRAS.items() if k in R["unidades"] for w in v if len(w) > 1}


def _solo_letras_y_cifras(frase) -> bool:
    """La frase solo trae letras, cifras, espacios, «.» y «,» (y «c/u»): ningún signo suelto («*», «~», «-», «/», «(», «$») cambia su forma."""
    f = re.sub(r"c/u", "c u", _bs(str(frase)))
    return re.fullmatch(r"[a-z0-9 .,:]*", f) is not None


def _forma_precio(ft: list[str], pos: int, fin: int, c, R: dict, frase: str = ""):
    """(ok, unidad dicha). Forma: [relleno] <producto> [a|cuesta|vale|por…] <UNA cifra> [Bs|bolivianos] [el|la|c/u… <unidad>]  y nada más."""
    if any(t in PUNTO for t in ft) or not all(t in LEAD_OK for t in ft[:pos]) or not _solo_letras_y_cifras(frase):
        return False, None
    pre, post = ft[fin:c[0]], ft[c[1]:]
    monedas = sum(1 for t in pre if t in PRECIO_SIGUE)
    if len(pre) > 2 or not all(t in PRECIO_CUES or t in PRECIO_SIGUE for t in pre):
        return False, None
    if post and post[0] in PRECIO_SIGUE:
        monedas += 1
        post = post[1:]
    if monedas > 1:
        return False, None
    if not post:
        return True, None
    uni = _unidades_validas(R)
    if post[0] == "cada" and len(post) == 2 and post[1] in ("uno", "una", "unidad"):
        return True, "unidad"
    if post == ["c", "u"]:
        return True, "unidad"
    if len(post) == 2 and post[0] in DET_UNIDAD and _canon(post[1]) in uni:
        return True, uni[_canon(post[1])]
    return False, None


def _otras_oraciones(nt: list[str], D: Dic, frase: str, x: float) -> bool:
    """¿Otra oración del dictado habla del mismo producto (o un alias evidente: trae todas las palabras de su nombre) con otra cifra?
    Sí, y no se aclaró ⇒ True (sin precio). Se aclara si la frase está en el último mensaje que lo menciona, y ahí una sola vez."""
    f = re.sub(r"\s+", " ", _bs(frase)).strip(" .;!?")
    nset = {_canon(t) for t in nt}
    hits = []
    for k, m in enumerate(D.msgs):
        for s_ in _oraciones_p(_bs(m)):
            s_ = re.sub(r"\s+", " ", s_)
            st = _toks(s_)
            if nset <= {_canon(t) for t in st}:
                hits.append((k, s_, s_ == f, st))
    mal = False
    for k, s_, es, st in hits:
        if es:
            continue
        if any(nset < ns and s_ == fr for ns, fr in getattr(D, "prods", [])):
            continue  # es la frase de otro producto con un nombre más largo («pan de molde» frente a «pan»)
        if cifras(st) or any(t[:1].isdigit() for t in st) or any(_canon(t) in UNIDADES_C for t in st if t not in nt):
            mal = True  # otra oración con el mismo producto y una cifra o una unidad (aunque la cifra sea la misma): no se sabe cuál vale
    return mal


PREV_CANT = {"combo", "pack", "paquete", "tipo", "modelo", "numero", "nro", "talla", "set", "kit", "display", "no"}
PREV_DE = {"pack", "caja", "bolsa", "paquete", "docena", "combo", "set", "kit", "display", "bandeja", "maple", "cajon"}


def _cantidad_en_nombre(toks: list[str], a: int, b: int, v) -> bool:
    """«Combo 2», «Cerveza pack 6», «Pack de seis», «Caja de 12»: una cantidad chica (entero de 1 a 99) justo después de una palabra de
    empaque o modelo es parte del nombre, no un precio. «Pan 5», «Tornillo 3» no."""
    if v is None or not float(v).is_integer() or not 1 <= v <= 99 or b - a != 1:
        return False
    prev = toks[a - 1] if a > 0 else ""
    prev2 = toks[a - 2] if a > 1 else ""
    return prev in PREV_CANT or (prev == "de" and prev2 in PREV_DE)


def _cifras_libres(texto: str, es_nombre: bool):
    """Ninguna cifra se imprime sin pasar por el lector: un texto libre (categoría, nombre de producto) no trae cifras ni números en
    palabras, salvo en un nombre: «50 kilos», «tres leches», un código pegado a letras («IP-30», «A4»). Devuelve el motivo o None."""
    toks = _toks(texto)
    cs = cifras(toks)
    if not cs and not any(t[:1].isdigit() for t in toks):
        return None
    if not es_nombre:
        return "una categoría no lleva cifras ni números en palabras (se leerían como un dato más del catálogo)"
    pegado = re.search(r"[A-Za-zÁÉÍÓÚÑáéíóúñ]-?\d|\d-?[A-Za-zÁÉÍÓÚÑáéíóúñ]", texto)
    for a, b, v in cs:
        sig = toks[b] if b < len(toks) else ""
        ant = toks[a - 1] if a > 0 else ""
        if sig in PRECIO_SIGUE or sig in ("cada", "c") or ant in PRECIO_CUES or MONEDA_RE.search(texto):
            return "el nombre trae una cifra que parece un precio"
        if (sig == "" or sig in CONECTORES - {"de", "del"}) and not (pegado and toks[a][:1].isdigit() and a > 0) and \
                not _cantidad_en_nombre(toks, a, b, v):
            return "el nombre termina en una cifra suelta (se leería como un precio)"
    return None


# --- Cobertura: toda oración del dictado encaja en una forma conocida, o el script se detiene ---------------------------------
COURT_TOK = {"hola", "buenas", "buenos", "dias", "tardes", "noches", "gracias", "muchas", "ok", "okey", "listo", "claro", "perfecto",
             "vale", "eso", "es", "todo", "nada", "por", "favor", "adios", "chao", "hasta", "luego"}
WA_OK = {"mi", "whatsapp", "wsp", "whatsap", "wasap", "numero", "celular", "cel", "telefono", "es", "el", "de", "para", "pedidos", "los",
         "al", "llamar", "escribir", "mensaje", "y", "mio", "numero", "n", "nro", "bolivia", "tel", "cell"}
NAME_PREFIX = {"mi", "el", "la", "nombre", "negocio", "tienda", "empresa", "local", "se", "llama", "llamo", "es", "soy", "somos", "del",
               "de", "mio", "mia", "emprendimiento"}
MUESTRA_OK = {"si", "no", "sin", "con", "muestra", "muestro", "muestres", "muestren", "mostrar", "mostrarlos", "quiero", "quisiera",
              "que", "los", "las", "el", "la", "mis", "mi", "precio", "precios", "catalogo", "en", "de", "pon", "pone", "ponga", "pongas",
              "poner", "incluye", "incluyas", "incluir", "por", "favor", "claro", "me", "pregunten", "pregunten", "consulten", "escriban",
              "pidan", "whatsapp", "privado", "lo", "prefiero", "deseo", "y", "tambien", "ahora", "mejor", "pongan", "pongo", "se", "vean"}
MUESTRA_POS = {"si", "con", "muestra", "muestro", "muestres", "muestren", "mostrar", "mostrarlos", "incluye", "incluyas", "incluir",
               "pon", "pone", "ponga", "pongas", "poner", "pongan", "pongo", "vean"}
INTRO_OK = {"mis", "mi", "productos", "producto", "son", "los", "las", "estos", "estas", "siguientes", "lista", "lo", "que", "cobro", "cobramos",
            "por", "cada", "uno", "una", "y", "vendo", "vendemos", "tengo", "tenemos", "hay", "te", "paso", "dejo", "aqui", "van", "esto", "es"}
HEAD_OK = {"en", "de", "la", "el", "los", "las", "categoria", "seccion", "linea", "productos", "mis", "vendo", "tengo", "y", "e",
           "tenemos", "vendemos"}


def _tj(x) -> str:
    return " ".join(_toks(str(x)))


def _pares_oraciones(D: Dic) -> list[tuple[str, str]]:
    """(oración normalizada, oración tal como la escribió el dueño), de todo el dictado."""
    out = []
    for m in D.msgs:
        fijo = re.sub(r"\bbs\s*\.", lambda mm: "Bs" if re.match(r"\s*(?:\d|(?:" + _PAL_NUM + r")\b)", _norm(m[mm.end():mm.end() + 20]))
                      else mm.group(0), m, flags=re.IGNORECASE)
        for x in re.split(r"[;!?\n]+|\.(?!\d)|:(?!\d)", fijo):
            lit = re.sub(r"^[\s\-•*·–]+", "", x).strip()
            n = re.sub(r"\s+", " ", _bs(lit)).strip()
            if n:
                out.append((n, lit))
    return out


def _literal_de(dictado: list[str], frase: str) -> str:
    """La oración tal como la escribió el dueño (mayúsculas y tildes), para leérsela de vuelta."""
    D = Dic(dictado)
    for n, lit in _pares_oraciones(D):
        if _tj(n) == _tj(frase):
            return lit
    return frase


def _contiene(w: list[str], sub: list[str]) -> int:
    cw, cs = [_canon(t) for t in w], [_canon(t) for t in sub]
    n = len(cs)
    for i in range(len(cw) - n + 1):
        if n and cw[i:i + n] == cs:
            return i
    return -1


def _cobertura(D: Dic, productos: list[dict], negocio, wa, mp, fr_ped: dict, R: dict, errores: list[str]) -> None:
    """Nada se «ignora»: cada oración del dictado es (1) la frase de un producto, del horario o del delivery, (2) el precio de un
    producto con la forma estricta, (3) una lista de productos, (4) el encabezado de una categoría, (5) el WhatsApp, (6) el nombre,
    (7) si se muestran los precios, o (8) un saludo. Una oración que no es ninguna de esas (una corrección, «ya no vendo», «se me
    acabó», una excepción, una zona, una condición) detiene el armado y se repregunta: no se imprime nada de esa idea."""
    F = {_tj(f) for _, f in getattr(D, "prods", [])}
    F |= {_tj(f) for f in (fr_ped.get("horario") or [])}
    if fr_ped.get("delivery"):
        F.add(_tj(fr_ped["delivery"]))
    nombres = [_nombre_toks(p["nombre"]) for p in productos]
    todos = {_canon(t) for nt in nombres for t in nt}
    cats = []
    for p in productos:
        if p.get("categoria") and _nombre_toks(p["categoria"]) not in cats:
            cats.append(_nombre_toks(p["categoria"]))
    cat_t = {_canon(t) for c in cats for t in c}
    nneg = _nombre_toks(negocio) if negocio else []
    sin, pol = [], []
    for n, lit in _pares_oraciones(D):
        st = _toks(n)
        w = [t for t in st if t not in PUNTO]
        cw = [_canon(t) for t in w]
        if _tj(n) in F:
            continue
        if w and set(w) <= COURT_TOK:
            continue
        dig = re.sub(r"\D", "", n)
        if wa and dig in (wa, "591" + wa) and re.fullmatch(r"[a-z0-9 .,:+\-]*", n) and set(re.findall(r"[a-z]+", n)) <= WA_OK:
            continue
        if nneg:
            i = _contiene(w, nneg)
            if i >= 0 and set(w[:i]) <= NAME_PREFIX and i + len(nneg) == len(w):
                continue
        if "precio" in w or "precios" in w:
            ww = [t for k, t in enumerate(w) if not (t == "mejor" and w[k + 1:k + 2] == ["no"])]
            if not re.search(r"\d", n) and set(ww) <= MUESTRA_OK:
                neg = "no" in ww or "sin" in ww
                posi = bool(set(ww) & MUESTRA_POS)
                if not ((neg and ("si" in ww or "con" in ww)) or ("con" in ww and "sin" in ww)):
                    pol.append(not neg if (posi or neg) else None)
                    if pol[-1] is not None:
                        continue
                    pol.pop()
        if w and set(w) <= INTRO_OK and not re.search(r"\d", n):
            continue  # «Mis productos son», «Vendo»: una introducción sin ningún dato
        if cats and any(_contiene(w, c) >= 0 for c in cats) and not re.search(r"\d", n):
            resto = {_canon(t) for t in w} - cat_t
            if resto <= {_canon(t) for t in HEAD_OK}:
                continue
        if w and set(cw) <= todos | {_canon(t) for t in LEAD_OK} and any(_contiene(w, nt) >= 0 for nt in nombres):
            continue
        ok = False
        for nt in nombres:
            pos = _buscar(nt, st)
            if pos < 0:
                continue
            fin = pos + len(nt)
            est, c, _e = _precio_candidato(st, fin)
            if est == "ok" and _forma_precio(st, pos, fin, c, R, n)[0]:
                ok = True
                break
        if ok:
            continue
        sin.append(lit)
    if pol and mp in (True, False) and pol[-1] != mp:
        errores.append("el dueño dijo " + ("que no muestres los precios" if not pol[-1] else "que muestres los precios") +
                       f" y muestra_precios es {str(mp).lower()}: pon lo que dijo el dueño en su última oración sobre eso.")
    if sin:
        ej = "; ".join("«" + x[:70] + "»" for x in sin[:3])
        errores.append(f"hay {len(sin)} oración(es) del dictado que el catálogo no sabe leer ({ej}). No se ignora ninguna: no encaja en "
                       "precio de un producto («Arroz a 12 el kilo.»), lista de productos, categoría, horario («Atiendo de lunes a "
                       "viernes de 8 a 18.»), delivery («Hago delivery por 10 bolivianos.»), WhatsApp, nombre ni «con precios / sin "
                       "precios». Una corrección, una excepción, una zona, «ya no vendo…» o «se me acabó» entran aquí. Pídele al dueño "
                       "que lo diga de nuevo en una oración corta y simple, y REEMPLAZA ese mensaje del dictado por su respuesta "
                       "(no lo borres sin haberle preguntado: lo que dijo puede cambiar lo que se imprime). Si el mensaje no aporta "
                       "datos del catálogo, no va en el dictado.")



def _producto(i: int, p: dict, mp, R: dict, D: Dic, errores: list[str]):
    """Un producto. Devuelve (nombre, categoría, precio, unidad, vago, frase) o None."""
    con_precio = mp is True and p.get("precio") is not None
    ft = _frase(p.get("frase"), f"producto {i}", D, errores, final=con_precio)
    if ft is None:
        return None
    ftl = [t for t in ft if t not in ";!?\n.,"]
    nom = _texto_valido(p.get("nombre"), f"producto {i}", R["max_palabras_nombre"], R, D, errores, ft, "su frase")
    if not nom:
        return None
    nt = _nombre_toks(nom)
    pos = _buscar(nt, ft)
    if pos < 0 or not all(t in RELLENO_INICIO for t in ft[:pos]):
        errores.append(f"producto {i} «{nom}»: el nombre no es lo que vende el dueño en esa frase (palabra suelta, o la frase habla de "
                       "otra cosa). Pon el nombre completo, como lo dijo, y la frase desde el producto.")
        return None
    fin = pos + len(nt)
    if len(nt) <= 2 and all(t in (NEGACION | CORRECCION | AUSENTE_PROD | VAGO | NO_NOMBRE) for t in nt):
        errores.append(f"producto {i} «{nom}»: eso no es el nombre de un producto (es una palabra de negación o de corrección).")
        return None
    if AUSENTE_PROD & set(ftl):
        errores.append(f"producto {i} «{nom}»: su frase niega, corrige o atribuye la venta a otro («ya no vendo», «mi vecino vende»…). "
                       "Si el dueño no vende eso, no va en el catálogo.")
        return None
    motivo = _cifras_libres(nom, True)
    if motivo:
        errores.append(f"producto {i} «{nom}»: {motivo}. Pon el nombre como lo dijo el dueño, con su medida («50 kilos») o sin cifra; "
                       "el precio solo va en su campo.")
        return None
    cat = None
    if not _vacio(p.get("categoria")):
        cat = _texto_valido(p["categoria"], f"categoría del producto {i}", R["max_palabras_categoria"], R, D, errores)
        if cat and _cifras_libres(cat, False):
            errores.append(f"categoría del producto {i} «{cat}»: una categoría no lleva cifras ni números en palabras. Pregúntale al dueño cómo la llama.")
            return None
    unidad = p.get("unidad")
    if unidad is not None and unidad not in R["unidades"]:
        errores.append(f"producto {i}: unidad «{unidad}» no válida; usa una de {', '.join(R['unidades'])} o null.")
        unidad = None
    precio, vago = None, False
    # el nombre no esconde un precio ni una promoción en palabras
    num_pal = [(a, b, v) for a, b, v in cifras(nt) if not nt[a][:1].isdigit()]
    cifra_suelta = [t for k, t in enumerate(nt) if t[:1].isdigit() and not (
        k + 1 < len(nt) and _canon(nt[k + 1]) in _MEDIDAS_C) and not _cantidad_en_nombre(nt, k, k + 1, _valor_digitos(t))]
    if not con_precio and (cifra_suelta or any(v is None or v >= 10 for a_, _, v in num_pal if not _cantidad_en_nombre(nt, a_, a_ + 1, v)) or
                           any(nt[a - 1] in PRECIO_CUES for a, _, _ in num_pal if a > 0)):
        errores.append(f"producto {i} «{nom}»: el nombre trae una cifra suelta o un monto en palabras que parece un precio. El "
                       "precio no va en el nombre.")
        return None
    if con_precio and not _es_oracion_completa(p.get("frase"), D):
        errores.append(f"producto {i} «{nom}»: la frase tiene que ser la oración completa del dueño, de punto a punto (ni más corta ni "
                       "más larga). Cópiala entera; si el dueño dijo varias cosas en una oración, pregúntale ese precio en una frase sola.")
        return None
    if con_precio:
        x = _num_json(p["precio"])
        if x is None:
            errores.append(f"producto {i}: el precio va como número (sin «Bs», sin texto). Si el dueño no dio un precio claro, pon null.")
        elif not (R["precio_min_bs"] <= x <= R["precio_max_bs"]) or abs(x * 100 - round(x * 100)) > 1e-6:
            errores.append(f"producto {i}: el precio {p['precio']} no es válido (de {R['precio_min_bs']} a "
                           f"{R['precio_max_bs']} Bs y hasta {R['decimales_max']} decimales).")
        elif texto_monto(p.get("texto"), D, x)[0] == "mal":
            errores.append(f"producto {i} «{nom}»: falta `texto` (el monto tal como lo dijo el dueño, por ejemplo «18.000» o «12,50») o no "
                           f"coincide con el precio {p['precio']} (el punto separa miles y la coma los decimales: «18.000» es 18000).")
        else:
            est, c, err = _precio_candidato(ft, fin)
            if texto_monto(p.get("texto"), D, x)[0] == "amb":
                est = "vago"  # el monto dicho es ambiguo («12.50», «12,500»): sin precio y se repregunta
            if "$" in str(p.get("frase")):
                est = "vago"
            dicha = None
            if est == "ok":
                forma, dicha = _forma_precio(ft, pos, fin, c, R, str(p.get("frase")))
                if not forma:
                    est = "vago"  # fuera de la forma estricta: sin precio y se repregunta
            if est == "ok" and (_otros_precios(nt, D, str(p.get("frase"))) or _otras_oraciones(nt, D, str(p.get("frase")), c[2])):
                est = "varios"  # el mismo producto con otro precio en el dictado: sin precio y se repregunta
            if est == "error":
                errores.append(f"producto {i} «{nom}»: {err}")
            elif est in ("vago", "varios"):
                vago = est  # aproximado, otra moneda, dos precios, una corrección, una promoción: sin precio y se repregunta
            elif abs(c[2] - x) > 1e-9:
                errores.append(f"producto {i} «{nom}»: el precio {p['precio']} no es el que dijo el dueño para este producto en su "
                               f"frase (dijo {c[2]:g}).")
            else:
                precio = x
                if unidad is not None and dicha != unidad:
                    errores.append(f"producto {i} «{nom}»: el dueño dijo la unidad «{dicha or 'ninguna'}» junto al precio y pusiste "
                                   f"«{unidad}». La unidad es exactamente la que dijo (o null: el script la pone sola).")
                unidad = dicha  # la unidad que dijo el dueño la escribe el script; la IA no puede callarla ni cambiarla
    elif p.get("precio") is not None and mp is True:
        pass
    if precio is None:
        unidad = None
    return nom, cat, precio, unidad, vago, " ".join(ftl)


def _hora_tok(t: str):
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?", t)
    if not m or int(m.group(1)) > 24 or (m.group(2) and int(m.group(2)) > 59):
        return None
    return int(m.group(1)), int(m.group(2) or 0)


def _horario(j: int, h, D: Dic, R: dict, errores: list[str]):
    """Lista blanca: «atiendo|abro de <día> a <día> de H a H» o «atiendo todos los días de H a H», con H en cifras (24 horas, o H:MM).
    Todo lo demás («y media», dos tramos, excepciones, «de la mañana»…) se detiene y se repregunta."""
    if not isinstance(h, dict) or set(h) != CLAVES_HORARIO:
        errores.append(f"horario {j}: lleva exactamente {', '.join(sorted(CLAVES_HORARIO))}.")
        return None
    orden = list(R["dias"])
    if h["desde"] not in orden or h["hasta"] not in orden or orden.index(h["desde"]) > orden.index(h["hasta"]):
        errores.append(f"horario {j}: días no válidos (de {', '.join(orden)}; «desde» antes o igual que «hasta»).")
        return None
    ma, mc = (re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)", str(h[k])) for k in ("abre", "cierra"))
    if not ma or not mc or h["abre"] >= h["cierra"]:
        errores.append(f"horario {j}: las horas van como HH:MM de 24 horas y «abre» antes que «cierra».")
        return None
    ft = _frase(h["frase"], f"horario {j}", D, errores)
    if ft is None:
        return None
    if not _es_oracion_completa(h["frase"], D):
        errores.append(f"horario {j}: la frase tiene que ser la oración completa del dueño, de punto a punto.")
        return None
    ok = None
    if not any(t in PUNTO for t in ft) and _solo_letras_y_cifras(h["frase"]):
        r = [t for t in ft]
        if r and r[0] in ("atiendo", "atendemos", "abro", "abrimos"):
            r = r[1:]
            d1 = d2 = None
            if r[:3] == ["todos", "los", "dias"]:
                d1, d2, r = "lunes", "domingo", r[3:]
            elif len(r) >= 4 and r[0] == "de" and r[1] in DIAS_MAP and r[2] == "a" and r[3] in DIAS_MAP:
                d1, d2, r = DIAS_MAP[r[1]], DIAS_MAP[r[3]], r[4:]
            elif len(r) >= 3 and r[0] in ("el", "los") and r[1] in DIAS_MAP:
                d1 = d2 = DIAS_MAP[r[1]]
                r = r[2:]
            if d1 and r and r[0] == "de":
                r = r[1:]
                if r[:1] == ["las"]:
                    r = r[1:]
                if len(r) >= 2 and r[1] == "a":
                    h1, r = _hora_tok(r[0]), r[2:]
                    if r[:1] == ["las"]:
                        r = r[1:]
                    if len(r) == 1 or (len(r) == 2 and r[1] in ("hrs", "horas", "hs")):
                        h2 = _hora_tok(r[0])
                        if h1 and h2:
                            ok = (d1, d2, h1, h2)
    if ok is None:
        errores.append(f"horario {j}: solo se lee una oración como «Atiendo de lunes a viernes de 8 a 18» (días, y horas en cifras de "
                       "24 horas, un solo tramo, sin «y media», «de la mañana», excepciones ni condiciones). Pregúntaselo al dueño "
                       "así, en una frase corta, y cita esa respuesta; si no, déjalo sin horario (null).")
        return None
    d1, d2, h1, h2 = ok
    if h2 <= h1:
        errores.append(f"horario {j}: la hora de cierre no es mayor que la de apertura en 24 horas («de 8 a 6» no se sabe leer). "
                       "Pídele las horas en formato de 24 horas (por ejemplo, de 8 a 18) y cita esa respuesta.")
        return None
    if (h["desde"], h["hasta"]) != (d1, d2) or (int(ma.group(1)), int(ma.group(2))) != h1 or (int(mc.group(1)), int(mc.group(2))) != h2:
        errores.append(f"horario {j}: los días o las horas ({h['abre']} a {h['cierra']}) no son los que dijo el dueño en su frase "
                       f"({d1} a {d2}, {h1[0]}:{h1[1]:02d} a {h2[0]}:{h2[1]:02d}).")
        return None
    return {k: h[k] for k in ("desde", "hasta", "abre", "cierra")}, " ".join(ft)


def _delivery(dl, D: Dic, R: dict, errores: list[str]):
    """Lista blanca: «hago|hacemos delivery», «no hago|hacemos delivery» o «hago delivery por <una cifra> [Bs|bolivianos]». Zona no."""
    if not isinstance(dl, dict) or set(dl) - CLAVES_DELIVERY or not isinstance(dl.get("hace"), bool):
        errores.append("pedidos.delivery: {hace: true o false, zona, costo_bs, texto, frase}, o null si el dueño no dijo nada.")
        return None
    ft = _frase(dl.get("frase"), "delivery", D, errores)
    if ft is None:
        return None
    if not _es_oracion_completa(dl.get("frase"), D):
        errores.append("delivery: la frase tiene que ser la oración completa del dueño, de punto a punto.")
        return None
    neg = ft[:1] == ["no"]
    r = ft[1:] if neg else ft
    forma = None
    if not any(t in PUNTO for t in ft) and _solo_letras_y_cifras(dl.get("frase")) and len(r) >= 2 and r[0] in ("hago", "hacemos") and r[1] in ("delivery", "envio", "envios", "domicilio"):
        rest = r[2:]
        if not rest:
            forma = ("si", None)
        elif not neg and rest[0] == "por":
            m = [t for t in rest[1:] if t not in ("bs", "bolivianos", "boliviano", "bob")]
            cs = cifras(m)
            if len(rest[1:]) - len(m) <= 1 and (len(rest[1:]) == len(m) or rest[-1] in ("bs", "bolivianos", "boliviano", "bob")) and \
                    len(cs) == 1 and cs[0][0] == 0 and cs[0][1] == len(m):
                forma = ("costo", cs[0][2])
    if forma is None:
        errores.append("delivery: solo se lee «Hago delivery», «No hago delivery» o «Hago delivery por 10 bolivianos» (una sola cifra, "
                       "sin «gratis», «depende», «según», rangos ni condiciones). Pregúntaselo al dueño así, en una frase corta, y "
                       "cita esa respuesta; si no se aclara, pon delivery null.")
        return None
    if dl["hace"] == neg:
        errores.append("delivery: «hace» no coincide con lo que dice su frase (con «no hago…» es false; con «hago…» es true).")
        return None
    if not _vacio(dl.get("zona")):
        errores.append("delivery: el catálogo no pone zona de delivery (el dueño no la dijo en una frase simple). Pon zona null.")
        return None
    if not dl["hace"]:
        if dl.get("costo_bs") is not None or dl.get("texto") is not None:
            errores.append("pedidos.delivery: sin delivery no hay costo.")
            return None
        return {"hace": False, "zona": None, "costo": None}, " ".join(ft)
    costo = None
    if forma[0] == "costo":
        x = _num_json(dl.get("costo_bs"))
        st, vt = texto_monto(dl.get("texto"), D, x)
        if forma[1] is None or st == "amb":
            errores.append("pedidos.delivery.costo_bs: el costo que dijo el dueño es ambiguo («12.50», «12,500»). Pregúntale el costo "
                           "con otra forma («doce bolivianos con cincuenta») o pon la frase «Hago delivery» sin costo.")
            return None
        if x is None or not (0 < x <= R["precio_max_bs"]) or abs(x * 100 - round(x * 100)) > 1e-6 or st != "ok" or \
                abs(vt - x) > 1e-9 or abs(forma[1] - x) > 1e-9:
            errores.append("pedidos.delivery.costo_bs: tiene que ser el costo de su frase, en cifras sin separadores (18000, 12.5), con "
                           "`texto` igual a lo que dijo el dueño («18.000», «12,50»). El punto separa miles y la coma decimales.")
            return None
        costo = x
    elif dl.get("costo_bs") is not None or dl.get("texto") is not None:
        errores.append("pedidos.delivery.costo_bs: su frase no dice ningún costo; pon costo_bs y texto null.")
        return None
    return {"hace": True, "zona": None, "costo": costo}, " ".join(ft)


def _categorias_ligadas(productos: list[dict], D: Dic, errores: list[str]) -> None:
    """Si el dueño dictó por encabezados («En construcción: cemento…»), la categoría de cada producto es el último encabezado que dijo
    antes de ese producto. Si no, hay que revisar con él (no se pone otra)."""
    cats = {p["categoria"] for p in productos if p.get("categoria")}
    enc = []
    for c in cats:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(_bs(c)) + r"\s*:", D.norm):
            enc.append((m.start(), c))
    if not enc:
        return
    for p in productos:
        if not p.get("categoria"):
            continue
        f = p["frase"]
        k = D.norm.find(f)
        if k < 0:
            m = re.search(r"\s+".join(re.escape(w) for w in f.split()), D.norm)
            k = m.start() if m else -1
        if k < 0:
            continue
        antes = [x for x in enc if x[0] < k]
        if antes and max(antes)[1] != p["categoria"]:
            errores.append(f"producto «{p['nombre']}»: el dueño lo dijo bajo «{max(antes)[1]}», no bajo «{p['categoria']}». Revisa la "
                           "categoría con él; no pongas otra.")


def _oraciones(norm: str) -> list[str]:
    return [x.strip() for x in re.split(r"[;!?\n]+|\.(?!\d)", norm) if x.strip()]


def _una_oracion(D: Dic, frases, kw: set, otro: set, que: str, errores: list[str]) -> None:
    """El dueño dice lo del horario (o del delivery) en una oración, la de la frase. Otra oración sobre lo mismo, o una que la
    corrige o la condiciona justo después («Solo…», «Bueno, no…», «Los domingos no.»), no se sabe leer: se detiene y se repregunta."""
    sents = _oraciones(D.norm)
    fr = [_bs(f).strip(" .;!?,") for f in frases if isinstance(f, str) and f.strip()]
    idx = {i for i, x in enumerate(sents) if any(f and f in x for f in fr)}
    for i, x in enumerate(sents):
        if i not in idx and set(_toks(x)) & kw:
            errores.append(f"{que}: el dueño habla de eso en más de una oración («{x[:60]}»). No se puede leer sin ambigüedad: "
                           "pregúntale todo junto, en una sola frase, y cita esa respuesta.")
            return
    for i in idx:
        if i + 1 < len(sents) and i + 1 not in idx:
            t = _toks(sents[i + 1])
            if t and not (set(t) & otro) and (t[0] in EXC_SIG or set(t[:6]) & set(DIAS_MAP)):
                errores.append(f"{que}: la oración siguiente («{sents[i + 1][:60]}») lo corrige o lo condiciona. Pregúntale al dueño "
                               "cómo es en realidad, todo en una sola frase.")
                return


def huella(d: dict) -> str:
    """Huella corta de la lista que se le lee al dueño: lo que se arma es exactamente lo que se leyó. Cualquier cambio posterior de un
    nombre, categoría, precio, unidad, horario, delivery o WhatsApp la rompe."""
    base = {"negocio": d.get("nombre_leido") or d.get("negocio"), "cliente": d["ya_es_cliente"], "muestra": d["muestra"],
            "grupos": [[g["categoria"], [[p["nombre"], p["precio"], p["unidad"], p.get("frase")] for p in g["items"]]] for g in d["grupos"]],
            "pedidos": d["pedidos"], "consulta": d["consulta"], "frases_pedidos": d.get("frases_pedidos"),
            "dictado": d.get("dictado")}
    return hashlib.sha256(json.dumps(base, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:8]


def revisar(e) -> dict:
    """Valida el JSON. Devuelve {errores, faltan, avisos, datos}: sin errores ni faltantes, `datos` trae el catálogo listo.
    No arma nada si el dueño no confirmó la lista (eso lo exige armar_datos)."""
    R = leer_reglas()
    errores: list[str] = []
    faltan: list[str] = []
    avisos: list[str] = []
    if not isinstance(e, dict):
        return {"errores": ["El JSON del catálogo es un objeto."], "faltan": [], "avisos": [], "datos": None}
    for k in sorted(set(e) - CLAVES_E):
        if k in LEGADO:
            errores.append(f"«{k}» no va en el JSON: el script escribe todo el texto del catálogo (references/entrega.md).")
        else:
            errores.append(f"campo «{k}» desconocido. Los campos son: {', '.join(sorted(CLAVES_E))}.")
    canal = e.get("canal")
    if canal not in CANALES:
        errores.append(f"canal «{canal}» no válido; usa uno de {CANALES}.")
    yc = e.get("ya_es_cliente")
    if not isinstance(yc, bool):
        errores.append("ya_es_cliente es obligatorio: true si el dueño dijo que ya usa tuGerente, false si no (un booleano de verdad).")
        yc = False
    dic = e.get("dictado")
    if not (isinstance(dic, list) and dic and all(isinstance(x, str) and x.strip() for x in dic)):
        errores.append("dictado: la lista de mensajes del dueño, tal cual los escribió (todos los que traen datos del catálogo). "
                       "Sin eso no se puede comprobar que ningún producto ni precio sea inventado.")
        dic = []
    if len("\n".join(dic)) > R["max_dictado_caracteres"]:
        errores.append("dictado: demasiado largo.")
    D = Dic(dic)

    # nombre
    nombre = None
    nc = e.get("nombre_confirmado")
    leido = None
    if not isinstance(nc, bool):
        errores.append("nombre_confirmado es obligatorio: true solo si le leíste el nombre al dueño y dijo que sí; si no, false "
                       "(un booleano de verdad). Sin confirmar, el catálogo sale sin el nombre del negocio, solo «Catálogo».")
        nc = False
    if _vacio(e.get("negocio")):
        faltan.append("el nombre de tu negocio")
    else:
        nombre = _nombre_negocio(e["negocio"], R, errores)
        leido = nombre
        if nombre and not nc:
            nombre = None  # sin el «sí» del dueño al nombre, no va en la portada ni en el pie

    # precios: ¿se muestran?
    mp = e.get("muestra_precios")
    if mp not in (True, False, None):
        errores.append("muestra_precios es true, false o null (si no se sabe).")
        mp = None
    if mp is None:
        faltan.append("si muestras los precios en tu catálogo o no")

    # productos
    prods_in = e.get("productos")
    productos: list[dict] = []
    if not isinstance(prods_in, list) or not prods_in:
        faltan.append("los productos que van en el catálogo")
        prods_in = []
    if len(prods_in) > R["max_productos"]:
        errores.append(f"Son {len(prods_in)} productos y el catálogo lleva hasta {R['max_productos']}: pídele al dueño que elija "
                       "cuáles van ahora (por ejemplo, una categoría y después otra). No elijas tú.")
        prods_in = prods_in[:R["max_productos"]]
    D.prods = []
    for p_ in prods_in:
        if isinstance(p_, dict) and isinstance(p_.get("nombre"), str) and isinstance(p_.get("frase"), str):
            D.prods.append((frozenset(_canon(t) for t in _nombre_toks(p_["nombre"])), re.sub(r"\s+", " ", _bs(p_["frase"])).strip(" .;!?")))
    vistos: set[tuple] = set()
    frases_prod: dict[str, str] = {}
    for i, p in enumerate(prods_in, 1):
        if not isinstance(p, dict):
            errores.append(f"producto {i}: tiene que ser un objeto con nombre, categoria, precio, unidad y frase.")
            continue
        for k in sorted(set(p) - CLAVES_P):
            errores.append(f"producto {i}: campo «{k}» no permitido (solo {', '.join(sorted(CLAVES_P))}).")
        r_ = _producto(i, p, mp, R, D, errores)
        if r_ is None:
            continue
        nom, cat, precio, unidad, vago, frase = r_
        clave = _norm(nom)
        if clave in vistos:
            errores.append(f"producto {i} «{nom}» está repetido: aclara con el dueño si son dos productos distintos.")
        vistos.add(clave)
        if vago:
            avisos.append("vago:" + nom)
        productos.append({"nombre": nom, "categoria": cat, "precio": precio, "unidad": unidad, "vago": vago, "frase": frase})
    avisos = [a for a in avisos if not a.startswith("vago:")]
    _categorias_ligadas(productos, D, errores)
    cats = []
    for p in productos:
        if p["categoria"] and p["categoria"].lower() not in [c.lower() for c in cats]:
            cats.append(p["categoria"])
    if len(cats) > R["max_categorias"]:
        errores.append(f"Son {len(cats)} categorías y el catálogo lleva hasta {R['max_categorias']}.")

    muestra = mp is True
    if muestra and productos and not any(p["precio"] is not None for p in productos):
        muestra = False
        avisos.append("ningun_precio")
        if any(p["vago"] for p in productos):
            avisos.append("precios_no_claros")  # el dueño sí dictó precios, pero ninguno quedó claro: no se le dice que no dictó
    consulta = [p["nombre"] for p in productos if muestra and p["precio"] is None]
    consulta_varios = [p["nombre"] for p in productos if muestra and p["precio"] is None and p.get("vago") == "varios"]
    if not muestra:
        for p in productos:
            p["precio"] = None  # sin mostrar precios, ninguno sale: aunque el JSON lo traiga
            p["unidad"] = None

    # pedidos
    ped_in = e.get("pedidos")
    pedidos = {"whatsapp": None, "horario": None, "delivery": None}
    if not isinstance(ped_in, dict):
        ped_in = {}
    for k in sorted(set(ped_in) - CLAVES_PEDIDOS):
        errores.append(f"pedidos: campo «{k}» no permitido (solo {', '.join(sorted(CLAVES_PEDIDOS))}).")
    wa = ped_in.get("whatsapp")
    if _vacio(wa):
        faltan.append("el WhatsApp donde te hacen los pedidos")
    else:
        d = re.sub(r"\D", "", str(wa))
        d = d[3:] if d.startswith("591") and len(d) == 11 else d
        if not re.fullmatch(r"[67]\d{7}", d):
            errores.append("pedidos.whatsapp: tiene que ser un celular de Bolivia de 8 dígitos (empieza con 6 o 7).")
        elif not re.search(r"(?<!\d)" + r"[ \-.]?".join(d) + r"(?!\d)", D.txt):
            errores.append("pedidos.whatsapp: ese número no está, tal cual, en lo que dictó el dueño.")
        else:
            pedidos["whatsapp"] = d
    hor = ped_in.get("horario")
    frases_ped = {"horario": [], "delivery": None}
    if hor is not None:
        tramos = []
        if not isinstance(hor, list) or len(hor) > R["max_horarios"] or not hor:
            errores.append(f"pedidos.horario: una lista de 1 a {R['max_horarios']} tramos {{desde, hasta, abre, cierra, frase}}, o null.")
        else:
            for j, h in enumerate(hor, 1):
                r_ = _horario(j, h, D, R, errores)
                if r_:
                    tramos.append(r_[0])
                    frases_ped["horario"].append(r_[1])
            orden_d = list(R["dias"])
            for a_ in range(len(tramos)):
                for b_ in range(a_ + 1, len(tramos)):
                    t1, t2 = tramos[a_], tramos[b_]
                    if orden_d.index(t1["desde"]) <= orden_d.index(t2["hasta"]) and orden_d.index(t2["desde"]) <= orden_d.index(t1["hasta"]):
                        errores.append("horario: dos oraciones de horario se pisan (los mismos días, o días que se cruzan: «de lunes a sábado» y «el "
                                       "sábado»). No se sabe cuál vale. Pregúntale al dueño el horario de cada día SIN cruzarlos: «Atiendo de lunes a "
                                       "viernes de 8 a 18.» y «Atiendo el sábado de 8 a 12.», y reemplaza en el `dictado` lo que dijo antes por esa respuesta.")
            if len(tramos) == len(hor):
                pedidos["horario"] = tramos
    dl = ped_in.get("delivery")
    if dl is not None:
        r_ = _delivery(dl, D, R, errores)
        if r_:
            pedidos["delivery"], frases_ped["delivery"] = r_
    # Una sola oración sobre el horario y una sola sobre el delivery: si el dueño dice algo más en otra oración (una excepción, un
    # «solo», «Los jueves cierro a mediodía», «Los domingos no»), no se sabe leer sin ambigüedad.
    if hor is not None and isinstance(hor, list):
        _una_oracion(D, [h.get("frase") for h in hor if isinstance(h, dict)], KW_HORARIO, KW_DELIVERY | {"whatsapp"}, "el horario", errores)
    if isinstance(dl, dict):
        _una_oracion(D, [dl.get("frase")], KW_DELIVERY, KW_HORARIO | {"whatsapp"}, "el delivery", errores)

    _cobertura(D, productos, leido, pedidos["whatsapp"], mp, frases_ped, R, errores)

    datos = None
    if not errores and not faltan:
        grupos: list[dict] = []
        if cats:
            for c in cats:
                grupos.append({"categoria": c, "items": [p for p in productos if p["categoria"] == c]})
            resto = [p for p in productos if not p["categoria"]]
            if resto:
                grupos.append({"categoria": leer_plantillas()["otros"], "items": resto})
        else:
            grupos.append({"categoria": None, "items": productos})
        datos = {"canal": canal, "ya_es_cliente": yc, "negocio": nombre, "nombre_leido": leido, "muestra": muestra, "decidio_sin_precios": mp is False,
                 "grupos": grupos, "pedidos": pedidos, "consulta": consulta, "consulta_varios": consulta_varios, "avisos": avisos,
                 "n": len(productos), "dictado": list(dic),
                 "frases_pedidos": frases_ped}
        datos["huella"] = huella(datos)
    return {"errores": errores, "faltan": faltan, "avisos": avisos, "datos": datos}


def _vacio(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def _fallar(r: dict, e: dict) -> None:
    partes = []
    if r["faltan"]:
        partes.append("Falta pedirle al dueño: " + "; ".join(r["faltan"]) + ".")
    if r["errores"]:
        partes.append("No pasa la compuerta (references/entrega.md):\n- " + "\n- ".join(r["errores"]))
    raise SystemExit("No armo el catálogo.\n" + "\n".join(partes))


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA a los datos del catálogo. Se detiene si falta algo, si algo no pasa la compuerta o si el dueño no
    confirmó la lista."""
    r = revisar(e)
    if r["errores"] or r["faltan"]:
        _fallar(r, e)
    if e.get("confirmado") is not True:
        raise SystemExit("No armo el catálogo: el dueño no confirmó la lista. Léesela con --listar y pon confirmado en true "
                         "solo cuando te diga que está bien.")
    if e.get("nombre_confirmado") is not True:
        raise SystemExit("No armo el catálogo: el dueño no confirmó el nombre del negocio. Léeselo (--listar lo muestra) y pon "
                         "nombre_confirmado en true solo cuando te diga que sí.")
    d = r["datos"]
    if e.get("lista_huella") != d["huella"]:
        raise SystemExit("No armo el catálogo: lo que vas a armar no es la lista que le leíste al dueño (la huella no coincide). "
                         f"Corre --listar otra vez, léele la lista completa, y con su «sí» pon lista_huella: {d['huella']}.")
    hoy = hoy or dt.date.today()
    d["fecha"] = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"
    return d


# --- Frases que escribe el script -----------------------------------------------------------------------------------
def _may(t: str | None) -> str | None:
    """Primera letra en mayúscula al imprimir (solo presentación: el dato no cambia)."""
    return t[:1].upper() + t[1:] if t else t


def precio_txt(p: dict, T: dict, R: dict) -> str:
    if p["precio"] is None:
        return T["sin_precio"]
    return _fmt_bs(p["precio"]) + (f" {R['unidades'][p['unidad']]}" if p.get("unidad") else "")


def lineas_pedido(d: dict, T: dict, R: dict) -> list[str]:
    """Las líneas de «Cómo hacer tu pedido», de plantilla. Lo que el dueño no dijo no se escribe."""
    p = d["pedidos"]
    out = [T["whatsapp"].format(numero=_numero_wa(p["whatsapp"]))]
    if p["horario"]:
        tramos = []
        for h in p["horario"]:
            dias = T["dias_uno"].format(dia=R["dias"][h["desde"]]) if h["desde"] == h["hasta"] else \
                T["dias_rango"].format(desde=R["dias"][h["desde"]], hasta=R["dias"][h["hasta"]])
            tramos.append(T["horario_tramo"].format(dias=dias, abre=_hora(h["abre"]), cierra=_hora(h["cierra"])))
        out.append(T["horario"].format(horario=T["horario_union"].join(tramos)))
    dl = p["delivery"]
    if dl:
        if not dl["hace"]:
            out.append(T["delivery_no"])
        else:
            out.append(T["delivery_zona"].format(zona=dl["zona"]) if dl["zona"] else T["delivery_si"])
            if dl["costo"] is not None:
                out.append(T["delivery_costo"].format(costo=_fmt_bs(dl["costo"])))
    return out


def _numero_wa(d: str) -> str:
    return f"{d[:4]} {d[4:]}"


def url_wa(d: str) -> str:
    return f"https://wa.me/591{d}"


def url_pie(canal: str) -> str:
    P = leer_pie()
    if canal not in P["canales"]:
        raise ValueError(f"canal «{canal}» no válido")
    return P["url_base"] + "?" + urlencode({"utm_source": canal, "utm_medium": P["utm_medium"], "utm_campaign": P["utm_campaign"]})


def texto_pie(T: dict | None = None, molde=None) -> str:
    T = T or leer_plantillas()
    marca = molde.MARCA if molde else "tuGerente"
    return T["pie"].format(marca=marca)


def lista_para_el_dueno(d: dict) -> str:
    """Lo que se le lee al dueño antes de armar, producto por producto, tal como saldrá, y junto a cada precio lo que él dijo."""
    T, R = leer_plantillas(), leer_reglas()
    out = [f"Negocio: {d.get('nombre_leido') or d['negocio']}", ""]
    for g in d["grupos"]:
        if g["categoria"]:
            out.append(_may(g["categoria"]))
        for p in g["items"]:
            linea = f"- {_may(p['nombre'])}" + (f": {precio_txt(p, T, R)}" if d["muestra"] else "")
            if d["muestra"] and p.get("frase"):
                linea += f"   (dijiste: «{_literal_de(d['dictado'], p['frase'])}»)"
            out.append(linea)
        out.append("")
    out.append("Precios: " + ("se muestran" if d["muestra"] else "no se muestran"))
    ped = d["pedidos"]
    out += ["", f"WhatsApp para los pedidos: {_numero_wa(ped['whatsapp'])}"]
    for h in ped["horario"] or []:
        dias = R["dias"][h["desde"]] if h["desde"] == h["hasta"] else f"{R['dias'][h['desde']]} a {R['dias'][h['hasta']]}"
        out.append(f"Horario: {dias}, de {_hora(h['abre'])} a {_hora(h['cierra'])}")
    dl = ped["delivery"]
    if dl:
        out.append("Delivery: " + ("no" if not dl["hace"] else "sí" + (f", en {dl['zona']}" if dl["zona"] else "") +
                                   (f", cuesta {_fmt_bs(dl['costo'])}" if dl["costo"] is not None else "")))
    fp = d.get("frases_pedidos") or {}
    for x in fp.get("horario") or []:
        out.append(f"  (horario, dijiste: «{_literal_de(d['dictado'], x)}»)")
    if fp.get("delivery"):
        out.append(f"  (delivery, dijiste: «{_literal_de(d['dictado'], fp['delivery'])}»)")
    out.append(f"Cliente de tuGerente: {'sí' if d['ya_es_cliente'] else 'no'}")
    return "\n".join(out) + "\n"


def mensaje_chat(d: dict, molde=None, medio: str = "skill-pdf") -> str:
    """El cierre del chat: aviso de lo que salió sin precio y, solo si no es cliente, la oferta una vez y cal.com."""
    T = leer_plantillas()
    molde = molde or cargar_molde()
    out = [T["listo"]]
    if "precios_no_claros" in d["avisos"]:
        out.append(T["precios_no_claros_aviso"])
    elif "ningun_precio" in d["avisos"]:
        out.append(T["ningun_precio_aviso"])
    elif d["decidio_sin_precios"]:
        out.append(T["sin_precios_aviso"])
    varios = [n for n in d["consulta"] if n in d.get("consulta_varios", [])]
    otros = [n for n in d["consulta"] if n not in varios]
    if otros:
        out.append(T["consulta_aviso" if len(otros) > 1 else "consulta_uno_aviso"].format(lista=", ".join(otros)))
    if varios:
        out.append(T["consulta_varios_aviso" if len(varios) > 1 else "consulta_varios_uno_aviso"].format(lista=", ".join(varios)))
    if not d["ya_es_cliente"]:
        o = leer_oferta()["catalogo"]
        out += ["", T["invitacion_oferta"], o["titulo"], o["texto"], T["agenda"].format(url=molde.url_agenda(d["canal"], SKILL).replace("utm_medium=skill-pdf", f"utm_medium={medio}"))]
    return "\n".join(out) + "\n"


def texto(d: dict) -> str:
    """El catálogo en texto, mismo orden que el PDF."""
    T, R = leer_plantillas(), leer_reglas()
    out = ([d["negocio"].upper()] if d["negocio"] else []) + [T["titulo"], d["fecha"], ""]
    if not d["muestra"]:
        out += [T["sin_precios_nota"], ""]
    out += [T["pedidos_titulo"]] + lineas_pedido(d, T, R) + [url_wa(d["pedidos"]["whatsapp"]), ""]
    for g in d["grupos"]:
        if g["categoria"]:
            out.append(g["categoria"].upper())
        for p in g["items"]:
            out.append(f"- {_may(p['nombre'])}" + (f": {precio_txt(p, T, R)}" if d["muestra"] else ""))
        out.append("")
    out += [texto_pie(T) + ": " + url_pie(d["canal"])]
    return "\n".join(out) + "\n"


# --- El PDF ---------------------------------------------------------------------------------------------------------
def generar_pdf(d: dict, salida: str | Path, molde=None) -> Path:
    """El PDF del catálogo: del dueño en el encabezado y el cuerpo, tuGerente solo en el pie (enlace)."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT, TA_RIGHT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas as rl_canvas
    from reportlab.platypus import BaseDocTemplate, Frame, NextPageTemplate, PageTemplate, Paragraph, Spacer, Table, TableStyle

    molde = molde or cargar_molde()
    T, R = leer_plantillas(), leer_reglas()
    f, fb = molde._registrar_fuentes()
    TINTA, GRIS, NIEBLA, LINEA = molde.TINTA, molde.GRIS, molde.NIEBLA, molde.LINEA
    pie_txt, pie_url = texto_pie(T, molde), url_pie(d["canal"])
    base = dict(fontName=f, textColor=TINTA, leading=15, fontSize=10.5, alignment=TA_LEFT)
    E = {"cuerpo": ParagraphStyle("cuerpo", **base),
         "precio": ParagraphStyle("precio", **{**base, "fontName": fb, "alignment": TA_RIGHT}),
         "consulta": ParagraphStyle("consulta", **{**base, "textColor": GRIS, "alignment": TA_RIGHT, "fontSize": 9.5}),
         "nombre": ParagraphStyle("nombre", **{**base, "fontName": fb, "fontSize": 26, "leading": 30}),
         "titulo": ParagraphStyle("titulo", **{**base, "fontSize": 14, "leading": 18, "textColor": GRIS}),
         "sub": ParagraphStyle("sub", **{**base, "fontSize": 9.5, "textColor": GRIS}),
         "seccion": ParagraphStyle("seccion", **{**base, "fontName": fb, "fontSize": 13, "leading": 16, "spaceBefore": 14,
                                                 "spaceAfter": 4, "keepWithNext": 1}),
         "cajat": ParagraphStyle("cajat", **{**base, "fontName": fb, "fontSize": 11.5}),
         "pequeno": ParagraphStyle("pequeno", **{**base, "fontSize": 9.5, "textColor": GRIS, "leading": 13})}
    P = lambda t, e="cuerpo": Paragraph(escape(t), E[e])  # noqa: E731
    nombre = d["negocio"]

    class Lienzo(rl_canvas.Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pags: list[dict] = []

        def showPage(self):
            self.linkURL(pie_url, (18 * mm, 9.5 * mm, 18 * mm + self.stringWidth(pie_txt, f, 8.5), 14 * mm))
            self._pags.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._pags)
            for estado in self._pags:
                self.__dict__.update(estado)
                w, _ = A4
                self.setStrokeColor(LINEA)
                self.setLineWidth(0.6)
                self.line(18 * mm, 16 * mm, w - 18 * mm, 16 * mm)
                self.setFont(f, 8.5)
                self.setFillColor(GRIS)
                self.drawString(18 * mm, 11 * mm, pie_txt)
                self.drawRightString(w - 18 * mm, 11 * mm, T["pagina"].format(n=self._pageNumber, total=total))
                rl_canvas.Canvas.showPage(self)
            rl_canvas.Canvas.save(self)

    def corrido(c, doc):
        w, h = A4
        c.saveState()
        c.setFont(f, 8.5)
        c.setFillColor(GRIS)
        c.drawString(18 * mm, h - 15 * mm, f"{nombre} · {T['titulo']}" if nombre else T["titulo"])
        c.setStrokeColor(LINEA)
        c.line(18 * mm, h - 17 * mm, w - 18 * mm, h - 17 * mm)
        c.restoreState()

    doc = BaseDocTemplate(str(salida), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=22 * mm,
                          bottomMargin=22 * mm, title=f"{T['titulo']} · {nombre}" if nombre else T["titulo"], author=nombre or "", subject=T["titulo"])
    marco = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f", leftPadding=0, rightPadding=0,
                  topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="p", frames=[marco]), PageTemplate(id="q", frames=[marco], onPage=corrido)])
    S = ([P(nombre, "nombre")] if nombre else []) + [P(T["titulo"], "titulo"), P(d["fecha"], "sub"), Spacer(1, 10)]
    if not d["muestra"]:
        S += [P(T["sin_precios_nota"], "pequeno"), Spacer(1, 6)]
    # Cómo hacer tu pedido
    wa = d["pedidos"]["whatsapp"]
    caja = [P(T["pedidos_titulo"], "cajat"), Spacer(1, 3)]
    caja += [P(x) for x in lineas_pedido(d, T, R)]
    caja += [Spacer(1, 3), Paragraph(f'<a href="{escape(url_wa(wa))}" color="#004fc5">{escape(T["whatsapp_toca"])}</a>', E["cuerpo"])]
    t = Table([[caja]], colWidths=[174 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NIEBLA), ("BOX", (0, 0), (-1, -1), 0.6, LINEA),
                           ("ROUNDEDCORNERS", [8, 8, 8, 8]), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 10),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    S.append(t)
    # Productos por categoría
    for g in d["grupos"]:
        if g["categoria"]:
            S.append(P(_may(g["categoria"]), "seccion"))
        else:
            S.append(Spacer(1, 10))
        est = [("LINEBELOW", (0, 0), (-1, -1), 0.5, LINEA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
               ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), ("LEFTPADDING", (0, 0), (-1, -1), 2)]
        if d["muestra"]:
            filas = []
            for p in g["items"]:
                pt = precio_txt(p, T, R)
                filas.append([P(_may(p["nombre"])), P(pt, "consulta" if p["precio"] is None else "precio")])
            anchos = [124 * mm, 50 * mm]
        else:
            nombres = [_may(p["nombre"]) for p in g["items"]]
            filas = [[P(nombres[i]), P(nombres[i + 1]) if i + 1 < len(nombres) else ""] for i in range(0, len(nombres), 2)]
            anchos = [87 * mm, 87 * mm]
        # En trozos de pocas filas: el título de la categoría se queda con el primer trozo y los productos empiezan en la página 1.
        for k in range(0, len(filas), 6):
            tb = Table(filas[k:k + 6], colWidths=anchos, splitByRow=1)
            tb.setStyle(TableStyle(est))
            S.append(tb)
    S.insert(0, NextPageTemplate("q"))
    doc.build(S, canvasmaker=Lienzo)
    return Path(salida)


# --- Línea de comandos ----------------------------------------------------------------------------------------------
def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    e = cargar_json(Path(argv[0]).read_text(encoding="utf-8"))
    if "--listar" in argv:
        r = revisar(e)
        if r["faltan"]:
            print("Falta pedirle al dueño: " + "; ".join(r["faltan"]) + ".")
        for x in r["errores"]:
            print("ERROR:", x)
        if r["datos"]:
            d = r["datos"]
            print("Léele esto al dueño y pregúntale si está bien. Si cambia algo, corrige el JSON y corre esto otra vez.\n")
            print(lista_para_el_dueno(d))
            if "precios_no_claros" in d["avisos"]:
                print("Aviso: hay precios que no quedaron claros y ninguno lo es, así que el catálogo saldrá sin precios.")
            elif "ningun_precio" in d["avisos"]:
                print("Aviso: ningún producto trae precio, así que el catálogo saldrá sin precios.")
            if d["consulta"]:
                print("Aviso: saldrán con «Consulta el precio»: " + ", ".join(d["consulta"]) + ".")
            print("Confirmado por el dueño:", "sí" if e.get("confirmado") is True else "NO (pon confirmado en true cuando diga que está bien)")
            print(f"\nHUELLA DE ESTA LISTA: {d['huella']}\nLéele la lista COMPLETA, producto por producto, y espera su «sí». Con su «sí» pon en el JSON "
                  f"confirmado: true, nombre_confirmado: true y lista_huella: \"{d['huella']}\". Si cambias cualquier dato, corre --listar de nuevo.")
        sys.exit(0 if r["datos"] else 1)
    d = armar_datos(e)
    if "--solo-texto" in argv:
        print(texto(d))
        print(mensaje_chat(d, medio="skill-texto"))
        return
    if "--mensaje" in argv:
        print(mensaje_chat(d, medio="skill-texto"))
        return
    if len(argv) < 2:
        sys.exit(__doc__)
    salida = Path(argv[1])
    generar_pdf(d, salida)
    print("PDF:", salida)
    msg = salida.with_suffix(".mensaje.txt")
    msg.write_text(mensaje_chat(d), encoding="utf-8")
    print("Mensaje del chat (cópialo tal cual):", msg)
    print(mensaje_chat(d))


if __name__ == "__main__":
    main(sys.argv[1:])
