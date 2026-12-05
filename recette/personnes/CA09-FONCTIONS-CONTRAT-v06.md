# CA09.5I.4c.5a — Préparation du contrat Personnes v0.6

**Jalon préparatoire : ne pas fusionner isolément comme mise en production.**
Base : c378b16e8ab4c608d2f5ea63ba6ad24cd4654f07.

- Le schéma v0.6 de recette conserve la forme des autorités et les contraintes IdRef du v0.5. Le nouveau catalogue de fonctions est distinct. Aucune donnée publique, aucun PER, aucun mandat ni alignement SER/territoire ajouté.
- L'admission exige au moins une contribution AdlFI, une contribution bibliographique publique ou une attestation fonctionnelle qualifiée, validée et sourcée. Une mention nationale non qualifiée ne suffit pas seule (notamment le cas Galinié : documenter sa direction par une autre source).
- Les attestations citent une source identifiée, une page, une forme nominative, une fonction et un ressort littéral. Le millésime est celui de la publication, pas une borne de mandat. Un groupe documentaire optionnel peut signaler une dépendance documentaire entre sources. Les liens institutionnels ORG/SER et territoriaux restent null lorsque non résolus ; toute cible renseignée doit être vérifiée dans son référentiel.
- Les rôles bibliographiques et contributions_count sont inchangés. Le contrôle intercatalogues est indépendant du JSON Schema ; utiliser les deux lors de la recette de projection.
- Les versions 0.6 et 0.1 des schémas sont conservées sous recette/personnes/schemas jusqu'au basculement atomique. Le schéma public, les anciens tests et les fichiers publics restent inchangés ; les assertions explicites de version et l'ancien invariant d'admission seront adaptés au moment de ce basculement, sans supprimer les empreintes des lots précédents.
- Les tests nouveaux utilisent les catalogues actuels avec une version 0.6 simulée en mémoire et des fixtures fictives. Aucun dossier Heurist privé ni PDF n'est versé au dépôt.

## Vérification

```sh
python3 -m unittest discover -s tests -p 'test_personnes_fonctions_contract.py' -v
```

## Étapes suivantes

5b : projection des dix profils, enrichissement des identifiants/variantes et des références, contrôle indépendant de la parité, visa des attestations (et source qualifiante de Galinié).
5c : interface, section et filtre de fonctions, compteurs dynamiques, tests UI.
5d : activation simultanée des schémas publics, manifeste, données, validation intercatalogues, CI et visa final.
