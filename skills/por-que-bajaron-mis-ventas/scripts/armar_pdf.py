# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Arma el PDF de «¿Por qué bajaron mis ventas?» con el molde de tuGerente.

TODO el texto del PDF lo escribe este script, desde las plantillas de references/reglas.md. La IA solo llena campos
estructurados del JSON (references/entrega.md): códigos de opción, montos en Bs, cifras que dijo el dueño (`dijo`), el
perfil (rubro, ciudad, quién te ayuda) y el nombre del negocio, y todos se validan. El script hace también TODAS las
cuentas, ordena las causas con las reglas de reglas.md y elige el color (cuánto bajaron). Con solo respuestas no se puede
afirmar la causa: el PDF dice siempre «más probables». Este diagnóstico no lee archivos: son seis preguntas.

Uso:
    uv run scripts/armar_pdf.py ventas.json ventas.pdf            # PDF
    uv run scripts/armar_pdf.py ventas.json ventas.pdf --texto    # PDF y además ventas.txt
    uv run scripts/armar_pdf.py ventas.json --solo-texto          # solo el texto, por pantalla
    uv run scripts/armar_pdf.py ventas.json --calcular            # solo el color y las causas ordenadas
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import re
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

SKILL = "por-que-bajaron-mis-ventas"
TITULO = "¿Por qué bajaron mis ventas?"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
NOMBRE_COLOR = {"amarillo": "Amarillo", "rojo": "Rojo"}
CANALES = ("claude", "chatgpt", "whatsapp")
PERMITIDAS = {"canal", "ya_es_cliente", "negocio", "nombre_confirmado", "perfil", "respuestas", "montos", "dijo", "aproximadas"}
MONTOS_OK = ("ventas_antes_bs", "ventas_ahora_bs")
SIN_ARCHIVOS = ("Este diagnóstico no lee archivos: son seis preguntas. Si el dueño dio un archivo de ventas, no lo uses y "
                "haz la pregunta 1 (¿cuánto bajaron tus ventas?). Quita archivo_ventas, columnas_ventas y archivo_confirmado del JSON.")
MENSAJE_EXTRA = ("«{k}» no va en el JSON: el script escribe todo el texto del PDF (el resumen, el veredicto, las causas, el primer paso y "
                 "el cierre). Usa solo los campos de references/entrega.md (respuestas, montos, dijo, perfil, negocio, "
                 "ya_es_cliente, aproximadas, canal).")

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




# --- Reglas (references/reglas.md) -------------------------------------------------------------------------------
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


def _json_de(ruta: Path, n: int) -> dict:
    bloques = re.findall(r"```json\s*(\{.*?\})\s*```", ruta.read_text(encoding="utf-8"), re.DOTALL)
    return json.loads(bloques[n])


def leer_reglas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 0)


def leer_plantillas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 1)


_CACHE: dict = {}


def M() -> dict:
    """Los mensajes cortos que escribe el script (cuentas, avisos, filas «revisar»): están en references/reglas.md, no aquí."""
    if "m" not in _CACHE:
        _CACHE["m"] = leer_plantillas()["mensajes"]
    return _CACHE["m"]


def leer_siguientes(ruta: Path = RAIZ_SKILL / "references" / "siguientes.md") -> dict:
    return _json_de(ruta, 0)


def siguiente_diagnostico(causa: str, S: dict | None = None) -> str | None:
    """El primer diagnóstico ACTIVO de la lista de la causa (references/siguientes.md); None si no hay."""
    S = S or leer_siguientes()
    cfg = S["por_causa"].get(causa) or {}
    for clave in cfg.get("orden", []):
        if S["skills"].get(clave, {}).get("activo"):
            return cfg["texto"][clave]
    return None


def _coma(t: str) -> str:
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def _a_centavos(x: float) -> float:
    return math.floor(x * 100 + 0.5) / 100  # mitad hacia arriba, no «al par»


def fmt(x: float, unidad: str = "Bs") -> str:
    """Formato de Bolivia: punto de miles, coma decimal. Los bolivianos llevan sus centavos cuando los hay: lo que se ve es lo
    que se comparó, así que dos montos distintos nunca se ven iguales."""
    if unidad == "Bs":
        r = _a_centavos(x)
        return "Bs " + _coma(f"{r:,.0f}" if r == int(r) else f"{r:,.2f}")
    r = round(x, 1)
    return _coma(f"{r:,.0f}" if r == int(r) else f"{r:,.1f}") + (" %" if unidad == "%" else " días")


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


# --- Cifras: un monto o un número se lee o no se lee; nunca se adivina ---------------------------------------------
_UNIDADES = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8, "nueve": 9,
             "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16, "diecisiete": 17,
             "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21, "veintiuna": 21, "veintidos": 22,
             "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27, "veintiocho": 28,
             "veintinueve": 29}
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
_CIENTOS = {"cien": 100, "ciento": 100, "doscientos": 200, "trescientos": 300, "cuatrocientos": 400, "quinientos": 500,
            "seiscientos": 600, "setecientos": 700, "ochocientos": 800, "novecientos": 900}


def _quita_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _monto_aprox(texto) -> bool:
    """El dueño dijo el monto con «más o menos», «como», «unos», «aprox.»: es esa cifra, marcada como aproximada."""
    return C.es_aproximado(texto)


def _lectura_a_estado(L) -> tuple[str, float | None]:
    """Del lector único al par de siempre: ('ok', x) si hay una cifra dicha (exacta o aproximada; lo aproximado se marca aparte);
    ('ambiguo', None) si podría ser otra cifra («12.50», «12 500», «18 mil y algo»); ('ilegible', None) para lo demás (otra moneda,
    otra unidad, no es cifra, «no sé»). Nunca se propone otra cifra: se pide completa."""
    if L.se_lee:
        return "ok", _a_centavos(float(L.valor))
    return ("ambiguo" if L.estado == "ambiguo" else "ilegible"), None


def _estado_monto(v) -> tuple[str, float | None]:
    """Un monto en Bs, leído con el lector único (convención de Bolivia). Un número JSON (9000.5) es lo que es: los centavos no son miles."""
    if isinstance(v, bool) or v is None:
        return "ilegible", None
    if isinstance(v, (int, float)):
        n = C.numero_json(v)
        if n is None or n < 0 or n > C.MAXIMO or 0 < n < Fraction(1, 100):
            return "ilegible", None
        return "ok", _a_centavos(float(n))
    return _lectura_a_estado(C.leer_monto(v, "bs"))


def _monto(v) -> float | None:
    """Un monto en Bs legible sin duda; None si no."""
    est, x = _estado_monto(v)
    return x if est == "ok" else None


def _num(v) -> float | None:
    x = _monto(v)
    return x if x is not None and x >= 0 else None


def _por_cortes(x: float, cortes: list, resto: str) -> str:
    for op, lim, codigo in cortes:
        if (op == "<" and x < lim) or (op == "<=" and x <= lim) or (op == ">=" and x >= lim):
            return codigo
    return resto


def _dec_txt(x: float, k: int | None = None) -> str:
    """Un número con coma decimal: con k decimales, o hasta 9 sin ceros de sobra."""
    s = f"{x:.9f}" if k is None else f"{x:.{k}f}"
    if k is None:
        s = s.rstrip("0").rstrip(".")
    return _coma(s)


