"""Génère un FEC 100 % FICTIF d'une agence événementielle (exercice 2026, janvier à novembre).

Aucune donnée réelle : clients, fournisseurs, freelances et montants sont inventés.
Format : séparateur tabulation, Windows-1252, 18 colonnes, montants à virgule.
Nom légal SIRENFECAAAAMMJJ avec un SIREN manifestement fictif (999999999).
Le tirage est figé : relancer le script redonne exactement le même fichier.

Lancement :  python3 generer_fec_fictif.py
"""
import calendar
import random
import zipfile
from datetime import date, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

SORTIE = Path(__file__).with_name("999999999FEC20261231.txt")
FIN = date(2026, 11, 30)
rng = random.Random(2027)

COLONNES = ("JournalCode JournalLib EcritureNum EcritureDate CompteNum CompteLib CompAuxNum "
            "CompAuxLib PieceRef PieceDate EcritureLib Debit Credit EcritureLet DateLet "
            "ValidDate Montantdevise Idevise").split()

JOURNAUX = {"AN": "A-nouveaux", "VT": "Ventes", "AC": "Achats", "BQ": "Banque", "OD": "Opérations diverses"}

COMPTES = {
    "101300": "Capital souscrit appelé versé", "110000": "Report à nouveau",
    "218300": "Matériel de bureau et informatique", "281830": "Amort. matériel de bureau et info.",
    "401000": "Fournisseurs", "411000": "Clients", "419100": "Clients - acomptes reçus",
    "421000": "Personnel - rémunérations dues", "431000": "Sécurité sociale",
    "445200": "TVA due intracom. et import services", "445510": "TVA à décaisser",
    "445660": "TVA déductible sur ABS", "445662": "TVA déductible autoliquidée",
    "445670": "Crédit de TVA à reporter", "445710": "TVA collectée 20%",
    "471000": "Compte d'attente", "486000": "Charges constatées d'avance", "512000": "Banque",
    "604100": "Achats décors et fabrication", "611000": "Sous-traitance technique",
    "613200": "Locations immobilières", "613500": "Locations lieux et matériel",
    "616000": "Primes d'assurance", "622600": "Honoraires freelances",
    "622700": "Honoraires comptables et juridiques", "624100": "Transports et logistique",
    "625100": "Voyages et déplacements", "625700": "Réceptions et traiteur",
    "626000": "Frais postaux et télécom", "641100": "Salaires et appointements",
    "645100": "Charges de sécurité sociale", "651600": "Redevances logiciels",
    "681120": "Dotations aux amortissements", "706100": "Prestations événementielles",
    "706200": "Production de défilés",
}

FOURNISSEURS = {
    "FDEC01": "Atelier Décor Alpha", "FDEC02": "Menuiserie Scénique Bêta", "FDEC03": "Fabrique Gamma",
    "FTEC01": "Son et Lumière Delta", "FTEC02": "Vidéo Scène Epsilon",
    "FLIE01": "Halle Événementielle Zêta", "FLIE02": "Location Mobilier Êta",
    "FTRA01": "Transports Thêta", "FTRA02": "Logistique Iota",
    "FVOY01": "Voyages Kappa", "FREC01": "Traiteur Lambda",
    "FUSA01": "Mu Production LLC", "FUAE01": "Nu Events FZ",
    "FSTR01": "Foncière Xi (loyer)", "FSTR02": "Assurances Omicron",
    "FSTR03": "Cabinet Comptable Pi", "FSTR04": "Éditeur Logiciel Rhô", "FSTR05": "Télécom Sigma",
}
FOURNISSEURS.update({f"FREE{i:02d}": f"Freelance F{i:02d}" for i in range(1, 15)})

CLIENTS = {f"CMA{l}": f"Maison {l}" for l in "ABCDEFGHI"}

# Libellés types et fournisseurs habituels par compte de charge directe
POSTES = {
    "604100": (["FDEC01", "FDEC02", "FDEC03"], "Fabrication décor"),
    "611000": (["FTEC01", "FTEC02"], "Prestation technique"),
    "613500": (["FLIE01", "FLIE02"], "Location"),
    "622600": ([f"FREE{i:02d}" for i in range(1, 15)], "Mission freelance"),
    "624100": (["FTRA01", "FTRA02"], "Transport"),
    "625100": (["FVOY01"], "Déplacement"),
    "625700": (["FREC01"], "Traiteur"),
}

ecritures = []      # chaque écriture : dict(journal, date, piece, projet, lignes)
lettrages = []      # (date, [lignes à lettrer])


def euros(centimes):
    return f"{centimes // 100},{centimes % 100:02d}"


