# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Arma el PDF de «¿Acepto este pedido grande?» con el molde de tuGerente.

TODO el texto del PDF lo escribe este script, desde las plantillas de references/reglas.md. La IA solo llena campos
estructurados del JSON (references/entrega.md): códigos de opción, montos y cifras del dueño, el perfil y el nombre del
negocio, y todos se validan. El script hace TODAS las cuentas y elige los colores. Pone además lo fijo: la oferta
(references/ofertas.md, tal cual), la invitación a agendar con UTM y el pie. Este skill no lee archivos.

Uso:
    uv run scripts/armar_pdf.py pedido.json pedido.pdf            # PDF
    uv run scripts/armar_pdf.py pedido.json pedido.pdf --texto    # PDF y además pedido.txt
    uv run scripts/armar_pdf.py pedido.json --solo-texto          # solo el texto, por pantalla
    uv run scripts/armar_pdf.py pedido.json --calcular            # solo los colores y las cuentas
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

SKILL = "pedido-grande"
TITULO = "¿Acepto este pedido grande?"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent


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
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
SECCIONES = {"decision": "1. Tu pedido", "numeros": "2. Lo que revisamos", "primer_paso": "4. Qué pedir a cambio"}
SIN_VEREDICTO = ("Faltan datos para darte el veredicto",
                 "Con lo que me contaste todavía no alcanza para decirte si aceptar o no el pedido. Abajo está cómo conseguir cada dato.")
LO_PRIMERO = "Lo primero a resolver. "
LEYENDA = ("Verde: con lo que me contaste, aceptarlo se sostiene. Amarillo: se puede, con las condiciones de abajo. "
           "Rojo: así como está planteado, no lo aceptes. No se puede evaluar: falta un dato necesario. "
           "Los límites son una guía general, no una norma.")
PESO = {"verde": 0, "amarillo": 1, "rojo": 2}
NOMBRE_COLOR = {"verde": "Verde", "amarillo": "Amarillo", "rojo": "Rojo"}
CANALES = ("claude", "chatgpt", "whatsapp")
CAMPOS = {"canal", "ya_es_cliente", "negocio", "nombre_confirmado", "perfil", "respuestas", "montos", "dijo", "aproximadas"}
CAMPOS_RESPUESTAS = ("dolar", "extras", "capacidad", "plazo", "adelanto", "credito")
CAMPOS_MONTOS = ("cantidad", "precio_unidad_bs", "costo_unidad_bs", "extras_bs", "adelanto_bs")
CLAVES_APROX = CAMPOS_RESPUESTAS + CAMPOS_MONTOS + ("dolar_sube",)
SIN_ARCHIVOS = ("Este skill no lee archivos: son las 7 preguntas. Si el dueño dio un archivo, no lo uses: haz las preguntas "
                "y quita el campo del JSON.")
MENSAJE_CAMPO = ("«{k}» no va en el JSON: el script escribe todo el texto del PDF. Usa solo los campos de "
                 "references/entrega.md (canal, ya_es_cliente, negocio, perfil, respuestas, montos, dijo, aproximadas).")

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
def _json_de(ruta: Path, n: int) -> dict:
    bloques = re.findall(r"```json\s*(\{.*?\})\s*```", ruta.read_text(encoding="utf-8"), re.DOTALL)
    return json.loads(bloques[n])


def leer_reglas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 0)


def leer_plantillas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    return _json_de(ruta, 1)


def leer_siguientes(ruta: Path = RAIZ_SKILL / "references" / "siguientes.md") -> dict:
    return _json_de(ruta, 0)


_PL: dict = {}


def FR(clave: str, **kw) -> str:
    """Una frase fija de references/reglas.md (bloque de plantillas, «frases»)."""
    if not _PL:
        _PL.update(leer_plantillas())
    return _PL["frases"][clave].format(**kw)


def siguiente_diagnostico(S: dict | None = None) -> str | None:
    """El primer diagnóstico ACTIVO de la lista (references/siguientes.md); None si no hay."""
    S = S or leer_siguientes()
    for clave in S["orden"]:
        if S["skills"].get(clave, {}).get("activo"):
            return S["texto"][clave]
    return None


def _coma(t: str) -> str:
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_pct(x: float, limite: float | None = None) -> str:
    """Un decimal. Cerca de un límite (0 %, 15 %, 50 %) lo mostrado no contradice el color: por debajo del límite se muestra
    cortado a 2 decimales (49,99 %), y un valor positivo menor que 0,01 % dice «menos de 0,01 %»."""
    x = round(x, 9)
    if 0 < x < 0.1:  # nunca «0 %» para algo mayor que cero
        return FR("menos_001") if x < 0.01 else _coma(f"{x:,.2f}") + " %"
    if limite is not None and x != limite:
        if x < limite and round(x, 1) == limite:
            r = math.floor(x * 100) / 100
            return _coma(f"{r:,.2f}") + " %"
    r = round(x, 1)
    return _coma(f"{r:,.0f}" if r == int(r) else f"{r:,.1f}") + " %"


def fmt_sube_max(x: float) -> str:
    """El techo del dólar nunca se muestra más alto de lo que es: si redondear a un decimal lo subiría, se corta a 2 decimales."""
    x = round(x, 9)
    return fmt_pct(x) if round(x, 1) <= x else fmt_dec(math.floor(x * 100) / 100) + " %"


R_LIMITE = 15.0  # se confirma contra reglas.md en leer_reglas


def fmt_dias(x: float) -> str:
    return _coma(f"{round(x):,.0f}") + " días"


def fmt_bs(x: float) -> str:
    """Formato de Bolivia: punto de miles, coma decimal; con centavos solo si los hay."""
    if abs(x - round(x)) < 0.005:
        return "Bs " + _coma(f"{round(x):,.0f}")
    return "Bs " + _coma(f"{x:,.2f}")


def _bs_ganancia(g: float, cerca: str = "") -> str:
    """Lo que te quedaría (o pierdes). Un centavo de por medio no se escribe «Bs 0» si hay algo (o falta algo): «menos de Bs 0,01»."""
    g = round(g, 9)
    if g == 0:
        return fmt_bs(0)
    if abs(g) < 0.005:
        return FR("menos_bs") if g > 0 else "Pierdes " + FR("menos_bs")
    return cerca + fmt_bs(g) if g > 0 else "Pierdes " + cerca + fmt_bs(-g)


def fmt_bs_exacto(x: float) -> str:
    """Un precio o costo por unidad: con más de centavos («100,1234») se muestra tal cual lo dijo el dueño, sin redondear."""
    return fmt_bs(x) if abs(x * 100 - round(x * 100)) < 1e-7 else "Bs " + fmt_dec(x)


def fmt_n(x: float) -> str:
    return _coma(f"{x:,.0f}") if float(x).is_integer() else _coma(f"{x:,.2f}").rstrip("0").rstrip(",")


def fmt_dec(x: float) -> str:
    """La cifra del dueño tal cual: 49,996 no se muestra como 50 ni 7,9999 como 7 (hasta 9 decimales, sin ceros al final)."""
    if float(x).is_integer():
        return _coma(f"{int(x):,}")
    t = f"{x:.9f}".rstrip("0").rstrip(".")
    return _coma(t) if "." in t else _coma(f"{int(float(t)):,}")


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


def _cifra_ok(n) -> bool:
    return isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n)


def _revisar_monto(k: str, v, modo: str, nombre: str | None = None) -> list[str]:
    """Cada monto dicho es {"numero": 18000, "texto": "18.000"}: el lector único lee `texto` con la convención boliviana y lo
    compara con `numero`. Si falta el texto, o no coinciden (un 18.000 convertido en 18), se detiene y se repregunta."""
    nombre = nombre or f"montos.{k}"
    if v in (None, ""):
        return []
    if not isinstance(v, dict) or set(v) - {"numero", "texto"}:
        return [f"{nombre} es {{\"numero\": 18000, \"texto\": \"18.000\"}}: la cifra y el monto tal como lo dijo el dueño"]
    texto, n = v.get("texto"), v.get("numero")
    if texto in (None, "") and n is None:
        return []
    if not isinstance(texto, str) or not texto.strip():
        return [f"{nombre}: falta el «texto», el monto tal como lo dijo el dueño; repregúntale"]
    L = _cotejar(n, texto, modo)
    if L.estado == "no_coincide":
        return [f"{nombre}: la cifra {n!r} no coincide con lo que dijo el dueño; no se usa ninguna, repregúntale"]
    return []  # ambiguo o ilegible: el script lo deja en revisar y se repregunta; la cifra no se usa


