# Préparation du projet (Ubuntu/Linux)

Ce guide prépare le squelette de développement et le socle local. Les commandes de démarrage Docker sont documentées, mais aucun service n'est lancé par défaut. Ne placez pas de données réelles ni de secrets dans le dépôt.

## 1. Structure créée

| Chemin | Usage |
|---|---|
| `docs/` | Documents M01 et ce guide. |
| `infrastructure/docker/` | Configurations Docker futures; le Compose initial est à la racine. |
| `infrastructure/kafka/`, `postgres/` | Configurations/connecteurs à venir, après contrats de données. |
| `infrastructure/minio/` | Emplacement réservé; MinIO AIStor est défini dans Compose à la racine. |
| `data/raw`, `bronze`, `silver`, `gold`, `samples` | Répertoires de travail locaux ignorés par Git. Ne pas y committer de données. |
| `ingestion/` | Futurs producteurs/connecteurs; aucun CDC n'est configuré ici. |
| `processing/` | Futurs jobs batch, streaming et qualité. |
| `analytics/` | Requêtes SQL et rapports. |
| `ml/` | Features, entraînement, évaluation et modèles locaux. |
| `assignment/`, `rag/`, `api/` | Modules futurs de la plateforme. |
| `orchestration/dags/`, `monitoring/` | Emplacements réservés aux DAGs et dashboards. |
| `tests/`, `scripts/`, `config/`, `src/` | Qualité, outils, configuration non secrète et code Python partagé. |

Les dossiers réservés ne contiennent pas de logique métier.

## 2. Prérequis

- Ubuntu/Linux et Python 3.11 avec `python3.11-venv` et pip.
- Git.
- Docker Engine et Docker Compose v2. Le socle utilise PostgreSQL 17.12, Apache Kafka 4.1.2 et Kafka Connect/Debezium 3.5.2.Final. Les détails CDC sont dans [DEBEZIUM_CDC_SETUP.md](DEBEZIUM_CDC_SETUP.md).
- Ressources disque/mémoire suffisantes pour des services conteneurisés; les services lourds Spark/Airflow ne sont pas encore inclus.

Python 3.11 est une base choisie pour le code applicatif/outillage. Les moteurs distribués ne sont pas des dépendances pip de ce socle : leurs versions Java, Python, Spark et connecteurs devront être alignées avant leur ajout.

## 3. Environnement virtuel et paquets

Depuis la racine du projet :

```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3-pip git
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

`requirements.txt` contient seulement le socle applicatif Python (configuration, validation et client PostgreSQL). `requirements-dev.txt` ajoute pytest et Ruff. PySpark, Great Expectations, MLflow, Airflow, clients Kafka, SDK S3 et dépendances RAG sont reportés : il faut d'abord décider et vérifier leurs versions compatibles au moment de leur implémentation.

Pour les sessions suivantes : `source .venv/bin/activate`; pour quitter : `deactivate`.

## 4. Variables locales

```bash
cp .env.example .env
```

`.env.example` contient des valeurs fictives de développement; remplacez-les si nécessaire avant lancement local. `.env` est ignoré par Git. Le mot de passe d'exemple n'est pas un secret utilisable pour un environnement partagé ou réel. Kafka est en mode local sans authentification; ne l'exposez pas à un réseau non fiable.

| Variable | Rôle |
|---|---|
| `COMPOSE_PROJECT_NAME` | Préfixe des ressources Compose. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_PORT` | Base de développement et port local. |
| `KAFKA_PORT`, `KAFKA_BOOTSTRAP_SERVERS` | Broker local et adresse côté hôte. Dans le réseau Compose, le listener interne est `kafka:19092`. |
| `MINIO_*`, `S3_*` | Service AIStor local, licence hors Git, ports loopback, identifiants et noms des buckets; voir [MINIO_SETUP.md](MINIO_SETUP.md). |
| `APP_ENV`, `APP_LOG_LEVEL` | Paramètres généraux de l'application. |
| `DATA_ROOT` et `*_DATA_PATH` | Répertoires locaux pour les zones et exemples. |

