"""Contraseñas, sesiones y enlaces de un solo uso. En la base solo se guardan huellas."""
from __future__ import annotations
import base64, hashlib, hmac, re, secrets, unicodedata
from .base import AJUSTES, ahora, hoy

N, R, P = 2**15, 8, 1
COMUNES = {"password", "contrasena", "qwerty", "123456", "admin", "docente", "alumno", "pmbok", "bienvenido", "abcdef", "colocolo", "chile"}
PALABRAS = ("acero alerce andes arena bosque brisa cobre coral cumbre delta estero faro granito helecho isla jardin lago lienzo lince "
            "madera marea molino nieve norte nube olivo orilla palma piedra plata puente pradera quilla raiz ribera roble sendero sierra "
            "timon trigo valle vela vidrio viento volcan zafiro").split()
CORREO = re.compile(r"^[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}$")
USUARIO = re.compile(r"^[a-z0-9][a-z0-9._-]{2,31}$")


def cifrar(clave: str) -> str:
    sal = secrets.token_bytes(16)
    h = hashlib.scrypt(clave.encode(), salt=sal, n=N, r=R, p=P, maxmem=2**26)
    return f"scrypt${N}${base64.b64encode(sal).decode()}${base64.b64encode(h).decode()}"


_SENUELO = cifrar(secrets.token_hex(8))


def comprobar(clave: str, guardada: str | None) -> bool:
    """Tarda lo mismo exista o no el usuario, para no revelar qué cuentas hay."""
    _, n, sal, h = (guardada or _SENUELO).split("$")
    calc = hashlib.scrypt(clave.encode(), salt=base64.b64decode(sal), n=int(n), r=R, p=P, maxmem=2**26)
    return hmac.compare_digest(calc, base64.b64decode(h)) and guardada is not None


def _plano(t: str) -> str:
    t = unicodedata.normalize("NFD", t.casefold())
    return "".join(c for c in t if c.isalnum())


def problemas_clave(clave: str, usuario: str, correo: str) -> list[str]:
    r, p = [], _plano(clave)
    if len(clave) < 10:
        r.append("Use al menos 10 caracteres.")
    if len(clave) > 128:
        r.append("Use como máximo 128 caracteres.")
    tipos = sum(bool(re.search(x, clave)) for x in (r"[a-záéíóúñü]", r"[A-ZÁÉÍÓÚÑÜ]", r"\d", r"[^\wáéíóúñü]|_"))
    if len(clave) < 16 and tipos < 3:
        r.append("Combine tres tipos: minúsculas, mayúsculas, números o símbolos. O use una frase de 16 caracteres o más.")
    if len(set(clave)) < 6:
        r.append("Evite repetir los mismos caracteres.")
    if any(x and len(x) >= 4 and x in p for x in (_plano(usuario), _plano((correo or "").split("@")[0]))):
        r.append("No incluya su usuario ni su correo.")
    if any(x in p and len(p) - len(x) < 6 for x in COMUNES):
        r.append("Es demasiado fácil de adivinar.")
    return r


def sugerir_clave() -> str:
    return "-".join(secrets.choice(PALABRAS).capitalize() for _ in range(4)) + f"-{secrets.randbelow(90) + 10}"


def huella(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def crear_enlace(c, usuario_id: int, segundos: int, por_correo: bool) -> str:
    """Un enlace nuevo invalida los anteriores."""
    c.execute("UPDATE enlaces SET usado=? WHERE usuario_id=? AND usado IS NULL", (ahora(), usuario_id))
    t = secrets.token_urlsafe(32)
    c.execute("INSERT INTO enlaces VALUES(?,?,?,NULL,?)", (huella(t), usuario_id, ahora() + segundos, int(por_correo)))
    return t


def leer_enlace(c, token: str):
    return c.execute("SELECT e.*,u.usuario,u.correo,u.clave,u.rol,u.activo FROM enlaces e JOIN usuarios u ON u.id=e.usuario_id "
                     "WHERE e.hash=? AND e.usado IS NULL AND e.expira>? AND u.activo=1", (huella(token), ahora())).fetchone()


def crear_sesion(c, usuario_id: int) -> str:
    t = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sesiones WHERE creada<?", (ahora() - AJUSTES["horas_sesion"] * 3600,))
    c.execute("INSERT INTO sesiones VALUES(?,?,?,NULL)", (huella(t), usuario_id, ahora()))
    c.execute("UPDATE usuarios SET ultimo_acceso=? WHERE id=?", (ahora(), usuario_id))
    return t


def leer_sesion(c, token: str | None):
    if not token:
        return None
    return c.execute("SELECT u.*,s.hash sesion,s.latido FROM sesiones s JOIN usuarios u ON u.id=s.usuario_id WHERE s.hash=? AND s.creada>? AND u.activo=1",
                     (huella(token), ahora() - AJUSTES["horas_sesion"] * 3600)).fetchone()


def bloqueado(c, claves: list[str], maximo=8, ventana=900) -> bool:
    c.execute("DELETE FROM fallos WHERE instante<?", (ahora() - 86400,))
    return any(c.execute("SELECT count(*) FROM fallos WHERE clave=? AND instante>?", (k, ahora() - ventana)).fetchone()[0] >= (maximo if k[0] == "u" else maximo * 5)
               for k in claves)


def inscripcion(c, usuario_id: int):
    """La vigente es siempre la última; las anteriores son historial."""
    return c.execute("SELECT * FROM inscripciones WHERE usuario_id=? ORDER BY id DESC LIMIT 1", (usuario_id,)).fetchone()


def acceso(i) -> str:
    if i is None:
        return "sin_inscripcion"
    return "por_comenzar" if hoy() < i["inicio"] else "terminado" if hoy() > i["termino"] else "vigente"