def _pct_txt(x: float, cortes: list | None = None, resto: str = "") -> str:
    """Un porcentaje con los decimales mínimos (de 1 a 9) con que lo mostrado está a menos de 0,005 del valor real y cae en la misma
    opción: 10,004 % no se muestra como «10 %» ni 9,96 % como «10 %». Lo mostrado es lo comparado."""
    clase = (lambda v: _por_cortes(v, cortes, resto)) if cortes else (lambda v: None)
    for k in range(1, 10):
        r = round(x, k)
        if abs(r - x) < 0.005 and clase(r) == clase(x) and (r != 0 or x == 0) and (r != 100 or x == 100):
            s = _dec_txt(r, k)
            return (s.rstrip("0").rstrip(",") if "," in s else s) + " %"
    return _dec_txt(x) + " %"


def derivar(q: str, d: dict, montos: dict):
    """Si el dueño dio montos en Bs, el script hace la cuenta y elige la opción: (código, cuenta para mostrar).
    Si dio un monto pero no se puede hacer la cuenta: {"falta": [...], "ilegible": [...], "ambiguo": [...], "cero": [...]} y la
    pregunta queda en «revisar»; el código de la IA no pasa. Nunca se propone una cifra: se pide completa."""
    der = d.get("derivar")
    if not der:
        return None
    claves = [der["num"], der["den"]]
    if not any(montos.get(k) not in (None, "") for k in claves):
        return None
    falta, ilegible, ambiguo, val = [], [], [], {}
    for k in claves:
        if montos.get(k) in (None, ""):
            falta.append(k)
            continue
        est, x = _estado_monto(montos[k])
        if est == "ok":
            val[k] = x
        elif est == "ambiguo":
            ambiguo.append(k)
        else:
            ilegible.append(k)
    if falta or ilegible or ambiguo:
        return {"falta": falta, "ilegible": ilegible, "ambiguo": ambiguo, "cero": []}
    ahora, antes = val[der["num"]], val[der["den"]]
    if not antes:
        return {"falta": [], "ilegible": [], "ambiguo": [], "cero": [der["den"]]}
    cfg = d["cifra"]
    cruda = (antes - ahora) / antes * 100
    caida = max(round(cruda, 9), 1e-9) if cruda > 0 else round(cruda, 9)  # una baja real nunca se ve como 0
    m = M()
    # «unos 18 mil»: todo lo que sale de un monto aproximado (ese monto, el porcentaje, «se mantuvieron») lleva «cerca de»: con el monto
    # real unos pesos más o menos, esas cifras cambian
    ap = {k: _monto_aprox(montos.get(k)) for k in claves}
    aprox = any(ap.values())
    mo = lambda k, x: m["monto_aprox"].format(monto=fmt(x)) if ap[k] else fmt(x)  # noqa: E731
    f_ahora, f_antes = mo(der["num"], ahora), mo(der["den"], antes)
    sufijo = "_aprox" if aprox else ""
    if caida <= 0:
        sube = max(round(-cruda, 9), 1e-9) if ahora > antes else 0
        if sube == 0:
            return "no_bajaron", m["cuenta_igual" + sufijo].format(ahora=f_ahora, antes=f_antes), {"tipo": "igual", "aprox": aprox}
        pct = m["menos_de"] if sube < 1e-6 else _pct_txt(sube)
        return ("no_bajaron", m["cuenta_subieron" + sufijo].format(ahora=f_ahora, antes=f_antes, pct=pct), {"tipo": "subieron", "pct": pct, "aprox": aprox})
    if aprox and caida < 1e-6:
        return _por_cortes(caida, cfg["cortes"], cfg["resto"]), m["cuenta_poco_aprox"].format(ahora=f_ahora, antes=f_antes), {"tipo": "bajaron", "aprox": aprox}
    return (_por_cortes(caida, cfg["cortes"], cfg["resto"]),
            m["cuenta_baja" + sufijo].format(ahora=f_ahora, antes=f_antes, pct=(m["menos_de"] if caida < 1e-6 else _pct_txt(caida, cfg["cortes"], cfg["resto"]))),
            {"tipo": "bajaron", "aprox": aprox})


# --- `dijo`: cada cifra del dueño va estructurada; el script la lee, la compara y la escribe ---------------------------
_ES_PORCENTAJE = re.compile(r"(?i)%|por\s*ciento|porciento")
_ES_MESES = re.compile(r"(?i)\bmes(?:es)?(?![a-záéíóúñ])")
_OTRA_UNIDAD_TIEMPO = re.compile(r"(?i)\b(?:d[ií]as?|semanas?|a[nñ]os?|horas?|quincenas?|fines? de semana)(?![a-záéíóúñ])")
_MONEDA = re.compile(r"(?i)(?<![\wáéíóúñ])(?:bs\.?|boliviano[s]?|d[oó]lar(?:es)?|usd|pesos?|euros?)(?![\wáéíóúñ])|\$")
_UNIDAD_DICHA = re.compile(r"(?i)\s*(?:%|por\s*ciento|porciento|meses|mes)(?![a-záéíóúñ])")
_NADA_DICHO = re.compile(r"(?<![a-z])(?:nada|ningun[oa]?|nadie)(?![a-z])")
_DIR_BAJA = re.compile(r"\b(?:bajaron|bajo|bajamos|bajado|cayeron|cayo|disminuyeron|bajas?)\b")
_DIR_SUBE = re.compile(r"\b(?:subieron|subio|subimos|subido|crecieron|crecio|aumentaron|aumento|suben?)\b")


def _direccion(texto: str) -> tuple[str, int | None]:
    """«bajaron 30 %» → («30 %», 1); «subieron 5 %» → («5 %», -1); sin verbo → (texto, 1); bajaron y subieron → (texto, None)."""
    k = _sin_tildes(texto)
    baja, sube = bool(_DIR_BAJA.search(k)), bool(_DIR_SUBE.search(k))
    if baja and sube:
        return texto, None
    limpio = _DIR_SUBE.sub(" ", _DIR_BAJA.sub(" ", k))
    limpio = re.sub(r"\bun(?=\s+\d)", " ", limpio)
    return " ".join(limpio.split()), (-1 if sube else 1)


