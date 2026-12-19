# -*- coding: utf-8 -*-
"""Auxiliar: imprime los titulares recopilados para que la IA los edite."""
import json, sys

# Consola Windows: evitar errores con acentos
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

with open("semanario/datos/bruto.json", encoding="utf-8") as f:
    d = json.load(f)

print("%s titulares | generado: %s" % (d["total"], d["generado"]))
if d.get("errores"):
    print("Fuentes con fallo:", ", ".join(e["fuente"] for e in d["errores"]))

limite = int(sys.argv[1]) if len(sys.argv) > 1 else 50
filtro = sys.argv[2] if len(sys.argv) > 2 else None
for i, t in enumerate(d["titulares"][:limite]):
    if filtro and filtro.lower() not in t["seccion"].lower():
        continue
    print("\n%d. [%s] %s" % (i + 1, t["seccion"], t["titulo"]))
    print("   %s | %s | %s" % (t["fuente"], t["fecha"], t["enlace"]))
    if t.get("resumen"):
        print("   %s" % t["resumen"][:220])
