# Pilote de hiérarchie centrale — non publiable

Base : `a3d732cb5605555e94ac95b7cd682623b0e0d041`. Chantier #246 / PR historique #247. La simulation remplace RSE-0053 uniquement en mémoire par SDA → TMP-PATRIMOINE → TMP-DGPA → ORG-0023. CNP reste rattaché à SDA. Les trois dates de début du scénario (1er novembre 2026) sont des bornes de recette, non des dates de création de ces relations. Aucun changement dans docs/data, aucun identifiant définitif, aucun fichier maître modifié.

Sources : arrêté du 25 août 2025, art.1 et 5, modifié par arrêté du 5 octobre 2026 (NOR MICB2626360A), dont l'art.2 modifie le II de l'art.5 sans changer la hiérarchie SDA. Voir https://www.legifrance.gouv.fr/eli/arrete/2026/10/5/MICB2626360A/jo/article_2.

Exécution : `python -m unittest discover -s tests -p test_organismes_hierarchie_centrale_pilote.py -v`. Recalcul sur les scripts réels, après effacement des seules classifications dérivées. Comparaison avant/après, racines et provenance SDA/CNP, absence de hiérarchie SRA→SDA et incompatibilité temporelle historique. Le maître privé reste nécessaire pour la migration effective et la parité d'export. Le pilote ne couvre pas les relations historiques ni le Drassm/LRMH/C2RMF.