def _texto_de(v):
    """Lo que dijo el dueño, como texto: de {numero, texto} sale el texto; lo demás pasa igual (llamadas directas)."""
    return (v.get("texto") or None) if isinstance(v, dict) else v


def _techo_centavo(x: float) -> float:
    return math.ceil(round(x * 100, 6)) / 100


# --- Cifras: las lee el lector único (comun/cifras.py); aquí solo se elige cómo se lee cada campo ----------------------
def _lector(modo: str):
    """Cada campo declara su modo en references/reglas.md: «entero» (unidades), «unitario» y «monto» (Bs), «cifra» (el
    `dijo`, con su unidad). Los costos por unidad aceptan los decimales que dijo el dueño («100,1234»: decimales=None)."""
    if modo == "entero":
        return C.leer_cantidad, {"entero": True, "unidad": "unidades"}
    return C.leer_monto, {"moneda": "bs", "decimales": None}


# «500 docenas» no son 500 unidades ni 6.000: la cantidad del pedido es en unidades, y una docena, una caja, una bolsa o un
# paquete traen un número de unidades que el dueño no dijo (y el precio «por docena» no es el de cada una). HEAD no leía nada de
# esto y dejaba «revisar»: sigue igual. Una medida que el lector devuelve en `unidad` (kilos, litros...) tampoco se convierte.
_OTRA_MEDIDA = re.compile(r"(?<![a-z])(?:docenas?|cajas?|bolsas?|paquetes?|personas?|clientes?|empleados?|trabajadores?)(?![a-z])")


def _otra_medida(v, modo: str, L=None) -> bool:
    """True si la cantidad viene en una medida que no es «unidades» («docenas», «cajas», «kilos»...): no se convierte."""
    if modo != "entero":
        return False
    if isinstance(v, str) and _OTRA_MEDIDA.search(_sin_tildes(v)):
        return True
    return L is not None and L.unidad not in (None, "unidades")


def _no_unidades(v) -> "C.Lectura":
    return C.Lectura("ilegible", v, como=["dijo la cantidad en otra medida (docenas, cajas, kilos...): no se convierte en unidades"])


def _leer(v, modo: str):
    """La lectura (Lectura) de un monto dicho como texto. Un número suelto del JSON (llamadas directas) solo se lee si es
    entero; un decimal sin texto es ambiguo, como siempre."""
    if isinstance(v, float) and not v.is_integer():
        return C.Lectura("ambiguo", v)
    fn, kw = _lector(modo)
    L = fn(v, **kw)
    return _no_unidades(v) if _otra_medida(v, modo, L) else L


def _cotejar(n, texto, modo: str):
    fn, kw = _lector(modo)
    if _otra_medida(texto, modo):
        return _no_unidades(texto)  # ni se compara el numero: «500 docenas» con 6000 (o con 500) se repregunta, no se detiene ni se lee
    L = C.cotejar(n, texto, lector=fn, **kw)
    return _no_unidades(texto) if _otra_medida(texto, modo, L) else L


def _estado(L) -> str:
    """Los tres estados que usa el armado: ok, ambiguo, ilegible (falta y otra unidad no se leen: ilegible)."""
    return L.estado if L.estado in ("ok", "ambiguo") else "ilegible"


def leer_monto(v, modo: str) -> tuple[str, float | None]:
    """('ok', x) si se lee sin duda; ('ambiguo', None) si puede ser otra cifra; ('ilegible', None) si no es un monto.
    Lo lee `comun/cifras.py`; esta función solo le pone al armado el par (estado, valor) de siempre."""
    L = _leer(v, modo)
    return (_estado(L), L.numero if L.se_lee else None)


def es_aproximado(texto, modo: str = "monto") -> bool:
    """«unos 18 mil», «más o menos», «cerca de»: es esa cifra, aproximada; no se repregunta. Lo dice el lector."""
    if not isinstance(texto, str):
        return False
    L = _leer(texto, modo)
    return L.se_lee and L.aproximado  # solo si hay una cifra que leer: lo ambiguo va a revisar, no se imprime


# Regla de fuego: una cifra que se calcula con un monto aproximado sale «cerca de». De qué montos depende cada cuenta:
DEPENDE_DE = {
    "ingreso": ("cantidad", "precio_unidad_bs"),
    "costo_unidad_eff": ("costo_unidad_bs", "dolar_sube"),
    "costo_total": ("cantidad", "costo_unidad_bs", "extras_bs", "dolar_sube"),
    "ganancia": ("cantidad", "precio_unidad_bs", "costo_unidad_bs", "extras_bs", "dolar_sube"),
    "margen_pct": ("cantidad", "precio_unidad_bs", "costo_unidad_bs", "extras_bs", "dolar_sube"),
    "margen_cota_pct": ("precio_unidad_bs", "costo_unidad_bs"),
    "sube_max": ("cantidad", "precio_unidad_bs", "costo_unidad_bs", "extras_bs"),
    "precio_eq": ("cantidad", "costo_unidad_bs", "extras_bs", "dolar_sube"),
    "precio_min": ("cantidad", "costo_unidad_bs", "extras_bs", "dolar_sube"),
    "adelanto_50": ("cantidad", "precio_unidad_bs"),
    "adelanto_pct": ("adelanto_bs", "cantidad", "precio_unidad_bs"),
    "extras": ("extras_bs",),
}


def _cerca(ap, cuenta: str) -> str:
    """«cerca de » si esa cuenta se calcula con algún monto aproximado; si no, nada."""
    return "cerca de " if set(ap) & set(DEPENDE_DE[cuenta]) else ""


def _plantilla_cerca(plantilla: str, campo: str, ap, cuenta: str) -> str:
    """La plantilla de references/reglas.md con «Bs {campo}» como «cerca de Bs {campo}» si la cuenta es aproximada."""
    if not _cerca(ap, cuenta):
        return plantilla
    viejo = "Bs {" + campo + "}"
    if viejo not in plantilla:
        raise RuntimeError(f"la plantilla no trae «{viejo}»: no se puede marcar como aproximada")
    return plantilla.replace(viejo, "cerca de " + viejo)


def _por_cortes(x: float, cortes: list, resto: str) -> str:
    x = round(x, 9)  # sin ruido de punto flotante en el límite
    for op, lim, codigo in cortes:
        if (op == "<" and x < lim) or (op == "<=" and x <= lim) or (op == ">=" and x >= lim):
            return codigo
    return resto


# --- `dijo`: cada cifra del dueño va estructurada ------------------------------------------------------------------
def _lector_dijo(unidad: str):
    """El dato con «%» o «días» al final se lee como lo dijo el dueño («5 %», «20 días»); otra unidad no se lee."""
    if unidad == "%":
        return C.leer_porcentaje, {"decimales": None}
    return C.leer_plazo, {"unidad": "dias"}


# Qué base y dirección mide cada pregunta de porcentaje: el adelanto es sobre el pedido (venta), el dólar sube el costo.
BASES_DIJO = {"adelanto": (None, "venta"), "dolar_sube": (None, "costo")}
DIRECCION_DIJO = {"adelanto": (None,), "dolar_sube": (None, "sube"), "credito": (None,)}
_PALABRA_FRACCION = re.compile(r"(?<![a-z])(todo|toda|todos|nada|ningun[oa]?|mitad|cuartos?|tercios?|totalidad)(?![a-z])")


def _palabra_sin_cifra(txt) -> bool:
    return isinstance(txt, str) and bool(_PALABRA_FRACCION.search(_sin_tildes(txt))) and not re.search(r"\d", txt)


