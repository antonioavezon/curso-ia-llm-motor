"""Base de datos SQLite y configuración. Nada se borra: usuarios e inscripciones quedan como historial."""
from __future__ import annotations
import os, socket, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
import yaml
from llmav.util import RAIZ

RUTA = RAIZ / "datos" / "plataforma.sqlite3"

ESQUEMA = """
CREATE TABLE IF NOT EXISTS usuarios(
  id INTEGER PRIMARY KEY, usuario TEXT NOT NULL UNIQUE COLLATE NOCASE, correo TEXT UNIQUE COLLATE NOCASE, clave TEXT,
  rol TEXT NOT NULL DEFAULT 'alumno' CHECK(rol IN('alumno','docente')), activo INTEGER NOT NULL DEFAULT 1,
  correo_verificado INTEGER NOT NULL DEFAULT 0, voz TEXT, creado INTEGER NOT NULL, ultimo_acceso INTEGER);
CREATE TABLE IF NOT EXISTS inscripciones(
  id INTEGER PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), inicio TEXT NOT NULL, termino TEXT NOT NULL,
  creada INTEGER NOT NULL, CHECK(termino>=inicio));
CREATE INDEX IF NOT EXISTS i_insc ON inscripciones(usuario_id,id);
CREATE TABLE IF NOT EXISTS enlaces(
  hash TEXT PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), expira INTEGER NOT NULL, usado INTEGER, por_correo INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS solicitudes(usuario_id INTEGER PRIMARY KEY REFERENCES usuarios(id), instante INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sesiones(
  hash TEXT PRIMARY KEY, usuario_id INTEGER NOT NULL REFERENCES usuarios(id), creada INTEGER NOT NULL, latido INTEGER);
CREATE TABLE IF NOT EXISTS fallos(clave TEXT NOT NULL, instante INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS i_fallos ON fallos(clave,instante);
CREATE TABLE IF NOT EXISTS avance(
  inscripcion_id INTEGER NOT NULL REFERENCES inscripciones(id), capsula TEXT NOT NULL, posicion REAL NOT NULL DEFAULT 0,
  visto TEXT NOT NULL DEFAULT '', terminado INTEGER, actualizado INTEGER NOT NULL, PRIMARY KEY(inscripcion_id,capsula));
CREATE TABLE IF NOT EXISTS uso(
  inscripcion_id INTEGER NOT NULL REFERENCES inscripciones(id), dia TEXT NOT NULL, segundos INTEGER NOT NULL, PRIMARY KEY(inscripcion_id,dia));
CREATE TABLE IF NOT EXISTS eventos(
  id INTEGER PRIMARY KEY, inscripcion_id INTEGER NOT NULL REFERENCES inscripciones(id), capsula TEXT NOT NULL, tipo TEXT NOT NULL,
  posicion REAL, voz TEXT, version TEXT, instante INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS intentos(
  id INTEGER PRIMARY KEY, inscripcion_id INTEGER NOT NULL REFERENCES inscripciones(id), prueba TEXT NOT NULL,
  iniciado INTEGER NOT NULL, terminado INTEGER, aciertos INTEGER, total INTEGER NOT NULL);
CREATE UNIQUE INDEX IF NOT EXISTS i_abierto ON intentos(inscripcion_id,prueba) WHERE terminado IS NULL;
CREATE TABLE IF NOT EXISTS respuestas(
  intento_id INTEGER NOT NULL REFERENCES intentos(id), orden INTEGER NOT NULL, pregunta TEXT NOT NULL, alternativas TEXT NOT NULL,
  elegida TEXT, correcta INTEGER, PRIMARY KEY(intento_id,orden));
CREATE TABLE IF NOT EXISTS auditoria(instante INTEGER NOT NULL, actor TEXT NOT NULL, accion TEXT NOT NULL, objeto TEXT);
"""


def ajustes() -> dict:
    d = yaml.safe_load((RAIZ / "config/plataforma.yaml").read_text("utf-8"))
    local = RAIZ / "config/plataforma.local.yaml"
    if local.exists():
        for k, v in (yaml.safe_load(local.read_text("utf-8")) or {}).items():
            d[k] = {**d[k], **v} if isinstance(v, dict) and isinstance(d.get(k), dict) else v
    return d


AJUSTES = ajustes()


def ahora() -> int:
    return int(time.time())


def hoy() -> str:
    return time.strftime("%Y-%m-%d")


def ip_local() -> str:
    """No envía datos: solo consulta qué interfaz usaría el equipo."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def url_base() -> str:
    return (AJUSTES["url_base"] or f"http://{ip_local()}:{AJUSTES['puerto']}").rstrip("/")


@contextmanager
def conexion(ruta: Path | None = None):
    """Una transacción por petición: se confirma entera o no se guarda nada."""
    c = sqlite3.connect(ruta or RUTA, timeout=15, isolation_level=None, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        c.execute("BEGIN IMMEDIATE")
        yield c
        c.execute("COMMIT")
    except BaseException:
        if c.in_transaction:
            c.execute("ROLLBACK")
        raise
    finally:
        c.close()


def iniciar(ruta: Path | None = None) -> None:
    ruta = ruta or RUTA
    ruta.parent.mkdir(mode=0o700, exist_ok=True)
    c = sqlite3.connect(ruta)
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(ESQUEMA)
    c.close()
    os.chmod(ruta, 0o600)


def auditar(c, actor: str, accion: str, objeto: str = "") -> None:
    c.execute("INSERT INTO auditoria VALUES(?,?,?,?)", (ahora(), actor, accion, objeto))
