import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from matplotlib.colors import LinearSegmentedColormap
from villes import villes

URL_AURORE = "https://services.swpc.noaa.gov/json/ovation_aurora_latest.json"
URL_TERRE = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
             "master/geojson/ne_110m_land.geojson")
LON_BAS = 20  # la longitude placée en bas de l'image

def polaire(lon, lat):
    # l'angle vient de la longitude, le rayon est la distance au pôle Nord
    return np.radians(np.asarray(lon) - LON_BAS), 90 - np.asarray(lat)

# 1. la grille d'aurores de la NOAA : [longitude, latitude, valeur]
r = requests.get(URL_AURORE, timeout=60)
r.raise_for_status()
donnees = r.json()
heure = pd.to_datetime(donnees["Forecast Time"])
df = pd.DataFrame(donnees["coordinates"], columns=["lon", "lat", "aurore"])
grille = df[df["lat"] >= 45].pivot(index="lat", columns="lon", values="aurore")
grille[360] = grille[0]  # on referme le cercle

# 2. la hauteur du soleil partout, pour séparer le jour et la nuit
lon, lat = np.meshgrid(grille.columns, grille.index)
declinaison = np.radians(-23.44 * np.cos(2 * np.pi * (heure.dayofyear + 10) / 365))
lon_soleil = 180 - 15 * (heure.hour + heure.minute / 60)
sin_h = (np.sin(np.radians(lat)) * np.sin(declinaison)
         + np.cos(np.radians(lat)) * np.cos(declinaison) * np.cos(np.radians(lon - lon_soleil)))
soleil = np.degrees(np.arcsin(sin_h))

# 3. le dessin
FOND = "#050914"
couleurs = LinearSegmentedColormap.from_list(
    "aurore", ["#0a1226", "#12a866", "#b4ff66", "#ff4db3"])

fig, ax = plt.subplots(figsize=(10, 11), subplot_kw={"projection": "polar"}, facecolor=FOND)
ax.set_facecolor("#0a1226")
ax.set_theta_zero_location("S")

terre = requests.get(URL_TERRE, timeout=60).json()
for f in terre["features"]:
    contour = np.array(f["geometry"]["coordinates"][0])
    if contour[:, 1].max() > 45:
        ax.plot(*polaire(contour[:, 0], contour[:, 1]), color="#8a96b0", lw=0.7, zorder=3)

theta, rayon = polaire(lon, lat)
ax.contourf(theta, rayon, soleil, levels=[-6, 90], colors=["#ffd27a"], alpha=0.15, zorder=2)
image = ax.pcolormesh(theta, rayon, grille.values, cmap=couleurs, shading="gouraud",
                      vmin=0, vmax=max(20, grille.values.max()))

for _, v in villes.iterrows():
    if v["ville"] in ["Rovaniemi", "Tromsø", "Helsinki", "Stockholm"]:
        t, d = polaire(v["lon"], v["lat"])
        gauche = v["ville"] == "Stockholm"  # sinon le nom touche celui de Helsinki
        ax.plot(t, d, "o", color="white", ms=4, zorder=4)
        ax.annotate(v["ville"], (t, d), xytext=(-6 if gauche else 6, -3),
                    textcoords="offset points", ha="right" if gauche else "left",
                    color="white", fontsize=9, zorder=4)

ax.set_ylim(0, 45)
ax.set_xticks([])
ax.set_yticks([10, 20, 30, 40], ["80°N", "70°N", "60°N", "50°N"], color="#8a96b0", fontsize=8)
ax.grid(color="#33415f", lw=0.4)
ax.spines["polar"].set_color("#33415f")

barre = fig.colorbar(image, ax=ax, orientation="horizontal", shrink=0.5, pad=0.04)
barre.set_label("Intensité prévue (modèle OVATION, NOAA)", color="white")
barre.ax.tick_params(colors="white")
ax.set_title(f"L'anneau des aurores vu du pôle Nord\n{heure:%d/%m/%Y à %H:%M} UTC",
             color="white", fontsize=16, pad=16)

fig.savefig("anneau.png", dpi=200, facecolor=FOND, bbox_inches="tight")
print("Image enregistrée dans anneau.png")

for _, v in villes.iterrows():
    valeur = grille.loc[round(v["lat"]), round(v["lon"])]
    print(f"{v['ville']:<10} {valeur}")