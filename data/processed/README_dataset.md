# Jeu de données v1 : offres tech Maroc + CV synthétiques

Version 1, construite le 21/12/2026 **sans nouvelle collecte web** : uniquement à partir des fichiers déjà déposés dans le projet
(`offers_mergedANA HANAA.csv`, `cvs_synthetiques.csv`). Tout est reproductible :

```bash
python src/dataset/build_dataset.py "data/raw/offers_mergedANA HANAA.csv" data/raw/cvs_synthetiques.csv data/processed/
```

## Contenu

| Fichier | Lignes | Rôle |
|---|---|---|
| `offres_tech_maroc_v1.csv` | 5 545 offres | Offres tech nettoyées, schéma aligné sur les CV |
| `cvs_synthetiques_v1.csv` | 400 CV | CV synthétiques, mêmes champs et mêmes vocabulaires |
| `referentiel_villes_maroc.csv` | 66 villes | Ville → latitude, longitude, région (partagé offres/CV) |
| `annexe_filtre_tech_toutes_offres.csv` | 9 565 | Décision tech / non-tech pour chaque offre brute (audit du filtre) |
| `statistiques_v1.json` | – | Taux de remplissage et répartitions |
| `src/dataset/referentiels.py` | – | Vocabulaire de compétences, taxonomie des secteurs, règles du filtre tech |
| `src/dataset/build_dataset.py` | – | Pipeline complet |

Le sujet demande 5 000 à 10 000 offres et 300 à 500 CV : la v1 est dans la fourchette (5 545 / 400).
Les e-mails et téléphones écrits dans 121 offres du fichier brut sont remplacés par `[email]` et `[téléphone]`
(`src/dataset/masquer_contacts.py`) ; aucune offre n'est retirée.
Les 1 200 paires CV–offre annotées sont dans `data/annotation/` (voir `guide_annotation.md`).

## Champs communs offres ↔ CV

| Concept | Offres | CV | Valeurs |
|---|---|---|---|
| Compétences | `competences` | `competences` | liste `A\|B\|C`, même vocabulaire canonique (~190 termes, ex. `Spring Boot`, `Power BI`, `CI/CD`) |
| Expérience | `annees_experience_min` / `_max` | `annees_experience` | années |
| Séniorité | `seniorite` | `seniorite` | `stagiaire` / `junior` (0–2) / `confirme` (3–5) / `senior` (≥ 6) |
| Études | `niveau_etudes_num` | `niveau_etudes_num` | Bac+N (2 = BTS/DUT/TS, 3 = licence, 5 = ingénieur/master, 8 = doctorat) |
| Contrat | `type_contrat` | `type_contrat_recherche` | `CDI`, `CDD`, `Freelance`, `Stage`, `Intérim`, `Alternance`, `Contrat ANAPEC`, `Non précisé` (multi-valeurs `\|`) |
| Secteur | `secteur` | `secteur` | 10 familles : `developpement_logiciel`, `data_ia`, `cloud_devops`, `cybersecurite`, `reseaux_systemes`, `erp_si`, `gestion_projet_it`, `qualite_test`, `bases_de_donnees`, `sig_geomatique` |
| Télétravail | `teletravail` | `teletravail` | `Oui` / `Hybride` / `Non` / `Non précisé` |
| Localisation | `ville`, `region`, `latitude`, `longitude` | idem + `rayon_mobilite_km` | référentiel commun |
| Texte libre (NLP) | `texte_offre` | `texte_cv` | pour TF-IDF / embeddings |

Chaque champ dérivé d'une offre a une colonne `*_origine` qui dit d'où vient la valeur
(`champ_source`, `description (regex)`, `titre (hypothèse …)`, etc.). On peut ainsi filtrer
ou pondérer les valeurs devinées.

## Taux de remplissage (offres)

| Champ | Rempli |
|---|---|
| secteur | 100 % |
| compétences (≥ 1) | 84 % |
| entreprise | 94 % |
| ville + GPS | 62 % |
| expérience | 58 % (dont environ la moitié devinée depuis le titre) |
| contrat | 53 % |
| niveau d'études | 46 % |
| télétravail | 21 % |
| publiées depuis moins de 12 mois | 65 % |

Sources : khdma.ma (95 %), ReKrute (187), Dreamjob.ma (72), InteractJob (2), Jawb.ma (1).
Villes : Casablanca 1 898, Rabat 911, El Jadida 98, Salé 93, Marrakech 71, Fès 64…

## Traitements

