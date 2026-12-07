# Mapping des sources vers le modèle commun

## Codes de disponibilité

- **Disponible** : colonne/champ documenté ou observé dans la source.
- **Partiel** : information indirecte, limitée à un sous-ensemble, ou sémantique moins riche.
- **Absent** : source/documentation consultée indique qu'il n'existe pas.
- **À vérifier** : la page consultée ne suffit pas à l'affirmer; vérifier fichier/manifest exact.

Une valeur `Partiel` ne doit pas être promue en champ métier plus fort sans examen.

| Champ canonique | UCI | GitHub synthétique | Mendeley Help Desk | Règle de mapping |
|---|---|---|---|---|
| Identifiant ticket | Disponible: `number` | Disponible: `ticket_id` | Partiel: page décrit IDs; `issue_id` dans miroir dérivé | String + `source_id`; créer UUID canonique distinct. |
| Titre | Absent | Absent dans schéma documenté | À vérifier | Null si absent; ne pas extraire un titre arbitraire du texte. |
| Description | Absent: UCI déclare que les attributs textuels ne sont pas inclus | Absent | Partiel: commentaires/messages seulement pour échantillon; source CSV à vérifier | `description` null sauf si source comporte véritable champ. Le texte de commentaire reste une conversation référencée. |
| Catégorie | Disponible: `category` | Disponible: `category` | Partiel/à vérifier: page dit catégorie, détail colonnes sous `FEATURES.md` | Préserver source; table de mapping versionnée vers vocabulaire canonique. |
| Sous-catégorie | Disponible: `subcategory` | Disponible: `sub_category` | À vérifier | Conserver champ original distinct, mapping optionnel. |
| Priorité | Disponible: `priority` | Disponible: `priority` en P1–P4 | Partiel: page dit priorité; miroir montre `issue_priority`/Highest, High, Medium, Low, ... | Garder source brute; convertir seulement selon règle approuvée ci-dessous. |
| Urgence | Disponible: `urgency` | Absent | À vérifier | Mapper UCI codes 1/2/3 vers libellé high/medium/low conformément au dictionnaire UCI; ne pas inférer ailleurs. |
| Impact | Disponible: `impact` | Absent | À vérifier | Même règle que urgence. |
| Groupe support | Disponible: `assignment_group` | Partiel: `agents.primary_category` représente spécialité, pas groupe | Partiel: assignés/changements annoncés; groupes à vérifier | Identifiant source et libellé de groupe ne sont pas interchangeables avec catégorie. |
| Technicien affecté | Disponible: `assigned_to` | Disponible via `assigned_agent_id`; agent join `agents.agent_id` | Disponible conceptuellement (agent assigné/historique); noms de colonnes à vérifier | Qualifier l'ID par source; conserver null d'attente d'affectation. |
| Compétences | Absent (pas de profil technique) | Partiel: `primary_category`, tier agent; aucune taxonomie/niveau validé | À vérifier | Une spécialité peut alimenter un domaine candidat mais ne prouve pas les compétences. |
| Disponibilité | Absent | Absent | Absent/à vérifier | Nécessite futur référentiel ou flux opérationnel, jamais dérivée d'assignations passées seules. |
| Charge courante | Absent | Absent | Absent | Peut être calculée plus tard depuis file ouverte complète et datée; aucun champ source ne l'expose directement. |
| Statut | Disponible: `incident_state`, `active` | Partiel: indicateurs de tickets actifs/reopen; pas de champ `status` dans CSV | Partiel: page confirme l'historique statut; noms de colonne à vérifier | Table de correspondance explicite; garder état brut et granularité du cycle. |
| Date création | Disponible: `opened_at`, `sys_created_at` | Disponible: `created_at` | Partiel: dates de départ annoncées; colonnes à vérifier | Garder dates distinctes selon sens source; UTC normalisé si fuseau connu. |
| Date mise à jour | Disponible: `sys_updated_at` par ligne événement | Absent | Partiel: historique de changements datés annoncé | Horodatage événement distinct de ticket.updated_at. |
| Date première réponse | Absent | Disponible: `first_response_at` | À vérifier | Conserver et contrôler définition de réponse. |
| Date résolution | Disponible: `resolved_at` | Partiel: `closed_at` et durée résolution, pas de `resolved_at` distinct | Partiel: heure de résolution annoncée | Ne pas assimiler clôture et résolution. |
| Date fermeture | Disponible: `closed_at` | Disponible: `closed_at` | Partiel/à vérifier | Normaliser séparément. |
| Résolution textuelle | Absent: `close_code` seul est un code | Absent | Partiel: résolution/codes et messages; texte solution exploitable non établi | Un statut ou code de résolution n'est pas une procédure technique. |
| Historique événements | Disponible: event log (plusieurs lignes/incidents) | Absent | Disponible: change history; snapshots par cycle | Une source événementielle reste à granularité originale avant transformation. |
| Solution exploitable RAG | Absent | Absent | À vérifier, probablement partiel dans notes/commentaires | Évaluer contenu et droits humainement; commentaires ne sont pas automatiquement des résolutions. |
| Documentation technique | Absent | Absent | Absent | Corpus à obtenir séparément. |

