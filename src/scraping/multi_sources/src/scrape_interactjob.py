"""Scraper InteractJob (fiches : /offres/<slug>).

AJOUTÉ APRÈS LA COLLECTE du 20/12/2026 : ce n'est pas le script qui a produit les 2 offres InteractJob du
fichier brut (script d'origine non retrouvé).
"""
import re
from bs4 import BeautifulSoup
from .base import BaseScraper, generic_parse, html_to_text
from .clean import normalize_city


class InteractJobScraper(BaseScraper):
    name = "InteractJob"
    base_url = "https://www.interactjob.ma"
    link_regex = re.compile(r'((?:https?://(?:www\.)?interactjob\.ma)?/offres/[a-z0-9%\-]{6,})(?=["\'/?#])')

    def listing_url(self, query, page):
        return f"{self.base_url}/offres", {"page": page} if page > 1 else None

    def collect_urls(self, queries, max_pages, limit):  # petit site : une seule liste, sans mot-clé
        return super().collect_urls(["toutes"], max_pages, limit)

    def parse_detail(self, html, url):
        rec = generic_parse(html, url, self.name)
        if not rec:
            return None
        texte = html_to_text(html)
        rec["title"] = re.sub(r"\s*[-|–]\s*InteractJob.*$", "", rec["title"], flags=re.I)
        slug = url.rstrip("/").rsplit("/", 1)[-1].replace("-", " ")
        rec["city"] = rec.get("city") or normalize_city(slug)[0] or normalize_city(rec["description"][:1500])[0]
        if not rec.get("contract_type"):
            m = re.search(r"\b(CDI|CDD|Stage|Freelance|Int[eé]rim|Alternance)\b", texte)
            rec["contract_type"] = m.group(1) if m else None
        rec["company"] = rec.get("company") or "Entreprise cliente d’InteractJob"
        return rec
