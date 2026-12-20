#!/usr/bin/env python3
"""
Veille quotidienne des offres d'emploi ReliefWeb dans les pays francophones.

Principe : on ne republie PAS le texte des annonces. Chaque offre devient une
fiche courte (intitulé, organisation, lieu, type, niveau, date limite) avec un
lien vers l'annonce officielle, et la source ReliefWeb est toujours citée.

Usage :
    python veille_reliefweb.py                 # interroge l'API ReliefWeb
    python veille_reliefweb.py --demo          # utilise les données d'exemple
    python veille_reliefweb.py --sortie site   # dossier de sortie (défaut : site)

Sorties : site/index.html, site/offres.json, site/flux.xml (RSS)
Dépendances : aucune (bibliothèque standard Python 3.9+).
"""

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

API = "https://api.reliefweb.int/v2/jobs"
ICI = Path(__file__).resolve().parent
LOT = 1000  # nombre maximal d'offres par requête

CHAMPS = [
    "title", "url", "url_alias", "source.name", "source.shortname",
    "country.name", "country.iso3", "city.name", "date.created",
    "date.closing", "type.name", "experience.name",
    "career_categories.name", "theme.name", "body",
]

# Noms ReliefWeb (anglais) -> code ISO3 et nom français, pour le mode instantané.
NOMS_PAYS = {
    "Benin": ("ben", "Bénin"), "Burundi": ("bdi", "Burundi"), "Cameroon": ("cmr", "Cameroun"),
    "Central African Republic": ("caf", "République centrafricaine"), "Chad": ("tcd", "Tchad"),
    "Comoros": ("com", "Comores"), "Congo": ("cog", "Congo"),
    "Democratic Republic of the Congo": ("cod", "RD Congo"), "Côte d'Ivoire": ("civ", "Côte d'Ivoire"),
    "Djibouti": ("dji", "Djibouti"), "Equatorial Guinea": ("gnq", "Guinée équatoriale"),
    "Gabon": ("gab", "Gabon"), "Guinea": ("gin", "Guinée"), "Haiti": ("hti", "Haïti"),
    "Madagascar": ("mdg", "Madagascar"), "Rwanda": ("rwa", "Rwanda"), "Senegal": ("sen", "Sénégal"),
    "Seychelles": ("syc", "Seychelles"), "Togo": ("tgo", "Togo"), "Vanuatu": ("vut", "Vanuatu"),
    "Belgium": ("bel", "Belgique"), "Switzerland": ("che", "Suisse"), "France": ("fra", "France"),
    "Luxembourg": ("lux", "Luxembourg"), "Monaco": ("mco", "Monaco"), "Canada": ("can", "Canada"),
    "Mali": ("mli", "Mali"), "Burkina Faso": ("bfa", "Burkina Faso"), "Niger": ("ner", "Niger"),
    "Mauritania": ("mrt", "Mauritanie"), "Morocco": ("mar", "Maroc"), "Algeria": ("dza", "Algérie"),
    "Tunisia": ("tun", "Tunisie"), "Lebanon": ("lbn", "Liban"),
    "New Caledonia (France)": ("ncl", "Nouvelle-Calédonie (France)"),
    "French Polynesia (France)": ("pyf", "Polynésie française"),
    # Autres pays : traduction du nom uniquement
    "United States of America": ("usa", "États-Unis"), "Kenya": ("ken", "Kenya"),
    "Syrian Arab Republic": ("syr", "Syrie"), "Ukraine": ("ukr", "Ukraine"), "Sudan": ("sdn", "Soudan"),
    "Philippines": ("phl", "Philippines"), "Venezuela (Bolivarian Republic of)": ("ven", "Venezuela"),
    "South Sudan": ("ssd", "Soudan du Sud"), "Afghanistan": ("afg", "Afghanistan"),
    "Nigeria": ("nga", "Nigeria"), "Yemen": ("yem", "Yémen"), "Greece": ("grc", "Grèce"),
    "occupied Palestinian territory": ("pse", "Territoire palestinien occupé"),
    "Jordan": ("jor", "Jordanie"), "Ethiopia": ("eth", "Éthiopie"), "Fiji": ("fji", "Fidji"),
    "United Kingdom of Great Britain and Northern Ireland": ("gbr", "Royaume-Uni"),
    "Colombia": ("col", "Colombie"), "Pakistan": ("pak", "Pakistan"), "Bangladesh": ("bgd", "Bangladesh"),
    "Somalia": ("som", "Somalie"), "Uganda": ("uga", "Ouganda"), "Peru": ("per", "Pérou"),
    "Netherlands": ("nld", "Pays-Bas"), "Germany": ("deu", "Allemagne"), "Myanmar": ("mmr", "Myanmar"),
    "Sierra Leone": ("sle", "Sierra Leone"), "Egypt": ("egy", "Égypte"), "Cambodia": ("khm", "Cambodge"),
    "Mozambique": ("moz", "Mozambique"), "Zambia": ("zmb", "Zambie"), "Honduras": ("hnd", "Honduras"),
    "El Salvador": ("slv", "El Salvador"), "Libya": ("lby", "Libye"), "Liberia": ("lbr", "Libéria"),
    "Norway": ("nor", "Norvège"), "Brazil": ("bra", "Brésil"), "Indonesia": ("idn", "Indonésie"),
    "Mexico": ("mex", "Mexique"), "Thailand": ("tha", "Thaïlande"), "Malawi": ("mwi", "Malawi"),
    "Spain": ("esp", "Espagne"), "India": ("ind", "Inde"), "Nepal": ("npl", "Népal"),
    "Italy": ("ita", "Italie"), "Iraq": ("irq", "Irak"), "Türkiye": ("tur", "Turquie"),
    "Poland": ("pol", "Pologne"), "Zimbabwe": ("zwe", "Zimbabwe"), "Angola": ("ago", "Angola"),
    "Armenia": ("arm", "Arménie"), "Sweden": ("swe", "Suède"),
    "United Republic of Tanzania": ("tza", "Tanzanie"), "United Arab Emirates": ("are", "Émirats arabes unis"),
    "Dominican Republic": ("dom", "République dominicaine"), "Solomon Islands": ("slb", "Îles Salomon"),
    "Papua New Guinea": ("png", "Papouasie-Nouvelle-Guinée"), "Marshall Islands": ("mhl", "Îles Marshall"),
    "Occupied Territories": ("pse", "Territoire palestinien occupé"), "Turkey": ("tur", "Turquie"),
    "England": ("gbr", "Royaume-Uni"), "Austria": ("aut", "Autriche"), "Japan": ("jpn", "Japon"),
    "China": ("chn", "Chine"), "Chile": ("chl", "Chili"), "South Africa": ("zaf", "Afrique du Sud"),
    "Western Sahara": ("esh", "Sahara occidental"), "Sudan (Chad)": ("tcd", "Tchad"),
    "Panama City": ("pan", "Panama"), "Viet Nam": ("vnm", "Viet Nam"), "Denmark": ("dnk", "Danemark"),
    "Cabo Verde": ("cpv", "Cabo Verde"), "Guinea-Bissau": ("gnb", "Guinée-Bissau"),
    "Iran (Islamic Republic of)": ("irn", "Iran"), "Russian Federation": ("rus", "Russie"),
    "Republic of Korea": ("kor", "République de Corée"), "Ghana": ("gha", "Ghana"),
    "Gambia": ("gmb", "Gambie"), "Eritrea": ("eri", "Érythrée"), "Qatar": ("qat", "Qatar"),
    "Mauritius": ("mus", "Maurice"), "Sao Tome and Principe": ("stp", "Sao Tomé-et-Principe"),
}

