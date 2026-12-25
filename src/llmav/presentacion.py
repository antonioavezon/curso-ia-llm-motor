"""Plantillas PPTX. Reciben contenido y devuelven diapositivas editables.

Cada plantilla se divide en elementos con nombre. El video se arma renderizando la misma
diapositiva con más elementos visibles en cada paso, así PPTX y video coinciden siempre.
"""
from __future__ import annotations
import re
from functools import lru_cache
from pathlib import Path
from PIL import ImageFont
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_TICK_MARK
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt
from .modelo import Capsula, Escena, Naturaleza
from .util import RAIZ, ErrorProduccion, config

ANCHO, ALTO = 13.333, 7.5
M = 0.9  # margen lateral
FUENTES = {("Montserrat", False): "Montserrat-Regular.otf", ("Montserrat", True): "Montserrat-Bold.otf",
           ("Source Code Pro", False): "SourceCodePro-Regular.otf", ("Source Code Pro", True): "SourceCodePro-Bold.otf",
           ("Open Sans", False): "OpenSans-Regular.ttf", ("Open Sans", True): "OpenSans-Bold.ttf"}


@lru_cache(256)
def _fuente(familia, negrita, pt):
    return ImageFont.truetype(str(RAIZ / "recursos/fuentes" / FUENTES[familia, negrita]), pt * 10)


def _lineas(texto, familia, negrita, pt, ancho_in):
    f, limite, n = _fuente(familia, negrita, pt), ancho_in * 720, 0
    for parrafo in texto.split("\n"):
        actual = ""
        n += 1
        for pal in parrafo.split():
            if f.getlength(pal) > limite:
                return 999
            prueba = f"{actual} {pal}".strip()
            if f.getlength(prueba) > limite:
                n, actual = n + 1, pal
            else:
                actual = prueba
    return n


def ajustar(texto, familia, negrita, w, h, maximo, minimo=16) -> int:
    """Mayor tamaño que cabe, con 4 % de holgura. Falla antes que cortar texto."""
    for pt in range(maximo, minimo - 1, -1):
        if _lineas(texto, familia, negrita, pt, w * 0.96) * pt * 1.25 / 72 <= h:
            return pt
    raise ErrorProduccion(f"El texto no cabe ni a {minimo} pt: «{texto[:60]}»")


class Lienzo:
    def __init__(self, slide, visibles):
        self.s, self.visibles, self.id = slide, visibles, config("identidad")

    def ve(self, elemento) -> bool:
        return self.visibles is None or elemento in self.visibles

    def color(self, c):
        return RGBColor.from_string(self.id["colores"][c])

    def fondo(self, c):
        self.s.background.fill.solid()
        self.s.background.fill.fore_color.rgb = self.color(c)

    def forma(self, x, y, w, h, relleno=None, borde=None, tipo=MSO_SHAPE.RECTANGLE, nombre=""):
        f = self.s.shapes.add_shape(tipo, Inches(x), Inches(y), Inches(w), Inches(h))
        f.shadow.inherit = False
        for ref in f._element.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef"):
            ref.set("idx", "0")  # LibreOffice dibuja la sombra del tema aunque no se herede
        if relleno:
            f.fill.solid(); f.fill.fore_color.rgb = self.color(relleno)
        else:
            f.fill.background()
        if borde:
            f.line.color.rgb = self.color(borde); f.line.width = Pt(1.5)
        else:
            f.line.fill.background()
        f.name = nombre or f.name
        return f

    def texto(self, t, x, y, w, h, maximo, color="tinta", titulo=False, negrita=None, alinear="izq", ancla="arriba", nombre="", pt=None):
        negrita = titulo if negrita is None else negrita
        fam = self.id["titulo" if titulo else "texto"]
        pt = pt or ajustar(t, fam, negrita, w, h, maximo)
        c = self.s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        c.name = nombre or c.name
        tf = c.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = {"arriba": MSO_ANCHOR.TOP, "medio": MSO_ANCHOR.MIDDLE, "abajo": MSO_ANCHOR.BOTTOM}[ancla]
        for i, linea in enumerate(t.split("\n")):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = {"izq": PP_ALIGN.LEFT, "centro": PP_ALIGN.CENTER, "der": PP_ALIGN.RIGHT}[alinear]
            r = p.add_run()
            r.text, r.font.size, r.font.name, r.font.bold = linea, Pt(pt), fam, negrita
            r.font.color.rgb = self.color(color)
        return pt

    def encabezado(self, titulo):
        if self.ve("titulo"):
            self.texto(titulo, M, 0.7, ANCHO - 2 * M, 1.25, 36, titulo=True, nombre="titulo")


