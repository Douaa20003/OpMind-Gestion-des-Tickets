# Dictionnaire de données commun

Les types décrivent un modèle logique indépendant du format physique. `UUID` est généré par la plateforme; les identifiants source restent des chaînes non interprétées. Les attributs normalisés gardent leur valeur originale dans une référence/projection de provenance, jamais en remplacement silencieux. Obligatoire signifie requis dans le modèle commun lorsqu'une entité est créée, pas forcément présent dans les sources.

## Conventions communes

- Dates/heures : timestamp UTC avec fuseau explicite; conserver la chaîne/valeur source dans Bronze.
- Données numériques de source : ne pas confondre code, mesure et ordinal avant validation du dictionnaire source.
- Manquant : `NULL` si réellement absent/inconnu; valeur vide et valeur `unknown` sont conservées comme `source_value` lorsqu'elles portent une distinction.
- Provenance : chaque attribut transformé doit pouvoir être relié à `source_id`, identifiant de ligne/événement et version des règles.

## Entités principales

### `data_source`

| Attribut | Type logique | Req. | Origine / transformation | Description |
|---|---|---:|---|---|
| `source_id` | UUID | Oui | Généré | Clé stable du jeu/version source enregistré. |
| `source_name` | string | Oui | Catalogue | Nom lisible. |
| `source_type` | enum/string | Oui | Config | `uci_event_log`, `github_csv`, `mendeley_dataset`, ou autre code documenté. |
| `source_url` | URI | Oui | Référentiel | URL canonique; pour GitHub, URL et commit immuable. |
| `source_version` | string | Oui | Config/API | Version dataset/commit/hash de source. |
| `license` | string/null | Oui | Métadonnée vérifiée | Référence de licence; null non permis seulement si usage approuvé sans licence connue. |
| `ingestion_timestamp` | timestamp | Oui | Ingestion | Date de capture de cette copie/version; pas l'heure événementielle. |
| `checksum` | string/null | Non | Calculée | Empreinte du fichier ou de la partition source. |
| `schema_version` | string | Oui | Catalogue | Version du contrat d'entrée utilisé. |

### `ticket`

| Attribut | Type logique | Req. | Origine / transformation | Description |
|---|---|---:|---|---|
| `ticket_id` | UUID | Oui | Généré | Clé canonique interne; distincte de tout identifiant des trois sources. |
| `title` | string/null | Non | Source ou null | Sujet. Aucune des sources analysées ne garantit ce champ. |
| `description` | string/null | Non | Source vérifiée | Énoncé du problème. UCI ne le fournit pas; GitHub synthétique ne le fournit pas; Mendeley peut fournir texte dans messages sélectionnés. |
| `category` | string/null | Non | Source + mapping taxonomie | Catégorie source et catégorie canonique peuvent être conservées séparément en Silver. |
| `subcategory` | string/null | Non | Source + mapping | Sous-catégorie quand fournie (GitHub, UCI). |
| `priority_source` | string/null | Non | Source | Valeur de priorité d'origine non altérée. |
| `priority_standard` | enum P1–P4/null | Non | Mapping contrôlé | Classe normalisée seulement si correspondance approuvée et source observée. |
| `urgency_source` | string/null | Non | Source | Urgence d'origine. UCI la fournit; autres sources non documentées pour ce champ. |
| `urgency_standard` | enum/null | Non | Mapping contrôlé | Niveau canonique si règles approuvées. |
| `impact_source` | string/null | Non | Source | Impact d'origine. UCI le fournit. |
| `impact_standard` | enum/null | Non | Mapping contrôlé | Niveau canonique si règles approuvées. |
| `status_source` | string/null | Non | Source | Statut original. |
| `status_standard` | enum/null | Non | Mapping contrôlé | État commun au moyen d'une table de correspondance, jamais inféré de `closed_at` seul sans règle. |
| `created_at` | timestamp/null | Non | Source | Création; UCI distingue `opened_at` et `sys_created_at`. |
| `updated_at` | timestamp/null | Non | Source | Mise à jour du ticket si la source le fournit. |
| `resolved_at` | timestamp/null | Non | Source | Résolution; disponibilité varie. |
| `closed_at` | timestamp/null | Non | Source | Clôture; distincte de la résolution. |
| `source_id` | UUID | Oui | FK/source link | Source primaire de ce ticket canonique; pour multi-source, consulter `ticket_source_ref`. |
| `source_ticket_id` | string/null | Non | Source, chaîne conservée | Identifiant source lisible; identifiant externe qualifié par `source_id`. |
| `attributes_source` | object | Non | Source | Extensions source typées/épurées, non candidates à une sémantique commune tant que non mappées. |
| `record_status` | enum | Oui | Pipeline | `observed`, `quarantined`, `superseded`, `deleted_tombstone`; utile à la qualité et aux suppressions. |

