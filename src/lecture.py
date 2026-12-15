import csv
import io
from pathlib import Path
import pandas as pd

COLONNES_FEC = [
    "JournalCode",
    "JournalLib",
    "EcritureNum",
    "EcritureDate",
    "CompteNum",
    "CompteLib",
    "CompAuxNum",
    "CompAuxLib",
    "PieceRef",
    "PieceDate",
    "EcritureLib",
    "Debit",
    "Credit",
    "EcritureLet",
    "DateLet",
    "ValidDate",
    "Montantdevise",
    "Idevise",
]

# ouvrir le fichier qq soit le format 
def lire_octets(source):
    # un fichier déposé dans Streamlit a getvalue(), un chemin se lit avec Path
    if hasattr(source, "getvalue"):
        return source.getvalue()
    return Path(source).read_bytes()

def lire_texte(source):
    octets = lire_octets(source)
    try:
        texte = octets.decode("utf-8-sig")
    except UnicodeDecodeError:
        texte = octets.decode("cp1252")
    separateur = "\t" if "\t" in texte.splitlines()[0] else "|"
    return pd.read_csv(io.StringIO(texte), sep=separateur, dtype=str,
                       keep_default_na=False, quoting=csv.QUOTE_NONE)

# convertir les montants et les dates
def convertir_montant(colonne):
    texte = colonne.str.replace( " ", "").str.replace(",", ".")
    return pd.to_numeric(texte.replace("", "0"))

def verifier_colonnes(tableau, attendues, nom):
    manquantes = [c for c in attendues if c not in tableau.columns]
    if manquantes:
        raise ValueError(f"{nom} : colonnes absentes : {manquantes}")

def lire_fec(chemin):
    fec = lire_texte(chemin)
    verifier_colonnes(fec, COLONNES_FEC, "FEC")
    fec["Debit"] = convertir_montant(fec["Debit"])
    fec["Credit"] = convertir_montant(fec["Credit"])
    fec["EcritureDate"] = pd.to_datetime(fec["EcritureDate"], format="%Y%m%d")
    return fec

def lire_analytique(chemin):
    ana = lire_texte(chemin)
    verifier_colonnes(ana, ["EcritureNum", "CompteNum", "Section", "Debit", "Credit"], "Export analytique")
    ana["Debit"] = convertir_montant(ana["Debit"])
    ana["Credit"] = convertir_montant(ana["Credit"])
    if "EcritureDate" in ana.columns:      # permet de se placer à une date d'arrêté
        ana["EcritureDate"] = pd.to_datetime(ana["EcritureDate"], format="%Y%m%d", errors="coerce")
    return ana

def lire_budget(chemin):
    budget = pd.read_excel(chemin, dtype={"CompteNum": str, "CodeProjet": str})
    verifier_colonnes(budget, ["CodeProjet", "CompteNum", "Nature", "BudgetHT"], "Budget")
    return budget

# teste
if __name__ == "__main__":
    fec = lire_fec("data/999999999FEC20261231.txt")
    ana = lire_analytique("data/ANALYTIQUE_PORTEFEUILLE_2026.txt")
    budget = lire_budget("data/BUDGET_PORTEFEUILLE_2026.xlsx")
    print("FEC        :", len(fec), "lignes")
    print("Analytique :", len(ana), "lignes, débit", f"{ana['Debit'].sum():,.2f}")
    print("Budget     :", len(budget), "lignes")
    print(budget)



