"""Scraper Emploi.ma (URLs d'offres : /offre-emploi-maroc/<slug>-<id>)."""
import logging, re
from bs4 import BeautifulSoup
from .base import BaseScraper, generic_parse, html_to_text

log = logging.getLogger("scraper")
INFO_CATEGORY = "im_field_offre_metiers:31"   # « Informatique, nouvelles technologies »


class EmploiMaScraper(BaseScraper):
    name = "Emploi.ma"
    base_url = "https://www.emploi.ma"
    link_regex = re.compile(r'(/offre-emploi-maroc/[^"\'\s<>?#]+-\d+)')

    def listing_url(self, query, page):  # non utilise (collect_urls surcharge)
        raise NotImplementedError

    def _listings(self, queries, page):
        yield f"{self.base_url}/recherche-jobs-maroc/", {"f[0]": INFO_CATEGORY, "page": page - 1}   # categorie IT
        for q in queries:
            yield f"{self.base_url}/recherche-jobs-maroc/{q.replace(' ', '%20')}", {"page": page - 1}  # recherche par mot-cle

    def collect_urls(self, queries, max_pages, limit):
        urls: dict[str, None] = {}
        for u0, p0 in self._listings(queries, 1):
            for page in range(1, max_pages + 1):
                u, params = next(x for x in self._listings(queries, page) if x[0] == u0)
                html = self.f.get(u, params)
                new = [x for x in dict.fromkeys(self._abs(m) for m in self.link_regex.findall(html or "")) if x not in urls] if html else []
                urls.update(dict.fromkeys(new))
                log.info("[%s] %s page=%d -> %d nouvelles URLs (total %d)%s", self.name, u0.split(".ma")[1], page, len(new), len(urls),
                         "" if html else "  [page non recuperee]")
                if not new or len(urls) >= limit:
                    break
            if len(urls) >= limit:
                break
        return list(urls)[:limit]

    def parse_detail(self, html, url):
        rec = generic_parse(html, url, self.name)
        if not rec:
            return None
        soup = BeautifulSoup(html, "lxml")
        text = "\n".join(l.strip() for l in soup.get_text("\n").split("\n") if l.strip())
        flat = html_to_text(html)

        def field(label):
            m = re.search(rf"(?:^|\n){label}\s*:?\s*\n?\s*([^\n]+)", text, re.I)
            return m.group(1).strip() if m else None

        # <title> : "Offre d'emploi Maroc : Titre - Ville - Region"
        t = (soup.title.get_text(strip=True) if soup.title else "")
        m = re.match(r"Offre d.emploi Maroc\s*:\s*(.+)", t)
        if m:
            parts = [x.strip() for x in m.group(1).split(" - ")]
            if len(parts) >= 3:
                rec["city"] = rec.get("city") or parts[-2]
        rec["city"] = rec.get("city") or field(r"R[eé]gion(?: de)?")
        rec["sector"] = rec.get("sector") or field(r"Secteur d.activit[eé]")
        rec["contract_type"] = rec.get("contract_type") or field(r"(?:Type de contrat|Contrat propos[eé])")
        rec["experience_text"] = field(r"Niveau d.exp[eé]rience")
        rec["education_text"] = field(r"Niveau d.[eé]tudes? requis")
        rec["company"] = rec.get("company") or field(r"Entreprise")
        m = re.search(r"Publi[eé]e? le\s*(\d{2})-(\d{2})-(\d{4})", flat)
        if m and not rec.get("date_publication"):
            rec["date_publication"] = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
        # description = du bloc "Details de l'annonce" jusqu'aux "Criteres de l'annonce"
        m = re.search(r"D[eé]tails de l.annonce(.*?)(?:Crit[eè]res de l.annonce|$)", flat, re.S | re.I)
        if m and len(m.group(1).strip()) > 150:
            rec["description"] = m.group(1).strip()
        return rec
