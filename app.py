import streamlit as st

from src.lecture import lire_analytique, lire_budget
from src.calculs import tableau_projet, calculer_marge

# une petite fonction pour écrire les montants à la française.
def euros(valeur):
    return f"{valeur:,.0f}".replace(",", " ") + " €"

# la page et le bouton.
st.set_page_config(page_title="Analyse de marge", layout="wide")
st.title("Analyse de marge : projet A")

if st.button("Lancer l'analyse"):
    ana = lire_analytique("data/ANALYTIQUE_P26-A_2026.txt")
    bud = lire_budget("data/BUDGET_P26-A.xlsx")
    t = tableau_projet(bud, ana, "P26-A")
    m = calculer_marge(bud, t, "P26-A")

# les quatre tuiles et le tableau, à la suite, dans le même if. st.columns(4) crée 4 colonnes côte à côte, et metric affiche une tuile de chiffre avec une flèche de variation.
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("CA budgété", euros(m["ca_budget"]))
    c2.metric("Coûts réels à date", euros(m["cout_reel"]))
    c3.metric("Reste dû", euros(m["reste_du"]))
    c4.metric("Marge projetée", f"{m['taux_marge_projete']:.1f} %",
              delta=f"{m['taux_marge_projete'] - m['taux_marge_budget']:.1f} pt vs budget")

    st.dataframe(t)

# streamlit run app.py 