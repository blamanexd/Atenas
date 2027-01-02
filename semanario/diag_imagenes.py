# -*- coding: utf-8 -*-
"""Diagnóstico 2: lista las etiquetas hijas del primer item de cada feed."""
import sys, urllib.request
import xml.etree.ElementTree as ET

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

FEEDS = {
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "ScienceDaily": "https://www.sciencedaily.com/rss/all.xml",
    "CNBC": "https://www.cnbc.com/id/100003114/device/rss/rss.html",
}

for nombre, url in FEEDS.items():
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Semanal/1.0"})
    xml = urllib.request.urlopen(req, timeout=20).read()
    raiz = ET.fromstring(xml)
    item = None
    for n in raiz.iter():
        t = n.tag.split("}")[-1].lower()
        if t in ("item", "entry"):
            item = n
            break
    print("=" * 8, nombre, "=" * 8)
    if item is None:
        print("  sin item")
        continue
    for h in item:
        tag = h.tag.split("}")[-1]
        attrs = " ".join(f"{k}={v[:60]}" for k, v in h.attrib.items())
        txt = (h.text or "").strip()[:80].replace("\n", " ")
        print(f"  <{tag}> {attrs} | {txt}")
