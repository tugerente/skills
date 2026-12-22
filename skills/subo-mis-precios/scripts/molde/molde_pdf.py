# /// script
# requires-python = ">=3.10"
# dependencies = ["reportlab>=4"]
# ///
"""Molde del PDF rotulado de tuGerente (etapa 1 de docs/PLAN.md).

El PDF lo arma este script, nunca la IA: la IA solo entrega el JSON con las secciones.

Uso:
    uv run pdf/molde_pdf.py entrada.json salida.pdf
    uv run pdf/molde_pdf.py --ejemplo            # genera pdf/ejemplo/*.pdf

Desde Python:
    from molde_pdf import generar_pdf
    generar_pdf(datos, "salida.pdf")

Forma del JSON (todo texto en español, para el dueño):
{
  "skill": "subo-mis-precios",              # slug; va en utm_campaign
  "titulo_skill": "¿Subo mis precios?",
  "canal": "claude",                        # whatsapp | github | claude | chatgpt
  "pagado": false,                          # true: sin oferta ni invitación a agendar (docs/upselling.md)
  "negocio": "Nombre del negocio",          # opcional
  "fecha": "19 de diciembre de 2026",       # opcional
  "ejemplo": false,                         # true: banda «EJEMPLO con datos inventados»
  "pie": {"texto": "...", "enlace": "https://..."},   # opcional: pie configurable (p. ej. variante catálogo)
  "decision":   {"pregunta": "...", "resumen": "..."},
  "numeros":    [{"etiqueta": "...", "valor": "Bs 120", "nota": "...", "requerido": true,
                  "depende_de_dato_faltante": false, "ayuda": "cómo conseguirlo"}],   # true: sale «revisar» si falta otro número requerido
  "veredicto":  {"semaforo": "verde|amarillo|rojo|no_se_puede_evaluar", "titulo": "...", "texto": "...",
                 "detalle": "..."},          # opcional: texto largo que va debajo del recuadro (p. ej. lo que dijo una mesa);
                                             # puede pasar de página y no sale sin veredicto
  "primer_paso": "...",
  "cierre_sin_veredicto": "...",              # opcional: línea tras el primer paso cuando no hay veredicto (no es oferta)
  "cierre":     "...",                       # opcional: una línea que muestra el siguiente nivel; sale siempre que haya veredicto
  "oferta":     {"titulo": "...", "texto": "..."},
  # Opcionales (sin ellos el PDF sale como siempre):
  "secciones":  {"decision": "1. La decisión", "numeros": "2. Los números", "veredicto": "3. El veredicto",
                 "primer_paso": "4. Tu primer paso", "oferta": "5. Para llevarlo más lejos"},   # cambia los títulos
  "ocultar_pregunta": false,                # true: no repite la pregunta bajo el título de la sección 1
  "falta_neutro": false,                    # true: «revisar» en gris, sin fondo rosado (para skills donde faltar no es un error)
  "leyenda": "...",                         # reemplaza la leyenda de colores bajo el veredicto
  "juntar_final": false,                    # true: primer paso, cierre y oferta no se cortan entre páginas
  "titulos_con_texto": false,               # true: cada título de sección queda en la misma hoja que el comienzo de su bloque (nunca añade hoja)
  "compacto": false,                        # true: menos relleno en filas, recuadros y títulos (cabe más por hoja)
  "formato_listas": false,                  # true: en los párrafos, cada línea que empieza con «- », «• » o «Riesgo:» sale como
                                            # ítem con viñeta, sangría colgante y un poco de aire entre ítems (el texto no cambia)
  "valor_semaforo": false                   # true: en «numeros», un valor Verde / Amarillo / Rojo sale en negrita y con su color
}
Hojas casi vacías: el molde prueba solo, sin pedírselo, menos aire vertical (modo compacto, y un poco menos de interlineado)
y/o arrancar una sección en hoja nueva, cuando la distribución normal deja una hoja con menos de unas 8 líneas (MIN_HOJA)
o la última con poco (HOJA_HOLGADA) que se pueda ahorrar. Elige lo más parecido a lo normal; los textos no cambian.
Reglas (CLAUDE.md, Conventions):
- Un dato que falta (ausente, null o texto vacío) se muestra «revisar». El 0 es un dato, no una falta.
- Si falta un número requerido (por defecto todos lo son) o no hay veredicto, el veredicto es
  «No se puede evaluar», nunca un semáforo inventado. En ese caso, si no viene primer paso, es «Consigue el dato que falta»,
  los números marcados «depende_de_dato_faltante» salen «revisar» y NO sale la oferta ni la invitación a agendar
  (docs/upselling.md); el encabezado y el pie se quedan.
"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path
from urllib.parse import urlencode

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageTemplate,
                                PageBreak, Paragraph, Spacer, Table, TableStyle)
from xml.sax.saxutils import escape

AQUI = Path(__file__).resolve().parent

# --- Marca (de tugerente-landing/docs/sistema-de-diseno.md y src/activos) --------------------------------------
# Hasta el lanzamiento de la nueva identidad el nombre se escribe «tuGerente» (marca.md, sección Nombre);
# después pasa a «tugerente». Es una sola constante para cambiarlo en un lugar.
MARCA = "tuGerente"
AVISO_IA = "Hecho con IA y con los datos que diste. Puede cometer errores: revisa las cifras antes de decidir."
_vf = AQUI / "VERSION"
VERSION_SKILL = _vf.read_text(encoding="utf-8").strip() if _vf.exists() else ""
CORAL = colors.HexColor("#ee4e4d")
CORAL_HONDO = colors.HexColor("#c8302f")
TINTA = colors.HexColor("#28293d")
GRIS = colors.HexColor("#555770")
NIEBLA = colors.HexColor("#f4f4f6")
LINEA = colors.HexColor("#e3e3ea")
VERDE = colors.HexColor("#04794a")
AMBAR = colors.HexColor("#8a5a00")  # no está en la paleta de la web: ámbar oscuro con contraste sobre blanco
LOGO = AQUI / "activos" / "logo.png"
MIN_HOJA = 75 * mm  # una hoja con menos contenido que esto (unas 8 líneas) se ve vacía: se reacomoda
HOJA_HOLGADA = 110 * mm  # si la última hoja llega a esto (algo menos de la mitad), se deja; por debajo se intenta ahorrar esa hoja

# --- Invitación a agendar (tuGerente, 2026-12-19) ------------------------------------------------------------------
CAL_URL = "https://cal.com/team/equipo-tugerente/agendemos-tu-demo-gratuita-web"
CANALES = ("whatsapp", "github", "claude", "chatgpt")
UTM_MEDIUM = "skill-pdf"
PREFIJO_CAMPANA = "skills-"  # utm_campaign = «skills-<slug>» (decisión de 2026-12-22)


def campana(skill: str) -> str:
    """utm_campaign de un skill: «skills-<slug>». Fuente única; no duplica el prefijo si ya viene."""
    return skill if skill.startswith(PREFIJO_CAMPANA) else PREFIJO_CAMPANA + skill

FALTA = "revisar"
NOTA_FALTA = "falta este dato"
LEYENDA_SEMAFORO = ("Verde: tus números te dan la razón. Amarillo: se puede, con algo que vigilar. "
                    "Rojo: tus números dicen que no. No se puede evaluar: falta un dato necesario.")
NO_EVALUAR = "No se puede evaluar"

SEMAFOROS = {
    "verde": ("Verde", VERDE),
    "amarillo": ("Amarillo", AMBAR),
    "rojo": ("Rojo", CORAL_HONDO),
    "no_se_puede_evaluar": (NO_EVALUAR, GRIS),
}

PIE_POR_DEFECTO = {"texto": f"Un diagnóstico de {MARCA} · tugerente.com", "enlace": "https://tugerente.com"}


SECCIONES = {"decision": "1. La decisión", "numeros": "2. Los números", "veredicto": "3. El veredicto",
             "primer_paso": "4. Tu primer paso", "oferta": "5. Para llevarlo más lejos"}


def url_agenda(canal: str, skill: str) -> str:
    """cal.com con UTM: source = canal, medium = skill-pdf, campaign = skills-<skill>."""
    if canal not in CANALES:
        raise ValueError(f"canal «{canal}» no válido; usa uno de {CANALES}")
    if not skill or not all(c.isalnum() or c in "-_" for c in skill):
        raise ValueError("«skill» debe ser un nombre corto sin espacios (ej. subo-mis-precios)")
    q = urlencode({"utm_source": canal, "utm_medium": UTM_MEDIUM, "utm_campaign": campana(skill)})
    return f"{CAL_URL}?{q}"


def _falta(v) -> bool:
    """Falta = ausente, None o texto vacío. El 0 (o 0.0) es un dato."""
    return v is None or (isinstance(v, str) and not v.strip())


def _txt(v) -> str:
    return FALTA if _falta(v) else str(v)


def _p(texto: str) -> str:
    return escape(texto).replace("\n", "<br/>")


_ITEM_LISTA = ("- ", "• ", "Riesgo:")


def _es_item(linea: str) -> bool:
    return linea.lstrip().startswith(_ITEM_LISTA)


def _bloque(texto: str, estilo: ParagraphStyle, listas: bool) -> list:
    """Párrafo(s) de un texto. Con `listas` apagado es exactamente `[Paragraph(_p(texto), estilo)]`.
    Encendido, las líneas que empiezan con «- », «• » o «Riesgo:» pasan a ítems con viñeta y sangría colgante;
    las demás líneas siguen juntas con salto de línea, como siempre. Ninguna palabra cambia (solo se quita el «- »/«• »
    que se cambia por la viñeta dibujada)."""
    lineas = texto.split("\n")
    if not listas or not any(_es_item(x) for x in lineas):
        return [Paragraph(_p(texto), estilo)]
    out, normales = [], []

    def vaciar(sigue_lista: bool):
        if normales:
            e = ParagraphStyle(estilo.name + "_l", parent=estilo, spaceAfter=4) if sigue_lista else estilo
            out.append(Paragraph(_p("\n".join(normales)), e))
            normales.clear()

    for n, linea in enumerate(lineas):
        if not _es_item(linea):
            normales.append(linea)
            continue
        vaciar(True)
        t = linea.lstrip()
        marca = t[:2] in ("- ", "• ")
        cuerpo = t[2:].lstrip() if marca else t
        ultimo = n == len(lineas) - 1
        e = ParagraphStyle(estilo.name + "_i", parent=estilo, leftIndent=14, bulletIndent=3,
                           bulletFontName=estilo.fontName, bulletFontSize=estilo.fontSize,
                           spaceAfter=0 if ultimo else 3.5)
        out.append(Paragraph(_p(cuerpo), e, bulletText="•"))
    vaciar(False)
    return out


# --- Fuentes -------------------------------------------------------------------------------------------------------
def _registrar_fuentes() -> tuple[str, str]:
    reg, neg = AQUI / "fuentes" / "SchibstedGrotesk-Regular.ttf", AQUI / "fuentes" / "SchibstedGrotesk-Bold.ttf"
    if reg.exists() and neg.exists():
        if "SG" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("SG", str(reg)))
            pdfmetrics.registerFont(TTFont("SG-B", str(neg)))
            pdfmetrics.registerFontFamily("SG", normal="SG", bold="SG-B", italic="SG", boldItalic="SG-B")
        return "SG", "SG-B"
    # Sin las fuentes el PDF saldría fuera de marca: se detiene con un mensaje claro (no cae a Helvetica callado).
    raise SystemExit(f"Faltan las fuentes de la marca en {AQUI / 'fuentes'}. Reinstala el skill completo "
                     "o entrega la versión en texto.")


def _estilos(f: str, fb: str) -> dict[str, ParagraphStyle]:
    base = dict(fontName=f, textColor=TINTA, leading=15, fontSize=10.5, alignment=TA_LEFT)
    return {
        "cuerpo": ParagraphStyle("cuerpo", **base),
        "pequeno": ParagraphStyle("pequeno", **{**base, "fontSize": 8.5, "leading": 11, "textColor": GRIS}),
        "titulo": ParagraphStyle("titulo", **{**base, "fontName": fb, "fontSize": 22, "leading": 26}),
        "sub": ParagraphStyle("sub", **{**base, "textColor": GRIS, "fontSize": 10}),
        "seccion": ParagraphStyle("seccion", **{**base, "fontName": fb, "fontSize": 13, "leading": 16,
                                                "spaceBefore": 14, "spaceAfter": 5}),
        "etiqueta": ParagraphStyle("etiqueta", **{**base, "fontName": fb, "fontSize": 10}),
        "falta": ParagraphStyle("falta", **{**base, "fontName": fb, "textColor": CORAL_HONDO}),
        "falta_neutra": ParagraphStyle("falta_neutra", **{**base, "fontName": fb, "textColor": GRIS}),
        "boton": ParagraphStyle("boton", **{**base, "fontName": fb, "textColor": colors.white, "alignment": 1}),
    }


class _LienzoNumerado(rl_canvas.Canvas):
    """Dibuja el pie con «Página n de N» en cada página (se conoce N al final)."""
    pie = PIE_POR_DEFECTO
    fuentes = ("Helvetica", "Helvetica-Bold")
    avisos_por_pagina: dict = {}  # opcional: {n.º de página: texto} reemplaza el aviso de IA en esa página (hoja para otra persona)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._paginas: list[dict] = []

    def showPage(self):
        if self.pie.get("enlace"):  # el enlace se registra aquí (una vez por página); el texto, al final
            f, _ = self.fuentes
            self.linkURL(self.pie["enlace"], (18 * mm, 9.5 * mm, 18 * mm + self.stringWidth(self.pie["texto"], f, 8.5), 14 * mm))
        self._paginas.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._paginas)
        for estado in self._paginas:
            self.__dict__.update(estado)
            self._pie(total)
            super().showPage()
        super().save()

    def _pie(self, total: int):
        w, _ = A4
        f, _fb = self.fuentes
        self.setStrokeColor(LINEA)
        self.setLineWidth(0.6)
        self.line(18 * mm, 16 * mm, w - 18 * mm, 16 * mm)
        self.setFont(f, 8.5)
        self.setFillColor(GRIS)
        texto = self.pie["texto"]
        self.drawString(18 * mm, 11 * mm, texto)
        self.drawRightString(w - 18 * mm, 11 * mm, f"Página {self._pageNumber} de {total}")
        aviso = self.avisos_por_pagina.get(self._pageNumber) or AVISO_IA  # decisión de tuGerente (2026-12-21): aviso fijo en cada PDF
        version = f"Versión {VERSION_SKILL}" if VERSION_SKILL else ""  # solo en el skill empaquetado (scripts/molde/VERSION): para reconocer copias viejas
        tam_v = 6
        ancho_v = pdfmetrics.stringWidth(version, f, tam_v) if version else 0
        libre = (w - 36 * mm) - ancho_v - (4 * mm if version else 0)  # el aviso y la versión caben en la misma línea, sin pisarse
        tam = 6.5
        while tam > 5 and pdfmetrics.stringWidth(aviso, f, tam) > libre:
            tam -= 0.25
        self.setFont(f, tam)
        self.drawString(18 * mm, 7 * mm, aviso)
        if version:
            self.setFont(f, tam_v)
            self.drawRightString(w - 18 * mm, 7 * mm, version)


def _caja(contenido, fondo=NIEBLA, borde=LINEA, ancho=174 * mm, pad=10):
    t = Table([[contenido]], colWidths=[ancho])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fondo),
        ("BOX", (0, 0), (-1, -1), 0.6, borde),
        ("ROUNDEDCORNERS", [8, 8, 8, 8]),
        ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad),
        ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad),
    ]))
    return t


def normalizar(d: dict) -> dict:
    """Aplica las reglas de datos faltantes y devuelve lo que se va a imprimir. No inventa nada."""
    dec = d.get("decision") or {}
    numeros = []
    faltan, ayudas = [], []
    for n in d.get("numeros") or []:
        et = n.get("etiqueta")
        falta = _falta(n.get("valor"))
        requerido = n.get("requerido", True)
        if falta and requerido:
            faltan.append(_txt(et))
        nota = n.get("nota") or (NOTA_FALTA if falta else "")
        if falta and requerido and not _falta(n.get("ayuda")):
            ayudas.append(n["ayuda"].strip())
        numeros.append({"etiqueta": _txt(et), "valor": _txt(n.get("valor")), "nota": nota,
                        "falta": falta, "depende": bool(n.get("depende_de_dato_faltante"))})
    v = d.get("veredicto") or {}
    sem = v.get("semaforo")
    if sem not in SEMAFOROS or faltan:
        # Compuerta: sin lo necesario, no hay semáforo.
        sem = "no_se_puede_evaluar"
    primer_paso = _txt(d.get("primer_paso"))
    if sem == "no_se_puede_evaluar" and faltan:
        lista = ", ".join(x[:1].lower() + x[1:] for x in faltan)  # minúscula a media frase
        volver = _txt(d.get("volver")) if not _falta(d.get("volver")) else "vuelve a hacer el diagnóstico"
        texto = f"Cuando {'los' if len(faltan) > 1 else 'lo'} tengas, {volver}."  # la lista va solo en el primer paso
        varios = len(faltan) > 1
        titulo = "Faltan estos datos para darte el veredicto" if varios else "Falta un dato para darte el veredicto"
        if _falta(d.get("primer_paso")):  # lo que escribió el modelo no se pisa; la lista genérica solo si no viene
            primer_paso = " ".join([("Consigue los datos que faltan: " if varios else "Consigue el dato que falta: ")
                                    + lista + "."] + ayudas)
        for n in numeros:  # lo que depende del dato faltante no se calcula ni se muestra
            if n["depende"] and not n["falta"]:
                n["valor"], n["falta"], n["nota"] = FALTA, True, NOTA_FALTA
    else:
        titulo = v.get("titulo") if not _falta(v.get("titulo")) else (SEMAFOROS[sem][0])
        texto = v.get("texto") if not _falta(v.get("texto")) else (
            "Aún no hay un veredicto para este caso." if sem == "no_se_puede_evaluar" else FALTA)
    return {
        "decision": {"pregunta": _txt(dec.get("pregunta")), "resumen": _txt(dec.get("resumen"))},
        "numeros": numeros,
        "veredicto": {"semaforo": sem, "titulo": titulo, "texto": texto,
                      "chip_texto": v.get("chip_texto") if isinstance(v.get("chip_texto"), str) and v.get("chip_texto").strip() else None,
                      "detalle": "" if sem == "no_se_puede_evaluar" or _falta(v.get("detalle")) else v["detalle"]},
        "primer_paso": primer_paso,
        "oferta": d.get("oferta") or {},
        "cierre": "" if _falta(d.get("cierre")) else d["cierre"],
        "cierre_sin_veredicto": "" if _falta(d.get("cierre_sin_veredicto")) else d["cierre_sin_veredicto"],
        "con_veredicto": sem != "no_se_puede_evaluar",  # sin veredicto no sale la oferta (docs/upselling.md)
    }


class _TituloUnido(KeepTogether):
    """Título de sección + el bloque que le sigue. Es un KeepTogether, salvo que el bloque sea una sola pieza que
    puede partirse (tabla larga, párrafo largo): entonces basta con que quepan el título y el primer trozo del bloque
    (una fila, dos líneas), y el resto sigue en la hoja siguiente. Un KeepTogether puro mandaba la sección entera
    a la hoja 2 aunque la tabla pudiera partirse, y eso añadía una hoja que no hacía falta."""

    def split(self, aW, aH):
        if getattr(self, "_wrapInfo", None) != (aW, aH):
            self.wrap(aW, aH)
        titulo, cuerpo = self._content[0], self._content[1:]
        if self._H > aH and len(cuerpo) == 1:
            _, ht = titulo.wrap(aW, aH)
            libre = aH - ht - titulo.getSpaceAfter() - cuerpo[0].getSpaceBefore()
            if libre > 0 and cuerpo[0].split(aW, libre):
                return self._content[:]  # caben el título y el primer trozo: nada de saltar de hoja
        return super().split(aW, aH)


def _unir_titulos(historia: list, estilo_seccion) -> list:
    """Une cada título de sección con el primer bloque que le sigue (_TituloUnido): el título nunca queda solo al pie
    de una hoja, y la sección no salta de hoja si cabe su comienzo."""
    out, i = [], 0
    while i < len(historia):
        f = historia[i]
        if getattr(f, "style", None) is estilo_seccion and i + 1 < len(historia):
            sig = historia[i + 1]
            # un KeepTogether dentro de otro mide «infinito» y empuja todo a la hoja siguiente: se abre el de adentro
            out.append(_TituloUnido([f] + (list(sig._content) if isinstance(sig, KeepTogether) else [sig])))
            i += 2
        else:
            out.append(f)
            i += 1
    return out


def generar_pdf(datos: dict, salida: str | Path) -> Path:
    """Genera el PDF en `salida` a partir de `datos` (ver el docstring del módulo)."""
    canal, skill = datos.get("canal"), datos.get("skill")
    pagado = bool(datos.get("pagado", False))
    agenda = None if pagado else url_agenda(canal, skill)  # valida canal y skill también si es pagado
    if pagado:
        url_agenda(canal, skill)
    d = normalizar(datos)
    if not LOGO.exists():
        raise SystemExit(f"Falta el logo de la marca ({LOGO}). Reinstala el skill completo o entrega la versión en texto.")
    f, fb = _registrar_fuentes()
    pie = {**PIE_POR_DEFECTO, **(datos.get("pie") or {})}
    titulo_skill = datos.get("titulo_skill") or "Diagnóstico"
    SEC = {**SECCIONES, **(datos.get("secciones") or {})}
    listas = bool(datos.get("formato_listas"))  # opción: líneas con «- », «• » o «Riesgo:» salen como lista
    estilo_falta = "falta_neutra" if datos.get("falta_neutro") else "falta"

    class Lienzo(_LienzoNumerado):
        pass
    Lienzo.pie, Lienzo.fuentes = pie, (f, fb)
    Lienzo.avisos_por_pagina = {int(k): v for k, v in (datos.get("aviso_ia_por_pagina") or {}).items()}

    def encabezado(c, doc):
        w, h = A4
        c.saveState()
        if LOGO.exists():
            c.drawImage(str(LOGO), 18 * mm, h - 20 * mm, width=33 * mm, height=6.6 * mm, mask="auto",
                        preserveAspectRatio=True)
        else:
            c.setFont(fb, 13); c.setFillColor(CORAL); c.drawString(18 * mm, h - 17 * mm, MARCA)
        c.setFont(f, 8.5); c.setFillColor(GRIS)
        c.drawRightString(w - 18 * mm, h - 17 * mm, f"Diagnóstico gratis · {titulo_skill}" if not pagado else titulo_skill)
        c.setStrokeColor(CORAL); c.setLineWidth(1.2)
        c.line(18 * mm, h - 23 * mm, w - 18 * mm, h - 23 * mm)
        c.restoreState()

    def historia(nivel: int, corte: int | None) -> list:
        """La lista de bloques. `nivel` 0 = como siempre; 1 = modo compacto; 2 = compacto y con un poco menos de aire
        entre líneas. `corte` = sección (2 a 5) que arranca en hoja nueva, o None. Ningún texto cambia."""
        E = _estilos(f, fb)
        compacto = bool(datos.get("compacto")) or nivel >= 1  # opción: menos relleno; apagada, todo queda como siempre
        if nivel >= 2:
            for e in E.values():
                if e.leading == 15:
                    e.leading = 13.5
            E["pequeno"].leading = 10.5
        pad_fila, pad_caja = (3, 6) if compacto else (6, 10)
        if compacto:
            E["seccion"].spaceBefore, E["seccion"].spaceAfter = 8, 3
        S = []
        if datos.get("ejemplo"):
            S.append(_caja(Paragraph("<b>EJEMPLO con datos inventados.</b> Ningún dato de este documento es de un negocio real.",
                                     E["cuerpo"]), fondo=colors.HexColor("#fff6e0"), borde=colors.HexColor("#e8c77a"), pad=7))
            S.append(Spacer(1, 8))
        S.append(Paragraph(_p(titulo_skill), E["titulo"]))
        sub = " · ".join(x for x in (datos.get("negocio"), datos.get("fecha")) if not _falta(x))
        if sub:
            S.append(Paragraph(_p(sub), E["sub"]))

        # 1. Decisión
        S.append(Paragraph(_p(SEC["decision"]), E["seccion"]))
        dec = d["decision"]
        if not datos.get("ocultar_pregunta"):
            S.append(Paragraph(_p(dec["pregunta"]), E["falta" if dec["pregunta"] == FALTA else "etiqueta"]))
            S.append(Spacer(1, 3))
        S.extend(_bloque(dec["resumen"], E["falta" if dec["resumen"] == FALTA else "cuerpo"], listas))

        # 2. Números
        if corte == 2:
            S.append(PageBreak())
        S.append(Paragraph(_p(SEC["numeros"]), E["seccion"]))
        if d["numeros"]:
            filas, est = [], [("LINEBELOW", (0, 0), (-1, -1), 0.5, LINEA), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                              ("TOPPADDING", (0, 0), (-1, -1), pad_fila), ("BOTTOMPADDING", (0, 0), (-1, -1), pad_fila),
                              ("LEFTPADDING", (0, 0), (-1, -1), 4)]
            for i, n in enumerate(d["numeros"]):
                valor = Paragraph(_p(n["valor"]), E[estilo_falta if n["falta"] else "cuerpo"])
                clave_color = {"verde": "verde", "amarillo": "amarillo", "rojo": "rojo"}.get(n["valor"].strip().lower())
                if datos.get("valor_semaforo") and clave_color and not n["falta"]:
                    valor = Paragraph(f'<font color="{SEMAFOROS[clave_color][1].hexval().replace("0x", "#")}"><b>{_p(n["valor"])}</b></font>',
                                      E["cuerpo"])
                filas.append([Paragraph(_p(n["etiqueta"]), E["etiqueta"]),
                              valor,
                              Paragraph(_p(n["nota"]), E["pequeno"])])
                if n["falta"] and not datos.get("falta_neutro"):
                    est.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fdecec")))
            t = Table(filas, colWidths=[62 * mm, 40 * mm, 72 * mm])
            t.setStyle(TableStyle(est))
            S.append(t)
        else:
            S.append(Paragraph(FALTA, E["falta"]))

        # 3. Veredicto
        if corte == 3:
            S.append(PageBreak())
        S.append(Paragraph(_p(SEC["veredicto"]), E["seccion"]))
        ve = d["veredicto"]
        etiqueta, color = SEMAFOROS[ve["semaforo"]]
        chip = Paragraph(f'<font color="{color.hexval().replace("0x", "#")}"><b>{_p((ve.get("chip_texto") or etiqueta).upper())}</b></font>', E["cuerpo"])  # chip_texto (opcional): el texto del chip en vez de VERDE/AMARILLO/ROJO
        cuerpo = [chip, Spacer(1, 3), Paragraph(f"<b>{_p(ve['titulo'])}</b>", E["cuerpo"]), Spacer(1, 2),
                  *_bloque(ve["texto"], E["cuerpo"], listas)]
        S.append(KeepTogether([_caja(cuerpo, fondo=colors.white, borde=color, pad=pad_caja), Spacer(1, 4),
                               Paragraph(_p(datos.get("leyenda") or LEYENDA_SEMAFORO), E["pequeno"])]))
        for parrafo in (ve["detalle"].split("\n\n") if ve["detalle"] else []):  # puede pasar de página
            S.append(Spacer(1, 6))
            S.extend(_bloque(parrafo, E["cuerpo"], listas))

        # 4. Primer paso
        if corte == 4:
            S.append(PageBreak())
        i4 = len(S)
        S.append(Paragraph(_p(SEC["primer_paso"]), E["seccion"]))
        S.extend(_bloque(d["primer_paso"], E["falta" if d["primer_paso"] == FALTA else "cuerpo"], listas))
        if d["con_veredicto"] and d["cierre"]:  # el siguiente nivel: sale con veredicto, gratis o pagado
            S.append(Spacer(1, 6))
            S.extend(_bloque(d["cierre"], E["cuerpo"], listas))
        elif not d["con_veredicto"] and d["cierre_sin_veredicto"]:  # lo que se gana al conseguir el dato (no es oferta)
            S.append(Spacer(1, 6))
            S.extend(_bloque(d["cierre_sin_veredicto"], E["cuerpo"], listas))

        # 5. Oferta + invitación (solo gratis)
        if not pagado and d["con_veredicto"]:
            of = d["oferta"]
            titulo5 = Paragraph(_p(SEC["oferta"]), E["seccion"])
            bloque = []
            if not _falta(of.get("titulo")):
                bloque.append(Paragraph(f"<b>{_p(of['titulo'])}</b>", E["cuerpo"]))
                bloque.append(Spacer(1, 3))
            bloque.extend(_bloque(of.get("texto") if not _falta(of.get("texto")) else
                                  f"Si quieres saber cada día qué vendes, qué te falta y cuánto ganas, en {MARCA} lo vemos contigo.",
                                  E["cuerpo"], listas))
            bloque.append(Spacer(1, 8))
            boton = Table([[Paragraph(f'<a href="{escape(agenda)}" color="white">Agenda tu demo gratuita</a>', E["boton"])]],
                          colWidths=[62 * mm], rowHeights=[10 * mm])
            boton.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CORAL_HONDO), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                       ("ROUNDEDCORNERS", [8, 8, 8, 8])]))
            boton.hAlign = "LEFT"
            bloque.append(boton)
            bloque.append(Spacer(1, 5))
            bloque.append(Paragraph(f'<a href="{escape(agenda)}" color="#004fc5">cal.com/team/equipo-tugerente</a>',
                                    E["pequeno"]))
            if corte == 5:
                S.append(PageBreak())
            S.append(KeepTogether([titulo5, _caja(bloque, pad=pad_caja)]))

        if datos.get("juntar_final"):  # primer paso, cierre y oferta en la misma página (no se cortan entre páginas)
            bloque_final = S[i4:]
            del S[i4:]
            S.append(KeepTogether(bloque_final))

        if datos.get("titulos_con_texto"):  # cada título de sección va unido al bloque que le sigue (recuadro, tabla o párrafo)
            S = _unir_titulos(S, E["seccion"])
        return S

    class _Doc(BaseDocTemplate):
        def _medir(self):  # cuánto se llenó cada hoja (para elegir la distribución de abajo)
            if self.frame is not None:
                self.usado[self.page] = max(self.usado.get(self.page, 0), self.bottomMargin + self.height - self.frame._y)

        def afterFlowable(self, fl):
            self._medir()

        def handle_frameEnd(self, resume=0):
            self._medir()
            super().handle_frameEnd(resume)

    def construir(S: list, destino) -> dict:
        doc = _Doc(destino, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                   topMargin=28 * mm, bottomMargin=22 * mm, title=f"{titulo_skill} · {MARCA}",
                   author=MARCA, subject=titulo_skill)
        doc.usado = {}
        doc.addPageTemplates([PageTemplate(id="p", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width,
                                                                 doc.height, id="f", leftPadding=0, rightPadding=0,
                                                                 topPadding=0, bottomPadding=0)], onPage=encabezado)])
        doc.build(S, canvasmaker=Lienzo)
        return doc.usado

    # Sin hojas casi vacías: si la distribución de siempre deja una hoja (sobre todo la última) con muy poco, se prueban
    # menos aire vertical (modo compacto) y/o arrancar una sección en hoja nueva, y se elige lo más parecido a lo de
    # siempre que no deje ninguna hoja casi vacía. Los textos no cambian; solo dónde cae el salto de hoja.
    # Si nada lo logra, gana la que deja la hoja más llena (la de siempre si ninguna mejora).
    candidatos = [(n, c) for n in (0, 1, 2) for c in (None, 5, 4, 3, 2)]
    resultados = []
    for idx, (n, c) in enumerate(candidatos):
        buf = io.BytesIO()
        usado = construir(historia(n, c), buf)
        paginas, poca = len(usado), min(usado.values())
        valido = paginas == 1 or poca >= MIN_HOJA
        clave = (0, paginas, idx) if valido else (1, -poca, idx)
        resultados.append((clave, buf.getvalue()))
        if idx == 0 and valido and (paginas == 1 or usado[max(usado)] >= HOJA_HOLGADA):
            break  # ya estaba bien: no se toca
    Path(salida).write_bytes(min(resultados, key=lambda t: t[0])[1])
    return Path(salida)


# --- Ejemplo -------------------------------------------------------------------------------------------------------
def _ejemplo_precios(**extra) -> dict:
    """Caso inventado de «¿Subo mis precios?»: el dólar sube el costo de reponer. Las cifras se calculan aquí."""
    tc_compra, tc_repone = 6.96, 9.20            # Bs por USD: al que compró y al que repone hoy (inventados)
    costo_usd, precio_actual = 10.0, 100.0       # costo del producto en USD y precio de venta en Bs (inventados)
    costo_compra, costo_reponer = costo_usd * tc_compra, costo_usd * tc_repone
    margen_hoy = (precio_actual - costo_compra) / precio_actual
    margen_reponiendo = (precio_actual - costo_reponer) / precio_actual
    objetivo = margen_hoy
    precio_nuevo = costo_reponer / (1 - objetivo)
    alza = precio_nuevo / precio_actual - 1
    precio_tramo = precio_actual * (1 + alza / 2)  # primer tramo: la mitad del aumento
    perdida_max = alza / (alza + margen_reponiendo) if (alza + margen_reponiendo) else None  # ventas que puede perder
    # Formato de Bolivia: coma decimal, punto de miles.
    coma = lambda t: t.replace(",", "_").replace(".", ",").replace("_", ".")
    bs = lambda x: coma(f"Bs {x:,.2f}")
    pc = lambda x: coma(f"{x * 100:.1f} %")
    numeros = [
        {"etiqueta": "Costo con el dólar al que compraste", "valor": bs(costo_compra), "nota": coma(f"{tc_compra:.2f}") + " Bs por USD, el dólar de tu última compra (ejemplo)"},
        {"etiqueta": "Costo de reponer hoy", "valor": bs(costo_reponer), "nota": coma(f"{tc_repone:.2f}") + " Bs por USD, el dólar al que repones hoy (ejemplo)"},
        {"etiqueta": "Margen con el costo de compra", "valor": pc(margen_hoy), "nota": f"Precio actual {bs(precio_actual)}"},
        {"etiqueta": "Margen real si repones hoy", "valor": pc(margen_reponiendo), "nota": "Es el que te queda al volver a comprar", "depende_de_dato_faltante": True},
        {"etiqueta": "Precio sugerido para mantener tu margen", "valor": bs(precio_nuevo), "nota": f"Sube {pc(alza)}", "depende_de_dato_faltante": True},
        {"etiqueta": "Cuántas unidades menos puedes vender y aun así te conviene subir", "valor": pc(perdida_max),
         "nota": "Comparado con no subir el precio",
         "depende_de_dato_faltante": True},
        {"etiqueta": "Qué hace tu competencia", "valor": None, "requerido": False,
         "nota": "Aún no tenemos este dato; cuando lo sepas, afina el aumento"},
    ]
    d = {
        "skill": "subo-mis-precios", "titulo_skill": "¿Subo mis precios?", "canal": "claude", "pagado": False,
        "negocio": "Ferretería Ejemplo (negocio inventado)", "fecha": "19 de diciembre de 2026", "ejemplo": True,
        "decision": {"pregunta": "¿Subo el precio del producto estrella de mi ferretería?",
                     "resumen": "Compras en dólares y el dólar al que repones hoy es más caro que el de tu última compra. "
                                "Quieres saber si subir el precio y cuánto."},
        "numeros": numeros,
        "veredicto": {"semaforo": "amarillo", "titulo": "Sí conviene subir, y conviene hacerlo por tramos",
                      "texto": f"Si repones hoy, tu margen real baja de {pc(margen_hoy)} a {pc(margen_reponiendo)}. "
                               f"Subir a {bs(precio_nuevo)} lo devuelve a donde estaba. Puedes vender hasta "
                               f"{pc(perdida_max)} menos unidades de este producto y aun así ganar lo mismo que sin subir. "
                               "Falta saber qué cobra tu competencia: por eso es amarillo y no verde."},
        "primer_paso": f"Esta semana sube primero la mitad del aumento: de {bs(precio_actual)} a {bs(precio_tramo)} "
                       f"({pc(alza / 2)} más). Mira cuánto vendes durante siete días. "
                       f"Si vendes casi igual, sube el resto hasta {bs(precio_nuevo)}. Si el aumento te preocupa con tus clientes de "
                       "siempre, avísales antes con este mensaje: «Hola, te aviso que desde el lunes ajustamos el precio por el "
                       "dólar. Seguimos con la misma calidad y atención. Gracias por tu confianza».",
        "cierre": "Con tu margen de vuelta, cada reposición te deja lo mismo que antes y puedes seguir creciendo sin "
                  "poner de tu bolsillo.",
        "cierre_sin_veredicto": "Con ese dato sabrás cuánto subir para que cada reposición te deje lo mismo que antes.",
        "oferta": {"titulo": "Todos tus productos, cada día",
                   "texto": f"Este cálculo lo hiciste para un producto. En {MARCA} tus compras y tus ventas quedan en un "
                            "solo lugar, y ves cada día qué vendes, qué te falta y cuánto ganas, con acompañamiento "
                            "desde la implementación."},
    }
    d.update(extra)
    return d


def _ejemplos() -> None:
    sal = AQUI / "ejemplo"
    sal.mkdir(exist_ok=True)
    gratis = _ejemplo_precios()
    generar_pdf(gratis, sal / "ejemplo-subo-mis-precios.pdf")
    generar_pdf(_ejemplo_precios(pagado=True), sal / "ejemplo-subo-mis-precios-pagado.pdf")
    # Caso con un dato requerido faltante: el veredicto debe ser «No se puede evaluar».
    sin = _ejemplo_precios()
    sin["numeros"][1] = {"etiqueta": "Costo de reponer hoy", "valor": None, "nota": "Aún no tenemos este dato: a qué dólar repones",
                        "ayuda": "Pregúntale a tu proveedor a qué dólar te vende hoy."}
    generar_pdf(sin, sal / "ejemplo-sin-dato.pdf")
    # Prueba técnica (NO es un ejemplo para publicar): 2 páginas para comprobar el pie en cada página.
    largo = _ejemplo_precios()
    largo["numeros"] = largo["numeros"] * 4
    largo["primer_paso"] += " " + ("Detalle de ejemplo para alargar la página. " * 60)
    generar_pdf(largo, sal / "prueba-paginas-largas.pdf")
    print("Ejemplos en", sal)


if __name__ == "__main__":
    if sys.argv[1:] == ["--ejemplo"]:
        _ejemplos()
    elif len(sys.argv) == 3:
        generar_pdf(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2])
        print("PDF:", sys.argv[2])
    else:
        sys.exit(__doc__)
