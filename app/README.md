# Application web : matching CV – offres tech

Application **Streamlit** avec carte **Folium / Leaflet**.

## Fonctions

- Choisir un des 400 CV du jeu de données ou saisir son profil (compétences, expérience, études, ville, rayon de mobilité, contrat, télétravail).
- Score de compatibilité 0–100 de chaque offre, calculé par le modèle XGBoost Ranker (`models/xgb_ranker.json`),
  pondéré par un indice de confiance selon la complétude de l'offre.
- Carte centrée sur le domicile du candidat : cercle du rayon de mobilité, offres colorées selon le score
  (vert ≥ 75, orange 50–75, rouge < 50), fiche de l'offre au clic avec lien vers l'annonce.
- Temps de trajet en voiture domicile → offre dans la fiche de l'offre et le tableau, et indicateur
  « offre compatible la plus proche » (temps de trajet vers l'offre la plus proche qui passe les filtres).
- Tableau du top N avec compétences communes et manquantes.
- Filtres : score minimal, distance maximale, offres de moins de 12 mois.

## Lancer en local

```bash
pip install -r requirements.txt      # depuis la racine du dépôt
streamlit run app/app.py
```

## Déployer sur Streamlit Community Cloud (gratuit)

1. Pousser le dépôt sur GitHub (public, ou privé avec accès accordé à Streamlit).
2. Sur https://share.streamlit.io : *Create app* → choisir le dépôt, la branche `main`, et le fichier `app/app.py`.
3. Python 3.11 ou plus récent. Les dépendances sont lues dans `requirements.txt` à la racine.
4. Copier l'URL obtenue (`https://<nom>.streamlit.app`) dans le `README.md` principal.

Alternative : Hugging Face Spaces (SDK Streamlit), avec les mêmes fichiers.

## Hypothèses

- A1 : les similarités textuelles (TF-IDF, intitulés, LSA) sont réapprises au démarrage sur `data/processed/`.
  Leurs valeurs sont proches, mais pas identiques, à celles de l'entraînement.
- A2 : le score affiché est le rang centile du score brut XGBoost parmi les paires CV–offre du jeu v1
  (`models/xgb_score_quantiles.json`).
- A3 : indice de confiance. Le score est multiplié par 0,6 + 0,4 × complétude de l'offre (part des 5 champs renseignés :
  compétences, expérience, diplôme, contrat, ville). Une offre presque vide ne dépasse donc pas environ 70.
- H-GPS : une offre est placée au centre de sa ville. Un léger décalage aléatoire, uniquement vers le sud-est (vers l'intérieur
  des terres, pour ne pas placer de points en mer), sépare les points d'une même ville. Fond de carte : Esri World Street Map.
- Les offres sans ville sont scorées et listées, mais absentes de la carte.
- Temps de trajet : matrice ville-à-ville `data/processed/matrice_trajets_villes.csv`, durées routières OSRM (relevé du 23/12/2026),
  voiture sans trafic, 20 min forfaitaires dans une même ville (hypothèses T3–T5 dans `src/geo/trajet.py`).
