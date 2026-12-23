# /// script
# requires-python = ">=3.10"
# dependencies = ["openpyxl>=3.1"]
# ///
"""Molde del Excel de los skills de tuGerente (etapa 1 de docs/PLAN.md).

Hoja «Cómo usar» (pasos, colores, hasta dónde llega el Excel y cuándo conviene tuGerente), tus hojas de cálculo,
y en cada hoja un pie visible de tuGerente. Lo arma este script, nunca la IA.

Uso:
    uv run excel/molde_excel.py --ejemplo        # genera excel/ejemplo/*.xlsx
Desde Python:
    from molde_excel import crear_libro
    crear_libro(datos, "salida.xlsx")

Estilo: parte de tugerente-landing/blog/descargables/comun.py (Arial, encabezado azul oscuro 1F2A44, entradas en azul
sobre amarillo FFF2CC, calculadas en gris azulado E8EEF7, bordes finos). Se copia aquí a propósito (el repo no depende
de la ruta de la landing); si ese diseño cambia, se actualiza este bloque.

Forma de `datos`:
{
  "skill": "subo-mis-precios", "titulo": "¿Subo mis precios?", "canal": "github",   # whatsapp|github|claude|chatgpt
  "pagado": False,        # True: sin «cuándo conviene tuGerente» ni invitación a agendar; el pie se queda
  "cierre": "...",        # opcional: una línea del siguiente nivel, al final de la última hoja; sale con veredicto, gratis o pagado
  "sin_veredicto": False, # True (si no se indica, vale True cuando falta una entrada de arriba): sin oferta ni invitación, y el primer paso es conseguir el dato
  "ejemplo": False,       # True: banda «EJEMPLO con datos inventados» en cada hoja
  "pie": {"texto": "...", "enlace": "..."},     # opcional (pie configurable)
  "como_usar": {"pasos": [...], "hasta_donde": [...], "cuando_conviene": [...]},   # los dos últimos tienen texto base
                # opcionales: "sin_colores": true (no explica amarillo ni gris: Excel sin celdas que escribir o calcular) y
                # "rosado": "texto" (reemplaza la explicación del rosado «revisar»; con sin_colores es lo único que queda en «Colores»)
  # «cuando_conviene» (la oferta) NO va en «Cómo usar»: sale al final de la última hoja de cálculo, debajo del resultado
  "hojas": [{
      "nombre": "Precios", "titulo": "...", "nota": "...",
      "entradas": [("Tipo de cambio al que repones", 9.2, "0.00", "nota opcional bajo la celda")],  # celdas sueltas arriba: (etiqueta, valor|None, formato[, nota])
      "columnas": [{"enc": "Producto", "ancho": 28, "fmt": None, "entrada": True}, ...],
      "filas": [[valor | None | "=fórmula con {r} por la fila"], ...],
      "formatos": {(fila, columna): "0.00%"},   # opcional: formato de UNA celda (índices desde 0 en «filas» y «columnas»); gana al de la columna
      "totales": {"Costo de reponer": "suma"},  # por encabezado; la suma devuelve «revisar» si falta algún dato
      "sin_totales": True                       # opcional: aunque haya «totales», no se escribe la fila Total (también vale en `datos`)
  }]
}
Opciones por columna (todas opcionales; sin ellas todo sale como siempre):
  "semaforo": True   los textos VERDE / AMARILLO / ROJO (valor fijo o resultado de una fórmula) se pintan con su color de relleno
  "opcional": True   una celda vacía de esta columna se deja vacía, sin «revisar» (el dato no es obligatorio)
  "formula": True    en una hoja con «texto_literal», los textos de esta columna que empiezan con «=» son fórmulas
Opciones por hoja (o en `datos` para todas):
  "texto_literal": True   un texto que empieza con «=», «+», «-» o «@» se escribe como TEXTO, no como fórmula; solo son
                          fórmulas las columnas con "formula": True, las celdas de "formulas": {(fila, columna)} (índices desde 0)
                          y las entradas de arriba cuya etiqueta esté en "formulas_entradas": [...]. Sin esta opción, todo texto
                          que empieza con «=» es fórmula (como siempre).
Un valor None, vacío o «revisar» se escribe «revisar» y se marca en rojo con fondo rosado. El 0 es un dato.
Si falta una entrada, todo lo que depende de ella dice «revisar» (las fórmulas la revisan). Las fórmulas devuelven «revisar» si les falta algo; SUM no se usa a secas porque ignora el texto y tomaría lo
que falta como cero.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter

AQUI = Path(__file__).resolve().parent

MARCA = "tuGerente"  # «tugerente» tras el lanzamiento de la nueva identidad (marca.md, sección Nombre)
CAL_URL = "https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web"
CANALES = ("whatsapp", "github", "claude", "chatgpt")
UTM_MEDIUM = "skill-excel"
PREFIJO_CAMPANA = "skills-"  # utm_campaign = «skills-<slug>» (decisión de 2026-12-22)


def campana(skill: str) -> str:
    """utm_campaign de un skill: «skills-<slug>». Fuente única; no duplica el prefijo si ya viene."""
    return skill if skill.startswith(PREFIJO_CAMPANA) else PREFIJO_CAMPANA + skill
FALTA = "revisar"
PIE_POR_DEFECTO = {"texto": f"Una herramienta de {MARCA} · tugerente.com", "enlace": "https://tugerente.com"}

# --- Estilo (de comun.py) ---------------------------------------------------------------------------------------
F = "Arial"
H = Font(name=F, bold=True, color="FFFFFF", size=10)
HF = PatternFill("solid", fgColor="1F2A44")
T = Font(name=F, bold=True, size=14)
N = Font(name=F, size=10)
B = Font(name=F, size=10, bold=True)
NOTE = Font(name=F, size=9, italic=True, color="666666")
INP = Font(name=F, size=10, color="0000FF")
YF = PatternFill("solid", fgColor="FFF2CC")
GF = PatternFill("solid", fgColor="E8EEF7")
thin = Side(style="thin", color="D0D0D0")
BD = Border(top=thin, bottom=thin, left=thin, right=thin)
LINK = Font(name=F, size=10, color="0563C1", underline="single")
# Nuevo del molde: «revisar» y el aviso de ejemplo
RV = Font(name=F, size=10, bold=True, color="C00000")
RF = PatternFill("solid", fgColor="FDECEC")
EJ = PatternFill("solid", fgColor="FFF6E0")
CORAL = "EE4E4D"


def url_agenda(canal: str, skill: str) -> str:
    if canal not in CANALES:
        raise ValueError(f"canal «{canal}» no válido; usa uno de {CANALES}")
    if not skill or not all(c.isalnum() or c in "-_" for c in skill):
        raise ValueError("«skill» debe ser un nombre corto sin espacios")
    return f"{CAL_URL}?" + urlencode({"utm_source": canal, "utm_medium": UTM_MEDIUM, "utm_campaign": campana(skill)})


def _falta(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip().lower() in ("", FALTA))


SEMAFORO = {  # texto: (relleno, letra)
    "VERDE": ("C6EFCE", "006100"),
    "AMARILLO": ("FFEB9C", "9C5700"),
    "ROJO": ("FFC7CE", "9C0006"),
}
INICIO_FORMULA = ("=", "+", "-", "@")


def _escribir(ws, r, c, v, entrada=False, fmt=None, negrita=False, formula=True, opcional=False, semaforo=False):
    """Escribe un valor con el estilo del molde. Lo que falta se marca «revisar»; las fórmulas se dejan.
    formula=False: un texto que empieza con «=», «+», «-» o «@» se escribe como texto. opcional=True: lo vacío queda vacío.
    semaforo=True: VERDE / AMARILLO / ROJO escritos como valor llevan su color de relleno."""
    if isinstance(v, str) and v.startswith("=") and formula:
        x = ws.cell(r, c, v)
        x.font, x.fill = B if negrita else N, GF
    elif isinstance(v, str) and v.startswith(INICIO_FORMULA) and not formula:
        x = ws.cell(r, c)
        x.value = v
        x.data_type = "s"  # texto, no fórmula
        x.quotePrefix = True
        x.font = INP if entrada else (B if negrita else N)
        if entrada:
            x.fill = YF
    elif opcional and _falta(v):
        x = ws.cell(r, c)
        x.font = INP if entrada else N
        if entrada:
            x.fill = YF
    elif _falta(v):
        x = ws.cell(r, c, FALTA)
        x.font, x.fill = RV, RF
    else:
        x = ws.cell(r, c, v)
        x.font = INP if entrada else (B if negrita else N)
        if entrada:
            x.fill = YF
        if semaforo and isinstance(v, str) and v.strip().upper() in SEMAFORO:
            relleno, letra = SEMAFORO[v.strip().upper()]
            x.fill, x.font = PatternFill("solid", fgColor=relleno), Font(name=F, size=10, bold=True, color=letra)
    x.border = BD
    if fmt:
        x.number_format = fmt
    x.alignment = Alignment(wrap_text=True, vertical="top")
    return x


def _pie(ws, fila, ncols, pie, pagado):
    """Pie visible: una fila con la marca (con enlace) al final de la hoja, más el pie de impresión."""
    ws.merge_cells(start_row=fila, start_column=1, end_row=fila, end_column=max(ncols, 2))
    x = ws.cell(fila, 1, pie["texto"])
    x.font = Font(name=F, size=9, bold=True, color="666666")
    x.alignment = Alignment(vertical="center")
    if pie.get("enlace"):
        x.hyperlink = pie["enlace"]
        x.font = Font(name=F, size=9, bold=True, color="0563C1", underline="single")
    for c in range(1, max(ncols, 2) + 1):
        ws.cell(fila, c).border = Border(top=Side(style="medium", color=CORAL))
    ws.row_dimensions[fila].height = 20
    ws.oddFooter.left.text = pie["texto"]
    ws.oddFooter.left.size = 8
    ws.oddFooter.right.text = "Página &P de &N"
    ws.oddFooter.right.size = 8


def _banda_ejemplo(ws, ncols):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(ncols, 2))
    x = ws.cell(1, 1, "EJEMPLO con datos inventados: ninguna cifra de este archivo es de un negocio real.")
    x.font, x.fill = Font(name=F, size=9, bold=True, color="8A5A00"), EJ
    x.alignment = Alignment(vertical="center")
    ws.row_dimensions[1].height = 20


TEXTO_HASTA_DONDE = [
    "Este Excel te ayuda a decidir con tus propios números. Hace las cuentas por ti y marca lo que falta.",
    "Cuando cambien tus precios, tus costos o el dólar, actualiza las celdas amarillas y el Excel recalcula solo.",
]
# La oferta va al final de la hoja de cálculo, no en «Cómo usar» (docs/upselling.md, regla 1).
TEXTO_CUANDO_CONVIENE = [
    "Si quieres saber cada día qué vendes, qué te falta y cuánto ganas, para decidir tus precios con tus números "
    f"del día, en {MARCA} lo vemos contigo.",
    "La demo es sin costo, y alguien te acompaña.",
]


def _faltan_entradas(d) -> list[str]:
    """Entradas de arriba (celdas amarillas sueltas) que no tienen dato: sin ellas no hay veredicto."""
    return [e[0] for h in d["hojas"] for e in (h.get("entradas") or []) if _falta(e[1])]


AVISO_IA = "Hecho con IA y con los datos que diste. Puede cometer errores: revisa las cifras antes de decidir."


def _hoja_como_usar(wb, d, pie, pagado, faltan=()):
    ws = wb.active
    ws.title = "Cómo usar"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 4
    ws.column_dimensions["B"].width = 100
    r0 = 1
    if d.get("ejemplo"):
        _banda_ejemplo(ws, 2)
        r0 = 3
    ws.cell(r0, 1, f"Cómo usar: {d['titulo']}").font = T
    ws.cell(r0 + 1, 1, AVISO_IA).font = N  # decisión de tuGerente (2026-12-21): aviso fijo, no reemplaza «cero cifras inventadas»
    r = r0 + 2
    cu = d.get("como_usar") or {}

    def bloque(titulo, lineas, numerar=False):
        nonlocal r
        ws.cell(r, 1, titulo).font = B
        r += 1
        for i, t in enumerate(lineas, 1):
            ws.cell(r, 1, f"{i}." if numerar else "•").font = N
            c = ws.cell(r, 2, t)
            c.font, c.alignment = N, Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[r].height = 15 * max(1, -(-len(t) // 105))
            r += 1
        r += 1

    pasos = list(cu.get("pasos") or ["Revisa las celdas amarillas y escribe tus datos.",
                                     "Mira las celdas grises: se calculan solas."])
    if faltan:
        pasos.insert(0, "Consigue el dato que falta: " + ", ".join(x[:1].lower() + x[1:] for x in faltan) + ".")
    bloque("Pasos", pasos, numerar=True)
    sin_colores = bool(cu.get("sin_colores"))  # skills cuyo Excel no tiene celdas para escribir ni calcular (p. ej. ordena-tu-lista)
    colores = [(YF, INP, "Amarillo con letra azul: escribe aquí tu dato."),
               (GF, N, "Gris azulado: se calcula solo, no lo escribas."),
               (RF, RV, cu.get("rosado") or f"Rosado con «{FALTA}»: falta este dato. No se rellena con una suposición: cuando "
                        "tengas ese dato, escríbelo. Mientras tanto, lo que depende de él también dice «revisar».")]
    if sin_colores:  # solo el rosado, con su texto propio
        colores = [colores[2]] if cu.get("rosado") else []
    if colores:
        ws.cell(r, 1, "Colores").font = B
        r += 1
    for fill, font, txt in colores:
        c = ws.cell(r, 2, txt)
        c.font, c.fill, c.alignment = font, fill, Alignment(wrap_text=True)
        c.border = BD
        ws.row_dimensions[r].height = 30 if len(txt) > 105 else 16
        r += 1
    r += 1
    bloque("Hasta dónde llega este Excel", cu.get("hasta_donde") or TEXTO_HASTA_DONDE)
    url_agenda(d["canal"], d["skill"])  # valida canal y skill
    _pie(ws, r, 2, pie, pagado)


def _oferta(ws, r, n, d, anchos):
    """Oferta e invitación a agendar, una vez, debajo del resultado (docs/upselling.md). Devuelve la fila siguiente."""
    cu = d.get("como_usar") or {}
    ancho = max(sum(anchos), 40)
    ws.cell(r, 1, cu.get("titulo_oferta") or f"Cuándo conviene {MARCA}").font = B  # «titulo_oferta» e «invitacion»: opcionales
    r += 1
    for t in cu.get("cuando_conviene") or TEXTO_CUANDO_CONVIENE:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max(n, 2))
        c = ws.cell(r, 1, t)
        c.font, c.alignment = N, Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[r].height = 15 * max(1, -(-len(t) // int(ancho * 0.95)))
        r += 1
    c = ws.cell(r, 1, cu.get("invitacion") or "Agenda tu demo")
    c.font, c.hyperlink = LINK, url_agenda(d["canal"], d["skill"])
    return r + 2


def _cierre(ws, r, n, d):
    """Una línea que muestra el siguiente nivel, debajo del resultado. Devuelve la fila siguiente."""
    ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=max(n, 2))
    c = ws.cell(r, 1, d["cierre"])
    c.font, c.alignment = B, Alignment(wrap_text=True, vertical="top")
    ws.row_dimensions[r].height = 30
    return r + 2


def _hoja_datos(wb, h, d, pie, con_oferta=False, con_cierre=False):
    ws = wb.create_sheet(h["nombre"][:31])
    cols = h["columnas"]
    n = len(cols)
    ws.sheet_view.showGridLines = False
    if d.get("ejemplo"):
        _banda_ejemplo(ws, n)
    r = 3
    ws.cell(r, 1, h.get("titulo") or h["nombre"]).font = T
    r += 1
    if h.get("nota"):
        c = ws.cell(r, 1, h["nota"])
        c.font = NOTE
        r += 1
    r += 1
    celdas_entrada = {}
    literal = bool(h.get("texto_literal", d.get("texto_literal", False)))
    formulas_entradas = set(h.get("formulas_entradas") or [])
    formulas_celdas = set(h.get("formulas") or [])
    for e in h.get("entradas") or []:
        etiqueta, valor, fmt = e[:3]
        ws.cell(r, 1, etiqueta).font = B
        celdas_entrada[etiqueta] = f"$B${r}"
        _escribir(ws, r, 2, valor, entrada=True, fmt=fmt, formula=(not literal) or etiqueta in formulas_entradas)
        r += 1
        if len(e) > 3 and e[3]:
            ws.cell(r, 1, e[3]).font = NOTE
            r += 1
    if h.get("entradas"):
        r += 1
    # encabezados
    for i, col in enumerate(cols, 1):
        x = ws.cell(r, i, col["enc"])
        x.font, x.fill, x.border = H, HF, BD
        x.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = col.get("ancho", 18)
    ws.row_dimensions[r].height = 42
    enc_fila = r
    r += 1
    primera = r
    formatos = h.get("formatos") or {}
    for n_fila, fila in enumerate(h["filas"]):
        for i, (col, v) in enumerate(zip(cols, fila), 1):
            es_formula = (not literal) or bool(col.get("formula")) or (n_fila, i - 1) in formulas_celdas
            if isinstance(v, str) and v.startswith("=") and es_formula:
                v = v.replace("{r}", str(r))
                for et, ref in celdas_entrada.items():
                    v = v.replace("{" + et + "}", ref)
            _escribir(ws, r, i, v, entrada=col.get("entrada", False), fmt=formatos.get((n_fila, i - 1), col.get("fmt")),
                      formula=es_formula, opcional=bool(col.get("opcional")), semaforo=bool(col.get("semaforo")))
        r += 1
    ultima = r - 1
    for i, col in enumerate(cols, 1):  # semáforo: también pinta el resultado de una fórmula
        if col.get("semaforo") and h["filas"]:
            L = get_column_letter(i)
            for texto, (relleno, letra) in SEMAFORO.items():
                ws.conditional_formatting.add(
                    f"{L}{primera}:{L}{ultima}",
                    CellIsRule(operator="equal", formula=[f'"{texto}"'], fill=PatternFill("solid", bgColor=relleno, fgColor=relleno),
                               font=Font(bold=True, color=letra)))
    if h.get("totales") and not h.get("sin_totales", d.get("sin_totales", False)):
        for i, col in enumerate(cols, 1):
            if col["enc"] in h["totales"]:
                L = get_column_letter(i)
                rango = f"{L}{primera}:{L}{ultima}"
                # SUM a secas ignora el texto «revisar» y lo tomaría como 0: aquí el total también dice «revisar».
                f = f'=IF(COUNTIF({rango},"{FALTA}")>0,"{FALTA}",SUM({rango}))'
                x = _escribir(ws, r, i, f, fmt=col.get("fmt"), negrita=True)
            else:
                ws.cell(r, i).border = BD
        ws.cell(r, 1, "Total").font = B
        r += 1
    ws.freeze_panes = ws.cell(enc_fila + 1, 1)
    r += 1
    if con_cierre:
        r = _cierre(ws, r, n, d)
    if con_oferta:
        r = _oferta(ws, r, n, d, [col.get("ancho", 18) for col in cols])
    _pie(ws, r, n, pie, d.get("pagado", False))
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToHeight = 0


def crear_libro(d: dict, salida: str | Path) -> Path:
    pagado = bool(d.get("pagado", False))
    url_agenda(d.get("canal"), d.get("skill"))
    pie = {**PIE_POR_DEFECTO, **(d.get("pie") or {})}
    wb = Workbook()
    faltan = _faltan_entradas(d)
    # si el skill dice explícitamente si hay veredicto, manda; si no lo dice, depende de que no falte ninguna entrada
    sin_veredicto = bool(d["sin_veredicto"]) if "sin_veredicto" in d else bool(faltan)
    _hoja_como_usar(wb, d, pie, pagado, faltan)
    for i, h in enumerate(d["hojas"]):
        ultima = i == len(d["hojas"]) - 1
        _hoja_datos(wb, h, d, pie, con_oferta=ultima and not pagado and not sin_veredicto,
                    con_cierre=ultima and not sin_veredicto and bool(d.get("cierre")))
    wb.properties.title = f"{d['titulo']} · {MARCA}"
    wb.properties.creator = MARCA
    wb.calculation.fullCalcOnLoad = True  # Excel recalcula al abrir; los valores guardados son para la vista previa
    wb.save(salida)
    _guardar_valores(salida)
    return Path(salida)


# --- Evaluador mínimo de fórmulas (Python puro, sin librerías) ------------------------------------------------------
# El contenedor de la API no trae `formulas` ni LibreOffice: sin esto las celdas calculadas llegan vacías a la vista previa
# del celular. Entiende solo lo que usan nuestros Excel (IF, COUNT, ROUND, SUM… ver FUNCIONES); lo que no entienda NO se inventa:
# la celda queda sin valor y el archivo avisa (ver `_guardar_valores`). Excel igual recalcula todo al abrir.
class _ErrXl(Exception):
    pass


_TOK = re.compile(r"""\s*(?:(?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)|(?P<str>"(?:[^"]|"")*")|(?P<ref>(?:(?:'(?:[^']|'')+'|[A-Za-z_][\w.]*)!)?\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?)(?![\w(])|(?P<fn>[A-Za-z][A-Za-z0-9.]*)\(|(?P<bool>TRUE|FALSE)\b|(?P<op><>|<=|>=|[-+*/^&=<>%(),]))""", re.X)


