# Mise en place du connecteur Debezium PostgreSQL

## Démarrage et configuration

1. Copier `.env.example` en `.env`, puis remplacer les valeurs locales d'exemple, surtout `CDC_DB_PASSWORD`.
2. Démarrer PostgreSQL et Kafka, appliquer les migrations, puis démarrer Connect :

```bash
docker compose up -d postgres kafka
make db-migrate
docker compose up -d connect
```

La migration `002_debezium_replication_role.sql` crée le compte `cdc_reader` configuré dans l'environnement. Il a `LOGIN`, `REPLICATION`, `CONNECT`, `USAGE` sur `public` et `SELECT` uniquement sur les huit tables capturées; il n'est pas superuser et ne peut créer ni rôles ni base. Elle crée la publication dédiée `opsmind_ticket_publication` au nom de l'administrateur DB, donc le connecteur a `publication.autocreate.mode=disabled` et ne nécessite pas le droit `CREATE`.

Le connecteur crée à son démarrage le slot `opsmind_ticket_cdc_slot` avec `pgoutput` si celui-ci n'existe pas. `slot.drop.on.stop=false` conserve les offsets WAL quand le conteneur redémarre. PostgreSQL est lancé avec `wal_level=logical`, 4 slots maximum et 4 WAL senders. Les huit tables ont des PK et donc une identité de réplication par défaut; aucun `REPLICA IDENTITY FULL` n'est imposé.

Créer les topics et enregistrer le connecteur par l'API REST :

```bash
make cdc-topics
make cdc-register
curl -fsS http://localhost:8083/connectors | python -m json.tool
curl -fsS http://localhost:8083/connectors/opsmind-postgres-cdc/status | python -m json.tool
```

Le registre est réexécutable : première exécution `POST`, exécutions suivantes `PUT` sur le nom existant. Le JSON versionné est dans `config/debezium/postgres-connector.json`; le script injecte les valeurs de `.env` sans les afficher. Pour lancer toute la séquence dans le bon ordre : `make cdc-up`, puis `make cdc-register`.

## Snapshot et événements

`snapshot.mode=initial` émet un événement `op=r` par ligne présente au premier lancement du connecteur. Une fois le snapshot terminé, les opérations du journal WAL sont `op=c`, `op=u` et `op=d`. Les événements ont le format Debezium (`before`, `after`, `source`, `op`, timestamps); la clé JSON schemaless est basée sur la PK. Les tombstones Kafka sont désactivés ici afin que la suppression soit représentée par un événement JSON avec `after: null`, sans second message de valeur nulle.

Le snapshot lit les lignes déjà présentes et peut donc exposer des données historiques dans les topics. Examiner le périmètre de colonnes et les accès avant de l'exécuter sur des données réelles. Le connecteur exclut ticket description et technicien nom/email; d'autres champs ou tables ne sont pas diffusés. La configuration peut être changée après une revue de confidentialité.

## Tester le chemin CDC

Après `make cdc-up`, installer les dépendances (`make setup`) et lancer :

```bash
make cdc-test
```

Ce test opt-in contacte Kafka Connect, vérifie le plugin, le connecteur RUNNING, rôle/publication/slot, puis crée des tickets synthétiques, vérifie snapshot (si c'est le premier enregistrement du connecteur) et mutations insert/update/delete dans le topic; il supprime ses lignes PostgreSQL dans un `finally`. Les événements synthétiques restent dans Kafka jusqu'à leur expiration par rétention. Le test est volontairement exclu de `make test`.