def ligne(compte, debit=0, credit=0, aux="", lib="", devise=None, montant_devise=None):
    return {"compte": compte, "debit": debit, "credit": credit, "aux": aux, "lib": lib,
            "devise": devise or "", "mdev": montant_devise or 0, "let": "", "datelet": None}


def ecrire(journal, jour, piece, lignes, projet=None):
    assert sum(l["debit"] for l in lignes) == sum(l["credit"] for l in lignes), piece
    if jour > FIN:
        return None
    ecritures.append({"journal": journal, "date": jour, "piece": piece, "projet": projet, "lignes": lignes})
    return lignes


def ouvre(jour):
    while jour.weekday() > 4:
        jour += timedelta(days=1)
    return jour


compteur = {}


def piece(prefixe):
    compteur[prefixe] = compteur.get(prefixe, 0) + 1
    return f"{prefixe}26-{compteur[prefixe]:04d}"


def regler(jour, compte, aux, montant, origine, sens_client):
    """Écriture de banque + lettrage avec la ligne d'origine."""
    jour = ouvre(jour)
    if jour > FIN:
        return
    ref = piece("BQ")
    nom = (CLIENTS if sens_client else FOURNISSEURS)[aux]
    if sens_client:
        l = [ligne("512000", debit=montant, lib=f"Encaissement {nom}"),
             ligne(compte, credit=montant, aux=aux, lib=f"Encaissement {nom}")]
        tiers = l[1]
    else:
        l = [ligne(compte, debit=montant, aux=aux, lib=f"Règlement {nom}"),
             ligne("512000", credit=montant, lib=f"Règlement {nom}")]
        tiers = l[0]
    ecrire("BQ", jour, ref, l)
    lettrages.append((jour, [origine, tiers]))


def achat(jour, aux, compte, ht, lib, projet=None, ref=None, delai=45, devise=None, taux=None, paiement=True):
    """Facture fournisseur (ht en centimes d'euros) puis son règlement."""
    jour = ouvre(jour)
    if jour > FIN:
        return
    ref = ref or piece("FA")
    tva = round(ht * 0.2)
    mdev = round(ht / taux) if devise else None
    if devise:   # fournisseur hors UE : TVA autoliquidée
        tiers = ligne("401000", credit=ht, aux=aux, lib=lib, devise=devise, montant_devise=mdev)
        l = [ligne(compte, debit=ht, lib=lib, devise=devise, montant_devise=mdev),
             ligne("445662", debit=tva, lib=lib), ligne("445200", credit=tva, lib=lib), tiers]
    elif aux.startswith("FREE") and int(aux[4:]) % 3 == 0:   # freelance en franchise de TVA
        tiers = ligne("401000", credit=ht, aux=aux, lib=lib)
        l = [ligne(compte, debit=ht, lib=lib), tiers]
    else:
        tiers = ligne("401000", credit=ht + tva, aux=aux, lib=lib)
        l = [ligne(compte, debit=ht, lib=lib), ligne("445660", debit=tva, lib=lib), tiers]
    ecrire("AC", jour, ref, l, projet)
    if paiement:
        regler(jour + timedelta(days=delai), "401000", aux, tiers["credit"], tiers, False)


def vente_acompte(jour, client, ht, nom_projet, projet):
    jour = ouvre(jour)
    ref = piece("FC")
    tva = round(ht * 0.2)
    lib = f"Acompte {nom_projet}"
    tiers = ligne("411000", debit=ht + tva, aux=client, lib=lib)
    acompte = ligne("419100", credit=ht, aux=client, lib=lib)
    ecrire("VT", jour, ref, [tiers, acompte, ligne("445710", credit=tva, lib=lib)], projet)
    regler(jour + timedelta(days=30), "411000", client, ht + tva, tiers, True)
    return acompte


def vente_solde(jour, client, total, acompte_ht, ligne_acompte, compte, nom_projet, projet):
    jour = ouvre(jour)
    if jour > FIN:
        return
    ref = piece("FC")
    reste = total - acompte_ht
    tva = round(reste * 0.2)
    lib = f"Solde {nom_projet}"
    tiers = ligne("411000", debit=reste + tva, aux=client, lib=lib)
    reprise = ligne("419100", debit=acompte_ht, aux=client, lib=f"Reprise acompte {nom_projet}")
    ecrire("VT", jour, ref, [tiers, reprise, ligne(compte, credit=total, lib=lib),
                             ligne("445710", credit=tva, lib=lib)], projet)
    lettrages.append((jour, [ligne_acompte, reprise]))
    regler(jour + timedelta(days=rng.randint(30, 55)), "411000", client, reste + tva, tiers, True)


def repartir(total, n, tirage=rng):
    """Découpe un montant (centimes) en n factures de tailles inégales, somme exacte."""
    poids = [tirage.uniform(0.6, 1.4) for _ in range(n)]
    parts = [round(total * p / sum(poids), -2) for p in poids[:-1]]
    parts = [int(p) for p in parts]
    return parts + [total - sum(parts)]


