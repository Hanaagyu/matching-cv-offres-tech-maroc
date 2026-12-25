"""Configuration centrale du projet (sujet 4 : matching CV - offres tech)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
HTML_CACHE = RAW_DIR / "html"
PROCESSED_DIR = ROOT / "data" / "processed"

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36 EHTP-GIS-Capstone/1.0 (projet academique)"
)
DELAY_RANGE = (1.5, 3.5)   # pause aleatoire entre requetes (politesse)
TIMEOUT = 25
MAX_RETRIES = 3

# Mots-cles de recherche envoyes aux moteurs des sites (offres tech)
SEARCH_QUERIES = [
    "developpeur", "full stack", "data scientist", "data engineer", "data analyst",
    "devops", "ingenieur logiciel", "machine learning", "intelligence artificielle",
    "cybersecurite", "administrateur systemes reseaux", "SIG geomatique",
    "cloud", "business intelligence", "testeur QA",
]

# Taxonomie de competences (nom canonique -> variantes recherchees)
SKILLS = {
    "python": ["python"], "java": ["java"], "javascript": ["javascript", "js"],
    "typescript": ["typescript"], "react": ["react", "reactjs", "react.js"],
    "angular": ["angular"], "vue": ["vue", "vue.js", "vuejs"],
    "node.js": ["node.js", "nodejs", "node js"], "php": ["php"], "laravel": ["laravel"],
    "symfony": ["symfony"], "c#": ["c#"], ".net": [".net", "dotnet", "asp.net"],
    "c++": ["c++"], "golang": ["golang"], "kotlin": ["kotlin"], "swift": ["swift"],
    "flutter": ["flutter"], "spring boot": ["spring boot", "springboot", "spring"],
    "j2ee": ["j2ee", "java ee", "jee"], "django": ["django"], "flask": ["flask"],
    "fastapi": ["fastapi"], "sql": ["sql"], "postgresql": ["postgresql", "postgres"],
    "mysql": ["mysql"], "oracle": ["oracle"], "sql server": ["sql server", "sqlserver"],
    "mongodb": ["mongodb"], "redis": ["redis"], "elasticsearch": ["elasticsearch"],
    "docker": ["docker"], "kubernetes": ["kubernetes", "k8s"], "aws": ["aws"],
    "azure": ["azure"], "gcp": ["gcp", "google cloud"], "linux": ["linux"],
    "git": ["git", "gitlab", "github"], "ci/cd": ["ci/cd", "cicd", "jenkins"],
    "terraform": ["terraform"], "ansible": ["ansible"], "devops": ["devops"],
    "spark": ["spark", "pyspark"], "hadoop": ["hadoop"], "kafka": ["kafka"],
    "airflow": ["airflow"], "etl": ["etl"], "power bi": ["power bi", "powerbi"],
    "tableau": ["tableau"], "excel": ["excel"], "pandas": ["pandas"],
    "scikit-learn": ["scikit-learn", "sklearn"], "tensorflow": ["tensorflow"],
    "pytorch": ["pytorch"], "nlp": ["nlp", "traitement du langage"],
    "machine learning": ["machine learning", "apprentissage automatique"],
    "deep learning": ["deep learning"], "data science": ["data science"],
    "llm": ["llm", "ia generative", "ia générative", "genai"],
    "qgis": ["qgis"], "arcgis": ["arcgis"], "postgis": ["postgis"],
    "sig": ["sig", "gis", "geomatique", "géomatique"],
    "rest api": ["rest", "api rest", "restful", "api"], "microservices": ["microservices", "microservice"],
    "agile": ["agile"], "scrum": ["scrum"], "jira": ["jira"],
    "salesforce": ["salesforce"], "sap": ["sap"], "cybersecurite": ["cybersecurite", "cybersécurité", "securite informatique", "sécurité informatique"],
    "reseaux": ["reseaux", "réseaux", "cisco", "tcp/ip"], "html/css": ["html", "css"],
    "selenium": ["selenium"], "devsecops": ["devsecops"], "unix": ["unix"],
}

TECH_TITLE_PATTERNS = [
    r"d[eé]veloppeu(r|se)s?", r"d[eé]veloppement (web|mobile|logiciel|full|back|front|java|python|php|\.net|d.applications?)", r"\bdev\b", r"developer", r"programm", r"ing[eé]nieur (logiciel|etude|d[’']?[eé]tude|syst|r[eé]seau|cloud|data|devops|ia)",
    r"software", r"full ?stack", r"front ?end", r"back ?end", r"\bdata\b", r"devops", r"\bcloud\b",
    r"cyber", r"s[eé]curit[eé] (informatique|des syst)", r"r[eé]seaux? (informatique|t[eé]l[eé]com|et syst|& syst)", r"(ing[eé]nieur|technicien|admin\w*|architecte) r[eé]seaux?", r"administrateur (syst|r[eé]seau|base|bdd)",
    r"\bsig\b", r"g[eé]omatique", r"g[eé]omaticien", r"\bia\b", r"intelligence artificielle", r"machine learning",
    r"\bbi\b", r"business intelligence", r"testeur", r"\bqa\b", r"scrum master", r"product owner",
    r"chef de projet (it|informatique|digital|si)", r"informatique", r"\bit\b", r"support (it|informatique|technique)",
    r"technicien (informatique|r[eé]seau|support)", r"architecte (si|logiciel|cloud|solution)", r"\bsap\b", r"salesforce",
    r"prompt engineer", r"web ?master", r"int[eé]grateur", r"analyste (programmeur|data|fonctionnel|si)",
]
SPAM_PATTERNS = [r"diya pro", r"0 ?% commission", r"inscription gratuite", r"paiement cash", r"t[eé]l[eé]charge diya"]

# Coordonnees des villes marocaines (geocodage hors-ligne, sans API)
CITIES = {
    "casablanca": (33.5731, -7.5898), "rabat": (34.0209, -6.8416), "marrakech": (31.6295, -7.9811),
    "tanger": (35.7595, -5.8340), "fes": (34.0181, -5.0078), "agadir": (30.4278, -9.5981),
    "meknes": (33.8935, -5.5473), "oujda": (34.6867, -1.9114), "kenitra": (34.2610, -6.5802),
    "tetouan": (35.5785, -5.3684), "sale": (34.0531, -6.7985), "mohammedia": (33.6866, -7.3830),
    "el jadida": (33.2316, -8.5007), "nador": (35.1681, -2.9335), "beni mellal": (32.3373, -6.3498),
    "settat": (33.0011, -7.6166), "berrechid": (33.2655, -7.5875), "laayoune": (27.1253, -13.1625),
    "temara": (33.9287, -6.9068), "benslimane": (33.6161, -7.1219), "khouribga": (32.8811, -6.9063),
    "safi": (32.2994, -9.2372), "taza": (34.2100, -4.0100), "skhirat": (33.8525, -7.0306),
    "nouaceur": (33.3650, -7.5800), "bouskoura": (33.4489, -7.6483), "ouarzazate": (30.9189, -6.8934),
    "essaouira": (31.5085, -9.7595), "errachidia": (31.9314, -4.4244), "dakhla": (23.6848, -15.9580),
    "al hoceima": (35.2517, -3.9372), "larache": (35.1932, -6.1557), "sidi bennour": (32.6500, -8.4300),
    "el kelaa des sraghna": (32.0520, -7.4080), "azilal": (31.9600, -6.5700), "tamesna": (33.7800, -6.8200),
    "ain sebaa": (33.6100, -7.5300), "casanearshore": (33.5731, -7.5898),
}
CITY_ALIASES = {"casa": "casablanca", "tangier": "tanger", "marrakesh": "marrakech", "fez": "fes", "rabat sale": "rabat", "casanearshore": "casablanca", "sidi maarouf": "casablanca", "maarif": "casablanca", "ain sebaa": "casablanca", "technopolis": "rabat", "agdal": "rabat"}

CITY_DISPLAY = {"fes": "Fès", "meknes": "Meknès", "kenitra": "Kénitra", "tetouan": "Tétouan", "sale": "Salé",
                "temara": "Témara", "laayoune": "Laâyoune", "el kelaa des sraghna": "El Kelâa des Sraghna",
                "ain sebaa": "Aïn Sebaâ", "tanger": "Tanger", "beni mellal": "Béni Mellal"}

NON_TECH_TITLE_PATTERNS = [r"business d[eé]velopp", r"d[eé]veloppement (commercial|des ventes|business)", r"material planner", r"\bplanner\b",
                           r"\bpmo\b", r"qualifieur", r"commercial", r"acheteur", r"comptable", r"charg[eé]e? de recrutement", r"assistante?"]
