import pandas as pd
from astral import Observer
from astral.sun import elevation
from lune import facteur_lune
from villes import villes

df = pd.read_csv("data/donnees.csv", parse_dates=["heure"])
df = df.merge(villes[["ville", "lat", "lon", "lat_mag"]], on="ville")

# 1. obscurité : 0 si le soleil est au-dessus de -6°, 1 s'il est sous -12°
def hauteur_soleil(ligne):
    lieu = Observer(ligne["lat"], ligne["lon"])
    return elevation(lieu, ligne["heure"].tz_localize("UTC").to_pydatetime())

df["soleil"] = df.apply(hauteur_soleil, axis=1).round(1)
df["obscurite"] = ((-6 - df["soleil"]) / 6).clip(0, 1)

# 2. ciel dégagé : 0 si tout est couvert, 1 si aucun nuage
df["ciel"] = 1 - df["nuages"] / 100

# 3. activité : 1 si la ville est sous l'anneau, 0 si elle est à plus de 5° au sud
bord_anneau = 66.5 - 2 * df["kp"]
df["activite"] = ((df["lat_mag"] - bord_anneau + 5) / 5).clip(0, 1)

# 4. lune : 1 si elle ne gêne pas, 0.5 pour une pleine lune au zénith
df["lune"] = df.apply(lambda l: facteur_lune(l["heure"], l["lat"], l["lon"]), axis=1).round(2)

df["sans_lune"] = (100 * df["obscurite"] * df["ciel"] * df["activite"]).round()
df["score"] = (df["obscurite"] * df["ciel"] * df["activite"] * df["lune"] * 100).round()
df.to_csv("data/scores.csv", index=False)

# meilleure heure de chaque nuit (une nuit va de midi à midi, en UTC)
df["nuit"] = (df["heure"] - pd.Timedelta("12h")).dt.date
meilleures = df.loc[df.groupby(["ville", "nuit"])["score"].idxmax()]

print(meilleures.pivot(index="nuit", columns="ville", values="score"))
print()
colonnes = ["ville", "heure", "kp", "nuages", "lune", "sans_lune", "score"]
print(meilleures.sort_values("score", ascending=False)[colonnes].head(10).to_string(index=False))