# -*- coding: utf-8 -*-
"""Complemento: agrega imágenes que no venían en el feed (og:image manual)."""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.path.dirname(os.path.abspath(__file__))
EDICION = os.path.join(BASE, "datos", "editorial.json")

EXTRAS = {
    "ai-financing-fears": "https://image.cnbcfm.com/api/v1/image/108564761-17964039532026-12-04t170423z_1656476398_rc211pawx7g6_rtrmadp_0.jpeg?v=1796404000",
    "261202080914": "https://www.sciencedaily.com/images/1920/nuclear-fusion-reactor-tokamak-heated-plasma.webp",
    "c95y1ez21rmjo": "https://ichef.bbci.co.uk/ace/branded_weather/1200/cpsprodpb/7603/live/b25a8f20-f401-11f1-a443-271e54337b63.png",
    "261202080923": "https://www.sciencedaily.com/images/1920/brain-cancer-tumor-blood-vessels.webp",
    "goolsbee-worries": "https://image.cnbcfm.com/api/v1/image/108269130-1771945561289-gettyimages-2262828778-nabe_022426_johnson_011.jpeg?v=1771945600",
    "netflix-outbids": "https://image.cnbcfm.com/api/v1/image/108341178-1785255008935-gettyimages-2286953242-2s2a7638_7liqjs1f.jpeg?v=1785255000",
}

with open(EDICION, encoding="utf-8") as f:
    ed = json.load(f)

n = 0
for bloque in [ed.get("destacados", [])] + [s.get("noticias", []) for s in ed.get("secciones", [])]:
    for nota in bloque:
        if not nota.get("imagen"):
            for clave, img in EXTRAS.items():
                if clave in nota.get("url", ""):
                    nota["imagen"] = img
                    n += 1
                    break

with open(EDICION, "w", encoding="utf-8") as f:
    json.dump(ed, f, ensure_ascii=False, indent=2)

print("Extras inyectadas: %d" % n)