def _leer_dicha(texto: str, con_direccion: bool, unidad: str = "%"):
    """El `texto` de una cifra de `dijo` («30», «treinta por ciento», «unos 2 meses», «12,5 %», «subieron 5 %») leído con el lector único
    según la unidad de la pregunta («%» o «meses»). Devuelve (lectura, estado, valor, signo): estado «ok», «ambiguo» o «ilegible»;
    el signo es -1 si dijo que subieron (solo donde la pregunta lleva dirección). Una fracción sin fin («un tercio») no se imprime:
    queda ambigua."""
    L = C.leer_porcentaje(texto) if unidad == "%" else C.leer_plazo(texto, "meses")
    if L.estado == "ok" and L.valor is not None:
        # Lo que se deja en «revisar» (no se imprime una cifra que el dueño no dijo): una palabra que vale una cifra («la mitad»,
        # «todo», y también «nada»/«ninguno»: puede ser «no bajaron» o «no sé nada»), un «N de M» («4 de 6» no es un plazo ni un
        # porcentaje: es una proporción), un porcentaje de otra base («100 % de lo que cobro») y una dirección sin el verbo
        # (bajaron, subieron...) que dice a qué lado va («10 % menos», «crecimos 5 %»).
        palabra = (L.valor != 0 and any(c.startswith("dijo «") for c in L.como)) or bool(_NADA_DICHO.search(_sin_tildes(texto)))
        sin_verbo = L.direccion and not (_DIR_BAJA.search(_sin_tildes(texto)) or _DIR_SUBE.search(_sin_tildes(texto)))
        if palabra or L.base or sin_verbo or getattr(L, "de", None) is not None:
            return L, "ilegible", None, 1
    signo = 1
    if L.estado == "ok" and L.direccion and not con_direccion:
        return L, "ilegible", None, 1  # «bajaron 5» donde la pregunta no habla de subir o bajar
    if L.estado == "ok" and L.direccion == "sube":
        signo = -1
    est, x = _lectura_a_estado(L)
    if est == "ok" and (L.valor * 100).denominator != 1:
        return L, "ambiguo", None, signo
    return L, est, x, signo


def _leer_cifra_dicha(texto: str, con_direccion: bool, unidad: str = "%") -> tuple[str, float | None, int]:
    """(estado, valor, signo) de `_leer_dicha`."""
    _, est, x, signo = _leer_dicha(texto, con_direccion, unidad)
    return est, x, signo


def leer_dijo(e: dict, R: dict) -> dict:
    """[{"pregunta": "caida", "numero": 30, "texto": "treinta por ciento", "unidad": "%", "aproximado": false}] → {pregunta: {...}}.
    Cada cifra lleva `texto` (lo que dijo el dueño): el script lo lee y lo compara con `numero`; si falta el texto, la unidad que dijo
    no es la de la pregunta o no coinciden, se detiene (SystemExit). Un texto ambiguo («0,500», «dos, tres») o fuera de rango deja
    esa pregunta en revisar. «subieron 5 %» va con número negativo (solo en `caida`)."""
    crudo = e.get("dijo")
    if crudo in (None, [], {}):
        return {}
    if not isinstance(crudo, list):
        raise SystemExit("«dijo» es una lista de {pregunta, numero, texto, unidad, aproximado}, no texto (references/entrega.md).")
    out = {}
    for item in crudo:
        if not isinstance(item, dict) or set(item) - {"pregunta", "numero", "texto", "unidad", "aproximado"}:
            raise SystemExit("«dijo»: cada cifra es {pregunta, numero, texto, unidad, aproximado} y nada más.")
        q = item.get("pregunta")
        cfg = (R["preguntas"].get(q) or {}).get("cifra") if isinstance(q, str) else None
        if cfg is None:
            con = [k for k, v in R["preguntas"].items() if v.get("cifra")]
            raise SystemExit(f"«dijo»: la pregunta «{q}» no tiene una cifra (usa: {', '.join(con)}).")
        if q in out:
            raise SystemExit(f"«dijo»: la pregunta «{q}» viene dos veces.")
        if item.get("unidad") != cfg["unidad"]:
            raise SystemExit(f"«dijo»: la unidad de «{q}» es «{cfg['unidad']}».")
        if not isinstance(item.get("aproximado"), bool):
            raise SystemExit("«dijo»: «aproximado» es true o false.")
        n, txt = item.get("numero"), item.get("texto")
        if txt in (None, "") and n is None:
            continue  # sin cifra: la pregunta queda como estaba (revisar o su opción)
        if not isinstance(txt, str) or not txt.strip() or len(txt) > 40 or any(ord(c) < 32 for c in txt):
            raise SystemExit(f"«dijo»: falta el «texto» de «{q}» (lo que dijo el dueño, en una línea corta, por ejemplo «30 %» o «dos meses»); "
                             "repregúntale y escríbelo tal cual (references/entrega.md).")
        u = cfg["unidad"]
        if _MONEDA.search(txt):
            raise SystemExit(f"«dijo»: «{q}» se mide en {'por ciento' if u == '%' else u} y el dueño dijo «{txt[:40]}», que es dinero; si dio montos en bolivianos "
                             "van en `montos`, no en `dijo`. Repregúntale la cifra de esa pregunta.")
        mal = (u == "%" and (_ES_MESES.search(txt) or _OTRA_UNIDAD_TIEMPO.search(txt))) or \
              (u != "%" and (_ES_PORCENTAJE.search(txt) or _OTRA_UNIDAD_TIEMPO.search(txt)))
        if mal:
            extra = (" Si solo sabe cuánto fue en semanas o días, usa el botón de `respuestas` («Menos de 1 mes» si fue menos de un mes) "
                     "y no pongas `dijo`." if q == "desde" else "")
            raise SystemExit(f"«dijo»: «{q}» se mide en {'por ciento' if u == '%' else u} y el dueño dijo «{txt[:40]}», otra unidad; "
                             f"repregúntale y escribe la cifra de esa pregunta.{extra}")
        L, est, x, signo = _leer_dicha(txt, bool(cfg.get("direccion")), u)
        aprox = item["aproximado"] or L.aproximado
        num = None
        if est == "ok":
            ok_n = isinstance(n, (int, float)) and not isinstance(n, bool)
            if ok_n:
                try:
                    ok_n = math.isfinite(n)
                except OverflowError:
                    ok_n = False
            coincide = ok_n and C.cotejar(signo * n, txt, lector=lambda t: L).estado == "ok"
            if not coincide:
                raise SystemExit(f"«dijo.{q}»: la cifra {str(n)[:20]} no coincide con lo que dijo el dueño («{txt[:40]}» se lee "
                                 f"{signo * x:g}; «subieron» va con número negativo). Repregúntale y escribe cifra y texto otra vez.")
            tope = cfg["max"] if signo > 0 else cfg.get("max_sube", 0)
            if 0 <= x <= tope and not (x == 0 and aprox):  # «cerca de 0 %» no es una cifra: queda en revisar
                num = round(signo * x, 9) + 0.0  # «subieron 0 %» es 0, sin signo
        # «nada»/«ninguno» en «cuánto bajaron»: no es una cifra (puede ser «no bajaron» o «no sé nada»); se repregunta con esa pregunta
        out[q] = {"numero": num, "unidad": u, "aprox": aprox, "nada": q == "caida" and num is None and bool(_NADA_DICHO.search(_sin_tildes(txt)))}
    return out


def _num_txt(n: float) -> str:
    return _coma(f"{n:,.0f}" if float(n).is_integer() else f"{n:,.9f}".rstrip("0").rstrip("."))


def frase_cifra(c: dict) -> str:
    m = M()
    if c["numero"] < 0:  # «subieron 5 %»
        f = m["cifra_sube"].format(n=_num_txt(-c["numero"]))
        return m["aprox_sube"].format(n=_num_txt(-c["numero"])) if c["aprox"] else f
    clave = "mes_uno" if c["unidad"] == "meses" and c["numero"] == 1 else c["unidad"]
    f = m["cifra"][clave].format(n=_num_txt(c["numero"]))
    return m["aprox"][clave if clave in m["aprox"] else c["unidad"]].format(x=f) if c["aprox"] else f


