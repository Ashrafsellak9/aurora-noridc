from datetime import date
import folium
import pandas as pd

NUIT = date.today()  # la nuit qui commence ce soir

df = pd.read_csv("data/scores.csv", parse_dates=["heure"])
df["nuit"] = (df["heure"] - pd.Timedelta("12h")).dt.date

# potentiel = le score qu'on aurait avec un ciel sans nuages
df["potentiel"] = (100 * df["obscurite"] * df["activite"]).round()

def couleur(score):
    if score >= 60:
        return "green"
    if score >= 25:
        return "orange"
    return "red"

carte = folium.Map(location=[64, 21], zoom_start=5, tiles="Esri.WorldGrayCanvas")

for ville, d in df.groupby("ville"):
    # résumé de chaque nuit pour la popup
    resume = d.groupby("nuit").agg(
        score=("score", "max"),
        potentiel=("potentiel", "max"),
        kp_max=("kp", "max"),
    ).reset_index()

    soir = d[d["nuit"] == NUIT]
    if soir.empty:
        print("Pas de données pour", ville, "le", NUIT)
        continue

    top = soir.loc[soir["score"].idxmax()]
    if top["score"] > 0:
        conseil = f"Meilleure heure : {top['heure']:%H:%M} UTC"
    else:
        conseil = "Ciel bouché ou activité trop faible"

    html = (
        f"<b>{ville}</b>, nuit du {NUIT:%d/%m}<br>"
        f"Score : {top['score']:.0f}/100<br>{conseil}<br><br>"
        + resume.to_html(index=False, float_format="%.0f")
    )

    folium.CircleMarker(
        location=[d["lat"].iloc[0], d["lon"].iloc[0]],
        radius=6 + soir["potentiel"].max() / 6,
        color=couleur(top["score"]),
        fill=True,
        fill_opacity=0.6,
        tooltip=f"{ville} : {top['score']:.0f}/100",
        popup=folium.Popup(html, max_width=350),
    ).add_to(carte)

carte.save("carte.html")
print("Carte enregistrée dans carte.html")