1. **Réparation ReKrute** : sur 440 lignes, titre et ville étaient décalés d'une colonne. On les reconstruit depuis la phrase « Découvrez l'offre d'emploi *TITRE*-*VILLE* de *ENTREPRISE* ».
2. **Dédoublonnage** par identifiant d'URL (rekrute/khdma), puis sur (titre, entreprise, ville) normalisés : −217 doublons.
3. **Filtre tech** sur le titre (mots-clés tech, liste d'exclusions métiers non tech), repêchage d'une offre si elle cite ≥ 3 compétences tech. Audit v2 : 101 faux positifs retirés (« automobile » pris pour « mobile », « développeur d'affaires », ingénieurs mécanique ou qualité) ; « engineer » exige désormais un qualificatif informatique. 67 annonces groupées (« X recrute 12 profils… ») sont exclues car on ne peut pas y apparier un CV à un poste.
4. **Compétences** : liste fournie par la source + extraction par expressions régulières dans le titre et la description, ramenées au vocabulaire des CV (ex. `Routing`→`Routage`, `Scikit-learn`→`scikit-learn`).
5. **Expérience, études, contrat, télétravail** : champ source, sinon regex sur la description, sinon indice du titre.
6. **Ville / GPS** : champ ville, sinon slug de l'URL, sinon titre, sinon description, puis géocodage par le référentiel.
   Ajouts v2, sans nouvelle collecte : alias courts seulement après une préposition de lieu (« basé à Casa », 10 offres), puis
   siège connu de l'employeur (hypothèse H-SIEGE, 94 offres). La colonne `ville_origine` indique d'où vient chaque ville.
7. **CV** : contrats normalisés (`Stage PFE`→`Stage`, `Interim`→`Intérim`), région ajoutée, GPS vérifiés (écart maximum de 3,2 km avec le référentiel).

## Hypothèses (à valider)

- **H-GPS** : la position d'une offre est le **centre de sa ville**, pas l'adresse de l'entreprise (précision de 1 à 5 km). Ça suffit pour une carte nationale et une distance domicile–offre, mais pas pour un temps de trajet intra-urbain.
- **Temps de trajet** : `matrice_trajets_villes.csv` (66 × 66 villes, colonnes `distance_vol_km`, `distance_route_km`, `duree_min`, `methode`), produite par `src/geo/trajet.py`. Durées routières OSRM (`methode = osrm`, relevé du 23/12/2026), voiture sans trafic ; 20 min forfaitaires dans une même ville (`forfait_intra_ville`).
- **H-EXP** : sans information, l'expérience minimale est déduite du titre : stage = 0, junior = 0–2, senior = 5+, lead/expert/architecte = 7+. Dans les données khdma, « 0.0 ans » est une valeur par défaut, donc traitée comme **inconnue**.
- **H-SECT** : le secteur vient du titre par des règles ordonnées (SIG > cyber > test > BDD > data > ERP > cloud > réseaux > gestion de projet > dev). Une offre « Data Engineer Azure » est donc classée `data_ia`.
- **H-TECH** : est « tech » un poste dont le cœur de métier est l'informatique. Les postes commerciaux qui vendent de l'IT sont exclus. La précision est estimée à environ 95 % sur un échantillon relu de 50 titres, avant l'audit v2 qui a retiré 101 faux positifs ; à confirmer par une relecture de 200 offres.
- **H-VILLE** : 103 offres de l'agrégateur « Jobiglo Maroc » sont rattachées à de petites villes (Tissa, Aït Baha, Assa…) pour des postes de data scientist ou de DevOps. C'est peu plausible : elles portent `ville_a_verifier = True`.
- **H-SIEGE** : si une offre ne cite aucun lieu, elle est placée au siège de son employeur quand celui-ci a un siège unique et
  connu au Maroc (Bank Al-Maghrib → Rabat, PORTNET → Casablanca, Fédération Royale Marocaine de Football → Salé…, liste
  `SIEGES` dans `referentiels.py`). Les groupes multi-sites (ALTEN, CGI, Orange…) et les cabinets de placement (Novancy, GEC,
  RED TIC…) sont exclus, car leurs missions sont chez le client. `ville_origine` = `siege_entreprise (hypothèse H-SIEGE)`.
- **H-DATE** : 35 % des offres ont plus d'un an (certaines datent de 2022). On les garde pour l'entraînement NLP. Pour l'application, il est conseillé de filtrer sur `anciennete_jours <= 365`.
- **H-CV** : les 400 CV sont **synthétiques**, générés à partir de profils types (22 profils, 16 villes). Ils sont concentrés sur Casablanca et Rabat (60 %) et sur le développement logiciel (48 %), ce qui suit à peu près la distribution des offres.
- Les descriptions khdma et ReKrute sont souvent **tronquées** (~155 caractères : `description_tronquee = True`, 34 % des offres). Les compétences de ces offres sont donc sous-estimées.

## Limites connues

- **38 % des offres n'ont pas de ville** (2 126 sur 5 545, contre 40 % avant la v2). Elles viennent presque toutes de khdma, où la description est coupée juste avant le « Lieu ». Ces offres ne peuvent pas aller sur la carte tant que la page de l'offre n'a pas été relue.
- Les valeurs de niveau d'études, de contrat et de télétravail sont souvent absentes : il faut prévoir une modalité « inconnu » dans les modèles plutôt qu'une imputation.

## Sources possibles pour la v2 (aucune collecte faite sans accord)

| Source | Type | Intérêt | Points d'attention |
|---|---|---|---|
| khdma.ma (pages de détail) | scraping HTML | Compléter la ville, le contrat et la description des 2 300 offres sans lieu | robots.txt, rythme lent |
| ReKrute.com | scraping HTML | Offres tech riches (expérience, études, secteur structurés) | CGU, pagination, anti-bot |
| Emploi.ma, MarocAnnonces, Dreamjob.ma | scraping HTML | Volume et diversité | doublons inter-sites |
| Indeed Maroc / LinkedIn | API partenaires seulement | Offres d'entreprises internationales | scraping interdit par les CGU, à éviter |
| ANAPEC (anapec.org) | portail public | Offres publiques et contrats d'insertion | qualité variable |
| OpenStreetMap / Nominatim | API | Géocodage à l'adresse ou au quartier (dépasser H-GPS) | 1 requête par seconde, attribution |
| OSRM / openrouteservice | API | Temps de trajet domicile–offre (variable du sujet) ; OSRM déjà utilisé pour `matrice_trajets_villes.csv` | quota |
| HCP / data.gov.ma | open data | Population, découpage régional pour la carte | – |