def _tokenizar(f: str):
    pos, out = 0, []
    while pos < len(f):
        m = _TOK.match(f, pos)
        if not m or m.end() == pos:
            if f[pos:].strip() == "":
                break
            raise _ErrXl("no entiendo: " + f[pos:pos + 20])
        pos = m.end()
        k = m.lastgroup
        out.append((k, m.group(k)))
    return out


def _col(c: str) -> int:
    n = 0
    for ch in c:
        n = n * 26 + ord(ch) - 64
    return n


def _redondear(x, d, hacia_arriba=False):
    from decimal import Decimal, ROUND_HALF_UP, ROUND_UP
    q = Decimal(1).scaleb(-int(d))
    v = Decimal(repr(float(x))).quantize(q, rounding=ROUND_UP if hacia_arriba else ROUND_HALF_UP) if d >= 0 else Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-int(d)), rounding=ROUND_UP if hacia_arriba else ROUND_HALF_UP)
    return float(v)


class _Libro:
    def __init__(self, ruta):
        import openpyxl
        self.wb = openpyxl.load_workbook(ruta)
        self.memo, self.pila = {}, set()

    def celda(self, hoja, ref):
        k = (hoja, ref.replace("$", "").upper())
        if k in self.memo:
            return self.memo[k]
        if k in self.pila:
            raise _ErrXl("referencia circular")
        v = self.wb[hoja][k[1]].value
        if isinstance(v, str) and v.startswith("="):
            self.pila.add(k)
            try:
                v = _Formula(self, hoja, v[1:]).valor()
            finally:
                self.pila.discard(k)
        self.memo[k] = v
        return v

    def rango(self, hoja, a, b):
        a, b = a.replace("$", ""), b.replace("$", "")
        ma, mb = re.fullmatch(r"([A-Z]+)(\d+)", a), re.fullmatch(r"([A-Z]+)(\d+)", b)
        c1, c2 = sorted((_col(ma.group(1)), _col(mb.group(1)))); r1, r2 = sorted((int(ma.group(2)), int(mb.group(2))))
        from openpyxl.utils import get_column_letter as L
        return [[self.celda(hoja, f"{L(c)}{r}") for c in range(c1, c2 + 1)] for r in range(r1, r2 + 1)]


