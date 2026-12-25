import copy
import numpy as np
import pytest
import soundfile as sf
from llmav import audio, linea, presentacion, tuberia
from llmav.modelo import Capsula, cargar
from llmav.texto import normalizar, preparar
from llmav.util import RAIZ, ErrorProduccion, config

PILOTO = RAIZ / "pruebas" / "datos" / "piloto.yaml"


@pytest.fixture
def cap():
    return cargar(PILOTO)


@pytest.mark.parametrize("entrada,salida", [
    ("un 35 % más", "un treinta y cinco por ciento más"),
    ("USD 2,4 millones en", "dos coma cuatro millones de dólares en"),
    ("USD 1.250.000.", "un millón doscientos cincuenta mil dólares."),
    ("USD 21", "veintiún dólares"),
    ("el 14/04/2026.", "el catorce de abril de dos mil veintiséis."),
    ("99/99/2026", "99/99/2026"),
    ("subió 0,05 puntos", "subió cero coma cero cinco puntos"),
    ("ISO-9001 y v2.1", "ISO-9001 y v2.1"),
])
def test_normalizar(entrada, salida):
    assert normalizar(entrada) == salida


def test_diccionario_de_siglas():
    t = preparar("Un LLM con RAG y GPUs, no LLMOps", "chatterbox", config("pronunciacion"))[0]
    assert "ele ele eme con rag y ge pe us" in t and "LLMOps" in t


def test_codigo_que_no_cabe_se_rechaza(cap, tmp_path):
    e = cap.escenas[0].model_copy(deep=True)
    e.plantilla, e.contenido = "codigo", {"titulo": "x", "bloques": ["a" * 200]}
    for s in e.segmentos:
        s.muestra = []
    with pytest.raises(ErrorProduccion, match="no cabe"):
        presentacion.generar_estados(e, tmp_path / "x.pptx")


def test_linea_sin_deriva_en_cinco_minutos(cap):
    """Duraciones irregulares: el cierre de cada escena coincide siempre con un fotograma."""
    base = cap.escenas[3]
    d = cap.model_dump()
    d["escenas"] = []
    for i in range(40):
        e = copy.deepcopy(base.model_dump()); e["id"] = f"e{i}"
        for j, s in enumerate(e["segmentos"]):
            s["id"] = f"s{i}-{j}"
        d["escenas"].append(e)
    c = Capsula.model_validate(d)
    ids = [s.id for e in c.escenas for s in e.segmentos]
    l = linea.construir(c, {k: 100_003 + 977 * i for i, k in enumerate(ids)})
    assert l["muestras"] == l["fotogramas"] * 1600
    for a, b in zip(l["escenas"], l["escenas"][1:]):
        assert a["inicio_fotograma"] + a["fotogramas"] == b["inicio_fotograma"]
        assert a["segmentos"][-1]["fin"] <= a["fin"]


def test_subtitulos_conservan_todo_el_texto(cap):
    l = linea.construir(cap, {s.id: 48000 * 5 for e in cap.escenas for s in e.segmentos})
    subs = linea.subtitulos(l)
    assert " ".join(s["texto"] for s in subs).split() == " ".join(s.texto for e in cap.escenas for s in e.segmentos).split()
    assert all(len(x) <= 42 for s in subs for x in s["texto"].split("\n"))
    assert all(s["texto"].count("\n") <= 1 for s in subs)


def test_marca_de_tiempo_redondea_bien():
    assert linea._marca(59.9996, ",") == "00:01:00,000"


def test_texto_que_no_cabe_se_rechaza(cap, tmp_path):
    e = cap.escenas[0].model_copy(deep=True)
    e.contenido["titulo"] = "palabra " * 400
    with pytest.raises(ErrorProduccion, match="no cabe"):
        presentacion.generar_estados(e, tmp_path / "x.pptx")


def test_elemento_inexistente_se_rechaza(cap):
    e = cap.escenas[0].model_copy(deep=True)
    e.segmentos[0].muestra = ["nada"]
    with pytest.raises(ErrorProduccion, match="inexistentes"):
        presentacion.estados(e)


