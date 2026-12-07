# Architecture de stockage Lakehouse

## Chemin prévu

```mermaid
flowchart LR
  PG[(PostgreSQL)] --> DBZ[Debezium / Kafka Connect]
  DBZ --> K[(Kafka topics CDC)]
  K -. future mission .-> SP[Spark Structured Streaming]
  SP -. événements bruts futurs .-> B[(Bronze Delta)]
  B -. jobs batch futurs .-> S[(Silver Delta)]
  S -. agrégats futurs .-> G[(Gold Delta)]
  SP -. checkpoints séparés .-> C[(Bucket checkpoints)]
  B --> M[(MinIO AIStor / stockage S3)]
  S --> M
  G --> M
  C --> M
```

M07 déploie uniquement le service objet et valide les primitives S3 et Delta. Les flèches pointillées représentent l'architecture cible; aucun flux Kafka→Spark, aucune table Bronze/Silver/Gold métier et aucune transformation ne sont exécutés dans cette mission.

## Organisation

| Zone logique | Bucket | Chemin Delta cible (indicatif) |
|---|---|---|
| Bronze | `opsmind-bronze` | `s3a://opsmind-bronze/<source>/<table>/` |
| Silver | `opsmind-silver` | `s3a://opsmind-silver/<domaine>/<table>/` |
| Gold | `opsmind-gold` | `s3a://opsmind-gold/<produit>/<table>/` |
| Checkpoints | `opsmind-checkpoints` | `s3a://opsmind-checkpoints/<job>/<query-id>/` |

Des buckets distincts séparent les droits d'accès et futures politiques de rétention; les checkpoints sont isolés car ils ne sont pas des données analytiques ou des tables Delta. Un bucket « metadata » n'est pas nécessaire sans catalogue externe. Le journal `_delta_log` reste dans le répertoire de chaque table Delta, selon le protocole Delta.

## Provenance et limites

Les futures écritures Bronze devront préserver au minimum le nom/version de source, la table/topic, la clé métier, l'opération CDC, le timestamp source, l'offset/LSN et l'heure d'ingestion. Les lignes synthétiques doivent garder un attribut explicite de provenance, conformément au schéma opérationnel. M07 n'importe ni jeux de données ni données réelles.

Le stockage ne constitue pas une politique de gouvernance : rétention, effacement, chiffrement, IAM par zone et catalogue sont des sujets à définir. AIStor Free est limité au développement/test mono-nœud; les données du test sont supprimées. Aucun service lourd de catalogue, metastore, Airflow ou Spark distribué n'est ajouté.
