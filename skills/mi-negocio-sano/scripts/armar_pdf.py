# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Arma el PDF de «¿Qué atiendo primero en mi negocio?» con el molde de tuGerente.

TODO el texto del PDF lo escribe este script, desde las plantillas de references/reglas.md. La IA solo llena campos
estructurados del JSON (references/entrega.md): las respuestas, los montos, las cifras que dijo el dueño (`dijo`), el
perfil (rubro, ciudad, quién te ayuda) y el nombre del negocio, y todos se validan (nombre y rubro solo salen con nombre_confirmado: true). El script hace también TODAS las
cuentas y elige los colores. Pone además lo fijo: la oferta (references/ofertas.md, tal cual), la invitación a agendar con
UTM y el pie. Este chequeo no lee archivos: son las 7 preguntas.

Uso:
    uv run scripts/armar_pdf.py chequeo.json chequeo.pdf            # PDF
    uv run scripts/armar_pdf.py chequeo.json chequeo.pdf --texto    # PDF y además chequeo.txt
    uv run scripts/armar_pdf.py chequeo.json --solo-texto           # solo el texto, por pantalla
    uv run scripts/armar_pdf.py chequeo.json --calcular             # solo los colores y el área más urgente
"""
from __future__ import annotations

import datetime as dt
from fractions import Fraction
import importlib.util
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

SKILL = "mi-negocio-sano"
TITULO = "¿Qué atiendo primero en mi negocio?"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent


def cargar_cifras():
    """El lector único de cifras: junto al molde en el paquete instalado, o en comun/ del repo."""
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
VOLVER = "vuelve a hacer el chequeo"
PESO = {"verde": 0, "amarillo": 1, "rojo": 2}
NOMBRE_COLOR = {"verde": "Verde", "amarillo": "Amarillo", "rojo": "Rojo"}
CANALES = ("claude", "chatgpt", "whatsapp")
SIN_ARCHIVOS = ("Este chequeo no lee archivos: son las 7 preguntas. Si el dueño dio un archivo de ventas, no lo uses y "
                "haz la pregunta 1 (¿cómo vienen tus ventas de este mes frente al mismo mes del año pasado?). "
                "Quita archivo_ventas, columnas_ventas y archivo_confirmado del JSON.")
LEGADO = {"veredicto": "el veredicto", "primer_paso": "el primer paso", "cierre": "el cierre", "decision": "el resumen",
          "nombres_dueno": "los nombres propios", "cifras_dueno": "las cifras en texto"}
MENSAJE_LEGADO = ("«{k}» ya no va en el JSON: el script escribe todo el texto del PDF ({que}). Usa solo los campos de references/entrega.md "
                  "(respuestas, montos, dijo, perfil, negocio, nombre_confirmado, ya_es_cliente, aproximadas, canal).")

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
COMPARA = (r"m[áa]s|menos|barat[oa]s?|mejor(?:es)?|peor(?:es)?|car[oa]s?|much[oa]s?|poc[oa]s?|bs|bolivianos?|d[óo]lares?|"
           r"descuentos?|ofertas?|ganancias?|p[ée]rdidas?|deudas?|ventas?|tugerente|gratis|todo|nada|casi")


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


_PL = leer_plantillas()  # los textos fijos del PDF (títulos, leyenda, «faltan datos», «revisar») son de references/reglas.md
TITULOS = _PL["titulos"]
SECCIONES = {"decision": _PL["secciones"]["decision"], "numeros": _PL["secciones"]["numeros"]}
SIN_VEREDICTO = (_PL["sin_veredicto"]["titulo"], _PL["sin_veredicto"]["texto"])
CIERRE_SIN_VEREDICTO = _PL["sin_veredicto"]["cierre"]
LEYENDA = _PL["leyenda"]


def siguiente_diagnostico(area: str, S: dict | None = None) -> str | None:
    """El primer diagnóstico ACTIVO de la lista del área (references/siguientes.md); None si no hay."""
    S = S or leer_siguientes()
    cfg = S["por_area"].get(area) or {}
    for clave in cfg.get("orden", []):
        if S["skills"].get(clave, {}).get("activo"):
            return cfg["texto"][clave]
    return None


def _coma(t: str) -> str:
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt(x: float, unidad: str) -> str:
    """Formato de Bolivia: punto de miles, coma decimal."""
    if unidad in ("%", "días"):
        r = round(x, 1)
        return _coma(f"{r:,.0f}" if r == int(r) else f"{r:,.1f}") + (" %" if unidad == "%" else " días")
    if abs(x - round(x)) < 1e-9:  # lo que dijo el dueño: sin centavos si no los dijo, con centavos si los dijo (nunca se redondea a Bs enteros)
        return "Bs " + _coma(f"{round(x):,.0f}")
    return "Bs " + _coma(f"{x:,.2f}")


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


# --- Montos en palabras y «mil» («18 mil», «dieciocho mil», «2 millones») ------------------------------------------
_PAL = {"cero": 0, "un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7, "ocho": 8,
        "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14, "quince": 15, "dieciseis": 16,
        "diecisiete": 17, "dieciocho": 18, "diecinueve": 19, "veinte": 20, "veintiun": 21, "veintiuno": 21,
        "veintidos": 22, "veintitres": 23, "veinticuatro": 24, "veinticinco": 25, "veintiseis": 26, "veintisiete": 27,
        "veintiocho": 28, "veintinueve": 29}
_DECENAS = {"treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90}
_CIENTOS = {"cien": 100, "ciento": 100, "doscientos": 200, "trescientos": 300, "cuatrocientos": 400, "quinientos": 500,
            "seiscientos": 600, "setecientos": 700, "ochocientos": 800, "novecientos": 900}


# --- Cifras: las lee el lector único (comun/cifras.py); aquí solo se decide qué hacer con cada lectura ---------------
def _estado_monto(v) -> tuple[str, float | None]:
    """Un monto suelto (texto o número) con el lector único: ('ok', x), ('ambiguo', None) o ('ilegible', None)."""
    L = C.leer_monto(v, "bs")
    return ("ok", float(L.valor)) if L.se_lee else (("ambiguo" if L.estado == "ambiguo" else "ilegible"), None)


def _monto(v) -> float | None:
    """Un monto en Bs legible sin duda; None si no."""
    est, x = _estado_monto(v)
    return x if est == "ok" else None


def _lectura_monto(k: str, v):
    """Un monto del JSON es {"numero": 18000, "texto": "18.000"}: la cifra sin separadores y el monto tal como lo dijo
    el dueño. El lector lee `texto` (convención boliviana, «18 mil», «dieciocho mil») y `cotejar` lo compara con `numero`:
    si falta el texto o no coinciden, se detiene (un «18.000» que el JSON convirtió en 18 se atrapa siempre)."""
    if (not isinstance(v, dict) or set(v) not in ({"numero", "texto"}, {"numero", "texto", "aproximado"})
            or not isinstance(v["texto"], str) or not v["texto"].strip()
            or ("aproximado" in v and not isinstance(v["aproximado"], bool))):
        raise SystemExit(f"«montos.{k}» va como {{numero, texto}} (y «aproximado»: true si dijo «unos», «más o menos»): la cifra sin "
                         "separadores y el monto tal como lo dijo el dueño, palabra por palabra (references/entrega.md). "
                         "Vuelve a preguntarle ese monto.")
    L = C.cotejar(v["numero"], v["texto"], C.leer_monto, moneda="bs")
    if L.estado in ("no_coincide", "sin_texto"):
        raise SystemExit(f"«montos.{k}»: la cifra {str(v['numero'])[:20]} no coincide con lo que dijo el dueño («{v['texto'][:40]}» "
                         f"se lee {C.fmt_numero(C.leer_monto(v['texto'], 'bs').valor) if C.leer_monto(v['texto'], 'bs').valor is not None else 'otra cosa'}). "
                         "Vuelve a preguntarle ese monto y escribe cifra y texto otra vez.")
    return L


def _leer_monto(k: str, v) -> tuple[str, float | None, str]:
    """(estado, valor, texto dicho): «ok» con la cifra, «ambiguo» (se repregunta) o «ilegible» (no es un monto en Bs:
    otra moneda, negativo, «no sé», «5k»…). Nunca hay valor fuera de «ok»."""
    L = _lectura_monto(k, v)
    if L.se_lee and _NADA.search(_sin_tildes(v["texto"])):  # «nada» como monto: antes quedaba en revisar, no en Bs 0
        return "ilegible", None, v["texto"]
    if L.se_lee:
        return "ok", float(L.valor), v["texto"]
    return ("ambiguo" if L.estado == "ambiguo" else "ilegible"), None, v["texto"]


def _monto_aprox(v) -> bool:
    """El dueño dijo el monto como aproximado: la IA lo marcó (`aproximado`) o su texto trae «unos», «más o menos», «como»."""
    if not isinstance(v, dict):
        return False
    t = v.get("texto") if isinstance(v.get("texto"), str) else ""
    return v.get("aproximado") is True or C.leer_monto(t, "bs").aproximado


def _por_cortes(x: float, cortes: list, resto: str) -> str:
    for op, lim, codigo in cortes:
        if (op == "<" and x < lim) or (op == "<=" and x <= lim) or (op == ">=" and x >= lim):
            return codigo
    return resto


def _valor_txt(x: float, cortes: list, unidad: str, resto: str) -> str:
    """Un decimal; con los que hagan falta si, redondeado, la cifra impresa caería en otra opción que la del color
    (9,996 % es verde: se imprime «9,996 %», no «10 %»; −10,04 % es rojo, no «−10 %»). Lo impreso nunca contradice el color."""
    cod = _por_cortes(x, cortes, resto)
    for d in range(1, 10):
        r = round(x, d)
        if _por_cortes(r, cortes, resto) == cod:
            break
    if d == 1:
        return fmt(x, unidad)
    return _coma(f"{r:,.{d}f}") + (" %" if unidad == "%" else " días")


def _valor_txt_exacto(x: Fraction, cortes: list, unidad: str, resto: str, minimo: int = 1) -> str:
    """Como _valor_txt, pero con la cifra exacta (fracción): se compara sin redondeos de punto flotante y se imprimen los
    decimales que hagan falta para que lo impreso caiga en el mismo color."""
    cod = _por_cortes(x, cortes, resto)
    for d in range(minimo, 10):
        r = round(x, d)
        if _por_cortes(r, cortes, resto) == cod:
            break
    if d <= 1:
        return fmt(float(r), unidad)
    return _coma(f"{float(r):,.{d}f}") + (" %" if unidad == "%" else " días")


def _fraccion(x: float) -> Fraction:
    """Un monto leído del texto (a lo más 2 decimales) como fracción exacta: 12,5 es 25/2, no 12,5000000001."""
    return Fraction(x).limit_denominator(100000)


def _claves_derivar(der: dict) -> list[str]:
    if der["tipo"] == "margen_productos":
        return [f"{a}_{i}_bs" for i in range(1, der["productos"] + 1) for a in ("precio", "costo")]
    return list(dict.fromkeys([der["num"], der["den"]]))


def _leer_productos(der: dict, montos: dict):
    """Los productos del dueño (precio y costo) leídos con el lector único: (falta, ilegible, cero, ambiguo, invertido,
    [(n, precio, costo)] de los que sí se pueden calcular). Un precio en 0 es «cero»: se leyó, pero no se puede dividir."""
    falta, ilegible, cero, ambiguo, invertido, vals = [], [], [], {}, [], []
    for i in range(1, der["productos"] + 1):
        kp, kc = f"precio_{i}_bs", f"costo_{i}_bs"
        hp, hc = montos.get(kp) not in (None, ""), montos.get(kc) not in (None, "")
        if not hp and not hc:
            continue
        if hp != hc:  # solo uno de los dos: falta el otro
            falta.append(kc if hp else kp)
            continue
        ep, xp, tp = _leer_monto(kp, montos[kp])
        ec, xc, tc = _leer_monto(kc, montos[kc])
        for k, est, t in ((kp, ep, tp), (kc, ec, tc)):
            if est == "ambiguo":
                ambiguo[k] = t
            elif est != "ok":
                ilegible.append(k)
        if ep == "ok" and ec == "ok":
            if xp == 0:
                cero.append(kp)
            elif xc > xp:
                invertido.append(i)
            else:
                vals.append((i, _fraccion(xp), _fraccion(xc)))
    return falta, ilegible, cero, ambiguo, invertido, vals


SIN_GANANCIA = "sin_ganancia"  # opción interna: solo hay productos que cuestan más de lo que se venden (no se pregunta ni la elige la IA)
CERCA = "cerca de "  # toda cifra que sale de un monto aproximado («unos 7.500») se imprime con esto delante (reglas.md, «Montos»)


def _ap(montos: dict, *claves: str) -> bool:
    """Alguno de esos montos lo dijo el dueño como aproximado."""
    return any(montos.get(k) not in (None, "") and _monto_aprox(montos[k]) for k in claves)


def _cerca(aprox: bool) -> str:
    return CERCA if aprox else ""


def _derivar_margen(q: str, der: dict, montos: dict):
    """Lo que te queda de cada venta, con el precio de venta y el costo de hasta 3 productos: (precio − costo) / precio por
    producto, en fracciones exactas, y el color sale del PROMEDIO SIMPLE de los productos informados.
    Un producto que no deja ganancia no se tapa con el «revisar» de otro: si algún producto calculable deja menos de 10 % o
    alguno cuesta más de lo que se vende, la cuenta sale con lo que sí se sabe y esos productos se nombran (devuelve un tercer
    valor con lo que quedó pendiente). Solo si no hay ningún producto sin ganancia, lo pendiente deja el área en «revisar»."""
    claves = _claves_derivar(der)
    if not any(montos.get(k) not in (None, "") for k in claves):
        return None
    falta, ilegible, cero, ambiguo, invertido, vals = _leer_productos(der, montos)
    pend = {"falta": falta, "ilegible": ilegible, "cero": cero, "ambiguo": ambiguo, "invertido": invertido}
    hay_pend = bool(falta or ilegible or cero or ambiguo or invertido)
    limite = der["cortes"][0][1]
    if hay_pend and not invertido and not any((p - c) / p * 100 < limite for _, p, c in vals):
        return pend
    if not vals:  # solo hay productos que cuestan más de lo que se vende: no hay promedio que calcular
        return SIN_GANANCIA, "", pend
    margenes = [(i, p, c, (p - c) / p * 100) for i, p, c in vals]
    prom = sum(m for _, _, _, m in margenes) / len(margenes)
    T = _PL["margen"]
    ap_i = {i: _ap(montos, f"precio_{i}_bs", f"costo_{i}_bs") for i, *_ in margenes}
    partes = [T["producto"].format(i=i, precio=_cerca(_ap(montos, f"precio_{i}_bs")) + fmt(float(p), "Bs"),
                                   costo=_cerca(_ap(montos, f"costo_{i}_bs")) + fmt(float(c), "Bs"),
                                   pct=_cerca(ap_i[i]) + _valor_txt_exacto(m, der["cortes"], "%", der["resto"]))
              for i, p, c, m in margenes]
    if len(margenes) > 1:
        partes.append(T["promedio"].format(pct=_cerca(any(ap_i.values())) + _valor_txt_exacto(prom, der["cortes"], "%", der["resto"])))
    cod = _por_cortes(prom, der["cortes"], der["resto"])
    return (cod, "; ".join(partes), pend) if hay_pend else (cod, "; ".join(partes))


def _productos_bajos(der: dict, montos: dict) -> tuple[int, list[str], list[int]]:
    """(cuántos productos se pudieron calcular, la frase de cada uno que deja menos de 10 %, el número de TODOS los que no dejan
    ganancia). El promedio puede tapar a un producto que no deja ganancia: con dos o más productos, quien quede bajo el primer
    límite se nombra (reglas.md, «Un producto bajo»). Un producto que cuesta más de lo que se vende cuenta como sin ganancia
    (va en los números, no en las frases: su aviso es el de «confírmame los dos montos»)."""
    *_, invertido, vals = _leer_productos(der, montos)
    limite = der["cortes"][0][1]
    ms = [(i, (p - c) / p * 100) for i, p, c in vals]
    bajos = [(i, m) for i, m in ms if m < limite]
    frases = [_PL["margen"]["bajo"].format(
        i=i, pct=_cerca(_ap(montos, f"precio_{i}_bs", f"costo_{i}_bs")) + _valor_txt_exacto(m, der["cortes"], "%", der["resto"])) for i, m in bajos]
    return len(ms), frases, sorted([i for i, _ in bajos] + list(invertido))


NOMBRE_MONTO = {"ventas_mes_bs": "lo que vendes en un mes", "ventas_mes_anio_bs": "lo que vendiste en el mismo mes del año pasado",
                "caja_bs": "lo que tienes en caja y en el banco", "gastos_mes_bs": "lo que gastas en un mes",
                "me_deben_bs": "cuánto te deben", "debo_bs": "cuánto debes en total",
                **{f"precio_{i}_bs": f"el precio de venta de tu producto {i}" for i in (1, 2, 3)},
                **{f"costo_{i}_bs": f"lo que te costó tu producto {i}" for i in (1, 2, 3)}}


def derivar(q: str, d: dict, montos: dict) -> tuple[str, str] | dict | None:
    """Si el dueño dio montos en Bs, el script hace la división y elige la opción: (código, cuenta para mostrar).
    Si dio un monto pero no se puede hacer la cuenta: {"falta": [claves], "ilegible": [claves], "ambiguo": {clave: pista}}
    y la pregunta queda en «revisar»; el código de la IA no pasa."""
    der = d.get("derivar")
    if not der:
        return None
    if der["tipo"] == "margen_productos":
        return _derivar_margen(q, der, montos)
    claves = [der["den"]] if q == "ventas_vs_anio" else [der["num"]] + ([der["den"]] if der["den"] != "ventas_mes_bs" else [])
    if not any(montos.get(k) not in (None, "") for k in claves):
        return None
    falta, ilegible, ambiguo, val = [], [], {}, {}
    for k in dict.fromkeys([der["num"], der["den"]]):
        if montos.get(k) in (None, ""):
            falta.append(k)
            continue
        est, x, texto_dicho = _leer_monto(k, montos[k])
        if est == "ok":
            val[k] = x
        elif est == "ambiguo":
            ambiguo[k] = texto_dicho
        else:
            ilegible.append(k)
    num, den = val.get(der["num"]), val.get(der["den"])
    if falta or ilegible or ambiguo:
        return {"falta": falta, "ilegible": ilegible, "ambiguo": ambiguo}
    if not den:
        return {"falta": [], "ilegible": [], "cero": [der["den"]], "ambiguo": {}}  # se leyó bien: es 0, y no se divide entre 0
    cortes = der["cortes"]
    # «unos 7.500»: el monto aproximado, y toda cifra que sale de él, llevan «cerca de» (un monto exacto no lo lleva)
    ap_n, ap_d = _ap(montos, der["num"]), _ap(montos, der["den"])
    cc = _cerca(ap_n or ap_d)
    f_num, f_den = _cerca(ap_n) + fmt(num, "Bs"), _cerca(ap_d) + fmt(den, "Bs")
    if der["tipo"] == "razon_pct":
        x = round(num / den * 100, 9)
        txt = _PL["cuentas"]["razon_pct"].format(num=f_num, den=f_den, valor=cc + _valor_txt(x, cortes, "%", der["resto"]))
    elif der["tipo"] == "dias":
        x = round(num / den * 30, 9)
        txt = _PL["cuentas"]["dias"].format(num=f_num, den=f_den, valor=cc + _valor_txt(x, cortes, "días", der["resto"]))
    else:  # cambio_pct
        x = round((num - den) / den * 100, 9)
        txt = _PL["cuentas"]["cambio_pct"].format(num=f_num, den=f_den, valor=cc + _valor_txt(x, cortes, "%", der["resto"]))
    return _por_cortes(x, cortes, der["resto"]), txt


# --- `dijo`: cada cifra del dueño va estructurada; el script la escribe y la usa para elegir la opción --------------
_ES_PORCENTAJE = re.compile(r"(?i)%|por\s*ciento|porciento")
_ES_DIAS = re.compile(r"(?i)\bd[ií]as?(?![a-záéíóúñ])")
_NO_APLICA = re.compile(r"no (?:me )?aplica(?: para mi (?:negocio|caso))?|es un servicio|no vendo productos|no compro productos")
_ES_MONTO = re.compile(r"(?i)\bbs\b|\$|bolivianos?|\bmil(?:es)?\b|mill[oó]n|millones|\bk\b|d[oó]lar")
TOPE_DIJO = {"%": 1000, "días": 3650}  # una cifra de `dijo` fuera de este rango no es un porcentaje ni unos días
# Ventas contra el año pasado: la cifra es lo que bajaron; si dijo que subieron, la dirección lo dice y el número va negativo


_NADA = re.compile(r"(?<![a-z])(?:nada|ningun[oa]?)(?![a-z])")
# Palabras que valen un porcentaje («todo», «la mitad», «un cuarto», «un tercio», «nada») o una cantidad de días: el lector las lee
# (100, 50, 25, 33,3…, 0), pero en `dijo` ninguna se lee como cifra exacta; se repregunta, como antes de migrar.
_FRACCION_DICHA = re.compile(r"(?<![a-z])(?:todo|toda|todos|todas|totalidad|mitad|tercios?|cuartos?|nada|ningun[oa]?)(?![a-z])")
_CONTADO = re.compile(r"(?<![a-z])contado(?![a-z])")
_NADA_MAS_QUE = re.compile(r"(?<![a-z])nada mas que(?![a-z])")  # «nada más que 5 %» es énfasis, no «nada»
# Lo que mide cada campo de `dijo` y qué base o dirección vale (el lector lee más de lo que cada campo admite):
#   campo                 mide                                              base dicha        dirección          palabras de cantidad
#   ventas_vs_anio    %   cuánto bajaron (o subieron) las ventas del año     ninguna           bajaron/subieron   se repregunta
#   margen            %   cuánto te queda de cada venta (o recargo)          costo o venta*    ninguna            se repregunta
#   me_deben_monto    %   lo que te deben, sobre un mes de ventas            ninguna           ninguna            se repregunta
#   debo              %   lo que debes, sobre un mes de ventas               ninguna           ninguna            se repregunta
#   caja              días  días que alcanza la caja                         (no aplica)       ninguna            se repregunta
#   me_deben_antiguedad días  días de la deuda más vieja                     (no aplica)       ninguna            se repregunta
#   * la base de `margen` debe ser la misma que el JSON (`dijo.base`); en los otros campos del % cualquier base («del costo»,
#     «del precio», «de lo que cobro», «sobre la venta») no es la de ese campo: se repregunta.
# Palabras de ganancia o de costo en un campo que no es el margen («15 % de ganancia», «le pongo 15 %»): otro dato, se repregunta.
_OTRO_DATO = re.compile(r"(?<![a-z])(?:costos?|cuestan?|cuesta|compras?|compro|precios?|cobro|cobras|cobrar|vendo|ventas?|ganancias?|"
                        r"margen|utilidad(?:es)?|recargo|mayorista|inversion|le (?:pongo|subo|cargo|aumento|gano))(?![a-z])")


def _leer_cifra_dicha(texto: str, unidad: str, q: str):
    """El `texto` de una cifra de `dijo` («8», «30 por ciento», «unos 8 días», «treinta», «12,5», «0,500») con el lector único:
    porcentaje o días según la pregunta. Devuelve la Lectura, donde `direccion` («baja», «sube») solo vale en ventas contra el
    año pasado: en otra pregunta «subieron 5 %» no se lee (revisar), como antes. Las palabras que valen una cantidad («todo»,
    «la mitad», «nada») y la base de otro dato («del costo», «de lo que cobro») no se leen como cifra del campo (ver la tabla)."""
    L = C.leer_porcentaje(texto) if unidad == "%" else C.leer_plazo(texto, "dias")
    if L.se_lee and L.direccion and q != "ventas_vs_anio":
        L = C.Lectura("ilegible", texto, como=["una dirección («bajaron», «subieron») solo se lee en las ventas contra el año pasado"])
    k = _sin_tildes(texto)
    # Lo que el lector nuevo lee y el chequeo no leía (quedaba en revisar): «todo», «la mitad», «un cuarto», «nada» como
    # porcentaje (en cualquier campo), «al contado»/«nada»/«4 de 6» como días de caja.
    if L.se_lee and (_FRACCION_DICHA.search(_NADA_MAS_QUE.sub(" ", k))
                     or (unidad == "días" and (L.de is not None or _CONTADO.search(k)))):
        L = C.Lectura("ilegible", texto, como=["esa forma de decirlo no es una cifra de este chequeo: se repregunta"])
    # La base dicha vale solo en el margen (y debe ser la del JSON, abajo). En los demás campos del % otra base no es la del campo.
    if L.se_lee and unidad == "%" and q != "margen" and (L.base or _OTRO_DATO.search(k)):
        L = C.Lectura("ilegible", texto, como=["esa base («del costo», «de lo que cobro») no es la de este campo: se repregunta"])
    return L


def leer_dijo(e: dict, R: dict) -> dict:
    """[{"pregunta": "caja", "numero": 8, "texto": "8", "unidad": "días", "aproximado": true}] → {pregunta: {...}}. Cada cifra
    lleva `texto` (lo que dijo el dueño): el script lo lee y lo compara con `numero`; si falta el texto o no coinciden, se
    detiene (SystemExit). Un texto ambiguo («0,500») o que no se lee (NaN, infinito, negativo) deja esa pregunta en revisar."""
    crudo = e.get("dijo")
    if crudo in (None, [], {}):
        return {}
    if not isinstance(crudo, list):
        raise SystemExit("«dijo» es una lista de {pregunta, numero, texto, unidad, aproximado}, no texto (references/entrega.md).")
    out = {}
    for item in crudo:
        if not isinstance(item, dict) or set(item) - {"pregunta", "numero", "texto", "unidad", "aproximado", "base"}:
            raise SystemExit("«dijo»: cada cifra es {pregunta, numero, texto, unidad, aproximado} (y «base» solo en lo que te queda "
                             "de cada venta) y nada más.")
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
        n, txt, ambiguo, aprox = item.get("numero"), item.get("texto"), None, item["aproximado"]
        base = item.get("base")
        if "base" in item and q != "margen":
            raise SystemExit("«dijo»: «base» solo va en la cifra de lo que te queda de cada venta (margen).")
        if q == "margen" and isinstance(txt, str) and _NO_APLICA.fullmatch(" ".join(_sin_tildes(txt).split())):
            if n is not None:
                raise SystemExit("«dijo»: «no aplica» va sin cifra (numero null).")
            out[q] = {"numero": None, "unidad": cfg["unidad"], "aprox": False, "ambiguo": None, "noaplica": True, "efectivo": None,
                      "base": None, "texto": txt}
            continue
        if txt in (None, "") and n is None:
            continue  # sin cifra: no hay nada que leer, y el código de la opción sigue valiendo
        else:
            if not isinstance(txt, str) or not txt.strip():
                raise SystemExit(f"«dijo»: falta el «texto» de «{q}», la cifra tal como la dijo el dueño; repregúntale "
                                 "(references/entrega.md).")
            if _ES_MONTO.search(_sin_tildes(txt)) or bool(_ES_PORCENTAJE.search(txt)) and cfg["unidad"] != "%" \
                    or bool(_ES_DIAS.search(txt)) and cfg["unidad"] != "días":
                raise SystemExit(f"«dijo»: «{q}» se mide en {cfg['unidad']} y el dueño dijo «{txt[:40]}», otra unidad (un monto "
                                 "en bolivianos va en `montos`, no en `dijo`); repregúntale y escribe la cifra de esa pregunta "
                                 "(references/entrega.md).")
            L = _leer_cifra_dicha(txt, cfg["unidad"], q)
            aprox = aprox or L.aproximado
            est, x = L.estado, (float(L.valor) * (-1 if L.direccion == "sube" else 1) if L.se_lee else None)
            if est == "ok" and x is not None:
                if q == "margen" and L.base and base in ("costo", "venta") and L.base != base:
                    raise SystemExit(f"«dijo»: el dueño dijo «{txt[:40]}» (sobre el {L.base}) y la base del JSON es «{base}»; "
                                     "repregúntale sobre qué es ese porcentaje y escribe la base otra vez.")
                try:
                    coincide = (isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n)
                                and abs(n - x) <= 1e-9 * max(1.0, abs(x)))
                except OverflowError:  # entero gigante
                    coincide = False
                if not coincide:
                    raise SystemExit(f"«dijo»: la cifra {str(n)[:20]} de «{q}» no coincide con lo que dijo el dueño («{txt[:40]}» "
                                     f"se lee {x:g}); repregúntale y escribe cifra y texto otra vez.")
            else:  # ambiguo o ilegible: no se usa ninguna cifra
                n = None
                ambiguo = txt.strip()[:40] if est == "ambiguo" else None
        try:
            bien = (isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n)
                    and (-TOPE_DIJO[cfg["unidad"]] if q == "ventas_vs_anio" else 0) <= n <= TOPE_DIJO[cfg["unidad"]])
        except OverflowError:
            bien = False
        if q == "margen" and txt not in (None, ""):
            if base not in ("costo", "venta", "no_sabe"):
                raise SystemExit("«dijo»: un porcentaje de lo que te queda de cada venta lleva «base»: pregúntale al dueño «¿ese "
                                 "porcentaje es sobre lo que te costó el producto o sobre lo que cobras?» y pon base «costo», "
                                 "«venta» o «no_sabe» (references/reglas.md).")
        efectivo = float(n) if bien else None
        if bien and q == "margen" and base == "costo":  # recargo sobre el costo r: sobre la venta es r / (100 + r)
            r = _fraccion(n)
            efectivo = r * 100 / (100 + r)
        out[q] = {"numero": float(n) if bien else None, "unidad": cfg["unidad"], "aprox": aprox, "ambiguo": ambiguo,
                  "efectivo": efectivo if efectivo is not None else None, "base": base, "texto": txt if isinstance(txt, str) else ""}
    return out


def _num_txt(n: float) -> str:
    return _coma(f"{n:,.0f}" if float(n).is_integer() else f"{n:,.6f}".rstrip("0").rstrip("."))


_CORTES_MARGEN = [("<", 10, "menos_10"), ("<", 20, "de_10_a_20")]
_RESTO_MARGEN = "20_o_mas"


def frase_cifra(c: dict) -> str:
    pref = ("unos " if c["unidad"] == "días" else "cerca de ") if c["aprox"] else ""
    return pref + _num_txt(c["numero"]) + (" %" if c["unidad"] == "%" else " días")


# --- Evaluación --------------------------------------------------------------------------------------------------
def _falta_item(q: str, d: dict, R: dict, info: dict | None) -> dict:
    """Un dato que falta, que no se pudo leer o que es ambiguo, con la frase que lo dice."""
    dato = R["datos"][q]
    item = {"q": d["q"], "dato": dato, "como": d["como"], "tipo": "falta", "msg": f"Falta: {dato}"}
    if not info:
        return item
    F = _PL["frases"]
    if info.get("noaplica"):
        item.update(tipo="noaplica", como=F["noaplica_como"], msg=F["noaplica_msg"])
    elif info.get("base"):
        item.update(tipo="falta", como=F["base_como"], msg=F["base_msg"].format(r=info["base"]))
    elif info.get("invertido"):
        item.update(tipo="ambiguo", como=F["invertido_como"], msg=F["invertido_msg"].format(n=info["invertido"][0]))
    elif info.get("ambiguo"):
        k, crudo = next(iter(info["ambiguo"].items()))
        cifra = k == "cifra"  # una cifra de `dijo` (la pregunta misma); si no, un monto en Bs
        nombre = dato if cifra else NOMBRE_MONTO.get(k, dato)
        item.update(tipo="ambiguo", como=F["ambiguo_como"].format(dato=nombre),
                    msg=F["ambiguo_msg"].format(crudo=str(crudo)[:40], dato=f"«{nombre}»" if cifra else nombre))
    elif info.get("ilegible"):
        k = info["ilegible"][0]
        cifra = k == "cifra"
        nombre = dato if cifra else NOMBRE_MONTO.get(k, dato)
        item.update(tipo="ilegible", como=F["cifra_ilegible_como" if cifra else "ilegible_como"].format(dato=nombre),
                    msg=F["cifra_ilegible_msg" if cifra else "ilegible_msg"].format(dato=nombre))
    elif info.get("cero"):  # la cifra se leyó bien y es 0: no se divide entre 0, y no se dice que no se pudo leer
        nombre = NOMBRE_MONTO.get(info["cero"][0], dato)
        item.update(tipo="cero", como=F["cero_como"].format(nombre=nombre, dato=dato), msg=F["cero_msg"].format(nombre=nombre, dato=dato))
    else:
        faltan = " y ".join(NOMBRE_MONTO.get(k, k) for k in info.get("falta", [])) or dato
        item.update(como=F["falta_como"].format(dato=faltan), msg=f"Falta: {faltan}")
    return item


def evaluar(e: dict, reglas: dict | None = None) -> dict:
    """Colores por área, área más urgente y veredicto general, solo con lo que respondió el dueño."""
    R = reglas or leer_reglas()
    resp = dict(e.get("respuestas") or {})
    montos = e.get("montos") or {}
    if not isinstance(montos, dict) or not isinstance(resp, dict):
        raise SystemExit("«respuestas» y «montos» son objetos (references/entrega.md).")
    for k, m in montos.items():  # todo monto dicho lleva su texto y coincide con la cifra, se use o no en una cuenta
        if m not in (None, ""):
            _leer_monto(k, m)
    aprox = {k for k in (e.get("aproximadas") or []) if k in R["preguntas"]}  # (revisar_textos ya detiene una clave que no existe)
    dijo = leer_dijo(e, R)
    cuentas, conflictos, faltas = {}, [], {}
    promedio, bajos, pendientes = set(), {}, {}  # etiqueta de un promedio; productos que el promedio tapa; avisos de lo que falta confirmar
    for q, d in R["preguntas"].items():
        r = derivar(q, d, montos)
        if isinstance(r, dict):  # monto ilegible, ambiguo o sin el otro: no pasa el código de la IA
            resp[q] = None
            faltas[q] = r
            dijo.pop(q, None)
            continue
        if r:
            if isinstance(resp.get(q), str) and resp[q] != r[0]:
                conflictos.append(f"{q}: la IA puso «{resp[q]}» y la cuenta del script da «{r[0]}»")
            resp[q] = r[0]
            if r[1]:
                cuentas[q] = r[1]
            if q == "margen":
                n, frases, nums = _productos_bajos(d["derivar"], montos)
                if n > 1:
                    promedio.add(q)
                if nums and r[0] != "menos_10":  # con el promedio en rojo ya se atiende; si no, se nombra el producto
                    bajos[q] = (frases, nums)
                if len(r) > 2:  # lo pendiente de otro producto (falta un dato, costo mayor que el precio) se dice, sin tapar el color
                    avisos = [_falta_item(q, d, R, {**r[2], "invertido": [i]})["msg"] for i in r[2]["invertido"]]
                    resto = {k: v for k, v in r[2].items() if k != "invertido" and v}
                    avisos += [_falta_item(q, d, R, resto)["msg"]] if resto else []
                    pendientes[q] = avisos
            der = d["derivar"]  # un monto dicho como aproximado vuelve aproximada la cuenta
            if any(_monto_aprox(montos[k]) for k in _claves_derivar(der) if montos.get(k) not in (None, "")):
                aprox.add(q)
            elif q in aprox:  # la cuenta sale de montos exactos: no es «aproximada», y el PDF no lo dice ni pone «cerca de»
                aprox.discard(q)
                conflictos.append(f"{q}: la cifra sale de tus montos, no es aproximada; el PDF no dice «aproximado»")
            c = dijo.get(q)
            if c and c["numero"] is not None:  # la cifra dicha solo se muestra si coincide con la cuenta del script
                cfg = R["cifras"][q]
                if _por_cortes(c["efectivo"], cfg["cortes"], cfg["resto"]) != r[0]:
                    conflictos.append(f"{q}: la cifra que dijo el dueño no cae en la opción que da la cuenta con sus montos")
                    dijo.pop(q)
            continue
        c = dijo.get(q)
        if c is None:
            continue
        if c.get("noaplica"):  # «no aplica» (un servicio sin producto que comprar): revisar, sin culpar
            resp[q] = None
            faltas[q] = {"noaplica": True}
            dijo.pop(q)
            continue
        if c["numero"] is None:  # NaN, infinito o negativo: no se pudo leer
            resp[q] = None
            faltas[q] = {"ambiguo": {"cifra": c["ambiguo"]}} if c.get("ambiguo") else {"ilegible": ["cifra"]}
            dijo.pop(q)
            continue
        cfg = R["cifras"][q]
        if c.get("base") == "no_sabe":  # no sabe si el porcentaje es sobre el costo o sobre la venta: no se adivina
            resp[q] = None
            faltas[q] = {"base": frase_cifra(c)}
            dijo.pop(q)
            continue
        cod = _por_cortes(c["efectivo"], cfg["cortes"], cfg["resto"])
        if isinstance(resp.get(q), str) and resp[q] != cod:
            conflictos.append(f"{q}: la IA puso «{resp[q]}» y la cifra que dijo el dueño da «{cod}»")
        resp[q] = cod  # manda el número: el script elige la opción
    areas = {}
    for clave, nombre in R["areas"].items():
        qs = {q: d for q, d in R["preguntas"].items() if d["area"] == clave}
        colores, motivos, faltan, detalle = [], [], [], []
        for q, d in qs.items():
            cond = d.get("solo_si_no")
            if cond and resp.get(cond[0]) == cond[1]:
                continue  # si no te deben nada, la antigüedad no hace falta
            opciones = {**d["opciones"], SIN_GANANCIA: [_PL["margen"]["etiqueta_sin_ganancia"], "amarillo"]} if q == "margen" else d["opciones"]
            op = opciones.get(resp.get(q)) if isinstance(resp.get(q), str) else None
            if op is None:
                faltan.append(_falta_item(q, d, R, faltas.get(q)))
            else:
                etiqueta, color = op
                if q in promedio:  # con dos o más productos, la etiqueta habla del promedio
                    etiqueta = _PL["margen"]["en_promedio"].format(etiqueta=_minus(etiqueta))
                if q in bajos and color == "verde":  # un producto que no deja ganancia no sale en verde por el promedio
                    color = "amarillo"
                colores.append(color)
                txt = etiqueta + (f" ({cuentas[q]})" if q in cuentas else "")
                if q in aprox:
                    txt += " (aproximado, lo que dijiste)"
                txt += "".join(". " + b for b in bajos[q][0]) if q in bajos else ""
                txt += "".join(". " + b for b in pendientes.get(q, []))
                motivos.append(txt)
                detalle.append({"q": q, "codigo": resp[q], "etiqueta": etiqueta, "color": color, "cuenta": cuentas.get(q),
                                "aprox": q in aprox, "dijo": dijo.get(q),
                                "bajos": bajos[q][0] if q in bajos else [], "bajos_n": bajos[q][1] if q in bajos else [],
                                "pendiente": pendientes.get(q, [])})
        firme = any(x["bajos_n"] or x["codigo"] == SIN_GANANCIA for x in detalle)  # un producto sin ganancia no se tapa con un «revisar»
        if "rojo" in colores:
            color = "rojo"
        elif (faltan and not firme) or not colores:
            color = None
        else:
            color = max(colores, key=PESO.get)
        areas[clave] = {"nombre": nombre, "color": color, "motivos": motivos, "faltan": faltan, "detalle": detalle}
    con_color = [c for c in R["orden_urgencia"] if areas[c]["color"]]
    hay = len(con_color) >= R["minimo_areas"] or any(areas[c]["color"] == "rojo" for c in con_color)
    general, urgente = "no_se_puede_evaluar", None
    if hay:
        peor = max((areas[c]["color"] for c in con_color), key=PESO.get)
        general = peor
        if peor != "verde":
            urgente = next(c for c in R["orden_urgencia"] if areas[c]["color"] == peor)
    return {"areas": areas, "general": general, "urgente": urgente, "conflictos": conflictos,
            "resueltas": resp, "cuentas": cuentas, "faltan_areas": [c for c in R["areas"] if not areas[c]["color"]]}


# --- Los campos libres de la IA, validados -----------------------------------------------------------------------
LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"


def _limpio(t) -> str | None:
    """Texto corto de una sola línea, o None si no es texto."""
    if not isinstance(t, str):
        return None
    return " ".join(t.split()) or None


ALFABETO = rf"{LETRAS}0-9"


def _forma(t, validos: str, max_pal: int, max_len: int, que: str) -> str | None:
    """Solo la forma de un texto que el dueño escribió y confirmó: una sola línea, sin caracteres de control ni de otro
    alfabeto, de 1 a max_pal palabras. No juzga lo que dice (eso lo confirma el dueño). Vacío o null: None. Si la forma
    no pasa, el script se detiene: no se descarta callado."""
    if t is None or t == "":
        return None
    if not isinstance(t, str):
        raise SystemExit(f"{que} es texto de una sola línea (references/entrega.md).")
    if any(unicodedata.category(c).startswith("C") for c in t) or t != t.strip():
        raise SystemExit(f"{que} trae saltos de línea, espacios sobrantes o caracteres de control: una sola línea, limpia.")
    if not t or len(t) > max_len or not re.fullmatch(rf"[{validos}]+(?: [{validos}]+){{0,{max_pal - 1}}}", t):
        raise SystemExit(f"{que} no pasa la forma: 1 a {max_pal} palabras, hasta {max_len} caracteres, solo letras del "
                         f"alfabeto latino" + (", números y . ' - &" if "0-9" in validos else "")
                         + " (references/entrega.md).")
    return t


_NUMERO_PALABRA = (set(_PAL) - {"un", "uno", "una"}) | set(_DECENAS) | set(_CIENTOS) | {
    c[:-2] + "as" for c in _CIENTOS if c.endswith("os")} | {
    "mil", "miles", "millon", "millones", "millar", "millares", "cero", "medio", "media", "mitad", "doble", "triple",
    "cuadruple", "veintiuna", "veintiun", "docena", "docenas", "decena", "decenas", "centena", "centenas", "centenar",
    "centenares", "cientos", "cuarto", "cuartos", "tercio", "tercios", "quinto", "quintos", "par", "pares", "ambos", "ambas"}


def rubro_valido(t) -> str | None:
    """Rubro libre: 1 a 4 palabras, solo letras. Solo sale si el dueño lo confirmó (nombre_confirmado)."""
    t = _forma(t, LETRAS, 4, 40, "perfil.rubro")
    if t and any(w in _NUMERO_PALABRA or w.endswith(("tantos", "tantas")) for w in _sin_tildes(t).split()):  # «tres ferreterías», «venta de mil cosas»
        raise SystemExit("perfil.rubro no puede traer cifras ni números en palabras: una cifra solo sale de `montos` o `dijo`, "
                         "leída por el script (references/entrega.md). Pon el rubro sin la cifra.")
    return t.lower() if t else None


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


def confirmado(e: dict) -> bool:
    """El dueño oyó de vuelta su nombre y su rubro y dijo «sí»: el skill lo anota. Sin esto, ninguno de los dos sale."""
    c = e.get("nombre_confirmado", False)
    if not isinstance(c, bool):
        raise SystemExit("nombre_confirmado es true o false (un booleano), no texto ni número (references/entrega.md).")
    return c


def nombre_valido(t, e: dict | None = None) -> str | None:
    """Nombre del negocio, tal como lo escribió el dueño, solo si lo confirmó: 1 a 6 palabras, hasta 60 caracteres,
    letras latinas, números y . ' - &, una sola línea. No filtra palabras: lo confirmó él."""
    t = _forma(t, ALFABETO + ".'’&-", 6, 60, "negocio")
    if t is None or (e is not None and not confirmado(e)):
        return None
    return t


