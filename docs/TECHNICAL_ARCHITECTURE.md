# Architecture technique

## 1. Principes et statut des choix

Le cahier des charges impose une architecture Lambda et Medallion, ingestion par Kafka Connect/Debezium ou NiFi, Lakehouse Delta Lake ou Iceberg, Spark/PySpark, Great Expectations, Spark SQL, MLlib, MLflow, Airflow, visualisation, Grafana, gouvernance, Docker Compose et des chemins batch et streaming.

Les choix proposés pour le prototype sont PostgreSQL, Kafka + Kafka Connect + Debezium, MinIO, Delta Lake, Spark Structured Streaming/PySpark, Great Expectations, MLlib, MLflow, Airflow, Superset et Grafana. Ils ne sont pas tous validés : compatibilité des versions, connecteurs et dépendances JAR Delta/Spark devra être figée et testée pendant une mission d'implémentation. Iceberg est une alternative crédible à Delta si les versions retenues s'intègrent mieux au catalogue et à l'environnement local. N'exploiter qu'un format de table dans le prototype.

## 2. Pourquoi Lambda et Medallion

Lambda sépare le calcul batch (recalcul historique, entraînement, agrégations reproductibles) du chemin rapide streaming (événements récents, compteurs et vues opérationnelles à faible latence), puis expose des résultats pouvant être rapprochés dans les vues de service. Cette séparation est pédagogique et répond à l'exigence batch + streaming. Elle apporte cependant deux chemins à maintenir, avec risque de divergences et de doublons. Le prototype doit limiter le nombre de traitements à un flux streaming d'événements et quelques agrégats, tandis que le batch demeure la référence pour les recalculs et features d'entraînement. Un traitement Spark Structured Streaming avec checkpoint et écritures idempotentes peut réduire l'écart sans supprimer la distinction des usages.

Medallion organise les données par qualité et usage : Bronze conserve les arrivées brutes, Silver les données normalisées et contrôlées, Gold les agrégats métier et features validées. Les transformations sont versionnées et traçables. Ce découpage n'est pas une garantie automatique de qualité : chaque table requiert schéma, propriétaire, politique de rétention et tests.

## 3. Composants proposés

| Composant | Rôle et justification | Statut |
|---|---|---|
| Application de gestion (à construire) | Interface et API; écrit l'état faisant foi dans PostgreSQL, collecte validation humaine et résolution. | Nécessaire au produit, technologie à choisir. |
| PostgreSQL | Base transactionnelle pour tickets, référentiels, affectations et workflow. | Choix proposé. |
| Debezium + Kafka Connect | Capture les mutations PostgreSQL en CDC et publie des événements ordonnés par clé dans Kafka. Connect gère les connecteurs; Debezium interprète le journal transactionnel. | Implémenté en M06 dans Compose; capture locale des huit tables documentée. |
| Kafka | Bus d'événements, découplage producteurs/consommateurs, rétention/relecture de durée configurée. | Broker KRaft local existant, réutilisé en M06. |
| MinIO AIStor | Stockage objet compatible S3 pour les fichiers de tables et artefacts du Lakehouse en local. | Activé en M07 via AIStor Free mono-nœud; licence nécessaire. |
| Delta Lake | Tables transactionnelles sur stockage objet, schémas et versions utiles aux pipelines Spark. | Format retenu; matrice Spark 4.1.4 / Delta 4.3.0 testable décrite en M07. |
| Spark / PySpark | Structured Streaming pour le chemin rapide; jobs batch pour transformations, SQL, agrégats et préparation ML. | Mode local préparé pour le smoke test; pipelines et service durable reportés. |
| Great Expectations | Contrôles de schéma, complétude, valeurs permises et cohérence; résultats publiés dans des artefacts consultables. | Imposé; compatibilité avec les versions Spark/GE à valider. |
| Spark SQL | Requêtes et agrégations sur Silver/Gold. | Imposé. |
| Spark MLlib | Pipeline supervisé de classification de priorité, avec validation par découpage temporel. | Imposé. |
| MLflow | Suivi des paramètres, métriques, artefacts et versions de modèles; registre si le backend retenu le supporte. | Imposé; stockage backend/artifact à décider. |
| Airflow | Orchestration des lots, contrôles, entraînement et rafraîchissement Gold; ne remplace pas Kafka pour le temps réel. | Imposé. |
| Superset | Exploration et tableaux métier sur des tables Gold exposées par une base analytique ou un moteur compatible. | Choix d'équivalent; accès direct Delta à définir. |
| Grafana | Santé des services, consommation Kafka, latences, échecs et métriques de pipelines via exporters/Prometheus à sélectionner. | Imposé; collecteur de métriques à préciser. |
| Service RAG | Ingestion des documents, recherche hybride/vectorielle et orchestration du LLM; source et modèle à choisir. | Fonction imposée, implémentation ouverte. |
| Catalogue | Métadonnées, schémas, propriétaires, lignage et classification. | Exigence; catalogue léger ou outil dédié à arbitrer. |

