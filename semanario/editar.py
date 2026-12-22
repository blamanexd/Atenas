# -*- coding: utf-8 -*-
"""
REDACTOR AUTOMATICO DEL SEMANARIO (nube)
Toma los titulares de datos/bruto.json, los envia a la IA (Gemini) y
guarda la edicion redactada en español en datos/editorial.json.

Requiere la variable de entorno GEMINI_API_KEY (secreto de GitHub Actions).

Uso:  python editar.py
Si falla la IA, genera una edicion de respaldo con los titulares tal cual.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.path.dirname(os.path.abspath(__file__))
BRUTO = os.path.join(BASE, "datos", "bruto.json")
EDICION = os.path.join(BASE, "datos", "editorial.json")

# Colombia no aplica horario de verano: UTC-5 fijo
TZ_BOGOTA = timezone(timedelta(hours=-5))

MODELOS = [os.environ.get("GEMINI_MODEL", ""), "gemini-2.5-flash", "gemini-2.0-flash"]
URL_BASE = ("https://generativelanguage.googleapis.com/v1beta/models/"
            "%s:generateContent?key=%s")
URL_LISTA = ("https://generativelanguage.googleapis.com/v1beta/models"
             "?key=%s&pageSize=200")

SECCIONES = ["Tecnología e IA", "Datos y analítica", "Ciencia", "Mercados y finanzas"]
ICONOS = {"Tecnología e IA": "\U0001f916",
          "Datos y analítica": "\U0001f4ca",
          "Ciencia": "\U0001f52c",
          "Mercados y finanzas": "\U0001f4b0"}

PLANTILLA_SALIDA = {
    "titulo": "ATENAS",
    "bajada": "La ciudad de la sabiduría",
    "numero": "0",
    "destacados": [],
    "secciones": [],
    "cierre": "",
}


def fecha_hoy():
    """(texto AAAA-MM-DD, numero de edición) en hora de Bogotá."""
    hoy = datetime.now(TZ_BOGOTA)
    return hoy.strftime("%Y-%m-%d"), str(hoy.timetuple().tm_yday)


def armar_bloque(items, hoy):
    lineas = []
    for i, it in enumerate(items, 1):
        lineas.append(
            "%d) [%s] %s\n    Fuente: %s | Fecha: %s\n    Enlace: %s\n    Resumen: %s\n    Imagen: %s"
            % (i, it.get("seccion", "?"), it.get("titulo", ""),
               it.get("fuente", ""), it.get("fecha", "?"),
               it.get("enlace", ""), (it.get("resumen", "") or "")[:300],
               it.get("imagen", "(sin imagen)")))
    return "\n".join(lineas)


def listar_modelos(clave):
    """Pregunta a la API qué modelos existen hoy (los nombres cambian)."""
    req = urllib.request.Request(URL_LISTA % clave,
                                 headers={"User-Agent": "semanario/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            datos = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        cuerpo = ""
        try:
            cuerpo = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        print("  !! la API rechazo listar modelos: HTTP %s %s" % (e.code, cuerpo))
        return []
    except Exception as e:
        print("  !! no se pudo listar modelos: %s" % e)
        return []
    nombres = []
    for m in datos.get("models", []):
        if "generateContent" in m.get("supportedGenerationMethods", []):
            nombres.append(m.get("name", "").split("/")[-1])
    return nombres


def candidatos_modelo(clave):
    """Lista de modelos a probar, empezando por los más recientes."""
    descubiertos = listar_modelos(clave)
    if descubiertos:
        print("  modelos disponibles: %s" % ", ".join(sorted(descubiertos)[:15]))
    flash = sorted((m for m in descubiertos if "flash" in m), reverse=True)
    otros = sorted((m for m in descubiertos if "flash" not in m), reverse=True)
    lista = []
    for m in [os.environ.get("GEMINI_MODEL", "").strip()] + flash + otros + MODELOS:
        if m and m not in lista:
            lista.append(m)
    return lista


def pedir_a_ia(clave, prompt, fecha_txt):
    errores = []
    for modelo in candidatos_modelo(clave)[:8]:
        cuerpo = json.dumps({
            "systemInstruction": {
                "parts": [{"text": (
                    "Eres el editor de un periódico en español llamado ATENAS. "
                    "Escribe SIEMPRE en español. Nunca respondas en inglés. "
                    "Si las fuentes están en inglés, traduce y redacta en español natural."
                )}]
            },
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 8192,
                "responseMimeType": "application/json",
            },
        }, ensure_ascii=False).encode("utf-8")
        url = URL_BASE % (modelo, clave)
        req = urllib.request.Request(
            url, data=cuerpo,
            headers={"Content-Type": "application/json", "User-Agent": "semanario/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                datos = json.loads(resp.read().decode("utf-8"))
            texto = datos["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(texto), modelo
        except urllib.error.HTTPError as e:
            detalle = ""
            try:
                detalle = e.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            errores.append("%s -> HTTP %s %s" % (modelo, e.code, detalle))
            print("  !! fallo con %s: HTTP %s %s" % (modelo, e.code, detalle))
        except (urllib.error.URLError, KeyError, IndexError,
                json.JSONDecodeError, ValueError) as e:
            errores.append("%s -> %s" % (modelo, e))
            print("  !! fallo con %s: %s" % (modelo, e))
    raise RuntimeError("Ningun modelo respondio: %s" % " | ".join(errores))


def parece_ingles(texto):
    """Heurística simple: ¿el texto parece estar mayormente en inglés?"""
    palabras = (" " + " ".join(str(texto or "").lower().split()) + " ")
    marcas = [" the ", " and ", " with ", " from ", " that ", " this ", " your ",
              " has ", " have ", " will ", " its ", " into ", " after ", " over ",
              " new ", " says ", " how ", " why ", " what ", " could ", " may ",
              " for ", " but ", " not ", " are ", " was ", " were ", " been ",
              " their ", " our ", " more ", " than ", " can ", " also ", " using "]
    golpes = sum(1 for m in marcas if m in palabras)
    letras = len([c for c in palabras if c.isalpha()])
    # Inglés típico: varias palabras funcionales inglesas en un texto con contenido.
    return golpes >= 2 and letras > 30


def texto_edicion(ed):
    partes = [ed.get("cierre", "")]
    for n in (ed.get("destacados") or []):
        partes += [n.get("titulo", ""), n.get("resumen", ""), n.get("por_que", "")]
    for s in (ed.get("secciones") or []):
        for n in (s.get("noticias") or []):
            partes += [n.get("titulo", ""), n.get("resumen", ""), n.get("por_que", "")]
    return " ".join(partes)


def edicion_en_ingles(ed):
    """True si la edición salió mayormente en inglés."""
    texto = texto_edicion(ed)
    # Muestra por noticia: si la mayoría de noticias suena a inglés, es inglés.
    total = 0
    en = 0
    for n in (ed.get("destacados") or []):
        total += 1
        if parece_ingles(" ".join([n.get("titulo", ""), n.get("resumen", "")])):
            en += 1
    for s in (ed.get("secciones") or []):
        for n in (s.get("noticias") or []):
            total += 1
            if parece_ingles(" ".join([n.get("titulo", ""), n.get("resumen", "")])):
                en += 1
    return total > 0 and (en >= max(3, total // 2) or parece_ingles(texto))


def forzar_espanol(clave, ed, fecha_txt):
    """Si la IA respondió en inglés, pide una traducción fiel al español."""
    prompt = (
        "El siguiente JSON es una edición de periódico pero está en INGLÉS. "
        "Devuélvelo con EXACTAMENTE la misma estructura y los mismos valores de "
        "url, fuente, fecha e imagen (cópialos sin tocar). "
        "Traduce y redacta en ESPAÑOL natural: titulo, resumen, por_que y cierre. "
        "No inventes datos. Responde SOLO el JSON.\n\n"
        + json.dumps(ed, ensure_ascii=False)
    )
    try:
        corregida, modelo = pedir_a_ia(clave, prompt, fecha_txt)
        corregida = validar(corregida)
        if not edicion_en_ingles(corregida):
            print("  -> edición traducida al español con %s" % modelo)
            return corregida
        print("  !! la traducción siguió en inglés con %s" % modelo)
    except Exception as e:
        print("  !! no se pudo traducir al español: %s" % e)
    return ed


def validar(ed):
    """Rellena campos faltantes y garantiza la estructura minima."""
    salida = dict(PLANTILLA_SALIDA)
    salida.update({k: v for k, v in ed.items() if k in PLANTILLA_SALIDA})
    salida["destacados"] = [n for n in (salida.get("destacados") or []) if n.get("titulo")][:3]
    for s in (salida.get("secciones") or []):
        if not s.get("nombre"):
            continue
        s["noticias"] = [n for n in (s.get("noticias") or []) if n.get("titulo")][:5]

    # Candado: una noticia no puede salir dos veces (ni en destacados y
    # secciones a la vez) aunque la IA lo intente. Se conserva la 1a aparicion.
    vistos = set()

    def sin_repetir(lista):
        limpias = []
        for n in lista:
            enlace = (n.get("url") or "").strip().lower()
            clave = enlace or (n.get("titulo") or "").strip().lower()
            if clave in vistos:
                continue
            vistos.add(clave)
            limpias.append(n)
        return limpias

    salida["destacados"] = sin_repetir(salida["destacados"])
    for s in (salida.get("secciones") or []):
        s["noticias"] = sin_repetir(s["noticias"])

    salida["secciones"] = [s for s in (salida.get("secciones") or [])
                           if s.get("nombre") and s.get("noticias")]
    return salida


def respaldo_automatico(items, hoy):
    """Si la IA no responde: edicion mecanica con los titulares tal cual."""
    print("  -> IA no disponible: edicion de respaldo (sin redaccion)")
    por_seccion = {}
    for it in items:
        por_seccion.setdefault(it.get("seccion", ""), []).append(it)

    secciones = []
    for nombre in SECCIONES:
        lista = por_seccion.get(nombre, [])[:3]
        if not lista:
            continue
        secciones.append({
            "nombre": nombre,
            "icono": ICONOS.get(nombre, "\u2766"),
            "noticias": [{
                "titulo": it["titulo"],
                "resumen": it.get("resumen", ""),
                "por_que": "Titular original de %s (edición automática, sin redacción)."
                           % it.get("fuente", ""),
                "url": it["enlace"],
                "fuente": it.get("fuente", ""),
                "fecha": it.get("fecha", ""),
                "imagen": it.get("imagen", ""),
            } for it in lista],
        })

    destacados = []
    for nombre in SECCIONES:
        if por_seccion.get(nombre):
            it = por_seccion[nombre][0]
            destacados.append({
                "titulo": it["titulo"],
                "resumen": it.get("resumen", ""),
                "por_que": "Titular original de %s." % it.get("fuente", ""),
                "url": it["enlace"],
                "fuente": it.get("fuente", ""),
                "fecha": it.get("fecha", ""),
                "imagen": it.get("imagen", ""),
            })
        if len(destacados) == 2:
            break

    salida = dict(PLANTILLA_SALIDA)
    salida["destacados"] = destacados
    salida["secciones"] = secciones
    salida["cierre"] = ("Edición compuesta automáticamente sin redacción editorial "
                        "porque la IA no respondió esta noche.")
    salida["bajada"] = "Tecnología, datos, ciencia y mercados · edición automática"
    return salida


def inyectar_imagenes(ed, items):
    """Copia la imagen de bruto.json segun el enlace de cada noticia."""
    por_url = {}
    for it in items:
        if it.get("imagen"):
            por_url[it["enlace"]] = it["imagen"]
    n = 0
    bloques = [ed.get("destacados", [])] + [s.get("noticias", []) for s in ed.get("secciones", [])]
    for bloque in bloques:
        for nota in bloque:
            if nota.get("imagen"):
                continue
            url = nota.get("url", "")
            img = por_url.get(url, "")
            if not img:
                for k, v in por_url.items():
                    if k.rsplit("/", 1)[-1][:60] == url.rsplit("/", 1)[-1][:60]:
                        img = v
                        break
            if img:
                nota["imagen"] = img
                n += 1
    return n


def main():
    if not os.path.exists(BRUTO):
        print("Falta datos/bruto.json — primero ejecuta recolectar.py")
        sys.exit(1)

    with open(BRUTO, encoding="utf-8") as f:
        bruto = json.load(f)
    items = bruto.get("titulares", [])
    if not items:
        print("No hay titulares — nada que redactar.")
        sys.exit(1)

    hoy, numero = fecha_hoy()
    print("Redactando edicion del %s con %d titulares..." % (hoy, len(items)))
    recientes = bruto.get("recientes", [])

    clave = os.environ.get("GEMINI_API_KEY", "").strip()
    ed = None
    if clave:
        prompt = construir_prompt(items, hoy, numero, recientes)
        try:
            ed, modelo = pedir_a_ia(clave, prompt, hoy)
            print("  -> IA OK con modelo %s" % modelo)
        except Exception as e:
            print("  !! IA fallo: %s" % e)
    else:
        print("  !! No hay GEMINI_API_KEY definida")

    if not ed:
        ed = respaldo_automatico(items, hoy)
        ed = validar(ed)
        # Sin redacción la IA copió titulares en inglés: intentar traducirlos.
        if clave and edicion_en_ingles(ed):
            print("  !! respaldo en inglés: intentando traducir al español")
            ed = forzar_espanol(clave, ed, hoy)
    else:
        ed = validar(ed)
        if clave and edicion_en_ingles(ed):
            print("  !! la IA respondió en inglés: pidiendo versión en español")
            ed = forzar_espanol(clave, ed, hoy)
    ed["fecha"] = hoy
    ed["numero"] = numero
    ed["titulo"] = PLANTILLA_SALIDA["titulo"]       # el nombre no lo decide la IA
    ed["bajada"] = PLANTILLA_SALIDA["bajada"]

    n_img = inyectar_imagenes(ed, items)
    print("  imagenes enlazadas: %d" % n_img)

    os.makedirs(os.path.dirname(EDICION), exist_ok=True)
    with open(EDICION, "w", encoding="utf-8") as f:
        json.dump(ed, f, ensure_ascii=False, indent=2)

    total = sum(len(s.get("noticias", [])) for s in ed["secciones"])
    print("Edicion lista: %d destacados, %d secciones, %d noticias"
          % (len(ed["destacados"]), len(ed["secciones"]), total))


def construir_prompt(items, hoy, numero, recientes=None):
    bloque_recientes = ""
    if recientes:
        lineas = "\n".join(
            "- %s · %s" % (r.get("fecha", ""), r.get("titulo", "")) for r in recientes)
        bloque_recientes = """
