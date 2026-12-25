"""Interfaz común: el resto del sistema no sabe qué modelo genera la voz."""
from __future__ import annotations
import json, select, subprocess
from pathlib import Path
from ..recursos import esperar_condiciones
from ..util import RAIZ, ErrorProduccion, config, huella

SINTETICAS = RAIZ / "modelos" / "voces_sinteticas"


def catalogo() -> dict:
    r = {}
    for k, m in config("motores").items():
        voces = dict(m["voces"] or {})
        if k == "chatterbox":
            voces = {"incluida": {}, **{p.stem: {} for p in sorted(SINTETICAS.glob("*.wav"))}}
        r[k] = {**m, "voces": voces, "disponible": (RAIZ / m["python"]).exists() and (RAIZ / m["trabajador"]).exists()}
    return r


class Motor:
    """Un proceso por motor. Al cerrarlo se recuperan por completo la RAM y la VRAM."""

    def __init__(self, clave: str, avisar=lambda m: None):
        c = catalogo()
        if clave not in c:
            raise ErrorProduccion(f"Motor de voz desconocido: {clave}")
        if not c[clave]["disponible"]:
            raise ErrorProduccion(f"El motor {clave} no está instalado.")
        self.clave, self.info, self.avisar, self.hijo, self.carga_s = clave, c[clave], avisar, None, 0.0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.cerrar()

    def _leer(self, limite: float) -> dict:
        if not select.select([self.hijo.stdout], [], [], limite)[0]:
            self.cerrar()
            raise ErrorProduccion(f"{self.clave} no respondió en {limite:.0f} s")
        linea = self.hijo.stdout.readline()
        if not linea:
            self.cerrar()
            raise ErrorProduccion(f"{self.clave} terminó de forma inesperada; ver logs/tts_{self.clave}.log")
        r = json.loads(linea)
        if not r["ok"]:
            raise ErrorProduccion(f"{self.clave}: {r['error']}")
        return r

    def abrir(self):
        if self.hijo and self.hijo.poll() is None:
            return
        esperar_condiciones(self.avisar)
        self.avisar(f"Cargando {self.info['nombre']}")
        (RAIZ / "logs").mkdir(exist_ok=True)
        with open(RAIZ / "logs" / f"tts_{self.clave}.log", "ab") as reg:
            self.hijo = subprocess.Popen([RAIZ / self.info["python"], "-u", RAIZ / self.info["trabajador"], RAIZ / "modelos",
                                          ",".join(map(str, config("produccion")["recursos"]["nucleos_voz"] or []))],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=reg, text=True, bufsize=1)
        try:
            self.carga_s = self._leer(240)["carga_s"]
        except ErrorProduccion:
            self.cerrar()
            raise

    def sintetizar(self, texto: str, voz: str, salida: Path, parametros=None, semilla=7, instruccion="") -> dict:
        if voz not in self.info["voces"]:
            raise ErrorProduccion(f"La voz {voz} no existe en {self.clave}")
        self.abrir()
        esperar_condiciones(self.avisar)
        salida.parent.mkdir(parents=True, exist_ok=True)
        p = {"texto": texto, "voz": voz, "salida": str(salida), "parametros": parametros or {}, "semilla": semilla,
             "instruccion": instruccion, "descripcion": (config("voces_disenadas").get(voz) or "")}
        self.hijo.stdin.write(json.dumps(p, ensure_ascii=False) + "\n")
        self.hijo.stdin.flush()
        return self._leer(300)

    def cerrar(self):
        if self.hijo:
            if self.hijo.poll() is None:
                self.hijo.stdin.close()
                try:
                    self.hijo.wait(5)
                except subprocess.TimeoutExpired:
                    self.hijo.kill()
                    self.hijo.wait(5)
            self.hijo.stdout.close()
            self.hijo = None


def parametros_de_estilo(motor: str, estilo: str, explicitos: dict) -> tuple[dict, str]:
    """Traduce el perfil narrativo a lo que cada motor entiende."""
    perfiles = config("estilos")
    if estilo not in perfiles:
        raise ErrorProduccion(f"Estilo narrativo desconocido: {estilo}")
    e = perfiles[estilo]
    base = {k: e[k] for k in ("velocidad", "exageracion") if k in config("motores")[motor]["parametros"]}
    return {**base, **explicitos}, e["instruccion"] if motor == "qwen" else ""


def huella_voz(motor: str, voz: str) -> str:
    ref = SINTETICAS / f"{voz}.wav"
    return huella(motor, voz, config("voces_disenadas").get(voz), RAIZ / config("motores")[motor]["trabajador"],
                  *([ref] if motor == "chatterbox" and ref.exists() else []))