def _compatible(q: str, unidad: str, txt: str, L) -> bool:
    """Lo que HEAD dejaba en revisar y el lector nuevo ahora lee solo se imprime si es lo que la pregunta mide: sin
    «todo»/«la mitad»/«nada» como cifra, sin «4 de 6», con la base y la dirección de la pregunta («10 % sobre el costo» o
    «subió 10 %» no son «cuánto te pagan de adelanto»). Todo lo demás se repregunta."""
    if getattr(L, "de", None) is not None:
        return False
    if L.direccion not in DIRECCION_DIJO.get(q, (None,)):
        return False
    if unidad == "%" and L.base not in BASES_DIJO.get(q, (None,)):
        return False
    return True


def leer_dijo(e: dict, R: dict) -> dict:
    """[{"pregunta": "credito", "numero": 20, "unidad": "días", "aproximado": true}] → {pregunta: {...}}. Un error de forma
    detiene el script; un número que no se puede leer (NaN, infinito, negativo, fuera de rango) deja esa pregunta en revisar."""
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
        cfg = R["cifras"].get(q) if isinstance(q, str) else None
        if cfg is None:
            raise SystemExit(f"«dijo»: la pregunta «{q}» no tiene una cifra (usa: {', '.join(R['cifras'])}).")
        if q in out:
            raise SystemExit(f"«dijo»: la pregunta «{q}» viene dos veces.")
        if item.get("unidad") != cfg["unidad"]:
            raise SystemExit(f"«dijo»: la unidad de «{q}» es «{cfg['unidad']}».")
        if not isinstance(item.get("aproximado"), bool):
            raise SystemExit("«dijo»: «aproximado» es true o false.")
        n = item.get("numero")
        txt = item.get("texto")
        aprox = item["aproximado"]
        if txt in (None, "") and n is None:
            n = None
        else:
            if not isinstance(txt, str) or not txt.strip():
                raise SystemExit(f"«dijo»: falta el «texto» de «{q}», la cifra tal como la dijo el dueño; repregúntale.")
            fn, kw = _lector_dijo(cfg["unidad"])
            L = C.cotejar(n, txt, lector=fn, **kw)
            if _palabra_sin_cifra(txt):
                L = C.Lectura("ambiguo", txt)  # «todo», «la mitad», «nada» no son una cifra (HEAD: revisar)
            if L.estado == "no_coincide":
                raise SystemExit(f"«dijo»: la cifra {n!r} de «{q}» no coincide con lo que dijo el dueño; repregúntale.")
            if L.estado == "ok" and not _compatible(q, cfg["unidad"], txt, L):
                L.estado = "ambiguo"  # la lectura nueva ve más que HEAD: solo vale lo que la pregunta mide (ver _compatible)
            if L.estado == "ok" and L.se_lee:
                aprox = aprox or L.aproximado
            else:
                n = float("nan")  # ambiguo, ilegible u otra unidad: la pregunta queda en revisar
        bien = (isinstance(n, (int, float)) and not isinstance(n, bool) and (isinstance(n, int) or math.isfinite(n))
                and 0 <= n <= cfg["max"])
        fuera = isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) and n > cfg["max"]  # «150 %» de adelanto
        out[q] = {"numero": float(n) if bien else None, "unidad": cfg["unidad"], "aprox": aprox, "fuera": fuera}
    return out


def frase_cifra(c: dict) -> str:
    pref = ("unos " if c["unidad"] == "días" else "cerca de ") if c["aprox"] else ""
    return pref + fmt_dec(c["numero"]) + (" %" if c["unidad"] == "%" else " días")


def _cobertura(cu: dict, ingreso, cod_ad, ad_exacto, aprox) -> str:
    """¿El adelanto cubre lo que te cuesta el pedido? «cubre» (seguro: ni un boliviano tuyo), «no_cubre» (seguro: pones plata tuya) o
    «incierto» (el costo o el adelanto no se saben con exactitud, o la opción elegida deja las dos posibilidades). Las frases de
    «financias tú» y «pondrías menos plata tuya» solo salen con «no_cubre»; con «cubre» el adelanto ya paga el costo."""
    if "costo_total" not in cu or ingreso is None or cod_ad is None:
        return "incierto"
    if aprox & {"cantidad", "precio_unidad_bs", "costo_unidad_bs", "extras_bs", "dolar_sube", "adelanto_bs", "adelanto"}:
        return "incierto"
    costo = round(cu["costo_total"], 9)
    if ad_exacto is not None:
        lo = hi = round(ad_exacto, 9)
    else:  # solo la opción: «la mitad o más», «menos de la mitad», «nada»
        lo, hi = {"mitad_o_mas": (ingreso / 2, ingreso), "poco": (0.0, ingreso / 2), "ninguno": (0.0, 0.0)}[cod_ad]
    return "cubre" if lo >= costo else "no_cubre" if hi < costo else "incierto"


# --- Evaluación --------------------------------------------------------------------------------------------------
def _entrada(montos: dict, k: str, R: dict) -> dict:
    """Una cifra en bolivianos o unidades: {'estado': ok|falta|ilegible|ambiguo, 'valor': x}."""
    v = montos.get(k)
    if v in (None, ""):
        return {"estado": "falta", "valor": None}
    est, x = leer_monto(v, R["entradas"][k]["modo"])
    if est == "ok" and k in ("cantidad", "precio_unidad_bs") and x == 0:
        return {"estado": "cero", "valor": None}  # sí se leyó: es 0, y con 0 no se puede calcular
    if est == "ok" and k in ("cantidad", "precio_unidad_bs") and x < 0:
        return {"estado": "ilegible", "valor": None}
    if est == "ok" and k == "costo_unidad_bs" and _palabra_sin_cifra(v):
        return {"estado": "ilegible", "valor": None}  # «nada» como costo no es Bs 0 (HEAD: revisar)
    return {"estado": est, "valor": x}


def _de(dato: str) -> str:
    return "del " + dato[3:] if dato.startswith("el ") else "de " + dato


def unidades(n: float) -> str:
    return "1 unidad" if n == 1 else f"{fmt_n(n)} unidades"


def _msg_entrada(k: str, ent: dict, R: dict) -> dict:
    dato = R["entradas"][k]["dato"]
    if ent["estado"] == "ambiguo":
        return {"tipo": "ambiguo", "dato": dato, "como": FR("dime_completa", dato=dato), "msg": FR("no_claro", dato=dato)}
    if ent["estado"] == "cero":
        return {"tipo": "cero", "dato": dato, "como": FR("cero_como", dato=dato), "msg": FR("cero", dato=dato)}
    if ent["estado"] == "ilegible":
        return {"tipo": "ilegible", "dato": dato, "como": FR("escribe_numeros", dato=dato), "msg": FR("no_leer", dato=dato)}
    return {"tipo": "falta", "dato": dato, "como": R["entradas"][k]["como"], "msg": FR("falta", datos=dato)}


def _msg_falta(clave: str, como: str, R: dict, tipo: str = "falta") -> dict:
    dato = R["datos"][clave]
    if tipo == "ilegible":
        return {"tipo": "ilegible", "dato": dato, "como": FR("escribe_numeros", dato=dato), "msg": FR("no_leer", dato=dato)}
    return {"tipo": "falta", "dato": dato, "como": como, "msg": FR("falta", datos=dato)}


def _texto_faltas(faltan: list[dict]) -> str:
    """Lo que falta en una frase («Falta: a, b y c»), y aparte lo que no se pudo leer."""
    datos = [f["dato"] for f in faltan if f["tipo"] == "falta"]
    otros = [f["msg"] for f in faltan if f["tipo"] != "falta"]
    return ". ".join(([FR("falta", datos=_lista(datos))] if datos else []) + otros)