# Sigles des entités du Secrétariat les plus fréquentes sur UN Careers.
SIGLES_UN = {
    "United Nations Environment Programme": "UNEP",
    "Office of the High Commissioner for Human Rights": "HCDH",
    "United Nations Organization Stabilization Mission in the Democratic Republic of Congo": "MONUSCO",
    "Department of Operational Support": "DOS",
    "Economic Commission for Latin America and the Caribbean": "CEPALC",
    "United Nations Office on Drugs and Crime": "ONUDC",
    "Resident Coordinator System": "RCS",
    "United Nations Human Settlements Programme": "ONU-Habitat",
    "United Nations Office for Disaster Risk Reduction": "UNDRR",
    "International Trade Centre": "ITC",
    "United Nations Conference on Trade and Development": "CNUCED",
    "Economic Commission for Africa": "CEA",
    "Department of Global Communications": "DGC",
    "Department of Peace Operations": "DPO",
    "Office for the Coordination of Humanitarian Affairs": "OCHA",
    "Economic and Social Commission for Asia and the Pacific": "CESAP",
    "Department of Economic and Social Affairs": "DESA",
    "Economic and Social Commission for Western Asia": "CESAO",
    "Economic Commission for Europe": "CEE-ONU",
    "Convention to Combat Desertification": "UNCCD",
    "Office of Legal Affairs": "OLA",
    "United Nations Office at Geneva": "ONUG",
    "Organisation de l'aviation civile internationale": "OACI",
    "United Nations Logistic Base": "UNLB",
    "International Court of Justice": "CIJ",
    "Office of Internal Oversight Services": "BSCI",
    "United Nations Office at Vienna": "ONUV",
    "Department of Political and Peacebuilding Affairs": "DPPA",
    "Department of Safety and Security": "DSS",
    "Office of Counter-Terrorism": "UNOCT",
    "United Nations Multidimensional Integrated Stabilization Mission in the Central African Republic": "MINUSCA",
    "United Nations Office at Nairobi": "ONUN",
}

