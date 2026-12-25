"""Dashboard técnico local del productor. Solo escucha en 127.0.0.1."""
from __future__ import annotations
import json, threading, time
from collections import deque
from pathlib import Path
from typing import Any
import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ValidationError
from .. import laboratorio as lab
from ..modelo import Capsula
from ..recursos import estado, exclusivo
from ..tts.motor import Motor, catalogo
from ..tuberia import SALIDA, Produccion
from ..util import RAIZ, ErrorProduccion, config, escribir
from .. import catalogo as cat, voces

GUIONES, NOTAS = RAIZ / "guiones", RAIZ / "laboratorio" / "calificaciones.json"
CRITERIOS = ["naturalidad", "pronunciacion", "prosodia"]
app = FastAPI(title="Curso de IA · Producción audiovisual")
_cerrojo = threading.Lock()
TRABAJO: dict = {"estado": "libre", "nombre": "", "registro": deque(maxlen=300), "error": None, "inicio": None, "fin": None, "resultado": None}


@app.middleware("http")
async def solo_local(req: Request, sig):
    """Evita que otra página web abierta en el navegador dé órdenes al dashboard."""
    if (req.headers.get("host") or "").split(":")[0] not in ("127.0.0.1", "localhost", "testserver"):
        return JSONResponse({"detail": "Host no permitido"}, 403)
    if req.method == "POST" and req.headers.get("x-llm") != "1":
        return JSONResponse({"detail": "Falta la cabecera de la aplicación"}, 403)
    r = await sig(req)
    r.headers["Cache-Control"] = "no-cache"
    return r


@app.exception_handler(ErrorProduccion)
async def _error(_, e):
    return JSONResponse({"detail": str(e)}, 422)


def lanzar(nombre: str, f) -> dict:
    with _cerrojo:
        if TRABAJO["estado"] == "en curso":
            raise HTTPException(409, "Ya hay un trabajo en curso")
        TRABAJO.update(estado="en curso", nombre=nombre, error=None, inicio=time.time(), fin=None, resultado=None)
        TRABAJO["registro"].clear()

    def anotar(m):
        TRABAJO["registro"].append(f"{time.strftime('%H:%M:%S')}  {m}")

    def correr():
        try:
            TRABAJO["resultado"] = f(anotar)
            TRABAJO["estado"] = "terminado"
        except Exception as e:
            TRABAJO.update(estado="error", error=str(e))
            anotar(f"ERROR: {e}")
        finally:
            TRABAJO["fin"] = time.time()

    threading.Thread(target=correr, daemon=True).start()
    return {"ok": True}


@app.get("/api/estado")
def ver_estado():
    return {"recursos": estado(), "trabajo": {**TRABAJO, "registro": list(TRABAJO["registro"])}}


@app.get("/api/motores")
def motores():
    return {"motores": catalogo(), "guiones": lab.guiones(), "criterios": CRITERIOS}


def _notas() -> dict:
    return json.loads(NOTAS.read_text()) if NOTAS.exists() else {}


@app.get("/api/muestras")
def muestras():
    n = _notas()
    r = [json.loads(p.read_text()) for p in lab.MUESTRAS.glob("*.json")]
    return sorted(({**d, "nota": n.get(d["id"])} for d in r), key=lambda d: (d["guion"], d["motor"], d["voz"], d["fecha"]))


class Peticion(BaseModel):
    motor: str
    voz: str
    texto: str = Field(min_length=1, max_length=600)
    parametros: dict[str, float] = {}
    semilla: int = Field(7, ge=0, le=2**31)


@app.post("/api/muestras")
def nueva_muestra(p: Peticion):
    lim = (catalogo().get(p.motor) or {}).get("parametros") or {}
    for k, v in p.parametros.items():
        if k not in lim or not lim[k][0] <= v <= lim[k][1]:
            raise HTTPException(422, f"Parámetro fuera de rango: {k}")
    guion = next((g for g, t in lab.guiones().items() if t == p.texto), "libre")

    def f(avisar):
        with exclusivo(esperar=False), Motor(p.motor, avisar) as m:
            d = lab.muestra(m, p.texto, p.voz, p.parametros, p.semilla, guion)
        avisar(f"Muestra lista: {d['segundos']} s para {d['duracion']} s de audio")
        return {"muestra": d["id"]}

    return lanzar(f"Muestra {p.motor} / {p.voz}", f)


class Nota(BaseModel):
    id: str = Field(pattern=r"^[0-9a-f]{20}$")
    valores: dict[str, int]
    comentario: str = Field("", max_length=500)


