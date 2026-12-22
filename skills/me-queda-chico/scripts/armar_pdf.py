# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Arma el PDF de «¿Me queda chico cómo llevo mi negocio?» con el molde de tuGerente.

TODO el texto del PDF lo escribe este script, desde las plantillas de references/reglas.md. La IA solo llena campos
estructurados del JSON (references/entrega.md): cómo lleva hoy su negocio (opción cerrada), cada cifra que dijo el dueño como
{numero, texto}, el perfil (rubro, ciudad, quién ayuda) y el nombre del negocio (solo con nombre_confirmado: true). Ningún
texto libre de la IA llega al PDF. Las cifras las lee `comun/cifras.py` (el lector único) y la cuenta la hace
`scripts/costo_seguir_igual.py` (la misma que usa el diagnóstico de ventas): aquí no se calcula nada de la cuenta.

Uso:
    uv run scripts/armar_pdf.py cuenta.json cuenta.pdf            # PDF
    uv run scripts/armar_pdf.py cuenta.json cuenta.pdf --texto    # PDF y además cuenta.txt
    uv run scripts/armar_pdf.py cuenta.json --solo-texto          # solo el texto, por pantalla
    uv run scripts/armar_pdf.py cuenta.json --calcular            # solo la cuenta y lo que falta
    uv run scripts/armar_pdf.py cuenta.json --solo-texto --modo ventas   # sin «Diagnóstico gratis», sin oferta ni enlace de agenda
    (--modo ventas también vale con PDF; sin la opción, la salida es la de siempre)
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import re
import sys
import unicodedata
from fractions import Fraction
from pathlib import Path

SKILL = "me-queda-chico"
AQUI = Path(__file__).resolve().parent
RAIZ_SKILL = AQUI.parent
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre")
CANALES = ("claude", "chatgpt", "whatsapp")
COMO_LLEVAS = ("cuaderno", "excel", "cuaderno_y_excel", "otra_plataforma")
SEMAFORO = {"quedate_como_estas": "verde", "vale_la_pena_mirar": "amarillo", "no_se_puede_evaluar": "no_se_puede_evaluar"}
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
LEGADO = ("veredicto", "primer_paso", "cierre", "decision", "resumen", "oferta", "numeros", "nombres_dueno", "cifras_dueno")
CAMPOS = {"canal", "ya_es_cliente", "negocio", "nombre_confirmado", "perfil", "como_llevas", "cifras", "merma_no_sabe"}
# clave → (lector, argumentos). Cada campo se lee con el lector de SU unidad; lo que viene con otra unidad o período se repregunta.
CIFRAS = {
    "ventas_mes_bs": ("monto", {"moneda": "bs", "periodo": "mes"}),
    "merma_mes_bs": ("monto", {"moneda": "bs", "periodo": "mes"}),
    "faltantes_semana": ("cantidad", {}),
    "venta_promedio_bs": ("monto", {"moneda": "bs"}),
    "ganancia": ("porcentaje", {}),
    "horas_semana": ("plazo", {"unidad": "horas"}),
    "sueldo_encargado_mes_bs": ("monto", {"moneda": "bs", "periodo": "mes"}),
    "sucursales": ("cantidad", {}),
}
CLAVE_CUENTA = {"ganancia": "ganancia_pct"}  # nombre en la función de la cuenta cuando difiere
# La unidad y el período que YA son los del campo: «1 sucursal», «2 sucursales», «una sola», «4 horas por semana», «5 veces a la
# semana». El lector común (comun/cifras.py) no los lee («ilegible» u «otra unidad»), así que aquí se quitan del texto ANTES de
# leerlo, solo para leer: `texto` sigue siendo lo que dijo el dueño, tal cual. Otra unidad u otro período («4 horas al día»,
# «20 al mes») no se toca y el script se detiene como siempre; lo vago («4 u 8 horas») sigue sin leerse.
_PROPIO_DEL_CAMPO = {
    "sucursales": (r"^(?:tengo|son|es|hay)\s+", r"\s+(?:sucursales|sucursal)$", r"^(?:solo|nomas|no mas|unicamente)\s+",
                   r"\s+(?:sola|nomas|no mas|nada mas)$"),
    "horas_semana": (r"^(?:se van|son|serian|seran|me toma|me toman|nos toma|nos toman)\s+",
                     r"\s*(?:por|a la|cada|en la|en una|x)\s+semana$", r"\s+(?:semanales|semanal)$",
                     r"\s+en (?:cerrar|contar|pasar)\b.*$"),
    "faltantes_semana": (r"^(?:me piden algo que no tengo|me piden algo que no tenemos|me piden|me lo piden|son)\s+", r"\s*(?:por|a la|cada|en la|en una|x)\s+semana$",
                         r"\s+(?:semanales|semanal)$", r"\s+veces$", r"\s+vez$"),
    # Lo propio de cada pregunta de monto o porcentaje: el verbo del dueño al inicio y la unidad del campo al final.
    "venta_promedio_bs": (r"^(?:vendo|venden|vendemos|es|son)\s+", r"^en promedio\s+", r"\s+en promedio$",
                          r"\s*(?:cada vez|por vez|cada venta|por venta|por cliente|cada cliente)$"),
    "ganancia": (r"^(?:me queda|nos queda|le queda|queda|gano|ganamos|es|son)\s+", r"\s+de (?:ganancia|utilidad|margen)$",
                 r"\s*(?:de ganancia|de utilidad|de margen)(?=\s*,)"),
    "merma_mes_bs": (r"^(?:se me pierden o (?:se )?vencen|se me pierden o se me vencen|se me pierde o (?:se )?vence|"
                     r"se me pierden|se me pierde|se me vencen|se me vence|se pierden|se pierde|pierdo|son)\s+",),
    "ventas_mes_bs": (r"^(?:vendo|vendemos|son)\s+",),
    "sueldo_encargado_mes_bs": (r"^(?:quien lo hace gana|gana|le pago|le pagaria|pagaria|son)\s+",),
}


