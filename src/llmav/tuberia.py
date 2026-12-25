"""Orquestador: guion -> voz -> línea de tiempo -> láminas -> clips -> video.

Todo resultado intermedio se guarda por la huella de sus entradas. Reanudar tras un fallo y
regenerar solo lo que cambió son, por tanto, la misma operación: volver a ejecutar.
"""
from __future__ import annotations
import json, os, shutil, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import soundfile as sf
from . import audio, linea as lt, presentacion, render, verificar, video
from .modelo import Capsula, cargar
from .recursos import Muestreo, esperar_condiciones, exclusivo
from .texto import preparar
from .tts.motor import Motor, huella_voz, parametros_de_estilo
from .util import RAIZ, ErrorProduccion, config, escribir, huella
from .validacion import validar
from .voces import resolver

CACHE = RAIZ / "trabajo" / "cache"
SALIDA = RAIZ / "producciones"


def _puede_improvisar(motor: str) -> bool:
    return bool(config("motores")[motor].get("puede_improvisar"))


def _reintentar(ficha: dict) -> bool:
    return bool(ficha["avisos"]) or ficha.get("error_palabras", 0) > 0


def _penalizacion(ficha: dict) -> float:
    """0 si la toma es fiel y sin avisos."""
    return ficha.get("error_palabras", 0) + 0.05 * len(ficha["avisos"])


def generar_voces(prods: list[Produccion]) -> list[tuple[dict, dict]]:
    """Voz de una o varias cápsulas con el mismo motor, cargando el modelo una sola vez por ronda.

    Con motores que pueden improvisar, exige que cada segmento diga lo escrito.
    """
    dic, motor = config("pronunciacion"), prods[0].voz.motor
    avisar = prods[0].avisar
    segs = {(n, s.id): (p, e, s) for n, p in enumerate(prods) for e in p.c.escenas for s in e.segmentos}
    mejores: dict[tuple, tuple[Path, dict]] = {}

    def una(m, clave_seg, extra):
        p, e, s = segs[clave_seg]
        par, ins = parametros_de_estilo(motor, s.estilo or e.estilo, p.voz.parametros)
        dicho, _ = preparar(s.texto, motor, dic)
        semilla = p.voz.semilla + 1000 * (s.toma + extra)
        clave = huella("voz1", huella_voz(motor, p.voz.voz), dicho, par, ins, semilla, config("produccion")["audio"])
        ficha = CACHE / "voz" / f"{clave}.json"

        def crear(tmp):
            avisar(f"Voz {p.c.id} {s.id}" + (f", toma {extra + 1}" if extra else ""))
            bruto = tmp.with_name("bruto.wav")
            r = m.sintetizar(dicho, p.voz.voz, bruto, par, semilla, ins)
            r |= audio.limpiar_segmento(bruto, tmp)
            r["avisos"] = audio.validar_segmento(tmp, dicho)
            r["texto_sintetizado"] = dicho
            escribir(ficha, r)

        return p._cache("voz", s.id, clave, ".wav", crear), ficha

    exige, tomas = _puede_improvisar(motor), config("produccion")["voz"]
    # Primera toma para todos; después, varias tomas de una vez solo para los que fallaron.
    for ronda in range(1 + (tomas["rondas_correccion"] if exige else 0)):
        pendientes = [k for k in segs if k not in mejores or _reintentar(mejores[k][1])]
        if not pendientes:
            break
        n = tomas["tomas_por_ronda"]
        extras = [0] if ronda == 0 else [1 + (ronda - 1) * n + i for i in range(n)]
        with Motor(motor, avisar) as m:
            candidatas = [(k, *una(m, k, x)) for k in pendientes for x in extras]
        if exige:
            _transcribir(candidatas, segs, avisar)
        for k, ruta, ficha in candidatas:
            d = json.loads(ficha.read_text())
            if "oido" in d:  # se recalcula: el criterio puede mejorar sin volver a transcribir
                d["error_palabras"] = round(verificar.error_palabras(segs[k][2].texto, d["oido"]), 3)
            if k not in mejores or _penalizacion(d) < _penalizacion(mejores[k][1]):
                mejores[k] = (ruta, d)
    return [tuple({s: v[j] for (q, s), v in mejores.items() if q == n} for j in (0, 1)) for n in range(len(prods))]


def _transcribir(candidatas, segs, avisar, lote=120):
    faltan = [(k, r, f) for k, r, f in candidatas if "error_palabras" not in json.loads(f.read_text())]
    for i in range(0, len(faltan), lote):
        parte = faltan[i:i + lote]
        avisar(f"Escuchando {len(parte)} tomas para comprobar que dicen lo escrito")
        oido = verificar.transcribir([r for _, r, _ in parte])
        for k, r, f in parte:
            t = oido[str(r)]
            escribir(f, {**json.loads(f.read_text()), "oido": t, "error_palabras": round(verificar.error_palabras(segs[k][2].texto, t), 3)})


