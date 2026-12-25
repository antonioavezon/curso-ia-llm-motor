import sys
from pathlib import Path
from comun import servir

BASE = Path(sys.argv[1])
DIR, REF = BASE / "chatterbox", BASE / "voces_sinteticas"


def cargar():
    import torch
    from safetensors.torch import load_file
    from chatterbox.models.s3gen import S3Gen
    from chatterbox.models.t3 import T3
    from chatterbox.models.t3.modules.t3_config import T3Config
    from chatterbox.models.tokenizers import MTLTokenizer
    from chatterbox.models.voice_encoder import VoiceEncoder
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS, Conditionals
    d = "cuda"
    ve = VoiceEncoder(); ve.load_state_dict(load_file(DIR / "ve.safetensors")); ve.to(d).eval()
    t3 = T3(T3Config.multilingual()); t3.load_state_dict(load_file(DIR / "t3_es_mx_latam.safetensors")); t3.to(d).eval()
    s3 = S3Gen()
    r = s3.load_state_dict(load_file(DIR / "s3gen_v3.safetensors"), strict=False)
    # Son tablas fijas que el constructor ya calculó; cualquier otra diferencia es un error.
    if r.unexpected_keys or set(r.missing_keys) - {"tokenizer._mel_filters", "tokenizer.window"}:
        raise RuntimeError(f"Pesos incompatibles: {r}")
    s3.to(d).eval()
    incluida = Conditionals.load(DIR / "conds.pt", map_location=d).to(d)
    m = ChatterboxMultilingualTTS(t3, s3, ve, MTLTokenizer(str(DIR / "grapheme_mtl_merged_expanded_v1.json")), d, conds=incluida)
    memoria = {"incluida": incluida}

    def sintetizar(p):
        par, voz = p["parametros"], p["voz"]
        ex = float(par.get("exageracion", 0.5))
        if voz not in memoria:
            m.prepare_conditionals(str(REF / f"{voz}.wav"), exaggeration=ex)
            memoria[voz] = m.conds
        m.conds = memoria[voz]
        onda = m.generate(p["texto"], language_id="es", exaggeration=ex, cfg_weight=float(par.get("cfg", 0.5)),
                          temperature=float(par.get("temperatura", 0.7)))
        return onda.squeeze(0).numpy(), m.sr

    return sintetizar, torch


servir(cargar)
