"""Notación breve para escribir cápsulas largas. Produce guiones/<id>.yaml, la fuente que usa el motor.

Un segmento que empieza con ">" hace aparecer el siguiente elemento visual, en orden.
Un segmento puede ser texto o (texto, pausa_en_segundos).
Referencias: ("aie" | "blp", página del PDF, "expresión breve en inglés que está en esa página").
"""
from __future__ import annotations
import json, subprocess
from functools import lru_cache
from pathlib import Path
import yaml

RAIZ = Path(__file__).resolve().parents[1]
F, T, I = "caso_ficticio", "tecnico_fundamentado", "interpretacion_pedagogica"
_F = yaml.safe_load((RAIZ / "config/fuentes.yaml").read_text())["fuentes"]
_P = yaml.safe_load((RAIZ / "config/programa.yaml").read_text())
_escenas: list[dict] = []


@lru_cache
def _indice(doc):
    d = json.loads(subprocess.run(["qpdf", "--json", "--json-key=outlines", RAIZ / "fuentes" / _F[doc]["archivo"]], capture_output=True, text=True).stdout)
    r = []
    def rec(l):
        for o in l:
            if o.get("destpageposfrom1"): r.append((o["destpageposfrom1"], o["title"]))
            rec(o["kids"])
    rec(d["outlines"])
    return sorted(r, key=lambda x: x[0])


def _ref(r):
    doc, pag, ancla = r
    sec = [t for p, t in _indice(doc) if p <= pag]
    return {"documento": doc, "seccion": (sec[-1] if sec else "Inicio")[:120], "pagina_impresa": str(pag), "pagina_fisica": pag, "concepto": ancla}


def _orden(plantilla, c):
    if plantilla == "portada": return ["subtitulo"]
    if plantilla == "pregunta": return ["apoyo"]
    if plantilla == "contraste": return ["izquierda", "derecha"]
    if plantilla == "barras": return ["grafico", "mensaje"]
    if plantilla == "cifras": return [f"cifra{i+1}" for i in range(len(c["cifras"]))]
    if plantilla in ("flujo", "lista"): return [f"paso{i+1}" for i in range(len(c["pasos"]))]
    if plantilla == "cierre": return [f"idea{i+1}" for i in range(len(c["ideas"]))]
    if plantilla == "tabla": return [f"fila{i+1}" for i in range(len(c["filas"]))]
    if plantilla == "codigo": return [f"bloque{i+1}" for i in range(len(c["bloques"]))] + (["nota"] if c.get("nota") else [])
    raise ValueError(plantilla)


def escena(plantilla, naturaleza, contenido, segmentos, refs=(), capitulo=None, estilo=None):
    n = len(_escenas) + 1
    pend = _orden(plantilla, contenido)
    e = {"id": f"e{n:02d}", "plantilla": plantilla, "naturaleza": naturaleza,
         "estilo": estilo or {"pregunta": "reflexion", "cierre": "cierre", "portada": "introduccion"}.get(plantilla, "storytelling" if naturaleza == F else "explicacion")}
    if capitulo: e["capitulo"] = capitulo
    e["contenido"] = contenido
    if refs: e["referencias"] = [_ref(r) for r in refs]
    e["segmentos"] = []
    for k, s in enumerate(segmentos, 1):
        t, pausa = s if isinstance(s, tuple) else (s, None)
        d = {"id": f"e{n:02d}-{k}"}
        if t.startswith(">"):
            if not pend: raise ValueError(f"escena {n}: más «>» que elementos")
            d["muestra"] = [pend.pop(0)]; t = t[1:].strip()
        d["texto"] = " ".join(t.split())
        if pausa is not None: d["pausa_despues"] = pausa
        e["segmentos"].append(d)
    if pend == ["nota"]:  # la nota aparece con el último segmento libre
        libre = next((d for d in reversed(e["segmentos"]) if "muestra" not in d), None)
        if libre: libre["muestra"] = ["nota"]
        pend = []
    if pend and plantilla not in ("portada", "pregunta"):
        raise ValueError(f"escena {n} ({contenido.get('titulo')}): sin aparición {pend}")
    _escenas.append(e)


