"""Collecte autonome des offres Tech khdma.ma -> data/processed/collect_khdma.csv.

Objectif : au moins 5 000 offres Tech / IT / Data / ingenierie numerique / SIG,
filtrees strictement (developpement logiciel/web/mobile, data/BI/IA, cloud/
DevOps, cybersecurite, reseaux/systemes, SIG/geomatique, ingenierie IT).
Les offres purement hors Tech (commerce/vente, call center non-IT,
comptabilite/finance pure, RH, logistique non-IT, tourisme/hotellerie,
administratif, juridique...) sont ecartees.

Methode verifiee sur le site (decembre 2026) :
- ``robots.txt`` autorise le listing (verifie avant toute collecte) ;
- aucun endpoint JSON/API public exploitable dans le HTML liste/fiches
  (``/ajax/`` est d'ailleurs interdit par robots.txt) : collecte via les
  pages de listing HTML + fiches offres ;
- recherche ``?term=<mot>`` : la page 1 repond, mais les pages >= 2 avec
  ``?term=`` ignorent le terme (bug serveur constate). La pagination
  fonctionnelle d'une recherche mono-mot est
  ``/offres-emploi-maroc-<mot>/<page>`` SANS query string (les termes
  multi-mots renvoient 404 : on n'utilise donc que des termes d'un mot) ;
- pagination generale ``/offres-emploi-maroc/<page>`` en secours si les
  recherches ciblees ne suffisent pas a atteindre l'objectif.

Garanties :
- pause polie ``time.sleep`` entre requetes, retries/backoff sur
  403/429/5xx/timeouts, arret propre (sans contournement) si blocage ;
- deduplication par URL normalisee, identifiant d'offre, cle normalisee
  ``(title, company, city)`` et ``title + description`` tronquee ;
- ecriture incrementale utf-8-sig, reprise possible (--resume) ;
- descriptions des nouvelles offres anonymisees (emails/telephones retires) ;
- les fichiers bruts proteges (``data/raw/offres_fusionnees_v2.csv``,
  ``offres_brutes.csv``, ``cv_synthetiques.csv``, ``offresCV/``) ne sont
  jamais ouverts en ecriture : leurs SHA-256 avant/apres sont compares.

Usage :
    python src/scraper/collect_khdma.py
    python src/scraper/collect_khdma.py --target 6000 --delay 0.2
    python src/scraper/collect_khdma.py --resume --target 6000
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import quote_plus, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

BASE = "https://khdma.ma"
LISTING = f"{BASE}/offres-emploi-maroc"
FIELDS = [
    "offer_id", "source", "is_synthetic", "title", "company", "city",
    "url", "date_publication", "description", "is_tech", "sector",
]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "processed" / "collect_khdma.csv"
PROTECTED = PROJECT_ROOT / "data" / "raw" / "offres_fusionnees_v2.csv"
PROTECTED_FILES = [
    PROTECTED,
    PROJECT_ROOT / "data" / "raw" / "offres_brutes.csv",
    PROJECT_ROOT / "data" / "raw" / "cv_synthetiques.csv",
]
PROTECTED_DIR = PROJECT_ROOT / "offresCV" / "offresCVcvs_"

# Termes de recherche mono-mot (un seul token dans l'URL slug), ordonnes par
# purete Tech attendue. Les offres remontees sont ensuite filtrees sur le
# titre (voir classify_tech) : la recherche sert a cibler, pas a valider.
SEARCH_TERMS = [
    "developpeur", "developer", "software", "data", "logiciel",
    "informatique", "python", "java", "javascript", "php",
    "devops", "cloud", "cybersecurite", "fullstack", "frontend",
    "backend", "angular", "react", "sql", "docker",
    "kubernetes", "aws", "azure", "linux", "sap",
    "erp", "oracle", "intelligence", "ingenieur", "technicien",
    "analyste", "reseau", "reseaux", "systemes", "telecommunications",
    "web", "mobile", "android", "ios", "kotlin",
    "flutter", "laravel", "symfony", "scala", "node",
    "salesforce", "odoo", "servicenow", "tableau", "snowflake",
    "databricks", "looker", "bi", "helpdesk", "programmeur",
    "testeur", "qa", "learning", "sysadmin", "pentest",
    "geomatique", "arcgis", "qgis", "sig", "gis",
    "teledetection", "cartographie", "swift", "digital",
]


class BlockedError(RuntimeError):
    """Site inaccessible apres retries (403/429 persistants) : arret propre."""


class FileLockedError(RuntimeError):
    """CSV de sortie verrouille (Excel/antivirus) apres retries d'ecriture :
    arret propre demande ; fermer le fichier puis relancer avec --resume."""


class TransientNetworkError(RuntimeError):
    """Panne reseau/DNS/timeout ou 5xx persistante apres retries.

    Arret propre demande (plutot que de bruler les termes de recherche
    pendant une coupure transitoire) : relancer avec --resume une fois
    le reseau revenu.
    """


def safe_flush(fh) -> None:
    try:
        fh.flush()
    except OSError as exc:
        print(f"  [warn] flush differe : {exc}")


def sha256_of(path: Path) -> str | None:
    if not path.exists():
        return None
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def protected_snapshot() -> dict[str, str | None]:
    """SHA-256 de chaque fichier protege (+ empreinte combinee du dossier
    offresCV s'il existe). ``None`` = chemin absent (rien a comparer)."""
    snap: dict[str, str | None] = {str(p): sha256_of(p) for p in PROTECTED_FILES}
    if PROTECTED_DIR.exists():
        h = hashlib.sha256()
        for f in sorted(x for x in PROTECTED_DIR.rglob("*") if x.is_file()):
            h.update(str(f.relative_to(PROTECTED_DIR)).encode("utf-8"))
            with f.open("rb") as fh:
                for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                    h.update(chunk)
        snap[str(PROTECTED_DIR)] = h.hexdigest()
    else:
        snap[str(PROTECTED_DIR)] = None
    return snap


def read_csv_rows(path: Path) -> list[dict] | None:
    """Lit un CSV avec retries sur verrouillage transitoire Windows
    (scan antivirus apres ecriture, Excel ouvert...). None si persiste."""
    for attempt in range(6):
        try:
            with path.open(encoding="utf-8-sig", newline="") as f:
                return list(csv.DictReader(f))
        except PermissionError:
            if attempt < 5:
                print(f"  [warn] {path.name} verrouille, nouvelle tentative dans 3s...")
                time.sleep(3)
    return None


def _rel_label(path_str: str) -> str:
    try:
        return str(Path(path_str).relative_to(PROJECT_ROOT))
    except ValueError:
        return path_str


def clean(text: str | None) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def clean_snippet(text: str | None) -> str:
    text = clean(text)
    text = re.sub(r"^[\s.\u2026·-]+", "", text)
    text = re.sub(r"\s*·\s*Postulez.*$", "", text, flags=re.I)
    text = re.sub(r"\s*\.\.\.\s*$", "", text)
    return text.strip()


def fold(text: str | None) -> str:
    """Minuscules sans accents, ponctuation -> espaces (latin comme arabe)."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text).lower())
    ascii_free = "".join(c for c in decomposed if not unicodedata.combining(c))
    ascii_free = re.sub(r"[^\w]+", " ", ascii_free, flags=re.UNICODE)
    return re.sub(r"\s+", " ", ascii_free).strip()


def norm_key(title: str, company: str, city: str) -> str:
    """Cle de doublon normalisee (title, company, city)."""
    return "|".join(fold(x) for x in (title or "", company or "", city or ""))


def title_desc_key(title: str, description: str) -> str:
    """Cle de doublon ``title + description`` tronquee (200 caracteres foldees)."""
    raw = fold(title) + "|" + fold(description)[:200]
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


_PII_PATTERNS = [
    r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    r"(?:\+212|00212|212)[\s.-]?0?\d{1,2}[\s.-]?\d[\d\s.-]{6,}",
    r"\b0[5-7](?:[\s.-]?\d){8}\b",
    r"\b\d{9,}\b",
]


def scrub_pii(text: str | None) -> str:
    """Retire emails et numeros de telephone des descriptions collectees."""
    t = text or ""
    for pat in _PII_PATTERNS:
        t = re.sub(pat, " ", t)
    return re.sub(r"[ ]{2,}", " ", t).strip()


# ------------------------------------------------------------- filtre Tech
# Signaux titre par secteur (formes foldees). "data"/"cloud"/"informatique"
# en token unique comptent ; les mots generiques (ingenieur, technicien...)
# n'acceptent que combines a un qualifiant Tech (voir QUALIFIERS).
TECH_SIGNALS: list[tuple[str, set[str], list[str]]] = [
    ("developpement_logiciel", {
        "developpeur", "developpeuse", "programmeur", "fullstack", "frontend",
        "backend", "logiciel", "android", "kotlin", "flutter", "laravel",
        "symfony", "angular", "webmaster", "informaticien",
    }, [
        "full stack", "front end", "back end", "software engineer",
        "software developer", "web developer", "mobile developer",
        "concepteur developpeur", "developpement web", "developpement mobile",
        "developpement logiciel", "ingenieur logiciel", "testeur logiciel",
        "tech lead", "lead developer", "react native", "ios developer",
        "integrateur web", "integrateur logiciel",
    ]),
    ("data_ia", {"data", "python", "javascript", "typescript", "scala"}, [
        "machine learning", "deep learning", "intelligence artificielle",
        "big data", "data engineer", "data scientist", "data analyst",
        "data architect", "ingenieur data", "analyste data",
        "analyste donnees", "gouvernance des donnees", "power bi",
    ]),
    ("cloud_devops", {
        "devops", "kubernetes", "docker", "cloud", "aws", "azure", "gcp",
        "sysadmin",
    }, [
        "google cloud", "cloud engineer", "ingenieur cloud",
        "architecte cloud", "platform engineer", "site reliability",
        "infrastructure engineer", "ingenieur devops",
    ]),
    ("cybersecurite", {"cybersecurite", "cybersecurity", "pentest", "infosec"}, [
        "securite informatique", "securite des donnees", "security engineer",
        "penetration test", "soc analyst", "ingenieur securite",
        "expert securite", "analyste securite",
    ]),
    ("reseaux_systemes", {
        "helpdesk", "sysadmin",
    }, [
        "administrateur systemes", "administrateur reseaux",
        "administrateur reseau", "administrateur bases de donnees",
        "administrateur base de donnees",
        "database administrator", "ingenieur reseaux", "ingenieur reseau",
        "ingenieur systemes",
        "ingenieur infrastructure", "technicien reseaux", "technicien reseau",
        "technicien systemes",
        "technicien informatique", "support informatique",
        "reseaux informatiques", "systemes d information",
        "systeme d information", "systemes et reseaux", "base de donnees",
        "bases de donnees", "network engineer", "parc informatique",
        "infrastructure it", "maintenance informatique",
        "responsable reseau", "responsable reseaux", "expert reseaux",
        "specialiste reseaux", "architecte reseaux", "architecte reseau",
    ]),
    ("sig_geomatique", {"sig", "gis", "geomatique", "arcgis", "qgis"}, [
        "ingenieur sig", "cartographie numerique", "teledetection",
        "remote sensing", "geomaticien",
    ]),
    ("ingenierie_it", {
        "informatique", "informaticien", "erp", "crm", "sap", "oracle",
        "salesforce", "odoo", "servicenow", "snowflake", "databricks",
        "looker", "java", "php", "sql", "linux", "mysql", "postgresql",
        "mongodb", "qa", "bi", "dsi", "cto", "cio", "it",
    }, [
        "responsable informatique", "ingenieur informatique",
        "consultant informatique", "chef de projet informatique",
        "ingenieur telecom", "ingenieur telecommunications",
        "technicien telecom", "directeur informatique",
        "support it", "technicien it",
    ]),
]

# Roles Tech univoques : permettent de garder une offre meme si le titre
# contient aussi un mot d'exclusion (ex. "Developpeur ... commercial"),
# sans laisser passer les commerciaux vendant un produit Tech
# ("Commercial logiciel", "Commercial Python"...).
UNAMBIGUOUS_TECH = {
    "developpeur", "developpeuse", "programmeur",
    "fullstack", "frontend", "backend",
}
UNAMBIGUOUS_PHRASES = [
    "data engineer", "data scientist", "software engineer",
    "software developer", "machine learning", "intelligence artificielle",
    "lead developer", "tech lead",
]

# Vente deguisee en Tech (constate sur khdma.ma) : rejet sans exception,
# meme si le titre contient aussi "developpeur" ou "informatique"
# (ex. "Vendeur-Developpeur terrain", "Televendeur BtoB Informatique",
# "Business developpeur energie", "Developpeur commercial ERP" = vente ERP).
HARD_EXCLUSIONS: list[str] = [
    "vendeur", "vendeuse", "televendeur", "tele vendeur",
    "business developpeur", "developpeur commercial",
    "developpeur d affaires", "charge de vente", "representant commercial",
]

EXCLUSIONS: list[str] = [
    # commerce / vente / relation client / call center non-IT
    "commercial", "commerciale", "vendeur", "vendeuse", "chef des ventes",
    "responsable commercial", "attache commercial", "conseiller client",
    "conseillere client", "charge de clientele", "support client",
    "centre d appel", "call center", "teleconseiller", "teleconseillere",
    "agent de recouvrement", "charge de recouvrement", "recouvrement",
    "partenaire commercial",
    # comptabilite / finance pure / paie
    "comptable", "comptabilite", "chef comptable", "aide comptable",
    "caissier", "caissiere", "controleur de gestion", "auditeur financier",
    "analyste financier", "gestionnaire paie", "tresorier",
    # RH / administratif / juridique
    "ressources humaines", "charge de recrutement", "recruteur",
    "recruteuse", "talent acquisition", "recruiter", "human resources",
    "rh", "charge d accueil", "agent d accueil",
    "secretaire", "assistant administratif",
    "agent administratif", "administration du personnel", "standardiste",
    "juriste", "conseiller juridique", "avocat", "greffier", "huissier",
    "notaire", "agent de saisie", "operateur de saisie", "data entry",
    "hote d accueil", "hotesse d accueil",
    # sante / education non-IT
    "infirmier", "infirmiere", "medecin", "pharmacien", "kinesitherapeute",
    "sage femme", "veterinaire", "enseignant", "institutrice", "instituteur",
    "professeur", "educateur", "educatrice", "surveillant",
    "technicien de laboratoire",
    # tourisme / hotellerie / restauration / bien-etre
    "receptionniste", "serveur", "serveuse", "cuisinier", "chef de cuisine",
    "femme de menage", "gouvernante", "concierge", "bagagiste",
    "maitre d hotel", "masseuse", "therapeute hammam", "talent vocal",
    # logistique / transport / production non-IT
    "chauffeur", "livreur", "cariste", "magasinier", "manutentionnaire",
    "preparateur de commandes", "agent de production", "operateur de production",
    "ouvrier", "manoeuvre", "conducteur d engins", "logisticien",
    "gestionnaire de stock", "responsable entrepot", "technicien agricole",
    # BTP / artisanat / securite physique / nettoyage
    "macon", "plombier", "menuisier", "peintre batiment",
    "electricien batiment", "electricien du batiment", "terrassier",
    "chef de chantier", "conducteur de travaux", "agent de securite",
    "agent de nettoyage", "technicien de surface", "gardien",
    # media / communication non-IT
    "journaliste", "redacteur", "correcteur", "traducteur", "interprete",
    "animateur radio", "photographe", "videaste", "monteur video",
    "infographiste",
]

ARABIC_TECH = [
    "مطور", "مبرمج", "مهندس برمجيات", "مطور ويب", "مطور تطبيقات",
    "مطور برمجيات", "مطور مواقع", "هندسة برمجيات", "هندسة الحاسوب",
    "مهندس بيانات", "محلل بيانات", "علم البيانات", "عالم بيانات",
    "خبير بيانات", "ذكاء اصطناعي", "تعلم آلي", "تعلم عميق",
    "مهندس شبكات", "تقني شبكات", "فني شبكات", "خبير شبكات",
    "شبكات المعلومات", "شبكات معلوماتية", "شبكات الحاسوب",
    "أنظمة معلومات", "نظم المعلومات", "نظم المعلومات الجغرافية",
    "أنظمة معلوماتية", "نظم معلوماتية", "معلومات جغرافية",
    "استشعار عن بعد", "خرائط رقمية",
    "حوسبة سحابية", "أمن سيبراني", "امن سيبراني", "أمن معلوماتي",
    "أمن المعلومات", "معلوماتية",
    "علوم الحاسوب", "مهندس معلوماتية", "قواعد البيانات",
    "مهندس أنظمة", "مهندس اتصالات", "تقني اتصالات",
    "فني حاسوب", "صيانة الحاسوب", "دعم تقني",
    "تقنية المعلومات", "تكنولوجيا المعلومات", "الإعلاميات", "اعلاميات",
    "معطيات", "قواعد المعطيات", "هندسة المعلومات", "البرمجة",
    "بيانات", "تطوير الويب",
]

# Postes arabophones clairement non-Tech (prioritaire sur ARABIC_TECH).
ARABIC_EXCLUSIONS = [
    "مدخل بيانات", "إدخال البيانات", "ادخال البيانات",
    "تقنيي الصحة", "تقني الصحة", "ممرض", "طبيب", "أطباء", "صيدلي",
    "محرر قضائي", "محرراً قضائياً", "قاضي", "محامي", "أستاذ محاضر",
    "محاسب", "موارد بشرية", "خدمة العملاء", "حارس أمن", "ضابط أمن",
    "سائق", "طباخ", "نادل", "بائع", "سكرتير", "كاتب ضبط",
    "شبكات التواصل", "مدخل المعطيات", "إدخال المعطيات", "وسائل التواصل",
]

# Preuves Tech (arabe) dans la description d'un titre generique.
ARABIC_DESC_TERMS = [
    "شبكات", "نظم المعلومات", "أنظمة المعلومات", "معلوماتية",
    "برمجيات", "برمجة", "قواعد البيانات", "بيانات", "حاسوب",
    "ذكاء اصطناعي", "اتصالات", "حوسبة", "سحابة", "أمن سيبراني",
    "أمن المعلومات", "تطوير المواقع", "تطوير التطبيقات", "الويب",
    "إعلاميات", "اعلاميات", "معطيات", "تقنية المعلومات",
]
ARABIC_DESC_STRONG = [
    "نظم المعلومات", "أنظمة المعلومات", "قواعد البيانات",
    "ذكاء اصطناعي", "أمن سيبراني", "شبكات المعلومات",
    "إعلاميات", "أنظمة معلوماتية", "نظم معلوماتية",
]
# Terme unique accepte en contexte de specialite ("التخصصات : ...") dans
# la description complete d'un titre arabe generique.
ARABIC_SPEC_TERMS = [
    "إعلاميات", "اعلاميات", "معلوماتية", "شبكات", "برمجة",
    "تقنية المعلومات", "تكنولوجيا المعلومات", "معطيات",
    "نظم المعلومات", "أنظمة المعلومات", "قواعد البيانات", "قواعد المعطيات",
]


def has_arabic_text(text: str | None) -> bool:
    return bool(re.search(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]",
                          text or ""))


def arabic_norm(text: str | None) -> str:
    """Normalisation arabe pour matching : tokens arabes joints, prefixe
    defini ``ال`` retire (البيانات -> بيانات, الشبكات -> شبكات), afin de
    retrouver les formes pleines et definies des memes expressions."""
    tokens = re.findall(r"[\u0600-\u06FF\u0750-\u077F]+", (text or "").lower())
    out = []
    for tok in tokens:
        if tok.startswith("ال") and len(tok) > 4:
            tok = tok[2:]
        out.append(tok)
    return " ".join(out)

# Titre generique + preuves Tech dans le snippet de description = accepte.
GENERIC_TITLE = [
    "ingenieur", "technicien", "analyste", "administrateur", "consultant",
    "expert", "specialiste", "architecte", "chef de projet", "responsable",
    "charge de mission", "manager", "lead", "مهندس", "تقني", "محلل",
    "فني", "أخصائي", "خبير", "مسؤول",
]
DESC_TECH_TERMS = [
    "python", "java", "javascript", "typescript", "sql", "linux", "docker",
    "kubernetes", "devops", "cloud", "machine learning", "deep learning",
    "tensorflow", "pytorch", "arcgis", "qgis", "base de donnees",
    "reseau informatique", "developpement logiciel", "developpement web",
    "api rest", "ci cd", "git", "salesforce", "sap", "oracle",
]
EXACT_TOKENS = {
    "it", "sig", "gis", "qa", "bi", "erp", "crm", "sap", "aws", "azure",
    "gcp", "sql", "php", "java", "dsi", "cto", "cio", "ios",
}


def _contains(needle_folded: str, hay_folded_padded: str) -> bool:
    """needle/hay folde(e)s. Court/special : token exact ; phrase : sous-chaine ;
    mot long : prefixe de token ('developpeur' -> 'developpeurs')."""
    if not needle_folded:
        return False
    if " " in needle_folded:
        return f" {needle_folded} " in hay_folded_padded
    if needle_folded in EXACT_TOKENS or len(needle_folded) <= 3:
        return needle_folded in hay_folded_padded.split()
    return any(tok.startswith(needle_folded) for tok in hay_folded_padded.split())


def classify_tech(title: str, snippet: str = "") -> tuple[bool, str]:
    """(est_tech, secteur). Preuve positive requise dans le titre ;
    repli description seulement si titre generique + >= 2 preuves Tech."""
    raw = (title or "").lower()
    raw_norm = arabic_norm(title)
    if any(arabic_norm(phrase) in raw_norm for phrase in ARABIC_EXCLUSIONS):
        return False, ""
    if any(arabic_norm(phrase) in raw_norm for phrase in ARABIC_TECH):
        return True, "it_arabe"
    t = f" {fold(title)} "
    if any(_contains(fold(h), t) for h in HARD_EXCLUSIONS):
        return False, ""
    tech_cat = ""
    for cat, tokens, phrases in TECH_SIGNALS:
        if any(_contains(fold(p), t) for p in phrases) or \
                any(_contains(tok, t) for tok in tokens):
            tech_cat = cat
            break
    excl = any(_contains(fold(e), t) for e in EXCLUSIONS)
    if excl:
        if tech_cat and (any(_contains(u, t) for u in UNAMBIGUOUS_TECH)
                         or any(_contains(fold(p), t) for p in UNAMBIGUOUS_PHRASES)):
            return True, tech_cat
        return False, ""
    if tech_cat:
        return True, tech_cat
    if any(_contains(fold(g), t) for g in GENERIC_TITLE):
        d = f" {fold(snippet)} "
        hits = {term for term in DESC_TECH_TERMS if _contains(fold(term), d)}
        if len(hits) >= 2:
            return True, "tech_via_description"
        # Titres arabes generiques (تقني, مهندس...) : la specialite IT est
        # souvent seulement dans le snippet arabe de la description.
        snip_norm = arabic_norm(snippet)
        ar_hits = {term for term in ARABIC_DESC_TERMS if arabic_norm(term) in snip_norm}
        strong_ar = any(arabic_norm(p) in snip_norm for p in ARABIC_DESC_STRONG)
        spec_ar = ("تخصص" in (snippet or "")) and any(
            arabic_norm(p) in snip_norm for p in ARABIC_SPEC_TERMS)
        if len(ar_hits) >= 2 or strong_ar or spec_ar:
            return True, "it_arabe"
    return False, ""


# ------------------------------------------------------------------- HTTP
class Collector:
    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.requests_done = 0
        self._first = True
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36 "
                "CV-Matching-Etudiant/1.0"
            ),
            "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.5,ar;q=0.8",
        })

    def polite_sleep(self) -> None:
        if self._first:
            self._first = False
            return
        time.sleep(self.delay)

    def get(self, url: str) -> requests.Response | None:
        """GET poli avec retries. None seulement si 404 (fin de pagination
        ou fiche absente). Leve BlockedError si 403/429 persistent, et
        TransientNetworkError si reseau/DNS/timeout ou 5xx persistent
        apres retries : arret propre demande dans les deux cas."""
        last_status = 0
        for attempt in range(3):
            self.polite_sleep()
            self.requests_done += 1
            try:
                resp = self.session.get(url, timeout=30)
            except requests.RequestException as exc:
                if attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                raise TransientNetworkError(
                    f"panne reseau/DNS/timeout persistante sur {url} "
                    f"apres retries : {exc!r} (relancer avec --resume)") from exc
            if resp.status_code == 200:
                return resp
            if resp.status_code == 404:
                print(f"  [404] {url}")
                return None
            if resp.status_code == 429:
                wait = resp.headers.get("Retry-After", "")
                try:
                    wait_s = min(int(wait), 60)
                except ValueError:
                    wait_s = 10 * (attempt + 1)
                print(f"  [429] {url} -> attente {wait_s}s (tentative {attempt + 1}/3)")
                if attempt == 2:
                    raise BlockedError("429 Too Many Requests persistant apres retries")
                time.sleep(wait_s)
                continue
            if resp.status_code == 403:
                print(f"  [403] {url} (tentative {attempt + 1}/3)")
                if attempt == 2:
                    raise BlockedError("403 Forbidden persistant apres retries")
                time.sleep(5)
                continue
            last_status = resp.status_code
            print(f"  [{resp.status_code}] {url} (tentative {attempt + 1}/3)")
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
        raise TransientNetworkError(
            f"HTTP {last_status} persistant sur {url} apres retries "
            f"(relancer avec --resume)")


# ---------------------------------------------------------------- parsing
def parse_listing(html: bytes) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select("a.listing[href]") or [
        a for a in soup.find_all("a", href=True)
        if "/offre-emploi-maroc/" in a["href"] and "/offres-emploi-maroc" not in a["href"]
    ]
    rows = []
    for card in cards:
        url = card.get("href", "").strip()
        if "/offre-emploi-maroc/" not in url:
            continue
        title_el = card.select_one(".k-card-title")
        title = clean(title_el.get_text(" ")) if title_el else clean(card.get("aria-label", ""))
        title = re.sub(r"\bNouveau\b\s*$", "", title).strip()
        metas = [clean(m.get_text(" ")) for m in card.select(".k-meta")]
        date_el = card.select_one(".k-meta-date")
        ville_el = card.select_one(".k-job-ville, .k-meta-ville")
        desc_el = card.select_one(".k-card-desc")
        rows.append({
            "title": title,
            "company": metas[0] if metas else "",
            "city": clean(ville_el.get_text(" ")) if ville_el else "",
            "url": url,
            "date_publication": clean(date_el.get_text(" ")) if date_el else "",
            "description": clean_snippet(desc_el.get_text(" ")) if desc_el else "",
        })
    return rows


def declared_total(html: bytes) -> int | None:
    text = BeautifulSoup(html, "html.parser").get_text(" ")
    m = re.search(r"([\d\s\xa0]+)\s*offres trouv", text)
    if not m:
        return None
    digits = re.sub(r"\D", "", m.group(1))
    return int(digits) if digits else None


KNOWN_CITIES = [
    "Casablanca", "Rabat", "El Jadida", "Marrakech", "Fès", "Agadir",
    "Tanger", "Kénitra", "Assilah", "Mohammedia", "Meknès", "Oujda",
    "Tétouan", "Laâyoune", "Béni Mellal", "Nador", "Safi", "Ksar El Kébir",
    "Khouribga", "Settat", "Essaouira", "Chefchaouen", "Sale", "Temara",
    "Aït Melloul", "Berrechid", "Larache", "Taroudant", "Youssoufia",
]


ARABIC_CITY = {
    "الدار البيضاء": "Casablanca", "الرباط": "Rabat", "مراكش": "Marrakech",
    "أكادير": "Agadir", "طنجة": "Tanger", "فاس": "Fès", "مكناس": "Meknès",
    "وجدة": "Oujda", "القنيطرة": "Kénitra", "تطوان": "Tétouan",
    "المحمدية": "Mohammedia", "الجديدة": "El Jadida", "العيون": "Laâyoune",
    "آسفي": "Safi", "بني ملال": "Béni Mellal", "الناظور": "Nador",
    "خريبكة": "Khouribga", "سطات": "Settat", "الداخلة": "Dakhla",
    "العرائش": "Larache", "تارودانت": "Taroudant", "الرشيدية": "Errachidia",
    "ورزازات": "Ouarzazate", "شفشاون": "Chefchaouen", "إفران": "Ifrane",
    "سيدي إفني": "Sidi Ifni", "تزنيت": "Tiznit", "طاطا": "Tata",
}


def city_in_title(title: str) -> str:
    raw = title or ""
    for arabic_name, canonical in ARABIC_CITY.items():
        if arabic_name in raw:
            return canonical
    folded = fold(title)
    for city in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(fold(city))}\b", folded):
            return city
    return ""


def iso_date(raw: str) -> str:
    raw = clean(raw)
    if not raw:
        return ""
    for fmt in ("%d/%m/%Y", "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:19] if "T" in raw else raw, fmt).date().isoformat()
        except ValueError:
            continue
    m = re.search(r"\d{4}-\d{2}-\d{2}", raw)
    if m:
        return m.group(0)
    low = fold(raw)
    if low.startswith("aujourd hui") or low == "aujourd'hui":
        return date.today().isoformat()
    if low == "hier":
        return (date.today() - timedelta(days=1)).isoformat()
    m = re.search(r"il y a (\d+) jours?", low)
    if m:
        return (date.today() - timedelta(days=int(m.group(1)))).isoformat()
    m = re.search(r"il y a (\d+) semaines?", low)
    if m:
        return (date.today() - timedelta(weeks=int(m.group(1)))).isoformat()
    return raw


def strip_html(html: str | None) -> str:
    if not html:
        return ""
    text = BeautifulSoup(html, "html.parser").get_text("\n")
    lines = [clean(line) for line in text.splitlines()]
    return clean(" ".join(line for line in lines if line))


def title_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[^\W_]+", fold(text))
    stop = {"le", "la", "les", "des", "de", "du", "au", "aux", "et", "un", "une", "en", "cdi", "cdd"}
    return {t for t in tokens if len(t) >= 3 and t not in stop}


def parse_detail(html: bytes) -> dict:
    """Extrait ville/entreprise/date/description d'une fiche offre.

    Le JSON-LD JobPosting contient la description longue, mais il est parfois
    decale (une autre offre que le <h1> affiche) : il n'est utilise que si son
    titre recoupe au moins la moitie des mots-cles du titre visible.
    """
    soup = BeautifulSoup(html, "html.parser")
    out = {"title": "", "company": "", "city": "", "date_publication": "", "description": ""}
    h1 = soup.select_one("h1.k-article-title") or soup.find("h1")
    if h1:
        out["title"] = clean(h1.get_text(" "))
    desc_el = soup.select_one(".k-article-desc")
    if desc_el:
        out["description"] = clean_snippet(desc_el.get_text(" "))
    widget = {}
    for li in soup.select(".k-widget-list li"):
        label = li.select_one(".k-widget-label")
        value = li.select_one(".k-widget-value")
        if label and value:
            widget[clean(label.get_text(" ")).lower()] = clean(value.get_text(" "))
    if widget.get("date de publication"):
        out["date_publication"] = iso_date(widget["date de publication"])
    if widget.get("employeur"):
        out["company"] = widget["employeur"]
    for key in ("lieu", "ville"):
        if widget.get(key):
            out["city"] = widget[key]
            break
    if not out["company"]:
        empl = soup.select_one(".k-article-empl-name")
        if empl:
            out["company"] = clean(empl.get_text(" "))

    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or script.text)
        except (ValueError, TypeError):
            continue
        if isinstance(data, list):
            data = next((d for d in data if isinstance(d, dict) and d.get("@type") == "JobPosting"), {})
        if not isinstance(data, dict) or data.get("@type") != "JobPosting":
            continue
        visible = title_tokens(out["title"])
        ld_tokens = title_tokens(clean(str(data.get("title", ""))))
        inter = visible & ld_tokens
        coherent = bool(visible) and len(inter) >= 2 and len(inter) / len(visible) >= 0.5
        if not coherent:
            break
        long_desc = strip_html(str(data.get("description", "")))
        if len(long_desc) > len(out["description"]):
            out["description"] = long_desc
        if not out["company"]:
            org = data.get("hiringOrganization") or {}
            if isinstance(org, dict):
                out["company"] = clean(str(org.get("name", "")))
        if not out["city"]:
            loc = data.get("jobLocation") or {}
            addresses = loc.get("address") if isinstance(loc, dict) else None
            if isinstance(addresses, dict):
                addresses = [addresses]
            for addr in addresses or []:
                if isinstance(addr, dict) and addr.get("addressLocality"):
                    out["city"] = clean(str(addr["addressLocality"])).capitalize()
                    break
        if not out["date_publication"]:
            out["date_publication"] = iso_date(str(data.get("datePosted", "")))
        break

    if not out["city"]:
        out["city"] = city_in_title(out["title"])
    return out


def offer_id_from_url(url: str) -> str:
    slug = urlparse(url).path.rstrip("/").rsplit("/", 1)[-1]
    m = re.search(r"-(\d+)$", slug)
    if m:
        return f"khdma-{m.group(1)}"
    return "khdma-" + hashlib.md5(url.encode("utf-8")).hexdigest()[:12]


def search_url(term: str, page: int) -> str:
    # Page 1 : endpoint de recherche ?term=. Pages >= 2 : URL slug SANS query
    # (avec ?term=, le serveur ignore le terme et renvoie le listing general).
    if page == 1:
        return f"{LISTING}?term={quote_plus(term)}"
    return f"{LISTING}-{term}/{page}"


def general_url(page: int) -> str:
    return LISTING if page == 1 else f"{LISTING}/{page}"


# ------------------------------------------------------------------- main
def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", type=int, default=5000, help="offres Tech visees (defaut 5000)")
    parser.add_argument("--delay", type=float, default=0.2, help="pause entre requetes, secondes")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--resume", action="store_true",
                        help="reprend le CSV existant (dedupe) au lieu de l'ecraser")
    parser.add_argument("--start-term", default="",
                        help="terme de recherche de depart (evite de re-scanner "
                             "les termes deja epuises lors d'une reprise apres panne)")
    parser.add_argument("--arabic-count", type=int, default=0,
                        help="mode arabe : ajoute exactement ce nombre de nouvelles "
                             "offres Tech arabophones (?lang=ar) a l'existant (--resume requis)")
    parser.add_argument("--arabic-general-count", type=int, default=0,
                        help="mode arabe bis : ajoute ce nombre d'offres Tech avec "
                             "arabe (titre ou description) trouvees via recherches "
                             "terme+lang=ar puis pagination generale (--resume requis)")
    parser.add_argument("--arabic-general-pages", type=int, default=0,
                        help="borne de pages du balayage general en mode arabe bis "
                             "(0 = toutes)")
    args = parser.parse_args()
    if args.start_term and args.start_term not in SEARCH_TERMS:
        print(f"ERREUR : --start-term '{args.start_term}' inconnu. "
              f"Termes : {', '.join(SEARCH_TERMS)}")
        return 2
    if args.arabic_count < 0 or (args.arabic_count and not args.resume):
        print("ERREUR : --arabic-count exige --resume (ajout a l'existant) et >= 0.")
        return 2
    if args.arabic_general_count < 0 or \
            (args.arabic_general_count and not args.resume):
        print("ERREUR : --arabic-general-count exige --resume et >= 0.")
        return 2

    output: Path = args.output
    if output.resolve() == PROTECTED.resolve():
        print("ERREUR : la sortie ne doit jamais etre offres_fusionnees_v2.csv")
        return 2
    output.parent.mkdir(parents=True, exist_ok=True)

    hashes_before = protected_snapshot()
    print("=" * 72)
    print("Collecte Tech khdma.ma ->", output)
    print(f"Objectif : {args.target} offres Tech | pause entre requetes : {args.delay}s")
    print("Fichiers proteges (lecture seule) - SHA-256 avant :")
    for path_str, h in hashes_before.items():
        print(f"  {_rel_label(path_str)} : {h or 'introuvable'}")
    print("=" * 72)

    collector = Collector(delay=args.delay)
    stop_cause = ""
    accepted = 0
    initial_count = 0
    doublons_ignores = 0       # deja presentes / repetees (url, id, cle, titre+desc)
    nontech_rejetees = 0       # 1res occurrences rejetees par le filtre Tech
    brut_distinct = 0          # offres distinctes vues avant filtrage
    cartes_lues = 0            # cartes lues (doublons inter-requetes inclus)
    seen_urls: set[str] = set()
    seen_ids: set[str] = set()
    seen_norm_keys: set[str] = set()
    seen_title_desc: set[str] = set()
    new_preview: list[dict] = []
    listing_cache: dict[str, list[dict]] = {}
    arabic_only = bool(args.arabic_count or args.arabic_general_count)
    fh = None
    writer = None

    resume = args.resume and output.exists() and output.stat().st_size > 0
    if resume:
        existing_rows = read_csv_rows(output)
        if existing_rows is None:
            print("ERREUR : collect_khdma.csv reste verrouille apres retries "
                  "(Excel/antivirus ?) - fermez-le puis relancez avec --resume.")
            return 2
        for row in existing_rows:
            seen_urls.add((row.get("url") or "").rstrip("/"))
            seen_ids.add(row.get("offer_id") or "")
            seen_norm_keys.add(norm_key(row.get("title", ""),
                                        row.get("company", ""),
                                        row.get("city", "")))
            seen_title_desc.add(title_desc_key(row.get("title", ""),
                                               row.get("description", "")))
            accepted += 1
        initial_count = accepted
        brut_distinct = accepted
        print(f"Reprise : {accepted} offres deja presentes dans le CSV "
              f"(urls/ids/cles (title,company,city)/titre+description charges).")

    if args.arabic_count:
        args.target = initial_count + args.arabic_count
        print(f"Mode arabe : +{args.arabic_count} offres Tech arabophones visees, "
              f"total vise {args.target} (listing ?lang=ar uniquement).")
    elif args.arabic_general_count:
        args.target = initial_count + args.arabic_general_count
        print(f"Mode arabe bis (general) : +{args.arabic_general_count} offres Tech "
              f"avec arabe (titre ou description) visees, total vise {args.target} "
              f"(recherches terme+lang=ar puis pagination generale).")

    def get_cards(url: str) -> tuple[list[dict] | None, int | None]:
        """(cartes, total declare) ; (None, None) si page inaccessible."""
        if url in listing_cache:
            return listing_cache[url], None
        resp = collector.get(url)
        if resp is None:
            return None, None
        return parse_listing(resp.content), declared_total(resp.content)

    def process_cards(cards: list[dict], label: str) -> int:
        """Filtre Tech + dedoublonnage strict + detail + ecriture.
        Retourne les nouvelles offres Tech distinctes retenues."""
        nonlocal accepted, brut_distinct, cartes_lues
        nonlocal doublons_ignores, nontech_rejetees
        new_tech = 0
        for card in cards:
            if accepted >= args.target:
                break
            cartes_lues += 1
            url_key = card["url"].rstrip("/")
            oid = offer_id_from_url(card["url"])
            # 1) Doublon deja collecte/repete : URL ou identifiant.
            if url_key in seen_urls or oid in seen_ids:
                doublons_ignores += 1
                continue
            seen_urls.add(url_key)
            seen_ids.add(oid)
            brut_distinct += 1
            # 2) Perimetre Tech strict (titre + snippet du listing).
            is_tech, sector = classify_tech(card["title"], card["description"])
            detail: dict = {}
            detail_fetched = False
            if not is_tech and arabic_only and (has_arabic_text(card["title"])
                                                or has_arabic_text(card["description"])) \
                    and any(_contains(fold(g), f" {fold(card['title'])} ")
                            for g in GENERIC_TITLE) \
                    and not any(arabic_norm(p) in arabic_norm(card["title"])
                                for p in ARABIC_EXCLUSIONS):
                # Titre arabe generique (تقني/مهندس...) : la specialite IT
                # peut etre seulement dans la description complete (champ
                # "التخصصات" des concours emploi public). Dedoublonnage
                # prealable, puis fetch detail et re-classification.
                city_cands = {card["city"], city_in_title(card["title"])}
                if any(norm_key(card["title"], card["company"], c) in seen_norm_keys
                       for c in city_cands if c) or \
                        title_desc_key(card["title"], card["description"]) in seen_title_desc:
                    doublons_ignores += 1
                    continue
                try:
                    d_resp = collector.get(card["url"])
                except TransientNetworkError:
                    d_resp = None
                if d_resp is not None:
                    detail = parse_detail(d_resp.content)
                    detail_fetched = True
                    is_tech, sector = classify_tech(
                        card["title"], detail.get("description") or "")
            if not is_tech:
                nontech_rejetees += 1
                continue
            if arabic_only and not (has_arabic_text(card["title"])
                                    or has_arabic_text(card["description"])):
                nontech_rejetees += 1
                continue
            # 3) Doublon metier avant fetch detail : cle (title, company, city)
            #    avec les villes connues a ce stade, et titre+description.
            city_candidates = {card["city"], city_in_title(card["title"])}
            if any(norm_key(card["title"], card["company"], c) in seen_norm_keys
                   for c in city_candidates if c) or \
                    title_desc_key(card["title"], card["description"]) in seen_title_desc:
                doublons_ignores += 1
                continue
            if not detail_fetched:
                try:
                    d_resp = collector.get(card["url"])
                except TransientNetworkError:
                    d_resp = None  # repli sur les donnees du listing pour cette offre
                if d_resp is not None:
                    detail = parse_detail(d_resp.content)
            description = detail.get("description") or card["description"]
            description = re.sub(r"^[\s.\u2026]+", "", description)
            description = scrub_pii(description)
            row = {
                "offer_id": oid,
                "source": "khdma",
                "is_synthetic": "False",
                "title": detail.get("title") or card["title"],
                "company": detail.get("company") or card["company"],
                "city": detail.get("city") or card["city"] or city_in_title(card["title"]),
                "url": card["url"],
                "date_publication": detail.get("date_publication")
                or iso_date(card["date_publication"]),
                "description": description,
                "is_tech": "True",
                "sector": sector,
            }
            if arabic_only and not (has_arabic_text(row["title"])
                                    or has_arabic_text(row["description"])):
                nontech_rejetees += 1
                continue
            # 4) Doublon metier final (champs detail) : ne jamais reecrire
            #    une offre deja presente sous une autre URL/requete.
            final_norm = norm_key(row["title"], row["company"], row["city"])
            final_td = title_desc_key(row["title"], row["description"])
            if final_norm in seen_norm_keys or final_td in seen_title_desc:
                doublons_ignores += 1
                continue
            try:
                writer.writerow(row)
                # Flush par ligne avec retries : un verrou transitoire
                # (Excel/antivirus) est absorbe sans perdre la ligne
                # (donnees conservees en buffer en cas d'echec de flush).
                for attempt in range(20):
                    try:
                        fh.flush()
                        break
                    except PermissionError:
                        if attempt == 19:
                            raise FileLockedError(
                                f"fichier verrouille apres retries d'ecriture : {output} "
                                f"(fermer Excel/le fichier puis relancer avec --resume)")
                        print("  [warn] fichier verrouille a l'ecriture, "
                              "nouvelle tentative dans 3s...")
                        time.sleep(3)
            except PermissionError as exc:
                raise FileLockedError(
                    f"fichier verrouille a l'ecriture : {output} ({exc}) "
                    f"(fermer Excel/le fichier puis relancer avec --resume)") from exc
            seen_norm_keys.add(final_norm)
            seen_title_desc.add(final_td)
            if len(new_preview) < 5:
                new_preview.append(row)
            accepted += 1
            new_tech += 1
            if accepted % 100 == 0:
                safe_flush(fh)
                print(f"  ... {accepted}/{args.target} offres Tech "
                      f"({label}, requetes {collector.requests_done})")
        return new_tech

    try:
        # --- 1. robots.txt (avant toute ecriture du CSV) ------------------
        resp = collector.get(f"{BASE}/robots.txt")
        if resp is None:
            raise BlockedError("robots.txt inaccessible (404/5xx/timeout apres retries)")
        robots_text = resp.text
        print("\n--- robots.txt ---")
        print(robots_text.strip())
        rp = RobotFileParser()
        rp.parse(robots_text.splitlines())
        for probe_url in (LISTING, search_url("developpeur", 2),
                          f"{BASE}/offre-emploi-maroc/exemple-123"):
            allowed = rp.can_fetch("*", probe_url)
            print(f"robots.txt can_fetch({probe_url}) = {allowed}")
            if not allowed:
                raise BlockedError(f"robots.txt interdit {probe_url} : arret propre, aucune collecte.")
        print("(/ajax/ est interdit par robots.txt : aucun endpoint JSON/API "
              "public n'est donc utilise ; collecte via le HTML de listing.)")

        # --- 2. Sondes : listing general, recherche p.1/p.2, fiche detail -
        cards_gen, total_gen = get_cards(general_url(1))
        if cards_gen is None:
            raise BlockedError("listing general page 1 inaccessible")
        listing_cache[general_url(1)] = cards_gen
        print(f"\nProbe listing general p.1 : {total_gen} offres annoncees, "
              f"{len(cards_gen)} cartes parsees")
        api_hits = 0
        cards_s1, total_s1 = get_cards(search_url("developpeur", 1))
        if cards_s1 is None:
            raise BlockedError("recherche ?term=developpeur inaccessible")
        listing_cache[search_url("developpeur", 1)] = cards_s1
        print(f"Probe recherche developpeur p.1 : {total_s1} offres annoncees, "
              f"{len(cards_s1)} cartes parsees")
        cards_s2, _ = get_cards(search_url("developpeur", 2))
        if cards_s2:
            listing_cache[search_url("developpeur", 2)] = cards_s2
            same = {c["url"] for c in cards_s1} & {c["url"] for c in cards_s2}
            print(f"Probe recherche developpeur p.2 (URL slug) : {len(cards_s2)} cartes, "
                  f"{len(same)} en commun avec p.1 (0 attendu si pagination OK)")
        if cards_s1:
            d_resp = collector.get(cards_s1[0]["url"])
            if d_resp is not None:
                d0 = parse_detail(d_resp.content)
                api_hits = d_resp.text.count("/api/")
                print(f"Probe fiche detail : {cards_s1[0]['url']}")
                print(f"  titre={d0['title']!r} entreprise={d0['company']!r} "
                      f"ville={d0['city']!r} date={d0['date_publication']!r} "
                      f"description={len(d0['description'])} caracteres")
        print(f"Occurrences '/api/' dans la fiche sonde : {api_hits} "
              f"(aucun endpoint JSON public exploitable attendu)")

        # Ouverture du CSV seulement apres robots + sondes reussies.
        fh = output.open("a" if resume else "w", encoding="utf-8-sig", newline="",
                         buffering=1024 * 1024)
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        if not resume:
            writer.writeheader()
            safe_flush(fh)

        # --- 3. Recherches ciblees Tech ------------------------------------
        start_idx = SEARCH_TERMS.index(args.start_term) if args.start_term else 0
        for term in ([] if arabic_only else SEARCH_TERMS[start_idx:]):
            if accepted >= args.target:
                break
            term_new = 0
            zero_pages = 0
            page = 1
            total_pages = 100  # defaut prudent, corrige par le total declare
            while page <= total_pages and accepted < args.target:
                url = search_url(term, page)
                cards, total = get_cards(url)
                if cards is None:
                    if page == 1:
                        stop_cause = f"recherche '{term}' page 1 inaccessible"
                    break
                if page == 1 and total:
                    total_pages = max(1, -(-total // 10))
                if not cards:
                    break
                new_tech = process_cards(cards, f"term={term} p.{page}")
                term_new += new_tech
                if new_tech == 0:
                    zero_pages += 1
                    if page >= 30 and zero_pages >= 25:
                        print(f"  terme '{term}' : arret anticipe "
                              f"(25 pages sans nouvelle offre Tech apres p.30)")
                        break
                else:
                    zero_pages = 0
                page += 1
            print(f"terme '{term}' termine : +{term_new} Tech "
                  f"(cumul {accepted}/{args.target}, brut distinct {brut_distinct})")

        # --- 3bis. Mode arabe bis : recherches terme + lang=ar -------------
        if args.arabic_general_count:
            print("\nMode arabe bis : recherches terme francais + lang=ar...")
            for term in SEARCH_TERMS:
                if accepted >= args.target:
                    break
                page = 1
                total_pages = 1
                while page <= total_pages and accepted < args.target:
                    url = f"{LISTING}?term={quote_plus(term)}&lang=ar" if page == 1 \
                        else f"{LISTING}-{term}/{page}?lang=ar"
                    cards, total = get_cards(url)
                    if cards is None:
                        break
                    if page == 1 and total:
                        total_pages = max(1, -(-total // 10))
                    if not cards:
                        break
                    process_cards(cards, f"ar-term={term} p.{page}")
                    page += 1
            print(f"  recherches terme+lang=ar terminees : cumul {accepted}/{args.target}")

        # --- 4. Secours : pagination generale ------------------------------
        if accepted < args.target and not args.arabic_count:
            print("\nRecherches ciblees insuffisantes : pagination generale...")
            max_page = -(-total_gen // 10) + 5 if total_gen else 12000
            if args.arabic_general_count and args.arabic_general_pages:
                max_page = min(max_page, args.arabic_general_pages)
            page = 1
            empty_pages = 0
            while page <= max_page and accepted < args.target:
                cards, _ = get_cards(general_url(page))
                if cards is None:
                    stop_cause = f"listing general page {page} inaccessible (404/fin ou erreur)"
                    break
                if not cards:
                    empty_pages += 1
                    if empty_pages >= 3:
                        stop_cause = "3 pages generales consecutives sans offre"
                        break
                    page += 1
                    continue
                new_tech = process_cards(cards, f"general p.{page}")
                if page % 100 == 0:
                    print(f"  general p.{page} : {accepted}/{args.target} Tech "
                          f"(brut distinct {brut_distinct}, requetes {collector.requests_done})")
                page += 1

        # --- 4bis. Mode arabe : pagination ?lang=ar uniquement -------------
        if args.arabic_count:
            print("\nMode arabe : balayage du listing ?lang=ar (offres arabophones)...")
            page = 1
            total_pages_ar = 485
            empty_pages = 0
            while page <= total_pages_ar and accepted < args.target:
                url = f"{LISTING}?lang=ar" if page == 1 else f"{LISTING}/{page}?lang=ar"
                cards, total = get_cards(url)
                if cards is None:
                    stop_cause = f"listing arabe page {page} inaccessible (404/fin ou erreur)"
                    break
                if page == 1 and total:
                    total_pages_ar = max(1, -(-total // 10))
                if not cards:
                    empty_pages += 1
                    if empty_pages >= 3:
                        stop_cause = "3 pages arabes consecutives sans offre"
                        break
                    page += 1
                    continue
                process_cards(cards, f"ar p.{page}")
                if page % 25 == 0:
                    print(f"  ar p.{page} : {accepted}/{args.target} cumulees "
                          f"(requetes {collector.requests_done})")
                page += 1

        if accepted < args.target and not stop_cause:
            stop_cause = "requetes + pagination generale epuisees sans atteindre l'objectif"
    except BlockedError as exc:
        stop_cause = str(exc)
        print(f"\n[ARRET PROPRE] {exc}")
    except TransientNetworkError as exc:
        stop_cause = str(exc)
        print(f"\n[ARRET PROPRE - panne reseau transitoire] {exc}")
    except FileLockedError as exc:
        stop_cause = str(exc)
        print(f"\n[ARRET PROPRE - fichier verrouille] {exc}")
    finally:
        if fh is not None:
            safe_flush(fh)
            try:
                fh.close()
            except OSError as exc:
                print(f"  [warn] fermeture CSV differee : {exc}")

    # --- 5. Bilan ------------------------------------------------------------
    hashes_after = protected_snapshot()
    rows_in_file = 0
    non_tech_in_file = 0
    sectors: dict[str, int] = {}
    preview: list[dict] = []
    file_rows = read_csv_rows(output) if output.exists() else []
    if file_rows is None:
        print("  [warn] bilan : CSV illisible apres retries, compteurs de session utilises.")
        rows_in_file = accepted
    else:
        for row in file_rows:
            rows_in_file += 1
            if row.get("is_tech") not in ("True", "true", "1"):
                non_tech_in_file += 1
            sectors[row.get("sector") or ""] = sectors.get(row.get("sector") or "", 0) + 1
            if len(preview) < 5:
                preview.append(row)
    added = accepted - initial_count
    to_preview = new_preview or preview

    print("\n" + "=" * 72)
    print(f"Fichier exact : {output}")
    print(f"Offres Tech initiales : {initial_count}")
    print(f"Doublons / offres deja existantes ignorees : {doublons_ignores}")
    print(f"Offres non-Tech rejetees : {nontech_rejetees}")
    print(f"Nouvelles offres Tech distinctes ajoutees : {added}")
    print(f"Nombre total d'offres Tech dans le fichier : {rows_in_file}"
          f"  (non-Tech dans le fichier : {non_tech_in_file})")
    print(f"Volume brut distinct vu avant filtrage : {brut_distinct} offres "
          f"({cartes_lues} cartes lues, doublons inter-requetes inclus)")
    print(f"Objectif {args.target} atteint : "
          f"{'OUI' if rows_in_file >= args.target else 'NON'}")
    if rows_in_file < args.target:
        print(f"Cause exacte de l'arret : {stop_cause or 'limite atteinte'}")
    print(f"Repartition par sector :")
    for sector, count in sorted(sectors.items(), key=lambda kv: -kv[1]):
        print(f"  {count:>6}  {sector}")
    print(f"Requetes HTTP effectuees : {collector.requests_done}")
    print("Apercu head(5) des nouvelles offres ajoutees :" if new_preview
          else "Apercu head(5) du fichier (aucune nouvelle offre dans cette session) :")
    for row in to_preview:
        print(f"  - {row['offer_id']} | {row['title'][:70]} | {row['company']} | "
              f"{row['city']} | {row['date_publication']} | {row['url']}")
        print(f"      description[0:120] : {row['description'][:120]}")
    print("Fichiers proteges modifies ?")
    for path_str, h_before in hashes_before.items():
        h_after = hashes_after.get(path_str)
        if h_before is None and h_after is None:
            print(f"  {_rel_label(path_str)} : introuvable avant/apres (rien a comparer)")
        elif h_before == h_after:
            print(f"  {_rel_label(path_str)} : NON - SHA-256 inchange ({h_after})")
        else:
            print(f"  {_rel_label(path_str)} : OUI - ALERTE ({h_before} -> {h_after})")
    print("=" * 72)
    return 0 if rows_in_file >= args.target else 1


if __name__ == "__main__":
    raise SystemExit(main())
