"""Bucle compartido por los trabajadores. Se ejecuta en el entorno propio de cada motor.

Protocolo: una petición JSON por línea en la entrada y una respuesta por línea en la salida.
"""
import json, os, random, resource, sys, time


def servir(cargar):
    canal = os.fdopen(os.dup(1), "w")
    os.dup2(2, 1)  # lo que impriman las bibliotecas va al registro, no al protocolo
    nucleos = {int(n) for n in sys.argv[2].split(",") if n} & os.sched_getaffinity(0) if len(sys.argv) > 2 else set()
    if nucleos:
        os.sched_setaffinity(0, nucleos)
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")

    def responder(d):
        canal.write(json.dumps(d, ensure_ascii=False) + "\n")
        canal.flush()

    try:
        t = time.monotonic()
        sintetizar, torch = cargar()
        responder({"ok": True, "listo": True, "carga_s": round(time.monotonic() - t, 3)})
    except Exception as e:
        responder({"ok": False, "error": f"No se pudo cargar el motor: {type(e).__name__}: {e}"})
        raise
    import numpy as np
    import soundfile as sf
    for linea in sys.stdin:
        try:
            p = json.loads(linea)
            random.seed(p["semilla"]); np.random.seed(p["semilla"])
            if torch is not None:
                torch.manual_seed(p["semilla"])
                if torch.cuda.is_available():
                    torch.cuda.reset_peak_memory_stats()
            t = time.monotonic()
            onda, sr = sintetizar(p)
            onda = np.asarray(onda, dtype=np.float32).squeeze()
            if onda.ndim != 1 or not onda.size or not np.isfinite(onda).all():
                raise ValueError("el motor devolvió audio vacío o inválido")
            seg = time.monotonic() - t
            sf.write(p["salida"], onda, sr, subtype="PCM_24", format="WAV")
            vram = torch.cuda.max_memory_reserved() / 2**20 if torch is not None and torch.cuda.is_available() else 0
            dur = onda.size / sr
            responder({"ok": True, "segundos": round(seg, 3), "duracion": round(dur, 3), "rtf": round(seg / dur, 3),
                       "frecuencia": sr, "vram_mb": round(vram),
                       "ram_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024)})
        except Exception as e:
            responder({"ok": False, "error": f"{type(e).__name__}: {e}"})
