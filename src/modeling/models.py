"""
Comparaison de modèles de score de compatibilité CV–offre (Capstone GIS, sujet 4).

Modèles comparés (tous produisent un score par paire, classé par CV) :
  B0  Jaccard des compétences              (baseline, non supervisé)
  M1  TF-IDF + cosinus                     (non supervisé, texte)
  M2  Embeddings + cosinus                 (non supervisé, sémantique)
        - Sentence-BERT multilingue si le modèle est disponible localement / téléchargeable
        - sinon LSA (TF-IDF -> SVD 256 dims) comme substitut, signalé dans les résultats
  M3  Régression logistique sur features   (supervisé)
  M4  Random Forest sur features           (supervisé)
  M5  XGBoost Ranker (rank:ndcg)           (supervisé, apprentissage du classement)

Étiquettes : si un fichier d'annotation est fourni (3e argument, data/annotation/paires_annotees_v2.csv),
les modèles sont entraînés et évalués sur les paires annotées, avec label = label_humain quand il est
rempli, sinon label_annotation (annotation assistée par IA). Sans ce fichier, on retombe sur les
étiquettes « silver » générées par règles dans prep.py. Le modèle M5s (XGBoost appris sur les 16 000
paires silver, CV de test exclus) mesure ce que valent les anciennes règles face aux annotations.
Validation : GroupKFold à 5 plis groupés par CV (aucun CV commun entre apprentissage et test).
Métriques (par CV puis moyennées) : Precision@5, Precision@10, NDCG@10 (gains gradués 0–3), MAP ; ROC-AUC global.
Interprétation : SHAP (TreeExplainer) sur XGBoost.
Variables de localisation : distance à vol d'oiseau, temps de trajet en voiture (src/geo/trajet.py) et
appartenance au rayon de mobilité. Ablation : M5c = XGBoost sans le temps de trajet.
"""
import sys, re, json, warnings
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, ndcg_score
import xgboost as xgb

warnings.filterwarnings("ignore")
DATA = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files/modeles_matching/data")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/mnt/project-files/modeles_matching/resultats")
OUT.mkdir(parents=True, exist_ok=True)
ANNOT = Path(sys.argv[3]) if len(sys.argv) > 3 else None
SBERT_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

off = pd.read_pickle(DATA / "offres_tech.pkl")
cvs = pd.read_pickle(DATA / "cvs.pkl").set_index("cv_id")
pairs = pd.read_pickle(DATA / "paires.pkl")
# Même stockage des chaînes avec ou sans pyarrow installé : les résultats restent identiques d'une machine à l'autre
for _df in (off, cvs, pairs):
    for _c in _df.select_dtypes("string").columns:
        _df[_c] = _df[_c].astype(pd.StringDtype("python", na_value=np.nan))
ci = cvs.index.get_indexer(pairs.cv_id)
oi = pairs.oidx.values


# ------------------------------------------------------------------ similarités textuelles
def strip(s):
    import unicodedata
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


cv_text = cvs.texte_cv.tolist()
of_text = off.text.str.slice(0, 3000).tolist()  # descriptions très longues tronquées
tfidf = TfidfVectorizer(preprocessor=strip, ngram_range=(1, 2), min_df=2, max_df=0.6, sublinear_tf=True)
tfidf.fit(cv_text + of_text)
Xc, Xo = tfidf.transform(cv_text), tfidf.transform(of_text)
pairs["tfidf_cos"] = np.asarray(Xc[ci].multiply(Xo[oi]).sum(1)).ravel()

tt = TfidfVectorizer(preprocessor=strip, analyzer="char_wb", ngram_range=(3, 4))
tt.fit(cvs.titre_profil.tolist() + off.job_title.tolist())
Tc, To = tt.transform(cvs.titre_profil), tt.transform(off.job_title)
pairs["title_cos"] = np.asarray(Tc[ci].multiply(To[oi]).sum(1)).ravel()

