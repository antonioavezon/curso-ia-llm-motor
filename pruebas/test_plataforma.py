"""Fase 3: reglas del curso, cuentas, permisos y estadísticas. Usa una base temporal."""
import io
import time
import zipfile
import pytest
from fastapi.testclient import TestClient
from llmweb import app as w, base, correo, cuentas, curso

H = {"x-llm": "1"}
CLAVE = "Lince-Faro-Trigo-41"


CAPS = [f"m{i}c{j}" for i in range(1, 5) for j in range(1, 4)]


def _pregunta(cap, n, final):
    return {"id": f"{cap}-{'f' if final else 'q'}{n}", "capsula": cap, "escena": "e01", "enunciado": f"Pregunta {n} de {cap}", "modulo": cap[:2], "final": final,
            "alternativas": [{"id": x, "texto": f"Opción {x}", "correcta": x == "b", "retroalimentacion": ""} for x in "abc"], "explicacion": "Porque la opción b es la correcta.",
            "referencias": [{"documento": "aie", "pagina_impresa": "40"}]}


@pytest.fixture
def bd(tmp_path, monkeypatch):
    b = {q["id"]: q for c in CAPS for q in [_pregunta(c, n, False) for n in range(6)] + [_pregunta(c, n, True) for n in range(7)]}
    monkeypatch.setattr(curso, "banco", lambda: b)
    monkeypatch.setattr(curso, "_con_preguntas", lambda: set(CAPS))
    voces = {k: {"nombre": k.title(), "duracion": 1800.0, "capitulos": []} for k in ("ejecutiva", "ejecutivo")}
    mods = [{"id": f"m{i}", "numero": i, "titulo": f"Módulo {i}", "capsulas": [{"id": f"m{i}c{j}", "numero": f"{i}.{j}", "orden": 0, "titulo": f"Cápsula {i}.{j}", "objetivo": "x", "version": "1",
             "voz_principal": "ejecutiva", "voces": voces} for j in range(1, 4)]} for i in range(1, 5)]
    monkeypatch.setattr(curso, "programa", lambda: mods)
    monkeypatch.setattr(base, "RUTA", tmp_path / "t.sqlite3")
    monkeypatch.setattr(correo, "configurado", lambda: False)
    monkeypatch.setattr(correo, "enviar", lambda *a: False)
    base.iniciar()
    return tmp_path


def cliente():
    return TestClient(w.app, headers=H)


@pytest.fixture
def doc(bd):
    with base.conexion() as c:
        uid = c.execute("INSERT INTO usuarios(usuario,rol,creado) VALUES('docente','docente',0)").lastrowid
        t = cuentas.crear_enlace(c, uid, 99, False)
    k = cliente()
    assert k.post("/api/enlace/usar", json={"token": t, "clave": CLAVE, "correo": "d@empresa.cl"}).status_code == 200
    assert k.post("/api/sesion", json={"usuario": "docente", "clave": CLAVE}).json()["gestion"]
    return k


def crear(doc, usuario="ana", inicio="2020-01-01", termino="2099-01-01", activar=True):
    r = doc.post("/api/gestion/alumnos", json={"usuario": usuario, "correo": f"{usuario}@empresa.cl", "inicio": inicio, "termino": termino})
    assert r.status_code == 200, r.text
    d, k = r.json(), cliente()
    if activar:
        t = d["enlace"].rsplit("/", 1)[1]
        assert k.post("/api/enlace/usar", json={"token": t, "clave": CLAVE}).status_code == 200
        assert k.post("/api/sesion", json={"usuario": usuario, "clave": CLAVE}).status_code == 200
    return d["id"], k


def ver_video(k, cap):
    d = curso.capsulas()[cap]
    dur, voz, p = d["voces"][d["voz_principal"]]["duracion"], d["voz_principal"], 0
    while p < dur:
        n = min(dur, p + 40)
        assert k.post(f"/api/curso/{cap}/avance", json={"desde": p, "posicion": n, "evento": "fin" if n == dur else "posicion", "voz": voz}).status_code == 200
        p = n


