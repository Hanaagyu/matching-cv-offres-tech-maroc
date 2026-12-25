<<<<<<< HEAD
# matching-cv-offres-tech-maroc
Projet de matching CV-offres tech Maroc 
=======
# Moteur intelligent de matching CV – offres d'emploi tech au Maroc

Capstone Project Data Science – 2ᵉ année GIS, EHTP (sujet n° 4).

Le projet calcule un **score de compatibilité** entre un CV et chaque offre d'emploi tech publiée au Maroc. Le score tient
compte des compétences, de l'expérience, du niveau d'études, du type de contrat, du secteur, de la localisation et du temps de
trajet domicile–offre. Plusieurs modèles sont comparés : NLP non supervisé et apprentissage supervisé du classement. Le
meilleur est exposé dans une application web avec une **carte des offres compatibles autour du domicile du candidat,
colorées selon le score**.

> **Lien de l'application déployée :** `À COMPLÉTER après déploiement` (voir [`app/README.md`](app/README.md))
> **Équipe :** Oumaima Samoul, Fatiha Baaim, Hanaa Aboulkacem · **Encadrant :** Pr. Fadil

## Conformité au sujet

Exigences du document « Capstone Project Data-Science GIS-v2026 » (consignes générales et ligne n° 4 du tableau).

| # | Exigence du sujet | Où la trouver | État |
|---|---|---|---|
| 1 | Démarche CRISP-DM, 6 phases | [`docs/rapport.md`](docs/rapport.md), chapitres 1 à 6 ; [`notebooks/`](notebooks/) 01 à 03 | 
| 2 | Compréhension du métier, variables définies par l'équipe | rapport : note de cadrage, « Variables retenues » |
| 3 | Données réelles, sources hétérogènes, collecte automatisée | [`data/raw/`](data/raw/) : khdma.ma, ReKrute, Dreamjob.ma, InteractJob, Jawb.ma |  Scripts de scraping et de fusion dans [`src/scraping/`](src/scraping/). Une partie des scripts d'origine n'a pas été retrouvée ; Dreamjob.ma, InteractJob et la fusion ont été réécrits après la collecte. Sources concentrées : 95 % des offres viennent de khdma.ma. Rien ne vient de LinkedIn, d'Indeed (scraping interdit par leurs conditions) ni d'Emploi.ma (robots bloqués) |
| 4 | 5 000 à 10 000 offres tech | [`data/processed/offres_tech_maroc_v1.csv`](data/processed/) : 5 545 offres | 
| 5 | 300 à 500 CV anonymisés ou synthétiques | [`data/processed/cvs_synthetiques_v1.csv`](data/processed/) : 400 CV synthétiques | 
| 6 | ≥ 1 000 paires CV–offre annotées | [`data/annotation/paires_annotees_v2.csv`](data/annotation/) : 1 200 paires, [guide](data/annotation/guide_annotation.md) | 
| 7 | Variables : compétences, expérience, diplôme, contrat, secteur, ville, temps de trajet | 17 variables, [`src/modeling/models.py`](src/modeling/models.py) |  (temps de trajet : durées routières OSRM entre villes) |
| 8 | Au moins 3 modèles comparés | 6 modèles + 3 variantes de contrôle |
| 9 | Validation croisée | GroupKFold à 5 plis groupés par CV | 
| 10 | Métriques justifiées | NDCG@10, P@1, P@3, MAP, AUC (rapport, « Métriques ») 
| 11 | Interprétation (SHAP, importance des variables) | [`results/figures/`](results/figures/), rapport « Interprétation » | 
| 12 | Carte géospatiale dans l'application | carte Folium autour du domicile, offres colorées selon le score | 
| 13 | Application web déployée et documentée | [`app/app.py`](app/app.py), [`app/README.md`](app/README.md) |  Documentée, fonctionne en local ; **à déployer** (Streamlit Community Cloud) |
| 14 | Rapport avec note de cadrage et toutes les phases | [`docs/rapport.md`](docs/rapport.md) · [`.docx`](docs/rapport.docx) · [`.pdf`](docs/rapport.pdf) | 
| 15 | Jeu de données structuré | [`data/processed/`](data/processed/) + [`README_dataset.md`](data/processed/README_dataset.md) |




