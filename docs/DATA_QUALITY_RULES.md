# Règles de qualité des données

Ces règles sont des critères logiques à implémenter plus tard avec Great Expectations ou contrôles Spark SQL. Ce document n'exécute aucun contrôle sur les jeux complets.

## Niveaux et traitement

- **Bloquant** : violation de contrat ou intégrité; empêcher la publication Silver/Gold et conserver l'enregistrement en quarantaine.
- **Avertissement** : anomalie plausible; publier si la politique le permet, avec indicateur et métrique.
- **Information** : profil ou évolution de distribution à surveiller.
- Aucune règle ne remplace une valeur absente par zéro, une classe majoritaire ou une résolution inventée.
- Conserver une copie Bronze sans mutation, sauf politique explicite de confidentialité/effacement; la quarantaine pointe sur la source et un motif stable.

## Règles transversales Bronze

| ID | Sévérité | Contrôle |
|---|---|---|
| B-001 | Bloquant | Chaque ligne arrivée porte `source_id`, `source_entity`, `source_version`, `ingestion_timestamp` et locator/clé de source. |
| B-002 | Bloquant | Le payload brut est un objet JSON/parsing réussi ou la ligne originale est conservée en chaîne avec parse error explicite. |
| B-003 | Avertissement | `event_timestamp` source valide s'il est fourni; garder la valeur brute et timezone metadata. |
| B-004 | Bloquant | Checksum/version de fichier ou commit source identifié pour une ingestion reproductible. |
| B-005 | Bloquant | Valeurs d'identifiant source ne sont pas fusionnées entre sources; toute liaison inter-source requiert crosswalk fiable. |
| B-006 | Avertissement | Les chaînes libres pouvant contenir PII sont contrôlées côté accès; pas de copie dans logs d'erreurs/labels metrics. |

## Silver — contraintes de schéma et intégrité

| ID | Sévérité | Règle |
|---|---|---|
| S-001 | Bloquant | `ticket_id`, `source_id`, `source_entity` non nuls pour ligne ticket normalisée. |
| S-002 | Bloquant | Unicité de la clé de source `(source_id, source_entity, source_record_key, source_version)`; exceptions de multiplicité documentées pour occurrences identiques source. |
| S-003 | Bloquant | `priority_standard` ∈ P1/P2/P3/P4 ou NULL avec statut `unmapped`; jamais valeur par défaut silencieuse. |
| S-004 | Bloquant | Valeurs source conservées en colonnes source distinctes de la valeur standard. |
| S-005 | Bloquant | ID agent/technicien ou groupe référencé existe dans le référentiel source ou reste unresolved nullable avec rejet relationnel enregistré. |
| S-006 | Bloquant | Champs techniques typés; dates parsables selon format source; parsing échoué ne produit pas timestamp inventé. |
| S-007 | Avertissement | `created_at <= resolved_at <= closed_at` lorsque les trois sont connus; violer déclenche revue, pas inversion automatique. |
| S-008 | Avertissement | `updated_at >= created_at` quand sens métier et fuseau établis. |
| S-009 | Avertissement | Durées calculées à partir des dates non négatives; distinguer durée calculée de métrique source. |
| S-010 | Avertissement | Score ou valeur ordinale respecte domaine déclaré et version de mapping. |
| S-011 | Bloquant | Une ligne par événement possède un locator stable; le même timestamp ne suffit pas à en faire un doublon. |
| S-012 | Avertissement | Champs optionnels absents restent null; taux de valeurs manquantes est mesuré par source/version et par champ. |
| S-013 | Avertissement | `resolved_at` présent sans contenu de solution ne crée pas de `resolution_description`; code/état de résolution restent distincts du texte. |
| S-014 | Bloquant | Identifiants email/nom et textes personnels accessibles selon la politique; anonymisation/pseudonymisation n'est pas présumée sur un dataset simplement parce que IDs semblent masqués. |

## Qualité par source

### UCI event log

- Valider liste des 36 colonnes et types à l'import contre la page UCI.
- `number` non nul pour lier l'événement à l'incident.
- Les 141,712 lignes/24,918 incidents sont des références de source à contrôler après capture/version, pas une assertion immuable pour tout fichier futur.
- Les doublons exacts peuvent être permis par la source; profiler les groupes et conserver compte d'occurrences. Ne pas dédupliquer sur payload seul.
- `impact`/`urgency` dans le domaine décrit (1 élevé, 2 moyen, 3 faible) après contrôle des valeurs réelles; priorité numérique garde valeurs source.
- Les dates d'événements d'un même incident ne sont pas forcément strictement ordonnées par ligne de fichier; ordonner seulement via `sys_updated_at` et critères de tie-break documentés.
- Aucun contrôle exigeant description/titre/solution textuelle, ces champs sont explicitement absents.