# ---------------------------------------------------------------------------
# 1. PROJET A : Maison B, défilé Automne-Hiver 2027 (événement en mars 2027)
#    Budget : CA 850 000 € HT, coûts 640 000 €. En cours au 30/11/2026.
# ---------------------------------------------------------------------------
A, NOM_A = "P26-A", "MAISON B DEFILE AH27"

vente_acompte(date(2026, 9, 15), "CMAB", 340_000_00, NOM_A, A)

# compte : (coût réel à date en €, nombre de factures, date première, date dernière)
REEL_A = {
    "604100": (86_000, 4, date(2026, 9, 7), date(2026, 11, 24)),
    "613500": (52_500, 2, date(2026, 8, 4), date(2026, 10, 12)),
    "611000": (18_000, 2, date(2026, 10, 5), date(2026, 11, 18)),
    "624100": (6_200, 3, date(2026, 9, 21), date(2026, 11, 20)),
    "625100": (23_400, 7, date(2026, 6, 15), date(2026, 11, 13)),
    "625700": (2_100, 2, date(2026, 10, 8), date(2026, 11, 26)),
}
for compte, (total, n, debut, fin) in REEL_A.items():
    fournisseurs, texte = POSTES[compte]
    pas = (fin - debut) / max(n - 1, 1)
    for i, montant in enumerate(repartir(total * 100, n)):
        achat(debut + pas * i, fournisseurs[i % len(fournisseurs)], compte, montant,
              f"{texte} {NOM_A}", A, delai=30)

# Freelances : libellé « jours x tarif » (une ligne à tarif anormal : 1 150 €/j)
FREELANCES_A = [
    (6, 22, "FREE01", 12, 550), (7, 24, "FREE02", 10, 480), (8, 28, "FREE01", 15, 550),
    (9, 11, "FREE03", 14, 420), (9, 28, "FREE04", 18, 500), (10, 9, "FREE05", 16, 460),
    (10, 23, "FREE06", 12, 1150), (10, 30, "FREE02", 20, 480), (11, 12, "FREE07", 22, 520),
    (11, 20, "FREE03", 18, 420), (11, 27, "FREE04", 17, 500),
]
for mois, jour, aux, jours, tarif in FREELANCES_A:
    achat(date(2026, mois, jour), aux, "622600", jours * tarif * 100,
          f"Freelance {jours}j x {tarif} {NOM_A}", A, delai=30)

# Repérage à New York facturé en dollars
achat(date(2026, 10, 16), "FUSA01", "625100", 4_600_00, f"Scouting NY {NOM_A}", A,
      devise="USD", taux=0.92)

# Anomalie volontaire : la même facture transport saisie deux fois
for jour in (date(2026, 11, 4), date(2026, 11, 17)):
    achat(jour, "FTRA01", "624100", 3_850_00, f"Transport maquettes {NOM_A}", A,
          ref="TH-8841", paiement=False)

# ---------------------------------------------------------------------------
# 2. AUTRES PROJETS (réalisme : l'outil doit savoir isoler le projet A)
# ---------------------------------------------------------------------------
# code, client, nom, date événement, CA, taux de marge, compte de produit
AUTRES = [
    ("P26-01", "CMAA", "MAISON A DEFILE AH26 H", date(2026, 1, 21), 620_000, 0.23, "706200"),
    ("P26-10", "CMAH", "MAISON H DEFILE AH26 F", date(2026, 2, 27), 880_000, 0.25, "706200"),
    ("P26-02", "CMAC", "MAISON C DEFILE AH26 F", date(2026, 3, 3), 940_000, 0.21, "706200"),
    ("P26-03", "CMAD", "MAISON D LANCEMENT PARFUM", date(2026, 4, 16), 380_000, 0.29, "706100"),
    ("P26-04", "CMAE", "MAISON E DINER JOAILLERIE", date(2026, 5, 20), 190_000, 0.33, "706100"),
    ("P26-05", "CMAF", "MAISON F DEFILE PE27 H", date(2026, 6, 25), 710_000, 0.24, "706200"),
    ("P26-06", "CMAG", "MAISON G EXPOSITION DUBAI", date(2026, 7, 9), 860_000, 0.19, "706100"),
    ("P26-07", "CMAA", "MAISON A DEFILE PE27 F", date(2026, 9, 29), 1_080_000, 0.22, "706200"),
    ("P26-08", "CMAH", "MAISON H SOIREE VIP", date(2026, 10, 14), 240_000, 0.31, "706100"),
    ("P26-09", "CMAI", "MAISON I POP-UP NOEL", date(2026, 11, 19), 330_000, 0.27, "706100"),
]
PARTS = {"604100": .33, "622600": .23, "613500": .16, "611000": .13,
         "624100": .08, "625700": .04, "625100": .03}

