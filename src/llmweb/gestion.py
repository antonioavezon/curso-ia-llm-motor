"""Panel de quien administra: inscripciones, estadísticas, filtros y descarga."""
from __future__ import annotations
import io, time
from . import curso
from .base import AJUSTES
from .cuentas import acceso

COLUMNAS = [("usuario", "Usuario"), ("correo", "Correo"), ("estado", "Estado"), ("acceso", "Acceso"), ("inicio", "Inicio"), ("termino", "Término"),
            ("avance", "Avance %"), ("capsula", "Va en"), ("exito", "Éxito en tests %"), ("primer_intento", "Primer intento %"), ("final", "Test final %"),
            ("intentos_final", "Intentos finales"), ("resultado", "Resultado"), ("minutos", "Tiempo de uso (min)"), ("ultimo_acceso", "Último acceso"), ("inscripciones", "Inscripciones")]
ACCESO = {"vigente": "Vigente", "por_comenzar": "Por comenzar", "terminado": "Terminado", "sin_inscripcion": "Sin inscripción"}


def fila(c, u, i) -> dict:
    e = curso.estado(c, i["id"])
    tests = [k["test"] for m in e["modulos"] for k in m["capsulas"] if k["test"]]
    f = e["final"]["resultado"]
    return {"id": u["id"], "inscripcion": i["id"], "usuario": u["usuario"], "correo": u["correo"], "correo_verificado": bool(u["correo_verificado"]),
            "activada": bool(u["clave"]), "estado": "Activo" if u["activo"] else "Inactivo", "acceso": ACCESO[acceso(i)], "inicio": i["inicio"], "termino": i["termino"],
            "avance": e["avance"], "capsula": "Test final" if e["respondidos"] == e["total"] else curso.capsulas()[e["actual"]]["numero"],
            "exito": e["exito"], "primer_intento": round(sum(t["primero"] for t in tests) / len(tests)) if tests else None,
            "final": f["mejor"] if f else None, "intentos_final": f["intentos"] if f else 0,
            "resultado": "Pendiente" if e["aprobado"] is None else "Aprobado" if e["aprobado"] else "Reprobado",
            "minutos": round(curso.segundos_uso(c, i["id"]) / 60), "ultimo_acceso": time.strftime("%Y-%m-%d %H:%M", time.localtime(u["ultimo_acceso"])) if u["ultimo_acceso"] else "",
            "inscripciones": c.execute("SELECT count(*) FROM inscripciones WHERE usuario_id=?", (u["id"],)).fetchone()[0],
            "pide_enlace": bool(c.execute("SELECT 1 FROM solicitudes WHERE usuario_id=?", (u["id"],)).fetchone())}


def listar(c, buscar="", estado="todos", resultado="todos", desde="", hasta="", orden="usuario") -> list[dict]:
    """Fechas: inscripciones cuyo período de curso coincide, aunque sea en parte, con el rango."""
    r = []
    for u in c.execute("SELECT * FROM usuarios WHERE rol='alumno' AND usuario LIKE ? ESCAPE '\\' ORDER BY usuario",
                       ("%" + buscar.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",)).fetchall():
        if estado != "todos" and (estado == "activo") != bool(u["activo"]):
            continue
        i = c.execute("SELECT * FROM inscripciones WHERE usuario_id=? AND (?='' OR termino>=?) AND (?='' OR inicio<=?) ORDER BY id DESC LIMIT 1",
                      (u["id"], desde, desde, hasta, hasta)).fetchone()
        if i:
            f = fila(c, u, i)
            if resultado == "todos" or f["resultado"].lower() == resultado:
                r.append(f)
    claves = {"tiempo": lambda f: -f["minutos"], "avance": lambda f: -f["avance"], "exito": lambda f: -(f["exito"] or -1), "final": lambda f: -(f["final"] if f["final"] is not None else -1)}
    return sorted(r, key=claves[orden]) if orden in claves else r


def detalle(c, u) -> dict:
    hist = []
    for i in c.execute("SELECT * FROM inscripciones WHERE usuario_id=? ORDER BY id DESC", (u["id"],)).fetchall():
        e = curso.estado(c, i["id"])
        hist.append({**{k: v for k, v in fila(c, u, i).items() if k not in ("id", "correo")},
                     "capsulas": [{"numero": k["numero"], "titulo": k["titulo"], "visto": k["visto"], "terminado": k["video_terminado"], **(k["test"] or {"intentos": 0, "primero": None, "mejor": None, "ultimo": None})}
                                  for m in e["modulos"] for k in m["capsulas"]], "temas": curso.resultados(c, i["id"])["modulos"]})
    return {"id": u["id"], "usuario": u["usuario"], "correo": u["correo"], "activo": bool(u["activo"]), "historial": hist}


def excel(filas: list[dict], filtros: str) -> bytes:
    import xlsxwriter
    b = io.BytesIO()
    w = xlsxwriter.Workbook(b, {"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False})
    h = w.add_worksheet("Estadísticas")
    cab = w.add_format({"bold": True, "bg_color": "#1F6F78", "font_color": "#FFFFFF", "border": 1, "text_wrap": True, "valign": "vcenter"})
    h.write_string(0, 0, "Estadísticas del curso", w.add_format({"bold": True, "font_size": 14}))
    h.write_string(1, 0, f"Generado el {time.strftime('%Y-%m-%d %H:%M')}. {filtros} Aprobación: {AJUSTES['aprobacion']} %.")
    for x, (k, t) in enumerate(COLUMNAS):
        h.write_string(3, x, t, cab)
        for y, f in enumerate(filas, 4):
            v = f[k]
            if v is None or v == "":
                h.write_blank(y, x, None)
            elif isinstance(v, (int, float)):
                h.write_number(y, x, v)
            else:
                h.write_string(y, x, str(v))
        h.set_column(x, x, max([len(t) * 0.8, 9] + [len(str(f[k] or "")) + 2 for f in filas]))
    h.freeze_panes(4, 1)
    h.autofilter(3, 0, 3 + max(1, len(filas)), len(COLUMNAS) - 1)
    w.close()
    return b.getvalue()