Éviter les redondances : NiFi n'est pas ajouté si Kafka Connect/Debezium répond au CDC; ne pas utiliser Delta et Iceberg simultanément; Superset sert à l'analytique métier et Grafana au monitoring technique; MLflow suit les modèles, Airflow orchestre les jobs.

## 4. CDC et flux

Debezium lit le journal WAL de PostgreSQL via un slot de réplication et publie des événements de changement dans des topics Kafka. Les événements incluent clé, opération, avant/après selon configuration, horodatage source et métadonnées de connecteur. La première capture peut inclure un snapshot cohérent, puis les changements continus. Les consommateurs doivent tolérer reprises et doublons : conserver la clé primaire, l'identifiant/offset d'événement et le timestamp source, dédupliquer ou écrire de façon idempotente. Les suppressions doivent être représentées explicitement. Configurer droits minimaux, rétention du WAL et surveillance du retard de réplication; un connecteur arrêté peut sinon faire croître le WAL.

CDC fournit des changements de données, pas nécessairement les événements métier complets. Pour garantir qu'une transaction et son événement soient atomiques, évaluer le pattern outbox; éviter de publier deux fois le même fait métier depuis CDC et application.

**Chemin streaming :** PostgreSQL → Debezium/Connect → Kafka → Spark Structured Streaming → Bronze Delta, puis transformations/agrégats ciblés vers Silver et vues récentes. Les suggestions synchrones de priorité, d'affectation et RAG relèvent de services applicatifs et ne sont pas supposées être appelées par le job Spark; leurs résultats validés sont ensuite persistés et capturés par CDC.

**Chemin batch :** Airflow déclenche Spark pour reprise/recalcul Bronze → Silver → Gold, tests de qualité, analyses SQL et préparation de features. Un DAG distinct entraîne/évalue un candidat MLlib et enregistre les résultats dans MLflow. La promotion d'un modèle est une étape contrôlée et ne se fait pas automatiquement sur la seule fin du job.

Kafka sert au transport et à la rétention courte/moyenne; MinIO + Delta est la conservation analytique durable. Les durées sont à décider selon volume, objectifs de reprise et confidentialité.

## 5. Cohérence et limites d'intégration

- Kafka et Delta ne participent pas à une transaction distribuée commune : utiliser checkpoints, identifiants d'événements et écritures idempotentes, et prévoir la reprise/reconciliation.
- Définir tôt les contrats d'événements (noms, clés, schémas, évolutions compatibles, tombstones) et la stratégie de partitionnement.
- Les tables Delta sur MinIO nécessitent une configuration S3 cohérente et un catalogue/metastore adapté; ne pas supposer qu'un catalogue fourni implicitement par Delta suffit.
- Spark Structured Streaming impose des choix de garanties et de sink vérifiés sur le connecteur/version retenus. Ne pas annoncer « exactly once » sans preuve de bout en bout.
- Superset a besoin d'une source SQL supportée et performante. Pour un périmètre local simple, une base de serving analytique peut être ajoutée, ou un moteur SQL compatible peut être retenu après essai. C'est une décision d'architecture, pas un composant gratuit implicite.
- Le LLM peut être local ou distant. Un fournisseur distant implique transfert de données, conditions contractuelles et revue GDPR; le choix doit être validé avant envoi de descriptions réelles.