acomptes_an = []
reports = []   # coûts engagés avant le 01/01/2026 pour des événements de 2026
for code, client, nom, evenement, ca, marge, compte_ca in AUTRES:
    acompte_ht = round(ca * 0.4) * 100
    date_acompte = evenement - timedelta(days=75)
    if date_acompte.year < 2026:      # acompte encaissé en 2025 : repris en à-nouveau
        la = ligne("419100", credit=acompte_ht, aux=client, lib=f"AN acompte {nom}")
        acomptes_an.append(la)
    else:
        la = vente_acompte(date_acompte, client, acompte_ht, nom, code)
    vente_solde(evenement, client, ca * 100, acompte_ht, la, compte_ca, nom, code)

    cout = ca * (1 - marge)
    for compte, part in PARTS.items():
        fournisseurs, texte = POSTES[compte]
        n = {"622600": 8, "604100": 4, "625100": 3}.get(compte, 2)
        for montant in repartir(round(cout * part) * 100, n):
            jour = evenement - timedelta(days=rng.randint(-10, 120))
            avant_2026 = jour.year < 2026
            if avant_2026:
                rng.randint(5, 20)   # garde la même suite de tirages aléatoires
            lib, aux = f"{texte} {nom}", rng.choice(fournisseurs)
            if code == "P26-06" and compte in ("604100", "613500"):
                achat(jour, "FUAE01", compte, montant, lib, code, devise="AED", taux=0.25)
            else:
                if compte == "622600":
                    tarif = rng.choice([420, 460, 480, 500, 520, 550])
                    jours = max(1, round(montant / 100 / tarif))
                    montant, lib = jours * tarif * 100, f"Freelance {jours}j x {tarif} {nom}"
                if avant_2026:
                    reports.append((evenement, code, compte, montant, nom))
                else:
                    achat(jour, aux, compte, montant, lib, code)

# ---------------------------------------------------------------------------
# 2b. PROJETS EN COURS (événements après le 30/11/2026) : coûts engagés à date.
#     Tirages séparés (rng2) : le reste du fichier garde exactement les mêmes montants.
# ---------------------------------------------------------------------------
rng2 = random.Random(4051)
SANS_BUDGET = "P26-17"      # anomalie volontaire : projet lancé sans budget saisi
# code, client, nom, événement, CA, marge budgétée, compte produit, avancement des coûts,
# avancement imposé pour certains comptes (dérapages volontaires)
EN_COURS = [
    ("P26-11", "CMAC", "MAISON C EXPOSITION NOEL", date(2026, 12, 9), 450_000, 0.26, "706100", 0.93, {}),
    ("P26-15", "CMAG", "MAISON G DINER GALA", date(2026, 12, 17), 280_000, 0.30, "706100", 1.06, {}),
    ("P26-12", "CMAD", "MAISON D DEFILE CROISIERE", date(2027, 1, 12), 640_000, 0.23, "706200", 0.82, {}),
    ("P26-13", "CMAE", "MAISON E LANCEMENT MONTRE", date(2027, 2, 24), 520_000, 0.27, "706100", 0.72,
     {"604100": 1.12, "622600": 0.85}),
    ("P26-14", "CMAF", "MAISON F DEFILE AH27 H", date(2027, 3, 18), 760_000, 0.24, "706200", 0.38, {}),
    ("P26-16", "CMAI", "MAISON I EXPOSITION PARIS", date(2027, 4, 20), 400_000, 0.28, "706100", 0.15, {}),
    (SANS_BUDGET, "CMAH", "MAISON H DEFILE CRUISE", date(2027, 5, 15), 610_000, 0.25, "706200", 0.08, {}),
]
BUDGET_EN_COURS = {}
for code, client, nom, evenement, ca, marge, compte_ca, avancement, imposes in EN_COURS:
    cout = ca * (1 - marge)
    if code != SANS_BUDGET:
        BUDGET_EN_COURS[code] = {c: int(round(cout * p, -3)) for c, p in PARTS.items()}
    date_acompte = evenement - timedelta(days=75)
    if date_acompte <= FIN:
        vente_acompte(date_acompte, client, round(ca * 0.4) * 100, nom, code)
    debut = max(date(2026, 2, 1), min(evenement - timedelta(days=150), FIN - timedelta(days=45)))
    for compte, part in PARTS.items():
        fournisseurs, texte = POSTES[compte]
        ratio = imposes.get(compte, avancement * rng2.uniform(0.8, 1.2))
        n = {"622600": 6, "604100": 3}.get(compte, 2)
        for i, montant in enumerate(repartir(round(cout * part * ratio) * 100, n, rng2)):
            jour = debut + timedelta(days=int((FIN - debut).days * (i + rng2.random() * 0.8) / n))
            lib, aux = f"{texte} {nom}", rng2.choice(fournisseurs)
            if compte == "622600":
                tarif = rng2.choice([420, 460, 480, 500, 520, 550])
                jours = max(1, round(montant / 100 / tarif))
                montant, lib = jours * tarif * 100, f"Freelance {jours}j x {tarif} {nom}"
            achat(jour, aux, compte, montant, lib, code, delai=30)

