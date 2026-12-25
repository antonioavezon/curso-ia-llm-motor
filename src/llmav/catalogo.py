"""Catálogo que leerá la plataforma: qué voces puede elegir el participante en cada cápsula."""
from __future__ import annotations
import json
from pathlib import Path
from . import tuberia, voces
from .modelo import cargar
from .util import RAIZ, escribir, huella

GUIONES = RAIZ / "guiones"


def estado_voces(guion: Path) -> dict[str, dict]:
    """Situación de cada voz producida. Un video hecho con otra versión del guion no está vigente."""
    c = cargar(guion)
    actual, r = huella(c.model_dump(mode="json")), {}
    for m in sorted((tuberia.SALIDA / c.id).glob("*/metadatos.json")):
        d = json.loads(m.read_text("utf-8"))
        r[m.parent.name] = {"vigente": d["huella_guion"] == actual, "aprobada": d["validacion_aprobada"], "duracion": d["duracion"], "capitulos": d.get("capitulos", []), "version": d["version"]}
    return r


def publicar(guion: Path) -> dict:
    """Escribe capsula.json. Solo ofrece videos vigentes y aprobados de las voces habilitadas."""
    c, sel, est = cargar(guion), voces.seleccion(), estado_voces(guion)
    listas = [k for k in sel["ofrecidas"] if est.get(k, {}).get("vigente") and est[k]["aprobada"]]
    d = {"esquema": "1.0", "capsula": c.id, "modulo": c.modulo, "titulo": c.titulo, "version": c.version,
         "voz_principal": sel["principal"] if sel["principal"] in listas else (listas[0] if listas else None),
         "voces": [{"clave": k, "nombre": voces.opciones()[k]["nombre"], "duracion": est[k]["duracion"], "capitulos": est[k]["capitulos"], "metadatos": f"{k}/metadatos.json",
                    "video": f"{k}/video.mp4", "vtt": f"{k}/subtitulos.vtt", "miniatura": f"{k}/miniatura.jpg"} for k in listas],
         "voces_pendientes": [k for k in sel["ofrecidas"] if k not in listas]}
    escribir(tuberia.SALIDA / c.id / "capsula.json", d)
    return d


def publicar_todo() -> None:
    for g in sorted(GUIONES.glob("*.yaml")):
        if (tuberia.SALIDA / g.stem).exists():
            publicar(g)
