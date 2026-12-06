# CA09.5I.4c.5d.1 — Contrôles de basculement

## Base

Commit immuable c378b16e8ab4c608d2f5ea63ba6ad24cd4654f07.
Les deux blobs publiés restent inchangés durant cette préparation.

- Personnes : 3430d0640594279310a0e4455ac42759d0532416.
- Bibliographie : 493816b7354ffa80509d3727a3a90275ed9f8f22.

La CI installe désormais jsonschema 4.23.0. Son appel transitoire
`python3 scripts/valider_catalogues_personnes.py --recette-base-ca09`
est limité à ces deux blobs et à la version 0.5.0. Il vérifie la base corrigée
en mémoire, le contrat préparatoire 0.6.0 et le manifeste.
Il ne constitue pas un contrôle de conformité de la base historique brute.

Lors du basculement, supprimer l'option transitoire dans ci.yml, publier simultanément
les schémas et les catalogues, et contrôler le manifeste `fonctions_liees`.
Le mode strict valide les trois fichiers réels et refuse tout alignement non contrôlé.
Les anciens tests restent actifs ; les tests d'empreintes et assertions de version
seront adaptés dans le commit de basculement, sans remplacer arbitrairement leurs
empreintes. L'audit dédié contrôle à la fois la base corrigée et la reconstruction
exacte des préfixes avant correction.

## Audit indépendant de la projection privée

```sh
git fetch origin
git switch --detach origin/feat/personnes-fonctions-ca09-v06
source .venv-ca09/bin/activate
python scripts/auditer_transition_personnes_ca09.py \
  --projection ~/Downloads/CA09_5I4c5b_projection/projection_NON_VALIDE.json \
  > ~/Downloads/CA09_5I4c5b_audit_transition.json
```

Le rapport est non validé, et ne constitue pas un visa éditorial.
Il ne contient pas les noms ni les données nominatives de la projection.
La réserve BnF d'Hervé Richard reste explicite. Aucun mandat ajouté.
Le lot éditorial (directions et comités de revue) reste hors périmètre.

## Conditions du basculement

1. Audit de conservation réussi et validation visuelle du résumé prosopographique.
2. Visa éditorial explicite sur les dix autorités, leurs relations bibliographiques et leurs attestations,
   ainsi que les 44 corrections historiques (en conservant la réserve documentaire BnF).
3. Préparation et contrôle du commit de basculement sur branche dédiée ;
   CI stricte, tests historiques et recette de l'interface sur les fichiers définitifs.
4. Fusion seulement après visa final et CI réussie.