def evaluar(e: dict, reglas: dict | None = None) -> dict:
    """Colores por cosa, la cosa más urgente, las cuentas y el veredicto general, solo con lo que respondió el dueño."""
    R = reglas or leer_reglas()
    resp = dict(e.get("respuestas") or {})
    montos = e.get("montos") or {}
    if not isinstance(montos, dict) or not isinstance(resp, dict):
        raise SystemExit("«respuestas» y «montos» son objetos (references/entrega.md).")
    montos = {k: _texto_de(v) for k, v in montos.items()}
    aprox = {k for k in (e.get("aproximadas") or []) if k in CLAVES_APROX}
    aprox |= {k for k, t in montos.items() if k in CAMPOS_MONTOS and es_aproximado(t, R["entradas"][k]["modo"])}  # «unos 18 mil» ⇒ aproximado
    dijo = leer_dijo(e, R)
    if dijo.get("dolar_sube") and dijo["dolar_sube"]["aprox"]:
        aprox.add("dolar_sube")  # «casi 10 %» (o aproximado: true en el dijo): lo que sale de esa cifra se marca igual que ella
    tiene = ({k for k in CAMPOS_MONTOS if montos.get(k) not in (None, "")}
             | {k for k, v in dijo.items() if v and v["numero"] is not None})
    aprox &= tiene  # «aproximado» solo si hay cifra dicha
    conflictos: list[str] = []
    ent = {k: _entrada(montos, k, R) for k in ("cantidad", "precio_unidad_bs", "costo_unidad_bs")}
    cant, p, c = (ent[k]["valor"] for k in ("cantidad", "precio_unidad_bs", "costo_unidad_bs"))
    faltas: dict[str, list[dict]] = {"margen": []}
    for k in ("cantidad", "precio_unidad_bs", "costo_unidad_bs"):
        if ent[k]["estado"] != "ok":
            faltas["margen"].append(_msg_entrada(k, ent[k], R))

    # lo que el precio no incluye
    extras, cod_ex = None, resp.get("extras")
    m_ex = montos.get("extras_bs")
    if m_ex not in (None, ""):
        ent["extras_bs"] = _entrada(montos, "extras_bs", R)
        if ent["extras_bs"]["estado"] == "ok":
            extras = ent["extras_bs"]["valor"]
            if cod_ex == "hay" and extras == 0:
                conflictos.append("extras: la IA puso «hay» y el monto es 0")
            if cod_ex == "nada" and extras > 0:
                conflictos.append("extras: la IA puso «nada» y el monto dice otra cosa")
            if cod_ex == "no_se":
                conflictos.append("extras: la IA puso «no_se» y dio un monto")
        else:
            faltas["margen"].append(_msg_entrada("extras_bs", ent["extras_bs"], R))
    elif cod_ex == "nada":
        extras = 0.0
    elif cod_ex == "hay":
        faltas["margen"].append(_msg_falta("extras", FR("como_extras_hay"), R))
    else:
        faltas["margen"].append(_msg_falta("extras", R["entradas"]["extras_bs"]["como"], R))

    # el dólar
    sube, cod_d = None, resp.get("dolar")
    d_s = dijo.get("dolar_sube")
    depende = cod_d in ("depende", "depende_no_se") or (d_s is not None and d_s["numero"] not in (None, 0.0))
    if d_s is not None and d_s["numero"] is None:
        faltas["margen"].append(_msg_falta("dolar_sube", "", R, "ilegible"))
        dijo.pop("dolar_sube")
    elif d_s is not None:
        sube = d_s["numero"]
        if cod_d == "no_depende" and sube > 0:
            conflictos.append("dolar: la IA puso «no_depende» y la cifra que dijo el dueño dice que sube")
    elif cod_d == "no_depende":
        sube = 0.0
    elif cod_d in ("depende", "depende_no_se"):
        faltas["margen"].append(_msg_falta("dolar_sube", FR("como_dolar_sube"), R))
    else:
        faltas["margen"].append(_msg_falta("dolar", FR("como_dolar"), R))

    # las cuentas
    cuentas: dict = {"cantidad": cant, "precio": p, "costo": c, "extras": extras, "sube": sube, "depende": depende}
    completo = all(x is not None for x in (cant, p, c, extras, sube))
    if cant is not None and p is not None:
        cuentas["ingreso"] = cant * p
        cuentas["adelanto_50"] = cuentas["ingreso"] * R["adelanto_pedido_pct"] / 100
    margen_color, nivel = None, None
    if completo:
        ingreso = cant * p
        costo_total = cant * c * (1 + sube / 100) + extras
        ganancia = ingreso - costo_total
        nivel = round(ganancia / ingreso * 100, 9)  # sin ruido de punto flotante en el límite
        por_unidad = costo_total / cant
        cuentas.update(costo_total=costo_total, ganancia=ganancia, margen_pct=nivel, costo_unidad_eff=c * (1 + sube / 100),
                       precio_eq=_techo_centavo(por_unidad), precio_min=_techo_centavo(por_unidad / (1 - R["verde_desde_pct"] / 100)))
        if depende and c > 0 and ((ingreso - extras) / (cant * c) - 1) * 100 > 0:
            cuentas["sube_max"] = ((ingreso - extras) / (cant * c) - 1) * 100
        margen_color = _por_cortes(nivel, R["cortes_margen"], R["resto_margen"])
    elif p is not None and c is not None:
        cota = round((p - c) / p * 100, 9)  # lo que falta solo puede bajar lo que te queda
        if cota <= 0:
            margen_color, nivel = "rojo", cota
            cuentas["margen_cota_pct"] = cota

    # el pago
    ingreso = cuentas.get("ingreso")
    pago_q: dict[str, dict] = {}
    faltas["pago"] = []
    ad_cfg, cr_cfg = R["cifras"]["adelanto"], R["cifras"]["credito"]
    m_ad = montos.get("adelanto_bs")
    d_ad = dijo.get("adelanto")
    cuenta_ad = None
    cod_ad = None
    pago_total = False  # el adelanto es todo el pedido: no hay saldo que cobrar
    pago_incoherente = False  # el adelanto no cuadra con el pedido (mayor que el total): el saldo no se evalúa
    ad_aprox = bool(aprox & {"adelanto_bs", "adelanto", "cantidad", "precio_unidad_bs"}) or bool(d_ad and d_ad["aprox"])
    ad_exacto = None  # el adelanto en Bs si se sabe con exactitud (para saber si cubre el costo)
    if m_ad not in (None, ""):
        ent["adelanto_bs"] = _entrada(montos, "adelanto_bs", R)
        if ent["adelanto_bs"]["estado"] != "ok":
            faltas["pago"].append(_msg_entrada("adelanto_bs", ent["adelanto_bs"], R))
        elif ingreso is None:
            faltas["pago"].append({"tipo": "falta", "dato": "el precio y la cantidad para calcular el adelanto", "como": FR("como_adelanto_cuenta"),
                                   "msg": FR("falta_adelanto_cuenta")})
        else:
            pct = round(ent["adelanto_bs"]["valor"] / ingreso * 100, 9)
            if pct > 100:
                # un adelanto mayor que el total no es una cifra que se pueda usar: el saldo que sale de ahí no existe, así que
                # el pago queda en revisar y los días de saldo no se evalúan (sin saldo claro no hay rojo por el saldo)
                faltas["pago"].append({"tipo": "no_cuadra", "dato": R["entradas"]["adelanto_bs"]["dato"],
                                       "como": "revisa la cifra del adelanto: es mayor que el total del pedido.", "msg": FR("adelanto_mayor")})
                pago_incoherente = True
                conflictos.append("adelanto: es mayor que el total del pedido; el pago queda en revisar")
            else:
                cod_ad = _por_cortes(pct, ad_cfg["cortes"], ad_cfg["resto"])
                # «casi 1.000 de 1.000» no es seguro que sea todo el pedido: con una cifra aproximada el saldo se sigue preguntando
                pago_total = pct == 100 and not ad_aprox
                ad_exacto = None if ad_aprox else ent["adelanto_bs"]["valor"]
                cuentas["adelanto_pct"] = pct
                cuenta_ad = (f"{'cerca de ' if 'adelanto_bs' in aprox else ''}{fmt_bs(ent['adelanto_bs']['valor'])} de {_cerca(aprox, 'ingreso')}{fmt_bs(ingreso)} del pedido: "
                             f"{_cerca(aprox, 'adelanto_pct')}{fmt_pct(pct, 50.0)}")
                if d_ad is not None and d_ad["numero"] is not None and _por_cortes(d_ad["numero"], ad_cfg["cortes"], ad_cfg["resto"]) != cod_ad:
                    conflictos.append("adelanto: el monto en Bs y el porcentaje que dijo el dueño no dan lo mismo; manda el monto")
    elif d_ad is not None:
        if d_ad["numero"] is None and d_ad.get("fuera"):
            # más de 100 % de adelanto: igual que un adelanto mayor que el total; el saldo no se evalúa
            faltas["pago"].append({"tipo": "no_cuadra", "dato": R["entradas"]["adelanto_bs"]["dato"],
                                   "como": "revisa la cifra del adelanto: es mayor que el total del pedido.", "msg": FR("adelanto_mayor")})
            pago_incoherente = True
            conflictos.append("adelanto: es mayor que el total del pedido; el pago queda en revisar")
            dijo.pop("adelanto")
        elif d_ad["numero"] is None:
            faltas["pago"].append(_msg_falta("adelanto", "", R, "ilegible"))
            dijo.pop("adelanto")
        else:
            cod_ad = _por_cortes(d_ad["numero"], ad_cfg["cortes"], ad_cfg["resto"])
            pago_total = round(d_ad["numero"], 9) == 100 and not ad_aprox
            if not ad_aprox and ingreso is not None:
                ad_exacto = d_ad["numero"] * ingreso / 100
    if cod_ad is not None:
        if isinstance(resp.get("adelanto"), str) and resp["adelanto"] != cod_ad:
            conflictos.append(f"adelanto: la IA puso «{resp['adelanto']}» y la cifra del dueño da «{cod_ad}»")
        resp["adelanto"] = cod_ad
    elif m_ad in (None, "") and d_ad is None:
        cod_ad = resp.get("adelanto") if resp.get("adelanto") in R["preguntas"]["adelanto"]["opciones"] else None
        if cod_ad is None:
            faltas["pago"].append(_msg_falta("adelanto", R["preguntas"]["adelanto"]["como"], R))
    d_cr = dijo.get("credito")
    cod_cr = None
    if pago_incoherente:
        dijo.pop("credito", None)  # sin un adelanto que cuadre no se sabe si hay saldo: no se evalúa
    elif pago_total:
        # el adelanto es todo el pedido: no hay saldo, así que ni se pregunta ni cuenta. Si el dueño dio días de saldo igual, las dos
        # cosas no pueden ser ciertas: el pago queda en REVISAR (nunca verde ni rojo por un saldo dudoso) y llega al PDF; se repregunta
        if d_cr is not None or resp.get("credito") in R["preguntas"]["credito"]["opciones"]:
            conflictos.append("adelanto: el adelanto es todo el pedido y dio días para el saldo; repregunta cuál de las dos cosas es")
            faltas["pago"].append({"tipo": "no_cuadra", "dato": FR("dato_adelanto_saldo"), "como": FR("como_adelanto_saldo"),
                                   "msg": FR("adelanto_saldo")})
        dijo.pop("credito", None)
    elif d_cr is not None:
        if d_cr["numero"] is None:
            faltas["pago"].append(_msg_falta("credito", "", R, "ilegible"))
            dijo.pop("credito")
        else:
            cod_cr = _por_cortes(d_cr["numero"], cr_cfg["cortes"], cr_cfg["resto"])
            if isinstance(resp.get("credito"), str) and resp["credito"] != cod_cr:
                conflictos.append(f"credito: la IA puso «{resp['credito']}» y la cifra del dueño da «{cod_cr}»")
            resp["credito"] = cod_cr
    else:
        cod_cr = resp.get("credito") if resp.get("credito") in R["preguntas"]["credito"]["opciones"] else None
        if cod_cr is None:
            faltas["pago"].append(_msg_falta("credito", R["preguntas"]["credito"]["como"], R))
    resp["adelanto"], resp["credito"] = cod_ad, cod_cr
    cuentas["pago_total"] = pago_total
    cuentas["cobertura"] = _cobertura(cuentas, ingreso, cod_ad, ad_exacto, aprox)

    # las cuatro cosas
    areas = {}

    def _area(clave, detalle, falt):
        colores = [d["color"] for d in detalle]
        if "rojo" in colores:
            color = "rojo"
        elif falt or not colores:
            color = None
        else:
            color = max(colores, key=PESO.get)
        areas[clave] = {"nombre": R["areas"][clave], "color": color, "faltan": falt, "detalle": detalle,
                        "motivos": [d["etiqueta"] for d in detalle]}

    det_m = []
    if margen_color:
        det_m.append({"q": "margen", "codigo": margen_color, "etiqueta": R["margen_opciones"][margen_color], "color": margen_color,
                      "aprox": any(k in aprox for k in ("cantidad", "precio_unidad_bs", "costo_unidad_bs", "extras_bs", "dolar_sube")),
                      "dijo": None})
    _area("margen", det_m, faltas["margen"])
    for clave, q in (("capacidad", "capacidad"), ("plazo", "plazo")):
        cod, falt, det = resp.get(q), [], []
        if cod in R["preguntas"][q]["opciones"]:
            et, col = R["preguntas"][q]["opciones"][cod]
            det.append({"q": q, "codigo": cod, "etiqueta": et, "color": col, "aprox": q in aprox, "dijo": None})
        else:
            if cod is not None:
                raise SystemExit(f"«{q}»: «{cod}» no es una opción (references/reglas.md).")
            falt.append(_msg_falta(q, R["preguntas"][q]["como"], R))
        _area(clave, det, falt)
    det_p = []
    for q, cod in (("adelanto", cod_ad), ("credito", cod_cr)):
        if cod in R["preguntas"][q]["opciones"]:
            et, col = R["preguntas"][q]["opciones"][cod]
            det_p.append({"q": q, "codigo": cod, "etiqueta": et, "color": col, "aprox": q in aprox,
                          "dijo": dijo.get(q), "cuenta": cuenta_ad if q == "adelanto" else None})
    _area("pago", det_p, faltas["pago"])

    con_color = [k for k in R["orden_urgencia"] if areas[k]["color"]]
    hay = len(con_color) >= R["minimo_areas"] or any(areas[k]["color"] == "rojo" for k in con_color)
    general, urgente = "no_se_puede_evaluar", None
    if hay:
        general = max((areas[k]["color"] for k in con_color), key=PESO.get)
        if general != "verde":
            urgente = next(k for k in R["orden_urgencia"] if areas[k]["color"] == general)
    return {"areas": areas, "general": general, "urgente": urgente, "conflictos": conflictos, "resueltas": resp,
            "cuentas": cuentas, "entradas": ent, "aprox": aprox, "dijo": dijo, "completo": completo,
            "faltan_margen": faltas["margen"]}


