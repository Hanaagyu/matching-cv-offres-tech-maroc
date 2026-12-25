"""Scraper Jawb.ma (offres en francais / darija)."""
import re
from bs4 import BeautifulSoup
from .base import BaseScraper, generic_parse, html_to_text


class JawbScraper(BaseScraper):
    name = "Jawb.ma"
    base_url = "https://jawb.ma"
    link_regex = re.compile(r'(/offres/[a-z0-9\-]+-[0-9a-f]{8})(?![\w/-])')

    def listing_url(self, query, page):
        return f"{self.base_url}/offres", {"q": query, "page": page}

    def parse_detail(self, html, url):
        rec = generic_parse(html, url, self.name)
        if not rec:
            return None
        text = html_to_text(html)
        if not rec.get("contract_type"):
            m = re.search(r"\b(CDI|CDD|Stage|Freelance|Int[eé]rim|Alternance)\b", text)
            rec["contract_type"] = m.group(1) if m else None
        # titre type "Poste — Ville | Entreprise - Entreprise" -> on retire le suffixe societe
        m = re.search(r"\s[-–]\s([^-–]+)$", rec["title"])
        if m and not rec.get("company"):
            rec["company"] = m.group(1).strip()
        return rec