def texto_para_leer(clave: str, txt):
    """El texto sin la unidad ni el período que son los del propio campo (solo para el lector; no cambia `texto`)."""
    if clave not in _PROPIO_DEL_CAMPO or not isinstance(txt, str):
        return txt
    t = " ".join(_sin_tildes(txt).split()).strip(" ,.")  # solo el punto final: «2.5 horas» conserva su decimal
    for _ in range(3):
        for rx in _PROPIO_DEL_CAMPO[clave]:
            nuevo = re.sub(rx, "", t).strip(" ,.")
            if sum(c.isdigit() for c in nuevo) == sum(c.isdigit() for c in t):  # nunca se quita una cifra dicha
                t = nuevo
    return t or txt


# --- Módulos hermanos --------------------------------------------------------------------------------------------
def _cargar(nombre: str, candidatos: list[Path], falta: str):
    sys.dont_write_bytecode = True
    for c in candidatos:
        if c.exists():
            spec = importlib.util.spec_from_file_location(nombre, c)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[nombre] = mod
            spec.loader.exec_module(mod)
            return mod
    sys.exit(falta)


def cargar_molde():
    """Busca molde_pdf.py: primero junto al skill (copia para publicar), después en pdf/ del repo."""
    return _cargar("molde_pdf", [AQUI / "molde" / "molde_pdf.py"] + [p / "pdf" / "molde_pdf.py" for p in RAIZ_SKILL.parents],
                   "No encuentro el molde del PDF (molde_pdf.py). Entrega la versión en texto (references/entrega.md).")


def cargar_cifras():
    """El lector único: junto al molde en el paquete instalado, o en comun/ del repo."""
    return _cargar("cifras", [AQUI / "molde" / "cifras.py"] + [p / "comun" / "cifras.py" for p in RAIZ_SKILL.parents],
                   "No encuentro el lector de cifras (cifras.py).")


C = cargar_cifras()
CUENTA = _cargar("costo_seguir_igual", [AQUI / "costo_seguir_igual.py"], "No encuentro costo_seguir_igual.py.")


# --- Textos del script (references/reglas.md) --------------------------------------------------------------------
def leer_plantillas(ruta: Path = RAIZ_SKILL / "references" / "reglas.md") -> dict:
    m = re.search(r"```json\n(.*?)\n```", ruta.read_text(encoding="utf-8"), re.DOTALL)
    if not m:
        sys.exit("No encuentro el bloque de plantillas en references/reglas.md.")
    return json.loads(m.group(1))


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


P = leer_plantillas()


