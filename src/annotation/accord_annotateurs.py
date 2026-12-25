"""
Accord entre l'annotation assistée par IA (label_annotation) et la validation humaine (label_humain).

Usage :
    python src/annotation/accord_annotateurs.py data/annotation/paires_annotees_v2.csv

Ne prend que les paires où label_humain est rempli (0, 1, 2 ou 3). Affiche :
  - le nombre de paires comparées, l'accord exact et l'accord à ±1 niveau ;
  - le kappa de Cohen simple et le kappa pondéré quadratique (adapté à une échelle ordonnée 0–3) ;
  - le kappa sur la décision binaire « pertinent » (niveau ≥ 2) ;
  - la matrice de confusion et la liste des désaccords (à discuter, puis corriger le guide si besoin).
"""
import sys
import pandas as pd
from sklearn.metrics import cohen_kappa_score, confusion_matrix

def lire_csv(path):
    """Lit le CSV même s'il a été réenregistré par Excel (séparateur ; et encodage Windows)."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=enc, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Encodage non reconnu : {path}")


path = sys.argv[1] if len(sys.argv) > 1 else "data/annotation/paires_annotees_v2.csv"
d = lire_csv(path)
d["h"] = pd.to_numeric(d.label_humain, errors="coerce")
v = d[d.h.isin([0, 1, 2, 3])].copy()
if v.empty:
    sys.exit("Aucune valeur dans label_humain : remplir d'abord les paires marquées a_verifier = oui.")
v["h"] = v.h.astype(int)
a, h = pd.to_numeric(v.label_annotation).astype(int), v.h

print(f"Paires comparées : {len(v)}  (dont {int((v.a_verifier == 'oui').sum())} de l'échantillon a_verifier)")
print(f"Accord exact     : {(a == h).mean():.1%}")
print(f"Accord à ±1      : {((a - h).abs() <= 1).mean():.1%}")
print(f"Kappa de Cohen   : {cohen_kappa_score(a, h):.3f}")
print(f"Kappa pondéré    : {cohen_kappa_score(a, h, weights='quadratic'):.3f}  (quadratique)")
print(f"Kappa pertinent  : {cohen_kappa_score(a >= 2, h >= 2):.3f}  (niveau ≥ 2)")
print("\nMatrice de confusion (lignes = IA, colonnes = humain)")
print(pd.DataFrame(confusion_matrix(a, h, labels=[0, 1, 2, 3]), index=[f"IA {i}" for i in range(4)],
                   columns=[f"H {i}" for i in range(4)]).to_string())
dis = v[a != h]
if len(dis):
    print(f"\nDésaccords ({len(dis)}) :")
    cols = ["cv_id", "offer_id", "titre_profil", "job_title", "label_annotation", "h", "justification_annotation"]
    print(dis[cols].rename(columns={"h": "label_humain"}).to_string(index=False, max_colwidth=60))
print("\nRepère (Landis et Koch) : 0,41–0,60 modéré, 0,61–0,80 substantiel, > 0,80 presque parfait.")
