# État des sources de données

État de la recherche au 6 décembre 2026. Les pages et aperçus référencés ont été consultés dans un navigateur; cela ne prouve pas que le client Python du poste peut s'y connecter. Les tests réseau sont séparés des tests locaux.

| Source | Accessibilité constatée | Mode de lecture | Limites et statut |
|---|---|---|---|
| [UCI #498](https://archive.ics.uci.edu/dataset/498/incident%2Bmanagement%2Bprocess%2Benriched%2Bevent%2Blog) | Fiche/dictionnaire consultés. Test Python échoue avant HTTP lorsque DNS est indisponible. | Le connecteur lit au plus 8 KiB de la page de métadonnées. Pas de streaming officiel des lignes documenté; aucun ZIP lu. | UCI publie 141 712 événements, 24 918 incidents et 36 attributs; CSV annoncé à 44,1 MB. L'échantillon de lignes reste indisponible dans la règle « pas de dataset complet ». |
| [GitHub Synthetic ITSM](https://github.com/drapertoby/itsm-ticket-dataset) | README et aperçu CSV consultés. Test d'accès local échoue avant HTTP par DNS. | SHA de commit résolu via API puis lecture CSV Raw progressive et limitée. Tests unitaires simulés réussis. | Environ 2 000 tickets, 20 agents, 112 merchants selon README; données synthétiques, sans récit de problème/résolution. |
| [Mendeley officiel v3](https://data.mendeley.com/datasets/btm76zndnt/3) | Page et métadonnées consultées. Appel API depuis le runner échoue avant HTTP par DNS. | Le connecteur ne prétend pas lire directement l'API officielle. Pas de lecture paginée des lignes documentée. | Archive officielle non téléchargée; noms et empreintes doivent être confirmés avant acquisition canonique. La page écrit `issues_snapshots.csv` dans son descriptif. |
| [Miroir Hugging Face épinglé](https://huggingface.co/datasets/tasksource/help-desk-tickets/tree/12a11c817ceb3de219d33a01e48cd2cc32a721c2) | Arborescence et `FEATURES.md` du commit historique consultés. La dépendance `datasets` n'est pas installée dans l'environnement. | CSV au niveau fichier, URL immuable au SHA, en-têtes HTTP puis `datasets` avec `streaming=True` pour un nombre borné de lignes. | Contient les CSV originaux reproduits et la doc des champs, selon le miroir. Empreintes non comparées avec Mendeley. Le nom `issues_snapshot.csv` du miroir diffère du pluriel employé sur la page officielle. Nécessite l'option `requirements-sources.txt`. |

## Résultats de vérification locale

- Aucun dataset, échantillon distant ou JSONL synthétique n'a été enregistré/généré.
- L'API Mendeley, l'accès UCI et GitHub depuis Python sont limités par l'échec DNS du runner; cela ne démontre pas que les services distants sont indisponibles.
- `python -m pytest -m integration` : 5 tests échouent avant HTTP à cause de `Temporary failure in name resolution` (un UCI, un GitHub et trois fichiers HF); 15 tests locaux sont désélectionnés par le marqueur. Aucun résultat ne prouve une indisponibilité des services distants.
- Les tests unitaires couvrent les lecteurs avec des réponses factices en mémoire; ils ne certifient pas l'accès réseau.
- Le miroir HF revendique une copie fichier-par-fichier sans modification, mais le projet n'a pas vérifié les sommes de contrôle face à la source officielle.