class _Formula:
    def __init__(self, libro, hoja, texto):
        self.l, self.hoja, self.t, self.i = libro, hoja, _tokenizar(texto), 0

    def valor(self):
        v = self.comp()
        if self.i != len(self.t):
            raise _ErrXl("sobra texto")
        if isinstance(v, list):
            raise _ErrXl("rango suelto")
        return v

    def mira(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def op(self, *ops):
        k, v = self.mira()
        if k == "op" and v in ops:
            self.i += 1
            return v
        return None

    def comp(self):
        a = self.concat()
        while (o := self.op("=", "<>", "<=", ">=", "<", ">")):
            b = self.concat(); a = _cmp(a, o, b)
        return a

    def concat(self):
        a = self.suma()
        while self.op("&"):
            b = self.suma(); a = _txt(a) + _txt(b)
        return a

    def suma(self):
        a = self.prod()
        while (o := self.op("+", "-")):
            b = self.prod(); a = _num(a) + _num(b) if o == "+" else _num(a) - _num(b)
        return a

    def prod(self):
        a = self.pot()
        while (o := self.op("*", "/")):
            b = self.pot()
            if o == "*": a = _num(a) * _num(b)
            else:
                if _num(b) == 0: raise _ErrXl("división por cero")
                a = _num(a) / _num(b)
        return a

    def pot(self):
        a = self.unario()
        while self.op("^"):
            a = _num(a) ** _num(self.unario())
        return a

    def unario(self):
        if self.op("-"): return -_num(self.unario())
        if self.op("+"): return self.unario()
        a = self.atomo()
        while self.op("%"): a = _num(a) / 100
        return a

    def atomo(self):
        k, v = self.mira(); self.i += 1
        if k == "num": return float(v) if ("." in v or "e" in v.lower()) else int(v)
        if k == "str": return v[1:-1].replace('""', '"')
        if k == "bool": return v == "TRUE"
        if k == "ref": return self.ref(v)
        if k == "op" and v == "(":
            a = self.comp()
            if not self.op(")"): raise _ErrXl("falta )")
            return a
        if k == "fn": return self.llamar(v.upper())
        raise _ErrXl("fórmula incompleta")

    def ref(self, v):
        hoja = self.hoja
        if "!" in v:
            h, v = v.rsplit("!", 1); hoja = h[1:-1].replace("''", "'") if h.startswith("'") else h
        if ":" in v:
            a, b = v.split(":"); return self.l.rango(hoja, a, b)
        return self.l.celda(hoja, v)

    def args_crudos(self):
        """Argumentos sin evaluar todavía (listas de fichas) para las funciones perezosas (IF, IFERROR)."""
        out, prof, act = [], 0, []
        while True:
            k, v = self.mira(); self.i += 1
            if k is None: raise _ErrXl("falta )")
            if k == "op" and v == "(" or k == "fn": prof += 1
            if k == "op" and v == ")":
                if prof == 0:
                    if act or out: out.append(act)
                    return out
                prof -= 1
            if k == "op" and v == "," and prof == 0: out.append(act); act = []; continue
            act.append((k, v))

    def sub(self, fichas):
        f = _Formula(self.l, self.hoja, ""); f.t = fichas; f.i = 0
        return f.valor_o_rango()

    def valor_o_rango(self):
        v = self.comp()
        if self.i != len(self.t): raise _ErrXl("sobra texto")
        return v

    def llamar(self, nombre):
        crudos = self.args_crudos()
        if nombre == "IF":
            c = self.sub(crudos[0])
            if _cond(c): return self.sub(crudos[1]) if len(crudos) > 1 else True
            return self.sub(crudos[2]) if len(crudos) > 2 else False
        if nombre == "IFERROR":
            try: return self.sub(crudos[0])
            except (_ErrXl, ZeroDivisionError, OverflowError): return self.sub(crudos[1])
        a = [self.sub(x) for x in crudos]
        pl = lambda: [c for x in a for c in (_aplanar(x) if isinstance(x, list) else [x])]
        if nombre == "COUNT": return sum(1 for x in pl() if _esnum(x))
        if nombre == "SUM": return sum(_num(x) for x in pl() if _esnum(x))
        if nombre == "AVERAGE":
            n = [x for x in pl() if _esnum(x)]
            if not n: raise _ErrXl("sin números")
            return sum(n) / len(n)
        if nombre in ("MIN", "MAX"):
            n = [x for x in pl() if _esnum(x)]
            return (min(n) if nombre == "MIN" else max(n)) if n else 0
        if nombre == "ABS": return abs(_num(a[0]))
        if nombre == "ROUND": return _redondear(_num(a[0]), _num(a[1]))
        if nombre == "ROUNDUP": return _redondear(_num(a[0]), _num(a[1]), True) if _num(a[0]) >= 0 else -_redondear(-_num(a[0]), _num(a[1]), True)
        if nombre == "ISTEXT": return isinstance(a[0], str)
        if nombre == "ISNUMBER": return _esnum(a[0])
        if nombre == "AND": return all(_cond(x) for x in pl() if x is not None)
        if nombre == "OR": return any(_cond(x) for x in pl() if x is not None)
        if nombre == "NOT": return not _cond(a[0])
        if nombre == "LEN": return len(_txt(a[0]))
        if nombre == "LEFT": return _txt(a[0])[: int(_num(a[1])) if len(a) > 1 else 1]
        if nombre == "SUBSTITUTE": return _txt(a[0]).replace(_txt(a[1]), _txt(a[2]))
        if nombre == "ROWS": return len(a[0]) if isinstance(a[0], list) else 1
        if nombre == "COUNTBLANK": return sum(1 for x in pl() if x is None or x == "")
        if nombre == "COUNTIF": return sum(1 for x in _aplanar(a[0]) if _crit(x, a[1]))
        if nombre == "COUNTIFS":
            rangos = [_aplanar(a[j]) for j in range(0, len(a), 2)]
            return sum(1 for idx in range(len(rangos[0])) if all(_crit(rangos[j // 2][idx], a[j + 1]) for j in range(0, len(a), 2)))
        raise _ErrXl("función no soportada: " + nombre)


def _aplanar(x): return [c for fila in x for c in fila] if x and isinstance(x[0], list) else (x if isinstance(x, list) else [x])
def _esnum(x): return isinstance(x, (int, float)) and not isinstance(x, bool)


def _num(x):
    if x is None: return 0
    if isinstance(x, bool): return int(x)
    if _esnum(x): return x
    raise _ErrXl("texto en una cuenta")


def _txt(x):
    if x is None: return ""
    if isinstance(x, bool): return "TRUE" if x else "FALSE"
    if isinstance(x, float) and x == int(x): return str(int(x))
    return str(x)


def _cond(x):
    if isinstance(x, str): raise _ErrXl("texto como condición")
    return bool(x)


def _cmp(a, o, b):
    if a is None: a = "" if isinstance(b, str) else 0
    if b is None: b = "" if isinstance(a, str) else 0
    if isinstance(a, str) != isinstance(b, str):         # Excel: texto > número, siempre
        a, b = (1, 0) if isinstance(a, str) else (0, 1)
    elif isinstance(a, str): a, b = a.lower(), b.lower()
    return {"=": a == b, "<>": a != b, "<=": a <= b, ">=": a >= b, "<": a < b, ">": a > b}[o]


def _crit(x, c):
    m = re.fullmatch(r"(<>|<=|>=|=|<|>)?(.*)", _txt(c), re.S); o, v = m.group(1) or "=", m.group(2)
    try: vn = float(v)
    except ValueError: vn = None
    if vn is not None and _esnum(x): return _cmp(float(x), o, vn)
    if vn is not None and o == "=" : return False
    if x is None: return o == "<>" and v != ""
    if _esnum(x) or not isinstance(x, str): return o == "<>"
    return _cmp(x, o, v) if o in ("=", "<>") else False


def _valores_propios(ruta) -> dict:
    """{(HOJA, CELDA): valor} de todas las celdas con fórmula que este evaluador sabe calcular. Las demás no aparecen."""
    libro = _Libro(ruta); out, no_se = {}, []
    for ws in libro.wb:
        for fila in ws.iter_rows():
            for c in fila:
                if isinstance(c.value, str) and c.value.startswith("="):
                    try:
                        v = libro.celda(ws.title, c.coordinate)
                        if isinstance(v, (int, float, str, bool)): out[(ws.title.upper(), c.coordinate)] = v
                    except (_ErrXl, ZeroDivisionError, OverflowError, KeyError, ValueError, TypeError, RecursionError) as e:
                        no_se.append(f"{ws.title}!{c.coordinate}")
    return out, no_se


def _guardar_valores(ruta) -> list:
    """openpyxl guarda fórmulas sin su resultado y la vista previa (WhatsApp, Drive) muestra celdas vacías. Se
    calculan con el evaluador de arriba (Python puro: el contenedor de la API no trae `formulas` ni LibreOffice) y se
    escribe el resultado en el XML (<v>) junto a cada fórmula. Devuelve la lista de celdas con fórmula que NO quedaron con
    valor (vacía = todo bien); también las avisa por stderr. Excel igual recalcula todo al abrir."""
    import shutil, zipfile
    from xml.sax.saxutils import escape as esc
    import openpyxl
    tmp = str(ruta) + ".tmp"
    sin_valor = []
    try:
        valores, no_se = _valores_propios(ruta)
        nombres = openpyxl.load_workbook(ruta).sheetnames
        hechas = set()
        with zipfile.ZipFile(ruta) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                m = re.fullmatch(r"xl/worksheets/sheet(\d+)\.xml", item.filename)
                if m:
                    hoja = nombres[int(m.group(1)) - 1].upper()

                    def poner(mc):
                        celda, attrs, f = mc.group(1), mc.group(2), mc.group(3)
                        x = valores.get((hoja, celda.upper()))
                        if x is None:
                            return mc.group(0)
                        hechas.add((hoja, celda.upper()))
                        if isinstance(x, bool):
                            return f'<c r="{celda}"{attrs} t="b">{f}<v>{int(x)}</v></c>'
                        if isinstance(x, str):
                            return f'<c r="{celda}"{attrs} t="str">{f}<v>{esc(x)}</v></c>'
                        return f'<c r="{celda}"{attrs}>{f}<v>{repr(float(x)) if isinstance(x, float) else repr(x)}</v></c>'
                    data = re.sub(r'<c r="([A-Z]+\d+)"((?: s="\d+")?)(?: t="\w+")?>(<f>.*?</f>)<v ?/?>(?:</v>)?</c>',
                                  poner, data.decode("utf-8")).encode("utf-8")
                zout.writestr(item, data)
        shutil.move(tmp, ruta)
        sin_valor = list(no_se)
    except Exception as e:  # la entrega no se rompe por esto, pero se dice
        if os.path.exists(tmp):
            os.remove(tmp)
        print("Aviso: no se guardaron los valores calculados:", e, file=sys.stderr)
        return ["todas"]
    if sin_valor:
        print("Aviso: celdas con fórmula sin valor guardado (la vista previa las mostrará vacías):", ", ".join(sin_valor[:20]), file=sys.stderr)
    return sin_valor


# --- Ejemplo --------------------------------------------------------------------------------------------------
def _ejemplo(**extra) -> dict:
    cols = [
        {"enc": "Producto", "ancho": 30, "entrada": True},
        {"enc": "Costo en USD", "ancho": 14, "fmt": "#,##0.00", "entrada": True},
        {"enc": "Precio actual (Bs)", "ancho": 16, "fmt": "#,##0.00", "entrada": True},
        {"enc": "Costo de reponer (Bs)", "ancho": 18, "fmt": "#,##0.00"},
        {"enc": "Margen si repones hoy", "ancho": 16, "fmt": "0.0%"},
        {"enc": "Precio mínimo para tu margen (Bs)", "ancho": 20, "fmt": "#,##0.00"},
        {"enc": "¿Subir?", "ancho": 20},
    ]
    E = "{Dólar al que repones (Bs por USD)}"
    M = "{Margen que quieres mantener}"
    # Cada fórmula revisa lo que usa, entradas de arriba incluidas: si falta una, dice «revisar» y no da error.
    f = lambda cuerpo, req: f'=IF(COUNT({req})<{len(req.split(","))},"{FALTA}",{cuerpo})'
    filas = []
    datos = [("Taladro percutor (ejemplo)", 38.0, 520.0), ("Juego de brocas (ejemplo)", 6.5, 70.0),
             ("Candado grande (ejemplo)", None, 60.0), ("Cinta métrica (ejemplo)", 2.2, 25.0)]
    for nombre, usd, precio in datos:
        filas.append([nombre, usd, precio,
                      f(f"B{{r}}*{E}", f"B{{r}},{E}"),
                      f(f"(C{{r}}-D{{r}})/C{{r}}", "C{r},D{r}"),
                      f(f"D{{r}}/(1-{M})", f"D{{r}},{M}"),
                      f('IF(F{r}>C{r},"Subir","Tu precio ya cubre tu margen")', "C{r},F{r}")])
    hoja = {"nombre": "Precios con el dólar", "titulo": "¿Subo mis precios? Costo de reponer con el dólar de hoy",
            "nota": "Datos inventados de ejemplo. Cambia las celdas amarillas por las tuyas.",
            "entradas": [("Dólar al que repones (Bs por USD)", 9.2, "0.00",
                          "Usa el dólar al que te vende tu proveedor hoy."),
                         ("Margen que quieres mantener", 0.3, "0%")],
            "columnas": cols, "filas": filas, "totales": {}}
    d = {"skill": "subo-mis-precios", "titulo": "¿Subo mis precios?", "canal": "github", "pagado": False, "ejemplo": True,
         "como_usar": {"pasos": ["Escribe el dólar al que repones hoy y el margen que quieres mantener.",
                                 "Anota en cada producto su costo en dólares y su precio actual.",
                                 "Sube primero los que dicen «Subir», empezando por los de margen más bajo.",
                                 f"Si algo dice «{FALTA}», busca ese dato y escríbelo; el Excel no lo inventa."]},
         "cierre": "Con tu margen de vuelta, cada reposición te deja lo mismo que antes y puedes seguir creciendo sin "
                  "poner de tu bolsillo.",
         "hojas": [hoja]}
    d.update(extra)
    return d


def _ejemplos():
    sal = AQUI / "ejemplo"
    sal.mkdir(exist_ok=True)
    crear_libro(_ejemplo(), sal / "ejemplo-precios-con-el-dolar.xlsx")
    crear_libro(_ejemplo(pagado=True), sal / "ejemplo-precios-con-el-dolar-pagado.xlsx")
    print("Ejemplos en", sal)


if __name__ == "__main__":
    if sys.argv[1:] == ["--ejemplo"]:
        _ejemplos()
    else:
        sys.exit(__doc__)
