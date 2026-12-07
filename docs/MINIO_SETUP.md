# MinIO AIStor local

## État du produit et version épinglée

Le dépôt MinIO Community Edition est archivé depuis avril 2026; ses binaires historiques ne sont plus maintenus. Le Compose utilise donc l'image officielle maintenue MinIO AIStor, version serveur `RELEASE.2026-09-19T17-05-25Z`, et le client officiel AIStor Client `RELEASE.2026-09-19T15-24-59Z`. Les deux versions proviennent du catalogue de versions publié par MinIO. Cette distribution est soumise aux conditions de licence MinIO; elle n'est pas l'ancienne édition communautaire AGPL. Pour les environnements de développement/test à un seul nœud, MinIO propose AIStor Free, avec une licence à obtenir auprès de MinIO. Elle est limitée à un nœud et 10 TiB, sans support; l'accord interdit l'usage en production. Lire les [conditions AIStor Free](https://www.min.io/legal/aistor-free-agreement) avant de l'activer.

## Préparation de la licence et démarrage

1. Copier `.env.example` vers `.env`, puis définir des identifiants locaux uniques et synchroniser `S3_ACCESS_KEY`/`S3_SECRET_KEY` si des clients hors du test Spark les utilisent.
2. Obtenir une licence AIStor Free par le parcours officiel MinIO et la placer dans `secrets/minio.license`. Le répertoire `secrets/` est ignoré par Git; ne jamais committer la licence.
3. Démarrer MinIO :

   ```bash
   docker compose up -d --wait minio
   docker compose ps minio
   curl -fsS http://localhost:9000/minio/health/ready
   ```

4. La console est sur [http://localhost:9001](http://localhost:9001). Les ports S3 et console sont publiés uniquement sur `127.0.0.1`. Les services Spark accèdent à l'API par `http://minio:9000` sur le réseau Compose `platform`.
5. Créer les buckets de façon idempotente : `make lakehouse-buckets`.

Le volume nommé `minio-data` conserve les objets au redémarrage. `docker compose down` ne le supprime pas; ne jamais utiliser `docker compose down -v` pour arrêter les services courants.

## Buckets initialisés

`scripts/lakehouse/init-buckets.sh` crée quatre buckets distincts :

| Bucket | Usage |
|---|---|
| `opsmind-bronze` | Arrivées brutes futures, événements et provenance. |
| `opsmind-silver` | Futures tables normalisées et contrôlées. |
| `opsmind-gold` | Futures tables agrégées et features validées. |
| `opsmind-checkpoints` | Checkpoints et métadonnées de reprise Spark, séparés des tables. |

La séparation par buckets permet de définir ultérieurement des identités, politiques et rétentions indépendantes. Aucun objet de production n'est créé en M07. Les préfixes/table paths seront définis par les prochaines missions.

## Vérifications

Le test S3 exécute put/read/delete sur un petit contenu synthétique et supprime l'objet de test. La console est vérifiée par HTTP. Le test Delta/Spark est décrit dans [DELTA_LAKE_SETUP.md](DELTA_LAKE_SETUP.md). L'installation et les options de licence sont couvertes par la [documentation conteneur AIStor](https://docs.min.io/aistor/installation/container/install/) et la [documentation des licences](https://docs.min.io/aistor/operations/licenses/).

Le service ne doit pas être exposé à un réseau public. Les valeurs `.env.example` sont des exemples et doivent être remplacées avant tout usage partagé. Le stockage AIStor Free ne chiffre pas les données au repos; il convient ici uniquement aux tests locaux sans données réelles.
