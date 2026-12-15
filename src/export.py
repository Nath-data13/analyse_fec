"""Export du reporting mensuel au format Excel (prêt à envoyer à la direction)."""
import io

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

BLEU, GRIS = "1F4E79", "F2F5F9"
FORMAT_EURO, FORMAT_PCT, FORMAT_DATE = '#,##0 "€"', '0.0" %"', "dd/mm/yyyy"

COLONNES_PROJETS = [
    ("CodeProjet", "Code", None), ("Projet", "Projet", None), ("Client", "Client", None), ("Metier", "Métier", None),
    ("DateEvenement", "Événement", FORMAT_DATE), ("Etat", "État", None),
    ("CA_budget", "CA budgété", FORMAT_EURO), ("Cout_budget", "Coûts budgétés", FORMAT_EURO),
    ("Cout_reel", "Coûts réels", FORMAT_EURO), ("Reste_du", "Reste dû", FORMAT_EURO),
    ("Conso_pct", "Budget consommé", FORMAT_PCT), ("Taux_marge_budget", "Marge budgétée", FORMAT_PCT),
    ("Taux_marge_projetee", "Marge projetée", FORMAT_PCT), ("Ecart_marge_pt", "Écart (pt)", '+0.0;-0.0;0.0'),
    ("StatutTexte", "Statut", None),
]


def _entete(ws, ligne, titres):
    for j, titre in enumerate(titres, 1):
        c = ws.cell(row=ligne, column=j, value=titre)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=BLEU)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _valeur(v):
    if pd.isna(v):
        return None
    return v.to_pydatetime() if isinstance(v, pd.Timestamp) else (v.item() if hasattr(v, "item") else v)


def _ecrire_tableau(ws, df, ligne_debut, titres, formats):
    _entete(ws, ligne_debut, titres)
    for i, ligne in enumerate(df.itertuples(index=False), ligne_debut + 1):
        for j, v in enumerate(ligne, 1):
            c = ws.cell(row=i, column=j, value=_valeur(v))
            if formats[j - 1]:
                c.number_format = formats[j - 1]
    return ligne_debut + len(df)


def _largeurs(ws, minimum=11, maximum=48):
    for colonne in ws.columns:
        longueur = max((len(str(c.value)) for c in colonne if c.value is not None and c.row > 3), default=minimum)
        ws.column_dimensions[get_column_letter(colonne[0].column)].width = min(max(longueur + 2, minimum), maximum)


