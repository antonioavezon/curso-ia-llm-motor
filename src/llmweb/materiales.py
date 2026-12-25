"""Genera el PDF de estudio de cada cápsula con Chrome sin interfaz. El contenido está en materiales/*.yaml."""
from __future__ import annotations
import html, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import yaml
from llmav.modelo import cargar
from llmav.util import RAIZ, config, ejecutar

CSS = """
@font-face{font-family:M;font-weight:700;src:url(FUENTES/Montserrat-Bold.otf)}@font-face{font-family:C;src:url(FUENTES/SourceCodePro-Regular.otf)}@font-face{font-family:O;src:url(FUENTES/OpenSans-Regular.ttf)}@font-face{font-family:O;font-weight:700;src:url(FUENTES/OpenSans-Bold.ttf)}
@page{size:A4;margin:0 0 15mm;@bottom-left{padding-left:17mm;content:"PIE";font:8pt O;color:#5b6678}@bottom-right{padding-right:17mm;content:counter(page) " / " counter(pages);font:8pt O;color:#5b6678}}
*{box-sizing:border-box;-webkit-print-color-adjust:exact}body{margin:0;padding:0 17mm;font:10.8pt/1.55 O;color:#16233b}
header{background:#101a2c;color:#fff;margin:0 -17mm;padding:13mm 17mm 9mm;border-left:5mm solid #d9622b}header p{margin:0 0 2mm;color:#d5d0c4;font-size:9.5pt}h1{font:700 23pt/1.15 M;margin:0;max-width:150mm}
.idea{background:#1f6f78;color:#fff;margin:0 -17mm 6mm;padding:5mm 17mm 5mm 22mm;font:700 12.5pt/1.4 M}
h2{font:700 12.5pt/1.3 M;color:#1f6f78;margin:6mm 0 2mm;break-after:avoid}.j{text-align:justify;hyphens:auto;margin:0 0 2.6mm;orphans:3;widows:3}
.c{display:grid;grid-template-columns:repeat(3,1fr);gap:4mm}.c div{border-top:1mm solid #d9622b;background:#f6f4ef;padding:3mm 3.5mm;break-inside:avoid}.c b{font:700 10.5pt M;display:block;margin-bottom:1mm}
.t{width:100%;border-collapse:collapse;break-inside:avoid;font-size:10.2pt}.t th{background:#16233b;color:#fff;text-align:left;font:700 9.5pt M}.t th,.t td{padding:2.1mm 3mm;vertical-align:top}.t td{border-bottom:.3mm solid #d5d0c4}.t tr:nth-child(even) td{background:#f6f4ef}.t td:first-child{font-weight:700}
ol{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:1fr 1fr;gap:2.6mm 6mm;counter-reset:n}ol li{counter-increment:n;padding-left:10mm;position:relative;break-inside:avoid}ol li:before{content:counter(n);position:absolute;left:0;top:.3mm;width:7mm;height:7mm;border-radius:50%;background:#d9622b;color:#fff;font:700 10pt/7mm M;text-align:center}ol b{display:block}
.dos{display:grid;grid-template-columns:1fr 1fr;gap:7mm;break-inside:avoid}.dos ul{margin:0;padding-left:4.5mm}.dos li{margin-bottom:1.6mm}
.dospag{break-before:page;padding-top:15mm}.fig{display:grid;grid-template-columns:1fr 1fr;gap:5mm}.fig img{width:100%;display:block;border:.3mm solid #d5d0c4}.fig.una{grid-template-columns:110mm}
table.hoja{border-collapse:collapse;width:100%;font-size:inherit}.hoja>thead>tr>td,.hoja>tbody>tr>td{padding:0;border:0;background:none;font-weight:400}.aire{height:14mm}header{margin-top:-14mm!important}pre{font:9pt/1.5 C;background:#101a2c;color:#fff;padding:3.5mm 5mm;margin:0 0 3mm;white-space:pre-wrap;break-inside:avoid}
.f{margin-top:6mm;border:.4mm solid #1f6f78;padding:3.5mm 4.5mm;break-inside:avoid;font-size:9pt}.f h2{margin:0 0 1.5mm;font-size:11pt}.f ul{margin:0 0 2mm;padding-left:4.5mm}.f p{margin:0;color:#5b6678}
"""


