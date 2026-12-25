"""PPTX -> PDF -> PNG con LibreOffice en un contenedor sin red ni privilegios."""
from __future__ import annotations
import shutil, tempfile
from pathlib import Path
from .util import RAIZ, ErrorProduccion, ejecutar

IMAGEN = "localhost/curso-render:2"


def renderizar(pptx: Path, destino: Path, ancho=1920) -> list[Path]:
    alto = ancho * 9 // 16
    base = RAIZ / "trabajo"
    base.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as t:
        t = Path(t)
        shutil.copy(pptx, t / "e.pptx")
        orden = ("mkdir -p /root/.fonts && cp /fuentes/* /root/.fonts/ && fc-cache -f && cd /t && "
                 "soffice --headless --convert-to pdf e.pptx >/dev/null 2>&1 && pdffonts e.pdf > fuentes.txt && "
                 f"pdftoppm -png -scale-to-x {ancho} -scale-to-y {alto} e.pdf p")
        ejecutar(["podman", "run", "--rm", "--network", "none", "--memory", "3g", "-v", f"{t}:/t:Z",
                  "-v", f"{RAIZ / 'recursos/fuentes'}:/fuentes:ro,z", IMAGEN, "sh", "-c", orden], 180)
        usadas = (t / "fuentes.txt").read_text()
        if "Montserrat" not in usadas and "OpenSans" not in usadas:
            raise ErrorProduccion("El render sustituyó las tipografías de la identidad")
        destino.mkdir(parents=True, exist_ok=True)
        salida = []
        for i, p in enumerate(sorted(t.glob("p-*.png")), 1):
            salida.append(Path(shutil.move(p, destino / f"{i:02d}.png")))
        if not salida:
            raise ErrorProduccion("LibreOffice no produjo imágenes")
        return salida
