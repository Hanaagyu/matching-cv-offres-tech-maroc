"""
Préparation des données pour le moteur de matching CV–offres (Capstone GIS, sujet 4).

Étapes :
  1. Nettoyage des offres : filtrage tech, déduplication, normalisation
     (compétences, expérience, études, contrat, ville + coordonnées, famille de métier).
  2. Génération des paires CV–offre candidates (40 offres par CV).
  3. Étiquetage AUTOMATIQUE (supervision faible) des paires sur une échelle 0–3.

HYPOTHÈSES (à valider / remplacer par une annotation humaine) :
  H1. Le sujet exige ≥ 1 000 paires annotées ; aucune n'existe. On génère une étiquette
      « silver » par règles métier + léger bruit (simule le désaccord entre annotateurs).
      Le fichier paires_annotees.csv contient une colonne label_humain vide à remplir.
  H2. La famille de métier d'une offre est déduite de son intitulé par mots-clés.
  H3. Ville sans coordonnées -> centroïde des offres/CV de la même ville.
  H4. Expérience inconnue -> déduite de l'intitulé (stage/junior/senior), sinon neutre.
  H5. Localisation : un trajet domicile–offre de 45 min ou moins (temps de trajet routier, voir
      src/geo/trajet.py, hypothèses T1–T5) est jugé pleinement acceptable ; au-delà, l'offre reste
      acceptable si elle est dans le rayon de mobilité déclaré par le candidat.
"""
import re, ast, unicodedata, sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "geo"))
from trajet import Trajets  # noqa: E402

DATA = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/project-files")
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "/mnt/project-files/modeles_matching/data")
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(42)
TRAJETS = Trajets(ROOT / "data/processed/referentiel_villes_maroc.csv", ROOT / "data/processed/matrice_trajets_villes.csv")
TRAJET_OK_MIN = 45  # H5


def norm(s):
    s = "" if pd.isna(s) else str(s)
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s.lower()).strip()


# ---------------------------------------------------------------- familles de métier
# famille -> (secteur, mots-clés dans l'intitulé normalisé). L'ordre compte : la 1re famille trouvée gagne.
FAMILIES = {
    "sig_geomatique": ("sig_geomatique", r"\bsig\b|geomat|\bgis\b|cartograph|teledetection|topograph"),
    "cybersecurite": ("cybersecurite", r"cyber|securite (informatique|des si|si|reseau)|soc\b|pentest|devsecops|rssi|grc|iam\b|siem"),
    "data_scientist": ("data_ia", r"data scien|machine learning|\bml\b|\bia\b|\bai\b|intelligence artificielle|deep learning|nlp|llm|computer vision"),
    "data_engineer": ("data_ia", r"data engineer|ingenieur data|big data|ingenieur donnees|etl|databricks|spark"),
    "data_analyst_bi": ("data_ia", r"data analyst|analyste data|\bbi\b|business intelligence|power ?bi|reporting|decisionnel|tableau"),
    "devops_cloud": ("cloud_devops", r"devops|cloud|sre\b|kubernetes|aws|azure|platform engineer|infra.*cloud"),
    "admin_bd": ("bases_de_donnees", r"\bdba\b|base(s)? de donnees|database|oracle|sql server|postgres"),
    "admin_reseaux": ("reseaux_systemes", r"reseau|network|telecom|cisco|ccna|voip"),
    "admin_systemes": ("reseaux_systemes", r"system|systeme|support (informatique|it|technique|utilisateur)|helpdesk|technicien informatique|infrastructure|administrateur|exploitation|it support"),
    "erp_sap": ("erp_si", r"\bsap\b|abap|s/4"),
    "erp_autre": ("erp_si", r"\berp\b|odoo|dynamics 365|microsoft dynamics|\bsage\b|salesforce|crm|oracle ebs"),
    "qa_test": ("qualite_test", r"\bqa\b|test|qualite logiciel|recette|automaticien"),
    "gestion_projet_it": ("gestion_projet_it", r"chef de projet|project manager|scrum master|product owner|\bpmo\b|product manager|moa|amoa"),
    "mobile_ios": ("developpement_logiciel", r"\bios\b|swift"),
    "mobile_android": ("developpement_logiciel", r"android|kotlin"),
    "mobile_cross": ("developpement_logiciel", r"(?<!auto)mobile|flutter|react native"),
    "backend_java": ("developpement_logiciel", r"\bjava\b|spring|j2ee|jee"),
    "backend_dotnet": ("developpement_logiciel", r"\.net|dotnet|c#|asp"),
    "backend_python": ("developpement_logiciel", r"python|django|fastapi|flask"),
    "php_web": ("developpement_logiciel", r"php|symfony|laravel|wordpress|drupal"),
    "frontend": ("developpement_logiciel", r"front|angular|react|vue|ui developer|integrateur"),
    "fullstack_js": ("developpement_logiciel", r"full ?stack|node|javascript|mern|mean"),
}
GENERIC_DEV = r"developpeur|developer|ingenieur (logiciel|developpement|etudes)|software|programmeur|tech lead|architecte"
TECH_TITLE = "|".join(p for _, p in FAMILIES.values()) + "|" + GENERIC_DEV + r"|informatique|\bit\b|digital|numerique"


