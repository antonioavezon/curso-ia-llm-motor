"""Usa Piper, LibreOffice y FFmpeg de verdad. Trabaja en carpetas temporales.

Una sola producción compartida; cada prueba comprueba un comportamiento sobre ella.
"""
import json
import shutil
import pytest
import yaml
from llmav import tuberia
from llmav.util import RAIZ, ErrorProduccion, ffprobe, huella_archivo
from llmav.validacion import validar

G = yaml.safe_load((RAIZ / "pruebas" / "datos" / "piloto.yaml").read_text())


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    d = tmp_path_factory.mktemp("prod")
    mp = pytest.MonkeyPatch()
    mp.setattr(tuberia, "CACHE", d / "cache")
    mp.setattr(tuberia, "SALIDA", d / "sal")
    mp.setitem(tuberia.config("produccion"), "duracion", {"minimo_s": 5, "maximo_s": 200})
    g = {**G, "id": "prueba", "voz": {"motor": "piper", "voz": "es_ES-davefx-medium"}, "escenas": [G["escenas"][i] for i in (0, 1, 5)]}
    ruta = d / "g.yaml"
    ruta.write_text(yaml.safe_dump(g, allow_unicode=True))
    r = tuberia.Produccion(ruta, lambda m: None).ejecutar()
    yield d, g, ruta, r
    mp.undo()


def _repetir(ruta, g):
    ruta.write_text(yaml.safe_dump(g, allow_unicode=True))
    return tuberia.Produccion(ruta, lambda m: None).ejecutar()


def test_entregables_validos(base):
    d, _, _, r = base
    assert r["validacion"]["aprobada"], r["validacion"]
    s = d / "sal" / "prueba" / "propia"
    for f in ("guion.json", "presentacion.pptx", "audio_maestro.wav", "linea_de_tiempo.json", "subtitulos.srt", "subtitulos.vtt",
              "video.mp4", "miniatura.jpg", "metadatos.json", "informe_rendimiento.json"):
        assert (s / f).stat().st_size > 100, f
    assert len(list((s / "diapositivas").glob("*.png"))) == 3
    m = ffprobe(s / "audio_maestro.wav")["streams"][0]
    assert m["codec_name"] == "pcm_s24le" and m["sample_rate"] == "48000"


def test_repetir_no_genera_nada_y_es_identico(base):
    d, g, ruta, _ = base
    v = d / "sal" / "prueba" / "propia" / "video.mp4"
    antes = huella_archivo(v)
    assert _repetir(ruta, g)["generados"] == []
    assert huella_archivo(v) == antes


def test_cambiar_un_texto_regenera_solo_lo_afectado(base):
    _, g, ruta, _ = base
    n = json.loads(json.dumps(g))
    n["escenas"][1]["segmentos"][1]["texto"] = "El costo aumentó mucho más de lo previsto."
    r = _repetir(ruta, n)
    assert sorted(r["generados"]) == ["clip:situacion", "voz:si-2"] and r["validacion"]["aprobada"]


def test_cambiar_una_lamina_no_toca_la_voz(base):
    _, g, ruta, _ = base
    n = json.loads(json.dumps(g))
    n["escenas"][1]["contenido"]["titulo"] = "Lo que nadie informó"
    r = _repetir(ruta, n)
    # El clip siguiente se rehace porque su fundido parte de la lámina cambiada.
    assert sorted(r["generados"]) == ["clip:cierre", "clip:situacion", "laminas:situacion"]


def test_reanuda_tras_un_corte(base, monkeypatch):
    _, g, ruta, _ = base
    n = json.loads(json.dumps(g))
    n["escenas"][2]["contenido"]["titulo"] = "Para llevar"
    original = tuberia.video.clip
    monkeypatch.setattr(tuberia.video, "clip", lambda *a, **k: (_ for _ in ()).throw(ErrorProduccion("corte simulado")))
    with pytest.raises(ErrorProduccion, match="corte"):
        _repetir(ruta, n)
    monkeypatch.setattr(tuberia.video, "clip", original)
    r = _repetir(ruta, n)
    assert r["generados"] == ["clip:cierre"] and r["validacion"]["aprobada"]


def test_validador_detecta_defectos(base, tmp_path):
    d, g, ruta, _ = base
    _repetir(ruta, g)
    s = tmp_path / "x"
    shutil.copytree(d / "sal" / "prueba" / "propia", s)
    linea = json.loads((s / "linea_de_tiempo.json").read_text())
    t = (s / "subtitulos.srt").read_text().split("\n\n")
    (s / "subtitulos.srt").write_text("\n\n".join(t[1:]))
    linea["escenas"][1]["segmentos"][1]["inicio_muestra"] += 24000
    linea["fotogramas"] += 5
    p = validar(s, linea)["pruebas"]
    assert not p["subtitulos_completos"]["aprobada"] and not p["inicio_de_segmentos"]["aprobada"] and not p["fotogramas_exactos"]["aprobada"]


def test_no_quedan_procesos_de_voz(base):
    import psutil
    assert not [p for p in psutil.Process().children(recursive=True) if "trabajador_" in " ".join(p.cmdline())]


def test_colores_fieles_a_la_lamina(base):
    """La conversión de color debe respetar la identidad gráfica (tolerancia: 3 de 255)."""
    import io, subprocess
    from PIL import Image
    d, g, ruta, _ = base
    _repetir(ruta, g)
    s = d / "sal" / "prueba" / "propia"
    fin = json.loads((s / "linea_de_tiempo.json").read_text())["escenas"][1]["fin"]
    png = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(fin - 0.3), "-i", s / "video.mp4", "-frames:v", "1", "-vf",
                          "scale=in_color_matrix=bt709:in_range=tv,format=rgb24", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True, check=True).stdout
    a = Image.open(io.BytesIO(png)).getpixel((1500, 1000))
    b = Image.open(s / "diapositivas" / "02_situacion.png").convert("RGB").getpixel((1500, 1000))
    assert max(abs(x - y) for x, y in zip(a, b)) <= 3, (a, b)
