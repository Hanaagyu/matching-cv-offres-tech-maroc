"""Nettoyage et enrichissement des offres brutes -> jeu de donnees structure."""
import hashlib, html, re, unicodedata
from email.utils import parsedate_to_datetime
import pandas as pd
from . import config


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s) -> str:
    return re.sub(r"\s+", " ", strip_accents(str(s or "")).lower()).strip()


# ---------- texte ----------
BOILERPLATE = [
    r"Traits de personnalit[eé] souhait[eé]s.*", r"Matching global.*", r"Partager cette offre.*",
    r"D[eé]couvre si ce poste est fait pour toi.*", r"Passe le test de personnalit[eé].*",
    r"Cette offre d.emploi n.est plus d.actualit[eé]\.?", r"Publi[eé]e [^\n]*ReKrute\.com[^\n]*",
    r"Postulez avant le \d{2}/\d{2}/\d{4}", r"Connectez-vous / Inscrivez-vous.*",
]


def clean_text(t) -> str:
    t = html.unescape(str(t or "")).replace("\\n", "\n").replace("\r", "\n").replace("\xa0", " ")
    t = re.sub(r"<[^>]+>", " ", t)
    for p in BOILERPLATE:
        t = re.sub(p, " ", t, flags=re.S | re.I)
    t = re.sub(r"https?://\S+|www\.\S+", " ", t)                       # URLs
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[EMAIL]", t)               # emails (anonymisation)
    t = re.sub(r"(?<!\d)(?:\+?212|0)[\s.-]?[5-7](?:[\s.-]?\d{2}){4}(?!\d)", "[TEL]", t)  # tel. marocains
    t = re.sub(r"[•●▪◦·►➢✔✓]", "\n- ", t)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*(-\s*)?\n+", "\n", t)
    return t.strip()


def detect_lang(t: str) -> str:
    if re.search(r"[\u0600-\u06FF]", t):
        return "ar"
    w = set(re.findall(r"[a-zàâçéèêëîïôûùüÿœ0-9']+", t.lower()))
    fr = len(w & {"le", "la", "les", "des", "et", "pour", "vous", "nous", "dans", "une", "un", "avec", "votre", "poste", "profil"})
    en = len(w & {"the", "and", "for", "you", "with", "our", "we", "will", "experience", "team", "skills"})
    da = len(w & {"katkhdem", "bghiti", "dyal", "dyalk", "kayn", "kaynach", "mn", "3la", "w", "f", "li", "ma", "khdma", "dir", "twasel"})
    return max([("fr", fr), ("en", en), ("darija", da * 2)], key=lambda x: x[1])[0] if max(fr, en, da) else "unknown"


# ---------- dates ----------
def parse_date(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
        return pd.NaT
    s = str(v).strip()
    try:
        return pd.Timestamp(parsedate_to_datetime(s)).tz_localize(None).normalize() if "," in s[:5] else pd.Timestamp(s).tz_localize(None).normalize()
    except Exception:
        try:
            return pd.to_datetime(s, utc=True, errors="coerce").tz_localize(None).normalize()
        except Exception:
            return pd.NaT


# ---------- villes ----------
def normalize_city(raw):
    n = norm(raw)
    for a, c in config.CITY_ALIASES.items():
        if re.search(rf"\b{re.escape(a)}\b", n):
            n = n.replace(a, c)
    for key in sorted(config.CITIES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", n):
            return config.CITY_DISPLAY.get(key, key.title()), *config.CITIES[key]
    return None, None, None


# ---------- contrat ----------
def normalize_contract(raw, text=""):
    s = norm(f"{raw} {text[:300]}")
    for pat, lab in [(r"\bcdi\b|full.?time|temps plein|permanent", "CDI"), (r"\bcdd\b|fixed.?term|temporary", "CDD"),
                     (r"stage|intern|pfe|pfa", "Stage"), (r"freelance|independant|contractor|auto.?entrepreneur", "Freelance"),
                     (r"interim", "Intérim"), (r"alternance|apprenti", "Alternance")]:
        if re.search(pat, s):
            return lab
    return None


# ---------- experience / diplome / competences ----------
def extract_experience(exp_text, desc):
    """Retourne (min_ans, max_ans) a partir du libelle ReKrute ou du texte libre."""
    s = norm(f"{exp_text or ''} {desc or ''}")
    et = norm(exp_text or "")
    m = re.search(r"\((\d+)\s*a\s*(\d+)\s*ans\)", et) or re.search(r"entre\s+(\d+)\s*ans?\s+et\s+(\d+)\s*ans?", et)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"debutant\s*<\s*(\d+)", et)
    if m:
        return 0, int(m.group(1))
    m = re.search(r">\s*(\d+)\s*ans", et)
    if m:
        return int(m.group(1)), None
    if re.search(r"debutant|\(-1 an\)", norm(exp_text or "")):
        return 0, 1
    m = re.search(r"(\d+)\s*(?:a|-|to)\s*(\d+)\s*(?:ans|years)", s)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"(?:minimum|min\.?|au moins|plus de|de)?\s*(\d+)\s*\+?\s*(?:ans|an|years)\b(?:\s*d.experience|\s*of experience)?", s)
    if m and int(m.group(1)) <= 25 and re.search(r"exp[eé]rience|experience", s):
        return int(m.group(1)), None
    if re.search(r"\bstage\b|\bpfe\b|\bdebutant\b|jeune diplome", s):
        return 0, 1
    return None, None


