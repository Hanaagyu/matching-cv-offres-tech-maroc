"""
Temps de trajet domicile du candidat -> lieu de l'offre (variable citée par le sujet n° 4).

Toutes les positions du projet sont au niveau de la ville (hypothèse H-GPS : une offre ou un CV est placé au
centre de sa ville). Une matrice ville-à-ville sur les 66 villes du référentiel suffit donc :

    python src/geo/trajet.py data/processed/referentiel_villes_maroc.csv data/processed/matrice_trajets_villes.csv

1. Le script interroge d'abord OSRM (serveur public router.project-osrm.org, profil voiture, réseau OpenStreetMap)
   pour obtenir la durée et la distance routières entre chaque paire de centres-villes.
2. Si OSRM est injoignable, il calcule une ESTIMATION DE REPLI, marquée « estimation » dans la colonne methode :
     T1. distance routière = 1,25 × distance à vol d'oiseau (coefficient de détour usuel pour un réseau
         interurbain ; à recalibrer sur les durées OSRM dès qu'elles sont disponibles) ;
     T2. vitesse moyenne porte à porte = 55 km/h jusqu'à 40 km de route (nationales, périurbain),
         90 km/h au-delà (autoroutes et nationales), plus 10 min d'accès (sortie de ville, stationnement).
Dans les deux cas :
     T3. trajet à l'intérieur d'une même ville = 20 min forfaitaires (aucune adresse précise n'est connue) ;
     T4. un point est rattaché à la ville du référentiel la plus proche s'il en est à moins de 10 km
         (les coordonnées des CV et des offres brutes sont à 0–5 km des centres du référentiel) ;
         sinon on applique directement la formule de repli entre les deux points ;
     T5. la durée est un trajet en voiture, hors embouteillages (OSRM ne modélise pas le trafic).
"""
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

OSRM_URL = "https://router.project-osrm.org/table/v1/driving/"
DETOUR = 1.25         # T1
V_COURT, V_LONG, SEUIL_KM, ACCES_MIN = 55.0, 90.0, 40.0, 10.0  # T2
INTRA_VILLE_MIN = 20.0  # T3
SNAP_KM = 10.0          # T4


