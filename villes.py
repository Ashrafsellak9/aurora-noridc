import numpy as np
import pandas as pd

POLE_LAT, POLE_LON = 80.8, -72.7

def latitude_magnetique(lat, lon):
    lat, lon = np.radians(lat), np.radians(lon)
    plat, plon = np.radians(POLE_LAT), np.radians(POLE_LON)
    s = np.sin(lat) * np.sin(plat) + np.cos(lat) * np.cos(plat) * np.cos(lon - plon)
    return np.degrees(np.arcsin(s))


villes = pd.read_csv("data/villes.csv")
villes["lat_mag"] = latitude_magnetique(villes["lat"], villes["lon"]).round(1)


if __name__ == "__main__":
    print(villes)