def hacer(k, prueba, aciertos=99):
    t = k.post(f"/api/pruebas/{prueba}", json={}).json()
    with base.conexion() as c:
        rs = {r["orden"]: r for r in c.execute("SELECT * FROM respuestas WHERE intento_id=?", (t["id"],)).fetchall()}
    for q in t["preguntas"]:
        r = rs[q["orden"]]
        ok = next(a["id"] for a in curso.banco()[r["pregunta"]]["alternativas"] if a["correcta"])
        i = r["alternativas"].index(ok)
        k.put(f"/api/intentos/{t['id']}/{q['orden']}", json={"alternativa": i if q["orden"] <= aciertos else (i + 1) % 3})
    r = k.post(f"/api/intentos/{t['id']}/terminar", json={})
    assert r.status_code == 200, r.text
    return r.json(), {x["pregunta"] for x in rs.values()}


def test_orden_video_test_feedback(doc):
    _, k = crear(doc)
    assert k.post("/api/pruebas/m1c1", json={}).status_code == 403  # sin ver el video
    assert k.post("/api/curso/m1c2/avance", json={"desde": 0, "posicion": 5, "evento": "inicio", "voz": "ejecutiva"}).status_code == 403
    assert k.get("/medios/m1c2/ejecutiva/video.mp4").status_code == 403
    ver_video(k, "m1c1")
    c1 = k.get("/api/curso").json()["modulos"][0]["capsulas"]
    assert c1[0]["test_abierto"] and c1[0]["visto"] == 100 and not c1[1]["abierta"]
    r, _ = hacer(k, "m1c1", 1)
    assert r["porcentaje"] == 33 and all(q["fuentes"] and (q["explicacion"] or q["alternativas"][0]["retroalimentacion"]) for q in r["preguntas"])
    e = k.get("/api/curso").json()
    assert e["modulos"][0]["capsulas"][1]["abierta"] and e["actual"] == "m1c2" and e["exito"] == 33


def test_el_test_no_filtra_la_respuesta(doc):
    _, k = crear(doc)
    ver_video(k, "m1c1")
    t = k.post("/api/pruebas/m1c1", json={})
    assert not any(x in t.text for x in ("correcta", "retro", "explicacion", "fuentes"))
    assert k.post("/api/pruebas/m1c1", json={}).json() == t.json()  # recargar no cambia las preguntas
    assert k.post(f"/api/intentos/{t.json()['id']}/terminar", json={}).status_code == 409
    r, _ = hacer(k, "m1c1")
    assert k.put(f"/api/intentos/{r['id']}/1", json={"alternativa": 0}).status_code == 409  # ya enviado
    _, otro = crear(doc, "beto")
    assert otro.get(f"/api/intentos/{r['id']}").status_code == 404


def test_rotan_preguntas_y_orden(doc):
    _, k = crear(doc)
    ver_video(k, "m1c1")
    a, b = hacer(k, "m1c1")[1], hacer(k, "m1c1")[1]
    assert len(a) == len(b) == 3 and not a & b
    for _ in range(6):
        hacer(k, "m1c1")
    with base.conexion() as c:
        ordenes = {r["alternativas"] for r in c.execute("SELECT alternativas FROM respuestas").fetchall()}
    assert len(ordenes) >= 4


def test_curso_completo_y_mensaje_final(doc):
    uid, k = crear(doc)
    assert k.post("/api/pruebas/final", json={}).status_code == 403
    for i, cap in enumerate(curso.capsulas()):
        ver_video(k, cap)
        hacer(k, cap, 0 if cap.startswith("m3") else 3)
    r, q1 = hacer(k, "final", 30)
    assert r["total"] == 40 and r["porcentaje"] == 75
    assert [sum(curso.banco()[x]["modulo"] == m for x in q1) for m in ("m1", "m2", "m3", "m4")] == [10] * 4
    assert all(curso.banco()[x]["final"] for x in q1)
    _, q2 = hacer(k, "final", 0)
    assert len(q1 & q2) <= 4  # 21 por tema: solo falta una para no repetir ninguna
    assert len(q1 | q2) >= 76
    m = k.get("/api/resultados").json()
    assert m["aprobado"] and m["avance"] == 100 and m["final"]["mejor"] == 75 and m["final"]["ultimo"] == 0
    assert "Módulo 3" not in [x["titulo"] for x in m["fortalezas"]] and any(x["id"].startswith("m3") for x in m["repasar"])
    f = doc.get("/api/gestion/alumnos?resultado=aprobado").json()["filas"]
    assert f[0]["usuario"] == "ana" and f[0]["final"] == 75 and f[0]["capsula"] == "Test final"
    assert doc.get("/api/gestion/alumnos?resultado=reprobado").json()["filas"] == []
    d = doc.get(f"/api/gestion/alumnos/{uid}").json()
    assert len(d["historial"][0]["capsulas"]) == 12


