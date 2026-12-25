"""El control de autoría rechaza frases que se oyen de dos maneras, sin molestar a las claras."""
import sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "autoria"))
from revisar import AMBIGUAS


def ambigua(t):
    return any(p.search(t) for p, _ in AMBIGUAS)


@pytest.mark.parametrize("t", ["ronda los treinta y uno con dos gigabytes", "cuesta un dólar con once", "entre uno y unos cincuenta",
                               "lote de treinta y dos y dos mil tokens", "un corpus del siglo diecinueve", "E 417 y E 447 se parecen", "RAG construye un contexto"])
def test_rechaza(t):
    assert ambigua(t)


@pytest.mark.parametrize("t", ["treinta y uno coma dos gigabytes", "un valor entre cuatro y sesenta y cuatro alcanza", "aparece el error E 417 al facturar",
                               "desde uno hasta cincuenta ejemplos", "El sistema RAG construye un contexto", "entre veinte y cincuenta documentos"])
def test_acepta(t):
    assert not ambigua(t)