def _sin_tildes(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn").lower()


# --- Perfil y nombre (solo forma; el nombre y el rubro salen únicamente si el dueño los confirmó) ----------------------
LETRAS = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ"
ALFABETO = rf"{LETRAS}0-9"
_PAL = {"cero", "un", "uno", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce",
        "trece", "catorce", "quince", "veinte", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa",
        "cien", "ciento", "mil", "miles", "millon", "millones", "medio", "media", "mitad", "doble", "triple", "docena", "docenas",
        "decena", "decenas", "cientos", "par", "pares", "ambos", "ambas"}


def _limpio(t):
    return " ".join(t.split()) or None if isinstance(t, str) else None


def _forma(t, validos: str, max_pal: int, max_len: int, que: str):
    if t is None or t == "":
        return None
    if not isinstance(t, str):
        raise SystemExit(f"{que} es texto de una sola línea (references/entrega.md).")
    if any(unicodedata.category(c).startswith("C") for c in t) or t != t.strip():
        raise SystemExit(f"{que} trae saltos de línea, espacios sobrantes o caracteres de control: una sola línea, limpia.")
    if not t or len(t) > max_len or not re.fullmatch(rf"[{validos}]+(?: [{validos}]+){{0,{max_pal - 1}}}", t):
        raise SystemExit(f"{que} no pasa la forma: 1 a {max_pal} palabras, hasta {max_len} caracteres, solo letras latinas"
                         f"" + (", números y . ' - &" if "0-9" in validos else "")
                         + " (references/entrega.md).")
    return t


# El rubro es lo único que el dueño dice con sus palabras y llega al PDF. Para que no pase «sistema pos», «negocio desordenado» ni
# otra palabra fuera de la marca, solo sale si TODAS sus palabras están en esta lista (sin tildes). Si no, no sale («tu negocio») y el
# armado lo avisa, como con la ciudad. Una lista cerrada deja fuera rubros buenos que no están: se suman aquí.
RUBRO_PALABRAS = set("""
tienda tiendita negocio comercio puesto local venta ventas de del y e la el los las para con al por mayor menor barrio mercado
abarrotes abarrote almacen minimarket mini market supermercado micromercado kiosko kiosco bodega bazar mercerias merceria
ferreteria ferreterias materiales material construccion electricos electrico pinturas pintureria plomeria
panaderia pasteleria reposteria heladeria cafeteria cafe restaurante restaurant comida comidas rapida pensión pension
polleria pollos carniceria fiambreria frial verduleria fruteria frutas verduras snack salteñeria saltenas salteñas pizzeria
bar licoreria licores bebidas distribuidora importadora alimentos golosinas dulces
farmacia botica drogueria optica veterinaria agroveterinaria
libreria papeleria imprenta fotocopias regalos jugueteria juguetes cotillon
ropa boutique zapateria calzados calzado zapatos textiles telas modas moda lenceria deportes deportiva
celulares telefonia electronica computadoras computacion accesorios repuestos autopartes llantas lubricantes taller mecanico
mueblería muebleria muebles electrodomesticos colchones ceramicas sanitarios vidrieria
peluqueria barberia salon belleza cosmeticos perfumeria estetica spa lavanderia
flores floreria plantas viveros vivero artesanias joyeria relojeria bisuteria
""".split())


RUBRO_PALABRAS_SIN_TILDE = {_sin_tildes(w) for w in RUBRO_PALABRAS}


def rubro_valido(t):
    t = _forma(t, LETRAS, 4, 40, "perfil.rubro")
    if t and any(w in _PAL or w.endswith(("tantos", "tantas")) for w in _sin_tildes(t).split()):
        raise SystemExit("perfil.rubro no puede traer cifras ni números en palabras: una cifra solo sale de `cifras`, leída por el "
                         "script (references/entrega.md). Pon el rubro sin la cifra.")
    if t and not all(w in RUBRO_PALABRAS_SIN_TILDE for w in _sin_tildes(t).split()):
        return None
    return t.lower() if t else None


def ciudad_valida(t):
    t = _limpio(t)
    if not t:
        return None
    k = _sin_tildes(t)
    k = _sin_tildes(ALIAS_CIUDAD.get(k, k))
    return next((c for c in CIUDADES if _sin_tildes(c) == k), None)


def quien_valido(t):
    t = _limpio(t)
    if not t:
        return None
    k = _sin_tildes(t)
    k = k if k.startswith("tu ") else "tu " + k
    return next((q for q in QUIEN if _sin_tildes(q) == k), None)


def confirmado(e: dict) -> bool:
    c = e.get("nombre_confirmado", False)
    if not isinstance(c, bool):
        raise SystemExit("nombre_confirmado es true o false (un booleano), no texto ni número (references/entrega.md).")
    return c


def nombre_valido(t, e: dict):
    t = _forma(t, ALFABETO + ".'’&-", 6, 60, "negocio")
    return None if t is None or not confirmado(e) else t


def perfil_del_dueno(e: dict) -> dict:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    rubro = rubro_valido(p.get("rubro"))
    return {"rubro": rubro if confirmado(e) else None, "ciudad": ciudad_valida(p.get("ciudad")), "quien": quien_valido(p.get("quien"))}


def avisos_perfil(e: dict) -> list[str]:
    p = e.get("perfil") if isinstance(e.get("perfil"), dict) else {}
    av = []
    if _limpio(p.get("ciudad")) and not ciudad_valida(p.get("ciudad")):
        av.append(f"AVISO: la ciudad «{str(p.get('ciudad'))[:30]}» no está en la lista y no sale en el PDF.")
    if isinstance(p.get("rubro"), str) and _limpio(p.get("rubro")) and rubro_valido(p.get("rubro")) is None:
        av.append(f"AVISO: el rubro «{str(p.get('rubro'))[:30]}» tiene palabras fuera de la lista y no sale en el PDF (sale «tu negocio»).")
    if _limpio(p.get("quien")) and not quien_valido(p.get("quien")):
        av.append(f"AVISO: «{str(p.get('quien'))[:30]}» no está en la lista de «quién te ayuda» y no sale en el PDF.")
    return av


# --- La compuerta: el JSON no trae texto libre --------------------------------------------------------------------
def revisar_json(e) -> list[str]:
    """Lo que la IA llena y no pasa. Devuelve las fallas; armar_datos se detiene si hay alguna."""
    if not isinstance(e, dict):
        return ["el JSON de la cuenta es un objeto"]
    f = []
    for k in e:
        if k in LEGADO:
            f.append(f"«{k}» no va en el JSON: el script escribe todo el texto del PDF (references/entrega.md).")
        elif k not in CAMPOS:
            f.append(f"campo «{k}» fuera del esquema (references/entrega.md).")
    if e.get("canal", "claude") not in CANALES:
        f.append(f"canal «{e.get('canal')}»: usa uno de {CANALES}.")
    if not isinstance(e.get("ya_es_cliente", False), bool):
        f.append("ya_es_cliente es true o false (un booleano).")
    if not isinstance(e.get("merma_no_sabe", False), bool):
        f.append("merma_no_sabe es true o false (un booleano).")
    cl = e.get("como_llevas")
    if cl is not None and cl not in COMO_LLEVAS:
        f.append(f"como_llevas «{cl}»: usa uno de {COMO_LLEVAS}.")
    if "perfil" in e and not isinstance(e["perfil"], dict):
        f.append("perfil es un objeto {rubro, ciudad, quien}.")
    elif isinstance(e.get("perfil"), dict):
        f += [f"perfil.{k}: campo fuera del esquema." for k in e["perfil"] if k not in ("rubro", "ciudad", "quien")]
    cif = e.get("cifras", {})
    if not isinstance(cif, dict):
        f.append("cifras es un objeto {clave: {numero, texto}}.")
        return f
    for k, v in cif.items():
        if k not in CIFRAS:
            f.append(f"cifras.{k}: clave fuera del esquema ({', '.join(CIFRAS)}).")
        elif v is not None:
            ok = {"numero", "texto", "aproximado"} | ({"base"} if k == "ganancia" else set())
            if not isinstance(v, dict) or set(v) - ok:
                f.append(f"cifras.{k} es {{numero, texto, aproximado{', base' if k == 'ganancia' else ''}}}.")
            elif "aproximado" in v and not isinstance(v["aproximado"], bool):
                f.append(f"cifras.{k}.aproximado es true o false.")
            elif k == "ganancia" and v.get("base") not in (None, "costo", "venta", "no_sabe"):
                f.append("cifras.ganancia.base es «costo», «venta» o «no_sabe».")
    if f:
        return f
    try:
        perfil_del_dueno(e)
        nombre_valido(e.get("negocio"), e)
    except SystemExit as err:
        f.append(str(err))
    return f


# --- Leer las cifras con el lector único ---------------------------------------------------------------------------
def _leer(clave: str, v):
    """(lectura, texto_pregunta) de una cifra; se detiene si el JSON y lo que dijo el dueño no coinciden o vienen en otra unidad."""
    tipo, kw = CIFRAS[clave]
    if v is None:
        return C.Lectura(C.FALTA, None, como=["no la dijo"])
    num, txt = v.get("numero"), v.get("texto")
    lector = {"monto": C.leer_monto, "cantidad": C.leer_cantidad, "porcentaje": C.leer_porcentaje,
              "plazo": C.leer_plazo}[tipo]
    if tipo == "plazo":
        L = C.cotejar(num, txt, lambda t, **k: lector(texto_para_leer(clave, t), kw["unidad"]))
    else:
        L = C.cotejar(num, txt, lambda t, **k: lector(texto_para_leer(clave, t), **k), **kw)
    if L.estado in (C.NO_COINCIDE, C.SIN_TEXTO, C.OTRA_UNIDAD):
        raise SystemExit(f"cifras.{clave}: «{txt}» → {L.estado} ({'; '.join(L.como)}). Repregunta esa cifra pidiendo solo el número "
                         f"y escribe en `texto` lo que conteste (references/reglas.md).")
    return L


def leer_cifras(e: dict) -> dict:
    """Lee todas las cifras. Devuelve {clave: Lectura}; lo ambiguo, ilegible o ausente no tiene valor (queda «revisar»)."""
    return {k: _leer(k, (e.get("cifras") or {}).get(k)) for k in CIFRAS}


def _dicho_aprox(e: dict, k: str, L) -> bool:
    return bool(L.aproximado or ((e.get("cifras") or {}).get(k) or {}).get("aproximado"))


def evaluar(e: dict) -> dict:
    """La cuenta con lo que dijo el dueño. Nada se calcula aquí: lo hace costo_seguir_igual."""
    L = leer_cifras(e)
    entrada, aprox, sin_leer = {}, [], []
    for k, lec in L.items():
        if not lec.se_lee:
            if lec.estado in (C.AMBIGUO, C.ILEGIBLE):
                sin_leer.append(k)
            continue
        if k == "ganancia":
            base = lec.base or (e["cifras"]["ganancia"].get("base"))
            jb = e["cifras"]["ganancia"].get("base")
            if lec.base and jb and jb != lec.base:
                raise SystemExit(f"cifras.ganancia: dijo «{lec.base}» y el JSON trae base «{jb}»: repregunta una vez.")
            if base is None:
                raise SystemExit("cifras.ganancia necesita su base: pregunta una vez «¿ese porcentaje es sobre lo que te costó el producto o "
                                 "sobre lo que cobras?» y pon base «costo», «venta» o «no_sabe» (references/reglas.md).")
            if base == "no_sabe":
                continue
            valor = Fraction(lec.valor)
            entrada["ganancia_pct"] = CUENTA.ganancia_sobre_venta(valor) if base == "costo" else valor
        else:
            entrada[CLAVE_CUENTA.get(k, k)] = lec.valor
        if _dicho_aprox(e, k, lec):
            aprox.append(CLAVE_CUENTA.get(k, k))
    if e.get("merma_no_sabe") and "merma_mes_bs" in entrada:
        raise SystemExit("merma_no_sabe es true y a la vez dio la merma: deja una sola.")
    try:
        r = CUENTA.costo_seguir_igual(**entrada, merma_no_sabe=bool(e.get("merma_no_sabe")), aprox=aprox)
    except ValueError as err:
        raise SystemExit(f"No puedo hacer la cuenta: {err}. Repregunta esa cifra.") from None
    return {"lecturas": L, "entrada": entrada, "cuenta": r, "sin_leer": sin_leer}


# --- Cómo se imprime ---------------------------------------------------------------------------------------------
def _bs(x, aprox: bool = False) -> str:
    return ("cerca de " if aprox else "") + C.fmt_bs(x)


def _redondeado(x: Fraction) -> tuple[Fraction, bool]:
    """A 2 decimales; el bool dice si hubo que redondear (entonces se imprime «cerca de»)."""
    q = round(x, 2)
    return q, q != x


def _imp(L, fmt) -> str:
    return L.imprimir(fmt)


def derivados(e: dict, ev: dict) -> dict:
    """Las cifras intermedias que da la cuenta (no son del dueño ni de las plantillas): la hora y el % sobre la venta."""
    d = ev["cuenta"]["detalle"]
    return {k: Fraction(v) for k, v in (("hora", d["valor_hora_bs"]), ("ganancia_sobre_venta", d["ganancia_sobre_venta_pct"])) if v is not None}


def _mil_bs_al_mes(bs, aprox) -> str:
    return _bs(bs, aprox) + " al mes"


def _faltas(ev: dict, fila: str) -> list[str]:
    return ev["cuenta"]["filas"][fila]["falta"]


def _lista(items: list[str]) -> str:
    items = list(dict.fromkeys(items))
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def _base_no_sabe(ev: dict) -> bool:
    """Dijo su % de ganancia pero no sabe si es sobre el costo o sobre la venta: lo que falta es la base, no el porcentaje."""
    return "ganancia_pct" in ev["cuenta"]["falta"] and ev["lecturas"]["ganancia"].se_lee


def _nombre_falta(k: str, ev: dict | None) -> str:
    if k == "ganancia_pct" and ev is not None and _base_no_sabe(ev):
        return P["falta_nombres"]["ganancia_base"].format(pct=_imp(ev["lecturas"]["ganancia"], C.fmt_pct))
    return P["falta_nombres"][k]


def _nombres(claves: list[str], ev: dict | None = None) -> str:
    return _lista([_nombre_falta(k, ev) for k in claves])


def filas_del_pdf(e: dict, ev: dict) -> list[dict]:
    r, L, PF = ev["cuenta"], ev["lecturas"], P["filas"]
    der = derivados(e, ev)
    out = []
    # Lo que se pierde o vence
    f = r["filas"]["merma"]
    if f["estado"] == "dicho":
        nota = PF["merma"]["dicho"].format(merma=_imp(L["merma_mes_bs"], C.fmt_bs))
    elif f["estado"] == "referencia":  # aparte: bs es None (no se suma); solo se muestra, rotulada
        nota = PF["merma"]["referencia"].format(ventas=_imp(L["ventas_mes_bs"], C.fmt_bs) + " al mes",
                                                ref=_mil_bs_al_mes(f["referencia_bs"], f["aproximado"]))
    else:
        nota = PF["merma"]["falta"]
    out.append({"etiqueta": PF["merma"]["etiqueta"], "valor": _mil_bs_al_mes(f["bs"], f["aproximado"]) if f["bs"] is not None else "Revisar",
                "nota": nota, "requerido": False})
    # Ventas que no haces
    f = r["filas"]["ventas_que_no_haces"]
    if f["bs"] is not None:
        g, g_aprox = L["ganancia"], _dicho_aprox(e, "ganancia", L["ganancia"])
        base = e["cifras"]["ganancia"].get("base") or L["ganancia"].base
        conv_txt = ""
        if base == "costo":
            q, redond = _redondeado(Fraction(der["ganancia_sobre_venta"]))
            gan = ("cerca de " if (redond or g_aprox) else "") + C.fmt_numero(q) + " %"
            conv_txt = P["base_costo"].format(dicho=_imp(g, C.fmt_pct), conv=gan)
        else:
            gan = _imp(g, C.fmt_pct)
        nota = PF["ventas_que_no_haces"]["dicho"].format(faltantes=_imp(L["faltantes_semana"], lambda x: C.fmt_numero(x) + (" vez" if x == 1 else " veces")),
                                                           venta=_imp(L["venta_promedio_bs"], C.fmt_bs), ganancia=gan, base=conv_txt)
    else:
        nota = PF["ventas_que_no_haces"]["falta"].format(lista=_nombres(f["falta"], ev))
    out.append({"etiqueta": PF["ventas_que_no_haces"]["etiqueta"], "valor": _mil_bs_al_mes(f["bs"], f["aproximado"]) if f["bs"] is not None else "Revisar",
                "nota": nota, "requerido": False})
    # Horas
    f = r["filas"]["horas"]
    if f["bs"] is not None:
        q, redond = _redondeado(der["hora"])
        hora = ("cerca de " if (redond or L["sueldo_encargado_mes_bs"].aproximado) else "") + C.fmt_bs(q)
        nota = PF["horas"]["dicho"].format(horas=_imp(L["horas_semana"], lambda x: C.fmt_numero(x) + (" hora" if x == 1 else " horas")),
                                           hora=hora, sueldo=_imp(L["sueldo_encargado_mes_bs"], C.fmt_bs))
    else:
        nota = PF["horas"]["falta"].format(lista=_nombres(f["falta"]))
    out.append({"etiqueta": PF["horas"]["etiqueta"], "valor": _mil_bs_al_mes(f["bs"], f["aproximado"]) if f["bs"] is not None else "Revisar",
                "nota": nota, "requerido": False})
    # El costo
    c = r["costo_mes_bs"]
    if c is None:
        valor, nota = "Revisar", PF["costo"]["ninguna"]
    else:
        valor = ("" if r["completo"] else "Al menos ") + _mil_bs_al_mes(c, r["aproximado"])
        nota = (PF["costo"]["completo"] if r["completo"] else
                PF["costo"]["incompleto_referencia"] if r["filas"]["merma"]["estado"] == "referencia" else PF["costo"]["incompleto"])
    out.append({"etiqueta": PF["costo"]["etiqueta"], "valor": valor, "nota": nota, "requerido": False})
    # El precio (a quien ya es cliente de tuGerente no se le compara con lo que ya paga)
    if e.get("ya_es_cliente") is True:
        pass
    elif r["precio_mes_bs"] is not None:
        out.append({"etiqueta": PF["precio"]["etiqueta"], "valor": _mil_bs_al_mes(r["precio_mes_bs"], False),
                    "nota": PF["precio"]["nota"].format(sucursales=r["precio_detalle"]), "requerido": False})
    else:
        out.append({"etiqueta": PF["precio"]["etiqueta"], "valor": "Revisar", "nota": PF["precio"]["falta"], "requerido": False})
    return out


def clave_oferta(ev: dict) -> str:
    v = ev["cuenta"]["veredicto"]
    if v == "quedate_como_estas":
        return "quedate_como_estas"
    if v == "no_se_puede_evaluar":
        return ""
    return ev["cuenta"]["mayor_fila"] or "general"


def _pesa(r: dict, V: dict) -> str:
    """«La parte que más pesa: …», o las que empatan (lo impreso en Bs enteros), o nada si todas son cero."""
    m = r.get("mayores") or []
    if not m:
        return ""
    return (V["pesa_uno"] if len(m) == 1 else V["pesa_varios"]).format(mayor=_lista([P["etiqueta_mayor"][k] for k in m]))


def textos_veredicto(e: dict, ev: dict) -> dict:
    r, V = ev["cuenta"], P["veredicto"]
    v = r["veredicto"]
    cliente = e.get("ya_es_cliente") is True
    if cliente and r["costo_mes_bs"] is None:
        return {"titulo": V["no_se_puede_evaluar"]["titulo"], "texto": V["no_se_puede_evaluar"]["texto_cliente"]}
    if v == "no_se_puede_evaluar" and not cliente:
        return {"titulo": V[v]["titulo"], "texto": V[v]["texto"]}
    costo = _bs(r["costo_mes_bs"], r["aproximado"])
    precio = C.fmt_bs(r["precio_mes_bs"]) if r["precio_mes_bs"] is not None else ""
    aprox = V["aprox"] if r["aproximado"] else ""
    pesa = _pesa(r, V)
    faltan = _lista([P["etiqueta_mayor"][k] for k, f in r["filas"].items() if f["bs"] is None]) if not r["completo"] else ""
    if cliente:  # ya paga una plataforma de tuGerente: sin comparar con el precio ni empujar a mirar una
        VC = V["cliente"]
        if r["costo_mes_bs"] == 0 and r["completo"]:
            txt = VC["texto_sin_costo"]
        elif r["completo"]:
            txt = VC["texto"].format(costo=costo, pesa=pesa, aprox=aprox)
        else:
            txt = VC["texto_incompleto"].format(faltan=faltan, costo=costo, pesa=pesa, aprox=aprox)
        return {"titulo": VC["titulo"], "texto": txt, "chip_texto": VC["chip"]}
    if v == "quedate_como_estas":
        return {"titulo": V[v]["titulo"], "texto": V[v]["texto"].format(costo=costo, precio=precio, aprox=aprox)}
    comp = V["igual_que"] if r["costo_mes_bs"] == r["precio_mes_bs"] else V["mas_que"]
    if r["completo"]:
        txt = V[v]["texto"].format(costo=costo, comparacion=comp, precio=precio, pesa=pesa, aprox=aprox)
    else:
        txt = V[v]["texto_incompleto"].format(faltan=faltan, costo=costo, comparacion=comp, precio=precio, pesa=pesa, aprox=aprox)
    titulo = V[v]["titulo_otra_plataforma"] if e.get("como_llevas") == "otra_plataforma" else V[v]["titulo"]
    return {"titulo": titulo, "texto": txt}


def primer_paso(e: dict, ev: dict) -> str:
    r, PP = ev["cuenta"], P["primer_paso"]
    como = e.get("como_llevas")
    cliente = e.get("ya_es_cliente") is True
    if cliente:  # sin comparar con el precio: las sucursales no le faltan a su cuenta
        falta = [k for k in r["falta"] if k != "sucursales"]
        if r["costo_mes_bs"] is not None:
            return PP["mirar_cliente"] + (PP["falta_dato"].format(lista=_nombres(falta, ev)) if falta else "")
        r = {**r, "falta": falta}
    elif r["veredicto"] == "quedate_como_estas":
        return PP["quedate_como_estas"].format(sigue=P["como_llevas_sigue"].get(como, "como hasta hoy"))
    if r["veredicto"] == "vale_la_pena_mirar" and not cliente:
        t = PP["mirar"][r["mayor_fila"]] + PP["mirar_pesa_uno" if len(r.get("mayores") or []) <= 1 else "mirar_pesa_varios"]
        if r["falta"]:
            t += PP["falta_dato"].format(lista=_nombres(r["falta"], ev))
        return t
    lineas = [PP["sin_veredicto_encabezado"]]
    for k in dict.fromkeys(r["falta"]):
        nombre = _nombre_falta(k, ev)
        como_k = P["como_conseguirlo"]["ganancia_base" if k == "ganancia_pct" and _base_no_sabe(ev) else k]
        lineas.append(f"{nombre[:1].upper() + nombre[1:]}: {como_k}")
    lineas.append(PP["sin_veredicto_cierre"])
    return "\n".join(lineas)


def resumen_del_script(e: dict, ev: dict | None = None) -> str:
    p, R = perfil_del_dueno(e), P["resumen"]
    if p["rubro"] or p["ciudad"]:
        frase = R["con_perfil"].format(rubro=p["rubro"] or "negocio", en_ciudad=f" en {p['ciudad']}" if p["ciudad"] else "")
    else:
        frase = R["sin_perfil"]
    if p["quien"]:
        frase += R["quien"].format(quien=p["quien"])
    if e.get("como_llevas") in P["como_llevas"]:
        frase += R["como"].format(como=P["como_llevas"][e["como_llevas"]])
    ref = ev is not None and ev["cuenta"]["filas"]["merma"]["estado"] == "referencia"
    return frase + (R["regla_referencia"] if ref else R["regla"])


def armar_datos(e: dict, hoy: dt.date | None = None) -> dict:
    """Pasa el JSON de la IA al JSON del molde. Las cuentas y TODO el texto son del script."""
    fallas = revisar_json(e)
    if fallas:
        raise SystemExit("No armo el PDF: el JSON no pasa la compuerta (references/entrega.md).\n- " + "\n- ".join(fallas))
    hoy = hoy or dt.date.today()
    ev = evaluar(e)
    r = ev["cuenta"]
    v = textos_veredicto(e, ev)
    if e.get("ya_es_cliente") is True:
        # A quien ya es cliente no se le compara con el precio: el color no sale de esa comparación. Con alguna fila suya, la
        # cuenta sale con el chip neutro «Tu cuenta» (en ámbar); sin ninguna, «no se puede evaluar» (Claude, 2026-12-22, por confirmar).
        v["semaforo"] = "amarillo" if r["costo_mes_bs"] is not None else "no_se_puede_evaluar"
    else:
        v["semaforo"] = SEMAFORO[r["veredicto"]]
    con_veredicto = v["semaforo"] != "no_se_puede_evaluar"
    secciones = dict(P["secciones"])
    if not con_veredicto:
        secciones["primer_paso"] = "4. Tus primeros pasos"
    return {
        "skill": SKILL, "titulo_skill": P["titulo_skill"], "canal": e.get("canal") or "claude",
        "pagado": e.get("ya_es_cliente") is True,
        "negocio": nombre_valido(e.get("negocio"), e),
        "fecha": f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}",
        "decision": {"pregunta": P["titulo_skill"], "resumen": resumen_del_script(e, ev)},
        "secciones": secciones, "ocultar_pregunta": True, "falta_neutro": True,
        "leyenda": P["leyenda_cliente"] if e.get("ya_es_cliente") is True else P["leyenda"],
        "numeros": filas_del_pdf(e, ev), "veredicto": v,
        "primer_paso": primer_paso(e, ev),
        "cierre": P["cierre"] if con_veredicto else None,
        "oferta": leer_ofertas().get(clave_oferta(ev), {}),
        "juntar_final": True, "formato_listas": True, "compacto": True,
    }


