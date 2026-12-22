# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Arma el PDF de «¿Estoy listo para otra sucursal?» con el molde de tuGerente.

TODO el texto del PDF lo escribe este script, desde las plantillas de references/reglas.md. La IA solo llena campos
estructurados del JSON (references/entrega.md): las cifras que dijo el dueño (`cifras`), sus respuestas Sí o No y de
opción (`respuestas`), el perfil (rubro, ciudad, quién te ayuda) y el nombre del negocio, y todos se validan. El script
hace TODAS las cuentas (el mismo cálculo del Excel `semaforo-segunda-sucursal` del blog) y elige los colores. Pone además
lo fijo: la oferta (references/ofertas.md, tal cual), la invitación a agendar con UTM y el pie. No lee archivos.

Uso:
    uv run scripts/armar_pdf.py semaforo.json semaforo.pdf            # PDF
    uv run scripts/armar_pdf.py semaforo.json semaforo.pdf --texto    # PDF y además semaforo.txt
    uv run scripts/armar_pdf.py semaforo.json --solo-texto            # solo el texto, por pantalla
    uv run scripts/armar_pdf.py semaforo.json --calcular              # solo los colores y las cuentas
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

SKILL = "otra-sucursal"
TITULO = "¿Estoy listo para otra sucursal?"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
SECCIONES = {"decision": "1. Tu negocio", "numeros": "2. Tu semáforo y tus números"}
PESO = {"verde": 0, "amarillo": 1, "rojo": 2}
NOMBRE_COLOR = {"verde": "Verde", "amarillo": "Amarillo", "rojo": "Rojo"}
CANALES = ("claude", "chatgpt", "whatsapp")
PERMITIDAS = ("canal", "ya_es_cliente", "negocio", "nombre_confirmado", "perfil", "respuestas", "cifras")
LEGADO = {"veredicto": "el veredicto", "primer_paso": "el primer paso", "cierre": "el cierre", "decision": "el resumen",
          "nombres_dueno": "los nombres propios", "cifras_dueno": "las cifras en texto", "dijo": "las cifras en texto",
          "montos": "las cifras en bolivianos (ahora van en «cifras»)", "aproximadas": "las cifras aproximadas (ahora van en «cifras»)"}
MENSAJE_LEGADO = ("«{k}» no va en el JSON: el script escribe todo el texto del PDF ({que}). Usa solo los campos de "
                  "references/entrega.md (cifras, respuestas, perfil, negocio, ya_es_cliente, canal).")
SIN_ARCHIVOS = ("Este diagnóstico no lee archivos: son 7 preguntas. Si el dueño dio un archivo, no lo uses y haz la pregunta 1. "
                "Quita {k} del JSON.")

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


def siguiente_diagnostico(area: str, S: dict | None = None) -> str | None:
    """El primer diagnóstico ACTIVO de la lista de la señal (references/siguientes.md); None si no hay."""
    S = S or leer_siguientes()
    cfg = S["por_area"].get(area) or {}
    for clave in cfg.get("orden", []):
        if S["skills"].get(clave, {}).get("activo"):
            return cfg["texto"][clave]
    return None


def contexto(R: dict) -> dict:
    """Los números de reglas.md que las plantillas nombran entre llaves (nunca los inventa el script)."""
    c = {**R["supuestos"], **R["cortes"]}
    c["margen_rojo_mas1"] = R["cortes"]["margen_rojo_meses"] + 1
    c["procesos_rojo_mas1"] = R["cortes"]["procesos_rojo"] + 1
    for i, r in enumerate(R["supuestos"]["rampa"], 1):
        c[f"r{i}"] = r
    return c


# --- Formato de Bolivia --------------------------------------------------------------------------------------------
def _coma(t: str) -> str:
    return t.replace(",", "_").replace(".", ",").replace("_", ".")


def _redondear(x: Fraction, decimales: int, arriba: bool = False) -> Fraction:
    k = 10 ** decimales
    v = x * k
    n = math.ceil(v) if arriba else math.floor(v + Fraction(1, 2))
    return Fraction(n, k)


LIMITES_PCT: set = set()  # los cortes en % de reglas.md; evaluar() los llena


