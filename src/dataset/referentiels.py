"""Référentiels partagés offres / CV : villes (GPS), compétences, secteurs.

HYPOTHÈSE H-GPS : coordonnées = centroïde approximatif de la ville (centre-ville),
pas l'adresse exacte de l'entreprise. Précision ~1-5 km, suffisante pour une
carte à l'échelle du Maroc et un calcul de distance domicile–offre.
"""
import re, unicodedata

def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))

def norm(s) -> str:
    s = strip_accents(str(s).lower())
    s = re.sub(r"[^a-z0-9+#./ ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()

# ville canonique: (lat, lon, région, [alias normalisés])
VILLES = {
 "Casablanca": (33.5731, -7.5898, "Casablanca-Settat", ["casablanca","casa","grand casablanca","dar el beida","ain sebaa","sidi maarouf","casanearshore","ain chock","hay hassani","sidi bernoussi"]),
 "Rabat": (34.0209, -6.8416, "Rabat-Salé-Kénitra", ["rabat","agdal","hay riad","rabat sale","rabat-sale"]),
 "Salé": (34.0331, -6.7985, "Rabat-Salé-Kénitra", ["sale","technopolis","sala al jadida","sala el jadida"]),
 "Témara": (33.9287, -6.9063, "Rabat-Salé-Kénitra", ["temara"]),
 "Tamesna": (33.8200, -6.9200, "Rabat-Salé-Kénitra", ["tamesna"]),
 "Skhirat": (33.8520, -7.0300, "Rabat-Salé-Kénitra", ["skhirat"]),
 "Kénitra": (34.2610, -6.5802, "Rabat-Salé-Kénitra", ["kenitra","atlantic free zone"]),
 "Khémisset": (33.8240, -6.0660, "Rabat-Salé-Kénitra", ["khemisset"]),
 "Sidi Kacem": (34.2260, -5.7070, "Rabat-Salé-Kénitra", ["sidi kacem"]),
 "Sidi Slimane": (34.2648, -5.9254, "Rabat-Salé-Kénitra", ["sidi slimane"]),
 "Mohammedia": (33.6866, -7.3830, "Casablanca-Settat", ["mohammedia","mohammadia"]),
 "Bouskoura": (33.4489, -7.6486, "Casablanca-Settat", ["bouskoura"]),
 "Nouaceur": (33.3672, -7.5800, "Casablanca-Settat", ["nouaceur","midparc"]),
 "Tit Mellil": (33.5560, -7.4860, "Casablanca-Settat", ["tit mellil"]),
 "Had Soualem": (33.4200, -7.8500, "Casablanca-Settat", ["had soualem"]),
 "Berrechid": (33.2655, -7.5875, "Casablanca-Settat", ["berrechid"]),
 "Settat": (33.0010, -7.6166, "Casablanca-Settat", ["settat"]),
 "El Jadida": (33.2316, -8.5007, "Casablanca-Settat", ["el jadida","jadida","jorf lasfar"]),
 "Benslimane": (33.6161, -7.1219, "Casablanca-Settat", ["benslimane","ben slimane"]),
 "Bouznika": (33.7894, -7.1597, "Casablanca-Settat", ["bouznika"]),
 "Marrakech": (31.6295, -7.9811, "Marrakech-Safi", ["marrakech","marrakesh"]),
 "Safi": (32.2994, -9.2372, "Marrakech-Safi", ["safi"]),
 "Essaouira": (31.5085, -9.7595, "Marrakech-Safi", ["essaouira"]),
 "Benguerir": (32.2359, -7.9542, "Marrakech-Safi", ["benguerir","ben guerir"]),
 "Youssoufia": (32.2463, -8.5294, "Marrakech-Safi", ["youssoufia"]),
 "Kelaat Sraghna": (32.0581, -7.4103, "Marrakech-Safi", ["kelaat sraghna","kalaat sraghna"]),
 "Agadir": (30.4278, -9.5981, "Souss-Massa", ["agadir"]),
 "Inezgane": (30.3550, -9.5370, "Souss-Massa", ["inezgane","ait melloul"]),
 "Taroudant": (30.4703, -8.8770, "Souss-Massa", ["taroudant"]),
 "Tiznit": (29.6974, -9.7316, "Souss-Massa", ["tiznit"]),
 "Aït Baha": (30.0700, -9.1530, "Souss-Massa", ["ait baha"]),
 "Tanger": (35.7595, -5.8340, "Tanger-Tétouan-Al Hoceïma", ["tanger","tangier","tanger med","tangiers"]),
 "Tétouan": (35.5889, -5.3626, "Tanger-Tétouan-Al Hoceïma", ["tetouan"]),
 "Martil": (35.6167, -5.2750, "Tanger-Tétouan-Al Hoceïma", ["martil"]),
 "Fnideq": (35.8500, -5.3570, "Tanger-Tétouan-Al Hoceïma", ["fnideq"]),
 "Larache": (35.1932, -6.1557, "Tanger-Tétouan-Al Hoceïma", ["larache"]),
 "Ksar El Kébir": (35.0017, -5.9097, "Tanger-Tétouan-Al Hoceïma", ["ksar el kebir"]),
 "Assilah": (35.4650, -6.0340, "Tanger-Tétouan-Al Hoceïma", ["assilah","asilah"]),
 "Al Hoceïma": (35.2517, -3.9372, "Tanger-Tétouan-Al Hoceïma", ["al hoceima","hoceima"]),
 "Chefchaouen": (35.1688, -5.2636, "Tanger-Tétouan-Al Hoceïma", ["chefchaouen"]),
 "Ouezzane": (34.7968, -5.5786, "Tanger-Tétouan-Al Hoceïma", ["ouezzane"]),
 "Fès": (34.0181, -5.0078, "Fès-Meknès", ["fes","fez"]),
 "Meknès": (33.8935, -5.5473, "Fès-Meknès", ["meknes"]),
 "Ifrane": (33.5228, -5.1100, "Fès-Meknès", ["ifrane"]),
 "Sefrou": (33.8305, -4.8353, "Fès-Meknès", ["sefrou"]),
 "Taza": (34.2100, -4.0100, "Fès-Meknès", ["taza"]),
 "Tissa": (34.2833, -4.6667, "Fès-Meknès", ["tissa"]),
 "Boulemane": (33.3622, -4.7303, "Fès-Meknès", ["boulemane"]),
 "Azrou": (33.4342, -5.2213, "Fès-Meknès", ["azrou"]),
 "Oujda": (34.6814, -1.9086, "Oriental", ["oujda"]),
 "Nador": (35.1681, -2.9335, "Oriental", ["nador"]),
 "Berkane": (34.9200, -2.3200, "Oriental", ["berkane"]),
 "Guercif": (34.2257, -3.3536, "Oriental", ["guercif"]),
 "Béni Mellal": (32.3373, -6.3498, "Béni Mellal-Khénifra", ["beni mellal"]),
 "Khouribga": (32.8811, -6.9063, "Béni Mellal-Khénifra", ["khouribga"]),
 "Khénifra": (32.9394, -5.6675, "Béni Mellal-Khénifra", ["khenifra"]),
 "Ouarzazate": (30.9189, -6.8934, "Drâa-Tafilalet", ["ouarzazate"]),
 "Errachidia": (31.9314, -4.4249, "Drâa-Tafilalet", ["errachidia"]),
 "Midelt": (32.6852, -4.7451, "Drâa-Tafilalet", ["midelt"]),
 "Zagora": (30.3324, -5.8384, "Drâa-Tafilalet", ["zagora"]),
 "Guelmim": (28.9870, -10.0574, "Guelmim-Oued Noun", ["guelmim"]),
 "Sidi Ifni": (29.3797, -10.1730, "Guelmim-Oued Noun", ["sidi ifni"]),
 "Tan-Tan": (28.4380, -11.1030, "Guelmim-Oued Noun", ["tan tan","tantan"]),
 "Assa": (28.6086, -9.4269, "Guelmim-Oued Noun", ["assa"]),
 "Laâyoune": (27.1253, -13.1625, "Laâyoune-Sakia El Hamra", ["laayoune"]),
 "Dakhla": (23.6848, -15.9580, "Dakhla-Oued Ed-Dahab", ["dakhla"]),
}
# index alias -> ville, alias longs d'abord (pour "el jadida" avant "jadida", "sala al jadida" avant "jadida")
_ALIASES = sorted(((a, v) for v, (_, _, _, al) in VILLES.items() for a in al), key=lambda x: -len(x[0]))
_ALIAS_RE = [(re.compile(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])"), v) for a, v in _ALIASES]
# alias courts/ambigus qu'on n'accepte PAS dans du texte libre (description), seulement dans un champ ville
AMBIGUS_TEXTE = {"assa", "sale", "casa", "safi", "taza", "fes"}

def trouver_ville(texte, champ_ville=False):
    if texte is None or (isinstance(texte, float)):
        return None
    t = norm(str(texte).replace("-", " "))
    for rx, v in _ALIAS_RE:
        m = rx.search(t)
        if m and (champ_ville or m.group(0) not in AMBIGUS_TEXTE):
            return v
    return None

# ---------- Compétences : vocabulaire canonique = celui des CV synthétiques + alias ----------
COMPETENCES_ALIAS = {
 ".NET": [r"\.net", r"dotnet", r"asp\.net"], "C#": [r"c#", r"c sharp"], "C++": [r"c\+\+"],
 "Node.js": [r"node\.?js", r"nodejs"], "Vue.js": [r"vue\.?js", r"vuejs"], "Next.js": [r"next\.?js"],
 "React": [r"react(?:\.?js)?(?! native)"], "React Native": [r"react native"], "Angular": [r"angular(?:js)?"],
 "JavaScript": [r"javascript", r"\bjs\b"], "TypeScript": [r"typescript"], "Spring Boot": [r"spring ?boot"],
 "Spring": [r"spring(?! ?boot)"], "API REST": [r"api ?rest", r"restful", r"rest api"],
 "scikit-learn": [r"scikit[- ]?learn", r"sklearn"], "Machine Learning": [r"machine learning", r"apprentissage automatique"],
 "Deep Learning": [r"deep learning", r"apprentissage profond"], "LLM": [r"\bllms?\b", r"ia generative", r"genai", r"generative ai"],
 "NLP": [r"\bnlp\b", r"traitement du langage"], "Computer Vision": [r"computer vision", r"vision par ordinateur"],
 "CI/CD": [r"ci/?cd"], "Gestion de projet": [r"gestion de projets?", r"project management"],
 "Support technique": [r"support technique", r"helpdesk", r"help desk", r"support it"],
 "Test automatisation": [r"tests? automatis", r"test automation", r"automatisation des tests"],
 "Sécurité réseau": [r"securite reseau", r"network security"], "Cybersécurité": [r"cyber ?securite", r"cybersecurity", r"securite informatique", r"securite des si"],
 "Routage": [r"routage", r"routing"], "LAN/WAN": [r"lan/wan", r"\blan\b", r"\bwan\b"], "TCP/IP": [r"tcp/?ip"],
 "Data Visualisation": [r"data ?vi[sz]", r"visualisation de donnees", r"dataviz"], "Power BI": [r"power ?bi"],
 "Big Data": [r"big ?data"], "Data Warehouse": [r"data ?warehouse", r"entrepot de donnees"], "ETL": [r"\betl\b"],
 "Google Cloud": [r"google cloud", r"\bgcp\b"], "AWS": [r"\baws\b", r"amazon web services"], "Azure": [r"azure(?! devops)"],
 "Azure DevOps": [r"azure devops"], "GitLab CI": [r"gitlab"], "GitHub Actions": [r"github actions"],
 "Windows Server": [r"windows server"], "Active Directory": [r"active directory"], "SQL Server": [r"sql server", r"mssql"],
 "PL/SQL": [r"pl/?sql"], "SQL": [r"\bsql\b"], "MySQL": [r"mysql"], "PostgreSQL": [r"postgre(?:sql|s)"],
 "SAP FI/CO": [r"sap fi"], "SAP MM": [r"sap mm"], "SAP SD": [r"sap sd"], "SAP": [r"\bsap\b"],
 "SIG": [r"\bsig\b", r"\bgis\b", r"systemes? d.information geographique"], "Télédétection": [r"teledetection", r"remote sensing"],
 "Google Earth Engine": [r"earth engine"], "ELK Stack": [r"\belk\b", r"elasticsearch", r"kibana"],
 "Microsoft 365": [r"office 365", r"microsoft 365", r"\bm365\b"], "Virtualisation": [r"virtualisation", r"virtualization"],
 "Tailwind CSS": [r"tailwind"], "Wi-Fi": [r"wi-?fi"], "ISO 27001": [r"iso ?27001"], "R": [r"\blangage r\b", r"\br studio\b", r"\brstudio\b"],
 "Go": [r"\bgolang\b"], "Analyse fonctionnelle": [r"analyse fonctionnelle", r"business analys"],
 "Statistiques": [r"statistiques?", r"statistics"], "Odoo": [r"odoo"], "Dynamics 365": [r"dynamics 365", r"dynamics crm"],
 "Pentest": [r"pentest", r"test d.intrusion", r"penetration test"], "Kali Linux": [r"kali"], "MLOps": [r"mlops"], "DevSecOps": [r"devsecops"],
}
COMPETENCES_SIMPLES = ["ABAP","Airflow","Android","Ansible","ArcGIS","Bash","Bootstrap","CRM","CSS","Cartographie","Cisco","Confluence",
 "Cucumber","Cypress","Dart","Databricks","Django","Docker","ERP","Entity Framework","Excel","Express","FastAPI","Figma","Firewall",
 "Flask","Flutter","GDAL","GeoServer","Git","Grafana","GraphQL","HTML","Hadoop","Helm","Hibernate","Hyper-V","IAM","ISTQB","ITIL",
 "JMeter","JUnit","Java","Jenkins","Jira","Kafka","Kanban","Keras","Kotlin","Kubernetes","Laravel","Leaflet","Linux","MS Project",
 "Maven","Merise","Microservices","MongoDB","Nagios","NestJS","Nginx","NumPy","OWASP","OpenLayers","OpenShift","Oracle","PHP","Pandas",
 "PostGIS","Postman","PowerShell","Prometheus","PyTorch","Python","QGIS","RabbitMQ","Redis","Redux","SIEM","SOC","SQLite","Sage",
 "Salesforce","Sass","Sauvegarde","Scala","Scrum","Agile","Selenium","ServiceNow","Snowflake","Spark","Splunk","Swift","SwiftUI",
 "Switching","Symfony","Tableau","Talend","TensorFlow","Terraform","UML","VMware","VPN","VoIP","WordPress","Zabbix","dbt","iOS","jQuery",
 "Golang","DNS","DHCP","Looker","Serverless","Wireshark","Nessus","Burp Suite","SCCM","Power Apps","Qlik","SAS","Matlab","C"]
# 'C' et 'Golang' traités à part (ambigus)
_SKILL_RX = []
for k, pats in COMPETENCES_ALIAS.items():
    _SKILL_RX.append((k, re.compile("|".join(f"(?:{p})" for p in pats))))
for k in COMPETENCES_SIMPLES:
    if k in ("C", "Golang"): continue
    p = re.escape(norm(k))
    _SKILL_RX.append((k, re.compile(r"(?<![a-z0-9])" + p + r"(?![a-z0-9+#])")))
_SKILL_RX.append(("Go", re.compile(r"golang|\bgo lang\b|\(go\)|\bgo,|, go\b")))
_SKILL_RX.append(("C", re.compile(r"\blangage c\b|\bc/c\+\+|\bc, c\+\+")))
# alias des compétences déjà listées dans required_skills (orthographes différentes)
ALIAS_LISTE = {"support technique":"Support technique","routing":"Routage","scikit-learn":"scikit-learn","tests automatises":"Test automatisation",
 "gestion de projet":"Gestion de projet","securite reseau":"Sécurité réseau","analyse de donnees":"Data Visualisation",
 "visualisation de donnees":"Data Visualisation","administration systeme":"Linux","helpdesk":"Support technique",
 "traitement d images":"Computer Vision","gestion de parc":"Support technique","threat intelligence":"SOC","analyse de malware":"SOC","gps":"SIG"}

def extraire_competences(texte):
    t = norm(texte)
    t = " " + t + " "
    found = {k for k, rx in _SKILL_RX if rx.search(t)}
    if "Spring Boot" in found: found.add("Spring")
    return found

def competences_liste(cell):
    out = set()
    if cell is None or isinstance(cell, float): return out
    for x in re.split(r"[|,;]", str(cell).strip("[]")):
        x = x.strip(" '\"")
        if not x: continue
        n = norm(x)
        if n in ALIAS_LISTE: out.add(ALIAS_LISTE[n]); continue
        hit = extraire_competences(x)
        out |= hit if hit else set()
    return out

# ---------- Secteurs : taxonomie des CV ----------
SECTEURS = ["developpement_logiciel","data_ia","cloud_devops","cybersecurite","reseaux_systemes","bases_de_donnees",
            "qualite_test","sig_geomatique","erp_si","gestion_projet_it"]
REGLES_SECTEUR = [  # (secteur, regex sur titre normalisé) — ordre = priorité
 ("sig_geomatique", r"\bsig\b|\bgis\b|geomati|cartograph|teledetection|topograph"),
 ("cybersecurite", r"cyber|securite|\bsoc\b|pentest|devsecops|\brssi\b|grc|security|iam\b"),
 ("qualite_test", r"\bqa\b|testeur|\btest|qualite logiciel|recette|automaticien de test|quality assurance"),
 ("bases_de_donnees", r"\bdba\b|base(?:s)? de donnees|database|administrateur oracle|administrateur sql"),
 ("data_ia", r"data|donnees|\bia\b|\bai\b|machine learning|\bml\b|deep learning|\bbi\b|business intelligence|power bi|analytics|nlp|llm|intelligence artificielle|statistic|big ?data"),
 ("erp_si", r"\bsap\b|\berp\b|odoo|oracle (?:ebs|fusion)|dynamics|salesforce|\bcrm\b|sage|consultant fonctionnel|abap|\bmoa\b|systemes? d.information"),
 ("cloud_devops", r"devops|cloud|\bsre\b|kubernetes|platform engineer|infrastructure as code|mlops|aws|azure|gcp"),
 ("reseaux_systemes", r"reseau|network|systeme|system admin|sysadmin|administrateur|infrastructure|telecom|support|helpdesk|help desk|technicien informati|informaticien|poste de travail|parc informatique|\bvoip\b"),
 ("gestion_projet_it", r"chef de projet|project manager|product owner|scrum master|\bpmo\b|product manager|directeur (?:si|it|technique)|\bcto\b|\bdsi\b|responsable (?:it|si|informatique)|it manager"),
 ("developpement_logiciel", r"develop|programm|software|logiciel|full ?stack|front|back ?end|mobile|android|\bios\b|web|java|python|php|\.net|react|angular|ingenieur etude|integrateur|engineer"),
]
REGLES_SECTEUR = [(s, re.compile(p)) for s, p in REGLES_SECTEUR]

REPLI_SECTEUR = [("gestion_projet_it", re.compile(r"head of|manager|responsable|\blead\b|strateg|director|directeur|consultant")),
                 ("reseaux_systemes", re.compile(r"\bit\b|informati|\bsi\b|technicien|operations"))]

def secteur_titre(titre):
    t = norm(titre)
    for s, rx in REGLES_SECTEUR + REPLI_SECTEUR:
        if rx.search(t): return s
    return None

# ---------- Filtre "offre tech" ----------
TECH_TITRE = re.compile(r"develop|programm|software|logiciel|full ?stack|front ?end|back ?end|devops|cloud|data|donnees|\bia\b|\bai\b|"
  r"machine learning|\bml\b|cyber|securite (?:informatique|des si|si|it|reseau)|reseau informatique|reseaux|network|"
  r"informati|\bit\b|\bsi\b|\bdsi\b|\bsap\b|\berp\b|odoo|salesforce|\bqa\b|testeur|\bsig\b|\bgis\b|geomati|teledetection|"
  r"\bweb\b|(?<!auto)mobile|android|\bios\b|java|python|php|\.net|react|angular|node|\bbi\b|business intelligence|analytics|"
  r"administrateur (?:systeme|reseau|base|sql|oracle)|systemes? et reseaux|sysadmin|system administrator|\blinux\b|\bdba\b|helpdesk|help desk|support (?:it|technique|informatique|n[12])|"
  r"\bsre\b|\bamoa\b|\bmoa\b|kubernetes|openshift|scrum master|product owner|\bux\b|\bui\b|\bcrm\b|abap|telecom|embarqu|embedded|\biot\b|blockchain|digital|numerique|"
  r"big ?data|\betl\b|\bllm\b|nlp|intelligence artificielle|ingenieur etudes? et developpement|technicien (?:informatique|reseau|systeme)|"
  # « engineer » seul est trop large (mechanical, quality, process…) : on exige un qualificatif informatique
  r"(?:software|data|dataops|devops|mlops|cloud|multicloud|ml|ai|ia|machine learning|qa|test automation|automation solutions|security|network|"
  r"site reliability|platform|backend|back-end|frontend|front-end|full ?-?stack|mobile|android|ios|it|systems?|infrastructure|support|sre|"
  r"forward deployed|automation test|solutions?|presales|integration|database|bi|analytics|llm|genai|python|java|\.net|c\+\+) engineer|"
  r"architecte (?:solution|logiciel|si|cloud|technique|data|it)")
NON_TECH_TITRE = re.compile(r"commercial|vente|vendeur|televendeur|teleconseill|conseill(?:er|ere) client|comptab|enseignant|professeur|"
  r"infirmi|medecin|pharmac|chauffeur|cariste|magasin|logisti|livreur|caissier|cuisin|serveur|hotel|receptionn|juridique|avocat|"
  r"\brh\b|ressources humaines|recrut|audit(?:eur)? (?:legal|financier)|marketing digital|community manager|social media|"
  r"talent acquisition|staffing|business develop|sales manager|account (?:executive|manager)|genie civil|travaux|chantier|btp|electricien|mecanicien|soudeur|maintenance industrielle|agent|operateur de production|"
  r"assistant(?:e)? (?:de direction|administratif)|achats?|acheteur|credit|banque|assurance|charge de clientele|call center|centre d.appel|"
  r"formation it|formation (?:certifiante|en)|recrute \d+ profils|campagne de recrutement|"
  # faux positifs relevés à l'audit v2 (ex. « Développeur d'affaires à l'international » noté 70 pour un CV front-end)
  r"(?:developpeur|charge|ingenieur|responsable|apporteur)s? d.affaires|business developer|developpement (?:commercial|des ventes|international|immobilier)|strategie et developpement|"
  r"property|immobili|reseaux sociaux|automobile|concession|mecani|mechanical|manufacturing|\bqse\b|\bhse\b|"
  r"lighting|chassis|wire harness|process engineering|chemical|professor|postdoc|research associate|"
  r"geolog|topograph|eau potable|assainissement|electricite|\bcfo\b|\bcfa\b|collector|televente|hotesse|clientele|pricer|"
  r"administrat(?:eur|rice|ion) des ventes|operateurs? de production")
MULTI = re.compile(r"\d+ (?:offres|profils|postes|opportunites)|embauche|renforce ses equipes|campagne")
# NB: "digital"/"numerique" seuls sont faibles → exigent ≥2 compétences tech
FAIBLE_TECH = re.compile(r"digital|numerique|\bux\b|telecom")

def est_tech(titre, n_competences, secteur_src):
    t = norm(titre)
    tech = bool(TECH_TITRE.search(t))
    non = bool(NON_TECH_TITRE.search(t))
    if tech and not non:
        if FAIBLE_TECH.search(t) and not TECH_TITRE.search(FAIBLE_TECH.sub("", t)):
            return n_competences >= 2, "titre_faible+competences"
        return True, "titre"
    if tech and non:
        return n_competences >= 3, ("titre_mixte+competences" if n_competences >= 3 else "non_tech")
    if not non and secteur_src in SECTEURS and n_competences >= 2 and not MULTI.search(t):
        return True, "secteur_source+competences"
    if not non and n_competences >= 3 and not MULTI.search(t):
        return True, "competences"
    return False, "non_tech"

# villes où une offre tech issue d'un agrégateur est peu plausible -> à vérifier (hypothèse H-VILLE)
POLES = {"Casablanca","Rabat","Salé","Témara","Tamesna","Skhirat","Kénitra","Mohammedia","Bouskoura","Nouaceur","Berrechid","Settat",
 "El Jadida","Tanger","Tétouan","Fès","Meknès","Ifrane","Marrakech","Benguerir","Agadir","Oujda","Nador","Béni Mellal","Khouribga",
 "Safi","Laâyoune","Dakhla","Inezgane"}

# ---------- Ville déduite quand aucun lieu n'est écrit (v2) ----------
# Alias courts ambigus (« casa », « fes », « sale »…) acceptés dans le texte libre seulement après une préposition de lieu.
VILLE_CONTEXTE = re.compile(r"(?:\ba|\bau|\bsur|\bbasee? a|\bsituee? a|\blieu ?:?|\blocalisation ?:?|\bville ?:?|\bsite de|\bregion de)\s+"
                            r"(casa|fes|sale|safi|taza)\b")
_COURT = {"casa": "Casablanca", "fes": "Fès", "sale": "Salé", "safi": "Safi", "taza": "Taza"}

def ville_contexte(texte):
    if not isinstance(texte, str):
        return None
    m = VILLE_CONTEXTE.search(norm(texte.replace("-", " ")))
    return _COURT[m.group(1)] if m else None

# Hypothèse H-SIEGE : organisations à siège unique et connu au Maroc. Si l'offre ne cite aucun lieu, on la place au siège.
# Les groupes multi-sites (ALTEN, CGI, Capgemini, Orange…) et les cabinets de placement (Novancy, GEC, RED TIC…), dont les
# missions sont chez le client, parfois à l'étranger, sont volontairement absents.
SIEGES = [(re.compile(p), v) for p, v in [
    (r"bank al.?maghrib|banque centrale du maroc", "Rabat"), (r"\bribatis\b", "Rabat"), (r"\bsorec\b", "Rabat"),
    (r"barid al.?maghrib|poste maroc", "Rabat"), (r"\bacaps\b|controle des assurances", "Rabat"), (r"\bamee\b|efficacite energetique", "Rabat"),
    (r"\bonp\b|office national des peches", "Casablanca"), (r"conseil superieur de l.education", "Rabat"), (r"al amana", "Rabat"),
    (r"federation royale marocaine de football", "Salé"), (r"\bportnet\b", "Casablanca"), (r"\binwi\b", "Casablanca"),
    (r"\bocp\b", "Casablanca"), (r"\bofppt\b", "Casablanca"), (r"\banapec\b", "Casablanca"), (r"marsa maroc", "Casablanca"),
    (r"societe generale", "Casablanca"), (r"banque centrale populaire", "Casablanca"), (r"axa assurance maroc", "Casablanca"),
    (r"label.?vie", "Rabat"), (r"\bcdg\b|caisse de depot", "Rabat"),
]]

def ville_siege(entreprise, description=None):
    """Siège de l'employeur, d'après le champ entreprise puis le début de la description (« X recrute… »)."""
    for txt in (entreprise, (description or "")[:200] if isinstance(description, str) else None):
        if not isinstance(txt, str) or not txt.strip():
            continue
        t = norm(txt)
        for rx, v in SIEGES:
            if rx.search(t):
                return v
    return None
