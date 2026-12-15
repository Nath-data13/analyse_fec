from pathlib import Path

import pandas as pd
import streamlit as st

from src import graphiques as g
from src.calculs import POSTES_DIRECTS, synthese_mensuelle, tableau_projet
from src.commentaire import faits_portefeuille, faits_projet, generer_commentaire
from src.controles import ALERTE, ERREUR, lancer_controles, resume_controles
from src.export import construire_rapport
from src.lecture import lire_analytique, lire_budget, lire_fec
from src.portefeuille import (STATUTS, depenses_fournisseurs, evolution_portefeuille, referentiel_depuis_budget,
                              regrouper, structure_couts, tableau_portefeuille, totaux_portefeuille)

DATA = Path(__file__).parent / "data"
EXEMPLE = ("999999999FEC20261231.txt", "ANALYTIQUE_PORTEFEUILLE_2026.txt", "BUDGET_PORTEFEUILLE_2026.xlsx")
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]


def euros(valeur):
    return f"{valeur:,.0f}".replace(",", " ") + " €"


def pct(valeur):
    return "—" if pd.isna(valeur) else f"{valeur:.1f} %"


def libelle_mois(date):
    return f"{MOIS[date.month - 1]} {date.year}"


def statut_poste(ligne):
    if ligne["Depassement"] > 0:
        return "🔴 Dépassement"
    if ligne["Reel"] > 0.8 * ligne["Budget"]:
        return "🟠 Proche du budget"
    return "🟢 Dans le budget"


def charger(f_fec, f_ana, f_bud):
    """Lit les fichiers déposés. Tout est calculé en local, aucune donnée ne sort de l'ordinateur."""
    fec = lire_fec(f_fec)
    donnees = {"fec": fec, "ana": None, "bud": None, "ref": None}
    if f_ana is not None and f_bud is not None:
        donnees["ana"], donnees["bud"] = lire_analytique(f_ana), lire_budget(f_bud)
        donnees["ref"] = referentiel_depuis_budget(donnees["bud"], donnees["ana"])
    fins = [p.end_time.normalize() for p in sorted(fec["EcritureDate"].dt.to_period("M").unique())]
    donnees["fins"] = fins
    if donnees["ana"] is not None:
        donnees["evolution"] = evolution_portefeuille(donnees["bud"], donnees["ana"], donnees["ref"], fins)
    return donnees


st.set_page_config(page_title="Analyse de marge", page_icon="📊", layout="wide")
st.title("Analyse de marge")
st.caption("Vos fichiers restent sur cet ordinateur : aucune donnée n'est envoyée sur internet.")

# ======================= Barre latérale : les données =======================
with st.sidebar:
    st.header("1. Les données")
    source = st.radio("Source", ["Données fictives d'exemple", "Mes exports Sage"], label_visibility="collapsed")
    if source == "Mes exports Sage":
        f_fec = st.file_uploader("FEC (.txt)", type=["txt"])
        f_ana = st.file_uploader("Export analytique (.txt)", type=["txt"])
        f_bud = st.file_uploader("Budgets des projets (.xlsx)", type=["xlsx"])
        pret = f_fec is not None
    else:
        f_fec, f_ana, f_bud = [DATA / n for n in EXEMPLE]
        pret = True
        st.caption("Portefeuille de 18 projets, données entièrement inventées (SIREN 999999999).")

    if st.button("Lancer l'analyse", type="primary", disabled=not pret, width="stretch"):
        try:
            st.session_state["donnees"] = charger(f_fec, f_ana, f_bud)
            st.session_state.pop("commentaires", None)
            st.session_state.pop("arrete", None)
        except Exception as erreur:   # fichier du mauvais type, colonnes absentes, encodage...
            st.session_state.pop("donnees", None)
            st.error(f"Lecture impossible : {erreur}")

