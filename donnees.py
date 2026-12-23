from pathlib import Path
import pandas as pd
import requests
from villes import villes

URL_KP = "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json"
URL_METEO = "https://api.open-meteo.com/v1/forecast"

def get_kp():
    r = requests.get(URL_KP, timeout=30)
    r.raise_for_status()
    df = pd.DataFrame(r.json())
    df["heure"] = pd.to_datetime(df["time_tag"])
    df = df[["heure", "kp"]]

    # la NOAA ne garde qu'une semaine : on complète avec ce qu'on a déjà enregistré
    archive = Path("data/kp.csv")
    if archive.exists():
        ancien = pd.read_csv(archive, parse_dates=["heure"])
        df = pd.concat([ancien, df]).drop_duplicates("heure", keep="last")
    df = df.sort_values("heure").reset_index(drop=True)
    df.to_csv(archive, index=False)
    return df

def get_nuages(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "cloud_cover",
        "past_days": 8,
        "forecast_days": 3,
        "timezone": "UTC",
    }
    r = requests.get(URL_METEO, params=params, timeout=30)
    r.raise_for_status()
    h = r.json()["hourly"]
    return pd.DataFrame({"heure": pd.to_datetime(h["time"]), "nuages": h["cloud_cover"]})

if __name__ == "__main__":
    kp = get_kp()
    morceaux = []
    for _, v in villes.iterrows():
        print("Météo de", v["ville"])
        df = get_nuages(v["lat"], v["lon"])
        df["ville"] = v["ville"]
        morceaux.append(df)

    meteo = pd.concat(morceaux).sort_values("heure")

    # le Kp est donné toutes les 3h : chaque heure prend la dernière valeur connue
    donnees = pd.merge_asof(meteo, kp, on="heure", tolerance=pd.Timedelta("2h"))
    donnees = donnees.dropna().sort_values(["ville", "heure"])
    donnees.to_csv("data/donnees.csv", index=False)

    print(donnees.head(6))
    print(len(donnees), "lignes, du", donnees["heure"].min(), "au", donnees["heure"].max())