# Anomalies volontaires : dépenses de projet saisies sans code analytique
achat(date(2026, 10, 14), "FTRA02", "624100", 4_850_00, "Transport urgent (projet non précisé)", delai=30)
achat(date(2026, 11, 6), "FREC01", "625700", 2_300_00, "Traiteur réunion client (sans imputation)", delai=30)
achat(date(2026, 11, 20), "FREE08", "622600", 6 * 480 * 100, "Freelance 6j x 480 (sans imputation)", delai=30)

# ---------------------------------------------------------------------------
# 2c. CUT-OFF MENSUEL : les coûts engagés avant un événement sont mis en charges constatées d'avance
#     (486000) à chaque fin de mois, puis repris le mois de l'événement. La marge de chaque mois est
#     ainsi celle des événements du mois. Ces écritures ne sont PAS dans l'export analytique
#     (le suivi budget / réel du projet se fait sur les coûts engagés, avant cut-off).
# ---------------------------------------------------------------------------
EVENEMENTS = {A: date(2027, 3, 9)}
NOMS = {A: NOM_A}
for code, client, nom, evenement, *_ in AUTRES + EN_COURS:
    EVENEMENTS[code], NOMS[code] = evenement, nom

engage = {}
for e in ecritures:
    if e["journal"] == "AC" and e["projet"]:
        for l in e["lignes"]:
            if l["compte"][0] == "6":
                engage.setdefault(e["projet"], []).append((e["date"], l["compte"], l["debit"] - l["credit"]))

stock_precedent = {}
for mois in range(1, 12):
    fin_mois = date(2026, mois, calendar.monthrange(2026, mois)[1])
    for code, couts in sorted(engage.items()):
        stock = {}
        if EVENEMENTS[code] > fin_mois:
            for jour, compte, montant in couts:
                if jour <= fin_mois:
                    stock[compte] = stock.get(compte, 0) + montant
        ancien = stock_precedent.get(code, {})
        deltas = {c: stock.get(c, 0) - ancien.get(c, 0) for c in set(stock) | set(ancien)}
        deltas = {c: v for c, v in sorted(deltas.items()) if v}
        stock_precedent[code] = stock
        if not deltas:
            continue
        lignes = [ligne(c, credit=v, lib=f"Cut-off CCA {NOMS[code]}") if v > 0
                  else ligne(c, debit=-v, lib=f"Reprise CCA {NOMS[code]}") for c, v in deltas.items()]
        net = sum(deltas.values())
        lignes.append(ligne("486000", debit=net, lib=f"Cut-off CCA {NOMS[code]}") if net > 0
                      else ligne("486000", credit=-net, lib=f"Reprise CCA {NOMS[code]}"))
        ecrire("OD", fin_mois, f"CCM{mois:02d}-{code}", lignes, code)

# ---------------------------------------------------------------------------
# 3. FRAIS DE STRUCTURE, PAIE, AMORTISSEMENTS
# ---------------------------------------------------------------------------
achat(date(2026, 1, 8), "FSTR02", "616000", 18_000_00, "Assurance RC et événements 2026", delai=15)

