# Application de détection de fraude

Ce projet propose une application complète de détection de fraude : pipeline de données, modèles ML pré-entraînés, dashboard Streamlit, streaming Kafka, et stockage local.

## Aperçu
- Dashboard Streamlit pour visualiser les prédictions et contrôler le reset du projet.
- Scripts de préparation et d’évaluation des modèles.
- Intégration Kafka (producer/consumer) pour le streaming d’événements.
- Stockage local (SQLite) et gestion de datasets.

## Structure du projet
- `dashboard/` : application Streamlit (`app.py`).
- `src/` : code de préparation des données, modèles et évaluation.
- `scripts/` : utilitaires (`reset_project.py`, `inspect_db.py`, `setup_topics.py`).
- `kafka_streaming/` : producer/consumer et `docker-compose.yml`.
- `database/` : base SQLite (`transactions.db`).
- `data/raw/` : données brutes (ex. `transactions.csv`).
- `data/processed/` : splits (`train.csv`, `test.csv`, `validation.csv`).
- `models/` : modèles pré-entraînés (`*.pkl`).
- `config.yaml` : configuration (incluant `reset_token`).

## Prérequis
- Python 3.11+
- `pip`
- Optionnel : Docker pour Kafka (`docker-compose`)

## Installation
```bash
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

## Lancer le dashboard
```bash
streamlit run dashboard/app.py
```
- Le `reset_token` est lu depuis `config.yaml` (valeur par défaut: `123`).
- Accès local par défaut: `http://localhost:8501/`.

## Données et modèles
- Placez vos fichiers CSV dans `data/raw/` et `data/processed/` selon vos besoins.
- Placez les modèles `*.pkl` dans `models/`.
- Par défaut, `.gitignore` exclut ces artefacts volumineux afin de permettre le push sur GitHub.

## Kafka (optionnel)
```bash
cd kafka_streaming
# Démarrer Kafka via Docker
docker-compose up -d
# Producer / Consumer
python producer.py
python consumer.py
```

## Tests
```bash
pytest -q
```

## Push sur GitHub
Le `.gitignore` exclut les gros fichiers (CSV, DB, PKL) pour respecter les limites GitHub.

1) Vérifier le remote et la branche :
```bash
git remote -v
git status -sb
```
2) Si des fichiers volumineux sont déjà suivis, désindexez-les avant le commit :
```bash
git rm --cached data/raw/transactions.csv \
             data/processed/train.csv \
             data/processed/test.csv \
             data/processed/validation.csv \
             models/best_model.pkl \
             models/random_forest.pkl \
             models/logistic_regression.pkl \
             models/preprocess.pkl \
             database/transactions.db
```
3) Commit et push :
```bash
git add .
git commit -m "docs: add README; chore: add .gitignore"
git push -u origin main
```

### Option : Git LFS
Si vous souhaitez versionner des artefacts volumineux :
```bash
git lfs install
git lfs track "data/**/*.csv" "models/*.pkl"
# Recommitez les fichiers concernés
```

## Sécurité
- Évitez de versionner des secrets. Actuellement, l’application lit `reset_token` depuis `config.yaml`.
- Optionnel : vous pouvez basculer plus tard sur une variable d’environnement (ex. `RESET_TOKEN`) et charger cette valeur côté code si nécessaire.

## Support
En cas de souci de push (timeout, dépôt non trouvé, fichiers non ignorés), vérifiez :
- Les fichiers réellement suivis (`git ls-files`).
- La taille du dépôt (`git count-objects -vH`).
- Le respect du `.gitignore` et l’usage éventuel de Git LFS.