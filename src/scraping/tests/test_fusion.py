"""Contrôle de la fusion sur le fichier brut livré (hors ligne) : python src/scraping/tests/test_fusion.py

On reconstitue l'export multi_sources à partir du fichier brut, on refusionne, puis on compare avec l'original.
"""
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(RACINE / "src" / "scraping"))
import pandas as pd
import fusionner_sources as f

BRUT = RACINE / "data" / "raw" / "offers_mergedANA HANAA.csv"


def test_aller_retour():
    brut = f.lire(BRUT)
    assert list(brut.columns) == f.COLONNES
    multi = brut[brut.dataset_origin == "offres_tech_clean_all.csv"]
    export = multi.rename(columns={v: k for k, v in f.MULTI.items()})
    res = f.fusionner(base=brut[brut.dataset_origin == "offers_clean.csv"], multi=export)
    assert len(res) == len(brut)
    # multi_poste est recalculé avec la règle de build_dataset.py : la règle d'origine n'est pas connue
    cols = [c for c in f.COLONNES if c != "multi_poste"]
    assert (res[cols].fillna("") == brut[cols].fillna("")).all().all()


def test_khdma_et_doublons():
    k = pd.DataFrame([{"offer_id": "khdma-1", "title": "Développeur Java en CDI", "company": "Société Test", "city": "Rabat",
                       "url": "https://khdma.ma/offre-emploi-maroc/developpeur-java-1", "date_publication": "2026-12-16",
                       "description": "3 ans d'expérience, Bac+5, Java et SQL", "is_tech": "True", "sector": "ingenierie_it"}])
    r = f.fusionner(khdma=pd.concat([k, k]))
    assert len(r) == 1 and list(r.columns) == f.COLONNES
    o = r.iloc[0]
    assert (o.offer_id, o.contract_type, o.exp_min, o.edu_rank) == ("1", "CDI", 3, 5) and "java" in o.skills_extracted


if __name__ == "__main__":
    for nom, fct in list(globals().items()):
        if nom.startswith("test_"):
            fct()
            print("OK", nom)