def extract_education(edu_text, desc):
    s = norm(f"{edu_text or ''} {desc or ''}")
    m = re.search(r"bac\s*\+\s*(\d)", s)
    if m:
        return int(m.group(1))
    if re.search(r"ingenieur|master|ecole d.ingenieur|msc", s) and re.search(r"diplome|formation|profil|bac", s):
        return 5
    if re.search(r"licence|bachelor", s):
        return 3
    if re.search(r"\bdut\b|\bbts\b|technicien specialise|\bts\b", s):
        return 2
    return None


_SKILL_RX = {k: re.compile(r"(?<![\w+#.])(?:" + "|".join(re.escape(norm(v)) for v in vs) + r")(?![\w+#])")
             for k, vs in config.SKILLS.items()}


def extract_skills(text):
    n = norm(text)
    return sorted(k for k, rx in _SKILL_RX.items() if rx.search(n))


_TECH_RX = re.compile("|".join(config.TECH_TITLE_PATTERNS), re.I)
_SPAM_RX = re.compile("|".join(config.SPAM_PATTERNS), re.I)
_NONTECH_RX = re.compile("|".join(config.NON_TECH_TITLE_PATTERNS), re.I)


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    stats = {"input": len(df)}
    df = df.copy()
    for c in ["contract_type", "city", "date_publication", "company", "sector", "experience_text", "education_text", "remote", "date_deadline", "date_scraped", "expired"]:
        if c not in df:
            df[c] = None
    df["url"] = df["url"].astype(str).str.strip()
    df = df.drop_duplicates("url")
    df["title"] = df["title"].map(clean_text).str.replace(r"\s+", " ", regex=True)
    br = df["title"].str.extract(r"^\[([^\]]+)\]\s*")[0]
    df["company"] = br.where(br.notna(), df["company"])
    df["title"] = df["title"].str.replace(r"^\[[^\]]+\]\s*", "", regex=True)
    df["company"] = df["company"].map(lambda c: re.sub(r"\s+", " ", str(c)).strip() if pd.notna(c) else c)
    df["description"] = df["description"].map(clean_text)
    df = df[(df["title"].str.len() > 3)]

    spam = (df["title"] + " " + df["description"]).map(lambda t: bool(_SPAM_RX.search(t)))
    stats["removed_spam_platform_ads"] = int(spam.sum())
    df = df[~spam]

    # titre propre : retire " | Entreprise - Entreprise" / suffixes de site
    df["title_clean"] = (df["title"].str.replace(r"\s*\|.*$", "", regex=True)
                         .str.replace(r"\s*[-–—]\s*(Casablanca|Rabat|Marrakech|Tanger|F[eè]s|Agadir|Mekn[eè]s)\b.*$", "", regex=True, flags=re.I)
                         .str.strip())

    # villes
    geo = df["city"].map(normalize_city)
    df["city_norm"], df["lat"], df["lon"] = [g[0] for g in geo], [g[1] for g in geo], [g[2] for g in geo]
    miss = df["city_norm"].isna()
    if miss.any():  # tentative depuis le titre
        geo2 = df.loc[miss, "title"].map(normalize_city)
        df.loc[miss, "city_norm"] = [g[0] for g in geo2]
        df.loc[miss, "lat"] = [g[1] for g in geo2]
        df.loc[miss, "lon"] = [g[2] for g in geo2]

    df["contract_norm"] = [normalize_contract(c, t) for c, t in zip(df["contract_type"], df["title"])]
    df["date_publication"] = df["date_publication"].map(parse_date)
    df["date_deadline"] = df["date_deadline"].map(parse_date)
    df["lang"] = df["description"].map(detect_lang)

    full = df["title"] + ". " + df["description"]
    ex = [extract_experience(e, d) for e, d in zip(df["experience_text"], full)]
    df["exp_min"], df["exp_max"] = [e[0] for e in ex], [e[1] for e in ex]
    df["education_bac_plus"] = [extract_education(e, d) for e, d in zip(df["education_text"], df["description"])]
    sk = full.map(extract_skills)
    df["skills"] = sk.map("|".join)
    df["n_skills"] = sk.map(len)

    # filtre "tech"
    title_hit = df["title"].map(lambda t: bool(_TECH_RX.search(t)) and not _NONTECH_RX.search(t))
    nontech = df["title"].map(lambda t: bool(_NONTECH_RX.search(t)))
    sector_hit = df["sector"].fillna("").map(norm).str.contains(r"informatique|\bit\b|tech|digital|telecom|numerique")
    df["is_tech"] = (title_hit | (sector_hit & (df["n_skills"] >= 1)) | (df["n_skills"] >= 3)) & ~nontech
    stats["removed_non_tech"] = int((~df["is_tech"]).sum())
    df = df[df["is_tech"]]

    short = df["description"].str.len() < 200
    stats["removed_description_too_short"] = int(short.sum())
    df = df[~short]
    df["desc_truncated"] = df["description"].str.len().isin([497, 498, 499, 500, 501])  # coupure type flux RSS

    df["text_hash"] = (df["title_clean"].map(norm) + df["description"].str[:300].map(norm)).map(lambda x: hashlib.md5(x.encode()).hexdigest())
    before = len(df)
    df = df.drop_duplicates("text_hash")
    stats["removed_duplicates_text"] = before - len(df)
    df["offer_id"] = [f"{s[:3].upper()}-{h[:8]}" for s, h in zip(df["source"], df["text_hash"])]
    df["full_text"] = df["title_clean"] + ". " + df["description"]
    stats["output"] = len(df)
    cols = ["offer_id", "source", "url", "title_clean", "company", "description", "full_text", "city_norm", "lat", "lon",
            "sector", "contract_norm", "exp_min", "exp_max", "education_bac_plus", "skills", "n_skills", "remote",
            "lang", "date_publication", "date_deadline", "date_scraped", "expired", "desc_truncated"]
    return df[cols].rename(columns={"title_clean": "title", "city_norm": "city", "contract_norm": "contract_type"}).reset_index(drop=True), stats


