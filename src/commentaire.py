"""Synthèse automatique : Python calcule les faits, puis les met en phrases. Aucun modèle de langage."""


def pluriel(n, mot):
    return f"{n} {mot}{'s' if n > 1 else ''}"


def montant(valeur):
    return f"{valeur:,.0f}".replace(",", " ") + " €"


def faits_portefeuille(tot, tp, resultats_controles=None, arrete_libelle=""):
    faits = [f"Situation arrêtée à {arrete_libelle} : {tot['nb_projets']} projets suivis, dont {tot['nb_budgetes']} avec budget."]
    faits.append(f"Chiffre d'affaires budgété du portefeuille : {montant(tot['ca_budget'])}. "
                 f"Marge budgétée : {montant(tot['marge_budget'])} ({tot['taux_marge_budget']:.1f} %). "
                 f"Marge projetée : {montant(tot['marge_projetee'])} ({tot['taux_marge_projetee']:.1f} %), "
                 f"soit {tot['taux_marge_projetee'] - tot['taux_marge_budget']:+.1f} point par rapport au budget.")
    faits.append(f"Coûts réels à date : {montant(tot['cout_reel'])} ; reste dû sur les budgets : {montant(tot['reste_du'])}.")
    rouges = tp[tp["StatutTexte"] == "Marge dégradée"].sort_values("Ecart_marge_pt")
    if len(rouges):
        liste = ", ".join(f"{r.CodeProjet} ({r.Projet}, {r.Ecart_marge_pt:+.1f} pt)" for r in rouges.head(3).itertuples())
        n = len(rouges)
        faits.append(f"{pluriel(n, 'projet')} {'ont' if n > 1 else 'a'} une marge projetée dégradée d'au moins 3 points ; "
                     f"les plus touchés : {liste}.")
    else:
        faits.append("Aucun projet n'a de marge projetée dégradée de plus de 3 points.")
    if tot["nb_sans_budget"]:
        sans = tp[tp["StatutTexte"] == "Sans budget"]
        n = tot["nb_sans_budget"]
        faits.append(f"{pluriel(n, 'projet')} {'engagent' if n > 1 else 'engage'} des coûts sans budget "
                     f"({montant(sans['Cout_reel'].sum())}) : " + ", ".join(sans["CodeProjet"]) + ".")
    meilleurs = tp[tp["Taux_marge_projetee"].notna()].sort_values("Taux_marge_projetee", ascending=False).head(1)
    for r in meilleurs.itertuples():
        faits.append(f"Meilleure marge projetée : {r.CodeProjet} ({r.Projet}) à {r.Taux_marge_projetee:.1f} %.")
    if resultats_controles:
        alertes = [r for r in resultats_controles if r["Statut"] in ("⚠️ À vérifier", "❌ Erreur")]
        if alertes:
            faits.append(f"{pluriel(len(alertes), 'contrôle')} qualité à traiter : "
                         + " ; ".join(r["Controle"] for r in alertes[:4]) + ".")
    return faits


def faits_projet(ligne, t, fournisseurs=None):
    faits = [f"Projet {ligne['CodeProjet']} ({ligne['Projet']}), état : {ligne['Etat']}."]
    faits.append(f"Chiffre d'affaires budgété : {montant(ligne['CA_budget'])}. "
                 f"Coûts réels à date : {montant(ligne['Cout_reel'])} sur un budget de {montant(ligne['Cout_budget'])} "
                 f"({ligne['Conso_pct']:.0f} % consommé).")
    faits.append(f"Marge budgétée : {ligne['Taux_marge_budget']:.1f} %. Marge projetée (réel + reste dû) : "
                 f"{ligne['Taux_marge_projetee']:.1f} %, soit {ligne['Ecart_marge_pt']:+.1f} point.")
    depasses = t[t["Depassement"] > 0].sort_values("Depassement", ascending=False)
    if len(depasses):
        faits.append("Postes au-delà du budget : " + ", ".join(
            f"{p} (+{montant(d)})" for p, d in zip(depasses["Poste"].head(3), depasses["Depassement"].head(3))) + ".")
    reste = t[t["ResteDu"] > 0].sort_values("ResteDu", ascending=False)
    if len(reste) and ligne["Reste_du"] > 0:
        faits.append(f"Reste dû total {montant(ligne['Reste_du'])} ; le plus important : {reste['Poste'].iloc[0]} "
                     f"({montant(reste['ResteDu'].iloc[0])}, {reste['ResteDu_pct_budget'].iloc[0]:.0f} % de son budget).")
    if fournisseurs is not None and len(fournisseurs):
        premier = fournisseurs.iloc[0]
        faits.append(f"Premier fournisseur par montant dépensé : {premier['Fournisseur']} "
                     f"({montant(premier['Montant'])}, {premier['Part_pct']:.0f} % des coûts).")
    return faits


def synthese_texte(faits):
    """Les faits, mis en forme en puces."""
    return "\n".join(f"• {f}" for f in faits)