def test_saltar_no_cuenta_como_visto(doc):
    _, k = crear(doc)
    dur = curso.capsulas()["m1c1"]["voces"]["ejecutiva"]["duracion"]
    k.post("/api/curso/m1c1/avance", json={"desde": 0, "posicion": dur, "evento": "posicion", "voz": "ejecutiva"})
    c = k.get("/api/curso").json()["modulos"][0]["capsulas"][0]
    assert c["visto"] == 0 and not c["video_terminado"]
    k.post("/api/curso/m1c1/avance", json={"desde": 5, "posicion": 10, "evento": "fin", "voz": "ejecutiva"})
    assert not k.get("/api/curso").json()["modulos"][0]["capsulas"][0]["video_terminado"]


def test_el_alumno_no_descubre_la_gestion(doc):
    _, k = crear(doc)
    for m, u in (("GET", "/api/gestion/alumnos"), ("GET", "/gestion.js"), ("GET", "/api/gestion/estadisticas.xlsx"), ("PATCH", "/api/gestion/alumnos/1")):
        assert k.request(m, u, json={} if m == "PATCH" else None).status_code == 404, u
    textos = k.get("/api/yo").text + k.get("/app.js").text + k.get("/").text + k.get("/api/curso").text
    assert "docente" not in textos.lower()


def test_fechas_y_estado_controlan_el_acceso(doc):
    for u, i, t, esperado in (("futuro", "2098-01-01", "2099-01-01", "por_comenzar"), ("pasado", "2020-01-01", "2020-02-01", "terminado")):
        _, k = crear(doc, u, i, t)
        assert k.get("/api/yo").json()["acceso"] == esperado and k.get("/api/curso").status_code == 403
        assert k.get("/medios/m1c1/ejecutiva/video.mp4").status_code == 403
    uid, k = crear(doc)
    assert k.get("/api/curso").status_code == 200
    doc.patch(f"/api/gestion/alumnos/{uid}", json={"activo": False})
    assert k.get("/api/curso").status_code == 401  # cierra su sesión de inmediato
    assert k.post("/api/sesion", json={"usuario": "ana", "clave": CLAVE}).status_code == 401
    assert [f["usuario"] for f in doc.get("/api/gestion/alumnos?estado=inactivo").json()["filas"]] == ["ana"]
    assert doc.post("/api/gestion/alumnos", json={"usuario": "ana", "correo": "x@empresa.cl", "inicio": "2025-01-01", "termino": "2025-02-01"}).status_code == 409


def test_reinscribir_conserva_historial(doc):
    uid, k = crear(doc)
    ver_video(k, "m1c1"); hacer(k, "m1c1")
    assert doc.post(f"/api/gestion/alumnos/{uid}/inscripciones", json={"inicio": "2020-01-01", "termino": "2099-01-01"}).status_code == 200
    assert k.get("/api/curso").json()["respondidos"] == 0
    h = doc.get(f"/api/gestion/alumnos/{uid}").json()["historial"]
    assert len(h) == 2 and h[1]["capsulas"][0]["mejor"] == 100


def test_enlaces_de_un_uso(doc):
    uid, _ = crear(doc, activar=False)
    viejo = doc.post(f"/api/gestion/alumnos/{uid}/enlace", json={}).json()["enlace"].rsplit("/", 1)[1]
    nuevo = doc.post(f"/api/gestion/alumnos/{uid}/enlace", json={}).json()["enlace"].rsplit("/", 1)[1]
    k = cliente()
    assert k.post("/api/enlace", json={"token": viejo}).status_code == 410
    assert k.post("/api/enlace/usar", json={"token": nuevo, "clave": "12345678"}).status_code == 422
    assert k.post("/api/enlace/usar", json={"token": nuevo, "clave": CLAVE}).status_code == 200
    assert k.post("/api/enlace/usar", json={"token": nuevo, "clave": CLAVE}).status_code == 410
    assert not doc.get("/api/gestion/alumnos").json()["filas"][0]["correo_verificado"]  # se entregó en mano


