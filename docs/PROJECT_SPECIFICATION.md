# Spécification fonctionnelle — AI-Powered Intelligent IT Ticket Management System

## 1. Présentation

Le projet vise à concevoir une plateforme d'assistance IT qui centralise les tickets, aide à leur qualification et leur traitement, et exploite l'historique ainsi que la documentation technique pour assister les équipes. Les décisions importantes restent sous contrôle humain : validation d'affectation par un responsable et validation de toute solution suggérée par un technicien.

Le périmètre de cette mission est la conception. Les sources de données, le jeu de données d'entraînement, l'hébergeur du LLM et les règles opérationnelles restent à décider par l'équipe.

## 2. Objectifs

- Réduire le délai de triage et d'affectation des incidents.
- Prioriser les tickets de façon cohérente, explicable et révisable.
- Aider les techniciens à retrouver des résolutions pertinentes et leurs sources.
- Conserver un historique exploitable pour le pilotage, l'amélioration des modèles et l'audit.
- Démontrer un pipeline Big Data local combinant événements temps réel et traitements batch.

## 3. Acteurs et rôles

| Acteur | Responsabilités |
|---|---|
| Demandeur | Crée un ticket, fournit les informations utiles, suit son état et confirme éventuellement la résolution. |
| Technicien | Consulte ses tickets, documente le diagnostic et la résolution, valide ou rejette les recommandations. |
| Responsable / agent de service desk | Qualifie les incidents, valide ou modifie priorité et affectation, suit les files et escalades. |
| Administrateur de la plateforme | Gère les comptes, rôles, référentiels, configuration et accès. |
| Équipe data / ML | Maintient les pipelines, règles, modèles, évaluations et contrôles de qualité. |
| Auditeur / DPO (rôle de gouvernance) | Consulte les traces et contrôle les accès, rétentions et demandes relatives aux données personnelles. |

Les rôles précis et leur séparation dans l'application sont à confirmer.

## 4. Fonctionnalités principales

### 4.1 Affectation intelligente

À la création ou lors d'une réaffectation, le module extrait le domaine et les compétences requises, puis classe les techniciens éligibles selon leurs compétences, leur disponibilité et leur charge. Il retourne une proposition, un score et des facteurs lisibles. Le responsable valide, modifie ou refuse la proposition; l'action et son auteur sont historisés. Les indisponibilités et capacités doivent provenir d'un référentiel défini et à jour.

### 4.2 Priorisation intelligente

Le module estime une priorité P1 à P4 à partir du texte et des attributs du ticket. Un modèle supervisé fournit une prédiction et, si possible, des facteurs explicatifs. Des règles explicites couvrent les cas critiques connus et peuvent imposer un plancher de priorité. Le résultat comprend la classe, un niveau de confiance, les règles déclenchées et les facteurs disponibles. Un responsable peut corriger la priorité; cette correction est conservée comme événement et peut devenir un signal d'entraînement après contrôle.

Les définitions de P1–P4, les délais de service et les règles d'escalade doivent être approuvés par l'équipe métier avant l'entraînement.

### 4.3 Recommandation de solution par RAG

Le système recherche des passages dans la documentation approuvée et dans les résolutions historiques autorisées, puis fournit à un LLM une question contextualisée et les extraits récupérés. La réponse propose des étapes et cite ses sources (document, version ou ticket, passage). Le technicien vérifie la pertinence, peut rejeter ou modifier la proposition, et reste responsable de son application. Les recommandations ne lancent aucune commande ni modification automatique.

## 5. Cas d'utilisation

1. **Créer un incident** — Le demandeur saisit titre, description, service affecté et impact observé. Le système valide les champs requis et enregistre le ticket.
2. **Qualifier un ticket** — Le moteur produit une priorité suggérée, une catégorie et leurs explications; un responsable confirme ou corrige.
3. **Affecter un ticket** — Le moteur classe les techniciens éligibles; le responsable sélectionne ou conserve une autre affectation.
4. **Traiter et consulter l'assistance** — Le technicien examine des recommandations sourcées, les valide ou les rejette, puis effectue le diagnostic.
5. **Résoudre et clôturer** — Le technicien consigne les actions, la résolution et le résultat; le demandeur ou le responsable clôture selon la politique retenue.
6. **Piloter l'activité** — Les responsables consultent les volumes, délais, arriérés, priorités et indicateurs de résolution dans les tableaux de bord.
7. **Auditer** — Les personnes autorisées retrouvent les changements de statut, décisions humaines, versions de modèle et traces de traitement nécessaires.

## 6. Parcours d'un ticket

1. Le ticket est créé dans l'application et persisté dans PostgreSQL, source opérationnelle faisant foi.
2. L'événement de création/modification est publié dans Kafka par CDC (ou par outbox applicative si les contraintes de cohérence l'exigent).
3. Le flux temps réel enrichit/qualifie l'événement et met à jour les vues récentes; les suggestions de priorité et d'affectation attendent une validation humaine.
4. Le responsable vérifie les propositions, ajuste si nécessaire et valide l'affectation. Chaque décision est enregistrée dans PostgreSQL et l'historique.
5. Le technicien enquête, consulte les recommandations RAG et documente ses actions.
6. La résolution est saisie, vérifiée, puis le ticket est clôturé selon le workflow retenu.
7. Kafka conserve le flux d'événements à court terme; les données sont archivées dans Bronze, nettoyées en Silver et agrégées en Gold pour analytics et entraînement batch.
8. Les retours humains sont intégrés aux labels uniquement après contrôles de qualité et de fuite de données; les modèles candidats sont évalués avant toute promotion.

## 7. Hors périmètre de cette conception

Le développement applicatif, le code des pipelines, le provisionnement local, les fichiers Docker Compose, l'installation des outils, la création de données de démonstration et le déploiement d'un modèle ne font pas partie de cette mission.
