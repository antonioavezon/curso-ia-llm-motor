"""Guion audiovisual: única fuente de verdad de la cápsula."""
from __future__ import annotations
from enum import Enum
from pathlib import Path
from typing import Any, Literal
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .util import config

ID = r"^[a-z0-9][a-z0-9_-]{0,63}$"


class Estricto(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Naturaleza(str, Enum):
    """Separa lo que dice la fuente de lo que añade el curso."""
    tecnico = "tecnico_fundamentado"
    interpretacion = "interpretacion_pedagogica"
    ficticio = "caso_ficticio"


class Referencia(Estricto):
    documento: str  # clave de config/fuentes.yaml
    parte: Literal["estandar", "guia"] | None = None  # obligatoria en el PMBOK 8, que reinicia la numeración
    seccion: str
    pagina_impresa: str
    pagina_fisica: int = Field(ge=1)
    concepto: str = ""
    verificada: bool = False

    @model_validator(mode="after")
    def existe_en_catalogo(self):
        f = config("fuentes")["fuentes"].get(self.documento)
        if not f:
            raise ValueError(f"El documento «{self.documento}» no está en config/fuentes.yaml")
        if self.pagina_fisica > f["paginas"]:
            raise ValueError(f"{self.documento} tiene {f['paginas']} páginas")
        if bool(f.get("partes")) != bool(self.parte):
            raise ValueError(f"{self.documento}: indique la parte (estandar o guia)" if f.get("partes") else f"{self.documento} no se divide en partes")
        impresa = self.pagina_fisica - (f["partes"][self.parte] if self.parte else f["desfase"])
        if self.pagina_impresa != str(impresa):
            raise ValueError(f"{self.documento}: la página física {self.pagina_fisica} es la impresa {impresa}")
        return self


class Voz(Estricto):
    motor: str
    voz: str
    parametros: dict[str, Any] = {}
    semilla: int = 7


class Segmento(Estricto):
    id: str = Field(pattern=ID)
    texto: str = Field(min_length=1, max_length=600)
    estilo: str | None = None
    toma: int = Field(0, ge=0)  # súbala para pedir otra interpretación del mismo texto
    pausa_despues: float | None = Field(None, ge=0, le=6)
    muestra: list[str] = []  # elementos visuales que aparecen al comenzar este segmento
    referencias: list[Referencia] = []


class Escena(Estricto):
    id: str = Field(pattern=ID)
    plantilla: str
    naturaleza: Naturaleza
    estilo: str = "explicacion"
    contenido: dict[str, Any]  # texto visible y datos gráficos; la plantilla decide el diseño
    segmentos: list[Segmento] = Field(min_length=1)
    transicion: Literal["fundido", "corte"] = "fundido"
    capitulo: str | None = Field(None, max_length=60)  # comienza un capítulo navegable del video
    zoom: float = Field(1.0, ge=1.0, le=1.1)
    referencias: list[Referencia] = []

    @model_validator(mode="after")
    def lo_tecnico_lleva_fuente(self):
        if self.naturaleza is Naturaleza.tecnico and not (self.referencias or any(s.referencias for s in self.segmentos)):
            raise ValueError(f"Escena {self.id}: el contenido técnico necesita al menos una referencia")
        return self


class Capsula(Estricto):
    esquema: Literal["1.0"] = "1.0"
    id: str = Field(pattern=ID)
    modulo: str = Field(pattern=ID)
    version: str = "0.1.0"
    titulo: str
    idioma: str = "es-419"
    voz: Voz | str = "curso"  # «curso»: la elegida en el dashboard; o la clave de una voz del curso
    escenas: list[Escena] = Field(min_length=1)

    @model_validator(mode="after")
    def ids_unicos(self):
        for nombre, ids in (("escena", [e.id for e in self.escenas]),
                            ("segmento", [s.id for e in self.escenas for s in e.segmentos])):
            if len(ids) != len(set(ids)):
                raise ValueError(f"Hay identificadores de {nombre} repetidos")
        return self


def cargar(ruta: Path) -> Capsula:
    return Capsula.model_validate(yaml.safe_load(Path(ruta).read_text("utf-8")))


class Alternativa(Estricto):
    id: Literal["a", "b", "c", "d"]
    texto: str = Field(min_length=3, max_length=160)
    correcta: bool
    retroalimentacion: str = Field("", max_length=300)


class Pregunta(Estricto):
    """Contenido de una pregunta. Mostrarla y registrar respuestas corresponde a la Fase 3."""
    id: str = Field(pattern=ID)
    capsula: str = Field(pattern=ID)
    escena: str = Field(pattern=ID)
    enunciado: str = Field(min_length=20, max_length=300)
    alternativas: list[Alternativa] = Field(min_length=3, max_length=4)
    referencias: list[Referencia] = Field(min_length=1)
    explicacion: str = ""  # test final: una explicación por pregunta en lugar de una por alternativa

    @model_validator(mode="after")
    def tiene_feedback(self):
        if not self.explicacion and any(len(a.retroalimentacion) < 20 for a in self.alternativas):
            raise ValueError(f"{self.id}: falta la retroalimentación")
        return self

    @model_validator(mode="after")
    def una_correcta(self):
        if sum(a.correcta for a in self.alternativas) != 1 or len({a.id for a in self.alternativas}) != len(self.alternativas):
            raise ValueError(f"{self.id}: debe haber una sola alternativa correcta e identificadores distintos")
        return self


def cargar_preguntas(ruta: Path) -> list[Pregunta]:
    return [Pregunta.model_validate(x) for x in yaml.safe_load(Path(ruta).read_text("utf-8"))]
