"""
Lecture des relevés d'offres des agences (portails Workday, Oracle, Taleo,
SuccessFactors, etc.) et conversion en fiches.

Chaque relevé est un fichier JSON : {"source", "sigle", "offres": [...]}.
Une offre contient au minimum : id, titre, lien ; et selon les portails :
lieux (textes), pays (noms), iso2 (codes pays), debut, fin, type, niveau.

Dépendances : pycountry, python-dateutil.
"""

import gettext
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pycountry
from dateutil import parser as dparser

_FR = gettext.translation("iso3166-1", pycountry.LOCALES_DIR, languages=["fr"])

# Noms courts privilégiés pour l'affichage (cohérents avec le reste du site).
NOMS_COURTS = {
    "cod": "RD Congo", "cog": "Congo", "caf": "République centrafricaine", "civ": "Côte d'Ivoire",
    "usa": "États-Unis", "gbr": "Royaume-Uni", "pse": "Territoire palestinien occupé",
    "syr": "Syrie", "irn": "Iran", "rus": "Russie", "kor": "République de Corée",
    "tza": "Tanzanie", "ven": "Venezuela", "bol": "Bolivie", "lao": "Laos", "vnm": "Viet Nam",
    "mda": "Moldavie", "prk": "Corée du Nord", "fsm": "Micronésie", "tur": "Turquie",
    "nld": "Pays-Bas", "mkd": "Macédoine du Nord", "cze": "Tchéquie",
    "ncl": "Nouvelle-Calédonie (France)", "pyf": "Polynésie française",
}

# Noms ou graphies que pycountry ne reconnaît pas tels quels.
ALIAS = {
    "drc": "cod", "dr congo": "cod", "congo dr": "cod", "rdc": "cod",
    "congo, republique democratique du": "cod", "republique democratique du congo": "cod",
    "democratic republic of congo": "cod", "congo, the democratic republic of the": "cod",
    "state of palestine": "pse", "state of palestine (sop)": "pse", "etat de palestine": "pse",
    "cisjordanie et gaza": "pse", "occupied palestinian territory": "pse", "palestine": "pse",
    "occupied territories": "pse", "east jerusalem": "pse", "gaza": "pse", "west bank": "pse",
    "utd.arab.emir.": "are", "uae": "are", "usa": "usa", "united states": "usa", "us": "usa",
    "uk": "gbr", "england": "gbr", "turkiye": "tur", "türkiye": "tur", "laos": "lao",
    "soudan du sud": "ssd", "south sudan": "ssd", "cote d'ivoire": "civ", "ivory coast": "civ",
    "cape verde": "cpv", "cabo verde": "cpv", "swaziland": "swz", "eswatini": "swz",
    "kosovo": "xkx", "micronesia": "fsm", "tanzanie": "tza", "tanzania": "tza",
    "peru, the republic of": "per", "ecuador, the republic of": "ecu",
    "niger, the republic of the": "ner", "laos, the people's dem. re": "lao",
    "bolivia": "bol", "iran": "irn", "syria": "syr", "russia": "rus", "vietnam": "vnm",
    "korea": "kor", "south korea": "kor", "north korea": "prk", "moldova": "mda",
    "venezuela": "ven", "czech republic": "cze", "macedonia": "mkd",
    "new caledonia": "ncl", "nouvelle-caledonie": "ncl", "jordanie": "jor",
    "congo brazzaville": "cog", "democratic republic of the congo": "cod", "republic of the congo": "cog",
    "central african republic": "caf", "syrian arab republic": "syr", "congo kinshasa": "cod", "drcongo": "cod", "rd du congo": "cod",
    "global deployment option": None,
}

