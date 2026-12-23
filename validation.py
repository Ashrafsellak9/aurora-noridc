import xml.etree.ElementTree as ET
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from matplotlib.colors import LinearSegmentedColormap

URL_FMI = "https://opendata.fmi.fi/wfs"
URL_METEO = "https://api.open-meteo.com/v1/forecast"
NS = {"b": "http://xml.fmi.fi/schema/wfs/2.0", "gml": "http://www.opengis.net/gml/3.2"}
DEBUT = pd.Timestamp("2026-12-17 14:00")
FIN = min(pd.Timestamp("2026-12-23 14:00"), pd.Timestamp.now("UTC").tz_localize(None).floor("h"))

# 1. les nuages mesurés par les stations, de 0 à 8
params = {
    "service": "WFS", "version": "2.0.0", "request": "getFeature",
    "storedquery_id": "fmi::observations::weather::simple",
    "bbox": "20,64,31,70.5", "parameters": "n_man", "timestep": 60,
    "starttime": f"{DEBUT:%Y-%m-%dT%H:%M:%SZ}", "endtime": f"{FIN:%Y-%m-%dT%H:%M:%SZ}",
}
r = requests.get(URL_FMI, params=params, timeout=180)
r.raise_for_status()
lignes = []
for e in ET.fromstring(r.content).iter("{http://xml.fmi.fi/schema/wfs/2.0}BsWfsElement"):
    lat, lon = map(float, e.find(".//gml:pos", NS).text.split())
    lignes.append([lat, lon, e.find("b:Time", NS).text, float(e.find("b:ParameterValue", NS).text)])
obs = pd.DataFrame(lignes, columns=["lat", "lon", "heure", "mesure"])
obs = obs[obs["mesure"] <= 8]
obs["heure"] = pd.to_datetime(obs["heure"]).dt.tz_localize(None)

# 2. les nuages du modèle aux mêmes endroits
stations = obs[["lat", "lon"]].drop_duplicates().reset_index(drop=True)
params = {
    "latitude": ",".join(stations["lat"].astype(str)),
    "longitude": ",".join(stations["lon"].astype(str)),
    "hourly": "cloud_cover", "timezone": "UTC",
    "start_date": f"{DEBUT:%Y-%m-%d}", "end_date": f"{FIN:%Y-%m-%d}",
}
r = requests.get(URL_METEO, params=params, timeout=180)
r.raise_for_status()
morceaux = []
for (_, s), p in zip(stations.iterrows(), r.json()):
    morceaux.append(pd.DataFrame({"lat": s["lat"], "lon": s["lon"],
                                  "heure": pd.to_datetime(p["hourly"]["time"]),
                                  "modele": np.array(p["hourly"]["cloud_cover"], dtype=float) * 8 / 100}))
df = obs.merge(pd.concat(morceaux), on=["lat", "lon", "heure"]).dropna()

# on garde les heures de nuit, comme dans la page (14h à 5h UTC)
df = df[(df["heure"].dt.hour >= 14) | (df["heure"].dt.hour <= 5)]
df.to_csv("data/validation.csv", index=False)

# 3. les chiffres : une "éclaircie" = la moitié du ciel ou moins est couverte
vrai, prevu = df["mesure"] <= 4, df["modele"] <= 4
trouvees = (vrai & prevu).sum()
ratees = (vrai & ~prevu).sum()
fausses = (~vrai & prevu).sum()
couvert = (~vrai & ~prevu).sum()

def pct(a, b):
    return f"{100 * a / b:.0f} %" if b else "aucun cas"

print(f"{len(df)} comparaisons, {len(stations)} stations")
print(f"Éclaircies mesurées et trouvées : {trouvees}")
print(f"Éclaircies ratées               : {ratees}")
print(f"Fausses éclaircies              : {fausses}")
print(f"Ciel couvert, bien vu           : {couvert}")
print()
print("Modèle et stations d'accord     :", pct(trouvees + couvert, len(df)))
print("En disant toujours « couvert »  :", pct((~vrai).sum(), len(df)))
print("Éclaircies réelles trouvées     :", pct(trouvees, trouvees + ratees))
print("Éclaircies annoncées et vraies  :", pct(trouvees, trouvees + fausses))
print(f"Erreur moyenne                  : {(df['modele'] - df['mesure']).abs().mean():.1f} huitièmes")
print(f"Biais (modèle - mesure)         : {(df['modele'] - df['mesure']).mean():+.1f} huitièmes")

# 4. le graphique : pour chaque valeur mesurée, ce que disait le modèle
table = pd.crosstab(df["modele"].round().astype(int), df["mesure"].round().astype(int))
table = table.reindex(index=range(8, -1, -1), columns=range(9), fill_value=0)
part = 100 * table / table.sum().replace(0, np.nan)
FOND, ENCRE = "#e2e9f0", "#10243a"
couleurs = LinearSegmentedColormap.from_list("bleu", ["#d3dee8", "#20827a", "#14263c"])
fig, ax = plt.subplots(figsize=(8.5, 7.5), facecolor=FOND)
ax.imshow(part.fillna(0), cmap=couleurs, vmin=0, vmax=100)
for i in range(9):
    for j in range(9):
        if table.iloc[i, j]:
            ax.text(j, i, f"{part.iloc[i, j]:.0f} %", ha="center", va="center", fontsize=10,
                    color="white" if part.iloc[i, j] > 35 else ENCRE)
ax.plot([-0.5, 8.5], [8.5, -0.5], color="#f5a138", lw=2)
ax.set_xticks(range(9), [f"{i}\n({table[i].sum()})" for i in range(9)], color=ENCRE)
ax.set_yticks(range(9), range(8, -1, -1), color=ENCRE)
ax.set_xlabel("Mesuré par la station, en huitièmes de ciel (nombre de cas)", color=ENCRE)
ax.set_ylabel("Donné par le modèle", color=ENCRE)
ax.tick_params(length=0)
ax.spines[:].set_visible(False)
ax.set_title("Le modèle météo voit-il les bonnes éclaircies ?", loc="left", color=ENCRE, fontsize=16, pad=30)
ax.text(0, 1.03, "Sur la ligne orange, le modèle et la station sont d'accord",
        transform=ax.transAxes, color="#455c73")
fig.tight_layout()
fig.savefig("validation.png", dpi=160, facecolor=FOND)
print("Image enregistrée dans validation.png")