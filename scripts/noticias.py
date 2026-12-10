"""Convierte la hoja «[GitHub] Noticias DIGITALPODER» de Google Sheets en data/noticias.json.

Uso:  python scripts/noticias.py

La hoja tiene que estar compartida como «Cualquier persona con el enlace · Lector».
La web solo muestra el título, la fecha, el país, el tema, un resumen corto, el medio,
el enlace y una imagen. Las columnas internas (por qué visibilizarlo, verificación,
seguimiento…) no se publican.

La imagen sale, por este orden:
  1. de la columna «Imagen» si existe y tiene un enlace;
  2. de la imagen de previsualización de la noticia (og:image o twitter:image);
  3. de la primera foto del cuerpo de la noticia;
  4. de una captura de la página hecha por el servicio público mShots de WordPress.
La web enlaza la imagen en su sitio original, no guarda copias. Si nada sirve, la web
muestra una tarjeta con el logo y el nombre del medio. Lo encontrado se guarda en
data/cache_noticias.json para no volver a consultar cada noticia cada hora.

Si la descarga falla, se conserva el archivo anterior y la web no se queda sin noticias.
"""
import csv, datetime, html, io, json, os, pathlib, re, sys, time, urllib.parse, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "noticias.json"
CACHE = ROOT / "data" / "cache_noticias.json"
SHEET_ID = os.environ.get("NOTICIAS_SHEET_ID", "").strip() or "1b9Fpy9QqN4Nu1duF0k7Ql2XbJByv1JXrRQMgWeaL1jQ"
CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid=0"
UA = ("Mozilla/5.0 (compatible; RepositorioDIGITALPODER/1.0; "
      "+https://github.com/digitalpoder/africa)")
REINTENTO_DIAS = 7  # una noticia sin imagen se vuelve a mirar cada semana
CACHE_V = 2         # sube este número para volver a buscar la imagen de todas las noticias
MSHOTS = "https://s.wordpress.com/mshots/v1/{}?w=1200&h=750"
CAPTURA_MIN = 35_000  # bytes; una captura más pequeña suele ser una página en blanco o de error
NO_FOTO = re.compile(r"logo|icon|sprite|avatar|banner|flag|bandeira|pixel|spacer|placeholder|"
                     r"publicidad|\bads?\b|share|social|whatsapp|facebook|twitter|emoji|gravatar", re.I)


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


def _meta_imagen(txt, final):
    for prop in ("og:image:secure_url", "og:image", "twitter:image", "twitter:image:src"):
        for tag in re.findall(r"<meta\b[^>]*>", txt, re.I):
            if re.search(r'(property|name)\s*=\s*["\']' + re.escape(prop) + r'["\']', tag, re.I):
                m = re.search(r'content\s*=\s*["\']([^"\']+)["\']', tag, re.I)
                if m:
                    img = urllib.parse.urljoin(final, html.unescape(m.group(1).strip()))
                    if img.startswith("http"):
                        return img
    return ""


def _foto_cuerpo(txt, final):
    """Primera foto plausible dentro del artículo (no logos, iconos ni banderas)."""
    m = re.search(r"<(article|main)\b.*?</\1>", txt, re.I | re.S)
    zona = m.group(0) if m else txt[txt.lower().find("<body"):]
    for tag in re.findall(r"<img\b[^>]*>", zona, re.I):
        src = ""
        for attr in ("data-src", "data-lazy-src", "src"):
            a = re.search(attr + r'\s*=\s*["\']([^"\']+)["\']', tag, re.I)
            if a and not a.group(1).startswith("data:"):
                src = html.unescape(a.group(1).strip())
                break
        if not src or not re.search(r"\.(jpe?g|png|webp)(\?|$)", src, re.I) or NO_FOTO.search(src + " " + tag):
            continue
        dims = [int(x) for x in re.findall(r'(?:width|height)\s*=\s*["\']?(\d+)', tag, re.I)]
        if dims and min(dims) < 200:
            continue
        return urllib.parse.urljoin(final, src)
    return ""


def _captura(url):
    """Devuelve (enlace, pendiente). mShots tarda unos segundos la primera vez."""
    cap = MSHOTS.format(urllib.parse.quote(url, safe=""))
    req = urllib.request.Request(cap, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        tipo, datos = r.headers.get_content_type(), r.read()
    if tipo == "image/jpeg" and len(datos) >= CAPTURA_MIN:
        return cap, False
    if tipo != "image/jpeg":  # imagen provisional «generando»: se mira en la próxima pasada
        return "", True
    return "", False          # captura casi vacía (página en blanco o de error)


def imagen_de(url):
    """Devuelve (imagen, tipo, pendiente) para una noticia sin imagen en la hoja."""
    try:
        data, charset, final = _get(url)
        txt = data[:900_000].decode(charset, "replace")
        img = _meta_imagen(txt, final)
        if img:
            return img, "og", False
        img = _foto_cuerpo(txt, final)
        if img:
            return img, "foto", False
    except Exception as e:
        print(f"  no se pudo leer la página ({e}); se prueba con una captura")
    img, pend = _captura(url)
    return img, ("cap" if img else ""), pend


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
        tipo = "hoja" if img.startswith("http") else ""
        if not tipo and enlace.startswith("http"):
            hit = cache.get(enlace) or {}
            dias = (hoy - datetime.date.fromisoformat(hit.get("fecha", "2000-01-01"))).days
            repetir = (hit.get("v") != CACHE_V
                       or (hit.get("pendiente") and hit.get("intentos", 0) < 6)
                       or (not hit.get("img") and dias >= REINTENTO_DIAS))
            if repetir:
                intentos = hit.get("intentos", 0) + 1 if hit.get("pendiente") else 1
                try:
                    found, t, pend = imagen_de(enlace)
                except Exception as e:
                    print(f"Sin imagen para «{titulo[:50]}»: {e}")
                    found, t, pend = "", "", False
                cache[enlace] = {"img": found, "tipo": t, "fecha": hoy.isoformat(), "v": CACHE_V,
                                 **({"pendiente": True, "intentos": intentos} if pend else {})}
                time.sleep(0.5)
            img, tipo = cache[enlace].get("img", ""), cache[enlace].get("tipo", "")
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
            it=tipo if img.startswith("http") else "",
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
    tipos = {}
    for n in noticias:
        tipos[n["it"] or "sin imagen"] = tipos.get(n["it"] or "sin imagen", 0) + 1
    print(f"{len(noticias)} noticias -> {OUT.name}  ({', '.join(f'{k}: {v}' for k, v in sorted(tipos.items()))})")


if __name__ == "__main__":
    main()
