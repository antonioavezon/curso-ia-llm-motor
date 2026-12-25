"""Línea de tiempo en muestras y fotogramas enteros, y subtítulos.

La narración manda. Cada escena dura un número entero de fotogramas y cada fotograma
equivale a 1600 muestras, así que los redondeos no se acumulan.
"""
from __future__ import annotations
import math, re, textwrap
from .modelo import Capsula
from .presentacion import estados
from .util import ErrorProduccion, config


def construir(c: Capsula, muestras: dict[str, int]) -> dict:
    """Si la voz es rápida y la cápsula queda corta, alarga los respiros (hasta 1,7 veces). Nunca toca la voz."""
    d = _construir(c, muestras, 1.0)
    meta = config("produccion")["duracion"].get("objetivo_s")
    if meta and 0.8 * meta <= d["duracion"] < meta:
        # Lo que no se alarga: la voz y el silencio inicial de cada escena.
        fijo = sum(muestras.values()) / d["frecuencia"] + len(c.escenas) * config("produccion")["escena"]["silencio_inicial"]
        d = _construir(c, muestras, min(1.7, (meta - fijo) / (d["duracion"] - fijo)))
    return d


def _construir(c: Capsula, muestras: dict[str, int], respiro: float) -> dict:
    """muestras: duración real de cada segmento, en muestras a la frecuencia del maestro."""
    p, estilos = config("produccion"), config("estilos")
    sr, fps = p["audio"]["frecuencia"], p["video"]["fps"]
    if sr % fps:
        raise ErrorProduccion("La frecuencia de audio debe ser múltiplo de los fotogramas por segundo")
    mpf, k = sr // fps, p["escena"]
    cursor, escenas = 0, []
    for orden, e in enumerate(c.escenas, 1):
        t, segs = cursor + round(k["silencio_inicial"] * sr), []
        for i, s in enumerate(e.segmentos):
            n = muestras[s.id]
            segs.append({"id": s.id, "inicio_muestra": t, "muestras": n, "inicio": t / sr, "fin": (t + n) / sr,
                         "texto": s.texto, "estilo": s.estilo or e.estilo, "muestra": s.muestra})
            t += n
            if i < len(e.segmentos) - 1:
                pausa = s.pausa_despues if s.pausa_despues is not None else estilos[s.estilo or e.estilo]["pausa"]
            else:
                pausa = max(k["silencio_final"], s.pausa_despues or 0)
            t += round(pausa * respiro * sr)
        cuadros = math.ceil((t - cursor) / mpf)
        ev = [{"tipo": "aparicion", "segmento": e.segmentos[i].id, "elementos": e.segmentos[i].muestra,
               "tiempo": segs[i]["inicio"], "estado": n}
              for n, (i, _) in enumerate(estados(e)) if i is not None]
        escenas.append({"id": e.id, "orden": orden, "diapositiva": orden, "plantilla": e.plantilla, "naturaleza": e.naturaleza.value,
                        "inicio_fotograma": cursor // mpf, "fotogramas": cuadros, "inicio": cursor / sr, "fin": (cursor + cuadros * mpf) / sr,
                        "capitulo": e.capitulo, "transicion": e.transicion if orden > 1 else "corte", "segmentos": segs, "eventos": ev})
        cursor += cuadros * mpf
    return {"esquema": "1.0", "capsula": c.id, "version": c.version, "fps": fps, "frecuencia": sr,
            "muestras": cursor, "fotogramas": cursor // mpf, "duracion": cursor / sr, "escenas": escenas}


def _trozos(texto: str, ancho: int, lineas: int) -> list[str]:
    """Parte por oraciones y comas antes que por palabras."""
    maximo, r, actual = ancho * lineas, [], ""

    def cabe(t):
        return len(textwrap.wrap(t, ancho)) <= lineas

    for frase in re.split(r"(?<=[.!?…;:])\s+", texto.strip()):
        if cabe(frase):
            r.append(frase)
            continue
        for parte in re.split(r"(?<=,)\s+", frase):
            for sub in ([parte] if cabe(parte) else textwrap.wrap(parte, int(maximo * 0.8))):
                junto = f"{actual} {sub}".strip()
                if cabe(junto):
                    actual = junto
                else:
                    r.append(actual); actual = sub
        if actual:
            r.append(actual); actual = ""
    unidos: list[str] = []
    for t in r:  # evita rótulos de una o dos palabras
        if unidos and (len(t) < 18 or len(unidos[-1]) < 18) and cabe(f"{unidos[-1]} {t}"):
            unidos[-1] += " " + t
        else:
            unidos.append(t)
    return unidos


def subtitulos(linea: dict) -> list[dict]:
    """El inicio del segmento es exacto; el reparto interno es proporcional al texto.

    Si una voz rápida deja poco tiempo de lectura, el rótulo sigue visible durante la pausa.
    """
    s, r = config("produccion")["subtitulos"], []
    for e in linea["escenas"]:
        for g in e["segmentos"]:
            tz = _trozos(g["texto"], s["caracteres_linea"], s["lineas"])
            total, t = sum(map(len, tz)), g["inicio"]
            for i, x in enumerate(tz):
                fin = g["fin"] if i == len(tz) - 1 else t + (g["fin"] - g["inicio"]) * len(x) / total
                r.append({"segmento": g["id"], "inicio": t, "fin": fin, "texto": "\n".join(textwrap.wrap(x, s["caracteres_linea"]))})
                t = fin
    for a, sig in zip(r, [x["inicio"] for x in r[1:]] + [linea["duracion"]]):
        a["fin"] = max(a["fin"], min(sig - 0.05, a["inicio"] + max(s["minimo_s"], len(a["texto"]) / s["lectura_cps"])))
    return r


def _marca(t: float, sep: str) -> str:
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}"


def a_srt(subs) -> str:
    return "\n".join(f"{i}\n{_marca(s['inicio'], ',')} --> {_marca(s['fin'], ',')}\n{s['texto']}\n" for i, s in enumerate(subs, 1))


def a_vtt(subs) -> str:
    return "WEBVTT\n\n" + "\n".join(f"{s['segmento']}-{i}\n{_marca(s['inicio'], '.')} --> {_marca(s['fin'], '.')}\n{s['texto']}\n" for i, s in enumerate(subs, 1))
