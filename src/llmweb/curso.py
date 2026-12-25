"""Reglas del curso: orden video → test → feedback, selección de preguntas, avance y resultados."""
from __future__ import annotations
import json, random, time
from functools import lru_cache
from llmav.modelo import cargar_preguntas
from llmav.util import RAIZ, config
from .base import AJUSTES, ahora

TRAMO = 5  # segundos por casilla del mapa de lo visto
azar = random.SystemRandom()


class Rechazo(Exception):
    def __init__(self, mensaje, codigo=409):
        super().__init__(mensaje)
        self.codigo = codigo


def programa() -> list[dict]:
    """Se renueva cada 30 s: cada cápsula se publica sola cuando su video está listo."""
    return _programa(int(time.time() // 30))


@lru_cache(2)
def _programa(_) -> list[dict]:
    r, n = [], 0
    for i, m in enumerate(config("programa")["modulos"], 1):
        caps = []
        for j, k in enumerate(m["capsulas"], 1):
            f = RAIZ / "producciones" / k["id"] / "capsula.json"
            d = json.loads(f.read_text("utf-8")) if f.exists() else {"version": "", "voz_principal": None, "voces": []}
            n += 1
            caps.append({"id": k["id"], "numero": f"{i}.{j}", "orden": n, "titulo": k["titulo"], "objetivo": k["objetivo"], "version": d["version"],
                         "voz_principal": d["voz_principal"], "voces": {v["clave"]: {"nombre": v["nombre"], "duracion": v["duracion"], "capitulos": v.get("capitulos", [])} for v in d["voces"]}})
        r.append({"id": m["id"], "numero": i, "titulo": m["titulo"], "capsulas": caps})
    return r


def capsulas() -> dict[str, dict]:
    return {c["id"]: {**c, "modulo": m["id"], "modulo_titulo": m["titulo"]} for m in programa() for c in m["capsulas"]}


def banco() -> dict[str, dict]:
    """Se vuelve a leer cuando cambia algún archivo de preguntas."""
    return _banco(tuple((f.name, f.stat().st_mtime_ns) for f in sorted((RAIZ / "preguntas").glob("*.yaml"))))


@lru_cache(2)
def _banco(_) -> dict[str, dict]:
    """Todas las preguntas. `final` marca las reservadas para el test final."""
    r = {}
    for f in sorted((RAIZ / "preguntas").glob("*.yaml")):
        for p in cargar_preguntas(f):
            r[p.id] = {**p.model_dump(), "final": f.stem.startswith("final"), "modulo": p.capsula[:2]}
    return r


def _con_preguntas() -> set[str]:
    cuenta: dict[str, int] = {}
    for p in banco().values():
        if not p["final"]:
            cuenta[p["capsula"]] = cuenta.get(p["capsula"], 0) + 1
    return {k for k, n in cuenta.items() if n >= AJUSTES["preguntas_por_capsula"]}


def _elegir(c, usuario_id: int, candidatas: list[str], n: int) -> list[str]:
    """Primero las que esta persona ha visto menos veces; entre iguales, al azar."""
    vistas = dict(c.execute("SELECT r.pregunta,count(*) FROM respuestas r JOIN intentos t ON t.id=r.intento_id JOIN inscripciones i ON i.id=t.inscripcion_id "
                            "WHERE i.usuario_id=? GROUP BY r.pregunta", (usuario_id,)).fetchall())
    r = sorted(candidatas, key=lambda q: (vistas.get(q, 0), azar.random()))[:n]
    azar.shuffle(r)
    return r


def fila_avance(c, insc: int, cap: str):
    return c.execute("SELECT * FROM avance WHERE inscripcion_id=? AND capsula=?", (insc, cap)).fetchone()


def porcentaje_visto(a, k: dict) -> int:
    """Cada voz dura distinto: se compara con la más breve para que un video completo sea 100 %."""
    if not a or not k["voces"]:
        return 0
    return min(100, round(100 * a["visto"].count("1") / max(1, int(min(v["duracion"] for v in k["voces"].values()) // TRAMO))))


def pruebas(c, insc: int) -> dict[str, dict]:
    r = {}
    for t in c.execute("SELECT prueba,aciertos,total,terminado FROM intentos WHERE inscripcion_id=? AND terminado IS NOT NULL ORDER BY id", (insc,)):
        pct = round(100 * t["aciertos"] / t["total"])
        d = r.setdefault(t["prueba"], {"intentos": 0, "primero": pct, "mejor": 0})
        d["intentos"] += 1
        d["mejor"], d["ultimo"] = max(d["mejor"], pct), pct
    return r


def estado(c, insc: int | None) -> dict:
    """insc None: vista previa de quien administra; todo abierto y sin registro."""
    hechas = pruebas(c, insc) if insc else {}
    av = {a["capsula"]: a for a in c.execute("SELECT * FROM avance WHERE inscripcion_id=?", (insc,))} if insc else {}
    mods, abierta, actual = [], True, None
    for m in programa():
        caps = []
        for k in m["capsulas"]:
            a, t = av.get(k["id"]), hechas.get(k["id"])
            lista = bool(k["voces"]) and k["id"] in _con_preguntas()
            abierto = lista and (abierta or not insc)
            if abierto and not t and actual is None:
                actual = k["id"]
            visto = porcentaje_visto(a, k)
            listo = bool(a and a["terminado"] and visto >= AJUSTES["visto_minimo"])
            caps.append({**k, "lista": lista, "material": (RAIZ / "materiales" / f"{k['id']}.pdf").exists(), "abierta": abierto, "video_terminado": listo, "posicion": a["posicion"] if a else 0,
                         "visto": visto, "test": t, "test_abierto": bool(insc and (t or listo))})
            abierta = bool(t) and abierta
        mods.append({**m, "capsulas": caps})
    todas = [k for m in mods for k in m["capsulas"]]
    n = sum(bool(k["test"]) for k in todas)
    mejores = [k["test"]["mejor"] for k in todas if k["test"]]
    final = hechas.get("final")
    pasos = n + bool(final)
    return {"modulos": mods, "actual": actual or next((k["id"] for k in reversed(todas) if k["abierta"]), todas[0]["id"]), "respondidos": n, "total": len(todas), "avance": round(100 * pasos / (len(todas) + 1)),
            "exito": round(sum(mejores) / len(mejores)) if mejores else None,
            "visto_minimo": AJUSTES["visto_minimo"],
            "final": {"abierto": bool(insc) and n == len(todas), "restantes": max(0, AJUSTES["intentos_final"] - (final["intentos"] if final else 0)) if AJUSTES["intentos_final"] else None, "resultado": final, "preguntas": AJUSTES["preguntas_finales_por_modulo"] * len(mods)},
            "aprobacion": AJUSTES["aprobacion"], "aprobado": final["mejor"] >= AJUSTES["aprobacion"] if final else None}


def exigir_abierta(c, insc: int | None, cap: str) -> dict:
    if cap not in capsulas():
        raise Rechazo("La cápsula no existe", 404)
    k = next(k for m in estado(c, insc)["modulos"] for k in m["capsulas"] if k["id"] == cap)
    if not k["lista"]:
        raise Rechazo("El video de esta cápsula se está preparando", 403)
    if not k["abierta"]:
        raise Rechazo("Responda primero el test de la cápsula anterior", 403)
    return k


EVENTOS = {"inicio", "pausa", "reanudacion", "posicion", "repeticion", "detencion", "fin"}


def registrar_avance(c, insc: int, cap: str, desde: float, posicion: float, evento: str, voz: str) -> None:
    k = exigir_abierta(c, insc, cap)
    if voz not in k["voces"] or evento not in EVENTOS:
        raise Rechazo("Datos inválidos", 422)
    dur = k["voces"][voz]["duracion"]
    casillas = max(1, int(dur // TRAMO))
    posicion, desde = min(max(0, posicion), dur), min(max(0, desde), dur)
    a = fila_avance(c, insc, cap)
    visto = list((a["visto"] if a else "").ljust(casillas, "0"))
    if 0 < posicion - desde <= 45:  # un salto mayor es un adelanto, no una reproducción
        for i in range(int(desde // TRAMO), min(casillas, int(posicion // TRAMO) + (evento == "fin"))):
            visto[i] = "1"
    fin = (a["terminado"] if a else None) or (ahora() if evento == "fin" and posicion >= dur - 3 else None)
    guardada = 0 if evento in ("fin", "detencion") else posicion
    c.execute("INSERT INTO avance VALUES(?,?,?,?,?,?) ON CONFLICT DO UPDATE SET posicion=excluded.posicion,visto=excluded.visto,terminado=excluded.terminado,actualizado=excluded.actualizado",
              (insc, cap, guardada, "".join(visto), fin, ahora()))
    if evento != "posicion":
        c.execute("INSERT INTO eventos(inscripcion_id,capsula,tipo,posicion,voz,version,instante) VALUES(?,?,?,?,?,?,?)", (insc, cap, evento, posicion, voz, k["version"], ahora()))


def abrir_prueba(c, usuario_id: int, insc: int, prueba: str) -> int:
    """Devuelve el intento abierto, o crea uno. Recargar la página no cambia las preguntas."""
    e = estado(c, insc)
    if prueba == "final":
        if not e["final"]["abierto"]:
            raise Rechazo("El test final se abre al responder los tests de todas las cápsulas", 403)
    elif not next((k["test_abierto"] and k["abierta"] for m in e["modulos"] for k in m["capsulas"] if k["id"] == prueba), False):
        raise Rechazo("Vea el video completo para abrir su test", 403)
    ab = c.execute("SELECT id FROM intentos WHERE inscripcion_id=? AND prueba=? AND terminado IS NULL", (insc, prueba)).fetchone()
    if ab:
        return ab["id"]
    b = banco()
    if prueba == "final":
        qs = [q for m in programa() for q in _elegir(c, usuario_id, [i for i, p in b.items() if p["final"] and p["modulo"] == m["id"]], AJUSTES["preguntas_finales_por_modulo"])]
    else:
        qs = _elegir(c, usuario_id, [i for i, p in b.items() if not p["final"] and p["capsula"] == prueba], AJUSTES["preguntas_por_capsula"])
    if prueba == "final" and e["final"]["restantes"] == 0:
        raise Rechazo("Ya usó todos los intentos del test final", 403)
    iid = c.execute("INSERT INTO intentos(inscripcion_id,prueba,iniciado,total) VALUES(?,?,?,?)", (insc, prueba, ahora(), len(qs))).lastrowid
    for n, q in enumerate(qs, 1):
        alt = [a["id"] for a in b[q]["alternativas"]]
        azar.shuffle(alt)
        c.execute("INSERT INTO respuestas(intento_id,orden,pregunta,alternativas) VALUES(?,?,?,?)", (iid, n, q, "".join(alt)))
    return iid


def _propio(c, insc: int, iid: int):
    t = c.execute("SELECT * FROM intentos WHERE id=? AND inscripcion_id=?", (iid, insc)).fetchone()
    if not t:
        raise Rechazo("El test no existe", 404)
    return t


def _citas(p: dict) -> list[str]:
    f = config("fuentes")["fuentes"]
    return list(dict.fromkeys(f"{f[r['documento']]['corta']}, pág. {r['pagina_impresa']}" for r in p["referencias"]))


def ver_intento(c, insc: int, iid: int) -> dict:
    """Mientras el test está abierto no se envía ninguna pista de la respuesta correcta."""
    t, b, qs = _propio(c, insc, iid), banco(), []
    for r in c.execute("SELECT * FROM respuestas WHERE intento_id=? ORDER BY orden", (iid,)):
        p = b.get(r["pregunta"])
        if not p:
            qs.append({"orden": r["orden"], "enunciado": "Esta pregunta fue retirada del banco.", "alternativas": [], "elegida": None, "correcta": bool(r["correcta"])})
            continue
        alt = {a["id"]: a for a in p["alternativas"]}
        q = {"orden": r["orden"], "enunciado": p["enunciado"], "alternativas": [{"texto": alt[x]["texto"]} for x in r["alternativas"]],
             "elegida": r["alternativas"].index(r["elegida"]) if r["elegida"] else None}
        if t["terminado"]:
            for a, x in zip(q["alternativas"], r["alternativas"]):
                a |= {"correcta": alt[x]["correcta"], "retroalimentacion": alt[x]["retroalimentacion"]}
            q |= {"correcta": bool(r["correcta"]), "explicacion": p.get("explicacion", ""), "fuentes": _citas(p), "capsula": p["capsula"],
                  "capsula_titulo": capsulas()[p["capsula"]]["titulo"], "modulo": capsulas()[p["capsula"]]["modulo_titulo"]}
        qs.append(q)
    return {"id": iid, "prueba": t["prueba"], "terminado": bool(t["terminado"]), "aciertos": t["aciertos"], "total": t["total"],
            "porcentaje": round(100 * t["aciertos"] / t["total"]) if t["terminado"] else None, "aprobacion": AJUSTES["aprobacion"], "preguntas": qs}


def responder(c, insc: int, iid: int, orden: int, indice: int) -> None:
    if _propio(c, insc, iid)["terminado"]:
        raise Rechazo("Este test ya fue enviado")
    r = c.execute("SELECT alternativas FROM respuestas WHERE intento_id=? AND orden=?", (iid, orden)).fetchone()
    if not r or not 0 <= indice < len(r["alternativas"]):
        raise Rechazo("Respuesta inválida", 422)
    c.execute("UPDATE respuestas SET elegida=? WHERE intento_id=? AND orden=?", (r["alternativas"][indice], iid, orden))


def terminar(c, insc: int, iid: int) -> None:
    if _propio(c, insc, iid)["terminado"]:
        return
    rs, b = c.execute("SELECT * FROM respuestas WHERE intento_id=?", (iid,)).fetchall(), banco()
    if faltan := [r["orden"] for r in rs if not r["elegida"]]:
        raise Rechazo("Falta responder: " + ", ".join(map(str, faltan)))
    n = 0
    for r in rs:
        ok = next(a["correcta"] for a in b[r["pregunta"]]["alternativas"] if a["id"] == r["elegida"])
        n += ok
        c.execute("UPDATE respuestas SET correcta=? WHERE intento_id=? AND orden=?", (int(ok), iid, r["orden"]))
    c.execute("UPDATE intentos SET terminado=?,aciertos=? WHERE id=?", (ahora(), n, iid))


def segundos_uso(c, insc: int) -> int:
    return c.execute("SELECT coalesce(sum(segundos),0) FROM uso WHERE inscripcion_id=?", (insc,)).fetchone()[0]


def resultados(c, insc: int) -> dict:
    """Mensaje final: fortalezas, qué repasar y estadísticas, a partir de lo respondido."""
    e, b, por = estado(c, insc), banco(), {}
    for r in c.execute("SELECT r.pregunta,r.correcta FROM respuestas r JOIN intentos t ON t.id=r.intento_id WHERE t.inscripcion_id=? AND t.terminado IS NOT NULL", (insc,)):
        if r["pregunta"] in b:
            d = por.setdefault(b[r["pregunta"]]["capsula"], [0, 0])
            d[0] += r["correcta"]; d[1] += 1
    minimo, mods, repasar = e["aprobacion"], [], []
    for m in e["modulos"]:
        d = [por.get(k["id"], [0, 0]) for k in m["capsulas"]]
        n, t = sum(x[0] for x in d), sum(x[1] for x in d)
        mods.append({"titulo": m["titulo"], "porcentaje": round(100 * n / t) if t else None, "aciertos": n, "respondidas": t})
        repasar += [{"id": k["id"], "numero": k["numero"], "titulo": k["titulo"], "objetivo": k["objetivo"], "porcentaje": round(100 * x[0] / x[1])}
                    for k, x in zip(m["capsulas"], d) if x[1] and 100 * x[0] / x[1] < minimo]
    final = c.execute("SELECT id FROM intentos WHERE inscripcion_id=? AND prueba='final' AND terminado IS NOT NULL ORDER BY 1.0*aciertos/total DESC,id DESC LIMIT 1", (insc,)).fetchone()
    fuertes = sorted((m for m in mods if m["porcentaje"] is not None and m["porcentaje"] >= minimo), key=lambda m: -m["porcentaje"])
    return {"modulos": mods, "fortalezas": fuertes, "repasar": sorted(repasar, key=lambda x: x["porcentaje"])[:6], "avance": e["avance"], "exito": e["exito"],
            "final": e["final"]["resultado"], "intento_final": final["id"] if final else None, "aprobado": e["aprobado"], "aprobacion": minimo,
            "tests": sum(k["test"]["intentos"] for m in e["modulos"] for k in m["capsulas"] if k["test"]), "minutos": round(segundos_uso(c, insc) / 60)}
