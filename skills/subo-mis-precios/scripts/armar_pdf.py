# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4", "openpyxl>=3.1", "formulas>=1.2"]
# ///
"""Arma el PDF y el Excel de «¿Subo mis precios?» con los moldes de tuGerente.

TODO el texto del PDF lo escribe este script, desde las plantillas de references/reglas.md. La IA solo llena campos
estructurados del JSON (references/entrega.md): los productos con sus cifras, el dólar, tres respuestas con opciones, el
perfil y el nombre del negocio, y todos se validan. El script hace TODAS las cuentas y elige los colores. Pone además lo
fijo: la oferta (references/ofertas.md, tal cual), la invitación a agendar con UTM y el pie. No lee archivos.

Uso:
    uv run scripts/armar_pdf.py precios.json precios.pdf                       # PDF
    uv run scripts/armar_pdf.py precios.json precios.pdf --excel lista.xlsx    # PDF y Excel de la lista nueva
    uv run scripts/armar_pdf.py precios.json precios.pdf --texto               # PDF y además precios.txt
    uv run scripts/armar_pdf.py precios.json --solo-texto                      # solo el texto, por pantalla
    uv run scripts/armar_pdf.py precios.json --calcular                        # solo las cuentas y los colores
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import re
import sys
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SKILL = "subo-mis-precios"
TITULO = "¿Subo mis precios?"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
SECCIONES = {"decision": "1. Lo que me contaste", "numeros": "2. Tus precios"}
NOMBRE_COLOR = {"verde": "Verde", "amarillo": "Amarillo", "rojo": "Rojo"}
PESO = {"verde": 0, "amarillo": 1, "rojo": 2}
CANALES = ("claude", "chatgpt", "whatsapp")

PERMITIDOS_RAIZ = {"canal", "ya_es_cliente", "negocio", "nombre_confirmado", "rubro_confirmado", "productos_confirmados", "perfil", "dolar",
                   "otra_alza_pct", "otra_alza_pct_texto", "productos", "respuestas", "aproximadas"}
PERMITIDOS_PERFIL = {"rubro", "ciudad", "quien"}
PERMITIDOS_PRODUCTO = {"nombre", "precio_bs", "costo_bs", "costo_usd", "parte_dolar_pct",
                       "precio_bs_texto", "costo_bs_texto", "costo_usd_texto", "parte_dolar_pct_texto"}
LEGADO = {"veredicto": "el veredicto", "primer_paso": "el primer paso", "cierre": "el cierre", "decision": "el resumen",
          "resumen": "el resumen", "mensaje": "el mensaje para los clientes", "nombres_dueno": "los nombres propios",
          "cifras_dueno": "las cifras en texto", "dijo": "las cifras en texto", "notas": "las notas",
          "oferta": "la oferta", "texto": "texto libre", "montos": "los montos"}
MENSAJE_LEGADO = ("«{k}» no va en el JSON: el script escribe todo el texto del PDF ({que}). Usa solo los campos de "
                  "references/entrega.md (productos, dolar, otra_alza_pct, respuestas, perfil, negocio, ya_es_cliente, "
                  "aproximadas, canal).")

CIUDADES = (
    "La Paz", "El Alto", "Cochabamba", "Santa Cruz", "Sucre", "Oruro", "Potosí", "Tarija", "Trinidad", "Cobija", "Quillacollo",
    "Sacaba", "Montero", "Warnes", "Yacuiba", "Villazón", "Riberalta", "Guayaramerín", "Camiri", "Tupiza", "Uyuni", "Llallagua",
    "Villa Tunari", "Colcapirhua", "Tiquipaya", "Vinto", "Viacha", "Achocalla", "Portachuelo", "Cotoca", "La Guardia", "Bermejo",
    "Villamontes", "Caranavi", "Copacabana", "Rurrenabaque", "San Borja", "Santa Ana", "San Ignacio de Velasco", "Concepción",
    "Roboré", "Puerto Suárez", "Puerto Quijarro", "Cliza", "Punata", "Tarata", "Mizque", "Aiquile", "Monteagudo", "Padcaya",
    "Entre Ríos", "San Julián", "Cuatro Cañadas", "Yapacaní", "Minero", "Okinawa", "Pailón", "Betanzos", "Challapata", "Huanuni",
    "Patacamaya", "Desaguadero", "Coroico", "Sorata", "Achacachi", "Ivirgarzama", "Shinahota", "Chimoré", "Bulo Bulo",
)
ALIAS_CIUDAD = {"santa cruz de la sierra": "Santa Cruz", "potosi": "Potosí"}
QUIEN = ("tu hermana", "tu hermano", "tu esposa", "tu esposo", "tu socio", "tu socia", "tu hijo", "tu hija", "tu mamá",
         "tu papá", "tu equipo")
LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"


# --- Reglas (references/reglas.md) -------------------------------------------------------------------------------
def _json_de(ruta: Path, n: int) -> dict:
    bloques = re.findall(r"```json\s*(\{.*?\})\s*```", ruta.read_text(encoding="utf-8"), re.DOTALL)
    return json.loads(bloques[n])


def leer_reglas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 0)


def leer_plantillas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 1)


def leer_excel(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 2)["excel"]


def leer_ofertas(ruta: Path = RAIZ_SKILL / "references" / "ofertas.md") -> dict[str, dict]:
    ofertas, tema = {}, None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^## (\w+)\s*$", linea)
        if m:
            tema = m.group(1)
            ofertas[tema] = {}
        elif tema and linea.startswith("Título: "):
            ofertas[tema]["titulo"] = linea[len("Título: "):].strip()
        elif tema and linea.startswith("Texto: "):
            ofertas[tema]["texto"] = linea[len("Texto: "):].strip()
    return ofertas


# --- Formato de Bolivia: punto de miles, coma decimal ----------------------------------------------------------------
def _coma(t: str) -> str:
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def r2(x: float) -> float:
    """Redondeo a 2 decimales, mitad hacia arriba (igual que ROUND de Excel)."""
    return float(Decimal(repr(round(float(x), 9))).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def bs(x: float) -> str:
    x = r2(x)
    return "Bs " + _coma(f"{x:,.0f}" if x == int(x) else f"{x:,.2f}")


LIMITES_PCT = (3.0, 15.0, 20.0)  # los cortes de reglas.md: cerca de uno, se muestran más decimales


def _dec(x) -> Decimal:
    return Decimal(repr(round(float(x), 9)))


def _plano(d: Decimal) -> str:
    return format(d.normalize(), ",f")


def dicho(x: float) -> str:
    """La cifra tal como la dijo el dueño (todos sus decimales, hasta 9): 1,1995 no es 1,2."""
    return _coma(_plano(_dec(x)))


def bsd(x: float) -> str:
    """Un monto que dijo el dueño: con sus 2 decimales de siempre, o con todos los que dijo si dijo más (12,345)."""
    d = _dec(x)
    return bs(x) if d == d.quantize(Decimal("0.01")) else "Bs " + dicho(x)


bs3 = bsd


def pctd(x: float) -> str:
    """Un porcentaje que dijo el dueño (7,25 no es 7,3)."""
    d = _dec(x)
    return pct(x) if d == d.quantize(Decimal("0.1")) else dicho(x) + " %"


def decimales_pct(x: float) -> int:
    """Cuántos decimales lleva un porcentaje (x ya en %): uno, salvo a 0,05 o menos de un límite (3, 15, 20) sin ser justo el
    límite: ahí los mínimos (2 o más) para que la cifra impresa no sea el límite. Así lo ve el PDF y lo muestra cada celda del Excel."""
    d = _dec(x)
    for L in LIMITES_PCT:
        if 0 < abs(d - Decimal(str(L))) <= Decimal("0.05"):
            for k in range(2, 10):
                if d.quantize(Decimal(1).scaleb(-k), rounding=ROUND_HALF_UP) != Decimal(str(L)):
                    return k
    return 1


def pct(x: float) -> str:
    """x ya en % (32.18 → «32,2 %»). Un decimal; sin decimal si es entero. A 0,05 o menos de un límite (3, 15, 20), sin ser
    justo el límite, los decimales justos para que no se vea como el límite (20,014 → «20,01 %»; 19,996 → «19,996 %»): la cifra
    impresa nunca contradice el color, y el Excel usa el mismo redondeo celda por celda. Todo con Decimal."""
    d = _dec(x)
    k = decimales_pct(x)
    r = d.quantize(Decimal(1).scaleb(-k), rounding=ROUND_HALF_UP)
    return _coma(f"{r:,.0f}" if r == r.to_integral_value() else f"{r:,.{k}f}") + " %"


def _signo(x: Decimal) -> int:
    return (x > 0) - (x < 0)


def decimales_cuenta(i: dict) -> int:
    """Con cuántos decimales se imprimen el costo de reponer (y lo que te costó, si salió de dólares) de un producto: 2, salvo que
    con 2 la cifra impresa contradiga lo demás de la misma nota (con precios de centavos, 0,1955 impreso como 0,20 quedaría igual al
    precio de hoy, o daría otro aumento que el impreso). Mínimo de decimales con que el costo de reponer sigue dónde está frente al
    precio de hoy y al de esta semana, y el aumento que se calcula con las cifras impresas sale igual al impreso."""
    c0, c1 = _dec(i["c0"]), _dec(i["c1"])
    refs = [_dec(i[k]) for k in ("P", "Pt") if i.get(k) is not None]
    a_txt = pct(i["a"] * 100) if i.get("a") is not None else None
    for k in range(2, 9):
        q = Decimal(1).scaleb(-k)
        r1 = c1.quantize(q, rounding=ROUND_HALF_UP)
        r0 = c0.quantize(q, rounding=ROUND_HALF_UP) if i.get("modo") == "usd" else c0
        if any(_signo(r1 - r) != _signo(c1 - r) for r in refs) or _signo(r1 - r0) != _signo(c1 - c0):
            continue
        if a_txt is not None and r0 > 0 and pct(float((r1 / r0 - 1) * 100)) != a_txt:
            continue
        return k
    return 8


def bsk(x: float, k: int) -> str:
    """Un monto en bolivianos con k decimales (los ceros de más se quitan, pero nunca menos de 2)."""
    if k <= 2:
        return bs(x)
    d = _dec(x).quantize(Decimal(1).scaleb(-k), rounding=ROUND_HALF_UP)
    t = f"{d:,.{k}f}".rstrip("0")
    if len(t.split(".")[1]) < 2:
        t += "0" * (2 - len(t.split(".")[1]))
    return "Bs " + _coma(t)


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


def _lista(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def _minus(t: str) -> str:
    return t[:1].lower() + t[1:]


# --- Validación de lo que llena la IA --------------------------------------------------------------------------------
# Los nombres (del negocio, del rubro y de cada producto) son del dueño: salen tal cual los escribió, SOLO si el skill se
# los leyó de vuelta y él dijo «sí» (nombre_confirmado / productos_confirmados). Aquí solo se revisa la forma.
def _limpio(t) -> str | None:
    if not isinstance(t, str):
        return None
    t = t.strip(" ")
    if not t or re.search(r"[^\S ]|  ", t):  # saltos de línea, tabuladores o espacios dobles: no se «arreglan» en silencio
        return None
    return t


_CUANTIFICADORES = {"medio", "media", "medios", "medias", "mitad", "mitades", "doble", "dobles", "triple", "triples", "cuadruple",
                    "docena", "docenas", "decena", "decenas", "centena", "centenas", "centenar", "centenares", "cientos",
                    "mil", "miles", "millar", "millares", "millon", "millones", "cuarto", "cuartos", "tercio", "tercios", "quinto",
                    "quintos", "par", "pares", "ambos", "ambas", "ciento", "cien", "uno", "unos", "unas", "varios", "varias",
                    "cero", "billon", "billones", "trillon", "trillones", "nada", "ninguno", "ninguna", "ningun"}
_NUMERAL = re.compile(r"(?:dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|diecis[a-z]+|dieci[a-z]+|"
                      r"veinte|veinti[a-z]+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|"
                      r"(?:dos|tres|cuatro|seis|sete|ocho|nove)cient[oa]s|quinient[oa]s|cien|ciento)")


def hay_numero_en_palabras(t: str) -> bool:
    """«tres ferreterías», «doscientas tiendas», «miles de productos», «cuarto de libra»: una cifra o cantidad dicha en
    palabras. Los artículos «un» y «una» no cuentan."""
    for w in re.findall(r"[a-z]+", _sin_tildes(t)):
        if w in _CUANTIFICADORES or _NUMERAL.fullmatch(w):
            return True
    return False


def rubro_valido(t) -> str | None:
    """Rubro: hasta 4 palabras de solo letras, sin cifras ni números en palabras (es frase libre y sale en el resumen)."""
    t = _limpio(t)
    if not t or not re.fullmatch(rf"[{LETRAS}]+(?: [{LETRAS}]+){{0,3}}", t) or len(t) > 40 or hay_numero_en_palabras(t):
        return None
    return t.lower()


def ciudad_valida(t) -> str | None:
    t = _limpio(t)
    if not t:
        return None
    k = _sin_tildes(t)
    k = _sin_tildes(ALIAS_CIUDAD.get(k, k))
    return next((c for c in CIUDADES if _sin_tildes(c) == k), None)


def quien_valido(t) -> str | None:
    t = _limpio(t)
    if not t:
        return None
    k = _sin_tildes(t)
    k = k if k.startswith("tu ") else "tu " + k
    return next((q for q in QUIEN if _sin_tildes(q) == k), None)


PUNTUACION = r".,&'’\"“”()/#ºª-"
_PAL_NOMBRE = rf"[{LETRAS}0-9(\"“'‘][{LETRAS}0-9{re.escape(PUNTUACION)}‘]*"
_PAL_SUELTA = re.compile(r"[&/\-–]")


def _forma_nombre(t, max_pal: int, max_len: int) -> str | None:
    """Límites de forma de un nombre del dueño (negocio o producto): una línea, alfabeto latino, letras, números y puntuación
    común (puntos, comas, «&», guiones, paréntesis, comillas); cada palabra empieza con letra o número (así nunca es una
    fórmula de Excel). No se juzga lo que dice: «24 horas», «Cien Mil» o «S.R.L.» salen tal cual."""
    t = _limpio(t)
    if not t or len(t) > max_len:
        return None
    pal = t.split(" ")
    if len(pal) > max_pal or not re.fullmatch(_PAL_NOMBRE, pal[0]) or not all(
            re.fullmatch(_PAL_NOMBRE, p) or _PAL_SUELTA.fullmatch(p) for p in pal):
        return None
    return t


def nombre_valido(t) -> str | None:
    """Nombre del negocio para el encabezado: hasta 8 palabras. Si no pasa, va sin nombre."""
    return _forma_nombre(t, 8, 80)


def producto_valido(t) -> str | None:
    """Nombre de un producto o grupo: hasta 6 palabras. None si no pasa: el script se detiene y pide un nombre simple."""
    return _forma_nombre(t, 6, 60)


def cargar_json(texto: str):
    return json.loads(texto)


# --- Cifras dichas por el dueño: las lee el lector único (comun/cifras.py) --------------------------------------------------
def cargar_cifras():
    """El lector único: junto al molde en el paquete instalado, o en comun/ del repo."""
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
_LECTOR_PCT = {"otra_alza_pct": {"negativo": True, "cero_si_no_cambio": True},  # «no subió» = 0; «bajó 5 %» = −5
               "parte_dolar_pct": {}}  # una parte de 0 a 100: sin negativos ni «no subió»
_PALABRAS_DE_CIFRA = re.compile(r"\b(todo|todos|nada|mitad|cuarto|cuartos|tercio|tercios|casi|poco|mucho)\b")


def _leer_pct(texto, campo: str = "otra_alza_pct"):
    """El porcentaje dicho como lo lee el lector único, con el signo ya puesto (bajó = negativo solo en otra_alza_pct).
    Solo vale si la base y la dirección que marca el lector son compatibles con lo que mide el campo; si no, se repregunta:
    - parte_dolar_pct es una parte del costo (0 a 100): «30 % del precio» (base venta) y «5 % más» (sube) no lo son; una baja tampoco.
    - otra_alza_pct es cuánto subió (o bajó) lo que no es dólar: un % «del precio», «de la venta» o «sobre el costo» (base dicha)
      es otra cuenta, no esa alza."""
    L = C.leer_porcentaje(texto, **_LECTOR_PCT.get(campo, {}))
    if L.estado != "ok":
        return L
    es_alza = bool(_LECTOR_PCT.get(campo, {}).get("negativo"))
    palabra = any(c.startswith("dijo «") for c in L.como)  # «todo», «la mitad», «un cuarto»: una palabra que vale una cifra
    if es_alza:
        # «subió la mitad» (50), «un cuarto» (25) y «nada» (0) dicen cuánto subió; «todo» no («subió todo» no es «subió 100 %»)
        malo = L.base is not None or any(c.startswith("dijo «todo") for c in L.como)
    else:
        malo = L.base == "venta" or L.direccion in ("sube", "baja")
    if not malo and not palabra and "unidad dicha: %" not in L.como and L.valor is not None and 0 < L.valor < 1:
        malo = True  # «0,15» sin «%»: ¿0,15 % o 15 %? no se adivina
    if malo:
        L.estado, L.valor = "ambiguo", None
        L.como = list(L.como) + [f"«{L.base or L.direccion or 'palabra o decimal sin %'}» no es una cifra segura para {campo}: se repregunta"]
    elif L.direccion == "baja" and L.valor:
        L.valor = -L.valor
    return L


def _cotejar_pct(numero, texto, campo: str):
    """{numero, texto} de un porcentaje: la cifra de la IA contra lo que dijo el dueño (el signo de «bajó» incluido)."""
    L = _leer_pct(texto, campo)
    if not L.se_lee:
        return L
    if L.valor < 0 and isinstance(numero, (int, float)) and not isinstance(numero, bool):
        M = C.cotejar(-numero, texto, lector=C.leer_porcentaje, **_LECTOR_PCT.get(campo, {}))  # el lector da 5 y dirección «baja»
        if M.estado == "ok":
            M.valor = L.valor
        return M
    return C.cotejar(numero, texto, lector=C.leer_porcentaje, **_LECTOR_PCT.get(campo, {}))


def _leer_monto_campo(texto, unidad: str | None):
    """Un monto: «bs» (con o sin moneda), «usd» (la moneda es obligatoria: «dólares», «USD», «$») o sin unidad."""
    if unidad == "usd":
        return C.leer_monto(texto, "usd", exigir_moneda=True)
    return C.leer_monto(texto, unidad)


def _viejo(L) -> tuple[str, float | None, bool]:
    """La lectura como la daban los lectores de siempre: (estado, valor, aproximado). Para las pruebas y probar-lectores."""
    est = "ok" if L.se_lee else "unidad" if L.estado == "otra_unidad" else "ambiguo"
    return est, L.numero, L.aproximado


def leer_monto(texto, unidad: str | None = None) -> tuple[str, float | None, bool]:
    """(estado, valor, aproximado) de un monto, con el lector único. unidad: «bs», «usd» o None (cualquiera)."""
    return _viejo(_leer_monto_campo(texto, unidad))


def leer_porcentaje(texto) -> tuple[str, float | None, bool]:
    """(estado, valor, aproximado) de un porcentaje de otra_alza_pct (acepta «bajó 5 %» como −5)."""
    return _viejo(_leer_pct(texto, "otra_alza_pct"))


def dijo_una_cifra(texto) -> bool:
    """El texto trae una cifra o un número en palabras (aunque sea ilegible). «no sé» no cuenta."""
    return isinstance(texto, str) and (bool(C.cifras_en_frase(texto)) or bool(_PALABRAS_DE_CIFRA.search(_sin_tildes(texto))))


def _repregunta_pct(campo: str) -> str:
    """Qué repreguntar cuando el porcentaje de un campo no se lee: cada campo mide otra cosa."""
    if campo == "otra_alza_pct":
        return ("repregúntale cuánto subió (o bajó) lo que no es el dólar, en porcentaje sobre lo que costaba antes "
                "(«subió 10 %», «bajó 5 %» o «no subió»), no un porcentaje del precio ni de la venta")
    return "repregúntale al dueño qué parte del costo se mueve con el dólar, de 0 a 100 %"


def _revisar_pct(ruta: str, cont: dict, campo: str, clave: str, aproximadas: set) -> list[str]:
    """Un porcentaje (otra_alza_pct, parte_dolar_pct): la cifra y, en «<campo>_texto», como lo dijo el dueño. Se compara; ninguna
    conversión de la IA («un tercio» a «cerca de 33») pasa como dicha."""
    v, tx = cont.get(campo), cont.get(campo + "_texto")
    if tx is not None and not isinstance(tx, str):
        return [f"{ruta}.{campo}_texto es lo que dijo el dueño, tal cual, en texto"]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if not tx:
            return [f"{ruta}.{campo}: falta {campo}_texto, lo que dijo el dueño tal cual (por ejemplo «50 %», «la mitad», «nada»)"]
        L = _cotejar_pct(v, tx, campo)
        if L.estado == "otra_unidad":
            return [f"{ruta}.{campo}_texto «{tx}» trae una moneda o una unidad y este campo es un porcentaje: " + _repregunta_pct(campo) + "; deja la cifra en null"]
        if L.estado in ("no_coincide", "sin_texto"):
            return [f"{ruta}.{campo} = {v} no coincide con lo que dijo el dueño («{tx}»): usa esa cifra o repregunta; no conviertas tú"]
        if L.estado != "ok":
            return [f"{ruta}.{campo}_texto «{tx}» es ambiguo: " + _repregunta_pct(campo) + "; deja la cifra en null hasta que lo aclare"]
        if L.aproximado and clave not in aproximadas:
            return [f"{ruta}.{campo}: el dueño dijo «{tx}» (aproximado): agrega «{clave}» a aproximadas"]
    elif v is None and tx:
        L = _leer_pct(tx, campo)
        if L.se_lee:
            return [f"{ruta}.{campo} es null pero el dueño dijo «{tx}»: pon la cifra {C.fmt_numero(L.valor)}"]
    return []


def _revisar_monto(ruta: str, cont: dict, campo: str, clave: str = "", aproximadas: set | None = None, unidad: str | None = "bs") -> list[str]:
    """El monto va como cifra (18000, 12.5) y junto a él, en «<campo>_texto», como lo dijo el dueño. Se compara."""
    v, tx = cont.get(campo), cont.get(campo + "_texto")
    if tx is not None and not isinstance(tx, str):
        return [f"{ruta}.{campo}_texto es el monto tal como lo dijo el dueño, en texto"]
    es_num = isinstance(v, (int, float)) and not isinstance(v, bool)
    if es_num:
        try:
            float(v)
        except OverflowError:
            return [f"{ruta}.{campo} es demasiado grande para calcular: repregunta la cifra"]
        if not tx:
            return [f"{ruta}.{campo}: falta {campo}_texto, el monto tal como lo dijo el dueño (por ejemplo «18.000», «18 mil» o «12,50»)"]
        L = C.cotejar(v, tx, moneda=unidad, exigir_moneda=unidad == "usd")
        sin_moneda = unidad == "usd" and L.estado == "ambiguo" and C.leer_monto(tx, "usd").se_lee  # se lee, pero no dijo dólares
        if L.estado == "otra_unidad" or sin_moneda:
            return [f"{ruta}.{campo}_texto «{tx}»: este campo va en {'dólares (el dueño tiene que haber dicho dólares, USD o $)' if unidad == 'usd' else 'Bs (bolivianos)'} y el texto trae otra moneda o no la dice: repregúntale en qué moneda es; deja la cifra en null hasta que lo aclare"]
        if L.estado in ("no_coincide", "sin_texto"):
            return [f"{ruta}.{campo} = {v} no coincide con lo que dijo el dueño («{tx}»): corrige la cifra o repregunta"]
        if L.estado != "ok":
            return [f"{ruta}.{campo}_texto «{tx}» es ambiguo: repregúntale al dueño la cifra exacta (o que la escriba con punto "
                    "para los miles y coma para los decimales); deja la cifra en null hasta que lo aclare"]
        if L.aproximado and clave and clave not in (aproximadas or set()):
            return [f"{ruta}.{campo}: el dueño dijo «{tx}» (aproximado): agrega «{clave}» a aproximadas"]
    elif v is None and tx:
        L = _leer_monto_campo(tx, unidad)
        if L.se_lee:
            return [f"{ruta}.{campo} es null pero el dueño dijo «{tx}»: pon la cifra {C.fmt_numero(L.valor)}"]
    return []


def _numero(v, lo: float, hi: float) -> tuple[str, float | None]:
    """('ok', x) si es un número JSON dentro del rango; ('falta', None) si es null; si no, el motivo por el que no se puede
    leer: 'no_numero' (texto como «5k», NaN, infinito, bool), 'cero', 'negativo', 'grande' o 'rango'. Nunca se adivina."""
    if v is None:
        return "falta", None
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return "no_numero", None
    try:
        x = float(v)
    except OverflowError:
        return "grande", None
    if not math.isfinite(x):
        return "no_numero", None
    if x == 0 and lo > 0:
        return "cero", None
    if x < lo:
        return ("negativo" if x < 0 and lo >= 0 else "rango"), None
    if x > hi:
        return ("grande" if hi >= 1e6 else "rango"), None
    return "ok", x


# --- Lectura del JSON ----------------------------------------------------------------------------------------------
def revisar_forma(e) -> list[str]:
    """Lo que la IA llena y no pasa la compuerta: campos que no existen, tipos equivocados, texto libre. Detiene el script."""
    if not isinstance(e, dict):
        return ["El JSON del diagnóstico es un objeto."]
    fallas = []
    for k, que in LEGADO.items():
        if k in e:
            fallas.append(MENSAJE_LEGADO.format(k=k, que=que))
    for k in e:
        if k not in PERMITIDOS_RAIZ and k not in LEGADO:
            fallas.append(f"«{k}» no es un campo de references/entrega.md")
    if "ya_es_cliente" in e and not isinstance(e["ya_es_cliente"], bool):
        fallas.append("ya_es_cliente es true o false (un booleano), no texto ni número")
    for k in ("nombre_confirmado", "rubro_confirmado", "productos_confirmados"):
        if k in e and not isinstance(e[k], bool):
            fallas.append(f"{k} es true o false (un booleano): true solo si el dueño dijo «sí» cuando le leíste los nombres")
    if "negocio" in e and e["negocio"] is not None and not isinstance(e["negocio"], str):
        fallas.append("negocio es un texto (el nombre) o null")
    if e.get("canal", "claude") not in CANALES:
        fallas.append("canal es «claude», «chatgpt» o «whatsapp»")
    for k, tipo in (("dolar", dict), ("respuestas", dict), ("perfil", dict), ("productos", list)):
        if k in e and e[k] is not None and not isinstance(e[k], tipo):
            fallas.append(f"«{k}» tiene otra forma (references/entrega.md)")
    if isinstance(e.get("perfil"), dict):
        for k, v in e["perfil"].items():
            if k not in PERMITIDOS_PERFIL:
                fallas.append(f"perfil.{k} no existe: son rubro, ciudad y quien")
            elif v is not None and not isinstance(v, str):
                fallas.append(f"perfil.{k} es un texto o null")
    if "aproximadas" in e and e["aproximadas"] is not None and not (
            isinstance(e["aproximadas"], list) and all(isinstance(a, str) for a in e["aproximadas"])):
        fallas.append("aproximadas es una lista de claves (texto), no un texto suelto")
    if isinstance(e.get("dolar"), dict):
        for k in e["dolar"]:
            if k not in ("compra_bs", "repone_bs", "compra_bs_texto", "repone_bs_texto"):
                fallas.append(f"dolar.{k} no existe: son compra_bs y repone_bs (cada uno con su _texto)")
        _ap = {a_ for a_ in (e.get("aproximadas") or []) if isinstance(a_, str)}
        for k, cl in (("compra_bs", "dolar_compra"), ("repone_bs", "dolar_repone")):
            fallas += _revisar_monto("dolar", e["dolar"], k, cl, _ap, "bs")
    fallas += _revisar_pct("raíz", e, "otra_alza_pct", "otra_alza", {a_ for a_ in (e.get("aproximadas") or []) if isinstance(a_, str)})
    if isinstance(e.get("respuestas"), dict):
        for k in e["respuestas"]:
            if k not in ("competencia", "fieles", "ultima_alza"):
                fallas.append(f"respuestas.{k} no existe: son competencia, fieles y ultima_alza")
        for k, cfg in leer_reglas()["opciones"].items():
            v = e["respuestas"].get(k)
            if v is not None and not (isinstance(v, str) and v in cfg["opciones"]):
                fallas.append(f"respuestas.{k} «{v}» no es una opción: usa {', '.join(cfg['opciones'])} (o null si no lo sabe)")
    prods = e.get("productos")
    if isinstance(prods, list):
        R_max = 8
        if len(prods) > R_max:
            fallas.append(f"son hasta {R_max} productos o grupos por diagnóstico")
        vistos = set()
        for i, p in enumerate(prods, 1):
            if not isinstance(p, dict):
                fallas.append(f"productos[{i}] es un objeto")
                continue
            for k in p:
                if k not in PERMITIDOS_PRODUCTO:
                    fallas.append(f"productos[{i}].{k} no existe (campos: {', '.join(sorted(PERMITIDOS_PRODUCTO))})")
            nom = producto_valido(p.get("nombre"))
            if nom is None:
                fallas.append(f"productos[{i}].nombre «{p.get('nombre')}» no pasa: usa el nombre simple del producto o grupo "
                              "(hasta 5 palabras de letras y números, sin signos ni saltos de línea)")
            elif _sin_tildes(nom) in vistos:
                fallas.append(f"productos[{i}].nombre «{nom}» viene dos veces")
            else:
                vistos.add(_sin_tildes(nom))
            _ap = {a_ for a_ in (e.get("aproximadas") or []) if isinstance(a_, str)}
            for k, cl in (("precio_bs", "precio"), ("costo_bs", "costo"), ("costo_usd", "costo")):
                fallas += _revisar_monto(f"productos[{i}]", p, k, f"{p.get('nombre')}|{cl}", _ap, "usd" if k == "costo_usd" else "bs")
            fallas += _revisar_pct(f"productos[{i}]", p, "parte_dolar_pct", f"{p.get('nombre')}|parte", _ap)
            if p.get("costo_bs") is not None and p.get("costo_usd") is not None:
                fallas.append(f"productos[{i}]: pon el costo en bolivianos (costo_bs) o en dólares (costo_usd), no los dos")
            if p.get("costo_usd") is not None and p.get("parte_dolar_pct") not in (None, 100):
                fallas.append(f"productos[{i}]: con costo_usd la parte del dólar es 100; quita parte_dolar_pct (o pon el costo en bolivianos)")
        claves = {"dolar_compra", "dolar_repone", "otra_alza"}
        reales = {producto_valido(p.get("nombre")) for p in prods if isinstance(p, dict)}
        for a_ in (e.get("aproximadas") or []):
            if isinstance(a_, str) and a_ not in claves and not (
                    a_.count("|") == 1 and a_.split("|")[0] in reales and a_.split("|")[1] in ("precio", "costo", "parte")):
                fallas.append(f"aproximadas «{a_}» no es una clave válida (dolar_compra, dolar_repone, otra_alza o «<producto>|precio|costo|parte»)")
    return fallas


def _pct(cont: dict, campo: str, rango) -> tuple[str, float | None]:
    """Un porcentaje: la cifra, o «ambiguo» si el dueño dijo una cifra que no se puede leer y la cifra quedó en null."""
    est = _numero(cont.get(campo), *rango)
    if est[0] == "falta" and dijo_una_cifra(cont.get(campo + "_texto")):
        return "ambiguo", None
    return est


def _monto(cont: dict, campo: str, rango) -> tuple[str, float | None]:
    """Un monto: la cifra, o «ambiguo» si el dueño lo dijo de una forma que no se puede leer y la cifra quedó en null."""
    est = _numero(cont.get(campo), *rango)
    if est[0] == "falta" and dijo_una_cifra(cont.get(campo + "_texto")):
        return "ambiguo", None
    return est


def leer_entrada(e: dict, R: dict) -> dict:
    """El JSON, ya validado, como estructuras del cálculo. Cada cifra es (estado, valor)."""
    rg = R["rangos"]
    dol = e.get("dolar") or {}
    aprox = {a for a in (e.get("aproximadas") or []) if isinstance(a, str)}
    out = {
        "dc": _monto(dol, "compra_bs", rg["dolar"]),
        "dr": _monto(dol, "repone_bs", rg["dolar"]),
        "otra": _pct(e, "otra_alza_pct", rg["otra_alza_pct"]),
        "resp": {}, "items": [], "aprox": aprox,
    }
    for k, cfg in R["opciones"].items():
        v = (e.get("respuestas") or {}).get(k)
        out["resp"][k] = v if isinstance(v, str) and v in cfg["opciones"] else None
    conf = e.get("productos_confirmados") is True
    generico = leer_plantillas()["faltas"]["producto_generico"]
    for k, p in enumerate(e.get("productos") or [], 1):
        usd = _monto(p, "costo_usd", rg["costo_usd"])
        real = producto_valido(p.get("nombre"))
        out["items"].append({
            "real": real,
            # el nombre sale tal cual solo si el dueño dijo «sí» cuando se lo leyeron; si no, «Producto 1», «Producto 2»…
            "nombre": real if conf else generico.format(n=k),
            "precio": _monto(p, "precio_bs", rg["precio_bs"]),
            "costo_bs": _monto(p, "costo_bs", rg["costo_bs"]),
            "costo_usd": usd,
            "parte": _pct(p, "parte_dolar_pct", rg["parte_dolar_pct"]),
        })
    return out


# --- La cuenta (references/reglas.md, «La cuenta») ------------------------------------------------------------------------
def _q2(d: Decimal) -> Decimal:
    """Dos decimales, mitad hacia arriba, limpiando antes el ruido (igual que ROUND(ROUND(x,9),2) en el Excel)."""
    return d.quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calcular_item(P: float, c0: float, p: float, dc: float | None, dr: float | None, o: float, R: dict,
                  usd: float | None = None) -> dict:
    """Todas las cifras de un producto con todos sus datos. p y o van como fracción (0 a 1).
    La cuenta va con la cifra exacta: lo que cuesta reponer NO se redondea (con productos de centavos, 0,1955 no es 0,20).
    Solo se redondean los precios que el dueño va a poner (el nuevo y el de esta semana); lo demás se redondea al imprimir."""
    u = R["umbrales"]
    P_, dc_, dr_ = _dec(P), (_dec(dc) if dc is not None else None), (_dec(dr) if dr is not None else None)
    if usd is not None:
        c0_ = _dec(usd) * dc_
        c1_ = _dec(usd) * dr_
        p_ = Decimal(1)
        D_, O_ = _dec(usd) * (dr_ - dc_), Decimal(0)
    else:
        c0_, p_, o_ = _dec(c0), _dec(p), _dec(o)
        r_ = (dr_ / dc_) if p_ > 0 else Decimal(1)
        c1_ = c0_ * ((1 - p_) * (1 + (o_ if p_ < 1 else 0)) + p_ * r_)
        D_ = c0_ * p_ * ((dr_ / dc_) - 1) if p_ > 0 else Decimal(0)
        O_ = c0_ * (1 - p_) * o_ if p_ < 1 else Decimal(0)
    c1_ = c1_.quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP)  # solo limpia el ruido de la división (igual que ROUND(…,9) en el Excel)
    f = lambda x: float(x.quantize(Decimal("1e-12")))  # noqa: E731
    d = {"P": P, "c0": f(c0_), "c1": f(c1_), "p": float(p_), "D": f(D_), "T": f(D_ + O_)}
    if P_ <= c0_:
        d.update(estado="sin_ganancia")
        return d
    a = c1_ / c0_ - 1
    d["a"] = f(a)
    P1 = _q2(P_ * c1_ / c0_)
    cubre = P_ > c1_  # el precio de hoy ya cubre lo que cuesta reponer
    # «no hace falta subir» solo si el precio de hoy ya cubre lo que cuesta reponer Y el aumento es chico (menos de 3 %) o no llega a
    # un centavo; si no cubre, sube aunque el alza sea chica (reglas.md, «La cuenta»)
    chico = a.quantize(Decimal("1e-9"), rounding=ROUND_HALF_UP) * 100 < _dec(u["sin_alza_pct"])
    if cubre and (chico or P1 <= P_):
        d.update(estado="sin_alza", P1=P, x=None, x_sin_tope=False, centavo=not chico)
        return d
    if not cubre and P1 <= P_:  # el redondeo a centavos no mueve el precio y no cubre: sube un centavo
        P1 = _q2(P_ + Decimal("0.01"))
    d.update(estado="ok", P1=float(P1))
    if P_ - c1_ > 0:
        d["x"], d["x_sin_tope"] = float((P1 - P_) / (P1 - c1_)), False
    else:
        d["x"], d["x_sin_tope"] = None, True
    return d


def color_item(d: dict, riesgo: int | None, R: dict) -> tuple[str, list[str]]:
    """El color de un producto con estado «ok», y los motivos que lo empujan (de las plantillas)."""
    u = R["umbrales"]
    motivos = []
    if riesgo is None:
        base = "verde"
    else:
        base = "verde" if riesgo <= u["riesgo_verde_max"] else "amarillo" if riesgo <= u["riesgo_amarillo_max"] else "rojo"
    nivel = PESO[base]
    if round(d["a"] * 100, 9) >= u["alza_grande_pct"]:
        nivel = max(nivel, 1)
        motivos.append("alza_grande")
    if d["x"] is not None and round(d["x"] * 100, 9) < u["colchon_chico_pct"]:
        nivel = min(nivel + 1, 2)
        motivos.append("colchon_chico")
    return ["verde", "amarillo", "rojo"][nivel], motivos


def evaluar(e: dict, R: dict | None = None) -> dict:
    """Cuentas, estados y colores, solo con lo que dijo el dueño."""
    R = R or leer_reglas()
    fallas = revisar_forma(e)
    if fallas:
        raise SystemExit("No armo el PDF: el JSON no pasa la compuerta (references/entrega.md).\n- " + "\n- ".join(fallas))
    L = leer_entrada(e, R)
    datos = R["datos"]
    dc, dr, otra = L["dc"], L["dr"], L["otra"]
    # lo global que hace falta, según lo que dijo de cada producto
    usa_dolar = any((it["parte"][0] == "ok" and it["parte"][1] > 0) or it["costo_usd"][0] != "falta" for it in L["items"])
    usa_otra = any(it["costo_usd"][0] == "falta" and (it["parte"][0] != "ok" or it["parte"][1] < 100) for it in L["items"])
    glob_faltan = []  # (clave, tipo)
    if usa_dolar:
        for clave, est in (("dolar_compra", dc), ("dolar_repone", dr)):
            if est[0] != "ok":
                glob_faltan.append((clave, est[0]))
    if usa_otra and otra[0] != "ok":
        glob_faltan.append(("otra_alza", otra[0]))
    riesgo_faltan = [k for k, v in L["resp"].items() if v is None]
    riesgo = None if riesgo_faltan else sum(R["opciones"][k]["opciones"][v][1] for k, v in L["resp"].items())
    items = []
    for it in L["items"]:
        r = {"nombre": it["nombre"], "faltan": [], "aprox": [], "modo": "usd" if it["costo_usd"][0] != "falta" else "bs"}
        ap = lambda campo: f"{it['real']}|{campo}" in L["aprox"]
        if it["precio"][0] != "ok":
            r["faltan"].append(("precio_bs", it["precio"][0]))
        elif ap("precio"):
            r["aprox"].append("precio")
        if r["modo"] == "usd":
            if it["costo_usd"][0] != "ok":
                r["faltan"].append(("costo_usd", it["costo_usd"][0]))
            if it["parte"][0] == "ok" and it["parte"][1] != 100:
                r["conflicto"] = "la parte del dólar es 100 si el costo está en dólares"
        else:
            if it["costo_bs"][0] != "ok":
                r["faltan"].append(("costo", it["costo_bs"][0] if it["costo_bs"][0] != "falta" else "falta"))
            if it["parte"][0] != "ok":
                r["faltan"].append(("parte_dolar_pct", it["parte"][0]))
        if r["modo"] == "usd" or (it["parte"][0] == "ok" and it["parte"][1] > 0):
            r["faltan"] += [(c, tipo) for c, tipo in glob_faltan if c.startswith("dolar")]
        if r["modo"] == "bs" and it["parte"][0] == "ok" and it["parte"][1] < 100 and ("otra_alza", otra[0]) in glob_faltan:
            r["faltan"].append(("otra_alza", otra[0]))
        if r["modo"] == "bs" and it["costo_bs"][0] == "ok" and ap("costo"):
            r["aprox"].append("costo")
        if r["modo"] == "usd" and it["costo_usd"][0] == "ok" and ap("costo"):
            r["aprox"].append("costo")
        if r["modo"] == "bs" and it["parte"][0] == "ok" and ap("parte"):
            r["aprox"].append("parte")
        # Qué cifras impresas vienen de algo aproximado (regla de fuego: salen «cerca de»). El precio y el costo de la última vez
        # solo dependen de lo suyo; todo lo calculado depende de cada dato que entra en la cuenta de ese producto.
        g = lambda clave: clave in L["aprox"]
        iu_d = r["modo"] == "usd" or (it["parte"][0] == "ok" and it["parte"][1] > 0)
        iu_o = r["modo"] == "bs" and (it["parte"][0] != "ok" or it["parte"][1] < 100)
        a_precio = "precio" in r["aprox"]
        a_costo = "costo" in r["aprox"] or (r["modo"] == "usd" and g("dolar_compra"))  # en dólares, lo que te costó es USD × el dólar de compra
        a_calc = (a_precio or "costo" in r["aprox"] or "parte" in r["aprox"] or (iu_d and (g("dolar_compra") or g("dolar_repone")))
                  or (iu_o and g("otra_alza")))
        r["ap"] = {"P": a_precio, "c0": a_costo, "calc": a_calc}
        if r["faltan"]:
            r["estado"], r["color"] = "sin_dato", None
        else:
            p = 1.0 if r["modo"] == "usd" else it["parte"][1] / 100
            c0 = it["costo_usd"][1] if r["modo"] == "usd" else it["costo_bs"][1]
            o = (otra[1] / 100) if otra[0] == "ok" else 0.0
            r.update(calcular_item(it["precio"][1], c0, p, dc[1] if dc[0] == "ok" else None,
                                   dr[1] if dr[0] == "ok" else None, o, R,
                                   usd=it["costo_usd"][1] if r["modo"] == "usd" else None))
            if r["estado"] == "sin_ganancia":
                r["color"], r["motivos"] = "rojo", ["sin_ganancia"]
            elif r["estado"] == "sin_alza":
                r["color"], r["motivos"] = "verde", []
            else:
                r["color"], r["motivos"] = color_item(r, riesgo, R)
                if riesgo is None:
                    if PESO[r["color"]] < 1:
                        r["color"] = "amarillo"
                f = R["tramos"][r["color"]] / 100
                r["f"] = f
                r["Pt"] = r2(r["P"] + (r["P1"] - r["P"]) * f)
                # el tope de ventas que puede perder, al precio que se le pide poner esta semana
                r["xt"] = None if r["x_sin_tope"] else (0.0 if r["Pt"] <= r["P"] else (r["Pt"] - r["P"]) / (r["Pt"] - r["c1"]))
            if r["estado"] == "sin_alza":
                r["f"], r["Pt"] = 1.0, r["P"]
        items.append(r)
    con_color = [i for i in items if i["color"]]
    general, titulo_clave = "no_se_puede_evaluar", None
    if con_color:
        general = max((i["color"] for i in con_color), key=PESO.get)
        necesitan = [i for i in con_color if i["estado"] == "ok"]
        if necesitan:
            titulo_clave = general
        else:
            titulo_clave = "sin_ganancia" if any(i["estado"] == "sin_ganancia" for i in con_color) else "verde_sin_alza"
    # el título de «no subas todo de golpe» solo si algún producto que sube sale en rojo; si el rojo viene solo de un
    # producto sin ganancia, el título lo dice
    titulo_txt = titulo_clave
    if titulo_clave == "rojo" and not any(i["estado"] == "ok" and i["color"] == "rojo" for i in con_color):
        titulo_txt = "con_sin_ganancia"
    # el dólar en el aumento de la lista (una unidad de cada producto)
    ev_ok = [i for i in items if i["estado"] in ("ok", "sin_alza")]
    D = sum(i["D"] for i in ev_ok)
    T = sum(i["T"] for i in ev_ok)
    usa_d = any(i.get("p", 0) > 0 for i in ev_ok)
    peso, peso_estado = None, "ninguno"
    if usa_d:
        if D <= 0:
            peso_estado = "no"        # el dólar de reposición no es más alto: no empuja el costo
        elif T <= 0:
            peso_estado = "compensa"  # el dólar sube el costo, pero lo demás bajó y lo compensa: no hay un peso que dar
        else:
            peso, peso_estado = min(D / T, 1.0), "ok"
    return {"items": items, "general": general, "titulo": titulo_clave, "riesgo": riesgo, "riesgo_faltan": riesgo_faltan,
            "resp": L["resp"], "dc": dc, "dr": dr, "otra": otra, "glob_faltan": glob_faltan, "usa_dolar": usa_dolar,
            "usa_otra": usa_otra, "titulo_txt": titulo_txt, "peso": peso, "peso_estado": peso_estado, "usa_d": usa_d, "D": D, "T": T, "aprox": L["aprox"],
            "ap_peso": any(i["ap"]["calc"] for i in ev_ok)}


# --- Lo que escribe el script (plantillas de references/reglas.md) ---------------------------------------------------------
def perfil_del_dueno(e: dict) -> dict:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    return {"rubro": rubro_valido(p.get("rubro")), "ciudad": ciudad_valida(p.get("ciudad")), "quien": quien_valido(p.get("quien"))}


def resumen_del_script(e: dict, ev: dict, P: dict) -> str:
    p = perfil_del_dueno(e)
    S = P["resumen"]
    rubro = p["rubro"] if e.get("rubro_confirmado") is True else None  # el rubro es texto del dueño: solo si lo confirmó
    if rubro and p["ciudad"]:
        frase = S["completo"].format(rubro=rubro, ciudad=p["ciudad"])
    elif rubro:
        frase = S["solo_rubro"].format(rubro=rubro)
    elif p["ciudad"]:
        frase = S["solo_ciudad"].format(ciudad=p["ciudad"])
    else:
        frase = S["ninguno"]
    if p["quien"]:
        frase += " " + S["quien"].format(quien=p["quien"])
    n = len(ev["items"])
    if n:
        frase += " " + (P["resumen_n_uno"] if n == 1 else P["resumen_n"].format(n=n))
    return frase


def _dato_falta(clave: str, R: dict) -> tuple[str, str]:
    d = R["datos"]
    clave = {"precio_bs": "precio_bs"}.get(clave, clave)
    return tuple(d[clave])  # (dato, como)


RANGO_DE = {"costo": "costo_bs", "costo_usd": "costo_usd", "parte_dolar_pct": "parte_dolar_pct", "dolar_compra": "dolar", "dolar_repone": "dolar", "otra_alza": "otra_alza_pct"}


def _msg_falta(clave: str, tipo: str, R: dict, P: dict | None = None) -> str:
    F = (P or leer_plantillas())["faltas"]
    dato = _dato_falta(clave, R)[0]
    kw = {"dato": dato}
    if tipo == "rango":
        lo, hi = R["rangos"][RANGO_DE.get(clave, "precio_bs")]
        kw.update(lo=dicho(lo), hi=dicho(hi))
    return F.get(tipo, F["no_numero"]).format(**kw)


def _motivos_txt(i: dict, ev: dict, R: dict, P: dict) -> list[str]:
    u = R["umbrales"]
    out = []
    for m in i.get("motivos", []):
        out.append(P["motivos"][m].format(alza_grande=pct(u["alza_grande_pct"]))
                   if m == "alza_grande" else P["motivos"][m])
    return out


def cerca(P: dict, x: str, aprox: bool) -> str:
    """Regla de fuego: una cifra que viene de algo aproximado sale «cerca de …» (la frase vive en reglas.md, «aprox_marca»)."""
    return P["aprox_marca"].format(x=x) if aprox else x


def _c0(i: dict, P: dict | None = None) -> str:
    """Lo que le costó, tal como lo dijo si lo dijo en bolivianos; si lo dijo en dólares, el cálculo en bolivianos."""
    t = bsd(i["c0"]) if i["modo"] == "bs" else bsk(i["c0"], decimales_cuenta(i) if i.get("a") is not None else 2)
    return cerca(P or leer_plantillas(), t, i["ap"]["c0"])


def dolar_pesa(i: dict, R: dict) -> bool:
    """El dólar explica una parte material del aumento de este producto (reglas.md, «Peso del dólar»)."""
    return i.get("T", 0) > 0 and i.get("D", 0) > 0 and i["D"] / i["T"] * 100 >= R["umbrales"]["dolar_material_pct"]


def _nota_item(i: dict, ev: dict, R: dict, P: dict) -> str:
    T = P["item"]
    if i["estado"] == "sin_dato":
        return "\n".join(_msg_falta(c, t, R, P) + "." for c, t in i["faltan"])
    ap = i["ap"]
    k = lambda x, f: cerca(P, x, f)  # noqa: E731
    cal = lambda x: k(x, ap["calc"])  # noqa: E731  (lo calculado con algo aproximado)
    L = []
    if i["estado"] == "sin_ganancia":
        L.append(T["sin_ganancia"].format(P=k(bsd(i["P"]), ap["P"]), c0=_c0(i, P)))
    elif i["estado"] == "sin_alza":
        clave = ("sin_alza_centavo" if i.get("centavo") else "sin_alza_baja" if i["c1"] < i["c0"] else
                 "sin_alza_igual" if i["c1"] == i["c0"] else "sin_alza")
        L.append(T[clave].format(c1=cal(bsk(i["c1"], decimales_cuenta(i))), c0=_c0(i, P), a=cal(pct(i["a"] * 100))))
    else:
        r_precio = (i["P1"] / i["P"] - 1) * 100  # el precio va en centavos enteros: con precios chicos sube más (o menos) que el costo
        L.append(T["sube_centavos" if abs(r_precio - i["a"] * 100) > 1 else "sube"].format(
            a=cal(pct(i["a"] * 100)), P=k(bsd(i["P"]), ap["P"]), P1=cal(bs(i["P1"])), r=cal(pct(r_precio))))
        L.append(T["costo"].format(c1=cal(bsk(i["c1"], decimales_cuenta(i))), c0=_c0(i, P)))
        if i["x_sin_tope"]:
            L.append(T["sin_tope"])
        elif i["f"] >= 1:
            L.append(T["perder"].format(x=cal(pct(i["x"] * 100))))
        elif i["Pt"] <= i["P"]:
            L.append(T["perder_tramo_igual"].format(x=cal(pct(i["x"] * 100))))
        else:
            L.append(T["perder_tramo"].format(xt=cal(pct(i["xt"] * 100)), x=cal(pct(i["x"] * 100))))
        if i["p"] > 0:
            if i["D"] > 0 and i["T"] > 0:
                w = min(i["D"] / i["T"], 1.0)
                L.append(T["peso_todo"] if w >= 0.9995 else T["peso"].format(peso=cal(pct(w * 100))))
            elif i["D"] > 0:
                L.append(T["peso_compensa"])
            else:
                L.append(T["peso_no"])
        real = (i["Pt"] - i["P"]) / (i["P1"] - i["P"]) * 100 if i["P1"] > i["P"] else 0.0  # la parte del aumento que de verdad se pone, en centavos enteros
        clave_sem = ("semana" if i["f"] >= 1 else "semana_igual" if i["Pt"] <= i["P"] else
                     "semana_tramo_centavos" if abs(real - i["f"] * 100) > 10 else "semana_tramo")
        L.append(T[clave_sem].format(Pt=cal(bs(i["Pt"])), f=pct(i["f"] * 100), r=pct(real)))
        if i["Pt"] < i["c1"]:  # el primer tramo no cambia de tamaño; si no alcanza para reponer, se dice (tuGerente, por confirmar)
            L.append(T["tramo_no_cubre"])
    if i["aprox"]:
        L.append(T["aprox"].format(campos=_lista([T["campos"][c] for c in i["aprox"]])))
    return "\n".join(L)


def _lista_motivos(items: list[dict], ev: dict, R: dict, P: dict) -> str:
    partes = []
    for i in items:
        m = _motivos_txt(i, ev, R, P)
        partes.append(i["nombre"] + (f" ({', '.join(m)})" if m else ""))
    return _lista(partes)


def mensaje_clientes(ev: dict, P: dict, conf: bool = True, R: dict | None = None) -> str | None:
    # solo se anuncia un ajuste si el precio de esta semana cambia de verdad
    suben = [i for i in ev["items"] if i["estado"] == "ok" and i["Pt"] > i["P"]]
    if not suben:
        return None
    M = P["mensaje"]
    if not conf:
        return None
    con_dolar = any(dolar_pesa(i, R or leer_reglas()) for i in suben)
    uno = len(suben) == 1
    clave = ("intro_uno" if uno else "intro") + ("_dolar" if con_dolar else "")
    lineas = [M[clave]]
    lineas += [M["linea"].format(nombre=i["nombre"], Pt=cerca(P, bs(i["Pt"]), i["ap"]["calc"]),
                                 P=cerca(P, bsd(i["P"]), i["ap"]["P"])) for i in suben]
    lineas.append(M["cierre"])
    return "\n".join(lineas)


def frases_del_script(e: dict, ev: dict, R: dict, P: dict) -> dict:
    cliente = e.get("ya_es_cliente") is True
    items = ev["items"]
    V, D_, PP = P["veredicto"], P["detalle"], P["primer_paso"]
    u = R["umbrales"]
    dias = u["dias_prueba"]
    notas = [_nota_item(i, ev, R, P) for i in items]
    conf = e.get("productos_confirmados") is True
    veredicto = detalle = primer = cierre = None
    if ev["general"] != "no_se_puede_evaluar":
        tot = len(items)
        n = len([i for i in items if i["estado"] == "ok"])
        con_dolar = V["con_dolar"] if any(i["estado"] == "ok" and dolar_pesa(i, R) for i in items) else ""
        sg = [i["nombre"] for i in items if i["estado"] == "sin_ganancia"]
        sa = [i["nombre"] for i in items if i["estado"] == "sin_alza"]
        partes = []
        if n == 0 and sg:
            partes.append(V["solo_perdida"].format(lista=_lista(sg)))
            if sa:
                partes.append(V["sin_alza"].format(lista=_lista(sa)))
        else:
            if n == 0:
                partes.append(V["ninguno_uno"] if tot == 1 else V["ninguno"])
            elif tot == 1:
                partes.append(V["necesita_uno"].format(con_dolar=con_dolar))
            elif n == 1:
                partes.append(V["necesita_n"].format(con_dolar=con_dolar, t=tot))
            elif n == tot:
                partes.append(V["necesitan_todos"].format(con_dolar=con_dolar, t=tot))
            else:
                partes.append(V["necesitan"].format(con_dolar=con_dolar, n=n, t=tot))
            for color, clave in (("verde", "verdes"), ("amarillo", "amarillos"), ("rojo", "rojos")):
                sel = [i for i in items if i["estado"] == "ok" and i["color"] == color]
                if sel:
                    partes.append(V[clave].format(lista=_lista_motivos(sel, ev, R, P) if color != "verde" else _lista([i["nombre"] for i in sel])))
            if sg:
                partes.append(V["sin_ganancia"].format(lista=_lista(sg)))
            if sa and n > 0:
                partes.append(V["sin_alza"].format(lista=_lista(sa)))
        rev = [i["nombre"] for i in items if i["estado"] == "sin_dato" and all(t_ == "falta" for _, t_ in i["faltan"])]
        rev_cifra = [i["nombre"] for i in items if i["estado"] == "sin_dato" and any(t_ != "falta" for _, t_ in i["faltan"])]
        if rev:
            partes.append(V["revisar"].format(lista=_lista(rev)))
        if rev_cifra:
            partes.append(V["revisar_cifra"].format(lista=_lista(rev_cifra)))
        if ev["riesgo_faltan"] and n > 0:
            hay_rojo = ev["general"] == "rojo"  # el color ya no depende de lo que falta: no se dice que «no pasa de amarillo»
            partes.append(V["riesgo_falta" if hay_rojo else "riesgo_falta_tope"].format(
                lista=_lista([R["opciones"][k]["dato"] for k in ev["riesgo_faltan"]])))
        veredicto = " ".join(partes)
        # debajo del recuadro
        det = []
        if ev["usa_d"]:
            if ev["peso_estado"] == "no":
                det.append(D_["peso_no"])
            elif ev["peso_estado"] == "compensa":
                det.append(D_["peso_compensa"])
            elif ev["peso"] >= 0.9995:
                det.append(D_["peso_todo"])
            else:
                det.append(D_["peso"].format(peso=cerca(P, pct(ev["peso"] * 100), ev["ap_peso"])))
        if n:
            frases = [R["opciones"][k]["opciones"][v][2] for k, v in ev["resp"].items() if v and R["opciones"][k]["opciones"][v][2]]
            if frases:
                det.append(D_["riesgo"].format(lista=_lista(frases)))
            elif not ev["riesgo_faltan"]:
                det.append(D_["riesgo_bajo" if all(i["color"] == "verde" for i in items if i["estado"] == "ok") else "riesgo_bajo_aumento"])
            if any(i["estado"] == "ok" and i["color"] != "verde" for i in items):
                det.append(D_["tramos"].format(t_amarillo=pct(R["tramos"]["amarillo"]), t_rojo=pct(R["tramos"]["rojo"]), dias=dias))
        detalle = "\n\n".join(det) or None
        msg = mensaje_clientes(ev, P, conf, R)
        # primer paso
        if n == 0 and sg:
            primer = PP["solo_perdida"].format(lista=_lista(sg))
        elif n == 0:
            primer = PP["sin_alza"].format(y_dolar=PP["y_dolar"] if ev["usa_d"] else "")
        else:
            hay_tope = any(i["estado"] == "ok" and not i["x_sin_tope"] for i in items)
            base = (PP["base_cliente"] if cliente else PP["base"]).format(
                avisa=PP["avisa"] if msg else "", dias=dias, regla=PP["regla_perder"] if hay_tope else "")
            con_tramo = [i for i in items if i["estado"] == "ok" and i["f"] < 1]
            rojos_t = [i for i in con_tramo if i["color"] == "rojo"]
            otros_t = [i for i in con_tramo if i["color"] != "rojo"]
            if rojos_t:  # en rojo no se sube todo de golpe después: otro tramo igual y se vuelve a mirar
                base += " " + PP["tramos_rojo"].format(dias=dias)
            if otros_t:
                base += " " + PP["tramos" if not rojos_t else "tramos_otros"].format(dias=dias)
            sin_mover = [i["nombre"] for i in con_tramo if i["Pt"] <= i["P"]]
            if sin_mover:  # el primer tramo redondea a cero centavos: el precio de esta semana es el de hoy
                base += " " + PP["tramo_cero"].format(lista=_lista(sin_mover))
            primer = base
        if sg and n > 0:
            primer += " " + PP["sin_ganancia" if len(sg) > 1 else "sin_ganancia_uno"].format(lista=_lista(sg))
        if msg:
            primer += "\n\n" + P["mensaje"]["titulo"] + "\n" + msg
        elif n > 0 and not conf:
            primer += "\n\n" + P["mensaje"]["sin_nombres"]
        cierre = P["cierre"][ev["titulo"]]
        if ev["titulo_txt"] == "con_sin_ganancia":
            cierre = P["cierre"]["sin_ganancia"]
        elif ev["titulo"] == "rojo":
            cierre = (P["cierre"]["rojo_falta"].format(lista=_lista([R["opciones"][k]["dato"] for k in ev["riesgo_faltan"]]))
                      if ev["riesgo_faltan"] else cierre.format(dias=dias))
    if ev["glob_faltan"]:
        cierre = None  # el Excel, con una cifra de arriba sin dato, no trae cierre: el PDF tampoco
    return {"notas": notas, "veredicto": veredicto, "detalle": detalle, "primer_paso": primer, "cierre": cierre}


def primer_paso_sin_veredicto(ev: dict, R: dict, P: dict) -> str:
    """Un renglón por dato que falta: cómo conseguirlo (o por qué no se pudo leer). Lo escribe el script, no la IA.
    Un dato que falta en varios productos sale una sola vez, con los nombres juntos."""
    S, F = P["sin_veredicto"], P["faltas"]
    lineas, orden, quien = [], [], {}
    if not ev["items"]:
        lineas.append(F["sin_productos"])
    for i in ev["items"]:
        for c, t_ in i["faltan"]:
            k = (c, t_)
            if k not in quien:
                quien[k] = []
                orden.append(k)
            if not (c.startswith("dolar") or c == "otra_alza"):
                quien[k].append(i["nombre"])
    for c, t_ in orden:
        dato, como = _dato_falta(c, R)
        texto_ = como if t_ == "falta" else _msg_falta(c, t_, R, P)
        sujeto = _lista(quien[(c, t_)]) if quien[(c, t_)] else dato[:1].upper() + dato[1:]
        lineas.append(F["renglon"].format(etiqueta=sujeto, dato=dato, como=texto_) if quien[(c, t_)]
                      else f"{sujeto}: {texto_}")
    for k in ev["riesgo_faltan"]:
        cfg = R["opciones"][k]
        lineas.append(F["renglon"].format(etiqueta=cfg["etiqueta"], dato=cfg["dato"], como=cfg["como"]))
    return S["intro"] + "\n" + "\n".join(lineas) + "\n" + S["cierre"]


# --- El PDF --------------------------------------------------------------------------------------------------------
def cargar_molde(nombre: str = "molde_pdf"):
    """Busca el molde: primero junto al skill (copia para publicar), después en pdf/ o excel/ del repo."""
    carpeta = "pdf" if nombre == "molde_pdf" else "excel"
    candidatos = [AQUI / "molde" / f"{nombre}.py"] + [p / carpeta / f"{nombre}.py" for p in RAIZ_SKILL.parents]
    for c in candidatos:
        if c.exists():
            spec = importlib.util.spec_from_file_location(nombre, c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[nombre] = mod
            spec.loader.exec_module(mod)
            return mod
    return None


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA al JSON del molde. Las cuentas, los colores y TODO el texto son del script."""
    R, P = leer_reglas(), leer_plantillas()
    ev = evaluar(e, R)
    hoy = hoy or dt.date.today()
    general = ev["general"]
    con_veredicto = general != "no_se_puede_evaluar"
    fr = frases_del_script(e, ev, R, P)
    if con_veredicto:
        v = {"semaforo": general, "titulo": P["titulos"][ev["titulo_txt"]], "texto": fr["veredicto"]}
        if fr["detalle"]:
            v["detalle"] = fr["detalle"]
    else:
        v = {"semaforo": general, "titulo": P["sin_veredicto"]["titulo"], "texto": P["sin_veredicto"]["texto"]}
    numeros = []
    F = P["fila"]
    ap = ev["aprox"]

    def _glob(clave, estado, aprox_clave):
        et, nota = F[clave]
        if estado[0] == "ok":
            v_txt = cerca(P, bs3(estado[1]), aprox_clave in ap)  # el dólar tal como lo dijo el dueño, no redondeado a 2 decimales
            numeros.append({"etiqueta": et, "valor": v_txt, "nota": nota.format(v=v_txt) + (F["aprox"] if aprox_clave in ap else ""),
                            "requerido": False})
        else:
            numeros.append({"etiqueta": et, "valor": None, "requerido": False, "nota": _msg_falta(clave, estado[0], R)})
    if ev["usa_dolar"]:
        _glob("dolar_compra", ev["dc"], "dolar_compra")
        _glob("dolar_repone", ev["dr"], "dolar_repone")
    if ev["usa_otra"]:
        est = ev["otra"]
        if est[0] == "ok":
            if est[1] == 0:
                et, nota = F["otra_alza_cero"]
                numeros.append({"etiqueta": et, "valor": cerca(P, "0 %", "otra_alza" in ap), "nota": nota + (F["aprox"] if "otra_alza" in ap else ""), "requerido": False})
            elif est[1] < 0:
                et, nota = F["otra_alza_baja"]
                numeros.append({"etiqueta": et, "valor": cerca(P, pctd(est[1]), "otra_alza" in ap), "nota": nota.format(v=cerca(P, pctd(-est[1]), "otra_alza" in ap)) + (F["aprox"] if "otra_alza" in ap else ""), "requerido": False})
            else:
                et, nota = F["otra_alza"]
                numeros.append({"etiqueta": et, "valor": cerca(P, pctd(est[1]), "otra_alza" in ap), "nota": nota.format(v=cerca(P, pctd(est[1]), "otra_alza" in ap)) + (F["aprox"] if "otra_alza" in ap else ""), "requerido": False})
        else:
            numeros.append({"etiqueta": F["otra_alza"][0], "valor": None, "requerido": False, "nota": _msg_falta("otra_alza", est[0], R)})
    for i, nota in zip(ev["items"], fr["notas"]):
        if i["color"]:
            numeros.append({"etiqueta": i["nombre"], "valor": NOMBRE_COLOR[i["color"]], "nota": nota, "requerido": False})
        else:
            numeros.append({"etiqueta": i["nombre"], "valor": None, "nota": nota, "requerido": False})
    for k, cfg in R["opciones"].items():
        v_ = ev["resp"][k]
        if v_:
            numeros.append({"etiqueta": cfg["etiqueta"], "valor": cfg["opciones"][v_][0], "nota": "Lo que dijiste", "requerido": False})
        else:
            numeros.append({"etiqueta": cfg["etiqueta"], "valor": None, "requerido": False, "nota": _msg_falta_opcion(cfg)})
    secciones = dict(SECCIONES)
    if not con_veredicto:
        secciones["primer_paso"] = "4. Tus primeros pasos"
    oferta = leer_ofertas().get("precios", {})
    return {
        "skill": SKILL, "titulo_skill": TITULO, "canal": e.get("canal") or "claude",
        "pagado": e.get("ya_es_cliente") is True,  # a quien ya es cliente no se le ofrece nada (docs/upselling.md)
        "negocio": nombre_valido(e.get("negocio")) if e.get("nombre_confirmado") is True else None,
        "juntar_final": True, "titulos_con_texto": True, "formato_listas": True, "compacto": True,
        "fecha": f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}",
        "decision": {"pregunta": TITULO, "resumen": resumen_del_script(e, ev, P)},
        "secciones": secciones, "ocultar_pregunta": True, "falta_neutro": True, "leyenda": P["leyenda"],
        "valor_semaforo": True, "numeros": numeros, "veredicto": v,
        "primer_paso": fr["primer_paso"] if con_veredicto else primer_paso_sin_veredicto(ev, R, P),
        "cierre": fr["cierre"] if con_veredicto else None,
        "oferta": oferta if con_veredicto else {},
    }


