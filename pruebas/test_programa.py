"""Contenido: cada cápsula escrita pasa los controles de autoría (citas, extensión, preguntas y material)."""
import subprocess
import sys
import pytest
from llmav.util import RAIZ, config

PROG = config("programa")
CAPS = [c["id"] for m in PROG["modulos"] for c in m["capsulas"]]


def test_cuatro_modulos_de_tres():
    assert [len(m["capsulas"]) for m in PROG["modulos"]] == [3] * 4 and len(set(CAPS)) == 12


@pytest.mark.parametrize("c", CAPS)
def test_capsula(c):
    if not (RAIZ / f"guiones/{c}.yaml").exists():
        pytest.skip("todavía sin escribir")
    r = subprocess.run([sys.executable, RAIZ / "autoria/revisar.py", c], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr[-500:]


def test_ids_de_preguntas_unicos():
    from llmav.modelo import cargar_preguntas
    ids = [p.id for f in (RAIZ / "preguntas").glob("*.yaml") for p in cargar_preguntas(f)]
    assert len(ids) == len(set(ids))
