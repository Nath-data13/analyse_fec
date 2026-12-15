"""Analyse de l'ensemble des projets : tableau du portefeuille, évolution mensuelle, fournisseurs."""
import numpy as np
import pandas as pd

from src.calculs import tableau_projet

# Un projet perd de la marge quand ses coûts projetés dépassent son budget (en points de taux de marge)
SEUIL_ROUGE = 3.0
SEUIL_ORANGE = 1.0

STATUTS = {
    "rouge": "🔴 Marge dégradée",
    "orange": "🟠 À surveiller",
    "vert": "🟢 Dans le budget",
    "sans_budget": "⚪ Sans budget",
}
STATUT_TEXTE = {v: v.split(" ", 1)[1] for v in STATUTS.values()}


def referentiel_depuis_budget(budget, analytique):
    """Une ligne par projet : nom, client, métier et date d'événement lus dans le budget (colonnes facultatives)."""
    codes = sorted(set(budget["CodeProjet"]) | set(analytique["Section"]))
    par_projet = budget.drop_duplicates("CodeProjet").set_index("CodeProjet")

    def colonne(nom, defaut):
        if nom not in par_projet.columns:
            return [defaut] * len(codes)
        valeurs = par_projet[nom].reindex(codes)
        return [defaut if pd.isna(v) or v == "" else v for v in valeurs]

    ref = pd.DataFrame({"CodeProjet": codes, "Projet": colonne("Projet", None), "Client": colonne("Client", "—"),
                        "Metier": colonne("Metier", "—"), "DateEvenement": colonne("DateEvenement", pd.NaT)})
    ref["Projet"] = ref["Projet"].fillna(ref["CodeProjet"])
    ref["DateEvenement"] = pd.to_datetime(ref["DateEvenement"], errors="coerce")
    return ref


def _statut(a_budget, taux_budget, taux_projete, depassement, cout_budget):
    if not a_budget:
        return STATUTS["sans_budget"]
    ecart = taux_projete - taux_budget
    if ecart <= -SEUIL_ROUGE:
        return STATUTS["rouge"]
    if ecart <= -SEUIL_ORANGE or depassement > 0.02 * cout_budget:
        return STATUTS["orange"]
    return STATUTS["vert"]


def tableau_portefeuille(budget, analytique, referentiel, arrete=None):
    """Une ligne par projet, à la date d'arrêté (toutes les écritures jusqu'à cette date)."""
    if arrete is not None and "EcritureDate" in analytique.columns:
        analytique = analytique[analytique["EcritureDate"] <= arrete]
    ref = referentiel.drop_duplicates("CodeProjet").set_index("CodeProjet")
    codes = sorted(set(ref.index) | set(budget["CodeProjet"]) | set(analytique["Section"]))

    lignes = []
    for code in codes:
        t = tableau_projet(budget, analytique, code)
        lignes_budget = budget[budget["CodeProjet"] == code]
        a_budget = not lignes_budget.empty
        ca_budget = float(lignes_budget[lignes_budget["Nature"] == "Produit"]["BudgetHT"].sum())
        produits = analytique[(analytique["Section"] == code) & analytique["CompteNum"].str.startswith("7")]
        ca_realise = float((produits["Credit"] - produits["Debit"]).sum())

        cout_budget, reel = float(t["Budget"].sum()), float(t["Reel"].sum())
        reste, depassement = float(t["ResteDu"].sum()), float(t["Depassement"].sum())
        marge_budget = ca_budget - cout_budget
        marge_projetee = ca_budget - (reel + reste)
        taux_budget = marge_budget / ca_budget * 100 if ca_budget > 0 else np.nan
        taux_projete = marge_projetee / ca_budget * 100 if ca_budget > 0 else np.nan

        info = ref.loc[code] if code in ref.index else None
        nom = (info["Projet"] if info is not None and info["Projet"] else "") or \
              (lignes_budget["Projet"].iloc[0] if a_budget and "Projet" in lignes_budget.columns else code)
        date_evenement = info["DateEvenement"] if info is not None else pd.NaT
        if pd.isna(date_evenement):
            etat = "—"
        elif arrete is not None and date_evenement <= arrete:
            etat = "Terminé"
        elif reel > 0:
            etat = "En cours"
        else:
            etat = "Non démarré"

        statut = _statut(a_budget and ca_budget > 0, taux_budget, taux_projete, depassement, cout_budget)
        lignes.append({
            "CodeProjet": code, "Projet": nom,
            "Client": info["Client"] if info is not None else "—",
            "Metier": info["Metier"] if info is not None else "—",
            "DateEvenement": date_evenement, "Etat": etat,
            "CA_budget": ca_budget, "CA_realise": ca_realise,
            "Cout_budget": cout_budget, "Cout_reel": reel, "Reste_du": reste, "Depassement": depassement,
            "Conso_pct": reel / cout_budget * 100 if cout_budget > 0 else np.nan,
            "Marge_budget": marge_budget, "Taux_marge_budget": taux_budget,
            "Marge_projetee": marge_projetee, "Taux_marge_projetee": taux_projete,
            "Ecart_marge_pt": taux_projete - taux_budget,
            "Statut": statut, "StatutTexte": STATUT_TEXTE[statut],
        })
    return pd.DataFrame(lignes)


