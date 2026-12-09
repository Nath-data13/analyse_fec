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


""" On essaie d'abord l'UTF-8, sinon l'encodage Windows.
dtype=str lit tout en texte. Sinon pandas devine, et peut transformer un numéro de compte en nombre.
keep_default_na=False laisse les cases vides vides.
quoting=csv.QUOTE_NONE évite qu'un guillemet dans un libellé casse la lecture."""

# convertir les montants et les dates
def convertir_montant(colonne):
    texte = colonne.str.replace( " ", "").str.replace(",", ".")
    return pd.to_numeric(texte.replace("", "0"))

def lire_fec(chemin):
    fec = lire_texte(chemin)

    manquantes = [c for c in COLONNES_FEC if c not in fec.columns]
    if manquantes:
        raise ValueError(f"Ce fichier n'est pas un FEC, colonnes absentes : {manquantes}")
    fec["Debit"] = convertir_montant(fec["Debit"])
    fec["Credit"] = convertir_montant(fec["Credit"])
    fec["EcritureDate"] = pd.to_datetime(fec["EcritureDate"], format="%Y%m%d")
    return fec

# teste
if __name__ == "__main__":
    fec = lire_fec("data/999999999FEC20261231.txt")
    print("Lignes  :", len(fec))
    print("Débit   :", f"{fec['Debit'].sum():,.2f}")
    print("Crédit  :", f"{fec['Credit'].sum():,.2f}")
    print(fec.head())