# --- Plantillas. Cada una declara sus elementos en el orden natural de aparición. ---

def _portada(l, c):
    l.fondo("oscuro")
    l.forma(0, 0, 0.28, ALTO, "acento", nombre="banda")
    if l.ve("titulo"):
        l.texto(c["titulo"], 1.3, 1.7, 9.6, 2.7, 60, "claro", titulo=True, ancla="abajo", nombre="titulo")
    if l.ve("subtitulo"):
        l.texto(c["subtitulo"], 1.3, 4.8, 9.2, 1.2, 26, "linea", nombre="subtitulo")


def _cifras(l, c):
    l.fondo("fondo"); l.encabezado(c["titulo"])
    n = len(c["cifras"]); paso = (ANCHO - 2 * M) / n
    pt = min(ajustar(x["valor"], "Montserrat", True, paso - 0.5, 1.6, 88) for x in c["cifras"])
    for i, x in enumerate(c["cifras"], 1):
        px, visto = M + (i - 1) * paso, l.ve(f"cifra{i}")
        l.forma(px, 2.75, 0.06, 2.9, "acento" if visto else "linea", nombre=f"cifra{i}_marca")
        if visto:
            l.texto(x["valor"], px + 0.3, 2.7, paso - 0.5, 1.6, 88, "acento" if i == 1 else "tinta", titulo=True, nombre=f"cifra{i}_valor", pt=pt)
            l.texto(x["etiqueta"], px + 0.3, 4.4, paso - 0.7, 1.25, 24, "suave", nombre=f"cifra{i}_etiqueta")


def _barras(l, c):
    l.fondo("fondo"); l.encabezado(c["titulo"])
    if l.ve("grafico"):
        d = CategoryChartData(); d.categories = [b["nombre"] for b in c["barras"]]
        d.add_series(c.get("serie", "Valor"), [b["valor"] for b in c["barras"]])
        g = l.s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(M), Inches(2.1), Inches(7.4), Inches(4.4), d)
        g.name = "grafico"; ch = g.chart
        ch.has_legend = ch.has_title = False
        ch.font.name, ch.font.size, ch.font.color.rgb = "Open Sans", Pt(20), l.color("tinta")
        ch.value_axis.visible = False; ch.value_axis.has_major_gridlines = False; ch.value_axis.minimum_scale = 0
        ch.category_axis.reverse_order = True; ch.category_axis.format.line.fill.background()
        ch.category_axis.major_tick_mark = XL_TICK_MARK.NONE
        p = ch.plots[0]; p.gap_width = 55; p.has_data_labels = True
        p.data_labels.number_format, p.data_labels.number_format_is_linked = c.get("formato", "0"), False
        p.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END; p.data_labels.font.size = Pt(22); p.data_labels.font.bold = True
        for i, b in enumerate(c["barras"]):
            f = p.series[0].points[i].format.fill; f.solid()
            f.fore_color.rgb = l.color("acento" if b.get("destacar") else "apoyo")
    if l.ve("mensaje"):
        l.texto(c["mensaje"], 8.9, 2.4, ANCHO - M - 8.9, 3.6, 30, titulo=True, ancla="medio", nombre="mensaje")


def _flujo(l, c):
    l.fondo("fondo"); l.encabezado(c["titulo"])
    n = len(c["pasos"]); sep = 0.55; w = (ANCHO - 2 * M - sep * (n - 1)) / n
    ptn = min(ajustar(p["nombre"], "Montserrat", True, w - 0.5, 0.9, 26) for p in c["pasos"])
    ptd = min(ajustar(p["detalle"], "Open Sans", False, w - 0.5, 1.4, 20, 14) for p in c["pasos"])
    for i, p in enumerate(c["pasos"], 1):
        x = M + (i - 1) * (w + sep)
        if not l.ve(f"paso{i}"):  # hueco tenue: anticipa la estructura sin adelantar el contenido
            l.forma(x, 2.4, w, 3.5, None, "linea", nombre=f"paso{i}_hueco")
            continue
        if i > 1 and c.get("secuencia"):  # sin orden real, una flecha engaña
            l.forma(x - sep + 0.12, 4.0, sep - 0.24, 0.32, "acento", tipo=MSO_SHAPE.RIGHT_ARROW, nombre=f"paso{i}_flecha")
        l.forma(x, 2.4, w, 3.5, "claro", "linea", nombre=f"paso{i}_tarjeta")
        l.texto(p["nombre"], x + 0.25, 2.75, w - 0.5, 0.9, 26, "apoyo", titulo=True, nombre=f"paso{i}_nombre", pt=ptn)
        l.texto(p["detalle"], x + 0.25, 3.95, w - 0.5, 1.6, 20, "tinta", nombre=f"paso{i}_detalle", pt=ptd)