# --- Los campos libres de la IA, validados -----------------------------------------------------------------------
LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"


def cifra_en_rubro(t) -> bool:
    """El rubro es un contexto en frase libre: no puede traer cifras («imprenta 24 horas») ni números en palabras («veinte mil
    clientes»). Toda cifra impresa pasa por el lector {numero, texto}. («un», «una» y «uno» no cuentan.)"""
    if not isinstance(t, str):
        return False
    return bool(C.cifras_en_frase(t))


def _limpio(t) -> str | None:
    if not isinstance(t, str):
        return None
    return " ".join(t.split()) or None


def _sin_control(t) -> bool:
    return isinstance(t, str) and not any(unicodedata.category(c).startswith("C") for c in t)


def rubro_valido(t) -> str | None:
    """Solo la forma: 1 a 4 palabras de letras, sin saltos de línea ni caracteres de control. Se imprime solo si el dueño
    lo confirmó (`perfil.rubro_confirmado`): el script no juzga palabras."""
    if not _sin_control(t):
        return None
    t = _limpio(t)
    if not t or len(t) > 40 or not re.fullmatch(rf"[{LETRAS}]+(?: [{LETRAS}]+){{0,3}}", t):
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


def nombre_valido(t) -> str | None:
    """Solo la forma: 1 a 6 palabras (letras latinas, números, & . ' -), sin saltos de línea ni caracteres de control."""
    if not _sin_control(t):
        return None
    t = _limpio(t)
    if not t or len(t) > 60 or not re.fullmatch(rf"[{LETRAS}0-9&.'’-]+(?: [{LETRAS}0-9&.'’-]+){{0,5}}", t):
        return None
    return t