### `ticket_source_ref`

| Attribut | Type | Req. | Description |
|---|---|---:|---|
| `source_id` | UUID | Oui | FK à `data_source`. |
| `source_entity` | string | Oui | Nom table/fichier logique, ex. `tickets`, `incident_event_log`, `issues`. |
| `source_record_key` | string | Oui | Clé source composite sérialisée et stable (ticket ID ou clé de ligne); unique avec source/entity/version pertinente. |
| `ticket_id` | UUID | Oui | FK ticket commun. |
| `source_row_locator` | string/null | Non | URI de fichier + numéro de ligne, offset/partition ou chemin; ne remplace pas la clé de contenu. |
| `source_event_time` | timestamp/null | Non | Horodatage source associé à l'enregistrement. |
| `source_payload_hash` | string/null | Non | Empreinte pour détecter répétition/modification. |
| `mapping_version` | string | Oui | Version du mapping appliqué. |

Ne relier plusieurs sources à un même ticket que si une clé de correspondance fiable existe; similarité textuelle ou égalité d'ID numérique ne suffit pas.

### `technician`, `support_team`, `skill`, `technician_skill`

| Entité / attribut | Type | Req. | Origine / transformation | Description |
|---|---|---:|---|---|
| `technician.technician_id` | UUID | Oui | Généré ou liaison source | Identité interne pseudonyme. |
| `technician.source_technician_id` | string/null | Non | Source | ID agent/analyste qualifié par source. |
| `technician.display_name` | string/null | Non | Source | Nom facultatif, ne pas propager hors accès restreint; privilégier pseudonyme. |
| `technician.team_id` | UUID/null | Non | Source/référentiel | Équipe de support si disponible. |
| `technician.availability_status` | enum/null | Non | Aucun dataset confirmé | Disponibilité opérationnelle courante; non reconstituable depuis l'assigné passé. |
| `technician.current_workload` | decimal/null | Non | Calculée plus tard | Charge active à un instant; un historique statique n'est pas la charge actuelle. |
| `technician.observed_at` | timestamp/null | Non | Capture | Instant de validité du snapshot de disponibilité/charge. |
| `support_team.team_id` | UUID | Oui | Généré | Clé interne de groupe. |
| `support_team.source_team_id`, `team_name` | string/null | Non | Source | Identifiant et nom source si disponibles. UCI a `assignment_group` en ID. |
| `skill.skill_id` | UUID | Oui | Généré/référentiel | Clé compétence; taxonomie à concevoir. |
| `skill.skill_name`, `skill_category` | string | Oui | Référentiel validé | Compétence et domaine canonique, non inventés à partir de noms. |
| `technician_skill.technician_id`, `skill_id` | UUID | Oui | FK | Association plusieurs-à-plusieurs. |
| `technician_skill.proficiency_level` | enum/decimal/null | Non | Source ou évalué séparément | Niveau documenté; `agent.tier` ou `primary_category` ne s'assimilent pas à un niveau/cv sans validation. |
| `technician_skill.valid_from`, `valid_to` | timestamp/null | Non | Référentiel | Période pendant laquelle la compétence est valide. |

### `assignment`

| Attribut | Type | Req. | Origine / transformation | Description |
|---|---|---:|---|---|
| `assignment_id` | UUID | Oui | Généré | Clé de l'affectation/cycle. |
| `ticket_id` | UUID | Oui | FK | Ticket concerné. |
| `technician_id` | UUID/null | Non | Source | Technicien affecté; null si ticket non routé ou affectation groupe seulement. |
| `team_id` | UUID/null | Non | Source | Groupe affecté. |
| `assigned_at` | timestamp/null | Non | Source/historique | Temps d'entrée dans le cycle d'affectation. |
| `assignment_status` | string/null | Non | Source/mapping | État source du cycle et valeur standard séparés. |
| `compatibility_score` | decimal/null | Non | Calculée ultérieurement | Score de recommandation interne; ne pas le remplir par `efficiency_multiplier` ou données d'affectation passée. |
| `source_assignment_id` | string/null | Non | Source | Clé de cycle si source en fournit une. |
| `valid_from`, `valid_to` | timestamp/null | Non | Historique | Intervalle d'affectation; null si inconnu. |
| `decision_actor`, `decision_at` | string/ts/null | Non | Workflow futur | Validation humaine à venir; absent des sources sauf si historiquement prouvée. |

