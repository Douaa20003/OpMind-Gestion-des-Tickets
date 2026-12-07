# Architecture Kafka et CDC

## Parcours d'une modification

```mermaid
flowchart LR
  PG[(PostgreSQL 17.12)] -->|WAL logique / pgoutput| DBZ[Debezium PostgreSQL Connector]
  REST[Kafka Connect REST :8083] --> DBZ
  DBZ -->|opérations CDC JSON| K[(Kafka KRaft 4.1.2)]
  K --> T1[opsmind.public.tickets]
  K --> T2[topics tables métier]
  K --> SP[Consommateur Spark futur]
```

PostgreSQL reste le système transactionnel faisant foi. Debezium utilise un slot logique `opsmind_ticket_cdc_slot` avec le plugin natif PostgreSQL `pgoutput`, et ne lit que la publication `opsmind_ticket_publication`. Kafka Connect orchestre le connecteur, conserve sa configuration, ses offsets et son état dans trois topics internes compacts. La capture est une lecture du WAL, sans trigger ni CDC personnalisé.

Au premier lancement, `snapshot.mode=initial` copie les lignes déjà présentes des huit tables publiées avec l'opération `r`, puis le connecteur publie les mutations `c` (insert), `u` (update) et `d` (delete). Le snapshot initial est cohérent avec le point de reprise du slot. Un redémarrage normal reprend via les offsets persistés; il ne recrée pas les topics et ne redémarre pas un snapshot initial complet.

Les topics ont chacun une partition et un facteur de réplication 1, adaptés au broker local unique. La clé est la clé primaire de la table. L'ordre est préservé dans la partition; ne pas augmenter les partitions sans analyser l'ordre souhaité pour les consommateurs. Rétention métier locale : 7 jours, politique `delete`, sans compaction afin de garder les événements d'une clé pour les traitements de replay à venir. Kafka Connect conserve séparément ses topics internes.

Les changements de colonnes `tickets.description`, `technicians.name` et `technicians.email` sont exclus des valeurs d'événements pour limiter la diffusion de texte libre et de données d'identité. L'accès réseau du REST Connect est publié seulement sur l'interface locale. Les topics Kafka ne sont pas authentifiés dans le Compose de développement : ne pas exposer le broker à un réseau non fiable.

## Services et versions

| Service | Version | Rôle / persistance |
|---|---|---|
| PostgreSQL | 17.12-bookworm | Tables métier, WAL logique, rôle/slot/publication; volume existant `postgres-data`. |
| Apache Kafka | 4.1.2 | Broker KRaft mononœud; topics et offsets persistés dans `kafka-data`. |
| Kafka Connect + Debezium | `quay.io/debezium/connect:3.5.2.Final` | Worker distribué local, connecteur PostgreSQL préinstallé; état dans les topics Connect, pas de volume de worker requis. |

Debezium 3.5.2.Final est retenu car cette version indique une mise à niveau vers Kafka 4.1.2; Kafka Connect 3.1 et ultérieur et PostgreSQL 14–18 figurent dans la matrice supportée du [cycle 3.5](https://debezium.io/releases/3.5/). Les conteneurs Quay Debezium sont destinés au développement/test selon leur [guide d'installation](https://debezium.io/documentation/reference/3.5/install.html); ce Compose local n'est pas un déploiement de production.

## Limites

La rétention Kafka de sept jours est un buffer de replay, pas l'archivage durable. M07 prépare MinIO AIStor et la compatibilité Delta/Spark, mais ne configure encore aucun consommateur Kafka, aucune ingestion dans Bronze et aucun pipeline. Un slot logique retient le WAL nécessaire jusqu'à lecture; l'arrêt prolongé de Connect peut remplir le disque. Surveiller régulièrement la taille estimée et la santé de slot avant de prolonger un arrêt.
