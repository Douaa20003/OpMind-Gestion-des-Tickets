# Feuille de route de développement

La feuille de route ordonne les travaux pour réduire les dépendances. Les critères sont des conditions de revue, pas des tests déjà exécutés. Les technologies ne sont pas supposées installées.

| Étape | Objectif et travaux | Dépendances | Livrables | Critères de validation |
|---|---|---|---|---|
| 0. Décisions de cadrage | Valider workflow, acteurs, définition P1–P4, règles métier, données disponibles, politique LLM, rétention et périmètre local. | Aucune | Décisions d'équipe et périmètre versionné. | Chaque exigence a un responsable, une définition et une méthode de vérification; ambiguïtés bloquantes identifiées. |
| 1. Contrats de données | Définir entités, identifiants, événements CDC, schémas, clés, évolutions, classification des champs et politique de suppression. | Étape 0 | Modèle logique, dictionnaire, contrats de topics et règles de qualité. | Cas création/mise à jour/suppression et compatibilité de schéma documentés; champs personnels identifiés. |
| 2. Socle local minimal | Choisir versions compatibles et profils de ressources; préparer environnements Compose et stockage persistant (dans une mission ultérieure). | Étape 1 | Stack locale reproductible, procédure démarrage/arrêt et configuration sans secrets versionnés. | Composants nécessaires démarrent sur la machine cible; données persistent après redémarrage; versions figées. |
| 3. PostgreSQL et CDC | Mettre en place schéma opérationnel, Debezium/Connect et Kafka; instrumenter le retard CDC et reprises. | Étapes 1–2 | Schéma relationnel initial, topics CDC, connecteur configuré et documenté. | Insertion, modification, suppression et snapshot sont observables; reprise sans perte silencieuse; doublons gérés. |
| 4. Bronze et streaming | Consommer les événements et archiver le brut avec métadonnées de source, événement et ingestion. | Étape 3 | Écriture Spark Streaming vers Bronze, checkpoint, stratégie de rejeu. | Reprise depuis checkpoint vérifiée; événements traçables à leur source; écritures répétées maîtrisées. |
| 5. Silver et qualité | Normaliser, typer, dédupliquer, gérer nulls et rejets; ajouter validations Great Expectations. | Étapes 1, 4 | Tables Silver, rapports qualité et stratégie quarantaine. | Schémas et règles métier contrôlés; anomalies visibles; rejets préservés et explicables. |
| 6. Gold et analytique | Produire KPI et features avec Spark SQL; décider d'une source de service pour Superset. | Étape 5 | Tables Gold documentées, dashboards initiaux. | KPI définis avec formules et granularité; rapprochement sur échantillon validé par responsable métier. |
| 7. Priorité ML | Établir baseline, entraîner MLlib, mesurer modèle et règles, tracer candidats avec MLflow. | Étapes 0, 5, 6 et labels suffisants | Pipeline ML reproductible, rapport d'évaluation, candidat versionné. | Split temporel sans fuite; métriques par classe, matrice de confusion, baseline et seuils approuvés; aucun déploiement automatique. |
| 8. Affectation intelligente | Créer référentiel de compétences/disponibilité et score explicable, avec validation humaine. | Modèle de données et workflow de l'étape 1 | Règles/scoring, explication et journal des décisions. | Cas de test métier couvrent disponibilité, charge, compétence et absence de candidat; responsable peut remplacer la proposition. |
| 9. RAG | Ingestion documentaire autorisée, segmentation, indexation, recherche, génération avec citations et retour technicien. | Étapes 0–1, politique de confidentialité et sources disponibles | Prototype RAG, corpus et traçabilité des références. | Les sources citées sont récupérables; qualité évaluée sur questions préparées par l'équipe; aucune application automatique. |
| 10. Orchestration et observabilité | Orchestrer traitements batch avec Airflow; exposer métriques et alertes techniques vers Grafana. | Étapes 4–9 selon DAG | DAG de chargement/qualité/Gold/entraînement, dashboards et runbooks. | Échecs et reprises visibles; métriques de fraîcheur, retard, qualité et ressources accessibles; alertes actionnables. |
| 11. Gouvernance et revue intégrée | Compléter catalogue/lignage, permissions, rétention, suppression, audit et revue de conformité. | Étapes précédentes | Catalogue, matrice d'accès, procédure d'exercice des droits et rapport de revue. | Traçabilité source-à-dashboard/modèle démontrée; rôles testés; procédures de conservation et suppression documentées. |

## DAGs Airflow envisagés

- **DAG d'intégration périodique / reprise** : détection de disponibilité Bronze → transformations Silver → Great Expectations → Gold → publication de statut. Le flux continu Kafka/Spark ne doit pas être piloté comme un job batch à relancer continuellement par Airflow.
- **DAG d'entraînement** : préparation d'un snapshot Gold horodaté → contrôles de labels et fuite → entraînement MLlib → évaluation contre baseline et seuils → enregistrement du candidat et artefacts dans MLflow. Promotion séparée avec revue humaine.
- **DAG documentaire** (si ingestion documentaire planifiée) : détection de nouvelles versions autorisées → extraction → contrôles → indexation → vérification de fraîcheur et provenance.

## Répartition de l'équipe (3 personnes)

| Membre | Responsabilité principale | Interfaces et livrables partagés |
|---|---|---|
| Personne 1 | PostgreSQL, Kafka, Connect/Debezium, stockage objet, format Lakehouse, Bronze et contrats d'événements. | Fournit schémas et exemples de contrats convenus à P2/P3; valide persistance et reprise. |
| Personne 2 | Spark streaming/batch, Silver/Gold, qualité avec GE, Spark SQL et MLlib/MLflow. | Dépend du contrat événementiel P1 et des définitions/labels métier de P3; publie tables et features stables. |
| Personne 3 | RAG, DAGs Airflow, Superset, Grafana, catalogue et gouvernance. | Dépend des données autorisées et tables partagées; coordonne politique de sources/LLM et besoins KPI avec P1/P2. |

Les contrats, modèle de données, environnements/versionnage, règles de priorité et définition des KPI sont des décisions communes. La séquence d'intégration réduit les blocages : valider d'abord contrats et dictionnaire, livrer rapidement un topic et une table de référence, puis permettre à P2/P3 de travailler sur des schémas convenus. Le RAG peut progresser sur la conception des sources et évaluations pendant l'ingestion, mais ne doit pas attendre un corpus réel autorisé pour être évalué.

## Risques et réponses prévues

- **Complexité locale et ressources** : réduire les services au profil minimal, mesurer la mémoire et intégrer progressivement.
- **Compatibilité Spark/Delta/MinIO/GE** : figer une matrice de versions et faire un essai d'écriture/lecture bout en bout avant les pipelines complets.
- **CDC dupliqué ou retardé** : clés d'événement, idempotence, monitoring du WAL/lag et procédure de rejeu.
- **Labels déséquilibrés ou insuffisants** : établir un audit de labels et comparer à une baseline avant de promettre des performances.
- **Priorité mal définie** : règles et niveaux de service doivent être validés par le métier; exposer la justification et permettre correction.
- **RAG non fiable ou fuite de données** : corpus approuvé, citations visibles, accès contrôlé, évaluation humaine et aucune action automatique.
- **Données personnelles** : minimisation, pseudonymisation, durée de conservation, contrôle d'accès et procédure de droits à concevoir avant d'utiliser des données réelles.
- **Indicateurs divergents** : définir calculs et fraîcheur; rapprocher le chemin rapide et les calculs batch de référence.