def texto(datos: dict, molde) -> str:
    """La versión en texto, mismo orden que el PDF (references/entrega.md)."""
    d = molde.normalizar(datos)
    sem = d["veredicto"]["semaforo"]
    S = datos["secciones"]
    out = [datos["titulo_skill"].upper(), f"Diagnóstico gratis de {molde.MARCA}" if not datos.get("pagado") else molde.MARCA, "",
           S["decision"], d["decision"]["resumen"], "", S["numeros"]]
    for n in d["numeros"]:
        out.append(f"- {n['etiqueta']}: {n['valor']}" + (f" ({n['nota']})" if n["nota"] else ""))
    out += ["", S["veredicto"], f"{(d['veredicto'].get('chip_texto') or molde.SEMAFOROS[sem][0]).upper()}: {d['veredicto']['titulo']}", d["veredicto"]["texto"],
            f"({datos['leyenda']})", "", S["primer_paso"], d["primer_paso"]]
    if d["con_veredicto"] and d["cierre"]:
        out.append(d["cierre"])
    if d["con_veredicto"] and not datos.get("pagado"):
        of = d["oferta"]
        out += ["", S["oferta"], of.get("titulo", ""), of.get("texto", ""),
                "Agenda una reunión corta para verlo con tu negocio: " + molde.url_agenda(datos["canal"], datos["skill"])]
    out += ["", molde.PIE_POR_DEFECTO["texto"]]
    return "\n".join(out) + "\n"


