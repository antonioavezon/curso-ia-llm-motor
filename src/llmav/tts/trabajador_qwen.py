import sys
from pathlib import Path
from comun import servir

DIR = Path(sys.argv[1]) / "qwen_design"


def cargar():
    import torch
    from qwen_tts import Qwen3TTSModel
    m = Qwen3TTSModel.from_pretrained(str(DIR), device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")

    def sintetizar(p):
        par = p["parametros"]
        ondas, sr = m.generate_voice_design(
            text=p["texto"], language="Spanish",
            instruct=" ".join(x for x in (p.get("descripcion"), p.get("instruccion")) if x),
            temperature=float(par.get("temperatura", 0.7)), max_new_tokens=1024)
        return ondas[0], sr

    return sintetizar, torch


servir(cargar)