def _msg_falta_opcion(cfg: dict) -> str:
    return f"Falta: {cfg['dato']}"


def texto(datos: dict, molde) -> str:
    """La versión en texto, mismo orden que el PDF (references/entrega.md)."""
    d = molde.normalizar(datos)
    sem = d["veredicto"]["semaforo"]
    P = leer_plantillas()
    sec = {**molde.SECCIONES, **datos.get("secciones", {})}
    out = [TITULO.upper(), f"Diagnóstico gratis de {molde.MARCA}" if not datos.get("pagado") else molde.MARCA, "",
           sec["decision"], d["decision"]["resumen"], "", sec["numeros"]]
    for n in d["numeros"]:
        out.append(f"- {n['etiqueta']}: {n['valor']}" + (f" ({n['nota'].replace(chr(10), ' ')})" if n["nota"] else ""))
    out += ["", "3. El veredicto", f"{molde.SEMAFOROS[sem][0].upper()}: {d['veredicto']['titulo']}",
            d["veredicto"]["texto"], f"({P['leyenda']})"]
    if d["veredicto"].get("detalle"):
        out += ["", d["veredicto"]["detalle"]]
    out += ["", sec.get("primer_paso", "4. Tu primer paso"), d["primer_paso"]]
    if d["con_veredicto"] and d["cierre"]:
        out += ["", d["cierre"]]
    if d["con_veredicto"] and not datos.get("pagado"):
        of = d["oferta"]
        out += ["", "5. Para llevarlo más lejos", of.get("titulo", ""), of.get("texto", ""),
                "Agenda tu demo gratuita: " + molde.url_agenda(datos["canal"], datos["skill"]).replace(
                    "utm_medium=skill-pdf", "utm_medium=skill-texto")]
    out += ["", molde.PIE_POR_DEFECTO["texto"]]
    return "\n".join(out) + "\n"


