import pandas as pd
import requests
from villes import villes

URL_METEO = "https://api.open-meteo.com/v1/forecast"
v = villes[villes["ville"] == "Rovaniemi"].iloc[0]

params = {
    "latitude": v["lat"],
    "longitude": v["lon"],
    "hourly": "cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high",
    "past_days": 8,
    "forecast_days": 3,
    "timezone": "UTC",
}
r = requests.get(URL_METEO, params=params, timeout=30)
r.raise_for_status()
df = pd.DataFrame(r.json()["hourly"])
df.columns = ["heure", "total", "bas", "moyen", "haut"]
df["heure"] = pd.to_datetime(df["heure"])

# on garde le soir et la nuit : de 16h à 4h UTC
nuit = df[(df["heure"].dt.hour >= 16) | (df["heure"].dt.hour <= 4)]

print(nuit[["total", "bas", "moyen", "haut"]].describe().round(0))
print()
print("Les heures les plus dégagées :")
print(nuit.sort_values("total").head(10).to_string(index=False))