## 5. Valider Docker Compose et démarrer explicitement

La configuration peut être validée sans créer ou démarrer de conteneurs :

```bash
docker compose --env-file .env.example config --quiet
```

Ou `make docker-config`. Pour démarrer PostgreSQL seule et appliquer/consulter son schéma, consulter [DATABASE_SETUP.md](DATABASE_SETUP.md). La commande ciblée `docker compose up -d postgres` n'active pas Kafka; pour démarrer les deux services du socle :

```bash
docker compose up -d
docker compose ps
docker compose logs -f postgres kafka
```

Arrêt sans suppression des données persistées : `docker compose down`. Ne lancez pas `docker compose down -v` sauf décision explicite de supprimer les volumes.

### Services présents et différés

- **Présents :** PostgreSQL (volume persistant, healthcheck), Kafka mononœud KRaft (volume persistant, healthcheck) et Kafka Connect avec Debezium PostgreSQL. Le service Connect ne tourne que si demandé; le Connect REST est publié sur localhost. Le broker reste une base de développement non authentifiée.
- **MinIO AIStor :** AIStor Free remplace l'image communautaire archivée et nécessite une licence locale de développement/test mono-nœud. Compose conserve le service sur le réseau privé du projet et publie seulement l'API/console sur loopback. Les détails figurent dans [MINIO_SETUP.md](MINIO_SETUP.md).
- **Lakehouse :** les versions Spark/Delta/Hadoop AWS pour un test en mode local sont épinglées en M07. Le service Spark n'est lancé qu'avec le profil `lakehouse-test`; les pipelines, tables Bronze/Silver/Gold métier, Great Expectations, Airflow, MLflow, Superset, Grafana, RAG/LLM et catalogue restent à construire.

Les versions PostgreSQL, Kafka et Debezium sont épinglées par tags dans Compose. Les tags seuls ne remplacent pas un verrouillage par digest si une reproductibilité stricte est requise.

## 6. Git

Recommandation : `main` contient les versions intégrées; créer `feature/<sujet>` depuis `main`, faire de petits commits, puis revue/merge. Utiliser `fix/<sujet>` pour les corrections. Ne pas inclure `.env`, données, volumes, modèles ou caches.

```bash
git status --short
git switch -c feature/project-skeleton
git add README.md docs infrastructure data ingestion processing analytics ml assignment rag orchestration monitoring api tests scripts config src .env.example .gitignore compose.yaml Makefile pyproject.toml requirements.txt requirements-dev.txt
git commit -m "chore: initialize project structure"
```

La racine Git doit être vérifiée localement avant le premier commit. Ne jamais ajouter des chemins au-dessus du dossier du projet.

## 7. Makefile

```bash
make help          # commandes disponibles
make setup         # venv, dépendances de développement et copie .env si absent
make lint          # Ruff
make test          # pytest
make docker-config # validation Compose avec valeurs exemple
make up            # démarrage explicite du socle
make down          # arrêt sans effacer les volumes
```

`make test` exécute les tests unitaires disponibles. Les tests PostgreSQL sont marqués `postgres` et s'exécutent séparément avec `DATABASE_URL=... python -m pytest -m postgres` après démarrage de la base.

## 8. Décisions à prendre avant d'étendre le socle

1. Stockage objet : stratégie MinIO (image construite par l'équipe/licence), ou remplacement S3-compatible.
2. Matrice de versions pour Kafka/Debezium, Spark/Delta ou Iceberg/MinIO, Great Expectations et Java.
3. Backend MLflow, metastore/catalogue et stockage d'artefacts.
4. Moteur SQL de serving pour Superset et collecteur Prometheus/exporters pour Grafana.
5. Versions/support du LLM local ou distant, politique de données et besoin d'index vectoriel.
6. Capacité matérielle cible et profil Compose minimal.
