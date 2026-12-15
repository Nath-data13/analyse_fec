#!/bin/bash
# Double-cliquez sur ce fichier pour ouvrir l'application (Mac).
# Première utilisation : l'environnement Python est créé automatiquement (quelques minutes, internet requis une seule fois).
cd "$(dirname "$0")" || exit 1

if [ ! -x ".venv/bin/streamlit" ]; then
  echo "Première installation, merci de patienter…"
  python3 -m venv .venv || { echo "Python 3 est introuvable."; read -r -p "Appuyez sur Entrée pour fermer"; exit 1; }
  .venv/bin/pip install --quiet -r requirements.txt
fi

echo "Ouverture de l'application. Fermez cette fenêtre pour l'arrêter."
.venv/bin/streamlit run app.py
