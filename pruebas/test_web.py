import pytest
from fastapi.testclient import TestClient
from llmav.web import app as w

H = {"x-llm": "1"}


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "NOTAS", tmp_path / "n.json")
    return TestClient(w.app)


def test_lecturas(c):
    for u in ("estado", "motores", "muestras", "capsulas", "capsulas/m1c1", "documentos"):
        assert c.get("/api/" + u).status_code == 200, u
    assert "Producción" in c.get("/").text


def test_protecciones(c):
    assert c.post("/api/capsulas/m1c1/producir").status_code == 403
    assert c.get("/api/estado", headers={"host": "malo.example"}).status_code == 403
    assert c.get("/api/capsulas/..%2F..%2Fetc").status_code == 404
    assert c.get("/api/documentos/..%2FREADME.md").status_code == 404


def test_validaciones(c):
    assert c.post("/api/capsulas/m1c1/guardar", json={"guion": "a: [1"}, headers=H).status_code == 422
    assert c.post("/api/capsulas/m1c1/guardar", json={"guion": "id: x"}, headers=H).status_code == 422
    assert c.post("/api/muestras", json={"motor": "piper", "voz": "v", "texto": "x", "parametros": {"velocidad": 9}}, headers=H).status_code == 422
    assert c.post("/api/calificar", json={"id": "0" * 20, "valores": {"naturalidad": 3}}, headers=H).status_code == 404
    assert c.post("/api/calificar", json={"id": "0" * 20, "valores": {"naturalidad": 9}}, headers=H).status_code == 422


def test_calificacion_se_guarda(c):
    ms = c.get("/api/muestras").json()
    if not ms:
        pytest.skip("sin muestras")
    i = ms[0]["id"]
    assert c.post("/api/calificar", json={"id": i, "valores": {"naturalidad": 4}}, headers=H).status_code == 200
    assert next(m for m in c.get("/api/muestras").json() if m["id"] == i)["nota"]["naturalidad"] == 4
