# Collecte automatisée des offres (phase 2 de CRISP-DM)

Une partie des scripts utilisés pour collecter les données n'a pas été retrouvée. Ce dossier contient donc deux sortes de code :

- **scripts de l'équipe retrouvés** : `collect_khdma.py` et `multi_sources/` (ReKrute, Jawb.ma, Emploi.ma, nettoyage). Leur code
  est inchangé, sauf deux sites ajoutés à la liste de `multi_sources/src/pipeline.py` ;
- **scripts écrits après la collecte** (22/12/2026), pour compléter la chaîne : `scrape_dreamjob.py`, `scrape_interactjob.py`
  et `fusionner_sources.py`. **Ils n'ont pas produit les données livrées.** Les deux scrapers n'ont été testés que sur des
  pages fictives, pas sur les vrais sites : leurs adresses de listes et leurs sélecteurs peuvent demander des corrections.

| Script | Sites | Méthode |
|---|---|---|
| `collect_khdma.py` | khdma.ma | pages de recherche par mot-clé (69 termes), puis fiche de chaque offre ; lecture du HTML et du JSON-LD `JobPosting` |
| `multi_sources/` | ReKrute, Jawb.ma, Emploi.ma ; ajoutés après la collecte : Dreamjob.ma, InteractJob | une classe par site (`BaseScraper`), cache des pages, nettoyage, export `offres_tech_clean_all.csv` |
| `fusionner_sources.py` (ajouté après la collecte) | tous | fusion des exports au format du fichier brut (37 colonnes), sans doublon d'URL |

Les deux collecteurs lisent `robots.txt` avant de collecter, font une pause entre les requêtes, réessaient en cas d'erreur
et masquent les e-mails et téléphones dans les descriptions. LinkedIn et Indeed sont exclus car leurs conditions
d'utilisation interdisent le scraping.

## Lancer la collecte (accès Internet nécessaire)

Depuis la racine du dépôt :

```bash
pip install -r src/scraping/requirements.txt
python src/scraping/collect_khdma.py --target 5000 --delay 2      # écrit data/processed/collect_khdma.csv
python src/scraping/collect_khdma.py --target 5000 --delay 2 --resume   # reprendre après une coupure

cd src/scraping/multi_sources
python -m src.pipeline --sources rekrute,jawb,dreamjob,interactjob --raw-per-source 150      # écrit data/processed/offres_tech_clean_all.csv
```

Puis, depuis la racine du dépôt, ajouter les nouvelles offres au fichier brut (le résultat va dans un nouveau fichier) :

```bash
python src/scraping/fusionner_sources.py --base "data/raw/offers_mergedANA HANAA.csv" --khdma data/processed/collect_khdma.csv --multi src/scraping/multi_sources/data/processed/offres_tech_clean_all.csv --sortie build/offres_fusionnees.csv
```

La pause par défaut de `collect_khdma.py` est de 0,2 s ; `--delay 2` est plus respectueux du site.

Emploi.ma bloque les robots. Aucune offre du jeu de données n'en vient, et le code ne contourne pas ce blocage : le site n'est
pas dans les sources par défaut.

## Tests hors ligne

```bash
python src/scraping/tests/test_collect_khdma.py
python src/scraping/multi_sources/tests/test_pipeline.py
python src/scraping/multi_sources/tests/test_nouveaux_sites.py
python src/scraping/tests/test_fusion.py
```

## Lien avec `data/raw/offers_mergedANA HANAA.csv` (9 565 offres)

La colonne `dataset_origin` donne le fichier d'où vient chaque offre avant la fusion.

| `dataset_origin` | Source | Offres brutes | Offres tech gardées | Script d'origine |
|---|---|---|---|---|
| `offres_tech_clean_all.csv` | ReKrute | 152 | 146 | retrouvé, `multi_sources/` |
| `offres_tech_clean_all.csv` | Jawb.ma | 1 | 1 | retrouvé, `multi_sources/` |
| `offres_tech_clean_all.csv` | Dreamjob.ma | 686 | 72 | nettoyage retrouvé, scraper non retrouvé (réécrit après) |
| `offres_tech_clean_all.csv` | InteractJob | 2 | 2 | nettoyage retrouvé, scraper non retrouvé (réécrit après) |
| `offers_clean.csv` | khdma.ma | 8 284 | 5 283 | non retrouvé ; `collect_khdma.py` collecte le même site dans un autre format |
| `offers_clean.csv` | ReKrute | 440 | 41 | non retrouvé ; `multi_sources/` collecte le même site |

Vérification : l'identifiant `offer_id` des 841 offres de `offres_tech_clean_all.csv` a été recalculé avec
`multi_sources/src/clean.py` ; il est identique pour les 841. Les offres khdma.ma du fichier brut ont des identifiants
`199511` ou `ext_khdma-196631`, alors que `collect_khdma.py` écrit `khdma-199511`, `source = khdma` et un secteur pour chaque
offre : elles viennent donc très probablement d'un autre script ou d'une autre version. Le script de fusion d'origine n'a pas été retrouvé non plus.

`fusionner_sources.py` a été contrôlé sur le fichier livré : à partir des deux exports, il redonne les 9 565 offres dans le même
ordre et avec les mêmes valeurs dans 36 colonnes sur 37. Seule `multi_poste` diffère (160 offres), car sa règle d'origine n'est
pas connue ; `build_dataset.py` la recalcule de toute façon, et le jeu de données v1 obtenu est identique.

## Limite : des sources concentrées

95 % des offres tech gardées viennent de khdma.ma et 62 % sont publiées sous le nom d'un seul recruteur, Jobiglo Maroc. Les cinq
sites sont donc loin de peser le même poids, et les résultats décrivent surtout les annonces de khdma.ma.
