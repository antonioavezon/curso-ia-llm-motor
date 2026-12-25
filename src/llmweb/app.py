"""Plataforma del curso para la red local."""
from __future__ import annotations
import datetime as dt, re, sys
from pathlib import Path
from typing import Annotated, Literal
from fastapi import Cookie, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from llmav.util import RAIZ, config
from . import base, correo, cuentas, curso, gestion
from .base import AJUSTES, ahora, auditar, hoy

app = FastAPI(title="Curso", docs_url=None, redoc_url=None, openapi_url=None)
ESTATICO = Path(__file__).parent / "estatico"
COOKIE = "sesion_llm"
CSP = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"


@app.middleware("http")
async def proteger(req: Request, sig):
    if req.method not in ("GET", "HEAD") and req.headers.get("x-llm") != "1":
        return JSONResponse({"detail": "Petición no permitida"}, 403)
    r = await sig(req)
    r.headers.update({"Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow"})
    r.headers.setdefault("Cache-Control", "no-store" if req.url.path.startswith("/api") else "no-cache")
    return r


@app.exception_handler(curso.Rechazo)
async def _rechazo(_, e):
    return JSONResponse({"detail": str(e)}, e.codigo)


def bd():
    with base.conexion() as c:
        yield c


BD = Annotated[object, Depends(bd, scope="function")]


def persona(c: BD, sesion: Annotated[str | None, Cookie(alias="sesion_llm")] = None):
    u = cuentas.leer_sesion(c, sesion)
    if not u:
        raise HTTPException(401, "Inicie sesión")
    return u


Persona = Annotated[object, Depends(persona)]


def inscripcion(c: BD, u: Persona) -> int | None:
    """Id de la inscripción vigente. None: vista previa de quien administra."""
    if u["rol"] == "docente":
        return None
    i = cuentas.inscripcion(c, u["id"])
    if cuentas.acceso(i) != "vigente":
        raise HTTPException(403, "Su curso no está disponible en esta fecha")
    return i["id"]


Insc = Annotated[int | None, Depends(inscripcion)]


def alumno(i: Insc) -> int:
    if i is None:
        raise HTTPException(403, "La vista previa no registra avance ni respuestas")
    return i


Alumno = Annotated[int, Depends(alumno)]


def administra(u: Persona):
    if u["rol"] != "docente":
        raise HTTPException(404, "No encontrado")  # no revela que existe otro tipo de cuenta
    return u


Admin = Annotated[object, Depends(administra)]


# --- Acceso ---

class Entrada(BaseModel):
    usuario: str = Field(max_length=254)
    clave: str = Field(max_length=256)


def _yo(c, u) -> dict:
    d = {"usuario": u["usuario"], "voz": u["voz"]}
    if u["rol"] == "docente":
        return {**d, "gestion": True, "acceso": "vigente"}
    i = cuentas.inscripcion(c, u["id"])
    return {**d, "acceso": cuentas.acceso(i), "inicio": i["inicio"] if i else None, "termino": i["termino"] if i else None}


@app.post("/api/sesion")
def entrar(e: Entrada, req: Request, resp: Response):
    ident = e.usuario.strip().lower()
    claves = [f"u:{ident}", f"ip:{req.client.host if req.client else ''}"]
    with base.conexion() as c:
        if cuentas.bloqueado(c, claves):
            raise HTTPException(429, "Demasiados intentos. Espere 15 minutos o recupere su contraseña.")
        u = c.execute("SELECT * FROM usuarios WHERE usuario=? OR correo=?", (ident, ident)).fetchone()
        guardada = u["clave"] if u else None
    ok = cuentas.comprobar(e.clave, guardada)  # fuera de la transacción: es lento a propósito
    with base.conexion() as c:
        if not ok or not u["activo"]:
            c.executemany("INSERT INTO fallos VALUES(?,?)", [(k, ahora()) for k in claves])
        else:
            c.execute("DELETE FROM fallos WHERE clave=?", (claves[0],))
            t = cuentas.crear_sesion(c, u["id"])
            resp.set_cookie(COOKIE, t, max_age=AJUSTES["horas_sesion"] * 3600, httponly=True, samesite="strict", secure=req.url.scheme == "https")
            return _yo(c, u)
    raise HTTPException(401, "El usuario o la contraseña no son correctos")