def _pregunta(l, c):
    l.fondo("apoyo")
    if l.ve("pregunta"):
        l.texto(c["pregunta"], 1.5, 1.6, ANCHO - 3, 3.2, 48, "claro", titulo=True, ancla="medio", nombre="pregunta")
    if l.ve("apoyo"):
        l.texto(c["apoyo"], 1.5, 5.2, ANCHO - 3, 0.9, 24, "fondo", nombre="apoyo")


def _cierre(l, c):
    l.fondo("oscuro")
    l.forma(0, 0, 0.28, ALTO, "acento", nombre="banda")
    if l.ve("titulo"):
        l.texto(c["titulo"], 1.3, 0.9, ANCHO - 2.6, 1.4, 38, "claro", titulo=True, nombre="titulo")
    n = len(c["ideas"]); h = 3.9 / n
    pt = min(ajustar(t, "Open Sans", False, ANCHO - 3.6, h - 0.15, 30) for t in c["ideas"])
    for i, t in enumerate(c["ideas"], 1):
        if l.ve(f"idea{i}"):
            y = 2.6 + (i - 1) * h
            l.forma(1.3, y + h / 2 - 0.06, 0.45, 0.07, "acento", nombre=f"idea{i}_marca")
            l.texto(t, 2.1, y, ANCHO - 3.6, h - 0.05, 30, "claro", ancla="medio", nombre=f"idea{i}", pt=pt)


def _contraste(l, c):
    l.fondo("fondo"); l.encabezado(c["titulo"])
    w = (ANCHO - 2 * M - 0.6) / 2
    lados = [c["izquierda"], c["derecha"]]
    pt = min(ajustar(x["texto"], "Montserrat", True, w - 0.8, 2.2, 34) for x in lados)
    for i, (nombre, x) in enumerate(zip(("izquierda", "derecha"), lados)):
        px, oscuro = M + i * (w + 0.6), i == 1
        if not l.ve(nombre):
            l.forma(px, 2.3, w, 3.9, None, "linea", nombre=f"{nombre}_hueco")
        else:
            l.forma(px, 2.3, w, 3.9, "apoyo" if oscuro else "claro", None if oscuro else "linea", nombre=f"{nombre}_panel")
            l.texto(x["nombre"], px + 0.4, 2.65, w - 0.8, 0.5, 20, "claro" if oscuro else "acento", negrita=True, nombre=f"{nombre}_nombre")
            l.texto(x["texto"], px + 0.4, 3.4, w - 0.8, 2.4, 34, "claro" if oscuro else "tinta", titulo=True, nombre=f"{nombre}_texto", pt=pt)


def _lista(l, c):
    """Hasta seis pasos numerados; para modelos que no caben en tarjetas."""
    l.fondo("fondo"); l.encabezado(c["titulo"])
    n = len(c["pasos"]); h = 4.5 / n
    ptn = min(ajustar(p["nombre"], "Montserrat", True, 4.3, h - 0.2, 26) for p in c["pasos"])
    ptd = min(ajustar(p["detalle"], "Open Sans", False, 6.0, h - 0.2, 24) for p in c["pasos"])
    for i, p in enumerate(c["pasos"], 1):
        y, visto = 2.05 + (i - 1) * h, l.ve(f"paso{i}")
        l.texto(str(i), M, y, 0.6, h - 0.1, 30, "acento" if visto else "linea", titulo=True, ancla="medio", nombre=f"paso{i}_numero", pt=ptn)
        if i < n:
            l.forma(M, y + h - 0.05, ANCHO - 2 * M, 0.015, "linea", nombre=f"paso{i}_linea")
        if visto:
            l.texto(p["nombre"], M + 0.7, y, 4.3, h - 0.1, 26, "tinta", titulo=True, ancla="medio", nombre=f"paso{i}_nombre", pt=ptn)
            l.texto(p["detalle"], M + 5.4, y, 6.0, h - 0.1, 24, "suave", ancla="medio", nombre=f"paso{i}_detalle", pt=ptd)


RESERVADAS = set("def class return import from for while if elif else in not and or with as try except raise lambda yield async await None True False SELECT FROM WHERE".split())
_PIEZAS = re.compile(r"(#.*$)|(\"[^\"]*\"|'[^']*')|([A-Za-z_]\w*)|(\s+|.)")


