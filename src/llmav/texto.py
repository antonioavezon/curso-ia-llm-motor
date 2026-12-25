"""Prepara el texto para la voz. El texto visible y los subtítulos nunca cambian.

El diccionario sigue la idea de VideoDoblaje (INC-28): palabras completas, una sola
pasada, la entrada más larga primero y sin sustituciones encadenadas.
"""
from __future__ import annotations
import re
from num2words import num2words

MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
MONEDAS = {"USD": "dólares", "US$": "dólares", "CLP": "pesos chilenos", "EUR": "euros", "€": "euros"}
NUM = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"


def _numero(t: str) -> str:
    entero, _, dec = t.replace(".", "").partition(",")
    r = num2words(int(entero), lang="es")
    if dec:
        ceros = len(dec) - len(dec.lstrip("0"))
        r += " coma " + "cero " * ceros + (num2words(int(dec), lang="es") if dec.strip("0") else "")
    return r.strip()


def _apocope(t: str) -> str:
    """veintiuno dólares -> veintiún dólares."""
    return re.sub(r"uno$", "un", re.sub(r"veintiuno$", "veintiún", t))


def normalizar(texto: str) -> str:
    t = re.sub(r"\s+", " ", texto).strip()

    def fecha(m):
        d, mes, a = int(m[1]), int(m[2]), int(m[3])
        if not (1 <= d <= 31 and 1 <= mes <= 12):
            return m[0]
        return f"{'primero' if d == 1 else num2words(d, lang='es')} de {MESES[mes - 1]} de {num2words(a, lang='es')}"

    t = re.sub(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", fecha, t)

    def moneda(m):
        n, mill = m["n"], m["mill"] or ""
        return f"{_apocope(_numero(n))}{' ' + mill + ' de' if mill else ''} {MONEDAS[m['s']]}"

    t = re.sub(rf"(?P<s>USD|US\$|CLP|EUR|€)\s?(?P<n>{NUM})(?:\s(?P<mill>millones|millón))?", moneda, t)
    t = re.sub(rf"({NUM})\s?%", lambda m: _numero(m[1]) + " por ciento", t)
    # Un número pegado a letras o guiones es un identificador: no se toca.
    return re.sub(rf"(?<![\w.,/-])({NUM})(?![\w%/]|[.,-]\d)", lambda m: _numero(m[1]), t)


def aplicar_diccionario(texto: str, reglas: dict[str, str]) -> tuple[str, list[str]]:
    if not reglas:
        return texto, []
    claves = sorted(reglas, key=lambda k: (-len(k), k.casefold()))
    mapa = {k.casefold(): v for k, v in reglas.items()}
    patron = re.compile(r"(?<![\w/@.-])(?:" + "|".join(map(re.escape, claves)) + r")(?![\w/@-])", re.I)
    usadas: list[str] = []

    def cambia(m):
        usadas.append(m[0])
        return mapa[m[0].casefold()]

    return patron.sub(cambia, texto), usadas


def preparar(texto: str, motor: str, diccionario: dict) -> tuple[str, list[str]]:
    """Reglas comunes más las propias del motor, que tienen prioridad."""
    reglas = {**(diccionario.get("comun") or {}), **((diccionario.get("motores") or {}).get(motor) or {})}
    t, usadas = aplicar_diccionario(re.sub(r"\s+", " ", texto).strip(), reglas)
    return normalizar(t), usadas
