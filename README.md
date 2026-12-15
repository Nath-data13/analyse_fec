# Analyse de marge (FEC + analytique Sage 100)

Application locale : le collaborateur dépose ses exports Sage, clique sur **Lancer l'analyse**, choisit le **mois d'arrêté**
et obtient la marge de l'agence, la marge de chaque projet, les contrôles qualité et un reporting Excel.
**Aucune donnée ne quitte l'ordinateur** (RGPD).

## Lancer l'application

- Mac : double-cliquez sur `lancer.command` (le premier lancement installe l'environnement Python).
- Ou dans un terminal : `source .venv/bin/activate` puis `streamlit run app.py`.

## Fichiers attendus : 3 exports (dossier `data/` pour les exemples)

| Fichier | Contenu | Obligatoire |
|---|---|---|
| FEC (`.txt`) | export légal Sage 100, tabulation ou `|` | oui |
| Export analytique (`.txt`) | écritures de classes 6 et 7 de **tous** les projets, section projet dans la colonne `Section` | pour la marge par projet |
| Budgets (`.xlsx`) | `CodeProjet, Projet, CompteNum, Poste, Nature (Produit/Charge), BudgetHT`, plus les colonnes facultatives `Client, Metier, DateEvenement` | pour la marge par projet |

Les colonnes `Client`, `Metier` et `DateEvenement` du budget alimentent les filtres et l'état d'un projet (terminé / en cours).
Sans elles, l'application fonctionne avec « — ».

Les données fictives sont produites par `data/generer_fec_fictif.py` (tirage figé, SIREN 999999999) : un FEC, l'analytique et le budget de 18 projets.
Le format de l'export analytique est un modèle supposé : **à valider sur le Sage 100 de l'entreprise**.

## Règles de calcul

- Chiffre d'affaires constaté à la date de l'événement (acompte en 419100 jusque-là).
- Reste dû d'un poste = max(budget − réel, 0). Un poste en dépassement n'est pas compensé par un autre.
- Coût projeté = réel + reste dû ; marge projetée = CA budgété − coût projeté.
- Statut d'un projet : 🔴 marge projetée au moins 3 points sous le budget ; 🟠 au moins 1 point sous le budget ou
  dépassement de plus de 2 % du budget de coûts ; 🟢 sinon ; ⚪ sans budget.
- Marge de l'agence (FEC seul) : CA (70x) moins charges directes (604, 611, 6135, 6226, 624, 625).
- Le suivi budget / réel d'un projet se fait sur les coûts engagés, **avant cut-off** : les écritures de cut-off
  (CCA, FNP, PCA, FAE) ne sont pas dans l'export analytique.

## Commentaire de gestion

Python calcule tous les chiffres ; un modèle local (Ollama, `ollama pull mistral`) ne fait que reformuler une liste de
faits. Sans Ollama, un commentaire à base de règles est généré. À relire avant diffusion.

## Tests

`python -m unittest discover tests`
