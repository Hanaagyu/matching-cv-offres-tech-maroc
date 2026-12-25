"""Construit le jeu de données v1 (offres tech Maroc + CV synthétiques alignés).

Usage : python build_dataset.py <offres_brutes.csv> <cvs.csv> <dossier_sortie>
Aucune collecte web : on part uniquement des fichiers déjà déposés dans le projet.
"""
import sys, re, json, math
from datetime import date
import pandas as pd, numpy as np
sys.path.insert(0, __import__("os").path.dirname(__file__))
from referentiels import *

SRC, CVS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
REF_DATE = pd.Timestamp("2026-12-21")
raw = pd.read_csv(SRC, low_memory=False, dtype=str)
n_brut = len(raw)

def s(x):  # str sûr
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) or str(x) == "nan" else str(x)

# ---------- 1. réparer les lignes ReKrute mal parsées (source 'rekrute' minuscule) ----------
RX_REK = re.compile(r"offre d.emploi (.+) de (.+?) ?\.Retrouvez", re.S)
def reparer_rekrute(r):
    if r["source"] != "rekrute": return r
    m = RX_REK.search(s(r["description"]))
    if m:
        titre_ville, ent = m.group(1).strip(), m.group(2).strip()
        titre = titre_ville.rsplit("-", 1)[0].strip() if "-" in titre_ville else titre_ville
        r["job_title"], r["company"] = titre, ent or r["company"]
        r["city"] = titre_ville.rsplit("-", 1)[1] if "-" in titre_ville else None
    return r
raw = raw.apply(reparer_rekrute, axis=1)
raw["source_canon"] = raw["source"].replace({"rekrute": "ReKrute", "agregateur_ou_cabinet": "khdma.ma (agrégateur/cabinet)",
                                             "employeur_direct": "khdma.ma (employeur direct)", "khdma": "khdma.ma"})
# toutes les lignes khdma ont une URL khdma.ma : vérif
raw["domaine"] = raw["source_url"].str.extract(r"https?://(?:www\.)?([^/]+)")[0]

# ---------- 2. dédoublonnage URL ----------
def url_key(u):
    u = s(u).split("?")[0].rstrip("/").lower()
    m = re.search(r"rekrute\.com/.*-(\d+)\.html", u)
    if m: return "rekrute:" + m.group(1)
    m = re.search(r"khdma\.ma/.*-(\d+)$", u)
    if m: return "khdma:" + m.group(1)
    return u
raw["url_key"] = raw["source_url"].map(url_key)
raw["_len"] = raw["description"].fillna("").str.len()
raw = raw.sort_values("_len", ascending=False).drop_duplicates("url_key")
n_apres_url = len(raw)