def perfil_del_dueno(e: dict) -> dict:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    rubro = rubro_valido(p.get("rubro"))  # la forma se revisa siempre; sale solo si el dueño lo confirmó
    return {"rubro": rubro if confirmado(e) else None, "ciudad": ciudad_valida(p.get("ciudad")), "quien": quien_valido(p.get("quien"))}


def avisos_perfil(e: dict) -> list[str]:
    """Ciudad o «quién te ayuda» que el dueño dijo pero no están en la lista del script: se quitan del PDF; se avisa al armar."""
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    av = []
    if _limpio(p.get("ciudad")) and not ciudad_valida(p.get("ciudad")):
        av.append(f"AVISO: la ciudad «{str(p.get('ciudad'))[:30]}» no está en la lista del chequeo y no sale en el PDF.")
    if _limpio(p.get("quien")) and not quien_valido(p.get("quien")):
        av.append(f"AVISO: «{str(p.get('quien'))[:30]}» no está en la lista de «quién te ayuda» y no sale en el PDF.")
    return av


def resumen_del_script(e: dict) -> str:
    p = perfil_del_dueno(e)
    if p["rubro"] or p["ciudad"]:
        frase = f"Gracias por contarme de tu {p['rubro'] or 'negocio'}" + (f" en {p['ciudad']}" if p["ciudad"] else "") + "."
    else:
        frase = "Gracias por contarme cómo va tu negocio."
    if p["quien"]:
        frase += f" Me contaste que {p['quien']} te ayuda en el negocio."
    return frase