## Règles de normalisation prioritaires

### Priorité

Les étiquettes communes P1–P4 ne sont pas universelles par simple égalité de nom. Règles candidates à confirmer par l'équipe avant d'entraîner :

| Valeur source | Valeur standard candidate | Statut |
|---|---|---|
| GitHub `P1`, `P2`, `P3`, `P4` | P1, P2, P3, P4 respectivement | Direct au niveau syntaxique; vérifier sémantique SLA documentée par l'auteur. |
| UCI `priority` numérique | Ordre inverse : 1→P1, 2→P2, 3→P3, 4+→P4 | Proposition fondée sur l'ordre usuel et le champ UCI « calculated priority »; vérifier valeurs présentes et définition de toutes classes avant activation. Garder source numérique. |
| Mendeley `issue_priority` / valeur source | Highest→P1; High→P2; Medium→P3; Low/Lowest→P4 | Proposition ordinale. Valeurs source réellement couvertes et sémantique de chaque catégorie à vérifier dans `FEATURES.md`; autres valeurs non mappées, mises en quarantaine/NULL avec motif. |

Jamais de label calculé à partir d'impact/urgence pour remplacer un `priority` absent dans l'ensemble d'entraînement sans distinguer le label synthétique/règle. UCI a une priorité présente selon sa documentation; la logique native peut refléter les mêmes attributs, donc la fuite/tautologie doit être étudiée.

### Statut, dates, durées

- Ne pas convertir `active=false` directement en `closed` si l'état source distingue annulé/clos; utiliser `incident_state` avec référentiel.
- Un `closed_at` ne remplace pas `resolved_at` et vice-versa.
- Les durées `ttfr_hours`, `resolution_hours` GitHub sont dérivées par la source; ne pas les recalculer sans comparer définition et timestamps. Conserver l'unité et le flag source.
- Mendeley workflow time peut être en secondes selon la documentation/colonnes, mais vérifier le dictionnaire `FEATURES.md`; nom, unité et convention avant conversion.
- Fuseau non mentionné : stocker timestamp original et marquer timezone inconnue au lieu de supposer UTC. Conversion UTC seulement après règle documentée.

## Identifiants, doublons et provenance

- Namespace IDs : `(source_id, source_entity, external_id)`; identifiant d'agent de `agents.csv` n'est pas l'ID analyste UCI même si numérique identique.
- Tickets GitHub liés à `agents.csv` et `merchants.csv` par les IDs source dans le contexte du même commit.
- UCI : `number` regroupe les événements; événements distingués par locators et/ou séquence, pas par incident seul.
- Mendeley snapshots/historique peuvent multiplier les lignes par assignee turn; garder clé source et cycle avant de créer des affectations canoniques.
- Versionner le commit GitHub, version Mendeley (3), hash UCI capturé et date d'acquisition. Chaque table Silver/Gold référence la version de mapping et le record source.
- Deduplication dans une source : distinguer double extraction répétée d'une vraie ligne identique. UCI mentionne explicitement des répétitions possibles; ne pas appliquer `drop_duplicates` global sur événements.

## Champs à compléter ultérieurement (synthétique ou référentiel)

À valider séparément, avec marquage `data_origin=synthetic|reference|observed`: titres/descriptions pour les corpus qui n'en contiennent pas; charge/disponibilité datées; catalogue de compétences vérifié; exemples de solutions documentées; tickets modernes de workflow pouvant être produits synthétiquement si les données source ne couvrent pas ces usages. Les données synthétiques ne doivent pas être mélangées aux observations réelles sans étiquette et provenance explicites, ni servir de labels réels d'évaluation.