donnees = st.session_state.get("donnees")
if donnees is None:
    st.subheader("Comment ça marche")
    a, b, c = st.columns(3)
    a.container(border=True).markdown("**1. Déposez vos exports**  \nFEC, export analytique et budgets "
                                      "depuis Sage 100 (ou choisissez les données d'exemple).")
    b.container(border=True).markdown("**2. Lancez l'analyse**  \nMarge de l'agence, marge de chaque projet, "
                                      "reste dû et contrôles qualité, en quelques secondes.")
    c.container(border=True).markdown("**3. Choisissez le mois d'arrêté**  \nRevoyez la situation à chaque clôture "
                                      "et téléchargez le reporting mensuel en Excel.")
    st.stop()

fec, ana, bud, ref = donnees["fec"], donnees["ana"], donnees["bud"], donnees["ref"]
fins = donnees["fins"]
avec_projets = ana is not None

with st.sidebar:
    st.header("2. Mois d'arrêté")
    arrete = st.selectbox("Situation arrêtée à fin de", fins, index=len(fins) - 1, format_func=libelle_mois,
                          label_visibility="collapsed", key="arrete")
    precedent = fins[fins.index(arrete) - 1] if fins.index(arrete) > 0 else None

# ======================= Calculs communs =======================
fec_a = fec[fec["EcritureDate"] <= arrete]
synthese = synthese_mensuelle(fec_a)
if avec_projets:
    ana_a = ana[ana["EcritureDate"] <= arrete] if "EcritureDate" in ana.columns else ana
    tp = tableau_portefeuille(bud, ana, ref, arrete)
    tot = totaux_portefeuille(tp)
    tot_prec = totaux_portefeuille(tableau_portefeuille(bud, ana, ref, precedent)) if precedent is not None else None
    resultats = lancer_controles(fec_a, ana_a, bud, tp)
else:
    tp = tot = tot_prec = ana_a = None
    resultats = lancer_controles(fec_a)
nb_alertes = sum(r["Statut"] in (ALERTE, ERREUR) for r in resultats)
commentaires = st.session_state.setdefault("commentaires", {})

tab_agence, tab_portefeuille, tab_projet, tab_controles, tab_rapport = st.tabs(
    ["Marge de l'agence", "Portefeuille de projets", "Fiche projet", f"Contrôles qualité ({nb_alertes})",
     "Reporting mensuel"])

# ======================= Onglet 1 : l'agence (FEC seul) =======================
with tab_agence:
    total = synthese.sum()
    ca = total["Chiffre d'affaires"]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Chiffre d'affaires", euros(ca), border=True)
    c2.metric("Marge brute", euros(total["Marge brute"]), border=True)
    c3.metric("Taux de marge brute", pct(total["Marge brute"] / ca * 100) if ca else "—", border=True)
    c4.metric("Résultat d'exploitation", euros(total["Résultat d'exploitation"]), border=True)
    st.caption(f"Du 1er janvier à fin {libelle_mois(arrete)}. Le chiffre d'affaires est constaté à la date de "
               "l'événement ; les coûts engagés avant un événement sont mis en charges constatées d'avance (cut-off) "
               "puis repris le mois de l'événement. La marge d'un mois est donc celle des événements du mois.")

    g1, g2 = st.columns([3, 2])
    with g1:
        st.subheader("Cumul depuis le début de l'exercice")
        st.plotly_chart(g.courbe_cumul(synthese))
        st.caption("La courbe foncée = chiffre d'affaires moins coûts directs, additionnés depuis janvier. "
                   "L'écart entre les deux courbes = les coûts directs cumulés.")
        st.subheader("Marge brute de chaque mois")
        st.plotly_chart(g.barres_mensuelles(synthese))
        st.caption("Marge du mois = chiffre d'affaires des événements du mois moins leurs coûts directs. "
                   "Un mois sans événement a peu de marge ; rouge = événement perdant de l'argent.")
    with g2:
        st.subheader("Où part l'argent : charges directes")
        st.plotly_chart(g.repartition_charges((-total[list(POSTES_DIRECTS.values())]).sort_values()))
    with st.expander("Voir le détail mensuel"):
        st.dataframe(synthese.round(0))