rows = []
for _, r in raw.iterrows():
    titre = re.sub(r"\s+", " ", s(r["job_title"])).strip()
    desc = s(r["description"]).strip()
    texte = f"{titre}. {desc}"
    # --- compétences
    c_liste = competences_liste(r["required_skills"]) | competences_liste(r["skills_extracted"])
    c_texte = extraire_competences(texte)
    comps = sorted(c_liste | c_texte, key=str.lower)
    orig_c = "liste_source+texte" if c_liste and c_texte else ("liste_source" if c_liste else ("texte" if c_texte else "aucune"))
    # --- tech ?
    sect_src = s(r["sector"])
    tech, raison = est_tech(titre, len(comps), sect_src)
    # --- secteur
    sect = secteur_titre(titre); orig_s = "titre"
    if sect is None and sect_src in SECTEURS: sect, orig_s = sect_src, "source"
    if sect is None and comps:
        sect, orig_s = "developpement_logiciel", "defaut (hypothèse H-SECT)"
    # --- expérience
    emin = emax = None; orig_e = None
    er = s(r["experience_required"])
    m = re.search(r"(\d+(?:\.\d+)?)\s*ans", er)
    m2 = re.search(r"(\d+)\s*à\s*(\d+)\s*ans", er)
    if m2: emin, emax, orig_e = float(m2.group(1)), float(m2.group(2)), "champ_source"
    elif "-1 an" in er: emin, emax, orig_e = 0.0, 1.0, "champ_source"
    elif m and float(m.group(1)) > 0: emin, orig_e = float(m.group(1)), "champ_source"  # "0.0 ans" = valeur par défaut khdma -> inconnu
    if emin is None and s(r["exp_min"]) and not (float(r["exp_min"]) == 0 and not s(r["exp_max"])):
        emin, orig_e = float(r["exp_min"]), "champ_source"
        emax = float(r["exp_max"]) if s(r["exp_max"]) else None
    if emin is None:
        d = norm(desc)
        m = re.search(r"(\d{1,2})\s*(?:a|-)\s*(\d{1,2})\s*ans?\s*(?:d |minimum )?(?:d.)?experience", d) or \
            re.search(r"(\d{1,2})\s*\+?\s*(?:ans?|annees?)\s*(?:minimum |au moins |d )?(?:d.)?experience", d) or \
            re.search(r"(?:minimum|au moins)\s*(\d{1,2})\s*(?:ans?|annees?)", d) or \
            re.search(r"(\d{1,2})\s*\+?\s*years?(?: of)? (?:professional )?experience", d)
        if m and int(m.group(1)) <= 20:
            emin, orig_e = float(m.group(1)), "description (regex)"
            if m.lastindex and m.lastindex >= 2: emax = float(m.group(2))
    t = norm(titre)
    if emin is None:
        if re.search(r"\bstage|stagiaire|\bpfe\b|internship|intern\b", t): emin, emax, orig_e = 0.0, 0.0, "titre (hypothèse H-EXP)"
        elif re.search(r"junior|debutant|jeune diplome|\bjr\b", t): emin, emax, orig_e = 0.0, 2.0, "titre (hypothèse H-EXP)"
        elif re.search(r"senior|\bsr\b|confirme|experimente", t): emin, orig_e = 5.0, "titre (hypothèse H-EXP)"
        elif re.search(r"\blead\b|expert|architecte|principal|manager|directeur|head of", t): emin, orig_e = 7.0, "titre (hypothèse H-EXP)"
    # --- études (échelle bac+N, comme niveau_etudes_num des CV)
    ed = None; orig_ed = None
    def niveau(txt):
        x = norm(txt); vals = []
        vals += [int(v) for v in re.findall(r"bac ?\+ ?(\d)", x) if 2 <= int(v) <= 8]
        if re.search(r"ingenieur d.etat|diplome d.ingenieur|ecole d.ingenieur|\bmaster\b|\bmba\b|ecole de commerce|bac ?\+ ?5", x): vals.append(5)
        if re.search(r"\blicence\b|bachelor", x): vals.append(3)
        if re.search(r"\bbts\b|\bdut\b|\bdeug\b|technicien specialise|\bdts\b", x): vals.append(2)
        if re.search(r"doctorat|\bphd\b", x) and not vals: vals.append(8)
        return min(vals) if vals else None
    if s(r["education_required"]):
        ed = niveau(r["education_required"]); orig_ed = "champ_source" if ed else None
    if ed is None:
        ed = niveau(desc); orig_ed = "description (regex)" if ed else None
    # --- contrat
    def contrats(txt):
        x = norm(txt); out = []
        for k, p in [("CDI", r"\bcdi\b"), ("CDD", r"\bcdd\b"), ("Freelance", r"freelance|free lance|independant|portage"),
                     ("Stage", r"\bstage|\bpfe\b|internship"), ("Intérim", r"interim"), ("Alternance", r"alternance"),
                     ("Contrat ANAPEC", r"\bci\b|anapec|idmaj")]:
            if re.search(p, x): out.append(k)
        return out
    ct = contrats(s(r["contract_type"])); orig_ct = "champ_source" if ct else None
    ct_t = contrats(titre)
    for k in ct_t:
        if k not in ct: ct.append(k); orig_ct = orig_ct or "titre"
    if not ct:
        ct = [k for k in contrats(desc) if k != "Contrat ANAPEC"]; orig_ct = "description (regex)" if ct else None
    # --- télétravail
    tt_src = norm(s(r["employment_type"]) + " " + s(r["remote"]))
    d = norm(titre + " " + desc)
    tt_src = tt_src.replace("non precise mode non indique", "").replace("non precise", "")
    if "hybride" in tt_src or re.search(r"hybride|hybrid", d): tele = "Hybride"
    elif re.search(r"teletravail|oui", tt_src) or re.search(r"full remote|100 ?% (?:remote|teletravail|a distance)|\bremote\b|en teletravail", d): tele = "Oui"
    elif re.search(r"sur site|non", tt_src): tele = "Non"
    else: tele = "Non précisé"
    # --- ville + GPS
    ville, orig_v = None, None
    for champ, val, cv in [("champ_ville", r["city"], True), ("champ_ville", r["city_norm"], True), ("champ_ville", r["region"], True),
                           ("url", re.sub(r"-\d+(?:\.html)?$", "", s(r["source_url"]).split("/")[-1]), False),
                           ("titre", titre, False), ("description", desc, False)]:
        v = trouver_ville(val, champ_ville=cv) if s(val) else None
        if v: ville, orig_v = v, champ; break
    if not ville:  # v2 : alias court en contexte (« basé à Casa »), puis siège connu de l'employeur (hypothèse H-SIEGE)
        v = ville_contexte(s(titre) + " " + desc)
        if v: ville, orig_v = v, "description (alias court en contexte)"
    if not ville:
        v = ville_siege(s(r["company"]), desc)
        if v: ville, orig_v = v, "siege_entreprise (hypothèse H-SIEGE)"
    lat = lon = region = None; orig_gps = None
    if ville:
        lat, lon, region, _ = VILLES[ville]; orig_gps = "centroïde ville (référentiel, hypothèse H-GPS)"
    elif s(r["latitude"]) and s(r["longitude"]):
        la, lo = float(r["latitude"]), float(r["longitude"])
        if 20 < la < 36.5 and -17.5 < lo < -0.9:
            # ville la plus proche du référentiel
            best = min(VILLES.items(), key=lambda kv: (kv[1][0]-la)**2 + (kv[1][1]-lo)**2)
            if math.dist((best[1][0], best[1][1]), (la, lo)) < 0.2:
                ville, orig_v = best[0], "gps_source (ville la plus proche)"; region = best[1][2]
            lat, lon, orig_gps = la, lo, "gps_source"
    # --- date
    pdte = s(r["publication_date"]); dt = pd.NaT
    if pdte:
        dt = pd.to_datetime(pdte, format="%d/%m/%y", errors="coerce") if re.match(r"\d\d/\d\d/\d\d$", pdte) else pd.to_datetime(pdte[:10], errors="coerce")
    if pd.isna(dt) and s(r["collected_at"]): dt = pd.to_datetime(s(r["collected_at"])[:10], errors="coerce"); orig_dt = "date_collecte"
    else: orig_dt = "publication" if not pd.isna(dt) else None
    rows.append(dict(
        offer_id=s(r["offer_id"]), source=r["source_canon"], domaine=s(r["domaine"]), source_url=s(r["source_url"]),
        date_publication=None if pd.isna(dt) else dt.date().isoformat(), date_origine=orig_dt,
        anciennete_jours=None if pd.isna(dt) else int((REF_DATE - dt).days),
        titre=titre, entreprise=s(r["company"]) or None, description=desc,
        description_tronquee=bool(len(desc) < 300 or desc.startswith("...") or desc.endswith("...") or r["source"] == "rekrute"),
        competences="|".join(comps), nb_competences=len(comps), competences_origine=orig_c,
        secteur=sect, secteur_origine=orig_s if sect else None,
        annees_experience_min=emin, annees_experience_max=emax, experience_origine=orig_e,
        niveau_etudes_num=ed, niveau_etudes_origine=orig_ed,
        type_contrat="|".join(ct) if ct else "Non précisé", contrat_origine=orig_ct,
        teletravail=tele, ville=ville, region=region, latitude=lat, longitude=lon, ville_origine=orig_v, gps_origine=orig_gps,
        multi_poste=bool(re.search(r"recrute \d+ |\d+ (?:profils|postes)|campagne de recrutement", norm(titre))),
        is_tech=tech, tech_raison=raison, _len=len(desc)))
