"""Figures du jeu de données utilisées dans le rapport (docs/figures/).

Usage : python src/dataset/figures_dataset.py   (depuis la racine du dépôt)
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
off = pd.read_csv(ROOT / "data/processed/offres_tech_maroc_v1.csv", low_memory=False)
FIG = ROOT / "docs/figures"
BLUE, GREY = "#257de0", "#666666"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
n = f"{len(off):,}".replace(",", " ")

sec = off.secteur.value_counts().sort_values()
fig, ax = plt.subplots(figsize=(6, 4))
ax.barh(sec.index, sec.values, color=BLUE, height=0.6)
for i, v in enumerate(sec.values):
    ax.text(v + 15, i, str(v), va="center", fontsize=9)
ax.set_title(f"Offres tech par secteur ({n} offres)", loc="left")
fig.tight_layout(); fig.savefig(FIG / "offres_par_secteur.png", dpi=150); plt.close(fig)

g = off.dropna(subset=["latitude"]).groupby("ville").agg(n=("offer_id", "size"), lat=("latitude", "first"),
                                                         lon=("longitude", "first")).reset_index()
fig, ax = plt.subplots(figsize=(6, 6))
ax.scatter(g.lon, g.lat, s=12 * g.n ** 0.5, color=BLUE, alpha=0.6, edgecolor="white")
OFFSET = {"Casablanca": (-10, -18), "Rabat": (-10, 12), "El Jadida": (-95, -4), "Tissa": (8, 8), "Fès": (8, -12)}  # éviter les chevauchements d'étiquettes
for _, r in g[g.ville != "Salé"].nlargest(8, "n").iterrows():
    ax.annotate(f"{r.ville} ({r.n})", (r.lon, r.lat), xytext=OFFSET.get(r.ville, (8, 4)), textcoords="offset points", fontsize=9)
ax.set_xlabel("longitude", color=GREY); ax.set_ylabel("latitude", color=GREY); ax.set_aspect("equal")
ax.set_title(f"Offres tech géolocalisées par ville (v1, {off.latitude.notna().mean():.0%} des offres)".replace("%", " %"), loc="left")
fig.tight_layout(); fig.savefig(FIG / "carte_offres_villes.png", dpi=150); plt.close(fig)
print("Figures écrites dans", FIG)