YA PUBLICADO EN EDICIONES ANTERIORES (PROHIBIDO repetir):
%s
""" % lineas
    return """Eres el editor de "ATENAS", un periodico digital personal en ESPAÑOL.
Referencia: Atenas, la ciudad de la sabiduría. El lema fijo es "La ciudad de la sabiduría".
Prepara la edición del día %s (edición nº %s).

IDIOMA OBLIGATORIO: TODO el texto que redactes (titulos, resumen, por_que y cierre)
DEBE estar en español. Nunca escribas en inglés ni copies titulares en inglés: tradúcelos
y redáctalos en español natural. Solo se permiten en inglés nombres propios, siglas o
nombres de productos.

ESTRUCTURA EXACTA DE SALIDA (solo JSON, sin markdown, sin comentarios):
{
  "titulo": "ATENAS",
  "bajada": "La ciudad de la sabiduría",
  "numero": "%s",
  "destacados": [ <2 noticias> ],
  "secciones": [
    {"nombre": "Tecnología e IA", "icono": "\U0001f916", "noticias": [ <3 noticias> ]},
    {"nombre": "Datos y analítica", "icono": "\U0001f4ca", "noticias": [ <3 noticias> ]},
    {"nombre": "Ciencia", "icono": "\U0001f52c", "noticias": [ <3 noticias> ]},
    {"nombre": "Mercados y finanzas", "icono": "\U0001f4b0", "noticias": [ <3 noticias> ]}
  ],
  "cierre": "<1 o 2 frases con tu lectura como analista, en español>"
}
Cada noticia: {"titulo", "resumen", "por_que", "url", "fuente", "fecha", "imagen"}

