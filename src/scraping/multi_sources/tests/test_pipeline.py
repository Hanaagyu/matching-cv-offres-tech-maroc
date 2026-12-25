"""Tests hors-ligne : python -m pytest tests  (ou python tests/test_pipeline.py)"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import pandas as pd
from src.scrape_rekrute import RekruteScraper
from src.scrape_emploi_ma import EmploiMaScraper
from src.clean import clean, extract_experience, extract_skills, normalize_city, clean_text

HTML = (pathlib.Path(__file__).parent / "fixtures" / "rekrute_sample.html").read_text(encoding="utf-8")
URL = "https://www.rekrute.com/offre-emploi-developpeur-full-stack-hf-recrutement-manpower-agences-casablanca-169986.html"


def test_rekrute_parser():
    r = RekruteScraper(None).parse_detail(HTML, URL)
    assert r["city"] == "Casablanca" and r["contract_type"] == "CDI" and r["remote"] == "Hybride"
    assert r["date_deadline"] == "2027-01-25" and "Junior" in r["experience_text"] and r["education_text"].startswith("Bac +3")
    assert r["description"].startswith("Entreprise") and "Traits de personnalité" not in r["description"]


def test_cleaning_and_features():
    r = RekruteScraper(None).parse_detail(HTML, URL)
    df, st = clean(pd.DataFrame([r]))
    row = df.iloc[0]
    assert st["output"] == 1 and row["city"] == "Casablanca" and abs(row["lat"] - 33.57) < 0.01
    assert row["exp_min"] == 1 and row["exp_max"] == 3 and row["education_bac_plus"] == 3
    assert {"java", "react", "docker", "postgresql", "typescript", "spring boot"} <= set(row["skills"].split("|"))
    assert "rh@" not in row["description"] and "[EMAIL]" in row["description"] and "[TEL]" in row["description"]


F = pathlib.Path(__file__).parent / "fixtures"


def test_rekrute_2026_layout():
    r = RekruteScraper(None).parse_detail((F / "rekrute_2026.html").read_text(encoding="utf-8"), "https://www.rekrute.com/offre-emploi-x-recrutement-whiti-services-casablanca-185766.html")
    assert r["company"] == "WHITI Services" and r["city"] == "Casablanca" and r["contract_type"] == "CDI" and r["remote"] == "Hybride"
    assert r["experience_text"] == "Junior (1 à 3 ans)" and r["education_text"] == "Bac +3 minimum" and r["sector"] == "Informatique / Electronique / Informatique"
    assert r["date_deadline"] == "2026-10-27" and r["expired"] is True
    assert r["description"].upper().startswith("ENTREPRISE") and "Découvre" not in r["description"] and "PROFIL RECHERCHÉ" not in r["description"]


def test_emploi_ma_parser():
    r = EmploiMaScraper(None).parse_detail((F / "emploi_ma_sample.html").read_text(encoding="utf-8"), "https://www.emploi.ma/offre-emploi-maroc/ingenieur-developpeur-java-jee-3155083")
    assert r["city"] == "Tanger" and r["contract_type"] == "CDI" and "Bac+5" in r["education_text"] and "entre 2 ans et 5 ans" in r["experience_text"]
    df, st = clean(pd.DataFrame([r]))
    assert df.iloc[0]["exp_min"] == 2 and df.iloc[0]["exp_max"] == 5 and df.iloc[0]["education_bac_plus"] == 5 and "spring boot" in df.iloc[0]["skills"]


def test_nontech_and_company():
    rows = [dict(source="ReKrute", url=f"u{i}", title=t, description="x " * 150 + "Python SQL Docker Git Java", city="Casablanca") for i, t in
            enumerate(["[CGI] Business développeur (secteur énergie)", "[Danone] Material Planner (H/F)", "[CGI] Développeur Java (H/F)"])]
    df, _ = clean(pd.DataFrame(rows))
    assert df["title"].tolist() == ["Développeur Java (H/F)"] and df.iloc[0]["company"] == "CGI"
    assert normalize_city("Casanearshore")[0] == "Casablanca"


def test_helpers():
    assert extract_experience(None, "Expérience de 5 ans minimum en Java") == (5, None)
    assert "c++" in extract_skills("Maîtrise de C++ et Python") and "java" not in extract_skills("JavaScript uniquement")
    assert normalize_city("Casablanca et région - Maroc")[0] == "Casablanca" and normalize_city("Fès")[0] == "Fès"
    assert "http" not in clean_text("Voir https://x.com/abc ok")


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
