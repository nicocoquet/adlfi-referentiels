# CA09.5I.4c.5c.1 — Recette visuelle locale

La recette utilise l'enveloppe privée produite par projeter_personnes_fonctions_ca09.py,
dont le rapport a indiqué json_schema_validation: OK. Aucun fichier de cette enveloppe
ne doit être ajouté au dépôt. Le serveur lit l'enveloppe, vérifie les trois schémas et
les relations intercatalogues, puis présente des copies adaptées au lecteur en mémoire.
Le statut candidat du fichier source est conservé. Ce n'est pas une promotion éditoriale.

## Depuis le worktree de recette

```sh
git fetch origin
git switch --detach origin/feat/personnes-fonctions-ca09-v06
source .venv-ca09/bin/activate
python -m unittest discover -s tests -p 'test_personnes_ca09_preview.py' -v
python scripts/previsualiser_personnes_ca09.py \
  --projection ~/Downloads/CA09_5I4c5b_projection/projection_NON_VALIDE.json
```

Ouvrir http://127.0.0.1:8765/personnes/ dans le navigateur.
Le serveur est limité à la boucle locale et refuse les hôtes externes.
Le bandeau identifie les données non validées. Arrêter par Ctrl-C.
En cas de port occupé, ajouter --port 8766 et utiliser ce port dans l'URL.

## Points de contrôle

- Sans filtre : 1 532 autorités, 6 021 contributions (1 980 + 4 041) et 22 attestations.
- Filtre Personnes avec attestations : 10 autorités, 17 contributions bibliographiques et 22 attestations.
- Henri Galinié : 4 attestations, notamment le directeur explicitement qualifié en 1987 ;
  les mentions non qualifiées restent distinctes.
- Recherche par ressort, recherche par nom, intersection du filtre fonctionnel et des rôles
  bibliographiques, effacement des filtres.
- Les sources et pages sont visibles ; aucun début ou fin de mandat n'est déduit.
- Sous le nom, les fonctions qualifiées sont résumées par rôle, série et ressort littéral (et cibles éventuelles). Les années de publication sont dédupliquées, jamais transformées en intervalles. Les mentions non qualifiées restent dans la section détaillée uniquement.
- Vérifier notamment Galinié (seulement 1987 dans le résumé), Tixier (deux lignes P/H), Blanc (1949, 1952, non une durée) et Daugas (1986 une seule fois). Les fonctions éditoriales sont exclues de cette PR.
- Les compteurs introductifs correspondent aux catalogues chargés et non à des valeurs figées.
- Vérification responsive et navigation au clavier.

Les tests de routage ne nécessitent aucune dépendance supplémentaire. Les tests de validation
de la projection requièrent jsonschema et sont ignorés si ce module manque : exécuter dans
l'environnement virtuel de recette. Les fixtures fondées sur la base historique seront adaptées
lors du basculement atomique des fichiers publics. La CI finale devra rendre jsonschema obligatoire.

Aucun visa éditorial n'est implicite. Ne pas fusionner la PR 252 avant les recettes et visas finaux.
