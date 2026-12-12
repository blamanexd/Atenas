# Atenas — periódico digital personal

Periódico digital que se compone **solo, todos los días a las 7:00 AM**
(hora de Bogotá) y se publica en internet para leerlo desde el celular o la PC.

## Cómo funciona

```
7:00 AM → GitHub Actions (sin necesidad de tu PC)
   1. semanario/recolectar.py  → baja titulares de 10 fuentes RSS
   2. semanario/editar.py      → la IA redacta la edición en español
   3. semanario/publicar.py    → compone el periódico HTML + descarga fotos
   4. semanario/limpiar.py     → conserva las últimas 14 ediciones
   5. se publica en GitHub Pages
```

## Leerlo

- **Celular / PC con internet:** la página principal del repositorio
- **Archivo de ediciones:** `resumenes/index.html`

## Ajustes

| Qué | Dónde |
|---|---|
| Fuentes RSS y secciones | `semanario/fuentes.json` |
| Hora de publicación | `.github/workflows/semanario.yml` (cron, en UTC) |
| Ediciones conservadas | `semanario/limpiar.py` (14 por defecto) |
| Modelo de IA | variable `GEMINI_MODEL` (opcional) |

## Secretos

- `GEMINI_API_KEY` — clave gratuita de [Google AI Studio](https://aistudio.google.com/apikey).
  Si falta o falla, la edición se compone igual en modo automático (sin redacción).
