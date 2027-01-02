# -*- coding: utf-8 -*-
"""
RECOLECTOR DEL SEMANARIO
Baja titulares de las 10 fuentes RSS configuradas en fuentes.json.
Extrae imágenes de los feeds y, si la fuente no trae ninguna, busca
la imagen "og:image" en la propia noticia (máx. por fuente).
Guarda todo en datos/bruto.json para que la IA lo edite.

Uso:  python recolectar.py
"""

import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
PROYECTO = os.path.dirname(BASE)
FUENTES = os.path.join(BASE, "fuentes.json")
DATOS = os.path.join(BASE, "datos")
SALIDA = os.path.join(DATOS, "bruto.json")

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Semanal/1.0"
TIMEOUT = 20
OG_POR_FUENTE = 12   # máximo de páginas a consultar por fuente sin imagen
SITIO = "https://blamanexd.github.io/Atenas"
HISTORIAL_DIAS = 7      # ventana que se mira hacia atrás (cubre el corte de fechas)
RECIENTES_PROMPT = 3    # ediciones cuyos titulos se le pasan a la IA para no repetir


def limpiar_html(texto):
    """Quita etiquetas HTML y espacios de más."""
    if not texto:
        return ""
    texto = re.sub(r"<[^>]+>", " ", texto)
    texto = re.sub(r"&nbsp;?", " ", texto)
    texto = re.sub(r"&amp;", "&", texto)
    texto = re.sub(r"&#8217;|&rsquo;", "'", texto)
    texto = re.sub(r"&hellip;|\u2026", "...", texto)
    texto = re.sub(r"\s+", " ", texto).strip()
    return texto


def quitar_ns(tag):
    """Quita el espacio de nombres XML (rss/atom)."""
    return tag.split("}")[-1] if "}" in tag else tag


def obtener(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return resp.read()


def buscar_og_imagen(url):
    """Busca la meta imagen og:image en una página de noticia."""
    try:
        html = obtener(url).decode("utf-8", "replace")[:200000]
    except Exception:
        return ""
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
                  html, re.I) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
                  html, re.I)
    if m and m.group(1).startswith("http"):
        return m.group(1)
    return ""