# --- Evaluación --------------------------------------------------------------------------------------------------
def _falta_item(q: str, d: dict, info: dict | None) -> dict:
    """Un dato que falta, que no se pudo leer o que es ambiguo, con la frase que lo dice (nunca con una cifra propuesta)."""
    m, dato = M(), d["dato"]
    item = {"q": q, "dato": dato, "como": d["como"], "tipo": "falta", "msg": m["falta"].format(dato=dato)}
    if not info:
        return item
    nom = lambda k: m["montos"].get(k, dato)
    if info.get("cero"):
        k = info["cero"][0]
        item.update(tipo="cero", como=m["cero_como"].format(monto=nom(k)), msg=m["cero"].format(monto=nom(k)))
    elif info.get("ambiguo"):
        k = info["ambiguo"][0]
        item.update(tipo="ambiguo", como=m["ambiguo_como"].format(monto=nom(k)), msg=m["ambiguo"].format(monto=nom(k)))
    elif info.get("nada"):  # «nada» en cuánto bajaron: se pregunta si no bajaron (nunca se lee 0 %)
        item.update(tipo="ilegible", como=m["caida_nada_como"], msg=m["caida_nada"])
    elif info.get("ilegible_cifra"):  # una cifra dicha (porcentaje, meses) fuera de rango o ilegible: pide SU unidad, no bolivianos
        item.update(tipo="ilegible", como=m["cifra_ilegible_como"].format(dato=dato, unidad=m["unidad_nombre"][d["cifra"]["unidad"]]),
                    msg=m["no_pude_leer"].format(monto=dato))
    elif info.get("ilegible"):
        k = info["ilegible"][0]
        item.update(tipo="ilegible", como=m["no_pude_leer_como"].format(monto=nom(k)), msg=m["no_pude_leer"].format(monto=nom(k)))
    else:
        faltan = " y ".join(nom(k) for k in info.get("falta", [])) or dato
        item.update(como=m["falta_monto_como"].format(montos=faltan), msg=m["falta"].format(dato=faltan))
    return item


def _leer_resp(d: dict, v):
    """('ok', valor) | ('vacio', None) | ('malo', None). Una pregunta `varias` da una lista de códigos sin repetir."""
    if v is None or v == [] or v == "":
        return "vacio", None
    ops = d["opciones"]
    if d["tipo"] == "una":
        return ("ok", v) if isinstance(v, str) and v in ops else ("malo", None)
    lista = [v] if isinstance(v, str) else v
    if not isinstance(lista, list) or not all(isinstance(c, str) and c in ops for c in lista):
        return "malo", None
    lista = list(dict.fromkeys(lista))
    if "nada" in lista and len(lista) > 1:
        return "malo", None
    return "ok", lista


def _cumple(valor, esperado: str) -> bool:
    if valor is None:
        return False
    return esperado in valor if isinstance(valor, list) else valor == esperado


def ordenar_causas(resp: dict, R: dict) -> list[dict]:
    """Las causas con puntos suficientes, de más a menos probable. Los puntos nunca se muestran."""
    puntos = {c: 0 for c in R["orden_empate"]}
    razones = {c: [] for c in puntos}
    for rg in R["reglas"]:
        if all(_cumple(resp.get(q), v) for q, v in rg["si"].items()):
            puntos[rg["causa"]] += rg["puntos"]
            if rg["razon"] and rg["puntos"] > 0:
                razones[rg["causa"]].append((rg["puntos"], rg["razon"]))
    orden = {c: i for i, c in enumerate(R["orden_empate"])}
    def definida(c):  # el hecho que define la causa tiene que estar marcado por el dueño: el apoyo suma, no crea
        return any(all(_cumple(resp.get(q), v) for q, v in alt.items()) for alt in R["requiere"][c])
    elegidas = sorted((c for c in puntos if puntos[c] >= R["umbral_causa"] and definida(c)), key=lambda c: (-puntos[c], orden[c]))
    out = []
    for c in elegidas[: R["max_causas"]]:
        rs = [t for _, t in sorted(razones[c], key=lambda x: -x[0])]
        out.append({"clave": c, "razones": list(dict.fromkeys(rs))[:2] or ["lo que me contaste"]})
    return out


def evaluar(e: dict, reglas: dict | None = None) -> dict:
    """Estado, color (cuánto bajaron) y causas ordenadas, solo con lo que respondió el dueño."""
    R = reglas or leer_reglas()
    resp_in = e.get("respuestas") or {}
    montos = e.get("montos") or {}
    if not isinstance(montos, dict) or not isinstance(resp_in, dict):
        raise SystemExit("«respuestas» y «montos» son objetos (references/entrega.md).")
    # cada monto es {"cifra": 18000, "texto": "18.000"}: el script lee el TEXTO con la convención de Bolivia (la compuerta ya comprobó
    # que la cifra coincide con él)
    montos = {k: (x.get("texto") if isinstance(x, dict) else x) for k, x in montos.items()}
    ap = e.get("aproximadas")
    aprox = {k for k in ap if isinstance(k, str) and k in R["preguntas"]} if isinstance(ap, list) else set()
    dijo = leer_dijo(e, R)
    resp, cuentas, conflictos, faltas, cambios = {}, {}, [], {}, {}
    for q in R["orden_preguntas"]:
        d = R["preguntas"][q]
        estado, val = _leer_resp(d, resp_in.get(q))
        if estado == "malo":
            conflictos.append(f"{q}: «{resp_in.get(q)}» no es una opción válida (o mezcla «nada» con otras): queda en revisar")
        r = derivar(q, d, montos)
        if isinstance(r, dict):  # monto ilegible, ambiguo o sin el otro: no pasa el código de la IA
            resp[q], faltas[q] = None, r
            dijo.pop(q, None)
            continue
        if r:
            if isinstance(val, str) and val != r[0]:
                conflictos.append(f"{q}: la IA puso «{val}» y la cuenta del script da «{r[0]}»")
            resp[q], cuentas[q], cambios[q] = r[0], r[1], r[2]
            c = dijo.get(q)
            if c and c["numero"] is not None:
                cfg = d["cifra"]
                cod_c = cfg["cero"] if c["numero"] <= 0 and cfg.get("cero") else _por_cortes(c["numero"], cfg["cortes"], cfg["resto"])
                if cod_c != r[0]:
                    conflictos.append(f"{q}: la cifra que dijo el dueño no cae en la opción que da la cuenta con sus montos")
                    dijo.pop(q)
            continue
        c = dijo.get(q)
        if c is not None and c["numero"] is None:  # NaN, infinito o negativo: no se pudo leer
            resp[q], faltas[q] = None, {"ilegible_cifra": True, "nada": bool(c.get("nada"))}
            dijo.pop(q)
            continue
        if c is not None:
            cfg = d["cifra"]
            cod = cfg["cero"] if c["numero"] <= 0 and cfg.get("cero") else _por_cortes(c["numero"], cfg["cortes"], cfg["resto"])
            if isinstance(val, str) and val != cod:
                conflictos.append(f"{q}: la IA puso «{val}» y la cifra que dijo el dueño da «{cod}»: manda la cifra")
            val = cod  # manda el número: el script elige la opción
        resp[q] = val
    montos_aprox = set()
    for q in cuentas:  # «unos 18 mil»: la cuenta sale con esa cifra y se marca aproximada
        der = R["preguntas"][q].get("derivar") or {}
        if any(_monto_aprox(montos.get(k)) for k in (der.get("num"), der.get("den"))):
            montos_aprox.add(q)
    for q in sorted((aprox & set(cuentas)) - montos_aprox):  # una cuenta con montos exactos no es «aproximada»
        conflictos.append(f"{q}: la cifra sale de tus montos, no es aproximada; el PDF no dice «aproximado»")
    aprox -= set(cuentas)
    faltan = [_falta_item(q, R["preguntas"][q], faltas.get(q)) for q in R["orden_preguntas"] if resp.get(q) is None]
    n_otras = sum(1 for q in R["otras"] if resp.get(q) is not None)
    caida = resp.get("caida")
    causas, color = [], None
    if caida == "no_bajaron":
        estado, color = "no_bajaron", R["color_caida"]["no_bajaron"]
    elif caida is None or n_otras < R["minimo_otras"]:
        estado = "no_se_puede_evaluar"
    else:
        estado = "ok"
        color = R["color_caida"][caida]
        causas = ordenar_causas(resp, R)
    return {"estado": estado, "general": color if estado in ("ok", "no_bajaron") else "no_se_puede_evaluar", "color": color,
            "causas": causas, "sin_causa": estado == "ok" and not causas, "resueltas": resp, "cuentas": cuentas, "cambios": cambios,
            "dijo": dijo, "aprox": aprox, "montos_aprox": montos_aprox, "faltan": faltan, "conflictos": conflictos, "n_otras": n_otras}


