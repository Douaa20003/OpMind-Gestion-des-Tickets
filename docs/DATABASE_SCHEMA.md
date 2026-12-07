# Schéma PostgreSQL

Le modèle relationnel est versionné dans [`db/migrations/001_operational_schema.sql`](../db/migrations/001_operational_schema.sql). La migration [`002_debezium_replication_role.sql`](../db/migrations/002_debezium_replication_role.sql) ajoute le rôle dédié et la publication CDC sans modifier les tables métier. Tous les timestamps sont `timestamptz`; les IDs internes sont UUID et les champs optionnels non observés restent `NULL`.

| Table | Grain / clé | Relations et règles |
|---|---|---|
| `data_sources` | Une source/version enregistrée; PK `source_id` | `source_name` unique; type, URL, licence, version, checksum, schéma, origine. |
| `tickets` | Un ticket canonique; PK `ticket_id` | FK source; external ID unique par source + entité + version; champs source et standard distincts; priorité P1–P4 ou inconnue; statut opérationnel contrôlé; `is_synthetic` généré depuis `data_origin`. |
| `support_teams` | Un groupe; PK `team_id` | Références source optionnelles; FK inverse depuis techniciens/affectations. |
| `technicians` | Un technicien; PK `technician_id` | FK source et équipe optionnelle; IDs externes uniques par source; disponibilité, charge et email optionnels; origine explicite. |
| `skills` | Un terme du référentiel; PK `skill_id` | Nom unique; taxonomie à approuver. |
| `technician_skills` | Une association de compétence datée; PK `technician_skill_id` | FKs technicien/compétence; niveau, dates, source/origine; index d'unicité pour période connue ou association non datée. |
| `assignments` | Une proposition ou un cycle; PK `assignment_id` | FK ticket et source; technicien/équipe optionnels; statut, score `[0,1]`, facteurs JSONB et décision. Nouvel enregistrement lors d'une réaffectation. |
| `ticket_events` | Un fait d'historique; PK `event_id` | FK source et ticket nullable; locator externe unique par source/entité/version; valeurs précédentes/nouvelles et payload JSONB; trigger interdit UPDATE/DELETE. |
| `schema_migrations` | Une migration appliquée; PK `version` | Registre utilisé par `scripts/db-migrate.sh`; `applied_at` UTC. |

Les index couvrent les tickets par statut/priorité/date, l'historique d'affectations par ticket/technicien et les événements par ticket/source et temps. Les contraintes FK empêchent les associations orphelines. Les identifiants source de deux datasets ne se croisent jamais sans référence de source.

Les noms `source_name` sont stockés dans `data_sources` et lus par jointure, plutôt que répétés dans chaque ligne. Les colonnes `source_id` / `external_id` des entités conservent la provenance qualifiée demandée. `priority_source` et `status_source` gardent la valeur d'origine, sans promouvoir les mappings provisoires en règles de production.
