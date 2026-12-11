import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.lecture import lire_fec, lire_analytique, lire_budget
from src.calculs import POSTES_DIRECTS, tableau_projet, calculer_marge, synthese_mensuelle

BLEU_CLAIR, BLEU = "#A9BCD0", "#1F4E79"


def euros(valeur):
    return f"{valeur:,.0f}".replace(",", " ") + " €"


def statut(ligne):
    if ligne["Depassement"] > 0:
        return "🔴 Dépassement"
    if ligne["Reel"] > 0.8 * ligne["Budget"]:
        return "🟠 Proche du budget"
    return "🟢 Dans le budget"


st.set_page_config(page_title="Analyse de marge", page_icon="📊", layout="wide")
st.title("Analyse de marge")
st.caption("Vos fichiers restent sur cet ordinateur : aucune donnée n'est envoyée sur internet.")

onglet_global, onglet_projet, onglet_compar = st.tabs(
    ["Marge de l'agence (FEC)", "Marge par projet", "Marge comparative par projet (à venir)"])

# ---------- Onglet 1 : le FEC seul ----------
with onglet_global:
    fichier_fec = st.file_uploader("Déposez le FEC (.txt)", type=["txt"], key="fec")
    if fichier_fec is None:
        st.info("Déposez un FEC pour voir la marge de l'agence.")
    else:
        fec = lire_fec(fichier_fec)
        ecart = abs(fec["Debit"].sum() - fec["Credit"].sum())
        if ecart < 0.01:
            st.success(f"FEC équilibré : {len(fec)} lignes lues.")
        else:
            st.error(f"FEC déséquilibré : écart de {euros(ecart)}.")

        s = synthese_mensuelle(fec)
        total = s.sum()
        ca = total["Chiffre d'affaires"]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Chiffre d'affaires", euros(ca), border=True)
        c2.metric("Marge brute", euros(total["Marge brute"]), border=True)
        c3.metric("Taux de marge brute", f"{total['Marge brute'] / ca * 100:.1f} %", border=True)
        c4.metric("Résultat d'exploitation", euros(total["Résultat d'exploitation"]), border=True)

        g1, g2 = st.columns([3, 2])
        with g1:
            st.subheader("Cumul depuis le début de l'exercice")
            cumul = s[["Chiffre d'affaires", "Marge brute"]].cumsum()
            courbe = px.line(cumul.reset_index(), x="Mois", y=["Chiffre d'affaires", "Marge brute"],
                             markers=True, color_discrete_sequence=[BLEU_CLAIR, BLEU])
            courbe.update_layout(template="plotly_white", legend_title_text="", yaxis_title="",
                                 xaxis_title="", hovermode="x unified", separators=", ")
            courbe.update_yaxes(tickformat=",.0f", ticksuffix=" €")
            st.plotly_chart(courbe)
            st.caption("Lecture : la courbe foncée est le chiffre d'affaires moins les coûts directs, "
                       "additionnés depuis janvier. L'écart entre les deux courbes = les coûts directs cumulés.")            

            st.subheader("Marge brute de chaque mois")
            mensuel = s.reset_index()
            mensuel["Signe"] = mensuel["Marge brute"].apply(lambda v: "Positive" if v >= 0 else "Négative")
            barres = px.bar(mensuel, x="Mois", y="Marge brute", color="Signe",
                            color_discrete_map={"Positive": BLEU, "Négative": "#C0504D"})
            barres.update_layout(template="plotly_white", showlegend=False, yaxis_title="",
                                 xaxis_title="", separators=", ")
            barres.update_yaxes(tickformat=",.0f", ticksuffix=" €")
            st.plotly_chart(barres)  
            st.caption("Marge brute du mois = chiffre d'affaires du mois moins charges directes comptabilisées "
                       "dans le mois. Rouge : les coûts du mois dépassent le chiffre d'affaires du mois, "
                       "souvent parce qu'ils préparent un événement à venir.")            

        with g2:
            st.subheader("Où part l'argent : charges directes")
            charges = (-total[list(POSTES_DIRECTS.values())]).sort_values()
            parts = charges / charges.sum() * 100
            etiquettes = [f"{v:,.0f} € ({p:.0f} %)".replace(",", " ") for v, p in zip(charges, parts)]
            repartition = px.bar(x=charges.values, y=charges.index, orientation="h",
                                 text=etiquettes, color_discrete_sequence=[BLEU])
            repartition.update_traces(textposition="outside", cliponaxis=False)
            repartition.update_xaxes(visible=False, range=[0, charges.max() * 1.5])
            repartition.update_layout(template="plotly_white", yaxis_title="")
            st.plotly_chart(repartition)

        with st.expander("Voir le détail mensuel"):
            st.dataframe(s.round(0))