def _codigo(l, c):
    """Panel de código por bloques. No se parte ninguna línea: si no cabe, se rechaza."""
    l.fondo("fondo"); l.encabezado(c["titulo"])
    lineas = "\n".join(c["bloques"]).split("\n")
    alto = 4.0 if c.get("nota") else 4.65
    f = _fuente("Source Code Pro", False, 10)
    ancho = max(f.getlength(x) for x in lineas) / 7200  # pulgadas por punto
    pt = min(22, int(min((ANCHO - 2 * M - 0.8) * 0.97 / max(ancho, 1e-6), (alto - 0.5) * 72 / (len(lineas) * 1.32))))
    if pt < 13:
        raise ErrorProduccion(f"El código no cabe a 13 pt: {len(lineas)} líneas, la más larga de {max(map(len, lineas))} caracteres")
    l.forma(M, 1.85, ANCHO - 2 * M, alto, "oscuro", nombre="panel")
    y, h = 2.1, pt * 1.32 / 72
    for i, b in enumerate(c["bloques"], 1):
        n = b.count("\n") + 1
        if l.ve(f"bloque{i}"):
            t = l.s.shapes.add_textbox(Inches(M + 0.4), Inches(y), Inches(ANCHO - 2 * M - 0.5), Inches(h * n))
            t.name, tf = f"bloque{i}", t.text_frame
            tf.word_wrap = False
            tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
            for k, linea in enumerate(b.split("\n")):
                p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
                p.line_spacing = Pt(pt * 1.32)
                for com, cad, pal, otro in _PIEZAS.findall(linea) or [("", "", "", " ")]:
                    r = p.add_run()
                    r.text = com or cad or pal or otro
                    r.font.size, r.font.name = Pt(pt), "Source Code Pro"
                    r.font.color.rgb = l.color("comentario" if com else "cadena" if cad else "reservada" if pal in RESERVADAS else "claro")
        y += h * n
    if c.get("nota") and l.ve("nota"):
        l.texto(c["nota"], M, 1.85 + alto + 0.15, ANCHO - 2 * M, 0.7, 20, "suave", nombre="nota")


def _tabla(l, c):
    l.fondo("fondo"); l.encabezado(c["titulo"])
    cols, filas = c["columnas"], c["filas"]
    pesos = c.get("anchos") or [1.0] * len(cols)
    total, W, h = sum(pesos), ANCHO - 2 * M, min(0.95, 4.0 / len(filas))
    ws = [W * p / total for p in pesos]
    pt = min(min(ajustar(x, "Open Sans", j == 0, ws[j] - 0.3, h - 0.12, 22, 13) for f in filas for j, x in enumerate(f)), 22)
    ptc = min(ajustar(x, "Montserrat", True, ws[j] - 0.3, 0.5, 20, 12) for j, x in enumerate(cols))
    l.forma(M, 1.95, W, 0.6, "tinta", nombre="cabecera")
    x = M
    for j, t in enumerate(cols):
        l.texto(t, x + 0.15, 1.98, ws[j] - 0.3, 0.54, 20, "claro", titulo=True, ancla="medio", nombre=f"columna{j + 1}", pt=ptc)
        x += ws[j]
    for i, f in enumerate(filas, 1):
        y, x = 2.55 + (i - 1) * h, M
        l.forma(M, y + h - 0.01, W, 0.015, "linea", nombre=f"fila{i}_linea")
        if l.ve(f"fila{i}"):
            for j, t in enumerate(f):
                l.texto(t, x + 0.15, y + 0.03, ws[j] - 0.3, h - 0.08, 22, "tinta" if j == 0 else "suave", negrita=j == 0, ancla="medio", nombre=f"fila{i}_{j + 1}", pt=pt)
                x += ws[j]


PLANTILLAS = {
    "codigo": (_codigo, lambda c: ["titulo"] + [f"bloque{i + 1}" for i in range(len(c["bloques"]))] + (["nota"] if c.get("nota") else [])),
    "tabla": (_tabla, lambda c: ["titulo"] + [f"fila{i + 1}" for i in range(len(c["filas"]))]),
    "lista": (_lista, lambda c: ["titulo"] + [f"paso{i + 1}" for i in range(len(c["pasos"]))]),
    "contraste": (_contraste, lambda c: ["titulo", "izquierda", "derecha"]),
    "portada": (_portada, lambda c: ["titulo", "subtitulo"]),
    "cifras": (_cifras, lambda c: ["titulo"] + [f"cifra{i + 1}" for i in range(len(c["cifras"]))]),
    "barras": (_barras, lambda c: ["titulo", "grafico", "mensaje"]),
    "flujo": (_flujo, lambda c: ["titulo"] + [f"paso{i + 1}" for i in range(len(c["pasos"]))]),
    "pregunta": (_pregunta, lambda c: ["pregunta", "apoyo"]),
    "cierre": (_cierre, lambda c: ["titulo"] + [f"idea{i + 1}" for i in range(len(c["ideas"]))]),
}


