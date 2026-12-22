"""Lector único de cifras de tuGerente: lee lo que dijo el dueño (montos, cantidades, porcentajes, plazos) y devuelve el
valor y CÓMO se leyó, para que el skill decida. No imprime nada, no corrige y no adivina.

Regla de fuego (TELOS.md): ninguna cifra impresa que el dueño no dijo. Por eso:
- Lo que se puede leer de dos formas es «ambiguo» y no trae valor («12.50», «0,500», «12 50», «doce cincuenta», «0 mil»).
- Lo aproximado («unos 18 mil», «más o menos») trae su valor con `aproximado=True`; `exacto()` lo rechaza y `imprimir()`
  le pone «cerca de». «Treinta y tantos» o «18 mil y algo» no tienen cifra: son «ambiguo» con `aproximado=True` y `rango`.
- «no sé», vacío o None es «falta», nunca cero. Cero es solo lo que el dueño dijo cero («0», «cero», «nada»).
- Un multiplicador («se triplica», «el doble») no es una cifra: es «ambiguo» con `multiplicador`.

Convención boliviana: el punto separa miles y la coma decimales («18.000» = 18000, «12,50» = 12,5, «1.250,50» = 1250,5).

Sin dependencias (solo la biblioteca estándar): se copia junto al molde del PDF cuando se empaqueta un skill.
Uso y diseño: docs/lector-unico.md. Pruebas: `uv run comun/probar_cifras.py`.
"""
from __future__ import annotations

import datetime as _dt
import math
import re
import unicodedata
from dataclasses import dataclass, field
from fractions import Fraction

__all__ = ["Lectura", "leer_monto", "leer_cantidad", "leer_porcentaje", "leer_plazo", "leer_cifra", "leer_hora", "leer_fecha",
           "fmt_hora", "fmt_fecha", "cotejar",
           "numero_json", "es_aproximado", "buscar_multiplicadores", "cifras_en_frase", "fmt_numero", "fmt_bs", "fmt_usd",
           "fmt_pct", "MAXIMO"]

MAXIMO = 10 ** 12  # un monto mayor no se lee (ni un entero gigante ni 1e300)

# Estados posibles de una lectura
OK, AMBIGUO, ILEGIBLE, FALTA, OTRA_UNIDAD, NO_COINCIDE, SIN_TEXTO = (
    "ok", "ambiguo", "ilegible", "falta", "otra_unidad", "no_coincide", "sin_texto")


# =====================================================================================================================
# El resultado
# =====================================================================================================================
@dataclass
class Lectura:
    """Lo que se leyó de una cifra dicha.

    estado: «ok» (se lee sin duda), «ambiguo» (podría ser otra cifra: se repregunta), «ilegible» (no es una cifra de este
    tipo), «falta» (no la dijo: «no sé», vacío), «otra_unidad» (dijo otra unidad o moneda que la del campo), y solo en
    `cotejar`: «no_coincide» (la cifra del JSON no es la del texto) y «sin_texto» (hay cifra pero no lo que dijo).
    valor: la cifra exacta como Fraction (12,50 es 25/2), o None. Con `aproximado` es la cifra que dijo, no la exacta.
    """
    estado: str
    texto: object = None
    valor: Fraction | None = None
    aproximado: bool = False
    rango: tuple[Fraction, Fraction] | None = None  # «treinta y tantos»: (31, 39); «entre 30 y 40»: (30, 40)
    cota: tuple[str, Fraction] | None = None  # «más de 18 mil»: ("min", 18000); «hasta 5 %»: ("max", 5)
    moneda: str | None = None  # "bs" | "usd" | None (no la dijo: el skill decide)
    unidad: str | None = None  # la unidad que dijo: "%", "dias", "semanas", "meses", "anos", "veces", "unidades"...
    periodo: str | None = None  # «al mes», «diarios», «por semana»: "mes", "dia", "semana", "quincena", "trimestre", "ano"
    direccion: str | None = None  # en porcentajes: "baja" («bajaron 5 %», «-5 %») o "sube"
    base: str | None = None  # en porcentajes: "costo" («sobre el costo») o "venta» («de lo que cobro»); None si no la dijo
    de: Fraction | None = None  # «4 de 6» meses: de = 6
    multiplicador: Fraction | None = None  # «se triplica»: 3; «la mitad»: 1/2; None si no hay o no se sabe («veces más»)
    hora: tuple[int, int] | None = None  # leer_hora: (hora, minuto) en 24 h; `valor` son los minutos desde las 00:00
    franja: str | None = None  # leer_hora: lo que dijo («am», «pm», «manana», «tarde», «noche», «madrugada», «mediodia», «medianoche»)
    fecha: _dt.date | None = None  # leer_fecha: la fecha; `valor` es su número de día (date.toordinal)
    completado: tuple[str, ...] | None = None  # leer_fecha: lo que NO dijo y se tomó de `hoy` («anio», «mes»)
    como: list[str] = field(default_factory=list)  # cómo se leyó, en palabras, para el skill o la prueba

    # --- acceso seguro ---------------------------------------------------------------------------------------------
    @property
    def es_exacta(self) -> bool:
        return self.estado == OK and self.valor is not None and not self.aproximado

    @property
    def se_lee(self) -> bool:
        """Hay una cifra que el dueño dijo (exacta o aproximada)."""
        return self.estado == OK and self.valor is not None

    def exacto(self) -> Fraction:
        """La cifra exacta. Falla si no es exacta: una cifra aproximada nunca se usa como exacta sin decidirlo."""
        if not self.es_exacta:
            raise ValueError(f"«{self.texto}» no es una cifra exacta ({self.estado}{', aproximada' if self.aproximado else ''})")
        return self.valor

    @property
    def numero(self) -> float | None:
        return float(self.valor) if self.valor is not None else None

    def imprimir(self, formato=None) -> str:
        """La cifra como se imprime, con «cerca de» si es aproximada. `formato` es fmt_bs, fmt_pct, etc. (por defecto el número)."""
        if not self.se_lee:
            raise ValueError(f"«{self.texto}» no se puede imprimir: {self.estado}")
        s = (formato or fmt_numero)(self.valor)
        return ("cerca de " + s) if self.aproximado else s

    def a_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if v is not None and v is not False and v != []}
        for k in ("valor", "de", "multiplicador"):
            if k in d:
                d[k] = float(d[k])
        if "rango" in d:
            d["rango"] = [float(x) for x in d["rango"]]
        if "cota" in d:
            d["cota"] = [d["cota"][0], float(d["cota"][1])]
        if "fecha" in d:
            d["fecha"] = d["fecha"].isoformat()
        d["estado"] = self.estado
        return d


# =====================================================================================================================
# Formato boliviano (para imprimir lo que se leyó; los redondeos contra un límite los decide el skill)
# =====================================================================================================================
def _coma(t: str) -> str:
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_numero(x, decimales: int | None = None) -> str:
    """18000 → «18.000»; 12,5 → «12,5»; con `decimales` fija los decimales («12,50»). Sin redondear lo que dijo (hasta 9)."""
    x = Fraction(x) if not isinstance(x, Fraction) else x
    if decimales is not None:
        q = round(x, decimales)
        return _coma(f"{float(q):,.{decimales}f}")
    if x.denominator == 1:
        return _coma(f"{int(x):,}")
    t = f"{float(x):,.9f}".rstrip("0").rstrip(".")
    return _coma(t)


def fmt_bs(x) -> str:
    """«Bs 18.000», «Bs 12,50» (centavos solo si los hay; más de centavos, tal cual: «Bs 100,1234»)."""
    x = Fraction(x)
    if x.denominator == 1:
        return "Bs " + fmt_numero(x)
    if (x * 100).denominator == 1:
        return "Bs " + fmt_numero(x, 2)
    return "Bs " + fmt_numero(x)


def fmt_usd(x) -> str:
    x = Fraction(x)
    return ("USD " + fmt_numero(x)) if x.denominator == 1 or (x * 100).denominator != 1 else "USD " + fmt_numero(x, 2)


def fmt_pct(x) -> str:
    return fmt_numero(x) + " %"


def fmt_hora(x) -> str:
    """Minutos desde las 00:00 (el `valor` de leer_hora) como «08:30»."""
    m = int(Fraction(x))
    return f"{m // 60:02d}:{m % 60:02d}"


def fmt_fecha(x) -> str:
    """El `valor` de leer_fecha (o una date) como «03/04/2027» (día/mes/año)."""
    d = x if isinstance(x, _dt.date) else _dt.date.fromordinal(int(Fraction(x)))
    return d.strftime("%d/%m/%Y")


# =====================================================================================================================
# Vocabulario
# =====================================================================================================================
_UNI = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
        "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15,
        "dieciseis": 16, "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21,
        "veintiuno": 21, "veintiuna": 21, "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25,
        "veintiseis": 26, "veintisiete": 27, "veintiocho": 28, "veintinueve": 29}
_DEC = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
_CEN = {"cien": 100, "ciento": 100, "doscientos": 200, "doscientas": 200, "trescientos": 300, "trescientas": 300,
        "cuatrocientos": 400, "cuatrocientas": 400, "quinientos": 500, "quinientas": 500, "seiscientos": 600,
        "seiscientas": 600, "setecientos": 700, "setecientas": 700, "ochocientos": 800, "ochocientas": 800,
        "novecientos": 900, "novecientas": 900}
_ESCALAS = {"mil", "millon", "millones"}
_VOCAB = set(_UNI) | set(_DEC) | set(_CEN) | _ESCALAS | {"y"}

_FALTA = re.compile(r"^(?:no se|nose|no lo se|no sabria(?: decir(?:te)?)?|no tengo idea|ni idea|no me acuerdo|no recuerdo|"
                    r"no estoy segur[oa]|no se cuanto|no lo tengo|no lo se bien|ninguna idea|\?+|-+|n/?a|s/?d)$")
_FALTA_INICIO = re.compile(r"^(?:no se|ni idea|no tengo idea|no me acuerdo|no recuerdo|no sabria)(?![a-z])")
_DUDA = re.compile(r"(?<![a-z])(?:tal vez|quizas?|capaz|creo|supongo|calculo que)(?![a-z])")
_DEPENDE = re.compile(r"(?<![a-z])(depende|varia|cambia|segun)(?![a-z])")

