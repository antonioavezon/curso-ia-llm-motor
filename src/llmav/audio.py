"""Audio: limpieza de bordes, nivel, unión exacta a fotograma, maestro y mediciones."""
from __future__ import annotations
import json, re
from pathlib import Path
import numpy as np
import pyloudnorm
import soundfile as sf
from .util import ErrorProduccion, config, ejecutar


def cfg() -> dict:
    return config("produccion")["audio"]


def recortar(x: np.ndarray, sr: int, umbral_db=-45, antes=0.04, despues=0.12) -> np.ndarray:
    """Quita silencio solo en los bordes, con margen para no morder consonantes."""
    v = max(1, int(sr * 0.01))
    n = len(x) // v
    if not n:
        return x
    rms = np.sqrt(np.mean(x[: n * v].reshape(n, v) ** 2, axis=1))
    activos = np.flatnonzero(rms > max(rms.max(), 1e-9) * 10 ** (umbral_db / 20))
    if not activos.size:
        return x
    a, b = max(0, activos[0] * v - int(antes * sr)), min(len(x), (activos[-1] + 1) * v + int(despues * sr))
    y = x[a:b].copy()
    f = min(int(sr * 0.008), len(y) // 2)
    if f:
        y[:f] *= np.linspace(0, 1, f)
        y[-f:] *= np.linspace(1, 0, f)
    return y


def sonoridad(x: np.ndarray, sr: int) -> float:
    minimo = int(sr * 0.45)
    if len(x) < minimo:
        x = np.pad(x, (0, minimo - len(x)))
    return float(pyloudnorm.Meter(sr).integrated_loudness(x))


def limpiar_segmento(origen: Path, destino: Path) -> dict:
    """Del WAV del motor a 48 kHz mono, con ganancia lineal (sin compresión)."""
    c = cfg()
    tmp = destino.with_suffix(".48k.wav")
    ejecutar(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", origen, "-ac", 1, "-af",
              f"highpass=f=50,aresample={c['frecuencia']}:resampler=soxr:precision=28", "-c:a", "pcm_f32le", tmp])
    x, sr = sf.read(tmp, dtype="float32")
    tmp.unlink()
    if not x.size or np.abs(x).max() < 1e-3:
        raise ErrorProduccion(f"Segmento sin voz audible: {origen.name}")
    x = recortar(x, sr)
    l = sonoridad(x, sr)
    ganancia = c["lufs"] - l if np.isfinite(l) else 0.0
    x = x * 10 ** (ganancia / 20)
    sf.write(destino, x, sr, subtype="FLOAT")
    return {"duracion": len(x) / sr, "lufs_original": round(l, 2), "ganancia_db": round(ganancia, 2)}


def validar_segmento(ruta: Path, texto: str) -> list[str]:
    """Detecta fallos típicos de los TTS: cortes, alargues, silencios internos y saturación."""
    x, sr = sf.read(ruta, dtype="float32")
    dur, avisos = len(x) / sr, []
    ritmo = len(re.sub(r"\W", "", texto)) / dur
    if not 7 <= ritmo <= 22:
        avisos.append(f"ritmo inusual: {ritmo:.1f} letras/s")
    v = int(sr * 0.02)
    n = len(x) // v
    mudo = np.sqrt(np.mean(x[: n * v].reshape(n, v) ** 2, axis=1)) < 10 ** (-50 / 20)
    racha = maxima = 0
    for m in mudo:
        racha = racha + 1 if m else 0
        maxima = max(maxima, racha)
    if maxima * 0.02 > 1.5:
        avisos.append(f"silencio interno de {maxima * 0.02:.1f} s")
    if np.mean(np.abs(x) >= 0.999) > 0.005:
        avisos.append("saturación")
    return avisos


def montar(piezas: list[tuple[int, Path]], total: int, destino: Path) -> None:
    """Coloca cada segmento en su muestra exacta. No admite solapes."""
    sr = cfg()["frecuencia"]
    pista, cursor = np.zeros(total, np.float32), 0
    for inicio, ruta in piezas:
        x, f = sf.read(ruta, dtype="float32")
        if f != sr or inicio < cursor or inicio + len(x) > total:
            raise ErrorProduccion(f"Segmento fuera de la línea de tiempo: {ruta.name}")
        pista[inicio: inicio + len(x)] = x
        cursor = inicio + len(x)
    sf.write(destino, pista, sr, subtype="FLOAT")


def medir(ruta: Path) -> dict:
    r = ejecutar(["ffmpeg", "-nostdin", "-hide_banner", "-i", ruta, "-map", "0:a:0", "-af",
                  "loudnorm=print_format=json", "-f", "null", "-"]).stderr
    d = json.loads(r[r.rindex("{"): r.rindex("}") + 1])
    return {"lufs": float(d["input_i"]), "pico_dbtp": float(d["input_tp"]), "rango_lu": float(d["input_lra"])}


def masterizar(origen: Path, destino: Path) -> dict:
    """Maestro WAV de 24 bits. Ganancia lineal y un limitador que solo toca picos aislados."""
    c = cfg()
    ganancia = c["lufs"] - medir(origen)["lufs"]
    r = _limitar(origen, destino, ganancia)
    if abs(c["lufs"] - r["lufs"]) > 0.3:  # el limitador resta nivel: se compensa una vez
        r = _limitar(origen, destino, ganancia + min(1.5, c["lufs"] - r["lufs"]))
    return r


def _limitar(origen: Path, destino: Path, ganancia: float) -> dict:
    c = cfg()
    techo = 10 ** ((c["pico_dbtp"] - 0.5) / 20)
    ejecutar(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", origen, "-af",
              f"volume={ganancia:.3f}dB,aresample=192000,alimiter=limit={techo:.4f}:level=0:attack=5:release=60:latency=1,aresample={c['frecuencia']}",
              "-c:a", "pcm_s24le", destino])
    return medir(destino)