def family_of(title):
    t = norm(title)
    for fam, (_, pat) in FAMILIES.items():
        if re.search(pat, t):
            return fam
    return "dev_generique" if re.search(GENERIC_DEV, t) else "autre"


def sector_of(fam):
    if fam == "dev_generique":
        return "developpement_logiciel"
    return FAMILIES.get(fam, ("autre",))[0]


# ---------------------------------------------------------------- compétences
cvs = pd.read_csv(DATA / "cvs_synthetiques.csv")
VOCAB = sorted({s for l in cvs.competences for s in l.split("|")})
AMBIGUOUS = {"R", "Excel", "Spring", "SIG", "ERP", "CRM", "Sage", "Express", "Routage", "Sauvegarde"}


def skill_regex(s):
    n = re.escape(norm(s))
    return re.compile(r"(?<![a-z0-9+#.])" + n + r"(?![a-z0-9+#])")


SKILL_RX = {s: skill_regex(s) for s in VOCAB if s not in {"R"}}
ALIASES = {"Google Cloud": [r"\bgcp\b"], "Kubernetes": [r"\bk8s\b"], "Power BI": [r"powerbi"],
           "Machine Learning": [r"apprentissage automatique"], "Cybersécurité": [r"cyber ?securite", r"cybersecurity"],
           "Node.js": [r"\bnodejs\b", r"\bnode\b"], "Vue.js": [r"\bvuejs\b"], "Gestion de projet": [r"project management"],
           "Test automatisation": [r"tests? automatis"], "SIG": [r"\bgis\b", r"systemes? d.information geographique"]}


def extract_skills(text, explicit=()):
    t = norm(text)
    found = {s for s, rx in SKILL_RX.items() if rx.search(t)}
    for s, pats in ALIASES.items():
        if any(re.search(p, t) for p in pats):
            found.add(s)
    lower = {norm(v): v for v in VOCAB}
    for e in explicit:
        if norm(e) in lower:
            found.add(lower[norm(e)])
    if "Spring Boot" in found:
        found.add("Spring")
    return sorted(found)


def parse_list(x):
    if pd.isna(x):
        return []
    x = str(x)
    if x.startswith("["):
        try:
            return list(ast.literal_eval(x))
        except Exception:
            return []
    return [s for s in x.split("|") if s]


# ---------------------------------------------------------------- offres
off = pd.read_csv(DATA / "offers_mergedANA HANAA.csv", low_memory=False)
TECH_SECTORS = {"developpement_logiciel", "data_ia", "ingenierie_it", "cloud_devops", "cybersecurite",
                "reseaux_systemes", "Informatique IT"}
off["title_n"] = off.job_title.map(norm)
is_tech = off.sector.isin(TECH_SECTORS) | (off.is_tech == True) | off.title_n.str.contains(TECH_TITLE, regex=True)
off = off[is_tech & (off.is_tech != False)].copy()

off["family"] = off.job_title.map(family_of)
# titres type Rekrute « ville » : l'intitulé réel est dans la description
mask = off.family.eq("autre")
off.loc[mask, "family"] = off.loc[mask, "description"].str.slice(0, 200).map(family_of)
off = off[off.family != "autre"].copy()
off["secteur_metier"] = off.family.map(sector_of)

off["text"] = (off.job_title.fillna("") + ". " + off.description.fillna("") + ". " +
               off.required_skills.fillna("").str.replace("|", ", "))
off["skills"] = [extract_skills(t, parse_list(a) + parse_list(b))
                 for t, a, b in zip(off.text, off.required_skills, off.skills_extracted)]