off = pd.DataFrame(rows)
off_all = off.copy()

# ---------- 3. filtre tech + dédoublonnage sémantique ----------
n_multi = int((off.is_tech & off.multi_poste).sum())
off.loc[off.multi_poste & off.is_tech, "tech_raison"] = "exclu: annonce multi-postes"
off.loc[off.multi_poste, "is_tech"] = False  # annonces groupées (« X recrute 12 profils ») : inutilisables pour un matching 1 CV ↔ 1 poste
tech = off[off.is_tech].copy()
tech["_k"] = tech.titre.map(norm) + "||" + tech.entreprise.fillna("").map(norm) + "||" + tech.ville.fillna("")
tech = tech.sort_values(["_len", "nb_competences"], ascending=False).drop_duplicates("_k").drop(columns=["_k", "_len"])
def seniorite(titre, e):  # mêmes seuils que les CV : junior 0-2, confirmé 3-5, senior >=6
    t = norm(titre)
    if re.search(r"\bstage|stagiaire|\bpfe\b|internship|\bintern\b", t): return "stagiaire"
    if re.search(r"junior|debutant|jeune diplome|\bjr\b", t): return "junior"
    if re.search(r"senior|\bsr\b|\blead\b|expert|architecte|principal", t): return "senior"
    if e is None or (isinstance(e, float) and math.isnan(e)): return None
    return "junior" if e < 3 else "confirme" if e < 6 else "senior"