@app.delete("/api/sesion")
def salir(c: BD, resp: Response, sesion: Annotated[str | None, Cookie(alias="sesion_llm")] = None):
    if sesion:
        c.execute("DELETE FROM sesiones WHERE hash=?", (cuentas.huella(sesion),))
    resp.delete_cookie(COOKIE)
    return {"ok": True}


@app.get("/api/yo")
def yo(c: BD, u: Persona):
    return _yo(c, u)


class Recuperar(BaseModel):
    correo: str = Field(max_length=254)


@app.post("/api/recuperar")
def recuperar(r: Recuperar, req: Request):
    """La respuesta es siempre la misma, exista o no la cuenta."""
    dest, k = r.correo.strip().lower(), f"ip:r:{req.client.host if req.client else ''}"
    envio = None
    with base.conexion() as c:
        if cuentas.bloqueado(c, [k], maximo=2, ventana=3600):
            raise HTTPException(429, "Demasiadas solicitudes. Inténtelo más tarde.")
        c.execute("INSERT INTO fallos VALUES(?,?)", (k, ahora()))
        u = c.execute("SELECT * FROM usuarios WHERE correo=? AND activo=1", (dest,)).fetchone()
        if u and correo.configurado():
            envio = cuentas.crear_enlace(c, u["id"], AJUSTES["minutos_enlace_recuperacion"] * 60, True)
        elif u:
            c.execute("INSERT OR REPLACE INTO solicitudes VALUES(?,?)", (u["id"], ahora()))
    if envio:
        import threading
        threading.Thread(target=correo.enviar, args=(u["correo"], "Recuperar su contraseña", _texto_correo(u["usuario"], envio, True)), daemon=True).start()
    return {"mensaje": "Si el correo está registrado, recibirá un enlace para crear una nueva contraseña." if correo.configurado()
            else "Si el correo está registrado, la administración del curso le hará llegar un enlace para crear una nueva contraseña."}


def _enlace(token: str) -> str:
    return f"{base.url_base()}/#/clave/{token}"


def _texto_correo(usuario: str, token: str, recupera: bool) -> str:
    vence = f"{AJUSTES['minutos_enlace_recuperacion']} minutos" if recupera else f"{AJUSTES['dias_enlace_activacion']} días"
    motivo = "Recibimos una solicitud para cambiar su contraseña." if recupera else "Usted fue inscrito en el curso de dirección de proyectos."
    return (f"Hola, {usuario}:\n\n{motivo}\n\nAbra este enlace para elegir su contraseña:\n{_enlace(token)}\n\n"
            f"El enlace vence en {vence} y sirve una sola vez. Si no esperaba este mensaje, puede ignorarlo.\n")


class Token(BaseModel):
    token: str = Field(max_length=100)


class NuevaClave(Token):
    clave: str = Field(max_length=256)
    correo: str = Field("", max_length=254)


@app.post("/api/enlace")
def ver_enlace(t: Token, c: BD):
    e = cuentas.leer_enlace(c, t.token)
    if not e:
        raise HTTPException(410, "El enlace venció o ya fue usado. Solicite uno nuevo.")
    return {"usuario": e["usuario"], "pide_correo": not e["correo"], "nueva": e["clave"] is None, "sugerida": cuentas.sugerir_clave()}