# ---------- Onglet 2 : un projet ----------
with onglet_projet:
    a, b, c = st.columns(3)
    fichier_ana = a.file_uploader("Export analytique (.txt)", type=["txt"], key="ana")
    fichier_bud = b.file_uploader("Budget du projet (.xlsx)", type=["xlsx"], key="bud")
    code_projet = c.text_input("Code projet", "P26-A")

    if st.button("Lancer l'analyse du projet", disabled=not (fichier_ana and fichier_bud)):
        st.session_state["projet_lance"] = True

    if st.session_state.get("projet_lance") and fichier_ana and fichier_bud:
        ana = lire_analytique(fichier_ana)
        bud = lire_budget(fichier_bud)
        t = tableau_projet(bud, ana, code_projet)
        m = calculer_marge(bud, t, code_projet)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("CA budgété", euros(m["ca_budget"]), border=True)
        c2.metric("Coûts réels à date", euros(m["cout_reel"]), border=True)
        c3.metric("Reste dû", euros(m["reste_du"]), border=True)
        c4.metric("Marge projetée", f"{m['taux_marge_projete']:.1f} %", border=True,
                  delta=f"{m['taux_marge_projete'] - m['taux_marge_budget']:.1f} pt vs budget")

        part = m["cout_reel"] / m["cout_budget"]
        st.progress(min(part, 1.0), text=f"Budget de coûts consommé : {part * 100:.0f} %")

        st.subheader("Budget et réel par poste")
        tri = t.sort_values("Budget")
        couleurs = ["#C0504D" if d > 0 else BLEU for d in tri["Depassement"]]
        etiquettes = [f"{r:,.0f} / {b:,.0f} €".replace(",", " ") for r, b in zip(tri["Reel"], tri["Budget"])]

        graphique = go.Figure()
        graphique.add_bar(y=tri["Poste"], x=tri["Budget"], orientation="h",
                          name="Budget", marker_color=BLEU_CLAIR)
        graphique.add_bar(y=tri["Poste"], x=tri["Reel"], orientation="h", name="Réel",
                          marker_color=couleurs, width=0.4,
                          text=etiquettes, textposition="outside", cliponaxis=False)
        graphique.update_layout(template="plotly_white", barmode="overlay", yaxis_title="",
                                legend_orientation="h", legend_y=1.1, separators=", ")
        graphique.update_xaxes(visible=False, range=[0, max(tri["Budget"].max(), tri["Reel"].max()) * 1.45])
        st.plotly_chart(graphique)       

        affichage = t.copy()
        affichage["Statut"] = affichage.apply(statut, axis=1)
        st.dataframe(
            affichage[["Poste", "Budget", "Reel", "ResteDu", "ResteDu_pct_budget", "Statut"]],
            column_config={
                "Reel": st.column_config.NumberColumn("Réel", format="%d €"),
                "Budget": st.column_config.NumberColumn("Budget", format="%d €"),
                "ResteDu": st.column_config.NumberColumn("Reste dû", format="%d €"),
                "ResteDu_pct_budget": st.column_config.NumberColumn("Reste dû / budget", format="%.0f %%"),
            },
        )
        
# ---------- Onglet 3 : aperçu de la suite ----------
with onglet_compar:
    st.info("Fonction en préparation, présentée ici à titre d'aperçu. "
            "Le graphique ci-dessous utilise des valeurs d'illustration, pas des données réelles.")

    a, b, c = st.columns(3)
    with a.container(border=True):
        st.markdown("**Comparer deux projets**")
        st.write("Par exemple deux défilés d'une même saison : marge, structure des coûts "
                 "et écart au budget, côte à côte.")
    with b.container(border=True):
        st.markdown("**Classer tous les projets**")
        st.write("Tous les projets de l'agence dans un tableau : taux de marge, "
                 "projets à risque en rouge, projets les plus rentables en tête.")
    with c.container(border=True):
        st.markdown("**Regrouper et comparer**")
        st.write("Par métier (défilés, lancements, dîners), par client ou par saison, "
                 "pour voir où l'agence gagne et où elle perd.")

    d, e = st.columns(2)
    with d.container(border=True):
        st.markdown("**Mieux chiffrer les futures missions**")
        st.write("À partir de l'historique : coût de chaque poste en % du chiffre d'affaires, "
                 "heures par projet, fourchette de budget pour un nouveau défilé.")
    with e.container(border=True):
        st.markdown("**Ce qu'il faut pour y arriver**")
        st.write("L'export analytique de tous les projets, leurs budgets, et si possible "
                 "le relevé des heures passées.")

    st.subheader("Exemple d'affichage (valeurs d'illustration)")
    exemple = pd.DataFrame({
        "Projet": ["Défilé AH – Maison A", "Défilé AH – Maison C", "Lancement parfum",
                   "Dîner joaillerie", "Exposition Dubaï", "Pop-up Noël"],
        "Marge budgétée (%)": [23, 21, 29, 33, 19, 27],
        "Marge projetée (%)": [22, 18, 30, 31, 14, 27],
    })
    long = exemple.melt(id_vars="Projet", var_name="Type", value_name="Marge (%)")
    comparaison = px.bar(long, x="Marge (%)", y="Projet", color="Type", barmode="group",
                         orientation="h", color_discrete_sequence=[BLEU_CLAIR, BLEU])
    comparaison.update_layout(template="plotly_white", legend_title_text="", yaxis_title="")
    st.plotly_chart(comparaison)
    st.caption("Illustration uniquement : ces valeurs ne proviennent d'aucun fichier.")        