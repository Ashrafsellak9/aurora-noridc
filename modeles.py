import time
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests

URL = "https://api.open-meteo.com/v1/forecast"
MODELES = {
    "best_match": "Actuel (choix automatique)",
    "ecmwf_ifs": "ECMWF 9 km (Europe)",
    "ecmwf_ifs025": "ECMWF 25 km (Europe)",
    "metno_seamless": "MET Nordic (Norvège)",
    "dmi_seamless": "HARMONIE DMI (Danemark)",
    "knmi_seamless": "HARMONIE KNMI (Pays-Bas)",
    "icon_seamless": "ICON (Allemagne)",
    "ukmo_seamless": "UKMO (Royaume-Uni)",
    "meteofrance_seamless": "Météo-France",
    "gfs_seamless": "GFS (États-Unis)",
}

# les mesures des stations, déjà préparées par validation.py
obs = pd.read_csv("data/validation.csv", parse_dates=["heure"])
stations = obs[["lat", "lon"]].drop_duplicates().reset_index(drop=True)

def telecharger(modele, variables="cloud_cover"):
    params = {
        "latitude": ",".join(stations["lat"].astype(str)),
        "longitude": ",".join(stations["lon"].astype(str)),
        "hourly": variables, "models": modele, "timezone": "UTC",
        "start_date": f"{obs['heure'].min():%Y-%m-%d}",
        "end_date": f"{obs['heure'].max():%Y-%m-%d}",
    }
    r = requests.get(URL, params=params, timeout=180)
    if r.status_code != 200:
        return None, r.text[:120]
    morceaux = []
    for (_, s), p in zip(stations.iterrows(), r.json()):
        h = pd.DataFrame(p["hourly"])
        h["lat"], h["lon"] = s["lat"], s["lon"]
        h["heure"] = pd.to_datetime(h["time"])
        morceaux.append(h)
    return pd.concat(morceaux), None

# 1. une colonne par modèle, en huitièmes de ciel
df = obs[["lat", "lon", "heure", "mesure"]].copy()
for code, nom in MODELES.items():
    donnees, erreur = telecharger(code)
    if erreur:
        print("Ignoré :", nom, "->", erreur)
        continue
    donnees[nom] = pd.to_numeric(donnees["cloud_cover"]) * 8 / 100
    if donnees[nom].isna().mean() > 0.1:
        print("Ignoré :", nom, "-> trop de données manquantes")
        continue
    df = df.merge(donnees[["lat", "lon", "heure", nom]], on=["lat", "lon", "heure"])
    print("Chargé :", nom)
    time.sleep(2)

# deux idées en plus : la moyenne de tous, et le modèle actuel sans les nuages hauts
noms = [c for c in df.columns if c not in ["lat", "lon", "heure", "mesure"]]
df["Moyenne des modèles"] = df[noms].mean(axis=1)
couches, erreur = telecharger("best_match", "cloud_cover_low,cloud_cover_mid")
if not erreur:
    nom = "Actuel, sans nuages hauts"
    couches[nom] = couches[["cloud_cover_low", "cloud_cover_mid"]].max(axis=1, skipna=False) * 8 / 100
    if couches[nom].isna().mean() <= 0.1:
        df = df.merge(couches[["lat", "lon", "heure", nom]], on=["lat", "lon", "heure"])
df = df.dropna()  # tous les modèles sont jugés sur les mêmes heures
noms = [c for c in df.columns if c not in ["lat", "lon", "heure", "mesure"]]

# 2. on choisit sur une nuit sur deux, et on vérifie sur les autres
nuit = (df["heure"] - pd.Timedelta("12h")).dt.day
choix, test = df[nuit % 2 == 1], df[nuit % 2 == 0]

def notes(d, nom):
    vrai, prevu = d["mesure"] <= 4, d[nom] <= 4
    a, b, c = (vrai & prevu).sum(), (vrai & ~prevu).sum(), (~vrai & prevu).sum()
    return {
        "trouvées": 100 * a / (a + b) if a + b else np.nan,       # rappel
        "vraies": 100 * a / (a + c) if a + c else np.nan,         # précision
        "CSI": 100 * a / (a + b + c) if a + b + c else np.nan,    # note globale
    }

resultats = pd.DataFrame([
    {"modèle": n, **notes(df, n),
     "CSI choix": notes(choix, n)["CSI"], "CSI test": notes(test, n)["CSI"]} for n in noms
]).sort_values("CSI choix", ascending=False)
resultats.to_csv("data/modeles.csv", index=False)

def eclaircies(d):
    return int((d["mesure"] <= 4).sum())

print()
print(f"{len(df)} comparaisons communes, {eclaircies(df)} éclaircies mesurées")
print(f"Nuits de choix : {eclaircies(choix)} éclaircies. Nuits de test : {eclaircies(test)} éclaircies.")
print()
print(resultats.round(0).to_string(index=False))
print()
print("Meilleur sur les nuits de choix :", resultats.iloc[0]["modèle"])

# 3. le graphique
r = resultats.iloc[::-1]
FOND, ENCRE = "#e2e9f0", "#10243a"
fig, axes = plt.subplots(1, 2, figsize=(12, 0.5 * len(r) + 2), sharey=True, facecolor=FOND)
for ax, col, titre in zip(axes, ["trouvées", "vraies"],
                          ["Éclaircies réelles trouvées", "Éclaircies annoncées qui sont vraies"]):
    couleurs = ["#f5a138" if n.startswith("Actuel (") else "#20827a" for n in r["modèle"]]
    ax.barh(r["modèle"], r[col].fillna(0), color=couleurs)
    for i, v in enumerate(r[col]):
        ax.text((0 if np.isnan(v) else v) + 1.5, i, "aucune" if np.isnan(v) else f"{v:.0f} %",
                va="center", color=ENCRE)
    ax.set_xlim(0, 112)
    ax.set_xticks([])
    ax.set_facecolor(FOND)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=ENCRE)
    ax.set_title(titre, loc="left", color=ENCRE, fontsize=12)
fig.suptitle("Quel modèle météo voit le mieux les éclaircies ?", color=ENCRE,
             fontsize=16, x=0.01, ha="left")
fig.tight_layout()
fig.savefig("modeles.png", dpi=160, facecolor=FOND)
print("Image enregistrée dans modeles.png")