def calcular_resumen(e: dict, ev: dict) -> dict:
    """Lo que la IA necesita para cerrar el chat con lo mismo que dice el PDF: el título, y cada cifra escrita como la imprime el
    PDF («cerca de» si el dueño la dijo aproximada; «al menos» si falta una fila). A quien ya es cliente de tuGerente no se le
    devuelve veredicto de comparación, precio ni oferta: su PDF no los trae, y la IA no debe poder decírselos."""
    r = ev["cuenta"]
    cliente = e.get("ya_es_cliente") is True
    c = r["costo_mes_bs"]
    costo_txt = None if c is None else ("" if r["completo"] else "al menos ") + _mil_bs_al_mes(c, r["aproximado"])
    filas = {k: {"estado": f["estado"], "bs": f["bs"], "aproximado": bool(f.get("aproximado")) if f["bs"] is not None else False,
                 "en_el_pdf": _mil_bs_al_mes(f["bs"], f.get("aproximado")) if f["bs"] is not None else "Revisar"}
             for k, f in r["filas"].items()}
    out = {"titulo": textos_veredicto(e, ev)["titulo"]}
    if cliente:
        out["veredicto"] = "cuenta_de_cliente" if c is not None else "no_se_puede_evaluar"
    else:
        out["veredicto"] = r["veredicto"]
    out.update({"costo_mes_bs": c, "aproximado": bool(r["aproximado"]), "completo": r["completo"], "costo_en_el_pdf": costo_txt})
    if not cliente:
        out["precio_mes_bs"] = r["precio_mes_bs"]
        out["precio_en_el_pdf"] = _mil_bs_al_mes(r["precio_mes_bs"], False) if r["precio_mes_bs"] is not None else None
    out.update({"filas": filas, "mayor_fila": r["mayor_fila"]})
    if not cliente:
        out["oferta"] = clave_oferta(ev)
    out.update({"falta": [k for k in r["falta"] if not (cliente and k == "sucursales")], "repreguntar_por_ambiguo": ev["sin_leer"]})
    return out