def revisar_textos(e: dict, ev: dict | None = None, R: dict | None = None) -> list[str]:
    """Lo que la IA llena y no pasa la validación: campos de texto que ya no van en el JSON y tipos equivocados.
    La ciudad y quién que no pasan se omiten del PDF; el nombre y el rubro con mala forma detienen el script."""
    fallas = []
    try:
        confirmado(e)
        nombre_valido(e.get("negocio"))
        rubro_valido((e.get("perfil") or {}).get("rubro") if isinstance(e.get("perfil"), dict) else None)
    except SystemExit as x:
        fallas.append(str(x))
    permitidas = {"canal", "ya_es_cliente", "negocio", "nombre_confirmado", "perfil", "respuestas", "montos", "dijo",
                  "aproximadas", "archivo_ventas", "columnas_ventas", "archivo_confirmado", *LEGADO}
    for k in e:  # un campo que no está en el esquema detiene el script: no se descarta en silencio
        if k not in permitidas:
            fallas.append(f"«{k}» no es un campo del JSON: solo (respuestas, montos, dijo, perfil, negocio, nombre_confirmado, "
                          "ya_es_cliente, aproximadas, canal) (references/entrega.md).")
    if isinstance(e.get("perfil"), dict):
        for k in e["perfil"]:
            if k not in ("rubro", "ciudad", "quien"):
                fallas.append(f"«perfil.{k}» no es un campo del perfil: solo rubro, ciudad y quien (references/entrega.md).")
    R = R or leer_reglas()
    for campo in ("respuestas", "montos"):
        if e.get(campo) not in (None,) and not isinstance(e.get(campo), dict):
            fallas.append(f"«{campo}» es un objeto (references/entrega.md).")
    for k, v in (e.get("respuestas") or {}).items() if isinstance(e.get("respuestas"), dict) else []:
        if k not in R["preguntas"]:
            fallas.append(f"«respuestas.{k}» no es una pregunta del chequeo: solo {', '.join(R['preguntas'])} (references/entrega.md).")
        elif v not in (None, "") and (not isinstance(v, str) or v not in R["preguntas"][k]["opciones"]):
            fallas.append(f"«respuestas.{k}» trae un código que no existe: usa uno de {', '.join(R['preguntas'][k]['opciones'])} o null.")
    for k in (e.get("montos") or {}) if isinstance(e.get("montos"), dict) else []:
        if k not in NOMBRE_MONTO:
            fallas.append(f"«montos.{k}» no es un monto del chequeo: solo {', '.join(NOMBRE_MONTO)} (references/entrega.md).")
    if e.get("perfil") not in (None,) and not isinstance(e.get("perfil"), dict):
        fallas.append("«perfil» es un objeto {rubro, ciudad, quien}, no texto (references/entrega.md).")
    ap = e.get("aproximadas")
    if ap is not None and (not isinstance(ap, list) or any(not isinstance(k, str) or k not in R["preguntas"] for k in ap)):
        fallas.append(f"«aproximadas» es una lista de claves de preguntas ({', '.join(R['preguntas'])}) (references/entrega.md).")
    for k, que in LEGADO.items():
        if k in e:
            fallas.append(MENSAJE_LEGADO.format(k=k, que=que))
    if "ya_es_cliente" in e and not isinstance(e["ya_es_cliente"], bool):
        fallas.append("ya_es_cliente es true o false (un booleano), no texto ni número")
    if e.get("canal", "claude") not in CANALES:
        fallas.append("canal es «claude», «chatgpt» o «whatsapp»")
    if any(e.get(k) is not None and e.get(k) is not False for k in ("archivo_ventas", "columnas_ventas", "archivo_confirmado")):
        fallas.append(SIN_ARCHIVOS)
    return fallas