def test_correo_enviado_verifica_y_recupera(doc, monkeypatch):
    buzon = []
    monkeypatch.setattr(correo, "configurado", lambda: True)
    monkeypatch.setattr(correo, "enviar", lambda d, a, t: buzon.append((d, t)) or True)
    r = doc.post("/api/gestion/alumnos", json={"usuario": "eva", "correo": "Eva@Empresa.cl", "inicio": "2020-01-01", "termino": "2099-01-01"}).json()
    assert r["enviado"] and r["enlace"] is None and buzon[0][0] == "eva@empresa.cl"
    k = cliente()
    token = lambda t: t.split("/#/clave/")[1].split()[0]
    k.post("/api/enlace/usar", json={"token": token(buzon[0][1]), "clave": CLAVE})
    assert doc.get("/api/gestion/alumnos").json()["filas"][0]["correo_verificado"]
    a, b = k.post("/api/recuperar", json={"correo": "eva@empresa.cl"}).json(), k.post("/api/recuperar", json={"correo": "nadie@empresa.cl"}).json()
    time.sleep(0.1)
    assert a == b and len(buzon) == 2
    k.post("/api/sesion", json={"usuario": "eva@empresa.cl", "clave": CLAVE})
    k.post("/api/enlace/usar", json={"token": token(buzon[1][1]), "clave": "Otra-Clave-Segura-77"})
    assert k.get("/api/yo").status_code == 401  # cierra las sesiones anteriores
    assert k.post("/api/sesion", json={"usuario": "eva", "clave": CLAVE}).status_code == 401


def test_bloqueo_por_intentos(doc):
    crear(doc)
    k = cliente()
    for _ in range(8):
        assert k.post("/api/sesion", json={"usuario": "ana", "clave": "mala"}).status_code == 401
    assert k.post("/api/sesion", json={"usuario": "ana", "clave": CLAVE}).status_code == 429


@pytest.mark.parametrize("clave,ok", [("Password123!", False), ("aaaaaaaaaaaaaaaaaa", False), ("anaperez-2026X", False), ("corta1A!", False), ("soloMinusculas", False),
                                      (CLAVE, True), ("me gusta el cafe con canela", True), ("Xk9#mPq2vL", True)])
def test_reglas_de_clave(clave, ok):
    assert (not cuentas.problemas_clave(clave, "anaperez", "ana.perez@empresa.cl")) == ok
    assert not cuentas.problemas_clave(cuentas.sugerir_clave(), "anaperez", "a@b.cl")


def test_correos_invalidos(doc):
    for malo in ("sinarroba", "a@b", "a..b@empresa.cl", "a@-empresa.cl", "a b@empresa.cl"):
        assert doc.post("/api/gestion/alumnos", json={"usuario": "xxx", "correo": malo, "inicio": "2025-01-01", "termino": "2025-02-01"}).status_code == 422, malo


def test_tiempo_de_uso_lo_mide_el_servidor(doc, monkeypatch):
    _, k = crear(doc)
    t = [time.time()]
    monkeypatch.setattr(w, "ahora", lambda: int(t[0]))
    for salto in (0, 20, 20, 5000, 20):  # los 5000 s sin señales no cuentan
        t[0] += salto
        k.post("/api/latido", json={})
    with base.conexion() as c:
        assert c.execute("SELECT sum(segundos) FROM uso").fetchone()[0] == 60


def test_excel_respeta_filtros_y_neutraliza_formulas(doc):
    crear(doc); crear(doc, "beto")
    r = doc.get("/api/gestion/estadisticas.xlsx?buscar=bet")
    x = zipfile.ZipFile(io.BytesIO(r.content)).read("xl/sharedStrings.xml").decode()
    assert "beto" in x and "ana@" not in x
    from llmweb.gestion import COLUMNAS, excel
    z = zipfile.ZipFile(io.BytesIO(excel([{k: "=1+1" for k, _ in COLUMNAS}], "")))
    assert "<f>" not in z.read("xl/worksheets/sheet1.xml").decode()