def haversine(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def estimation_repli(d_vol_km):
    """Durée (min) et distance routière (km) estimées à partir de la distance à vol d'oiseau (T1, T2)."""
    d_route = DETOUR * np.asarray(d_vol_km, dtype=float)
    v = np.where(d_route <= SEUIL_KM, V_COURT, V_LONG)
    return ACCES_MIN + 60 * d_route / v, d_route


def _osrm_bloc(coords, src, dst, timeout=30):
    pts = ";".join(f"{lon:.5f},{lat:.5f}" for lat, lon in coords)
    url = (f"{OSRM_URL}{pts}?sources={';'.join(map(str, src))}&destinations={';'.join(map(str, dst))}"
           "&annotations=duration,distance")
    req = urllib.request.Request(url, headers={"User-Agent": "capstone-matching-cv-offres/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        js = json.load(r)
    if js.get("code") != "Ok":
        raise RuntimeError(js.get("message", js.get("code")))
    return np.array(js["durations"], float) / 60, np.array(js["distances"], float) / 1000


def matrice_osrm(lat, lon, bloc=25):
    """Matrice complète via OSRM, par blocs de sources (le serveur public limite la taille des requêtes)."""
    n = len(lat)
    dur, dist = np.full((n, n), np.nan), np.full((n, n), np.nan)
    for i in range(0, n, bloc):
        src = list(range(i, min(i + bloc, n)))
        for j in range(0, n, bloc):
            dst = list(range(j, min(j + bloc, n)))
            ids = src + [k for k in dst if k not in src]
            coords = [(lat[k], lon[k]) for k in ids]
            pos = {k: p for p, k in enumerate(ids)}
            d, m = _osrm_bloc(coords, [pos[k] for k in src], [pos[k] for k in dst])
            dur[np.ix_(src, dst)], dist[np.ix_(src, dst)] = d, m
    return dur, dist


def construire(ref_csv, out_csv):
    ref = pd.read_csv(ref_csv, encoding="utf-8-sig")
    lat, lon = ref.latitude.values, ref.longitude.values
    d_vol = haversine(lat[:, None], lon[:, None], lat[None], lon[None])
    try:
        dur, dist = matrice_osrm(lat, lon)
        methode = np.where(np.isnan(dur), "estimation", "osrm").astype(object)
        est_dur, est_dist = estimation_repli(d_vol)
        dur, dist = np.where(np.isnan(dur), est_dur, dur), np.where(np.isnan(dist), est_dist, dist)
        print("Durées OSRM obtenues :", int((methode == "osrm").sum()), "paires")
    except Exception as e:  # serveur injoignable -> repli entièrement estimé
        print("OSRM injoignable :", type(e).__name__, e, "-> estimation de repli (T1, T2)")
        dur, dist = estimation_repli(d_vol)
        methode = np.full(d_vol.shape, "estimation", dtype=object)
    np.fill_diagonal(dur, INTRA_VILLE_MIN)
    np.fill_diagonal(dist, 0.0)
    np.fill_diagonal(methode, "forfait_intra_ville")
    n = len(ref)
    out = pd.DataFrame({
        "ville_depart": np.repeat(ref.ville.values, n), "ville_arrivee": np.tile(ref.ville.values, n),
        "distance_vol_km": d_vol.ravel().round(1), "distance_route_km": dist.ravel().round(1),
        "duree_min": dur.ravel().round(1), "methode": methode.ravel(),
    })
    out.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print(f"{out_csv} : {n} villes, {len(out)} paires")
    print(out.methode.value_counts().to_string())


class Trajets:
    """Recherche vectorisée du temps de trajet entre des points (lat, lon) à partir de la matrice ville-à-ville."""

    def __init__(self, ref_csv, matrice_csv):
        ref = pd.read_csv(ref_csv, encoding="utf-8-sig")
        mat = pd.read_csv(matrice_csv, encoding="utf-8-sig")
        self.villes = ref.ville.tolist()
        self.lat, self.lon = ref.latitude.values, ref.longitude.values
        dur = mat.pivot(index="ville_depart", columns="ville_arrivee", values="duree_min")
        self.dur = dur.loc[self.villes, self.villes].values
        self.methode = mat.methode[mat.methode != "forfait_intra_ville"].mode().iat[0]

    def ville_proche(self, lat, lon):
        lat, lon = np.atleast_1d(np.asarray(lat, float)), np.atleast_1d(np.asarray(lon, float))
        d = haversine(lat[:, None], lon[:, None], self.lat[None], self.lon[None])
        idx = np.nanargmin(np.where(np.isnan(d), np.inf, d), axis=1)
        ok = d[np.arange(len(lat)), idx] <= SNAP_KM
        return np.where(ok & ~np.isnan(lat), idx, -1)

    def duree_min(self, lat1, lon1, lat2, lon2):
        """Durée en minutes ; NaN si une des positions est inconnue. Les entrées scalaires sont diffusées."""
        lat1, lon1, lat2, lon2 = np.broadcast_arrays(*(np.atleast_1d(np.asarray(x, float)) for x in (lat1, lon1, lat2, lon2)))
        i, j = self.ville_proche(lat1, lon1), self.ville_proche(lat2, lon2)
        ok = (i >= 0) & (j >= 0)
        out = estimation_repli(haversine(lat1, lon1, lat2, lon2))[0]  # T4 : points hors référentiel
        out[ok] = self.dur[i[ok], j[ok]]
        out[np.isnan(lat1) | np.isnan(lat2)] = np.nan
        return out


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    construire(sys.argv[1] if len(sys.argv) > 1 else root / "data/processed/referentiel_villes_maroc.csv",
               sys.argv[2] if len(sys.argv) > 2 else root / "data/processed/matrice_trajets_villes.csv")