for mois in range(1, 12):
    fin_mois = date(2026, mois, calendar.monthrange(2026, mois)[1])
    mm = f"{mois:02d}/2026"
    achat(date(2026, mois, 2), "FSTR01", "613200", 9_000_00, f"Loyer bureaux {mm}", delai=3)
    achat(date(2026, mois, 10), "FSTR03", "622700", 2_400_00, f"Honoraires {mm}", delai=30)
    achat(date(2026, mois, 12), "FSTR04", "651600", 1_900_00, f"Licences logiciels {mm}", delai=10)
    achat(date(2026, mois, 15), "FSTR05", "626000", rng.randint(800, 1_200) * 100, f"Télécom {mm}", delai=15)

    brut = (32_000 + rng.randint(-1_000, 1_000)) * 100
    patronal, salarial = round(brut * 0.42), round(brut * 0.22)
    paie = ouvre(date(2026, mois, 27))
    net = ligne("421000", credit=brut - salarial, lib=f"Salaires nets {mm}")
    urssaf = ligne("431000", credit=patronal + salarial, lib=f"Cotisations {mm}")
    ecrire("OD", paie, f"PAIE-{mois:02d}",
           [ligne("641100", debit=brut, lib=f"Salaires bruts {mm}"),
            ligne("645100", debit=patronal, lib=f"Charges patronales {mm}"), net, urssaf])
    virement = ligne("421000", debit=net["credit"], lib=f"Virement salaires {mm}")
    if ecrire("BQ", ouvre(paie + timedelta(days=1)), piece("BQ"),
              [virement, ligne("512000", credit=net["credit"], lib=f"Virement salaires {mm}")]):
        lettrages.append((ouvre(paie + timedelta(days=1)), [net, virement]))
    reglement = ligne("431000", debit=urssaf["credit"], lib=f"Paiement URSSAF {mm}")
    jour_urssaf = ouvre(fin_mois + timedelta(days=15))
    if ecrire("BQ", jour_urssaf, piece("BQ"),
              [reglement, ligne("512000", credit=urssaf["credit"], lib=f"Paiement URSSAF {mm}")]):
        lettrages.append((jour_urssaf, [urssaf, reglement]))

    ecrire("OD", ouvre(date(2026, mois, 28)), f"AMT-{mois:02d}",
           [ligne("681120", debit=3_000_00, lib=f"Dotation {mm}"),
            ligne("281830", credit=3_000_00, lib=f"Dotation {mm}")])

# Anomalie volontaire : virement reçu non identifié, resté en compte d'attente
ecrire("BQ", date(2026, 10, 7), piece("BQ"),
       [ligne("512000", debit=18_600_00, lib="Virement reçu non identifié"),
        ligne("471000", credit=18_600_00, lib="Virement reçu non identifié")])

# ---------------------------------------------------------------------------
# 4. DÉCLARATIONS DE TVA (janvier à octobre)
# ---------------------------------------------------------------------------
credit_tva = 0
for mois in range(1, 11):
    solde = {}
    for e in ecritures:
        if e["date"].month == mois and e["journal"] in ("AC", "VT"):
            for l in e["lignes"]:
                if l["compte"] in ("445710", "445200", "445660", "445662"):
                    solde[l["compte"]] = solde.get(l["compte"], 0) + l["credit"] - l["debit"]
    mm = f"{mois:02d}/2026"
    lignes = [ligne(c, debit=max(v, 0), credit=max(-v, 0), lib=f"TVA {mm}") for c, v in sorted(solde.items())]
    net = sum(solde.values()) - credit_tva
    if credit_tva:
        lignes.append(ligne("445670", credit=credit_tva, lib=f"Imputation crédit TVA {mm}"))
    if net >= 0:
        a_payer = ligne("445510", credit=net, lib=f"TVA à décaisser {mm}")
        lignes.append(a_payer)
        credit_tva = 0
    else:
        lignes.append(ligne("445670", debit=-net, lib=f"Crédit de TVA {mm}"))
        credit_tva = -net
    ecrire("OD", date(2026, mois, calendar.monthrange(2026, mois)[1]), f"TVA-{mois:02d}", lignes)
    if net > 0:
        jour = ouvre(date(2026, mois + 1, 20))
        paiement = ligne("445510", debit=net, lib=f"Paiement TVA {mm}")
        ecrire("BQ", jour, piece("BQ"), [paiement, ligne("512000", credit=net, lib=f"Paiement TVA {mm}")])
        lettrages.append((jour, [a_payer, paiement]))

# ---------------------------------------------------------------------------
# 5. À-NOUVEAUX au 01/01/2026
# ---------------------------------------------------------------------------
banque, immo, amort, capital = 2_400_000_00, 390_000_00, 156_000_00, 500_000_00
total_acomptes = sum(l["credit"] for l in acomptes_an)
total_reports = sum(r[3] for r in reports)
report = banque + immo + total_reports - amort - capital - total_acomptes
an = [ligne("512000", debit=banque, lib="AN banque"), ligne("218300", debit=immo, lib="AN matériel"),
      ligne("281830", credit=amort, lib="AN amortissements"), ligne("101300", credit=capital, lib="AN capital"),
      ligne("486000", debit=total_reports, lib="AN charges constatées d'avance"),
      ligne("110000", credit=report, lib="AN report à nouveau")] + acomptes_an
ecrire("AN", date(2026, 1, 1), "AN2026", an)

# Les coûts engagés en 2025 sont repris en charges à la date de l'événement
liberations = {}
for evenement, code, compte, montant, nom in reports:
    cle = (evenement, code, nom)
    liberations.setdefault(cle, {})
    liberations[cle][compte] = liberations[cle].get(compte, 0) + montant
