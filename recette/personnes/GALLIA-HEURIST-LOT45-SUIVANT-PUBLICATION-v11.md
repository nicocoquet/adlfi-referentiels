# Référentiel Personnes — lot Heurist : 45 autorités Gallia

**Visa éditorial obtenu le 28 novembre 2026** sur la préqualification privée v0.1. Publication conditionnelle à la réussite de la CI.

## Effectifs

| Indicateur | Avant | Ajout | Après |
|---|---:|---:|---:|
| Autorités PER | 1 477 | 45 | **1 522** |
| Articles Gallia | 1 527 | 72 | **1 599** |
| Articles Gallia Préhistoire | 719 | 0 | **719** |
| Articles bibliographiques | 2 246 | 72 | **2 318** |
| Relations « auteur » | 3 454 | 131 | **3 585** |
| Relations « collaborateur » | 439 | 0 | **439** |
| Relations bibliographiques | 3 893 | 131 | **4 024** |
| Autorités reliées bibliographiquement | 1 468 | 45 | **1 513** |
| Contributions AdlFI | 1 980 | 0 | **1 980** |
| Notices AdlFI | 1 779 | 0 | **1 779** |

Les autorités sont ajoutées dans l'ordre `PER-001478` à `PER-001522`.
Les **131 relations d'auteur** concernent **123 articles distincts** : **51 articles antérieurs réemployés** sans modification et **72 nouveaux**.

## Source et contrôles

- Export Heurist du **27 novembre 2026**, SHA-256 `de44407287e2f85132338119354924458320b2dd90cfd4ac30b8b4ee6c44c051`.
- Base `main` après PR #230 : commit `abd1685ea9d2caa07357469a0c99a0b7517bb3df` ; blobs initiaux Personnes `1e23246232eb3a65fb9000256a9bbef87ebeab79`, Articles `1174048fcdea1128195f1c62fbf7b93e34d25e38`.
- Les **45 PPN** nouveaux sont valides modulo 11 et sans collision ; **91 identifiants secondaires** présents, sans collision avec le catalogue publié.
- **131/131 contributions** retrouvées dans le champ auteur Heurist (15), positions incluses. Aucun rôle collaborateur inventé.
- Concordance stricte des DOI et URL des **51 articles réemployés** avec le catalogue existant.
- Aucun DOI ni URL des 72 nouveaux articles n'entre en collision avec le catalogue. **31 DOI manquants dans Heurist restent absents** ; URLs et pagination préservées.
- Correction d'un compteur individuel dans la matrice privée : **quatre mentions initiales, trois relations effectivement retenues** après exclusion d'une relation source conflictuelle. Les 131 relations projetées étaient déjà correctes.
- Deux anomalies documentaires poursuivies hors lot et hors dépôt public : une identité avec deux fiches sources pour le même PPN, et un conflit DOI/URL entre deux fiches d'articles. **Aucune résolution forcée et aucune publication des enregistrements écartés.**
- Aucune nouvelle contribution AdlFI et aucun champ d'expertise éditoriale publié.

## Recette permanente

Le test `tests/test_personnes_lot45_gallia_heurist_publication.py` verrouille par SHA-256 canonique les 45 autorités, les 72 articles et les 131 relations, vérifie les identifiants, les champs publics, la déduplication, les rôles et les compteurs du manifeste.

Le protocole éditorial conserve la confiance dans les alignements Heurist qualifiés et réserve les contrôles d'identité approfondis aux anomalies et à un audit transversal ultérieur.

**Confidentialité :** l'export Heurist intégral, les matrices et les correspondances internes ne figurent pas dans le dépôt public.