class Produccion:
    def __init__(self, guion: Path, avisar=print, voz: str | None = None):
        self.guion, self.c, self.avisar = Path(guion), cargar(guion), avisar
        self.clave_voz, self.voz = resolver(voz or self.c.voz)
        self.d = SALIDA / self.c.id / self.clave_voz  # un video por voz
        self.hechos: list[str] = []
        self.reusados: list[str] = []
        self.etapas: dict = {}

    def _cache(self, tipo: str, etiqueta: str, clave: str, ext: str, crear) -> Path:
        """Publica en la caché solo resultados completos."""
        ruta = CACHE / tipo / f"{clave}{ext}"
        if ruta.exists():
            self.reusados.append(f"{tipo}:{etiqueta}")
            return ruta
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ruta.parent, prefix=".tmp-") as t:
            tmp = Path(t) / f"r{ext}"
            crear(tmp)
            os.replace(tmp, ruta)
        self.hechos.append(f"{tipo}:{etiqueta}")
        return ruta

    def _voces(self) -> tuple[dict, dict]:
        return generar_voces([self])[0]

    def _laminas(self) -> dict[str, list[Path]]:
        def una(e):
            ancho = 3840 if e.zoom > 1 else 1920
            clave = huella("lam1", e.plantilla, e.contenido, presentacion.pie(e), [v for _, v in presentacion.estados(e)], ancho, config("identidad"),
                           Path(presentacion.__file__))

            def crear(tmp, e=e, ancho=ancho):
                self.avisar(f"Láminas {e.id}")
                pptx = tmp.with_suffix(".pptx")
                n = presentacion.generar_estados(e, pptx)
                if len(render.renderizar(pptx, tmp, ancho)) != n:
                    raise ErrorProduccion(f"{e.id}: el render no devolvió {n} láminas")

            return sorted(self._cache("laminas", e.id, clave, "", crear).glob("*.png"))

        with ThreadPoolExecutor(config("produccion")["recursos"]["render_simultaneos"]) as g:
            return dict(zip([e.id for e in self.c.escenas], g.map(una, self.c.escenas)))

    def _clips(self, linea, lam) -> list[Path]:
        tareas, previa, zprev = [], None, 1.0
        for e, t in zip(self.c.escenas, linea["escenas"]):
            tiempos = [round(x["tiempo"] - t["inicio"], 4) for x in t["eventos"]]
            pv = previa if t["transicion"] == "fundido" else None
            clave = huella("clip1", *lam[e.id], tiempos, t["fotogramas"], *([pv, zprev] if pv else []), e.zoom,
                           config("produccion")["video"], config("produccion")["escena"], Path(video.__file__))

            def crear(tmp, e=e, t=t, tiempos=tiempos, pv=pv, z=zprev):
                esperar_condiciones(self.avisar)
                self.avisar(f"Clip {e.id}")
                video.clip(lam[e.id], tiempos, t["fotogramas"], tmp, pv, z, e.zoom)

            tareas.append(("clip", e.id, clave, ".mp4", crear))
            previa, zprev = lam[e.id][-1], e.zoom
        with ThreadPoolExecutor(config("produccion")["recursos"]["clips_simultaneos"]) as g:
            return list(g.map(lambda x: self._cache(*x), tareas))

    def _etapa(self, nombre, f):
        with Muestreo() as m:
            r = f()
        self.etapas[nombre] = m.max
        return r

    def ejecutar(self) -> dict:
        with exclusivo(esperar=False):
            return self._ejecutar()

    def _ejecutar(self) -> dict:
        t0, c, d = time.monotonic(), self.c, self.d
        for e in c.escenas:
            presentacion.estados(e)  # valida antes de gastar GPU
        d.mkdir(parents=True, exist_ok=True)
        (d / "validacion.json").unlink(missing_ok=True)  # el video anterior deja de estar avalado
        voz, info = self._etapa("voz", self._voces)
        muestras = {k: sf.info(v).frames for k, v in voz.items()}
        linea = lt.construir(c, muestras)
        subs = lt.subtitulos(linea)
        escribir(d / "linea_de_tiempo.json", linea)
        escribir(d / "subtitulos.srt", lt.a_srt(subs))
        escribir(d / "subtitulos.vtt", lt.a_vtt(subs))

        def maestro():
            piezas = [(g["inicio_muestra"], voz[g["id"]]) for e in linea["escenas"] for g in e["segmentos"]]
            with tempfile.TemporaryDirectory(dir=d) as t:
                audio.montar(piezas, linea["muestras"], Path(t) / "m.wav")
                audio.masterizar(Path(t) / "m.wav", d / "audio_maestro.wav")
            for sub in ("segmentos", "diapositivas"):
                shutil.rmtree(d / sub, ignore_errors=True); (d / sub).mkdir()
            for k, r in voz.items():
                shutil.copy(r, d / "segmentos" / f"{k}.wav")

        self._etapa("audio_maestro", maestro)
        presentacion.generar(c, d / "presentacion.pptx")
        lam = self._etapa("laminas", self._laminas)
        for i, e in enumerate(c.escenas, 1):
            shutil.copy(lam[e.id][-1], d / "diapositivas" / f"{i:02d}_{e.id}.png")
        clips = self._etapa("clips", lambda: self._clips(linea, lam))
        self._etapa("montaje", lambda: video.montar(clips, d / "audio_maestro.wav", d / "subtitulos.srt", d / "video.mp4", c.titulo))
        video.miniatura(lam[c.escenas[0].id][-1], d / "miniatura.jpg")
        escribir(d / "guion.json", c.model_dump(mode="json"))
        self.avisar("Validando")
        val = self._etapa("validacion", lambda: validar(d, linea, info))
        escribir(d / "validacion.json", val)
        total = time.monotonic() - t0
        informe = {"segundos_totales": round(total, 1), "duracion_video": round(linea["duracion"], 2), "relacion": round(total / linea["duracion"], 2),
                   "etapas": self.etapas, "generados": self.hechos, "reutilizados": self.reusados, "voz": info}
        escribir(d / "informe_rendimiento.json", informe)
        escribir(d / "metadatos.json", self._metadatos(linea, val))
        from .catalogo import publicar
        publicar(self.guion)
        self.avisar(f"Terminado en {total:.0f} s: {len(self.hechos)} piezas nuevas, {len(self.reusados)} reutilizadas. "
                    f"Validación: {'aprobada' if val['aprobada'] else 'CON FALLOS'}")
        return informe | {"validacion": val}

    def _metadatos(self, linea, val) -> dict:
        """Contrato de entrega para la plataforma de la Fase 3."""
        c = self.c
        return {"esquema": "1.0", "capsula": c.id, "modulo": c.modulo, "version": c.version, "titulo": c.titulo, "idioma": c.idioma,
                "duracion": linea["duracion"], "huella_guion": huella(c.model_dump(mode="json")), "voz": {"clave": self.clave_voz, **self.voz.model_dump()},
                "validacion_aprobada": val["aprobada"],
                "archivos": {"video": "video.mp4", "vtt": "subtitulos.vtt", "srt": "subtitulos.srt", "miniatura": "miniatura.jpg", "presentacion": "presentacion.pptx"},
                "capitulos": [{"titulo": t["capitulo"], "inicio": t["inicio"]} for t in linea["escenas"] if t["capitulo"]],
                "escenas": [{"id": f"{c.id}/{t['id']}", "inicio": t["inicio"], "fin": t["fin"], "naturaleza": t["naturaleza"],
                             "referencias": [r.model_dump() for r in e.referencias],
                             "segmentos": [{"id": f"{c.id}/{t['id']}/{g['id']}", "inicio": g["inicio"], "fin": g["fin"],
                                            "referencias": [r.model_dump() for r in s.referencias]} for g, s in zip(t["segmentos"], e.segmentos)]}
                            for t, e in zip(linea["escenas"], c.escenas)]}


