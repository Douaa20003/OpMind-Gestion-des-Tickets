# Analyse des datasets retenus

État de la recherche au 5 décembre 2026. Les sources web consultées et aperçus décrits ci-dessous ont été inspectés à distance; aucun des trois jeux n'a été téléchargé intégralement sur le poste. « Observé » signifie confirmé par la page ou l'aperçu de la source citée. Les champs non explicitement énumérés dans la page source restent à vérifier sur la version exacte avant ingestion.

## Synthèse

| Dataset | Source et accès | Format / taille / volume publiés | Données et licence | Lecture distante |
|---|---|---|---|---|
| Incident Management Process Enriched Event Log | [UCI #498](https://archive.ics.uci.edu/dataset/498/incident%2Bmanagement%2Bprocess%2Benriched%2Bevent%2Blog), DOI [10.24432/C57S4H](https://doi.org/10.24432/C57S4H). | CSV `incident_event_log.csv`; page UCI indique 44.1 MB et téléchargement compressé 2.3 MB; 141,712 événements, 24,918 incidents, 36 attributs. | Journal séquentiel anonymisé dérivé d'un audit ServiceNow. CC BY 4.0. | Métadonnées disponibles. Le dépôt expose téléchargement et `ucimlrepo.fetch_ucirepo`; aucune API de streaming ligne/parquet n'est documentée. L'import UCI peut matérialiser le dataset complet. Lecture HTTP en plages non vérifiée. |
| Synthetic ITSM Helpdesk Ticket Dataset | Dépôt [GitHub drapertoby/itsm-ticket-dataset](https://github.com/drapertoby/itsm-ticket-dataset). | Trois CSV : `tickets.csv`, `agents.csv`, `merchants.csv`; « un peu plus de 2 000 » tickets, 20 agents, 112 merchants selon le README. Taille en octets non publiée. | Données explicitement synthétiques; fichier de licence MIT dans le dépôt. Les colonnes sont listées dans son README; en-têtes CSV consultés à distance. | Les fichiers CSV bruts sont consultables via GitHub. `tickets.csv` peut être lu progressivement par un client CSV sur URL, si l'accès et la configuration HTTP du client le permettent; pas d'API filtrée/paginée indiquée. Le navigateur montre le CSV mais le lecteur côté client n'a pas été exécuté. |
| Help Desk Tickets | [Mendeley Data, version 3](https://data.mendeley.com/datasets/btm76zndnt/3), DOI [10.17632/btm76zndnt.3](https://doi.org/10.17632/btm76zndnt.3). | Collection de CSV, XLSX et fichiers de documentation : `issues.csv`, `issues_change_history.csv`, `issues_snapshots.csv`, `scored_issues_snapshot_sample.xlsx`, `sample_utterances.csv`, `holidays_by_country.csv`, `FEATURES.md`, `EXAMPLE.md`, schéma de processus. La page consultée ne publie ni tailles par fichier ni décompte de lignes. | Tickets réels anonymisés, issus d'un système de helpdesk 2007–mars 2023. Licence CC BY 4.0 indiquée sur la page de la version 3. | Mendeley indique téléchargement global et documente une API de métadonnées/fichiers; aucun filtrage par lignes/streaming n'est indiqué. Un miroir Hugging Face tiers `tasksource/help-desk-tickets` est streamable en Parquet, mais il s'agit de vues dérivées : 67,048 lignes/3.17 MB au total sur sa page, et 357 tickets avec texte dans la vue `reporter_messages`. Ne pas confondre ces chiffres avec les comptes des fichiers originaux ni traiter ce miroir comme source canonique. |

## 1. UCI — colonnes du fichier d'événements

La page UCI décrit explicitement ces 36 attributs. Le fichier est event-level : un incident (`number`) peut avoir plusieurs enregistrements. Les descriptions textuelles ne figurent pas dans le log. La page mentionne des valeurs manquantes signifiant « information inconnue » et des lignes identiques possibles lorsque le log ne contient pas tous les attributs du processus.

| Colonne observée | Description source résumée |
|---|---|
| `number` | Identifiant d'incident (case). |
| `incident_state` | État du processus d'incident. |
| `active` | Indique l'incident actif ou clos/annulé. |
| `reassignment_count` | Nombre de changements de groupe ou analyste. |
| `reopen_count` | Nombre de rejets de résolution par le demandeur. |
| `sys_mod_count` | Nombre de mises à jour jusqu'à l'enregistrement. |
| `made_sla` | Indicateur SLA. |
| `caller_id` | Identifiant anonymisé du demandeur affecté. |
| `opened_by` | Identifiant anonymisé de l'ouvreur. |
| `opened_at` | Date/heure d'ouverture déclarée. |
| `sys_created_by` | Identifiant du créateur système. |
| `sys_created_at` | Date/heure de création système. |
| `sys_updated_by` | Identifiant de l'acteur de mise à jour. |
| `sys_updated_at` | Date/heure de mise à jour de l'événement. |
| `contact_type` | Canal de déclaration. |
| `location` | Identifiant du lieu. |
| `category`, `subcategory` | Catégorie et sous-catégorie du service affecté. |
| `u_symptom` | Code/description du symptôme perçu; pas le récit libre du ticket. |
| `cmdb_ci` | Identifiant optionnel de l'élément affecté. |
| `impact`, `urgency` | Niveaux 1 élevé, 2 moyen, 3 faible selon la description UCI. |
| `priority` | Priorité calculée par la source depuis impact/urgence. |
| `assignment_group`, `assigned_to` | Identifiants du groupe et de l'agent affectés. |
| `knowledge` | Indique l'usage d'une base de connaissance. |
| `u_priority_confirmation` | Indique une double vérification de priorité. |
| `notify` | Catégorie de notification émise. |
| `problem_id`, `rfc`, `vendor`, `caused_by` | Références de problème, change request, fournisseur et cause/change. |
| `close_code` | Code de résolution, sans texte de solution. |
| `resolved_by`, `resolved_at` | Identifiant du résolveur et date/heure de résolution. |
| `closed_at` | Date/heure de clôture; la source le décrit comme variable dépendante avec `resolved_at` fortement corrélé. |

## 2. GitHub — colonnes et limites observées

README et en-tête du CSV sont consultés dans le dépôt public. `tickets.csv` a un en-tête de 19 colonnes :

`ticket_id`, `merchant_id`, `category`, `sub_category`, `priority`, `created_at`, `is_legacy`, `assigned_agent_id`, `category_mismatch`, `first_response_at`, `closed_at`, `ttfr_hours`, `resolution_hours`, `response_breached`, `resolution_breached`, `is_reopened`, `is_reopen_child`, `is_incident_ticket`, `csat_score`.

`agents.csv` : `agent_id`, `agent_name`, `tier`, `primary_category`, `shift_region`, `efficiency_multiplier`.

`merchants.csv` selon README : `merchant_id`, `merchant_name`, `sector`, `tier`, `region`.

L'aperçu indique que des tickets ouverts ont des valeurs vides intentionnelles (`assigned_agent_id`, `first_response_at`, `closed_at`, `csat_score` entre autres). Il n'y a pas de titre/description de problème ni de texte de résolution dans le schéma documenté. `category_mismatch`, breach flags et métriques de durée sont des attributs synthétiques; les conserver comme provenance source, ne pas les transformer en règle opérationnelle vraie. Le champ `tier` d'agent ne prouve pas un niveau de compétence normalisé; `primary_category` est une spécialité déclarée, pas une taxonomie multi-compétence. Il n'y a pas d'historique d'événements ni d'état courant de disponibilité/charge.

## 3. Mendeley — colonnes confirmées et limites d'inspection

Correction M04 : la page officielle confirme les fichiers et renvoie à `FEATURES.md`/`EXAMPLE.md`. Sans télécharger l'archive complète, j'ai retrouvé cette documentation dans le commit fichier-par-fichier du [miroir HF](https://huggingface.co/datasets/tasksource/help-desk-tickets/tree/12a11c817ceb3de219d33a01e48cd2cc32a721c2). Les champs ci-dessous sont documentés par ce miroir comme reproduits de la source; le projet n'a pas comparé les empreintes des fichiers à l'archive officielle. La graphie du nom snapshots diffère entre la page officielle (`issues_snapshots.csv`) et ce commit (`issues_snapshot.csv`).

La fiche officielle décrit néanmoins les contenus :

- `issues.csv` : `id`, `issue_num`, `issue_proj`, `issue_reporter`, `issue_assignee`, `issue_contr_count`, `issue_priority`, `issue_type`, `issue_created`, `issue_resolution_date`, `issue_resolution`, `issue_status`, `issue_comments_count`, `last_change_date`, `wf_total_time`, `processing_steps`, et durées `wf_{S}`/`wfe_{S}`.
- `issues_change_history.csv` : `id`, `issueid`, `field`, `value`, `created`, `change_group_id`.
- `issues_snapshot.csv` dans le commit du miroir (nom pluriel dans le descriptif Mendeley) : champs de `issues.csv` plus `started`, `ended`, `turn`.
- `scored_issues_snapshot_sample.xlsx` : échantillon stratifié noté par un responsable pour évaluer la performance de résolution.
- `sample_utterances.csv` : `issuedid`, `id`, `comment_seq`, `utr_seq`, `author`, `created`, `is_private`, `actionbody`, `author_role`; commentaires reporter/helpdesk pour tickets échantillonnés.
- `holidays_by_country.csv` : `country`, `date`.

Le miroir HF `main` actuel expose aussi des vues dérivées, dont une vue textuelle d'un sous-ensemble. Le connecteur M04 cible le commit historique épinglé qui conserve les fichiers CSV par fichier; les deux variantes du miroir ne doivent pas être confondues.

La valeur `issue_resolution` reflétée par l'aperçu est une classe de résultat (ex. Done, Duplicate, Cannot Reproduce), pas une explication technique réutilisable. Seuls des commentaires ou une résolution textuelle explicitement vérifiés constituent un candidat de résolution RAG, à filtrer et à contrôler.

## Accessibilité et recommandation de lecture progressive

| Source | Métadonnées | Petit aperçu | Itération à distance | Limite |
|---|---|---|---|---|
| UCI | Oui, fiche et variables consultables. | Colonnes/description, pas d'extrait ligne contrôlé dans cette analyse. | Non documentée par UCI. Le fetcher Python recommandé charge les matrices; tester un miroir/dépôt HTTP autorisé ou un accès partiel sans rapatrier le CSV avant d'implémenter. | 44.1 MB brut annoncé; la lecture page web n'est pas un flux de production. |
| GitHub | Oui. | README et en-têtes/quelques lignes du CSV consultés via le navigateur. | Faisable techniquement avec URL `raw.githubusercontent.com` et un lecteur progressif, sous réserve de limite, version immuable et continuité du service; aucune pagination/filtre du CSV. | Source mutable (`main`); pinner un commit SHA, respecter les limites GitHub, enregistrer checksum et licence. |
| Mendeley | Oui. | Fiche version 3 consultée; aperçu séparé via miroir HF tiers. | Fiche officielle ne documente pas de streaming ligne à ligne. HF `datasets` propose `streaming=True` pour dataset HF; le miroir annoncé a formats Parquet et config limitée. Il faut vérifier sa révision, configs, fichiers inclus et correspondance exacte avant usage. | La vue texte du miroir n'est qu'un échantillon sélectionné, pas tous les tickets ni un substitut assuré de l'archive Mendeley. |

Ne pas lancer `fetch_ucirepo`, télécharger l'archive Mendeley ou cloner les CSV GitHub en entier pour cette mission. Le mode progressif approprié sera choisi par dataset : UCI nécessite une option validée; GitHub peut se lire en flux HTTP à version épinglée; Mendeley peut utiliser le miroir HF streamable seulement si la couverture et la provenance conviennent. Le streaming logiciel ne rend pas ces snapshots historiques « temps réel » : ce ne sont pas des événements live.

## Sources

- UCI fiche officielle : https://archive.ics.uci.edu/dataset/498/incident%2Bmanagement%2Bprocess%2Benriched%2Bevent%2Blog
- Dépôt et README GitHub : https://github.com/drapertoby/itsm-ticket-dataset
- En-tête distant GitHub tickets : https://raw.githubusercontent.com/drapertoby/itsm-ticket-dataset/main/tickets.csv
- Mendeley Data version 3 : https://data.mendeley.com/datasets/btm76zndnt/3
- Documentation API Mendeley : https://data.mendeley.com/api/docs/
- Miroir HF tiers et dataset card : https://huggingface.co/datasets/tasksource/help-desk-tickets
- Docs Hugging Face sur le streaming : https://huggingface.co/docs/datasets/en/stream
