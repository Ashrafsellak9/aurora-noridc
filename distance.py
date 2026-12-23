import json
import sys
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap
from villes import villes

# ville de départ : python distance.py Kiruna (par défaut : Rovaniemi)
DEPART = sys.argv[1] if len(sys.argv) > 1 else "Rovaniemi"
RAYONS = np.arange(0, 401, 50)
SEUIL = 50  # à partir de quel score on considère que ça vaut le coup

# on reprend les données déjà préparées pour la page web
texte = Path("docs/data.js").read_text(encoding="utf-8")
data = json.loads(texte[len("const DATA = "):].rstrip(";\n"))
LON, LAT = np.meshgrid(data["lons"], data["lats"])

# distance à vol d'oiseau entre la ville et chaque point de la grille (haversine)
v = villes[villes["ville"] == DEPART].iloc[0]
p1, p2 = np.radians(v["lat"]), np.radians(LAT)
a = (np.sin((p2 - p1) / 2) ** 2
     + np.cos(p1) * np.cos(p2) * np.sin(np.radians(LON - v["lon"]) / 2) ** 2)
km = 2 * 6371 * np.arcsin(np.sqrt(a))

# pour chaque nuit : le meilleur score atteignable sans dépasser chaque distance
tableau, noms = [], []
for nuit in data["nuits"]:
    scores = [np.array(h["obscurite"]) * np.array(h["ciel"]) * np.array(h["activite"])
              * np.array(h["lune"]) / 1e6 for h in nuit["heures"]]
    meilleur = np.max(scores, axis=0)  # meilleur score de la nuit en chaque point
    ligne = [meilleur[km <= max(r, km.min())].max() for r in RAYONS]
    tableau.append(ligne)
    prevision = nuit["heures"][-1]["utc"] > data["genere"]
    noms.append(f"{int(nuit['date'][8:])} déc." + (" (prévision)" if prevision else ""))

    assez = km[meilleur >= SEUIL]
    reponse = f"{assez.min():.0f} km" if assez.size else "nulle part dans la zone"
    print(f"{noms[-1]:<22} score de {SEUIL} atteint à : {reponse}")

# le graphique
tableau = np.array(tableau)
FOND, ENCRE = "#e2e9f0", "#10243a"
couleurs = LinearSegmentedColormap.from_list(
    "aurore", ["#14263c", "#184e62", "#20827a", "#76be84", "#f0f4b2"])
fig, ax = plt.subplots(figsize=(10, 0.55 * len(noms) + 2.2), facecolor=FOND)
ax.imshow(tableau, cmap=couleurs, vmin=0, vmax=100, aspect="auto")
for i in range(tableau.shape[0]):
    for j in range(tableau.shape[1]):
        ax.text(j, i, f"{tableau[i, j]:.0f}", ha="center", va="center", fontsize=11,
                color=ENCRE if tableau[i, j] > 55 else "white")
ax.set_xticks(range(len(RAYONS)), ["sur place"] + [f"{r} km" for r in RAYONS[1:]], color=ENCRE)
ax.set_yticks(range(len(noms)), noms, color=ENCRE)
ax.set_xticks(np.arange(-0.5, len(RAYONS)), minor=True)
ax.set_yticks(np.arange(-0.5, len(noms)), minor=True)
ax.grid(which="minor", color=FOND, lw=2)
ax.tick_params(which="both", length=0)
ax.spines[:].set_visible(False)
ax.set_title(f"Jusqu'où aller depuis {DEPART} pour voir une aurore ?",
             loc="left", color=ENCRE, fontsize=16, pad=30)
ax.text(0, 1.03, "Meilleur score de la nuit sans dépasser cette distance, à vol d'oiseau",
        transform=ax.transAxes, color="#455c73")
fig.tight_layout()
nom = f"distance_{DEPART}.png"
fig.savefig(nom, dpi=160, facecolor=FOND)
print("Image enregistrée dans", nom)