tech["seniorite"] = [seniorite(a, b) for a, b in zip(tech.titre, tech.annees_experience_min)]
tech["ville_a_verifier"] = tech.ville.notna() & ~tech.ville.isin(POLES)
tech["texte_offre"] = (tech.titre + ". " + tech.description.str.slice(0, 4000)).str.replace(r"\s+", " ", regex=True)
cols = ["offer_id","titre","entreprise","secteur","seniorite","annees_experience_min","annees_experience_max","niveau_etudes_num",
        "competences","nb_competences","type_contrat","teletravail","ville","region","latitude","longitude","ville_a_verifier",
        "date_publication","anciennete_jours","source","domaine","source_url","description_tronquee",
        "secteur_origine","experience_origine","niveau_etudes_origine","contrat_origine","competences_origine",
        "ville_origine","gps_origine","date_origine","tech_raison","description","texte_offre"]
tech = tech[cols].sort_values(["date_publication"], ascending=False)
tech.to_csv(f"{OUT}/offres_tech_maroc_v1.csv", index=False, encoding="utf-8-sig")
off_all[["offer_id","source","titre","is_tech","tech_raison","nb_competences","secteur","ville"]].to_csv(
    f"{OUT}/annexe_filtre_tech_toutes_offres.csv", index=False, encoding="utf-8-sig")

# ---------- 4. CV alignés ----------
cv = pd.read_csv(CVS, dtype={"cv_id": str})
def norm_ct(x):
    m = {"cdi":"CDI","cdd":"CDD","freelance":"Freelance","stage":"Stage","stage pfe":"Stage","interim":"Intérim","alternance":"Alternance"}
    ordre = ["CDI","CDD","Freelance","Stage","Intérim","Alternance"]
    v = dict.fromkeys(m.get(norm(p), p) for p in s(x).split("|") if p)
    return "|".join(sorted(v, key=lambda k: ordre.index(k) if k in ordre else 99))
