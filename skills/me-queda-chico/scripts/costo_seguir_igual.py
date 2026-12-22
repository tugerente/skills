#!/usr/bin/env python3
"""La cuenta «¿Cuánto te cuesta seguir igual?»: UNA sola función, usada por el diagnóstico gratis (este skill) y por quien
conversa con el dueño en tuGerente. Nadie debe ver un número distinto al del dueño: nadie
copia esta fórmula, todos llaman a `costo_seguir_igual`. Solo biblioteca estándar.

Fuente: la lámina «¿Cuánto te cuesta hoy?» de la presentación de tuGerente:

    merma            = lo que se pierde o vence al mes. Si no lo sabe, se muestra una referencia (ventas del mes × 1,6 %, NRF
                       2022) APARTE: no se suma al costo ni decide el veredicto (regla del 2026-12-22, por confirmar)
    ventas que no    = faltantes por semana × 4,3 × venta promedio × % de ganancia sobre la venta (solo la ganancia)
    horas            = horas por semana en cerrar caja, contar y pasar datos × 4,3 × (sueldo del encargado al mes ÷ 192)
    costo            = suma exacta de las filas DICHAS, redondeada hacia abajo al boliviano entero (cada fila también se
                       imprime hacia abajo, así que las filas pueden sumar 1 o 2 Bs menos que el costo: son los centavos)
    comparación      = costo contra el precio al mes de una plataforma (649 la primera sucursal + 239 cada una más);
                       si el costo es MENOR que el precio: «quédate como estás»; si es igual o mayor: «vale la pena mirar».

Lo que no se dijo no se adivina: esa fila sale `no_se_puede_evaluar` (o `referencia`, que tampoco cuenta) y dice qué falta. Una fila sin dato solo SUMA costo, así
que nunca se dice «quédate como estás» con una fila sin dato (un «no es para ti» mal dado pierde un cliente bueno). Si lo
que ya se sabe SUPERA el precio, sí se puede decir «vale la pena mirar», contando solo lo sabido (`completo` = false).

Uso desde Python (el armador del PDF o una prueba):

    import importlib.util
    spec = importlib.util.spec_from_file_location("costo_seguir_igual", "<ruta>/costo_seguir_igual.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    r = m.costo_seguir_igual(ventas_mes_bs=80000, merma_no_sabe=True, faltantes_semana=5, venta_promedio_bs=150,
                             ganancia_pct=30, horas_semana=6, sueldo_encargado_mes_bs=4800, sucursales=1)
    r["costo_mes_bs"], r["veredicto"]        # 1612, "vale_la_pena_mirar" (sin contar la merma: la referencia, 1280, va aparte)

Uso por línea de comandos: `python3 costo_seguir_igual.py entrada.json` (los mismos nombres) imprime el resultado en JSON.

ENTRADA (todo opcional; None = el dueño no lo dijo; 0 es un dato, no una falta). Cifras como int, float, Fraction o texto
numérico («80000», «12.5»; nunca «12,5»). La función no lee palabras: leer lo que dijo el dueño es trabajo del lector
`comun/cifras.py`, antes de llamarla.
    ventas_mes_bs            Bs      lo que vende en un mes (solo hace falta si no sabe su merma)
    merma_mes_bs             Bs      lo que se pierde o vence en un mes (si lo sabe)
    merma_no_sabe            bool    True si dijo que no sabe su merma: se usa la referencia (1,6 % de las ventas del mes)
    faltantes_semana         veces   cuántas veces por semana le piden algo que no tiene
    venta_promedio_bs        Bs      lo que vende en promedio cada vez
    ganancia_pct             %       lo que le queda de cada venta, SOBRE LA VENTA (0 a 100). Si lo dijo sobre el costo,
                                     convertirlo antes con `ganancia_sobre_venta(r_sobre_costo)`.
    horas_semana             horas   a la semana en cerrar caja, contar y pasar datos (0 a 168)
    sueldo_encargado_mes_bs  Bs      lo que gana al mes quien hace ese trabajo; si lo hace el dueño, lo que le pagaría a alguien
    sucursales               cantidad cuántas sucursales tiene (entero, 1 o más): da el precio con el que se compara
    precio_mes_bs            Bs      opcional: reemplaza al precio calculado por sucursales (para otro plan o una prueba)
    aprox                    lista   nombres de las entradas que el dueño dijo como aproximadas («unos 12 mil»): el costo
                                     que depende de ellas sale `aproximado` (el texto que lo imprima dice «cerca de»)

SALIDA (siempre el mismo esquema):
    version, filas = {merma, ventas_que_no_haces, horas}: cada una {estado, bs, aproximado, falta, nota}
        estado: «dicho» (con cifras del dueño) | «referencia» (solo la merma, 1,6 % NRF 2022) | «no_se_puede_evaluar»
        bs: entero (hacia abajo) o None; con «referencia» es None: la referencia NO es una cifra del dueño y no se suma
        referencia_bs: solo en la merma con «referencia»: 1,6 % de las ventas, hacia abajo (para mostrarla aparte), si no None
        falta: lista de entradas que faltan (con «referencia» falta «merma_mes_bs»);  nota: de dónde sale, sin cifras sueltas
    costo_mes_bs        suma exacta de las filas dichas, hacia abajo (None si ninguna); es un mínimo si `completo` es false
    completo            True si las tres filas son «dicho» (con la referencia, False)
    aproximado          True si alguna fila calculada depende de una cifra aproximada
    precio_mes_bs, precio_detalle    el precio con el que se compara (None si no se sabe cuántas sucursales)
    veredicto           «quedate_como_estas» | «vale_la_pena_mirar» | «no_se_puede_evaluar»
    mayor_fila          la fila dicha que más pesa (para elegir el primer paso), o None; con empate, la primera de FILAS
    mayores             todas las filas dichas empatadas en el máximo (lo impreso, en Bs enteros); [] si no hay
    detalle             cifras intermedias que el texto puede mostrar, como texto exacto («25», «100/3») o None:
                        valor_hora_bs (sueldo ÷ 192) y ganancia_sobre_venta_pct (la que se usó, ya sobre la venta)
    falta               todo lo que falta para un veredicto completo
"""
from __future__ import annotations

