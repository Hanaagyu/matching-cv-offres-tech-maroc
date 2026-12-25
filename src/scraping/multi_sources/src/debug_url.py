"""Diagnostic : python -m src.debug_url <url>  -> affiche les champs extraits d'UNE page (utile si un site change)."""
import sys, json
from .http_utils import Fetcher
from .pipeline import SCRAPERS

url = sys.argv[1]
key = "rekrute" if "rekrute" in url else "emploi_ma" if "emploi.ma" in url else "jawb"
f = Fetcher()
html = f.get(url)
print("HTML recupere :", bool(html), len(html or ""))
if html:
    rec = SCRAPERS[key](f).parse_detail(html, url)
    rec["description"] = (rec.get("description") or "")[:300] + " ..."
    print(json.dumps(rec, indent=2, ensure_ascii=False))
