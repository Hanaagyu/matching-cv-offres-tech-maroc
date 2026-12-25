"""
Application Streamlit : moteur de matching CV – offres d'emploi tech au Maroc.

Lancer :  streamlit run app/app.py   (depuis la racine du dépôt)

Le score vient du modèle XGBoost Ranker entraîné par src/modeling/models.py
(models/xgb_ranker.json). Les 17 variables sont recalculées ici, avec les mêmes définitions,
pour le CV choisi face à chaque offre du jeu de données v1 (dont le temps de trajet en voiture
domicile–offre lu dans data/processed/matrice_trajets_villes.csv, voir src/geo/trajet.py).

Hypothèses (voir docs/rapport.pdf) :
  A1. Les similarités textuelles (TF-IDF, titres, LSA) sont réapprises au démarrage sur
      data/processed : les valeurs sont proches mais pas identiques à celles de l'entraînement.
  A2. Le score affiché (0–100) est le rang centile du score brut XGBoost parmi les
      paires CV–offre du jeu v1 (models/xgb_score_quantiles.json).
  A3. Indice de confiance : le score est multiplié par 0,6 + 0,4 × complétude de l'offre (part des
      5 champs renseignés : compétences, expérience, diplôme, contrat, ville). Une offre presque vide
      ne peut donc pas dépasser environ 70, même si rien ne la contredit.
"""
import json
import sys
import unicodedata
from pathlib import Path

import folium
import numpy as np
import pandas as pd
import streamlit as st
import xgboost as xgb
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "geo"))
from trajet import Trajets  # noqa: E402
DATA = ROOT / "data" / "processed"
MODELS = ROOT / "models"
REMOTE_OK = {"Oui", "Hybride"}

st.set_page_config(page_title="Matching CV – Offres tech Maroc", page_icon="🧭", layout="wide")


