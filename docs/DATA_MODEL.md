# Modèle de données commun

## Principes

1. Les jeux sources n'ont ni la même granularité ni les mêmes champs. Le modèle conserve ticket, événement, cycle d'affectation et ligne de source comme objets distincts.
2. Identifiant canonique interne `ticket_id` (UUID) sans collision; les IDs externes sont des chaînes qualifiées par `source_id` et `source_entity`.
3. Les datasets sont d'abord des observations séparées. Aucune déduplication inter-dataset par égalité d'ID ou similarité de description sans clé de liaison prouvée.
4. Chaque champ source conserve sa provenance; valeurs originales, valeurs normalisées et valeurs calculées sont distinctes.
5. `NULL` signifie « pas observé/inconnu »; zéro, false, chaîne vide et « non applicable » ne sont pas substitués les uns aux autres.

## Modèle conceptuel

```mermaid
erDiagram
  DATA_SOURCE ||--o{ TICKET_SOURCE_REF : fournit
  TICKET ||--|{ TICKET_SOURCE_REF : provenance
  TICKET ||--o{ TICKET_EVENT : connait
  TICKET_EVENT ||--o| TICKET_HISTORY : specialise
  TICKET ||--o{ ASSIGNMENT : affectations
  TECHNICIAN ||--o{ ASSIGNMENT : recoit
  SUPPORT_TEAM ||--o{ ASSIGNMENT : groupe
  TECHNICIAN ||--o{ TECHNICIAN_SKILL : possede
  SKILL ||--o{ TECHNICIAN_SKILL : qualifie
  TICKET ||--o{ RESOLUTION : resolution
  TECHNICIAN ||--o{ RESOLUTION : documente
  TICKET ||--o{ TICKET_DOCUMENT_LINK : utilise
  KNOWLEDGE_DOCUMENT ||--o{ TICKET_DOCUMENT_LINK : source
```

## Modèle logique

| Table logique | Clé primaire | Clés étrangères et cardinalité | Rôle |
|---|---|---|---|
| `data_source` | `source_id` | — | Registre dataset, version, URL, licence, empreinte et capture. |
| `ticket` | `ticket_id` | `source_id` → source primaire; références additionnelles via `ticket_source_ref` | Vue canonique du ticket; champs communs nullable; états/provenance source séparés. |
| `ticket_source_ref` | (`source_id`, `source_entity`, `source_record_key`, `source_version`) | `ticket_id` → ticket; `source_id` → source | Clé externe de chaque ligne/fichier/événement; unique et versionnée. Ticket:source_ref est 1:N. |
| `ticket_event` | `event_id` | `ticket_id` → ticket; `source_id` → source | Événement source immuable (lignes UCI ou historique source). Ticket 1:N. |
| `ticket_history` | `history_id` | `ticket_id` → ticket; `event_id` → événement | Projection typed d'un changement connu, valeurs précédentes/nouvelles seulement si fournies ou établies. |
| `technician` | `technician_id` | `team_id` → équipe si connu | Agent/analyste de référence sous identité minimisée. |
| `support_team` | `team_id` | — | Groupe d'affectation. |
| `skill` | `skill_id` | — | Taxonomie de compétences à approuver. |
| `technician_skill` | (`technician_id`, `skill_id`, `valid_from`) | technicien → technician; skill → skill | Relation N:M datée; source/validation de niveau enregistrée. |
| `assignment` | `assignment_id` | `ticket_id` → ticket, `technician_id` nullable, `team_id` nullable | Un enregistrement par cycle/proposition; historique N par ticket. |
| `resolution` | `resolution_id` | `ticket_id` → ticket; technicien résolveur nullable | Code, texte vérifié, date et source séparés. Plusieurs versions/résolutions possibles. |
| `knowledge_document` | `document_id` | — | Documentation versionnée, provenance et droits. |
| `ticket_document_link` | (`ticket_id`, `document_id`, `link_type`) | FK ticket et document | Liens de similarité/citation, à créer par processus justifié. |
| `data_quality_issue` | `issue_id` | `source_id`, source record reference | Résultats de contrôles et quarantaine. |

La forme physique initiale est créée en M05 dans `db/migrations/001_operational_schema.sql`; les clés ci-dessus restent le contrat logique commun, pas un schéma exhaustif des colonnes SQL. Les détails figurent dans [DATA_DICTIONARY.md](DATA_DICTIONARY.md) et [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md).

## Relations et granularités

- **UCI :** `number` identifie l'incident, plusieurs lignes observées portent son état au fil du temps. Une ligne brute devient `ticket_event`; une ligne par incident peut être produite en Silver après ordre des updates validé. Les doublons identiques source sont gardés Bronze puis évalués, pas supprimés à l'aveugle.
- **GitHub :** une ligne `tickets.csv` est une observation ticket; `assigned_agent_id` pointe vers `agents.csv`, lui-même décrit par spécialité de catégorie et tier. `merchant_id` se joint à `merchants.csv`. Ce jeu n'a pas d'historique multi-événements/documentation/description prose connue.
- **Mendeley :** `issues.csv` représente les tickets; `issues_change_history.csv` décrit les changements agent/statut; le commit du miroir HF épinglé nomme son fichier de cycles `issues_snapshot.csv`, tandis que le descriptif officiel écrit `issues_snapshots.csv`. Ses champs et grains sont documentés dans `FEATURES.md` reproduit par le miroir; confirmer nom, contenu et empreintes contre Mendeley avant acquisition canonique. `sample_utterances.csv` est un sous-ensemble de commentaires et ne se confond pas avec un champ de résolution.

## Clés et identité

`source_ticket_id` n'est jamais utilisé seul comme PK. La clé externe composite minimale est (`source_id`, `source_entity`, `source_ticket_id`); pour des événements, ajouter `source_event_id` ou locator stable, version du fichier et empreinte. Générer UUID interne pour les tickets/agents; garder l'ID externe séparé. Si une source ne fournit pas de clé d'événement, construire un locator déterministe à partir de version de fichier, numéro d'enregistrement, hash payload et occurrence, en conservant les occurrences identiques.

Pour éviter une collision, ne jamais fusionner `number=...` du dataset UCI avec `ticket_id=...` du dépôt synthétique ou `issue_id=...` de Mendeley. Ne pas matcher les tickets entre corpus sauf crosswalk établi par la source.

## Limites assumées

Les champs de disponibilité en direct, charge courante, compétences normalisées, titre/description universels, solution textuelle universelle, décision de validation humaine et connaissances techniques ne sont pas alimentés uniformément par les trois sources. Ils restent optionnels ou proviennent de futurs référentiels contrôlés, pas de valeurs fabriquées. Les contrats JSON dans `config/schemas/` structurent le futur échange; ils n'installent pas ces données.