# ======================= Onglet 2 : le portefeuille =======================
with tab_portefeuille:
    if not avec_projets:
        st.info("Ajoutez l'export analytique et les budgets pour suivre la marge projet par projet.")
    else:
        st.subheader(f"Portefeuille à fin {libelle_mois(arrete)}")
        d_marge = (tot["taux_marge_projetee"] - tot_prec["taux_marge_projetee"]) if tot_prec else None
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("CA budgété", euros(tot["ca_budget"]), border=True)
        k2.metric("Marge budgétée", pct(tot["taux_marge_budget"]), border=True)
        k3.metric("Marge projetée", pct(tot["taux_marge_projetee"]), border=True,
                  delta=None if d_marge is None else f"{d_marge:+.1f} pt vs mois précédent")
        k4.metric("Coûts réels / reste dû", f"{euros(tot['cout_reel'])}", border=True,
                  delta=f"reste dû {euros(tot['reste_du'])}", delta_color="off")
        k5.metric("Projets à risque", f"{tot['nb_rouge']} 🔴  {tot['nb_orange']} 🟠", border=True,
                  delta=f"{tot['nb_sans_budget']} sans budget" if tot["nb_sans_budget"] else None,
                  delta_color="off")
        st.caption("Marge projetée = chiffre d'affaires budgété moins (coûts réels + reste dû sur chaque poste). "
                   "Un poste en dépassement n'est jamais compensé par l'économie d'un autre. "
                   "Les projets sans budget sont comptés à part.")

        f1, f2, f3, f4 = st.columns(4)
        sel_client = f1.multiselect("Client", sorted(tp["Client"].unique()))
        sel_metier = f2.multiselect("Métier", sorted(tp["Metier"].unique()))
        sel_etat = f3.multiselect("État", sorted(tp["Etat"].unique()))
        sel_statut = f4.multiselect("Statut", list(STATUTS.values()))
        tp_f = tp
        for colonne, choix in (("Client", sel_client), ("Metier", sel_metier), ("Etat", sel_etat), ("Statut", sel_statut)):
            if choix:
                tp_f = tp_f[tp_f[colonne].isin(choix)]

        if tp_f.empty:
            st.warning("Aucun projet ne correspond à ces filtres.")
        else:
            gauche, droite = st.columns([3, 2])
            with gauche:
                st.markdown("**Marge de chaque projet** (budgétée en clair, projetée en couleur du statut)")
                st.plotly_chart(g.marges_par_projet(tp_f))
            with droite:
                regroupement = st.radio("Regrouper par", ["Métier", "Client"], horizontal=True)
                colonne = "Metier" if regroupement == "Métier" else "Client"
                groupe = regrouper(tp_f, colonne)
                if len(groupe):
                    st.plotly_chart(g.marge_par_groupe(groupe, colonne))
                    st.dataframe(groupe[[colonne, "Projets", "CA_budget", "Taux_marge_budget", "Taux_marge_projetee"]],
                                 hide_index=True, column_config={
                        "CA_budget": st.column_config.NumberColumn("CA budgété", format="%.0f €"),
                        "Taux_marge_budget": st.column_config.NumberColumn("Marge budgétée", format="%.1f %%"),
                        "Taux_marge_projetee": st.column_config.NumberColumn("Marge projetée", format="%.1f %%")})

            st.markdown("**Tous les projets** (les plus dégradés en premier)")
            st.dataframe(
                tp_f.sort_values("Ecart_marge_pt")[["Statut", "CodeProjet", "Projet", "Client", "Metier", "Etat",
                                                   "DateEvenement", "CA_budget", "Cout_budget", "Cout_reel",
                                                   "Conso_pct", "Taux_marge_budget", "Taux_marge_projetee",
                                                   "Ecart_marge_pt"]],
                hide_index=True, column_config={
                    "CodeProjet": "Code", "Metier": "Métier", "Etat": "État",
                    "DateEvenement": st.column_config.DateColumn("Événement", format="DD/MM/YYYY"),
                    "CA_budget": st.column_config.NumberColumn("CA budgété", format="%.0f €"),
                    "Cout_budget": st.column_config.NumberColumn("Coûts budgétés", format="%.0f €"),
                    "Cout_reel": st.column_config.NumberColumn("Coûts réels", format="%.0f €"),
                    "Conso_pct": st.column_config.ProgressColumn("Budget consommé", format="%.0f %%",
                                                                 min_value=0, max_value=120),
                    "Taux_marge_budget": st.column_config.NumberColumn("Marge budgétée", format="%.1f %%"),
                    "Taux_marge_projetee": st.column_config.NumberColumn("Marge projetée", format="%.1f %%"),
                    "Ecart_marge_pt": st.column_config.NumberColumn("Écart (pt)", format="%+.1f")})

        with st.expander("Comment la marge du portefeuille a évolué à chaque clôture"):
            ev = donnees["evolution"]
            ev = ev[ev["Fin"] <= arrete]
            st.plotly_chart(g.evolution_marge(ev))
            st.caption("Les budgets sont fixes : la marge projetée baisse quand des postes dépassent leur budget. "
                       "L'écart entre les deux courbes est la dérive accumulée.")

        with st.expander("Comparer des projets entre eux"):
            budgetes = tp[tp["CA_budget"] > 0]
            defaut = list(budgetes.sort_values("Ecart_marge_pt")["CodeProjet"].head(2))
            choisis = st.multiselect("Projets à comparer (2 à 5)", list(budgetes["CodeProjet"]), default=defaut,
                                     max_selections=5)
            if len(choisis) >= 2:
                comparaison = structure_couts(bud, ana, choisis, ref, arrete)
                st.plotly_chart(g.structure_comparee(comparaison))
                st.caption("Coût projeté de chaque poste en % du chiffre d'affaires budgété du projet.")
                st.dataframe(tp[tp["CodeProjet"].isin(choisis)].set_index("CodeProjet")[
                    ["Projet", "Metier", "CA_budget", "Taux_marge_budget", "Taux_marge_projetee", "Ecart_marge_pt"]],
                    column_config={"Metier": "Métier",
                                   "CA_budget": st.column_config.NumberColumn("CA budgété", format="%.0f €"),
                                   "Taux_marge_budget": st.column_config.NumberColumn("Marge budgétée", format="%.1f %%"),
                                   "Taux_marge_projetee": st.column_config.NumberColumn("Marge projetée", format="%.1f %%"),
                                   "Ecart_marge_pt": st.column_config.NumberColumn("Écart (pt)", format="%+.1f")})
            else:
                st.info("Choisissez au moins deux projets.")