## 6. Déploiement local visé

Docker Compose est le mode de déploiement demandé pour une démonstration sur poste de travail. Ce document ne définit ni ne crée de fichiers Compose. L'ensemble Spark, Kafka, stockage, orchestration, bases et observabilité peut dépasser les ressources d'un poste étudiant; réaliser un profil minimal et démarrer les composants par étapes. Fixer versions, volumes persistants, healthchecks, limites mémoire et procédure de reprise avant implémentation. Les secrets ne doivent pas être versionnés.

## 7. Modèle de données initial

Le modèle transactionnel est relationnel; les tables analytiques sont des vues dérivées et historisées. Les clés techniques sont des UUID ou identifiants stables; les dates sont stockées en UTC. Les champs personnels sont à minimiser et classer.

| Entité | Attributs principaux proposés | Relations / remarques |
|---|---|---|
| `ticket` | `ticket_id`, `requester_id`, `title`, `description`, `category`, `service`, `impact`, `urgency`, `priority_current`, `status`, `created_at`, `updated_at`, `closed_at` | Entité centrale; priorité courante est distincte des suggestions et de l'historique. |
| `technician` | `technician_id`, `display_name` ou identifiant pseudonyme, `active`, `team_id`, `capacity` | Référentiel à synchroniser; éviter les informations RH non nécessaires. |
| `skill` | `skill_id`, `name`, `domain` | Référentiel contrôlé de compétences. |
| `technician_skill` | `technician_id`, `skill_id`, `proficiency`, `valid_from`, `valid_to` | Association plusieurs-à-plusieurs avec niveau et période de validité. |
| `technician_availability` | `technician_id`, `available_from`, `available_to`, `availability_status`, `capacity_units` | Fenêtres ou instantanés; source et fréquence de mise à jour à définir. |
| `assignment` | `assignment_id`, `ticket_id`, `technician_id`, `proposed_score`, `score_factors`, `decision`, `decided_by`, `decided_at`, `valid_from`, `valid_to` | Conserve propositions, validations, refus et réaffectations. |
| `ticket_history` | `history_id`, `ticket_id`, `event_type`, `old_value`, `new_value`, `actor_id`, `occurred_at`, `source_event_id` | Journal append-only des transitions et changements utiles à l'audit. |
| `resolution` | `resolution_id`, `ticket_id`, `technician_id`, `summary`, `resolution_code`, `created_at`, `verified_at`, `reopened` | Une résolution peut être corrigée ou suivie d'une réouverture; privilégier l'historique append-only. |
| `priority_prediction` | `prediction_id`, `ticket_id`, `model_version`, `predicted_priority`, `confidence`, `explanation`, `rule_overrides`, `created_at`, `reviewer_id`, `accepted_priority` | Sépare sortie du modèle et décision opérationnelle; utile pour évaluer calibration et corrections. |
| `document` / `document_chunk` | `document_id`, `version`, `source_uri`, `classification`, `owner`, `valid_from`, `checksum`; chunk: `chunk_id`, `document_id`, `text_ref`, `embedding_ref` | Texte et embeddings peuvent résider dans un index séparé; l'index doit permettre suppression par document/version. |
| `recommendation` | `recommendation_id`, `ticket_id`, `model_or_prompt_version`, `source_chunk_ids`, `response_ref`, `feedback`, `created_at`, `technician_id` | Conserver les références, pas nécessairement recopier le contenu personnel complet dans les logs. |
| `event_envelope` (analytique) | `event_id`, `source`, `entity`, `entity_key`, `operation`, `source_ts`, `ingest_ts`, `schema_version`, `payload` | Forme Bronze commune; payload brut conservé selon politique de rétention. |

Relations centrales : ticket 1:N historique, affectations, prédictions et recommandations; technicien N:M compétences et 1:N affectations/résolutions; document 1:N chunks. Les comptes d'acteurs devraient référencer un système d'identité à définir plutôt que dupliquer des identités. Le schéma final, contraintes, règles de rétention et données personnelles à exclure sont à approuver avant implémentation.