import json
import math
import sys
from fractions import Fraction

VERSION = "2"  # 2: la referencia de la merma va aparte (no suma ni decide); costo = suma exacta hacia abajo; mayores
SEMANAS_POR_MES = Fraction(43, 10)        # 4,3 (lámina «¿Cuánto te cuesta hoy?»)
HORAS_POR_MES = 192                       # un sueldo mensual ÷ 192 h = costo de una hora (lámina «¿Cuánto te cuesta hoy?»)
MERMA_REFERENCIA = Fraction(16, 1000)     # 1,6 % de las ventas del mes: referencia de comercios de EE. UU., NRF 2022
PRECIO_PRIMERA_SUCURSAL_BS = 649          # plan mensual, tugerente.com/bo/pricing (leído el 2026-12-21)
PRECIO_SUCURSAL_ADICIONAL_BS = 239        # ídem, por cada sucursal más
MAX_HORAS_SEMANA = 168
FILAS = ("merma", "ventas_que_no_haces", "horas")


def _f(nombre: str, v, minimo=0, maximo=None, entero=False):
    """Una entrada como Fraction exacta, o None si no la dijo. Un valor imposible detiene (no se adivina ni se recorta)."""
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        raise ValueError(f"{nombre}: un booleano no es una cifra")
    try:
        x = Fraction(str(v)) if not isinstance(v, Fraction) else v
    except (ValueError, ZeroDivisionError):
        raise ValueError(f"{nombre}: «{v}» no es una cifra (usa punto decimal, sin separador de miles)") from None
    if x < minimo or (maximo is not None and x > maximo) or abs(x) >= 10 ** 12:
        raise ValueError(f"{nombre}: {v} está fuera de lo posible")
    if entero and x.denominator != 1:
        raise ValueError(f"{nombre}: tiene que ser un número entero")
    return x


def ganancia_sobre_venta(r_sobre_costo) -> Fraction:
    """«Le pongo 30 % sobre lo que me cuesta» → lo que le queda de cada venta: r / (100 + r), en %."""
    r = _f("ganancia sobre el costo", r_sobre_costo)
    return r * 100 / (100 + r)


def precio_plataforma(sucursales: int) -> tuple[int, str]:
    """(precio al mes, detalle) de una plataforma con ese número de sucursales: la primera + cada una más."""
    p = PRECIO_PRIMERA_SUCURSAL_BS + PRECIO_SUCURSAL_ADICIONAL_BS * (sucursales - 1)
    return p, (f"{sucursales} sucursal" if sucursales == 1 else f"{sucursales} sucursales")


def _piso(x: Fraction) -> int:
    return math.floor(x)


def _fila(estado, bs=None, aprox=False, falta=(), nota="", exacto=None, referencia_bs=None):
    return {"estado": estado, "bs": bs, "aproximado": bool(aprox), "falta": list(falta), "nota": nota, "_exacto": exacto,
            "referencia_bs": referencia_bs}