# --- Los campos libres de la IA, validados -----------------------------------------------------------------------
LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"


def _limpio(t) -> str | None:
    """Texto corto de una sola línea, o None si no es texto."""
    if not isinstance(t, str):
        return None
    return " ".join(t.split()) or None


RUBROS = (
    'ferretería', 'panadería', 'restaurante', 'cafetería', 'tienda', 'tienda de abarrotes',
    'abarrotes', 'minimarket', 'farmacia', 'librería', 'papelería', 'zapatería',
    'ropa', 'tienda de ropa', 'boutique', 'carnicería', 'pollería', 'pastelería',
    'heladería', 'verdulería', 'frutería', 'lavandería', 'peluquería', 'salón de belleza',
    'repuestos', 'autopartes', 'electrónica', 'celulares', 'juguetería', 'distribuidora',
    'distribuidora de bebidas', 'distribuidora de alimentos', 'bodega', 'venta de comida', 'comida', 'pensión',
    'bar', 'licorería', 'bazar', 'mercería', 'óptica', 'veterinaria',
    'tienda de barrio', 'puesto de mercado',
)


# palabras que son una cifra o una cantidad: un rubro no las lleva (masculino, femenino, plural, colectivos y fracciones)
_PALABRA_DE_CIFRA = (set(_UNIDADES) | set(_DECENAS) | set(_CIENTOS) | {c[:-2] + "as" for c in _CIENTOS if c.endswith("os")} | {
    "mil", "miles", "millon", "millones", "millar", "millares", "bs", "bolivianos", "boliviano", "ciento", "cientos", "porciento", "porcentaje",
    "medio", "media", "mitad", "doble", "triple", "cuadruple", "docena", "docenas", "decena", "decenas", "centena", "centenas",
    "centenar", "centenares", "cuarto", "cuartos", "tercio", "tercios", "quinto", "quintos", "par", "pares", "ambos", "ambas",
    "billon", "billones", "trillon", "trillones", "millardo", "millardos", "millonario", "millonaria", "millonarios", "millonarias", "dolar", "dolares", "usd", "peso", "pesos",
    "cuarto", "cuarta", "quinto", "quinta", "sexto", "sexta", "septimo", "septima", "octavo", "octava", "noveno", "novena", "decimo", "decima", "vigesimo", "vigesima", "centesimo", "centesima",
    "veintiun", "veintiuna", "veintiuno"})


def rubro_valido(t, confirmado=False) -> str | None:
    """El rubro sale (siempre en minúsculas) si está en la lista cerrada de rubros de Bolivia (references/entrega.md, sin tildes ni
    mayúsculas), o si no está pero el dueño lo confirmó (`perfil.rubro_confirmado: true`: se lo leíste de vuelta y dijo «sí») y tiene
    forma de rubro: 1 a 4 palabras, solo letras. Si no, None."""
    t = _limpio(t)
    if not t:
        return None
    k = _sin_tildes(t)
    de_lista = next((r for r in RUBROS if _sin_tildes(r) == k), None)
    if de_lista:
        return de_lista
    if confirmado is True and len(t) <= 50 and re.fullmatch(rf"[{LETRAS}]+(?: [{LETRAS}]+){{0,3}}", t):
        # un rubro no lleva cifras: ni dígitos (la forma ya los excluye) ni números en palabras («veinte mil», «un millón»)
        palabras = set(_quita_tildes(t.lower()).split())
        if palabras & _PALABRA_DE_CIFRA or any(w.endswith(("tantos", "tantas")) for w in palabras):
            return None
        return t.lower()
    return None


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


def nombre_valido(t, confirmado=False) -> str | None:
    """El nombre del negocio se imprime tal cual lo escribió el dueño, SOLO si el skill se lo leyó de vuelta y él dijo «sí»
    (`nombre_confirmado: true`). Sin confirmación, el encabezado va sin nombre. Aquí solo límites de forma: 1 a 6 palabras, una
    sola línea, letras latinas, dígitos, espacios y . & ' - (nada de control ni de otro alfabeto). No se juzga lo que dice: es suyo."""
    if confirmado is not True or not isinstance(t, str) or any(ord(c) < 32 for c in t):
        return None
    t = _limpio(t)
    if not t or len(t) > 60 or not re.fullmatch(rf"[{LETRAS}0-9][{LETRAS}0-9.&'\-]*(?: [{LETRAS}0-9.&'\-]+){{0,5}}", t):
        return None
    return t


def perfil_del_dueno(e: dict) -> dict:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    return {"rubro": rubro_valido(p.get("rubro"), p.get("rubro_confirmado")), "ciudad": ciudad_valida(p.get("ciudad")), "quien": quien_valido(p.get("quien"))}


# rubros de la lista que son una sola cosa («tu ferretería»); los demás (plurales, «ropa», «comida») y los confirmados salen «tu negocio de …»
RUBROS_CON_ARTICULO = {"ferretería", "panadería", "restaurante", "cafetería", "tienda", "tienda de abarrotes", "minimarket", "farmacia",
                       "librería", "papelería", "zapatería", "tienda de ropa", "boutique", "carnicería", "pollería", "pastelería", "heladería",
                       "verdulería", "frutería", "lavandería", "peluquería", "salón de belleza", "juguetería", "distribuidora",
                       "distribuidora de bebidas", "distribuidora de alimentos", "bodega", "venta de comida", "pensión", "bar", "licorería",
                       "bazar", "mercería", "óptica", "veterinaria", "tienda de barrio", "puesto de mercado"}