def test_filtro_por_fechas(doc):
    crear(doc, "enero", "2025-01-01", "2025-01-31", False); crear(doc, "junio", "2025-06-01", "2025-06-30", False)
    n = lambda q: [f["usuario"] for f in doc.get("/api/gestion/alumnos?" + q).json()["filas"]]
    assert n("desde=2025-05-01") == ["junio"] and n("hasta=2025-02-01") == ["enero"] and n("desde=2025-01-15&hasta=2025-06-15") == ["enero", "junio"]
    assert n("buscar=%25") == []


def test_video_por_partes_y_cabeceras(doc, tmp_path, monkeypatch):
    monkeypatch.setattr(w, "RAIZ", tmp_path)
    (tmp_path / "producciones/m1c1/ejecutiva").mkdir(parents=True)
    (tmp_path / "producciones/m1c1/ejecutiva/video.mp4").write_bytes(b"0" * 500)
    _, k = crear(doc)
    r = k.get("/medios/m1c1/ejecutiva/video.mp4", headers={"range": "bytes=0-99"})
    assert r.status_code == 206 and len(r.content) == 100
    assert k.get("/medios/m1c1/ejecutiva/metadatos.json").status_code == 404 and k.get("/medios/m1c1/..%2f/video.mp4").status_code == 404
    assert cliente().get("/medios/m1c1/ejecutiva/video.mp4").status_code == 401
    assert "default-src 'self'" in k.get("/").headers["content-security-policy"]
    assert TestClient(w.app).post("/api/sesion", json={"usuario": "a", "clave": "b"}).status_code == 403


def test_vista_previa_no_registra(doc):
    e = doc.get("/api/curso").json()
    assert all(c["abierta"] for m in e["modulos"] for c in m["capsulas"])
    assert doc.post("/api/pruebas/m1c1", json={}).status_code == 403 and doc.post("/api/latido", json={}).status_code == 403


def test_minimo_visto_configurable(doc, monkeypatch):
    monkeypatch.setitem(base.AJUSTES, "visto_minimo", 80)
    _, k = crear(doc)
    d = curso.capsulas()["m1c1"]["voces"]["ejecutiva"]["duracion"]
    k.post("/api/curso/m1c1/avance", json={"desde": d - 10, "posicion": d, "evento": "fin", "voz": "ejecutiva"})
    assert k.post("/api/pruebas/m1c1", json={}).status_code == 403
    ver_video(k, "m1c1")
    assert k.post("/api/pruebas/m1c1", json={}).status_code == 200


def test_limite_de_intentos_finales(doc, monkeypatch):
    monkeypatch.setitem(base.AJUSTES, "intentos_final", 1)
    _, k = crear(doc)
    for cap in curso.capsulas():
        ver_video(k, cap); hacer(k, cap)
    assert k.get("/api/curso").json()["final"]["restantes"] == 1
    hacer(k, "final")
    assert k.post("/api/pruebas/final", json={}).status_code == 403


def test_acerca_de_es_publica_y_solo_describe(bd):
    r = cliente().get("/api/acerca")
    d = r.json()
    assert d["lema"] == "Desarrollado para tu mejora continua" and len(d["libros"]) == 2 and len(d["temas"]) == 4
    assert not any(x in r.text.lower() for x in ("avezon", "aval", "docente", " no "))


def test_capsula_sin_video_se_anuncia_y_no_se_abre(doc):
    curso.programa()[0]["capsulas"][1]["voces"] = {}
    _, k = crear(doc)
    ver_video(k, "m1c1"); hacer(k, "m1c1")
    e = k.get("/api/curso").json()
    c = e["modulos"][0]["capsulas"]
    assert not c[1]["lista"] and not c[1]["abierta"] and not c[2]["abierta"]
    assert k.post("/api/curso/m1c2/avance", json={"desde": 0, "posicion": 5, "evento": "inicio", "voz": "ejecutiva"}).status_code == 403
