import sys
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.colors import LinearSegmentedColormap
from donnees import get_kp
from lune import facteur_lune
from villes import latitude_magnetique, villes

# la nuit à étudier : python chaleur.py 2026-12-19 (par défaut : ce soir)
SOIR = pd.Timestamp(sys.argv[1]) if len(sys.argv) > 1 else pd.Timestamp.today().normalize()
URL_METEO = "https://api.open-meteo.com/v1/forecast"
MODELE = "icon_seamless"  # le meilleur sur les éclaircies, voir modeles.py
URL_PAYS = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
            "master/geojson/ne_50m_admin_0_countries.geojson")

# 1. une grille de points sur toute la Laponie
lons = np.arange(17, 32, 1.0)
lats = np.arange(64, 70.6, 0.5)
LON, LAT = np.meshgrid(lons, lats)

# 2. les nuages en chaque point, en un seul appel
params = {
    "latitude": ",".join(f"{x:.1f}" for x in LAT.ravel()),
    "longitude": ",".join(f"{x:.1f}" for x in LON.ravel()),
    "hourly": "cloud_cover",
    "models": MODELE,
    "start_date": f"{SOIR:%Y-%m-%d}",
    "end_date": f"{SOIR + pd.Timedelta('1D'):%Y-%m-%d}",
    "timezone": "UTC",
}
r = requests.get(URL_METEO, params=params, timeout=120)
r.raise_for_status()
points = r.json()
heures = pd.to_datetime(points[0]["hourly"]["time"])
nuages = np.array([p["hourly"]["cloud_cover"] for p in points], dtype=float)
nuages = nuages.T.reshape(len(heures), *LAT.shape)

# 3. le même score que dans score.py, mais sur toute la grille
kp = get_kp().set_index("heure")["kp"].reindex(heures, method="ffill")
lat_mag = latitude_magnetique(LAT, LON)

def hauteur_soleil(heure):
    d = np.radians(-23.44 * np.cos(2 * np.pi * (heure.day_of_year + 10) / 365))
    lon_soleil = 180 - 15 * heure.hour
    s = (np.sin(np.radians(LAT)) * np.sin(d)
         + np.cos(np.radians(LAT)) * np.cos(d) * np.cos(np.radians(LON - lon_soleil)))
    return np.degrees(np.arcsin(s))

def score(i):
    obscurite = np.clip((-6 - hauteur_soleil(heures[i])) / 6, 0, 1)
    ciel = 1 - nuages[i] / 100
    activite = np.clip((lat_mag - (66.5 - 2 * kp.iloc[i]) + 5) / 5, 0, 1)
    return 100 * obscurite * ciel * activite * facteur_lune(heures[i], LAT, LON)

# de 17h à 3h en Finlande = de 15h à 1h UTC
nuit = [i for i, h in enumerate(heures) if 15 <= (h - SOIR) / pd.Timedelta("1h") <= 25]
scores = {i: score(i) for i in nuit}

# 4. le dessin
FOND = "#050914"
vert = LinearSegmentedColormap.from_list("aurore", ["#0a1226", "#12a866", "#b4ff66"])
contours = []
for f in requests.get(URL_PAYS, timeout=60).json()["features"]:
    g = f["geometry"]
    for p in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
        contours.append(np.array(p[0]))

def dessiner(ax, valeurs, titre):
    ax.clear()
    image = ax.contourf(LON, LAT, valeurs, levels=np.arange(0, 101, 5), cmap=vert)
    for c in contours:
        ax.plot(c[:, 0], c[:, 1], color="#8a96b0", lw=0.8)
    for _, v in villes[villes["lat"] > 64].iterrows():
        ax.plot(v["lon"], v["lat"], "o", color="white", ms=4)
        ax.text(v["lon"] + 0.15, v["lat"] + 0.05, v["ville"], color="white", fontsize=8)
    ax.set_xlim(17, 31)
    ax.set_ylim(64, 70.5)
    ax.set_aspect(1 / np.cos(np.radians(67)))
    ax.set_facecolor(FOND)
    ax.tick_params(colors="white")
    ax.set_title(titre, color="white", fontsize=13)
    return image

# image fixe : le meilleur score de la nuit en chaque point
fig, ax = plt.subplots(figsize=(9, 10), facecolor=FOND)
image = dessiner(ax, np.max(list(scores.values()), axis=0),
                 f"Meilleur score de la nuit du {SOIR:%d/%m/%Y}")
barre = fig.colorbar(image, ax=ax, shrink=0.7)
barre.set_label("Score (0 à 100)", color="white")
barre.ax.tick_params(colors="white")
fig.savefig(f"chaleur_{SOIR:%d}.png", dpi=150, facecolor=FOND)

# animation : une image par heure
def image_heure(i):
    locale = heures[i] + pd.Timedelta("2h")
    dessiner(ax, scores[i], f"{locale:%d/%m à %Hh} (heure finlandaise), Kp = {kp.iloc[i]:.1f}")

film = FuncAnimation(fig, image_heure, frames=nuit)
film.save(f"nuit_{SOIR:%d}.gif", writer=PillowWriter(fps=2), dpi=90,
          savefig_kwargs={"facecolor": FOND})
print(f"Enregistré : chaleur_{SOIR:%d}.png et nuit_{SOIR:%d}.gif")