def frase_rubro(rubro: str) -> str:
    m = M()
    return (m["rubro_propio"] if rubro in RUBROS_CON_ARTICULO else m["rubro_de"]).format(rubro=rubro)


def resumen_del_script(e: dict) -> str:
    p, m = perfil_del_dueno(e), M()
    if p["rubro"]:
        p = {**p, "rubro": frase_rubro(p["rubro"])}
    if p["rubro"] and p["ciudad"]:
        frase = m["resumen"].format(rubro=p["rubro"], ciudad=p["ciudad"])
    elif p["rubro"]:
        frase = m["resumen_sin_ciudad"].format(rubro=p["rubro"])
    elif p["ciudad"]:
        frase = m["resumen_sin_rubro"].format(ciudad=p["ciudad"])
    else:
        frase = m["resumen_vacio"]
    if p["quien"]:
        frase += " " + m["resumen_quien"].format(quien=p["quien"])
    return frase


def _codigo_o_texto(v) -> str | None:
    """None si v es un código (o lista de códigos) con forma de código; si no, por qué no."""
    if v is None:
        return None
    for x in (v if isinstance(v, list) else [v]):
        if not isinstance(x, str):
            return "tiene que ser el código de la opción (texto corto sin espacios), no un número ni otra cosa"
        if not re.fullmatch(r"[a-z0-9_]{1,20}", x):
            return "es texto libre: pon solo el código de la opción (y la cifra, en `dijo` o `montos`)"
    return None


def _revisar_monto(k: str, cifra, texto) -> list[str]:
    """La cifra del JSON tiene que coincidir con el texto que dijo el dueño, leído con la convención de Bolivia (punto = miles, coma =
    decimales): así un «18.000» convertido en 18 se atrapa siempre. Si falta el texto de un monto dicho, o no coinciden, se detiene."""
    if texto is not None and (not isinstance(texto, str) or len(texto) > 40 or any(ord(c) < 32 for c in texto)):
        return [f"montos.{k}.texto es el monto tal como lo dijo el dueño (texto corto de una línea, por ejemplo «18.000»)"]
    if cifra is not None and (isinstance(cifra, bool) or not isinstance(cifra, (int, float))):
        return [f"montos.{k}.cifra es un número sin separadores (18000, 12.5), no texto"]
    vacio_t = texto is None or not texto.strip()
    if cifra is None and vacio_t:
        return []
    if vacio_t:
        return [f"montos.{k}: falta el `texto` (el monto tal como lo dijo el dueño, «18.000»): pregúntale de nuevo cuánto fue"]
    L = C.leer_monto(texto, "bs")
    if not L.se_lee:
        return []  # ambiguo, otra moneda o ilegible: el script lo deja en «revisar» y se pide la cifra completa
    if cifra is None:
        return [f"montos.{k}: el texto «{texto}» se lee {fmt(float(L.valor))} y falta la `cifra`"]
    if C.cotejar(cifra, texto, C.leer_monto, moneda="bs").estado != "ok":
        return [f"montos.{k}: la cifra ({cifra}) no coincide con el texto «{texto}», que se lee {fmt(float(L.valor))} (el punto separa miles y la coma "
                "decimales: «18.000» es 18000). Pregúntale de nuevo el monto y escribe cifra y texto"]
    return []


def revisar_textos(e: dict, ev: dict | None = None, R: dict | None = None) -> list[str]:
    """Lo que la IA llena y no pasa la compuerta: campos que no existen, texto libre donde va un código, tipos equivocados.
    Cualquiera de esos detiene el script. Un código con forma de código pero que no existe queda en «revisar» (con aviso). El
    rubro, la ciudad, quién y el nombre del negocio que no pasan su validación no detienen: se omiten del PDF y `--calcular` lo dice."""
    fallas = []
    if any(e.get(k) is not None and e.get(k) is not False for k in ("archivo_ventas", "columnas_ventas", "archivo_confirmado")):
        fallas.append(SIN_ARCHIVOS)
    for k in e:
        if k not in PERMITIDAS and k not in ("archivo_ventas", "columnas_ventas", "archivo_confirmado"):
            fallas.append(MENSAJE_EXTRA.format(k=k))
    if "ya_es_cliente" in e and not isinstance(e["ya_es_cliente"], bool):
        fallas.append("ya_es_cliente es true o false (un booleano), no texto ni número")
    if e.get("canal", "claude") not in CANALES:
        fallas.append("canal es «claude», «chatgpt» o «whatsapp»")
    R = R or leer_reglas()
    if e.get("negocio") is not None and not isinstance(e["negocio"], str):
        fallas.append("negocio es el nombre (texto) o null")
    if "nombre_confirmado" in e and not isinstance(e["nombre_confirmado"], bool):
        fallas.append("nombre_confirmado es true o false (un booleano): true solo si le leíste el nombre y dijo «sí»")
    if e.get("perfil") is not None:
        if not isinstance(e["perfil"], dict):
            fallas.append("perfil es un objeto con rubro, ciudad y quien")
        else:
            pf = e["perfil"]
            for k, v in pf.items():
                if k not in ("rubro", "rubro_confirmado", "ciudad", "quien"):
                    fallas.append(f"perfil: «{k}» no existe (solo rubro, rubro_confirmado, ciudad y quien); no hay campo de texto libre")
                elif k == "rubro_confirmado":
                    if not isinstance(v, bool):
                        fallas.append("perfil.rubro_confirmado es true o false: true solo si le leíste el rubro y dijo «sí»")
                elif v is not None and not isinstance(v, str):
                    fallas.append(f"perfil.{k} es texto corto o null")
            if isinstance(pf.get("rubro"), str) and pf["rubro"].strip() and rubro_valido(pf["rubro"], pf.get("rubro_confirmado")) is None:
                fallas.append("perfil.rubro no es un rubro de la lista (references/entrega.md) y no está confirmado con una forma de rubro (1 a 4 "
                              "palabras, solo letras, con `rubro_confirmado: true` después de leérselo y que diga «sí»): no pongas texto libre; "
                              "si no hay un rubro claro, déjalo en null")
            if isinstance(pf.get("ciudad"), str) and pf["ciudad"].strip() and ciudad_valida(pf["ciudad"]) is None:
                fallas.append("perfil.ciudad no es una ciudad de Bolivia de la lista del script: déjala en null")
            if isinstance(pf.get("quien"), str) and pf["quien"].strip() and quien_valido(pf["quien"]) is None:
                fallas.append("perfil.quien no es uno de la lista (tu hermana, tu socio, tu equipo…): déjalo en null")
    if e.get("respuestas") is not None:
        if not isinstance(e["respuestas"], dict):
            fallas.append("respuestas es un objeto con una clave por pregunta")
        else:
            for k, v in e["respuestas"].items():
                if k not in R["preguntas"]:
                    fallas.append(f"respuestas: «{k}» no es una pregunta (claves: {', '.join(R['preguntas'])})")
                elif (m := _codigo_o_texto(v)):
                    fallas.append(f"respuestas.{k} {m}")
    if e.get("montos") is not None:
        if not isinstance(e["montos"], dict):
            fallas.append("montos es un objeto con ventas_antes_bs y ventas_ahora_bs")
        else:
            for k, mv in e["montos"].items():
                if k not in MONTOS_OK:
                    fallas.append(f"montos: «{k}» no se usa aquí (solo {', '.join(MONTOS_OK)})")
                elif mv is None:
                    continue
                elif not isinstance(mv, dict) or set(mv) - {"cifra", "texto"}:
                    fallas.append(f"montos.{k} va como {{\"cifra\": 18000, \"texto\": \"18.000\"}}: la cifra sin separadores y, junto a ella, el monto tal "
                                  "como lo dijo el dueño; los dos campos y nada más")
                else:
                    fallas += _revisar_monto(k, mv.get("cifra"), mv.get("texto"))
    ap = e.get("aproximadas")
    if ap is not None:
        if not isinstance(ap, list):
            fallas.append("aproximadas es una lista de claves de respuestas (por ejemplo [\"desde\"]), no un número ni texto")
        else:
            for k in ap:
                if not isinstance(k, str) or k not in R["preguntas"]:
                    fallas.append(f"aproximadas: «{k}» no es una pregunta (claves: {', '.join(R['preguntas'])})")
    if e.get("dijo") not in (None, [], {}) and not isinstance(e.get("dijo"), list):
        fallas.append("dijo es una lista de {pregunta, numero, texto, unidad, aproximado}, no texto")
    return fallas