# ======================= Onglet 3 : un projet =======================
with tab_projet:
    if not avec_projets:
        st.info("Ajoutez l'export analytique et les budgets pour ouvrir la fiche d'un projet.")
    else:
        libelles = {r.CodeProjet: f"{r.CodeProjet} — {r.Projet}" for r in tp.itertuples()}
        codes = list(libelles)
        code = st.selectbox("Projet", codes, index=codes.index("P26-A") if "P26-A" in codes else 0,
                            format_func=libelles.get)
        ligne = tp[tp["CodeProjet"] == code].iloc[0]
        entete = " · ".join(x for x in [ligne["Client"], ligne["Metier"], ligne["Etat"]] if x and x != "—")
        if pd.notna(ligne["DateEvenement"]):
            entete += f" · événement le {ligne['DateEvenement']:%d/%m/%Y}"
        st.caption(entete)

        if ligne["CA_budget"] <= 0:
            st.warning(f"Ce projet n'a pas de budget : {euros(ligne['Cout_reel'])} de coûts engagés ne peuvent pas "
                       "être comparés. Saisissez son budget pour suivre sa marge.")
        else:
            t = tableau_projet(bud, ana_a, code)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("CA budgété", euros(ligne["CA_budget"]), border=True)
            c2.metric("Coûts réels à date", euros(ligne["Cout_reel"]), border=True)
            c3.metric("Reste dû", euros(ligne["Reste_du"]), border=True)
            c4.metric("Marge projetée", pct(ligne["Taux_marge_projetee"]), border=True,
                      delta=f"{ligne['Ecart_marge_pt']:+.1f} pt vs budget")
            st.progress(min(ligne["Cout_reel"] / ligne["Cout_budget"], 1.0),
                        text=f"Budget de coûts consommé : {ligne['Conso_pct']:.0f} %")
            if ligne["CA_realise"] > 0:
                st.caption(f"Chiffre d'affaires déjà constaté : {euros(ligne['CA_realise'])} "
                           f"→ marge réalisée {euros(ligne['CA_realise'] - ligne['Cout_reel'])}.")

            st.subheader("Budget et réel par poste")
            st.plotly_chart(g.jauge_postes(t))
            affichage = t.copy()
            affichage["Statut"] = affichage.apply(statut_poste, axis=1)
            st.dataframe(affichage[["Poste", "Budget", "Reel", "ResteDu", "ResteDu_pct_budget", "Statut"]],
                         column_config={
                             "Reel": st.column_config.NumberColumn("Réel", format="%.0f €"),
                             "Budget": st.column_config.NumberColumn("Budget", format="%.0f €"),
                             "ResteDu": st.column_config.NumberColumn("Reste dû", format="%.0f €"),
                             "ResteDu_pct_budget": st.column_config.NumberColumn("Reste dû / budget", format="%.0f %%")})

            fournisseurs = depenses_fournisseurs(fec_a, ana_a, code)
            with st.expander("Dépenses par fournisseur"):
                if fournisseurs.empty:
                    st.write("Aucune dépense à cette date.")
                else:
                    st.plotly_chart(g.barres_fournisseurs(fournisseurs))
                    st.caption("Montants dépensés, pas des tarifs : comparer des prix suppose des volumes et des "
                               "prestations identiques, que le FEC ne contient pas.")

            cle = f"projet|{code}|{arrete:%Y-%m}"
            if st.button("Générer l'explication du projet", key=f"btn_{cle}"):
                with st.spinner("Rédaction en local…"):
                    commentaires[cle] = generer_commentaire(faits_projet(ligne, t, fournisseurs))
            if cle in commentaires:
                texte, source_commentaire = commentaires[cle]
                st.markdown(texte)
                st.caption(source_commentaire)