# Lieux UN Careers absents de la liste officielle des lieux d'affectation.
LIEUX_UN = {
    "hqamman": "Jordan", "fojordan": "Jordan", "fowestbank": "occupied Palestinian territory",
    "tulkarem": "occupied Palestinian territory", "jenin": "occupied Palestinian territory",
    "fogaza": "occupied Palestinian territory", "fosyria": "Syrian Arab Republic",
    "folebanon": "Lebanon", "sidon": "Lebanon", "portauprincelocal": "Haiti",
    "dnipro": "Ukraine", "tripolilibya": "Libya", "gibraltar": "United Kingdom of Great Britain and Northern Ireland",
}

# Indices de français dans l'intitulé, ou d'exigence du français dans l'annonce.
# Le texte de l'annonce sert uniquement à poser une étiquette ; il n'est pas publié.
MOTS_TITRE_FR = re.compile(
    r"(\b(chargée?|responsable|coordinat(eur|rice)|assistante|conseill(er|ère)|stagiaire|"
    r"chef(fe)? d[e']|appui|suivi|gestionnaire|directeur|directrice|superviseur|"
    r"animat(eur|rice)|logisticien(ne)?|référent|juriste|comptable|chauffeur|infirmi(er|ère)|"
    r"des|du|et|pour|en|la|le|les)\b|\b[HF]/[FH]\b|[éèêàùç])",
    re.IGNORECASE,
)
TRADUCTIONS = {
    "Job": "Emploi", "Consultancy": "Consultance", "Internship": "Stage",
    "Volunteer Opportunity": "Volontariat",
    "0-2 years": "0 à 2 ans", "3-4 years": "3 à 4 ans",
    "5-9 years": "5 à 9 ans", "10+ years": "10 ans et plus",
}

# Titres en espagnol ou portugais, à ne pas confondre avec le français.
MOTS_TITRE_ES = re.compile(r"\b(y|del|las|puesto|para|coordinador|especialista|oficial|técnico|apoyo|salud|gerente|asistente)\b", re.IGNORECASE)

EXIGENCE_FR = re.compile(
    r"(fluen\w* in french|french (is )?(required|essential|mandatory)|"
    r"maîtrise (parfaite )?du français|français (courant|obligatoire|exigé)|"
    r"excellent\w* (command|knowledge) of french)",
    re.IGNORECASE,
)


# --------------------------------------------------------------------------
# Collecte
# --------------------------------------------------------------------------