def pie(e: Escena) -> str:
    """Rótulo de trazabilidad, siempre visible: la fuente, o el aviso de caso inventado."""
    if e.naturaleza is Naturaleza.ficticio:
        return "Caso ficticio"
    paginas: dict[str, list[str]] = {}
    for r in e.referencias + [r for s in e.segmentos for r in s.referencias]:
        p = paginas.setdefault(config("fuentes")["fuentes"][r.documento]["corta"], [])
        if r.pagina_impresa not in p:
            p.append(r.pagina_impresa)
    if not paginas:
        return ""
    texto = "; ".join(f"{k}, {'pág.' if len(v) == 1 else 'págs.'} {', '.join(v)}" for k, v in paginas.items())
    return ("Fuente: " if e.naturaleza is Naturaleza.tecnico else "Elaboración propia a partir de: ") + texto


def elementos(e: Escena) -> list[str]:
    if e.plantilla not in PLANTILLAS:
        raise ErrorProduccion(f"Escena {e.id}: la plantilla «{e.plantilla}» no existe")
    try:
        return PLANTILLAS[e.plantilla][1](e.contenido)
    except KeyError as k:
        raise ErrorProduccion(f"Escena {e.id}: falta {k} en el contenido")


def estados(e: Escena) -> list[tuple[int | None, list[str]]]:
    """(índice del segmento que lo provoca, elementos visibles). None: visible desde el inicio."""
    todos = elementos(e)
    pedidos = [x for s in e.segmentos for x in s.muestra]
    if malos := set(pedidos) - set(todos):
        raise ErrorProduccion(f"Escena {e.id}: elementos inexistentes {sorted(malos)}; disponibles: {todos}")
    if len(pedidos) != len(set(pedidos)):
        raise ErrorProduccion(f"Escena {e.id}: un elemento aparece dos veces")
    vis = [x for x in todos if x not in pedidos]
    r = [(None, list(vis))]
    for i, s in enumerate(e.segmentos):
        if s.muestra:
            vis = vis + s.muestra
            r.append((i, list(vis)))
    return r


def _nueva():
    p = Presentation()
    p.slide_width, p.slide_height = Inches(ANCHO), Inches(ALTO)
    return p


def _agregar(p, e: Escena, visibles, notas=""):
    s = p.slides.add_slide(p.slide_layouts[6])
    try:
        l = Lienzo(s, visibles)
        PLANTILLAS[e.plantilla][0](l, e.contenido)
        if t := pie(e):
            color = {"portada": "linea", "cierre": "linea", "pregunta": "fondo"}.get(e.plantilla, "suave")
            x = {"portada": 1.3, "cierre": 1.3, "pregunta": 1.5}.get(e.plantilla, M)
            l.texto(t, x, 6.8, ANCHO - x - M, 0.3, 14, color, nombre="trazabilidad", pt=ajustar(t, "Open Sans", False, ANCHO - x - M, 0.3, 14, 10))
    except KeyError as k:
        raise ErrorProduccion(f"Escena {e.id}: falta {k} en el contenido")
    if notas:
        s.notes_slide.notes_text_frame.text = notas


def generar(c: Capsula, destino: Path) -> Path:
    """Presentación entregable: una diapositiva completa por escena y el guion en las notas."""
    p = _nueva()
    p.core_properties.title, p.core_properties.author, p.core_properties.language = c.titulo, "Curso de IA y LLM", c.idioma
    for e in c.escenas:
        elementos(e)
        _agregar(p, e, None, f"[{e.id} · {e.naturaleza.value}]\n" + "\n".join(s.texto for s in e.segmentos))
    destino.parent.mkdir(parents=True, exist_ok=True)
    p.save(destino)
    return destino


def generar_estados(e: Escena, destino: Path) -> int:
    p = _nueva()
    est = estados(e)
    for _, vis in est:
        _agregar(p, e, set(vis))
    p.save(destino)
    return len(est)