### `ticket_event` et `ticket_history`

| Attribut | Type | Req. | Description |
|---|---|---:|---|
| `event_id` | string/UUID | Oui | Identifiant unique de l'événement; basé sur source+locator+version ou généré de manière stable. |
| `ticket_id` | UUID | Oui | FK ticket. |
| `source_id` | UUID | Oui | FK source productrice. |
| `event_type` | string | Oui | Type source original plus catégorie standard séparée. |
| `event_timestamp` | timestamp/null | Non | Heure d'événement; UCI `sys_updated_at`, Mendeley historique (à confirmer), timestamp créé. |
| `ingestion_timestamp` | timestamp | Oui | Heure de réception par plateforme. |
| `old_value`, `new_value` | JSON/scalar/null | Non | Valeurs historiques seulement si la ligne source les donne réellement. |
| `actor_source_id` | string/null | Non | Acteur source pseudonymisé. |
| `payload` | object | Oui | Enveloppe fidèle à la ligne source avec champs d'origine; sensible et gouverné. |
| `schema_version` | string | Oui | Version du schéma événement. |
| `source_partition`, `source_offset` | string/int/null | Non | Métadonnées transport Kafka futures; absent pour import de fichiers. |

`ticket_history` est une vue typée des changements d'état/affectation; elle peut référencer un ou plusieurs `ticket_event`. Une ligne UCI par incident n'est pas forcément une transition distincte et les valeurs égales sont permises par la source; ne pas fabriquer `old_value` à partir de rangées adjacentes sans règle d'ordre vérifiée.

### `resolution`

| Attribut | Type | Req. | Description |
|---|---|---:|---|
| `resolution_id` | UUID | Oui | Clé interne. |
| `ticket_id` | UUID | Oui | FK ticket. |
| `resolution_description` | string/null | Non | Texte technique réel si présent; null si source ne le contient pas. |
| `resolution_category_source` | string/null | Non | `close_code`, classe de résultat ou code source, conservé comme code. |
| `resolution_category_standard` | string/null | Non | Catégorie normalisée par mapping revu. |
| `resolution_timestamp` | timestamp/null | Non | Heure de résolution, pas nécessairement de clôture. |
| `resolved_by_technician_id` | UUID/null | Non | Référence au résolveur quand l'ID source permet de le lier. |
| `is_actionable_text` | boolean/null | Non | Qualification revue si texte contient une procédure réutilisable; non déduite d'un statut « Done ». |
| `source_ref` | string/null | Non | Référence à la ligne source/commentaire. |

### `knowledge_document`

| Attribut | Type | Req. | Description |
|---|---|---:|---|
| `document_id` | UUID | Oui | Clé interne. |
| `title`, `content` | string/null | Oui/Non | Métadonnées et contenu d'une documentation acquise séparément; aucune des trois sources n'est un corpus documentaire garanti. |
| `source_uri` | URI/string | Oui | Provenance, version et droit de réutilisation à vérifier. |
| `document_type` | string/null | Non | Guide, runbook, note, article ou autre classe validée. |
| `created_at`, `updated_at` | timestamp/null | Non | Dates du document source. |
| `license`, `classification`, `valid_from`, `valid_to` | string/date/null | Non | Réutilisation, confidentialité et validité. |
| `checksum` | string | Oui | Hash du document versionné. |

### `data_quality_issue` / `mapping_audit`

| Attribut | Type | Req. | Description |
|---|---|---:|---|
| `issue_id` | UUID | Oui | Clé du constat qualité. |
| `source_id`, `source_record_key` | UUID/string | Oui | Ligne à l'origine du constat. |
| `rule_id`, `severity` | string/enum | Oui | Contrôle et sévérité. |
| `field_name`, `observed_value_ref` | string/null | Non | Champ et référence à une valeur protégée, éviter la copie inutile de PII. |
| `observed_at`, `resolution_status` | timestamp/enum | Oui | Date et état du constat/quarantaine. |
| `mapping_version`, `mapping_decision` | string/object | Oui | Décision traçable pour chaque normalisation. |