def totaux_portefeuille(tp):
    """Chiffres clés du portefeuille (les projets sans budget sont comptés à part, sans marge)."""
    b = tp[tp["CA_budget"] > 0]
    ca, cout_budget = b["CA_budget"].sum(), b["Cout_budget"].sum()
    reel, reste = b["Cout_reel"].sum(), b["Reste_du"].sum()
    return {
        "nb_projets": len(tp), "nb_budgetes": len(b),
        "nb_rouge": int((tp["Statut"] == STATUTS["rouge"]).sum()),
        "nb_orange": int((tp["Statut"] == STATUTS["orange"]).sum()),
        "nb_sans_budget": int((tp["Statut"] == STATUTS["sans_budget"]).sum()),
        "ca_budget": ca, "cout_budget": cout_budget, "cout_reel": reel, "reste_du": reste,
        "marge_budget": ca - cout_budget,
        "taux_marge_budget": (ca - cout_budget) / ca * 100 if ca > 0 else np.nan,
        "marge_projetee": ca - (reel + reste),
        "taux_marge_projetee": (ca - (reel + reste)) / ca * 100 if ca > 0 else np.nan,
    }


def evolution_portefeuille(budget, analytique, referentiel, fins_de_mois):
    """Chiffres clés du portefeuille à chaque fin de mois : permet de suivre la dérive d'un mois sur l'autre."""
    lignes = []
    for fin in fins_de_mois:
        tot = totaux_portefeuille(tableau_portefeuille(budget, analytique, referentiel, fin))
        lignes.append({"Mois": fin.strftime("%Y-%m"), "Fin": fin, **tot})
    return pd.DataFrame(lignes)


def depenses_fournisseurs(fec, analytique, code_projet):
    """Dépenses réelles d'un projet par fournisseur. Le fournisseur se lit sur la ligne 401 de la même écriture.

    Attention : ce sont des montants dépensés, pas des prix comparables (volumes et prestations diffèrent).
    """
    couts = analytique[(analytique["Section"] == code_projet) & analytique["CompteNum"].str.startswith("6")].copy()
    couts["Cout"] = couts["Debit"] - couts["Credit"]
    tiers = fec[fec["CompteNum"].str.startswith("401") & (fec["CompAuxNum"] != "")]
    tiers = tiers.drop_duplicates("EcritureNum")[["EcritureNum", "CompAuxNum", "CompAuxLib"]]
    couts = couts.merge(tiers, on="EcritureNum", how="left")
    couts["Fournisseur"] = couts["CompAuxLib"].fillna("Sans fournisseur (écriture d'inventaire)")
    resultat = couts.groupby("Fournisseur").agg(
        Montant=("Cout", "sum"), Factures=("PieceRef", "nunique")).sort_values("Montant", ascending=False)
    total = resultat["Montant"].sum()
    resultat["Part_pct"] = resultat["Montant"] / total * 100 if total else 0
    return resultat.reset_index()


def structure_couts(budget, analytique, codes, referentiel, arrete=None):
    """Coût projeté de chaque poste en % du CA budgété, pour comparer des projets entre eux."""
    if arrete is not None and "EcritureDate" in analytique.columns:
        analytique = analytique[analytique["EcritureDate"] <= arrete]
    colonnes = {}
    for code in codes:
        t = tableau_projet(budget, analytique, code)
        ca = budget[(budget["CodeProjet"] == code) & (budget["Nature"] == "Produit")]["BudgetHT"].sum()
        if ca > 0:
            colonnes[code] = (t["Reel"] + t["ResteDu"]) / ca * 100
    if not colonnes:
        return pd.DataFrame()
    comparaison = pd.DataFrame(colonnes).fillna(0)
    noms = budget.drop_duplicates("CompteNum").set_index("CompteNum")["Poste"]
    comparaison.index = [noms.get(c, c) for c in comparaison.index]
    return comparaison


def regrouper(tp, colonne):
    """Marge par métier ou par client : somme des projets budgétés, taux calculés sur les totaux."""
    b = tp[tp["CA_budget"] > 0]
    g = b.groupby(colonne).agg(Projets=("CodeProjet", "count"), CA_budget=("CA_budget", "sum"),
                               Cout_budget=("Cout_budget", "sum"), Cout_reel=("Cout_reel", "sum"),
                               Reste_du=("Reste_du", "sum")).reset_index()
    g["Marge_budget"] = g["CA_budget"] - g["Cout_budget"]
    g["Marge_projetee"] = g["CA_budget"] - g["Cout_reel"] - g["Reste_du"]
    g["Taux_marge_budget"] = g["Marge_budget"] / g["CA_budget"] * 100
    g["Taux_marge_projetee"] = g["Marge_projetee"] / g["CA_budget"] * 100
    return g.sort_values("Taux_marge_projetee", ascending=False)
