"""Orchestrateur : scraping multi-sources -> nettoyage -> selection de N offres -> data/processed."""
import argparse, glob, json, logging
import pandas as pd
from . import config
from .base import RAW_COLUMNS
from .clean import clean, select_balanced
from .http_utils import Fetcher
from .scrape_dreamjob import DreamjobScraper
from .scrape_emploi_ma import EmploiMaScraper
from .scrape_interactjob import InteractJobScraper
from .scrape_jawb import JawbScraper
from .scrape_rekrute import RekruteScraper

SCRAPERS = {"rekrute": RekruteScraper, "emploi_ma": EmploiMaScraper, "jawb": JawbScraper,
            "dreamjob": DreamjobScraper, "interactjob": InteractJobScraper}


def main():
    ap = argparse.ArgumentParser(description="Collecte et nettoyage des offres tech (sujet 4)")
    ap.add_argument("--sources", default="rekrute,jawb,dreamjob,interactjob")
    ap.add_argument("--target", type=int, default=100, help="nombre d'offres finales")
    ap.add_argument("--raw-per-source", type=int, default=80, help="offres brutes max par source (le nettoyage en retire une partie)")
    ap.add_argument("--max-pages", type=int, default=5)
    ap.add_argument("--skip-scrape", action="store_true", help="ne pas scraper, nettoyer data/raw/*.csv existants")
    ap.add_argument("--offline", action="store_true", help="utiliser uniquement le cache HTML (data/raw/html)")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    if not args.skip_scrape:
        f = Fetcher(offline=args.offline)
        for key in args.sources.split(","):
            rows = SCRAPERS[key.strip()](f).run(config.SEARCH_QUERIES, args.max_pages, args.raw_per_source)
            pd.DataFrame(rows, columns=RAW_COLUMNS).to_csv(config.RAW_DIR / f"raw_{key.strip()}.csv", index=False, encoding="utf-8-sig")

    files = sorted(glob.glob(str(config.RAW_DIR / "*.csv")))
    raw = pd.concat([pd.read_csv(p, encoding="utf-8-sig") for p in files], ignore_index=True)
    cleaned, stats = clean(raw)
    final = select_balanced(cleaned, args.target)
    stats.update(raw_files=[p.split("/")[-1] for p in files], selected=len(final),
                 by_source=final["source"].value_counts().to_dict(), by_city=final["city"].value_counts().head(10).to_dict(),
                 pct_with_skills=round(float((final["n_skills"] > 0).mean() * 100), 1) if len(final) else 0,
                 pct_geocoded=round(float(final["lat"].notna().mean() * 100), 1) if len(final) else 0)
    cleaned.to_csv(config.PROCESSED_DIR / "offres_tech_clean_all.csv", index=False, encoding="utf-8-sig")
    final.to_csv(config.PROCESSED_DIR / "offres_tech_100.csv", index=False, encoding="utf-8-sig")
    (config.PROCESSED_DIR / "quality_report.json").write_text(json.dumps(stats, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(stats, indent=2, ensure_ascii=False, default=str))
    if len(final) < args.target:
        print(f"\n⚠ Seulement {len(final)}/{args.target} offres : augmentez --raw-per-source/--max-pages ou ajoutez des sources.")


if __name__ == "__main__":
    main()
