# Guide d'annotation des paires CV – offre

**Fichier :** `paires_annotees_v2.csv` (1 200 paires). La colonne `label_annotation` a été remplie par une **IA (Claude)**,
paire par paire, avec une justification courte (`justification_annotation`). Ce n'est pas une annotation humaine : elle doit
être **validée par un humain** sur l'échantillon de 100 paires marquées `a_verifier = oui`. Les colonnes `score_silver` et
`pertinent_silver` viennent des anciennes règles de `prep.py` et ne servent plus d'étiquettes.

## Question à se poser

« Si j'étais recruteur pour cette offre, est-ce que je convoquerais ce candidat ? » On lit le titre et les compétences du CV,
puis le titre, les compétences, l'expérience demandée, la ville et le contrat de l'offre.

## Étape 1 : le métier fixe le niveau de départ

| Niveau | Quand | Exemples |
|---|---|---|
| **3** très pertinent | même métier, même technologie principale, compétences clés présentes | DBA Oracle ↔ DBA Oracle ; Data engineer ↔ Data engineer |
| **2** pertinent | métier voisin, ou même métier avec une technologie clé à acquérir | Front React ↔ Full stack React/Node ; Analyste BI ↔ Data analyst |
| **1** peu pertinent | domaine lié mais métier différent | Admin systèmes ↔ Support IT L1 ; Géomaticien ↔ Topographe |
| **0** pas pertinent | aucun rapport, ou offre hors informatique | Admin réseaux ↔ Commercial terrain |

## Étape 2 : on retire 1 niveau par écart important (sans descendre sous 0)

- **Compétences clés absentes** du CV (la technologie qui donne son nom au poste).
- **Expérience** : il manque 3 ans ou plus par rapport à la demande.
- **Lieu** : trajet de plus de 60 min **et** offre hors du rayon de mobilité du candidat (sauf télétravail accepté des deux côtés).
- **Contrat incompatible** : CDI recherché ↔ mission freelance ; emploi ↔ alternance.
- **Diplôme** : 3 niveaux d'écart ou plus (Bac+2 pour un Bac+5 exigé). Pénalité secondaire : ne fait jamais passer de 1 à 0.

## Cas rédhibitoires (on retire 2 niveaux, souvent 0)

- Stagiaire ou junior (0–2 ans) face à un poste senior, lead, expert ou architecte (6 ans et plus).
- Profil expérimenté face à une offre de **stage** ; stagiaire face à un emploi non stage (au mieux 1).

## Règles pratiques

- Ville, contrat ou expérience **inconnus** dans l'offre : pas de pénalité.
- Profil **surqualifié** (ingénieur senior ↔ technicien support) : 1.
- Garder le **3** pour les correspondances nettes sans aucune pénalité.
- En cas de doute entre deux niveaux, prendre le plus bas et l'écrire dans la justification.

## Comment valider (à faire par l'équipe)

1. Filtrer `a_verifier = oui` (100 paires, 25 par niveau, 64 profils différents).
2. **Sans regarder `label_annotation`**, mettre votre propre niveau (0, 1, 2 ou 3) dans `label_humain`. Masquer la colonne aide.
3. Enregistrer en CSV, puis lancer `python src/annotation/accord_annotateurs.py data/annotation/paires_annotees_v2.csv`.
   Le script donne l'accord et le **kappa de Cohen** (pondéré, adapté à une échelle 0–3) et liste les désaccords.
4. Discuter les désaccords. Si une règle du guide est en cause, corriger les paires concernées. Si le kappa pondéré est
   inférieur à 0,6, relire davantage de paires.
5. Relancer `models.py` : il utilise `label_humain` quand il est rempli, sinon `label_annotation`.

On peut aussi remplir `label_humain` sur d'autres paires : elles seront prises en compte de la même façon.