def construire_rapport(arrete_libelle, tot, synthese, tp, resultats_controles, commentaire="", source_commentaire=""):
    """Classeur Excel : synthèse, projets, marge mensuelle de l'agence, contrôles qualité."""
    wb = Workbook()

    # --- Synthèse ---
    ws = wb.active
    ws.title = "Synthèse"
    ws["A1"], ws["A1"].font = f"Reporting de marge — arrêté {arrete_libelle}", Font(bold=True, size=16, color=BLEU)
    ws["A2"] = "Données fictives de démonstration — document généré en local."
    ws["A2"].font = Font(italic=True, color="666666")
    indicateurs = [
        ("Chiffre d'affaires budgété du portefeuille", tot["ca_budget"], FORMAT_EURO),
        ("Coûts réels à date", tot["cout_reel"], FORMAT_EURO),
        ("Reste dû sur les budgets", tot["reste_du"], FORMAT_EURO),
        ("Marge budgétée", tot["marge_budget"], FORMAT_EURO),
        ("Taux de marge budgétée", tot["taux_marge_budget"], FORMAT_PCT),
        ("Marge projetée", tot["marge_projetee"], FORMAT_EURO),
        ("Taux de marge projetée", tot["taux_marge_projetee"], FORMAT_PCT),
        ("Projets suivis / avec budget", f"{tot['nb_projets']} / {tot['nb_budgetes']}", None),
        ("Projets à marge dégradée", tot["nb_rouge"], "0"),
        ("Projets à surveiller", tot["nb_orange"], "0"),
        ("Projets sans budget", tot["nb_sans_budget"], "0"),
    ]
    for i, (libelle, valeur, fmt) in enumerate(indicateurs, 4):
        ws.cell(row=i, column=1, value=libelle).font = Font(bold=True)
        c = ws.cell(row=i, column=2, value=_valeur(valeur))
        c.alignment = Alignment(horizontal="right")
        if fmt:
            c.number_format = fmt
    ligne = len(indicateurs) + 6
    if commentaire:
        ws.cell(row=ligne, column=1, value="Commentaire").font = Font(bold=True, size=12, color=BLEU)
        ws.merge_cells(start_row=ligne + 1, start_column=1, end_row=ligne + 1, end_column=4)
        cellule = ws.cell(row=ligne + 1, column=1, value=commentaire)
        cellule.alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[ligne + 1].height = max(60, 16 * (commentaire.count("\n") + 1 + len(commentaire) // 110))
        ws.cell(row=ligne + 2, column=1, value=source_commentaire).font = Font(italic=True, color="666666")
    ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 46, 20
    ws.column_dimensions["C"].width = ws.column_dimensions["D"].width = 30

    # --- Projets ---
    ws = wb.create_sheet("Projets")
    ws["A1"], ws["A1"].font = f"Marge par projet — arrêté {arrete_libelle}", Font(bold=True, size=14, color=BLEU)
    donnees = tp.sort_values("Ecart_marge_pt")[[c for c, _, _ in COLONNES_PROJETS]]
    fin = _ecrire_tableau(ws, donnees, 3, [t for _, t, _ in COLONNES_PROJETS], [f for _, _, f in COLONNES_PROJETS])
    ws.freeze_panes, ws.auto_filter.ref = "C4", f"A3:{get_column_letter(len(COLONNES_PROJETS))}{fin}"
    _largeurs(ws)

    # --- Marge de l'agence par mois ---
    ws = wb.create_sheet("Marge mensuelle")
    ws["A1"], ws["A1"].font = "Marge de l'agence par mois (FEC)", Font(bold=True, size=14, color=BLEU)
    mensuel = synthese.reset_index()
    _ecrire_tableau(ws, mensuel, 3, list(mensuel.columns), [None] + [FORMAT_EURO] * (len(mensuel.columns) - 1))
    ws.freeze_panes = "B4"
    _largeurs(ws, minimum=14)

    # --- Contrôles ---
    ws = wb.create_sheet("Contrôles")
    ws["A1"], ws["A1"].font = "Contrôles qualité", Font(bold=True, size=14, color=BLEU)
    resume = pd.DataFrame([{"Contrôle": r["Controle"], "Statut": r["Statut"].split(" ", 1)[-1],
                            "Nombre": r["Nombre"], "Montant": r["Montant"], "Explication": r["Explication"]}
                           for r in resultats_controles])
    fin = _ecrire_tableau(ws, resume, 3, list(resume.columns), [None, None, "0", FORMAT_EURO, None])
    ligne = fin + 3
    for r in resultats_controles:
        detail = r["Detail"]
        if detail is None or detail.empty:
            continue
        ws.cell(row=ligne, column=1, value=r["Controle"]).font = Font(bold=True, color=BLEU)
        formats = [FORMAT_DATE if "Date" in c else (FORMAT_EURO if c in ("Debit", "Credit", "Cout", "Cout_reel", "Cout_budget", "Montant") else None)
                   for c in detail.columns]
        ligne = _ecrire_tableau(ws, detail, ligne + 1, list(detail.columns), formats) + 3
    for lettre, largeur in zip("ABCDE", (44, 16, 12, 16, 90)):
        ws.column_dimensions[lettre].width = largeur

    tampon = io.BytesIO()
    wb.save(tampon)
    return tampon.getvalue()
