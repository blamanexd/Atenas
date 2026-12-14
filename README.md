# ATENAS

**La ciudad de la sabiduría** — un periódico diario en español, de tecnología y ciencia,
compuesto automáticamente cada mañana con apariencia de diario antiguo.

- **Leer la edición del día:** https://blamanexd.github.io/Atenas/
- **Cómo funciona, explicado para cualquier lector:** https://blamanexd.github.io/Atenas/acerca.html
- **App de Android:** botón de descarga al final de cada edición (`descargas/atenas.apk`)
- **Versión actual:** `v1.0` (diciembre de 2026)

---

## 1. Qué es

Un periódico de una sola edición diaria, escrito en español, con noticias reales de
tecnología y ciencia. Cada edición incluye:

- una noticia principal con foto y resumen;
- secciones con notas breves;
- un párrafo **«por qué importa»** en cada historia;
- una imagen en cada nota y un enlace a la **fuente original**;
- control de tamaño de letra (se recuerda en el dispositivo);
- instrucciones para instalar Atenas en Android e iPhone.

No hay cuentas, publicidad, analítica de terceros ni bases de datos. Lo único que se
guarda en el dispositivo es el tamaño de letra elegido.

## 2. Cómo funciona (resumen)

```
07:00 (Colombia)
  GitHub Actions  →  recolectar.py  →  editar.py (Gemini)  →  publicar.py  →  limpiar.py
                              titulares            edición en español        página web
                                                    ↓
                                git push (rama edicion)  →  GitHub Pages  →  lectores
```

0. **`semanario/sincronizar.py`** recupera del sitio las ediciones anteriores que
   falten en la copia local, para que al publicar la nueva no se pierdan las viejas.
1. **`semanario/recolectar.py`** visita diez fuentes (TechCrunch, The Verge, Ars Technica,
   Nature, etc.) y guarda los titulares del día en `semanario/datos/bruto.json`.
   Antes descarta lo que ya salió en las últimas ediciones: una noticia no se repite.
2. **`semanario/editar.py`** envía esos titulares a **Gemini** (nivel gratuito) y recibe la
   edición redactada en español: titular, resumen, «por qué importa», secciones y foto.
   Si la IA falla o llega a su límite, hay un texto de respaldo: la edición nunca sale en blanco.
   Un candado final quita noticias repetidas dentro de la misma edición.
3. **`semanario/publicar.py`** descarga y valida las fotos, limpia emojis, compone la página
   con el estilo vintage y genera la portada y el índice de ediciones.
4. **`semanario/limpiar.py 14`** conserva solo las últimas catorce ediciones.
5. El robot hace `push` a la rama **`edicion`**, que es la que publica GitHub Pages.

## 3. Estructura del repositorio

| Ruta | Contenido |
|---|---|
| `semanario/` | Programas del proceso diario (`recolectar`, `editar`, `publicar`, `limpiar`) |
| `semanario/datos/` | Datos de trabajo y la edición curada (`editorial.json`) |
| `resumenes/` | Ediciones publicadas (`AAAA-MM-DD.html`) y el índice |
| `descargas/` | La app de Android (`atenas.apk`) |
| `app-android/` | Código fuente de la app (WebView), sin la llave de firma |
| `iconos/`, `favicon.ico`, `manifest.json` | Identidad visual (Partenón de 1829, dominio público) |
| `acerca.html` | Página pública que explica el periódico a cualquier lector |
| `.github/workflows/semanario.yml` | El reloj diario y los pasos de publicación |

Ramas: **`main`** es el desarrollo; **`edicion`** es la copia publicada en GitHub Pages.
Los cambios se hacen en `main` y se pasan a `edicion`.

## 4. Seguridad y privacidad

- La clave de Gemini vive en **GitHub Secrets**, nunca en el código.
- Cada página lleva **CSP** (política de contenido) y `referrer: no-referrer`.
- Los enlaces solo admiten `http(s)`: un `javascript:` o `data:` queda anulado.
- Las fotos descargadas se validan por firma (JPEG/PNG/GIF/WebP) antes de guardarse.
- La app de Android: solo HTTPS, sin acceso a archivos, sin geolocalización,
  navegación segura activada y `debuggable="false"`.
- El flujo de GitHub Actions usa permisos mínimos (`contents: write`).
- La **llave de firma** del APK no está en el repositorio: se conserva aparte, porque sin ella
  la app instalada no puede actualizarse.

## 5. Costo

Ninguno. Todo corre con planes gratuitos: GitHub Actions (compilación y publicación),
GitHub Pages (alojamiento) y el nivel gratuito de Gemini (redacción).

## 6. Créditos

- Icono: grabado del Partenón (1829), de dominio público, coloreado a la paleta del periódico.
- Tipografías: las del sistema (Georgia, Old English Text MT); no se descargan fuentes externas.
- Noticias: pertenecen a sus medios originales; Atenas las resume y siempre enlaza a la fuente.

---

Hecho en Medellín · Atenas v1.0