def fuentes(cap: str) -> list[str]:
    """Libro y páginas del PDF citadas en la cápsula."""
    f, r = config("fuentes")["fuentes"], {}
    for e in cargar(RAIZ / "guiones" / f"{cap}.yaml").escenas:
        for x in e.referencias:
            r.setdefault(x.documento, set()).add(int(x.pagina_impresa))
    return [f"{f[d]['cita']}. Páginas del PDF: {', '.join(map(str, sorted(r[d])))}." for d in f if d in r]


def pagina(cap: str) -> str:
    h = html.escape
    d = yaml.safe_load((RAIZ / "materiales" / f"{cap}.yaml").read_text("utf-8"))
    i, m = next((i, m) for i, m in enumerate(config("programa")["modulos"], 1) if m["id"] == cap[:2])
    j, k = next((j, k) for j, k in enumerate(m["capsulas"], 1) if k["id"] == cap)
    lista = lambda xs: "<ul>" + "".join(f"<li>{h(x)}</li>" for x in xs) + "</ul>"
    t = d["tabla"]
    css = CSS.replace("FUENTES", (RAIZ / "recursos/fuentes").as_uri()).replace("PIE", f"{i}.{j} {k['titulo']}")
    sec = "".join(f"<h2>{h(x['titulo'])}</h2>" + "".join(f'<p class="j">{h(y)}</p>' for y in x["parrafos"]) + (f"<pre>{h(x['codigo'])}</pre>" if x.get("codigo") else "") for x in d["secciones"])
    return f"""<!doctype html><html lang="es"><meta charset="utf-8"><title>{h(k['titulo'])}</title><style>{css}</style>
<table class="hoja"><thead><tr><td><div class="aire"></div></td></tr></thead><tbody><tr><td>
<header><p>Material de estudio. Módulo {i}: {h(m['titulo'])}</p><h1>{i}.{j} {h(k['titulo'])}</h1></header><div class="idea">{h(d['idea'])}</div>
<h2>Por qué importa</h2>{''.join(f'<p class="j">{h(x)}</p>' for x in d['contexto'])}
<h2>Conceptos clave</h2><div class="c">{''.join(f"<div><b>{h(x['nombre'])}</b>{h(x['texto'])}</div>" for x in d['conceptos'])}</div>
{sec}
<h2>{h(t['titulo'])}</h2><table class="t"><tr>{''.join(f'<th>{h(x)}</th>' for x in t['columnas'])}</tr>{''.join('<tr>' + ''.join(f'<td>{h(x)}</td>' for x in f) + '</tr>' for f in t['filas'])}</table>
<h2>Cómo aplicarlo</h2><ol>{''.join(f"<li><b>{h(x['nombre'])}</b>{h(x['texto'])}</li>" for x in d['pasos'])}</ol>
<div class="dos"><div><h2>Errores frecuentes</h2>{lista(d['errores'])}</div><div><h2>Para reflexionar</h2>{lista(d['reflexion'])}</div></div>
<div class="f"><h2>Libros de origen</h2>{lista(fuentes(cap))}<p>Explicaciones, ejemplos y código de elaboración propia a partir de los libros citados.</p></div></td></tr></tbody></table></html>"""


def generar(cap: str) -> Path:
    destino = RAIZ / "materiales" / f"{cap}.pdf"
    with tempfile.TemporaryDirectory(prefix="llm-mat-") as t:
        o = Path(t) / "m.html"
        o.write_text(pagina(cap), "utf-8")
        ejecutar(["google-chrome", "--headless=new", "--disable-gpu", f"--user-data-dir={t}/p", "--no-first-run", "--no-pdf-header-footer",
                  "--allow-file-access-from-files", f"--print-to-pdf={t}/m.pdf", o.as_uri()], 90)
        destino.write_bytes((Path(t) / "m.pdf").read_bytes())
    return destino


if __name__ == "__main__":
    caps = sys.argv[1:] or [k["id"] for m in config("programa")["modulos"] for k in m["capsulas"]]
    with ThreadPoolExecutor(4) as g:
        for f in g.map(generar, caps):
            print(f.name, f.stat().st_size // 1024, "KB")