REGLAS:
1. SOLO usa los titulares y enlaces de abajo. PROHIBIDO inventar noticias, URLs o imágenes.
2. Copia "url", "fuente", "fecha" e "imagen" EXACTAMENTE como vienen en la lista.
3. Redacta SIEMPRE en español: títulos cortos y directos de máximo 12 palabras, sin punto
   final y sin fórmulas repetidas; resumen de 2 o 3 frases, y "por_que" con UNA frase de
   contexto para un analista de datos (por qué importa). Aunque la fuente esté en inglés,
   tú escribes en español.
4. Selecciona lo más importante y descarta promociones, cupones y noticias triviales.
5. Los destacados son las 2 noticias más importantes (la primera es la principal).
6. Si una sección no tiene material útil, déjala con menos noticias; si no hay nada, elimínala.
7. No repitas la misma noticia en destacados y en secciones.
8. Copia EXACTAMENTE "titulo": "ATENAS" y "bajada": "La ciudad de la sabiduría".
   Son fijos: no los cambies ni los traduzcas.
9. NO repitas noticias de la lista "YA PUBLICADO": ni la misma historia con otro título.
   Busca ángulos nuevos y, si todo lo útil ya salió, escribe menos noticias.
10. FIDELIDAD: no agregues información que no esté en el titular o el resumen de la noticia
    original. Prohibido generalizar a "el mercado" lo que le pasó a una sola empresa,
    atribuir causas que la fuente no dice, o presentar como logro lo que la fuente
    describe como pendiente o posible (ej.: no digas "revoluciona la producción a
    gran escala" si aún falta desarrollarla). El "por qué importa" debe nacer de
    lo que la fuente realmente dice.
11. Si un titular de la lista "YA PUBLICADO" aparece en inglés, ignóralo como referencia
    de idioma: tu edición siempre va en español.
%s
TITULARES DEL DÍA:
%s
""" % (hoy, numero, numero, bloque_recientes, armar_bloque(items, hoy))


if __name__ == "__main__":
    main()