## 8. Couches Medallion en détail

### Bronze

Enregistrer les enveloppes Kafka issues des changements de tickets, techniciens, compétences et affectations, ainsi que les événements de workflow explicitement produits. Ajouter topic/partition/offset, source et version du schéma, opération CDC, clé primaire, timestamp source et timestamp d'ingestion. Conserver le payload non transformé pour audit/rejeu selon durée décidée. Séparer les fichiers documentaires des événements métier et appliquer des accès plus stricts aux payloads contenant du texte libre. Bronze n'est pas une zone sans contrôle : taille, accès et rétention sont gouvernés.

### Silver

Appliquer le schéma attendu, normaliser les catégories et statuts via référentiels, convertir les dates en UTC, typer les champs, traiter explicitement les valeurs manquantes, dédupliquer sur clé et séquence/offset, et résoudre les mises à jour/suppressions CDC. Les enregistrements invalides sont mis en quarantaine avec motif, sans être silencieusement écartés. Great Expectations contrôle notamment unicité des identifiants, valeurs permises, plages de dates, clés étrangères logiques, complétude des champs requis et cohérence des transitions. Distinguer erreurs bloquantes et avertissements, versionner les suites et conserver leurs rapports.

### Gold

Produire des tables de faits/dimensions pour volumes par période, service, priorité et statut; délais de prise en charge et de résolution; arriéré et réouvertures; taux d'escalade; distribution des suggestions acceptées/modifiées. Documenter grain, fuseau, filtres, fraîcheur et exclusions de chaque KPI. Les features ML comprennent texte prétraité selon la politique retenue, catégorie, service, impact/urgence et attributs disponibles au moment de création. Exclure les informations connues après la décision cible afin d'éviter la fuite. Les tables de serving pour Superset peuvent être matérialisées dans un moteur SQL dédié si Delta n'est pas interrogeable directement avec les connecteurs choisis.

## 9. Modules intelligents et évaluation

### Priorité — Spark MLlib

- **Données/entrée :** tickets historiques étiquetés et validés, description et métadonnées disponibles au moment du triage; classes P1–P4 définies par le métier. Contrôler fuite de données, déséquilibre de classes et dérive temporelle.
- **Méthode :** pipeline de préparation texte et variables catégorielles/numériques, modèle de classification MLlib servant de baseline, puis comparaison à des méthodes candidates compatibles. Une règle déterministe critique peut relever la priorité avec motif explicite; elle n'efface pas la prédiction brute.
- **Sortie :** priorité proposée, distribution/confiance si disponible, version de modèle, indicateurs explicatifs et règles appliquées. Présenter l'incertitude; laisser le responsable modifier.
- **Évaluation :** séparation temporelle entraînement/validation/test, macro-F1, précision/rappel par classe, matrice de confusion, rappel P1, calibration si les probabilités sont exploitées et comparaison à une baseline (classe majoritaire/règles métier). Fixer seuils d'acceptation métier avant déploiement; suivre corrections humaines et dérive après lancement.

### Affectation — moteur de score

- **Données/entrée :** domaine et compétences requises par ticket, compétences vérifiées et niveau, disponibilité/capacité, charge active pondérée, règles d'équipe et historique de résultats si suffisamment fiable.
- **Méthode :** filtrer d'abord les techniciens inactifs/indisponibles/non éligibles; calculer ensuite un score pondéré et configurable de correspondance de compétences, capacité et charge. Les pondérations et règles d'exclusion sont lisibles et validées métier. Prévoir absence de candidat et escalade vers responsable.
- **Sortie :** classement, score et facteurs par candidat, horodatage des données de disponibilité et proposition principale; aucune affectation silencieuse.
- **Évaluation :** simulation temporelle sur affectations passées sans utiliser d'information future, taux d'acceptation de la première suggestion, taux de réaffectation, délai de prise en charge/résolution, équité de charge et couverture des tickets sans candidat. Les métriques sont segmentées par équipe et domaine; l'historique passé ne constitue pas automatiquement une vérité optimale.

### Recommandation — RAG + LLM

