"""Voces del curso: opciones en config/voces_curso.yaml; la elección del administrador se guarda aparte.

La principal es la que se reproduce por defecto. Las ofrecidas son las que el participante podrá elegir.
"""
from __future__ import annotations
import yaml
from .modelo import Voz
from .util import RAIZ, ErrorProduccion, config, escribir

SELECCION = RAIZ / "config" / "voz_seleccionada.yaml"
PROPIA = "propia"  # un guion con motor y voz explícitos, fuera de las voces del curso


def opciones() -> dict:
    return config("voces_curso")["voces"]


def seleccion() -> dict:
    base = config("voces_curso")
    d = (yaml.safe_load(SELECCION.read_text("utf-8")) or {}) if SELECCION.exists() else {}
    principal = d.get("voz") if d.get("voz") in opciones() else base["predeterminada"]
    pedidas = d.get("ofrecidas", base["ofrecidas"])
    return {"principal": principal, "ofrecidas": [k for k in opciones() if k in pedidas or k == principal]}


def seleccionada() -> str:
    return seleccion()["principal"]


def seleccionar(principal: str, ofrecidas: list[str] | None = None) -> None:
    """La principal siempre se ofrece."""
    ofrecidas = seleccion()["ofrecidas"] if ofrecidas is None else ofrecidas
    for k in [principal, *ofrecidas]:
        if k not in opciones():
            raise ErrorProduccion(f"La voz «{k}» no está entre las opciones: {', '.join(opciones())}")
    orden = [k for k in opciones() if k in ofrecidas or k == principal]
    escribir(SELECCION, f"# La escribe el dashboard. Opciones en voces_curso.yaml.\nvoz: {principal}\nofrecidas: [{', '.join(orden)}]\n")


def resolver(voz: Voz | str) -> tuple[str, Voz]:
    """Devuelve la clave (nombre de la carpeta del video) y la voz concreta."""
    if isinstance(voz, Voz):
        return PROPIA, voz
    clave = seleccionada() if voz == "curso" else voz
    if clave not in opciones():
        raise ErrorProduccion(f"La voz «{clave}» no existe. Opciones: curso, {', '.join(opciones())}")
    return clave, Voz.model_validate(opciones()[clave]["voz"])
