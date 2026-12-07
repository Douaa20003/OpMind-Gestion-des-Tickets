# Diagnostic CDC et gestion des slots

## Vérifications rapides

```bash
docker compose ps postgres kafka connect
curl -fsS http://localhost:8083/ | python -m json.tool
curl -fsS http://localhost:8083/connectors/opsmind-postgres-cdc/status | python -m json.tool
docker compose logs --tail=100 postgres kafka connect
```

Le Connect REST est publié en localhost uniquement. Vérifier que Kafka est `healthy`, PostgreSQL `healthy`, puis Connect `healthy`. Le connecteur et ses tâches doivent afficher `RUNNING`.

## Causes courantes

| Symptôme | Vérifications / remède |
|---|---|
| Connect REST ne répond pas | `docker compose ps connect`; vérifier le healthcheck et les logs. Confirmer que les ports 8083, 9092 et 5432 ne sont pas occupés. |
| Kafka Connect démarre mais ne rejoint pas le cluster | Contrôler `BOOTSTRAP_SERVERS=kafka:19092`, le listener Compose interne, les topics internes et leurs facteurs de réplication à 1. |
| API retourne erreur d'enregistrement | Vérifier que `io.debezium.connector.postgresql.PostgresConnector` apparaît sous `/connector-plugins`, puis lire le statut du connecteur/logs; valider la configuration et les noms de topics. |
| Connexion DB refusée | Dans le réseau Compose, le host est `postgres`, port 5432. Vérifier nom de base, état santé, identifiants CDC et migration 002. L'hôte `localhost` depuis le container Connect est incorrect. |
| `permission denied` ou publication absente | Exécuter `make db-migrate`; vérifier rôle `cdc_reader`, privilège REPLICATION, SELECT des tables, publication et nom identique dans config connecteur. Le compte n'a pas besoin d'être superuser. |
| Slot ou publication déjà utilisée | Un slot logique ne peut être actif dans un second connecteur. Garder un seul connecteur pour ce nom, vérifier `pg_replication_slots.active` et éviter de démarrer un deuxième stack Compose avec le même volume. |
| Topics absents | Lancer `make cdc-topics`, vérifier le préfixe `CDC_TOPIC_PREFIX`, le nom de base/public schema et la liste de tables. |
| Snapshot vide | Le snapshot n'invente pas de données : vérifier qu'il existait des lignes au démarrage initial et le mode `initial`. L'état RUNNING peut précéder la fin de scan; consommer les topics et suivre les logs Connect. |

## Surveillance et nettoyage du WAL

Un slot conserve les segments WAL nécessaires jusqu'à ce que le connecteur lise et confirme les offsets. Un arrêt prolongé, un Connect en panne ou un consommateur défaillant peut faire grossir `pg_wal` et remplir le disque PostgreSQL. Surveiller l'activité et le volume retenu :

```sql
SELECT slot_name, plugin, active, restart_lsn, confirmed_flush_lsn,
       pg_size_pretty(pg_wal_lsn_diff(pg_current_wal_lsn(), restart_lsn)::bigint) AS retained_wal
FROM pg_replication_slots;
```

Comparer régulièrement cet indicateur à l'espace disque et vérifier `docker compose logs postgres connect`. D'abord rétablir Connect avec le même connector name/slot et laisser l'offset rattraper le WAL. Ne jamais supprimer automatiquement un slot actif. Ne pas supprimer manuellement un slot inactif tant que le connecteur, son état Connect et le plan de reprise n'ont pas été vérifiés : sa suppression fait perdre le point de reprise et exige généralement un nouveau snapshot.

Procédure locale exceptionnelle après décision opérateur : arrêter le connecteur via `PUT /connectors/opsmind-postgres-cdc/stop` ou l'API REST appropriée à la version, confirmer côté DB que `active=false`, inspecter les offsets/topics, puis supprimer le slot inactif via SQL seulement si l'on accepte de réinitialiser le snapshot. Ne pas lancer `pg_drop_replication_slot` sur un slot actif. Cette mission ne crée aucun nettoyage automatique.

## Récupération non destructive

```bash
make cdc-register
curl -fsS http://localhost:8083/connectors/opsmind-postgres-cdc/status | python -m json.tool
```

Le script met à jour le connecteur existant sans changer `topic.prefix`, slot ni publication. Ne pas renommer `topic.prefix` après production de messages : Debezium publiera sur une nouvelle famille de topics. Éviter de supprimer les topics internes Connect, qui contiennent la configuration et offsets nécessaires à la reprise.