## Arborescence

```
.
├── README.md                 ce fichier (présentation, conformité au sujet, lancement)
├── requirements.txt          dépendances (application + modélisation)
├── .streamlit/config.toml    thème de l'application
├── app/
│   ├── app.py                application Streamlit (score XGBoost + carte Folium)
│   └── README.md             lancement local et déploiement
├── data/
│   ├── raw/                  données brutes collectées (offres fusionnées, CV synthétiques)
│   ├── processed/            jeu de données v1 nettoyé, matrice_trajets_villes.csv, README_dataset.md
│   └── annotation/           1 200 paires annotées (v2), guide d'annotation, échantillon d'origine
├── src/
│   ├── scraping/             collecte automatisée : collect_khdma.py, multi_sources/, fusionner_sources.py, tests
│   ├── dataset/              build_dataset.py, referentiels.py (filtre tech), figures_dataset.py
│   ├── geo/                  trajet.py : matrice des temps de trajet entre villes (OSRM, sinon estimation)
│   ├── annotation/           accord_annotateurs.py : accord IA–humain (kappa de Cohen)
│   └── modeling/             prep.py (paires + étiquettes silver), models.py (modèles, validation, SHAP)
├── reports/                  rapports produits par les notebooks (description, qualité, exploration, journal de nettoyage)
├── notebooks/                notebooks CRISP-DM exécutés, selon la démarche des labs (sorties et graphiques visibles)
│   ├── 01_data_understanding.ipynb   compréhension des données 
│   ├── 02_data_preparation.ipynb     préparation des données 
│   └── 03_modelisation.ipynb         modélisation et évaluation 
├── models/                   xgb_ranker.json, config.json, xgb_score_quantiles.json
├── results/                  métriques, scores par paire, importances SHAP, figures
└── docs/
    ├── rapport.md/.docx/.pdf rapport du projet
    ├── figures/              graphiques utilisés dans le rapport
```

## Démarrage rapide (Windows, VS Code)

Dans VS Code : *Fichier › Ouvrir le dossier…* sur ce dossier, puis *Terminal › Nouveau terminal* et :

```bash
python -m venv .venv
.venv\Scripts\activate            # sous macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
streamlit run app/app.py
```

Le navigateur s'ouvre sur l'application (environ 15 s au premier lancement).

## Notebooks (CRISP-DM)

Les trois notebooks du dossier [`notebooks/`](notebooks/) suivent **la démarche des labs du cours** (Lab 3, Lab 4, TP 1 à 3
du Lab 5), appliquée aux données du projet. Ils sont **déjà exécutés** : on lit les résultats et les graphiques directement
dans VS Code ou sur GitHub, sans rien installer.

| Notebook | Démarche suivie | Contenu |
|---|---|---|
| [`01_data_understanding`](notebooks/01_data_understanding.ipynb)| décrire (granularité, clé, types, codes pièges), statistiques, espace et temps, qualité (manquants MCAR/MAR/MNAR, aberrants), EDA, visualisation, *go / no-go* |
| [`02_data_preparation`](notebooks/02_data_preparation.ipynb) | journal de nettoyage, réparation, doublons, filtre tech, villes, imputation, intégration CV × offres, annotations, 17 variables, pipeline sans fuite, sélection (VIF, RFE, Lasso, ACP), déséquilibre |
| [`03_modelisation`](notebooks/03_modelisation.ipynb) | régression (note 0–3), classification (pertinent), ensembles, XGBoost de classement, recherche aléatoire, test ouvert une fois, permutation, sauvegarde, résultats officiels |

Les notebooks utilisent le code de `src/` et écrivent leurs fichiers intermédiaires dans `build/` , sans
écraser les fichiers livrés. Des cellules de contrôle vérifient que le jeu de données reconstruit et les résultats des
modèles sont **identiques** à ceux du rapport. Les rapports de description, de qualité et d'exploration et le journal de
nettoyage sont écrits dans [`reports/`](reports/).

