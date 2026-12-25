"""Tests hors ligne des scrapers Dreamjob.ma et InteractJob, sur des pages fictives (pas des pages réelles des sites)."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.scrape_dreamjob import DreamjobScraper, entreprise_du_titre
from src.scrape_interactjob import InteractJobScraper

ART = """<html><head><title>x</title><script type="application/ld+json">{"@graph":[{"@type":"Article",
"datePublished":"2026-12-18T10:00:00+00:00","articleSection":["Informatique"]}]}</script></head><body>
<h1>Société Test recrute 2 développeurs Java en CDI à Rabat</h1><nav>menu</nav>
<div class="entry-content"><p>Mission : développer en Java et SQL.</p></div></body></html>"""
FICHE = """<html><body><h1>Développeur Full Stack (H/F)</h1><main><p>Poste en CDI. Compétences : React et Laravel.</p></main></body></html>"""


def test_dreamjob():
    r = DreamjobScraper(None).parse_detail(ART, "https://www.dreamjob.ma/emploi/societe-test-recrute-2-developpeurs/")
    assert (r["company"], r["city"], r["contract_type"], r["sector"]) == ("Société Test", "Rabat", "CDI", "Informatique")
    assert r["date_publication"].startswith("2026-12-18") and "menu" not in r["description"]
    assert entreprise_du_titre("3 postes à pourvoir chez Société Test à Casablanca") == "Société Test"


def test_liens():
    h = '<a href="https://www.dreamjob.ma/emploi/societe-test-recrute/">a</a><a href="/emploi/page/2/">b</a>'
    assert DreamjobScraper.link_regex.findall(h) == ["https://www.dreamjob.ma/emploi/societe-test-recrute/"]
    assert InteractJobScraper.link_regex.findall('<a href="/offres/developpeur-rabat">') == ["/offres/developpeur-rabat"]


def test_interactjob():
    r = InteractJobScraper(None).parse_detail(FICHE, "https://www.interactjob.ma/offres/developpeur-full-stack-marrakech")
    assert r["city"] == "Marrakech" and r["contract_type"] == "CDI"


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            f(); print("OK", n)
