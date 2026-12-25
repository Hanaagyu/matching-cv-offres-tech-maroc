# Sujet 4 — Collecte des offres tech (matching CV–offres) · EHTP GIS

```
projet_matching_cv_offres/
├── data/
│   ├── raw/                 # CSV bruts par source (raw_rekrute.csv, raw_emploi_ma.csv, raw_jawb.csv) + cache HTML
│   └── processed/           # offres_tech_100.csv (jeu final), offres_tech_clean_all.csv, quality_report.json
├── src/
│   ├── config.py            # requetes, taxonomie de competences, coordonnees des villes
│   ├── http_utils.py        # requetes polies (delai, retries, robots.txt, cache disque)
│   ├── base.py              # classe BaseScraper + extraction JSON-LD (schema.org JobPosting)
│   ├── scrape_rekrute.py · scrape_emploi_ma.py · scrape_jawb.py
│   ├── clean.py             # nettoyage + enrichissement + selection equilibree
│   └── pipeline.py          # orchestrateur
└── tests/                   # tests hors-ligne (parseur ReKrute, nettoyage, extraction)
```

## Lancer (depuis votre PC, avec acces Internet)
```bash
pip install -r requirements.txt
python -m src.pipeline --target 100                # scraping 4 sources + nettoyage + selection
python -m src.pipeline --target 100 --raw-per-source 150 --max-pages 8   # si < 100 offres finales
python -m src.pipeline --skip-scrape               # re-nettoyer sans re-scraper
python tests/test_pipeline.py                      # verifier le parseur/nettoyage
```
Les pages telechargees sont mises en cache (`data/raw/html`) : relancer ne re-telecharge rien.

## Sites qui bloquent les robots (Emploi.ma)
Emploi.ma refuse les requetes automatiques (constate le 18/12/2026). Le site n'est donc plus dans les sources par defaut, et le
code ne cherche pas a contourner ce blocage : il faut l'accord du site ou une API.

## Ce que fait le nettoyage
Dedoublonnage (URL puis texte) · suppression des annonces de plateforme (DIYA Pro…) · filtre **tech** (titre / secteur / competences) ·
suppression du bruit (traits de personnalite, "Matching global", URLs) · **anonymisation** emails/telephones · normalisation ville (+ lat/lon hors-ligne),
contrat (CDI/CDD/Stage/Freelance…), dates ISO · extraction de **competences** (taxonomie ~90 entrees), **experience min/max**, **niveau Bac+N**,
langue (fr/en/darija/ar) · drapeaux `expired` et `desc_truncated` · selection equilibree entre sources.

## Dictionnaire du jeu final (`offres_tech_100.csv`)
| Colonne | Description |
|---|---|
| offer_id | identifiant stable (source + hash) |
| source, url | site d'origine et lien |
| title, company | intitule nettoye, entreprise (si disponible) |
| description, full_text | texte nettoye ; titre + description (entree des embeddings) |
| city, lat, lon | ville normalisee et coordonnees (carte + temps de trajet) |
| sector, contract_type | secteur d'origine ; CDI/CDD/Stage/Freelance/Intérim/Alternance |
| exp_min, exp_max | annees d'experience demandees |
| education_bac_plus | niveau de diplome (2, 3, 4, 5…) |
| skills, n_skills | competences detectees (separees par `|`) |
| remote | teletravail (Oui/Non/Hybride) |
| lang | fr / en / darija / ar |
| date_publication, date_deadline, date_scraped | dates ISO |
| expired, desc_truncated | qualite : offre expiree, description coupee |

## Limites connues
- Les sélecteurs/URLs de listing (ReKrute, Emploi.ma, Jawb.ma) n'ont pas pu etre testes en direct ; le parseur ReKrute est valide sur une page reelle
  reconstituee. Si un site change son HTML, ajustez `link_regex` / `listing_url` dans le scraper concerne (≈ 5 lignes).
- LinkedIn et Indeed ne sont pas inclus : anti-bot et CGU interdisant le scraping. Ajouter une source = heriter de `BaseScraper`.
- `data/processed` contient actuellement le resultat sur votre ancien fichier Jawb (4 offres tech seulement) : lancez le pipeline pour obtenir les 100.
- Prochaines etapes du sujet : CV synthetiques (300–500) et ≥ 1 000 paires CV–offre annotees.
