import re
import subprocess
import pytest
import yaml
from fastapi.testclient import TestClient
from llmav import voces
from llmav.modelo import Referencia, Voz
from llmav.tts.motor import catalogo
from llmav.util import RAIZ, ErrorProduccion, config, huella_archivo
from llmav.verificar import error_palabras
from llmav.web import app as w

F, MAPA = config("fuentes")["fuentes"], None


@pytest.fixture
def aislada(tmp_path, monkeypatch):
    monkeypatch.setattr(w.cat, "publicar_todo", lambda: None)
    monkeypatch.setattr(voces, "SELECCION", tmp_path / "v.yaml")


def test_tres_voces_disponibles():
    if not (RAIZ / "modelos/voces_sinteticas").exists():
        pytest.skip("sin modelos de voz")
    c = catalogo()
    assert list(voces.opciones()) == ["ejecutiva", "ejecutivo", "incluida"]
    for o in voces.opciones().values():
        assert o["voz"]["voz"] in c[o["voz"]["motor"]]["voces"]


def test_elegir_voz(aislada):
    assert voces.seleccionada() == "ejecutiva"
    voces.seleccionar("ejecutivo")
    assert voces.resolver("curso")[1].voz == "ejecutivo_latam"
    assert voces.resolver("incluida")[0] == "incluida"
    fija = Voz(motor="piper", voz="x")
    assert voces.resolver(fija) == ("propia", fija)
    for f in (voces.seleccionar, voces.resolver):
        with pytest.raises(ErrorProduccion):
            f("nadie")


def test_elegir_voz_por_web(aislada):
    if not list((RAIZ / "laboratorio/muestras").glob("*.wav")):
        pytest.skip("sin muestras de voz")
    c, h = TestClient(w.app), {"x-llm": "1"}
    assert c.post("/api/configuracion/voz", json={"voz": "incluida"}, headers=h).json()["seleccionada"] == "incluida"
    r = c.get("/api/configuracion").json()
    assert r["seleccionada"] == "incluida" and all(v["muestra"] for v in r["voces"].values())
    assert c.post("/api/configuracion/voz", json={"voz": "../x"}, headers=h).status_code == 422


@pytest.mark.parametrize("clave", F)
def test_documento_es_la_edicion_registrada(clave):
    if not (RAIZ / "fuentes" / F[clave]["archivo"]).exists():
        pytest.skip("el libro no se distribuye")
    assert huella_archivo(RAIZ / "fuentes" / F[clave]["archivo"]) == F[clave]["sha256"]


def test_referencias_se_validan():
    Referencia(documento="aie", seccion="x", pagina_impresa="40", pagina_fisica=40)
    for malo in ({"documento": "otro"}, {"pagina_impresa": "41"}, {"parte": "guia"}, {"pagina_fisica": 9999}):
        with pytest.raises(ValueError):
            Referencia(**{"documento": "aie", "seccion": "x", "pagina_impresa": "40", "pagina_fisica": 40, **malo})


def test_formato_de_miles_no_cuenta_como_error():
    assert error_palabras("USD 1.250.000", "$1,250,000") == 0


def test_principal_siempre_se_ofrece(aislada):
    assert voces.seleccion() == {"principal": "ejecutiva", "ofrecidas": ["ejecutiva", "ejecutivo"]}
    voces.seleccionar("incluida", ["ejecutivo"])
    assert voces.seleccion() == {"principal": "incluida", "ofrecidas": ["ejecutivo", "incluida"]}
    with pytest.raises(ErrorProduccion):
        voces.seleccionar("ejecutiva", ["nadie"])


def test_catalogo_solo_ofrece_videos_vigentes_y_aprobados(aislada, tmp_path, monkeypatch):
    import json
    from llmav import catalogo as k, tuberia
    from llmav.modelo import cargar
    from llmav.util import huella
    monkeypatch.setattr(tuberia, "SALIDA", tmp_path)
    g = RAIZ / "guiones" / "m1c1.yaml"
    h = huella(cargar(g).model_dump(mode="json"))

    def poner(voz, huella_guion=h, aprobada=True):
        d = tmp_path / "m1c1" / voz
        d.mkdir(parents=True, exist_ok=True)
        (d / "metadatos.json").write_text(json.dumps({"huella_guion": huella_guion, "validacion_aprobada": aprobada, "duracion": 1.0, "version": "0"}))

    poner("ejecutiva"); poner("ejecutivo"); poner("incluida")
    r = k.publicar(g)
    assert [v["clave"] for v in r["voces"]] == ["ejecutiva", "ejecutivo"] and r["voz_principal"] == "ejecutiva"
    poner("ejecutiva", "guion anterior"); poner("ejecutivo", aprobada=False)
    r = k.publicar(g)
    assert r["voces"] == [] and r["voz_principal"] is None and r["voces_pendientes"] == ["ejecutiva", "ejecutivo"]