def strip(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()


def split(s):
    return [] if pd.isna(s) or s == "" else str(s).split("|")


@st.cache_resource(show_spinner="Chargement des données et du modèle…")
def load():
    off = pd.read_csv(DATA / "offres_tech_maroc_v1.csv", low_memory=False)
    cvs = pd.read_csv(DATA / "cvs_synthetiques_v1.csv", dtype={"cv_id": str})
    villes = pd.read_csv(DATA / "referentiel_villes_maroc.csv", encoding="utf-8-sig")
    off["skills"] = off.competences.map(split).map(set)
    off["texte"] = off.texte_offre.fillna(off.titre).astype(str).str.slice(0, 3000)

    tfidf = TfidfVectorizer(preprocessor=strip, ngram_range=(1, 2), min_df=2, max_df=0.6, sublinear_tf=True)
    tfidf.fit(cvs.texte_cv.tolist() + off.texte.tolist())
    Xo = tfidf.transform(off.texte)
    svd = TruncatedSVD(256, random_state=0).fit(Xo)
    Eo = normalize(svd.transform(Xo))
    tt = TfidfVectorizer(preprocessor=strip, analyzer="char_wb", ngram_range=(3, 4))
    tt.fit(cvs.titre.tolist() + off.titre.fillna("").tolist())
    To = tt.transform(off.titre.fillna(""))

    model = xgb.XGBRanker()
    model.load_model(MODELS / "xgb_ranker.json")
    feats = json.load(open(MODELS / "config.json", encoding="utf-8"))["features"]
    quant = np.array(json.load(open(MODELS / "xgb_score_quantiles.json")))
    trajets = Trajets(DATA / "referentiel_villes_maroc.csv", DATA / "matrice_trajets_villes.csv")
    completude = np.mean([off.skills.map(len).values > 0, off.annees_experience_min.notna().values,
                          off.niveau_etudes_num.notna().values,
                          (off.type_contrat.notna() & (off.type_contrat != "Non précisé")).values,
                          off.latitude.notna().values], axis=0)
    vocab = sorted({s for l in cvs.competences for s in split(l)} | {s for l in off.skills for s in l})
    return dict(off=off, cvs=cvs, villes=villes, tfidf=tfidf, Xo=Xo, svd=svd, Eo=Eo, tt=tt, To=To,
                model=model, feats=feats, quant=quant, vocab=vocab, trajets=trajets, completude=completude)


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def score_cv(cv, R):
    """Calcule les 17 variables du modèle pour un CV face à toutes les offres, puis le score."""
    off = R["off"]
    cs = set(cv["competences"])
    inter = off.skills.map(lambda s: len(s & cs)).values
    union = off.skills.map(lambda s: len(s | cs)).values
    n_off = off.skills.map(len).values
    contrats = set(cv["contrats"])
    xc = R["tfidf"].transform([cv["texte"]])
    ec = normalize(R["svd"].transform(xc))
    tc = R["tt"].transform([cv["titre"]])
    dist = haversine(cv["lat"], cv["lon"], off.latitude.values, off.longitude.values)
    trajet = R["trajets"].duree_min(cv["lat"], cv["lon"], off.latitude.values, off.longitude.values)
    F = pd.DataFrame({
        "skills_communes": inter,
        "skills_jaccard": inter / np.maximum(union, 1),
        "skills_couverture_offre": np.where(n_off > 0, inter / np.maximum(n_off, 1), np.nan),
        "skills_couverture_cv": inter / max(len(cs), 1),
        "offre_nb_skills": n_off,
        "exp_ecart": cv["exp"] - off.annees_experience_min.values,
        "etudes_ecart": cv["etudes"] - off.niveau_etudes_num.values,
        "contrat_ok": [np.nan if c == "Non précisé" or pd.isna(c) else float(bool(set(split(c)) & contrats))
                       for c in off.type_contrat],
        "distance_km": dist,
        "temps_trajet_min": trajet,
        "teletravail_ok": (off.teletravail.isin(REMOTE_OK).values & (cv["teletravail"] in REMOTE_OK)).astype(float),
        "secteur_identique": (off.secteur.values == cv["secteur"]).astype(float),
        "offre_completude": R["completude"],
        "tfidf_cos": np.asarray(R["Xo"].dot(xc.T).todense()).ravel(),
        "titre_cos": np.asarray(R["To"].dot(tc.T).todense()).ravel(),
        "emb_cos": R["Eo"] @ ec.ravel(),
    })
    F["dans_rayon_mobilite"] = np.where(np.isnan(dist), np.nan, (dist <= cv["rayon"]).astype(float))
    raw = R["model"].predict(F[R["feats"]])
    score = np.interp(raw, R["quant"], np.linspace(0, 100, len(R["quant"])))
    score = score * (0.6 + 0.4 * R["completude"])  # A3 : indice de confiance selon la complétude de l'offre
    out = off.drop(columns=["skills", "texte", "description", "texte_offre"]).copy()
    out["score"] = score.round(1)
    out["completude"] = (100 * R["completude"]).round(0)
    out["distance_km"] = dist.round(0)
    out["temps_trajet_min"] = trajet.round(0)
    out["competences_communes"] = [", ".join(sorted(s & cs)) for s in off.skills]
    out["competences_manquantes"] = [", ".join(sorted(s - cs)) for s in off.skills]
    return out.sort_values("score", ascending=False)


def duree(m):
    """Durée en minutes -> « 45 min » ou « 2 h 05 »."""
    if pd.isna(m):
        return "–"
    m = int(round(m))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def color(s):
    return "#1a9850" if s >= 75 else "#fdae61" if s >= 50 else "#d73027"


R = load()
cvs, villes = R["cvs"], R["villes"]

# ------------------------------------------------------------------ barre latérale : le candidat
st.sidebar.header("1. Le candidat")
mode = st.sidebar.radio("Source du CV", ["CV du jeu de données", "Saisir mon profil"], horizontal=True)
if mode == "CV du jeu de données":
    lab = cvs.cv_id + " · " + cvs.titre + " · " + cvs.ville
    r = cvs.iloc[st.sidebar.selectbox("CV", range(len(cvs)), format_func=lambda i: lab[i])]
    cv = dict(titre=r.titre, competences=split(r.competences), exp=float(r.annees_experience),
              etudes=float(r.niveau_etudes_num), contrats=split(r.type_contrat_recherche),
              teletravail=r.teletravail, secteur=r.secteur, ville=r.ville, lat=r.latitude, lon=r.longitude,
              rayon=float(r.rayon_mobilite_km), texte=r.texte_cv)
    st.sidebar.caption(r.texte_cv)
else:
    titre = st.sidebar.text_input("Intitulé du poste visé", "Data Scientist")
    comp = st.sidebar.multiselect("Compétences", R["vocab"], ["Python", "SQL", "Machine Learning"])
    exp = st.sidebar.slider("Années d'expérience", 0, 20, 2)
    etudes = st.sidebar.selectbox("Niveau d'études (Bac+)", [2, 3, 5, 8], index=2)
    secteurs = sorted(cvs.secteur.unique())
    secteur = st.sidebar.selectbox("Secteur", secteurs, index=secteurs.index("data_ia"))
    contrats = st.sidebar.multiselect("Contrats recherchés", ["CDI", "CDD", "Freelance", "Stage", "Intérim", "Alternance"], ["CDI"])
    tele = st.sidebar.selectbox("Télétravail", ["Non", "Hybride", "Oui"])
    ville = st.sidebar.selectbox("Ville de résidence", villes.ville.tolist(), index=0)
    rayon = st.sidebar.slider("Rayon de mobilité (km)", 10, 600, 50)
    v = villes.set_index("ville").loc[ville]
    cv = dict(titre=titre, competences=comp, exp=float(exp), etudes=float(etudes), contrats=contrats,
              teletravail=tele, secteur=secteur, ville=ville, lat=v.latitude, lon=v.longitude, rayon=float(rayon),
              texte=f"{titre} – {exp} an(s) d'expérience, basé(e) à {ville}. Compétences techniques : {', '.join(comp)}.")

st.sidebar.header("2. Filtres")
recent = st.sidebar.checkbox("Offres de moins de 12 mois", True)
seuil = st.sidebar.slider("Score minimal", 0, 100, 50)
dmax = st.sidebar.slider("Distance maximale sur la carte (km)", 10, 1500, int(max(cv["rayon"], 50)))
topn = st.sidebar.slider("Nombre d'offres listées", 5, 100, 20)

# ------------------------------------------------------------------ calcul
res = score_cv(cv, R)
if recent:
    res = res[res.anciennete_jours <= 365]
res = res[res.score >= seuil]

st.title("Moteur de matching CV – offres d'emploi tech au Maroc")
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Offres compatibles", f"{len(res):,}".replace(",", " "))
c2.metric("Dans le rayon de mobilité", int((res.distance_km <= cv["rayon"]).sum()))
c3.metric("Meilleur score", f"{res.score.max():.0f}" if len(res) else "–")
proche = res.dropna(subset=["temps_trajet_min"]).sort_values(["temps_trajet_min", "score"], ascending=[True, False])
c4.metric("Offre compatible la plus proche", duree(proche.temps_trajet_min.iat[0]) if len(proche) else "–",
          help=(f"{proche.titre.iat[0]} – {proche.ville.iat[0]}. " if len(proche) else "")
          + "Temps de trajet en voiture depuis le domicile, hors embouteillages (src/geo/trajet.py).")
c5.metric("Sans localisation", int(res.latitude.isna().sum()), help="Offres sans ville connue : listées mais pas sur la carte.")

# ------------------------------------------------------------------ carte
st.subheader(f"Carte des offres compatibles autour de {cv['ville']}")
geo = res.dropna(subset=["latitude"])
geo = geo[geo.distance_km <= dmax]
m = folium.Map(location=[cv["lat"], cv["lon"]], zoom_start=7 if dmax > 150 else 9, tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
               attr="Tiles © Esri — Sources : Esri, HERE, Garmin, OpenStreetMap contributors")
folium.Circle([cv["lat"], cv["lon"]], radius=cv["rayon"] * 1000, color="#257de0", fill=True, fill_opacity=0.05,
              tooltip=f"Rayon de mobilité : {cv['rayon']:.0f} km").add_to(m)
folium.Marker([cv["lat"], cv["lon"]], tooltip="Domicile du candidat", icon=folium.Icon(color="blue", icon="home")).add_to(m)
# plusieurs offres partagent le centre de leur ville (hypothèse H-GPS) : léger décalage pour les distinguer
rng = np.random.default_rng(0)
for _, o in geo.head(500).iterrows():
    # décalage uniquement vers le sud-est (l'intérieur des terres) pour ne pas placer de points en mer
    sc = 0.010 if o.distance_km > 1 else 0.005
    jit = np.abs(rng.normal(0, sc, 2)) * np.array([-1, 1])
    folium.CircleMarker(
        [o.latitude + jit[0], o.longitude + jit[1]], radius=6, color=color(o.score), fill=True, fill_opacity=0.85, weight=1,
        tooltip=f"{o.score:.0f} · {o.titre}",
        popup=folium.Popup(f"<b>{o.titre}</b><br>{o.entreprise if pd.notna(o.entreprise) else ''} – {o.ville}<br>"
                           f"Score : <b>{o.score:.0f}</b> (complétude de l'offre {o.completude:.0f} %) · {o.distance_km:.0f} km · trajet ≈ {duree(o.temps_trajet_min)}<br>"
                           f"Compétences communes : {o.competences_communes or '–'}<br>"
                           f"<a href='{o.source_url}' target='_blank'>Voir l'offre</a>", max_width=320),
    ).add_to(m)
legend = ("<div style='position:fixed;bottom:20px;left:20px;z-index:999;background:white;padding:6px 10px;"
          "border:1px solid #ccc;font-size:12px'>Score : <span style='color:#1a9850'>●</span> ≥ 75 "
          "<span style='color:#fdae61'>●</span> 50–75 <span style='color:#d73027'>●</span> &lt; 50</div>")
m.get_root().html.add_child(folium.Element(legend))
st_folium(m, height=520, use_container_width=True, returned_objects=[])

# ------------------------------------------------------------------ liste
st.subheader(f"Top {topn} des offres")
cols = ["score", "titre", "entreprise", "ville", "distance_km", "temps_trajet_min", "completude", "type_contrat", "annees_experience_min",
        "niveau_etudes_num", "competences_communes", "competences_manquantes", "date_publication", "source_url"]
st.dataframe(res[cols].head(topn), width="stretch", hide_index=True,
             column_config={"score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f"),
                            "source_url": st.column_config.LinkColumn("Lien"),
                            "completude": st.column_config.NumberColumn("Complétude (%)", format="%.0f",
                                                                        help="Part des champs renseignés dans l'offre : compétences, expérience, diplôme, contrat, ville"),
                            "distance_km": st.column_config.NumberColumn("Distance (km)", format="%.0f"),
                            "temps_trajet_min": st.column_config.NumberColumn("Trajet (min)", format="%.0f",
                                                                              help="Voiture, domicile → ville de l'offre")})
st.caption("Score = rang centile du score XGBoost Ranker parmi les paires CV–offre du jeu v1, "
           "multiplié par un indice de confiance (0,6 + 0,4 × complétude de l'offre). "
           "Position des offres = centre de la ville (hypothèse H-GPS). "
           f"Temps de trajet : {'OSRM (OpenStreetMap)' if R['trajets'].methode == 'osrm' else 'estimation à partir de la distance (OSRM non encore interrogé)'}, "
           "voiture hors embouteillages, 20 min forfaitaires dans une même ville. Modèle appris sur 1 200 paires annotées "
           "(annotation assistée par IA, 100 paires validées par l'équipe).")