def main():
    """--voz admite una clave, o «ofrecidas» para producir todas las que podrá elegir el participante."""
    import argparse
    from .voces import seleccion
    a = argparse.ArgumentParser(prog="python -m llmav.tuberia")
    a.add_argument("guiones", nargs="+", type=Path)
    a.add_argument("--voz")
    o, fallos = a.parse_args(), 0
    for voz in seleccion()["ofrecidas"] if o.voz == "ofrecidas" else [o.voz]:
        try:
            if len(o.guiones) > 1:
                with exclusivo():
                    generar_voces([Produccion(g, lambda m: print(m, flush=True), voz) for g in o.guiones])
        except ErrorProduccion as e:
            print(f"Voz {voz}: {e}. Se intentará cápsula por cápsula.", flush=True)
        for g in o.guiones:
            try:
                r = Produccion(g, lambda m: print(m, flush=True), voz).ejecutar()
            except ErrorProduccion as e:
                print(f"RESULTADO {g.stem} {voz}: Error: {e}", flush=True)
                fallos += 1
                continue
            mal = [f"{k}: {v['medido']}" for k, v in r["validacion"]["pruebas"].items() if not v["aprobada"]]
            print(f"RESULTADO {g.stem} {voz}: {'; '.join(mal) or 'aprobada'} en {r['segundos_totales']} s", flush=True)
            fallos += bool(mal)
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