def requete_api(appname, iso3, decalage):
    corps = {
        "filter": {
            "operator": "AND",
            "conditions": [
                {"field": "country.iso3", "value": iso3, "operator": "OR"},
                {"field": "status", "value": "published"},
            ],
        },
        "fields": {"include": CHAMPS},
        "sort": ["date.created:desc"],
        "limit": LOT,
        "offset": decalage,
    }
    url = f"{API}?appname={urllib.parse.quote(appname)}"
    req = urllib.request.Request(
        url,
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    for essai in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as rep:
                return json.load(rep)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit(
                    f"Accès refusé par ReliefWeb ({e.code}). Vérifiez que l'appname "
                    f"« {appname} » a bien été approuvé."
                )
            if essai == 2:
                raise
        except urllib.error.URLError:
            if essai == 2:
                raise
        time.sleep(5 * (essai + 1))


def collecter(appname, iso3):
    offres, decalage = [], 0
    while True:
        rep = requete_api(appname, iso3, decalage)
        lot = rep.get("data", [])
        offres.extend(lot)
        total = rep.get("totalCount", 0)
        decalage += len(lot)
        if not lot or decalage >= total:
            break
    return offres


# --------------------------------------------------------------------------
# Mise en forme des fiches
# --------------------------------------------------------------------------

def noms(valeur, cle="name"):
    if not valeur:
        return []
    if isinstance(valeur, dict):
        valeur = [valeur]
    return [v.get(cle) for v in valeur if v.get(cle)]


def lire_date(texte):
    if not texte:
        return None
    return datetime.fromisoformat(texte.replace("Z", "+00:00"))


def en_fiche(brut, pays_fr, maintenant, delai_sans_date):
    f = brut.get("fields", brut)
    cree = lire_date(f.get("date", {}).get("created"))
    limite = lire_date(f.get("date", {}).get("closing"))

    # Offres expirées : on les écarte.
    if limite and limite + timedelta(days=1) <= maintenant:
        return None
    if not limite and cree and cree < maintenant - timedelta(days=delai_sans_date):
        return None

    pays = [
        pays_fr.get(c.get("iso3", "").lower(), c.get("name"))
        for c in (f.get("country") or [])
        if c.get("iso3", "").lower() in pays_fr
    ]
    if not pays:
        return None

    titre = (f.get("title") or "").strip()
    corps = f.get("body") or ""
    etiquettes = []
    if MOTS_TITRE_FR.search(titre) and not MOTS_TITRE_ES.search(titre):
        etiquettes.append("Annonce en français")
    if EXIGENCE_FR.search(corps):
        etiquettes.append("Français exigé")

    sources = f.get("source") or []
    org = sources[0] if sources else {}

    return {
        "id": brut.get("id") or f.get("id"),
        "titre": titre,
        "organisation": org.get("name", "Organisation non précisée"),
        "sigle": org.get("shortname", ""),
        "pays": pays,
        "villes": noms(f.get("city")),
        "type": ", ".join(TRADUCTIONS.get(n, n) for n in noms(f.get("type"))),
        "niveau": ", ".join(TRADUCTIONS.get(n, n) for n in noms(f.get("experience"))),
        "domaines": noms(f.get("career_categories")),
        "themes": noms(f.get("theme")),
        "publiee": cree.date().isoformat() if cree else None,
        "date_limite": limite.date().isoformat() if limite else None,
        "lien": f.get("url_alias") or f.get("url"),
        "etiquettes": etiquettes,
        "francophone": True,
        "source": "ReliefWeb",
    }


def fiches_instantane(chemin, pays_fr, maintenant):
    """Lit un instantané de reliefweb.int/jobs (relevé dans le navigateur) et en fait des fiches.

    Toutes les offres sont gardées ; le champ « francophone » permet de filtrer sur le site.
    Limite : la liste publique n'affiche que le premier pays de chaque offre.
    """
    d = json.loads(Path(chemin).read_text(encoding="utf-8"))
    fiches = []
    for j in d["offres"]:
        limite = lire_date(j.get("limite"))
        if limite and limite + timedelta(days=1) <= maintenant:
            continue
        pays, francophone = [], False
        for p in j.get("pays", []):
            nom_en = html.unescape(p.get("nom") or p.get("court") or "")
            iso, nom_fr = NOMS_PAYS.get(nom_en, ("", nom_en))
            pays.append(nom_fr)
            francophone = francophone or iso in pays_fr or iso in ("ncl", "pyf")
        titre = html.unescape(j.get("titre") or "")
        orgs = j.get("orgs") or [{}]
        cree = lire_date(j.get("publiee"))
        fiches.append({
            "id": j["id"],
            "titre": titre,
            "organisation": html.unescape(orgs[0].get("nom") or orgs[0].get("sigle") or "Organisation non précisée"),
            "sigle": html.unescape(orgs[0].get("sigle", "")),
            "pays": pays or ["Lieu non précisé ou à distance"],
            "villes": [],
            "type": "",
            "niveau": "",
            "domaines": [],
            "themes": [],
            "publiee": cree.date().isoformat() if cree else None,
            "date_limite": limite.date().isoformat() if limite else None,
            "lien": j.get("lien"),
            "etiquettes": ["Annonce en français"] if MOTS_TITRE_FR.search(titre) and not MOTS_TITRE_ES.search(titre) else [],
            "francophone": francophone,
            "source": "ReliefWeb",
        })
    return fiches


def fiches_uncareers(chemin, pays_fr, maintenant):
    """Lit un relevé de careers.un.org (API publique du site) et en fait des fiches."""
    d = json.loads(Path(chemin).read_text(encoding="utf-8"))
    norm = lambda t: re.sub(r"[^a-z]", "", (t or "").lower())
    lieux_pays = {norm(k): v for k, v in d.get("dsMap", {}).items() if v not in ("-", "ALL")}
    fiches = []
    for o in d["offres"]:
        limite = lire_date(o.get("fin"))
        if limite and limite + timedelta(days=1) <= maintenant:
            continue
        pays, villes, francophone = [], [], False
        for lieu in o.get("lieux") or []:
            nom_en = lieux_pays.get(norm(lieu)) or LIEUX_UN.get(norm(lieu))
            if lieu.upper() not in ("OTHER", "HOME BASED", "HOME-BASED"):
                villes.append(lieu.title() if lieu.isupper() else lieu)
            if not nom_en:
                continue
            iso, nom_fr = NOMS_PAYS.get(nom_en, ("", nom_en))
            if nom_fr not in pays:
                pays.append(nom_fr)
            francophone = francophone or iso in pays_fr
        titre = html.unescape(o.get("titre") or "").strip()
        dept = o.get("dept") or "Nations Unies"
        sigle = re.search(r"\(([A-Z]{2,})\)\s*$", dept)
        cree = lire_date(o.get("debut"))
        fiches.append({
            "id": f"un-{o['id']}",
            "titre": titre,
            "organisation": dept,
            "sigle": SIGLES_UN.get(dept) or (sigle.group(1) if sigle else "ONU"),
            "pays": pays or ["Lieu non précisé ou à distance"],
            "villes": [v for v in villes if v not in pays],
            "type": o.get("type") or "",
            "niveau": o.get("niveau") or "",
            "domaines": [o["famille"]] if o.get("famille") else [],
            "themes": [],
            "publiee": cree.date().isoformat() if cree else None,
            "date_limite": limite.date().isoformat() if limite else None,
            "lien": f"https://careers.un.org/jobSearchDescription/{o['id']}?language=en",
            "etiquettes": ["Annonce en français"] if MOTS_TITRE_FR.search(titre) and not MOTS_TITRE_ES.search(titre) else [],
            "francophone": francophone,
            "source": "UN Careers",
        })
    return fiches


# --------------------------------------------------------------------------
# Exports
# --------------------------------------------------------------------------

def ecrire_json(fiches, chemin, maintenant):
    chemin.write_text(
        json.dumps(
            {"mise_a_jour": maintenant.isoformat(), "source": "ReliefWeb (OCHA)",
             "nombre": len(fiches), "offres": fiches},
            ensure_ascii=False, indent=2,
        ),
        encoding="utf-8",
    )


def ecrire_rss(fiches, chemin, conf, maintenant):
    e = html.escape
    items = []
    for f in fiches[:200]:
        lieu = ", ".join(f["villes"] + f["pays"])
        desc = f"{f['organisation']} | {lieu}"
        if f["date_limite"]:
            desc += f" | Date limite : {f['date_limite']}"
        date = datetime.fromisoformat(f["publiee"]).replace(tzinfo=timezone.utc) if f["publiee"] else maintenant
        items.append(
            f"<item><title>{e(f['titre'])}</title><link>{e(f['lien'])}</link>"
            f"<guid isPermaLink=\"false\">reliefweb-{f['id']}</guid>"
            f"<pubDate>{format_datetime(date)}</pubDate>"
            f"<description>{e(desc)}</description></item>"
        )
    chemin.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
        f"<title>{e(conf['titre'])}</title><link>{e(conf['url'])}</link>"
        f"<description>{e(conf['sous_titre'])}</description><language>fr</language>"
        f"<lastBuildDate>{format_datetime(maintenant)}</lastBuildDate>"
        + "".join(items) + "</channel></rss>\n",
        encoding="utf-8",
    )


