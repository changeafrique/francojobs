# Veille des emplois humanitaires en pays francophones

Chaque jour, ce programme interroge l'API ReliefWeb, retient les offres situées dans
les pays francophones et génère un site prêt à publier :

- `site/index.html` : la page publique, avec recherche et filtres (pays, organisation,
  type de contrat, français exigé, date limite proche) ;
- `site/offres.json` : les fiches au format JSON, réutilisables (WordPress, application, newsletter) ;
- `site/flux.xml` : un flux RSS, utilisable pour alimenter une newsletter ou un canal WhatsApp/Telegram.

## Principe éditorial

Le texte des annonces n'est **jamais republié**. Chaque offre devient une fiche courte
(intitulé, organisation, lieu, type, niveau d'expérience, date limite) avec un lien vers
l'annonce officielle, et ReliefWeb est cité comme source. Les offres expirées sont retirées
automatiquement ; celles sans date limite disparaissent après 30 jours (réglable).

## Mise en route

1. **Obtenir un appname ReliefWeb.** Demandez-le sur https://apidoc.reliefweb.int (rubrique
   « Appname »). Choisissez un nom précis, par exemple `emplois-francophones-ismael-2027`.
2. **Le renseigner** dans `config.json` (champ `appname`), ainsi que le titre, l'adresse
   du site et l'e-mail de contact.
3. **Tester en local** (Python 3.9 ou plus, aucune installation) :
   ```
   python veille_reliefweb.py --demo     # avec les données d'exemple
   python veille_reliefweb.py            # avec les vraies offres
   ```
   Ouvrez ensuite `site/index.html` dans un navigateur.

## Mode instantané (sans appname)

En attendant l'appname, le site peut être généré à partir d'un relevé de toutes les offres
affichées sur reliefweb.int/jobs (fichier JSON relevé dans le navigateur) :
```
python veille_reliefweb.py --instantane reliefweb-offres-20261220.json uncareers-offres-20261220.json
```
Deux sources sont reconnues automatiquement : le relevé de reliefweb.int/jobs et celui de
careers.un.org (portail du Secrétariat de l'ONU, interrogé via l'API publique du site ; le
pays est déduit du lieu d'affectation).
Toutes les offres du monde sont alors incluses ; le site affiche par défaut les pays
francophones, avec une case à décocher pour tout voir. Limites : la liste publique de
ReliefWeb n'indique que le premier pays de chaque offre, ni le type de contrat ni le niveau
d'expérience. Le mode API, lui, fournit toutes ces informations.

### Portails des agences et des banques de développement

Le fichier `agences.py` lit les relevés faits sur les portails de recrutement des
organisations (un fichier JSON par organisation, avec les champs `source`, `sigle` et
`offres`). Portails couverts au 21/12/2026 : PAM et HCR (Workday) ; PNUD, UNFPA,
ONU Femmes, OACI, OMM et OIM (Oracle) ; FAO et OMS (Taleo) ; OIT, UNESCO et BID
(SuccessFactors) ; UNICEF ; UNOPS ; Banque mondiale ; BAD.
Ajoutés le 25/12/2026 : Volontaires des Nations Unies (VNU), Service européen pour l'action
extérieure (délégations de l'UE et missions PSDC), Expertise France, Enabel, CICR et Union africaine. Ce mode demande
`pip install -r requirements.txt`.

Les offres présentes sur plusieurs sources sont dédoublonnées : la version du site de
l'organisation est conservée en priorité.

## Automatisation quotidienne sur GitHub (gratuite, sans ordinateur)

Chaque jour, GitHub lance `collecter.py` : un navigateur sans interface ouvre chaque
portail et y exécute les collecteurs de `collecteurs.js`, comme un visiteur. Les
données sont enregistrées dans `donnees/` (une source en échec garde ses données de la
veille), puis le site est généré et publié sur GitHub Pages.

Mise en place, une seule fois :
1. Créer un dépôt GitHub public (par exemple `francojobs`) et y déposer tout ce dossier,
   y compris `.github/` et `donnees/`.
2. Dans le dépôt : **Settings > Pages > Source : GitHub Actions**.
3. **Settings > Actions > General > Workflow permissions : Read and write permissions**.
4. Onglet **Actions > Veille quotidienne > Run workflow** pour un premier essai.
5. Domaine personnalisé : renseigner `site.domaine` dans `config.json` (ex. francojobs.org),
   puis **Settings > Pages > Custom domain**, et chez le registraire du domaine un
   enregistrement CNAME `www` vers `<compte>.github.io` et les quatre enregistrements A
   de GitHub Pages pour le domaine nu.

Collecte d'une seule source pour tester : `python collecter.py --seulement pam,hcr`.

## Réglages utiles

- **Pays couverts** : `config.json`, rubrique `pays` (codes ISO3 en minuscules).
  Deux groupes sont prévus : les pays où le français est langue officielle, et ceux où il
  est d'usage courant (Mali, Burkina Faso, Niger, Maghreb, Liban…). Supprimez un groupe
  pour resserrer la veille.
- **Étiquettes « Annonce en français » et « Français exigé »** : repérées automatiquement
  dans l'intitulé et le texte de l'annonce (le texte sert à l'analyse, il n'est pas publié).
  Les règles se trouvent en tête de `veille_reliefweb.py` et peuvent être affinées.

## Fichiers

| Fichier | Rôle |
|---|---|
| `veille_reliefweb.py` | collecte, filtrage, génération des fiches et du site |
| `gabarit.html` | mise en page du site (couleurs, textes, filtres) |
| `config.json` | appname, identité du site, liste des pays |
| `exemple_reliefweb.json` | données fictives pour le mode `--demo` |
| `.github/workflows/veille.yml` | exécution quotidienne et publication |
