"""Produce todo lo que falta, en orden, y se detiene cuando están las 12 cápsulas en las voces ofrecidas.

Cada cápsula se produce solo si pasa los controles de contenido. Los guiones que aún se escriben se esperan.
"""
import subprocess, sys, time
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "src"))
from llmav import catalogo, voces
from llmav.util import config
PY = sys.executable
CAPS = [c["id"] for m in config("programa")["modulos"] for c in m["capsulas"]]
fallos: dict[tuple, int] = {}  # por cápsula, voz y versión del guion: al corregirlo se vuelve a intentar


def llave(c, v):
    return c, v, (R / f"guiones/{c}.yaml").stat().st_mtime_ns


def lista(c, v):
    e = catalogo.estado_voces(R / f"guiones/{c}.yaml").get(v, {})
    return e.get("vigente") and e.get("aprobada")


def siguiente():
    orden = [voces.seleccionada()] + [v for v in voces.seleccion()["ofrecidas"] if v != voces.seleccionada()]
    espera = False
    for v in orden:
        for c in CAPS:
            if not all((R / x).exists() for x in (f"guiones/{c}.yaml", f"preguntas/corto_{c}.yaml", f"preguntas/final_{c}.yaml", f"materiales/{c}.yaml")):
                espera = True
            elif not lista(c, v) and fallos.get(llave(c, v), 0) < 1:
                return c, v
    pendientes = any(not lista(c, v) for v in orden for c in CAPS if (R / f"guiones/{c}.yaml").exists())
    return "espera" if espera or pendientes else None  # espera una corrección en lugar de terminar


while (s := siguiente()) is not None:
    if s == "espera":
        time.sleep(60)
        continue
    c, v = s
    k = llave(c, v)
    if subprocess.run([PY, R / "autoria/revisar.py", c]).returncode:
        fallos[k] = fallos.get(k, 0) + 1
        time.sleep(60)
        continue
    if not (R / f"materiales/{c}.pdf").exists():
        subprocess.run([PY, "-m", "llmweb.materiales", c])
    if subprocess.run([PY, "-m", "llmav.tuberia", f"guiones/{c}.yaml", "--voz", v]).returncode:
        fallos[k] = fallos.get(k, 0) + 1
print("COLA TERMINADA", {f"{c}/{v}" for c, v, _ in fallos if not lista(c, v)}, flush=True)
