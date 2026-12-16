"""Graphiques Plotly de l'application (un graphique = une fonction qui retourne une figure)."""
import plotly.express as px
import plotly.graph_objects as go

BLEU_CLAIR, BLEU, ROUGE, ORANGE, VERT, GRIS = "#A9BCD0", "#1F4E79", "#C0504D", "#E69F00", "#4C9A6A", "#8A94A0"
COULEURS_STATUT = {"Marge dégradée": ROUGE, "À surveiller": ORANGE, "Dans le budget": VERT, "Sans budget": GRIS}


def _style(fig, **extra):
    fig.update_layout(template="plotly_white", separators=", ", margin=dict(t=30, b=10), **extra)
    return fig


def courbe_cumul(s):
    cumul = s[["Chiffre d'affaires", "Marge brute"]].cumsum().reset_index()
    fig = px.line(cumul, x="Mois", y=["Chiffre d'affaires", "Marge brute"], markers=True,
                  color_discrete_sequence=[BLEU_CLAIR, BLEU])
    fig.update_yaxes(tickformat=",.0f", ticksuffix=" €")
    return _style(fig, legend_title_text="", yaxis_title="", xaxis_title="", hovermode="x unified")


def barres_mensuelles(s):
    m = s.reset_index()
    m["Signe"] = m["Marge brute"].apply(lambda v: "Positive" if v >= 0 else "Négative")
    fig = px.bar(m, x="Mois", y="Marge brute", color="Signe",
                 color_discrete_map={"Positive": BLEU, "Négative": ROUGE})
    fig.update_yaxes(tickformat=",.0f", ticksuffix=" €")
    return _style(fig, showlegend=False, yaxis_title="", xaxis_title="")


def repartition_charges(charges):
    parts = charges / charges.sum() * 100
    etiquettes = [f"{v:,.0f} € ({p:.0f} %)".replace(",", " ") for v, p in zip(charges, parts)]
    fig = px.bar(x=charges.values, y=charges.index, orientation="h", text=etiquettes, color_discrete_sequence=[BLEU])
    fig.update_traces(textposition="outside", cliponaxis=False, width=0.35)
    fig.update_xaxes(visible=False, range=[0, charges.max() * 1.5])
    return _style(fig, yaxis_title="", height=max(260, 55 * len(charges)))


def jauge_postes(t):
    """Barre claire = budget, barre fine = réel (rouge si le poste dépasse son budget)."""
    tri = t.sort_values("Budget")
    couleurs = [ROUGE if d > 0 else BLEU for d in tri["Depassement"]]
    etiquettes = [f"{r:,.0f} / {b:,.0f} €".replace(",", " ") for r, b in zip(tri["Reel"], tri["Budget"])]
    fig = go.Figure()
    fig.add_bar(y=tri["Poste"], x=tri["Budget"], orientation="h", name="Budget", marker_color=BLEU_CLAIR)
    fig.add_bar(y=tri["Poste"], x=tri["Reel"], orientation="h", name="Réel", marker_color=couleurs, width=0.4,
                text=etiquettes, textposition="outside", cliponaxis=False)
    fig.update_xaxes(visible=False, range=[0, max(tri["Budget"].max(), tri["Reel"].max()) * 1.45])
    return _style(fig, barmode="overlay", yaxis_title="", legend_orientation="h", legend_y=1.12)


def marges_par_projet(tp):
    """Marge budgétée et projetée de chaque projet, du plus dégradé au meilleur."""
    d = tp[tp["Taux_marge_budget"].notna()].sort_values("Ecart_marge_pt", ascending=False)
    fig = go.Figure()
    fig.add_bar(y=d["CodeProjet"], x=d["Taux_marge_budget"], orientation="h", name="Marge budgétée", marker_color=BLEU_CLAIR)
    fig.add_bar(y=d["CodeProjet"], x=d["Taux_marge_projetee"], orientation="h", name="Marge projetée", width=0.4,
                marker_color=[COULEURS_STATUT[s] for s in d["StatutTexte"]],
                text=[f"{v:.1f} %".replace(".", ",") for v in d["Taux_marge_projetee"]], textposition="outside",
                textfont=dict(size=15), cliponaxis=False)
    fig.update_xaxes(ticksuffix=" %", range=[0, max(d["Taux_marge_budget"].max(), d["Taux_marge_projetee"].max()) * 1.2])
    return _style(fig, barmode="overlay", yaxis_title="", xaxis_title="", showlegend=False,
                  font=dict(size=14), height=max(380, 36 * len(d)))


def marge_par_groupe(groupe, colonne):
    long = groupe.melt(id_vars=colonne, value_vars=["Taux_marge_budget", "Taux_marge_projetee"],
                       var_name="Type", value_name="Marge (%)")
    long["Type"] = long["Type"].map({"Taux_marge_budget": "Marge budgétée", "Taux_marge_projetee": "Marge projetée"})
    fig = px.bar(long, x="Marge (%)", y=colonne, color="Type", barmode="group", orientation="h",
                 color_discrete_sequence=[BLEU_CLAIR, BLEU], text_auto=".1f")
    fig.update_xaxes(ticksuffix=" %")
    return _style(fig, legend_title_text="", yaxis_title="", legend_orientation="h", legend_y=1.12)


def evolution_marge(ev):
    fig = go.Figure()
    fig.add_scatter(x=ev["Mois"], y=ev["taux_marge_projetee"], mode="lines+markers", name="Marge projetée",
                    line=dict(color=BLEU))
    fig.add_scatter(x=ev["Mois"], y=ev["taux_marge_budget"], mode="lines", name="Marge budgétée",
                    line=dict(color=BLEU_CLAIR, dash="dash"))
    fig.update_yaxes(ticksuffix=" %")
    return _style(fig, yaxis_title="", xaxis_title="", legend_orientation="h", legend_y=1.12, hovermode="x unified")


def structure_comparee(comparaison):
    long = comparaison.reset_index(names="Poste").melt(id_vars="Poste", var_name="Projet", value_name="% du CA")
    fig = px.bar(long, x="% du CA", y="Poste", color="Projet", barmode="group", orientation="h",
                 text_auto=".1f", color_discrete_sequence=px.colors.qualitative.Safe)
    fig.update_xaxes(ticksuffix=" %")
    return _style(fig, yaxis_title="", legend_title_text="", height=max(380, 60 * len(comparaison)))


def barres_fournisseurs(f):
    d = f.head(10).sort_values("Montant")
    fig = px.bar(d, x="Montant", y="Fournisseur", orientation="h", color_discrete_sequence=[BLEU],
                 text=[f"{m:,.0f} € ({p:.0f} %)".replace(",", " ") for m, p in zip(d["Montant"], d["Part_pct"])])
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(visible=False, range=[0, d["Montant"].max() * 1.5])
    return _style(fig, yaxis_title="")