def main(argv: list[str]) -> None:
    if not argv or argv[0] in ("-h", "--help"):
        sys.exit(__doc__)
    entrada = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    if "--calcular" in argv:
        fallas = revisar_json(entrada)
        if fallas:
            raise SystemExit("\n".join(fallas))
        print(json.dumps(calcular_resumen(entrada, evaluar(entrada)), ensure_ascii=False, indent=2))
        for av in avisos_perfil(entrada):
            print(av)
        return
    molde = cargar_molde()
    datos = armar_datos(entrada)
    if "--modo" in argv:
        modo = argv[argv.index("--modo") + 1:][:1]
        if modo != ["ventas"]:
            raise SystemExit("--modo solo acepta «ventas»")
        datos["pagado"] = True  # el molde quita «Diagnóstico gratis», la oferta y el enlace para agendar
    for av in avisos_perfil(entrada):
        print(av, file=sys.stderr)
    if "--solo-texto" in argv:
        print(texto(datos, molde))
        return
    salida = Path(next(a for a in argv[1:] if not a.startswith("--") and a != "ventas"))
    molde.generar_pdf(datos, salida)
    print("PDF:", salida)
    if "--texto" in argv:
        salida.with_suffix(".txt").write_text(texto(datos, molde), encoding="utf-8")
        print("Texto:", salida.with_suffix(".txt"))


if __name__ == "__main__":
    main(sys.argv[1:])
