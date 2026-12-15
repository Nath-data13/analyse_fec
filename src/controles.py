"""Contrôles qualité : repèrent les anomalies avant qu'elles ne faussent la marge."""
import re

import pandas as pd

from src.calculs import POSTES_DIRECTS
from src.portefeuille import STATUTS

OK, ALERTE, ERREUR, NON_CONTROLE = "✅ OK", "⚠️ À vérifier", "❌ Erreur", "➖ Non contrôlé"
INVENTAIRE = re.compile(r"\b(?:CCA|FNP|PCA|FAE|extourne)\b", re.IGNORECASE)
TARIF = re.compile(r"(\d+)\s*j\s*x\s*(\d+)", re.IGNORECASE)
COLONNES_ECRITURE = ["EcritureNum", "EcritureDate", "PieceRef", "CompteNum", "EcritureLib", "Debit", "Credit"]


def _eur(valeur, decimales=0):
    return f"{valeur:,.{decimales}f}".replace(",", " ") + " €"


def _resultat(nom, statut, explication, detail=None, montant=None):
    nombre = 0 if detail is None else len(detail)
    return {"Controle": nom, "Statut": statut, "Nombre": nombre, "Montant": montant,
            "Explication": explication, "Detail": detail}


def _est_direct(compte):
    return any(compte.startswith(p) for p in POSTES_DIRECTS)


def controle_equilibre(fec):
    ecart = abs(fec["Debit"].sum() - fec["Credit"].sum())
    if ecart < 0.01:
        return _resultat("FEC équilibré (débit = crédit)", OK, "Le total des débits égale celui des crédits.")
    return _resultat("FEC équilibré (débit = crédit)", ERREUR,
                     f"Écart de {_eur(ecart, 2)} entre débits et crédits : le fichier est incomplet ou corrompu.",
                     montant=ecart)


def controle_ecritures_desequilibrees(fec):
    nom = "Écritures équilibrées une à une"
    if fec["EcritureNum"].nunique() > 0.9 * len(fec):
        return _resultat(nom, NON_CONTROLE, "La numérotation du FEC est par ligne : contrôle impossible.")
    somme = fec.groupby("EcritureNum")[["Debit", "Credit"]].sum()
    somme["Ecart"] = (somme["Debit"] - somme["Credit"]).round(2)
    mauvaises = somme[somme["Ecart"].abs() > 0.01].reset_index()
    if mauvaises.empty:
        return _resultat(nom, OK, "Chaque écriture est équilibrée.")
    return _resultat(nom, ERREUR, "Ces écritures ne sont pas équilibrées.", mauvaises)


def controle_compte_attente(fec):
    nom = "Compte d'attente (47) soldé"
    lignes = fec[fec["CompteNum"].str.startswith("47")]
    solde = (lignes["Debit"] - lignes["Credit"]).sum()
    if abs(solde) < 0.01:
        return _resultat(nom, OK, "Aucun montant en attente d'affectation.")
    return _resultat(nom, ALERTE,
                     f"{_eur(abs(solde))} restent en compte d'attente : à identifier avant la clôture.",
                     lignes[COLONNES_ECRITURE], abs(solde))


def controle_doublons(fec):
    nom = "Doublons de factures de charges"
    charges = fec[fec["CompteNum"].str.startswith("6") & (fec["Debit"] > 0) & (fec["PieceRef"] != "")]
    cles = ["PieceRef", "CompteNum", "Debit"]
    doublons = charges[charges.duplicated(cles, keep=False)].sort_values(cles)
    if doublons.empty:
        return _resultat(nom, OK, "Aucune pièce saisie deux fois avec le même montant.")
    surplus = doublons["Debit"].sum() - doublons.drop_duplicates(cles)["Debit"].sum()
    return _resultat(nom, ALERTE,
                     f"Même pièce, même compte et même montant saisis plusieurs fois : {_eur(surplus)} potentiellement en double.",
                     doublons[COLONNES_ECRITURE], surplus)


def controle_tarifs_freelances(fec, facteur=1.5):
    nom = "Tarifs journaliers freelances atypiques"
    f = fec[fec["CompteNum"].str.startswith("6226")].copy()
    extrait = f["EcritureLib"].str.extract(TARIF)
    f["Jours"], f["Tarif"] = pd.to_numeric(extrait[0]), pd.to_numeric(extrait[1])
    f = f.dropna(subset=["Tarif"])
    if f.empty:
        return _resultat(nom, NON_CONTROLE, "Les libellés ne contiennent pas « jours x tarif ».")
    mediane = f["Tarif"].median()
    atypiques = f[f["Tarif"] > facteur * mediane].copy()
    atypiques["Tarif_median"] = mediane
    if atypiques.empty:
        return _resultat(nom, OK, f"Aucun tarif au-delà de {facteur:.1f} fois la médiane ({mediane:.0f} €/jour).")
    return _resultat(nom, ALERTE,
                     f"Tarif journalier supérieur à {facteur:.1f} fois la médiane ({mediane:.0f} €/jour) : erreur de saisie ou vraie exception ?",
                     atypiques[["EcritureNum", "EcritureDate", "EcritureLib", "Jours", "Tarif", "Tarif_median", "Debit"]])


