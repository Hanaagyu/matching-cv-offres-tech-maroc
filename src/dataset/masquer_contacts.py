"""Masque les e-mails et numéros de téléphone écrits dans les textes des offres.

    python src/dataset/masquer_contacts.py "data/raw/offers_mergedANA HANAA.csv"

Chaque offre est conservée : seul le contact est remplacé par [email] ou [téléphone]. Le fichier est réécrit sur place.
La colonne text_norm, où la ponctuation a déjà disparu (« nom site ma »), est traitée à partir des contacts trouvés dans
la description. À lancer sur le fichier brut après toute nouvelle collecte, avant build_dataset.py. Relancer le script ne
change plus rien.
"""
import re
import sys

import pandas as pd

COLONNES = ["job_title", "company", "description", "required_skills", "optional_skills", "city", "text_norm"]
# adresse complète, ou coupée en fin de description (« nom@gm ») ; « Data@Scale » n'est pas une adresse
RX_EMAIL = re.compile(r"[\w.+-]+\s?@\s?[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}|[\w.+-]+@[a-z][\w-]*")
# numéros marocains (0X, +212, 00212, X = 5 à 8), sauf si le début est une date (05/10/2023), et numéros internationaux en « + »
# d'au moins 9 chiffres (« +25 000 » est un effectif)
RX_TEL = re.compile(
    r"(?<![\w+])(?!\d{2}[\s./-]\d{2}[\s./-](?:19|20)\d{2}\b)(?:(?:\+|00)\s?212[\s.-]?(?:\(0\)|0)?|212[\s.-]?|0)[\s.-]?[5-8](?:[\s./-]?\d){8}(?!\d)"
    r"|(?<![\w+])(?=\+(?:\D{0,2}\d){9})\+\d{1,3}(?:[\s.-]?\(?\d{1,4}\)?){2,5}(?!\d)")


def masquer(texte):
    """Texte sans e-mail ni téléphone ; les valeurs manquantes sont rendues telles quelles."""
    if not isinstance(texte, str):
        return texte
    return RX_TEL.sub("[téléphone]", RX_EMAIL.sub("[email]", texte))


def masquer_norme(texte_norme, texte_source):
    """Masque dans un texte sans ponctuation les contacts repérés dans le texte d'origine."""
    if not isinstance(texte_norme, str) or not isinstance(texte_source, str):
        return masquer(texte_norme)
    for rx, jeton in ((RX_EMAIL, "[email]"), (RX_TEL, "[téléphone]")):
        for contact in rx.findall(texte_source):
            mots = [re.escape(m) for m in re.findall(r"[^\W_]+", contact.lower())]
            texte_norme = re.sub(r"(?<!\w)" + r"[\W_]+".join(mots) + r"(?!\w)", jeton, texte_norme, flags=re.I)
    return masquer(texte_norme)


def masquer_table(df):
    df = df.copy()
    if "text_norm" in df:
        df["text_norm"] = [masquer_norme(n, d) for n, d in zip(df["text_norm"], df["description"])]
    for c in COLONNES:
        if c in df:
            df[c] = df[c].map(masquer)
    return df


if __name__ == "__main__":
    chemin = sys.argv[1]
    avant = pd.read_csv(chemin, dtype=str, encoding="utf-8-sig", low_memory=False, keep_default_na=False)
    apres = masquer_table(avant)
    n = int((avant != apres).any(axis=1).sum())
    if n:
        apres.to_csv(chemin, index=False, encoding="utf-8-sig")
    print(f"{chemin} : {n} offres modifiées sur {len(apres)}")
