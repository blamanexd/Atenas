# -*- coding: utf-8 -*-
"""Auxiliar de edicion: inyecta las URLs de imagen en editorial.json
según el enlace de cada noticia (busca en datos/bruto.json)."""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.path.dirname(os.path.abspath(__file__))
BRUTO = os.path.join(BASE, "datos", "bruto.json")
EDICION = os.path.join(BASE, "datos", "editorial.json")

with open(BRUTO, encoding="utf-8") as f:
    bruto = json.load(f)
with open(EDICION, encoding="utf-8") as f:
    ed = json.load(f)

# índice por coincidencia parcial del enlace
imagenes = {}
for t in bruto["titulares"]:
    if t.get("imagen"):
        imagenes[t["enlace"]] = t["imagen"].replace("&#038;", "&").replace("&amp;", "&")

def buscar_imagen(url):
    if url in imagenes:
        return imagenes[url]
    for k, v in imagenes.items():
        if k.split("?")[0][:80] == url.split("?")[0][:80]:
            return v
        # coincidencia por slug final
        if k.rsplit("/", 1)[-1].split("?")[0][:60] == url.rsplit("/", 1)[-1].split("?")[0][:60]:
            return v
    return ""

n = 0
for bloque in [ed.get("destacados", [])] + [s.get("noticias", []) for s in ed.get("secciones", [])]:
    for nota in bloque:
        if not nota.get("imagen"):
            img = buscar_imagen(nota.get("url", ""))
            if img:
                nota["imagen"] = img
                n += 1

with open(EDICION, "w", encoding="utf-8") as f:
    json.dump(ed, f, ensure_ascii=False, indent=2)

total = sum(1 for b in [ed.get("destacados", [])] + [s.get("noticias", []) for s in ed.get("secciones", [])] for _ in b)
print("Imagenes inyectadas: %d (quedan %d noticias sin imagen)" % (n, total - n))
