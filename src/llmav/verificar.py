"""Compara lo que se oye con lo que se pidió. Complementa la escucha humana; no la reemplaza."""
from __future__ import annotations
import json, re, subprocess, sys, unicodedata
from pathlib import Path
from .recursos import esperar_condiciones, exclusivo
from .texto import normalizar
from .util import RAIZ, ErrorProduccion, config, escribir


UNIDADES = {"kb": "kilobytes", "mb": "megabytes", "gb": "gigabytes", "tb": "terabytes", "ms": "milisegundos", "kilobyte": "kilobytes", "gigabyte": "gigabytes"}


def _sonido(x: str) -> str:
    """Escritura única para lo que suena igual en español latinoamericano: botar y votar, casa y caza."""
    for a, b in ((r"ch", "1"), (r"h", ""), (r"v", "b"), (r"qu(?=[ei])", "k"), (r"c(?=[ei])", "s"), (r"z", "s"), (r"ck?", "k"), (r"ll", "y"),
                 (r"g(?=[ei])", "j"), (r"gu(?=[ei])", "g")):
        x = re.sub(a, b, x)
    return x or "h"


def _palabras(t: str, con_a: bool = False) -> list[str]:
    """Lleva lo escrito y lo oído a una misma forma: números, siglas, unidades y grafías equivalentes."""
    t = re.sub(r"(?<!\d)0[.,](?=\d)", "0§", t)      # 0.125 y 0,125 son decimales, no miles
    t = re.sub(r"(?<=\d)[, ](?=\d{3}\b)", ".", t)  # 1,250,000 o 10 000
    t = re.sub(r"(?<=[A-Za-z])-?(?=\d)", " ", t)   # GPT-4, BM25, E417
    t = re.sub(r"(?<=\d)\.(?=\d{1,2}\b)", ",", t)  # 0.95
    t = re.sub(r"(?<=\d)(?=[A-Za-z])", " ", t)     # 16GB
    t = t.replace("0§", "0,")
    t = unicodedata.normalize("NFD", normalizar(t.replace("$", " USD ")).casefold())
    t = "".join(c for c in t if not unicodedata.combining(c))
    iguales = config("pronunciacion")["suena_igual"]
    r = []
    for x in re.findall(r"[a-z0-9]+", t):
        x = UNIDADES.get(x, iguales.get(x, x))
        x = re.sub(r"ientas$", "ientos", x)         # «500 respuestas» no dice si es quinientos o quinientas
        x = {"una": "uno", "un": "uno", "veintiuna": "veintiuno", "veintiun": "veintiuno"}.get(x, x)
        if con_a or x != "a":  # «entrenó alguien» y «entrenó a alguien» se oyen igual
            r.append(_sonido(x))
    return r


def error_palabras(pedido: str, oido: str) -> float:
    a, b = _palabras(pedido), _palabras(oido)
    # Igual sonido, distinta separación: «fine-tuning» y «finetuning», «a Lumbre» y «alumbre».
    if "".join(a) == "".join(b) or "".join(_palabras(pedido, True)) == "".join(_palabras(oido, True)):
        return 0.0
    f = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        ant, f[0] = f[0], i
        for j, y in enumerate(b, 1):
            ant, f[j] = f[j], min(f[j] + 1, f[j - 1] + 1, ant + (x != y))
    return f[-1] / max(1, len(a))


def transcribir(rutas: list[Path]) -> dict[str, str]:
    esperar_condiciones()
    with open(RAIZ / "logs" / "verificador.log", "ab") as reg:
        r = subprocess.run([RAIZ / "entornos/qwen/bin/python", RAIZ / "src/llmav/tts/verificador.py", RAIZ / "modelos"],
                           input="\n".join(map(str, rutas)), stdout=subprocess.PIPE, stderr=reg, text=True, timeout=600)
    if r.returncode:
        raise ErrorProduccion("El verificador falló; ver logs/verificador.log")
    return {d["ruta"]: d["texto"] for d in map(json.loads, r.stdout.splitlines())}


def main():
    """Sin argumentos: muestras del laboratorio. Con el nombre de una cápsula: sus segmentos."""
    with exclusivo():
        if len(sys.argv) > 1:
            d = RAIZ / "producciones" / sys.argv[1]  # cápsula/voz, por ejemplo m1c1/ejecutiva
            linea = json.loads((d / "linea_de_tiempo.json").read_text())
            pedidos = {d / "segmentos" / f"{g['id']}.wav": g["texto"] for e in linea["escenas"] for g in e["segmentos"]}
            destino = d / "verificacion_voz.json"
        else:
            from .laboratorio import MUESTRAS
            fichas = [json.loads(p.read_text()) for p in MUESTRAS.glob("*.json")]
            pedidos = {MUESTRAS / f"{f['id']}.wav": f["texto"] for f in fichas}
            nombres = {f["id"]: (f["motor"], f["voz"], f["guion"]) for f in fichas}
            destino = RAIZ / "laboratorio" / "verificacion.json"
        oidos = transcribir(list(pedidos))
    r = [{"archivo": p.stem, "error": round(error_palabras(t, oidos[str(p)]), 3), "pedido": t, "oido": oidos[str(p)]} for p, t in pedidos.items()]
    if len(sys.argv) == 1:
        for x in r:
            x["motor"], x["voz"], x["guion"] = nombres[x["archivo"]]
        g: dict = {}
        for x in r:
            g.setdefault((x["motor"], x["voz"]), []).append(x["error"])
        for k, v in sorted(g.items(), key=lambda i: sum(i[1]) / len(i[1])):
            print(f"{k[0]:10} {k[1]:20} error medio {sum(v) / len(v):6.1%}  peor {max(v):6.1%}")
    else:
        for x in r:
            print(f"{x['archivo']:6} {x['error']:6.1%}  {x['oido']}")
    escribir(destino, r)


if __name__ == "__main__":
    main()
