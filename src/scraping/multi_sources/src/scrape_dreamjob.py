"""Scraper Dreamjob.ma (articles d'offres : /emploi/<slug>/ et /stage/<slug>/).

AJOUTÉ APRÈS LA COLLECTE du 19/12/2026 : ce n'est pas le script qui a produit les 686 offres Dreamjob.ma du
fichier brut (script d'origine non retrouvé). Les règles sur les titres sont contrôlées sur ces 686 offres.
"""
import json, re
from bs4 import BeautifulSoup
from .base import BaseScraper, generic_parse, html_to_text
from .clean import normalize_city

VERBES = (r"(?:recrute(?:nt)?|recherche|embauche|lance|ouvre|renforce|propose|annonce|cherche|organise|offre|"
          r"complète|agrandit|étoffe|prépare|poursuit|accueille|continue)\b")


def entreprise_du_titre(titre):
    """« Capgemini recrute 4 profils… » -> Capgemini ; « 5 postes chez Alten à Rabat » -> Alten ; sinon None."""
    t = re.sub(r"^[^:]{3,60}:\s+(?=.*\b" + VERBES + ")", "", titre.strip())
    m = re.match(r"(?:La |Le |L['’])?(.{2,60}?)\s+" + VERBES, t)
    if m and not re.match(r"\d", m.group(1)):
        return m.group(1).strip(" ,:-")
    m = re.search(r"\bchez\s+(.{2,60}?)(?=\s+(?:à|en|pour|au|aux|dans|avec|sur|et ses)\s|\s*[:,–(]|$)", t)
    return m.group(1).strip() if m else None


def _article(soup):
    """Bloc JSON-LD schema.org d'un article (date et rubrique), ou {}."""
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for it in items:
            if isinstance(it, dict) and it.get("datePublished"):
                return it
    return {}


class DreamjobScraper(BaseScraper):
    name = "Dreamjob.ma"
    base_url = "https://www.dreamjob.ma"
    link_regex = re.compile(r'((?:https?://(?:www\.)?dreamjob\.ma)?/(?:emploi|stage)/(?!page/)[a-z0-9%\-]{12,}/)')

    def listing_url(self, query, page):
        """Le site est un blog : on parcourt ses rubriques, sans mot-clé (le filtre tech est appliqué par clean.py)."""
        return f"{self.base_url}/{query}/" + (f"page/{page}/" if page > 1 else ""), None

    def collect_urls(self, queries, max_pages, limit):
        urls = {}
        for rubrique in ("emploi", "stage"):
            reste = limit - len(urls)
            if reste > 0:
                urls.update(dict.fromkeys(super().collect_urls([rubrique], max_pages, reste)))
        return list(urls)

    def parse_detail(self, html, url):
        rec = generic_parse(html, url, self.name)
        if not rec:
            return None
        soup = BeautifulSoup(html, "lxml")
        art = _article(soup)
        corps = soup.select_one(".entry-content, .post-content, .td-post-content") or soup.find("article")
        if corps:
            for bruit in corps.select("script, style, nav, form, .sharedaddy, .related-posts"):
                bruit.decompose()
            rec["description"] = html_to_text(str(corps))
        rec["title"] = re.sub(r"\s*[-|–]\s*Dreamjob(?:\.ma)?\s*$", "", rec["title"], flags=re.I)
        rec["company"] = rec.get("company") or entreprise_du_titre(rec["title"])
        rec["city"] = rec.get("city") or normalize_city(rec["title"])[0] or normalize_city(rec["description"][:1500])[0]
        meta = soup.find("meta", property="article:published_time")
        rec["date_publication"] = rec.get("date_publication") or art.get("datePublished") or (meta.get("content") if meta else None)
        rub = art.get("articleSection")
        rec["sector"] = rec.get("sector") or (rub[0] if isinstance(rub, list) and rub else rub) or None
        if not rec.get("contract_type"):
            m = re.search(r"\b(CDI|CDD|Stages?|Freelance|Int[eé]rim|Alternance)\b", rec["title"], re.I)
            rec["contract_type"] = m.group(1) if m else ("Stage" if "/stage/" in url else None)
        return rec
