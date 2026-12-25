"""Tests hors ligne du collecteur khdma.ma (aucune requête) : python src/scraping/tests/test_collect_khdma.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collect_khdma as k

LISTING = """<html><body><p>1 234 offres trouvées</p>
<a class="listing" href="https://khdma.ma/offre-emploi-maroc/developpeur-java-rabat-1001">
<h3 class="k-card-title">Développeur Java Nouveau</h3><span class="k-meta">Société Test</span>
<span class="k-meta-date">16/12/2026</span><span class="k-job-ville">Rabat</span>
<p class="k-card-desc">... Java et SQL</p></a></body></html>""".encode()

DETAIL = """<html><body><h1 class="k-article-title">Développeur Java</h1><div class="k-article-desc">Java</div>
<ul class="k-widget-list"><li><span class="k-widget-label">Employeur</span><span class="k-widget-value">Société Test</span></li>
<li><span class="k-widget-label">Lieu</span><span class="k-widget-value">Rabat</span></li>
<li><span class="k-widget-label">Date de publication</span><span class="k-widget-value">16/12/2026</span></li></ul>
</body></html>""".encode()


def test_listing():
    rows = k.parse_listing(LISTING)
    assert len(rows) == 1 and rows[0]["title"] == "Développeur Java"
    assert rows[0]["company"] == "Société Test" and rows[0]["city"] == "Rabat"
    assert k.declared_total(LISTING) == 1234
    assert k.offer_id_from_url(rows[0]["url"]) == "khdma-1001"


def test_fiche():
    d = k.parse_detail(DETAIL)
    assert (d["title"], d["company"], d["city"], d["date_publication"]) == ("Développeur Java", "Société Test", "Rabat", "2026-12-16")


def test_filtre_tech():
    assert k.classify_tech("Développeur Java")[0]
    assert not k.classify_tech("Développeur commercial ERP")[0]
    assert not k.classify_tech("Comptable")[0]


def test_anonymisation():
    t = k.scrub_pii("Contact : rh@exemple.ma ou 06 12 34 56 78")
    assert "@" not in t and "12 34" not in t


if __name__ == "__main__":
    for nom, f in list(globals().items()):
        if nom.startswith("test_"):
            f()
            print("OK", nom)
