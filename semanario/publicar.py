# -*- coding: utf-8 -*-
"""
PUBLICADOR DEL SEMANARIO
Toma la edicion preparada (datos/editorial.json) y genera el periodico
visual en HTML con estilo de periodico antiguo dentro de resumenes/.

Diseño: papel envejecido, retícula de periodico, columnas de texto,
consultas de contenedor (adaptan la tarjeta a su ancho) y fotos
descargadas localmente para que la edición funcione sin internet.

Uso:  python publicar.py
"""

import hashlib
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
PROYECTO = os.path.dirname(BASE)
ENTRADA = os.path.join(BASE, "datos", "editorial.json")
SALIDA_DIR = os.path.join(PROYECTO, "resumenes")
IMAGENES_DIR = os.path.join(SALIDA_DIR, "imagenes")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Semanal/1.0"

ROMANOS = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
VERSION = "1.0"  # version publica de Atenas (se muestra en el pie de cada edicion)


# ------------------------------------------------------------------ utilidades
def esc(texto):
    """Escape basico para HTML."""
    return (str(texto or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;"))


RE_EMOJI = re.compile("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200D]+")


def sin_emojis(texto):
    """Quita emojis y símbolos decorativos de titulares y nombres de sección
    (el periódico va en serio, sin adornos de colores)."""
    limpio = RE_EMOJI.sub("", str(texto or ""))
    return re.sub(r"\s+", " ", limpio).strip()


def url_segura(u):
    """Solo permite enlaces http(s), anclas y rutas relativas locales.
    Bloquea javascript:, data: y otros esquemas: si un titular o una
    fuente vinieran manipulados, el enlace queda anulado."""
    u = str(u or "").strip()
    if u.startswith("//"):
        return "https:" + u
    bajo = u.lower()
    if bajo.startswith(("http://", "https://", "#", "/")):
        return u
    if ":" not in u.split("/")[0]:
        return u
    return "#"


def descargar_imagenes(noticias):
    """Descarga las fotos a resumenes/imagenes/ para que el periodico
    funcione siempre (sin depender de sitios externos)."""
    os.makedirs(IMAGENES_DIR, exist_ok=True)
    vistos = {}
    ok = 0
    for n in noticias:
        url = n.get("imagen", "")
        if not url:
            n["imagen_local"] = ""
            continue
        if url in vistos:
            n["imagen_local"] = vistos[url]
            continue
        try:
            bajo = url.split("?")[0].lower()
            ext = ".jpg"
            for e in (".png", ".webp", ".gif"):
                if bajo.endswith(e):
                    ext = e
            nombre = hashlib.md5(url.encode()).hexdigest()[:16] + ext
            ruta = os.path.join(IMAGENES_DIR, nombre)
            if not os.path.exists(ruta) or os.path.getsize(ruta) < 800:
                p = urllib.parse.urlparse(n.get("enlace", ""))
                referer = "%s://%s" % (p.scheme, p.netloc) if p.netloc else ""
                encabezados = {"User-Agent": UA}
                if referer:
                    encabezados["Referer"] = referer
                req = urllib.request.Request(url, headers=encabezados)
                datos = urllib.request.urlopen(req, timeout=20).read()
                if len(datos) < 800:
                    raise ValueError("imagen demasiado pequena")
                es_foto = (datos[:3] == b"\xff\xd8\xff"                                # JPEG
                           or datos[:4] == b"\x89PNG"                                 # PNG
                           or datos[:4] == b"GIF8"                                    # GIF
                           or (datos[:4] == b"RIFF" and datos[8:12] == b"WEBP"))       # WebP
                if not es_foto:
                    raise ValueError("el contenido no es una imagen valida")
                with open(ruta, "wb") as f:
                    f.write(datos)
            n["imagen_local"] = "imagenes/" + nombre
            vistos[url] = n["imagen_local"]
            ok += 1
        except Exception:
            n["imagen_local"] = ""   # se usara el ornamento
    return ok


# ------------------------------------------------------------------- fragmentos
def bloque_imagen(n, eager=False):
    """Foto vintage de la noticia o ornamento tipografico si no hay."""
    img = n.get("imagen_local", "") or n.get("imagen", "")
    if img:
        cap = ""
        if n.get("fuente"):
            cap = '<figcaption>Foto: %s</figcaption>' % esc(n["fuente"])
        prio = ' loading="eager" fetchpriority="high"' if eager else ' loading="lazy"'
        return ('<figure class="foto"><img src="%s" alt="%s"%s>%s</figure>'
                % (esc(url_segura(img)), esc(sin_emojis(n["titulo"])), prio, cap))
    return ('<div class="ornamento" aria-hidden="true">'
            '<span class="grieta"></span>❦<span class="grieta"></span></div>')


def tarjeta_noticia(n, clase=""):
    """Una noticia como region de tarjeta: foto, titular, resumen,
    nota 'por que importa' y pie con la fuente (todos hijos directos)."""
    clase = ("noticia " + clase).strip()
    tiene_foto = bool(n.get("imagen_local") or n.get("imagen"))
    if tiene_foto:
        clase += " has-foto"
    porque = ""
    if n.get("por_que"):
        porque = ('<p class="porque"><span class="etiqueta">Por qué importa</span>%s</p>'
                  % esc(n["por_que"]))
    fecha = ('<span class="fecha">%s</span>' % esc(n["fecha"])) if n.get("fecha") else ""
    return """
      <article class="%s">
        %s
        <h3><a href="%s" target="_blank" rel="noopener">%s</a></h3>
        <p class="resumen">%s</p>
        %s
        <footer class="fuente">%s · <a href="%s" target="_blank" rel="noopener">Ver fuente ↗</a>%s</footer>
      </article>""" % (clase, bloque_imagen(n), esc(url_segura(n["url"])), esc(sin_emojis(n["titulo"])),
                       esc(n.get("resumen", "")), porque,
                       esc(n.get("fuente", "")), esc(url_segura(n["url"])), fecha)


def caja_rail(titulo, cuerpo, clase=""):
    return ('<div class="caja %s"><h3>%s</h3>%s</div>' % (clase, esc(titulo), cuerpo))


def construir_rail(ed, todas):
    """Barra lateral: cifras de la edición, fuentes y notas de cabecera."""
    fuentes = {}
    fotos = 0
    for n in todas:
        f = n.get("fuente", "—")
        fuentes[f] = fuentes.get(f, 0) + 1
        if n.get("imagen_local") or n.get("imagen"):
            fotos += 1

    cifras = ("<ul class='lista-cifras'>"
              "<li><strong>%d</strong><span>noticias</span></li>"
              "<li><strong>%d</strong><span>fuentes</span></li>"
              "<li><strong>%d</strong><span>fotografías</span></li>"
              "</ul>" % (len(todas), len(fuentes), fotos))

    items = "".join(
        "<li><span>%s</span><b>%d</b></li>" % (esc(f), c)
        for f, c in sorted(fuentes.items(), key=lambda x: -x[1]))
    lista_fuentes = "<ul class='lista-fuentes'>%s</ul>" % items

    return ('<aside class="rail">'
            + caja_rail("En cifras", cifras, "cifras")
            + caja_rail("Fuentes de la edición", lista_fuentes, "fuentes")
            + "</aside>")


# ------------------------------------------------------------------------ main
def main():
    if not os.path.exists(ENTRADA):
        print("Falta datos/editorial.json — primero prepara la edicion.")
        return

    with open(ENTRADA, encoding="utf-8") as f:
        ed = json.load(f)

    fecha_txt = ed.get("fecha", datetime.now().strftime("%Y-%m-%d"))
    try:
        dt = datetime.strptime(fecha_txt, "%Y-%m-%d")
        meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
                 "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
        dias = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
        fecha_larga = "%s, %d de %s de %d" % (dias[dt.weekday()], dt.day,
                                              meses[dt.month - 1], dt.year)
    except ValueError:
        fecha_larga = fecha_txt

    destacados = ed.get("destacados", [])
    secciones = ed.get("secciones", [])
    todas = list(destacados) + [n for s in secciones for n in s.get("noticias", [])]
    bajadas = descargar_imagenes(todas)
    print("Fotos guardadas localmente: %d/%d" % (bajadas, len(todas)))

    # --- Portada -------------------------------------------------------
    principal = tarjeta_noticia(destacados[0], "destacada") if destacados else ""
    secundarias = "\n".join(tarjeta_noticia(n, "nota") for n in destacados[1:3])

    # --- Sumario (indice con enlaces a cada seccion) --------------------
    items_sumario = []
    for i, s in enumerate(secciones, 1):
        num = ROMANOS[i - 1] if i <= len(ROMANOS) else str(i)
        items_sumario.append(
            '<a href="#seccion-%d"><span class="num">%s</span>%s</a>'
            % (i, num, esc(sin_emojis(s["nombre"]))))
    sumario = '<nav class="sumario" aria-label="Sumario de la edición">%s</nav>' % "".join(items_sumario)

    # --- Secciones ------------------------------------------------------
    bloques_seccion = []
    for i, s in enumerate(secciones, 1):
        num = ROMANOS[i - 1] if i <= len(ROMANOS) else str(i)
        noticias = "\n".join(tarjeta_noticia(n) for n in s.get("noticias", []))
        contador = "%d noticias" % len(s.get("noticias", []))
        bloques_seccion.append("""
    <section class="seccion" id="seccion-%d">
      <h2 class="tit-seccion">
        <span class="lado"></span>
        <span class="rotulo"><span class="num">%s</span> %s
        <span class="cuenta">%s</span></span>
        <span class="lado"></span>
      </h2>
      <div class="rejilla">%s</div>
    </section>""" % (i, num, esc(sin_emojis(s["nombre"])), contador, noticias))
    secciones_html = "\n".join(bloques_seccion)

    # --- Cierre del editor ---------------------------------------------
    cierre = ""
    if ed.get("cierre"):
        cierre = """
    <section class="cierre">
      <h2>✎ El cierre del editor</h2>
      <p class="mano">%s</p>
      <p class="firma">— El Editor</p>
    </section>""" % esc(ed["cierre"])

    rail = construir_rail(ed, todas)

    # --- Composición: se reemplazan tokens @@...@@ (evita choques con %)
    html = PLANTILLA
    reemplazos = {
        "TITULO": esc(ed.get("titulo", "Atenas")),
        "VERSION": VERSION,
        "BAJADA": esc(ed.get("bajada", "La ciudad de la sabiduría")),
        "FECHA_TXT": esc(fecha_txt),
        "FECHA_LARGA": esc(fecha_larga),
        "NUMERO": esc(ed.get("numero", fecha_txt)),
        "SUMARIO": sumario,
        "PRINCIPAL": principal,
        "SECUNDARIAS": secundarias,
        "SECCIONES": secciones_html,
        "RAIL": rail,
        "CIERRE": cierre,
        # GitHub corre en UTC (12:00 UTC = 7:00 AM en Colombia). Mostrar la
        # hora de Medellín evita que la edición parezca publicada "en el futuro".
        "GENERADO": datetime.now(timezone(timedelta(hours=-5))).strftime("%d/%m/%Y %H:%M"),
        "TOTAL": str(len(todas)),
    }
    for clave, valor in reemplazos.items():
        html = html.replace("@@" + clave + "@@", valor)

    os.makedirs(SALIDA_DIR, exist_ok=True)
    salida = os.path.join(SALIDA_DIR, "%s.html" % fecha_txt)
    with open(salida, "w", encoding="utf-8") as f:
        f.write(html)

    publicar_indices(fecha_txt)
    print("Periodico publicado: %s" % salida)


def publicar_indices(fecha_txt):
    """Escribe resumenes/index.html (archivo de ediciones) y un index.html
    en la raiz que redirige a la ultima edicion (lo que abre el celular)."""
    ediciones = sorted(
        (f[:-5] for f in os.listdir(SALIDA_DIR)
         if f.endswith(".html") and f != "index.html"),
        reverse=True)
    if not ediciones:
        return

    filas = "\n".join(
        '<li><a href="%s.html">%s</a></li>' % (e, e) for e in ediciones)
    indice = INDICE_TEMPLATE.replace("@@FILAS@@", filas).replace(
        "@@ULTIMA@@", ediciones[0])
    with open(os.path.join(SALIDA_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(indice)

    # El celular puede tener guardada la portada de ayer en su caché. En vez
    # de un refresco fijo, se calcula la fecha de hoy (Colombia, UTC-5) y se
    # comprueba si esa edición ya existe; el suficiente "?v=" fuerza una
    # descarga nueva incluso si el teléfono tenía la página guardada.
    raiz = ('<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
            '<title>Atenas</title>'
            '<link rel="icon" href="favicon.ico" sizes="any">'
            '<link rel="icon" type="image/png" href="iconos/atenas-192.png" sizes="192x192">'
            '<link rel="apple-touch-icon" href="iconos/atenas-180.png">'
            '<link rel="manifest" href="manifest.json">'
            '<meta name="theme-color" content="#241a12">'
            '<script>'
            '(function(){'
            'var hoy=new Date(Date.now()-5*3600000).toISOString().slice(0,10);'
            'var fijo="%s";'
            'var destino=hoy;'
            'var sello=Date.now();'
            'fetch("resumenes/"+hoy+".html?t="+sello,{method:"HEAD"})'
            '.then(function(r){if(!r.ok)destino=fijo;})'
            '.catch(function(){destino=fijo;})'
            '.then(function(){'
            'location.replace("resumenes/"+destino+".html?v="+sello);'
            '});'
            '})();'
            '</script></head>'
            '<body style="font-family:Georgia,serif;background:#f3e9d2;'
            'color:#241a12;display:grid;place-items:center;min-height:100vh;'
            'text-align:center">'
            '<p>Abriendo la edición de hoy…<br><a href="resumenes/%s.html">'
            '%s</a><br><a href="resumenes/index.html">Ediciones anteriores</a>'
            '</p></body></html>') % (ediciones[0], ediciones[0], ediciones[0])
    with open(os.path.join(PROYECTO, "index.html"), "w", encoding="utf-8") as f:
        f.write(raiz)


# ------------------------------------------------------------------ plantilla
PLANTILLA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>@@TITULO@@ — @@FECHA_TXT@@</title>
<link rel="icon" href="../favicon.ico" sizes="any">
<link rel="icon" type="image/png" href="../iconos/atenas-192.png" sizes="192x192">
<link rel="apple-touch-icon" href="../iconos/atenas-180.png">
<link rel="manifest" href="../manifest.json">
<meta name="theme-color" content="#241a12">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self'; object-src 'none'; base-uri 'self'">
<meta name="referrer" content="no-referrer">
<style>
/* ================= PAPEL Y TINTA ================= */
:root {
  --tinta: #241a12;
  --tinta-suave: #4a3c2d;
  --gris: #6d5f4f;
  --linea: #b9a888;
  --acento: #7a1f12;
  --acento-claro: #a8452f;
  --papel: #f3e9d2;
  --papel-alto: #f8f1de;
  --sombra: rgba(36, 26, 18, .5);
}
* { box-sizing: border-box; }
html { background: #3a2f22; }
body {
  margin: 0;
  padding: 26px 14px 70px;
  color: var(--tinta);
  font-family: Georgia, "Times New Roman", serif;
  line-height: 1.62;
  background:
    radial-gradient(ellipse at 20% 10%, rgba(120,90,50,.10), transparent 55%),
    radial-gradient(ellipse at 85% 90%, rgba(90,60,30,.14), transparent 50%),
    linear-gradient(180deg, #efe4c9 0%, #f5ecd9 45%, #eee0c0 100%);
  background-attachment: fixed;
}
body::before {
  content: ""; position: fixed; inset: 0; pointer-events: none; z-index: 0;
  background-image:
    radial-gradient(circle at 12% 30%, rgba(140,100,60,.10) 0 60px, transparent 61px),
    radial-gradient(circle at 88% 70%, rgba(120,90,50,.09) 0 90px, transparent 91px),
    radial-gradient(circle at 60% 15%, rgba(150,110,70,.07) 0 50px, transparent 51px),
    repeating-linear-gradient(0deg, rgba(120,95,60,.035) 0 1px, transparent 1px 3px);
}
a { color: var(--acento); }
:focus-visible { outline: 3px solid var(--acento); outline-offset: 3px; }
.salto {
  position: absolute; left: -9999px; top: 0; z-index: 20;
  background: var(--tinta); color: var(--papel); padding: 10px 16px;
}
.salto:focus { left: 8px; top: 8px; }

/* ================= HOJA ================= */
.hoja {
  position: relative; z-index: 1;
  max-width: 1180px; margin: 0 auto;
  container: hoja / inline-size;
  background:
    linear-gradient(180deg, rgba(255,250,235,.65), rgba(240,228,200,.55)),
    var(--papel);
  padding: 0 clamp(16px, 4vw, 56px) 56px;
  box-shadow: 0 0 0 1px #c9b795, 0 14px 40px var(--sombra);
  border-top: 8px solid var(--tinta);
}
/* cinta superior de la edicion */
.cinta {
  background: var(--tinta); color: var(--papel);
  margin: 0 calc(-1 * clamp(16px, 4vw, 56px)) 0;
  padding: 6px clamp(16px, 4vw, 56px);
  font-size: 0.6875rem; letter-spacing: 3px; text-transform: uppercase;
  display: flex; justify-content: space-between; gap: 14px; flex-wrap: wrap;
}
.cinta .marca { color: #e9c98a; }

/* ================= CABECERA ================= */
.cabecera { text-align: center; padding-top: 26px; }
.antetitulo {
  font-size: 0.6875rem; letter-spacing: 5px; text-transform: uppercase;
  color: var(--gris); border-bottom: 1px solid var(--linea);
  padding-bottom: 8px; margin-bottom: 12px;
}
.masthead { display: flex; align-items: center; justify-content: center; gap: clamp(10px, 3vw, 26px); }
.masthead .flor { color: var(--acento); font-size: clamp(1.25rem, 3vw, 2.125rem); }
.cabecera h1 {
  font-family: "Old English Text MT", "UnifrakturMaguntia", Georgia, serif;
  font-size: clamp(2.5rem, 8.5vw, 5.75rem);
  margin: 4px 0 2px; font-weight: 700;
  letter-spacing: 2px; line-height: 1;
}
.lema { font-style: italic; color: var(--gris); font-size: 0.9375rem; }
.regla-doble { border: none; border-top: 3px double var(--tinta); margin: 14px 0 0; }
.linea-fecha {
  display: flex; justify-content: space-between; flex-wrap: wrap; gap: 6px;
  font-size: 0.71875rem; color: var(--tinta-suave);
  border-bottom: 1px solid var(--tinta);
  padding: 7px 2px; text-transform: uppercase; letter-spacing: 2px;
}

/* ================= SUMARIO (sticky) ================= */
.sumario {
  position: sticky; top: 0; z-index: 6;
  display: flex; flex-wrap: wrap; justify-content: center;
  gap: 4px clamp(12px, 3vw, 30px);
  background: var(--papel-alto);
  border-bottom: 1px solid var(--tinta);
  box-shadow: 0 6px 12px -10px rgba(36,26,18,.6);
  padding: 9px 6px; margin: 0 -4px;
}
.sumario a {
  display: inline-flex; align-items: baseline; gap: 7px;
  text-decoration: none; color: var(--tinta);
  font-size: 0.8125rem; letter-spacing: 1.6px; text-transform: uppercase;
  padding: 3px 6px; border-radius: 2px;
}
.sumario a .num {
  font-family: "Old English Text MT", Georgia, serif;
  color: var(--acento); font-size: 0.9375rem;
}
.sumario a .punto { color: var(--gris); font-size: 0.6875rem; }
.sumario a:hover { background: rgba(122,31,18,.09); color: var(--acento); }

/* ================= PORTADA ================= */
.portada {
  display: grid; grid-template-columns: 1.65fr 1fr; gap: clamp(20px, 3vw, 34px);
  padding: 26px 0; border-bottom: 3px double var(--tinta);
}
.noticia { container-type: inline-size; }
.noticia h3 { margin: 6px 0 8px; line-height: 1.15; font-size: 1.25rem; font-weight: 700; text-wrap: balance; }
.noticia h3 a { color: inherit; text-decoration: none; }
.noticia h3 a:hover { color: var(--acento); text-decoration: underline; text-underline-offset: 3px; }
.resumen { margin: 0 0 8px; font-size: 0.96875rem; text-align: justify; hyphens: auto; }
.destacada h3 {
  font-size: clamp(1.75rem, 4vw, 2.875rem); font-weight: 900;
  letter-spacing: -.5px; margin-top: 10px; line-height: 1.08; text-wrap: balance;
}
.destacada .resumen::first-letter {
  font-family: "Old English Text MT", Georgia, serif;
  color: var(--acento); float: left;
  font-size: 3.1em; line-height: .76; padding: 8px 12px 0 0;
}
.destacada .resumen { font-size: 1.09375rem; }
.destacada .resumen { columns: 2; column-gap: 28px; column-rule: 1px solid var(--linea); }

/* tarjetas laterales de la portada (foto flotando a la izquierda) */
.nota { container-type: inline-size; }
@container (inline-size > 320px) {
  /* la foto flota a la izquierda y el texto la rodea (salvo la portada,
     que conserva la foto grande arriba) */
  .nota > .foto, .noticia.has-foto:not(.destacada) > .foto {
    float: left; width: 44%;
    margin: .3rem 1rem .4rem 0;
  }
  .nota::after, .noticia.has-foto:not(.destacada)::after {
    content: ""; display: block; clear: both;
  }
}
.secundarias .noticia { padding-bottom: 18px; margin-bottom: 18px; border-bottom: 1px dotted var(--linea); }
.secundarias .noticia:last-child { border-bottom: none; padding-bottom: 0; margin-bottom: 0; }
.secundarias .noticia h3 { font-size: 1.1875rem; }
.secundarias .resumen { font-size: 0.90625rem; }

/* ================= FOTOS VINTAGE ================= */
.foto { position: relative; margin: 0 0 8px; --ar: 16 / 9; }
.foto img {
  display: block; width: 100%; aspect-ratio: var(--ar);
  object-fit: cover; border: 1px solid var(--tinta);
  filter: sepia(.5) contrast(1.08) brightness(.97) saturate(.75);
  box-shadow: 0 2px 0 rgba(36,26,18,.25);
}
.foto::after {
  content: ""; position: absolute; inset-inline: 0; top: 0;
  aspect-ratio: var(--ar); pointer-events: none;
  background-image: radial-gradient(rgba(40,25,10,.30) .8px, transparent 1.1px);
  background-size: 3px 3px; mix-blend-mode: multiply; opacity: .3;
}
.nota .foto { --ar: 4 / 3; }
.foto figcaption {
  font-size: 0.6875rem; font-style: italic; color: var(--gris);
  text-align: right; padding-top: 3px;
}
.ornamento {
  display: flex; align-items: center; gap: 12px; justify-content: center;
  color: var(--gris); font-size: 1.25rem; margin-bottom: 8px;
  background: repeating-linear-gradient(-45deg, rgba(120,95,60,.07) 0 6px, transparent 6px 12px);
  border: 1px dashed var(--linea); padding: 16px 12px;
}
.ornamento .grieta { flex: 1; border-top: 1px solid var(--linea); }

/* ================= CUERPO: columnas + rail ================= */
.cuerpo {
  display: grid; grid-template-columns: minmax(0, 1fr) 268px;
  gap: clamp(22px, 3vw, 40px);
  align-items: start;
}
.seccion { scroll-margin-top: 74px; padding: 30px 0 10px; }
.tit-seccion {
  display: flex; align-items: center; gap: 16px;
  margin: 0 0 22px; font-weight: 400;
}
.tit-seccion .lado { flex: 1; border-top: 3px double var(--tinta); }
.tit-seccion .rotulo {
  display: inline-flex; align-items: center; gap: 10px;
  font-family: "Old English Text MT", Georgia, serif;
  font-size: clamp(1.3125rem, 2.6vw, 1.875rem); letter-spacing: 3px;
  text-align: center;
}
.tit-seccion .num {
  font-size: 0.8125rem; letter-spacing: 2px; color: var(--papel);
  background: var(--tinta); padding: 3px 8px; border-radius: 2px;
  font-family: Georgia, serif;
}
.tit-seccion .icono { font-size: .7em; }
.tit-seccion .cuenta {
  font-family: Georgia, serif; font-size: 0.6875rem; letter-spacing: 2px;
  text-transform: uppercase; color: var(--gris);
  border: 1px solid var(--linea); padding: 2px 7px; border-radius: 2px;
}
.rejilla {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 350px), 1fr));
  column-gap: clamp(20px, 3vw, 34px); row-gap: 0;
}
.rejilla .noticia { border-top: 1px solid var(--linea); padding: 18px 0; }
.rejilla .noticia:first-child { border-top: 3px double var(--tinta); }
/* noticia sin foto: fondo de papel y ornamento, nunca hueco */
.rejilla .noticia:not(.has-foto) {
  background: linear-gradient(180deg, rgba(122,31,18,.035), transparent 70%);
  padding-inline: 14px; margin-inline: -14px;
}

/* etiqueta "por que importa" */
.porque {
  font-size: 0.875rem; background: rgba(122,31,18,.06);
  border-left: 4px solid var(--acento); padding: 9px 13px;
  margin: 10px 0; font-style: italic; color: var(--tinta-suave);
}
.porque .etiqueta {
  display: block; font-style: normal; font-size: 0.65625rem;
  letter-spacing: 2.5px; text-transform: uppercase;
  color: var(--acento); font-weight: bold; margin-bottom: 3px;
}
.fuente {
  font-size: 0.6875rem; color: var(--gris); text-transform: uppercase;
  letter-spacing: 1.5px; margin: 10px 0 0;
  border-top: 1px dotted var(--linea); padding-top: 6px;
  font-family: Georgia, serif;
}
.fuente a { color: var(--acento); font-weight: bold; text-decoration: none; }
.fuente a:hover { text-decoration: underline; }
.fecha { float: right; }

/* ================= RAIL LATERAL ================= */
.rail { position: sticky; top: 66px; display: grid; gap: 16px; }
.caja {
  border: 1px solid var(--tinta); background: var(--papel-alto);
  padding: 14px 15px 16px; box-shadow: 3px 3px 0 rgba(36,26,18,.14);
  container-type: inline-size;
}
.caja h3 {
  margin: 0 0 10px; font-family: "Old English Text MT", Georgia, serif;
  font-size: 1.0625rem; letter-spacing: 2px; text-align: center;
  border-bottom: 3px double var(--tinta); padding-bottom: 7px;
}
.caja p { margin: 0 0 9px; font-size: 0.84375rem; }
.lista-cifras { list-style: none; margin: 0; padding: 0; display: grid; gap: 8px; }
.lista-cifras li { display: flex; align-items: baseline; gap: 9px; }
.lista-cifras strong {
  font-family: "Old English Text MT", Georgia, serif;
  font-size: 1.875rem; color: var(--acento); line-height: 1;
}
.lista-cifras span { font-size: 0.75rem; letter-spacing: 2px; text-transform: uppercase; color: var(--gris); }
.lista-fuentes { list-style: none; margin: 0; padding: 0; font-size: 0.8125rem; }
.lista-fuentes li {
  display: flex; justify-content: space-between; gap: 8px;
  padding: 4px 0; border-bottom: 1px dotted var(--linea);
}
.lista-fuentes li:last-child { border-bottom: none; }
.lista-fuentes b { color: var(--acento); }

/* ================= CIERRE Y PIE ================= */
.cierre {
  margin-top: 30px; padding: 24px clamp(18px, 4vw, 36px);
  border: 3px double var(--tinta); background: rgba(122,31,18,.045);
}
.cierre h2 {
  font-family: "Old English Text MT", Georgia, serif;
  font-size: 1.5625rem; letter-spacing: 2px; margin-top: 0; text-align: center;
}
.cierre .mano { font-style: italic; font-size: 1.09375rem; text-align: justify; }
.cierre .firma { text-align: right; font-style: italic; color: var(--gris); margin-bottom: 0; }
.pie {
  margin-top: 36px; padding-top: 16px; border-top: 3px double var(--tinta);
  text-align: center; font-size: 0.6875rem; color: var(--gris);
  text-transform: uppercase; letter-spacing: 3px;
}
.pie .flor { font-size: 1.25rem; display: block; margin-bottom: 6px; color: var(--tinta); }
.pie p { margin: 4px 0; }
.pie a { color: var(--gris); text-decoration: none; border-bottom: 1px solid var(--linea); padding-bottom: 1px; }
.pie a:hover { color: var(--acento); border-bottom-color: var(--acento); }

/* ================= ADAPTACION AL ANCHO (consultas de contenedor) ================= */
@container hoja (max-width: 900px) {
  .cuerpo { grid-template-columns: minmax(0, 1fr); }
  .rail { position: static; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); }
  .portada { grid-template-columns: minmax(0, 1fr); }
  .destacada .resumen { columns: 1; }
}
@container hoja (max-width: 560px) {
  .linea-fecha { justify-content: center; text-align: center; }
  .cinta { justify-content: center; text-align: center; }
}

/* ================= MOVIMIENTO RESPECTUOSO ================= */
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
  .sumario a, .noticia h3 a, .fuente a { transition: background-color .15s, color .15s; }
}

/* ================= CONTROL DE TAMAÑO DE LETRA ================= */
.control-letra {
  position: fixed; right: 12px; bottom: 12px; z-index: 30;
  display: flex; align-items: center; gap: 4px;
  padding: 5px 6px;
  background: var(--papel-alto);
  border: 1px solid var(--tinta);
  box-shadow: 3px 3px 0 rgba(36,26,18,.35);
}
.control-letra button {
  font-family: Georgia, serif; font-weight: 700;
  min-width: 42px; min-height: 42px; padding: 0 8px;
  font-size: 1rem; line-height: 1;
  color: var(--tinta); background: transparent;
  border: 1px solid var(--linea); border-radius: 2px;
  cursor: pointer;
}
.control-letra .esc-menos { font-size: .8rem; }
.control-letra .esc-mas { font-size: 1.2rem; }
.control-letra .esc-actual {
  font-size: .7rem; letter-spacing: 1px; color: var(--gris);
  min-width: 54px;
}
.control-letra button:hover { background: rgba(122,31,18,.09); color: var(--acento); }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }

/* ================= BOTONES DE LA APP ================= */
.app-descarga {
  display: flex; flex-wrap: wrap; gap: 10px; justify-content: center;
  margin: 16px 0 4px;
}
.btn-app {
  font-family: Georgia, serif; font-weight: 700; font-size: .95rem; letter-spacing: .5px;
  min-height: 44px; padding: 10px 18px;
  color: var(--papel, #f3e9d2); background: var(--tinta);
  border: 1px solid var(--tinta); border-radius: 2px;
  text-decoration: none; cursor: pointer;
  display: inline-flex; align-items: center; gap: 8px;
  box-shadow: 3px 3px 0 rgba(36,26,18,.35);
}
.btn-app:hover { background: var(--acento); }
.btn-app.rec { outline: 2px solid var(--acento); outline-offset: 2px; }
.app-ios-info {
  max-width: 640px; margin: 10px auto 4px; padding: 12px 16px;
  border: 1px dashed var(--linea); background: rgba(255,255,255,.35);
  font-size: .95rem; text-align: left;
}
.app-ios-info ol { margin: 6px 0 2px 18px; padding: 0; }
/* Boton flotante de descarga, justo encima del control de zoom */
.descarga-flotante {
  position: fixed; right: 16px; bottom: 78px; z-index: 30;
  width: 40px; height: 40px;
  display: flex; align-items: center; justify-content: center;
  text-decoration: none; opacity: .85;
}
.descarga-flotante img {
  width: 34px; height: 34px; display: block;
  filter: drop-shadow(2px 2px 0 rgba(36,26,18,.22));
}
.descarga-flotante:hover { opacity: 1; }
.descarga-flotante.rec { outline: 2px solid var(--acento); outline-offset: 3px; border-radius: 50%; }
/* Seccion de descarga (a la que lleva el boton flotante) */
.descargar-app {
  margin: 34px 0 8px; padding: 22px 18px 20px; text-align: center;
  border-top: 3px double var(--tinta); border-bottom: 1px solid var(--linea);
  scroll-margin-top: 20px;
}
.descargar-app h2 {
  font-family: "Old English Text MT", Georgia, serif;
  font-size: 1.6rem; letter-spacing: 1px; margin: 0 0 6px; font-weight: 400;
}
.descargar-app p { margin: 0 auto 4px; max-width: 560px; }
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
}

/* ================= IMPRESION ================= */
@media print {
  .control-letra, .app-descarga, .app-ios-info, .descarga-flotante, .descargar-app { display: none; }
  html, body { background: #fff; }
  body { padding: 0; }
  body::before { display: none; }
  .hoja { box-shadow: none; border-top-width: 4px; max-width: none; padding-bottom: 0; }
  .sumario { position: static; box-shadow: none; }
  .rail { position: static; }
  .noticia { break-inside: avoid; }
}
</style>
<script>
/* Aplica el tamaño de letra guardado antes de pintar (sin parpadeo) */
(function () {
  var N = [90, 100, 110, 125, 140, 160];
  var i = 1;
  try {
    var p = parseInt(localStorage.getItem('ataenas-letra'), 10);
    if (N.indexOf(p) >= 0) i = N.indexOf(p);
  } catch (e) {}
  window.__letra = { N: N, i: i };
  document.documentElement.style.fontSize = N[i] + '%';
})();
</script>
</head>
<body>
<a class="salto" href="#portada">Saltar a las noticias</a>
<div class="control-letra" role="group" aria-label="Tamaño de la letra">
  <button type="button" class="esc-menos" data-delta="-1" aria-label="Letra más pequeña">A−</button>
  <button type="button" class="esc-actual" data-delta="0" aria-label="Restablecer el tamaño normal"><span id="esc-valor">100%</span></button>
  <button type="button" class="esc-mas" data-delta="1" aria-label="Letra más grande">A+</button>
  <span class="sr" aria-live="polite" id="esc-aviso"></span>
</div>
<a class="descarga-flotante" id="btn-flotante-descarga" href="#descargar-app"
   aria-label="Descargar la app de Atenas" title="Descargar la app"><img src="../iconos/descargar.png" alt="" width="34" height="34"></a>
<div class="hoja">

  <div class="cinta">
    <span class="marca">Edición digital</span>
    <span>Medellín · Colombia</span>
    <span>Compuesto automáticamente</span>
    <span>@@TOTAL@@ noticias</span>
    <span class="marca">Precio: una lectura</span>
  </div>

  <header class="cabecera">
    <div class="antetitulo">Hecho en Medellín · Año I · Edición diaria</div>
    <div class="masthead">
      <span class="flor" aria-hidden="true">❦</span>
      <h1>@@TITULO@@</h1>
      <span class="flor" aria-hidden="true">❦</span>
    </div>
    <div class="lema">@@BAJADA@@</div>
    <hr class="regla-doble">
    <div class="linea-fecha">
      <span>@@FECHA_LARGA@@</span>
      <span>Nº @@NUMERO@@ · Año I</span>
      <span>Últimas noticias del mundo</span>
    </div>
  </header>

@@SUMARIO@@

  <main id="portada">
    <div class="portada">
      <div class="principal">@@PRINCIPAL@@</div>
      <div class="secundarias">@@SECUNDARIAS@@</div>
    </div>

    <div class="cuerpo">
      <div class="columnas">
@@SECCIONES@@
      </div>
@@RAIL@@
    </div>
  </main>

@@CIERRE@@

  <section class="descargar-app" id="descargar-app">
    <h2>Descargar la app de Atenas</h2>
    <p>Lleva el periódico en tu pantalla de inicio, con el icono del Partenón y sin barras del navegador.</p>
    <div class="app-descarga" role="group" aria-label="Descargar o instalar la app de Atenas">
      <a class="btn-app" id="btn-android" href="../descargas/atenas.apk" download>Android: descargar la app</a>
      <button class="btn-app" id="btn-ios" type="button" aria-expanded="false" aria-controls="app-ios-info">iPhone / iPad: cómo instalarla</button>
    </div>
    <div class="app-ios-info" id="app-ios-info" hidden>
      <strong>En iPhone o iPad (Apple no permite archivos APK):</strong>
      <ol>
        <li>Abre esta página en <b>Safari</b>.</li>
        <li>Pulsa el botón <b>Compartir</b> (el cuadrado con la flecha hacia arriba).</li>
        <li>Elige <b>«Agregar a pantalla de inicio»</b> y luego <b>«Agregar»</b>.</li>
      </ol>
      Quedará el icono del Partenón en tu pantalla de inicio, como una app más.
    </div>
  </section>

  <footer class="pie">
    <span class="flor" aria-hidden="true">❦</span>
    <p>@@TITULO@@ v@@VERSION@@ · Nº @@NUMERO@@ · @@FECHA_LARGA@@</p>
    <p>Compuesto y publicado el @@GENERADO@@ · Todas las historias enlazan a su fuente original</p>
    <p><a href="../acerca.html">Acerca de Atenas · qué es y cómo funciona</a></p>
    <p>Retícula, columnas y consultas de contenedor según Modern Web Guidance</p>
  </footer>

</div>
<script>
/* Control de tamaño de letra: A− / 100% / A+ (se recuerda en el dispositivo) */
(function () {
  var est = window.__letra;
  if (!est) return;
  var valor = document.getElementById('esc-valor');
  var aviso = document.getElementById('esc-aviso');
  function aplicar(anunciar) {
    var pct = est.N[est.i];
    document.documentElement.style.fontSize = pct + '%';
    if (valor) valor.textContent = pct + '%';
    try { localStorage.setItem('ataenas-letra', String(pct)); } catch (e) {}
    if (anunciar && aviso) aviso.textContent = 'Tamaño de letra ' + pct + ' por ciento';
  }
  var cont = document.querySelector('.control-letra');
  if (cont) {
    cont.addEventListener('click', function (ev) {
      var b = ev.target.closest('button');
      if (!b) return;
      var d = parseInt(b.getAttribute('data-delta'), 10);
      est.i = d === 0 ? 1 : Math.max(0, Math.min(est.N.length - 1, est.i + d));
      aplicar(true);
    });
  }
  aplicar(false);
})();
</script>
<script>
/* Botones de la app: Android descarga el APK; iPhone muestra cómo agregarla.
   Se resalta el botón según el dispositivo desde el que se abre. */
(function () {
  var ua = navigator.userAgent || '';
  var esAndroid = /Android/i.test(ua);
  var esIOS = /iPhone|iPad|iPod/i.test(ua);
  var bA = document.getElementById('btn-android');
  var bI = document.getElementById('btn-ios');
  var caja = document.getElementById('app-ios-info');
  if (esAndroid && bA) bA.classList.add('rec');
  if (esIOS && bI) bI.classList.add('rec');
  var bD = document.getElementById('btn-flotante-descarga');
  if ((esAndroid || esIOS) && bD) bD.classList.add('rec');
  if (bI && caja) {
    bI.addEventListener('click', function () {
      var abrir = caja.hidden;
      caja.hidden = !abrir;
      bI.setAttribute('aria-expanded', abrir ? 'true' : 'false');
    });
  }
})();
</script>
</body>
</html>
"""


INDICE_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Atenas — Ediciones</title>
<link rel="icon" href="../favicon.ico" sizes="any">
<link rel="icon" type="image/png" href="../iconos/atenas-192.png" sizes="192x192">
<link rel="apple-touch-icon" href="../iconos/atenas-180.png">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self'; object-src 'none'; base-uri 'self'">
<meta name="referrer" content="no-referrer">
<style>
  :root { --tinta: #241a12; --linea: #b9a888; --acento: #7a1f12; --gris: #6d5f4f; }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 40px 16px 60px; font-family: Georgia, serif;
    color: var(--tinta); line-height: 1.6;
    background: linear-gradient(180deg, #efe4c9, #f5ecd9 45%, #eee0c0);
    min-height: 100vh;
  }
  .hoja {
    max-width: 720px; margin: 0 auto; background: #f6efdd;
    padding: 34px clamp(18px, 5vw, 44px) 46px;
    border-top: 8px solid var(--tinta);
    box-shadow: 0 0 0 1px #c9b795, 0 14px 40px rgba(0,0,0,.35);
  }
  h1 {
    font-family: "Old English Text MT", Georgia, serif; text-align: center;
    font-size: clamp(2.375rem, 9vw, 3.875rem); margin: 8px 0 4px; letter-spacing: 2px;
  }
  .lema { text-align: center; font-style: italic; color: var(--gris); margin-bottom: 6px; }
  hr { border: none; border-top: 3px double var(--tinta); margin: 14px 0 22px; }
  ul { list-style: none; margin: 0; padding: 0; }
  li { border-bottom: 1px dotted var(--linea); }
  li:first-child { border-top: 3px double var(--tinta); }
  a {
    display: flex; justify-content: space-between; gap: 12px; align-items: baseline;
    padding: 13px 8px; text-decoration: none; color: var(--tinta);
    font-size: 1.0625rem; letter-spacing: 1px;
  }
  a::after { content: "↗"; color: var(--acento); }
  a:hover { background: rgba(122,31,18,.07); color: var(--acento); }
  li:first-child a { font-weight: bold; color: var(--acento); }
  .pie { text-align: center; font-size: 0.6875rem; color: var(--gris);
         text-transform: uppercase; letter-spacing: 3px; margin-top: 26px;
         border-top: 3px double var(--tinta); padding-top: 14px; }
  .pie a { color: var(--gris); text-decoration: none; border-bottom: 1px solid var(--linea); }
  .pie a:hover { color: var(--acento); border-bottom-color: var(--acento); }
</style>
</head>
<body>
  <div class="hoja">
    <h1>Atenas</h1>
    <p class="lema">La ciudad de la sabiduría · archivo de ediciones</p>
    <hr>
    <ul>@@FILAS@@</ul>
    <p class="pie">Se actualiza cada día a las 7:00 AM (hora de Medellín) ·
      <a href="../acerca.html">Acerca de Atenas</a></p>
  </div>
</body>
</html>
"""


if __name__ == "__main__":
    main()
