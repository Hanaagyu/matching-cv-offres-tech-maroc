"""Scraper ReKrute.com — structure 2026 : bloc « PROFIL RECHERCHÉ » (libelle / valeur sur deux lignes)."""
import re
from bs4 import BeautifulSoup
from .base import BaseScraper, generic_parse, html_to_text, parse_relative_date
from .clean import strip_accents

FIELD_KEYS = {"formation": "formation", "niveau d'etude": "education", "fonction": "fonction", "secteur": "secteur",
              "experience": "experience", "contrat": "contract", "teletravail": "remote"}


def _norm(s):
    return strip_accents(s.replace("’", "'")).lower().strip(" :")


def profile_fields(lines):
    out, start = {}, next((i for i, l in enumerate(lines) if re.fullmatch(r"PROFIL RECHERCH[ÉE]", l.strip())), None)
    if start is None:
        return out
    for i in range(start + 1, len(lines) - 1):
        if lines[i].upper().startswith("ADRESSE DU SI"):
            break
        key = FIELD_KEYS.get(_norm(lines[i]))
        if key and _norm(lines[i + 1]) not in FIELD_KEYS:
            out[key] = lines[i + 1].strip()
    return out


class RekruteScraper(BaseScraper):
    name = "ReKrute"
    base_url = "https://www.rekrute.com"
    link_regex = re.compile(r'(/(?:fr/)?offre-emploi-[^"\'\s<>?#]+-\d+\.html)')

    def listing_url(self, query, page):
        return f"{self.base_url}/offres.html", {"s": 1, "p": page, "o": 1, "keyword": query}

    def parse_detail(self, html, url):
        rec = generic_parse(html, url, self.name)
        if not rec:
            return None
        soup = BeautifulSoup(html, "lxml")
        lines = [l.strip() for l in soup.get_text("\n").split("\n") if l.strip()]
        flat = html_to_text(html)
        f = profile_fields(lines)

        h1 = soup.find("h1")
        title = h1.get_text(" ", strip=True) if h1 else rec["title"]
        m = re.match(r"^\[([^\]]+)\]\s*(.*)$", title)
        if m:
            rec["company"], title = m.group(1).strip(), m.group(2).strip()
        rec["title"] = title
        if " - " in title:
            rec["city"] = title.rsplit(" - ", 1)[1].strip()

        # ligne "Societe | Secteur de l'entreprise : X"
        k = next((i for i, l in enumerate(lines) if re.match(r"Secteur de l.entreprise", l)), None)
        company_sector = None
        if k is not None:
            company_sector = next((lines[j] for j in range(k + 1, min(k + 3, len(lines))) if lines[j] != ":"), None)
            if k >= 2 and lines[k - 1] == "|" and not rec.get("company"):
                rec["company"] = lines[k - 2]
        rec["sector"] = " / ".join(x for x in [f.get("fonction"), f.get("secteur") or company_sector] if x) or None
        rec["experience_text"] = f.get("experience")
        rec["education_text"] = f.get("education")
        rec["contract_type"] = f.get("contract")
        rec["remote"] = f.get("remote")

        # ---- ancienne mise en page (repli) ----
        if not rec["experience_text"]:
            m = re.search(r"(D[eé]butant|Junior|Interm[eé]diaire|Confirm[eé]|Expert)[^\n]*\(.*?\)", flat)
            rec["experience_text"] = m.group(0) if m else None
        if not rec["education_text"]:
            m = re.search(r"Bac\s*\+\s*\d[^\n]*", flat)
            rec["education_text"] = m.group(0) if m else None
        if not rec["contract_type"]:
            m = re.search(r"^\s*(CDI|CDD|Stage|Freelance|Int[eé]rim|Alternance)\s*$", flat, re.M | re.I)
            rec["contract_type"] = m.group(1) if m else None
        if not rec["remote"]:
            m = re.search(r"T[eé]l[eé]travail\s*:\s*([^\n]+)", flat)
            rec["remote"] = m.group(1).strip() if m else None

        # dates : "Fin de publication le 27/10/26" (ou "Postulez avant le 27/10/2026"), "Publiee il y a N jours"
        m = re.search(r"(?:Fin de publication le|Postulez avant le)\s*(\d{2})/(\d{2})/(\d{2,4})", flat)
        if m:
            y = m.group(3) if len(m.group(3)) == 4 else "20" + m.group(3)
            rec["date_deadline"] = f"{y}-{m.group(2)}-{m.group(1)}"
        m = re.search(r"Publi[eé]e[^\n]*", flat)
        rec["date_publication"] = rec.get("date_publication") or (parse_relative_date(m.group(0)) if m else None)

        # description : de "ENTREPRISE :" / "Poste :" jusqu'aux elements de pied de page
        start = re.search(r"^\s*(?:Entreprise|Poste|Profil recherch[eé])\s*:", flat, re.I | re.M)
        if start:
            end = re.search(r"(D[eé]couvre si ce poste|Partager cette offre|PROFIL RECHERCH[ÉE]\n|Traits de personnalit[eé])", flat[start.end():])
            rec["description"] = flat[start.start(): start.end() + end.start() if end else None].strip()
        rec["expired"] = bool(re.search(r"Offre d.emploi expir[eé]e|n.est plus d.actualit[eé]", flat))
        if not rec.get("company"):
            m = re.search(r"recrutement-(.+?)-(?:[a-z-]+)-\d+\.html$", url)
            rec["company"] = m.group(1).replace("-", " ").title() if m else None
        return rec