def parsear_feed(xml_bytes, fuente, corte):
    """Devuelve la lista de items del feed (RSS o Atom) posteriores al corte."""
    raiz = ET.fromstring(xml_bytes)
    items = []

    for nodo in raiz.iter():
        etiqueta = quitar_ns(nodo.tag).lower()
        if etiqueta not in ("item", "entry"):
            continue

        titulo, enlace, fecha, resumen, imagen = "", "", None, "", ""
        crudos = []   # HTML crudo de description/summary/content/encoded

        for hijo in nodo:
            h = quitar_ns(hijo.tag).lower()
            texto = (hijo.text or "").strip()

            if h == "title" and texto:
                titulo = limpiar_html(texto)
            elif h == "link":
                # RSS: texto del nodo; Atom: atributo href
                enlace = texto or hijo.get("href", "")
            elif h in ("pubdate", "published", "updated", "date"):
                fecha = texto
            elif h in ("description", "summary", "content", "encoded"):
                # content:encoded de WordPress, content de Atom y media:content
                u = hijo.get("url", "")
                if u and not imagen:
                    imagen = u
                if texto and len(crudos) < 3:
                    crudos.append(texto)
                if not resumen and not u:
                    resumen = limpiar_html(texto)
            elif h in ("thumbnail", "mediathumbnail", "image"):
                u = hijo.get("url", "")
                if u and not imagen:
                    imagen = u
            elif h == "enclosure":
                u = hijo.get("url", "")
                tipo = hijo.get("type", "")
                if u and not imagen and (tipo.startswith("image") or
                                          u.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png", ".webp"))):
                    imagen = u

        # Imagen embebida en cualquier HTML crudo (media:content, figure, img)
        if not imagen:
            for crudo in crudos:
                m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', crudo, re.I)
                if not m:
                    m = re.search(r'url=["\'](https?://[^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)["\']',
                                  crudo, re.I)
                if m and m.group(1).startswith("http"):
                    imagen = m.group(1)
                    break

        if imagen and not imagen.startswith("http"):
            imagen = ""
        if imagen:
            import html as _html
            imagen = _html.unescape(imagen)

        if not titulo or not enlace:
            continue

        # Filtros: promociones, cupones y contenido comercial basura
        basura = ("promo code", "coupon", "discount code", "% off",
                  "free shipping", "black friday")
        t = titulo.lower()
        if any(p in t for p in basura):
            continue

        fecha_legible, fecha_iso = interpretar_fecha(fecha)
        if fecha_iso and fecha_iso < corte:
            continue

        items.append({
            "titulo": titulo,
            "enlace": enlace.strip(),
            "fecha": fecha_legible,
            "resumen": resumen[:400],
            "imagen": imagen,
            "fuente": fuente["nombre"],
            "seccion": fuente["seccion"],
        })

    return items


RE_ENLACE_EDICION = re.compile(r'<h3><a href="(https?://[^"]+)"[^>]*>(.*?)</a></h3>', re.S)
RE_HREF = re.compile(r'href="(https?://[^"]+)"')


def _leer_edicion(html):
    """(enlaces a la fuente original, titulos) de una edicion publicada."""
    enlaces = {u for u in RE_HREF.findall(html) if "blamanexd.github.io" not in u}
    titulos = [limpiar_html(t) for _, t in RE_ENLACE_EDICION.findall(html)]
    return enlaces, [t for t in titulos if t]


def _html_local(fecha):
    ruta = os.path.join(PROYECTO, "resumenes", fecha + ".html")
    try:
        with open(ruta, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def enlaces_publicados(dias=HISTORIAL_DIAS):
    """Enlaces ya usados en ediciones anteriores y titulos recientes.

    Lee el archivo local (resumenes/) y el sitio publicado, para que una
    noticia que ya salio no vuelva a aparecer en una edicion siguiente.
    Si algo falla, avisa y devuelve lo que tenga: nunca tumba la edicion.
    """
    # Fechas disponibles: archivo local + indice del sitio
    fechas = set()
    carpeta = os.path.join(PROYECTO, "resumenes")
    if os.path.isdir(carpeta):
        fechas |= {f[:-5] for f in os.listdir(carpeta)
                   if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.html", f)}
    try:
        indice = obtener(SITIO + "/resumenes/index.html").decode("utf-8", "replace")
        fechas |= set(re.findall(r'href="(\d{4}-\d{2}-\d{2})\.html"', indice))
    except Exception as e:
        print("  !! no se pudo leer el indice del sitio (%s): se usa solo el archivo local" % e)

    publicados = set()
    recientes = []   # (fecha, titulos) de la mas nueva a la mas vieja
    for fecha in sorted(fechas, reverse=True)[:dias]:
        html = _html_local(fecha)
        if not html:
            try:
                html = obtener("%s/resumenes/%s.html" % (SITIO, fecha)).decode("utf-8", "replace")
            except Exception as e:
                print("  !! no se pudo leer la edicion %s (%s)" % (fecha, e))
                continue
        enlaces, titulos = _leer_edicion(html)
        publicados |= enlaces
        recientes.append((fecha, titulos))

    # Titulos de las ediciones mas nuevas, para pedirle a la IA que no repita
    recortados = []
    for fecha, titulos in recientes[:RECIENTES_PROMPT]:
        for t in titulos:
            recortados.append({"fecha": fecha, "titulo": t})
    return publicados, recortados


def interpretar_fecha(texto):
    """Convierte fechas de feeds a (legible, ISO)."""
    if not texto:
        return "", None
    candidatos = [
        "%a, %d %b %Y %H:%M:%S %z",
        "%a, %d %b %Y %H:%M:%S GMT",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M:%S",
    ]
    limpio = texto.strip()
    for formato in candidatos:
        try:
            dt = datetime.strptime(limpio, formato)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.strftime("%d/%m/%Y"), dt.astimezone(timezone.utc)
        except ValueError:
            continue
    return "", None


def main():
    with open(FUENTES, encoding="utf-8") as f:
        config = json.load(f)

    dias = int(config.get("semanas_atras", 1)) * 7
    corte = datetime.now(timezone.utc) - timedelta(days=dias)

    recolectado = []
    errores = []

    for fuente in config["fuentes"]:
        try:
            xml_bytes = obtener(fuente["rss"])
            items = parsear_feed(xml_bytes, fuente, corte)
            recolectado.extend(items)
            con_img = sum(1 for i in items if i["imagen"])
            print("  -> %-25s %3d titulares (%d con imagen)"
                  % (fuente["nombre"], len(items), con_img))
        except Exception as e:
            errores.append({"fuente": fuente["nombre"], "error": str(e)})
            print("  !! %-25s fallo: %s" % (fuente["nombre"], e))

    # Quitar duplicados por enlace
    vistos = set()
    unicos = []
    for it in recolectado:
        if it["enlace"] not in vistos:
            vistos.add(it["enlace"])
            unicos.append(it)

    # Quitar lo que ya salio en ediciones anteriores (no repetir noticias)
    print("\nLeyendo ediciones anteriores para no repetir noticias...")
    publicados, recientes = enlaces_publicados()
    if publicados:
        antes = len(unicos)
        unicos = [it for it in unicos if it["enlace"] not in publicados]
        print("  -> %d titulares ya publicados descartados (quedan %d)"
              % (antes - len(unicos), len(unicos)))
    else:
        print("  !! sin historial disponible: no se filtro nada")

    # Fuentes que no traen imagen en el feed: buscar og:image en la noticia
    sin_imagen = {}
    for it in unicos:
        if not it["imagen"]:
            sin_imagen.setdefault(it["fuente"], []).append(it)

    print("\nBuscando imágenes en páginas de fuentes sin feed visual...")
    for nombre, lista in sin_imagen.items():
        total = 0
        for it in lista[:OG_POR_FUENTE]:
            u = buscar_og_imagen(it["enlace"])
            if u:
                it["imagen"] = u
                total += 1
        print("  -> %-25s %d/%d encontradas" % (nombre, total, min(len(lista), OG_POR_FUENTE)))

    os.makedirs(DATOS, exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as f:
        json.dump({
            "generado": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "total": len(unicos),
            "con_imagen": sum(1 for i in unicos if i["imagen"]),
            "errores": errores,
            "recientes": recientes,
            "titulares": unicos,
        }, f, ensure_ascii=False, indent=2)

    print("\nListo: %d titulares (%d con imagen) en datos/bruto.json (%d fallos)"
          % (len(unicos), sum(1 for i in unicos if i["imagen"]), len(errores)))


if __name__ == "__main__":
    main()