@app.post("/api/enlace/usar")
def usar_enlace(n: NuevaClave, c: BD):
    e = cuentas.leer_enlace(c, n.token)
    if not e:
        raise HTTPException(410, "El enlace venció o ya fue usado. Solicite uno nuevo.")
    dest = e["correo"] or _correo_valido(c, n.correo)
    if p := cuentas.problemas_clave(n.clave, e["usuario"], dest):
        raise HTTPException(422, " ".join(p))
    # Solo queda verificado si el enlace llegó por correo; entregarlo en mano no prueba que la dirección funcione.
    c.execute("UPDATE usuarios SET clave=?,correo=?,correo_verificado=max(correo_verificado,?) WHERE id=?", (cuentas.cifrar(n.clave), dest, e["por_correo"], e["usuario_id"]))
    c.execute("UPDATE enlaces SET usado=? WHERE hash=?", (ahora(), e["hash"]))
    c.execute("DELETE FROM sesiones WHERE usuario_id=?", (e["usuario_id"],))
    c.execute("DELETE FROM solicitudes WHERE usuario_id=?", (e["usuario_id"],))
    c.execute("DELETE FROM fallos WHERE clave IN(?,?)", (f"u:{e['usuario'].lower()}", f"u:{dest.lower()}"))
    auditar(c, e["usuario"], "cambia_clave")
    return {"usuario": e["usuario"]}


def _correo_valido(c, valor: str, salvo: int = 0) -> str:
    v = valor.strip().lower()
    if not cuentas.CORREO.match(v) or ".." in v:
        raise HTTPException(422, "Escriba un correo válido, por ejemplo nombre@empresa.cl")
    if c.execute("SELECT 1 FROM usuarios WHERE correo=? AND id<>?", (v, salvo)).fetchone():
        raise HTTPException(409, "Ese correo ya está en uso")
    return v


@app.get("/api/acerca")
def acerca():
    """Página pública: solo nombre, contenido y bibliografía."""
    mods = curso.programa()
    return {"nombre": AJUSTES["nombre"], "lema": AJUSTES["lema"], "temas": [m["titulo"] for m in mods], "capsulas": sum(len(m["capsulas"]) for m in mods),
            "libros": [f["cita"] for f in config("fuentes")["fuentes"].values()]}


# --- Curso ---

@app.get("/api/curso")
def ver_curso(c: BD, i: Insc):
    return curso.estado(c, i)


class Avance(BaseModel):
    desde: float = Field(ge=0, allow_inf_nan=False)
    posicion: float = Field(ge=0, allow_inf_nan=False)
    evento: str
    voz: str


@app.post("/api/curso/{cap}/avance")
def avanzar(cap: str, a: Avance, c: BD, i: Alumno):
    curso.registrar_avance(c, i, cap, a.desde, a.posicion, a.evento, a.voz)
    return {"ok": True}


@app.post("/api/latido")
def latido(c: BD, u: Persona, i: Alumno):
    """El tiempo lo mide el servidor. Dos pestañas con la misma sesión no lo duplican."""
    t = ahora()
    if u["latido"] and 0 < t - u["latido"] <= 45:
        c.execute("INSERT INTO uso VALUES(?,?,?) ON CONFLICT DO UPDATE SET segundos=segundos+excluded.segundos", (i, hoy(), t - u["latido"]))
    c.execute("UPDATE sesiones SET latido=? WHERE hash=?", (t, u["sesion"]))
    return {"ok": True}


class Voz(BaseModel):
    voz: str


@app.put("/api/voz")
def elegir_voz(v: Voz, c: BD, u: Persona):
    if not any(v.voz in k["voces"] for k in curso.capsulas().values()):
        raise HTTPException(422, "La voz no existe")
    c.execute("UPDATE usuarios SET voz=? WHERE id=?", (v.voz, u["id"]))
    return {"ok": True}


def _permiso_medio(cap: str, sesion: str | None) -> dict:
    """Transacción breve: la descarga del video no debe retener la base."""
    with base.conexion() as c:
        u = persona(c, sesion)
        return curso.exigir_abierta(c, inscripcion(c, u), cap)


TIPOS = {"video.mp4": "video/mp4", "subtitulos.vtt": "text/vtt; charset=utf-8", "miniatura.jpg": "image/jpeg"}