def _pct_txt(r: Fraction, d: int) -> str:
    ent, dec = int(r // 1), str(int((r % 1) * 10**d)).zfill(d).rstrip("0") if d else ""
    return _coma(f"{ent:,}" + ("." + dec if dec else "")) + " %"


def _ff(k: str) -> str:
    return (P_FR if P_FR else _PLANT()["frases_fijas"])[k]


def fmt(x, unidad: str, arriba: bool = False) -> str:
    x = Fraction(x)
    if unidad == "%":
        if (x * 100).denominator == 1:  # una cifra dicha (33,33 %) sale tal cual, sin redondear
            return _pct_txt(x, 2)
        if 0 < x < Fraction(1, 20):
            return _ff("menos_de").format(n="0,1 %")
        # Nunca un valor que parezca cumplir un límite que no cumple: cerca del corte se muestran más decimales
        for d in range(1, 7):
            r = _redondear(x, d)
            if r not in LIMITES_PCT or r == x:
                return _pct_txt(r, d)
        lim = next(iter(l for l in LIMITES_PCT if abs(l - x) < Fraction(1, 10**6)))
        return _ff("mas_de" if x > lim else "menos_de").format(n=_pct_txt(Fraction(lim), 0))
    r = _redondear(x, 0, arriba)
    return "Bs " + _coma(f"{int(r):,}")


def fmt_bs(x, dec: int = 2) -> str:
    """Bs con centavos solo si los tiene (para que el redondeo no oculte que falta poco)."""
    x = Fraction(x)
    if x.denominator == 1:
        return fmt(x, "Bs")
    r = _redondear(x, dec)
    return "Bs " + _coma(f"{int(r // 1):,}." + str(int((r % 1) * 10**dec)).zfill(dec))


def par_bs(a, b) -> tuple[str, str]:
    """Dos montos que el texto compara (caja libre contra lo que necesita, etc.): nunca salen iguales si no lo son."""
    a, b = Fraction(a), Fraction(b)
    for d in range(2, 14):
        sa, sb = fmt_bs(a, d), fmt_bs(b, d)
        if a == b or sa != sb:
            return sa, sb
    return sa, sb


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


# --- Cifras: las lee el lector único (comun/cifras.py); este skill solo decide qué hace con cada lectura -------------
def cargar_cifras():
    """El lector único: junto al molde en el paquete instalado, o en comun/ del repo (docs/lector-unico.md)."""
    sys.dont_write_bytecode = True
    for c in [AQUI / "molde" / "cifras.py"] + [p / "comun" / "cifras.py" for p in AQUI.parents]:
        if c.exists():
            spec = importlib.util.spec_from_file_location("cifras", c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["cifras"] = mod
            spec.loader.exec_module(mod)
            return mod
    sys.exit("No encuentro el lector de cifras (cifras.py). Entrega la versión en texto (references/entrega.md).")


C = cargar_cifras()
PERIODO_CAMPO = {"ventas_mes_bs": "mes", "fijos_mes_bs": "mes", "costos_actual_mes_bs": "mes"}  # el campo es por mes
# Palabras de cantidad que un rubro no puede traer (una cifra, aun en palabras, solo entra por el lector de montos)
_PALABRAS_NUMERO = set("""cero dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete
dieciocho diecinueve veinte veintiun veintiuno veintiuna veintidos veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho
veintinueve treinta cuarenta cincuenta sesenta setenta ochenta noventa cien ciento doscientos doscientas trescientos trescientas
cuatrocientos cuatrocientas quinientos quinientas seiscientos seiscientas setecientos setecientas ochocientos ochocientas
novecientos novecientas""".split())


def _leer_texto_monto(t) -> tuple[str, Fraction | None]:
    """(estado, valor) de un monto en Bs dicho: «ok», «ambiguo» o «ilegible». Lo usa scripts/probar-lectores.py."""
    L = C.leer_monto(t, "bs")
    return ("ok" if L.se_lee else "ambiguo" if L.estado == "ambiguo" else "ilegible"), L.valor


def con_calificador(t) -> bool:
    """«unos 18 mil», «veinte mil más o menos»: la cifra es aproximada (no se repregunta)."""
    return C.es_aproximado(t)


_SOBRE_COSTO = re.compile(r"(?<![a-z])(?:recarg\w*|mark-?up|sobreprecio|sobre precio|encima|"
                          r"(?:le\s+)?(?:pongo|subo|cargo|aumento|sumo|agrego|gano)(?:le)?)(?![a-z])")


def _leer_numero(n, texto, cfg: dict, q: str = "", den: int = 6) -> tuple[str, Fraction | None, bool]:
    """(estado, valor, aproximado): estado ok, ambiguo, cero o ilegible. Manda el `texto` que dijo el dueño (Bs, % o meses) y la
    cifra `numero` debe coincidir con él (si no, se detiene: así un «18.000» que alguien convirtió en 18, o un «ocho por
    ciento» convertido en 1, no pasa jamás). Sin texto, o con un texto que no se lee, la cifra sola NO se usa."""
    u = cfg["unidad"]
    if u == "Bs":
        kw = dict(lector=C.leer_monto, moneda="bs", periodo=PERIODO_CAMPO.get(q))
    elif u == "%":
        kw = dict(lector=C.leer_porcentaje)
    else:  # meses
        kw = dict(lector=C.leer_plazo, unidad="meses")
    L = C.cotejar(n, texto, **kw)
    if L.estado == "no_coincide":
        raise SystemExit(f"«cifras»: en «{q}» el número ({n!r}) no coincide con lo que dijo el dueño («{texto}»). "
                         "Repregúntale la cifra y pasa `numero` sin separadores (18000, 12.5) y `texto` tal como la dijo.")
    if L.estado == "ambiguo":
        return "ambiguo", None, False  # no se propone ninguna cifra: el dueño la dice completa
    if not L.se_lee or L.direccion:  # ilegible, falta, otra unidad o «bajó 5 %»: no es la cifra de este campo
        return "ilegible", None, False
    f = L.valor
    if u == "%" and f != 0 and any(c.startswith("dijo «") for c in L.como):
        return "ilegible", None, False  # «la mitad», «todo»: una palabra que vale una cifra no se imprime como cifra suya (el código anterior pedía revisar)
    if q == "margen_pct" and _SOBRE_COSTO.search(_sin_tildes(str(texto))):
        return "ilegible", None, False  # «30 % de recargo», «le pongo 30 %»: un recargo es sobre el costo, no sobre la venta; no se lee como lo que te queda de cada venta
    if L.base:
        return "ilegible", None, False  # «8 % sobre el costo» o «30 % de lo que cobro»: otra base, no se sabe si es «lo que te queda de cada venta» (como antes: revisar)
    if u == "meses" and (L.unidad not in (None, "meses") or (L.de is not None and L.de != den)):
        return "ilegible", None, False  # «al contado» o «4 de 5» no son «de los últimos 6 meses»
    if cfg.get("min_excl") and f == cfg.get("min", 0):
        return "cero", None, False  # el dueño sí dio la cifra, pero con 0 no se puede calcular
    if f < cfg.get("min", 0) or (cfg.get("min_excl") and f <= cfg.get("min", 0)):
        return "ilegible", None, False
    if "piso" in cfg and f < Fraction(str(cfg["piso"])):
        return "ilegible", None, False  # un positivo diminuto no es una venta ni un costo
    if "max" in cfg and f > cfg["max"]:
        return "ilegible", None, False
    if cfg.get("entero") and f.denominator != 1:
        return "ilegible", None, False
    return "ok", f, L.aproximado


def leer_cifras(e: dict, R: dict) -> dict:
    """[{"pregunta": "ventas_mes_bs", "numero": 40000, "texto": "40.000", "unidad": "Bs", "aproximado": false}] → {pregunta: {...}}.
    Un error de forma detiene el script (SystemExit); un número que no se puede leer deja ese dato en «revisar»."""
    crudo = e.get("cifras")
    if crudo in (None, [], {}):
        return {}
    if not isinstance(crudo, list):
        raise SystemExit("«cifras» es una lista de {pregunta, numero, texto, unidad, aproximado}, no texto (references/entrega.md).")
    out = {}
    for item in crudo:
        if not isinstance(item, dict) or set(item) != {"pregunta", "numero", "texto", "unidad", "aproximado"}:
            raise SystemExit("«cifras»: cada cifra es {pregunta, numero, texto, unidad, aproximado} y nada más.")
        q = item["pregunta"]
        cfg = R["cifras"].get(q) if isinstance(q, str) else None
        if cfg is None:
            raise SystemExit(f"«cifras»: la pregunta «{q}» no existe (usa: {', '.join(R['cifras'])}).")
        if q in out:
            raise SystemExit(f"«cifras»: la pregunta «{q}» viene dos veces.")
        if item["unidad"] != cfg["unidad"]:
            raise SystemExit(f"«cifras»: la unidad de «{q}» es «{cfg['unidad']}».")
        if not isinstance(item["aproximado"], bool):
            raise SystemExit("«cifras»: «aproximado» es true o false.")
        if not (isinstance(item["texto"], str) and item["texto"].strip()):
            raise SystemExit(f"«cifras»: en «{q}» falta `texto`: la cifra tal como la dijo el dueño («18.000», «8 %», «4 de 6»).")
        est, x, aprox = _leer_numero(item["numero"], item["texto"], cfg, q, R["supuestos"]["meses_revisados"])
        out[q] = {"x": x, "estado": est, "aprox": item["aproximado"] or aprox, "unidad": cfg["unidad"]}
    return out


def claves_respuestas(R: dict) -> dict:
    """Clave → códigos válidos (de reglas.md)."""
    v = R["respuestas"]
    claves = {k: v["si_no"] for k in R["procesos"]}
    claves.update({u: v["si_no"] for u in R["partidas"].values()})
    claves.update({"conteo_30": v["si_no"], "credito": v["credito"], "aguanta": v["aguanta"]})
    return claves


def leer_respuestas(e: dict, R: dict) -> dict:
    resp = e.get("respuestas")
    if resp in (None, {}):
        return {}
    if not isinstance(resp, dict):
        raise SystemExit("«respuestas» es un objeto de códigos de opción (references/entrega.md).")
    validas = claves_respuestas(R)
    out = {}
    for k, v in resp.items():
        if k not in validas:
            raise SystemExit(f"«respuestas»: la clave «{k}» no existe (references/entrega.md).")
        c = _sin_tildes(v).strip().replace(" ", "_") if isinstance(v, str) else None  # «Sí», «NO», «no sabe»
        out[k] = c if c in validas[k] else None  # un código fuera de la lista deja ese dato en «revisar»
    return out


# --- Cuentas (las del Excel del blog) ------------------------------------------------------------------------------
def flujo(inv: Fraction, v1: Fraction, mb: Fraction, fijos: Fraction, S: dict) -> dict:
    """El flujo de 12 meses del Excel: acumulado con la inversión, escenario flojo y meses para recuperar."""
    rampa = [Fraction(x, 100) for x in S["rampa"] for _ in range(3)]
    cum, res = [-inv], []
    for r in rampa:
        res.append(v1 * r * mb - fijos)
        cum.append(cum[-1] + res[-1])
    flojo = Fraction(S["flojo_pct"], 100)
    cumf = [-inv]
    for r in rampa:
        cumf.append(cumf[-1] + v1 * r * flojo * mb - fijos)
    if cum[12] >= 0:
        meses = sum(1 for c in cum if c < 0)
    elif res[11] <= 0:
        meses = None
    else:
        meses = 12 + math.ceil(-cum[12] / res[11])
    return {"cum": cum, "res": res, "max_plan": -min(cum), "max_flojo": -min(cumf), "meses": meses}


P_FR: dict = {}  # frases fijas (references/reglas.md, bloque de plantillas, «frases_fijas»); evaluar() las carga
CTX: dict = {}   # los números de reglas.md que esas frases nombran entre llaves


def cerca(x: str, aprox: bool) -> str:
    """Regla de fuego: una cifra que viene de algo aproximado sale «cerca de …» (la frase vive en reglas.md, «aprox_marca»)."""
    f = P_FR if P_FR else _PLANT()["frases_fijas"]
    return f["aprox_marca"].format(x=x) if aprox else x


def _otros(n: int) -> str:
    f = P_FR if P_FR else _PLANT()["frases_fijas"]
    return f["otros_uno"] if n == 1 else f["otros_varios"].format(n=n)


def _falta_item(q: str, R: dict, C: dict) -> dict:
    cfg = R["cifras"][q]
    item = {"q": q, "dato": cfg["dato"], "como": cfg["como"], "tipo": "falta", "msg": P_FR["falta"].format(datos=cfg["dato"])}
    c = C.get(q)
    nombre = R["nombres_monto"].get(q, cfg["dato"])
    if c and c["estado"] == "ambiguo":
        item.update(tipo="ambiguo", como=P_FR["ambiguo_como"].format(nombre=nombre), msg=P_FR["ambiguo_msg"].format(nombre=nombre))
    elif c and c["estado"] == "cero":
        item.update(tipo="cero", como=P_FR["cero_como"].format(nombre=nombre), msg=P_FR["cero_msg"].format(nombre=nombre))
    elif c and c["estado"] == "ilegible":
        como = P_FR["margen_ilegible_como"] if q == "margen_pct" else P_FR["ilegible_como"].format(nombre=nombre)  # lo que te queda de cada venta: la base se pregunta
        item.update(tipo="ilegible", como=como, msg=P_FR["ilegible_msg"].format(nombre=nombre))
    return item


def evaluar(e: dict, reglas: dict | None = None) -> dict:
    """Colores por señal, señal más urgente, veredicto general y todas las cuentas, solo con lo que dio el dueño."""
    R = reglas or leer_reglas()
    S, K = R["supuestos"], R["cortes"]
    P_FR.clear()
    P_FR.update(_PLANT()["frases_fijas"])
    CTX.clear()
    CTX.update(contexto(R))
    LIMITES_PCT.clear()
    LIMITES_PCT.update(Fraction(v) for k, v in K.items() if k.endswith("_pct"))
    resp = leer_respuestas(e, R)
    invalidas = [k for k, v in (e.get("respuestas") or {}).items() if v is not None and resp.get(k) is None]
    C = leer_cifras(e, R)

    def X(k):
        c = C.get(k)
        return c["x"] if c and c["estado"] == "ok" else None

    def aprox(*ks):
        return any(C[k]["aprox"] for k in ks if k in C and C[k]["estado"] == "ok")

    ctx = contexto(R)
    fm_ = fmt
    # --- caja libre: la dio, o la sacamos de caja y banco menos 2 meses de lo que cuesta la actual
    libre, via, falta_libre = X("caja_libre_bs"), None, []
    t0, c0 = X("caja_total_bs"), X("costos_actual_mes_bs")
    if libre is not None and t0 is not None and c0 is not None:
        derivada = max(Fraction(0), t0 - S["meses_apartados"] * c0)
        if derivada != libre:  # dos cifras de caja que chocan: no gana ninguna en silencio
            s_libre, s_der = par_bs(libre, derivada)
            s_libre = cerca(s_libre, aprox("caja_libre_bs"))
            s_der = cerca(s_der, aprox("caja_total_bs", "costos_actual_mes_bs"))
            falta_libre = [{"q": "caja_libre_bs", "dato": P_FR["cajas_dato"], "tipo": "ambiguo",
                            "como": P_FR["cajas_como"].format(**CTX),
                            "msg": P_FR["cajas_msg"].format(libre=s_libre, derivada=s_der)}]
            libre = None
    caja_sobra = None
    if libre is not None and (("caja_total_bs" in C) != ("costos_actual_mes_bs" in C)):
        caja_sobra = R["nombres_monto"]["caja_total_bs" if "caja_total_bs" in C else "costos_actual_mes_bs"]
    if falta_libre:
        pass
    elif libre is None:
        if "caja_libre_bs" in C:
            falta_libre = [_falta_item("caja_libre_bs", R, C)]
        else:
            t, c = X("caja_total_bs"), X("costos_actual_mes_bs")
            if t is not None and c is not None:
                libre, via = max(Fraction(0), t - S["meses_apartados"] * c), (t, c)
            elif "caja_total_bs" in C or "costos_actual_mes_bs" in C:
                falta_libre = [_falta_item(k, R, C) for k in ("caja_total_bs", "costos_actual_mes_bs") if X(k) is None]
            else:
                falta_libre = [_falta_item("caja_libre_bs", R, C)]
    partidas = list(R["partidas"])
    vp = {k: X(k) for k in partidas}
    conocidas = sum((v for v in vp.values() if v is not None), Fraction(0))
    todas = all(v is not None for v in vp.values())
    fijos, v1, mbp, meses_u = X("fijos_mes_bs"), X("ventas_mes_bs"), X("margen_pct"), X("meses_utilidad")
    mb = mbp / 100 if mbp is not None else None
    inv = conocidas if todas else None
    calc: dict = {"inv_total": inv, "libre": libre, "fijos": fijos, "v1": v1, "mb": mb}
    nec_low = conocidas + S["meses_fijos"] * fijos if fijos is not None else None
    nec = nec_low if todas else None
    cob_low = (libre / nec_low) if (libre is not None and nec_low) else None  # 1.0 = 100 %
    cob = cob_low if todas else None
    pe = fijos / mb if (fijos is not None and mb) else None
    peso = pe / v1 if (pe is not None and v1) else None
    calc.update(nec=nec, cob=cob, pe=pe, peso=peso, dia=(pe / S["dias_mes"] if pe is not None else None))
    fl = flujo(inv, v1, mb, fijos, S) if (todas and v1 and mb and fijos is not None) else None
    calc["flujo"] = fl

    senales: dict = {}

    # ---- Caja
    P = _PLANT()
    faltan, frases, color = [], [], None
    # Qué cifras impresas vienen de algo aproximado (salen «cerca de»): cada cifra calculada, de los datos que entran en su cuenta
    a_total, a_costos = aprox("caja_total_bs"), aprox("costos_actual_mes_bs")
    a_libre = (a_total or a_costos) if via else aprox("caja_libre_bs", "caja_total_bs", "costos_actual_mes_bs")
    a_part, a_fijos, a_v1, a_mb = aprox(*partidas), aprox("fijos_mes_bs"), aprox("ventas_mes_bs"), aprox("margen_pct")
    a_nec = a_part or a_fijos
    a_pe = a_fijos or a_mb
    a_flujo = a_part or a_fijos or a_v1 or a_mb
    s_libre = fmt_bs(libre) if libre is not None else None
    s_nec = fmt_bs(nec_low) if nec_low is not None else None
    if libre is not None and nec_low is not None:
        s_libre, s_nec = par_bs(libre, nec_low)  # nunca dos cifras que el redondeo deja iguales
    s_libre, s_nec = (cerca(s_libre, a_libre) if s_libre else s_libre), (cerca(s_nec, a_nec) if s_nec else s_nec)
    if libre is not None:
        if via:
            bruto = via[0] - S["meses_apartados"] * via[1]
            if bruto < 0:  # la cuenta no cierra: se dice cuánto falta, no «te dejan Bs 0 libres»
                frases.append(P["notas"]["caja_libre_derivada_falta"].format(total=cerca(fmt_bs(via[0]), a_total), costos=cerca(fmt_bs(via[1]), a_costos),
                                                                              falta=cerca(fmt_bs(-bruto), a_libre), **ctx))
            else:
                frases.append(P["notas"]["caja_libre_derivada"].format(total=cerca(fmt_bs(via[0]), a_total), costos=cerca(fmt_bs(via[1]), a_costos),
                                                                       libre=s_libre, **ctx))
        else:
            frases.append(P["notas"]["caja_libre"].format(libre=s_libre))
    else:
        faltan += falta_libre
    if fijos is None:
        faltan.append(_falta_item("fijos_mes_bs", R, C))
    miss = [k for k in partidas if vp[k] is None]
    faltan += [_falta_item(k, R, C) for k in miss]
    if nec_low is not None:
        frases.append((P["notas"]["caja_nec"] if todas else P["notas"]["caja_nec_parcial"]).format(nec=s_nec, **ctx))
    if cob_low is not None:
        frases.append(P["notas"]["caja_cob" if todas else "caja_cob_parcial"].format(cob=cerca(fm_(cob_low * 100, "%"), a_libre or a_nec)))
        pct = cob_low * 100
        if pct < K["caja_rojo_pct"]:
            color = "rojo"
        elif todas:
            color = "amarillo" if pct < K["caja_amarillo_pct"] else "verde"
    senales["caja"] = {"color": color, "frases": frases, "faltan": faltan,
                       "aprox": aprox(*partidas, "fijos_mes_bs", "caja_libre_bs", "caja_total_bs", "costos_actual_mes_bs")}

    # ---- Utilidad de la actual
    faltan, frases, color = [], [], None
    if meses_u is not None:
        frases.append(P["notas"]["margen_meses"].format(meses=cerca(str(int(meses_u)), aprox("meses_utilidad")), **ctx))
    else:
        faltan.append(_falta_item("meses_utilidad", R, C))
    if peso is not None:
        frases.append(P["notas"]["margen_pe"].format(pe=cerca(fm_(pe, "Bs"), a_pe), peso=cerca(fm_(peso * 100, "%"), a_pe or a_v1)))
    else:
        for k in ("ventas_mes_bs", "margen_pct", "fijos_mes_bs"):
            if X(k) is None:
                faltan.append(_falta_item(k, R, C))
    if (meses_u is not None and meses_u <= K["margen_rojo_meses"]) or (peso is not None and peso * 100 > K["margen_rojo_peso_pct"]):
        color = "rojo"
    elif meses_u is not None and peso is not None:
        color = "verde" if (meses_u == K["margen_verde_meses"] and peso * 100 <= K["margen_verde_peso_pct"]) else "amarillo"
    if color == "rojo" and peso is not None and peso * 100 > K["margen_rojo_peso_pct"] and not (meses_u is not None and meses_u <= K["margen_rojo_meses"]):
        frases.append(P["notas"]["margen_rojo_por_nueva"].format(**ctx))  # el rojo es de la nueva, no de la actual
    senales["margen"] = {"color": color, "frases": frases, "faltan": faltan,
                         "aprox": aprox("meses_utilidad", "ventas_mes_bs", "margen_pct", "fijos_mes_bs")}

    # ---- Procesos sin ti
    si = sum(1 for k in R["procesos"] if resp.get(k) == "si")
    no = sum(1 for k in R["procesos"] if resp.get(k) == "no")
    sin_dato = S["procesos_total"] - si - no
    faltan, frases, color = [], [], None
    if sin_dato == 0:
        frases.append(P["notas"]["procesos_si_uno" if si == 1 else "procesos"].format(si=si, **ctx))
    elif no:
        frases.append(P["notas"]["procesos_parcial_uno" if no == 1 else "procesos_parcial"].format(no=no, **ctx))
    if sin_dato:
        faltan.append({"q": "procesos", "dato": _otros(sin_dato), "como": P_FR["falta_procesos_como"].format(**ctx),
                       "tipo": "falta", "msg": P_FR["falta"].format(datos=_otros(sin_dato))})
    if si + sin_dato <= K["procesos_rojo"]:
        color = "rojo"
    elif sin_dato == 0:
        color = "verde" if si >= K["procesos_verde"] else "amarillo"
    senales["procesos"] = {"color": color, "frases": frases, "faltan": faltan, "aprox": False}

    # ---- Inventario
    dif, conteo = X("dif_inventario_pct"), resp.get("conteo_30")
    faltan, frases, color = [], [], None
    if dif is not None:
        frases.append(P["notas"]["inventario_dif"].format(dif=cerca(fm_(dif, "%"), aprox("dif_inventario_pct"))))
    else:
        faltan.append(_falta_item("dif_inventario_pct", R, C))
    if conteo in ("si", "no"):
        frases.append(P["notas"]["inventario_conteo_" + conteo].format(**ctx))
    else:
        dato = P_FR["falta_conteo_dato"].format(**ctx)
        faltan.append({"q": "conteo_30", "dato": dato, "como": P_FR["falta_conteo_como"].format(**ctx), "tipo": "falta",
                       "msg": P_FR["falta"].format(datos=dato)})
    if conteo == "no" or (dif is not None and dif > K["inventario_rojo_pct"]):
        color = "rojo"
    elif dif is not None and conteo == "si":
        color = "verde" if dif <= K["inventario_verde_pct"] else "amarillo"
    senales["inventario"] = {"color": color, "frases": frases, "faltan": faltan, "aprox": aprox("dif_inventario_pct")}

    for clave, nombre in R["senales"].items():
        senales[clave]["nombre"] = nombre
        senales[clave]["detalle_color"] = senales[clave]["color"]

    # ---- Veredicto general (el orden del Excel)
    orden = R["orden_urgencia"]
    col = {k: senales[k]["color"] for k in orden}
    rojos = [k for k in orden if col[k] == "rojo"]
    caso = None
    if rojos:
        caso = "rojo"
    elif all(col.values()):
        verdes = sum(1 for k in orden if col[k] == "verde")
        caso = ("amarillo_caja" if col["caja"] != "verde" else "verde" if verdes == len(orden)
                else "amarillo_plan" if verdes == len(orden) - 1 else "amarillo_varias")
    general = "no_se_puede_evaluar" if caso is None else ("rojo" if caso == "rojo" else "verde" if caso == "verde" else "amarillo")
    urgente = None
    if caso and general != "verde":
        peor = max((col[k] for k in orden if col[k]), key=PESO.get)
        urgente = next(k for k in orden if col[k] == peor)

    # «Replantea la apertura» (la inversión no se recupera o tarda más de 48 meses) nunca va con un verde general: baja a amarillo.
    # Elegido por Claude, por confirmar por tuGerente (2026-12-22): cambia el orden heredado del Excel del blog. La señal más urgente
    # ya se eligió arriba: con las cuatro en verde no hay ninguna.
    replantear = (None if general == "no_se_puede_evaluar" or not fl else "nunca" if fl["meses"] is None
                  else "largo" if fl["meses"] > S["recuperar_replantear"] else None)
    if replantear and general == "verde":
        general = "amarillo"

    # ---- Riesgos (no cambian el color)
    riesgos, usd_total = [], None
    if general != "no_se_puede_evaluar":
        usd = [resp.get(u) for u in R["partidas"].values()]
        if todas and all(u in ("si", "no") for u in usd):
            usd_total = sum((vp[k] for k, u in R["partidas"].items() if resp.get(u) == "si"), Fraction(0))
            if usd_total > 0:
                a_usd = aprox(*[k for k, u in R["partidas"].items() if resp.get(u) == "si"])
                riesgos.append(P["riesgos"]["dolar"].format(usd=cerca(fmt_bs(usd_total), a_usd), efecto=cerca(fmt_bs(usd_total * S["alza_dolar_pct"] / 100), a_usd), **ctx))
        if fl and libre is not None and libre < fl["max_flojo"]:
            s_flojo, s_lib2 = par_bs(fl["max_flojo"], libre)
            riesgos.append(P["riesgos"]["flojo"].format(necesidad=cerca(s_flojo, a_flujo), libre=cerca(s_lib2, a_libre), **ctx))
        if fl:
            if fl["meses"] is None:
                riesgos.append(P["riesgos"]["rec_nunca"])
            elif fl["meses"] > S["recuperar_replantear"]:
                riesgos.append(P["riesgos"]["rec_replantear"].format(**ctx))
            elif fl["meses"] > S["recuperar_largo"]:
                riesgos.append(P["riesgos"]["rec_largo"].format(**ctx))
        if resp.get("credito") == "si":
            riesgos.append(P["riesgos"]["credito"])
        if resp.get("aguanta") in ("menos_3", "de_3_a_5"):
            riesgos.append(P["riesgos"]["aguanta"].format(**ctx))
    avisos = []
    if "aguanta" in invalidas:
        avisos.append(P["riesgos"]["revisar_aguanta"])
    if "credito" in invalidas:
        avisos.append(P["riesgos"]["revisar_credito"])
    if any(k in invalidas for k in R["partidas"].values()):
        avisos.append(P["riesgos"]["revisar_dolar"])
    n_proc = sum(1 for k in R["procesos"] if k in invalidas)
    if n_proc:
        avisos.append(P["riesgos"]["revisar_procesos"].format(n=n_proc, **ctx))
    if "conteo_30" in invalidas:
        avisos.append(P["riesgos"]["revisar_conteo"].format(**ctx))
    if caja_sobra:
        avisos.append(P["riesgos"]["revisar_caja_sobra"].format(nombre=caja_sobra))
    calc.update(usd_total=usd_total, ap={"nec": a_nec, "inv": a_part, "fijos": a_fijos, "pe": a_pe, "mb": a_mb, "flujo": a_flujo})
    return {"replantear": replantear, "senales": senales, "general": general, "caso": caso, "urgente": urgente, "riesgos": riesgos, "avisos": avisos, "calc": calc,
            "flujo": fl, "via": via, "resp": resp, "cifras": C, "meses_u": meses_u, "dif": dif, "conteo": conteo,
            "si": si, "faltan_senales": [k for k in orden if not col[k]]}


_P: dict = {}


def _PLANT() -> dict:
    if not _P:
        _P.update(leer_plantillas())
    return _P


# --- Los campos libres de la IA, validados -----------------------------------------------------------------------
LETRAS = "A-Za-zÀ-ÖØ-öø-ÿĀ-ſ"  # letras latinas con tilde, diéresis, cedilla, circunflejo…


def _limpio(t) -> str | None:
    if not isinstance(t, str):
        return None
    return " ".join(t.split()) or None


def _con_numero(t: str) -> bool:
    """¿Trae un número en cifras o en palabras («tres», «mil», «cien», «millones»)? Los artículos un/uno/una no cuentan."""
    palabras = re.findall(r"[a-z0-9]+", _sin_tildes(t))
    cantidad = re.compile(r"(?:mil(?:es)?|cientos?|cientas?|docenas?|decenas?|centenas?|centenares?|millar(?:es)?|veintenas?|treintenas?|cuarentenas?|cincuentenas?|"
                          r"millon(?:es)?|billon(?:es)?|trillon(?:es)?|cuatrillon(?:es)?|quincenas?|par(?:es)?|decimas?|cuartos?|mitad(?:es)?)")
    return any(w.isdigit() or ((w in _PALABRAS_NUMERO or cantidad.fullmatch(w)) and w not in ("un", "uno", "una", "nada", "ninguno", "ninguna"))
               for w in palabras)


def rubro_valido(t, confirmado=False) -> str | None:
    """El rubro tal cual lo dijo el dueño, SOLO si el skill se lo leyó de vuelta y él dijo «sí» (perfil.rubro_confirmado).
    Solo hay límites de forma: 1 a 4 palabras, letras del alfabeto latino y espacios."""
    t = _limpio(t)
    if confirmado is not True or not t or len(t) > 40 or not re.fullmatch(rf"[{LETRAS}]+(?: [{LETRAS}]+){{0,3}}", t):
        return None
    if _con_numero(t):  # una cifra (aun en palabras) no entra por un campo de contexto: solo pasa por el lector de montos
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


SIGNOS_NOMBRE = r".&'’,\-/°ºª#()\"“”«»+!¡?¿:"  # signos que un nombre de negocio lleva de verdad; el molde los escapa
FORMA_NOMBRE = re.compile(rf"[{LETRAS}0-9{SIGNOS_NOMBRE}]+(?: [{LETRAS}0-9{SIGNOS_NOMBRE}]+){{0,5}}")


def nombre_valido(t, confirmado=False) -> str | None:
    """El nombre del negocio tal cual lo escribió el dueño, SOLO si el skill se lo leyó de vuelta y él dijo «sí»
    (nombre_confirmado: true). Sin esa confirmación el encabezado va sin nombre. Solo límites de forma: 1 a 6 palabras, una
    línea, sin caracteres de control ni de otro alfabeto; no se filtran palabras (el dueño lo confirmó)."""
    if isinstance(t, str) and re.search(r"[\r\n\t\v\f\u2028\u2029]", t.strip()):
        return None  # un nombre es de una sola línea
    t = _limpio(t)
    if confirmado is not True or not t or len(t) > 60 or any(unicodedata.category(c) in ("Cc", "Cf") for c in t):
        return None
    return t if FORMA_NOMBRE.fullmatch(t) and re.search(rf"[{LETRAS}0-9]", t) else None


def avisos_de_perfil(e: dict) -> list[str]:
    """Lo que el dueño dio y NO sale en el PDF (para decírselo): el script lo imprime, el skill se lo cuenta."""
    out = []
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    if e.get("negocio") not in (None, "") and nombre_valido(e.get("negocio"), e.get("nombre_confirmado")) is None:
        if e.get("nombre_confirmado") is not True:
            out.append("El nombre del negocio NO sale en el PDF: falta que el dueño lo confirme (nombre_confirmado: true).")
        else:
            out.append("El nombre del negocio NO sale en el PDF: no cumple la forma (1 a 6 palabras en una línea, letras latinas, números y "
                       "signos comunes como / ° # ( ) comillas). Díselo al dueño y pídele otra forma de escribirlo.")
    if p.get("rubro_confirmado") is True and p.get("rubro") not in (None, "") and rubro_valido(p.get("rubro"), True) is None:
        out.append("El rubro NO sale en el PDF: no cumple la forma (1 a 4 palabras, solo letras). El resumen dirá «tu negocio».")
    if p.get("ciudad") not in (None, "") and ciudad_valida(p.get("ciudad")) is None:
        out.append("La ciudad NO sale en el PDF: no está en la lista de ciudades de Bolivia del script.")
    if p.get("quien") not in (None, "") and quien_valido(p.get("quien")) is None:
        out.append("«quien» NO sale en el PDF: debe ser uno de la lista (tu hermana, tu socio, tu equipo…).")
    return out


def perfil_del_dueno(e: dict) -> dict:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    return {"rubro": rubro_valido(p.get("rubro"), p.get("rubro_confirmado")), "ciudad": ciudad_valida(p.get("ciudad")), "quien": quien_valido(p.get("quien"))}


def resumen_del_script(e: dict) -> str:
    F = _PLANT()["frases_fijas"]
    p = perfil_del_dueno(e)
    if p["rubro"] or p["ciudad"]:
        frase = F["resumen_con"].format(de_rubro=F["resumen_de_rubro"].format(rubro=p["rubro"]) if p["rubro"] else "",
                                        en_ciudad=F["resumen_en_ciudad"].format(ciudad=p["ciudad"]) if p["ciudad"] else "")
    else:
        frase = F["resumen_base"]
    if p["quien"]:
        frase += " " + F["resumen_quien"].format(quien=p["quien"])
    return frase


def revisar_textos(e: dict, ev: dict | None = None, R: dict | None = None) -> list[str]:
    """Lo que la IA llena y no pasa la validación: campos que no van en el JSON y tipos equivocados.
    El rubro, la ciudad, quién y el nombre del negocio que no pasan no se detienen: se omiten del PDF."""
    fallas = []
    for k in e:
        if k in PERMITIDAS:
            continue
        if k in LEGADO:
            fallas.append(MENSAJE_LEGADO.format(k=k, que=LEGADO[k]))
        elif k in ("archivo_ventas", "columnas_ventas", "archivo_confirmado", "archivo"):
            fallas.append(SIN_ARCHIVOS.format(k=k))
        else:
            fallas.append(f"«{k}» no va en el JSON (references/entrega.md): el script escribe todo el texto del PDF.")
    if "perfil" in e and e["perfil"] is not None:
        if not isinstance(e["perfil"], dict):
            fallas.append("«perfil» es un objeto {rubro, rubro_confirmado, ciudad, quien}, no texto (references/entrega.md)")
        else:
            for k in e["perfil"]:
                if k not in ("rubro", "rubro_confirmado", "ciudad", "quien"):
                    fallas.append(f"«perfil.{k}» no va en el JSON: el perfil solo tiene rubro, rubro_confirmado, ciudad y quien")
    if "nombre_confirmado" in e and not isinstance(e["nombre_confirmado"], bool):
        fallas.append("nombre_confirmado es true o false (un booleano): true solo si le leíste el nombre y dijo «sí»")
    if isinstance(e.get("perfil"), dict) and "rubro_confirmado" in e["perfil"] and not isinstance(e["perfil"]["rubro_confirmado"], bool):
        fallas.append("perfil.rubro_confirmado es true o false (un booleano)")
    if "ya_es_cliente" in e and not isinstance(e["ya_es_cliente"], bool):
        fallas.append("ya_es_cliente es true o false (un booleano), no texto ni número")
    if e.get("canal", "claude") not in CANALES:
        fallas.append("canal es «claude», «chatgpt» o «whatsapp»")
    return fallas


# --- Lo que escribe el script (plantillas de references/reglas.md) ----------------------------------------------
def _lista(xs: list[str]) -> str:
    if len(xs) == 1:
        return xs[0]
    conj = "e" if re.match(r"(?i)(i|hi(?!e))", _sin_tildes(xs[-1])) else "y"
    return ", ".join(xs[:-1]) + f" {conj} " + xs[-1]


def _nota(s: dict, P: dict) -> str:
    partes = list(s["frases"])
    datos = [f["dato"] for f in s["faltan"] if f["tipo"] == "falta"]
    if datos:  # un solo «Falta: a, b y c.» y no ocho «Falta:» seguidos
        partes.append(P["frases_fijas"]["falta"].format(datos=_lista(datos)))
    partes += [f["msg"] + "." for f in s["faltan"] if f["tipo"] != "falta"]
    if s["aprox"] and s["frases"]:
        partes.append(P["notas"]["aprox"])
    return " ".join(partes)


def _mejoras(clave: str, color: str, ev: dict, R: dict, P: dict) -> list[str]:
    K, ctx, M = R["cortes"], contexto(R), P["mejora"]
    f = lambda t: t.format(**ctx)  # noqa: E731
    if clave == "caja":
        return [f(M["caja"][color])]
    if clave == "margen":
        out = []
        peso = ev["calc"]["peso"]
        if color == "rojo":
            if ev["meses_u"] is not None and ev["meses_u"] <= K["margen_rojo_meses"]:
                out.append(f(M["margen_meses"]["rojo"]))
            if peso is not None and peso * 100 > K["margen_rojo_peso_pct"]:
                out.append(f(M["margen_peso"]["rojo"]))
        else:
            if ev["meses_u"] is not None and ev["meses_u"] < K["margen_verde_meses"]:
                out.append(f(M["margen_meses"]["amarillo"]))
            if peso is not None and peso * 100 > K["margen_verde_peso_pct"]:
                out.append(f(M["margen_peso"]["amarillo"]))
        return out
    if clave == "procesos":
        return [f(M["procesos"][color])]
    out = []
    if color == "rojo":
        if ev["conteo"] == "no":
            out.append(f(M["inventario_conteo"]["rojo"]))
        if ev["dif"] is not None and ev["dif"] > K["inventario_rojo_pct"]:
            out.append(f(M["inventario_dif"]["rojo"]))
    else:
        out.append(f(M["inventario_dif"]["amarillo"]))
    return out


def clave_oferta(ev: dict, R: dict | None = None) -> str:
    """La oferta atada a lo que encontró el diagnóstico: procesos o inventario si esa es la señal más urgente."""
    return ev["urgente"] if ev["urgente"] in ("procesos", "inventario") else "general"


def _frase_revisar(ev: dict) -> str:
    sin = [ev["senales"][k] for k in ev["faltan_senales"]]
    if not sin:
        return ""
    por_falta = [s["nombre"] for s in sin if all(f["tipo"] == "falta" for f in s["faltan"])]
    por_cifra = [s["nombre"] for s in sin if any(f["tipo"] != "falta" for f in s["faltan"])]
    partes = []
    if por_falta:
        partes.append(P_FR["revisar_uno"].format(senales=_lista(por_falta)) if len(por_falta) == 1
                      else P_FR["revisar_varios"].format(senales=_lista(por_falta)))
    if por_cifra:
        partes.append(P_FR["confirma_cifra"].format(senales=_lista(por_cifra)))
    return " ".join(partes)


def margen_rojo_por_la_nueva(ev: dict, K: dict) -> bool:
    """Utilidad en rojo por lo que la nueva necesita vender, no por los meses de la actual."""
    peso, meses = ev["calc"]["peso"], ev["meses_u"]
    return (ev["urgente"] == "margen" and ev["senales"]["margen"]["color"] == "rojo" and peso is not None
            and peso * 100 > K["margen_rojo_peso_pct"] and not (meses is not None and meses <= K["margen_rojo_meses"]))


def frases_del_script(e: dict, ev: dict, R: dict, P: dict) -> dict:
    """Notas, veredicto, primer paso y cierre, con sus cifras y juicios, desde las plantillas."""
    cliente = e.get("ya_es_cliente") is True
    sen, urg, ctx = ev["senales"], ev["urgente"], contexto(R)
    notas = {k: _nota(s, P) for k, s in sen.items()}
    veredicto = cierre = primer = None
    F = P["frases_fijas"]
    if ev["general"] != "no_se_puede_evaluar":
        if urg:
            partes = [F["veredicto_urgente"].format(senal=sen[urg]["nombre"], color=sen[urg]["color"])]
            otras = [x["nombre"] for c, x in sen.items() if c != urg and x["color"] in ("amarillo", "rojo")]
            if otras:
                partes.append(F["veredicto_otras"].format(senales=_lista(otras)))
        else:
            partes = [F["veredicto_verde"]]
        if ev["replantear"] and ev["general"] != "rojo":  # el título no puede decir «abre» con un riesgo de «replantea»
            partes.append(F["veredicto_replantear_" + ev["replantear"]].format(**ctx))
        rev = _frase_revisar(ev)
        if rev:
            partes.append(rev)
        veredicto = " ".join(partes)
        if urg:
            s = sen[urg]
            mej = _mejoras(urg, s["color"], ev, R, P)
            K = R["cortes"]
            meta = "amarillo" if s["color"] == "rojo" else "verde"
            if (urg == "inventario" and ev["conteo"] == "no" and ev["dif"] is not None  # contar es lo único que falta: lo deja en verde
                    and ev["dif"] <= K["inventario_verde_pct"]):
                meta = "verde"
            cierre = F["cierre"].format(color=meta, senal=s["nombre"],
                                        cambios=_lista(mej), cola=P["colas"][urg])
            if s["faltan"]:
                cierre += " " + F["cierre_datos"].format(datos=_lista([f["dato"] for f in s["faltan"]]))
            meses_mal = ev["meses_u"] is not None and ev["meses_u"] < K["margen_verde_meses"]
            if ev["caso"] == "amarillo_plan" and not ev["replantear"]:
                # 60 días no cambian 6 meses: con la utilidad pendiente por los meses, el plan es cuidar los meses que vienen
                peso_pend = urg == "margen" and not meses_mal and ev["calc"]["peso"] is not None and ev["calc"]["peso"] * 100 > K["margen_verde_peso_pct"]
                cierre += " " + F["cierre_plan_meses" if urg == "margen" and meses_mal else "cierre_plan_peso" if peso_pend else "cierre_plan"].format(**ctx)
            elif ev["caso"] == "amarillo_plan":  # hay que replantear: no se abre con un plan de 60 días
                cierre += " " + P["cierre_replantear"]
            primer = P["paso_cliente"][urg] if cliente else P["paso"][urg]
            if urg == "inventario" and not cliente and (ev["dif"] is None or ev["dif"] <= K["inventario_verde_pct"]):
                primer = P["paso"]["inventario_solo_conteo"]  # sin diferencia que bajar: solo falta contar
            if urg == "margen":  # el paso depende de la causa: los meses o el peso de la venta mínima
                pesos = ev["calc"]["peso"]
                peso_mal = pesos is not None and pesos * 100 > K["margen_verde_peso_pct"]
                rojo_nueva = margen_rojo_por_la_nueva(ev, K)  # el rojo es de la nueva: su paso va primero
                pasos = P["paso_cliente"] if cliente else P["paso"]
                partes_paso = []
                if meses_mal and not rojo_nueva:
                    partes_paso.append(pasos["margen_meses"].format(**ctx))
                if peso_mal:
                    partes_paso.append(pasos["margen_peso_despues" if partes_paso else "margen_peso"].format(**ctx))
                if meses_mal and rojo_nueva:
                    partes_paso.append(pasos["margen_meses_despues"].format(**ctx))
                if partes_paso:
                    primer = " ".join(partes_paso)
        elif ev["replantear"]:  # las cuatro en verde, pero la inversión no vuelve: el paso es repensar la apertura
            cierre = P["cierre_replantear"]
            primer = P["paso_replantear"]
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


def primer_paso_sin_veredicto(ev: dict, P: dict) -> str:
    """Un renglón por señal sin dato: qué anotar. Lo escribe el script, no la IA. Un dato que dos señales piden sale una vez."""
    F = P["frases_fijas"]
    lineas, vistos, mixto = [], set(), False
    for k in ev["faltan_senales"]:
        s = ev["senales"][k]
        nuevos = [f for f in s["faltan"] if f["q"] not in vistos]
        vistos.update(f["q"] for f in s["faltan"])
        mixto = mixto or any(f["tipo"] != "falta" for f in s["faltan"])
        if nuevos:
            lineas.append(f"{s['nombre']}: " + " ".join(f["como"][:1].upper() + f["como"][1:] for f in nuevos))
    intro = F["sin_datos_intro_mixto"] if mixto else F["sin_datos_intro"]
    return intro + "\n" + "\n".join(lineas) + "\n" + F["cierre_sin_veredicto"]


def filas_numeros(ev: dict, R: dict, P: dict) -> list[dict]:
    """Las cuentas del primer año: plata necesaria, venta mínima por día y meses para recuperar."""
    c, S, F = ev["calc"], R["supuestos"], P["filas"]
    F_ = P["frases_fijas"]
    ctx = contexto(R)
    falta = {"valor": None, "requerido": False}
    A = c["ap"]  # qué cifras vienen de algo aproximado: salen «cerca de»
    nec = ({"etiqueta": F["nec"], "valor": cerca(fmt_bs(c["nec"]), A["nec"]), "requerido": False,
            "nota": F["nec_nota"].format(inv=cerca(fmt_bs(c["inv_total"]), A["inv"]), fijos=cerca(fmt_bs(c["fijos"]), A["fijos"]), **ctx)}
           if c["nec"] is not None else {"etiqueta": F["nec"], "nota": F_["nec_falta"], **falta})
    dia = ({"etiqueta": F["dia"], "valor": cerca(fmt(c["dia"], "Bs", arriba=True), A["pe"]), "requerido": False,
            "nota": F["dia_nota"].format(pe=cerca(fmt(c["pe"], "Bs"), A["pe"]), fijos=cerca(fmt_bs(c["fijos"]), A["fijos"]),
                                         mb=cerca(fmt(c["mb"] * 100, "%"), A["mb"]), **ctx)}
           if c["dia"] is not None else {"etiqueta": F["dia"], "nota": F_["dia_falta"], **falta})
    if ev["flujo"] is None:
        rec = {"etiqueta": F["rec"], "nota": F_["rec_falta"], **falta}
    elif ev["flujo"]["meses"] is None:
        rec = {"etiqueta": F["rec"], "valor": F["rec_nunca"], "nota": F["rec_nota_nunca"], "requerido": False}
    else:
        m = ev["flujo"]["meses"]
        valor = F["rec_valor_uno"] if m == 1 else F["rec_valor_tope"].format(**ctx) if m > R["supuestos"]["recuperar_tope"] else F["rec_valor"].format(n=cerca(f"{m:,}".replace(",", "."), A["flujo"]))
        rec = {"etiqueta": F["rec"], "valor": valor, "requerido": False,
               "nota": F["rec_nota"].format(**ctx)}
    if ev["flujo"] is not None and ev["flujo"]["meses"] == 0:  # inversión 0: no hay nada que recuperar
        rec = {"etiqueta": F["rec"], "nota": F["rec_cero"], **falta}
    if ev["general"] == "no_se_puede_evaluar" and rec.get("valor"):  # sin veredicto, una cifra de la cuenta no es una conclusión
        rec["nota"] = F["rec_sin_veredicto"] + rec["nota"]
    return [nec, dia, rec]


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA al JSON del molde. Las cuentas, los colores y TODO el texto son del script."""
    if not isinstance(e, dict):
        raise SystemExit("El JSON del diagnóstico es un objeto.")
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
        clave_t = ev["caso"] + "_replantear" if ev["replantear"] and ev["caso"] in ("verde", "amarillo_plan") else ev["caso"]
        titulo = P["titulos"][clave_t].format(**contexto(R))
        v = {"semaforo": general, "titulo": titulo, "texto": fr["veredicto"]}
    else:
        v = {"semaforo": general, "titulo": P["frases_fijas"]["sin_veredicto_titulo"], "texto": P["frases_fijas"]["sin_veredicto_texto"]}
    partes = []
    if ev["urgente"]:
        area = ev["urgente"]
        if area == "margen" and ((ev["meses_u"] is not None and ev["meses_u"] >= R["cortes"]["margen_verde_meses"])
                                 or margen_rojo_por_la_nueva(ev, R["cortes"])):
            area = "margen_actual_bien"  # el rojo o lo pendiente es de la nueva: no hace falta mandar a revisar la actual
        sig = siguiente_diagnostico(area)
        if sig:
            partes.append(sig)
    partes += ev["riesgos"]
    if con_veredicto:
        partes += ev["avisos"]
    if partes:
        v["detalle"] = "\n".join(partes)
    numeros = []
    for clave, s in ev["senales"].items():
        nota = fr["notas"][clave]
        if s["color"]:
            numeros.append({"etiqueta": s["nombre"], "valor": NOMBRE_COLOR[s["color"]], "nota": nota, "requerido": False})
        else:
            numeros.append({"etiqueta": s["nombre"], "valor": None, "requerido": False, "nota": nota})
    numeros += filas_numeros(ev, R, P)
    if ev["avisos"] and not con_veredicto:  # sin veredicto el molde no muestra el detalle: los avisos van en la sección 2
        numeros.append({"etiqueta": P["frases_fijas"]["avisos_etiqueta"], "valor": None, "requerido": False, "nota": " ".join(a.removeprefix("Revisar: ")[:1].upper() + a.removeprefix("Revisar: ")[1:] for a in ev["avisos"])})
    primer = fr["primer_paso"] if con_veredicto else primer_paso_sin_veredicto(ev, P)
    cierre = fr["cierre"] if con_veredicto else None
    if cierre and e.get("ya_es_cliente") is True:  # sin oferta, el cierre va en el mismo párrafo: la página no queda casi vacía
        primer, cierre = primer + " " + cierre, None
    secciones = dict(SECCIONES)
    if not con_veredicto:
        secciones["primer_paso"] = "4. Tus primeros pasos"
    return _nbsp({
        "skill": SKILL,
        "titulo_skill": TITULO,
        "canal": e.get("canal") or "claude",
        "pagado": e.get("ya_es_cliente") is True,  # a quien ya es cliente no se le ofrece nada (docs/upselling.md)
        "negocio": nombre_valido(e.get("negocio"), e.get("nombre_confirmado")),
        "fecha": f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}",
        "decision": {"pregunta": TITULO, "resumen": resumen_del_script(e)},
        "secciones": secciones, "ocultar_pregunta": True, "falta_neutro": True, "leyenda": P["frases_fijas"]["leyenda_replantear" if con_veredicto and ev["replantear"] and ev["caso"] in ("verde", "amarillo_plan") else "leyenda"].format(**contexto(R)) if con_veredicto else P["frases_fijas"]["leyenda_sin_veredicto"],
        "valor_semaforo": True,
        "numeros": numeros,
        "veredicto": v,
        "primer_paso": primer,
        "cierre": cierre,
        "oferta": leer_ofertas().get(clave_oferta(ev, R), {}),
        "juntar_final": True, "titulos_con_texto": True, "formato_listas": True, "compacto": True,
    })


def _nbsp(x):
    """Un «%» nunca queda solo en otra línea: el espacio antes de él no corta."""
    if isinstance(x, str):
        return x.replace(" %", "\u00a0%")
    if isinstance(x, list):
        return [_nbsp(i) for i in x]
    if isinstance(x, dict):
        return {k: (v if k == "canal" else _nbsp(v)) for k, v in x.items()}
    return x


def texto(datos: dict, molde) -> str:
    """La versión en texto, mismo orden que el PDF (references/entrega.md)."""
    d = molde.normalizar(datos)
    sem = d["veredicto"]["semaforo"]
    out = [TITULO.upper(), f"Diagnóstico gratis de {molde.MARCA}" if not datos.get("pagado") else molde.MARCA, "",
           SECCIONES["decision"], d["decision"]["resumen"], "", SECCIONES["numeros"]]
    for n in d["numeros"]:
        out.append(f"- {n['etiqueta']}: {n['valor']}" + (f" ({n['nota']})" if n["nota"] else ""))
    out += ["", "3. El veredicto", f"{molde.SEMAFOROS[sem][0].upper()}: {d['veredicto']['titulo']}",
            d["veredicto"]["texto"], f"({datos['leyenda']})"]
    if d["veredicto"].get("detalle"):
        out += ["", d["veredicto"]["detalle"]]
    out += ["", (datos.get("secciones") or {}).get("primer_paso", "4. Tu primer paso"), d["primer_paso"]]
    if d["con_veredicto"] and d["cierre"]:
        out.append(d["cierre"])
    if d["con_veredicto"] and not datos.get("pagado"):
        of = d["oferta"]
        out += ["", "5. Para llevarlo más lejos", of.get("titulo", ""), of.get("texto", ""),
                "Agenda tu demo gratuita: " + molde.url_agenda(datos["canal"], datos["skill"]).replace("utm_medium=skill-pdf", "utm_medium=skill-texto")]
    out += ["", molde.PIE_POR_DEFECTO["texto"]]
    return "\n".join(out) + "\n"


def _f(x):
    return None if x is None else float(x)


def calcular_resumen(ev: dict) -> dict:
    c, fl = ev["calc"], ev["flujo"]
    return {
        "veredicto": ev["general"], "caso": ev["caso"],
        "senal_mas_urgente": ev["senales"][ev["urgente"]]["nombre"] if ev["urgente"] else None,
        "oferta": clave_oferta(ev),
        "senales": {s["nombre"]: {"color": s["color"] or "no se puede evaluar", "nota": " ".join(s["frases"]),
                                  "falta": [f["msg"] for f in s["faltan"]]} for s in ev["senales"].values()},
        "cuentas": {"inversion_total": _f(c["inv_total"]), "caja_libre": _f(c["libre"]), "caja_necesaria": _f(c["nec"]),
                    "cobertura": _f(c["cob"]), "punto_equilibrio_mes": _f(c["pe"]), "peso_vs_actual": _f(c["peso"]),
                    "venta_minima_dia": _f(c["dia"]),
                    "max_necesidad_plan": _f(fl["max_plan"]) if fl else None,
                    "max_necesidad_flojo": _f(fl["max_flojo"]) if fl else None,
                    "caja_cubre_flojo": (c["libre"] >= fl["max_flojo"]) if fl and c["libre"] is not None else None,
                    "meses_recuperar": (fl["meses"] if fl["meses"] is not None else "no se recupera") if fl else None},
        "riesgos": ev["riesgos"], "avisos": ev["avisos"]}


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    ruta = Path(argv[0])
    entrada = json.loads(ruta.read_text(encoding="utf-8"))
    if not isinstance(entrada, dict):
        sys.exit("El JSON del diagnóstico es un objeto {...}, no una lista ni un texto (references/entrega.md).")
    if "--calcular" in argv:  # antes del PDF: los colores y las cuentas
        fallas = revisar_textos(entrada)
        if fallas:
            raise SystemExit("\n".join(fallas))
        ev = evaluar(entrada, leer_reglas())
        print(json.dumps(calcular_resumen(ev), ensure_ascii=False, indent=2))
        print("Perfil que saldrá en el PDF:", json.dumps({**perfil_del_dueno(entrada), "negocio": nombre_valido(entrada.get("negocio"), entrada.get("nombre_confirmado"))},
                                                         ensure_ascii=False))
        for a in avisos_de_perfil(entrada):
            print("AVISO:", a)
        return
    molde = cargar_molde()
    datos = armar_datos(entrada)
    for a in avisos_de_perfil(entrada):
        print("AVISO:", a, file=sys.stderr)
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
