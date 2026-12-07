# Démarrer PostgreSQL en local

## Prérequis et configuration

Docker Engine/Compose v2 est requis. La version de PostgreSQL est épinglée à `postgres:17.12-bookworm`, un tag de l'image officielle publié sur [Docker Hub](https://hub.docker.com/_/postgres). Les paramètres de connexion et le port sont définis dans `.env.example`.

```bash
cp .env.example .env
```

Modifiez le mot de passe local avant un usage partagé; `.env` est local et ne doit pas être commité. Les ports par défaut sont PostgreSQL `5432` et Kafka `9092`.

## Démarrer, initialiser, vérifier

Cette mission n'a besoin que de PostgreSQL :

```bash
docker compose up -d postgres
docker compose ps postgres
docker compose exec postgres pg_isready
```

Au premier démarrage d'un volume vierge, l'image exécute `db/migrations/001_operational_schema.sql` depuis `/docker-entrypoint-initdb.d`. Pour appliquer les migrations en attente, y compris sur une base dont le volume existait déjà :

```bash
make db-migrate
docker compose exec postgres psql -U it_tickets_app -d it_tickets -c '\dt'
```

Le script utilise la table `schema_migrations`; il n'efface ni ne recrée le volume. Pour les nouvelles évolutions, ajouter un fichier SQL numéroté dans `db/migrations/`, exécutable dans une transaction et idempotent, qui inscrit sa version dans `schema_migrations`, puis lancer `make db-migrate`.

## Tests PostgreSQL

Installer les dépendances de développement (`make setup`), démarrer PostgreSQL et fournir la chaîne de connexion locale. Les tests utilisent une transaction annulée et n'insèrent aucune donnée persistante :

```bash
DATABASE_URL='postgresql://it_tickets_app:change-me-local-only@localhost:5432/it_tickets' \
  python -m pytest -m postgres
```

Adapter utilisateur, mot de passe et base aux valeurs `.env`. Ces tests couvrent la connexion, les tables, les PK/FK, l'unicité externe, les insertions métier, l'association de compétences, provenance observée/synthétique et l'append-only des événements.

## Arrêter et persistance

```bash
docker compose stop postgres
docker compose start postgres
docker compose down
```

Le volume nommé `postgres-data` est conservé par `stop` et `down`. Ne pas utiliser `docker compose down -v` si les données doivent rester. Le Compose existant contient également Kafka; cette mission ne le configure pas et le démarrage ciblé ci-dessus ne le lance pas.
