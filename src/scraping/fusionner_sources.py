"""Fusionne les exports des collecteurs au format de data/raw/offers_mergedANA HANAA.csv (37 colonnes).

ÉCRIT APRÈS LA COLLECTE : ce n'est pas le script qui a créé le fichier brut livré (script d'origine non retrouvé).
Il sert à refaire une collecte complète, ou à ajouter de nouvelles offres au fichier existant.

    python src/scraping/fusionner_sources.py --khdma data/processed/collect_khdma.csv \
        --multi src/scraping/multi_sources/data/processed/offres_tech_clean_all.csv \
        --base "data/raw/offers_mergedANA HANAA.csv" --sortie build/offres_fusionnees.csv

--khdma  sortie de collect_khdma.py ; --multi  sortie de multi_sources ; --base  fichier brut existant à compléter.
Au moins un des trois est requis. Une offre déjà présente (même URL) est gardée telle quelle : la base passe en premier.
Le script n'écrase jamais un fichier existant.
"""
import argparse
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent / "multi_sources"))
from src.clean import (extract_education, extract_experience, extract_skills, normalize_city,  # noqa: E402
                       normalize_contract)

COLONNES = ["offer_id", "job_title", "company", "description", "required_skills", "optional_skills", "experience_required",
            "education_required", "contract_type", "employment_type", "sector", "city", "region", "publication_date", "source",
            "source_url", "latitude", "longitude", "collected_at", "text_norm", "experience_years", "edu_rank",
            "education_norm", "city_norm", "city_match_score", "skills_extracted", "dataset_origin", "exp_min", "exp_max",
            "n_skills", "remote", "lang", "date_deadline", "expired", "desc_truncated", "is_tech", "multi_poste"]
# export multi_sources -> fichier brut
MULTI = {"title": "job_title", "url": "source_url", "lat": "latitude", "lon": "longitude", "skills": "skills_extracted",
         "education_bac_plus": "edu_rank", "date_publication": "publication_date", "date_scraped": "collected_at",
         "full_text": "text_norm"}
RX_MULTI_POSTE = re.compile(r"recrute \d+ |\d+ (?:profils|postes)|campagne de recrutement", re.I)


def lire(chemin):
    return pd.read_csv(chemin, dtype=str, encoding="utf-8-sig", low_memory=False)


def cle_url(u):
    return re.sub(r"[?#].*$", "", str(u)).rstrip("/").lower()


def depuis_multi(d):
    d = d.rename(columns=MULTI)
    d["is_tech"] = d["is_tech"] if "is_tech" in d else "True"  # clean.py ne garde que les offres tech
    d["multi_poste"] = d["job_title"].fillna("").map(lambda t: str(bool(RX_MULTI_POSTE.search(t))))
    d["dataset_origin"] = "offres_tech_clean_all.csv"
    return d.reindex(columns=COLONNES)


def depuis_khdma(d):
    titre, desc = d["title"].fillna(""), d["description"].fillna("")
    texte = titre + ". " + desc
    exp = [extract_experience(None, t) for t in texte]
    villes = [normalize_city(c) if pd.notna(c) else (None, None, None) for c in d["city"]]
    comp = texte.map(extract_skills)
    return pd.DataFrame({
        "offer_id": d["offer_id"].str.replace("khdma-", "", regex=False), "job_title": titre, "company": d["company"],
        "description": desc, "contract_type": [normalize_contract("", t) for t in titre], "sector": d["sector"],
        "city": d["city"], "publication_date": d["date_publication"], "source": "khdma", "source_url": d["url"],
        "latitude": [v[1] for v in villes], "longitude": [v[2] for v in villes], "text_norm": texte,
        "edu_rank": [extract_education(None, t) for t in desc], "skills_extracted": comp.map("|".join),
        "exp_min": [e[0] for e in exp], "exp_max": [e[1] for e in exp], "n_skills": comp.map(len), "is_tech": d["is_tech"],
        "multi_poste": titre.map(lambda t: str(bool(RX_MULTI_POSTE.search(t)))),
        "dataset_origin": "collect_khdma.csv",
    }).reindex(columns=COLONNES)


def fusionner(base=None, khdma=None, multi=None):
    parts = []
    if base is not None:
        parts.append(base.reindex(columns=COLONNES))
    if khdma is not None:
        parts.append(depuis_khdma(khdma))
    if multi is not None:
        parts.append(depuis_multi(multi))
    if not parts:
        raise ValueError("Aucune source à fusionner")
    tout = pd.concat([p.astype(object) for p in parts], ignore_index=True)
    return tout[~tout["source_url"].map(cle_url).duplicated()].reset_index(drop=True)


def main():
    ap = argparse.ArgumentParser(description="Fusion des exports de collecte au format du fichier brut")
    for nom in ("base", "khdma", "multi"):
        ap.add_argument(f"--{nom}", type=Path)
    ap.add_argument("--sortie", type=Path, default=Path("build/offres_fusionnees.csv"))
    a = ap.parse_args()
    if not (a.base or a.khdma or a.multi):
        ap.error("indiquer au moins --base, --khdma ou --multi")
    if a.sortie.exists():
        ap.error(f"{a.sortie} existe déjà : choisir un autre nom")
    res = fusionner(*(lire(p) if p else None for p in (a.base, a.khdma, a.multi)))
    a.sortie.parent.mkdir(parents=True, exist_ok=True)
    res.to_csv(a.sortie, index=False, encoding="utf-8-sig")
    print(f"{a.sortie} : {len(res)} offres")
    print(res["source"].value_counts().to_string())


if __name__ == "__main__":
    main()
