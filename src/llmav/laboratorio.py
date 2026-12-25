"""Laboratorio comparativo: mismos textos, mismas condiciones, métricas objetivas.

La naturalidad la califica una persona escuchando; aquí nunca se estima.
"""
from __future__ import annotations
import json, sys, time
from pathlib import Path
import numpy as np
import soundfile as sf
import yaml
from . import audio
from .recursos import Muestreo, exclusivo
from .texto import preparar
from .tts.motor import SINTETICAS, Motor, catalogo, huella_voz
from .util import RAIZ, config, escribir, huella

LAB = RAIZ / "laboratorio"
MUESTRAS = LAB / "muestras"
REFERENCIA = ("Las decisiones importantes rara vez llegan con aviso. Aparecen un día cualquiera, en medio de la agenda, "
              "y exigen una respuesta clara. Por eso, quienes dirigen equipos aprenden a escuchar antes de hablar.")


def guiones() -> dict:
    return yaml.safe_load((LAB / "guiones.yaml").read_text("utf-8"))


def tono(ruta: Path) -> tuple[float, float]:
    """Mediana y dispersión (semitonos) de la frecuencia fundamental, por autocorrelación."""
    x, sr = sf.read(ruta, dtype="float32")
    x = x[:: sr // 8000]; sr = sr / (sr // 8000)
    n, f0 = int(sr * 0.04), []
    for i in range(0, len(x) - n, n // 2):
        t = x[i: i + n] - x[i: i + n].mean()
        if np.sqrt(np.mean(t ** 2)) < 0.02:
            continue
        ac = np.correlate(t, t, "full")[n - 1:]
        a, b = int(sr / 350), int(sr / 70)
        k = a + int(np.argmax(ac[a:b]))
        if ac[k] > 0.5 * ac[0]:
            f0.append(sr / k)
    if len(f0) < 10:
        return 0.0, 0.0
    med = float(np.median(f0))
    return med, float(np.std(12 * np.log2(np.array(f0) / med)))


def muestra(m: Motor, texto: str, voz: str, parametros=None, semilla=7, guion="libre") -> dict:
    dicho, _ = preparar(texto, m.clave, config("pronunciacion"))
    ident = huella(huella_voz(m.clave, voz), dicho, parametros or {}, semilla)
    ruta, ficha = MUESTRAS / f"{ident}.wav", MUESTRAS / f"{ident}.json"
    if ruta.exists() and ficha.exists():
        return json.loads(ficha.read_text())
    MUESTRAS.mkdir(parents=True, exist_ok=True)
    bruto = MUESTRAS / f".{ident}.bruto.wav"
    with Muestreo() as uso:
        r = m.sintetizar(dicho, voz, bruto, parametros, semilla)
    r |= audio.limpiar_segmento(bruto, ruta)  # misma sonoridad para todos: comparar volumen sesga
    bruto.unlink()
    f0, var = tono(ruta)
    d = {"id": ident, "motor": m.clave, "voz": voz, "guion": guion, "texto": texto, "texto_sintetizado": dicho, "parametros": parametros or {},
         "semilla": semilla, "fecha": time.strftime("%Y-%m-%dT%H:%M:%S"), "segundos": r["segundos"], "duracion": round(r["duracion"], 2),
         "rtf": round(r["segundos"] / r["duracion"], 3), "carga_s": m.carga_s, "frecuencia": r["frecuencia"], "ram_mb": r["ram_mb"], "vram_mb": r["vram_mb"],
         "tono_hz": round(f0), "variacion_st": round(var, 2), "avisos": audio.validar_segmento(ruta, dicho), "uso": uso.max}
    escribir(ficha, d)
    return d


def disenar_voces():
    """Crea las voces sintéticas de referencia. Solo si faltan: rehacerlas cambiaría el timbre."""
    from .util import ejecutar
    faltan = [v for v in config("voces_disenadas") if not (SINTETICAS / f"{v}.wav").exists()]
    if faltan:
        with Motor("qwen", print) as m:
            for v in faltan:
                b = SINTETICAS / f".{v}.wav"
                r = m.sintetizar(REFERENCIA, v, b, {"temperatura": 0.7}, 7)
                ejecutar(["ffmpeg", "-v", "error", "-y", "-i", b, "-ac", 1, SINTETICAS / f"{v}.wav"]); b.unlink()
                print(v, r)


def main():
    with exclusivo():
        if sys.argv[1] == "disenar":
            return disenar_voces()
        for clave in sys.argv[1:]:
            with Motor(clave) as m:
                for voz in catalogo()[clave]["voces"]:
                    ds = [muestra(m, t, voz, guion=g) for g, t in guiones().items()]
                    f = [d["tono_hz"] for d in ds]
                    print(f"{clave:10} {voz:22} rtf {np.mean([d['rtf'] for d in ds]):.2f} carga {m.carga_s:5.1f}s ram {max(d['ram_mb'] for d in ds)} "
                          f"vram {max(d['vram_mb'] for d in ds)} tono {f} avisos {[d['avisos'] for d in ds if d['avisos']]}", flush=True)


if __name__ == "__main__":
    main()