### GitHub synthetic ITSM

- Verrouiller commit SHA puis en-têtes attendus des 3 CSV et jointures `tickets.merchant_id=merchants.merchant_id`, `tickets.assigned_agent_id=agents.agent_id` si non nul.
- `priority` vérifie `P1`–`P4` à l'import, mais garde la chaîne source; la signification opérationnelle reste celle du générateur.
- `first_response_at` et `closed_at` nulls sont valides pour ticket en cours. `csat_score` manquant est non-réponse attendue; ne pas imputer.
- `ttfr_hours` nécessite première réponse et création; `resolution_hours` nécessite clôture. Si aucun de ces prérequis n'est présent, durée doit rester null.
- Flags SLA/category_mismatch/reopen et efficiency sont des variables issues du dataset synthétique; documenter leur dépendance/algorithme avant toute utilisation comme cible ou preuve de performance réelle.
- Tester unicité de `ticket_id` et agent/merchant IDs dans le commit acquis; ne pas supposer que README garantit chaque nouvelle révision.

### Mendeley Help Desk

- Capturer version 3, noms de fichiers, empreintes, colonnes/types/unités depuis `FEATURES.md` et `EXAMPLE.md` avant mapping exécutable.
- Tickets de `issues.csv` vs multiples cycles `issues_snapshots.csv` vs changements d'historique doivent avoir grains séparés; valider relations et clé join selon le fichier d'exemple.
- Vérifier timestamps, timezone et durées/unités; impossible de certifier relation temps à partir du seul résumé web.
- Les utterances sélectionnées ne couvrent que les issues échantillonnées et doivent conserver rôle/auteur/temps si documentés; ne pas supposer dialogue complet.
- Les étiquettes de résolution/code ne sont pas automatiquement réponse RAG. Exiger texte explicatif et revue d'exploitabilité.
- Pour une utilisation via HF, vérifier le repository commit, license, config et correspondance hash/fichier; traiter comme copie dérivée; conserver la provenance Mendeley DOI/version.

## Doublons, événements et temporalité

1. Identité de relecture Kafka future : source topic/partition/offset ou event ID; idempotence de sortie.
2. Import fichier : clé de source, version/empreinte et locator. Même ID ticket avec plusieurs événements ou cycles est valide.
3. Doublon inter-source n'est pas une erreur en soi; chaque source représente observation distincte.
4. Contrôle de chronologie émet alerte sans réordonner ni supprimer. Tie-break event source, numéro de version ou locator stable.
5. Les mises à jour tardives et suppressions nécessitent un tombstone et règle de rétention; ne pas hard-delete une trace Bronze sans décision de gouvernance.

## Gold et préparation IA

- KPI documentent grain, fenêtre, timezone, population incluse, définition des états et règles d'exclusion.
- Temps de résolution calcule `resolved_at - created_at` et demeure null en l'absence de l'une des deux; fermeture analysée séparément.
- Performance technicien est conditionnée par contexte et périmètre, sans classement simpliste fondé sur le seul `efficiency_multiplier` synthétique ou cycle assigné.
- Les features prioritization sont as-of-ticket-created; exclure clôture, résolution, agent choisi et autres informations postérieures à l'instant de prédiction.
- Les labels priorité absents restent non labellisés et sont exclus de supervised labels; label dérivé par règles doit porter `label_origin=derived_rule` et ne pas être présenté comme vérité observée.
- Affectation nécessite snapshot disponible/charge à la date de proposition; les historiques d'affectation ne recréent pas cette photographie automatiquement.
- RAG n'utilise comme résolutions positives que du contenu textuel validé, sourcé et réutilisable; séparer question, échange et réponse technique.

## Futures suites Great Expectations

Construire des suites versionnées correspondant aux IDs B/S ci-dessus, avec tests de colonne, unicité composite, domaines, dates, taux manquants par source, relations, et checks temporels. Produire résultats par source/version; utiliser seuils distincts pour source inconnue vs vérité métier. Les changements de schéma doivent être contrôlés par tests de contrat avant promotion.