def test_pptx_editable(cap, tmp_path):
    from pptx import Presentation
    p = Presentation(presentacion.generar(cap, tmp_path / "p.pptx"))
    assert len(p.slides) == len(cap.escenas)
    assert any(s.has_chart for s in p.slides[2].shapes)
    assert "Andina" in p.slides[1].notes_slide.notes_text_frame.text
    for s in p.slides:
        for f in s.shapes:
            assert f.left >= 0 and f.top >= 0 and f.left + f.width <= p.slide_width + 9 and f.top + f.height <= p.slide_height


def test_guion_invalido(cap):
    d = cap.model_dump()
    d["escenas"][1]["id"] = d["escenas"][0]["id"]
    with pytest.raises(ValueError, match="repetidos"):
        Capsula.model_validate(d)


def _tono(ruta, amp=0.1, dur=2.0, sr=22050):
    t = np.arange(int(sr * dur)) / sr
    x = np.concatenate([np.zeros(sr // 2), amp * np.sin(2 * np.pi * 220 * t), np.zeros(sr // 2)])
    sf.write(ruta, x, sr)


def test_segmentos_igualan_sonoridad_y_bordes(tmp_path):
    for i, amp in enumerate((0.02, 0.4)):
        _tono(tmp_path / "a.wav", amp)
        r = audio.limpiar_segmento(tmp_path / "a.wav", tmp_path / f"s{i}.wav")
        x, sr = sf.read(tmp_path / f"s{i}.wav")
        assert sr == 48000 and abs(audio.sonoridad(x, sr) + 16) < 0.3 and 2.0 <= r["duracion"] < 2.3


def test_silencio_y_solape_se_rechazan(tmp_path):
    sf.write(tmp_path / "m.wav", np.zeros(48000), 48000)
    with pytest.raises(ErrorProduccion, match="sin voz"):
        audio.limpiar_segmento(tmp_path / "m.wav", tmp_path / "s.wav")
    with pytest.raises(ErrorProduccion, match="fuera de la línea"):
        audio.montar([(0, tmp_path / "m.wav"), (100, tmp_path / "m.wav")], 96000, tmp_path / "t.wav")


def test_detecta_locucion_cortada(tmp_path):
    sf.write(tmp_path / "c.wav", 0.1 * np.sin(np.arange(24000) / 10), 48000)
    assert audio.validar_segmento(tmp_path / "c.wav", "Un texto largo que jamás cabría en medio segundo de audio")


def test_cache_no_guarda_fallos(tmp_path, monkeypatch):
    monkeypatch.setattr(tuberia, "CACHE", tmp_path)
    p = tuberia.Produccion(PILOTO)

    def falla(t):
        t.write_text("a medias"); raise RuntimeError("corte")

    with pytest.raises(RuntimeError):
        p._cache("clip", "x", "k", ".mp4", falla)
    assert not any(f.is_file() for f in tmp_path.rglob("*"))
    r = p._cache("clip", "x", "k", ".mp4", lambda t: t.write_text("bien"))
    assert r.read_text() == "bien" and p._cache("clip", "x", "k", ".mp4", falla) == r


def test_metadatos_no_mezclan_naturaleza(cap):
    assert {e.naturaleza.value for e in cap.escenas} <= {"tecnico_fundamentado", "interpretacion_pedagogica", "caso_ficticio"}


def test_voz_infiel_se_repite_y_se_elige_la_mejor(cap, tmp_path, monkeypatch):
    """Motor simulado: la primera toma de un segmento agrega ruido y la segunda corrección lo resuelve."""
    monkeypatch.setattr(tuberia, "CACHE", tmp_path)
    textos, pedidas = {s.id: s.texto for e in cap.escenas for s in e.segmentos}, []

    class Falso:
        def __init__(self, *a): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def sintetizar(self, dicho, voz, salida, par, semilla, ins):
            pedidas.append(semilla)
            sf.write(salida, np.full(48000, semilla / 1e6), 48000)
            return {}

    def limpiar(origen, destino):
        destino.write_bytes(origen.read_bytes())
        return {"duracion": 1.0}

    def oir(rutas):
        r = {}
        for p in rutas:
            f = __import__("json").loads(p.with_suffix(".json").read_text())
            sid = next(k for k, t in textos.items() if tuberia.preparar(t, "chatterbox", config("pronunciacion"))[0] == f["texto_sintetizado"])
            toma = round(sf.read(p)[0][0] * 1e6 - 7) // 1000
            r[str(p)] = textos[sid] + (" ah ah ah ah" if sid == "si-2" and toma != 2 else "")
        return r

    monkeypatch.setattr(tuberia, "Motor", Falso)
    monkeypatch.setattr(tuberia.audio, "limpiar_segmento", limpiar)
    monkeypatch.setattr(tuberia.audio, "validar_segmento", lambda *a: [])
    monkeypatch.setattr(tuberia.verificar, "transcribir", oir)
    _, info = tuberia.Produccion(PILOTO, lambda m: None)._voces()
    assert set(info) == set(textos) and all(x["error_palabras"] == 0 for x in info.values())
    assert len(pedidas) == len(textos) + 3  # solo el segmento defectuoso tuvo más tomas


def test_maestro_compensa_el_limitador(tmp_path, monkeypatch):
    """Si el limitador resta 1 dB, se aplica una segunda pasada con más ganancia; nunca más de una."""
    ganancias = []
    monkeypatch.setattr(audio, "medir", lambda r: {"lufs": -20.0, "pico_dbtp": -3})
    monkeypatch.setattr(audio, "_limitar", lambda o, d, g: ganancias.append(g) or {"lufs": -20 + g - 1, "pico_dbtp": -2})
    assert audio.masterizar(tmp_path / "o", tmp_path / "d")["lufs"] == -16
    assert ganancias == [4, 5]


def test_homofonos_no_ocultan_errores_reales():
    from llmav.verificar import error_palabras
    assert error_palabras("John Kotter y ADKAR en veintiún días", "John Cotter y Adcar en 21 días") == 0
    assert error_palabras("rara vez fracasa", "de la vez fracasa") > 0


def test_agregados_son_error():
    from llmav.verificar import error_palabras
    assert error_palabras("Quién decide.", "Quién decide. ¡Ah!") > 0


def test_la_preposicion_a_no_cuenta():
    from llmav.verificar import error_palabras
    assert error_palabras("uno que entrenó alguien más", "uno que entrenó a alguien más") == 0
    assert error_palabras("ya existen las letras", "ya existen las lepras") > 0


@pytest.mark.parametrize("pedido,oido,ok", [
    ("doscientos tokens implica doscientas vueltas", "200 tokens implica 200 vueltas", True),
    ("Con ocho mil tokens superamos los cuatro gigabytes", "Con 8.000 tokens superamos los 4 GB", True),
    ("diez mil casos con BM25 y GPT-4", "10,000 casos con BM-25 y GPT 4", True),
    ("El fine-tuning cuesta cero coma cinco", "El finetuning cuesta 0.5", True),
    ("obtiene cero coma ciento veinticinco", "obtiene 0,125", True),
    ("obtiene cero coma ciento dieciocho", "obtiene 0.118", True),
    ("son quinientas respuestas y mil llamadas, once mil en total", "son 500 respuestas y 1,000 llamadas, 11,000 en total", True),
    ("¿Cómo le fue a Lumbre? Los cambios de a uno", "¿Cómo le fue alumbre? Los cambios de A1", True),
    ("simple es botar lo más antiguo", "simple es votar lo más antiguo", True),
    ("ya existen las letras", "ya existen las lepras", False),
    ("un modelo pequeño", "un modelo pequeno y", False),
    ("El umbral es de treinta casos", "El umbral es de 40 casos", False),
    ("Predice el siguiente token", "Redice el siguiente token", False),
])
def test_equivalencias_de_transcripcion(pedido, oido, ok):
    from llmav.verificar import error_palabras
    assert (error_palabras(pedido, oido) == 0) == ok


def test_respiros_acercan_a_la_meta_sin_tocar_la_voz(cap, monkeypatch):
    m = {s.id: 48000 * 5 + 7 * i for i, s in enumerate(s for e in cap.escenas for s in e.segmentos)}
    monkeypatch.setitem(config("produccion"), "duracion", {})
    base = linea.construir(cap, m)
    meta = base["duracion"] * 1.05
    monkeypatch.setitem(config("produccion"), "duracion", {"objetivo_s": meta})
    largo = linea.construir(cap, m)
    assert abs(largo["duracion"] - meta) < 0.6
    assert [g["muestras"] for e in largo["escenas"] for g in e["segmentos"]] == list(m.values())
    monkeypatch.setitem(config("produccion"), "duracion", {"objetivo_s": base["duracion"] * 3})
    assert linea.construir(cap, m)["duracion"] == base["duracion"]
