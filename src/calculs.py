import pandas as pd
# le réel par compte
def calculer_reel(analytique, code_projet):
    projet = analytique[analytique["Section"] == code_projet].copy()
    projet = projet[projet["CompteNum"].str.startswith("6")]
    projet["Cout"] = projet["Debit"]-projet["Credit"]
    return projet.groupby("CompteNum")["Cout"].sum()

# le tableau budget, réel et reste du
def tableau_projet(budget, analytique, code_projet):
    charges = budget[(budget["CodeProjet"] == code_projet) & (budget["Nature"] == "Charge")]
    t = charges.set_index("CompteNum")[["Poste", "BudgetHT"]].rename(columns={"BudgetHT": "Budget"})
    t = t.join(calculer_reel(analytique, code_projet).rename("Reel"), how="outer")
    t["Poste"] = t["Poste"].fillna("HORS BUDGET")
    t[["Budget", "Reel"]] = t[["Budget", "Reel"]].fillna(0)

    t["ResteDu"] = (t["Budget"] - t["Reel"]).clip(lower=0)
    t["Depassement"] = (t["Reel"] - t["Budget"]).clip(lower=0)
    t["ResteDu_pct_budget"] = (t["ResteDu"] / t["Budget"] * 100).where(t["Budget"] > 0, 0)
    t["Part_reste_total"] = t["ResteDu"] / t["ResteDu"].sum() * 100
    return t.round(2)

# la marge
def calculer_marge(budget, t, code_projet):
    ca = budget[(budget["CodeProjet"] == code_projet) & (budget["Nature"] == "Produit")]["BudgetHT"].sum()
    cout_projete = t["Reel"].sum() + t["ResteDu"].sum()
    return {
        "ca_budget": ca,
        "cout_budget": t["Budget"].sum(),
        "cout_reel": t["Reel"].sum(),
        "reste_du": t["ResteDu"].sum(),
        "marge_budget": ca - t["Budget"].sum(),
        "taux_marge_budget": (ca - t["Budget"].sum()) / ca * 100,
        "marge_projetee": ca - cout_projete,
        "taux_marge_projete": (ca - cout_projete) / ca * 100,
    }

# Un dictionnaire ({clé: valeur}) fait correspondre chaque début de compte à un nom. On le met en haut du fichier : si classement différent des comptes, c'est le seul endroit à modifier.
# postes et classements des comptes
POSTES_DIRECTS = {
    "604": "Décors et fabrication",
    "611": "Sous-traitance technique",
    "6135": "Lieux et matériel",
    "6226": "Freelances",
    "624": "Transport et logistique",
    "625": "Voyages et réceptions",
}

def poste_du_compte(compte):
    for prefixe, nom in POSTES_DIRECTS.items():
        if compte.startswith(prefixe):
            return nom
    if compte.startswith("6"):
        return "Frais de structure"
    if compte.startswith("7"):
        return "Chiffre d'affaires"
    return None

# synthése par mois
def synthese_mensuelle(fec):
    f = fec.copy()
    f["Poste"] = f["CompteNum"].apply(poste_du_compte)
    f = f[f["Poste"].notna()]
    f["Montant"] = f["Credit"] - f["Debit"]
    f["Mois"] = f["EcritureDate"].dt.to_period("M").astype(str)

    colonnes = ["Chiffre d'affaires"] + list(POSTES_DIRECTS.values()) + ["Frais de structure"]
    s = f.pivot_table(index="Mois", columns="Poste", values="Montant",
                      aggfunc="sum", fill_value=0).reindex(columns=colonnes, fill_value=0)

    directs = list(POSTES_DIRECTS.values())
    s["Marge brute"] = s["Chiffre d'affaires"] + s[directs].sum(axis=1)
    s["Résultat d'exploitation"] = s["Marge brute"] + s["Frais de structure"]
    return s
#Le montant est le crédit moins le débit : les produits sont positifs et les charges négatives, donc la marge se calcule par une simple addition. pivot_table fait un tableau croisé comme dans Excel (mois en lignes, postes en colonnes), et reindex garantit que toutes les colonnes existent, même vides.

# teste
if __name__ == "__main__":
    from lecture import lire_analytique, lire_budget
    from lecture import lire_fec
    
    fec = lire_fec("data/999999999FEC20261231.txt")
    s = synthese_mensuelle(fec)
    print(s.sum().round(0))
    ana = lire_analytique("data/ANALYTIQUE_P26-A_2026.txt")
    bud = lire_budget("data/BUDGET_P26-A.xlsx")
    t = tableau_projet(bud, ana, "P26-A")
    pd.set_option("display.width", 200)
    print(t)
    for cle, valeur in calculer_marge(bud, t, "P26-A").items():
        print(f"{cle:20}", f"{valeur:,.2f}")