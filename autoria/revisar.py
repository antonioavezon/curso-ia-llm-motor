"""Controles de contenido antes de producir. Uso: entornos/app/bin/python autoria/revisar.py m1c1 [...]"""
import re, subprocess, sys, tempfile
from functools import lru_cache
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "src"))
import yaml
from llmav import presentacion as p
from llmav.modelo import cargar, cargar_preguntas
from llmav.util import config
F = config("fuentes")["fuentes"]
plano = lambda t: re.sub(r"\W+", " ", t.replace("ﬀ", "ff").replace("ﬁ", "fi").replace("ﬂ", "fl").replace("ﬃ", "ffi").replace("ﬄ", "ffl")).casefold().strip()

# Construcciones que se oyen de dos maneras. La regla completa está en GUIA.md, «Frases sin ambigüedad».
NUM = r"(?:un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince|dieci\w+|veint\w+|treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa|cien(?:to)?|\w+cientos|mil|\d+)"
AMBIGUAS = [(re.compile(x, re.I), y) for x, y in (
    (rf"\b{NUM} con {NUM}\b(?! centavos)", "decimal dicho con «con»; use «coma» y la unidad"),
    (rf"\bdólar(?:es)? con {NUM}\b", "monto con «con»; use «uno coma once dólares»"),
    (rf"\bentre {NUM} y un[oa]s {NUM}\b", "rango confuso; use «desde uno hasta cincuenta ejemplos»"),
    (rf"(?:treinta|cuarenta|cincuenta|sesenta|setenta|ochenta|noventa) y {NUM} y {NUM}\b", "dos números seguidos; sepárelos en dos frases"),
    (r"\bsiglo (?!pasado|actual)\w+", "siglo con número; diga «hace dos siglos»"),
    (r"(?<!error )(?<!código )(?-i:\b[A-Z]) \d", "letra suelta junto a un número; diga «el código 417»"),
    (r"^RAG\b", "sigla al inicio; diga «El sistema RAG»"),
)]

@lru_cache(None)
def pagina(d, n):
    return plano(subprocess.run(["pdftotext", "-f", str(n), "-l", str(n), R / "fuentes" / F[d]["archivo"], "-"], capture_output=True, text=True).stdout.replace("-\n", ""))

def revisar(cid):
    m = []
    c = cargar(R / f"guiones/{cid}.yaml")
    segs = [s for e in c.escenas for s in e.segmentos]
    faltan = sorted({r.documento for e in c.escenas for r in e.referencias if not (R / "fuentes" / F[r.documento]["archivo"]).exists()})
    if faltan: print(f"{cid}: sin los libros {', '.join(faltan)} en fuentes/ no se comprueban sus citas")
    pal = sum(len(s.texto.split()) for s in segs)
    if not 3450 <= pal <= 4000: m.append(f"{pal} palabras de narración: deben ser 3450 a 4000")
    for s in segs:
        n = len(s.texto.split())
        if n > 45 or n < 4: m.append(f"{s.id}: {n} palabras; use 4 a 45")
        if re.search(r"[`{}<>=_\\|]|\bhttps?:", s.texto): m.append(f"{s.id}: símbolos que no se pueden leer en voz alta")
        for patron, motivo in AMBIGUAS:
            if x := patron.search(s.texto): m.append(f"{s.id}: «{x.group()}»: {motivo}")
    if len(segs) != len({s.texto for s in segs}): m.append("hay segmentos repetidos")
    caps = [e.capitulo for e in c.escenas if e.capitulo]
    if not 5 <= len(caps) <= 9: m.append(f"{len(caps)} capítulos: use 5 a 9")
    if len({e.plantilla for e in c.escenas}) < 7: m.append("poca variedad de plantillas")
    if sum(e.naturaleza.value == "tecnico_fundamentado" for e in c.escenas) < len(c.escenas) / 2: m.append("menos de la mitad de las escenas son técnicas")
    with tempfile.TemporaryDirectory() as t:
        for e in c.escenas:
            try: p.generar_estados(e, Path(t) / "e.pptx")
            except Exception as x: m.append(f"{e.id}: {x}")
            for r in e.referencias:
                if r.documento not in faltan and plano(r.concepto) not in pagina(r.documento, r.pagina_fisica): m.append(f"{e.id}: «{r.concepto}» no está en {r.documento} pág. {r.pagina_fisica}")
                if len(r.concepto.split()) > 6: m.append(f"{e.id}: ancla demasiado larga")
    for tipo, n in (("corto", 6), ("final", 7)):
        f = R / f"preguntas/{tipo}_{cid}.yaml"
        q = cargar_preguntas(f) if f.exists() else []
        if len(q) != n: m.append(f"preguntas {tipo}: {len(q)} de {n}")
        largas = sum(max(x.alternativas, key=lambda a: len(a.texto)).correcta for x in q)
        if q and largas > 0.6 * n + 1: m.append(f"preguntas {tipo}: la correcta es la más larga en {largas} de {n}")
    if not (R / f"materiales/{cid}.yaml").exists(): m.append("falta el material de estudio")
    print(f"{cid}: {len(c.escenas)} escenas, {len(segs)} segmentos, {pal} palabras, ≈{pal / 135 + len(segs) * 0.0105:.0f} min. " + ("OK" if not m else f"{len(m)} problemas"))
    for x in m: print("  -", x)
    return not m

if __name__ == "__main__":
    sys.exit(0 if all([revisar(c) for c in sys.argv[1:]]) else 1)