# Aproximado: es esa cifra, dicha sin precisión. Se quita y se marca.
_APROX = re.compile(r"(?<![a-z])(?:mas o menos|aproximadamente|aproximado|aprox\.?|alrededor de|cerca de|unos|unas|como|"
                    r"casi|por ahi|tipo|masomenos)(?![a-z])|~")
# Énfasis: no cambian la cifra ni la hacen aproximada («justo 20 %», «apenas 8», «solo 5»).
_ENFASIS = re.compile(r"(?<![a-z])(?:justo|justamente|exactamente|exacto|exactos|apenas|solo|solamente|nada mas que)(?![a-z])")
# Cotas: no son una cifra sino un tope.
_COTA_MIN = re.compile(r"^(?:mas de|arriba de|por lo menos|al menos|minimo|como minimo|desde)\s+(.+)$")
_COTA_MAX = re.compile(r"^(?:menos de|hasta|maximo|como maximo|a lo mucho|no mas de|debajo de|por debajo de)\s+(.+)$")
_ENTRE = re.compile(r"^(?:entre\s+)?(.+?)\s+(?:y|a|o)\s+(.+)$")
# «y algo», «y pico», «y monedas», «y tantos», «treintaitantos»: hay más, no se sabe cuánto.

_MONEDA_BS = re.compile(r"(?<![a-z])(?:bs|bob|bolivianos?)(?![a-z])\.?")
_MONEDA_USD = re.compile(r"(?<![a-z])(?:usd|us\$|\$us|dolares|dolar|dls)(?![a-z])\.?|\$")
_SIMBOLO_USD = re.compile(r"(?<![a-z])(?:usd|us\$|\$us)(?![a-z])|\$")
_MONEDA_DUDA = re.compile(r"(?<![a-z])(?:pesos?|lucas?|verdes?|k)(?![a-z])")

_PERIODOS = [
    ("mes", r"(?:al|por|cada|el|a)\s+mes|mensual(?:es|mente)?"),
    ("dia", r"(?:al|por|cada|el|a)\s+dia|diari[oa]s?|diariamente"),
    ("semana", r"(?:a la|por|cada|la)\s+semana|semanal(?:es|mente)?"),
    ("quincena", r"(?:a la|por|cada|la)\s+quincena|quincenal(?:es)?"),
    ("trimestre", r"(?:al|por|cada|el)\s+trimestre|trimestral(?:es)?"),
    ("ano", r"(?:al|por|cada|el)\s+ano|anual(?:es|mente)?"),
]
_UNIDADES = [
    ("%", r"%|por\s*ciento|porciento|porcentaje"),
    ("dias", r"dias?"),
    ("semanas", r"semanas?"),
    ("meses", r"mes(?:es)?"),
    ("anos", r"anos?"),
    ("veces", r"veces|vez"),
    ("horas", r"horas?"),
]
_UNIDADES_CANTIDAD = re.compile(r"(?<![a-z])(?:unidades|unidad|piezas?|cajas?|bolsas?|paquetes?|productos?|articulos?|"
                                r"clientes?|personas?|empleados?|trabajadores?|items?|u)(?![a-z])")

# Medidas que pueden seguir a una cantidad («40 kilos», «12 litros»): nombre canónico y cómo se dicen. No se convierten.
_MEDIDAS = [("kg", r"kilogramos?|kilos?|kgs?"), ("g", r"gramos?|grs?|g"), ("ml", r"mililitros?|mls?|ml"),
            ("litros", r"litros?|lts?|l"), ("lb", r"libras?|lbs?"), ("arrobas", r"arrobas?"),
            ("quintales", r"quintal(?:es)?|qq"), ("metros", r"metros?|mts?"), ("cm", r"centimetros?|cms?")]
_MEDIDAS_RX = [(n, re.compile(rf"(?<![a-z])(?:{rx})(?![a-z])")) for n, rx in _MEDIDAS]
_PERIODO_ALIAS = {"mensual": "mes", "mes": "mes", "diario": "dia", "dia": "dia", "semanal": "semana", "semana": "semana",
                  "quincenal": "quincena", "quincena": "quincena", "trimestral": "trimestre", "trimestre": "trimestre",
                  "anual": "ano", "ano": "ano", "año": "ano"}


def _canon_periodo(p):
    return _PERIODO_ALIAS.get(_norm(p), p) if isinstance(p, str) else p


def _canon_medida(u):
    """«kilos» → «kg»; «cajas» → «unidades»; None → None; una unidad que no se conoce se deja tal cual (normalizada)."""
    if not isinstance(u, str):
        return u
    n = _norm(u)
    for nombre, rx in _MEDIDAS_RX:
        if rx.fullmatch(n):
            return nombre
    if n in ("unidades", "unidad", "u") or _UNIDADES_CANTIDAD.fullmatch(n):
        return "unidades"
    return n


# Multiplicadores en palabras: una cifra relativa (×2, ×3) que no es un monto.
_MULT_FIJO = [
    (r"dupl\w*|dobl\w*|(?:el|al|del|en el)\s+doble|doble", Fraction(2)),
    (r"tripl\w*|(?:el|al|del)\s+triple", Fraction(3)),
    (r"cuadrupl\w*", Fraction(4)), (r"quintupl\w*", Fraction(5)), (r"sextupl\w*", Fraction(6)),
    (r"septupl\w*", Fraction(7)), (r"octupl\w*", Fraction(8)),
    (r"(?:la|a la|en la)\s+mitad|mitad", Fraction(1, 2)),
    (r"vez\s+y\s+media", Fraction(3, 2)),
    (r"(?:un|la)\s+tercera\s+parte|un\s+tercio", Fraction(1, 3)),
    (r"(?:la|una)\s+cuarta\s+parte|un\s+cuarto", Fraction(1, 4)),
    (r"multiplic\w*", None),
    (r"otro\s+tanto", None),
    (r"(?<!a\s)veces\s+(?:mas|menos|mayor|menor|tanto|tanta|tantos|tantas|que|lo)", None),
]
_MULT = re.compile("|".join(f"(?P<m{i}>(?<![a-z])(?:{rx})(?![a-z]))" for i, (rx, _) in enumerate(_MULT_FIJO)))
_NO_MULT = re.compile(r"(?<![a-z])dobla(?:r|n|mos)?\s+(?:la|en la)\s+esquina(?![a-z])")


# =====================================================================================================================
# Normalización
# =====================================================================================================================
def _digitos_raros(t: str) -> bool:
    """Dígitos de otro alfabeto («٤٠٠٠», «４０００», «²», «½», «①»): no se leen (no se normalizan en silencio)."""
    return any((ch.isdigit() or ch.isnumeric()) and not ("0" <= ch <= "9") for ch in t)


def _norm(t: str) -> str:
    """Minúsculas, sin tildes, sin caracteres invisibles; el signo menos tipográfico como «-»."""
    t = "".join(c for c in t if unicodedata.category(c) != "Cf")
    t = t.replace("−", "-").replace("–", "-").replace(" ", " ").replace(" ", " ")
    t = "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")
    return " ".join(t.split())


def es_aproximado(texto) -> bool:
    """El texto trae «unos», «como», «más o menos», «aprox.», «cerca de», «casi», «alrededor de» o «~»."""
    return isinstance(texto, str) and bool(_APROX.search(_norm(texto)))