Pour les relancer dans VS Code : ouvrir le notebook, choisir le noyau `.venv` en haut à droite, puis *Run All*, dans l'ordre
01 → 02 → 03 .

## Reproduire toute la chaîne

```bash
# 0. Collecte (facultatif, accès Internet) : voir src/scraping/README.md

# 1. Données brutes → jeu de données v1 (filtre tech, nettoyage, géocodage), puis figures du rapport
python src/dataset/build_dataset.py "data/raw/offers_mergedANA HANAA.csv" data/raw/cvs_synthetiques.csv data/processed/
python src/dataset/figures_dataset.py

# 2. Matrice des temps de trajet entre les 66 villes (déjà faite avec OSRM ; sans Internet, cette commande la
#    remplacerait par une estimation, voir src/geo/trajet.py)
python src/geo/trajet.py

# 3. Paires CV–offre et étiquettes silver (règles)
python src/modeling/prep.py data/raw build/modeling

# 4. Accord IA–humain sur les paires validées, puis entraînement, validation croisée, SHAP
python src/annotation/accord_annotateurs.py data/annotation/paires_annotees_v2.csv
python src/modeling/models.py build/modeling results data/annotation/paires_annotees_v2.csv
copy results\xgb_ranker.json models\ & copy results\config.json models\ & copy results\xgb_score_quantiles.json models\
```

## Résultats (validation croisée GroupKFold, 5 plis groupés par CV, 1 200 paires annotées)

| Modèle | P@1 | P@3 | NDCG@10 | MAP | AUC |
|---|---|---|---|---|---|
| B0 · Jaccard des compétences | 0,425 | 0,313 | 0,813 | 0,472 | 0,717 |
| M1 · TF-IDF + cosinus | 0,417 | 0,313 | 0,811 | 0,473 | 0,740 |
| M2 · LSA (substitut SBERT) + cosinus | 0,428 | 0,319 | 0,811 | 0,476 | 0,733 |
| M3 · Régression logistique | **0,475** | 0,325 | 0,852 | 0,509 | 0,856 |
| M4 · Random Forest | 0,457 | 0,328 | 0,844 | 0,500 | 0,858 |
| **M5 · XGBoost Ranker** | 0,470 | **0,331** | **0,860** | **0,510** | **0,871** |
| M5s · XGBoost appris sur les étiquettes par règles | 0,428 | 0,330 | 0,833 | 0,483 | 0,813 |

XGBoost Ranker est retenu pour l'application : meilleure AUC et NDCG@10 au niveau des meilleurs, et il optimise directement le
classement (le candidat lit le haut de la liste). Les variables les plus influentes (SHAP) sont l'écart d'expérience, la
compatibilité du contrat, la similarité des intitulés, la couverture des compétences, puis la similarité sémantique. Sur les 100 paires
notées par l'équipe, il obtient une AUC de 0,81, contre 0,72 pour le même modèle appris sur les règles.

**Annotation.** Les 1 200 paires ont été notées de 0 à 3.
[`guide_annotation.md`](data/annotation/guide_annotation.md), avec une justification par paire. L'équipe a noté elle-même 1200
de ces paires  : accord à un niveau près 98 %, kappa pondéré 0,72, kappa simple 0,36. Les notes de


**Limites principales** (détail dans le rapport) : 95 % des offres viennent de khdma.ma et 62 % d'un seul recruteur, Jobiglo Maroc ; le temps de trajet (OSRM) est
calculé entre centres-villes, sans trafic, avec un forfait de 20 min dans une même ville ; 38 % des offres n'ont pas de ville (le lieu n'est écrit nulle part dans le texte disponible) ; M2 utilise LSA à la place de Sentence-BERT ; 1 100
étiquettes viennent de l'IA.

## Sources des données

Offres : khdma.ma, ReKrute, Dreamjob.ma, InteractJob, Jawb.ma (collecte fournie dans `data/raw/`). CV : 400 profils
synthétiques (aucune donnée personnelle). Géocodage : référentiel de 66 villes marocaines construit pour le projet. Fond de
carte : Esri World Street Map.
>>>>>>> master
