#!/usr/bin/env python3
"""
Collecte automatique de toutes les sources avec un navigateur sans interface
(Playwright + Chromium). Exécute les collecteurs de collecteurs.js sur la page
de chaque portail, comme un visiteur, et enregistre un fichier JSON par source
dans le dossier donnees/.

Usage :  python collecter.py [--seulement pam,hcr] [--dossier donnees]
Dépendances : pip install playwright && python -m playwright install chromium
"""

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

ICI = Path(__file__).resolve().parent

# code, page à ouvrir, appel JavaScript, attente après chargement (secondes)
SOURCES = [
    ("reliefweb", "https://reliefweb.int/jobs", "rwCollect()", 2),
    ("uncareers", "https://careers.un.org/jobopening?language=en", "unCollect()", 3),
    ("pam", "https://wd3.myworkdaysite.com/recruiting/wfp/job_openings",
     "wdCollect('wfp','job_openings','Programme alimentaire mondial','PAM','pam')", 3),
    ("hcr", "https://unhcr.wd3.myworkdayjobs.com/External",
     "wdCollect('unhcr','External','Haut-Commissariat des Nations Unies pour les réfugiés','HCR','hcr')", 3),
    ("pnud", "https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/jobs",
     "orCollect('CX_1','Programme des Nations Unies pour le développement','PNUD','pnud')", 3),
    ("unfpa", "https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_2003/jobs",
     "orCollect('CX_2003','Fonds des Nations Unies pour la population','UNFPA','unfpa')", 3),
    ("onufemmes", "https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/jobs",
     "orCollect('CX_1001','ONU Femmes','ONU Femmes','onufemmes')", 3),
    ("oaci", "https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_3001/jobs",
     "orCollect('CX_3001',\"Organisation de l'aviation civile internationale\",'OACI','oaci')", 3),
    ("omm", "https://estm.fa.em2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_5001/jobs",
     "orCollect('CX_5001','Organisation météorologique mondiale','OMM','omm')", 3),
    ("oim", "https://fa-evlj-saasfaprod1.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1001/jobs",
     "orCollect('CX_1001','Organisation internationale pour les migrations','OIM','oim')", 3),
    ("unicef", "https://jobs.unicef.org/jobs/search", "unicefCollect()", 2),
    ("fao", "https://jobs.fao.org/careersection/fao_external/jobsearch.ftl?lang=en",
     "taleoCollect(\"Organisation des Nations Unies pour l'alimentation et l'agriculture\",'FAO','fao')", 3),
    ("oms", "https://careers.who.int/careersection/ex/jobsearch.ftl?lang=en",
     "taleoCollect('Organisation mondiale de la Santé','OMS','oms')", 3),
    ("oit", "https://jobs.ilo.org/search/?q=&locale=fr_FR",
     "sfApiCollect('Organisation internationale du Travail','OIT','oit',['en_GB','fr_FR','es_ES'])", 3),
    ("unesco", "https://careers.unesco.org/search/?q=&locale=fr_FR",
     "sfTableCollect(\"Organisation des Nations Unies pour l'éducation, la science et la culture\",'UNESCO','unesco','fr_FR')", 2),
    ("bid", "https://careers.isdb.org/search/?q=&locale=en_US", "bidCollect()", 3),
    ("unops", "https://careers.unops.org/careersmarketplace/SearchJobs", "unopsCollect()", 2),
    ("bm", "https://worldbankgroup.csod.com/ux/ats/careersite/1/home?c=worldbankgroup", "bmCollect()", 6),
    ("bad", "https://www.afdb.org/en/about-careers/current-vacancies", "badCollect()", 2),
    # Volontariat ONU, coopération européenne et bilatérale, paix et sécurité, Union africaine
    ("vnu", "https://app.unv.org/", "unvCollect()", 5),
    ("seae", "https://www.eeas.europa.eu/eeas/vacancies_en", "seaeCollect()", 2),
    ("expertisefrance", "https://expertise-france.gestmax.fr/search/list?lang=fr_FR",
     "gestmaxCollect('Expertise France','Expertise France','expertisefrance')", 2),
    ("enabel", "https://jobs.enabel.be/search/?q=&locale=fr_FR", "sfAutoCollect('Enabel','Enabel','enabel','fr_FR')", 2),
    ("cicr", "https://careers.icrc.org/search/?q=&locale=fr_FR",
     "sfAutoCollect('Comité international de la Croix-Rouge','CICR','cicr','fr_FR')", 3),
    ("ua", "https://jobs.au.int/search/?q=&locale=en_US", "sfAutoCollect('Union africaine','UA','ua','en_US')", 3),
]


def collecter(page, code, url, appel, attente, script):
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    try:
        page.wait_for_load_state("networkidle", timeout=20_000)
    except Exception:
        pass
    time.sleep(attente)
    page.evaluate("window.__sansTelechargement = true")
    page.evaluate(script)
    page.evaluate(f"(async () => {{ await {appel}; }})()")
    return page.evaluate("window.__resultat")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--dossier", default="donnees")
    p.add_argument("--seulement", help="codes séparés par des virgules")
    args = p.parse_args()

    dossier = Path(args.dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    script = (ICI / "collecteurs.js").read_text(encoding="utf-8")
    choix = set(args.seulement.split(",")) if args.seulement else None

    bilan = []
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(
            locale="fr-FR", timezone_id="Africa/Kinshasa",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 FRANCOjobs-veille"),
        )
        ctx.set_default_timeout(600_000)
        for code, url, appel, attente in SOURCES:
            if choix and code not in choix:
                continue
            debut = time.time()
            resultat, erreur = None, None
            for essai in range(2):
                page = ctx.new_page()
                try:
                    resultat = collecter(page, code, url, appel, attente, script)
                    if resultat and resultat.get("offres"):
                        break
                    erreur = "aucune offre"
                except Exception as e:  # une source en échec ne bloque pas les autres
                    erreur = str(e).splitlines()[0][:200]
                finally:
                    page.close()
            if resultat and resultat.get("offres"):
                (dossier / f"src-{code}.json").write_text(json.dumps(resultat, ensure_ascii=False), encoding="utf-8")
                n = len(resultat["offres"])
                bilan.append((code, "ok", n))
                print(f"[ok]     {code:10} {n:5} offres  ({time.time() - debut:.0f} s)", flush=True)
            else:
                bilan.append((code, "échec", erreur))
                print(f"[échec]  {code:10} {erreur}", flush=True)
        nav.close()

    (dossier / "bilan.json").write_text(json.dumps({
        "date": datetime.now(timezone.utc).isoformat(),
        "sources": [{"code": c, "statut": s, "detail": d} for c, s, d in bilan],
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    reussites = sum(1 for _, s, _ in bilan if s == "ok")
    print(f"{reussites}/{len(bilan)} sources collectées")
    if reussites == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
