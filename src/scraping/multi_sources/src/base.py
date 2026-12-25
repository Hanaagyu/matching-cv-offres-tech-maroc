"""Classe de base des scrapers + extraction generique (JSON-LD schema.org JobPosting)."""
import json, logging, re
from datetime import datetime, timedelta
from bs4 import BeautifulSoup
from .http_utils import Fetcher

log = logging.getLogger("scraper")
RAW_COLUMNS = ["offer_id", "source", "url", "title", "company", "description", "city", "sector",
               "contract_type", "experience_text", "education_text", "remote", "date_publication",
               "date_deadline", "date_scraped", "expired"]


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html or "", "lxml")
    for br in soup.find_all(["br", "li", "p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article", "ul", "ol"]):
        br.append("\n")
    return re.sub(r"\n\s*\n+", "\n", soup.get_text()).strip()


def jsonld_job(soup: BeautifulSoup) -> dict:
    """Retourne le premier objet JobPosting trouve dans les balises JSON-LD (ou {})."""
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        items = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for it in items:
            if isinstance(it, dict) and "JobPosting" in str(it.get("@type")):
                return it
    return {}


def parse_relative_date(text: str, now: datetime | None = None) -> str | None:
    now = now or datetime.now()
    t = (text or "").lower()
    if "aujourd" in t:
        return now.date().isoformat()
    if "hier" in t:
        return (now - timedelta(days=1)).date().isoformat()
    m = re.search(r"il y a\s+(\d+)\s+(jour|semaine|mois|heure|minute)", t)
    if m:
        n, unit = int(m.group(1)), m.group(2)
        days = {"jour": 1, "semaine": 7, "mois": 30, "heure": 0, "minute": 0}[unit] * n
        return (now - timedelta(days=days)).date().isoformat()
    return None


def generic_parse(html: str, url: str, source: str) -> dict | None:
    soup = BeautifulSoup(html, "lxml")
    job = jsonld_job(soup)
    h1 = soup.find("h1")
    title = (job.get("title") or (h1.get_text(" ", strip=True) if h1 else "")
             or (soup.find("meta", property="og:title") or {}).get("content", "")).strip()
    if not title:
        return None
    desc = html_to_text(job.get("description", "")) if job.get("description") else ""
    if len(desc) < 150:
        main = soup.find("main") or soup.find("article") or soup.body
        desc = html_to_text(str(main)) if main else ""
    loc = job.get("jobLocation") or {}
    loc = loc[0] if isinstance(loc, list) and loc else loc
    city = (loc.get("address", {}) or {}).get("addressLocality") if isinstance(loc, dict) else None
    org = job.get("hiringOrganization") or {}
    emp = job.get("employmentType")
    return {
        "source": source, "url": url, "title": title, "description": desc,
        "company": org.get("name") if isinstance(org, dict) else None, "city": city,
        "sector": job.get("industry"), "contract_type": ", ".join(emp) if isinstance(emp, list) else emp,
        "experience_text": None, "education_text": None, "remote": job.get("jobLocationType"),
        "date_publication": job.get("datePosted"), "date_deadline": job.get("validThrough"),
    }


class BaseScraper:
    name = "base"
    link_regex: re.Pattern

    def __init__(self, fetcher: Fetcher):
        self.f = fetcher

    def listing_url(self, query: str, page: int) -> tuple[str, dict | None]:
        raise NotImplementedError

    def parse_detail(self, html: str, url: str) -> dict | None:
        return generic_parse(html, url, self.name)

    def collect_urls(self, queries, max_pages: int, limit: int) -> list[str]:
        urls: dict[str, None] = {}
        for q in queries:
            for p in range(1, max_pages + 1):
                u, params = self.listing_url(q, p)
                html = self.f.get(u, params)
                if not html:
                    break
                found = [self._abs(m) for m in self.link_regex.findall(html)]
                new = [x for x in found if x not in urls]
                for x in new:
                    urls[x] = None
                log.info("[%s] q=%r page=%d -> %d nouvelles URLs (total %d)", self.name, q, p, len(new), len(urls))
                if not new or len(urls) >= limit:
                    break
            if len(urls) >= limit:
                break
        return list(urls)[:limit]

    base_url = ""

    def _abs(self, href: str) -> str:
        return href if href.startswith("http") else self.base_url + href

    def run(self, queries, max_pages: int = 5, limit: int = 60) -> list[dict]:
        rows, now = [], datetime.now().isoformat(timespec="seconds")
        for url in self.collect_urls(queries, max_pages, limit):
            html = self.f.get(url)
            rec = self.parse_detail(html, url) if html else None
            if rec:
                rec.update(offer_id=url, date_scraped=now)
                rows.append({c: rec.get(c) for c in RAW_COLUMNS})
        log.info("[%s] %d offres extraites", self.name, len(rows))
        return rows