# ======================= Onglet 4 : contrôles qualité =======================
with tab_controles:
    st.subheader("Contrôles qualité")
    st.caption("Ces vérifications repèrent ce qui fausserait l'analyse : écritures déséquilibrées, doublons, "
               "charges non imputées à un projet, projets sans budget…")
    for r in resultats:
        couleur = ":red" if r["Statut"] == ERREUR else (":orange" if r["Statut"] == ALERTE else "")
        titre = f"{r['Statut']}  {r['Controle']}" + (f" ({r['Nombre']})" if r["Nombre"] else "")
        with st.expander(titre, expanded=r["Statut"] in (ALERTE, ERREUR) and r["Nombre"] <= 3):
            st.write(r["Explication"])
            if r["Detail"] is not None and not r["Detail"].empty:
                st.dataframe(r["Detail"], hide_index=True)

# ======================= Onglet 5 : reporting mensuel =======================
with tab_rapport:
    st.subheader(f"Reporting de marge — {libelle_mois(arrete)}")
    if not avec_projets:
        st.info("Le reporting complet nécessite l'export analytique et les budgets.")
    else:
        cle = f"portefeuille|{arrete:%Y-%m}"
        if st.button("Générer le commentaire de gestion", key=f"btn_{cle}"):
            with st.spinner("Rédaction en local…"):
                commentaires[cle] = generer_commentaire(
                    faits_portefeuille(tot, tp, resultats, libelle_mois(arrete)))
        texte, source_commentaire = commentaires.get(cle, ("", ""))
        if texte:
            st.markdown(texte)
            st.caption(source_commentaire)
        else:
            st.info("Générez le commentaire pour l'inclure dans le fichier Excel (facultatif).")

        rapport = construire_rapport(libelle_mois(arrete), tot, synthese, tp, resultats, texte, source_commentaire)
        st.download_button("Télécharger le reporting (Excel)", rapport, file_name=f"reporting_marge_{arrete:%Y-%m}.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
        st.caption("Le classeur contient la synthèse, la marge de chaque projet, la marge mensuelle de l'agence "
                   "et les contrôles qualité. Le commentaire est reformulé par un modèle local (Ollama) s'il est "
                   "installé ; sinon un commentaire à base de règles est utilisé. À relire avant diffusion.")