# --- Lo que escribe el script (plantillas de references/reglas.md) ----------------------------------------------
def _minus(t: str) -> str:
    return t[:1].lower() + t[1:]


def _lista(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def _peores(a: dict) -> list[dict]:
    """Las preguntas del área en su peor color (todas las que empatan, en el orden de reglas.md)."""
    if not a["detalle"]:
        return []
    m = max(PESO[x["color"]] for x in a["detalle"])
    return [x for x in a["detalle"] if PESO[x["color"]] == m]


def _dice(det: dict) -> str:
    if det["cuenta"]:
        return f". Con tus montos: {det['cuenta']}"
    c = det.get("dijo")
    if c and c["numero"] is not None:
        if det["q"] == "ventas_vs_anio" and c["numero"] <= 0:  # no bajaron: la cifra lo dice con sus palabras
            v = _PL["ventas_dijo"]
            if c["numero"] == 0:
                return ". " + v["igual"]
            return ". " + v["subieron"].format(n=("cerca de " if c["aprox"] else "") + _num_txt(-c["numero"]))
        if det["q"] == "margen" and c.get("base") == "costo":  # recargo sobre el costo: se dice la equivalencia
            return ". " + _PL["margen"]["recargo_aprox" if c["aprox"] else "recargo"].format(r=frase_cifra(c), m=_valor_txt_exacto(
                c["efectivo"], _CORTES_MARGEN, "%", _RESTO_MARGEN, minimo=0))
        v = _PL["ventas_dijo"]
        return ". " + (v["bajaron"] if det["q"] == "ventas_vs_anio" else v["dijiste"]).format(cifra=frase_cifra(c))
    return ""


def _etiquetas(a: dict, minus: bool = False) -> str:
    return "".join(
        (" y " if minus and i else ". " if i else "") + (_minus(d["etiqueta"]) if minus else d["etiqueta"])
        + ("" if minus else _dice(d) + (". Aproximado, lo que dijiste" if d["aprox"] else ""))
        + "".join(". " + b for b in d.get("bajos") or []) + "".join(". " + b for b in d.get("pendiente") or [])
        for i, d in enumerate(_peores(a)))


def clave_oferta(ev: dict, R: dict | None = None) -> str:
    """La oferta atada a lo que encontró el chequeo: para Operación, la pregunta peor (con empate, los faltantes)."""
    if not ev["urgente"]:
        return "general"
    if ev["urgente"] != "operacion":
        return ev["urgente"]
    R = R or leer_reglas()
    peso = {q: PESO[R["preguntas"][q]["opciones"][ev["resueltas"][q]][1]] for q in ("faltantes", "sin_mi")
            if isinstance(ev["resueltas"].get(q), str) and ev["resueltas"][q] in R["preguntas"][q]["opciones"]}
    return "operacion_sin_mi" if peso.get("sin_mi", -1) > peso.get("faltantes", -1) else "operacion_faltantes"


def _frase_revisar(areas: dict) -> str:
    sin = [a for a in areas.values() if a["color"] is None]
    if not sin:
        return ""
    no_aplica = [_minus(a["nombre"]) for a in sin if any(f["tipo"] == "noaplica" for f in a["faltan"])]
    por_falta = [_minus(a["nombre"]) for a in sin if all(f["tipo"] == "falta" for f in a["faltan"])]
    por_cifra = [_minus(a["nombre"]) for a in sin if any(f["tipo"] in ("ambiguo", "ilegible") for f in a["faltan"])]
    por_cero = [_minus(a["nombre"]) for a in sin if any(f["tipo"] == "cero" for f in a["faltan"])
                and not any(f["tipo"] in ("ambiguo", "ilegible") for f in a["faltan"])]
    partes = []
    if por_falta:
        partes.append(_PL["revisar"]["falta_una" if len(por_falta) == 1 else "falta_varias"].format(areas=_lista(por_falta)))
    if por_cifra:
        partes.append(_PL["revisar"]["cifra"].format(areas=_lista(por_cifra)))
    if por_cero:
        partes.append(_PL["revisar"]["cero"].format(areas=_lista(por_cero)))
    if no_aplica:
        partes.append(_PL["revisar"]["no_aplica"].format(areas=_lista(no_aplica)))
    return " ".join(partes)


def _mejora(d: dict, peor: str, P: dict) -> str:
    """Lo que falta para subir de color en una pregunta. Si el promedio ya es 20 % o más y un producto no deja ganancia,
    lo que falta es ese producto, no el promedio."""
    m = P["mejora"][d["q"]][peor]
    if d.get("bajos_n"):
        pro = P["margen"]["mejora_producto"]
        return pro if d["codigo"] == "20_o_mas" else f"{m} y {pro}"
    return m


def _cola(a: dict, urg: str, P: dict) -> str:
    """La frase que cierra «Para pasar a…». Operación junta dos preguntas distintas: la cola habla de la que está peor."""
    if urg != "operacion":
        return P["colas"][urg]
    qs = {d["q"] for d in _peores(a)}
    return P["colas"]["operacion_ambas" if len(qs) > 1 else f"operacion_{'faltantes' if 'faltantes' in qs else 'sin_mi'}"]


def _primer_paso(det: dict, P: dict, cliente: bool) -> str:
    """El paso de la pregunta peor; si un producto no deja ganancia, el paso es mirar ese producto."""
    if det.get("bajos_n"):
        n = _lista([str(i) for i in det["bajos_n"]])
        cuales = P["margen"]["cuales_uno" if len(det["bajos_n"]) == 1 else "cuales_varios"].format(n=n)
        return P["margen"]["paso_producto_cliente" if cliente else "paso_producto"].format(cuales=cuales)
    return P["paso_cliente"][det["q"]] if cliente else P["paso"][det["q"]]


def frases_del_script(e: dict, ev: dict, R: dict, P: dict) -> dict:
    """Resumen, veredicto, notas de área, primer paso y cierre, con sus cifras y juicios, desde las plantillas."""
    cliente = e.get("ya_es_cliente") is True
    areas, urg = ev["areas"], ev["urgente"]
    notas = {}
    for clave, a in areas.items():
        if a["detalle"]:
            nota = _etiquetas(a)
            if a["faltan"]:
                nota += ". " + " ".join(f["msg"] + "." for f in a["faltan"]).rstrip(".")
        else:
            nota = " ".join(f["msg"] + "." for f in a["faltan"]).rstrip(".")
        notas[clave] = nota
    veredicto = cierre = primer = None
    if ev["general"] != "no_se_puede_evaluar":
        revisar = _frase_revisar(areas)
        if urg:
            a = areas[urg]
            partes = [f"{a['nombre']}: {_etiquetas(a, minus=True)}."]
            otras = [_minus(x["nombre"]) for c, x in areas.items() if c != urg and x["color"] in ("amarillo", "rojo")]
            if otras:
                partes.append(f"También hay algo que atender en {_lista(otras)}.")
        else:
            partes = ["Ninguna de las áreas que revisamos necesita atención ahora."]
        if revisar:
            partes.append(revisar)
        veredicto = " ".join(partes)
        if urg:
            a = areas[urg]
            peor = a["color"]
            mejoras = [_mejora(d, peor, P) for d in a["detalle"] if d["color"] == peor]
            falta = " y que me des " + _lista([f["dato"] for f in a["faltan"]]) if a["faltan"] else ""
            cierre = (f"Para pasar a {'amarillo' if peor == 'rojo' else 'verde'} en {_minus(a['nombre'])}, falta {_lista(mejoras)}"
                      f"{falta}. {_cola(a, urg, P)}")
            primer = _primer_paso(_peores(a)[0], P, cliente)
        else:
            cierre = P["cierre_verde"]
            primer = P["paso_verde_cliente"] if cliente else P["paso_verde"]
    return {"notas": notas, "veredicto": veredicto, "cierre": cierre, "primer_paso": primer}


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


def _hay(v) -> bool:
    return not (v is None or (isinstance(v, str) and not v.strip()))


def titulo_veredicto(ev: dict) -> str:
    """El título según el color general; con una sola área en amarillo, «Hay un área que vigilar» (no «áreas»)."""
    if ev["general"] == "amarillo" and sum(a["color"] == "amarillo" for a in ev["areas"].values()) == 1:
        return TITULOS["amarillo_uno"]
    return TITULOS[ev["general"]]


def primer_paso_sin_veredicto(ev: dict) -> str:
    """Un renglón por área sin dato: cómo conseguirlo. Lo escribe el script, no la IA. Lo que no aplica al negocio no va bajo
    «aún no me diste estos datos»: va aparte, porque no hay nada que darle."""
    datos, no_aplica = [], []
    for a in ev["areas"].values():
        if a["color"] is None and a["faltan"]:
            for lista, tipo in ((datos, False), (no_aplica, True)):
                pasos = " ".join(f["como"][:1].upper() + f["como"][1:] for f in a["faltan"] if (f["tipo"] == "noaplica") == tipo)
                if pasos:
                    lista.append(f"{a['nombre']}: {pasos}")
    partes = []
    if datos:
        partes.append(_PL["sin_veredicto"]["encabezado"] + "\n" + "\n".join(datos))
    if no_aplica:
        partes.append(_PL["sin_veredicto"]["encabezado_no_aplica"] + "\n" + "\n".join(no_aplica))
    return "\n".join(partes) + "\n" + CIERRE_SIN_VEREDICTO


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA al JSON del molde. Las cuentas, los colores y TODO el texto son del script."""
    if not isinstance(e, dict):
        raise SystemExit("El JSON del chequeo es un objeto.")
    fallas = revisar_textos(e)
    if fallas:
        raise SystemExit("No armo el PDF: el JSON no pasa la compuerta (references/entrega.md).\n- " + "\n- ".join(fallas))
    hoy = hoy or dt.date.today()
    R, P = leer_reglas(), leer_plantillas()
    ev = evaluar(e, R)
    general = ev["general"]
    con_veredicto = general != "no_se_puede_evaluar"
    fr = frases_del_script(e, ev, R, P)
    if con_veredicto:
        v = {"semaforo": general, "titulo": titulo_veredicto(ev), "texto": fr["veredicto"]}
    else:
        v = {"semaforo": general, "titulo": SIN_VEREDICTO[0], "texto": SIN_VEREDICTO[1]}
    partes = []
    if ev["urgente"]:
        partes.append(_PL["frases"]["area_urgente"].format(area=ev["areas"][ev["urgente"]]["nombre"]))
        sig = siguiente_diagnostico(ev["urgente"])
        if sig:
            partes.append(sig)
    if partes:
        v["detalle"] = "\n\n".join(partes)
    numeros = []
    for clave, a in ev["areas"].items():
        nota = fr["notas"][clave]
        if a["color"]:
            if clave == ev["urgente"]:
                nota = _PL["frases"]["area_urgente_nota"] + nota
            numeros.append({"etiqueta": a["nombre"], "valor": NOMBRE_COLOR[a["color"]], "nota": nota, "requerido": False})
        else:
            numeros.append({"etiqueta": a["nombre"], "valor": "Revisar", "requerido": False, "nota": nota})
    secciones = dict(SECCIONES)
    if not con_veredicto:
        secciones["primer_paso"] = _PL["secciones"]["primer_paso_sin_veredicto"]
    return {
        "skill": SKILL,
        "titulo_skill": TITULO,
        "canal": e.get("canal") or "claude",
        "pagado": e.get("ya_es_cliente") is True,  # a quien ya es cliente no se le ofrece nada (docs/upselling.md)
        "negocio": nombre_valido(e.get("negocio"), e),
        "fecha": f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}",
        "decision": {"pregunta": TITULO, "resumen": resumen_del_script(e)},
        "secciones": secciones, "ocultar_pregunta": True, "falta_neutro": True, "leyenda": LEYENDA,
        "valor_semaforo": True,
        "numeros": numeros,
        "veredicto": v,
        "primer_paso": fr["primer_paso"] if con_veredicto else primer_paso_sin_veredicto(ev),
        "cierre": fr["cierre"] if con_veredicto else None,
        "oferta": leer_ofertas().get(clave_oferta(ev, R), {}),
        "juntar_final": True,  # primer paso, cierre y oferta en la misma página
        "formato_listas": True, "compacto": True,
    }


def texto(datos: dict, molde) -> str:
    """La versión en texto, mismo orden que el PDF (references/entrega.md)."""
    d = molde.normalizar(datos)
    sem = d["veredicto"]["semaforo"]
    out = [TITULO.upper(), f"Diagnóstico gratis de {molde.MARCA}" if not datos.get("pagado") else molde.MARCA, "",
           SECCIONES["decision"], d["decision"]["resumen"], "", SECCIONES["numeros"]]
    for n in d["numeros"]:
        out.append(f"- {n['etiqueta']}: {n['valor'][:1].upper() + n['valor'][1:]}" + (f" ({n['nota']})" if n["nota"] else ""))
    out += ["", "3. El veredicto", f"{molde.SEMAFOROS[sem][0].upper()}: {d['veredicto']['titulo']}",
            d["veredicto"]["texto"], f"({LEYENDA})"]
    if d["veredicto"].get("detalle"):
        out += ["", d["veredicto"]["detalle"]]
    out += ["", (datos.get("secciones") or {}).get("primer_paso", "4. Tu primer paso"), d["primer_paso"]]
    if d["con_veredicto"] and d["cierre"]:
        out.append(d["cierre"])
    if d["con_veredicto"] and not datos.get("pagado"):
        of = d["oferta"]
        out += ["", "5. Para llevarlo más lejos", of.get("titulo", ""), of.get("texto", ""),
                "Agenda una reunión corta para verlo con tu negocio: " + molde.url_agenda(datos["canal"], datos["skill"])]
    out += ["", molde.PIE_POR_DEFECTO["texto"]]
    return "\n".join(out) + "\n"


def calcular_resumen(ev: dict) -> dict:
    return {
        "veredicto": ev["general"], "titulo": titulo_veredicto(ev) if ev["general"] in TITULOS else None,
        "area_mas_urgente": ev["areas"][ev["urgente"]]["nombre"] if ev["urgente"] else None,
        "oferta": clave_oferta(ev),
        "areas": {a["nombre"]: {"color": a["color"] or "no se puede evaluar", "dijiste": a["motivos"],
                                "falta": [f["msg"] for f in a["faltan"]]} for a in ev["areas"].values()},
        "avisos": ev["conflictos"]}


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    ruta = Path(argv[0])
    entrada = json.loads(ruta.read_text(encoding="utf-8"))
    if "--calcular" in argv:  # antes del PDF: los colores y el área más urgente
        fallas = revisar_textos(entrada)
        if fallas:
            raise SystemExit("\n".join(fallas))
        ev = evaluar(entrada, leer_reglas())
        print(json.dumps(calcular_resumen(ev), ensure_ascii=False, indent=2))
        for av in avisos_perfil(entrada):
            print(av)
        print("Perfil que saldrá en el PDF:", json.dumps({**perfil_del_dueno(entrada), "negocio": nombre_valido(entrada.get("negocio"), entrada)},
                                                         ensure_ascii=False))
        return
    molde = cargar_molde()
    datos = armar_datos(entrada)
    for av in avisos_perfil(entrada):
        print(av, file=sys.stderr)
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
