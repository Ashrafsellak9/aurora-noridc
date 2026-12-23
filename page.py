import io
import json
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from PIL import Image
from donnees import get_kp
from lune import facteur_lune, position
from villes import latitude_magnetique, villes

# du 17 décembre jusqu'à après-demain (la prévision du Kp ne va pas plus loin)
NUITS = pd.date_range("2026-12-17", pd.Timestamp.today().normalize() + pd.Timedelta("2D"))
OUEST, EST, SUD, NORD = 17, 31, 64, 70.5
URL_METEO = "https://api.open-meteo.com/v1/forecast"
MODELE = "icon_seamless"  # le meilleur sur les éclaircies, voir modeles.py ("best_match" avant)
URL_SAT = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
COUCHE = "VIIRS_NOAA20_DayNightBand_At_Sensor_Radiance"
URL_PAYS = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
            "master/geojson/ne_50m_admin_0_countries.geojson")
DOSSIER = Path("docs")
DOSSIER.mkdir(exist_ok=True)

# 1. les nuages sur toute la grille, pour toutes les nuits en un seul appel
lons = np.arange(OUEST, EST + 1, 1.0)
lats = np.arange(SUD, NORD + 0.1, 0.5)
LON, LAT = np.meshgrid(lons, lats)
params = {
    "latitude": ",".join(f"{x:.1f}" for x in LAT.ravel()),
    "longitude": ",".join(f"{x:.1f}" for x in LON.ravel()),
    "hourly": "cloud_cover",
    "models": MODELE,
    "start_date": f"{NUITS[0]:%Y-%m-%d}",
    "end_date": f"{NUITS[-1] + pd.Timedelta('1D'):%Y-%m-%d}",
    "timezone": "UTC",
}
r = requests.get(URL_METEO, params=params, timeout=180)
r.raise_for_status()
points = r.json()
heures = pd.to_datetime(points[0]["hourly"]["time"])
nuages = np.array([p["hourly"]["cloud_cover"] for p in points], dtype=float)
nuages = nuages.T.reshape(len(heures), *LAT.shape)
kp = get_kp().set_index("heure")["kp"].reindex(heures, method="ffill")

# 2. les quatre facteurs du score, comme dans chaleur.py (la page les multiplie)
lat_mag = latitude_magnetique(LAT, LON)

def facteurs(i):
    h = heures[i]
    d = np.radians(-23.44 * np.cos(2 * np.pi * (h.day_of_year + 10) / 365))
    lon_soleil = 180 - 15 * h.hour
    s = (np.sin(np.radians(LAT)) * np.sin(d)
         + np.cos(np.radians(LAT)) * np.cos(d) * np.cos(np.radians(LON - lon_soleil)))
    obscurite = np.clip((-6 - np.degrees(np.arcsin(s))) / 6, 0, 1)
    ciel = 1 - nuages[i] / 100
    activite = np.clip((lat_mag - (66.5 - 2 * kp.iloc[i]) + 5) / 5, 0, 1)
    noms = {"obscurite": obscurite, "ciel": ciel, "activite": activite,
            "lune": facteur_lune(h, LAT, LON)}
    return {nom: (100 * v).round().astype(int).tolist() for nom, v in noms.items()}

# 3. l'image satellite d'une nuit (None si elle n'existe pas encore)
def image_satellite(jour):
    p = {"SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.1.1", "LAYERS": COUCHE,
         "STYLES": "", "SRS": "EPSG:4326", "BBOX": f"{OUEST},{SUD},{EST},{NORD}",
         "WIDTH": 840, "HEIGHT": 1000, "FORMAT": "image/png", "TIME": f"{jour:%Y-%m-%d}"}
    r = requests.get(URL_SAT, params=p, timeout=120)
    if "image" not in r.headers.get("Content-Type", ""):
        return None
    img = Image.open(io.BytesIO(r.content)).convert("RGB")
    if np.array(img).std() < 1:
        return None
    nom = f"sat_{jour:%d}.jpg"
    img.save(DOSSIER / nom, quality=88)
    return nom

# 4. les côtes et frontières, coupées sur notre zone
def lignes_carte():
    lignes = []
    for f in requests.get(URL_PAYS, timeout=60).json()["features"]:
        g = f["geometry"]
        for p in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
            morceau = []
            for x, y in p[0]:
                if OUEST - 2 < x < EST + 2 and SUD - 1 < y < NORD + 1:
                    morceau.append([round(x, 2), round(y, 2)])
                else:
                    if len(morceau) > 1:
                        lignes.append(morceau)
                    morceau = []
            if len(morceau) > 1:
                lignes.append(morceau)
    return lignes

# 5. on range tout dans un fichier lu par la page
nuits = []
for jour in NUITS:
    print("Nuit du", f"{jour:%d/%m}")
    # de 16h à 7h en Finlande = de 14h à 5h UTC
    debut, fin = jour + pd.Timedelta("14h"), jour + pd.Timedelta("29h")
    etapes = []
    for i, h in enumerate(heures):
        if debut <= h <= fin:
            etapes.append({
                "utc": f"{h:%Y-%m-%dT%H:%M}",
                "locale": f"{h + pd.Timedelta('2h'):%Hh}",
                "kp": round(float(kp.iloc[i]), 1),
                **facteurs(i),
            })
    # part éclairée de la lune au milieu de la nuit
    phase = position(jour + pd.Timedelta("22h"))[3]
    eclairee = round(50 * (1 + np.cos(np.radians(phase))))
    nuits.append({"date": f"{jour:%Y-%m-%d}", "eclairee": int(eclairee), "satellite": image_satellite(jour), "heures": etapes})

dans_zone = villes[(villes["lat"] >= SUD) & (villes["lat"] <= NORD)]
donnees = {
    "zone": [OUEST, EST, SUD, NORD],
    "genere": f"{pd.Timestamp.now('UTC'):%Y-%m-%dT%H:%M}",
    "lons": lons.tolist(),
    "lats": lats.tolist(),
    "villes": dans_zone[["ville", "lat", "lon"]].values.tolist(),
    "carte": lignes_carte(),
    "nuits": nuits,
}
texte = json.dumps(donnees, ensure_ascii=False, separators=(",", ":"))
(DOSSIER / "data.js").write_text("const DATA = " + texte + ";", encoding="utf-8")
print("Données enregistrées dans docs/data.js")