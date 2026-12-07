# Conception PostgreSQL opérationnelle

## Rôle dans l'architecture

PostgreSQL est la source transactionnelle faisant foi pour les tickets et le workflow courant. Le schéma conserve les identifiants et valeurs de source sans supposer que deux sources décrivent le même ticket. Il suit le modèle commun de [DATA_MODEL.md](DATA_MODEL.md) et les contrats de `config/schemas/`; les champs absents restent `NULL` quand ils ne sont pas obligatoires au fonctionnement.

La source est enregistrée dans `data_sources`. Les tickets, techniciens, affectations et événements conservent un `source_id`; le nom lisible se récupère par jointure avec `data_sources.source_name` afin d'éviter les divergences de provenance. `external_id` n'est unique qu'avec sa source, son entité et sa version. Les UUID internes restent les clés primaires stables.

## Relations

```mermaid
erDiagram
  DATA_SOURCES ||--o{ TICKETS : source
  DATA_SOURCES ||--o{ TECHNICIANS : source
  DATA_SOURCES ||--o{ ASSIGNMENTS : source
  DATA_SOURCES ||--o{ TICKET_EVENTS : source
  SUPPORT_TEAMS o|--o{ TECHNICIANS : regroupe
  TICKETS ||--o{ ASSIGNMENTS : historique
  TECHNICIANS o|--o{ ASSIGNMENTS : recoit
  SUPPORT_TEAMS o|--o{ ASSIGNMENTS : cible
  TECHNICIANS ||--o{ TECHNICIAN_SKILLS : possede
  SKILLS ||--o{ TECHNICIAN_SKILLS : reference
  TICKETS o|--o{ TICKET_EVENTS : concerne
```

`technician_skills` historise les associations et niveaux observés. Chaque ligne d'`assignments` est un cycle/proposition; une réaffectation ajoute un cycle. `ticket_events` est append-only et peut conserver un événement source sans ticket relié tant que la clé canonique manque.

## Identité, statuts et provenance

- `ticket_id`, `technician_id`, `assignment_id` et `event_id` sont des UUID internes. Les IDs externes sont du texte et ne deviennent jamais des PK globales.
- `priority` accepte uniquement P1–P4 ou `NULL` en tant que classe standard; `priority_source` préserve la valeur brute. Aucun mapping provisoire n'est appliqué à l'insertion.
- `status` est l'état opérationnel contrôlé (`new`, `open`, `in_progress`, `pending`, `resolved`, `closed`, `cancelled`); `status_source` garde le statut original. Cette liste décrit le workflow de stockage et reste à faire approuver côté métier.
- `data_origin` porte `observed` ou `synthetic`. `is_synthetic` est une colonne générée depuis cette valeur, évitant deux indicateurs modifiables contradictoires.
- `created_at`/`updated_at` décrivent les temps du système; les temps fournis par la source sont conservés dans les champs d'événement ou payload et les colonnes métier correspondantes.
- JSONB conserve les facteurs d'affectation et les attributs/payloads spécifiques à la source sans forcer leur sémantique dans le modèle commun.

## CDC futur

Le service PostgreSQL démarre avec `wal_level=logical`, quatre emplacements de réplication et quatre expéditeurs WAL. Ces réglages rendent la configuration compatible avec un futur connecteur logique. Les clés primaires stables, transactions SQL normales, `updated_at` et événements append-only facilitent l'instantané initial et la lecture des changements. Les tables événements ne sont pas mises à jour/supprimées par les opérations courantes; un correctif devient un nouvel événement.

M06 ajoute un compte de réplication limité, la publication des huit tables métier et un slot géré par le connecteur Debezium. La stratégie de snapshot est initiale; la surveillance et le nettoyage du WAL sont documentés dans `CDC_TROUBLESHOOTING.md`. Le niveau WAL `logical` est un prérequis PostgreSQL à la décodification logique selon la [documentation PostgreSQL](https://www.postgresql.org/docs/17/runtime-config-wal.html).

## Décisions à faire valider

- Vocabulaire de statuts opérationnels et droits de transition.
- Sens exact des niveaux P1–P4 et mappings par source; le schéma ne mappe aucune valeur.
- Taxonomie de compétences, niveaux de maîtrise, politique de disponibilité et de charge.
- Rétention, classification du texte libre, politiques de suppression et éventuelle conservation d'audit.
- Autorité qui crée les identifiants externes pour les tickets saisis directement dans l'application.