def numero_json(v) -> Fraction | None:
    """Una cifra del JSON (sin separadores: 18000, 12.5) como valor exacto; None si no es un número finito y razonable
    (bool, texto, NaN, infinito, más de un billón, un positivo diminuto como 5e-324)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    if isinstance(v, int):
        return Fraction(v) if abs(v) <= MAXIMO else None
    if not math.isfinite(v) or abs(v) > MAXIMO or (v != 0 and abs(v) < 1e-6):
        return None
    return Fraction(repr(v))


# =====================================================================================================================
# Números: dígitos con la convención boliviana y palabras con gramática
# =====================================================================================================================
def _digitos(s: str, decimales: int | None) -> tuple[str, Fraction | None, str]:
    """«18.000», «12,50», «1.250,50», «18000». Devuelve (estado, valor, cómo)."""
    if re.fullmatch(r"\d+", s):
        return OK, Fraction(int(s)), "entero"
    if re.fullmatch(r"[1-9]\d{0,2}(?:\.\d{3})+", s):
        return OK, Fraction(int(s.replace(".", ""))), "punto de miles"
    m = re.fullmatch(r"([1-9]\d{0,2}(?:\.\d{3})+|\d+),(\d+)", s)
    if m:
        ent, dec = m.group(1).replace(".", ""), m.group(2)
        if len(dec) == 3:
            return AMBIGUO, None, "coma con 3 cifras: ¿decimales o miles?"
        if decimales is not None and len(dec) > decimales:
            return AMBIGUO, None, f"más de {decimales} decimales: no se redondea"
        return OK, Fraction(int(ent + dec), 10 ** len(dec)), "coma decimal"
    if re.fullmatch(r"\d+\.\d{1,2}|0\.\d+", s):
        return AMBIGUO, None, "punto con 1 o 2 cifras: ¿decimales o miles?"
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", s) or re.fullmatch(r"[\d.]+,[\d.,]+", s) or re.fullmatch(r"[\d,]+\.[\d.,]+", s):
        return AMBIGUO, None, "punto y coma en orden raro"
    if re.fullmatch(r"\d+(?:\.\d+)+", s):
        return AMBIGUO, None, "puntos que no son de miles"
    return ILEGIBLE, None, "no es una cifra"


def _trozo(tk: list[str]) -> int | None:
    """Un grupo de 0 a 999 con gramática: «quinientos», «treinta y cinco», «ciento veinte», «18». Nada más («doce
    cincuenta», «cien veinte», «veinte y cinco», «dos tres» no son un número)."""
    if not tk:
        return None
    if len(tk) == 1 and tk[0].isdigit():
        return int(tk[0]) if len(tk[0]) <= 3 else None
    if any(t.isdigit() for t in tk):
        return None  # cifra mezclada con palabras en el mismo grupo: «18 cincuenta»
    val, i = 0, 0
    if tk[0] in _CEN:
        if tk[0] == "cien" and len(tk) > 1:
            return None
        if tk[0] == "ciento" and len(tk) == 1:
            return None
        val, i = _CEN[tk[0]], 1
    rest = tk[i:]
    if not rest:
        return val
    if rest[0] in _DEC:
        val += _DEC[rest[0]]
        if len(rest) == 1:
            return val
        if len(rest) == 3 and rest[1] == "y" and rest[2] in _UNI and 1 <= _UNI[rest[2]] <= 9:
            return val + _UNI[rest[2]]
        return None
    if len(rest) == 1 and rest[0] in _UNI:
        if rest[0] == "cero" and (i or len(tk) > 1):
            return None
        return val + _UNI[rest[0]]
    return None


def _palabras(toks: list[str]) -> tuple[str, int | None, str]:
    """«dieciocho mil», «18 mil», «dos mil quinientos», «un millón», «2 millones», «1 millón 500 mil».
    Sin gramática no se suma; lo que no forma un número claro es ambiguo; una palabra ajena, ilegible."""
    if not toks:
        return ILEGIBLE, None, "vacío"
    if any(not (t.isdigit() or t in _VOCAB) for t in toks):
        return ILEGIBLE, None, "trae palabras que no son de un número"
    if toks == ["cero"]:
        return OK, 0, "cero en palabras"
    if not any(t in _ESCALAS for t in toks):
        v = _trozo(toks)
        return (OK, v, "en palabras") if v is not None else (AMBIGUO, None, "palabras que no forman un número claro")
    total, buf, escalas = 0, [], []
    for t in toks:
        if t in _ESCALAS:
            v = _trozo(buf) if buf else 1
            if not v:
                return AMBIGUO, None, "un cero o algo sin gramática delante de «mil» («0 mil», «cero mil»)"
            esc = "mil" if t == "mil" else "millon"
            if esc in escalas or (esc == "millon" and "mil" in escalas):
                return AMBIGUO, None, "«mil» o «millón» repetido o en orden raro («mil mil»)"
            if t == "millon" and v != 1:
                return AMBIGUO, None, "«millón» en singular con más de uno"
            if t == "millones" and (not buf or v < 2):
                return AMBIGUO, None, "«millones» sin cuántos"
            escalas.append(esc)
            total += v * (1000 if esc == "mil" else 10 ** 6)
            buf = []
        else:
            buf.append(t)
    if buf:
        v = _trozo(buf)
        if v is None or v == 0:
            return AMBIGUO, None, "lo que sigue a «mil» o «millón» no forma un número claro"
        if escalas[-1] == "millon":
            return AMBIGUO, None, "«dos millones quinientos»: ¿500 o 500 mil?"
        if v < 100:
            return AMBIGUO, None, "«dos mil cinco», «18 mil 5»: ¿2.005 o 2.500? no se adivina"
        total += v
    return OK, total, "en palabras con «mil» o «millón»"


def _leer_numero(s: str, decimales: int | None) -> tuple[str, Fraction | None, str]:
    """El número que queda después de quitar moneda, unidad y calificadores."""
    s = s.strip(" ").rstrip(",;:! ")
    s = re.sub(r"(?<=\d)\.$", "", s).strip()
    if re.match(r"^[.,]\s*\d", s):
        return AMBIGUO, None, "«,50», «.50»: un separador al inicio; ¿cuánto es?"  # «18.000.» al final de una frase
    if not s:
        return ILEGIBLE, None, "no queda ninguna cifra"
    if re.fullmatch(r"\d[\d.,]*", s):
        return _digitos(s, decimales)
    if re.search(r"\d\s*[.,]\s+\d|\d\s+[.,]\s*\d", s):
        return AMBIGUO, None, "«12. 500»: un espacio junto al separador"
    if re.fullmatch(r"\d[\d.,]*(?:\s+\d[\d.,]*)+", s):
        return AMBIGUO, None, "«12 50», «12 500»: el espacio no se adivina (¿miles o centavos?)"
    # «12 con 50», «doce con cincuenta»: pesos con centavos
    m = re.fullmatch(r"(.+?)\s+con\s+(.+?)(?:\s+centavos?)?", s)
    if m:
        if re.search(r"\b(?:mil|millon(?:es)?)$", m.group(1)) or re.search(r"\d\.\d{3}$", m.group(1)):  # «18 mil con 50»: ¿18.050 o 18.000,50? no se adivina
            return AMBIGUO, None, "«18 mil con 50»: ¿18.050 o 18.000,50? Los centavos solo valen sin «mil/millón» delante"
        e1, v1, _ = _leer_numero(m.group(1), 0)
        b = m.group(2)
        if re.fullmatch(r"\d{2}", b):
            e2, v2 = OK, Fraction(int(b))
        elif re.fullmatch(r"\d", b):
            return AMBIGUO, None, "«12 con 5»: ¿12,50 o 12,05?"
        else:
            e2, v2, _ = _leer_numero(b, 0)
            if e2 == OK and v2 is not None and v2 < 10:
                return AMBIGUO, None, "«doce con cinco»: ¿12,50 o 12,05?"
        if e1 == OK and e2 == OK and v2 is not None and 0 < v2 < 100 and v1.denominator == 1:
            return OK, v1 + v2 / 100, "con centavos («12 con 50»)"
        return AMBIGUO, None, "«con» que no son centavos claros"
    m = re.fullmatch(r"(.+?)\s+centavos?", s)
    if m:
        e1, v1, _ = _leer_numero(m.group(1), 0)
        if e1 == OK and v1.denominator == 1 and 1 <= v1 <= 99:
            return OK, v1 / 100, "en centavos"
        return AMBIGUO, None, "centavos que no son de 1 a 99"
    if re.search(r"[a-z]\s*[,;]|[,;]\s*[a-z]", s):
        partes = [p for p in re.split(r"[\s,;]+", s) if p]
        if all(p.isdigit() or p in _VOCAB for p in partes):
            return AMBIGUO, None, "«veinte, treinta mil»: dos cifras, no una"
    if not re.fullmatch(r"[a-z0-9.,\s]+", s):
        return ILEGIBLE, None, "trae signos que no son de una cifra"
    s = re.sub(r"(\d)(?=[a-z])", r"\1 ", s)  # «18mil»
    toks = s.split()
    if any(re.fullmatch(r"\d+[.,]\d+(?:[.,]\d+)*", t) for t in toks):
        return AMBIGUO, None, "«1,5 mil», «1.500 mil»: no se sabe qué quiso decir"
    if any(re.fullmatch(r"\d{4,}", t) for t in toks) and any(t in _ESCALAS for t in toks):
        return AMBIGUO, None, "«1500 mil»: no se sabe qué quiso decir"
    e, v, como = _palabras(toks)
    if e == OK and v > MAXIMO:
        return ILEGIBLE, None, "más de un billón"
    return e, (Fraction(v) if v is not None else None), como


def _rango_y_algo(base: str) -> tuple[Fraction, Fraction] | None:
    """«treinta y tantos» → (31, 39); «18 mil y algo» → (18.001, 18.999); «ciento y pico» → (101, 199). None si no se sabe."""
    b = base.strip()
    if b in ("veinti", "veint", "veinte"):
        return Fraction(21), Fraction(29)
    m = re.fullmatch(r"(.+?)\s+(mil|millones)", b)
    e, v, _ = _leer_numero(b, 0)
    if e != OK or v is None or v == 0:
        if m and m.group(2) == "mil":  # «treinta y tantos mil» se trata afuera
            return None
        return None
    if v % 1000 == 0 and v >= 1000:
        return v + 1, v + 999
    if v % 100 == 0:
        return v + 1, v + 99
    if v % 10 == 0:
        return v + 1, v + 9
    return None


# =====================================================================================================================
# El lector común
# =====================================================================================================================
def _base(texto, como: list[str]) -> tuple[str | None, Lectura | None]:
    """Lo que vale para cualquier cifra: None → falta; no texto → ilegible; dígitos raros; «no sé»."""
    if texto is None:
        return None, Lectura(FALTA, texto, como=["no la dijo (None)"])
    if isinstance(texto, bool):
        return None, Lectura(ILEGIBLE, texto, como=["un sí/no no es una cifra"])
    if isinstance(texto, (int, float)):
        v = numero_json(texto)
        if v is None:
            return None, Lectura(ILEGIBLE, texto, como=["número JSON no finito o fuera de rango"])
        return None, Lectura(OK, texto, v, como=["número JSON, sin texto"])
    if not isinstance(texto, str):
        return None, Lectura(ILEGIBLE, texto, como=["no es texto"])
    if _digitos_raros(texto):
        return None, Lectura(ILEGIBLE, texto, como=["dígitos de otro alfabeto o símbolos («½», «²», «４»): no se leen"])
    s = _norm(texto).strip(" ").rstrip(".,;:! ")
    if not s or _FALTA.fullmatch(s) or (_FALTA_INICIO.match(s) and not re.search(r"\d", s)):
        return None, Lectura(FALTA, texto, como=["dijo que no sabe o no dijo nada: falta, no es cero"])
    if len(s) > 160:
        return None, Lectura(ILEGIBLE, texto, como=["demasiado largo para ser una cifra"])
    return s, None


def _lectura(texto, *, tipo: str, moneda: str | None = None, exigir_moneda: bool = False, unidad: str | None = None,
             decimales: int | None = 2, entero: bool = False, negativo: bool = False, periodo: str | None = None) -> Lectura:
    como: list[str] = []
    s, hecho = _base(texto, como)
    if hecho is not None:
        if hecho.estado == OK and hecho.valor is not None:  # número JSON
            if hecho.valor < 0 and not negativo:
                return Lectura(ILEGIBLE, texto, como=["negativo"])
            if entero and hecho.valor.denominator != 1:
                return Lectura(AMBIGUO, texto, como=["número con decimales en una cantidad entera"])
        return hecho
    L = Lectura(OK, texto, como=como)

    # Multiplicadores: «se triplica», «el doble», «la mitad» (en un porcentaje, «la mitad» es 50: lo ve leer_porcentaje)
    if not _NO_MULT.search(s):
        mm = _MULT.search(s)
        if mm:
            idx = int(next(k for k, v in mm.groupdict().items() if v)[1:])
            L.multiplicador = _MULT_FIJO[idx][1]
            L.estado = AMBIGUO
            como.append(f"dijo «{mm.group(0)}»: es relativo a otra cifra, no una cifra")
            return L
    if _DEPENDE.search(s):
        L.estado = AMBIGUO
        como.append("dijo que depende: no es una cifra")
        return L
    if _DUDA.search(s):
        L.estado = AMBIGUO
        como.append("dijo que no está seguro («tal vez», «creo»): se repregunta")
        return L

    # «12bs50», «12 Bs. 50»: ¿12,50 o 1.250?
    if re.search(r"\d\s*(?:bs|\$)[.,\s]*\d", s):
        L.estado = AMBIGUO
        como.append("una moneda entre cifras («12bs50»): ¿12,50 o 1.250?")
        return L

    # Moneda dicha
    if s.startswith("medio boliviano") or s in ("medio bs", "50 ctvs"):
        L.valor, L.moneda = Fraction(1, 2), "bs"
        como.append("«medio boliviano» = 0,50")
        return _cerrar(L, tipo, moneda, exigir_moneda, unidad, decimales, entero, negativo, periodo)
    hay_bs, hay_usd = bool(_MONEDA_BS.search(s)), bool(_MONEDA_USD.search(s))
    if hay_bs and hay_usd:
        L.estado = AMBIGUO
        como.append("nombra bolivianos y dólares a la vez")
        return L
    if hay_bs or hay_usd:
        L.moneda = "bs" if hay_bs else "usd"
        s = _MONEDA_USD.sub(" ", _MONEDA_BS.sub(" ", s))
        como.append(f"moneda dicha: {'bolivianos' if hay_bs else 'dólares'}")
    duda = _MONEDA_DUDA.search(s)
    if duda:
        L.estado = AMBIGUO if duda.group(0) != "k" else ILEGIBLE
        como.append(f"dijo «{duda.group(0)}»: no se sabe la moneda ni la cifra exacta")
        return L

    # Período («al mes», «diarios»)
    for nombre, rx in _PERIODOS:
        m = re.search(rf"(?<![a-z])(?:{rx})(?![a-z])", s)
        if m:
            if L.periodo and L.periodo != nombre:
                L.estado = AMBIGUO
                como.append("nombra dos períodos")
                return L
            L.periodo = nombre
            s = s[:m.start()] + " " + s[m.end():]
            como.append(f"período dicho: {nombre}")
            # «3.500 más al mes»: «más» = además (lo que se suma cada período), no «más de». Solo si queda colgando tras la cifra.
            if tipo == "monto" and re.search(r"[\d\w]\s+mas\s*$", s) and not re.search(r"(?<![a-z])mas\s+(?:o\s+menos|de)\b", s):
                s = re.sub(r"\s+mas\s*$", "", s)
                como.append("«más al mes»: lo que se suma cada período, no «más de»")

    # Unidad dicha («15 %», «60 días», «dos semanas»)
    if s in ("al contado", "de contado", "contado"):
        L.valor, L.unidad = Fraction(0), "dias"
        como.append("«al contado» = 0 días")
        return _cerrar(L, tipo, moneda, exigir_moneda, unidad, decimales, entero, negativo, periodo)
    for nombre, rx in _UNIDADES:
        m = re.search(rf"(?<![a-z])(?:{rx})(?![a-z])" if nombre != "%" else rf"\s*(?:{rx})(?![a-z])", s)
        if m:
            if L.unidad and L.unidad != nombre:
                L.estado = AMBIGUO
                como.append(f"nombra dos unidades ({L.unidad} y {nombre})")
                return L
            L.unidad = nombre
            s = (s[:m.start()] + " " + s[m.end():]).strip()
            como.append(f"unidad dicha: {nombre}")
    if tipo == "cantidad":
        hits = [(n, m) for n, rx in _MEDIDAS_RX for m in rx.finditer(s)]
        if hits:
            if len(hits) > 1 or (L.unidad and L.unidad != hits[0][0]):
                L.estado = AMBIGUO
                como.append("nombra dos medidas o unidades a la vez")
                return L
            n, m = hits[0]
            L.unidad = n
            s = (s[:m.start()] + " " + s[m.end():]).strip()
            como.append(f"medida dicha: {n}")
        m = _UNIDADES_CANTIDAD.search(s)
        if m:
            L.unidad = L.unidad or "unidades"
            s = _UNIDADES_CANTIDAD.sub(" ", s)
        m = re.fullmatch(r"(?:(una|media|\d+|[a-z]+)\s+)?docenas?", s.strip())
        if m:
            n = m.group(1) or "una"
            mult = Fraction(1, 2) if n == "media" else None
            if mult is None:
                e1, v1, _ = _leer_numero(n, 0)
                if e1 != OK:
                    L.estado = e1
                    return L
                mult = v1
            L.valor = mult * 12
            como.append("docenas × 12")
            return _cerrar(L, tipo, moneda, exigir_moneda, unidad, decimales, entero, negativo, periodo)

    # Aproximado y énfasis
    if _APROX.search(s):
        L.aproximado = True
        s = _APROX.sub(" ", s)
        como.append("dicha como aproximada («unos», «más o menos»)")
    s = _ENFASIS.sub(" ", s)
    s = re.sub(r"(?<![a-z])una?\s+(?=\d)", " ", s)  # «como un 25 %»: «un» es artículo
    s = " ".join(s.split()).rstrip(" ,;:").lstrip(" ;:")

    # Dirección y signo
    if tipo == "porcentaje":
        baja = re.search(r"(?<![a-z])(?:bajaron|bajo|bajamos|bajado|baja|bajan|cayeron|cayo|caen|cae|disminuyeron|disminuyo|"
                         r"perdimos|perdi|menos(?!\s+de))(?![a-z])", s)
        sube = re.search(r"(?<![a-z])(?:subieron|subio|subimos|subido|sube|suben|crecieron|crecio|crecimos|aumentaron|aumento|"
                         r"aumentamos|mas(?!\s+de))(?![a-z])", s)
        if baja and sube:
            L.estado = AMBIGUO
            como.append("dice que bajó y que subió")
            return L
        if baja or sube:
            L.direccion = "baja" if baja else "sube"
            s = s[:(baja or sube).start()] + " " + s[(baja or sube).end():]
            s = re.sub(r"(?<![a-z])(?:un|en|el|del|de)(?![a-z])", " ", s)
            s = " ".join(s.split())
            como.append(f"dirección dicha: {L.direccion}")
    neg = False
    if tipo == "monto" and negativo:  # solo cuando el skill lo pide: «pierdo 500», «-500», «menos 500»
        mneg = re.match(r"^(?:-\s*|menos\s+(?!de\s)|(?:pierdo|perdi|perdemos|perdimos|pierden|perdida de|perdidas de)\s+)(?=\S)", s)
        if mneg:
            neg = True
            s = s[mneg.end():].strip()
            como.append("dicho como pérdida o negativo: el valor va con signo menos")
    if re.match(r"^-\s*\d", s) or re.match(r"^menos\s+(?!de\s)", s):
        if tipo == "porcentaje" and negativo:
            if L.direccion == "sube":
                L.estado = AMBIGUO
                como.append("signo menos con «subió»")
                return L
            L.direccion = "baja"
            s = re.sub(r"^(?:-|menos)\s*", "", s)
            como.append("signo menos: baja")
        else:
            L.estado = ILEGIBLE
            como.append("negativo: no es un monto ni una cantidad")
            return L

    # Cotas y rangos: «más de 18 mil», «hasta 5 %», «entre 30 y 40»
    for rx, lado in ((_COTA_MIN, "min"), (_COTA_MAX, "max")):
        m = rx.fullmatch(s)
        if m:
            e, v, _ = _leer_numero(m.group(1), decimales)
            L.estado = AMBIGUO
            if e == OK:
                L.cota = (lado, v)
            como.append(f"dijo un tope ({'mínimo' if lado == 'min' else 'máximo'}), no una cifra")
            return L
    if re.search(r"(?<![a-z])(entre|o)(?![a-z])", s) or re.fullmatch(r".+\s+a\s+.+", s):
        m = _ENTRE.fullmatch(s)
        if m and not re.fullmatch(r"(?:.*\s)?(?:veinte|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa)\s+y\s+\S+(?:\s+mil)?", s):
            e1, v1, _ = _leer_numero(m.group(1), decimales)
            e2, v2, _ = _leer_numero(m.group(2), decimales)
            L.estado = AMBIGUO
            if e1 == OK and e2 == OK:
                L.rango = (min(v1, v2), max(v1, v2))
            como.append("dijo dos cifras o un rango, no una")
            return L
    if "-" in s and re.fullmatch(r"\d[\d.,]*\s*-\s*\d[\d.,]*", s):
        L.estado = AMBIGUO
        como.append("«30-40»: un rango, no una cifra")
        return L

    # «treinta y tantos», «18 mil y algo»: hay más, no se sabe cuánto
    m = re.fullmatch(r"(.*?)(?:\s*y\s+|\s+|i)?(algo|pico|monedas|tant[oa]s)(\s+mil)?", s)
    if m and m.group(1):
        L.estado, L.aproximado = AMBIGUO, True
        r = _rango_y_algo(m.group(1))
        if r and m.group(3):
            r = (r[0] * 1000, r[1] * 1000)
        L.rango = r
        como.append(f"dijo «{m.group(2)}»: hay más y no se sabe cuánto; no hay una cifra")
        return L
    if re.search(r"(?<![a-z])(?:y\s+)?medio(?![a-z])|(?<![a-z])y\s+media(?![a-z])", s):
        L.estado = AMBIGUO
        como.append("«y medio»: no se adivina cuánto es")
        return L

    # Relleno al inicio que no cambia la cifra («son 15», «recargo de 30 %»). No se quitan «en», «a», «el»: «en 2050», «el 2050»
    # o «a 13» (un año, una hora, un precio en una frase) no son el monto dicho sin más.
    s = re.sub(r"^(?:(?:es|son|seria|serian|fue|fueron|de)\s+)+", "", s).strip()

    # Cero dicho en palabras
    if s in ("nada", "ninguno", "ninguna", "ningun", "nada de nada") and L.aproximado:
        L.estado = AMBIGUO
        como.append("«casi nada»: no es una cifra")
        return L
    if s in ("nada", "ninguno", "ninguna", "ningun", "nada de nada"):
        L.valor = Fraction(0)
        como.append(f"dijo «{s}»: cero (lo dijo él; no es un dato que falta)")
        return _cerrar(L, tipo, moneda, exigir_moneda, unidad, decimales, entero, negativo, periodo)

    e, v, c = _leer_numero(s, decimales)
    como.append(c)
    L.estado, L.valor = e, v
    if e != OK:
        L.valor = None
        return L
    if v == 0 and L.aproximado:
        L.estado, L.valor = AMBIGUO, None
        como.append("«casi nada», «unos cero»: no es una cifra")
        return L
    if neg:
        L.valor = -v
    return _cerrar(L, tipo, moneda, exigir_moneda, unidad, decimales, entero, negativo, periodo)


def _cerrar(L: Lectura, tipo, moneda, exigir_moneda, unidad, decimales, entero, negativo, periodo=None) -> Lectura:
    """Comprueba la lectura contra el campo: moneda, unidad, período, decimales, entero, rango."""
    if L.valor is not None and L.valor > MAXIMO:
        return Lectura(ILEGIBLE, L.texto, como=L.como + ["más de un billón"])
    periodo = _canon_periodo(periodo)
    if L.periodo and L.periodo != periodo:
        L.estado, L.valor = OTRA_UNIDAD, None
        L.como.append(f"dijo un período ({L.periodo}) y el campo es {'por ' + periodo if periodo else 'sin período'}: no se convierte")
        return L
    if periodo and not L.periodo:
        L.como.append(f"sin período dicho: se toma el del campo ({periodo})")
    if tipo == "monto":
        if L.unidad:
            L.estado, L.valor = OTRA_UNIDAD, None
            L.como.append(f"dijo {L.unidad} en un monto")
            return L
        if moneda and L.moneda and L.moneda != moneda:
            L.estado, L.valor = OTRA_UNIDAD, None
            L.como.append(f"dijo {L.moneda} y el campo es en {moneda}")
            return L
        if moneda and not L.moneda:
            if exigir_moneda:
                L.estado, L.valor = AMBIGUO, None
                L.como.append(f"no dijo la moneda y este campo la exige ({moneda})")
                return L
            L.como.append(f"sin moneda: el skill decide (el campo es en {moneda})")
    else:
        if L.moneda:
            L.estado, L.valor = OTRA_UNIDAD, None
            L.como.append(f"dijo una moneda ({L.moneda}) en un campo que no es un monto")
            return L
        esperada = {"porcentaje": "%", "cantidad": "unidades"}.get(tipo, unidad)
        if tipo == "plazo":
            esperada = unidad
        if tipo == "cantidad":
            # Sin `unidad=` declarada: unidades o una medida dicha («40 kilos») se leen y `unidad` dice cuál. Con ella, otra es «otra_unidad».
            declarada = _canon_medida(unidad)
            medidas = {n for n, _ in _MEDIDAS}
            if L.unidad and ((declarada and L.unidad != declarada) or (not declarada and L.unidad != "unidades" and L.unidad not in medidas)):
                L.estado, L.valor = OTRA_UNIDAD, None
                L.como.append(f"dijo {L.unidad} y el campo es en {declarada or 'unidades'}: no se convierte")
                return L
        elif L.unidad and esperada and L.unidad != esperada:
            L.estado, L.valor = OTRA_UNIDAD, None
            L.como.append(f"dijo {L.unidad} y el campo es en {esperada}: no se convierte")
            return L
    if L.valor is not None:
        if L.valor < 0 and not negativo:
            return Lectura(ILEGIBLE, L.texto, como=L.como + ["negativo"])
        if decimales is not None and (L.valor * 10 ** decimales).denominator != 1:
            L.estado, L.valor = AMBIGUO, None
            L.como.append(f"más de {decimales} decimales")
            return L
        if entero and L.valor.denominator != 1:
            L.estado, L.valor = AMBIGUO, None
            L.como.append("con decimales en una cantidad entera")
            return L
    return L


# =====================================================================================================================
# API
# =====================================================================================================================
def leer_monto(texto, moneda: str | None = "bs", *, exigir_moneda: bool = False, decimales: int | None = 2,
               periodo: str | None = None, negativo: bool = False) -> Lectura:
    """Un monto como lo dijo el dueño: «18.000», «12,50», «Bs 18 mil», «dieciocho mil», «USD 40», «unos 18 mil».

    moneda: la del campo («bs» o «usd»; None = no se revisa). Si dijo otra → «otra_unidad». Si no dijo ninguna, se lee
    y `moneda` queda None: el skill decide (con exigir_moneda=True queda «ambiguo»; útil en campos en dólares).
    decimales: más decimales que esto es «ambiguo» (no se redondea). None acepta los que dijo («100,1234»).
    periodo: el del campo («mes», «dia», «semana», «quincena», «trimestre», «ano»). Si el dueño dijo otro período («6.000
    diarios» en un campo al mes) → «otra_unidad» (no se convierte); si no dijo ninguno, se toma el del campo. Con periodo
    None, cualquier período dicho es «otra_unidad». «5k» no se lee. Un negativo tampoco, salvo con negativo=True (solo
    cuando el skill lo pide, p. ej. una ganancia que puede ser pérdida): «pierdo 500», «-500», «menos 500» → −500."""
    return _lectura(texto, tipo="monto", moneda=moneda, exigir_moneda=exigir_moneda, decimales=decimales, periodo=periodo,
                    negativo=negativo)


def leer_cantidad(texto, *, entero: bool = True, unidad: str | None = None) -> Lectura:
    """Unidades, clientes, cajas: «1.000», «mil unidades», «dos docenas». Con entero=True un decimal es «ambiguo».

    Una medida tras la cifra («40 kilos», «45,5 kg», «12 litros», «30 unidades») se lee y `unidad` dice cuál: «kg», «g»,
    «ml», «litros», «lb», «arrobas», «quintales», «metros», «cm» o «unidades»; nunca se convierte. Con una medida (dicha o
    declarada) se aceptan hasta 2 decimales aunque entero=True. `unidad=` declara la del campo («kg», «kilos», «litros»,
    «unidades»): si dijo otra → «otra_unidad»; si no dijo ninguna se lee y `unidad` queda None."""
    declarada = _canon_medida(unidad)
    medida = (declarada not in (None, "unidades")) or (
        isinstance(texto, str) and not _digitos_raros(texto) and any(rx.search(_norm(texto)) for _, rx in _MEDIDAS_RX))
    if medida and entero:
        entero, dec = False, 2
    else:
        dec = None if not entero else 0
    return _lectura(texto, tipo="cantidad", decimales=dec, entero=entero, unidad=declarada)


_FRACCIONES = {"todo": (100, False), "todo importado": (100, False), "la totalidad": (100, False), "nada": (0, False),
               "ninguno": (0, False), "ninguna": (0, False), "cero": (0, False), "todo es importado": (100, False),
               "nada importado": (0, False), "la mitad": (50, False), "mitad": (50, False), "un cuarto": (25, False), "tres cuartos": (75, False),
               "un tercio": (Fraction(100, 3), True), "dos tercios": (Fraction(200, 3), True)}
_BASE_COSTO = re.compile(r"(?<![a-z])(?:sobre|del|encima del|al)\s+(?:el\s+)?(?:costo|precio de compra)(?![a-z])"
                         r"|(?<![a-z])sobre lo que (?:me )?(?:cuesta|costo|pago)(?![a-z])")
# Palabras que acompañan un porcentaje sin decir sobre qué es: se quitan, pero NO dan la base (se repregunta).
_RELLENO_PCT = re.compile(r"(?<![a-z])(?:de\s+)?(?:ganancia|margen|utilidad|recargo)(?:\s+de)?(?![a-z])"
                          r"|(?<![a-z])le\s+(?:pongo|subo|cargo|aumento|gano)(?![a-z])")
_BASE_VENTA = re.compile(r"(?<![a-z])(?:sobre|de|del)\s+(?:la\s+|el\s+|cada\s+)?(?:venta|ventas|precio(?! de compra)|lo que (?:vendo|cobro))"
                         r"|(?<![a-z])de lo que (?:vendo|cobro)(?![a-z])")


def leer_porcentaje(texto, *, negativo: bool = False, decimales: int | None = 2, cero_si_no_cambio: bool = False,
                    periodo: str | None = None) -> Lectura:
    """Un porcentaje: «15 %», «quince por ciento», «la mitad» (50), «un tercio» (33,3…, aproximado), «todo» (100),
    «nada» (0), «bajaron 5 %» (direccion="baja"; con negativo=True también «-5 %»). Si dijo sobre qué («sobre el costo»,
    «de lo que cobro») queda en `base` («costo» o «venta»); si no, base None y el skill repregunta. Una moneda o «días»
    son «otra_unidad». Sin «%» se lee igual y `unidad` queda None. «no subió», «sin cambio» = 0 solo con
    cero_si_no_cambio=True (la pregunta de Subo mis precios); «casi todo» es ambiguo.
    periodo: el del campo («anual», «mensual», «dia», «semana»...). «18 % anual» con periodo="anual" → ok y `periodo`
    «ano»; si dijo otro («1,5 % mensual») → «otra_unidad»; si no dijo ninguno → ok y `periodo` None (el skill decide).
    Sin `periodo=`, un período dicho es «otra_unidad» (como siempre)."""
    pre: list[str] = []
    if isinstance(texto, str) and not _digitos_raros(texto):
        s = _norm(texto)
        base = "costo" if _BASE_COSTO.search(s) else None
        if _BASE_VENTA.search(s):
            base = None if base else "venta"
            if base is None and _BASE_COSTO.search(s):
                L = Lectura(AMBIGUO, texto, como=["nombra el costo y la venta a la vez: ¿sobre qué es?"])
                return L
        s2 = _BASE_VENTA.sub(" ", _BASE_COSTO.sub(" ", s)) if base else s
        s2 = _RELLENO_PCT.sub(" ", s2)
        aprox = bool(_APROX.search(s2))
        s3 = " ".join(_APROX.sub(" ", s2).split()).strip(" .,;")
        s3 = re.sub(r"\s*(?:%|por\s*ciento|porciento)$", "", s3).strip()
        if cero_si_no_cambio and s3 in ("no subio", "no subieron", "no cambio", "sin cambio", "no ha subido"):
            return Lectura(OK, texto, Fraction(0), unidad="%", como=[f"dijo «{s3}» = 0 % (el campo lo permite)"])
        if s3 in _FRACCIONES and re.search(r"(?<![a-z])casi(?![a-z])", s2):
            return Lectura(AMBIGUO, texto, aproximado=True, como=[f"«casi {s3}»: no es una cifra"])
        if s3 in _FRACCIONES:
            v, siempre_aprox = _FRACCIONES[s3]
            if v == 0 and aprox:
                return Lectura(AMBIGUO, texto, aproximado=True, como=["«casi nada»: no es una cifra"])
            L = Lectura(OK, texto, Fraction(v), aproximado=aprox or siempre_aprox, unidad="%", base=base,
                        como=[f"dijo «{s3}» = {fmt_numero(Fraction(v))} %"] + (["sin cifra exacta: aproximado"] if siempre_aprox else []))
            return L
        if base:
            pre.append(f"base dicha: {base}")
        texto_leer = s2
    else:
        texto_leer, base = texto, None
    L = _lectura(texto_leer, tipo="porcentaje", decimales=decimales, negativo=negativo, periodo=periodo)
    L.texto, L.base = texto, base
    L.como = pre + L.como
    if L.estado == OK and L.direccion == "baja" and not negativo:
        L.como.append("dijo que bajó: el valor va en positivo y `direccion` lo dice")
    return L


def leer_plazo(texto, unidad: str = "dias", *, entero: bool = False) -> Lectura:
    """Un plazo o cantidad de tiempo en la unidad del campo («dias», «meses», «semanas», «anos», «veces»): «60 días»,
    «al contado» (0 días), «4 de 6» (meses: valor 4, de 6). Otra unidad («dos semanas» en días) es «otra_unidad»: no se
    convierte. Sin unidad dicha se lee igual y `unidad` queda None."""
    if isinstance(texto, str) and not _digitos_raros(texto):
        s = _norm(texto)
        s = re.sub(rf"(?<![a-z])(?:{dict(_UNIDADES)[unidad] if unidad in dict(_UNIDADES) else unidad})(?![a-z])", " ", s)
        m = re.fullmatch(r"(.+?)\s+de\s+(?:los\s+)?(?:(?:ultimos|ultimas)\s+)?(.+)", " ".join(s.split()))
        if m and not re.search(r"(?<![a-z])(mas|menos)\s+de$", m.group(1)):
            a = _lectura(m.group(1), tipo="plazo", unidad=unidad, decimales=0, entero=True)
            b = _lectura(m.group(2), tipo="plazo", unidad=unidad, decimales=0, entero=True)
            if a.estado == OK and b.estado == OK:
                if a.valor > b.valor:
                    return Lectura(AMBIGUO, texto, como=["«N de M» con N mayor que M"])
                a.texto, a.de, a.unidad = texto, b.valor, unidad
                a.como.append(f"«N de M»: {fmt_numero(a.valor)} de {fmt_numero(b.valor)}")
                return a
    L = _lectura(texto, tipo="plazo", unidad=unidad, decimales=None if not entero else 0, entero=entero)
    if L.estado == OK and L.unidad is None and re.search(r"(?<![a-z])contado(?![a-z])", _norm(str(texto))):
        L.unidad = "dias"
    return L


def leer_cifra(texto, unidad: str, **kw) -> Lectura:
    """Despacha por la unidad del campo: "Bs"/"bs", "USD"/"usd", "%", "dias", "meses", "semanas", "anos", "veces", "unidades"."""
    u = _norm(unidad) if isinstance(unidad, str) else unidad
    if u in ("bs", "bolivianos"):
        return leer_monto(texto, "bs", **kw)
    if u in ("usd", "dolares"):
        return leer_monto(texto, "usd", **kw)
    if u == "%":
        return leer_porcentaje(texto, **kw)
    if u in ("unidades", "cantidad", ""):
        return leer_cantidad(texto, **kw)
    return leer_plazo(texto, {"dias": "dias", "dia": "dias", "meses": "meses", "mes": "meses", "semanas": "semanas",
                              "anos": "anos", "veces": "veces"}.get(u, u), **kw)


def cotejar(numero, texto, lector=leer_monto, **kw) -> Lectura:
    """El esquema {numero, texto} de todos los skills: lee `texto` (lo que dijo el dueño) y comprueba que `numero` (la
    cifra que puso la IA, sin separadores) sea esa. Manda el texto:
    - texto «ok» y numero igual → la lectura;  distinto o no numérico → «no_coincide» (el skill se detiene y repregunta);
    - texto ambiguo, ilegible u otra unidad → esa lectura, sin valor (el numero NO se usa);
    - sin texto y sin numero → «falta»;  numero sin texto → «sin_texto» (el skill se detiene).
    Con un aproximado sin cifra exacta («un tercio» = 33,33…) se acepta el numero redondeado a 2 decimales."""
    sin_txt = texto is None or (isinstance(texto, str) and not texto.strip())
    if sin_txt:
        if numero is None:
            return Lectura(FALTA, texto, como=["sin cifra y sin texto"])
        return Lectura(SIN_TEXTO, texto, como=[f"hay cifra ({numero!r}) pero no lo que dijo el dueño"])
    L = lector(texto, **kw)
    if L.estado != OK or L.valor is None:
        return L
    n = numero_json(numero)
    if n is None:
        L.como.append(f"la cifra del JSON ({numero!r}) no es un número")
        L.estado, L.valor = NO_COINCIDE, None
        return L
    if n == L.valor:
        return L
    periodico = any(p not in (2, 5) for p in _factores(L.valor.denominator))
    if periodico and abs(n - round(L.valor, 2)) == 0:
        L.como.append("cifra redondeada a 2 decimales de una fracción sin fin")
        return L
    L.como.append(f"la cifra del JSON ({numero!r}) no es la que dijo ({fmt_numero(L.valor)})")
    L.estado, L.valor = NO_COINCIDE, None
    return L


def _factores(n: int) -> set[int]:
    out, p = set(), 2
    while p * p <= n:
        while n % p == 0:
            out.add(p)
            n //= p
        p += 1
    if n > 1:
        out.add(n)
    return out


# =====================================================================================================================
# Horas y fechas (formato boliviano: día/mes; nunca mes/día)
# =====================================================================================================================
_HORA_PAL = {w: v for w, v in _UNI.items() if v <= 23}
_HW = "|".join(sorted(_HORA_PAL, key=len, reverse=True))
_SUF_H = r"(?:h|hs|hrs|horas)"
_RELLENO_HORA = re.compile(r"^(?:(?:es|son|sera|seran)\s+)?(?:(?:a eso de|a|para|alrededor de)\s+)?(?:las|la)\s+|^(?:a|para)\s+(?=\d)")
_FRANJAS = [  # (nombre, regex): lo que dijo; «mañana» solo vale si dice «de la mañana»
    ("am", r"a\.?\s?m\.?"), ("pm", r"p\.?\s?m\.?"),
    ("manana", r"(?:de|en|por)\s+la\s+manana"), ("tarde", r"(?:de|en|por)\s+la\s+tarde"),
    ("noche", r"(?:de|en|por)\s+la\s+noche"), ("madrugada", r"(?:de|en|por)\s+la\s+madrugada"),
    ("mediodia", r"(?:del|al|a)\s+medio\s?dia|medio\s?dia"), ("medianoche", r"(?:de|a|la)\s+medianoche|media\s?noche|medianoche"),
]
_FRANJAS_RX = [(n, re.compile(rf"(?<![a-z])(?:{rx})(?![a-z])")) for n, rx in _FRANJAS]
_FUZZY_HORA = re.compile(r"(?<![a-z])(?:entre|antes|despues|desde|hasta|o|y pico|y algo|y tantos|y monedas)(?![a-z])")


def _minuto(tok: str) -> int | None:
    """Los minutos dichos en 1 a 59, en cifras o en palabras; None si no lo son."""
    e, v, _ = _leer_numero(tok, 0)
    return int(v) if e == OK and v is not None and 1 <= v <= 59 and v.denominator == 1 else None


def _h24(H: int, franja: str | None) -> tuple[int | None, str]:
    """La hora de 0 a 23 que es `H` dicha con su franja; None si la franja no la decide (no se adivina)."""
    if H == 0 or H >= 13:
        if franja is None:
            return H, "formato de 24 horas"
        buenos = {"tarde": range(13, 20), "noche": range(18, 24), "pm": range(13, 24), "am": range(0, 1),
                  "madrugada": range(0, 1), "medianoche": range(0, 1), "noche0": range(0, 1)}
        if H == 0 and franja == "noche" or H in buenos.get(franja, ()):
            return H, "formato de 24 horas con su franja"
        return None, "la franja no concuerda con la hora de 24 horas"
    if franja is None:
        return H, "sin franja"
    tabla = {"manana": lambda h: h if h <= 11 else None, "am": lambda h: h if h <= 11 else None,
             "tarde": lambda h: 12 if h == 12 else (h + 12 if h <= 8 else None),
             "pm": lambda h: h + 12 if h <= 11 else None,
             "noche": lambda h: 0 if h == 12 else (h if h <= 4 else (h + 12 if h >= 6 else None)),
             "madrugada": lambda h: 0 if h == 12 else (h if h <= 6 else None),
             "mediodia": lambda h: 12 if h == 12 else (h + 12 if h in (1, 2) else None),
             "medianoche": lambda h: 0 if h == 12 else None}
    r = tabla[franja](H)
    return (r, "con franja") if r is not None else (None, f"«{H}» con «{franja}» no se lee con certeza")


def leer_hora(texto, *, distinguir_franja: bool = False) -> Lectura:
    """Una hora del día: «8:30», «8.30», «ocho y media», «ocho y cuarto», «ocho menos cuarto», «a las 8», «20:00», «8 de la
    noche», «cero horas», «8 pm». `hora` = (hora, minuto) en 24 h y `valor` = minutos desde las 00:00 (imprimir(fmt_hora)).
    Sin mañana/tarde («a las 8», «8:30») se lee como la dijo y `franja` queda None: con distinguir_franja=True (cuando al
    skill le importa) queda «ambiguo». Nunca se adivina: «8 horas» (¿duración?), «12 am/pm», «5 de la noche», «mañana»
    (el día) y «8:5», «8,30» son «ambiguo»; «8:61» o «25:00» son «ilegible». Aproximados («como a las 8»): ok con
    `aproximado=True`."""
    como: list[str] = []
    s, hecho = _base(texto, como)
    if hecho is not None:
        if hecho.estado == OK:
            return Lectura(ILEGIBLE, texto, como=["un número suelto del JSON no es una hora: va como texto"])
        return hecho
    L = Lectura(OK, texto, como=como)
    if _DEPENDE.search(s) or _DUDA.search(s):
        L.estado = AMBIGUO
        como.append("dijo que depende o no está seguro: se repregunta")
        return L
    aprox_h = re.compile(r"(?<![a-z])a eso de(?![a-z])")
    if _APROX.search(s) or aprox_h.search(s):
        L.aproximado = True
        s = " ".join(aprox_h.sub(" ", _APROX.sub(" ", s)).split())
        como.append("dicha como aproximada («como a las 8»)")
    if _FUZZY_HORA.search(s):
        L.estado = AMBIGUO
        como.append("un rango, un tope o «y pico»: no es una hora")
        return L
    if re.search(r"(?<![a-z])manana(?![a-z])", s) and not any(rx.search(s) for n, rx in _FRANJAS_RX if n == "manana"):
        L.estado = AMBIGUO
        como.append("«mañana» solo: ¿el día siguiente o la franja? no es una hora")
        return L
    franjas = []
    for n, rx in _FRANJAS_RX:
        m = rx.search(s)
        if m:
            franjas.append(n)
            s = (s[:m.start()] + " " + s[m.end():])
    s = " ".join(s.split()).strip(" ,;")
    if len(set(franjas)) > 1:
        L.estado = AMBIGUO
        como.append("nombra dos franjas")
        return L
    franja = franjas[0] if franjas else None
    L.franja = franja
    s = _RELLENO_HORA.sub("", s).strip()
    if not s and franja in ("mediodia", "medianoche"):
        h = 12 if franja == "mediodia" else 0
        L.valor, L.hora = Fraction(h * 60), (h, 0)
        como.append(f"«{franja}»")
        return L
    H = M = None
    delta, horas_sufijo = 0, False
    m = re.fullmatch(rf"(\d{{1,2}})\s*[:.h]\s*(\d{{2}})(?:\s*{_SUF_H})?", s)
    if m:
        H, M = int(m.group(1)), int(m.group(2))
        como.append("hora y minutos con separador")
    elif re.fullmatch(rf"(?:\d{{1,2}}\s*[:.,h]\s*\d(?!\d)|\d{{1,2}},\d{{2}})(?:\s*{_SUF_H})?", s):
        L.estado = AMBIGUO
        como.append("«8,30», «8:5», «8.5»: ¿8:30, 8:05 o 8,5 horas? no se adivina")
        return L
    elif re.fullmatch(r"\d{3,4}", s):
        L.estado = AMBIGUO
        como.append("«830», «1730»: sin separador no se sabe si es una hora")
        return L
    else:
        m = re.fullmatch(rf"(?P<h>\d{{1,2}}|{_HW})(?:\s+(?:y\s+(?P<y>media|cuarto|\d{{1,2}}|[a-z]+(?:\s+y\s+[a-z]+)?)|menos\s+(?P<m>cuarto|\d{{1,2}}|[a-z]+(?:\s+y\s+[a-z]+)?)|(?P<p>en punto)))?(?:\s+(?P<suf>{_SUF_H}))?", s)
        if not m:
            L.estado = ILEGIBLE
            como.append("no es una hora")
            return L
        H = int(m.group("h")) if m.group("h").isdigit() else _HORA_PAL[m.group("h")]
        horas_sufijo = bool(m.group("suf"))
        tok = m.group("y") or m.group("m")
        if tok:
            if tok in ("media", "cuarto"):
                mins = 30 if tok == "media" else 15
                if m.group("m") and tok == "media":
                    L.estado = ILEGIBLE
                    como.append("«menos media» no se dice")
                    return L
            else:
                mins = _minuto(tok)
                if mins is None:
                    L.estado = AMBIGUO if re.search(r"(?<![a-z])(pico|algo|tantos|tanto)(?![a-z])", tok) else ILEGIBLE
                    como.append("los minutos que siguen no son una cifra clara")
                    return L
                if m.group("h") == "veinte" and m.group("y") and mins <= 3 and tok in _UNI:
                    L.estado = AMBIGUO
                    como.append("«veinte y tres»: ¿20:03 o las 23? no se adivina")
                    return L
            delta = mins if m.group("y") else -mins
        M = 0
    if H > 24 or (M is not None and M > 59):
        L.estado = ILEGIBLE
        como.append("no es una hora (más de 24 horas o de 59 minutos)")
        return L
    if H == 24:
        L.estado = AMBIGUO
        como.append("«24»: ¿medianoche de hoy o 00:00 del día siguiente?")
        return L
    if horas_sufijo and 1 <= H <= 12 and delta == 0 and M == 0:
        L.estado = AMBIGUO
        como.append("«8 horas»: ¿la hora del día o una duración?")
        return L
    h24, c = _h24(H, franja)
    if h24 is None:
        L.estado = AMBIGUO
        como.append(c)
        return L
    if franja is None and 1 <= H <= 12 and distinguir_franja:
        L.estado = AMBIGUO
        como.append("no dijo si es de la mañana, tarde o noche y al skill le importa")
        return L
    total = h24 * 60 + M + delta
    if franja is None and 1 <= H <= 12 and total < 60:
        total += 720  # «una menos cuarto» = 12:45 en el reloj de 12 horas
    total %= 1440
    L.valor, L.hora = Fraction(total), (total // 60, total % 60)
    como.append(c + (": como la dijo, sin decidir mañana o tarde" if franja is None and 1 <= H <= 12 else ""))
    return L


_MESES = {"enero": 1, "ene": 1, "febrero": 2, "feb": 2, "marzo": 3, "mar": 3, "abril": 4, "abr": 4, "mayo": 5, "may": 5,
          "junio": 6, "jun": 6, "julio": 7, "jul": 7, "agosto": 8, "ago": 8, "septiembre": 9, "setiembre": 9, "sep": 9,
          "sept": 9, "set": 9, "octubre": 10, "oct": 10, "noviembre": 11, "nov": 11, "diciembre": 12, "dic": 12}
_MES_RX = "|".join(sorted(_MESES, key=len, reverse=True))
_FUZZY_FECHA = re.compile(r"(?<![a-z])(?:entre|antes|despues|desde|hasta|durante|o|y|proxim[oa]s?|pasad[oa]s?|fin|finales|"
                          r"principios?|mediados|lunes|martes|miercoles|jueves|viernes|sabado|domingo|semana|mes|ano|"
                          r"quincena|dias|semanas|meses|pronto|luego|tarde|temprano|ahora)(?![a-z])")


def _como_hoy(hoy) -> _dt.date:
    if isinstance(hoy, _dt.datetime):
        return hoy.date()
    if isinstance(hoy, _dt.date):
        return hoy
    if isinstance(hoy, str):
        try:
            return _dt.date.fromisoformat(hoy.strip())
        except ValueError:
            pass
    raise TypeError("leer_fecha necesita `hoy` (una date o «AAAA-MM-DD»): no se usa la fecha del sistema")


def _sumar_meses(d: _dt.date, n: int) -> _dt.date | None:
    t = d.year * 12 + d.month - 1 + n
    try:
        return d.replace(year=t // 12, month=t % 12 + 1)
    except ValueError:
        return None  # «en un mes» desde el 31: no hay ese día


def _num_fecha(tok: str) -> int | None:
    t = re.sub(r"(?<=\d)(?:ro|ero|vo|do|er)$", "", tok.strip())
    if t in ("primero", "primer", "un", "una", "uno"):
        return 1
    e, v, _ = _leer_numero(t, 0)
    return int(v) if e == OK and v is not None and v.denominator == 1 and 0 <= v <= 3650 else None


def leer_fecha(texto, hoy) -> Lectura:
    """Una fecha dicha, en formato boliviano día/mes (nunca mes/día): «03/04» es el 3 de abril, «15 de enero», «15 de enero
    de 2027», «el 3», «hoy», «ayer», «mañana», «en dos semanas», «hace 3 días». `hoy` es OBLIGATORIO (una date o
    «AAAA-MM-DD»): nunca se usa la fecha del sistema. `fecha` es la date y `valor` su número de día (imprimir(fmt_fecha)).
    Lo que no dijo se toma de `hoy` y `completado` lo dice: sin año → («anio»,); solo el día («el 3») → («mes», «anio»);
    el skill decide si una fecha ya pasada vale. Es «ambiguo» lo que no se lee con certeza: «04/13» (no es mes), «31/04»
    (no existe), «el lunes», «la semana que viene», «antes del 15», «entre el 3 y el 5», «en un mes» desde el 31.
    «Como el 15»: ok con `aproximado=True`. Una cifra suelta del JSON no es una fecha."""
    hoy = _como_hoy(hoy)
    como: list[str] = []
    s, hecho = _base(texto, como)
    if hecho is not None:
        if hecho.estado == OK:
            return Lectura(ILEGIBLE, texto, como=["un número suelto del JSON no es una fecha: va como texto"])
        return hecho
    L = Lectura(OK, texto, como=como)
    if _DEPENDE.search(s) or _DUDA.search(s):
        L.estado = AMBIGUO
        como.append("dijo que depende o no está seguro: se repregunta")
        return L
    if _APROX.search(s):
        L.aproximado = True
        s = " ".join(_APROX.sub(" ", s).split())
        como.append("dicha como aproximada («como el 15»)")
    s = s.replace("º", "").replace("°", "")

    def listo(d: _dt.date, completado=None, nota=""):
        L.fecha, L.valor = d, Fraction(d.toordinal())
        L.completado = completado
        como.append(nota or "fecha completa")
        return L

    def no(estado, nota):
        L.estado = estado
        como.append(nota)
        return L

    rel = {"hoy": 0, "el dia de hoy": 0, "ayer": -1, "anteayer": -2, "antier": -2, "antes de ayer": -2, "manana": 1,
           "el dia de manana": 1, "pasado manana": 2}
    if s in rel:
        return listo(hoy + _dt.timedelta(days=rel[s]), nota=f"«{s}» relativo a hoy ({hoy.isoformat()})")
    m = re.fullmatch(r"(?:(?P<a>en|dentro de)\s+|(?P<b>hace)\s+)(?P<n>\d+|[a-z]+(?:\s+y\s+[a-z]+)?)\s+(?P<u>dias?|semanas?|mes(?:es)?|anos?)"
                     r"|(?P<n2>\d+|[a-z]+)\s+(?P<u2>dias?|semanas?|mes(?:es)?|anos?)\s+(?P<c>atras|despues)", s)
    if m:
        n_txt, u = (m.group("n") or m.group("n2")), (m.group("u") or m.group("u2"))
        pasado = bool(m.group("b") or m.group("c") == "atras")
        n = _num_fecha(n_txt)
        if n is None:
            return no(AMBIGUO, "no se entiende cuántos («media semana», «unos días»)")
        n = -n if pasado else n
        if u.startswith("dia"):
            d = hoy + _dt.timedelta(days=n)
        elif u.startswith("semana"):
            d = hoy + _dt.timedelta(weeks=n)
        elif u.startswith("mes"):
            d = _sumar_meses(hoy, n)
        else:
            d = _sumar_meses(hoy, 12 * n)
        if d is None:
            return no(AMBIGUO, "ese día no existe en el mes de llegada: no se redondea")
        return listo(d, nota=f"relativo a hoy ({hoy.isoformat()}): {s}")
    if _FUZZY_FECHA.search(s):
        return no(AMBIGUO, "un día de la semana, un rango, un tope o algo impreciso: no es una fecha")
    s = re.sub(r"^(?:(?:para|es|fue|sera)\s+)?(?:(?:el|este)\s+)?(?:dia\s+)?", "", s).strip()
    s = re.sub(r"(?<=\d)(?:ro|ero|vo|do|er)(?![a-z])", "", s)
    if re.fullmatch(rf"(?:{_MES_RX})\.?(?:\s+(?:de|del)?\s*\d{{4}})?", s):
        return no(AMBIGUO, "solo dijo el mes: falta el día")
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        a, mes, dia = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(\d{1,2})\s*([/\-.])\s*(\d{1,2})(?:\s*\2\s*(\d{4}|\d{2}))?", s)
        if m:
            if m.group(2) == "." and not m.group(4):
                return no(AMBIGUO, "«3.4»: un punto con dos partes no es una fecha clara")
            dia, mes = int(m.group(1)), int(m.group(3))
            a = (int(m.group(4)) + (2000 if len(m.group(4)) == 2 else 0)) if m.group(4) else None
        else:
            m = re.fullmatch(rf"(\d{{1,2}}|primero|[a-z]+(?:\s+y\s+[a-z]+)?)\s+(?:de\s+)?(?P<mes>{_MES_RX})\.?(?:\s+(?:de|del)?\s*(\d{{4}}))?", s)
            if m:
                dia = _num_fecha(m.group(1))
                if dia is None:
                    return no(ILEGIBLE, "el día no es una cifra")
                mes = _MESES[m.group("mes")]
                a = int(m.group(3)) if m.group(3) else None
            else:
                m = re.fullmatch(r"(\d{1,2}|primero|[a-z]+(?:\s+y\s+[a-z]+)?)", s)
                dia = _num_fecha(m.group(1)) if m else None
                if dia is None:
                    return no(ILEGIBLE, "no es una fecha")
                if not 1 <= dia <= 31:
                    return no(AMBIGUO, "un día que no existe")
                try:
                    d = hoy.replace(day=dia)
                except ValueError:
                    return no(AMBIGUO, f"el mes de hoy no tiene día {dia}")
                return listo(d, ("mes", "anio"), f"solo dijo el día: se toma el mes y el año de hoy ({hoy.isoformat()})")
    if not 1 <= mes <= 12:
        return no(AMBIGUO, f"el mes {mes} no existe: formato día/mes; ¿invirtió día y mes?")
    if a is not None and not 2000 <= a <= 2100:
        return no(AMBIGUO, f"el año {a} no se lee con certeza")
    try:
        d = _dt.date(a or hoy.year, mes, dia)
    except ValueError:
        return no(AMBIGUO, "esa fecha no existe en el calendario")
    if a is None:
        return listo(d, ("anio",), f"sin año: se toma el de hoy ({hoy.year}); formato día/mes")
    return listo(d, nota="fecha completa en formato día/mes")


# =====================================================================================================================
# Frases libres: ¿traen una cifra?
# =====================================================================================================================
_NUM_PALABRA = (set(_UNI) | set(_DEC) | set(_CEN) | {
    "mil", "miles", "millon", "millones", "millar", "millares", "centenar", "centenares", "decena", "decenas", "docena",
    "docenas", "cientos", "billon", "billones", "trillon", "doble", "dobles", "mitad", "triple", "cuadruple", "quintuple",
    "par", "pares", "medio", "media", "tercio", "tercios", "tercer", "tercero", "tercera", "segundo", "segunda", "cuarta",
    "quinto", "quinta", "sexto", "sexta", "septimo", "octavo", "noveno", "decimo", "quincena", "quincenas", "trimestre",
    "trimestres", "bimestre", "semestre", "cuatrimestre", "decada", "lustro", "cuarto", "cuartos", "decima", "decimas",
    "centena", "centenas", "veintena", "veintenas", "treintena", "onceavo", "doceavo", "quintas", "quintos", "sextos",
    "sextas", "octavos", "novenos"}) - {"un", "uno", "una"}
_ATOMOS = sorted(set(_UNI) | set(_DEC) | set(_CEN) | {"mil", "millon", "millones"}, key=len, reverse=True)
_PEGADAS = re.compile(rf"(?:{'|'.join(_ATOMOS)})(?:(?:y|i)?(?:{'|'.join(_ATOMOS)}))+")
_TANTOS = re.compile(r"(?<![a-z])(?!entretant)[a-z]{3,}tant[oa]s?(?![a-z])")
_ROMANO = re.compile(r"(?=[IVXLCDM]{2,}$)M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})")
_ROMANO_NO = {"MI", "DI", "LI", "MID", "DIC", "CIVIL", "MIX", "VID", "CID", "LID", "DIM", "MIL"}
_UN_PLAZO = re.compile(r"(?<![a-z])(un|una|uno)\s+(dia|semana|mes|ano|cuota|cuotas|quincena|trimestre|semestre|par)(?![a-z])")
_LATINA = re.compile(r"[a-zA-ZáéíóúüñÁÉÍÓÚÜÑ]")


def buscar_multiplicadores(texto) -> list[tuple[str, Fraction | None]]:
    """[(«se triplica», 3), («el doble», 2), («tres veces más», None)...]: cifras relativas dichas en palabras."""
    if not isinstance(texto, str):
        return []
    s = _norm(texto)
    s = _NO_MULT.sub(" ", s)
    out = []
    for m in _MULT.finditer(s):
        idx = int(next(k for k, v in m.groupdict().items() if v)[1:])
        out.append((m.group(0), _MULT_FIJO[idx][1]))
    return out


def cifras_en_frase(texto) -> list[tuple[str, str]]:
    """Para frases libres que NO pueden traer cifras (las escribe la IA y salen impresas): devuelve cada hallazgo como
    (fragmento, tipo). Vacío = la frase no trae cifras. Detecta dígitos, «%», monedas, números en palabras y pegados
    («dosmil»), multiplicadores («se triplica»), «-tantos», romanos, ordinales, fracciones («un tercio»), «un año»,
    dígitos de otro alfabeto («½», «²») y letras de otro alfabeto que imitan latinas («dоs» con «о» cirílica).
    Las fechas no se excluyen: si el skill acepta fechas, las quita antes."""
    if not isinstance(texto, str):
        return []
    out: list[tuple[str, str]] = []
    if _digitos_raros(texto):
        out.append(("".join(c for c in texto if (c.isdigit() or c.isnumeric()) and not "0" <= c <= "9"), "dígito de otro alfabeto"))
    otras = [c for c in texto if c.isalpha() and not _LATINA.match(c)]
    if otras:
        out.append(("".join(otras), "letra de otro alfabeto"))
    s = _norm(texto)
    for m in re.finditer(r"\d[\d.,]*", s):
        out.append((m.group(0), "dígitos"))
    for m in re.finditer(r"%|por\s*ciento", s):
        out.append((m.group(0), "porcentaje"))
    for rx in (_MONEDA_BS, _SIMBOLO_USD):  # «por el dólar» se puede decir; «$», «USD» y «Bs» van con una cifra
        for m in rx.finditer(s):
            out.append((m.group(0), "moneda"))
    for frag, f in buscar_multiplicadores(texto) + buscar_multiplicadores(texto.replace("-", "").replace("\u2010", "")):
        out.append((frag, "multiplicador"))
    sin_guion = s.replace("-", "")
    for m in _TANTOS.finditer(sin_guion):
        out.append((m.group(0), "aproximado en palabras («-tantos»)"))
    for w in re.findall(r"[a-z]+", sin_guion):
        if w in _NUM_PALABRA:
            out.append((w, "número en palabras"))
        elif _PEGADAS.fullmatch(w):
            out.append((w, "número en palabras pegado"))
    for w in re.findall(r"[A-Za-z]+", texto):
        if w not in _ROMANO_NO and _ROMANO.fullmatch(w):
            out.append((w, "número romano"))
    for m in _UN_PLAZO.finditer(s):
        out.append((m.group(0), "un plazo («un año», «una cuota»)"))
    vistos, final = set(), []
    for h in out:
        if h not in vistos:
            vistos.add(h)
            final.append(h)
    return final