def costo_seguir_igual(ventas_mes_bs=None, merma_mes_bs=None, merma_no_sabe=False, faltantes_semana=None,
                       venta_promedio_bs=None, ganancia_pct=None, horas_semana=None, sueldo_encargado_mes_bs=None,
                       sucursales=None, precio_mes_bs=None, aprox=()) -> dict:
    aprox = set(aprox or ())
    if not isinstance(merma_no_sabe, bool):
        raise ValueError("merma_no_sabe es True o False")
    ventas = _f("ventas_mes_bs", ventas_mes_bs)
    merma = _f("merma_mes_bs", merma_mes_bs)
    falt = _f("faltantes_semana", faltantes_semana)
    vprom = _f("venta_promedio_bs", venta_promedio_bs)
    gan = _f("ganancia_pct", ganancia_pct, 0, 100)
    horas = _f("horas_semana", horas_semana, 0, MAX_HORAS_SEMANA)
    sueldo = _f("sueldo_encargado_mes_bs", sueldo_encargado_mes_bs)
    suc = _f("sucursales", sucursales, 1, 1000, entero=True)
    precio_dado = _f("precio_mes_bs", precio_mes_bs, 0)

    # 1. Merma: lo que dijo. Si dijo que no sabe, la referencia sobre sus ventas se calcula para mostrarla APARTE: la fila
    #    sigue sin cifra del dueño (bs None, falta su merma) y no entra en el costo ni en el veredicto.
    if merma is not None:
        merma_f = _fila("dicho", _piso(merma), "merma_mes_bs" in aprox, nota="lo que se pierde o vence en un mes", exacto=merma)
    elif merma_no_sabe and ventas is not None:
        merma_f = _fila("referencia", None, "ventas_mes_bs" in aprox, falta=["merma_mes_bs"],
                        nota="referencia aparte: no sabías tu merma; no se suma", referencia_bs=_piso(ventas * MERMA_REFERENCIA))
    elif merma_no_sabe:
        merma_f = _fila("no_se_puede_evaluar", falta=["merma_mes_bs"], nota="no sabías tu merma")
    else:
        merma_f = _fila("no_se_puede_evaluar", falta=["merma_mes_bs"], nota="falta tu merma (o decir que no la sabes)")

    # 2. Ventas que no haces: solo la ganancia, no la venta entera.
    faltan = [n for n, v in (("faltantes_semana", falt), ("venta_promedio_bs", vprom), ("ganancia_pct", gan)) if v is None]
    if faltan:
        perd_f = _fila("no_se_puede_evaluar", falta=faltan, nota="faltan datos de lo que no vendes por no tener el producto")
    else:
        x = falt * SEMANAS_POR_MES * vprom * gan / 100
        perd_f = _fila("dicho", _piso(x), bool(aprox & {"faltantes_semana", "venta_promedio_bs", "ganancia_pct"}),
                       nota="solo la ganancia, no la venta entera", exacto=x)

    # 3. Horas: horas por semana × 4,3 × lo que vale una hora.
    faltan = [n for n, v in (("horas_semana", horas), ("sueldo_encargado_mes_bs", sueldo)) if v is None]
    if faltan:
        horas_f = _fila("no_se_puede_evaluar", falta=faltan, nota="faltan datos de las horas en pasar datos")
    else:
        x = horas * SEMANAS_POR_MES * sueldo / HORAS_POR_MES
        horas_f = _fila("dicho", _piso(x), bool(aprox & {"horas_semana", "sueldo_encargado_mes_bs"}),
                        nota="horas a la semana por lo que vale una hora de quien las hace", exacto=x)

    filas = {"merma": merma_f, "ventas_que_no_haces": perd_f, "horas": horas_f}
    hechas = {k: f for k, f in filas.items() if f["estado"] == "dicho"}   # solo cifras del dueño; nunca la referencia
    exacto = sum((f["_exacto"] for f in hechas.values()), Fraction(0)) if hechas else None
    costo = _piso(exacto) if hechas else None      # la suma con sus centavos, hacia abajo: el color y lo impreso no se contradicen
    completo = len(hechas) == 3
    for f in filas.values():
        del f["_exacto"]

    # El precio con el que se compara.
    if precio_dado is not None:
        precio, detalle_precio = _piso(precio_dado), "precio indicado"
    elif suc is not None:
        precio, detalle_precio = precio_plataforma(int(suc))
    else:
        precio, detalle_precio = None, None
    falta = [x for f in filas.values() for x in f["falta"]]
    if precio is None:
        falta.append("sucursales")

    if precio is not None and costo is not None and costo >= precio:
        veredicto = "vale_la_pena_mirar"        # lo sabido ya supera el precio: lo que falte solo suma
    elif precio is not None and completo:
        veredicto = "quedate_como_estas"        # costo menor que el precio, con las tres filas dichas
    else:
        veredicto = "no_se_puede_evaluar"
    detalle = {"valor_hora_bs": str(sueldo / HORAS_POR_MES) if sueldo is not None else None,
               "ganancia_sobre_venta_pct": str(gan) if gan is not None else None}
    tope = max((f["bs"] for f in hechas.values()), default=0)
    mayores = [k for k in FILAS if k in hechas and hechas[k]["bs"] == tope] if tope > 0 else []
    mayor = mayores[0] if mayores else None
    return {"version": VERSION, "filas": filas, "costo_mes_bs": costo, "completo": completo, "mayores": mayores,
            "aproximado": any(f["aproximado"] for f in hechas.values()),
            "precio_mes_bs": precio, "precio_detalle": detalle_precio, "veredicto": veredicto, "mayor_fila": mayor,
            "falta": falta, "detalle": detalle}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        print(json.dumps(costo_seguir_igual(**json.loads(open(sys.argv[1], encoding="utf-8").read())), ensure_ascii=False, indent=2))
    except (ValueError, TypeError) as err:
        sys.exit(f"No puedo hacer la cuenta: {err}")
