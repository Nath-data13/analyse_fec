"""Commentaire de gestion : Python calcule les faits, un modèle local (Ollama) ne fait que les reformuler.

Rien ne quitte l'ordinateur : Ollama tourne sur localhost. Sans Ollama, un commentaire à base de règles prend le relais.
"""
import requests

URL_OLLAMA = "http://localhost:11434"
MODELES_PREFERES = ["mistral", "llama3.2", "llama3.1", "qwen2.5", "gemma2"]

CONSIGNE = (
    "Tu es contrôleur de gestion dans une agence événementielle. Rédige en français, en 5 phrases maximum, "
    "un commentaire clair pour une direction à partir des faits ci-dessous. "
    "Utilise UNIQUEMENT les chiffres fournis, ne calcule rien, n'invente aucune cause. "
    "Ton factuel, sans emphase.\n\nFAITS :\n"
)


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
        faits.append(f"{len(rouges)} projet(s) ont une marge projetée dégradée d'au moins 3 points ; les plus touchés : {liste}.")
    else:
        faits.append("Aucun projet n'a de marge projetée dégradée de plus de 3 points.")
    if tot["nb_sans_budget"]:
        sans = tp[tp["StatutTexte"] == "Sans budget"]
        faits.append(f"{tot['nb_sans_budget']} projet(s) engagent des coûts sans budget ({montant(sans['Cout_reel'].sum())}) : "
                     + ", ".join(sans["CodeProjet"]) + ".")
    meilleurs = tp[tp["Taux_marge_projetee"].notna()].sort_values("Taux_marge_projetee", ascending=False).head(1)
    for r in meilleurs.itertuples():
        faits.append(f"Meilleure marge projetée : {r.CodeProjet} ({r.Projet}) à {r.Taux_marge_projetee:.1f} %.")
    if resultats_controles:
        alertes = [r for r in resultats_controles if r["Statut"] in ("⚠️ À vérifier", "❌ Erreur")]
        if alertes:
            faits.append(f"{len(alertes)} contrôle(s) qualité à traiter : " + " ; ".join(r["Controle"] for r in alertes[:4]) + ".")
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


def commentaire_simple(faits):
    """Commentaire sans modèle : les faits, mis en forme."""
    return "\n".join(f"• {f}" for f in faits)


def modele_disponible():
    """Nom du modèle Ollama à utiliser, ou None si Ollama n'est pas lancé / sans modèle."""
    try:
        reponse = requests.get(f"{URL_OLLAMA}/api/tags", timeout=1.5)
        installes = [m["name"] for m in reponse.json().get("models", [])]
    except (requests.RequestException, ValueError):
        return None
    for prefere in MODELES_PREFERES:
        for nom in installes:
            if nom.startswith(prefere):
                return nom
    return installes[0] if installes else None


def commentaire_llm(faits, modele):
    """Demande au modèle local de reformuler les faits. Retourne None en cas d'échec."""
    try:
        reponse = requests.post(f"{URL_OLLAMA}/api/chat", timeout=120, json={
            "model": modele, "stream": False, "options": {"temperature": 0.2},
            "messages": [{"role": "user", "content": CONSIGNE + "\n".join(f"- {f}" for f in faits)}]})
        reponse.raise_for_status()
        texte = reponse.json()["message"]["content"].strip()
        return texte or None
    except (requests.RequestException, KeyError, ValueError):
        return None


def generer_commentaire(faits):
    """(texte, source). Essaie le modèle local, sinon retombe sur le commentaire à base de règles."""
    modele = modele_disponible()
    if modele:
        texte = commentaire_llm(faits, modele)
        if texte:
            return texte, f"Reformulé par le modèle local « {modele} » : à relire avant diffusion."
    return commentaire_simple(faits), "Commentaire automatique à base de règles (Ollama non disponible)."