def ecrire_html(fiches, chemin, conf, maintenant, demo, instantane=False):
    gabarit = (ICI / "gabarit.html").read_text(encoding="utf-8")
    donnees = json.dumps(fiches, ensure_ascii=False).replace("</", "<\\/")
    bandeau = (
        '<div class="demo">Aperçu de démonstration : les offres ci-dessous sont '
        "des exemples fictifs. La version réelle affichera les offres ReliefWeb du jour.</div>"
        if demo else (
            f'<div class="demo">Mise à jour du {maintenant.strftime("%d/%m/%Y")} : {len(fiches)} offres actives '
            f'({len({f["organisation"] for f in fiches})} organisations, sources : ReliefWeb, UN Careers et {len({f["source"] for f in fiches if str(f.get("source","")).startswith("site de")})} sites d’agences et de banques de développement). '
            f"Par défaut, seuls les pays francophones sont affichés ; décochez le filtre pour tout voir.</div>"
            if instantane else "")
    )
    page = (
        gabarit.replace("{{TITRE}}", html.escape(conf["titre"]))
        .replace("{{SOUS_TITRE}}", html.escape(conf["sous_titre"]))
        .replace(" Signalez toute annonce suspecte à {{CONTACT}}.",
                 f" Signalez toute annonce suspecte à {html.escape(conf['contact'])}." if conf.get("contact") else "")
        .replace("{{MAJ}}", maintenant.strftime("%d/%m/%Y à %H:%M UTC"))
        .replace("{{AUJOURDHUI}}", maintenant.date().isoformat())
        .replace("{{BANDEAU_DEMO}}", bandeau)
        .replace("{{DONNEES}}", donnees)
    )
    chemin.write_text(page, encoding="utf-8")


