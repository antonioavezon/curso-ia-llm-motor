import sys
from pathlib import Path
from comun import servir

DIR = Path(sys.argv[1]) / "kokoro"


def cargar():
    import numpy as np, torch
    from kokoro import KModel, KPipeline
    disp = "cuda" if torch.cuda.is_available() else "cpu"
    modelo = KModel(repo_id="hexgrad/Kokoro-82M", config=str(DIR / "config.json"), model=str(DIR / "kokoro-v1_0.pth")).to(disp).eval()
    tuberia = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M", model=modelo)

    def sintetizar(p):
        voz = str(DIR / "voices" / f"{p['voz']}.pt")
        partes = [r.audio.cpu().numpy() for r in tuberia(p["texto"], voice=voz, speed=float(p["parametros"].get("velocidad", 1)))]
        return np.concatenate(partes), 24000

    return sintetizar, torch


servir(cargar)