def nombre_del_dueno(e: dict) -> str | None:
    """El nombre del negocio sale tal cual lo escribió el dueño, solo si el skill se lo leyó de vuelta y él dijo «sí»."""
    return nombre_valido(e.get("negocio")) if e.get("nombre_confirmado") is True else None


def avisos_de_texto(e: dict) -> list[str]:
    """Lo que se omite del PDF y el dueño debe saber (el skill se lo dice en el chat)."""
    out = []
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    if e.get("negocio") not in (None, "") and nombre_del_dueno(e) is None:
        out.append("El nombre del negocio no sale en el PDF: falta que el dueño confirme que se escribe así (nombre_confirmado) o no tiene "
                   "una forma válida (1 a 6 palabras, sin símbolos raros).")
    if p.get("rubro") not in (None, "") and (p.get("rubro_confirmado") is not True or rubro_valido(p.get("rubro")) is None):
        out.append("El rubro no sale en el PDF: falta que el dueño confirme que se escribe así (perfil.rubro_confirmado) o no tiene una "
                   "forma válida (1 a 4 palabras de letras).")
    return out


def perfil_del_dueno(e: dict) -> dict:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    return {"rubro": rubro_valido(p.get("rubro")) if p.get("rubro_confirmado") is True else None, "ciudad": ciudad_valida(p.get("ciudad")), "quien": quien_valido(p.get("quien"))}


def resumen_del_script(e: dict, ev: dict) -> str:
    p = perfil_del_dueno(e)
    if p["rubro"] and p["ciudad"]:
        frase = FR("resumen", rubro=p["rubro"], ciudad=p["ciudad"])
    elif p["rubro"]:
        frase = FR("resumen_sin_ciudad", rubro=p["rubro"])
    elif p["ciudad"]:
        frase = FR("resumen_sin_rubro", ciudad=p["ciudad"])
    else:
        frase = FR("resumen_vacio")
    if p["quien"]:
        frase += " " + FR("quien", quien=p["quien"])
    cu, ap = ev["cuentas"], ev["aprox"]
    if cu.get("cantidad") is not None and cu.get("precio") is not None:
        a1 = "cerca de " if "cantidad" in ap else ""
        a2 = "cerca de " if "precio_unidad_bs" in ap else ""
        frase += " " + FR("pedido_de", cantidad=a1 + unidades(cu["cantidad"]), precio=a2 + fmt_bs_exacto(cu["precio"]), total=_cerca(ap, "ingreso") + fmt_bs(cu["ingreso"]))
    return frase


def revisar_textos(e: dict, ev: dict | None = None, R: dict | None = None) -> list[str]:
    """Lo que la IA llena y no pasa la validación: campos que no existen, texto libre y tipos equivocados.
    El rubro, la ciudad, quién y el nombre del negocio que no pasan no se detienen: se omiten del PDF."""
    R = R or leer_reglas()
    fallas = []
    for k in e:
        if k not in CAMPOS:
            fallas.append(SIN_ARCHIVOS if re.search(r"archivo|excel|csv|xls|hoja|columna", k, re.I) else MENSAJE_CAMPO.format(k=k))
    if "nombre_confirmado" in e and not isinstance(e["nombre_confirmado"], bool):
        fallas.append("nombre_confirmado es true o false (un booleano)")
    if "ya_es_cliente" in e and not isinstance(e["ya_es_cliente"], bool):
        fallas.append("ya_es_cliente es true o false (un booleano), no texto ni número")
    if e.get("canal", "claude") not in CANALES:
        fallas.append("canal es «claude», «chatgpt» o «whatsapp»")
    if "perfil" in e and e["perfil"] is not None and not isinstance(e["perfil"], dict):
        fallas.append("perfil es un objeto {rubro, ciudad, quien}")
    elif isinstance(e.get("perfil"), dict):
        for k in e["perfil"]:
            if k not in ("rubro", "rubro_confirmado", "ciudad", "quien"):
                fallas.append(f"perfil.{k} no existe: solo rubro, rubro_confirmado, ciudad y quien")
        if cifra_en_rubro(e["perfil"].get("rubro")):
            fallas.append("perfil.rubro no lleva cifras ni números en palabras («imprenta 24 horas», «veinte mil clientes»): "
                          "solo el tipo de negocio, con las palabras del dueño; toda cifra va en montos o dijo con su texto")
        if "rubro_confirmado" in e["perfil"] and not isinstance(e["perfil"]["rubro_confirmado"], bool):
            fallas.append("perfil.rubro_confirmado es true o false")
        if e["perfil"].get("ciudad") not in (None, "") and ciudad_valida(e["perfil"].get("ciudad")) is None:
            fallas.append("perfil.ciudad no es una ciudad de la lista de Bolivia del script: pon una ciudad de la lista (o quita el campo)")
        if e["perfil"].get("quien") not in (None, "") and quien_valido(e["perfil"].get("quien")) is None:
            fallas.append("perfil.quien no es de la lista (tu hermana, tu hermano, tu esposa, tu esposo, tu socio, tu socia, tu hijo, tu hija, "
                          "tu mamá, tu papá, tu equipo): usa uno o quita el campo")
    r, m = e.get("respuestas"), e.get("montos")
    if r is not None and not isinstance(r, dict):
        fallas.append("«respuestas» es un objeto")
    elif isinstance(r, dict):
        for k, v in r.items():
            if k not in CAMPOS_RESPUESTAS:
                fallas.append(f"respuestas.{k} no existe (usa: {', '.join(CAMPOS_RESPUESTAS)})")
                continue
            if v is None:
                continue
            ops = R["codigos"].get(k) or list(R["preguntas"][k]["opciones"])
            if not isinstance(v, str) or v not in ops:
                fallas.append(f"respuestas.{k}: «{v}» no es una opción; usa uno de {', '.join(ops)} o null")
    if m is not None and not isinstance(m, dict):
        fallas.append("«montos» es un objeto")
    elif isinstance(m, dict):
        for k in m:
            if k not in CAMPOS_MONTOS:
                fallas.append(f"montos.{k} no existe (usa: {', '.join(CAMPOS_MONTOS)})")
                continue
            fallas += _revisar_monto(k, m[k], R["entradas"][k]["modo"])
    ap = e.get("aproximadas")
    if ap is not None and not isinstance(ap, list):
        fallas.append("«aproximadas» es una lista de claves")
    elif isinstance(ap, list):
        for k in ap:
            if k not in CLAVES_APROX:
                fallas.append(f"aproximadas: «{k}» no es una clave válida")
    return fallas


# --- Lo que escribe el script (plantillas de references/reglas.md) ----------------------------------------------
def _minus(t: str) -> str:
    return t[:1].lower() + t[1:]