# --------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--demo", action="store_true", help="utiliser exemple_reliefweb.json au lieu de l'API")
    p.add_argument("--instantane", nargs="+", help="relevés JSON : reliefweb.int/jobs et/ou careers.un.org")
    p.add_argument("--sortie", default="site", help="dossier de sortie")
    p.add_argument("--config", default=str(ICI / "config.json"))
    args = p.parse_args()

    conf = json.loads(Path(args.config).read_text(encoding="utf-8"))
    pays_fr = {}
    for groupe in conf["pays"].values():
        pays_fr.update({k.lower(): v for k, v in groupe.items()})

    maintenant = datetime.now(timezone.utc)

    if args.instantane:
        brut, fiches = [], []
        for chemin in args.instantane:
            d = json.loads(Path(chemin).read_text(encoding="utf-8"))
            brut += d["offres"]
            if "dsMap" in d:
                fiches += fiches_uncareers(chemin, pays_fr, maintenant)
            elif "sigle" in d:
                from agences import fiches_agence  # nécessite pycountry et python-dateutil
                fiches += fiches_agence(chemin, pays_fr, maintenant, MOTS_TITRE_FR, MOTS_TITRE_ES)
            else:
                fiches += fiches_instantane(chemin, pays_fr, maintenant)
    elif args.demo:
        brut = json.loads((ICI / "exemple_reliefweb.json").read_text(encoding="utf-8"))["data"]
    else:
        if conf["appname"].startswith("REMPLACER"):
            sys.exit("Renseignez votre appname ReliefWeb approuvé dans config.json.")
        brut = collecter(conf["appname"], sorted(pays_fr))

    if not args.instantane:
        vus, fiches = set(), []
        for b in brut:
            f = en_fiche(b, pays_fr, maintenant, conf["fiches_sans_date_limite_jours"])
            if f and f["id"] not in vus:
                vus.add(f["id"])
                fiches.append(f)

    # Une même offre peut figurer sur plusieurs sources : on garde celle du site
    # de l'organisation, puis UN Careers, puis ReliefWeb.
    rang = lambda f: 0 if str(f.get("source", "")).startswith("site de") else 1 if f.get("source") == "UN Careers" else 2
    norm = lambda t: re.sub(r"[^a-z0-9]", "", (t or "").lower())
    retenues = {}
    for f in sorted(fiches, key=rang):
        cle = (norm(f["titre"])[:60], f["date_limite"], f["pays"][0] if f["pays"] else "")
        if cle not in retenues:
            retenues[cle] = f
    doublons = len(fiches) - len(retenues)
    fiches = list(retenues.values())
    if doublons:
        print(f"{doublons} doublons entre sources retirés")

    # Les offres qui ferment bientôt d'abord, puis les plus récentes.
    fiches.sort(key=lambda f: f["publiee"] or "", reverse=True)
    fiches.sort(key=lambda f: f["date_limite"] or "9999-12-31")

    sortie = Path(args.sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    ecrire_json(fiches, sortie / "offres.json", maintenant)
    ecrire_rss(fiches, sortie / "flux.xml", conf["site"], maintenant)
    if conf["site"].get("domaine"):
        (sortie / "CNAME").write_text(conf["site"]["domaine"].strip() + "\n", encoding="utf-8")
    ecrire_html(fiches, sortie / "index.html", conf["site"], maintenant, args.demo, bool(args.instantane))

    print(f"{len(brut)} offres reçues, {len(fiches)} fiches actives publiées dans {sortie}/")


if __name__ == "__main__":
    main()
