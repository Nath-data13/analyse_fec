"""Tests du moteur sur les données fictives. Lancement :  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE))

from src.calculs import calculer_marge, synthese_mensuelle, tableau_projet  # noqa: E402
from src.controles import ALERTE, OK, lancer_controles  # noqa: E402
from src.lecture import lire_analytique, lire_budget, lire_fec  # noqa: E402
from src.portefeuille import (STATUTS, depenses_fournisseurs, referentiel_depuis_budget,  # noqa: E402
                              tableau_portefeuille, totaux_portefeuille)

DATA = RACINE / "data"
ARRETE = pd.Timestamp("2026-11-30")


class TestMoteur(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fec = lire_fec(DATA / "999999999FEC20261231.txt")
        cls.ana = lire_analytique(DATA / "ANALYTIQUE_PORTEFEUILLE_2026.txt")
        cls.bud = lire_budget(DATA / "BUDGET_PORTEFEUILLE_2026.xlsx")
        cls.ref = referentiel_depuis_budget(cls.bud, cls.ana)
        cls.tp = tableau_portefeuille(cls.bud, cls.ana, cls.ref, ARRETE)

    def test_fec_equilibre(self):
        self.assertAlmostEqual(self.fec["Debit"].sum(), self.fec["Credit"].sum(), places=2)

    def test_projet_a_valeurs_de_reference(self):
        t = tableau_projet(self.bud, self.ana, "P26-A")
        m = calculer_marge(self.bud, t, "P26-A")
        self.assertAlmostEqual(m["cout_reel"], 293_290)
        self.assertAlmostEqual(m["reste_du"], 354_710)
        self.assertAlmostEqual(m["taux_marge_budget"], 24.71, places=2)
        self.assertAlmostEqual(m["taux_marge_projete"], 23.76, places=2)

    def test_portefeuille_complet(self):
        self.assertEqual(len(self.tp), 18)
        tot = totaux_portefeuille(self.tp)
        self.assertEqual(tot["nb_sans_budget"], 1)
        self.assertLess(tot["taux_marge_projetee"], tot["taux_marge_budget"])

    def test_statuts_attendus(self):
        statut = self.tp.set_index("CodeProjet")["Statut"]
        self.assertEqual(statut["P26-17"], STATUTS["sans_budget"])
        self.assertEqual(statut["P26-15"], STATUTS["rouge"])
        self.assertEqual(statut["P26-06"], STATUTS["rouge"])
        self.assertEqual(statut["P26-14"], STATUTS["vert"])

    def test_arrete_ne_compte_que_les_ecritures_anterieures(self):
        mars = tableau_portefeuille(self.bud, self.ana, self.ref, pd.Timestamp("2026-03-31"))
        self.assertLess(mars["Cout_reel"].sum(), self.tp["Cout_reel"].sum())
        self.assertEqual(mars.set_index("CodeProjet").loc["P26-16", "Cout_reel"], 0)

    def test_marge_agence_positive_apres_cutoff(self):
        total = synthese_mensuelle(self.fec).sum()
        taux = total["Marge brute"] / total["Chiffre d'affaires"]
        self.assertTrue(0.15 < taux < 0.35, taux)

    def test_controles_detectent_les_anomalies_volontaires(self):
        res = {r["Controle"]: r for r in lancer_controles(self.fec, self.ana, self.bud, self.tp)}
        self.assertEqual(res["FEC équilibré (débit = crédit)"]["Statut"], OK)
        self.assertEqual(res["Compte d'attente (47) soldé"]["Statut"], ALERTE)
        self.assertEqual(res["Doublons de factures de charges"]["Nombre"], 2)
        self.assertEqual(res["Charges directes sans code projet"]["Nombre"], 3)
        self.assertAlmostEqual(res["Charges directes sans code projet"]["Montant"], 10_030)
        self.assertEqual(res["Projets avec dépenses mais sans budget"]["Nombre"], 1)

    def test_fournisseurs_somme_egale_cout_projet(self):
        f = depenses_fournisseurs(self.fec, self.ana, "P26-A")
        self.assertAlmostEqual(f["Montant"].sum(), 293_290)
        self.assertAlmostEqual(f["Part_pct"].sum(), 100)


if __name__ == "__main__":
    unittest.main()
