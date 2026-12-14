# -*- coding: utf-8 -*-
"""
SINCRONIZACION DEL ARCHIVO

El robot publica la edicion del dia en la rama "edicion": el sitio tiene
ediciones que la copia local no tiene. Si no se recuperan antes de volver
a publicar, la edicion nueva reemplaza la rama y las anteriores se pierden.

Este paso trae del sitio las ediciones que falten (html + sus fotos).

Uso:  python sincronizar.py
"""

import os
import re
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
PROYECTO = os.path.dirname(BASE)
RESUMENES = os.path.join(PROYECTO, "resumenes")
IMAGENES = os.path.join(RESUMENES, "imagenes")

SITIO = "https://blamanexd.github.io/Atenas"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Semanal/1.0"
TIMEOUT = 20
CONSERVAR = 20   # margen sobre las 14 que guarda limpiar.py


def obtener(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def guardar(url, ruta):
    """Descarga url en ruta si aun no existe. Devuelve True si la trajo."""
    if os.path.exists(ruta) and os.path.getsize(ruta) > 0:
        return False
    datos = obtener(url)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(datos)
    return True


def main():
    try:
        indice = obtener(SITIO + "/resumenes/index.html").decode("utf-8", "replace")
    except Exception as e:
        print("  !! no se pudo leer el indice del sitio: %s" % e)
        return

    fechas = sorted(
        set(re.findall(r'href="(\d{4}-\d{2}-\d{2})\.html"', indice)),
        reverse=True,
    )[:CONSERVAR]

    nuevas = 0
    fotos = 0
    for fecha in fechas:
        ruta = os.path.join(RESUMENES, fecha + ".html")
        try:
            if guardar(SITIO + "/resumenes/%s.html" % fecha, ruta):
                nuevas += 1
            with open(ruta, encoding="utf-8") as f:
                html = f.read()
        except Exception as e:
            print("  !! edicion %s: %s" % (fecha, e))
            continue
        for img in set(re.findall(r"imagenes/([0-9a-f]+\.\w+)", html)):
            try:
                if guardar(SITIO + "/resumenes/imagenes/" + img, os.path.join(IMAGENES, img)):
                    fotos += 1
            except Exception as e:
                print("  !! foto %s: %s" % (img, e))

    print("Archivo sincronizado: %d ediciones recuperadas, %d fotos recuperadas"
          % (nuevas, fotos))


if __name__ == "__main__":
    main()
