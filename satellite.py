import io
import re
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
from PIL import Image
from villes import villes

URL = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
OUEST, SUD, EST, NORD = 10, 58, 36, 72  # zone affichée
JOURS = pd.date_range("2026-12-17", "2026-12-22")

def chercher_couches():
    # on demande à la NASA la liste des couches de nuit disponibles
    params = {"SERVICE": "WMS", "REQUEST": "GetCapabilities", "VERSION": "1.1.1"}
    r = requests.get(URL, params=params, timeout=120)
    r.raise_for_status()
    noms = re.findall(r"<Name>([^<]*DayNightBand[^<]*)</Name>", r.text)
    return [n for n in dict.fromkeys(noms) if "Hourly" not in n]

def get_image(couche, jour):
    params = {
        "SERVICE": "WMS", "REQUEST": "GetMap", "VERSION": "1.1.1",
        "LAYERS": couche, "STYLES": "", "SRS": "EPSG:4326",
        "BBOX": f"{OUEST},{SUD},{EST},{NORD}",
        "WIDTH": 1040, "HEIGHT": 1200,
        "FORMAT": "image/png", "TIME": f"{jour:%Y-%m-%d}",
    }
    r = requests.get(URL, params=params, timeout=120)
    if "image" not in r.headers.get("Content-Type", ""):
        return None
    img = np.array(Image.open(io.BytesIO(r.content)).convert("RGB"))
    return img if img.std() > 1 else None  # image vide = pas de données

couches = chercher_couches()
print("Couches trouvées :", couches)

# on garde la couche qui a le plus d'images sur la période
images = {}
for couche in couches:
    essai = {j: get_image(couche, j) for j in JOURS}
    nb = sum(img is not None for img in essai.values())
    print(couche, ":", nb, "images")
    if nb > sum(img is not None for img in images.values()):
        images, choix = essai, couche

if not images:
    raise SystemExit("Aucune image trouvée")

plt.style.use("dark_background")
fig, axes = plt.subplots(2, 3, figsize=(14, 14))
for ax, (jour, img) in zip(axes.flat, images.items()):
    ax.set_title(f"{jour:%d/%m/%Y}")
    ax.set_xlim(OUEST, EST)
    ax.set_ylim(SUD, NORD)
    # à 65° nord, un degré de longitude est plus court qu'un degré de latitude
    ax.set_aspect(1 / np.cos(np.radians(65)))
    if img is None:
        ax.text(23, 65, "pas d'image", ha="center")
        continue
    ax.imshow(img, extent=[OUEST, EST, SUD, NORD], aspect=ax.get_aspect())
    for _, v in villes.iterrows():
        rouge = v["ville"] == "Rovaniemi"
        ax.plot(v["lon"], v["lat"], "o", ms=5, mfc="none", mec="red" if rouge else "cyan")
        if v["ville"] in ["Rovaniemi", "Tromsø", "Helsinki", "Stockholm"]:
            ax.text(v["lon"] + 0.5, v["lat"], v["ville"], fontsize=8, color="red" if rouge else "cyan")

fig.suptitle(f"La nuit vue par satellite\nNASA GIBS, {choix}", fontsize=14)
fig.tight_layout()
fig.savefig("satellite.png", dpi=150)
print("Image enregistrée dans satellite.png")