# Schémas d'échange — version 1.0

Fichiers JSON Schema Draft 2020-12 :

- `ticket.schema.json` : vue normalisée d'un ticket avec valeurs sources et standard séparées.
- `ticket-event.schema.json` : enveloppe pour événement de source/CDC, avec provenance et timestamps.
- `technician.schema.json` : profil et snapshot optionnel de disponibilité/charge; ces propriétés peuvent être nulles car les datasets historiques ne fournissent pas l'état présent.
- `assignment.schema.json` : un cycle d'affectation ou une proposition; `compatibility_score` est null tant qu'aucun moteur interne n'a calculé de score.

Le champ `source_id` est un UUID du registre de sources, non le nom ou ID du dataset. Les identifiants originaux sont conservés en champs `source_*` et ne sont jamais des clés globales. Les colonnes additionnelles sont interdites à la racine pour encourager une évolution contrôlée; les extensions originales passent dans `attributes_source` ou `payload`.

M04 ajoute `data_origin` (requis, `observed` ou `synthetic`) aux quatre contrats. Cette évolution est nécessaire pour garantir que les enregistrements de démonstration restent identifiables et séparables des observations, comme requis en M04; elle ne change pas les champs métiers du modèle M03.

Ces schémas décrivent des contrats futurs; ils ne valident pas les fichiers sources. Ils ne contiennent aucun enregistrement réel ou artificiel. Incrémenter la version lors d'un changement incompatible et ajouter les règles de compatibilité dans la documentation avant ingestion.
