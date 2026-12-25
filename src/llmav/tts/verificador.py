"""Transcribe audios con Whisper para detectar palabras omitidas o inventadas.

Uso: python verificador.py <carpeta de modelos> < lista de rutas > JSON por línea.
"""
import json, os, sys

canal = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
import librosa, torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor

d = sys.argv[1] + "/whisper"
p = WhisperProcessor.from_pretrained(d)
m = WhisperForConditionalGeneration.from_pretrained(d, dtype=torch.float16).to("cuda").eval()
for ruta in sys.stdin.read().split("\n"):
    if ruta:
        x, _ = librosa.load(ruta, sr=16000)
        e = p(x, sampling_rate=16000, return_tensors="pt").input_features.to("cuda", torch.float16)
        with torch.inference_mode():
            s = m.generate(e, language="es", task="transcribe", max_new_tokens=300)
        canal.write(json.dumps({"ruta": ruta, "texto": p.batch_decode(s, skip_special_tokens=True)[0].strip()}, ensure_ascii=False) + "\n")
        canal.flush()
