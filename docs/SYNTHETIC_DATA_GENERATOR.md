# Générateur de données synthétiques

## Objectif et garde-fous

`ingestion.generators.SyntheticDataGenerator` crée des enregistrements de démonstration déterministes en flux, sans générer de fichier lors de l'import du module. Chaque objet porte `data_origin: "synthetic"`, un identifiant source stable, des IDs UUIDv5 déterministes et, pour les tickets, la graine et version du générateur. Titres/descriptions sont préfixés `[SYNTHETIC DEMO]`. Ces enregistrements ne représentent aucune observation historique et ne doivent pas servir de labels d'entraînement réels.

Pour assurer cette séparation, M04 ajoute `data_origin` requis aux quatre schémas JSON M03; le changement est une extension de provenance justifiée, sans changement des champs métier. Un schéma supplémentaire décrit les métriques synthétiques. Tous les enregistrements générés sont validés via JSON Schema Draft 2020-12 au moment de l'itération.

## Types générés

| Flux | Champs clés | Relation / cohérence |
|---|---|---|
| Tickets | UUID, ID source, titre, description, catégorie/sous-catégorie, priorité, urgence, impact, statut, dates, origine | Priorité déterminée par une règle illustrative impact×urgence déclarée dans le code; pas une règle de SLA métier approuvée. |
| Techniciens | UUID, équipe, compétences, expertise, disponibilité, charge et `observed_at` | 8 profils synthétiques avec compétences prédéfinies; charge calculée à partir des tickets ouverts/en cours de ce lot et datée au même instant. |
| Affectations | Ticket, technicien, équipe, temps, état, score compatibilité et facteurs | Candidat choisi uniquement parmi les profils ayant le domaine de compétence simulé; décision d'un « supervisor » est simulée. |
| Événements | Création, changement de priorité, affectation, statut et résolution | Horodatés, ordonnés et reliés au ticket; chaque payload marque l'origine synthétique. |
| Métriques | Entrées, tickets ouverts/en cours, résolus, durée moyenne de résolution, compte par catégorie | Agrégées exclusivement depuis le lot synthétique, avec `population_size` et `data_origin`. Ce ne sont pas des métriques Grafana/production. |

Les champs n'ont pas de valeur métier validée; catégories, règle de priorité, charge, compétence et durées sont conçues pour visualiser les flux et valider des contrats, non évaluer la performance d'un modèle.

## API de génération et limites

```python
from ingestion.generators import SyntheticDataGenerator

generator = SyntheticDataGenerator(seed=42, as_of="2026-12-06T00:00:00+00:00")
for ticket in generator.iter_tickets(count=100):
    ...
for event in generator.iter_events(count=100, delay_seconds=0.25):
    ...
```

Flux disponibles : `iter_tickets(count)`, `iter_technicians(ticket_count)`, `iter_assignments(count)`, `iter_events(count, delay_seconds)` et `iter_metrics(count)`. Les événements peuvent être consommés au fil de l'eau avec un délai réglable. Chaque flux régénère déterministement les petits états nécessaires; la mémoire est O(techniciens) pour la charge, ou O(1) par enregistrement pour tickets/événements. Éviter de convertir un flux en `list` sur un grand `count`.

Le générateur valide les nombres non négatifs, exige un timestamp timezone-aware, utilise une date d'observation déterministe par défaut et prend une graine explicite. Même version, graine, `as_of` et nombre donnent les mêmes IDs et contenus.

## Écriture JSONL explicite

Aucun fichier n'est créé par défaut. L'écriture nécessite une commande explicite et un dossier :

```bash
python -m ingestion.generators.cli \
  --count 100 \
  --seed 42 \
  --output-dir data/samples/generated \
  --event-delay-seconds 0
```

Cela écrit tickets, techniciens, affectations, événements et métriques en JSONL sous `data/samples/`, répertoire ignoré par Git. Le générateur ne publie rien à Kafka et n'écrit pas dans Bronze/Silver/Gold. Utiliser un compte réduit en classe et conserver le seed/version avec tout artefact de démonstration.

## Utilisation pour IA

- Ne pas mélanger avec des tickets observés. Si besoin d'un jeu combiné à l'avenir, inclure `data_origin` dans toutes tables/features et séparer les métriques.
- Ne pas utiliser synthétique comme label de priorité réel ni comme validation/test d'un modèle entraîné sur source réelle.
- Les affectations/charges/solutions générées encodent artificiellement les mêmes règles qui les ont produites; leurs scores seraient circulaires.
- Une utilisation ML de données synthétiques nécessite une justification, des objectifs limités à tests logiciels, et une approbation séparée avant tout entraînement/rapport de performance.