EMB = "LSA (substitut SBERT)"
try:
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(SBERT_NAME)
    Ec = m.encode(cv_text, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    used = np.unique(oi)
    Eo = np.zeros((len(off), Ec.shape[1]), dtype=np.float32)
    Eo[used] = m.encode([of_text[i][:1500] for i in used], batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    EMB = "Sentence-BERT (MiniLM multilingue)"
except Exception as e:  # pas d'accès au modèle -> LSA
    print("SBERT indisponible :", type(e).__name__, "-> LSA")
    svd = TruncatedSVD(256, random_state=0).fit(Xo)
    Ec, Eo = normalize(svd.transform(Xc)), normalize(svd.transform(Xo))
pairs["emb_cos"] = (Ec[ci] * Eo[oi]).sum(1)
print("Embeddings :", EMB)


# ------------------------------------------------------------------ features structurées
def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


C, O = cvs.iloc[ci].reset_index(), off.iloc[oi].reset_index(drop=True)
cs, osk = C.skills.map(set), O.skills.map(set)
inter = np.array([len(a & b) for a, b in zip(cs, osk)])
union = np.array([len(a | b) for a, b in zip(cs, osk)])
n_off = osk.map(len).values
F = pd.DataFrame({
    "skills_communes": inter,
    "skills_jaccard": inter / np.maximum(union, 1),
    "skills_couverture_offre": np.where(n_off > 0, inter / np.maximum(n_off, 1), np.nan),
    "skills_couverture_cv": inter / C.skills.map(len).values,
    "offre_nb_skills": n_off,
    "exp_ecart": C.annees_experience.values - O.exp_req.values,
    "etudes_ecart": C.niveau_etudes_num.values - O.edu_req.values,
    "contrat_ok": [np.nan if o == "Inconnu" else float(o in l) for o, l in zip(O.contrat, C.contrats_l)],
    "distance_km": haversine(C.lat.values, C.lon.values, O.lat.values, O.lon.values),
    "temps_trajet_min": pairs.temps_trajet_min.values,  # voiture, matrice ville-à-ville (src/geo/trajet.py)
    "teletravail_ok": (O.remote.values & C.teletravail_ok.values).astype(float),
    "secteur_identique": (O.secteur_metier.values == C.secteur.values).astype(float),
    # part des 5 champs clés renseignés dans l'offre (compétences, expérience, diplôme, contrat, ville) :
    # une offre presque vide ne doit pas obtenir un score élevé faute d'information contradictoire
    "offre_completude": np.mean([n_off > 0, O.exp_req.notna().values, O.edu_req.notna().values,
                                 (O.contrat != "Inconnu").values, O.lat.notna().values], axis=0),
    "tfidf_cos": pairs.tfidf_cos.values,
    "titre_cos": pairs.title_cos.values,
    "emb_cos": pairs.emb_cos.values,
})
F["dans_rayon_mobilite"] = np.where(np.isnan(F.distance_km), np.nan, (F.distance_km <= C.rayon_mobilite_km.values).astype(float))
pairs = pd.concat([pairs.reset_index(drop=True), F.drop(columns=["tfidf_cos", "emb_cos", "temps_trajet_min"])], axis=1)
FEATS = list(F.columns)

# ------------------------------------------------------------------ étiquettes : annotations > silver
def lire_csv(path):
    """Lit le CSV même s'il a été réenregistré par Excel (séparateur ; et encodage Windows)."""
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return pd.read_csv(path, sep=None, engine="python", encoding=enc, keep_default_na=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"Encodage non reconnu : {path}")


SOURCE = "silver (règles de prep.py)"
silver_all = None
if ANNOT is not None:
    ann = lire_csv(ANNOT)
    hum = pd.to_numeric(ann.label_humain, errors="coerce").where(lambda x: x.isin([0, 1, 2, 3]))
    ann["label_final"] = hum.fillna(pd.to_numeric(ann.label_annotation)).astype(int)
    ann["source_label"] = np.where(hum.notna(), "humain", "IA")
    silver_all = pairs.copy()  # 16 000 paires, étiquettes silver (pour M5s)
    pairs = pairs.merge(ann[["cv_id", "offer_id", "label_final", "source_label"]], on=["cv_id", "offer_id"], how="inner")
    pairs["label_silver"] = pairs.label
    pairs["label"] = pairs.label_final
    pairs["pertinent"] = (pairs.label >= 2).astype(int)
    pairs = pairs.drop(columns="label_final").reset_index(drop=True)
    n_h = int((pairs.source_label == "humain").sum())
    SOURCE = f"annotations ({len(pairs)} paires : {n_h} label_humain, {len(pairs) - n_h} label_annotation IA)"
print("Étiquettes :", SOURCE)
print(pairs.label.value_counts().sort_index().to_string())
y_bin, y_rel, groups = pairs.pertinent.values, pairs.label.values, pairs.cv_id.values

if "--features-seulement" in sys.argv:  # utilisé par notebooks/02_data_preparation.ipynb : table des variables, sans modèle
    pairs.drop(columns="oidx").to_csv(OUT / "paires_features.csv", index=False, encoding="utf-8-sig")
    json.dump({"embeddings": EMB, "etiquettes": SOURCE, "features": FEATS}, open(OUT / "features.json", "w"), indent=2, ensure_ascii=False)
    print("Table des variables :", OUT / "paires_features.csv", pairs.shape)
    sys.exit(0)


# ------------------------------------------------------------------ métriques de classement
def rank_metrics(df, score):
    p1, p3, p5, p10, nd, ap = [], [], [], [], [], []
    for _, g in df.groupby("cv_id"):
        o = np.argsort(-g[score].values, kind="stable")
        rel, b = g.label.values[o], g.pertinent.values[o]
        p1.append(b[:1].mean()); p3.append(b[:3].mean()); p5.append(b[:5].mean()); p10.append(b[:10].mean())
        if len(g) > 1:  # NDCG non défini pour un CV avec une seule paire
            nd.append(ndcg_score([g.label.values], [g[score].values], k=10))
        hits = np.cumsum(b); ap.append((hits / np.arange(1, len(b) + 1))[b == 1].mean() if b.sum() else 0)
    # avec les annotations, un CV n'a que 1 à 9 paires : P@5 et P@10 couvrent presque tout -> on regarde P@1 et P@3
    return {"P@1": np.mean(p1), "P@3": np.mean(p3), "P@5": np.mean(p5), "P@10": np.mean(p10), "NDCG@10": np.mean(nd), "MAP": np.mean(ap),
            "AUC": roc_auc_score(df.pertinent, df[score])}


gkf = GroupKFold(n_splits=5)
folds = list(gkf.split(pairs, y_bin, groups))
pairs["s_jaccard"] = pairs.skills_jaccard
pairs["s_tfidf"] = pairs.tfidf_cos
pairs["s_emb"] = pairs.emb_cos

SUP = {
    "logreg": lambda: make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                                    LogisticRegression(max_iter=2000, C=1.0)),
    "rf": lambda: make_pipeline(SimpleImputer(strategy="median", add_indicator=True),
                                RandomForestClassifier(n_estimators=300, min_samples_leaf=5, n_jobs=-1, random_state=0)),
}
XGB_PARAMS = dict(objective="rank:ndcg", n_estimators=400, learning_rate=0.05, max_depth=5, subsample=0.8,
                  colsample_bytree=0.8, min_child_weight=5, random_state=0, n_jobs=4)
for k in list(SUP) + ["xgb", "xgb_texte_seul", "xgb_sans_trajet"] + (["xgb_silver"] if silver_all is not None else []):
    pairs["s_" + k] = np.nan
TEXT_FEATS = ["tfidf_cos", "titre_cos", "emb_cos"]
NO_TRAJET = [f for f in FEATS if f != "temps_trajet_min"]

for tr, te in folds:
    for k, mk in SUP.items():
        mdl = mk().fit(pairs.loc[tr, FEATS], y_bin[tr])
        pairs.loc[te, "s_" + k] = mdl.predict_proba(pairs.loc[te, FEATS])[:, 1]
    trs = pairs.loc[tr].sort_values("cv_id")
    for k, cols in [("xgb", FEATS), ("xgb_texte_seul", TEXT_FEATS), ("xgb_sans_trajet", NO_TRAJET)]:
        r = xgb.XGBRanker(**XGB_PARAMS).fit(trs[cols], trs.label, qid=pd.factorize(trs.cv_id)[0])
        pairs.loc[te, "s_" + k] = r.predict(pairs.loc[te, cols])
    if silver_all is not None:  # M5s : appris sur les étiquettes silver des CV d'apprentissage uniquement
        sv_tr = silver_all[~silver_all.cv_id.isin(pairs.loc[te, "cv_id"])].sort_values("cv_id")
        r = xgb.XGBRanker(**XGB_PARAMS).fit(sv_tr[FEATS], sv_tr.label, qid=pd.factorize(sv_tr.cv_id)[0])
        pairs.loc[te, "s_xgb_silver"] = r.predict(pairs.loc[te, FEATS])

MODELS = {"s_jaccard": "B0 · Jaccard compétences", "s_tfidf": "M1 · TF-IDF + cosinus",
          "s_emb": f"M2 · {EMB} + cosinus", "s_logreg": "M3 · Régression logistique",
          "s_rf": "M4 · Random Forest", "s_xgb": "M5 · XGBoost Ranker",
          "s_xgb_texte_seul": "M5b · XGBoost (similarités texte seules)",
          "s_xgb_sans_trajet": "M5c · XGBoost sans temps de trajet (ablation)"}
if silver_all is not None:
    MODELS["s_xgb_silver"] = "M5s · XGBoost appris sur étiquettes silver (règles)"
rows = []
for s, name in MODELS.items():
    per_fold = pd.DataFrame([rank_metrics(pairs.loc[te], s) for _, te in folds])
    rows.append({"modele": name, **{f"{c}": per_fold[c].mean() for c in per_fold},
                 **{f"{c}_std": per_fold[c].std() for c in per_fold}})
res = pd.DataFrame(rows)
res.to_csv(OUT / "resultats_modeles.csv", index=False, encoding="utf-8-sig")
pd.set_option("display.width", 200)
print(res[["modele", "P@1", "P@3", "P@5", "NDCG@10", "MAP", "AUC", "NDCG@10_std"]].round(3).to_string(index=False))

# ------------------------------------------------------------------ SHAP + modèle final
import shap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ps = pairs.sort_values("cv_id")
final = xgb.XGBRanker(**XGB_PARAMS).fit(ps[FEATS], ps.label, qid=pd.factorize(ps.cv_id)[0])
final.save_model(OUT / "xgb_ranker.json")
# quantiles du score brut sur les paires CV–offre dont l'offre figure dans le jeu v1 : l'application affiche le rang centile (0–100)
base_q = silver_all if silver_all is not None else pairs
V1 = Path(__file__).resolve().parents[2] / "data" / "processed" / "offres_tech_maroc_v1.csv"
if V1.exists():  # calibrer sur les offres réellement servies par l'application (jeu v1, filtre tech final)
    base_q = base_q[base_q.offer_id.astype(str).isin(pd.read_csv(V1, usecols=["offer_id"], dtype=str).offer_id)]
q = np.quantile(final.predict(base_q[FEATS]), np.linspace(0, 1, 101))
json.dump([round(float(v), 5) for v in q], open(OUT / "xgb_score_quantiles.json", "w"))
sv = shap.TreeExplainer(final).shap_values(pairs[FEATS])
imp = pd.Series(np.abs(sv).mean(0), index=FEATS).sort_values()
imp.to_csv(OUT / "shap_importance.csv", header=["mean_abs_shap"])

plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
fig, ax = plt.subplots(figsize=(7, 5))
ax.barh(imp.index, imp.values, color="#257de0", height=0.6)
ax.set_xlabel("|SHAP| moyen (contribution au score de classement)", color="#666666")
ax.set_title("XGBoost Ranker — importance des variables (SHAP)", loc="left", color="#191919")
ax.tick_params(colors="#666666"); ax.grid(axis="x", color="#e5e5e5"); ax.set_axisbelow(True)
fig.tight_layout(); fig.savefig(OUT / "shap_importance.png", dpi=150); plt.close(fig)
plt.figure()
shap.summary_plot(sv, pairs[FEATS], show=False, max_display=16)
plt.tight_layout(); plt.savefig(OUT / "shap_beeswarm.png", dpi=150); plt.close()

r = res.set_index("modele")["NDCG@10"].sort_values()
fig, ax = plt.subplots(figsize=(7, 4))
ax.barh(r.index, r.values, color="#257de0", height=0.6,
        xerr=res.set_index("modele").loc[r.index, "NDCG@10_std"], error_kw={"ecolor": "#666666", "lw": 1})
for i, v in enumerate(r.values):
    ax.text(v + 0.01, i, f"{v:.3f}", va="center", color="#191919")
ax.set_xlim(0, 1.08); ax.set_xlabel("NDCG@10 (moyenne sur 5 plis, ± écart-type)", color="#666666")
ax.set_title("Comparaison des modèles — NDCG@10", loc="left", color="#191919")
ax.tick_params(colors="#666666"); ax.grid(axis="x", color="#e5e5e5"); ax.set_axisbelow(True)
fig.tight_layout(); fig.savefig(OUT / "comparaison_ndcg.png", dpi=150); plt.close(fig)

pairs.drop(columns=["oidx"]).to_csv(OUT / "paires_scores.csv", index=False, encoding="utf-8-sig")
json.dump({"embeddings": EMB, "etiquettes": SOURCE, "features": FEATS, "xgb_params": XGB_PARAMS}, open(OUT / "config.json", "w"), indent=2, ensure_ascii=False)
print(imp.sort_values(ascending=False).round(3).to_string())