# --- Lo que escribe el script (plantillas de references/reglas.md) ----------------------------------------------
def _lista(xs: list[str]) -> str:
    if len(xs) == 1:
        return xs[0]
    return ", ".join(xs[:-1]) + " y " + xs[-1]


def _may(t: str) -> str:
    return t[:1].upper() + t[1:]


def clave_oferta(ev: dict) -> str:
    """La oferta de la primera causa (en el orden en que salen) que está en manos del dueño: precios, faltantes o atencion.
    Si ninguna lo es, o sin causa clara, la de ventas."""
    for c in ev["causas"]:
        if c["clave"] in ("precios", "faltantes", "atencion"):
            return c["clave"]
    return "ventas"


def filas_numeros(ev: dict, R: dict) -> list[dict]:
    """La sección 2: una fila por pregunta con lo que el dueño contó. Sin dato, «revisar» y por qué."""
    filas = []
    for q in R["orden_preguntas"]:
        if ev["estado"] == "no_bajaron" and q != "caida":
            continue  # sin baja no hay nada más que preguntar: no son datos que falten
        d = R["preguntas"][q]
        val = ev["resueltas"].get(q)
        if val is None:
            f = next(x for x in ev["faltan"] if x["q"] == q)
            filas.append({"etiqueta": d["etiqueta"], "valor": None, "nota": f["msg"], "requerido": False})
            continue
        codigos = val if isinstance(val, list) else [val]
        partes = []
        if q in ev["cuentas"]:
            partes.append(M()["con_montos"].format(cuenta=ev["cuentas"][q]))
        elif q in ev["dijo"] and ev["dijo"][q]["numero"] is not None:
            partes.append(M()["dijiste"].format(cifra=frase_cifra(ev["dijo"][q])))
        if (q in ev["aprox"] and q not in ev["cuentas"]) or q in ev["montos_aprox"]:  # con montos exactos la cuenta es exacta
            partes.append(M()["aproximado"])
        filas.append({"etiqueta": d["etiqueta"], "valor": "; ".join(d["opciones"][c] for c in codigos),
                      "nota": ". ".join(partes), "requerido": False})
    return filas


def frases_del_script(e: dict, ev: dict, R: dict, P: dict) -> dict:
    """Veredicto, causas, primer paso y cierre, desde las plantillas."""
    cliente = e.get("ya_es_cliente") is True
    F = P["frases"]
    if ev["estado"] == "no_bajaron":
        n = P["no_bajaron"]
        cam = ev["cambios"].get("caida")
        dj = ev["dijo"].get("caida")
        if cam and cam["tipo"] == "subieron":
            comp = n["comparacion_subieron" + ("_aprox" if cam.get("aprox") else "")].format(pct=cam["pct"])
        elif cam:
            comp = n["comparacion_igual" + ("_aprox" if cam.get("aprox") else "")]
        elif dj and dj["numero"] is not None:
            comp = n["comparacion_dijo" + ("_subieron" if dj["numero"] < 0 else "")].format(cifra=frase_cifra(dj))
        else:
            comp = ""
        return {"titulo": n["titulo"], "texto": (comp + " " + n["texto"]).strip(), "detalle": None, "primer_paso": n["paso_cliente" if cliente else "paso"],
                "cierre": None, "siguiente": None, "leyenda": P["leyendas"]["no_bajaron"], "oferta": n["oferta"]}
    if ev["estado"] == "no_se_puede_evaluar":
        s = P["sin_veredicto"]
        k = "_uno" if len(ev["faltan"]) == 1 else ""
        lineas = [f"{_may(f['dato'])}: {_may(f['como'])}" for f in ev["faltan"]]
        return {"titulo": s["titulo" + k], "texto": s["texto" + k], "detalle": None, "seccion": s["seccion" + k],
                "primer_paso": s["intro" + k] + "\n" + "\n".join(lineas) + "\n" + s["cierre" + k], "cierre": None, "siguiente": None,
                "leyenda": P["leyendas"]["sin_veredicto" + k], "oferta": {}}
    causas = ev["causas"]
    if not causas:
        return {"titulo": P["titulos"]["sin_causa"], "texto": F["veredicto_sin_causa"],
                "detalle": None,
                "primer_paso": F["paso_sin_causa_cliente" if cliente else "paso_sin_causa"],
                "cierre": F["cierre_sin_causa"], "siguiente": siguiente_diagnostico("sin_causa"),
                "leyenda": P["leyendas"]["ok"], "oferta": None}
    nombres = [P["causas"][c["clave"]]["nombre"] for c in causas]
    texto = (F["veredicto_una"] if len(causas) == 1 else F["veredicto_varias"]).format(lista=_lista(nombres))
    parrafos = [F["causa"].format(orden=F["orden"][i], nombre=nombres[i], razones=_lista(c["razones"]),
                                  confirma=P["causas"][c["clave"]]["confirma"]) for i, c in enumerate(causas)]
    sig = siguiente_diagnostico(causas[0]["clave"])
    if sig:
        parrafos.append(sig)
    return {"titulo": P["titulos"][ev["color"] + ("_una" if len(causas) == 1 else "")], "texto": texto, "detalle": "\n\n".join(parrafos),
            "primer_paso": P["causas"][causas[0]["clave"]]["paso_cliente" if cliente else "paso"],
            "cierre": F["cierre_varias"] if len(causas) > 1 else F["cierre_una"], "siguiente": sig,
            "leyenda": P["leyendas"]["ok"], "oferta": None}


