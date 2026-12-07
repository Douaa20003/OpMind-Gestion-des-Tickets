# Stratégie d'accès et d'acquisition des sources

## Principes

- Lecture en flux/itérateur avec une limite obligatoire et une limite de sécurité. Les connecteurs ne fusionnent pas les sources et ne matérialisent pas de fichiers complets.
- Séparer métadonnées, échantillon et lecture progressive; le mot « streaming » désigne ici le mode de lecture distant, pas un flux d'événements IT en temps réel.
- Conserver nom de source, version/commit, identifiants externes, checksum lorsqu'un fichier est disponible et horodatage d'acquisition dans les futurs enregistrements de provenance.
- Les schémas M03 sont des contrats normalisés, pas des schémas des lignes brutes des datasets. Les connecteurs valident les en-têtes/colonnes brutes documentés; seules les données futures normalisées doivent être validées contre les contrats ticket/technicien/événement/affectation.
- Les erreurs d'accès ou de schéma sont propagées avec leur source; elles ne deviennent pas des listes vides silencieuses.

## UCI Incident Management

La fiche UCI documente un ZIP téléchargeable contenant `incident_event_log.csv` (2,3 MB compressé, 44,1 MB CSV) et recommande `ucimlrepo.fetch_ucirepo`, qui récupère le jeu complet. Aucun endpoint officiel d'itération des lignes ou de streaming n'est documenté. Les requêtes de plages HTTP/récupération partielle de l'archive n'ont pas été validées et ne sont donc pas utilisées.

`UCIIncidentSource` permet de vérifier la page metadata (lecture maximale de 8 KiB) et retourne les métadonnées de la fiche. `iter_records` et `read_sample` échouent explicitement avec `UnsupportedProgressiveRead`; ils ne démarrent aucun téléchargement. Jusqu'à une validation d'accès par plages sur l'archive, la source peut alimenter le modèle par son dictionnaire de colonnes seulement. Si un échantillon est indispensable, demander une ressource officielle pré-échantillonnée ou obtenir l'accord explicite pour extraire le ZIP complet dans un espace temporaire ignoré et contrôlé; cette dernière option sort de la règle actuelle « aucun dataset complet ».

## GitHub ITSM

`GitHubITSMSource` résout la référence configurable en SHA via l'API GitHub, puis lit les CSV sur `raw.githubusercontent.com/<repo>/<sha>/<file>`. Cela évite le nom de branche mutable pendant une lecture. `metadata()` vérifie les en-têtes des trois fichiers; `read_sample()` et `iter_records()` sont limités. L'itérateur ferme le flux dès le nombre demandé; une erreur réseau après des lignes lues est signalée, sans relancer le flux au milieu et risquer de produire des doublons.

La lecture progressive du CSV ne fournit pas de filtres ou pagination côté serveur. Un petit échantillon ne constitue pas un test de la qualité ou de la couverture de toutes les lignes. Le README indique fichiers synthétiques; les valeurs doivent donc conserver `data_origin=observed` au sens « observé dans le dataset source », sans être qualifiées de données de production réelles. Le SHA utilisé est exposé dans `metadata()` et dans le résultat du contrôle d'accessibilité.

## Mendeley Help Desk Tickets et miroir HF

La fiche officielle [Mendeley v3](https://data.mendeley.com/datasets/btm76zndnt/3) documente les fichiers, la licence CC BY 4.0 et les références vers `FEATURES.md`/`EXAMPLE.md`, sans endpoint de lecture paginée des lignes. L'archive officielle complète n'est pas téléchargée. Un commit historique du dépôt HF [tasksource/help-desk-tickets](https://huggingface.co/datasets/tasksource/help-desk-tickets/tree/12a11c817ceb3de219d33a01e48cd2cc32a721c2) contient les CSV fichier-par-fichier et la documentation de champs reproduite. Le dépôt dit que ces fichiers sont copiés sans modification; nous n'avons pas comparé leurs empreintes à Mendeley. C'est donc un miroir tiers épinglé, et non une copie certifiée.

`MendeleyHFSource` utilise l'URL du fichier au commit fixe et `datasets.load_dataset("csv", data_files=..., streaming=True)`, avec limite de lignes. Les en-têtes sont lus séparément via une requête HTTP bornée. Les colonnes requises viennent de `FEATURES.md` du miroir pour `issues.csv`, `issues_snapshot.csv`, `issues_change_history.csv`, `sample_utterances.csv` et `holidays_by_country.csv`; les deux fichiers de workflow exigent aussi au moins une colonne `wf_*`. Le champ `issue_resolution` décrit une classe de résultat, pas une explication technique réutilisable. `sample_utterances.csv` est un sous-ensemble de commentaires et ne représente pas tous les échanges.

La page Mendeley emploie aussi la graphie `issues_snapshots.csv` dans son descriptif, alors que l'arborescence du commit miroir donne `issues_snapshot.csv`. Le connecteur utilise le nom présent dans le miroir épinglé; il faut confirmer le nom et l'empreinte du fichier auprès de l'archive officielle avant une acquisition canonique. `MENDELEY_HF_REVISION` fixe la révision par défaut; un autre SHA complet peut être passé explicitement. Le client HF n'est pas installé automatiquement; `requirements-sources.txt` le fournit en option.

## Limites réseau, mémoire et cache

- GitHub et la vérification UCI utilisent un tampon de ligne et un nombre borné d'enregistrements; le téléchargement peut néanmoins transférer une partie du fichier correspondant au tampon HTTP avant arrêt.
- HF `streaming=True` expose un itérateur paresseux. La librairie peut conserver de petits fichiers de métadonnées/cache; elle évite de télécharger le dataset complet au chargement, mais une lecture complète de l'itérateur consommerait tout le flux réseau. Toujours limiter les lignes.
- Les plafonds par défaut sont 1 000 enregistrements et 10 000 maximum (`SOURCE_DEFAULT_READ_LIMIT`, `SOURCE_MAX_READ_LIMIT`); la limite de sample est 100.
- Le code n'écrit aucun dataset brut en local. `SOURCE_TEMP_DATA_DIR` est réservé aux futurs échantillons explicitement demandés et reste sous `data/samples`, ignoré par Git.
- L'état de DNS de l'environnement peut empêcher l'exécution des tests réseau; cela doit produire une erreur lisible, pas un faux statut « accessible ».

## Dépendances et commandes

Les lecteurs UCI/GitHub et le générateur reposent sur le socle Python et `jsonschema`. Le lecteur HF est optionnel : `python -m pip install -r requirements-sources.txt` ajoute Hugging Face Datasets `5.2.0`, compatible Python 3.11; la source n'est pas installée ou téléchargée automatiquement. Les constructeurs `build_uci_source()`, `build_github_source()` et `build_mendeley_source()` lisent les valeurs de `ingestion.settings` (`.env`/variables d'environnement).

```bash
python -m pytest                 # tests locaux, sans Internet
python -m pytest -m integration  # tests réseau séparés; erreurs distantes visibles
```

Une lecture interactive bornée est possible dans Python :

```python
from ingestion.sources.github_itsm import GitHubITSMSource

source = GitHubITSMSource(default_limit=100, max_records=1000)
print(source.check_accessibility())
for row in source.iter_records("tickets.csv", limit=10):
    print(row["ticket_id"], row["priority"])
```

Pour HF, installer l'option sources puis créer `MendeleyHFSource(filename="issues.csv")` et consommer `iter_records(limit=10)`. L'API officielle Mendeley n'est pas substituée silencieusement par ce miroir.