for (evenement, code, nom), par_compte in liberations.items():
    lignes = [ligne(c, debit=v, lib=f"Reprise CCA {nom}") for c, v in sorted(par_compte.items())]
    lignes.append(ligne("486000", credit=sum(par_compte.values()), lib=f"Reprise CCA {nom}"))
    ecrire("OD", ouvre(evenement), piece("CCA"), lignes, code)

# ---------------------------------------------------------------------------
# 6. LETTRAGE, NUMÉROTATION ET ÉCRITURE DU FICHIER
# ---------------------------------------------------------------------------
def code_lettrage(i):
    return "".join(chr(65 + (i // 26 ** k) % 26) for k in (2, 1, 0))


for i, (jour, lignes) in enumerate(sorted(lettrages, key=lambda x: x[0])):
    for l in lignes:
        l["let"], l["datelet"] = code_lettrage(i), jour

ecritures.sort(key=lambda e: (e["date"], e["journal"] != "AN"))
rows = ["\t".join(COLONNES)]
for numero, e in enumerate(ecritures, 1):
    d = f"{e['date']:%Y%m%d}"
    valid = f"{date(2026, e['date'].month, calendar.monthrange(2026, e['date'].month)[1]):%Y%m%d}"
    for l in e["lignes"]:
        aux = l["aux"]
        rows.append("\t".join([
            e["journal"], JOURNAUX[e["journal"]], f"EC26{numero:06d}", d, l["compte"], COMPTES[l["compte"]],
            aux, CLIENTS.get(aux) or FOURNISSEURS.get(aux, ""), e["piece"], d, l["lib"],
            euros(l["debit"]), euros(l["credit"]), l["let"],
            f"{l['datelet']:%Y%m%d}" if l["datelet"] else "", valid,
            euros(l["mdev"]) if l["devise"] else "", l["devise"]]))

SORTIE.write_bytes(("\r\n".join(rows) + "\r\n").encode("cp1252"))
print(f"{SORTIE.name} : {len(rows) - 1} lignes, {len(ecritures)} écritures")

# ---------------------------------------------------------------------------
# 7. EXPORTS ANALYTIQUES (modèle « format paramétrable » supposé,
#    à valider sur le Sage 100 du client) : projet A seul, puis portefeuille
# ---------------------------------------------------------------------------
def ecrire_analytique(chemin, projets):
    ana = ["\t".join("JournalCode EcritureDate EcritureNum CompteNum CompteLib PieceRef EcritureLib "
                     "TypeEcriture PlanAnalytique Section Debit Credit".split())]
    for numero, e in enumerate(ecritures, 1):
        if e["projet"] not in projets or e["piece"].startswith("CCM"):
            continue
        for l in e["lignes"]:
            if l["compte"][0] in "67":
                ana.append("\t".join([
                    e["journal"], f"{e['date']:%Y%m%d}", f"EC26{numero:06d}", l["compte"], COMPTES[l["compte"]],
                    e["piece"], l["lib"], "A", "PROJET", e["projet"], euros(l["debit"]), euros(l["credit"])]))
    chemin.write_bytes(("\r\n".join(ana) + "\r\n").encode("cp1252"))
    print(f"{chemin.name} : {len(ana) - 1} lignes")


CODES = [A] + [p[0] for p in AUTRES] + [p[0] for p in EN_COURS]
ecrire_analytique(Path(__file__).with_name("ANALYTIQUE_PORTEFEUILLE_2026.txt"), set(CODES))

# ---------------------------------------------------------------------------
# 8. BUDGET DU PROJET A + écriture des classeurs Excel (sans bibliothèque externe)
# ---------------------------------------------------------------------------
BUDGET_A = [("706200", "Produit", 850_000), ("604100", "Charge", 215_000), ("622600", "Charge", 150_000),
            ("613500", "Charge", 105_000), ("611000", "Charge", 90_000), ("624100", "Charge", 45_000),
            ("625100", "Charge", 20_000), ("625700", "Charge", 15_000)]


def ecrire_xlsx(chemin, feuille, lignes, largeurs):
    def cellule(v, ref):
        if isinstance(v, str):
            return f'<c r="{ref}" t="inlineStr"><is><t>{escape(v)}</t></is></c>'
        return f'<c r="{ref}"><v>{v}</v></c>'
    cols = "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>' for i, w in enumerate(largeurs, 1))
    data = "".join(f'<row r="{n}">' + "".join(cellule(v, f"{chr(65 + i)}{n}") for i, v in enumerate(l)) + "</row>"
                   for n, l in enumerate(lignes, 1))
    ns = "http://schemas.openxmlformats.org"
    entete = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml"
    fichiers = {
        "[Content_Types].xml": f'<Types xmlns="{ns}/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            f'<Override PartName="/xl/workbook.xml" ContentType="{ct}.sheet.main+xml"/>'
            f'<Override PartName="/xl/worksheets/sheet1.xml" ContentType="{ct}.worksheet+xml"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="rId1" '
            f'Type="{ns}/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        "xl/workbook.xml": f'<workbook xmlns="{ns}/spreadsheetml/2006/main" '
            f'xmlns:r="{ns}/officeDocument/2006/relationships"><sheets>'
            f'<sheet name="{feuille}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": f'<Relationships xmlns="{ns}/package/2006/relationships"><Relationship Id="rId1" '
            f'Type="{ns}/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        "xl/worksheets/sheet1.xml": f'<worksheet xmlns="{ns}/spreadsheetml/2006/main"><cols>{cols}</cols>'
            f'<sheetData>{data}</sheetData></worksheet>',
    }
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, contenu in fichiers.items():
            z.writestr(nom, entete + contenu)


# ---------------------------------------------------------------------------
# 9. BUDGET DE TOUS LES PROJETS (un seul classeur, avec client, métier et date d'événement)
#    Projets terminés : budget reconstitué à partir du réel et d'un écart final propre à chaque projet.
#    Projets en cours : budget = plan initial. Projet P26-17 : volontairement sans budget.
# ---------------------------------------------------------------------------
reel = {}
for e in ecritures:
    if e["projet"] and not e["piece"].startswith("CCM"):
        for l in e["lignes"]:
            if l["compte"][0] == "6":
                reel[(e["projet"], l["compte"])] = reel.get((e["projet"], l["compte"]), 0) + l["debit"] - l["credit"]

# écart final réel / budget (positif = dépassement)
ECART_FINAL = {"P26-01": -0.02, "P26-10": 0.04, "P26-02": 0.11, "P26-03": -0.02, "P26-04": 0.01,
               "P26-05": 0.06, "P26-06": 0.15, "P26-07": 0.03, "P26-08": -0.03, "P26-09": 0.0}
budget_lignes = [[A, NOM_A, c, COMPTES[c], nature, montant] for c, nature, montant in BUDGET_A]
for code, client, nom, evenement, ca, marge, compte_ca in AUTRES:
    budget_lignes.append([code, nom, compte_ca, COMPTES[compte_ca], "Produit", ca])
    for compte in PARTS:
        brut = reel.get((code, compte), 0) / 100 / (1 + ECART_FINAL[code]) * rng2.uniform(0.96, 1.04)
        if round(brut, -3) >= 1000:
            budget_lignes.append([code, nom, compte, COMPTES[compte], "Charge", int(round(brut, -3))])
for code, client, nom, evenement, ca, marge, compte_ca, avancement, imposes in EN_COURS:
    if code == SANS_BUDGET:
        continue
    budget_lignes.append([code, nom, compte_ca, COMPTES[compte_ca], "Produit", ca])
    for compte, montant in BUDGET_EN_COURS[code].items():
        budget_lignes.append([code, nom, compte, COMPTES[compte], "Charge", montant])
METIERS = {A: "Défilés", "P26-01": "Défilés", "P26-10": "Défilés", "P26-02": "Défilés", "P26-03": "Lancements",
           "P26-04": "Dîners", "P26-05": "Défilés", "P26-06": "Expositions", "P26-07": "Défilés",
           "P26-08": "Dîners", "P26-09": "Expositions", "P26-11": "Expositions", "P26-12": "Défilés",
           "P26-13": "Lancements", "P26-14": "Défilés", "P26-15": "Dîners", "P26-16": "Expositions",
           "P26-17": "Défilés"}
CLIENT_DE = {A: "CMAB", **{c: cl for c, cl, *_ in AUTRES}, **{c: cl for c, cl, *_ in EN_COURS}}

ENTETE_BUDGET = ["CodeProjet", "Projet", "Client", "Metier", "DateEvenement", "CompteNum", "Poste", "Nature", "BudgetHT"]
LARGEURS_BUDGET = [12, 30, 12, 14, 14, 12, 36, 10, 12]
lignes_xlsx = [[code, nom, CLIENTS[CLIENT_DE[code]], METIERS[code], f"{EVENEMENTS[code]:%Y-%m-%d}", compte, poste, nature, montant]
               for code, nom, compte, poste, nature, montant in budget_lignes]
BUDGET_PF = Path(__file__).with_name("BUDGET_PORTEFEUILLE_2026.xlsx")
ecrire_xlsx(BUDGET_PF, "Budget", [ENTETE_BUDGET] + lignes_xlsx, LARGEURS_BUDGET)
print(f"{BUDGET_PF.name} : {len(lignes_xlsx)} lignes, {len({l[0] for l in lignes_xlsx})} projets budgétés")