# --- El Excel de la lista nueva (excel/molde_excel.py) -----------------------------------------------------------------
def datos_excel(e: dict, hoy: dt.date | None = None) -> dict:
    """La lista de precios nueva con fórmulas. Las celdas amarillas son solo lo que dijo el dueño; lo demás se calcula
    con las mismas cuentas del PDF (redondeo a 2 decimales en las mismas celdas)."""
    R, P = leer_reglas(), leer_plantillas()
    ev = evaluar(e, R)
    L = leer_entrada(e, R)
    u = R["umbrales"]
    XL = leer_excel()
    sin_alza = u["sin_alza_pct"] / 100
    # con la columna de la parte del dólar siempre que algún producto no la dio: así el Excel dice «revisar» igual que el PDF
    layout_dolar = ev["usa_dolar"] or any(r["modo"] == "bs" and L_it["parte"][0] != "ok" for L_it, r in zip(L["items"], ev["items"]))
    H = XL["hoja"]
    EN, HE, VA = H["enc"], H["entradas"], H["valores"]
    DC, DR, OT = "{" + HE["dolar_compra"] + "}", "{" + HE["dolar_repone"] + "}", "{" + HE["otra_alza"] + "}"
    # regla de fuego: una celda con una cifra aproximada (o calculada con una) muestra «cerca de …» con su formato; el valor sigue siendo
    # un número, así que las fórmulas no cambian
    cd = lambda f, a: ('"' + P["aprox_marca"].format(x="") + '"' + f) if a else f  # noqa: E731  → "cerca de "0.00
    ap_g = ev["aprox"]
    entradas = []
    if ev["usa_dolar"]:  # el Excel pide el dólar solo si el PDF lo pide
        entradas.append((HE["dolar_compra"], ev["dc"][1] if ev["dc"][0] == "ok" else None, cd("0.00######", "dolar_compra" in ap_g)))
        entradas.append((HE["dolar_repone"], ev["dr"][1] if ev["dr"][0] == "ok" else None, cd("0.00######", "dolar_repone" in ap_g)))
    if ev["usa_otra"]:
        entradas.append((HE["otra_alza"], ev["otra"][1] / 100 if ev["otra"][0] == "ok" else None, cd("0.0######%", "otra_alza" in ap_g),
                         HE["otra_alza_nota"]))
    # porcentajes calculados: el mismo redondeo que el PDF (pct(): un decimal; a 0,05 o menos de un límite, los decimales justos),
    # celda por celda con `formatos`; el valor de la celda no se toca. Una columna con un solo formato mostraría de más o de menos.
    def _fmt_k(k: int) -> str:
        return "0." + "0" * k + "%"
    ok_ = [i for i in ev["items"] if i["estado"] in ("ok", "sin_alza")]
    f_aum = f_perd = f_perd_s = "0.0%"
    cols = [{"enc": EN["producto"], "ancho": 30, "entrada": True},
            {"enc": EN["precio"], "ancho": 14, "fmt": "#,##0.00######", "entrada": True},
            {"enc": EN["costo"], "ancho": 16, "fmt": "#,##0.00######", "entrada": True}]
    if layout_dolar:
        cols.append({"enc": EN["parte"], "ancho": 16, "fmt": "0.0######%", "entrada": True})
    cols += [{"enc": EN["reponer"], "ancho": 15, "fmt": "#,##0.00"},
             {"enc": EN["aumento"], "ancho": 13, "fmt": f_aum},
             {"enc": EN["nuevo"], "ancho": 14, "fmt": "#,##0.00"},
             {"enc": EN["semana"], "ancho": 16, "fmt": "#,##0.00"},
             {"enc": EN["perder"], "ancho": 16, "fmt": f_perd},
             {"enc": EN["perder_semana"], "ancho": 18, "fmt": f_perd_s},
             {"enc": EN["aviso"], "ancho": 70}]
    # columnas: A producto, B precio, C costo, [D parte], luego E.. (con dólar) o D.. (sin dólar)
    cE = "E" if layout_dolar else "D"
    cF, cG, cH, cI, cJ = (chr(ord(cE) + k) for k in range(1, 6))
    filas = []
    otra_ref = OT if ev["usa_otra"] else None
    formatos: dict = {}
    marcas: list = []
    for it, r in zip(L["items"], ev["items"]):
        nombre = r["nombre"]
        usd = it["costo_usd"]
        precio = it["precio"][1] if it["precio"][0] == "ok" else None
        if r["modo"] == "usd":
            costo = (f'=IF(COUNT({DC})=0,"revisar",ROUND({it["costo_usd"][1]!r}*{DC},9))' if usd[0] == "ok" else None)
            parte = "=1"
        else:
            costo = it["costo_bs"][1] if it["costo_bs"][0] == "ok" else None
            parte = it["parte"][1] / 100 if it["parte"][0] == "ok" else None
        # costo de reponer: la misma cuenta del script, fila por fila
        if r["modo"] == "usd":
            fE = (f'=IF(COUNT({DC},{DR})<2,"revisar",ROUND({usd[1]!r}*{DR},9))' if usd[0] == "ok"
                  else '="revisar"')
        else:
            o_ = f"(1+{otra_ref})" if otra_ref else "1"
            nO = f'IF(COUNT({otra_ref})<1,"revisar",' if otra_ref else "IF(FALSE,0,"
            if layout_dolar and not ev["usa_dolar"]:
                # nadie usa el dólar: la fila sin la parte del dólar dice «revisar»; con 0 % se calcula sin dólar
                fE = ('="revisar"' if it["parte"][0] != "ok" else
                      f'=IF(COUNT(C{{r}})<1,"revisar",{nO}ROUND(C{{r}}*{o_},9)))')
            elif layout_dolar:
                fE = (f'=IF(COUNT(C{{r}},D{{r}})<2,"revisar",IF(D{{r}}=0,{nO}ROUND(C{{r}}*{o_},9)),'
                      f'IF(COUNT({DC},{DR})<2,"revisar",IF(D{{r}}=1,ROUND(C{{r}}*{DR}/{DC},9),'
                      f'{nO}ROUND(C{{r}}*((1-D{{r}})*{o_}+D{{r}}*{DR}/{DC}),9))))))')
            else:
                fE = f'=IF(COUNT(C{{r}})<1,"revisar",{nO}ROUND(C{{r}}*{o_},9)))'
        # igual que el PDF: sin ganancia y «no sube» no muestran un aumento; lo que falta dice «revisar»
        sg_, ns_, st_ = VA["sin_ganancia"], VA["no_sube"], VA["sin_tope"]
        # centavos: mitad hacia arriba sobre la cifra limpia, igual que el PDF (el ROUND(x,2) de algunos motores lee 0,145 como 0,14)
        r2x = lambda x: f"ROUND(ROUND(ROUND({x},9)*100,9),0)/100"  # noqa: E731
        pn = r2x(f"B{{r}}*{cE}{{r}}/C{{r}}")
        fF = (f'=IF(COUNT(B{{r}},C{{r}})<2,"revisar",IF(B{{r}}<=C{{r}},"{sg_}",IF(ISTEXT({cE}{{r}}),"revisar",'
              f'IF(AND(B{{r}}>{cE}{{r}},OR(ROUND({cE}{{r}}/C{{r}}-1,9)<{sin_alza!r},{pn}<=B{{r}})),"{ns_}",{cE}{{r}}/C{{r}}-1))))')
        # el precio nuevo, en centavos; si el precio de hoy no cubre reponer y el redondeo no lo mueve, sube un centavo (igual que el PDF)
        fG = (f'=IF(ISTEXT({cF}{{r}}),IF({cF}{{r}}="{ns_}",B{{r}},{cF}{{r}}),IF(B{{r}}<={cE}{{r}},MAX({pn},{r2x(f"B{{r}}+0.01")}),{pn}))')
        # el PDF no muestra el costo de reponer de un producto sin ganancia: el Excel tampoco
        fE = f'=IF(AND(ISNUMBER(B{{r}}),ISNUMBER(C{{r}}),B{{r}}<=C{{r}}),"{sg_}",' + fE[1:] + ")"
        tramo = r.get("f", 1.0) if r.get("estado") in ("ok", "sin_alza") else 1.0
        fH = f'=IF(ISTEXT({cG}{{r}}),{cG}{{r}},{r2x(f"B{{r}}+({cG}{{r}}-B{{r}})*{tramo!r}")})'
        fI = (f'=IF(ISTEXT({cG}{{r}}),{cG}{{r}},IF({cG}{{r}}=B{{r}},"{ns_}",IF(B{{r}}-{cE}{{r}}<=0,"{st_}",'
              f'({cG}{{r}}-B{{r}})/({cG}{{r}}-{cE}{{r}}))))')
        fJ = (f'=IF(ISTEXT({cI}{{r}}),{cI}{{r}},IF({cH}{{r}}<=B{{r}},0,({cH}{{r}}-B{{r}})/({cH}{{r}}-{cE}{{r}})))')
        # el aviso del PDF (la misma frase de reglas.md), con fórmula: sigue siendo cierto si el dueño cambia las celdas amarillas
        fK = f'=IF(AND(ISNUMBER({cH}{{r}}),ISNUMBER({cE}{{r}}),{cH}{{r}}<{cE}{{r}}),"{P["item"]["tramo_no_cubre"]}","")'
        fila = [nombre, precio, costo] + ([parte] if layout_dolar else []) + [fE, fF, fG, fH, fI, fJ, fK]
        base_c = 3 + (1 if layout_dolar else 0)  # índice (desde 0) de «Costo de reponer»; aumento = +1, perder = +4, perder semana = +5
        # formato de cada celda: el de su columna (o el de porcentaje con sus decimales) y, si la cifra es aproximada o sale de una, «cerca de»
        a_p, a_c, a_k = r["ap"]["P"], r["ap"]["c0"], r["ap"]["calc"]
        # los decimales del costo de reponer (y de lo que te costó, si salió de dólares) son los mismos que imprime el PDF
        kc = decimales_cuenta(r) if r["estado"] in ("ok", "sin_alza") and r.get("a") is not None else 2
        f_cuenta = "#,##0." + "0" * kc
        fcel = {1: ("#,##0.00######", a_p), 2: (f_cuenta if r["modo"] == "usd" else "#,##0.00######", a_c)}
        if layout_dolar:
            fcel[3] = ("0.0######%", "parte" in r["aprox"])
        pct_ = lambda v_: _fmt_k(decimales_pct(v_ * 100)) if v_ is not None else "0.0%"  # noqa: E731
        fcel.update({base_c: (f_cuenta, a_k),
                     base_c + 1: (pct_(r["a"] if r["estado"] in ("ok", "sin_alza") else None), a_k),
                     base_c + 2: ("#,##0.00", a_k), base_c + 3: ("#,##0.00", a_k),
                     base_c + 4: (pct_(r["x"] if r["estado"] == "ok" else None), a_k),
                     base_c + 5: (pct_(r.get("xt") if r["estado"] == "ok" else None), a_k)})
        marcas.append((len(filas), fcel))
        filas.append(fila)
    # una columna con alguna cifra aproximada: su total (si lo hay) también lo es y las celdas exactas llevan su formato propio; el ancho
    # sube lo que ocupa «cerca de »
    aprox_col = {c_ for _, fc in marcas for c_, (_f, a_) in fc.items() if a_}
    for n_fila, fc in marcas:
        for c_, (f_, a_) in fc.items():
            if a_ or c_ in aprox_col or f_ != cols[c_].get("fmt"):
                formatos[(n_fila, c_)] = cd(f_, a_)
    for c_ in aprox_col:
        if cols[c_].get("fmt"):
            cols[c_]["fmt"] = cd(cols[c_]["fmt"], True)
        cols[c_]["ancho"] = cols[c_]["ancho"] + 10
    # los totales solo si todas las filas se pudieron calcular: si no, una suma mezclaría productos con y sin cálculo
    completo = all(i["estado"] in ("ok", "sin_alza") for i in ev["items"])
    totales = ({EN["precio"]: "suma", EN["costo"]: "suma", EN["reponer"]: "suma",
                EN["nuevo"]: "suma", EN["semana"]: "suma"} if completo else {})
    hoja = {"nombre": H["nombre"], "titulo": H["titulo"],
            "nota": XL["nota_hoja"] if ev["usa_dolar"] else XL["nota_hoja_sin_dolar"], "entradas": entradas, "columnas": cols, "filas": filas,
            "formatos": formatos, "totales": totales}
    of = leer_ofertas().get("precios", {})
    con_veredicto = ev["general"] != "no_se_puede_evaluar"
    fr = frases_del_script(e, ev, R, P)
    return {"skill": SKILL, "titulo": TITULO, "canal": e.get("canal") or "claude", "pagado": True,  # la oferta va solo en el PDF: el Excel lleva el pie de marca y nada más
            "pie": dict(cargar_molde().PIE_POR_DEFECTO) if cargar_molde() else None,
            "sin_veredicto": not con_veredicto, "cierre": fr["cierre"] if con_veredicto else None,
            "como_usar": {"pasos": XL["pasos"], "hasta_donde": [t for t in XL["hasta_donde"] if ev["usa_dolar"] or "dólar" not in t.lower()],
                          "cuando_conviene": None},
            "hojas": [hoja]}


