# Delta Lake et Spark local

## Matrice de versions retenue

| Élément | Version exacte | Motif |
|---|---|---|
| Apache Spark / PySpark | 4.1.4 | Version stable; Java 17/21, Scala 2.13 et Python 3.10+. Le test utilise l'image officielle `apache/spark:4.1.4` et le mode `local[2]`. |
| Delta Lake Spark | 4.3.0 | Le tableau officiel de compatibilité donne Delta 4.3.x pour Spark 4.0.x et 4.1.x. Coordonnée : `io.delta:delta-spark_2.13:4.3.0`. |
| Hadoop AWS S3A | 3.4.1 | Aligné avec la version Hadoop 3.4.1 de la distribution Spark retenue. Coordonnée : `org.apache.hadoop:hadoop-aws:3.4.1`. |
| AWS SDK Java v2 | 2.24.6 transitif | Version publiée dans le rapport de dépendances de `hadoop-aws:3.4.1`; ne pas ajouter une autre version à la main. |
| Java | 17 ou 21 | Versions prises en charge par Spark 4.1.4. L'hôte dispose de Java 21. |

Spark 4.1.4 requiert Scala 2.13; l'artefact Delta suffixé `_2.13` est donc obligatoire. Hadoop `hadoop-common` et `hadoop-aws` doivent garder exactement la même version. Le client AWS doit rester celui résolu par le POM Hadoop. Ne pas injecter de JAR Hadoop/AWS plus récent en remplacement. La matrice s'appuie sur la [compatibilité des versions Delta](https://docs.delta.io/releases/), la [documentation Spark 4.1](https://spark.apache.org/docs/4.1.4/) et le [rapport Hadoop AWS 3.4.1](https://hadoop.apache.org/docs/r3.4.1/hadoop-aws/dependency-analysis.html). Pour diagnostiquer les erreurs S3A, Hadoop recommande d'utiliser le SDK exact avec lequel `hadoop-aws` a été compilé ([guide de dépannage](https://hadoop.apache.org/docs/current/hadoop-aws/tools/hadoop-aws/troubleshooting_s3a.html)).

## Configuration S3A

Le test de compatibilité charge les dépendances avec `spark-submit --packages`; le cache Ivy se trouve dans le conteneur Spark temporaire. La session configure :

```text
spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
spark.hadoop.fs.s3a.endpoint=http://minio:9000
spark.hadoop.fs.s3a.path.style.access=true
spark.hadoop.fs.s3a.connection.ssl.enabled=false
spark.hadoop.fs.s3a.aws.credentials.provider=org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider
```

Les clés viennent de `.env` et ne sont pas inscrites dans le script. `path.style.access=true` est nécessaire pour MinIO; l'endpoint interne Docker n'est pas `localhost`. Aucun Hive Metastore ni catalogue externe n'est ajouté : les validations M07 utilisent les chemins Delta, et le choix d'un catalogue multi-utilisateur est reporté.

## Test technique

Après avoir placé une licence valide dans `secrets/minio.license` et configuré `.env` :

```bash
make lakehouse-test
```

Le script attend MinIO en bonne santé, vérifie la console, crée les buckets, fait put/read/delete d'un objet, démarre un conteneur Spark local, écrit trois lignes synthétiques en Delta, vérifie le journal `_delta_log`, redémarre le conteneur, relit les lignes, puis supprime la table de test et le conteneur Spark. Les artefacts de test ne sont pas conservés.

Spark utilise 2 cœurs locaux et un driver de 1 Gio; le conteneur de test est limité à 3 Gio. Ce n'est pas un cluster et aucun pipeline Kafka n'est inclus. Si Maven Central ou les dépôts réseau ne sont pas accessibles lors de `spark-submit --packages`, le test échoue avec l'erreur de résolution des artefacts et la première exécution doit être reportée jusqu'au rétablissement du réseau.