def _lista(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def _peores(a: dict) -> list[dict]:
    if not a["detalle"]:
        return []
    m = max(PESO[x["color"]] for x in a["detalle"])
    return [x for x in a["detalle"] if PESO[x["color"]] == m]


def _dice(det: dict) -> str:
    if det.get("cuenta"):
        return ". " + FR("con_cifras", cuenta=det["cuenta"])
    if det.get("dijo") and det["dijo"]["numero"] is not None:
        return ". " + FR("dijiste", cifra=frase_cifra(det["dijo"]))
    return ""


def _etiquetas(a: dict, minus: bool = False) -> str:
    return "".join(
        (" y " if minus and i else ". " if i else "") + (_minus(d["etiqueta"]) if minus else d["etiqueta"])
        + ("" if minus else _dice(d) + (". " + FR("aproximado") if d["aprox"] else ""))
        for i, d in enumerate(_peores(a)))


def clave_oferta(ev: dict) -> str:
    return ev["urgente"] or "general"


def _frase_revisar(areas: dict) -> str:
    sin = [a for a in areas.values() if a["color"] is None]
    if not sin:
        return ""
    por_falta = [a["nombre"] for a in sin if all(f["tipo"] == "falta" for f in a["faltan"])]
    por_cifra = [a["nombre"] for a in sin if any(f["tipo"] in ("ambiguo", "ilegible") for f in a["faltan"])]
    por_cero = [a["nombre"] for a in sin if a["nombre"] not in por_cifra and any(f["tipo"] == "cero" for f in a["faltan"])]
    por_no_cuadra = [a["nombre"] for a in sin if a["nombre"] not in por_cifra and any(f["tipo"] == "no_cuadra" for f in a["faltan"])]
    partes = []
    if por_falta:
        partes.append(FR("revisar_uno" if len(por_falta) == 1 else "revisar_varios", cosas=_lista([_minus(x) for x in por_falta])))
    if por_cifra:
        partes.append(FR("confirmar_cifra", cosas=_lista([_minus(x) for x in por_cifra])))
    if por_cero:
        partes.append(FR("confirmar_cero", cosas=_lista([_minus(x) for x in por_cero])))
    if por_no_cuadra:
        partes.append(FR("confirmar_no_cuadra", cosas=_lista([_minus(x) for x in por_no_cuadra])))
    return " ".join(partes)


def condiciones(ev: dict, P: dict) -> list[str]:
    """Qué pedir a cambio: una línea por condición, de las plantillas, en el orden de reglas.md."""
    A, cu, out, ap = ev["areas"], ev["cuentas"], [], ev["aprox"]
    C = P["condicion"]
    m = A["margen"]["color"]
    if m == "rojo":
        t = _plantilla_cerca(_plantilla_cerca(C["margen_rojo"], "precio_eq", ap, "precio_eq"), "precio_min", ap, "precio_min")
        out.append(t.format(precio_eq=fmt_bs(cu["precio_eq"])[3:], precio_min=fmt_bs(cu["precio_min"])[3:])
                   if "precio_min" in cu else C["margen_rojo_sin_cuenta"])
    elif m == "amarillo":
        out.append(_plantilla_cerca(C["margen_amarillo"], "precio_min", ap, "precio_min").format(precio_min=fmt_bs(cu["precio_min"])[3:]))
    if cu.get("depende") and m != "verde":
        # «el día en que cobres el adelanto» solo si hay adelanto: sin adelanto (o sin saber) no se manda a cobrar uno que no existe
        con_adelanto = next((d["codigo"] for d in A["pago"]["detalle"] if d["q"] == "adelanto"), None) in ("mitad_o_mas", "poco")
        out.append(C["dolar"] if con_adelanto else C["dolar_sin_adelanto"])
    for q in ("adelanto", "credito"):
        for d in A["pago"]["detalle"]:
            if d["q"] == q and d["color"] != "verde":
                if q == "adelanto":
                    out.append(_plantilla_cerca(C["adelanto"], "adelanto_50", ap, "adelanto_50").format(adelanto_50=fmt_bs(cu["adelanto_50"]).replace("Bs ", ""))
                               if "adelanto_50" in cu else C["adelanto_sin_cuenta"])
                else:
                    out.append(C["credito_rojo_" + cu.get("cobertura", "incierto")] if d["color"] == "rojo" else C["credito_amarillo"])
    for q in ("capacidad", "plazo"):
        c = A[q]["color"]
        if c in ("amarillo", "rojo"):
            out.append(C[f"{q}_{c}"])
    if cu.get("extras"):
        if "costo_total" in cu:  # «ya contamos» solo si la cuenta está hecha
            out.append(_plantilla_cerca(C["extras"], "extras", ap, "extras").format(extras=fmt_bs(cu["extras"]).replace("Bs ", "")))
        else:
            out.append(C["extras_sin_cuenta"])
    return out


def frases_del_script(e: dict, ev: dict, R: dict, P: dict) -> dict:
    cliente = e.get("ya_es_cliente") is True
    areas, urg = ev["areas"], ev["urgente"]
    notas = {}
    for clave, a in areas.items():
        falt = _texto_faltas(a["faltan"])
        if a["detalle"]:
            nota = _etiquetas(a) + (". " + falt if falt else "")
        else:
            nota = falt
        notas[clave] = nota
    veredicto = cierre = primer = None
    if ev["general"] != "no_se_puede_evaluar":
        revisar = _frase_revisar(areas)
        if urg:
            a = areas[urg]
            partes = [f"{a['nombre']}: {_etiquetas(a, minus=True)}."]
            otras = [x["nombre"] for c, x in areas.items() if c != urg and x["color"] in ("amarillo", "rojo")]
            if otras:
                partes.append(FR("atender", cosas=_lista([_minus(x) for x in otras])))
        else:
            partes = [FR("verde_todo")]
        if revisar:
            partes.append(revisar)
        veredicto = " ".join(partes)
        if urg:
            a = areas[urg]
            peor = a["color"]
            mejoras = [P["mejora"][d["q"]][peor] for d in a["detalle"] if d["color"] == peor]
            pendientes = [FR("cierre_dato", datos=f["dato"]) if f["tipo"] == "falta" else FR("cierre_confirma", datos=f["dato"])
                          for f in a["faltan"]]
            cierre = (f"Para pasar a {'amarillo' if peor == 'rojo' else 'verde'} en {_minus(a['nombre'])}, falta que {_lista(mejoras + pendientes)}. "
                      f"{P['colas']['pago'][ev['cuentas'].get('cobertura', 'incierto')] if urg == 'pago' else P['colas'][urg][peor] if isinstance(P['colas'][urg], dict) else P['colas'][urg]}")
            lineas = condiciones(ev, P)
            primer = P["cabecera"] + "\n" + "\n".join("- " + x for x in lineas)
        else:
            cierre = P["cierre_verde"]
            primer = P["paso_verde"]
    return {"notas": notas, "veredicto": veredicto, "cierre": cierre, "primer_paso": primer,
            "linea_cliente": ((P["linea_cliente_sin_saldo"] if ev["cuentas"].get("pago_total") else P["linea_cliente"])
                              if cliente and veredicto and ev["general"] != "rojo" else None)}


# --- El PDF --------------------------------------------------------------------------------------------------------
def cargar_molde():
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


def primer_paso_sin_veredicto(ev: dict) -> str:
    lineas = []
    for a in ev["areas"].values():
        if a["color"] is None and a["faltan"]:
            pasos = " ".join(f["como"][:1].upper() + f["como"][1:] for f in a["faltan"])
            lineas.append(f"{a['nombre']}: {pasos}")
    return FR("sin_datos") + "\n" + "\n".join(lineas) + "\n" + FR("sin_datos_cierre")


def filas_numeros(ev: dict, fr: dict) -> list[dict]:
    cu, ap = ev["cuentas"], ev["aprox"]
    A = ev["areas"]
    filas = []
    # lo que cobrarías
    if cu.get("ingreso") is not None:
        a1 = "cerca de " if "cantidad" in ap else ""
        a2 = "cerca de " if "precio_unidad_bs" in ap else ""
        filas.append({"etiqueta": "Lo que cobrarías", "valor": _cerca(ap, "ingreso") + fmt_bs(cu["ingreso"]),
                      "nota": f"{a1}{unidades(cu['cantidad'])} a {a2}{fmt_bs_exacto(cu['precio'])} cada una", "requerido": False})
    else:
        filas.append({"etiqueta": "Lo que cobrarías", "valor": None, "nota": FR("no_calcula"), "requerido": False})
    if "costo_total" in cu:
        partes = [f"{fmt_bs_exacto(cu['costo'])} por unidad" + (" (aproximado, lo que dijiste)" if "costo_unidad_bs" in ap else "")]
        if cu["sube"]:
            partes.append(f"más {'cerca de ' if 'dolar_sube' in ap else ''}{fmt_dec(cu['sube'])} % por el dólar")
        if cu["extras"]:
            partes.append(f"más {'cerca de ' if 'extras_bs' in ap else ''}{fmt_bs(cu['extras'])} de lo que el precio no incluye")
        filas.append({"etiqueta": "Lo que te costaría", "valor": _cerca(ap, "costo_total") + fmt_bs(cu["costo_total"]),
                      "nota": ", ".join(partes), "requerido": False})
        g = cu["ganancia"]
        qg, qm = _cerca(ap, "ganancia"), _cerca(ap, "margen_pct")
        filas.append({"etiqueta": "Lo que te quedaría", "valor": _bs_ganancia(g, qg),
                      "nota": (f"De cada venta te queda {qm}{fmt_pct(cu['margen_pct'], R_LIMITE)}" if g >= 0
                               else f"Pierdes {qm}{fmt_pct(-cu['margen_pct'], 0.0)} de lo que cobras"), "requerido": False})
        if "sube_max" in cu:
            filas.append({"etiqueta": "Hasta cuánto puede subir tu costo", "valor": _cerca(ap, "sube_max") + fmt_sube_max(cu["sube_max"]),
                          "nota": "Si tu costo sube más que eso por el dólar, dejas de ganar con el pedido", "requerido": False})
    else:
        for et in ("Lo que te costaría", "Lo que te quedaría"):
            filas.append({"etiqueta": et, "valor": None, "nota": FR("no_calcula"), "requerido": False})
    for clave, a in A.items():
        nota = fr["notas"][clave]
        if clave == ev["urgente"]:
            nota = LO_PRIMERO + nota
        filas.append({"etiqueta": a["nombre"], "valor": NOMBRE_COLOR[a["color"]] if a["color"] else None,
                      "nota": nota, "requerido": False})
    return filas


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA al JSON del molde. Las cuentas, los colores y TODO el texto son del script."""
    if not isinstance(e, dict):
        raise SystemExit("El JSON del pedido es un objeto.")
    R, P = leer_reglas(), leer_plantillas()
    fallas = revisar_textos(e, None, R)
    if fallas:
        raise SystemExit("No armo el PDF: el JSON no pasa la compuerta (references/entrega.md).\n- " + "\n- ".join(fallas))
    hoy = hoy or dt.date.today()
    ev = evaluar(e, R)
    general = ev["general"]
    con_veredicto = general != "no_se_puede_evaluar"
    fr = frases_del_script(e, ev, R, P)
    if con_veredicto:
        v = {"semaforo": general, "titulo": P["titulos"][general], "texto": fr["veredicto"]}
    else:
        v = {"semaforo": general, "titulo": SIN_VEREDICTO[0], "texto": SIN_VEREDICTO[1]}
    partes = []
    if ev["urgente"]:
        sig = siguiente_diagnostico() if e.get("ya_es_cliente") is not True else None
        if sig:
            partes.append(sig)
    if fr["linea_cliente"]:
        partes.append(fr["linea_cliente"])
    if partes:
        v["detalle"] = "\n\n".join(partes)
    secciones = dict(SECCIONES)
    if not con_veredicto:
        secciones["primer_paso"] = "4. Tus primeros pasos"
    return {
        "skill": SKILL, "titulo_skill": TITULO, "canal": e.get("canal") or "claude",
        "pagado": e.get("ya_es_cliente") is True,
        "negocio": nombre_del_dueno(e),
        "fecha": f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}",
        "decision": {"pregunta": TITULO, "resumen": resumen_del_script(e, ev)},
        "secciones": secciones, "ocultar_pregunta": True, "falta_neutro": True, "leyenda": LEYENDA,
        "valor_semaforo": True,
        "numeros": filas_numeros(ev, fr),
        "veredicto": v,
        "primer_paso": fr["primer_paso"] if con_veredicto else primer_paso_sin_veredicto(ev),
        "cierre": fr["cierre"] if con_veredicto else None,
        "oferta": leer_ofertas().get(clave_oferta(ev), {}),
        "juntar_final": True, "titulos_con_texto": True,
    }


def texto(datos: dict, molde) -> str:
    d = molde.normalizar(datos)
    sem = d["veredicto"]["semaforo"]
    out = [TITULO.upper(), f"Diagnóstico gratis de {molde.MARCA}" if not datos.get("pagado") else molde.MARCA, "",
           SECCIONES["decision"], d["decision"]["resumen"], "", SECCIONES["numeros"]]
    for n in d["numeros"]:
        out.append(f"- {n['etiqueta']}: {n['valor']}" + (f" ({n['nota']})" if n["nota"] else ""))
    out += ["", "3. El veredicto", f"{molde.SEMAFOROS[sem][0].upper()}: {d['veredicto']['titulo']}",
            d["veredicto"]["texto"], f"({LEYENDA})"]
    if d["veredicto"].get("detalle"):
        out += ["", d["veredicto"]["detalle"]]
    out += ["", (datos.get("secciones") or {}).get("primer_paso", SECCIONES["primer_paso"]), d["primer_paso"]]
    if d["con_veredicto"] and d["cierre"]:
        out.append(d["cierre"])
    if d["con_veredicto"] and not datos.get("pagado"):
        of = d["oferta"]
        out += ["", "5. Para llevarlo más lejos", of.get("titulo", ""), of.get("texto", ""),
                "Agenda tu demo gratuita: " + molde.url_agenda(datos["canal"], datos["skill"]).replace("utm_medium=skill-pdf", "utm_medium=skill-texto")]
    out += ["", molde.PIE_POR_DEFECTO["texto"]]
    return "\n".join(out) + "\n"


def calcular_resumen(ev: dict) -> dict:
    cu = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in ev["cuentas"].items()}
    cerca = sorted(k for k in cu if k in DEPENDE_DE and cu[k] is not None and _cerca(ev["aprox"], k))
    return {**({"cuentas_aproximadas": cerca} if cerca else {}),
        "veredicto": ev["general"],
        "cosa_mas_urgente": ev["areas"][ev["urgente"]]["nombre"] if ev["urgente"] else None,
        "oferta": clave_oferta(ev),
        "cuentas": cu,
        "cosas": {a["nombre"]: {"color": a["color"] or "no se puede evaluar", "dijiste": a["motivos"],
                                "falta": [f["msg"] for f in a["faltan"]]} for a in ev["areas"].values()},
        "avisos": ev["conflictos"]}


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    ruta = Path(argv[0])
    try:
        entrada = json.loads(ruta.read_text(encoding="utf-8"))
    except (ValueError, RecursionError) as ex:
        raise SystemExit(f"No pude leer el JSON ({str(ex)[:80]}): revisa que sea JSON válido y que ninguna cifra tenga miles de dígitos; "
                         "cada monto va como {\"numero\": 18000, \"texto\": \"18.000\"}, con el texto tal como lo dijo el dueño.")
    if "--calcular" in argv:
        fallas = revisar_textos(entrada) if isinstance(entrada, dict) else ["El JSON del pedido es un objeto."]
        if fallas:
            raise SystemExit("\n".join(fallas))
        ev = evaluar(entrada, leer_reglas())
        print(json.dumps(calcular_resumen(ev), ensure_ascii=False, indent=2))
        print("Perfil que saldrá en el PDF:", json.dumps({**perfil_del_dueno(entrada), "negocio": nombre_del_dueno(entrada)},
                                                         ensure_ascii=False))
        for a in avisos_de_texto(entrada):
            print("AVISO:", a)
        return
    molde = cargar_molde()
    datos = armar_datos(entrada)
    for a in avisos_de_texto(entrada):
        print("AVISO:", a, file=sys.stderr if "--solo-texto" in argv else sys.stdout)
    for c in evaluar(entrada, leer_reglas())["conflictos"]:
        print("AVISO:", c, file=sys.stderr if "--solo-texto" in argv else sys.stdout)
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