def controle_sans_projet(fec, analytique):
    nom = "Charges directes sans code projet"
    if analytique is None:
        return _resultat(nom, NON_CONTROLE, "Export analytique non fourni.")
    # les écritures de cut-off (CCA, FNP, PCA, FAE) sont des écritures d'inventaire : hors du suivi analytique
    directes = fec[fec["CompteNum"].apply(_est_direct) & (fec["Debit"] > 0)
                   & ~fec["EcritureLib"].str.contains(INVENTAIRE)]
    imputees = set(zip(analytique["EcritureNum"], analytique["CompteNum"]))
    cle = list(zip(directes["EcritureNum"], directes["CompteNum"]))
    sans = directes[[c not in imputees for c in cle]]
    if sans.empty:
        return _resultat(nom, OK, "Toutes les charges directes du FEC sont imputées à un projet.")
    montant = (sans["Debit"] - sans["Credit"]).sum()
    return _resultat(nom, ALERTE,
                     f"{_eur(montant)} de charges directes figurent au FEC sans section analytique : "
                     "elles manquent à la marge des projets.",
                     sans[COLONNES_ECRITURE], montant)


def controle_projets_sans_budget(tp):
    nom = "Projets avec dépenses mais sans budget"
    sans = tp[(tp["Statut"] == STATUTS["sans_budget"]) & (tp["Cout_reel"] > 0)]
    if sans.empty:
        return _resultat(nom, OK, "Tous les projets qui dépensent ont un budget.")
    return _resultat(nom, ALERTE, "Ces projets engagent des coûts sans budget : leur marge ne peut pas être suivie.",
                     sans[["CodeProjet", "Projet", "Cout_reel"]], sans["Cout_reel"].sum())


def controle_depassements(tp):
    nom = "Projets au-delà de leur budget"
    d = tp[(tp["Cout_budget"] > 0) & (tp["Cout_reel"] > tp["Cout_budget"])]
    if d.empty:
        return _resultat(nom, OK, "Aucun projet n'a dépensé plus que son budget de coûts.")
    detail = d[["CodeProjet", "Projet", "Cout_budget", "Cout_reel", "Conso_pct", "Etat"]].sort_values("Conso_pct", ascending=False)
    return _resultat(nom, ALERTE, "Le réel dépasse déjà le budget de coûts : la marge est entamée.",
                     detail, (d["Cout_reel"] - d["Cout_budget"]).sum())


def controle_hors_budget(budget, analytique):
    nom = "Dépenses sur des comptes non budgétés"
    budgetes = set(zip(budget["CodeProjet"], budget["CompteNum"]))
    couts = analytique[analytique["CompteNum"].str.startswith("6") & analytique["Section"].isin(set(budget["CodeProjet"]))]
    reel = couts.assign(Cout=couts["Debit"] - couts["Credit"]).groupby(["Section", "CompteNum"])["Cout"].sum().reset_index()
    absent = pd.Series([(s, c) not in budgetes for s, c in zip(reel["Section"], reel["CompteNum"])],
                       index=reel.index, dtype=bool)
    hors = reel[absent]
    hors = hors[hors["Cout"].abs() > 0.01]
    if hors.empty:
        return _resultat(nom, OK, "Tous les comptes mouvementés figurent au budget de leur projet.")
    return _resultat(nom, ALERTE, "Ces comptes ont des dépenses mais aucune ligne de budget dans leur projet.",
                     hors, hors["Cout"].sum())


def lancer_controles(fec, analytique=None, budget=None, tp=None):
    """Retourne la liste des contrôles (dictionnaires avec un tableau de détail)."""
    resultats = [controle_equilibre(fec), controle_ecritures_desequilibrees(fec),
                 controle_compte_attente(fec), controle_doublons(fec), controle_tarifs_freelances(fec),
                 controle_sans_projet(fec, analytique)]
    if analytique is not None and budget is not None and tp is not None:
        resultats += [controle_projets_sans_budget(tp), controle_depassements(tp),
                      controle_hors_budget(budget, analytique)]
    return resultats


def resume_controles(resultats):
    return pd.DataFrame([{k: v for k, v in r.items() if k != "Detail"} for r in resultats])