@app.get("/medios/{cap}/{voz}/{archivo}")
def medio(cap: str, voz: str, archivo: str, sesion: Annotated[str | None, Cookie(alias="sesion_llm")] = None):
    k = _permiso_medio(cap, sesion)
    if voz not in k["voces"] or archivo not in TIPOS:
        raise HTTPException(404, "No encontrado")
    return FileResponse(RAIZ / "producciones" / cap / voz / archivo, media_type=TIPOS[archivo], headers={"Cache-Control": "private, max-age=3600"})


@app.get("/material/{cap}")
def material(cap: str, sesion: Annotated[str | None, Cookie(alias="sesion_llm")] = None):
    k = _permiso_medio(cap, sesion)
    f = RAIZ / "materiales" / f"{cap}.pdf"
    if not f.exists():
        raise HTTPException(404, "El material todavía no está disponible")
    nombre = re.sub(r"[^\w .-]", "", f"{k['numero']} {k['titulo']}")
    return FileResponse(f, media_type="application/pdf", filename=f"{nombre}.pdf")


@app.post("/api/pruebas/{prueba}")
def comenzar(prueba: str, c: BD, u: Persona, i: Alumno):
    return curso.ver_intento(c, i, curso.abrir_prueba(c, u["id"], i, prueba))


@app.get("/api/intentos/{iid}")
def intento(iid: int, c: BD, i: Alumno):
    return curso.ver_intento(c, i, iid)


class Respuesta(BaseModel):
    alternativa: int = Field(ge=0, le=3)


@app.put("/api/intentos/{iid}/{orden}")
def contestar(iid: int, orden: int, r: Respuesta, c: BD, i: Alumno):
    curso.responder(c, i, iid, orden, r.alternativa)
    return {"ok": True}


@app.post("/api/intentos/{iid}/terminar")
def enviar(iid: int, c: BD, i: Alumno):
    curso.terminar(c, i, iid)
    return curso.ver_intento(c, i, iid)


@app.get("/api/resultados")
def ver_resultados(c: BD, i: Alumno):
    return curso.resultados(c, i)


# --- Gestión ---

class Filtros(BaseModel):
    buscar: str = Field("", max_length=60)
    estado: Literal["todos", "activo", "inactivo"] = "todos"
    resultado: Literal["todos", "aprobado", "reprobado", "pendiente"] = "todos"
    desde: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    hasta: str = Field("", pattern=r"^(\d{4}-\d{2}-\d{2})?$")
    orden: Literal["usuario", "tiempo", "avance", "exito", "final"] = "usuario"


F = Annotated[Filtros, Query()]


@app.get("/api/gestion/alumnos")
def alumnos(f: F, c: BD, u: Admin):
    return {"columnas": gestion.COLUMNAS, "filas": gestion.listar(c, **f.model_dump()), "correo_configurado": correo.configurado(),
            "total": c.execute("SELECT count(*) FROM usuarios WHERE rol='alumno'").fetchone()[0]}