@app.post("/api/calificar")
def calificar(n: Nota):
    if set(n.valores) - set(CRITERIOS) or not all(1 <= v <= 5 for v in n.valores.values()):
        raise HTTPException(422, "Las notas van de 1 a 5")
    if not (lab.MUESTRAS / f"{n.id}.json").exists():
        raise HTTPException(404, "La muestra no existe")
    with _cerrojo:
        t = _notas()
        t[n.id] = {**n.valores, "comentario": n.comentario, "fecha": time.strftime("%Y-%m-%dT%H:%M:%S")}
        escribir(NOTAS, t)
    return {"ok": True}


@app.get("/api/configuracion")
def configuracion():
    demo = {}
    for m in muestras():
        if m["guion"] == "storytelling" and not m["parametros"]:
            demo[m["motor"], m["voz"]] = m["id"]
    return {"seleccionada": voces.seleccionada(), "ofrecidas": voces.seleccion()["ofrecidas"], "fuentes": config("fuentes")["fuentes"], "mapa": {},
            "voces": {k: {**v, "muestra": demo.get((v["voz"]["motor"], v["voz"]["voz"]))} for k, v in voces.opciones().items()}}


class Eleccion(BaseModel):
    voz: str
    ofrecidas: list[str] | None = None


@app.post("/api/configuracion/voz")
def elegir_voz(e: Eleccion):
    voces.seleccionar(e.voz, e.ofrecidas)
    cat.publicar_todo()
    return {"seleccionada": voces.seleccionada(), "ofrecidas": voces.seleccion()["ofrecidas"]}


def _guion(cid: str) -> Path:
    r = {p.stem: p for p in GUIONES.glob("*.yaml")}.get(cid)
    if not r:
        raise HTTPException(404, "El guion no existe")
    return r


@app.get("/api/capsulas")
def capsulas():
    return [p.stem for p in sorted(GUIONES.glob("*.yaml"))]


@app.get("/api/capsulas/{cid}")
def capsula(cid: str, voz: str | None = None):
    est = cat.estado_voces(_guion(cid))
    clave = voz or voces.seleccionada()
    if voz and voz not in voces.opciones() and voz not in est:
        raise HTTPException(404, "La voz no existe")
    r: dict[str, Any] = {"guion": _guion(cid).read_text("utf-8"), "archivos": [], "voz": clave,
                         "voces": {k: {"nombre": v["nombre"], **est.get(k, {})} for k, v in voces.opciones().items()}}
    d = SALIDA / cid / clave
    for k in ("linea_de_tiempo", "validacion", "informe_rendimiento"):
        f = d / f"{k}.json"
        r[k] = json.loads(f.read_text()) if f.exists() else None
    if d.exists():
        r["archivos"] = [{"ruta": str(f.relative_to(d)), "kb": round(f.stat().st_size / 1024), "version": int(f.stat().st_mtime)}
                         for f in sorted(d.rglob("*")) if f.is_file()]
    return r


class Texto(BaseModel):
    guion: str = Field(max_length=200_000)


@app.post("/api/capsulas/{cid}/guardar")
def guardar(cid: str, t: Texto):
    ruta = _guion(cid)
    try:
        c = Capsula.model_validate(yaml.safe_load(t.guion))
    except yaml.YAMLError as e:
        raise HTTPException(422, f"YAML inválido: {e}")
    except ValidationError as e:
        raise HTTPException(422, "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:5]))
    if c.id != cid:
        raise HTTPException(422, "El id del guion debe coincidir con el nombre del archivo")
    escribir(ruta, t.guion)
    return {"ok": True}


class Orden(BaseModel):
    voz: str | None = None


@app.post("/api/capsulas/{cid}/producir")
def producir(cid: str, p: Orden | None = None):
    ruta, voz = _guion(cid), p.voz if p else None
    if voz:
        voces.resolver(voz)

    def f(avisar):
        r = Produccion(ruta, avisar, voz).ejecutar()
        return {"segundos": r["segundos_totales"], "generados": r["generados"], "reutilizados": len(r["reutilizados"])}

    return lanzar(f"Producción {cid}" + (f" / {voz}" if voz else ""), f)


@app.get("/api/documentos/{nombre}")
def documento(nombre: str):
    r = {p.name: p for p in (RAIZ / "docs").glob("FASE_0*.md")}.get(nombre)
    if not r:
        raise HTTPException(404, "El documento no existe")
    return FileResponse(r, media_type="text/plain; charset=utf-8")


@app.get("/api/documentos")
def documentos():
    return sorted(p.name for p in (RAIZ / "docs").glob("FASE_0*.md"))


for _d in (lab.MUESTRAS, SALIDA):
    _d.mkdir(parents=True, exist_ok=True)
app.mount("/muestras", StaticFiles(directory=lab.MUESTRAS))
app.mount("/producciones", StaticFiles(directory=SALIDA))
app.mount("/", StaticFiles(directory=Path(__file__).parent / "estatico", html=True))


def main():
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8793, log_level="warning")


if __name__ == "__main__":
    main()