# --- El PDF --------------------------------------------------------------------------------------------------------
def cargar_molde():
    """Busca molde_pdf.py: primero junto al skill (copia para publicar), después en pdf/ del repo."""
    candidatos = [AQUI / "molde" / "molde_pdf.py"] + [p / "pdf" / "molde_pdf.py" for p in RAIZ_SKILL.parents]
    for c in candidatos:
        if c.exists():
            spec = importlib.util.spec_from_file_location("molde_pdf", c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["molde_pdf"] = mod
            spec.loader.exec_module(mod)
            return mod
    sys.exit("No encuentro el molde del PDF (molde_pdf.py). Entrega la versión en texto (references/entrega.md).")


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




def primer_paso_titulo(ev: dict, P: dict, fr: dict) -> str:
    return fr["seccion"] if ev["estado"] == "no_se_puede_evaluar" else P["secciones"]["primer_paso"]


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA al JSON del molde. Las cuentas, el orden de las causas, el color y TODO el texto son del script."""
    if not isinstance(e, dict):
        raise SystemExit("El JSON del diagnóstico es un objeto.")
    R, P = leer_reglas(), leer_plantillas()
    fallas = revisar_textos(e, None, R)
    if fallas:
        raise SystemExit("No armo el PDF: el JSON no pasa la compuerta (references/entrega.md).\n- " + "\n- ".join(fallas))
    hoy = hoy or dt.date.today()
    ev = evaluar(e, R)
    fr = frases_del_script(e, ev, R, P)
    con_veredicto = ev["estado"] in ("ok", "no_bajaron")
    v = {"semaforo": ev["general"], "titulo": fr["titulo"], "texto": fr["texto"]}
    if fr["detalle"]:
        v["detalle"] = fr["detalle"]
    secciones = dict(P["secciones"])
    secciones["primer_paso"] = primer_paso_titulo(ev, P, fr)
    if ev["estado"] == "no_bajaron":
        secciones["veredicto"] = P["no_bajaron"]["seccion"]
    return {
        "skill": SKILL,
        "titulo_skill": TITULO,
        "canal": e.get("canal") or "claude",
        "pagado": e.get("ya_es_cliente") is True,  # a quien ya es cliente no se le ofrece nada (docs/upselling.md)
        "negocio": nombre_valido(e.get("negocio"), e.get("nombre_confirmado")),
        "fecha": f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}",
        "decision": {"pregunta": TITULO, "resumen": resumen_del_script(e)},
        "secciones": secciones, "ocultar_pregunta": True, "falta_neutro": True, "leyenda": fr["leyenda"],
        "numeros": filas_numeros(ev, R),
        "veredicto": v,
        "primer_paso": fr["primer_paso"],
        "cierre": fr["cierre"] if con_veredicto else None,
        "oferta": (fr["oferta"] if ev["estado"] == "no_bajaron" else leer_ofertas().get(clave_oferta(ev), {})) if con_veredicto else {},
        "titulos_con_texto": True, "formato_listas": True,  # un título de sección nunca se queda solo al pie de la página
        "juntar_final": False,  # juntar primer paso, cierre y oferta (KeepTogether anidado) dejaba hojas casi vacías con pocas filas
    }


def texto(datos: dict, molde) -> str:
    """La versión en texto, mismo orden que el PDF (references/entrega.md)."""
    d = molde.normalizar(datos)
    P = leer_plantillas()
    sem = d["veredicto"]["semaforo"]
    sec = {**P["secciones"], **(datos.get("secciones") or {})}
    out = [TITULO.upper(), f"Diagnóstico gratis de {molde.MARCA}" if not datos.get("pagado") else molde.MARCA, "",
           sec["decision"], d["decision"]["resumen"], "", sec["numeros"]]
    for n in d["numeros"]:
        out.append(f"- {n['etiqueta']}: {n['valor']}" + (f" ({n['nota']})" if n["nota"] else ""))
    out += ["", sec["veredicto"], f"{molde.SEMAFOROS[sem][0].upper()}: {d['veredicto']['titulo']}",
            d["veredicto"]["texto"], f"({datos['leyenda']})"]
    if d["veredicto"].get("detalle"):
        out += ["", d["veredicto"]["detalle"]]
    out += ["", sec["primer_paso"], d["primer_paso"]]
    if d["con_veredicto"] and d["cierre"]:
        out.append(d["cierre"])
    if d["con_veredicto"] and not datos.get("pagado"):
        of = d["oferta"]
        out += ["", sec["oferta"]] + ([of["titulo"]] if of.get("titulo") else []) + [of.get("texto", ""),
                "Agenda tu demo gratuita: " + molde.url_agenda(datos["canal"], datos["skill"]).replace("utm_medium=skill-pdf", "utm_medium=skill-texto")]
    out += ["", molde.PIE_POR_DEFECTO["texto"]]
    return "\n".join(out) + "\n"


def calcular_resumen(ev: dict, R: dict | None = None, cliente: bool = False) -> dict:
    P = leer_plantillas()
    con_oferta = not cliente
    return {
        "estado": ev["estado"], "color": ev["color"],
        "causas_en_orden": [P["causas"][c["clave"]]["nombre"] for c in ev["causas"]],
        "claves": [c["clave"] for c in ev["causas"]],
        "sin_causa_clara": ev["sin_causa"],
        "oferta": (clave_oferta(ev) if ev["estado"] == "ok" else ("general" if ev["estado"] == "no_bajaron" else None)) if con_oferta else None,
        "respuestas_leidas": ev["resueltas"], "cuentas": ev["cuentas"],
        "falta": [f["msg"] for f in ev["faltan"]] if ev["estado"] != "no_bajaron" else [],
        "avisos": ev["conflictos"]}


def avisos_del_json(entrada: dict, ev: dict) -> list[str]:
    """Los avisos que se imprimen siempre (con `--calcular` y al armar el PDF): lo que el script cambió o dejó fuera."""
    out = list(ev["conflictos"])
    nombre_ok = nombre_valido(entrada.get("negocio"), entrada.get("nombre_confirmado"))
    if entrada.get("negocio") and not nombre_ok:
        out.append("Se omite del PDF el negocio: falta «nombre_confirmado: true» (léele el nombre y espera su «sí») o tiene caracteres que no van")
    return out


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    ruta = Path(argv[0])
    entrada = json.loads(ruta.read_text(encoding="utf-8"))
    fallas = revisar_textos(entrada)
    if fallas:
        raise SystemExit("No armo nada: el JSON no pasa la compuerta (references/entrega.md).\n- " + "\n- ".join(fallas))
    ev = evaluar(entrada, leer_reglas())
    avisos = avisos_del_json(entrada, ev)
    if "--calcular" in argv:  # antes del PDF: el color y las causas en orden
        print(json.dumps(calcular_resumen(ev, cliente=entrada.get("ya_es_cliente") is True), ensure_ascii=False, indent=2))
        print("Perfil que saldrá en el PDF:", json.dumps({**perfil_del_dueno(entrada), "negocio": nombre_valido(entrada.get("negocio"), entrada.get("nombre_confirmado"))},
                                                         ensure_ascii=False))
        if avisos:
            print("Avisos:", "; ".join(avisos))
        return
    molde = cargar_molde()
    datos = armar_datos(entrada)
    if avisos:
        print("Avisos:", "; ".join(avisos))
    if "--solo-texto" in argv:
        print(texto(datos, molde))
        return
    salida = Path(argv[1])
    molde.generar_pdf(datos, salida)
    print("PDF:", salida)
    if "--texto" in argv:
        salida.with_suffix(".txt").write_text(texto(datos, molde), encoding="utf-8")
        print("Texto:", salida.with_suffix(".txt"))


if __name__ == "__main__":
    main(sys.argv[1:])
