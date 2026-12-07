# AI-Powered Intelligent IT Ticket Management System

Projet universitaire de gestion intelligente des tickets IT. La conception fonctionnelle et technique est dans [`docs/`](docs/). PostgreSQL, Kafka KRaft, Kafka Connect/Debezium et le socle MinIO AIStor/Delta pour le Lakehouse local sont préparés; les pipelines Spark et les modules IA restent à venir.

## Démarrage local

Prérequis : Ubuntu/Linux, Python 3.11, `venv`/`pip`, Git, Docker Engine et Docker Compose v2. Voir [docs/PROJECT_SETUP.md](docs/PROJECT_SETUP.md) pour les étapes détaillées et les décisions encore ouvertes.

```bash
cp .env.example .env
make setup
make docker-config
```

Après vérification de la configuration, lancer la stack CDC avec `make cdc-up`, puis enregistrer le connecteur avec `make cdc-register`. Cette séquence conserve le Kafka existant et démarre PostgreSQL, Kafka et Kafka Connect/Debezium; les détails et vérifications figurent dans [docs/DEBEZIUM_CDC_SETUP.md](docs/DEBEZIUM_CDC_SETUP.md).

Pour le stockage Lakehouse local, placer une licence AIStor Free valide dans `secrets/minio.license`, remplacer les identifiants de démonstration dans `.env`, puis exécuter `make lakehouse-up`, `make lakehouse-buckets` et `make lakehouse-test`. Voir [docs/MINIO_SETUP.md](docs/MINIO_SETUP.md) et [docs/DELTA_LAKE_SETUP.md](docs/DELTA_LAKE_SETUP.md). Le test Spark est optionnel et télécharge les artefacts Delta/S3A au premier lancement.

## Structure

```text
docs/                Conception M01 et guide de préparation
infrastructure/      Emplacements réservés aux configurations futures
data/                Répertoires locaux raw/bronze/silver/gold/samples ignorés par Git
ingestion/            Emplacements réservés aux futurs composants d'ingestion
processing/           Emplacements réservés aux traitements batch/streaming/qualité
analytics/            SQL et rapports
ml/                   Features, entraînement, évaluation et artefacts locaux
assignment/           Futur moteur de proposition d'affectation
rag/                  Futurs composants de recherche et génération
orchestration/        Futurs DAGs
monitoring/            Futurs dashboards et configuration observabilité
api/                   Future API de la plateforme
tests/                 Tests à ajouter au fil du développement
scripts/               Outils de développement
config/                Configuration non secrète
src/                   Code Python partagé
```

## État

Le broker Kafka, PostgreSQL, Kafka Connect/Debezium et le socle de stockage MinIO AIStor sont configurés pour le développement local. Les versions Spark/Delta/S3A sont épinglées pour le test d'intégration Lakehouse. Les pipelines Bronze/Silver/Gold, Great Expectations, Airflow/MLflow, la source analytique Superset et les modules applicatifs restent à construire dans les missions suivantes. AIStor Free exige une licence de développement/test mono-nœud; voir les limites dans le guide MinIO.
