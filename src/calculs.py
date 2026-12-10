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

# teste
# teste
if __name__ == "__main__":
    from lecture import lire_analytique, lire_budget

    ana = lire_analytique("data/ANALYTIQUE_P26-A_2026.txt")
    bud = lire_budget("data/BUDGET_P26-A.xlsx")
    t = tableau_projet(bud, ana, "P26-A")
    pd.set_option("display.width", 200)
    print(t)
    for cle, valeur in calculer_marge(bud, t, "P26-A").items():
        print(f"{cle:20}", f"{valeur:,.2f}")