def portada(titulo, subtitulo, segs): escena("portada", F, {"titulo": titulo, "subtitulo": subtitulo}, segs, capitulo="Inicio")
def pregunta(q, apoyo, segs, **k): escena("pregunta", I, {"pregunta": q, "apoyo": apoyo}, segs, **k)
def contraste(nat, titulo, izq, der, segs, refs=(), **k): escena("contraste", nat, {"titulo": titulo, "izquierda": {"nombre": izq[0], "texto": izq[1]}, "derecha": {"nombre": der[0], "texto": der[1]}}, segs, refs, **k)
def cifras(nat, titulo, cs, segs, refs=(), **k): escena("cifras", nat, {"titulo": titulo, "cifras": [{"valor": a, "etiqueta": b} for a, b in cs]}, segs, refs, **k)
def flujo(nat, titulo, ps, segs, refs=(), secuencia=False, **k): escena("flujo", nat, {"titulo": titulo, **({"secuencia": True} if secuencia else {}), "pasos": [{"nombre": a, "detalle": b} for a, b in ps]}, segs, refs, **k)
def lista(nat, titulo, ps, segs, refs=(), **k): escena("lista", nat, {"titulo": titulo, "pasos": [{"nombre": a, "detalle": b} for a, b in ps]}, segs, refs, **k)
def tabla(nat, titulo, cols, filas, segs, refs=(), anchos=None, **k): escena("tabla", nat, {"titulo": titulo, "columnas": list(cols), "filas": [list(f) for f in filas], **({"anchos": anchos} if anchos else {})}, segs, refs, **k)
def codigo(nat, titulo, bloques, segs, refs=(), nota=None, **k): escena("codigo", nat, {"titulo": titulo, "bloques": [b.rstrip("\n") for b in bloques], **({"nota": nota} if nota else {})}, segs, refs, **k)
def barras(nat, titulo, serie, bs, mensaje, segs, refs=(), formato="0", destaca=0, **k): escena("barras", nat, {"titulo": titulo, "serie": serie, "formato": formato, "mensaje": mensaje, "barras": [{"nombre": n, "valor": v, **({"destacar": True} if i == destaca else {})} for i, (n, v) in enumerate(bs)]}, segs, refs, **k)
def cierre(titulo, ideas, segs, refs=(), **k): escena("cierre", I, {"titulo": titulo, "ideas": list(ideas)}, segs, refs, **k)


def guardar(cid):
    tit = next(c["titulo"] for m in _P["modulos"] for c in m["capsulas"] if c["id"] == cid)
    d = {"esquema": "1.0", "id": cid, "modulo": cid[:2], "version": "1.0.0", "titulo": tit, "voz": "curso", "escenas": list(_escenas)}
    (RAIZ / f"guiones/{cid}.yaml").write_text("# Generado desde autoria/. Lumbre, Faro y sus personas y cifras son FICTICIOS.\n" + yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=1000), "utf-8")
    _escenas.clear()


def preguntas(cid, cortas, finales):
    """Cada una: (número de escena con fuentes, enunciado, correcta, incorrecta, incorrecta, explicación). 6 cortas y 7 finales."""
    g = yaml.safe_load((RAIZ / f"guiones/{cid}.yaml").read_text())["escenas"]
    for tipo, qs in (("corto", cortas), ("final", finales)):
        out = []
        for n, (esc, enun, ok, m1, m2, exp) in enumerate(qs, 1):
            e = g[esc - 1]
            if not e.get("referencias"): raise ValueError(f"{cid} {tipo} {n}: la escena {esc} no tiene fuentes")
            k = (n + int(cid[1]) + int(cid[3])) % 3
            t = [m1, m2]; t.insert(k, ok)
            out.append({"id": f"{cid}-{'q' if tipo == 'corto' else 'f'}{n}", "capsula": cid, "escena": e["id"], "enunciado": enun,
                        "alternativas": [{"id": "abc"[i], "texto": x, "correcta": i == k} for i, x in enumerate(t)], "referencias": e["referencias"], "explicacion": exp})
        (RAIZ / f"preguntas/{tipo}_{cid}.yaml").write_text(yaml.safe_dump(out, allow_unicode=True, sort_keys=False, width=1000), "utf-8")


def material(cid, idea, contexto, conceptos, secciones, tabla, pasos, errores, reflexion):
    """secciones: [(título, [párrafos], código o None)]. tabla: (título, [columnas], fila, fila…)."""
    (RAIZ / f"materiales/{cid}.yaml").write_text(yaml.safe_dump({"idea": idea, "contexto": contexto, "conceptos": [{"nombre": a, "texto": b} for a, b in conceptos],
        "secciones": [{"titulo": a, "parrafos": b, **({"codigo": c.strip("\n")} if c else {})} for a, b, c in secciones],
        "tabla": {"titulo": tabla[0], "columnas": list(tabla[1]), "filas": [list(f) for f in tabla[2:]]}, "pasos": [{"nombre": a, "texto": b} for a, b in pasos],
        "errores": errores, "reflexion": reflexion}, allow_unicode=True, sort_keys=False, width=1000), "utf-8")
