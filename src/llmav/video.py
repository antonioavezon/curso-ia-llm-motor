"""Clips por escena (independientes y en caché) y montaje final sin recodificar."""
from __future__ import annotations
from pathlib import Path
from .util import config, ejecutar


def clip(estados: list[Path], tiempos: list[float], fotogramas: int, destino: Path,
         previa: Path | None = None, zoom_previo: float = 1.0, zoom: float = 1.0) -> None:
    """estados[0] se ve desde el inicio; estados[i] aparece en tiempos[i-1] (segundos dentro de la escena)."""
    v, k = config("produccion")["video"], config("produccion")["escena"]
    fps, W, H, dur = v["fps"], v["ancho"], v["alto"], fotogramas / v["fps"]
    args, filtros = ["-filter_complex_threads", v["hilos"]], []
    for img in estados + ([previa] if previa else []):
        args += ["-loop", 1, "-framerate", fps, "-t", f"{dur:.6f}", "-i", img]
    for i in range(len(estados)):
        filtros.append(f"[{i}:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv444p,setsar=1[e{i}]")
    act = "e0"
    for i, t in enumerate(tiempos, 1):
        filtros.append(f"[{act}][e{i}]xfade=duration={k['aparicion']}:offset={max(0, min(t, dur - 0.1)):.4f}[x{i}]")
        act = f"x{i}"
    if zoom > 1:
        filtros.append(f"[{act}]zoompan=z='1+{zoom - 1:.4f}*on/{fotogramas}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:s={W}x{H}:fps={fps}[z]")
        act = "z"
    if previa:
        n = len(estados)
        filtros.append(f"[{n}:v]scale=out_color_matrix=bt709:out_range=tv,format=yuv444p,setsar=1,crop=iw/{zoom_previo}:ih/{zoom_previo},scale={W}:{H}:flags=lanczos[prev]")
        filtros.append(f"[prev][{act}]xfade=duration={k['transicion']}:offset=0[f]")
        act = "f"
    filtros.append(f"[{act}]scale={W}:{H}:flags=lanczos,format=yuv420p,trim=end_frame={fotogramas},setpts=PTS-STARTPTS[s]")
    cod = (["-c:v", "h264_nvenc", "-preset", "p6", "-rc", "vbr", "-cq", 19, "-b:v", 0] if v["codificador"] == "h264_nvenc"
           else ["-c:v", "libx264", "-preset", v["preset"], "-crf", v["crf"], "-tune", "animation"])
    ejecutar(["ffmpeg", "-nostdin", "-v", "error", "-y", *args, "-filter_complex", ";".join(filtros), "-map", "[s]",
              "-frames:v", fotogramas, *cod, "-threads", v["hilos"], "-profile:v", "high", "-level", "4.1", "-g", fps * 2, "-bf", 2,
              "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-video_track_timescale", 30000, "-an", destino], 900)


def montar(clips: list[Path], maestro: Path, srt: Path, destino: Path, titulo: str) -> None:
    lista = destino.with_suffix(".txt")
    lista.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    try:
        ejecutar(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", 0, "-i", lista, "-i", maestro, "-i", srt,
                  "-map", "0:v", "-map", "1:a", "-map", "2:s", "-c:v", "copy", "-c:a", "aac", "-b:a", f"{config('produccion')['audio']['aac_kbps']}k",
                  "-c:s", "mov_text", "-metadata:s:a:0", "language=spa", "-metadata:s:s:0", "language=spa", "-disposition:s:0", 0,
                  "-metadata", f"title={titulo}", "-movflags", "+faststart", destino], 600)
    finally:
        lista.unlink()


def miniatura(img: Path, destino: Path) -> None:
    ejecutar(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", img, "-vf", "scale=1280:720:flags=lanczos", "-q:v", 3, "-update", 1, destino])