@app.get("/api/gestion/estadisticas.xlsx")
def descargar(f: F, c: BD, u: Admin):
    t = [f"Usuario contiene «{f.buscar}»." if f.buscar else "", f"Estado: {f.estado}.", f"Resultado: {f.resultado}.",
         f"Fechas: {f.desde or '…'} a {f.hasta or '…'}." if f.desde or f.hasta else ""]
    auditar(c, u["usuario"], "descarga_estadisticas")
    return Response(gestion.excel(gestion.listar(c, **f.model_dump()), " ".join(x for x in t if x)),
                    media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="estadisticas_{hoy()}.xlsx"'})


class Periodo(BaseModel):
    inicio: dt.date
    termino: dt.date


class NuevoAlumno(Periodo):
    usuario: str = Field(max_length=40)
    correo: str = Field(max_length=254)


def _periodo(p: Periodo) -> tuple[str, str]:
    if p.termino < p.inicio:
        raise HTTPException(422, "La fecha de término debe ser posterior a la de inicio")
    return p.inicio.isoformat(), p.termino.isoformat()


def _entregar(c, uid: int, usuario: str, dest: str) -> dict:
    """Intenta enviarlo; si no se puede, devuelve el enlace para entregarlo en mano."""
    t = cuentas.crear_enlace(c, uid, AJUSTES["dias_enlace_activacion"] * 86400, True)
    enviado = correo.enviar(dest, "Acceso a su curso", _texto_correo(usuario, t, False))
    if not enviado:
        c.execute("UPDATE enlaces SET por_correo=0 WHERE hash=?", (cuentas.huella(t),))
    c.execute("DELETE FROM solicitudes WHERE usuario_id=?", (uid,))
    return {"enviado": enviado, "enlace": None if enviado else _enlace(t)}


@app.post("/api/gestion/alumnos")
def crear(a: NuevoAlumno, c: BD, u: Admin):
    nombre = a.usuario.strip().lower()
    if not cuentas.USUARIO.match(nombre):
        raise HTTPException(422, "El usuario debe tener entre 3 y 32 caracteres: letras sin tilde, números, punto, guion o guion bajo")
    if ex := c.execute("SELECT activo FROM usuarios WHERE usuario=?", (nombre,)).fetchone():
        raise HTTPException(409, "Ese usuario ya existe" + ("" if ex["activo"] else " y está inactivo") + ". Búsquelo en la tabla para inscribirlo otra vez.")
    dest, (ini, fin) = _correo_valido(c, a.correo), _periodo(a)
    uid = c.execute("INSERT INTO usuarios(usuario,correo,creado) VALUES(?,?,?)", (nombre, dest, ahora())).lastrowid
    c.execute("INSERT INTO inscripciones(usuario_id,inicio,termino,creada) VALUES(?,?,?,?)", (uid, ini, fin, ahora()))
    auditar(c, u["usuario"], "crea_alumno", nombre)
    return {"id": uid, "usuario": nombre, **_entregar(c, uid, nombre, dest)}


def _alumno(c, uid: int):
    a = c.execute("SELECT * FROM usuarios WHERE id=? AND rol='alumno'", (uid,)).fetchone()
    if not a:
        raise HTTPException(404, "El alumno no existe")
    return a


@app.get("/api/gestion/alumnos/{uid}")
def ver_alumno(uid: int, c: BD, u: Admin):
    return gestion.detalle(c, _alumno(c, uid))


class Cambio(BaseModel):
    activo: bool | None = None
    correo: str | None = Field(None, max_length=254)
    inicio: dt.date | None = None
    termino: dt.date | None = None


@app.patch("/api/gestion/alumnos/{uid}")
def cambiar(uid: int, x: Cambio, c: BD, u: Admin):
    a = _alumno(c, uid)
    if x.activo is not None:
        c.execute("UPDATE usuarios SET activo=? WHERE id=?", (int(x.activo), uid))
        if not x.activo:
            c.execute("DELETE FROM sesiones WHERE usuario_id=?", (uid,))
        auditar(c, u["usuario"], "activa" if x.activo else "desactiva", a["usuario"])
    if x.correo is not None and x.correo.strip().lower() != (a["correo"] or ""):
        c.execute("UPDATE usuarios SET correo=?,correo_verificado=0 WHERE id=?", (_correo_valido(c, x.correo, uid), uid))
        c.execute("UPDATE enlaces SET usado=? WHERE usuario_id=? AND usado IS NULL", (ahora(), uid))
        auditar(c, u["usuario"], "cambia_correo", a["usuario"])
    if x.inicio and x.termino:
        ini, fin = _periodo(Periodo(inicio=x.inicio, termino=x.termino))
        c.execute("UPDATE inscripciones SET inicio=?,termino=? WHERE id=?", (ini, fin, cuentas.inscripcion(c, uid)["id"]))
        auditar(c, u["usuario"], "cambia_fechas", f"{a['usuario']} {ini} {fin}")
    return {"ok": True}


@app.post("/api/gestion/alumnos/{uid}/inscripciones")
def reinscribir(uid: int, p: Periodo, c: BD, u: Admin):
    """Curso nuevo desde cero. El avance anterior queda en el historial."""
    a, (ini, fin) = _alumno(c, uid), _periodo(p)
    c.execute("INSERT INTO inscripciones(usuario_id,inicio,termino,creada) VALUES(?,?,?,?)", (uid, ini, fin, ahora()))
    c.execute("UPDATE usuarios SET activo=1 WHERE id=?", (uid,))
    auditar(c, u["usuario"], "reinscribe", a["usuario"])
    return {"ok": True}


@app.post("/api/gestion/alumnos/{uid}/enlace")
def nuevo_enlace(uid: int, c: BD, u: Admin):
    a = _alumno(c, uid)
    if not a["activo"]:
        raise HTTPException(409, "Active primero al alumno")
    auditar(c, u["usuario"], "genera_enlace", a["usuario"])
    return _entregar(c, uid, a["usuario"], a["correo"])


@app.get("/gestion.js")
def codigo_gestion(u: Admin):
    return FileResponse(Path(__file__).parent / "gestion.js", media_type="text/javascript")


app.mount("/fuentes", StaticFiles(directory=RAIZ / "recursos" / "fuentes"))
app.mount("/", StaticFiles(directory=ESTATICO, html=True))


def main():
    base.iniciar()
    if sys.argv[1:] == ["docente"]:
        with base.conexion() as c:
            u = c.execute("SELECT id FROM usuarios WHERE usuario='docente'").fetchone()
            uid = u["id"] if u else c.execute("INSERT INTO usuarios(usuario,rol,creado) VALUES('docente','docente',?)", (ahora(),)).lastrowid
            print("Abra este enlace para definir la contraseña de «docente». Vence en 24 horas y sirve una vez:\n" + _enlace(cuentas.crear_enlace(c, uid, 86400, False)))
        return
    if sys.argv[1:] == ["docente-prueba"]:
        clave = cuentas.sugerir_clave()
        with base.conexion() as c:
            c.execute("INSERT INTO usuarios(usuario,correo,rol,creado) VALUES('docentetest','docentetest@llm.invalid','docente',?) ON CONFLICT DO NOTHING", (ahora(),))
            c.execute("UPDATE usuarios SET clave=?,activo=1 WHERE usuario='docentetest'", (cuentas.cifrar(clave),))
            auditar(c, "terminal", "activa_docente_prueba")
        print(f"Usuario: docentetest\nContraseña: {clave}")
        return
    if sys.argv[1:] == ["quitar-docente-prueba"]:
        with base.conexion() as c:
            c.execute("UPDATE usuarios SET activo=0 WHERE usuario='docentetest'")
            c.execute("DELETE FROM sesiones WHERE usuario_id IN(SELECT id FROM usuarios WHERE usuario='docentetest')")
            auditar(c, "terminal", "desactiva_docente_prueba")
        print("La cuenta docentetest quedó inactiva.")
        return
    if sys.argv[1:] == ["prueba"]:
        # Cuenta para probar sin correo. El dominio .invalid no existe: nunca recibirá mensajes.
        clave, ini = cuentas.sugerir_clave(), dt.date.today()
        with base.conexion() as c:
            c.execute("INSERT INTO usuarios(usuario,correo,creado) VALUES('test','test@llm.invalid',?) ON CONFLICT DO NOTHING", (ahora(),))
            uid = c.execute("SELECT id FROM usuarios WHERE usuario='test'").fetchone()["id"]
            c.execute("UPDATE usuarios SET clave=?,activo=1 WHERE id=?", (cuentas.cifrar(clave), uid))
            c.execute("INSERT INTO inscripciones(usuario_id,inicio,termino,creada) VALUES(?,?,?,?)", (uid, ini.isoformat(), (ini + dt.timedelta(days=60)).isoformat(), ahora()))
        print(f"Usuario: test\nContraseña: {clave}")
        return
    import uvicorn
    print(f"Plataforma en {base.url_base()}", flush=True)
    uvicorn.run(app, host="0.0.0.0", port=AJUSTES["puerto"], log_level="warning", server_header=False)


if __name__ == "__main__":
    main()
