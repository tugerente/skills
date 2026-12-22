#!/usr/bin/env python3
"""La cuenta y el color del Consejo de asesores. La IA no calcula: manda las cifras que dijo el dueño, cada una con su
texto, y este script las lee con el lector único (cifras.py), hace la cuenta con valores exactos y devuelve un JSON con
cada cifra ya escrita, el color, qué falta y qué hay que repreguntar. Sin PDF: el resultado se conversa en el chat.

Uso:  python3 calcular.py consejo.json        (o: uv run calcular.py consejo.json)
      python3 calcular.py -                    (el JSON por la entrada estándar)

Entrada (references/reglas.md):
  {"tema": "mudanza", "ya_es_cliente": false,
   "en_juego": {"numero": 25000, "texto": "unos Bs 25.000"},
   "cifras": {"alquiler_nuevo": {"numero": 7000, "texto": "Bs 7.000 al mes"},
              "ventas_mes": {"numero": 40000, "texto": "unos Bs 40.000 al mes"}},
   "al_menos": []}

Reglas que este script cuida (TELOS.md):
- El color se decide con la cifra exacta (Fraction), sin redondear; la cifra que se muestra lleva los decimales que hagan
  falta para quedar del mismo lado del límite que el color.
- Una cifra que el lector no lee sin duda no se usa: va en «repreguntar», y el mensaje nunca propone un valor.
- Un dato que falta no es cero: sin lo necesario, el color es «no_se_puede_evaluar» y no hay oferta.
- Los límites son los aprobados (docs/umbrales-consejo.md, 2026-12-19); no se cambian aquí.
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent
SKILL = "consejo-de-asesores"
AGENDA = ("https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web"
          f"?utm_source=claude&utm_medium=skill-chat&utm_campaign=skills-{SKILL}")


def cargar_cifras():
    """El lector único: junto al molde en el paquete instalado (scripts/molde/cifras.py), o en comun/ del repo."""
    sys.dont_write_bytecode = True
    for c in [AQUI / "molde" / "cifras.py", AQUI / "cifras.py"] + [p / "comun" / "cifras.py" for p in AQUI.parents]:
        if c.exists():
            spec = importlib.util.spec_from_file_location("cifras", c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules["cifras"] = mod
            spec.loader.exec_module(mod)
            return mod
    sys.exit("No encuentro el lector de cifras (cifras.py).")


C = cargar_cifras()

# --- Límites del semáforo (aprobados por tuGerente el 2026-12-19, docs/umbrales-consejo.md) --------------------------------
U = {
    "precios": {"amarillo_desde_fraccion_del_margen": Fraction(3, 4)},
    "sucursal": {"verde_desde_veces": 2, "amarillo_desde_veces": 1},
    "contratar": {"verde_desde_veces": 2, "amarillo_desde_veces": 1},
    "credito": {"verde_hasta_meses": 1, "amarillo_hasta_meses": 3},
    "compra": {"verde_desde_pct": 100, "amarillo_desde_pct": 50},
    "proveedor": {"ahorro_minimo_pct": 3},
    "cerrar_producto": {"verde_menos_de_pct": 3, "amarillo_hasta_pct": 10},
    "pedido": {"verde_desde_pct": 15},
    "mudanza": {"verde_hasta_pct": 10, "amarillo_hasta_pct": 15},
    "prestamo": {"verde_hasta_pct": 50, "amarillo_hasta_pct": 80},
    "otro": {"verde_hasta_meses": 3, "amarillo_hasta_meses": 6},
}

# --- Las cifras de cada tema: clave → (etiqueta, tipo, obligatoria). Tipo: bs_mes, bs, pct, dias, cantidad ----------
ENTRADAS = {
    "precios": {"subida_costo_pct": ("Cuánto subió tu costo", "pct", True),
                "margen_pct": ("Cuánto te queda de cada venta hoy", "pct", True),
                "subida_precio_pct": ("Cuánto quieres subir tu precio", "pct", True)},
    "sucursal": {"gasto_mensual_nuevo": ("Gastos fijos de la nueva al mes", "bs_mes", True),
                 "libre_mes": ("Lo que te queda libre al mes", "bs_mes", True)},
    "contratar": {"costo_mensual": ("Lo que te costaría al mes", "bs_mes", True),
                  "libre_mes": ("Lo que te queda libre al mes", "bs_mes", True)},
    "credito": {"monto_credito": ("Crédito que darías", "bs", True),
                "libre_mes": ("Lo que te queda libre al mes", "bs_mes", True)},
    "compra": {"monto_compra": ("Lo que costaría la compra", "bs", True),
               "plata_disponible": ("Plata disponible para la compra", "bs", True)},
    "proveedor": {"ahorro_pct": ("Cuánto más barato es el nuevo", "pct", True),
                  "dias_pago_actual": ("Días para pagar al de ahora", "dias", True),
                  "dias_pago_nuevo": ("Días para pagar al nuevo", "dias", True),
                  "compra_mes": ("Lo que le compras al mes", "bs_mes", False)},
    "cerrar_producto": {"ventas_producto_mes": ("Ventas de ese producto al mes", "bs_mes", True),
                        "ventas_total_mes": ("Ventas totales al mes", "bs_mes", True)},
    "pedido": {"precio_pedido": ("Precio del pedido por unidad", "bs", True),
               "costo_unidad": ("Lo que te cuesta cada unidad", "bs", True),
               "cantidad": ("Cantidad del pedido", "cantidad", False)},
    "mudanza": {"alquiler_nuevo": ("Alquiler del local nuevo al mes", "bs_mes", True),
                "ventas_mes": ("Lo que vendes al mes hoy", "bs_mes", True)},
    "prestamo": {"cuota_mes": ("Cuota del préstamo al mes", "bs_mes", True),
                 "libre_mes": ("Lo que te queda libre al mes", "bs_mes", True)},
    "otro": {"monto": ("La plata en juego", "bs", True),
             "libre_mes": ("Lo que te queda libre al mes", "bs_mes", True)},
}
# Donde más es peor: una parte de la cifra («al menos») ya puede probar un rojo, nunca otro color.
MAS_ES_PEOR = {"gasto_mensual_nuevo", "costo_mensual", "monto_credito", "monto_compra", "subida_costo_pct",
               "costo_unidad", "alquiler_nuevo", "cuota_mes", "monto"}
TITULOS = {
    "verde": "Tus números te dan la razón",
    "amarillo": "Se puede, con algo que vigilar",
    "rojo": "Así como está, tus números dicen que no",
    "no_se_puede_evaluar": "Todavía no se puede evaluar",
}
QUE_QUIERE_DECIR = {
    "verde": "Con tus propias cifras, la decisión se sostiene.",
    "amarillo": "Se puede, pero con poco espacio: hay algo que vigilar.",
    "rojo": "Así como está planteada, tus cifras dicen que no. La mesa puede decir qué tendría que cambiar.",
    "no_se_puede_evaluar": "Falta una cifra para hacer la cuenta: sin ella no hay color ni veredicto.",
}
PERIODOS = {"mes": "al mes", "ano": "al año", "semana": "a la semana", "dia": "al día", "quincena": "a la quincena",
            "trimestre": "al trimestre"}


# --- Lectura de cada cifra ------------------------------------------------------------------------------------------
def _lector(tipo: str):
    if tipo == "bs_mes":
        return C.leer_monto, {"moneda": "bs", "periodo": "mes"}
    if tipo == "bs":
        return C.leer_monto, {"moneda": "bs"}
    if tipo == "pct":
        return C.leer_porcentaje, {}
    if tipo == "dias":
        return C.leer_plazo, {"unidad": "dias"}
    return C.leer_cantidad, {}


UNIDAD_DEL_CAMPO = {"bs_mes": "bolivianos al mes", "bs": "bolivianos", "pct": "porcentaje", "dias": "días",
                    "cantidad": "unidades"}


def _aviso(L, etiqueta: str, tipo: str) -> dict:
    """Qué hacer con una cifra que no se lee sin duda. Nunca dice qué cifra leyó ni propone una."""
    e = L.estado
    if e == "no_coincide":
        return {"hacer": "corregir", "por_que": "El número no es el que dice el texto. Pon en `numero` la cifra de "
                "`texto`, sin separadores; si no sabes cuál es, repregunta."}
    if e == "sin_texto":
        return {"hacer": "corregir", "por_que": "Falta `texto`: lo que dijo el dueño, tal cual, con su unidad."}
    if e == "otra_unidad":
        return {"hacer": "repreguntar", "por_que": f"Lo dijo en otra unidad, moneda o período. Este campo va en "
                f"{UNIDAD_DEL_CAMPO[tipo]}: no lo conviertas, pregúntale «{etiqueta}» en {UNIDAD_DEL_CAMPO[tipo]}."}
    return {"hacer": "repreguntar", "por_que": "No se lee sin duda. Si en `texto` pusiste más que la cifra, deja solo el "
            "pedazo con la cifra y su unidad, tal como lo dijo, y corre otra vez. Si ya era solo la cifra, pregúntale "
            f"«{etiqueta}» de nuevo, sin proponerle una cifra."}


def _como_se_escribe(L, tipo: str, prefijo: str = "") -> str:
    fmt = {"bs_mes": C.fmt_bs, "bs": C.fmt_bs, "pct": C.fmt_pct, "dias": lambda v: _dias(v),
           "cantidad": C.fmt_numero}[tipo]
    s = prefijo + fmt(L.valor)
    if tipo == "bs_mes":
        s += " al mes"
    return ("cerca de " + s) if L.aproximado else s


def _dias(v) -> str:
    v = Fraction(v)
    if v == 0:
        return "al contado"
    return C.fmt_numero(v) + (" día" if v == 1 else " días")


def leer_cifra(clave: str, obj, etiqueta: str, tipo: str):
    """(Lectura o None, aviso o None). None sin aviso = la cifra falta (no la dijo o dijo «no sé»)."""
    if obj is None:
        return None, None
    if not isinstance(obj, dict) or set(obj) - {"numero", "texto"} or not isinstance(obj.get("texto"), (str, type(None))):
        return None, {"hacer": "corregir", "por_que": "Cada cifra va como {\"numero\": …, \"texto\": \"…\"} (texto entre comillas), sin otras claves."}
    lector, kw = _lector(tipo)
    L = C.cotejar(obj.get("numero"), obj.get("texto"), lector=lector, **kw)
    if L.estado == "falta":
        return None, None
    if not L.se_lee:
        return None, _aviso(L, etiqueta, tipo)
    if tipo == "pct" and clave in ("subida_costo_pct", "subida_precio_pct") and L.direccion == "baja":
        return None, {"hacer": "repreguntar", "por_que": f"Dijo que bajó, y este campo es cuánto sube. Pregúntale «{etiqueta}»."}
    if tipo == "pct" and clave == "margen_pct" and L.base == "costo":
        return None, {"hacer": "repreguntar", "por_que": "Dijo un porcentaje sobre el costo, y este campo es cuánto te queda "
                      "de cada venta (sobre lo que cobras). Pregúntale cuánto le queda de cada venta, sin convertirlo tú."}
    if L.valor < 0:
        return None, {"hacer": "repreguntar", "por_que": f"Una cifra negativa no va aquí. Pregúntale «{etiqueta}»."}
    return L, None


def leer_en_juego(obj):
    """La plata en juego: un monto en bolivianos con cualquier período («al mes», «al año») o sin período."""
    if obj is None:
        return None, None
    if not isinstance(obj, dict) or set(obj) - {"numero", "texto"} or not isinstance(obj.get("texto"), (str, type(None))):
        return None, {"hacer": "corregir", "por_que": "`en_juego` va como {\"numero\": …, \"texto\": \"…\"}, sin otras claves."}
    ultimo = None
    for per in (None, "mes", "ano", "semana", "dia", "quincena", "trimestre"):
        L = C.cotejar(obj.get("numero"), obj.get("texto"), lector=C.leer_monto, moneda="bs", periodo=per)
        if L.estado == "falta":
            return None, None
        if L.se_lee and L.valor >= 0:
            s = C.fmt_bs(L.valor) + (" " + PERIODOS[L.periodo] if per and L.periodo in PERIODOS else "")
            return ("cerca de " + s) if L.aproximado else s, None
        ultimo = L
        if L.estado != "otra_unidad":
            break
    return None, _aviso(ultimo, "¿Cuánta plata está en juego?", "bs")


# --- La cifra calculada, del mismo lado del límite que el color ----------------------------------------------------
def _redondear(x: Fraction, d: int, modo: str = "medio") -> Fraction:
    q = x * 10 ** d
    if modo == "abajo":
        n = q.numerator // q.denominator
    elif modo == "arriba":
        n = -((-q.numerator) // q.denominator)
    else:
        n = (q.numerator * 2 + q.denominator) // (q.denominator * 2)
    return Fraction(n, 10 ** d)


def mostrar(x: Fraction, clase) -> Fraction:
    """El valor que se escribe: un decimal si ya queda del mismo lado del límite; si no, más decimales."""
    objetivo = clase(x)
    for d in range(1, 7):
        r = _redondear(x, d)
        if clase(r) == objetivo:
            return r
    for modo in ("abajo", "arriba"):
        r = _redondear(x, 6, modo)
        if clase(r) == objetivo:
            return r
    return x


def _num(v: Fraction) -> str:
    return C.fmt_numero(v)


def _pct(v: Fraction) -> str:
    return _num(v) + " %"


def _veces(v: Fraction) -> str:
    return _num(v) + (" vez" if v == 1 else " veces")


def _meses(v: Fraction) -> str:
    return _num(v) + (" mes" if v == 1 else " meses")


def _bs(v: Fraction) -> str:
    return C.fmt_bs(_redondear(v, 2) if (v * 100).denominator != 1 else v)


# --- La cuenta ------------------------------------------------------------------------------------------------------
def calcular(e: dict) -> dict:
    tema = e.get("tema")
    if tema not in ENTRADAS:
        return {"estado": "corregir", "avisos": [{"clave": "tema", "hacer": "corregir",
                "por_que": "`tema` tiene que ser uno de: " + ", ".join(ENTRADAS) + "."}]}
    sobran = set(e) - {"tema", "ya_es_cliente", "en_juego", "cifras", "al_menos"}
    cifras_in = {} if e.get("cifras") is None else e.get("cifras")
    sobran |= {f"cifras.{k}" for k in cifras_in if k not in ENTRADAS[tema]} if isinstance(cifras_in, dict) else {"cifras"}
    al_menos = [] if e.get("al_menos") is None else e.get("al_menos")
    if not isinstance(al_menos, list) or any(k not in ENTRADAS[tema] for k in al_menos):
        sobran.add("al_menos")
    if sobran or not isinstance(e.get("ya_es_cliente", False), (bool, type(None))):
        return {"estado": "corregir", "avisos": [{"clave": ", ".join(sorted(sobran)) or "ya_es_cliente", "hacer": "corregir",
                "por_que": "Solo van las claves de references/reglas.md para este tema; `ya_es_cliente` es true o false."}]}

    avisos, dijiste, faltan, L = [], [], [], {}
    en_juego, av = leer_en_juego(e.get("en_juego"))
    if av:
        avisos.append({"clave": "en_juego", **av})
    elif en_juego is None:
        faltan.append("La plata en juego")
    else:
        dijiste.append({"clave": "en_juego", "etiqueta": "La plata en juego", "dice": en_juego})
    parciales = set()
    for k, (et, tipo, oblig) in ENTRADAS[tema].items():
        lec, av = leer_cifra(k, cifras_in.get(k), et, tipo)
        if av:
            avisos.append({"clave": k, "etiqueta": et, **av})
            continue
        if lec is None:
            if oblig:
                faltan.append(et)
            continue
        L[k] = lec
        parcial = k in al_menos
        if parcial:
            parciales.add(k)
        dijiste.append({"clave": k, "etiqueta": et, "dice": _como_se_escribe(lec, tipo, "al menos " if parcial else "")})

    if avisos:
        hacer = "corregir" if any(a["hacer"] == "corregir" for a in avisos) else "repreguntar"
        return {"estado": hacer, "tema": tema, "avisos": avisos,
                "nota": "No hay color hasta que esto se resuelva. No le propongas una cifra al dueño."}

    color, cuenta, por_que = None, [], None
    aprox = any(l.aproximado for l in L.values())
    cerca = "cerca de " if aprox else ""
    obligatorias_ok = all(k in L for k, (_, _, o) in ENTRADAS[tema].items() if o)
    if obligatorias_ok:
        try:
            color, cuenta, por_que = _cuenta(tema, {k: l.valor for k, l in L.items()}, cerca, dijiste, parciales)
        except ZeroDivisionError:
            faltan.append("Una cifra distinta de cero (con cero no se puede dividir)")
            color = None
    if color and parciales and not (color == "rojo" and parciales <= MAS_ES_PEOR):
        faltan.append("El total de " + ", ".join(ENTRADAS[tema][k][0].lower() for k in sorted(parciales)))
        color, cuenta, por_que = None, [], None
    if faltan:
        color, cuenta, por_que = None, [], None
    color = color or "no_se_puede_evaluar"
    oferta = None
    if color != "no_se_puede_evaluar" and e.get("ya_es_cliente") is not True:
        of = leer_ofertas().get(tema)
        if of:
            oferta = {**of, "agenda": AGENDA}
    return {
        "estado": "listo",
        "tema": tema,
        "color": color,
        "titulo": TITULOS[color],
        "que_quiere_decir": QUE_QUIERE_DECIR[color],
        "por_que": por_que,
        "lo_que_dijiste": dijiste,
        "la_cuenta": cuenta,
        "faltan": faltan,
        "oferta": oferta,
    }


def _d(dijiste: list, k: str) -> str:
    return next(x["dice"] for x in dijiste if x["clave"] == k)


def _cuenta(tema: str, c: dict, cerca: str, dj: list, parciales: set):
    u = U[tema]
    def fila(et, s):
        return {"etiqueta": et, "dice": s}

    if tema == "precios":
        m, cc, p = c["margen_pct"] / 100, c["subida_costo_pct"] / 100, c["subida_precio_pct"] / 100
        nuevo = 100 * (1 - (1 - m) * (1 + cc) / (1 + p))
        clase = lambda v: "verde" if p >= cc else ("amarillo" if v >= u["amarillo_desde_fraccion_del_margen"] * m * 100 else "rojo")
        col = clase(nuevo)
        s = cerca + _pct(mostrar(nuevo, clase))
        base = (f"Subes {_d(dj, 'subida_precio_pct')} y tu costo subió {_d(dj, 'subida_costo_pct')}: te quedaría {s} de "
                f"cada venta, contra {_d(dj, 'margen_pct')} de hoy.")
        extra = {"verde": " Subes tanto o más de lo que subió tu costo.",
                 "amarillo": " Te queda menos que hoy, pero todavía cerca de lo de hoy.",
                 "rojo": " Te queda bastante menos que hoy."}[col]
        return col, [fila("Lo que te quedaría de cada venta después de subir", s)], base + extra

    if tema in ("sucursal", "contratar"):
        kg = "gasto_mensual_nuevo" if tema == "sucursal" else "costo_mensual"
        veces = c["libre_mes"] / c[kg]
        clase = lambda v: "verde" if v >= u["verde_desde_veces"] else ("amarillo" if v >= u["amarillo_desde_veces"] else "rojo")
        col = clase(veces)
        que = "los gastos fijos de la nueva" if tema == "sucursal" else "lo que te costaría la persona"
        if kg in parciales:  # con una parte del gasto, las veces son un tope: como mucho
            s = "como mucho " + _veces(mostrar(veces, clase))
            por = (f"Solo con {_d(dj, kg).replace('al menos ', '')} de {que}, lo que te queda libre ({_d(dj, 'libre_mes')}) lo cubre {s}: "
                   "ya no alcanza a cubrirlo.")
            return col, [fila("Lo que te queda libre cubre el gasto nuevo", s)], por
        s = cerca + _veces(mostrar(veces, clase))
        extra = {"verde": "Lo cubre con holgura.", "amarillo": "Alcanza, pero justo.", "rojo": "No alcanza a cubrirlo."}[col]
        por = f"Lo que te queda libre ({_d(dj, 'libre_mes')}) cubre {s} {que} ({_d(dj, kg)}). {extra}"
        return col, [fila("Lo que te queda libre cubre el gasto nuevo", s)], por

    if tema in ("credito", "otro"):
        km = "monto_credito" if tema == "credito" else "monto"
        meses = c[km] / c["libre_mes"]
        clase = lambda v: "verde" if v <= u["verde_hasta_meses"] else ("amarillo" if v <= u["amarillo_hasta_meses"] else "rojo")
        col = clase(meses)
        pref = "al menos " if km in parciales else ""
        s = (pref or cerca) + _meses(mostrar(meses, clase))
        que = "El crédito" if tema == "credito" else "La plata en juego"
        extra = {"verde": "Es poco frente a lo que te queda libre.", "amarillo": "Pesa, pero se puede.",
                 "rojo": "Es mucho frente a lo que te queda libre."}[col]
        por = f"{que} ({_d(dj, km)}) equivale a {s} de lo que te queda libre ({_d(dj, 'libre_mes')}). {extra}"
        return col, [fila("Equivale a lo que te queda libre en", s)], por

    if tema == "compra":
        pct = 100 * c["plata_disponible"] / c["monto_compra"]
        clase = lambda v: "verde" if v >= u["verde_desde_pct"] else ("amarillo" if v >= u["amarillo_desde_pct"] else "rojo")
        col = clase(pct)
        if "monto_compra" in parciales:
            s = "como mucho " + _pct(mostrar(pct, clase))
        else:
            s = cerca + _pct(mostrar(pct, clase))
        extra = {"verde": "La pagas toda con tu plata, sin deberle a nadie.",
                 "amarillo": "El resto lo tendrías que deber o conseguir.",
                 "rojo": "La mayor parte la tendrías que deber o conseguir."}[col]
        por = (f"Con tu plata ({_d(dj, 'plata_disponible')}) pagas {s} de la compra ({_d(dj, 'monto_compra')}). {extra}")
        return col, [fila("Lo que pagas con tu plata", s)], por

    if tema == "proveedor":
        rows = []
        if c["ahorro_pct"] < u["ahorro_minimo_pct"]:
            col = "rojo"
        else:
            col = "verde" if c["dias_pago_nuevo"] >= c["dias_pago_actual"] else "amarillo"
        por = (f"El nuevo es {_d(dj, 'ahorro_pct')} más barato; al de ahora le pagas en {_d(dj, 'dias_pago_actual')} y al "
               f"nuevo en {_d(dj, 'dias_pago_nuevo')}. ")
        por += {"verde": "Ahorras y te da los mismos días para pagar, o más.",
                "amarillo": "Ahorras, pero te da menos días para pagar: tu caja lo va a sentir.",
                "rojo": "El ahorro es poco para el riesgo de cambiar."}[col]
        if "compra_mes" in c:
            ah = c["compra_mes"] * c["ahorro_pct"] / 100
            s = cerca + _bs(ah) + " al mes"
            rows.append(fila("Ahorro al mes", s))
            por += f" Con lo que le compras al mes ({_d(dj, 'compra_mes')}), ahorras {s}."
        return col, rows, por

    if tema == "cerrar_producto":
        pct = 100 * c["ventas_producto_mes"] / c["ventas_total_mes"]
        clase = lambda v: "verde" if v < u["verde_menos_de_pct"] else ("amarillo" if v <= u["amarillo_hasta_pct"] else "rojo")
        col = clase(pct)
        s = cerca + _pct(mostrar(pct, clase))
        extra = {"verde": "Pesa poco en tus ventas.", "amarillo": "Pesa algo en tus ventas.",
                 "rojo": "Pesa mucho en tus ventas."}[col]
        por = (f"Ese producto ({_d(dj, 'ventas_producto_mes')}) es {s} de lo que vendes al mes "
               f"({_d(dj, 'ventas_total_mes')}). {extra}")
        return col, [fila("Peso del producto en tus ventas", s)], por

    if tema == "pedido":
        dif = c["precio_pedido"] - c["costo_unidad"]
        pct = 100 * dif / c["precio_pedido"]
        clase = lambda v: "verde" if v >= u["verde_desde_pct"] else ("amarillo" if v > 0 else "rojo")
        col = clase(pct)
        pref = "como mucho " if "costo_unidad" in parciales else ""
        rows = []
        if pct >= 0:
            s = (pref or cerca) + _pct(mostrar(pct, clase))
            rows.append(fila("Lo que te queda de cada venta del pedido", s))
            por = (f"Vendes cada unidad del pedido a {_d(dj, 'precio_pedido')} y te cuesta {_d(dj, 'costo_unidad')}: te "
                   f"queda {s} de cada venta.")
        else:
            s = (pref or cerca) + _pct(mostrar(-pct, lambda v: "rojo" if v > 0 else "x"))
            rows.append(fila("Lo que pierdes de cada venta del pedido", s))
            por = (f"Vendes cada unidad del pedido a {_d(dj, 'precio_pedido')} y te cuesta {_d(dj, 'costo_unidad')}: "
                   f"pierdes {s} de cada venta.")
        if "cantidad" in c and not parciales:
            tot = abs(dif) * c["cantidad"]
            st = cerca + _bs(tot)
            if dif > 0:
                rows.append(fila("Lo que te deja el pedido", st))
                por += f" En todo el pedido ({_d(dj, 'cantidad')} unidades) te deja {st}."
            elif dif < 0:
                rows.append(fila("Lo que pierdes con el pedido", st))
                por += f" En todo el pedido ({_d(dj, 'cantidad')} unidades) pierdes {st}."
        por += {"verde": " Te deja lo suficiente.", "amarillo": " Ganas poco.",
                "rojo": " Con ese precio no ganas." if dif >= 0 else " Con ese precio pierdes."}[col]
        return col, rows, por

    if tema == "mudanza":
        pct = 100 * c["alquiler_nuevo"] / c["ventas_mes"]
        clase = lambda v: "verde" if v <= u["verde_hasta_pct"] else ("amarillo" if v <= u["amarillo_hasta_pct"] else "rojo")
        col = clase(pct)
        pref = "al menos " if "alquiler_nuevo" in parciales else ""
        s = (pref or cerca) + _pct(mostrar(pct, clase))
        extra = {"verde": "Pesa poco.", "amarillo": "Pesa, pero se puede.", "rojo": "Pesa demasiado."}[col]
        por = (f"El alquiler nuevo ({_d(dj, 'alquiler_nuevo')}) sería {s} de lo que vendes al mes "
               f"({_d(dj, 'ventas_mes')}). {extra}")
        return col, [fila("Peso del alquiler nuevo en tus ventas", s)], por

    if tema == "prestamo":
        pct = 100 * c["cuota_mes"] / c["libre_mes"]
        clase = lambda v: "verde" if v <= u["verde_hasta_pct"] else ("amarillo" if v <= u["amarillo_hasta_pct"] else "rojo")
        col = clase(pct)
        pref = "al menos " if "cuota_mes" in parciales else ""
        s = (pref or cerca) + _pct(mostrar(pct, clase))
        if col == "rojo":
            extra = "No te alcanza para pagarla." if pct > 100 else "Te queda muy poco después de pagarla."
        else:
            extra = {"verde": "Te queda aire después de pagarla.", "amarillo": "Te queda poco aire después de pagarla."}[col]
        por = (f"La cuota ({_d(dj, 'cuota_mes')}) se lleva {s} de lo que te queda libre al mes "
               f"({_d(dj, 'libre_mes')}). {extra}")
        return col, [fila("Lo que se lleva la cuota de lo que te queda libre", s)], por
    raise ValueError(tema)


def leer_ofertas(ruta: Path = RAIZ_SKILL / "references" / "ofertas.md") -> dict:
    out, tema = {}, None
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        m = re.match(r"## (\w+)\s*$", linea)
        if m:
            tema = m.group(1)
            out[tema] = {}
        elif tema and linea.startswith("Título: "):
            out[tema]["titulo"] = linea[len("Título: "):].strip()
        elif tema and linea.startswith("Texto: "):
            out[tema]["texto"] = linea[len("Texto: "):].strip()
    return {k: v for k, v in out.items() if "titulo" in v and "texto" in v}


def main(argv: list[str]) -> None:
    if len(argv) != 1:
        sys.exit(__doc__)
    try:
        crudo = sys.stdin.read() if argv[0] == "-" else Path(argv[0]).read_text(encoding="utf-8")
        e = json.loads(crudo)
        if not isinstance(e, dict):
            raise ValueError
    except (OSError, ValueError):
        print(json.dumps({"estado": "corregir", "avisos": [{"clave": "archivo", "hacer": "corregir",
              "por_que": "No pude leer el JSON de entrada (references/reglas.md tiene la forma)."}]}, ensure_ascii=False))
        sys.exit(2)
    r = calcular(e)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    sys.exit(0 if r["estado"] == "listo" else 1)


if __name__ == "__main__":
    main(sys.argv[1:])
