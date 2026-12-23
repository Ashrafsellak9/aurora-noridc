import xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

URL = "https://opendata.fmi.fi/wfs"
URL_PAYS = ("https://raw.githubusercontent.com/nvkelso/natural-earth-vector/"
            "master/geojson/ne_50m_admin_0_countries.geojson")
LAT, LON = 66.50, 25.73  # Rovaniemi, départ du tour
NS = {"b": "http://xml.fmi.fi/schema/wfs/2.0", "gml": "http://www.opengis.net/gml/3.2"}

# le tour : de 17h à 3h en heure finlandaise, soit 15h à 1h UTC
SOIR = pd.Timestamp("2026-12-19")
debut = SOIR + pd.Timedelta("15h")
fin = SOIR + pd.Timedelta("25h")

params = {
    "service": "WFS", "version": "2.0.0", "request": "getFeature",
    "storedquery_id": "fmi::observations::weather::simple",
    "bbox": "19,64,31,70.5", "parameters": "n_man",
    "starttime": f"{debut:%Y-%m-%dT%H:%M:%SZ}", "endtime": f"{fin:%Y-%m-%dT%H:%M:%SZ}",
    "timestep": 60,
}
r = requests.get(URL, params=params, timeout=120)
r.raise_for_status()

lignes = []
for e in ET.fromstring(r.content).iter("{http://xml.fmi.fi/schema/wfs/2.0}BsWfsElement"):
    lat, lon = map(float, e.find(".//gml:pos", NS).text.split())
    lignes.append([lat, lon, e.find("b:Time", NS).text, float(e.find("b:ParameterValue", NS).text)])

obs = pd.DataFrame(lignes, columns=["lat", "lon", "heure", "nuages"])
obs = obs[obs["nuages"] <= 8]
obs["heure"] = pd.to_datetime(obs["heure"]).dt.tz_convert("Europe/Helsinki").dt.tz_localize(None)

# distance à vol d'oiseau depuis Rovaniemi (haversine)
p1, p2 = np.radians(LAT), np.radians(obs["lat"])
a = (np.sin((p2 - p1) / 2) ** 2
     + np.cos(p1) * np.cos(p2) * np.sin(np.radians(obs["lon"] - LON) / 2) ** 2)
obs["km"] = (2 * 6371 * np.arcsin(np.sqrt(a))).round().astype(int)

# pour chaque station, on garde l'heure la plus dégagée du tour
mieux = obs.loc[obs.groupby(["lat", "lon"])["nuages"].idxmin()].sort_values(["nuages", "km"])
mieux.to_csv("data/tour.csv", index=False)
print(mieux[["km", "lat", "lon", "heure", "nuages"]].head(15).to_string(index=False))

plt.style.use("dark_background")
fig, ax = plt.subplots(figsize=(10, 11))
for f in requests.get(URL_PAYS, timeout=60).json()["features"]:
    g = f["geometry"]
    polygones = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    for p in polygones:
        contour = np.array(p[0])
        ax.plot(contour[:, 0], contour[:, 1], color="#6b7a99", lw=0.8)

# cercles de distance : 1 degré de latitude = 111 km
angle = np.linspace(0, 2 * np.pi, 200)
for km in [100, 200, 300]:
    ax.plot(LON + km / (111 * np.cos(np.radians(LAT))) * np.cos(angle),
            LAT + km / 111 * np.sin(angle), "--", color="white", lw=0.7, alpha=0.5)
    ax.text(LON, LAT + km / 111, f"{km} km", ha="center", va="bottom", fontsize=8, alpha=0.7)

points = ax.scatter(mieux["lon"], mieux["lat"], c=mieux["nuages"], cmap="viridis_r",
                    vmin=0, vmax=8, s=130, edgecolors="white", zorder=3)
ax.plot(LON, LAT, "*", color="red", ms=16, zorder=4)
ax.text(LON + 0.25, LAT + 0.08, "Rovaniemi", color="red", zorder=4)

ax.set_xlim(17, 32)
ax.set_ylim(64, 70.5)
ax.set_aspect(1 / np.cos(np.radians(67)))
ax.set_title(f"Où le ciel s'est-il dégagé pendant le tour ?\nNuit du {SOIR:%d/%m/%Y}, de 17h à 3h (heure finlandaise)")
fig.colorbar(points, label="Minimum de nuages, de 0 (dégagé) à 8 (couvert)", shrink=0.7)
fig.tight_layout()
nom = f"tour_{SOIR:%d}.png"
fig.savefig(nom, dpi=150)
print("Image enregistrée dans", nom)