def exp_of(r):
    for c in ("experience_years", "exp_min"):
        if pd.notna(r[c]):
            return float(r[c])
    t = r.title_n
    if re.search(r"stag|pfe|intern", t): return 0.0
    if re.search(r"junior|debutant", t): return 1.0
    if re.search(r"senior|lead|expert|architect|manager|responsable", t): return 6.0
    return np.nan


off["exp_req"] = off.apply(exp_of, axis=1)
off["edu_req"] = off.edu_rank.replace(0, np.nan)


def contract_of(r):
    s = norm(f"{r.contract_type} {r.employment_type} {r.job_title}")
    for k, pat in [("Stage", r"stag|pfe|intern"), ("Alternance", r"alternance"), ("Freelance", r"freelance|independant"),
                   ("CDD", r"\bcdd\b"), ("Interim", r"interim"), ("CDI", r"\bcdi\b")]:
        if re.search(pat, s):
            return k
    return "Inconnu"


off["contrat"] = off.apply(contract_of, axis=1)
off["remote"] = off.remote.fillna("").map(norm).str.contains("oui|hybride") | off.text.map(norm).str.contains(r"teletravail|remote|full remote")

CITY_FIX = {"mohammadia": "mohammedia", "fes": "fes", "kenitra": "kenitra", "sale": "sale", "temara": "temara"}
off["ville"] = off.city_norm.fillna(off.city).map(norm).replace(CITY_FIX)
off.loc[off.ville.isin(["", "...", "nan", "maroc", "morocco"]), "ville"] = np.nan
cvs["ville_n"] = cvs.ville.map(norm).replace(CITY_FIX)
gaz = pd.concat([off.dropna(subset=["latitude"]).groupby("ville")[["latitude", "longitude"]].median(),
                 cvs.groupby("ville_n")[["latitude", "longitude"]].median()])
gaz = gaz[~gaz.index.duplicated(keep="last")]
off["lat"] = off.latitude.fillna(off.ville.map(gaz.latitude))
off["lon"] = off.longitude.fillna(off.ville.map(gaz.longitude))

off["dedup"] = off.title_n + "|" + off.company.map(norm) + "|" + off.ville.fillna("")
off = off.drop_duplicates("dedup").reset_index(drop=True)
off = off[["offer_id", "job_title", "company", "source", "source_url", "family", "secteur_metier", "skills",
           "exp_req", "edu_req", "contrat", "remote", "ville", "lat", "lon", "text"]]
off["offer_id"] = off.offer_id.astype(str)
print(f"Offres tech retenues : {len(off)}")
print(off.family.value_counts().to_string())

cvs["skills"] = cvs.competences.str.split("|").map(sorted)
cvs["contrats_l"] = cvs.contrats.str.replace("Stage PFE", "Stage").str.split("|")
cvs["lat"], cvs["lon"] = cvs.latitude, cvs.longitude


# ---------------------------------------------------------------- paires candidates
def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


N_FAM, N_SECT, N_RAND = 15, 10, 15
by_fam = off.groupby("family").groups
by_sect = off.groupby("secteur_metier").groups
rows = []
for _, cv in cvs.iterrows():
    picks = set()
    fam_idx = list(by_fam.get(cv.profil, []))
    picks |= set(RNG.choice(fam_idx, min(N_FAM, len(fam_idx)), replace=False)) if fam_idx else set()
    sect_idx = [i for i in by_sect.get(cv.secteur, []) if i not in picks]
    picks |= set(RNG.choice(sect_idx, min(N_SECT, len(sect_idx)), replace=False)) if sect_idx else set()
    rest = np.setdiff1d(off.index.values, list(picks))
    picks |= set(RNG.choice(rest, N_SECT + N_FAM + N_RAND - len(picks), replace=False))
    for i in picks:
        rows.append((cv.cv_id, i))
pairs = pd.DataFrame(rows, columns=["cv_id", "oidx"])
C = cvs.set_index("cv_id")
O = off