- **Données/entrée :** description et contexte minimisés, documentation technique versionnée et approuvée, résolutions passées nettoyées et accessibles au rôle courant. Indexer avec provenance, date, droits et statut de validité; respecter les restrictions d'accès à la recherche.
- **Méthode :** recherche lexicale et/ou vectorielle, classement des extraits, sélection limitée au contexte nécessaire, génération contrainte à répondre à partir des sources et à signaler l'absence de preuve. Une solution locale réduit les transferts mais dépend de ressources disponibles; un endpoint distant exige revue de confidentialité et conditions contractuelles.
- **Sortie :** étapes proposées, limites/incertitude, identifiants/titres et versions des sources, liens ou passages récupérables, version du modèle et du prompt. Le technicien valide avant action.
- **Évaluation :** jeu de questions/résolutions vérifié par techniciens; pertinence de récupération (Recall@k/MRR), fidélité aux sources, exactitude et utilité évaluées par humains, taux de citations valides, abstention appropriée, latence et coût. Mesurer séparément recherche et génération; tester documents périmés et absence de source.

## 10. MLOps et orchestration

MLflow doit tracer paramètres (fenêtre, nettoyage, modèle, seuils), métriques agrégées et par classe, matrices de confusion, jeux de données/snapshots et leur empreinte, code ou version de commit, artefacts, version de modèle et décision de revue. Les descriptions brutes/personnelles ne doivent pas être copiées dans les runs par défaut. Conserver l'évaluation du candidat et du modèle courant sur la même fenêtre de référence; approbation explicite avant promotion et stratégie de retour arrière.

Airflow orchestre les travaux batch dépendants (reprise et qualité, Silver/Gold, entraînement, index documentaire lorsque pertinent). Les DAGs sont idempotents, paramétrables par période et munis de reprises, délais d'attente et notifications. Kafka/Spark Streaming reste un service long-vivant supervisé; Airflow peut vérifier sa santé ou déclencher maintenance, mais n'est pas le bus événementiel.

Grafana suit au minimum disponibilité des services, lag consommateur Kafka et retard CDC/WAL, débit/latence, âge des dernières données, échecs/reprises Spark et Airflow, taux de rejet qualité, espace MinIO, erreurs d'inférence/RAG et ressources hôte. Définir collecteurs/exporters, seuils et responsables d'alerte. Ne pas publier de contenu de ticket dans les labels ou logs de métriques.

## 11. Sécurité, gouvernance et GDPR

- **Identité et permissions :** rôles séparés demandeur, technicien, responsable, administrateur et data; accès au moindre privilège par service, schéma, table et document. Comptes techniques distincts, secrets hors dépôt, chiffrement des flux si supporté et contrôle d'accès aux interfaces locales.
- **Protection :** minimiser les données collectées, limiter le texte libre dans les usages analytiques, pseudonymiser les identifiants pour ML, masquer les champs sensibles dans dashboards et traces; définir chiffrement au repos selon capacités et gestion des clés.
- **Traçabilité :** journaliser acteur, horodatage, source, changement, versions de règles/modèles/prompts et décision humaine. Protéger l'intégrité et limiter l'accès aux journaux; ne pas journaliser secrets ou descriptions entières par défaut.
- **Catalogue :** recenser propriétaire, description, schéma, classification, fraîcheur, rétention, qualité, lignée source-cible et usages ML/RAG. Démarrer par un dictionnaire versionné si un catalogue dédié est trop lourd, puis choisir un outil en fonction des connecteurs retenus.
- **GDPR :** déterminer base légale et finalités avec l'organisation responsable, informer les personnes, limiter conservation, gérer accès/rectification/effacement et documenter les sous-traitants. Relier les données à caractère personnel dans lakehouse, index vectoriel, caches, traces et sauvegardes afin que les demandes soient exécutables. Évaluer l'impact d'une décision automatisée; garder une revue humaine significative. Ne pas envoyer de données à un fournisseur LLM avant validation contractuelle et de transfert. Cette architecture est une proposition technique, pas un avis juridique; l'équipe doit valider les obligations applicables avec le référent compétent.
