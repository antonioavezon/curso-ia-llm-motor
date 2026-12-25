"""Rutas, configuración, huellas, escritura atómica y ejecución de comandos."""
from __future__ import annotations
import hashlib, json, os, subprocess, tempfile
from functools import lru_cache
from pathlib import Path
import yaml

RAIZ = Path(__file__).resolve().parents[2]


class ErrorProduccion(RuntimeError):
    """Fallo con mensaje entendible para el productor."""


@lru_cache
def config(nombre: str) -> dict:
    return yaml.safe_load((RAIZ / "config" / f"{nombre}.yaml").read_text("utf-8"))


def huella(*partes) -> str:
    """Huella estable del contenido. Los Path se identifican por sus bytes, no por su nombre."""
    h = hashlib.sha256()
    for p in partes:
        if isinstance(p, Path):
            h.update(huella_archivo(p).encode())
        else:
            h.update(json.dumps(p, ensure_ascii=False, sort_keys=True, default=str).encode())
        h.update(b"\x00")
    return h.hexdigest()[:20]


def huella_archivo(ruta: Path) -> str:
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def escribir(ruta: Path, contenido: str | bytes | dict | list) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(contenido, (dict, list)):
        contenido = json.dumps(contenido, ensure_ascii=False, indent=2) + "\n"
    datos = contenido.encode() if isinstance(contenido, str) else contenido
    fd, tmp = tempfile.mkstemp(dir=ruta.parent, prefix=".tmp-")
    with os.fdopen(fd, "wb") as f:
        f.write(datos)
    os.chmod(tmp, 0o644)
    os.replace(tmp, ruta)
    return ruta


def _afinidad():
    """Núcleos eficientes: 14 °C menos al codificar, con poca pérdida de velocidad."""
    pedidos = set(config("produccion")["recursos"]["nucleos"] or []) & os.sched_getaffinity(0)
    if pedidos:
        os.sched_setaffinity(0, pedidos)


def ejecutar(args: list, limite: float = 600) -> subprocess.CompletedProcess:
    r = subprocess.run([str(a) for a in args], preexec_fn=_afinidad if args[0] == "ffmpeg" else None, capture_output=True, text=True, timeout=limite, stdin=subprocess.DEVNULL)
    if r.returncode:
        raise ErrorProduccion(f"Falló {Path(str(args[0])).name}: {(r.stderr or r.stdout)[-800:].strip()}")
    return r


def ffprobe(ruta: Path) -> dict:
    return json.loads(ejecutar(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", ruta]).stdout)


def duracion(ruta: Path) -> float:
    return float(ffprobe(ruta)["format"]["duration"])