# ---------------------------------------------------------------- étiquette silver
RELATED = {  # familles proches (compétences transférables)
    "backend_java": {"fullstack_js", "dev_generique", "backend_dotnet"}, "backend_dotnet": {"backend_java", "dev_generique"},
    "backend_python": {"data_engineer", "dev_generique"}, "fullstack_js": {"frontend", "backend_java", "php_web", "dev_generique"},
    "frontend": {"fullstack_js", "php_web", "mobile_cross", "dev_generique"}, "php_web": {"fullstack_js", "frontend", "dev_generique"},
    "mobile_android": {"mobile_cross"}, "mobile_ios": {"mobile_cross"}, "mobile_cross": {"mobile_android", "mobile_ios", "frontend"},
    "data_scientist": {"data_engineer", "data_analyst_bi"}, "data_engineer": {"data_scientist", "data_analyst_bi", "admin_bd"},
    "data_analyst_bi": {"data_engineer", "data_scientist"}, "devops_cloud": {"admin_systemes"}, "admin_systemes": {"admin_reseaux", "devops_cloud"},
    "admin_reseaux": {"admin_systemes", "cybersecurite"}, "cybersecurite": {"admin_reseaux"}, "admin_bd": {"data_engineer"},
    "erp_sap": {"erp_autre"}, "erp_autre": {"erp_sap"}, "qa_test": {"dev_generique"}, "gestion_projet_it": set(),
    "sig_geomatique": {"data_analyst_bi"},
}


def silver(cv, o, t_min):
    if o.family == cv.profil:
        role = 1.0
    elif o.family in RELATED.get(cv.profil, set()) or (o.family == "dev_generique" and cv.secteur == "developpement_logiciel"):
        role = 0.5
    else:
        role = 0.0
    cs, osk = set(cv.skills), set(o.skills)
    cover = len(cs & osk) / len(osk) if osk else role * 0.6  # offre sans compétences : on se fie au métier
    if np.isnan(o.exp_req):
        exp_fit = 0.7
    else:
        gap = cv.annees_experience - o.exp_req
        exp_fit = 1.0 if 0 <= gap <= 5 else (max(0, 1 + gap / 3) if gap < 0 else 0.7)
    edu_fit = 1.0 if np.isnan(o.edu_req) or cv.niveau_etudes_num >= o.edu_req else max(0, 1 - 0.4 * (o.edu_req - cv.niveau_etudes_num))
    if np.isnan(o.lat):
        loc_fit = 0.6
    else:
        d = haversine(cv.lat, cv.lon, o.lat, o.lon)
        loc_fit = 1.0 if t_min <= TRAJET_OK_MIN or (o.remote and cv.teletravail_ok) else (0.7 if d <= cv.rayon_mobilite_km else 0.1)
    ctr_fit = 0.7 if o.contrat == "Inconnu" else float(o.contrat in cv.contrats_l)
    s = 0.40 * role + 0.30 * cover + 0.12 * exp_fit + 0.06 * edu_fit + 0.07 * loc_fit + 0.05 * ctr_fit
    if role == 0:
        s = min(s, 0.30)
    return s


pairs["temps_trajet_min"] = TRAJETS.duree_min(C.lat.values[C.index.get_indexer(pairs.cv_id)], C.lon.values[C.index.get_indexer(pairs.cv_id)],
                                              O.lat.values[pairs.oidx], O.lon.values[pairs.oidx])
pairs["score_silver"] = [silver(C.loc[c], O.loc[i], t) for c, i, t in zip(pairs.cv_id, pairs.oidx, pairs.temps_trajet_min)]
pairs["score_silver"] += RNG.normal(0, 0.04, len(pairs))  # H1 : bruit d'annotation
pairs["label"] = pd.cut(pairs.score_silver, [-9, 0.45, 0.62, 0.78, 9], labels=[0, 1, 2, 3]).astype(int)
pairs["pertinent"] = (pairs.label >= 2).astype(int)
pairs["offer_id"] = O.offer_id.values[pairs.oidx]
print(pairs.label.value_counts().sort_index().to_string())
print("Part de paires pertinentes :", pairs.pertinent.mean().round(3))

off.to_pickle(OUT / "offres_tech.pkl")
cvs.to_pickle(OUT / "cvs.pkl")
pairs.to_pickle(OUT / "paires.pkl")
# Fichier d'annotation (≥ 1 000 paires exigées par le sujet) : échantillon stratifié à relire à la main
ann = pairs.groupby("label", group_keys=False).apply(lambda g: g.sample(min(len(g), 300), random_state=0))
ann = ann.merge(cvs[["cv_id", "titre_profil", "annees_experience", "ville", "competences", "contrats"]], on="cv_id")
ann = ann.merge(off[["offer_id", "job_title", "company", "ville", "exp_req", "contrat", "skills"]].rename(
    columns={"ville": "ville_offre"}), on="offer_id")
ann["label_humain"] = ""
ann.drop(columns=["oidx"]).to_csv(OUT / "paires_annotees.csv", index=False, encoding="utf-8-sig")
print("Paires à annoter :", len(ann))
