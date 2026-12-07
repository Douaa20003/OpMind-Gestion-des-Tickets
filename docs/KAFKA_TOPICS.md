# Topics Kafka CDC

## Topics métier

Le script `scripts/kafka/create-cdc-topics.sh` crée les topics à l'avance et applique leurs paramètres même s'ils existent déjà. Valeurs par défaut de `.env.example` : préfixe `opsmind`, une partition, réplication 1 et rétention 604 800 000 ms (7 jours), politique `delete` sans compaction.

| Topic | Table | Clé par défaut |
|---|---|---|
| `opsmind.public.tickets` | `tickets` | `ticket_id` |
| `opsmind.public.technicians` | `technicians` | `technician_id` |
| `opsmind.public.technician_skills` | `technician_skills` | `technician_skill_id` |
| `opsmind.public.skills` | `skills` | `skill_id` |
| `opsmind.public.assignments` | `assignments` | `assignment_id` |
| `opsmind.public.ticket_events` | `ticket_events` | `event_id` |
| `opsmind.public.support_teams` | `support_teams` | `team_id` |
| `opsmind.public.data_sources` | `data_sources` | `source_id` |

Les topics techniques `connect-configs`, `connect-offsets` et `connect-status` stockent la configuration et l'état Kafka Connect. Leur réplication est 1 dans le broker de développement unique. Les offsets ne doivent pas être effacés pour « rejouer » un snapshot sans comprendre la relation au slot logique.

## Format et consommateurs

Les convertisseurs Kafka Connect JSON sont configurés en schemaless. Les valeurs Debezium incluent `before`, `after`, `source`, `op` et les temps source/émission; les clés sont des objets JSON contenant les champs PK. Les opérations d'instantané portent `r`, les insertions `c`, mises à jour `u`, suppressions `d`. `tombstones.on.delete=false` évite le tombstone à valeur nulle après le message `d`.

Liste et paramètres :

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 --list
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:19092 --describe --topic opsmind.public.tickets
```

Consommer le topic depuis le début (y compris snapshot et replays conservés) :

```bash
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server kafka:19092 \
  --topic opsmind.public.tickets --from-beginning \
  --property print.key=true --property key.separator='|'
```

La rétention locale permet un replay court pour un futur Spark Structured Streaming. Un consommateur doit traiter les répétitions de manière idempotente, garder la clé et l'opération, et gérer `after: null` comme suppression. Une partition par topic préserve l'ordre par clé dans ce prototype; une montée en partitions modifie les garanties d'ordre global et doit être décidée côté consommateur.
