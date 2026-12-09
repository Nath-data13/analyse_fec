import csv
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
def detecter_encodage(chemin):
    octets = Path(chemin).read_bytes()
    try:
        octets.decode("utf-8-sig")
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "cp1252"

def lire_texte(chemin):
    encodage = detecter_encodage(chemin)
    with open(chemin, encoding=encodage) as fichier:
        entete = fichier.readline()
    separateur = "\t" if "\t" in entete else "|"
    return pd.read_csv(chemin, sep=separateur, encoding=encodage, dtype=str, keep_default_na=False, quoting=csv.QUOTE_NONE)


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
    return ana

def lire_budget(chemin):
    budget = pd.read_excel(chemin, dtype={"CompteNum": str})
    verifier_colonnes(budget, ["CodeProjet", "CompteNum", "Nature", "BudgetHT"], "Budget")
    return budget

# teste
if __name__ == "__main__":
    fec = lire_fec("data/999999999FEC20261231.txt")
    ana = lire_analytique("data/ANALYTIQUE_P26-A_2026.txt")
    budget = lire_budget("data/BUDGET_P26-A.xlsx")
    print("FEC        :", len(fec), "lignes")
    print("Analytique :", len(ana), "lignes, débit", f"{ana['Debit'].sum():,.2f}")
    print("Budget     :", len(budget), "lignes")
    print(budget)



