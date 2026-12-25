# Comparaison de modèles de score CV–offre (v2)

Depuis la racine du dépôt :
```
pip install -r requirements.txt
python src/modeling/prep.py data/raw build/modeling      # offres, 16 000 paires, étiquettes silver (règles)
python src/modeling/models.py build/modeling results data/annotation/paires_annotees_v2.csv   # modèles sur les 1 200 paires annotées
```
17 variables, dont `offre_completude` (part des 5 champs clés renseignés dans l'offre). Les quantiles du score
(`xgb_score_quantiles.json`) sont calculés sur les paires dont l'offre figure dans `data/processed/offres_tech_maroc_v1.csv`.
Si `sentence-transformers` est installé et que le modèle `paraphrase-multilingual-MiniLM-L12-v2` est téléchargeable,
M2 utilise Sentence-BERT ; sinon un substitut LSA (TF-IDF + SVD) est utilisé et signalé dans `resultats/config.json`.

**Étiquettes.** Avec le 3ᵉ argument, `models.py` utilise les 1 200 paires de `paires_annotees_v2.csv` :
`label_humain` quand il est rempli (validation humaine), sinon `label_annotation` (annotation assistée par IA, voir
`data/annotation/guide_annotation.md`). Il ajoute M5s, un XGBoost appris sur les 16 000 paires à étiquettes silver
(règles de prep.py), pour comparaison. Sans 3ᵉ argument, on retombe sur les étiquettes silver.

Accord IA–humain (kappa de Cohen) : `python src/annotation/accord_annotateurs.py data/annotation/paires_annotees_v2.csv`.