# Villes fréquentes pour les portails qui n'indiquent que la ville (UNOPS…).
VILLES = {
    "abidjan": "civ", "dakar": "sen", "yaounde": "cmr", "douala": "cmr", "kinshasa": "cod",
    "goma": "cod", "bukavu": "cod", "bunia": "cod", "lubumbashi": "cod", "bangui": "caf",
    "ndjamena": "tcd", "n'djamena": "tcd", "niamey": "ner", "bamako": "mli",
    "ouagadougou": "bfa", "conakry": "gin", "lome": "tgo", "cotonou": "ben", "libreville": "gab",
    "brazzaville": "cog", "bujumbura": "bdi", "kigali": "rwa", "antananarivo": "mdg",
    "port-au-prince": "hti", "nouakchott": "mrt", "tunis": "tun", "rabat": "mar", "alger": "dza",
    "algiers": "dza", "beirut": "lbn", "beyrouth": "lbn", "geneva": "che", "geneve": "che",
    "genève": "che", "paris": "fra", "brussels": "bel", "bruxelles": "bel", "montreal": "can",
    "new york": "usa", "washington": "usa", "nairobi": "ken", "addis ababa": "eth",
    "bogota": "col", "curitiba": "bra", "brasilia": "bra", "lagos": "nga", "abuja": "nga",
    "mogadishu": "som", "amman": "jor", "tegucigalpa": "hnd", "bonn": "deu", "copenhagen": "dnk",
    "panama city": "pan", "mexico city": "mex", "kabul": "afg", "medellin": "col",
    "bangkok": "tha", "harare": "zwe", "termez": "uzb", "islamabad": "pak", "yangon": "mmr",
    "nuku'alofa": "ton", "juba": "ssd", "guatemala city": "gtm", "khartoum": "sdn",
    "dhaka": "bgd", "santiago": "chl", "banjul": "gmb", "maputo": "moz", "vienna": "aut",
    "valencia": "esp", "erbil": "irq", "blantyre": "mwi", "lilongwe": "mwi", "brindisi": "ita",
    "rome": "ita", "jeddah": "sau", "chennai": "ind", "accra": "gha", "pretoria": "zaf",
    "cairo": "egy", "dar es salaam": "tza", "sofia": "bgr", "colombo": "lka", "hanoi": "vnm",
    "london": "gbr", "madrid": "esp", "praia": "cpv", "buenos aires": "arg",
}

MOIS_FR = {"janv": "jan", "févr": "feb", "fevr": "feb", "mars": "mar", "avr": "apr", "mai": "may",
           "juin": "jun", "juil": "jul", "août": "aug", "aout": "aug", "sept": "sep",
           "oct": "oct", "nov": "nov", "déc": "dec", "dec": "dec"}


def _sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def _cle(t):
    return re.sub(r"\s+", " ", _sans_accents((t or "").lower().strip(" .,"))).replace("’", "'")


# Index nom de pays (anglais et français, normalisés) -> ISO3 en minuscules.
_INDEX = {}
for _c in pycountry.countries:
    iso3 = _c.alpha_3.lower()
    for _n in {_c.name, getattr(_c, "common_name", None), getattr(_c, "official_name", None),
               _FR.gettext(_c.name)}:
        if _n:
            _INDEX[_cle(_n)] = iso3
for _k, _v in ALIAS.items():
    _INDEX[_cle(_k)] = _v


def nom_fr(iso3):
    if iso3 in NOMS_COURTS:
        return NOMS_COURTS[iso3]
    c = pycountry.countries.get(alpha_3=iso3.upper())
    return _FR.gettext(c.name) if c else iso3.upper()


def iso_depuis_texte(texte):
    """Trouve le pays dans un texte de lieu : 'Gabon-Libreville', 'Yaoundé, Cameroun'…"""
    texte = texte or ""
    t = _cle(texte)
    if not t or t in ("home based", "home-based", "various locations", "dans le monde entier", "other"):
        return None
    if t in _INDEX:
        return _INDEX[t]
    morceaux = [m.strip() for m in re.split(r",|\s-\s|-(?=[A-Z])|\(|\)", texte) if m.strip()]
    for m in morceaux + [texte.split("-")[0]]:
        k = _cle(m)
        if k in _INDEX:
            return _INDEX[k]
        if k in VILLES:
            return VILLES[k]
    # Ville seule, ou ville suivie de précisions
    for ville, iso in VILLES.items():
        if t.startswith(ville):
            return iso
    return None


def iso_par_mots(texte):
    """Dernier recours : cherche un nom de pays présent comme mot dans un texte libre."""
    t = " " + re.sub(r"[^a-z' ]", " ", _cle(texte)) + " "
    for k in sorted((k for k in _INDEX if _INDEX[k] and len(k) >= 4), key=len, reverse=True):
        if f" {k} " in t:
            return _INDEX[k]
    return None


