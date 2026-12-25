"""Lectura de recursos, pausa térmica, exclusión de la GPU y muestreo de consumo."""
from __future__ import annotations
import contextlib, fcntl, shutil, threading, time
from pathlib import Path
import psutil
from .util import RAIZ, ErrorProduccion, config

_nvml = None


def _gpu() -> dict | None:
    global _nvml
    try:
        import pynvml as n
        if _nvml is None:
            n.nvmlInit()
            _nvml = n.nvmlDeviceGetHandleByIndex(0)
        m = n.nvmlDeviceGetMemoryInfo(_nvml)
        nombre = n.nvmlDeviceGetName(_nvml)
        return {"nombre": nombre if isinstance(nombre, str) else nombre.decode(),
                "uso": n.nvmlDeviceGetUtilizationRates(_nvml).gpu,
                "vram_usada_mb": m.used >> 20, "vram_total_mb": m.total >> 20,
                "temperatura": n.nvmlDeviceGetTemperature(_nvml, n.NVML_TEMPERATURE_GPU)}
    except Exception:
        return None


def temperatura_cpu() -> float | None:
    s = psutil.sensors_temperatures().get("coretemp") or []
    return next((x.current for x in s if x.label.startswith("Package")), max((x.current for x in s), default=None))


def estado() -> dict:
    r, d = psutil.virtual_memory(), shutil.disk_usage(RAIZ)
    return {"cpu": psutil.cpu_percent(), "cpu_temperatura": temperatura_cpu(), "ram_total_mb": r.total >> 20,
            "ram_disponible_mb": r.available >> 20, "swap_usada_mb": psutil.swap_memory().used >> 20,
            "disco_libre_gb": round(d.free / 1e9, 1), "gpu": _gpu()}


def esperar_condiciones(avisar=lambda m: None) -> float:
    """Pausa hasta enfriar. Devuelve los segundos esperados."""
    c, t0 = config("produccion")["recursos"], time.monotonic()
    e = estado()
    if e["disco_libre_gb"] < c["disco_minimo_gb"]:
        raise ErrorProduccion(f"Quedan {e['disco_libre_gb']} GB libres; se necesitan {c['disco_minimo_gb']}.")
    if e["ram_disponible_mb"] < c["ram_minima_mb"]:
        raise ErrorProduccion(f"Quedan {e['ram_disponible_mb']} MB de RAM; se necesitan {c['ram_minima_mb']}. Cierre aplicaciones.")

    def supera(cpu, gpu):
        return (temperatura_cpu() or 0) > cpu or ((_gpu() or {}).get("temperatura") or 0) > gpu

    if supera(c["cpu_pausa_c"], c["gpu_pausa_c"]):
        avisar("Pausa térmica: esperando a que baje la temperatura")
        while supera(c["cpu_reanuda_c"], c["gpu_reanuda_c"]):
            if time.monotonic() - t0 > c["espera_maxima_s"]:
                raise ErrorProduccion("El equipo no se enfrió a tiempo. Puede reanudar más tarde: lo ya generado se conserva.")
            time.sleep(2)
    return time.monotonic() - t0


@contextlib.contextmanager
def exclusivo(nombre: str = "pesado", esperar: bool = True):
    """Un solo proceso pesado a la vez, también entre la web y la terminal."""
    ruta = RAIZ / "trabajo" / f".{nombre}.lock"
    ruta.parent.mkdir(exist_ok=True)
    with open(ruta, "w") as f:
        with contextlib.ExitStack() as abiertos:
            # También respeta a los otros cursos de este equipo: comparten la misma GPU. Solo lee su archivo.
            otros = []
            for o in config("produccion")["recursos"]["bloqueos_ajenos"]:
                if (o := Path(o).expanduser()).exists():
                    otros.append(abiertos.enter_context(open(o)))
            try:
                for x in [f, *otros]:
                    fcntl.flock(x, fcntl.LOCK_EX | (0 if esperar else fcntl.LOCK_NB))
            except BlockingIOError:
                raise ErrorProduccion("Ya hay un trabajo de generación en curso, en este curso o en otro.")
            yield


class Muestreo:
    """Máximos de consumo del equipo mientras dura un bloque `with`."""

    def __enter__(self):
        self.max: dict = {}
        self._fin = threading.Event()
        self._t0 = time.monotonic()
        self._hilo = threading.Thread(target=self._bucle, daemon=True)
        self._hilo.start()
        return self

    def _bucle(self):
        while True:
            e = estado()
            g = e["gpu"] or {}
            for k, v in {"cpu_pct": e["cpu"], "cpu_c": e["cpu_temperatura"], "ram_usada_mb": e["ram_total_mb"] - e["ram_disponible_mb"],
                         "gpu_pct": g.get("uso"), "gpu_c": g.get("temperatura"), "vram_mb": g.get("vram_usada_mb")}.items():
                if v is not None:
                    self.max[k] = max(self.max.get(k, 0), v)
            if self._fin.wait(0.5):
                return

    def __exit__(self, *a):
        self._fin.set()
        self._hilo.join(3)
        self.max["segundos"] = round(time.monotonic() - self._t0, 2)
