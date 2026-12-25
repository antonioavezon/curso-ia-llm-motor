import sys
from pathlib import Path
from comun import servir

MODELOS = Path(sys.argv[1]) / "piper"


def cargar():
    import numpy as np
    from piper_tts import PiperVoice, SynthesisConfig
    voces = {}

    def sintetizar(p):
        if p["voz"] not in voces:
            voces.clear()
            voces[p["voz"]] = PiperVoice.load(MODELOS / f"{p['voz']}.onnx")
        v = voces[p["voz"]]
        cfg = SynthesisConfig(length_scale=1 / float(p["parametros"].get("velocidad", 1)))
        sr = v.config.sample_rate
        partes = []
        for c in v.synthesize(p["texto"], cfg):
            partes += [c.audio_float_array, np.zeros(int(sr * 0.25), np.float32)]
        return np.concatenate(partes[:-1]), sr

    return sintetizar, None


servir(cargar)
