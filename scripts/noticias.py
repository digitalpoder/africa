"""Convierte la hoja «[GitHub] Noticias DIGITALPODER» de Google Sheets en data/noticias.json.

Uso:  python scripts/noticias.py

La hoja tiene que estar compartida como «Cualquier persona con el enlace · Lector».
La web solo muestra el título, la fecha, el país, el tema, un resumen corto, el medio,
el enlace y una imagen. Las columnas internas (por qué visibilizarlo, verificación,
seguimiento…) no se publican.

La imagen sale de la columna «Imagen» si existe y tiene un enlace; si no, de la imagen
de previsualización de la propia noticia (etiquetas og:image o twitter:image). La web
enlaza esa imagen en su sitio original, no guarda copias. Las imágenes encontradas se
guardan en data/cache_noticias.json para no volver a consultar cada noticia cada hora.

Si la descarga falla, se conserva el archivo anterior y la web no se queda sin noticias.
"""
import csv, datetime, html, io, json, os, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "noticias.json"
CACHE = ROOT / "data" / "cache_noticias.json"
SHEET_ID = os.environ.get("NOTICIAS_SHEET_ID", "").strip() or "1vy--Noh2eVB2xG-a4xKa3ZS3nKR9FVnh9yIB4suM6To"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid=0"
UA = ("Mozilla/5.0 (compatible; RepositorioDIGITALPODER/1.0; "
      "+https://github.com/digitalpoder/africa)")
REINTENTO_DIAS = 7  # una noticia sin imagen se vuelve a mirar cada semana


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "es,pt;q=0.8,en;q=0.6"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers.get_content_charset() or "utf-8", r.geturl()


def _norm(s):
    s = (s or "").strip().lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def columna(fila, *nombres):
    """Busca una columna por el comienzo de su nombre, sin importar tildes ni mayúsculas."""
    for k, v in fila.items():
        nk = _norm(k)
        if any(nk.startswith(_norm(n)) for n in nombres):
            return (v or "").strip()
    return ""


def fecha_iso(s):
    s = (s or "").strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%Y/%m/%d"):
        try:
            return datetime.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def pais_codigo(s):
    n = _norm(s)
    if "guin" in n or "bissau" in n or "bisau" in n:
        return "gb"
    if "cabo" in n or "cape" in n:
        return "cv"
    return "otro"


def imagen_de(url):
    """Devuelve la imagen de previsualización de una página (og:image o twitter:image)."""
    data, charset, final = _get(url)
    txt = data[:600_000].decode(charset, "replace")
    for prop in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        for tag in re.findall(r"<meta\b[^>]*>", txt, re.I):
            if re.search(r'(property|name)\s*=\s*["\']' + re.escape(prop) + r'["\']', tag, re.I):
                m = re.search(r'content\s*=\s*["\']([^"\']+)["\']', tag, re.I)
                if m:
                    img = urllib.parse.urljoin(final, html.unescape(m.group(1).strip()))
                    if img.startswith("http"):
                        return img
    return ""


def main():
    try:
        data, charset, _ = _get(CSV_URL)
        texto = data.decode("utf-8-sig", "replace")
    except Exception as e:
        print(f"No se pudo descargar la hoja de noticias ({e}). Se mantiene la versión anterior.")
        return
    if "<html" in texto[:500].lower() or not re.search(r"t[ií]tulo", texto[:2000], re.I):
        print("La hoja de noticias no está compartida como «Cualquier persona con el enlace» "
              "o no tiene la columna Título. Se mantiene la versión anterior.")
        return

    try:
        cache = json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    hoy = datetime.date.today()

    noticias = []
    for fila in csv.DictReader(io.StringIO(texto)):
        titulo = columna(fila, "titulo")
        enlace = columna(fila, "enlace", "link", "url")
        if not titulo:
            continue
        img = columna(fila, "imagen", "foto")
        if not img.startswith("http") and enlace.startswith("http"):
            hit = cache.get(enlace)
            viejo = not hit or (not hit.get("img") and
                                (hoy - datetime.date.fromisoformat(hit.get("fecha", "2000-01-01"))).days >= REINTENTO_DIAS)
            if viejo:
                try:
                    found = imagen_de(enlace)
                except Exception as e:
                    print(f"Sin imagen para «{titulo[:50]}»: {e}")
                    found = ""
                cache[enlace] = {"img": found, "fecha": hoy.isoformat()}
                time.sleep(0.5)
            img = cache[enlace].get("img", "")
        noticias.append(dict(
            f=fecha_iso(columna(fila, "fecha noticia", "fecha")),
            t=titulo,
            p=pais_codigo(columna(fila, "pais")),
            pn=columna(fila, "pais"),
            tema=columna(fila, "tema"),
            r=columna(fila, "mini resumen", "resumen"),
            m=columna(fila, "fuente", "medio"),
            u=enlace if enlace.startswith("http") else "",
            img=img if img.startswith("http") else "",
        ))

    noticias.sort(key=lambda n: n["f"], reverse=True)
    anterior = {}
    try:
        anterior = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:
        pass
    # La fecha solo cambia si cambian las noticias, para no republicar la web sin motivo
    act = anterior.get("actualizado") if anterior.get("noticias") == noticias else \
        datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    OUT.write_text(json.dumps(dict(actualizado=act, noticias=noticias), ensure_ascii=False,
                              separators=(",", ":")), encoding="utf-8")
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0, sort_keys=True), encoding="utf-8")
    con_img = sum(1 for n in noticias if n["img"])
    print(f"{len(noticias)} noticias ({con_img} con imagen) -> {OUT.name}")


if __name__ == "__main__":
    main()
