"""Envío de correos. Sin servidor configurado no falla: informa que no se envió."""
from __future__ import annotations
import logging, os, smtplib, ssl
from email.message import EmailMessage
from llmav.util import RAIZ
from .base import AJUSTES


def configurado() -> bool:
    return bool(AJUSTES["correo"]["servidor"] and AJUSTES["correo"]["remitente"])


def _clave() -> str:
    f = RAIZ / "datos" / "correo.clave"
    return os.environ.get("LLM_CORREO_CLAVE") or (f.read_text().strip() if f.exists() else "")


def enviar(destino: str, asunto: str, texto: str) -> bool:
    k = AJUSTES["correo"]
    if not configurado():
        return False
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = k["remitente"], destino, asunto
    m.set_content(texto)
    try:
        seguro = ssl.create_default_context()
        if int(k["puerto"]) == 465:
            s = smtplib.SMTP_SSL(k["servidor"], 465, timeout=15, context=seguro)
        else:
            s = smtplib.SMTP(k["servidor"], int(k["puerto"]), timeout=15)
            s.starttls(context=seguro)
        with s:
            if k["usuario"]:
                s.login(k["usuario"], _clave())
            s.send_message(m)
        return True
    except (OSError, smtplib.SMTPException) as e:
        logging.getLogger("llmweb").error("No se pudo enviar el correo: %s", type(e).__name__)
        return False