def select_balanced(df: pd.DataFrame, n: int, max_per_company: int = 5) -> pd.DataFrame:
    """Selectionne n offres : round-robin entre sources, plafond par entreprise (diversite), meilleures descriptions d'abord."""
    d = df.assign(_score=df["n_skills"] + df["lat"].notna() * 2 + (~df["desc_truncated"].astype(bool)) * 3
                  - df["expired"].fillna(False).astype(bool) * 2 + (df["description"].str.len() > 800) * 2,
                  _co=df["company"].fillna("?").map(norm))
    groups = {s: g.sort_values("_score", ascending=False).index.tolist() for s, g in d.groupby("source")}
    picked, per_co = [], {}
    for cap in (max_per_company, 10**6):          # 1re passe avec plafond, 2e passe pour completer
        progress = True
        while len(picked) < n and progress:
            progress = False
            for s in list(groups):
                for k, idx in enumerate(groups[s]):
                    if per_co.get(d.at[idx, "_co"], 0) < cap:
                        groups[s].pop(k); picked.append(idx); per_co[d.at[idx, "_co"]] = per_co.get(d.at[idx, "_co"], 0) + 1
                        progress = True
                        break
                if len(picked) >= n:
                    break
    return d.loc[picked].drop(columns=["_score", "_co"]).reset_index(drop=True)