# --- Cuentas, resumen y línea de comandos --------------------------------------------------------------------------------
def calcular_resumen(ev: dict, R: dict) -> dict:
    out = {"veredicto": ev["general"], "titulo": ev["titulo"], "riesgo": ev["riesgo"],
           "riesgo_sin_responder": ev["riesgo_faltan"], "peso_del_dolar_en_la_lista": ev["peso"], "productos": {}}
    for i in ev["items"]:
        d = {"estado": i["estado"], "color": i["color"] or "no se puede evaluar"}
        if i["estado"] != "sin_dato":
            d.update(costo_de_compra=i["c0"], costo_de_reponer=i["c1"])
        if i["estado"] in ("ok", "sin_alza"):
            d.update(aumento_pct=round(i["a"] * 100, 2), precio_nuevo=i["P1"], precio_esta_semana=i["Pt"])
        if i["estado"] == "ok":
            d.update(ventas_que_puede_perder_pct=None if i["x"] is None else round(i["x"] * 100, 2), motivos=i["motivos"])
        if i["faltan"]:
            d["falta"] = [c for c, _ in i["faltan"]]
        if i["ap"]["calc"] or i["ap"]["P"] or i["ap"]["c0"]:
            d["aproximado"] = True  # alguna cifra de este producto sale «cerca de» (viene de algo aproximado)
        out["productos"][i["nombre"]] = d
    return out


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    entrada = cargar_json(Path(argv[0]).read_text(encoding="utf-8"))
    if "--calcular" in argv:
        ev = evaluar(entrada, leer_reglas())
        print(json.dumps(calcular_resumen(ev, leer_reglas()), ensure_ascii=False, indent=2))
        print("Perfil que saldrá en el PDF:", json.dumps({**perfil_del_dueno(entrada), "negocio": nombre_valido(entrada.get("negocio"))},
                                                         ensure_ascii=False))
        return
    # un nombre del dueño que no pasa la forma no se imprime; se avisa en vez de callarlo
    perfil = entrada.get("perfil") if isinstance(entrada.get("perfil"), dict) else {}
    for campo, valor, valida in (("negocio", entrada.get("negocio"), nombre_valido), ("perfil.rubro", perfil.get("rubro"), rubro_valido),
                                 ("perfil.ciudad", perfil.get("ciudad"), ciudad_valida), ("perfil.quien", perfil.get("quien"), quien_valido)):
        if isinstance(valor, str) and valor.strip() and valida(valor) is None:
            print(f"Aviso: {campo} «{valor}» no pasa la forma y no sale en el PDF; si es un dato del dueño, pídele que lo escriba más simple.")
    molde = cargar_molde()
    if molde is None:
        sys.exit("No encuentro el molde del PDF (molde_pdf.py). Entrega la versión en texto (references/entrega.md).")
    datos = armar_datos(entrada)
    if "--solo-texto" in argv:
        print(texto(datos, molde))
        return
    salida = Path(argv[1])
    molde.generar_pdf(datos, salida)
    print("PDF:", salida)
    if "--texto" in argv:
        salida.with_suffix(".txt").write_text(texto(datos, molde), encoding="utf-8")
        print("Texto:", salida.with_suffix(".txt"))
    if "--excel" in argv:
        ruta = Path(argv[argv.index("--excel") + 1])
        mx = cargar_molde("molde_excel")
        if datos["veredicto"]["semaforo"] == "no_se_puede_evaluar":
            print("Sin veredicto no hay lista de precios: no armo el Excel. Entrega el PDF con cómo conseguir los datos que faltan.")
        elif mx is None:
            print("No encuentro el molde del Excel (molde_excel.py): entrego solo el PDF. Dile al dueño que el Excel no se pudo armar.")
        else:
            import warnings
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                mx.crear_libro(datos_excel(entrada), ruta)
            print("Excel:", ruta)


if __name__ == "__main__":
    main(sys.argv[1:])