cv_out = pd.DataFrame({
    "cv_id": cv.cv_id, "titre": cv.titre_profil, "profil": cv.profil, "secteur": cv.secteur, "seniorite": cv.seniorite,
    "annees_experience": cv.annees_experience, "niveau_etudes_num": cv.niveau_etudes_num, "diplome": cv.diplome, "ecole": cv.ecole,
    "competences": cv.competences.map(lambda x: "|".join(sorted(competences_liste(x) or set(x.split("|")), key=str.lower))),
    "certifications": cv.certifications, "langues": cv.langues,
    "type_contrat_recherche": cv.contrats.map(norm_ct),
    "teletravail": np.where(cv.teletravail_ok.astype(str) == "True", "Oui", "Non"),
    "ville": cv.ville.map(lambda v: trouver_ville(v, True) or v),
    "rayon_mobilite_km": cv.rayon_mobilite_km, "experiences": cv.experiences, "texte_cv": cv.texte_cv})
cv_out["nb_competences"] = cv_out.competences.str.count(r"\|") + 1
cv_out["region"] = cv_out.ville.map(lambda v: VILLES.get(v, (None,)*3)[2])
cv_out["latitude"], cv_out["longitude"] = cv.latitude, cv.longitude
cv_out["ecart_gps_km"] = [round(111 * math.dist((la, lo * math.cos(math.radians(la))),
                          (VILLES[v][0], VILLES[v][1] * math.cos(math.radians(la)))), 1) if v in VILLES else None
                          for v, la, lo in zip(cv_out.ville, cv.latitude, cv.longitude)]
cv_out.to_csv(f"{OUT}/cvs_synthetiques_v1.csv", index=False, encoding="utf-8-sig")

pd.DataFrame([(v, a, b, r) for v, (a, b, r, _) in VILLES.items()], columns=["ville","latitude","longitude","region"]).to_csv(
    f"{OUT}/referentiel_villes_maroc.csv", index=False, encoding="utf-8-sig")

# ---------- 5. stats ----------
def pct(x): return round(100 * x, 1)
st = {
 "offres_brutes": n_brut, "apres_dedoublonnage_url": n_apres_url, "offres_tech_avant_dedoublonnage_semantique": int(off.is_tech.sum()),
 "annonces_multipostes_exclues": n_multi, "offres_tech_finales": len(tech), "cvs": len(cv_out),
 "remplissage_offres_%": {c: pct(tech[c].notna().mean()) for c in ["secteur","annees_experience_min","niveau_etudes_num","ville","latitude","date_publication","entreprise"]},
 "offres_avec_competences_%": pct((tech.nb_competences > 0).mean()),
 "contrat_precise_%": pct((tech.type_contrat != "Non précisé").mean()),
 "teletravail_precise_%": pct((tech.teletravail != "Non précisé").mean()),
 "offres_<=12mois_%": pct((tech.anciennete_jours <= 365).mean()),
 "par_source": tech.source.value_counts().to_dict(), "par_secteur": tech.secteur.value_counts(dropna=False).to_dict(),
 "par_ville_top15": tech.ville.value_counts(dropna=False).head(15).to_dict(),
 "tech_raison": tech.tech_raison.value_counts().to_dict(),
 "experience_origine": tech.experience_origine.value_counts(dropna=False).to_dict(),
 "niveau_etudes": tech.niveau_etudes_num.value_counts(dropna=False).to_dict(),
 "contrats": tech.type_contrat.value_counts().head(10).to_dict(),
 "cv_par_secteur": cv_out.secteur.value_counts().to_dict(), "cv_ecart_gps_km_max": float(cv_out.ecart_gps_km.max()),
 "cv_competences_hors_vocab": int(sum(1 for x in cv.competences for k in x.split("|") if not competences_liste(k))),
}
json.dump(st, open(f"{OUT}/statistiques_v1.json", "w"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(st, ensure_ascii=False, indent=1, default=str))
