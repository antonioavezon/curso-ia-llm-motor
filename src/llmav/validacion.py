"""Control de calidad del entregable. Los umbrales se justifican en docs/FASE_01_PRUEBAS.md."""
from __future__ import annotations
import re
from pathlib import Path
import numpy as np
import soundfile as sf
from .audio import cfg, medir
from .util import config, ejecutar, ffprobe

DERIVA_MAX = 0.05       # s, entre video y audio
DESVIO_MAX = 0.05       # s, entre el inicio previsto y el medido de cada segmento


def _seg(t):
    h, m, s = t.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def leer_subtitulos(ruta: Path) -> list[tuple[float, float, str]]:
    r = []
    for b in re.split(r"\n\n+", ruta.read_text("utf-8").strip()):
        ls = b.splitlines()
        i = next((i for i, x in enumerate(ls) if "-->" in x), None)
        if i is not None:
            a, z = ls[i].split(" --> ")
            r.append((_seg(a), _seg(z), " ".join(ls[i + 1:])))
    return r


def inicios_medidos(maestro: Path, linea: dict) -> list[float]:
    """Desvío entre el inicio previsto y la primera energía audible tras una pausa del maestro."""
    x, sr = sf.read(maestro, dtype="float32")
    v, r = sr // 200, []
    for e in linea["escenas"]:
        for g in e["segmentos"]:
            a = g["inicio_muestra"]
            tramo = np.abs(x[max(0, a - v * 20): a + sr])
            n = len(tramo) // v
            activo = np.flatnonzero(tramo[: n * v].reshape(n, v).max(1) > 0.004)
            r.append((activo[0] * v - min(a, v * 20)) / sr if activo.size else 9.0)
    return r


def validar(d: Path, linea: dict, voz: dict | None = None) -> dict:
    video, maestro = d / "video.mp4", d / "audio_maestro.wav"
    p = ffprobe(video)
    por = {s["codec_type"]: s for s in p["streams"]}
    v, a = por["video"], por["audio"]
    dv, da, T = float(v["duration"]), float(a["duration"]), linea["duracion"]
    m, c = medir(maestro), cfg()
    subs, vtt = leer_subtitulos(d / "subtitulos.srt"), leer_subtitulos(d / "subtitulos.vtt")
    dicho = " ".join(g["texto"] for e in linea["escenas"] for g in e["segmentos"])
    desv = inicios_medidos(maestro, linea)
    lim = linea.get("limites") or config("produccion")["duracion"]
    dec = ejecutar(["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", video, "-map", "0:v", "-map", "0:a", "-f", "null", "-"], 1800).stderr
    negro = ejecutar(["ffmpeg", "-nostdin", "-hide_banner", "-i", video, "-vf", "blackdetect=d=0.2:pix_th=0.02", "-an", "-f", "null", "-"], 1800).stderr
    datos = open(video, "rb").read(4 * 2**20)
    pruebas = {
        "decodificacion_completa": (not dec.strip(), dec.strip()[:200] or "sin errores"),
        "formato": ((v["codec_name"], v["pix_fmt"], a["codec_name"], v["width"], v["height"]) == ("h264", "yuv420p", "aac", 1920, 1080),
                    f"{v['codec_name']} {v['profile']} {v['pix_fmt']} {v['width']}x{v['height']} + {a['codec_name']}"),
        "fotogramas_exactos": (int(v["nb_frames"]) == linea["fotogramas"], f"{v['nb_frames']} de {linea['fotogramas']}"),
        "deriva_audio_video": (max(abs(dv - T), abs(da - T)) <= DERIVA_MAX, f"video {dv - T:+.3f} s, audio {da - T:+.3f} s"),
        "inicio_de_segmentos": (max(map(abs, desv)) <= DESVIO_MAX, f"desvío máximo {max(map(abs, desv)) * 1000:.0f} ms"),
        "sonoridad": (abs(m["lufs"] - c["lufs"]) <= c["tolerancia_lufs"], f"{m['lufs']:.1f} LUFS"),
        "pico": (m["pico_dbtp"] <= c["pico_dbtp"] + 0.1, f"{m['pico_dbtp']:.1f} dBTP"),
        "subtitulos_completos": (" ".join(s[2] for s in subs).split() == dicho.split() and len(vtt) == len(subs), f"{len(subs)} rótulos"),
        "subtitulos_en_orden": (all(x[1] > x[0] for x in subs) and all(b[0] >= a_[1] - 0.002 for a_, b in zip(subs, subs[1:])) and subs[-1][1] <= T, "sin solapes"),
        "lectura_de_subtitulos": (max(len(s[2]) / (s[1] - s[0]) for s in subs) <= 21, f"máx. {max(len(s[2]) / (s[1] - s[0]) for s in subs):.1f} caracteres/s"),
        "sin_negros": ("black_start" not in negro, "sin tramos negros"),
        "carga_progresiva": (0 < datos.find(b"moov") < (datos.find(b"mdat") if b"mdat" in datos else 1 << 60), "índice al inicio del archivo"),
        "duracion": (lim["minimo_s"] <= T <= lim["maximo_s"], f"{T / 60:.1f} min"),
    }
    oidos = {k: x["error_palabras"] for k, x in (voz or {}).items() if "error_palabras" in x}
    if oidos:
        malos = [f"{k} ({v:.0%})" for k, v in oidos.items() if v > config("produccion")["voz"]["tolerancia"]]
        leves = sum(v > 0 for v in oidos.values()) - len(malos)
        pruebas["voz_dice_lo_escrito"] = (not malos, f"{len(oidos)} segmentos transcritos" + (f"; revisar {', '.join(malos)}" if malos else "") + (f"; {leves} con diferencias menores" if leves else ""))
    if voz:
        raros = [f"{k}: {', '.join(x['avisos'])}" for k, x in voz.items() if x["avisos"]]
        pruebas["ritmo_de_voz"] = (not raros, "; ".join(raros) or "sin anomalías")
    r = {k: {"aprobada": bool(ok), "medido": det} for k, (ok, det) in pruebas.items()}
    return {"aprobada": all(x["aprobada"] for x in r.values()), "pruebas": r, "audio": m,
            "alcance": "Mide archivos y tiempos. No evalúa naturalidad ni pronunciación: eso requiere escucha humana."}
