# -*- coding: utf-8 -*-
"""
LIMPIEZA DEL ARCHIVO DEL SEMANARIO
Conserva las últimas EDICIONES ediciones en resumenes/ y borra las demás
(html + imágenes huérfanas) para que el repositorio no crezca sin límite.

Uso:  python limpiar.py [ediciones_a_conservar]
"""

import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.path.dirname(os.path.abspath(__file__))
PROYECTO = os.path.dirname(BASE)
RESUMENES = os.path.join(PROYECTO, "resumenes")
IMAGENES = os.path.join(RESUMENES, "imagenes")

EDICIONES = int(sys.argv[1]) if len(sys.argv) > 1 else 14


def main():
    if not os.path.isdir(RESUMENES):
        return

    htmls = sorted(
        (f for f in os.listdir(RESUMENES)
         if f.endswith(".html") and f != "index.html"),
        reverse=True)

    viejos = htmls[EDICIONES:]
    for f in viejos:
        os.remove(os.path.join(RESUMENES, f))
    if viejos:
        print("Ediciones retiradas del archivo: %d (quedan %d)"
              % (len(viejos), EDICIONES))

    # Imagenes que ya no usa ninguna edicion vigente
    if os.path.isdir(IMAGENES):
        usadas = set()
        for f in htmls[:EDICIONES]:
            ruta = os.path.join(RESUMENES, f)
            try:
                with open(ruta, encoding="utf-8") as fh:
                    usadas.update(re.findall(r"imagenes/([0-9a-f]+\.\w+)", fh.read()))
            except (OSError, UnicodeDecodeError):
                continue
        retiradas = 0
        for f in os.listdir(IMAGENES):
            if f not in usadas:
                try:
                    os.remove(os.path.join(IMAGENES, f))
                    retiradas += 1
                except OSError:
                    pass
        if retiradas:
            print("Fotos sin uso retiradas: %d (quedan %d)" % (retiradas, len(usadas)))


if __name__ == "__main__":
    main()
