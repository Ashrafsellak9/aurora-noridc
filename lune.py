import numpy as np
import pandas as pd

POIDS = 0.5  # une pleine lune au zénith enlève la moitié du score (mon choix)

def position(heure):
    """Position approchée de la lune, vue du centre de la Terre, et phase (heure UTC)."""
    # jours écoulés depuis le 1er janvier 2000 à 12h
    d = (pd.Timestamp(heure) - pd.Timestamp("2000-01-01 12:00")) / pd.Timedelta("1D")
    L = np.radians(218.316 + 13.176396 * d)    # longitude moyenne de la lune
    M = np.radians(134.963 + 13.064993 * d)    # anomalie moyenne de la lune
    F = np.radians(93.272 + 13.229350 * d)     # distance au noeud de l'orbite
    D = np.radians(297.850 + 12.190749 * d)    # écart moyen avec le soleil
    Ms = np.radians(357.529 + 0.985600 * d)    # anomalie moyenne du soleil

    # longitude et latitude sur l'écliptique, avec les corrections principales
    lon = L + np.radians(6.289 * np.sin(M) + 1.274 * np.sin(2 * D - M)
                         + 0.658 * np.sin(2 * D) + 0.214 * np.sin(2 * M)
                         - 0.186 * np.sin(Ms))
    lat = np.radians(5.128 * np.sin(F))
    lon_soleil = np.radians(280.460 + 0.985647 * d + 1.915 * np.sin(Ms))

    # passage aux coordonnées équatoriales
    e = np.radians(23.439)
    dec = np.arcsin(np.sin(lat) * np.cos(e) + np.cos(lat) * np.sin(e) * np.sin(lon))
    ad = np.arctan2(np.sin(lon) * np.cos(e) - np.tan(lat) * np.sin(e), np.cos(lon))

    # angle de phase en degrés : 0 = pleine lune, 180 = nouvelle lune
    phase = 180 - np.degrees(np.arccos(np.cos(lat) * np.cos(lon - lon_soleil)))
    return d, dec, ad, phase

def hauteur(heure, lat, lon):
    """Hauteur de la lune en degrés (lat et lon peuvent être des tableaux)."""
    d, dec, ad, _ = position(heure)
    temps_sideral = np.radians(280.461 + 360.985647 * d + np.asarray(lon))
    H = temps_sideral - ad
    lat = np.radians(lat)
    return np.degrees(np.arcsin(np.sin(lat) * np.sin(dec) + np.cos(lat) * np.cos(dec) * np.cos(H)))

def eclat(heure):
    """Luminosité par rapport à la pleine lune, de 0 à 1."""
    phase = position(heure)[3]
    return 10 ** (-0.4 * (0.026 * phase + 4e-9 * phase ** 4))

def facteur_lune(heure, lat, lon):
    """1 = la lune ne gêne pas, 0.5 = pleine lune au zénith."""
    h = np.clip(hauteur(heure, lat, lon), 0, None)
    return 1 - POIDS * eclat(heure) * np.sin(np.radians(h))

if __name__ == "__main__":
    print("nuit    éclairée  éclat  hauteur max  facteur min  (Rovaniemi)")
    for jour in pd.date_range("2026-12-16", "2026-12-24"):
        nuit = pd.date_range(jour + pd.Timedelta("14h"), periods=16, freq="h")
        phase = position(nuit[8])[3]
        eclairee = 50 * (1 + np.cos(np.radians(phase)))
        h = max(hauteur(t, 66.5, 25.73) for t in nuit)
        f = min(facteur_lune(t, 66.5, 25.73) for t in nuit)
        print(f"{jour:%d/%m}   {eclairee:5.0f} %   {eclat(nuit[8]):.2f}   {h:8.0f}°   {f:9.2f}")