def lire_date_libre(texte):
    if not texte:
        return None
    t = str(texte).strip()
    t = re.split(r"\s+-\s+|,\s*\d{1,2}:\d{2}", t)[0].strip()  # retire l'heure
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", t)
    try:
        if re.match(r"^\d{4}-\d{2}-\d{2}", t):
            return datetime.fromisoformat(t[:10]).date()
        if m:
            return None  # ambigu : traité par l'appelant (jour/mois ou mois/jour)
        tl = t.lower().replace(".", "")
        for fr, en in MOIS_FR.items():
            tl = re.sub(rf"\b{fr}\w*", en, tl)
        return dparser.parse(tl, dayfirst=True).date()
    except (ValueError, OverflowError):
        return None


def date_jjmm(texte, mois_en_premier=False):
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})", str(texte or "").strip())
    if not m:
        return lire_date_libre(texte)
    a, b, an = int(m.group(1)), int(m.group(2)), int(m.group(3))
    j, mo = (b, a) if mois_en_premier else (a, b)
    try:
        return datetime(an, mo, j).date()
    except ValueError:
        return None


# Portails dont la colonne « date » de la liste est la date de publication, pas la limite.
SANS_DATE_LIMITE = {"OMS"}
# Portails dont les dates jj/mm sont en fait au format américain mm/jj.
DATES_US = {"BM", "VNU"}
# Portails dont le lieu est souvent un nom de mission ou un titre : recherche du pays mot à mot.
RECHERCHE_MOTS = {"SEAE"}


def fiches_agence(chemin, pays_fr, maintenant, regex_fr, regex_es):
    d = json.loads(Path(chemin).read_text(encoding="utf-8"))
    sigle, source = d.get("sigle", ""), d.get("source", "")
    us = sigle in DATES_US
    aujourd_hui = maintenant.date()
    fiches = []
    for o in d["offres"]:
        debut = date_jjmm(o.get("debut"), us)
        fin = date_jjmm(o.get("fin"), us)
        if sigle in SANS_DATE_LIMITE and fin and not debut:
            debut, fin = fin, None
        if fin and fin < aujourd_hui:
            continue
        if not fin and debut and debut < aujourd_hui - timedelta(days=45):
            continue

        isos = []
        for code in o.get("iso2") or []:
            c = pycountry.countries.get(alpha_2=str(code).upper())
            if c:
                isos.append(c.alpha_3.lower())
        for nom in o.get("pays") or []:
            iso = iso_depuis_texte(nom)
            if iso:
                isos.append(iso)
        if not isos:
            for lieu in o.get("lieux") or []:
                iso = iso_depuis_texte(lieu)
                if iso:
                    isos.append(iso)
        if not isos and sigle in RECHERCHE_MOTS:
            for indice in (o.get("lieux") or []) + (o.get("indices") or []):
                iso = iso_depuis_texte(indice) or iso_par_mots(indice)
                if iso:
                    isos.append(iso)
                    break
        isos = list(dict.fromkeys(isos))
        pays = [nom_fr(i) for i in isos]

        villes = []
        for lieu in o.get("lieux") or []:
            if not lieu:
                continue
            v = re.split(r",|-(?=[A-Z])", lieu)
            ville = (v[-1] if lieu.count("-") == 1 and "," not in lieu else v[0]).strip()
            if ville and _cle(ville) not in _INDEX and ville not in villes and ville.lower() not in ("home based", "home-based"):
                villes.append(ville)

        titre = (o.get("titre") or "").strip()
        fiches.append({
            "id": f"{sigle.lower()}-{o.get('id')}",
            "titre": titre,
            "organisation": source,
            "sigle": sigle,
            "pays": pays or ["Lieu non précisé ou à distance"],
            "villes": villes[:2],
            "type": o.get("type") or "",
            "niveau": o.get("niveau") or "",
            "domaines": [o["categorie"]] if o.get("categorie") else [],
            "themes": [],
            "publiee": debut.isoformat() if debut else None,
            "date_limite": fin.isoformat() if fin else None,
            "lien": o.get("lien"),
            "etiquettes": ["Annonce en français"] if regex_fr.search(titre) and not regex_es.search(titre) else [],
            "francophone": any(i in pays_fr or i in ("ncl", "pyf") for i in isos),
            "source": f"site de {sigle}",
        })
    return fiches
