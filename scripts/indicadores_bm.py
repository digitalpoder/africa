"""Descarga indicadores de digitalización del Banco Mundial y los guarda en data/indicadores_bm.json.

Uso:  python scripts/indicadores_bm.py [--forzar]

Fuente: API pública de los World Development Indicators (https://api.worldbank.org/v2).
Recoge Guinea-Bisáu, Cabo Verde, África Occidental y Central y África Subsahariana.
Los indicadores de uso de internet y móvil vienen de la UIT, los de cuentas del
Global Findex, los de electricidad del programa ESMAP/SDG7 y los laborales de la OIT.

Para no cargar la API, solo descarga si el archivo tiene más de 7 días (o con --forzar).
Si un indicador falla, se conserva la serie anterior; la web nunca se queda sin datos.
"""
import datetime, json, pathlib, sys, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "indicadores_bm.json"
API = "https://api.worldbank.org/v2/country/{paises}/indicator/{codigo}?format=json&per_page=5000&date=2000:2030"
UA = "RepositorioDIGITALPODER/1.0 (https://github.com/digitalpoder/africa)"
DIAS = 7

PAISES = {"GNB": "Guinea-Bisáu", "CPV": "Cabo Verde", "AFW": "África Occidental y Central", "SSF": "África Subsahariana"}
# Código ISO de 2 letras que usa data.worldbank.org en sus enlaces
ISO2 = {"GNB": "GW", "CPV": "CV", "AFW": "ZI", "SSF": "ZG"}

INDICADORES = {
    # Conectividad (UIT)
    "IT.NET.USER.ZS":    ("Personas que usan internet", "% de la población", "UIT"),
    "IT.NET.USER.FE.ZS": ("Mujeres que usan internet", "% de la población femenina", "UIT"),
    "IT.NET.USER.MA.ZS": ("Hombres que usan internet", "% de la población masculina", "UIT"),
    "IT.CEL.SETS.P2":    ("Líneas de telefonía móvil", "por cada 100 habitantes", "UIT"),
    "IT.NET.BBND.P2":    ("Banda ancha fija", "suscripciones por cada 100 habitantes", "UIT"),
    # Infraestructura (SDG7 / ESMAP)
    "EG.ELC.ACCS.ZS":    ("Acceso a la electricidad", "% de la población", "Banco Mundial, SDG7"),
    "EG.ELC.ACCS.UR.ZS": ("Acceso a la electricidad, zonas urbanas", "% de la población urbana", "Banco Mundial, SDG7"),
    "EG.ELC.ACCS.RU.ZS": ("Acceso a la electricidad, zonas rurales", "% de la población rural", "Banco Mundial, SDG7"),
    # Inclusión financiera (Global Findex)
    "FX.OWN.TOTL.ZS":    ("Titularidad de cuenta", "% de la población de 15 años o más", "Global Findex"),
    "FX.OWN.TOTL.FE.ZS": ("Titularidad de cuenta, mujeres", "% de las mujeres de 15 años o más", "Global Findex"),
    "FX.OWN.TOTL.MA.ZS": ("Titularidad de cuenta, hombres", "% de los hombres de 15 años o más", "Global Findex"),
    # Trabajo (OIT, estimaciones modeladas)
    "SL.TLF.CACT.FE.ZS": ("Participación laboral, mujeres", "% de las mujeres de 15 años o más", "OIT"),
    "SL.TLF.CACT.MA.ZS": ("Participación laboral, hombres", "% de los hombres de 15 años o más", "OIT"),
    "SL.EMP.SELF.FE.ZS": ("Trabajo por cuenta propia, mujeres", "% del empleo femenino", "OIT"),
    "SL.EMP.SELF.MA.ZS": ("Trabajo por cuenta propia, hombres", "% del empleo masculino", "OIT"),
    # Contexto
    "SP.POP.TOTL":       ("Población", "habitantes", "Banco Mundial"),
    "SP.URB.TOTL.IN.ZS": ("Población urbana", "% de la población", "Banco Mundial"),
    "NY.GDP.PCAP.CD":    ("PIB por habitante", "US$ corrientes", "Banco Mundial"),
}


def _get(url):
    for intento in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            if intento == 2:
                raise
            print(f"  reintento ({e})")
            time.sleep(4 * (intento + 1))


def descargar(codigo):
    data = _get(API.format(paises=";".join(PAISES), codigo=codigo))
    if not isinstance(data, list) or len(data) < 2:
        raise ValueError(f"respuesta inesperada: {str(data)[:200]}")
    meta, filas = data[0], data[1] or []
    series = {}
    for f in filas:
        iso = f.get("countryiso3code") or ""
        if iso not in PAISES or f.get("value") is None:
            continue
        try:
            series.setdefault(iso, []).append([int(f["date"]), round(float(f["value"]), 2)])
        except (TypeError, ValueError):
            continue
    for v in series.values():
        v.sort()
    return series, meta.get("lastupdated", "")


def main(forzar=False):
    anterior = {}
    if OUT.exists():
        try:
            anterior = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            anterior = {}
    if anterior.get("consultado") and not forzar:
        dias = (datetime.date.today() - datetime.date.fromisoformat(anterior["consultado"][:10])).days
        if dias < DIAS:
            print(f"Indicadores del Banco Mundial consultados hace {dias} días: no se vuelven a descargar.")
            return

    viejas = anterior.get("series", {})
    series, errores, ultima = {}, 0, ""
    for codigo, (nombre, unidad, fuente) in INDICADORES.items():
        try:
            datos, upd = descargar(codigo)
            ultima = max(ultima, upd or "")
            if not datos and codigo in viejas:
                datos = viejas[codigo]["datos"]
            series[codigo] = dict(nombre=nombre, unidad=unidad, fuente=fuente, datos=datos)
            print(f"{codigo}: {sum(len(v) for v in datos.values())} valores")
        except Exception as e:
            errores += 1
            print(f"{codigo}: falló ({e}); se conserva la serie anterior")
            if codigo in viejas:
                series[codigo] = viejas[codigo]
        time.sleep(0.5)

    if errores == len(INDICADORES):
        print("No se pudo descargar ningún indicador: se mantiene el archivo anterior.")
        return
    # «consultado» marca la última descarga (como mucho una por semana, así que la
    # web se republica a lo sumo una vez por semana por este motivo).
    nuevo = dict(series=series, paises=PAISES, iso2=ISO2, bm_actualizado=ultima,
                 consultado=datetime.date.today().isoformat())
    OUT.write_text(json.dumps(nuevo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(series)} indicadores -> {OUT.name} ({errores} errores)")


if __name__ == "__main__":
    main(forzar="--forzar" in sys.argv)
